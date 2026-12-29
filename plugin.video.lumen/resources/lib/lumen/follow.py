"""Automatic downloads: a show's next episodes are found and downloaded without anybody there.

Each show is turned on by itself (choose(): the Auto-download button of its page, or a card's menu), for
  its new episodes   those that air from then on;
  its next 1, 3, 5   as many of the next ones you haven't watched are kept on the device; watching one brings the next.

Movies you asked for (wanted.py) are looked for here too, in the same way.

The service looks every now and then what is wanted (tick()) and has one episode at a time looked for, in a plugin call of its own, as POV's code
runs there (fetch.py); how that went comes back in a Home property (DONE). What isn't there yet is looked for again later, less and
less often (WAITS). An episode that was downloaded once isn't downloaded again: when you delete it, it stays deleted.

Each show can have its episodes converted to local library too, once they are downloaded: asked when it is turned on, and a row of its own from then
on (_convert(), keep.py).

Only while Kodi is open, downloads are on and not paused, within the download hours, and not while something plays (Lumen settings >
Downloads > When and how fast). Which source: fetch.py. Where the room comes from: space.py.
"""
import json
import os
import threading
import time
from urllib.parse import urlencode

import xbmc
import xbmcgui

from lumen import config, downloads, paths, povhost, wanted as films
from lumen.lang import t
from lumen.store import save

FILE = os.path.join(paths.STATE, 'follow.json')  # {show's tmdb: {title, mode, since, at, got, tries, keep}}; keep: the library's folder its episodes go to
NOW = 'lumen.follow.now'  # Home window property: the episode that is looked for now, for the list of shows
DONE = 'lumen.follow.done'  # Home window property: {id, how, size}: how the last search went (fetch.py)
NEW, AHEAD = 0, (1, 3, 5)  # mode: only what airs from now on, or how many of the next ones
HOUR = 3600
WAITS = (1, 2, 3, 6, 6, 12, 24, 24, 24, 24, 24, 168)  # hours until an episode is looked for again
OLD_WAITS = (12, 24, 24, 168)  # one that aired long ago: what isn't there now will hardly come
OLD_AFTER = 30 * 86400
WAITING_MOST = 2  # downloads under way: no more are looked for, as a link is only good for some hours
ROUND = 10 * 60  # seconds between looks when nothing has changed
LOST = 15 * 60  # a search that never said how it went
_lock = threading.Lock()
_now = {'id': '', 'since': 0, 'thread': None, 'seen': None, 'due': 0}  # the search under way; what the last look was made from


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] follow: %s' % msg, level)


# --- what is kept --------------------------------------------------------------------------------------------------

def _load():
	try:
		with open(FILE, encoding='utf-8') as f:
			data = json.load(f)
		return data if isinstance(data, dict) else {}
	except (OSError, ValueError):
		return {}


def _change(tmdb_id, change):
	"""change(a show's entry) under the lock; None as its answer takes the show out."""
	with _lock:
		data = _load()
		one = change(dict(data.get(str(tmdb_id)) or {}))
		if one is None:
			data.pop(str(tmdb_id), None)
		else:
			data[str(tmdb_id)] = one
		os.makedirs(paths.STATE, exist_ok=True)
		save(FILE, data)


def on(tmdb_id):
	return str(tmdb_id) in _load()


def kept(tmdb_id):
	"""The folder of your library that a show's automatic downloads go to, {path, finder, deep}; None: they stay downloads."""
	return (_load().get(str(tmdb_id)) or {}).get('keep')


def count():
	return len(_load())


def publish():
	"""How many shows and movies there are, for the row of Lumen settings > Downloads > Automatic."""
	home, n, m = xbmcgui.Window(10000), count(), len(films.load())
	said = '  ·  '.join(filter(None, ('' if not n else t('1 show') if n == 1 else t('%d shows') % n, '' if not m else t('1 movie') if m == 1 else t('%d movies') % m)))
	if home.getProperty('lumen.follow.count') != said:
		home.setProperty('lumen.follow.count', said)


def _split(key):
	_, tmdb_id, season, episode = key.split(':')
	return tmdb_id, int(season), int(episode)


# --- what is wanted ------------------------------------------------------------------------------------------------

def _today():
	return time.strftime('%Y-%m-%d')


