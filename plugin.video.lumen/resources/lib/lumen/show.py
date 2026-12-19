"""Data for the skin's show page (Custom_1150_LumenShow.xml): seasons, episodes and the Play button.

TMDb responses are cached on disk (show 1 day, season 6 hours) so revisiting a show is instant.
"""
import json
import os
import sqlite3
import time
import urllib.error
from urllib.parse import urlencode

import xbmcaddon
import xbmcgui
import xbmcvfs

from lumen import config, lang
from lumen.lang import t
from lumen.sources import IMG, STILL, POSTER

SHOW_TTL = 86400
SEASON_TTL = 6 * 3600
SEASON_BUTTONS = 1400  # first season button id in Custom_1150_LumenShow.xml (tools/build_season_row.py)
MAX_SEASON_BUTTONS = 40


def cached(profile, name, ttl, fetch):
	"""fetch() through a disk cache; when fetching fails, a stale copy is better than an error page."""
	safe = name.replace('|', '.')  # lang.key's 'movie_1|es-MX': Windows refuses | in a file name
	path = os.path.join(profile, 'tmdb', safe + '.json')
	if safe != name and not os.path.exists(path):
		try:  # a copy saved under the old name (Linux, Android)
			os.replace(os.path.join(profile, 'tmdb', name + '.json'), path)
		except OSError:
			pass
	stale = None
	try:
		with open(path, encoding='utf-8') as f:
			stale = json.load(f)
		if time.time() - os.path.getmtime(path) < ttl:
			return stale
	except (OSError, ValueError):
		pass
	try:
		data = fetch()
	except Exception:
		if stale is not None:
			return stale
		raise
	try:
		os.makedirs(os.path.dirname(path), exist_ok=True)
		from lumen.store import tmp_name
		tmp = tmp_name(path)
		with open(tmp, 'w', encoding='utf-8') as f:
			json.dump(data, f)
		os.replace(tmp, path)
	except OSError:  # a full disk: the page still shows, uncached
		pass
	return data


def _fetcher():
	from lumen import refresh
	return refresh.fetcher({})


def _pov(**params):
	return 'plugin://plugin.video.pov/?' + urlencode(params)


# POV's local copy of the watched history, per its "Watched Status Provider" (0 POV, 1 Trakt, 2 MDBList). POV keeps it
# in sync with MDBList and writes to it as soon as playback stops, so it is both current and instant to read.
POV_DBS = ('watched.db', 'traktcache.db', 'mdblcache.db')


def watched_all():
	"""{('movie', tmdb) | ('episode', tmdb, season, episode): watched epoch} from POV's watched records
	(the same source as the show page's watched marks)."""
	import calendar
	try:
		provider = int(xbmcaddon.Addon('plugin.video.pov').getSetting('watched_indicators') or 0)
		path = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.pov/' + POV_DBS[provider])
		con = sqlite3.connect('file:%s?mode=ro' % path, uri=True)
	except (RuntimeError, ValueError, IndexError, sqlite3.Error):
		return {}
	out = {}
	try:
		for kind, tmdb, season, episode, when in con.execute(
				"SELECT db_type, media_id, season, episode, last_played FROM watched_status"):
			try:
				ts = calendar.timegm(time.strptime((when or '')[:19], '%Y-%m-%dT%H:%M:%S'))
			except ValueError:
				ts = 0
			key = ('movie', str(tmdb)) if kind == 'movie' else ('episode', str(tmdb), int(season or 0), int(episode or 0))
			out[key] = ts
	except sqlite3.Error:
		return {}
	finally:
		con.close()
	return out


