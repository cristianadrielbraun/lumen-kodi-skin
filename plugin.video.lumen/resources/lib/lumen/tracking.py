"""Watch tracking safety net. Playback goes through POV, which reports to MDBList itself, but:
- it uploads "watched" from a background thread of the short-lived playback script and swallows every error, so
  some plays only ever land in POV's local database (seen with episodes);
- MDBList drops paused items 30 days after the pause (expires_at), so half-watched titles vanish from
  Continue Watching.

The Lumen service runs for as long as Kodi does, so it:
- confirm(): after each playback, checks MDBList got it and sends it if not (no double plays);
- renew(): re-sends paused items shortly before MDBList would expire them;
- backfill(): one-off, from the gear menu: sends what POV recorded locally but MDBList never got.
Uses POV's MDBList token read-only, like the rest of Lumen.
"""
import calendar
import os
import sqlite3
import time
from datetime import datetime, timezone

import xbmcvfs

from lumen.sources import RESERVE_CONTINUE, RESERVE_USER, mdblist_call

WATCHED = 80  # % at which POV marks a title watched
RESUME = 5  # below this POV saves no resume point
RENEW_BEFORE = 3 * 86400  # re-pause items this close to MDBList's expiry
RECENT_PROGRESS = 60 * 86400  # backfill only restores resume points this recent
POV_DBS = ('special://profile/addon_data/plugin.video.pov/watched.db',  # used while POV's provider was "POV"
           'special://profile/addon_data/plugin.video.pov/mdblcache.db')  # used since it is "MDBList"


def _request(token, path, body=None, reserve=RESERVE_USER):
	return mdblist_call(token, path, body, reserve)


def _ts(value):
	"""ISO UTC ('...Z', optional millis) or POV's local 'YYYY-MM-DD HH:MM:SS' -> epoch seconds (0 if unknown).
	time.strptime, not datetime.strptime: the latter breaks inside Kodi ('NoneType' object is not callable)."""
	value = (value or '').strip()
	if value.endswith('Z'):
		try:
			return calendar.timegm(time.strptime(value.split('.')[0].rstrip('Z'), '%Y-%m-%dT%H:%M:%S'))
		except ValueError:
			return 0
	try:
		return time.mktime(time.strptime(value, '%Y-%m-%d %H:%M:%S'))
	except ValueError:
		return 0