def aired(tmdb_id, data, start, today=None):
	"""(season, episode, its date) of the episodes that have aired from start on, (season, episode), in order; without specials. One season
	after the other is asked for, as far as they are used."""
	from lumen import show
	today = today or _today()
	for season in sorted(s['season_number'] for s in data.get('seasons') or [] if s.get('season_number') and s.get('episode_count')):
		if season < start[0]:
			continue
		for e in show.season_data(paths.PROFILE, tmdb_id, season).get('episodes') or []:
			at, date = (season, e['episode_number']), e.get('air_date') or ''
			if not date or date > today:
				return
			if at >= start:
				yield season, e['episode_number'], date


def last_aired(data, today=None):
	"""[season, episode] of the last one that is out: TMDb's record of a show can be a day old."""
	today = today or _today()
	for one in (data.get('next_episode_to_air'), data.get('last_episode_to_air')):
		if one and one.get('air_date') and one['air_date'] <= today:
			return [one.get('season_number') or 0, one.get('episode_number') or 0]
	return [0, 0]


def wanted(tmdb_id, one, data, jobs, own, today=None):
	"""[(key, date)] of a show's episodes that should be on the device and aren't, in the order they are watched. jobs: downloads.index(); own: library.have()."""
	from lumen import show
	watched, _ = show._history(tmdb_id)
	got, out = one.get('got') or {}, []
	if one.get('mode'):
		going_on = show._continue_entry(paths.PROFILE, tmdb_id)
		start, most = (going_on['season'], going_on['episode']) if going_on else max(watched, default=(1, 1)), one['mode']
	else:
		start, most = tuple(one.get('at') or (0, 0)), None
	for season, episode, date in aired(tmdb_id, data, start, today):
		if not most and (season, episode) == start or (season, episode) in watched:
			continue
		key = downloads.job_id('episode', tmdb_id, season, episode)
		state = (jobs.get(key) or {}).get('status')
		if not (state and state != 'failed' or key in own or key in got and state != 'failed'):  # deleted since: it stays so
			out.append((key, date))
		if most:
			most -= 1
			if not most:
				break
	return out


def _waits(date):
	try:
		old = time.time() - time.mktime(time.strptime(date, '%Y-%m-%d')) > OLD_AFTER
	except ValueError:
		old = False
	return OLD_WAITS if old else WAITS


# --- the service ---------------------------------------------------------------------------------------------------

def hindered(playing=False):
	"""Why nothing is looked for now, as said in the list of shows; '' when nothing is in the way."""
	if downloads.paused():
		return t('Downloads are paused')
	if not downloads.in_hours():
		return t('Waits for %02d:00') % downloads.hours()[0]
	if playing and not config.skin_bool(downloads.KEEP_PLAYING):
		return t('Waits until the video ends')
	if not povhost.there():
		return t('POV isn\'t installed')
	return ''


def tick(now, playing):
	"""The service, every ten seconds while downloads are on: nearly always it is done after a glance at a file's date."""
	from lumen import ahead, refresh, show
	publish()
	_hear(now)
	if _now['id']:
		if now - _now['since'] < LOST:
			return
		log('no word of %s: given up' % _now['id'], xbmc.LOGWARNING)
		_noted(_now['id'], 'error', now)
		_now['id'] = ''
		xbmcgui.Window(10000).clearProperty(NOW)
	if _now['thread'] and _now['thread'].is_alive():
		return
	stamp = []
	for path in (FILE, films.FILE):
		try:
			stamp.append(os.stat(path).st_mtime_ns)
		except OSError:
			stamp.append(None)
	if stamp == [None, None]:
		return  # no show was ever turned on, and no movie asked for
	if time.monotonic() < config.calm or hindered(playing) or ahead.finding():
		return
	seen = stamp, refresh.downloads_signature(), show.watched_count()
	if seen == _now['seen'] and now < _now['due']:
		return
	_now.update(seen=seen, due=now + ROUND, thread=threading.Thread(target=_look, args=(now,), name='lumen-follow', daemon=True))
	_now['thread'].start()


def _look(now):
	"""Has the first episode that is wanted looked for, of the show that has waited longest; the others follow, one by one."""
	try:
		found = _first(now)
	except Exception as e:  # no network, for one: the next look is in ten minutes
		return log('nothing looked for: %r' % e, xbmc.LOGWARNING)
	if not found:
		return
	if found[0].startswith('movie:'):
		what = {'media': 'movie', 'tmdb_id': found[0].partition(':')[2]}
	else:
		what = dict(zip(('tmdb_id', 'season', 'episode'), _split(found[0])))
	_now.update(id=found[0], since=now)
	home = xbmcgui.Window(10000)
	home.clearProperty(DONE)
	home.setProperty(NOW, found[0])
	log('looking for %s' % found[0])
	xbmc.executebuiltin('RunPlugin(plugin://plugin.video.lumen/?%s)' % urlencode(dict(what, action='pov_fetch', aired=found[1])))