def _history(tmdb_id):
	"""({(season, episode)} watched, {(season, episode): percent} in progress) for one show."""
	try:
		provider = int(xbmcaddon.Addon('plugin.video.pov').getSetting('watched_indicators') or 0)
		path = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.pov/' + POV_DBS[provider])
		con = sqlite3.connect('file:%s?mode=ro' % path, uri=True)
	except (RuntimeError, ValueError, IndexError, sqlite3.Error):
		return set(), {}
	try:
		watched = {(int(s), int(e)) for s, e in con.execute(
			"SELECT season, episode FROM watched_status WHERE db_type = 'episode' AND media_id = ?", (str(tmdb_id),))}
		progress = {(int(s), int(e)): float(p) for s, e, p in con.execute(
			"SELECT season, episode, resume_point FROM progress WHERE db_type = 'episode' AND media_id = ?", (str(tmdb_id),))}
	except (sqlite3.Error, ValueError):
		return set(), {}
	finally:
		con.close()
	return watched, progress


def _continue_entry(profile, tmdb_id):
	"""This show's entry in TV Continue Watching (paused episode or up-next), if any."""
	try:
		with open(os.path.join(profile, 'widgets', 'tv_continue.json'), encoding='utf-8') as f:
			items = json.load(f)['items']
	except (OSError, ValueError, KeyError):
		return None
	return next((i for i in items if str(i['meta']['tmdb_id']) == str(tmdb_id)), None)


def _after(numbered, last):
	"""The episode following (season, episode) per TMDb's episode counts; None once the show is caught up."""
	counts = {s['season_number']: s.get('episode_count') or 0 for s in numbered}
	season, episode = last
	if episode < counts.get(season, 0):
		return season, episode + 1
	later = sorted(n for n in counts if n > season and counts[n])
	return (later[0], 1) if later else None


def show_data(profile, tmdb_id):
	return cached(profile, 'show_%s' % tmdb_id, SHOW_TTL, lambda: _fetcher().tmdb('/tv/%s' % tmdb_id, language='en-US'))


def next_up(profile, tmdb_id, data=None):
	"""The episode a show's Play offers: resume / next episode from Continue Watching, else the episode after the
	last one watched, else the very first episode. {label, path, season, episode, pov (POV plays it: its sources can
	be checked ahead), entry, following}, or None for a show without episodes."""
	if data is None:
		data = show_data(profile, tmdb_id)
	numbered = [s for s in data.get('seasons') or [] if s.get('season_number')]
	entry = _continue_entry(profile, tmdb_id)
	watched, _ = _history(tmdb_id)
	following = _after(numbered, max(watched)) if watched else None
	if entry:
		label = t('Resume S%d · E%d') if entry.get('resume') else t('Play S%d · E%d')
		season, episode, path = entry['season'], entry['episode'], entry['path']
	elif following or numbered:
		season, episode = following or (numbered[0]['season_number'], 1)
		label = t('Play S%d · E%d')
		path = _pov(mode='play_media', mediatype='episode', tmdb_id=tmdb_id, season=season, episode=episode)
	else:
		return None
	return {'label': label % (season, episode), 'path': path, 'season': season, 'episode': episode,
	        'pov': 'plugin.video.pov' in path, 'entry': entry, 'following': following, 'watched': watched}


