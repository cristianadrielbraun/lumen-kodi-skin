"""Data for the skin's show page (Custom_1150_LumenShow.xml): seasons, episodes and the Play button.

TMDb responses are cached on disk (show 1 day, season 6 hours), and a page shows older ones too while they are fetched again
(cached), so revisiting a show is instant. The lists' cards are cards.Card (pages.py hands them over).
"""
import collections
import json
import os
import sqlite3
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from lumen import cards, config, lang, nav, net, povhost, wrap
from lumen.lang import t
from lumen.sources import IMG, STILL
from lumen.store import save

SHOW_TTL = 86400
SEASON_TTL = 6 * 3600
SEASON_BUTTONS = 1400  # first season button id in Custom_1150_LumenShow.xml (tools/build_season_row.py)
MAX_SEASON_BUTTONS = 40


OLD = 30 * 86400  # seconds a copy can be shown for while it is fetched again (cached): as long as it is kept (refresh.sweep)
SETTLED = 14 * 86400  # from this long after a title's release on, what TMDb says about it hardly changes (settled)
BREATHER = 0.5  # seconds a page is left alone before what it showed an old copy of is fetched again
_fetching = {}  # {path: a lock} of what is being fetched
_behind, _paths, _renewing = collections.deque(), set(), threading.Lock()  # what _renew has to do: (path, the old copy, fetch, then)


def cached(profile, name, ttl, fetch, old=0, then=None):
	"""fetch() through a disk cache; when fetching fails, a stale copy is better than an error page. Whoever wants what is being
	fetched already (a page opened while warm.py was at it) waits for that.
	old: a page would rather have a copy of up to this many seconds now than wait: it gets that, and the service fetches it again
	afterwards; then(the old one, the new one) is called once that is on disk. Or old(copy, when it was fetched), which says how many.
	In a plugin call it waits: its Python ends with its answer."""
	safe = name.replace('|', '.')  # lang.key's 'movie_1|es-MX': Windows refuses | in a file name
	path = os.path.join(profile, 'tmdb', safe + '.json')
	if safe != name and not os.path.exists(path):
		try:  # a copy saved under the old name (Linux, Android)
			os.replace(os.path.join(profile, 'tmdb', name + '.json'), path)
		except OSError:
			pass
	stale, at = _kept(path)
	if _good(at, ttl):
		return stale
	if stale is not None and old and config.service and _good(at, old(stale, at) if callable(old) else old):
		_later(path, stale, fetch, then)
		return stale
	turn = _fetching.setdefault(path, threading.Lock())
	waited = not turn.acquire(False)
	if waited:
		turn.acquire()
	try:
		if waited:
			stale, at = _kept(path)
			if _good(at, ttl):
				return stale
		try:
			data = fetch()
		except Exception:
			if stale is not None:
				return stale
			raise
		_keep(path, data)
		return data
	finally:
		_fetching.pop(path, None)
		turn.release()


def _kept(path):
	"""(the copy on disk or None, when it was fetched)."""
	try:
		with open(path, encoding='utf-8') as f:
			return json.load(f), os.path.getmtime(path)
	except (OSError, ValueError):
		return None, 0


def _good(at, ttl):
	return time.time() - at < ttl


def _keep(path, data):
	"""Whether it is on disk now. A full disk: the page still shows, uncached."""
	try:
		os.makedirs(os.path.dirname(path), exist_ok=True)
		save(path, data)
		return True
	except OSError:
		return False


def settled(day):
	"""cached's old for a title's own page, which isn't loaded again when its record has changed: a copy from well after the title
	came out (day: the record's name for that date). Before, its people, its picture, even its name can still be missing."""
	return lambda data, at: OLD if data.get(day) and data[day] <= time.strftime('%Y-%m-%d', time.localtime(at - SETTLED)) else 0


def _later(path, *work):
	"""Have the service fetch it again, after what is waiting already."""
	with _renewing:
		if path in _paths:
			return
		_paths.add(path)
		_behind.append((path,) + work)
		if len(_paths) == 1:
			threading.Thread(target=_renew, name='lumen-renew', daemon=True).start()