def _first(now):
	from lumen import library, show, space
	jobs, shows = downloads.index(), _load()
	if not shows and not films.load() or sum(j['status'] in downloads.ACTIVE for j in jobs.values()) >= WAITING_MOST:
		return None
	own, best, problem = library.have(), None, None

	def look(key, date, tried, media):
		nonlocal best
		if tried.get('next', 0) > now:
			_now['due'] = min(_now['due'], tried['next'])
			return
		if tried.get('how') == 'space':
			need = space.lacking(tried.get('size') or 0, media, jobs)
			if need and space._size(space.spare(jobs)) < need:
				return  # looking for it would be for nothing
		if best is None or tried.get('n', 0) < best[2]:
			best = key, date, tried.get('n', 0)
	for key, date, tried in films.first(jobs, own):  # asked for one by one: they come first
		look(key, date, tried, 'movie')
	for tmdb_id, one in shows.items():
		try:
			some = wanted(tmdb_id, one, show.show_data(paths.PROFILE, tmdb_id), jobs, own)
		except Exception as e:
			problem = e
			continue
		tries = one.get('tries') or {}
		for key, date in some:
			look(key, date, tries.get(key) or {}, 'episode')
	if problem and not best:
		raise problem
	return best


def _hear(now):
	"""How the search under way went, when it has said so."""
	home = xbmcgui.Window(10000)
	raw = home.getProperty(DONE)
	if not raw:
		return
	home.clearProperty(DONE)
	home.clearProperty(NOW)
	try:
		said = json.loads(raw)
	except ValueError:
		return
	_now.update(id='', due=0)
	log('%s: %s' % (said.get('id'), said.get('how')))
	_noted(said['id'], said['how'], now, said.get('date') or '', said.get('size') or 0)
	if said['how'] == 'added':
		downloads.bump()


def _noted(key, how, now, date='', size=0):
	if key.startswith('movie:'):
		return films.noted(key.partition(':')[2], how, now, _waits(date), size)
	tmdb_id = _split(key)[0]

	def change(one):
		if not one:  # turned off meanwhile
			return None
		tries = one.setdefault('tries', {})
		n = tries.get(key, {}).get('n', 0) + 1
		waits = _waits(date)
		if how == 'added':
			one.setdefault('got', {})[key] = int(now)
		# a download that fails is looked for again too, later each time
		wait = 0.25 if how in ('later', 'space') else waits[min(n, len(waits)) - 1]
		tries[key] = {'n': n if how not in ('later', 'space') else n - 1, 'how': how, 'next': int(now + wait * HOUR), 'size': size}
		jobs = downloads.index()
		one['tries'] = {k: v for k, v in tries.items() if k == key or now - v['next'] < 30 * 86400 and (jobs.get(k) or {}).get('status') != 'done'}
		return one
	_change(tmdb_id, change)


# --- what the user sees --------------------------------------------------------------------------------------------

def mode_name(mode):
	return t('New episodes') if not mode else t('The next episode') if mode == 1 else t('The next %d episodes') % mode


def _code(key):
	return t('S%d E%d') % _split(key)[1:]


def _clock(at, now):
	"""When it is looked for again: '18:40', or the day when that isn't today."""
	from lumen.sources import _short_date
	there = time.localtime(at)
	return time.strftime('%H:%M', there) if there[:3] == time.localtime(now)[:3] else _short_date(time.strftime('%Y-%m-%d', there))


