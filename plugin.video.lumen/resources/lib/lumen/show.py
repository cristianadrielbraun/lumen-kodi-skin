"""Data for the skin's show page (Custom_1150_LumenShow.xml): seasons, episodes and the Play button.

TMDb responses are cached on disk (show 1 day, season 6 hours) so revisiting a show is instant. The lists' cards are cards.Card
(pages.py hands them over).
"""
import json
import os
import sqlite3
import threading
import time
from urllib.parse import urlencode

import xbmcgui
import xbmcvfs

from lumen import cards, config, lang, net, wrap
from lumen.lang import t
from lumen.sources import IMG, STILL
from lumen.store import save

SHOW_TTL = 86400
SEASON_TTL = 6 * 3600
SEASON_BUTTONS = 1400  # first season button id in Custom_1150_LumenShow.xml (tools/build_season_row.py)
MAX_SEASON_BUTTONS = 40


_fetching = {}  # {path: a lock} of what is being fetched


def cached(profile, name, ttl, fetch):
	"""fetch() through a disk cache; when fetching fails, a stale copy is better than an error page. Whoever wants what is being
	fetched already (a page opened while warm.py was at it) waits for that."""
	safe = name.replace('|', '.')  # lang.key's 'movie_1|es-MX': Windows refuses | in a file name
	path = os.path.join(profile, 'tmdb', safe + '.json')
	if safe != name and not os.path.exists(path):
		try:  # a copy saved under the old name (Linux, Android)
			os.replace(os.path.join(profile, 'tmdb', name + '.json'), path)
		except OSError:
			pass
	stale, good = _kept(path, ttl)
	if good:
		return stale
	turn = _fetching.setdefault(path, threading.Lock())
	waited = not turn.acquire(False)
	if waited:
		turn.acquire()
	try:
		if waited:
			stale, good = _kept(path, ttl)
			if good:
				return stale
		try:
			data = fetch()
		except Exception:
			if stale is not None:
				return stale
			raise
		try:
			os.makedirs(os.path.dirname(path), exist_ok=True)
			save(path, data)
		except OSError:  # a full disk: the page still shows, uncached
			pass
		return data
	finally:
		_fetching.pop(path, None)
		turn.release()


def _kept(path, ttl):
	"""(the copy on disk or None, whether it is recent enough)."""
	try:
		with open(path, encoding='utf-8') as f:
			return json.load(f), time.time() - os.path.getmtime(path) < ttl
	except (OSError, ValueError):
		return None, False


def _fetcher():
	from lumen import refresh
	return refresh.fetcher({})


def _pov(**params):
	return 'plugin://plugin.video.pov/?' + urlencode(params)


# POV's local copy of the watched history, per its "Watched Status Provider" (0 POV, 1 Trakt, 2 MDBList). POV keeps it
# in sync with MDBList and writes to it as soon as playback stops, so it is both current and instant to read.
POV_DBS = ('watched.db', 'traktcache.db', 'mdblcache.db')


def _pov_records(ask, missing):
	"""ask(connection) of that database, read only; missing when it can't be read (POV not set up yet)."""
	con = None
	try:
		provider = int(config.pov_setting('watched_indicators') or 0)
		path = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.pov/' + POV_DBS[provider])
		con = sqlite3.connect('file:%s?mode=ro' % path, uri=True)
		return ask(con)
	except (RuntimeError, ValueError, IndexError, sqlite3.Error):
		return missing
	finally:
		if con:
			con.close()


def _epoch(when):
	"""'2026-12-10T20:31:00.000Z' as an epoch, 0 when it isn't one (time.strptime takes ten times as long)."""
	import calendar
	try:
		return calendar.timegm(tuple(int(when[a:b]) for a, b in ((0, 4), (5, 7), (8, 10), (11, 13), (14, 16), (17, 19))))
	except (TypeError, ValueError):
		return 0