def seasons(profile, tmdb_id):
	data = show_data(profile, tmdb_id)
	numbered = [s for s in data.get('seasons') or [] if s.get('season_number')]
	lite = config.lite()
	specials = [s for s in data.get('seasons') or [] if s.get('season_number') == 0]

	# Play button (next_up)
	home = xbmcgui.Window(10000)
	up = next_up(profile, tmdb_id, data)
	entry, following = (up or {}).get('entry'), (up or {}).get('following')
	watched = up['watched'] if up else _history(tmdb_id)[0]
	offered = None  # the episode the Play button offers, from POV: its sources are checked ahead (ahead.py)
	if up:
		home.setProperty('lumen.show.next_label', up['label'])
		home.setProperty('lumen.show.next_path', up['path'])
		if up['pov']:
			offered = (up['season'], up['episode'])
	if offered:
		from lumen import ahead
		ahead.request('episode', tmdb_id, *offered)
	home.setProperty('lumen.show.seasons', t('1 Season') if len(numbered) == 1 else t('%d Seasons') % len(numbered))
	head, text = airing(data)
	home.setProperty('lumen.show.air_head', head)
	home.setProperty('lumen.show.air_text', text)
	from lumen import mylist, scores
	mylist.publish('tv', tmdb_id)
	scores.publish(profile, 'tv', tmdb_id)

	# Season row (skin: auto-width buttons, ids SEASON_BUTTONS + 3*index, +2 for a fully watched season's selected
	# look; tools/build_season_row.py).
	# Start on the season of the episode the Play button offers; keep the user's choice on reloads of the same show.
	ordered = numbered + specials
	start = entry['season'] if entry else following[0] if following else (numbered[0]['season_number'] if numbered else None)
	current = home.getProperty('lumen.show.season')
	if not any(str(s['season_number']) == current for s in ordered):
		current = str(start) if start is not None else (str(ordered[0]['season_number']) if ordered else '')
		home.setProperty('lumen.show.season', current)

	items = []
	for index, s in enumerate(ordered):
		label = t('Specials') if not s['season_number'] else t('Season %d') % s['season_number']
		count = s.get('episode_count') or 0
		complete = bool(count and sum(1 for w in watched if w[0] == s['season_number']) >= count)  # every episode watched
		li = xbmcgui.ListItem(label, t('1 episode') if count == 1 else t('%d episodes') % count, offscreen=True)
		li.setProperty('season', str(s['season_number']))
		li.setProperty('complete', 'true' if complete else '')  # the skin draws a check badge
		li.setProperty('tmdb_id', str(tmdb_id))  # lets the skin hide another show's seasons
		if s.get('poster_path'):
			li.setArt({'poster': config.shrink(IMG + POSTER + s['poster_path'], lite or config.small_gui())})
		items.append(('', li, False))
		if str(s['season_number']) == current:
			home.setProperty('lumen.show.season_btn', str(SEASON_BUTTONS + 3 * index + (2 if complete else 0)))
	return items


LATEST_DAYS = 21  # an episode aired this recently is "Latest episode" (the New Episodes row uses the same 3 weeks)


def airing(data, today=None):
	"""(head, text) for the line under the show's details: "Next episode" "Thu 24 Dec · S4 E7", "New episode" "today ·
	S4 E7", "Latest episode" "Sat 12 Dec · S4 E6", "Ended in" "2019"... ('', '') when TMDb says nothing useful. From
	the show's TMDb record (cached a day), so "today" / "tomorrow" are worked out now, not when it was fetched."""
	from lumen.sources import _days, _short_date
	today = today or time.strftime('%Y-%m-%d')

	def when(date):
		days = -_days(date, today)  # days until it airs; negative: aired that many days ago
		return t('today') if days == 0 else t('tomorrow') if days == 1 else _short_date(date)

	def number(e):
		return t('S%d E%d') % (e.get('season_number') or 0, e.get('episode_number') or 0)

	nxt, last = data.get('next_episode_to_air') or {}, data.get('last_episode_to_air') or {}
	if nxt.get('air_date') and nxt['air_date'] < today:  # aired since TMDb's record was fetched
		nxt, last = {}, nxt
	if nxt.get('air_date'):
		return (t('New episode') if nxt['air_date'] == today else t('Next episode')), '%s · %s' % (when(nxt['air_date']), number(nxt))
	if last.get('air_date') and _days(last['air_date'], today) <= LATEST_DAYS:
		return t('Latest episode'), '%s · %s' % (when(last['air_date']), number(last))
	status = data.get('status') or ''
	year = (data.get('last_air_date') or last.get('air_date') or '')[:4]
	if status == 'Ended':
		return (t('Ended in'), year) if year else (t('Ended'), '')
	if status == 'Canceled':
		return (t('Canceled in'), year) if year else (t('Canceled'), '')
	if status == 'Returning Series':
		return t('New episodes'), t('no date yet')
	if status in ('In Production', 'Planned', 'Pilot'):
		return t('In production'), ''
	return '', ''