def line(tmdb_id, one, jobs, own):
	"""How a show is doing: 'S2 E5: no source yet, next try 18:40', 'Next episode Wed 30 Dec · S2 E6'."""
	from lumen import show
	now = time.time()
	loading = [k for k in jobs if k.startswith('episode:%s:' % tmdb_id) and jobs[k]['status'] in downloads.ACTIVE]
	if loading:
		job = jobs[loading[0]]
		more = '' if len(loading) == 1 else '  ·  ' + t('%d more') % (len(loading) - 1)
		return '%s  ·  %s%s' % (_code(loading[0]), downloads.progress_label(job), more)
	data = show.show_data(paths.PROFILE, tmdb_id, show.OLD)
	some = wanted(tmdb_id, one, data, jobs, own)
	if not some:
		coming = data.get('next_episode_to_air') or data.get('status') in ('Ended', 'Canceled')
		return ' '.join(p for p in show.airing(data) if p) if coming else t('Up to date')
	key, _ = some[0]
	looking = xbmcgui.Window(10000).getProperty(NOW)
	if looking in [k for k, _ in some]:
		return t('%s  ·  looking for a source…') % _code(looking)
	tried = (one.get('tries') or {}).get(key)
	if not tried or tried['next'] <= now:
		return '%s  ·  %s' % (_code(key), hindered(xbmc.Player().isPlayingVideo()) or t('is looked for soon'))
	said = {'none': t('no source yet'), 'limits': t('only sources above your limits'), 'space': t('not enough space'), 'nopov': t('POV can\'t be used'),
	        'added': t('the download failed')}.get(tried['how'], t('no source worked'))
	return '%s  ·  %s  ·  %s' % (_code(key), said, t('next try %s') % _clock(tried['next'], now))


def _name(tmdb_id, one=None):
	d = downloads._titles([('tv', str(tmdb_id))])['tv', str(tmdb_id)]
	return d.get('title') or (one or {}).get('title') or ''


def _off(tmdb_id):
	_change(tmdb_id, lambda one: None)
	_told(tmdb_id)


def _told(tmdb_id):
	"""The button of the show's page, or the line in a card's menu."""
	home = xbmcgui.Window(10000)
	if home.getProperty('lumen.show.id') == str(tmdb_id):
		home.setProperty('lumen.show.auto', '1' if on(tmdb_id) else '')
	publish()


def _asked(tmdb_id, title, mode):
	"""Whether a show that is turned on has its episodes converted too: (go on, the folder or None). Not asked without a folder for shows."""
	from lumen import keep
	name = '%s  ·  %s' % (title, mode_name(mode))
	while keep.has_folder('tv'):
		answer = xbmcgui.Dialog().yesnocustom(t('Auto-download'), '%s[CR]%s' % (name, t('Only download the episodes, or also make them a permanent part of your local library?')),
		                                      customlabel='', nolabel=t('Download'), yeslabel=t('Download and convert to local library'))
		if answer not in (0, 1):
			return False, None
		root = keep.always(tmdb_id, title, name) if answer else None
		if root or not answer:
			return True, root
	return True, None


def _convert(tmdb_id, title, one):
	"""The row of a show that is on: its episodes from now on are converted, or no longer. Whether that changed."""
	from lumen import keep
	root = None if one.get('keep') else keep.always(tmdb_id, title, '%s  ·  %s' % (title, mode_name(one['mode'])))
	if not root and not one.get('keep'):
		return False
	_change(tmdb_id, lambda entry: dict(entry, keep=root) if entry else None)
	log('%s (%s): %s' % (title, tmdb_id, 'converted to local library' if root else 'no longer converted'))
	xbmcgui.Dialog().notification(title or 'Lumen', t('New downloads go to your local library') if root else t('New downloads stay downloads'), xbmcgui.NOTIFICATION_INFO, 3500, False)
	return True