def _iso(ts):
	return datetime.fromtimestamp(ts, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _key(media, tmdb, season=None, episode=None):
	return ('movie', str(tmdb)) if media == 'movie' else ('episode', str(tmdb), int(season or 0), int(episode or 0))


# ---- what MDBList has -----------------------------------------------------------

def remote_watched(token, reserve=RESERVE_USER):
	"""{key: last watched epoch} for every watched movie / episode on MDBList."""
	seen, offset = {}, 0
	for _ in range(50):
		result = _request(token, '/sync/watched?limit=1000&offset=%d' % offset, reserve=reserve)
		for m in result.get('movies') or []:
			tmdb = ((m.get('movie') or {}).get('ids') or {}).get('tmdb')
			if tmdb:
				seen[_key('movie', tmdb)] = _ts(m.get('last_watched_at'))
		for e in result.get('episodes') or []:
			ep = e.get('episode') or {}
			tmdb = ((ep.get('show') or {}).get('ids') or {}).get('tmdb')
			if tmdb:
				seen[_key('episode', tmdb, ep.get('season'), ep.get('number'))] = _ts(e.get('last_watched_at'))
		page = result.get('pagination') or {}
		if not page.get('has_more'):
			break
		offset += page.get('limit') or 1000
	return seen


def remote_paused(token, reserve=RESERVE_USER):
	"""{key: playback item} for MDBList's in-progress list."""
	result = _request(token, '/sync/playback', reserve=reserve)
	items = result if isinstance(result, list) else result.get('items') or []
	paused = {}
	for i in items:
		if i.get('type') == 'movie':
			tmdb = ((i.get('movie') or {}).get('ids') or {}).get('tmdb')
			key = tmdb and _key('movie', tmdb)
		else:
			tmdb = ((i.get('show') or {}).get('ids') or {}).get('tmdb')
			ep = i.get('episode') or {}
			key = tmdb and _key('episode', tmdb, ep.get('season'), ep.get('number'))
		if key:
			paused[key] = i
	return paused


# ---- sending ------------------------------------------------------------------

def send_watched(token, entries, reserve=RESERVE_USER):
	"""entries: [(key, watched epoch)]."""
	movies, shows = [], {}
	for key, ts in entries:
		when = {'watched_at': _iso(ts)} if ts else {}
		if key[0] == 'movie':
			movies.append(dict(when, ids={'tmdb': int(key[1])}))
		else:
			shows.setdefault(int(key[1]), {}).setdefault(key[2], []).append(dict(when, number=key[3]))
	for start in range(0, len(movies), 100):
		_request(token, '/sync/watched', {'movies': movies[start:start + 100]}, reserve)
	show_list = [{'ids': {'tmdb': tmdb}, 'seasons': [{'number': s, 'episodes': eps} for s, eps in seasons.items()]}
	             for tmdb, seasons in shows.items()]
	for start in range(0, len(show_list), 20):
		_request(token, '/sync/watched', {'shows': show_list[start:start + 20]}, reserve)


def send_pause(token, key, percent, reserve=RESERVE_USER):
	if key[0] == 'movie':
		body = {'movie': {'ids': {'tmdb': int(key[1])}}, 'progress': round(float(percent), 1)}
	else:
		body = {'show': {'ids': {'tmdb': int(key[1])}, 'season': {'number': key[2], 'episode': {'number': key[3]}}},
		        'progress': round(float(percent), 1)}
	_request(token, '/scrobble/pause', body, reserve)


# ---- after playback -------------------------------------------------------------

def confirm(token, play, log):
	"""play: {'media', 'tmdb', 'season', 'episode', 'percent', 'started'} recorded by the service's player
	monitor. Sends what POV should have sent, if MDBList does not have it yet."""
	key = _key(play['media'], play['tmdb'], play.get('season'), play.get('episode'))
	percent = play['percent']
	if percent >= WATCHED:
		if remote_watched(token).get(key, 0) >= play['started'] - 60:
			return log('tracking: %s watched, MDBList has it' % (key,))
		send_watched(token, [(key, time.time())])
		return log('tracking: %s watched, POV did not report it; sent' % (key,))
	if percent >= RESUME:
		have = remote_paused(token).get(key)
		if have and abs(float(have.get('progress') or 0) - percent) <= 3:
			return log('tracking: %s paused at %.0f%%, MDBList has it' % (key, percent))
		send_pause(token, key, percent)
		return log('tracking: %s paused at %.0f%%, POV did not report it; sent' % (key, percent))


def renew(token, log):
	"""Re-pause in-progress items about to expire on MDBList (it keeps them 30 days)."""
	renewed = 0
	for key, item in remote_paused(token, RESERVE_CONTINUE).items():
		expires = _ts(item.get('expires_at'))
		if expires and expires - time.time() < RENEW_BEFORE:
			send_pause(token, key, item.get('progress') or 0, RESERVE_CONTINUE)
			renewed += 1
	if renewed:
		log('tracking: renewed %d in-progress items before MDBList expired them' % renewed)
	return renewed


# ---- one-off backfill -------------------------------------------------------------

def _local():
	"""Watched and in-progress rows from both POV databases: ([(key, epoch)], [(key, percent, epoch)])."""
	watched, progress = [], []
	for db in POV_DBS:
		path = xbmcvfs.translatePath(db)
		if not os.path.exists(path):
			continue
		con = sqlite3.connect(path)
		try:
			for media, tmdb, season, episode, played in con.execute(
					'SELECT db_type, media_id, season, episode, last_played FROM watched_status'):
				if media in ('movie', 'episode'):
					watched.append((_key(media, tmdb, season, episode), _ts(played)))
			for media, tmdb, season, episode, point, played in con.execute(
					'SELECT db_type, media_id, season, episode, resume_point, last_played FROM progress'):
				try:
					progress.append((_key(media, tmdb, season, episode), float(point), _ts(played)))
				except (TypeError, ValueError):
					pass
		except sqlite3.Error:
			pass
		finally:
			con.close()
	return watched, progress


def backfill(token, log):
	"""Returns (watched sent, in progress sent)."""
	watched, progress = _local()
	remote = remote_watched(token, 0)
	missing = {}
	for key, ts in watched:
		if key not in remote:
			missing[key] = max(ts, missing.get(key, 0))
	send_watched(token, list(missing.items()), 0)
	for key, ts in missing.items():
		remote[key] = ts

	# Resume points: only recent ones, not finished since (that episode or a later one of the show is watched),
	# and not already on MDBList.
	paused = remote_paused(token, 0)
	latest = {}  # show -> furthest watched (season, episode)
	for key in remote:
		if key[0] == 'episode':
			latest[key[1]] = max(latest.get(key[1], (0, 0)), key[2:])
	sent = 0
	for key, percent, ts in sorted(progress, key=lambda p: p[2], reverse=True):
		if key in paused or key in remote or not RESUME <= percent < WATCHED or time.time() - ts > RECENT_PROGRESS:
			continue
		if key[0] == 'episode' and latest.get(key[1], (0, 0)) >= key[2:]:
			continue
		send_pause(token, key, percent, 0)
		paused[key] = True
		sent += 1
	log('tracking: backfill sent %d watched, %d in progress' % (len(missing), sent))
	return len(missing), sent