def watched_all(ids=None):
	"""{('movie', tmdb) | ('episode', tmdb, season, episode): watched epoch} from POV's watched records
	(the same source as the show page's watched marks); ids: of these titles only."""
	ids = None if ids is None else [str(i) for i in ids][:900]  # SQLite takes up to 999 values

	def ask(con):
		found = {}
		for kind, tmdb, season, episode, when in con.execute(
				"SELECT db_type, media_id, season, episode, last_played FROM watched_status" + (
					'' if ids is None else " WHERE db_type IN ('movie', 'episode') AND media_id IN (%s)" % ','.join('?' * len(ids))), ids or ()):
			key = ('movie', str(tmdb)) if kind == 'movie' else ('episode', str(tmdb), int(season or 0), int(episode or 0))
			found[key] = _epoch(when)
		return found
	return _pov_records(ask, {})


def watched_titles(media):
	"""{tmdb id} of the movies watched, or of the shows with an episode watched."""
	kind = 'movie' if media == 'movie' else 'episode'
	return _pov_records(lambda con: {str(i) for i, in con.execute(
		'SELECT DISTINCT media_id FROM watched_status WHERE db_type = ?', (kind,))}, set())


def watched_count():
	"""How many records there are: it changes when something is watched, or marked."""
	return _pov_records(lambda con: con.execute('SELECT COUNT(*) FROM watched_status').fetchone()[0], 0)


def is_watched(tmdb_id, season=None, episode=None):
	"""Whether POV's records have this movie, or this episode of a show."""
	if season is None:
		where, values = "db_type = 'movie' AND media_id = ?", (str(tmdb_id),)
	else:
		where, values = "db_type = 'episode' AND media_id = ? AND season = ? AND episode = ?", (str(tmdb_id), int(season), int(episode))
	return _pov_records(lambda con: con.execute('SELECT 1 FROM watched_status WHERE %s LIMIT 1' % where, values).fetchone() is not None, False)


def _history(tmdb_id):
	"""({(season, episode)} watched, {(season, episode): percent} in progress) for one show."""
	return _pov_records(lambda con: (
		{(int(s), int(e)) for s, e in con.execute(
			"SELECT season, episode FROM watched_status WHERE db_type = 'episode' AND media_id = ?", (str(tmdb_id),))},
		{(int(s), int(e)): float(p) for s, e, p in con.execute(
			"SELECT season, episode, resume_point FROM progress WHERE db_type = 'episode' AND media_id = ?", (str(tmdb_id),))}), (set(), {}))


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
	"""The show page's seasons, and the episode its Play offers when POV plays it (season, episode), else None. Also sets
	lumen.show.next_label / next_path (Play), seasons, air_head / air_text, inlist, season (the one selected) and season_btn
	on the Home window; the scores as soon as they are in."""
	from lumen import mylist, scores
	arriving = scores.start(profile, 'tv', tmdb_id)
	data = show_data(profile, tmdb_id)
	numbered = [s for s in data.get('seasons') or [] if s.get('season_number')]
	specials = [s for s in data.get('seasons') or [] if s.get('season_number') == 0]
	up = next_up(profile, tmdb_id, data) or {}  # the Play button
	entry, following = up.get('entry'), up.get('following')
	watched = up['watched'] if up else _history(tmdb_id)[0]
	head, text = airing(data)
	values = {'seasons': t('1 Season') if len(numbered) == 1 else t('%d Seasons') % len(numbered), 'air_head': head, 'air_text': text,
	          'inlist': '1' if mylist.contains('tv', tmdb_id) else ''}
	if up:
		values.update(next_label=up['label'], next_path=up['path'])

	# Season row (skin: auto-width buttons, ids SEASON_BUTTONS + 3*index, +2 for a fully watched season's selected
	# look; tools/build_season_row.py).
	# Start on the season of the episode the Play button offers; keep the user's choice on reloads of the same show.
	ordered = numbered + specials
	start = entry['season'] if entry else following[0] if following else (numbered[0]['season_number'] if numbered else None)
	current = xbmcgui.Window(10000).getProperty('lumen.show.season')
	if not any(str(s['season_number']) == current for s in ordered):
		current = str(start) if start is not None else (str(ordered[0]['season_number']) if ordered else '')
		values['season'] = current

	items = []
	for index, s in enumerate(ordered):
		number, count = s['season_number'], s.get('episode_count') or 0
		complete = bool(count and sum(1 for w in watched if w[0] == number) >= count)  # every episode watched: the skin draws a check
		items.append(cards.Card(t('Season %d') % number if number else t('Specials'), '%sseason=%s' % (cards.PLUGIN, number), {
			'label2': t('1 episode') if count == 1 else t('%d episodes') % count, 'season': number, 'complete': 'true' if complete else '',
			'tmdb_id': tmdb_id}))  # tmdb_id lets the skin hide another show's seasons
		if str(number) == current:
			values['season_btn'] = str(SEASON_BUTTONS + 3 * index + (2 if complete else 0))
	if 'season' not in values and xbmcgui.Window(10000).getProperty('lumen.show.season') != current:
		values.pop('season_btn', None)  # another one was chosen meanwhile
	if not current:  # no season at all: its episodes are in, too
		values['eps_id'] = str(tmdb_id)
	publish('lumen.show', values, ('lumen.show.id', tmdb_id))
	scores.wait(arriving)
	return items, (up['season'], up['episode']) if up and up['pov'] else None