def _renew():
	"""Fetch again what was shown from an old copy, one after the other. What can't be had stays as it is."""
	monitor, path, lost = xbmc.Monitor(), None, False
	monitor.waitForAbort(BREATHER)
	while not monitor.abortRequested():
		with _renewing:
			_paths.discard(path)
			if lost:  # no connection: the rest would wait for nothing, one after the other
				_paths.clear()
				_behind.clear()
			if not _behind:
				return
			path, was, fetch, then = _behind.popleft()
		lost, turn = False, _fetching.setdefault(path, threading.Lock())
		if turn.acquire(False):  # else someone who waits for it is fetching it
			try:
				data = fetch()
				if _keep(path, data) and then:
					then(was, data)
			except Exception as e:
				xbmc.log('[lumen] still the old copy of %s: %s' % (os.path.basename(path), e))
				lost = isinstance(e, OSError) and not isinstance(e, net.error.HTTPError)
			finally:
				_fetching.pop(path, None)
				turn.release()


def _fetcher():
	from lumen import refresh
	return refresh.fetcher({})


def _pov(**params):
	return povhost.url(**params)


# What you watched is in Lumen's own history (history.py) once Lumen is signed in to MDBList. For everyone else it is in POV's records,
# per its "Watched Status Provider" (0 POV, 1 Trakt, 2 MDBList), which have the same tables.
POV_DBS = ('watched.db', 'traktcache.db', 'mdblcache.db')


def _records(ask, missing):
	"""ask(connection) of that database, read only; missing when it can't be read (POV not set up yet)."""
	from lumen import history
	if history.leads():
		return history.read(ask, missing)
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


def watched_all(ids=None):
	"""{('movie', tmdb) | ('episode', tmdb, season, episode): watched epoch}; ids: of these titles only."""
	from lumen import history
	ids = None if ids is None else [str(i) for i in ids][:900]  # SQLite takes up to 999 values

	def ask(con):
		found = {}
		for kind, tmdb, season, episode, when in con.execute(
				"SELECT db_type, media_id, season, episode, last_played FROM watched_status" + (
					'' if ids is None else " WHERE db_type IN ('movie', 'episode') AND media_id IN (%s)" % ','.join('?' * len(ids))), ids or ()):
			found[history.key(kind, tmdb, season, episode)] = history.epoch(when)
		return found
	return _records(ask, {})


def watched_titles(media):
	"""{tmdb id} of the movies watched, or of the shows with an episode watched."""
	kind = 'movie' if media == 'movie' else 'episode'
	return _records(lambda con: {str(i) for i, in con.execute(
		'SELECT DISTINCT media_id FROM watched_status WHERE db_type = ?', (kind,))}, set())


def watched_count():
	"""How many records there are: it changes when something is watched, or marked."""
	return _records(lambda con: con.execute('SELECT COUNT(*) FROM watched_status').fetchone()[0], 0)


def is_watched(tmdb_id, season=None, episode=None, kodi=True):
	"""Whether you watched this movie, or this episode of a show. kodi: or Kodi's library has it so (library.py), from before Lumen."""
	if kodi:
		from lumen import library
		if library.seen('movie' if season is None else 'episode', tmdb_id, season, episode):
			return True
	if season is None:
		where, values = "db_type = 'movie' AND media_id = ?", (str(tmdb_id),)
	else:
		where, values = "db_type = 'episode' AND media_id = ? AND season = ? AND episode = ?", (str(tmdb_id), int(season), int(episode))
	return _records(lambda con: con.execute('SELECT 1 FROM watched_status WHERE %s LIMIT 1' % where, values).fetchone() is not None, False)


def _history(tmdb_id, kodi=True):
	"""({(season, episode)} watched, {(season, episode): percent} in progress) for one show. kodi: with what only Kodi's library has."""
	watched, progress = _records(lambda con: (
		{(int(s), int(e)) for s, e in con.execute(
			"SELECT season, episode FROM watched_status WHERE db_type = 'episode' AND media_id = ?", (str(tmdb_id),))},
		{(int(s), int(e)): float(p) for s, e, p in con.execute(
			"SELECT season, episode, resume_point FROM progress WHERE db_type = 'episode' AND media_id = ?", (str(tmdb_id),))}), (set(), {}))
	if kodi:
		from lumen import library
		seen, halfway = library.marks(tmdb_id)
		progress = {**{at: percent for at, percent in halfway.items() if at not in watched}, **progress}
		watched = watched | seen
	return watched, progress