def choose(params):
	"""action=follow&tmdb_id=: what of a show is downloaded by itself. Whether anything was changed."""
	from lumen import library, show
	from lumen.identify import _Busy, _row, _short
	tmdb_id, dialog = params.get('tmdb_id'), xbmcgui.Dialog()
	if not tmdb_id:
		return False
	if not downloads.enabled():
		dialog.notification('Lumen', t('Downloads are off (Lumen settings > Downloads)'), xbmcgui.NOTIFICATION_WARNING, 4000)
		return False
	try:
		with _Busy():
			data = show.show_data(paths.PROFILE, tmdb_id, show.OLD)
	except Exception as e:
		log('%s not read: %s' % (tmdb_id, e), xbmc.LOGWARNING)
		dialog.notification('Lumen', t('Could not reach TMDb'), xbmcgui.NOTIFICATION_WARNING, 3000)
		return False
	one = _load().get(str(tmdb_id))
	title = _name(tmdb_id, one) or data.get('name') or ''
	over = data.get('status') in ('Ended', 'Canceled')

	def tick_(mode):
		return '✓  ' if one and one['mode'] == mode else ''

	choices = [] if over and not (one and not one['mode']) else [(NEW, _row(tick_(NEW) + t('New episodes'), t('Each one that airs from now on'), 'DefaultRecentlyAddedEpisodes.png'))]
	choices += [(n, _row(tick_(n) + mode_name(n), t('Kept ahead of what you watch'), 'DefaultTVShows.png')) for n in AHEAD]
	if one:
		jobs, own = downloads.index(), library.have()
		try:
			waiting = [k for k, _ in wanted(tmdb_id, one, data, jobs, own) if (one.get('tries') or {}).get(k)]
			state = line(tmdb_id, one, jobs, own)
		except Exception:
			waiting, state = [], ''
		if waiting:
			choices.append(('now', _row(t('Look for it now'), state, 'lumen/tile/search.png')))
		choices.append(('keep', _row(('✓  ' if one.get('keep') else '') + t('Convert to local library'),
		                             t('On: new episodes move there') if one.get('keep') else t('Off: the episodes stay downloads'), 'lumen/tile/drive.png')))
		choices.append(('off', _row(t('Turn it off'), t('What is downloaded stays'), 'lumen/tile/search_off.png')))
	at = dialog.select(_short(t('Auto-download  ·  %s') % title), [row for _, row in choices], useDetails=True)
	if at < 0:
		return False
	what = choices[at][0]
	if what == 'off':
		_off(tmdb_id)
		dialog.notification(title or 'Lumen', t('Auto-download is off'), xbmcgui.NOTIFICATION_INFO, 3000, False)
		return True
	if what == 'now':
		def again(entry):
			for tried in (entry.get('tries') or {}).values():
				tried['next'] = 0
			return entry or None
		_change(tmdb_id, again)
		dialog.notification(title or 'Lumen', hindered(xbmc.Player().isPlayingVideo()) or t('Looking for it…'), xbmcgui.NOTIFICATION_INFO, 3000, False)
		return True
	if what == 'keep':
		return _convert(tmdb_id, title, one)
	if one and one['mode'] == what:
		return False
	go_on, root = (True, one.get('keep')) if one else _asked(tmdb_id, title, what)
	if not go_on:
		return False

	def change(entry):
		entry.update(title=title, mode=what, since=int(time.time()), keep=root)
		if what == NEW:
			entry['at'] = last_aired(data)
		entry.setdefault('got', {})
		return entry
	_change(tmdb_id, change)
	_told(tmdb_id)
	log('%s (%s): %s' % (title, tmdb_id, mode_name(what) + (', converted to local library' if root else '')))
	head, text = show.airing(data)
	dialog.notification(title or 'Lumen', t('Auto-download: %s') % mode_name(what) if what or not data.get('next_episode_to_air') else ' '.join((head, text)),
	                    xbmcgui.NOTIFICATION_INFO, 3500, False)
	return True


def shows(params):
	"""action=follow_list: the shows that download by themselves and the movies that are looked for, and how each is doing."""
	from lumen import library
	from lumen.identify import _Busy, _row
	dialog, again = xbmcgui.Dialog(), False
	while True:
		some, movies = _load(), films.load()
		if not some and not movies:
			if not again:  # not after the last one was turned off
				dialog.ok(t('Auto-download'), t('Nothing yet.[CR]Open a show and choose Auto-download, or a collection of your library and choose to download what is missing.'))
			return
		with _Busy():
			jobs, own, rows = downloads.index(), library.have(), []
			for tmdb_id, one in some.items():
				try:
					state = line(tmdb_id, one, jobs, own)
				except Exception as e:
					log('%s: %r' % (tmdb_id, e), xbmc.LOGWARNING)
					state = t('Could not reach TMDb')
				title = _name(tmdb_id, one)
				rows.append((library.alphabetical(title), ('tv', tmdb_id), _row(title, '  ·  '.join((mode_name(one['mode']), state, *([t('to local library')] if one.get('keep') else []))), 'DefaultTVShows.png')))
			rows += [(library.alphabetical(one['title']), ('movie', tmdb_id), _row(one['title'] + ('  (%s)' % one['year'] if one.get('year') else ''), '  ·  '.join(
				(films.line(tmdb_id, one, jobs), *([t('to local library')] if one.get('keep') else []))), 'DefaultMovies.png')) for tmdb_id, one in movies.items()]
		rows.sort(key=lambda row: row[0])
		picked = dialog.select(t('Auto-download'), [row[2] for row in rows], useDetails=True)
		if picked < 0:
			return
		again = True
		media, tmdb_id = rows[picked][1]
		if media == 'movie':
			films.menu(tmdb_id)
		else:
			choose({'tmdb_id': tmdb_id})