def season_data(profile, tmdb_id, season):
	"""TMDb's season record (episodes with names, plots, stills), cached; in Kodi's language (lang.py), with the
	English names / plots where TMDb has no translation."""
	def fetch():
		english = _fetcher().tmdb('/tv/%s/season/%s' % (tmdb_id, season), language='en-US')
		if not lang.spanish():
			return english
		return lang.merge_episodes(_fetcher().tmdb('/tv/%s/season/%s' % (tmdb_id, season), language=lang.code()), english)
	return cached(profile, lang.key('season_%s_%s' % (tmdb_id, season)), SEASON_TTL, fetch)


def episodes(profile, tmdb_id, season):
	if season == '':
		return []
	try:
		data = season_data(profile, tmdb_id, season)
	except urllib.error.HTTPError as e:
		if e.code != 404:
			raise
		return []  # a season number this show does not have (e.g. left over from the previous show)
	entry = _continue_entry(profile, tmdb_id) or {}
	watched, progress = _history(tmdb_id)
	today = time.strftime('%Y-%m-%d')
	from lumen import downloads
	dls = downloads.index()
	from lumen import subs
	subs_es = subs.with_subtitles()
	aired = sum(1 for e in data.get('episodes') or [] if e.get('air_date') and e['air_date'] <= today)
	downloads.publish_season(tmdb_id, season, aired)
	from lumen import spoilers
	guard = spoilers.on()  # unwatched episodes: blurred still, no plot (Lumen settings > General)
	blurred = spoilers.blurred([e['still_path'] for e in data.get('episodes') or []
	                            if e.get('still_path') and (int(season), e.get('episode_number')) not in watched]) if guard else {}
	items = []
	for e in data.get('episodes') or []:
		num, air = e.get('episode_number'), e.get('air_date') or ''
		runtime = e.get('runtime') or 0
		label2 = (t('%d min') % runtime) if runtime else ''
		if air and air > today:
			label2 = t('Airs %s') % lang.date(air)
		li = xbmcgui.ListItem('%d. %s' % (num, e.get('name') or t('Episode %d') % num), label2, offscreen=True)
		tag = li.getVideoInfoTag()
		tag.setMediaType('episode')
		tag.setTitle(e.get('name') or '')
		tag.setSeason(int(season))
		tag.setEpisode(num)
		hide = guard and (int(season), num) not in watched
		tag.setPlot('' if hide else e.get('overview') or '')
		tag.setPremiered(air)
		tag.setRating(round(float(e.get('vote_average') or 0), 1), int(e.get('vote_count') or 0), 'tmdb', True)
		if runtime:
			tag.setDuration(runtime * 60)
		if (int(season), num) in watched:
			tag.setPlaycount(1)
		elif (int(season), num) in progress and runtime:
			tag.setResumePoint(runtime * 60 * progress[(int(season), num)] / 100, runtime * 60)
		elif entry.get('resume') and entry.get('season') == int(season) and entry.get('episode') == num:
			tag.setResumePoint(*entry['resume'])
		if hide:
			still = blurred.get(e.get('still_path'), '')
			li.setProperty('spoiler', '1')  # the skin says the plot is hidden
		else:
			still = IMG + STILL + e['still_path'] if e.get('still_path') else ''
		li.setArt({'thumb': still, 'fanart': still, 'landscape': still})
		li.setProperty('tmdb_id', str(tmdb_id))
		li.setProperty('season', str(season))  # lets the skin hide another season's episodes
		dl = dls.get(downloads.job_id('episode', tmdb_id, season, num))
		if dl:
			li.setProperty('download', 'downloading' if dl['status'] == 'relink' else dl['status'])
			if dl['status'] == 'done' and dl['id'] in subs_es:
				li.setProperty('subs_es', '1')
				li.setProperty('subs_code', subs_es[dl['id']])
		items.append((_pov(mode='play_media', mediatype='episode', tmdb_id=tmdb_id, season=season, episode=num), li, False))
	return items