def publish(prefix, values, still):
	"""Set <prefix>.<name> on the Home window for each of values, together (each makes the screen wait a little), if the page
	is still about the title it was: still is (property, value)."""
	home = xbmcgui.Window(10000)
	if home.getProperty(still[0]) != str(still[1]):
		return
	for name, value in values.items():
		home.setProperty('%s.%s' % (prefix, name), value or '')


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
	except net.error.HTTPError as e:
		if e.code != 404:
			raise
		return []  # a season number this show does not have (e.g. left over from the previous show)
	entry = _continue_entry(profile, tmdb_id) or {}
	watched, progress = _history(tmdb_id)
	today, number = time.strftime('%Y-%m-%d'), int(season)
	from lumen import downloads, spoilers
	look = cards.Look()
	every = data.get('episodes') or []
	publish('lumen.show', downloads.season_state(tmdb_id, season, sum(1 for e in every if e.get('air_date') and e['air_date'] <= today)),
	        ('lumen.show.id', tmdb_id))
	guard = spoilers.on()  # unwatched episodes: blurred still, no plot (Lumen settings > General)
	blurred = spoilers.blurred([e['still_path'] for e in every
	                            if e.get('still_path') and (number, e.get('episode_number')) not in watched]) if guard else {}
	items = []
	for e in every:
		num, air, runtime = e.get('episode_number'), e.get('air_date') or '', e.get('runtime') or 0
		seen = (number, num) in watched
		hide = guard and not seen
		resume = None
		if seen:
			pass
		elif (number, num) in progress and runtime:
			resume = [runtime * 60 * progress[(number, num)] / 100, runtime * 60]
		elif entry.get('resume') and entry.get('season') == number and entry.get('episode') == num:
			resume = entry['resume']
		if hide:
			still = blurred.get(e.get('still_path'), '')
		else:
			still = IMG + STILL + e['still_path'] if e.get('still_path') else ''
		state, chip = look.badge(downloads.job_id('episode', tmdb_id, season, num)) or ('', '')
		name = e.get('name') or ''
		items.append(cards.Card('%d. %s' % (num, name or t('Episode %d') % num), _pov(
			mode='play_media', mediatype='episode', tmdb_id=tmdb_id, season=season, episode=num), {
			'dbtype': 'episode', 'tmdb_id': tmdb_id, 'season': season, 'episode': num, 'title': name,
			'label2': t('Airs %s') % lang.date(air) if air > today else t('%d min') % runtime if runtime else '',
			'plot': '' if hide else wrap.lines(look.plot(e.get('overview'), '' if seen else 'episode')), 'premiered': lang.kodi_date(air),
			'mins': runtime, 'rating': '%.1f' % e['vote_average'] if e.get('vote_average') else '', 'thumb': still, 'fanart': still,
			'watched': '1' if seen else '', 'percent': cards.percent(resume) or '', 'spoiler': '1' if hide else '',  # the skin says why there is no plot
			'download': state, 'subs_es': '1' if chip else '', 'subs_code': chip}, {
			'mediatype': 'episode', 'meta': dict(media='tv', title='', status='', year=0, plot='' if hide else e.get('overview') or '', genres=[],
			                                     premiered=air, rating=round(float(e.get('vote_average') or 0), 1), votes=int(e.get('vote_count') or 0),
			                                     duration=runtime * 60, tmdb_id=''),
			'episode_title': name, 'season': number, 'episode': num, 'resume': resume, 'watched': seen}))
	return items