def _continue_entry(profile, tmdb_id):
	"""The episode this show goes on with, when it was stopped halfway or TV Continue Watching has it, as in that row; else None."""
	from lumen import history, library
	at = next(((season, number, percent) for _, _, season, number, percent, _ in library.elsewhere('tv', tmdb_id)), None)  # last played in Kodi alone
	if not at:
		if not history.leads():
			return _row_entry(profile, tmdb_id)
		at = history.going_on(tmdb_id)
	return at and {'season': at[0], 'episode': at[1], **({'resume': [at[2], 100]} if at[2] else {}),
	               'path': _pov(mode='play_media', mediatype='episode', tmdb_id=tmdb_id, season=at[0], episode=at[1])}


def _row_entry(profile, tmdb_id):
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


def show_data(profile, tmdb_id, old=0):
	"""TMDb's record of a show. old: cached's; the page is loaded again if what it shows of the record has changed."""
	return cached(profile, 'show_%s' % tmdb_id, SHOW_TTL, lambda: _fetcher().tmdb('/tv/%s' % tmdb_id, language='en-US'), old,
	              lambda was, now: _seen_seasons(was) != _seen_seasons(now) and _again(tmdb_id))


def kept_data(profile, tmdb_id):
	"""The same as it is on disk, however old, or None."""
	return _kept(os.path.join(profile, 'tmdb', 'show_%s.json' % tmdb_id))[0]


def _seen_seasons(data):
	"""What the page shows of a show's record: not its votes, which change every day."""
	episode = lambda e: [(e or {}).get(k) for k in ('season_number', 'episode_number', 'air_date')]
	return ([(s.get('season_number'), s.get('episode_count')) for s in data.get('seasons') or []], data.get('status'),
	        episode(data.get('last_episode_to_air')), episode(data.get('next_episode_to_air')))


def _seen_episodes(data):
	"""The same of a season's."""
	return [[e.get(k) for k in ('episode_number', 'name', 'overview', 'air_date', 'runtime', 'still_path')] for e in data.get('episodes') or []]


def _again(tmdb_id, season=None):
	"""The show's page loads its seasons, episodes and Play button again, if it is still about that show (and shows that season)."""
	home = xbmcgui.Window(10000)
	if home.getProperty('lumen.show.id') == str(tmdb_id) and season in (None, home.getProperty('lumen.show.season')):
		home.setProperty('lumen.show.rev', str(int(time.time())))
		nav.peek()


def next_up(profile, tmdb_id, data=None):
	"""The episode a show's Play offers: the one it goes on with (_continue_entry), else the episode after the
	last one watched, else the very first episode. {label, path, season, episode, pov (POV plays it: its sources can
	be checked ahead), own (where you have its file, which plays instead: cardmenu.has_own), entry, following}, or None for a show
	without episodes."""
	from lumen import cardmenu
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
	        'pov': povhost.searches(path), 'own': cardmenu.has_own('episode', tmdb_id, season, episode), 'entry': entry, 'following': following, 'watched': watched}


def seasons(profile, tmdb_id):
	"""The show page's seasons, and the episode its Play offers when POV plays it (season, episode), else None. Also sets
	lumen.show.next_label / next_path / next_own (Play), seasons, have, air_head / air_text, inlist, auto, season (the one selected) and season_btn
	on the Home window; the scores as soon as they are in."""
	from lumen import browse, follow, library, mylist, scores, trailers
	arriving, trailer = scores.start(profile, 'tv', tmdb_id), trailers.start(profile, 'tv', tmdb_id)
	coming = _continue_entry(profile, tmdb_id) or _row_entry(profile, tmdb_id)  # an old record will do if it has the season of the episode to continue with
	data = show_data(profile, tmdb_id, lambda data, at: OLD if not coming or any(
		s.get('season_number') == coming.get('season') for s in data.get('seasons') or []) else 0)
	numbered = [s for s in data.get('seasons') or [] if s.get('season_number')]
	specials = [s for s in data.get('seasons') or [] if s.get('season_number') == 0]
	up = next_up(profile, tmdb_id, data) or {}  # the Play button
	entry, following = up.get('entry'), up.get('following')
	watched = up['watched'] if up else _history(tmdb_id)[0]
	head, text = airing(data)
	values = {'seasons': t('1 Season') if len(numbered) == 1 else t('%d Seasons') % len(numbered), 'air_head': head, 'air_text': text,
	          'inlist': '1' if mylist.contains('tv', tmdb_id) else '', 'auto': '1' if follow.on(tmdb_id) else '', 'have': browse.yours_of(tmdb_id, data), 'local': '1' if library.has_show(tmdb_id) else '', **library.late('tv', tmdb_id)}
	if up:
		values.update(next_label=up['label'], next_path=up['path'], next_own=up['own'])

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
	trailers.wait(trailer)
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


