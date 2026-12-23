"""What POV recorded by itself, brought into Lumen's history, and with that to MDBList (Lumen settings > Rows > Sync watch history to
MDBList; and offered on signing in to someone whose POV kept its own list until then).

POV has one database for each Watched Status Provider: its own list, and its copy of MDBList's, where plays stayed whose report never
arrived.
"""
import os
import sqlite3
import time

import xbmcvfs

from lumen import history

RECENT_PROGRESS = 60 * 86400  # only resume points this recent
POV_DBS = ('special://profile/addon_data/plugin.video.pov/watched.db', 'special://profile/addon_data/plugin.video.pov/mdblcache.db')


def _ts(value):
	"""ISO UTC ('...Z', optional millis) or POV's local 'YYYY-MM-DD HH:MM:SS' -> epoch seconds (0 if unknown).
	time.strptime, not datetime.strptime: the latter breaks inside Kodi ('NoneType' object is not callable)."""
	value = (value or '').strip()
	if value.endswith('Z'):
		return history.epoch(value)
	try:
		return time.mktime(time.strptime(value, '%Y-%m-%d %H:%M:%S'))
	except ValueError:
		return 0


def _local():
	"""What both of POV's databases have: ([(key, epoch)] watched, [(key, percent, seconds, epoch, title)] in progress)."""
	watched, progress = [], []
	for db in POV_DBS:
		path = xbmcvfs.translatePath(db)
		if not os.path.exists(path):
			continue
		con = sqlite3.connect('file:%s?mode=ro' % path, uri=True)
		try:
			for media, tmdb, season, episode, played in con.execute(
					'SELECT db_type, media_id, season, episode, last_played FROM watched_status'):
				if media in ('movie', 'episode') and str(tmdb).isdigit():
					watched.append((history.key(media, tmdb, season, episode), _ts(played)))
			for media, tmdb, season, episode, point, seconds, played, title in con.execute(
					'SELECT db_type, media_id, season, episode, resume_point, curr_time, last_played, title FROM progress'):
				try:
					progress.append((history.key(media, tmdb, season, episode), float(point), float(seconds or 0), _ts(played), title or ''))
				except (TypeError, ValueError):
					pass
		except sqlite3.Error:
			pass
		finally:
			con.close()
	return watched, progress


def missing():
	"""What POV has and Lumen's history doesn't: ({key: when} watched, [(key, percent, seconds in all, title)] stopped halfway)."""
	watched, progress = _local()
	have = history.watched()
	new = {}
	for key, ts in watched:
		if key not in have:
			new[key] = max(ts, new.get(key, 0))

	# Resume points: only recent ones, not finished since (that episode or a later one of the show is watched)
	paused = {history.key(media, r[1], r[2], r[3]) for media in ('movie', 'episode') for r in history.paused(media)}
	latest = {}  # show -> furthest watched (season, episode)
	for key in list(have) + list(new):
		if key[0] == 'episode':
			latest[key[1]] = max(latest.get(key[1], (0, 0)), key[2:])
	halfway = []
	for key, percent, seconds, ts, title in sorted(progress, key=lambda p: p[3], reverse=True):
		if key in paused or key in have or key in new or not history.STARTED <= percent < history.WATCHED or time.time() - ts > RECENT_PROGRESS:
			continue
		if key[0] == 'episode' and latest.get(key[1], (0, 0)) >= key[2:]:
			continue
		paused.add(key)
		halfway.append((key, percent, seconds * 100 / percent, title))
	return new, halfway


def bring(new, halfway):
	"""Put those in Lumen's history, for MDBList too."""
	now = time.time()
	if new:
		history.mark({key: ts or now for key, ts in new.items()})
	for key, percent, total, title in reversed(halfway):  # the last one stopped: first in Continue Watching
		history.pause(key, percent, total, title)