def season_data(profile, tmdb_id, season, old=0):
	"""TMDb's season record (episodes with names, plots, stills), cached; in Kodi's language (lang.py), with the
	English names / plots where TMDb has no translation. old: as show_data's."""
	def fetch():
		english = _fetcher().tmdb('/tv/%s/season/%s' % (tmdb_id, season), language='en-US')
		if not lang.spanish():
			return english
		return lang.merge_episodes(_fetcher().tmdb('/tv/%s/season/%s' % (tmdb_id, season), language=lang.code()), english)
	return cached(profile, lang.key('season_%s_%s' % (tmdb_id, season)), SEASON_TTL, fetch, old,
	              lambda was, now: _seen_episodes(was) != _seen_episodes(now) and _again(tmdb_id, str(season)))


def episodes(profile, tmdb_id, season):
	if season == '':
		return []
	entry = _continue_entry(profile, tmdb_id) or _row_entry(profile, tmdb_id) or {}
	asked = {nav.wanted(tmdb_id, season), str(entry.get('episode')) if str(entry.get('season')) == str(season) else ''} - {''}
	try:  # an old list will do, unless the episode the page is about has come out since
		data = season_data(profile, tmdb_id, season, lambda data, at: OLD if asked <= {
			str(e.get('episode_number')) for e in data.get('episodes') or []} else 0)
	except net.error.HTTPError as e:
		if e.code != 404:
			raise
		return []  # a season number this show does not have (e.g. left over from the previous show)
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
		elif entry.get('resume') and entry.get('season') == number and entry.get('episode') == num and entry['resume'][1]:
			resume = entry['resume']
		if hide:
			still = blurred.get(e.get('still_path'), '')
		else:
			still = IMG + STILL + e['still_path'] if e.get('still_path') else ''
		job_id = downloads.job_id('episode', tmdb_id, season, num)
		(state, chip), local = look.badge(job_id) or ('', ''), job_id in look.own
		name = e.get('name') or ''
		items.append(cards.Card('%d. %s' % (num, name or t('Episode %d') % num), _pov(
			mode='play_media', mediatype='episode', tmdb_id=tmdb_id, season=season, episode=num), {
			'dbtype': 'episode', 'tmdb_id': tmdb_id, 'season': season, 'episode': num, 'title': name,
			'label2': t('Airs %s') % lang.date(air) if air > today else t('%d min') % runtime if runtime else '',
			'plot': '' if hide else wrap.lines(look.plot(e.get('overview'), '' if seen else 'episode')), 'premiered': lang.kodi_date(air),
			'mins': runtime, 'rating': '%.1f' % e['vote_average'] if e.get('vote_average') else '', 'thumb': still, 'fanart': still,
			'watched': '1' if seen else '', 'percent': cards.percent(resume) or '', 'spoiler': '1' if hide else '',  # the skin says why there is no plot
			'download': state, 'mark': state or ('local' if local else ''), 'subs_es': '1' if chip else '', 'subs_code': chip,
			'local': '1' if local else '', 'place': str(len(items))}, {
			'mediatype': 'episode', 'meta': dict(media='tv', title='', status='', year=0, plot='' if hide else e.get('overview') or '', genres=[],
			                                     premiered=air, rating=round(float(e.get('vote_average') or 0), 1), votes=int(e.get('vote_count') or 0),
			                                     duration=runtime * 60, tmdb_id=''),
			'episode_title': name, 'season': number, 'episode': num, 'resume': resume, 'watched': seen}))
	return items
