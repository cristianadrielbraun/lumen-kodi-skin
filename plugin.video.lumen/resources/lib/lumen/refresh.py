"""Fetches Home's rows (widgets/) and publishes them for the skin (rowfiles.py). In the service: on a schedule, and after the user
edits rows or watches something."""
import collections
import json
import os
import threading
import time
from urllib.error import HTTPError

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from lumen import account, bar, config, paths, pictures, sources
from lumen.sources import Fetcher, RateLimited
from lumen.store import Store

ADDON_ID = 'plugin.video.lumen'
PROFILE = xbmcvfs.translatePath('special://profile/addon_data/%s/' % ADDON_ID)
sources.RATE_FILE = os.path.join(PROFILE, 'mdblist_quota.json')
_fetching = collections.defaultdict(threading.Lock)  # row key: held while the row is fetched. The scheduled refreshes and what the
_checked = threading.Lock()                          # user does are threads of the service: only the same row waits for the other
FAILED = set()  # rows that could not be fetched the last time


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] %s' % msg, level)


def store():
	return Store(PROFILE)


def rows(local=None):
	return config.load(PROFILE, xbmcaddon.Addon(ADDON_ID).getAddonInfo('path'), local)


def widgets():
	"""{key: spec} for every configured row."""
	return config.flat(rows())


def every_widget():
	"""widgets(), and the rows Home has when it is switched between everything and only what you have: those are kept."""
	return {**config.flat(rows(False)), **config.flat(rows(True))}


def downloads_signature():
	"""Short fingerprint of every download's id and state, and of which have subtitles (the cards' badges)."""
	import zlib
	try:
		with open(os.path.join(paths.DL, 'status.json')) as f:
			jobs = json.load(f).get('jobs', [])
	except (OSError, ValueError):
		return 0
	from lumen import keep, subs
	es, kept = subs.with_subtitles(), keep.waiting()
	return zlib.crc32(','.join(sorted('%s=%s%s%s' % (j.get('id'), j.get('status'), '+' + es[j['id']] if j.get('id') in es else '', '>' if j.get('id') in kept else '')
	                                  for j in jobs)).encode()) % 100000


def publish():
	"""Show the rows on Home as they are configured and stored now (rowfiles.py): only what changed is written, and Kodi loads
	just those rows again."""
	from lumen import rowfiles
	rowfiles.publish(rows(), store())
	publish_none()
	from lumen import music
	if music.on():
		music.publish()


NONE_YET = {'movie': 'You have no movies yet. Add their folder in Lumen settings > Home > Library, or set Show on Home to Everything.',
            'tv': 'You have no shows yet. Add their folder in Lumen settings > Home > Library, or set Show on Home to Everything.'}


def publish_none():
	"""Home properties lumen.none.movie and lumen.none.tv: what a page says that is to show only what you have, when that is nothing."""
	from lumen import lang, mine
	home, local = xbmcgui.Window(10000), config.local_only()
	for media, text in NONE_YET.items():
		said = lang.t(text) if local and not mine.titles(media) else ''
		if home.getProperty('lumen.none.' + media) != said:
			home.setProperty('lumen.none.' + media, said)


def add_glass():
	"""Back to regular mode: make the blurred glass for rows that were refreshed in lite mode (no network
	for rows that already have it)."""
	s = store()
	for key in widgets():
		data = s.read_widget(key)
		items = [i for i in (data or {}).get('items') or [] if i.get('art') and i.get('kind') != 'tile']
		if not items:
			continue
		before = [dict(i['art']) for i in items]
		bar.attach(items, os.path.join(PROFILE, 'bar'), log)
		if [i['art'] for i in items] != before:
			data['updated'] = int(time.time())
			s.write_widget(key, data)


def prune():
	"""Delete widget files of rows that are no longer configured."""
	keep = set(every_widget())
	folder = os.path.join(PROFILE, 'widgets')
	for name in os.listdir(folder) if os.path.isdir(folder) else []:
		if name.endswith('.json') and name[:-5] not in keep:
			os.remove(os.path.join(folder, name))


CACHE_KEEP = 30 * 86400  # seconds without use (or renewal) after which something fetched is deleted


def sweep():
	"""Delete what was fetched for titles nobody opened for a month: the pages' answers from TMDb (tmdb/, show.cached), the
	titles' details (metadb.py), and the blurred slices of titles no longer in a row (bar/). The service, once a day."""
	s, before = store(), time.time() - CACHE_KEEP
	s.meta(log).prune()
	used = {os.path.basename((i.get('art') or {}).get('bar') or '') for key in every_widget() for i in (s.read_widget(key) or {}).get('items') or []}
	gone = 0
	for folder, keep in (('tmdb', ()), ('bar', used)):
		try:
			entries = list(os.scandir(os.path.join(PROFILE, folder)))
		except OSError:
			continue
		for e in entries:
			try:
				if e.name not in keep and e.is_file() and e.stat().st_mtime < before:
					os.remove(e.path)
					gone += 1
			except OSError:
				pass
	if gone:
		log('%d old files deleted' % gone)


TMDB_KEY = os.path.join(PROFILE, 'tmdb.json')  # your own TMDb key (Lumen settings > General > Metadata > TMDb key), optional


def own_tmdb_key():
	try:
		with open(TMDB_KEY, encoding='utf-8') as f:
			return (json.load(f).get('key') or '').strip()
	except (OSError, ValueError):
		return ''


def set_own_tmdb_key(key):
	"""Save your own TMDb key (readable only by Kodi's user), or remove it (key empty): back to POV's shared one."""
	if not key:
		try:
			os.remove(TMDB_KEY)
		except OSError:
			pass
		return
	os.makedirs(PROFILE, exist_ok=True)
	with open(TMDB_KEY + '.tmp', 'w', encoding='utf-8') as f:
		json.dump({'key': key}, f)
	os.chmod(TMDB_KEY + '.tmp', 0o600)
	os.replace(TMDB_KEY + '.tmp', TMDB_KEY)


def tokens():
	"""What to ask MDBList and TMDb with. MDBList: Lumen's sign-in (account.py). TMDb: your own key when you set one, else POV's shared
	read token."""
	return account.token(), own_tmdb_key() or config.pov_setting('tmdb_read_token')


def fetcher(meta=None, reserve=sources.RESERVE_USER):
	from lumen import history
	mdb, tmdb = tokens()
	return Fetcher(mdb, tmdb, meta if meta is not None else store().meta(log), log, reserve, history)


def build(f, spec):
	source, media = spec['source'], spec['media']
	if source == 'mdblist':
		return f.mdblist_widget(spec['list_id'], media)
	if source == 'continue':
		return f.continue_widget(media)
	if source == 'watchlist':
		return f.watchlist_widget(media)
	if source == 'because':
		return f.because_widget(media, int(spec.get('n') or 1))
	if source == 'saga':
		return f.saga_widget()
	if source == 'airing':
		return f.airing_widget(spec.get('mode') or 'new')
	if source == 'top10':
		return f.top10_widget(media)
	if source == 'discover':
		return f.discover_widget(media, spec.get('params') or {})
	if source == 'tmdb':
		from lumen import tmdbrows
		return tmdbrows.widget(f, spec, sources.LIST_LIMIT)
	if source == 'genres':
		return f.genres_widget(media)
	if source == 'library':
		from lumen import library, mine
		if spec['mode'] == 'filter':
			return mine.row(f, spec)
		return library.row(f, spec['key'], media, spec['mode'])
	raise ValueError('unknown source %s' % source)


def more_path(spec, more):
	"""Where the row's 'See all' card goes, if it has one."""
	from urllib.parse import urlencode
	if spec['source'] == 'mdblist' and spec.get('list_id'):
		return 'plugin://plugin.video.lumen/?' + urlencode({'action': 'list', 'list_id': spec['list_id'], 'media': spec['media']})
	if spec['source'] == 'discover':
		return 'plugin://plugin.video.lumen/?' + urlencode(dict({'action': 'discover', 'media': spec['media'], 'title': spec['title']}, **(spec.get('params') or {})))
	if spec['source'] == 'tmdb':
		return 'plugin://plugin.video.lumen/?' + urlencode({'action': 'discover', 'media': spec['media'], 'title': spec['title'], 'what': spec['what'], 'sort': spec['sort']})
	if spec['source'] == 'library':
		from lumen import library, mine
		if spec['mode'] == 'filter':
			return mine.path(spec)
		return library.path(spec['mode'], spec['media'], spec['title'])
	return ''


TMDB_ONLY = ('top10', 'discover', 'tmdb', 'genres', 'library')  # rows that need no MDBList account
SETUP = 'lumen.setup'  # Home property: what the home page asks the user to do (empty: nothing)
NO_MDBLIST = "Most of Lumen's rows come from your MDBList account. To see them, sign in from Lumen settings > Home > MDBList account."
STOPPED = 'Your rows have stopped updating. To update them again, sign in to MDBList in Lumen settings > Home > MDBList account.'
MDBLIST = 'lumen.mdblist'  # Home property: in (signed in to MDBList), out; empty until known (Lumen settings > Home)
MDBLIST_USER = 'lumen.mdblist.user'  # Home property: who is


def publish_account(token):
	"""Whether Lumen is signed in to MDBList, and as whom: for Lumen settings > Home, and Home when it isn't."""
	from lumen import lang
	home = xbmcgui.Window(10000)
	if config.service and account.ended():
		xbmcgui.Dialog().notification(lang.t('Your MDBList sign-in ended'), lang.t('Sign in again in Lumen settings > Home'), xbmcgui.NOTIFICATION_WARNING, 8000)
	if token or config.local_only():  # the rows of what you have need none
		home.setProperty(SETUP, '')
	else:  # rows from an account all the same: Lumen's sign-in ended, or it is from when it used POV's
		s = store()
		own = keys_for('continue')  # of Kodi's library, it needs no account
		home.setProperty(SETUP, lang.t(STOPPED if any(s.stamp(key) for key in account_keys() if key not in own) else NO_MDBLIST))
	home.setProperty(MDBLIST_USER, account.name() if token else '')
	home.setProperty(MDBLIST, 'in' if token else 'out')


QUOTA, QUOTA_RESET = 'lumen.mdblist.quota', 'lumen.mdblist.reset'  # Home properties: Lumen settings > Home > MDBList usage
QUOTA_FRESH = 10 * 60  # older than this, opening Lumen settings asks MDBList again (one call)


def publish_quota():
	"""Today's MDBList calls (all the account's: other apps and POV count too) as of MDBList's last answer to
	Lumen, from its rate-limit headers (sources.rate_state), for the settings row: '16 of 1,000 calls today', and when the
	quota starts again."""
	from lumen import lang
	state, home = sources.rate_state(), xbmcgui.Window(10000)
	limit, remaining = state.get('limit'), state.get('remaining')
	if not limit or remaining is None:
		home.clearProperty(QUOTA)
		home.clearProperty(QUOTA_RESET)
		return
	number = lambda n: ('{:,}'.format(n)).replace(',', '.' if lang.ui_chain() else ',')
	home.setProperty(QUOTA, lang.t('%s of %s calls today') % (number(max(limit - remaining, 0)), number(limit)))
	home.setProperty(QUOTA_RESET, lang.t('It starts again at %s.') % time.strftime('%H:%M', time.localtime(state['reset'])))


QUOTA_TOLD = 'lumen.mdblist.told'  # Home: the quota period already told about (once a day)


def quota_out():
	"""The quota state when no more than the last calls are left, those kept for what you watch (history.py's outbox): Lumen asks
	MDBList nothing else today. Else None."""
	state = sources.rate_state()
	remaining = state.get('remaining')
	return state if remaining is not None and remaining <= sources.RESERVE_USER else None


def told_quota():
	"""The user has just been told why (a button they pressed): the service does not repeat it."""
	state = quota_out()
	if state:
		xbmcgui.Window(10000).setProperty(QUOTA_TOLD, str(state['reset']))


def tell_quota(playing):
	"""The service, every tick: once a day, a notification when the day's MDBList calls have run out, wherever the user
	is (rows stop updating until the reset). Not over a video: it waits until playback stops."""
	state = quota_out()
	if not state or playing or xbmcgui.Window(10000).getProperty(QUOTA_TOLD) == str(state['reset']):
		return
	told_quota()
	from lumen import lang
	at, left = time.strftime('%H:%M', time.localtime(state['reset'])), state['remaining']
	text = lang.t('Only %s MDBList calls left, kept for what you watch.') % left if left else lang.t('No MDBList calls left today.')
	xbmcgui.Dialog().notification(lang.t('Lists paused until %s') % at, text, xbmcgui.NOTIFICATION_WARNING, 8000)


def check_quota(force=False):
	"""Bring the usage up to date: unless MDBList answered Lumen in the last QUOTA_FRESH seconds (or force), one small
	call (the first item of the watchlist) for its headers. Not signed in: nothing to show."""
	token = tokens()[0]
	if not token:
		publish_quota()
		return
	state = sources.rate_state()
	if force or state.get('remaining') is None or time.time() - state.get('at', 0) > QUOTA_FRESH:
		try:
			sources.mdblist_call(token, '/watchlist/items?limit=1')
		except Exception as e:  # used up, offline: show what is known
			log('MDBList usage check: %s' % e, xbmc.LOGINFO)
	publish_quota()


REFRESHED = 'lumen.refreshed'  # Home property: how long ago the lists were asked for, beside the gear menu's Refresh lists now


def ago(seconds):
	"""'20 min ago', for how long ago something was."""
	from lumen.lang import t
	minutes = int(seconds // 60)
	if minutes < 1:
		return t('Just now')
	if minutes < 60:
		return t('%d min ago') % minutes
	if minutes < 24 * 60:
		return t('%d h ago') % (minutes // 60)
	days = minutes // (24 * 60)
	return t('1 day ago') if days == 1 else t('%d days ago') % days


def publish_refreshed():
	"""When the lists were last asked for: the latest of the rows that don't follow what you watch (those are, after every video),
	or of any when there are no others. The service, every tick; nothing when no row was ever fetched."""
	checked, spec = store().read_checked(), widgets()
	lists = [checked[k] for k, v in spec.items() if v['source'] not in config.PERSONAL and checked.get(k)] or \
		[checked[k] for k in spec if checked.get(k)]
	text, home = ago(max(0, time.time() - max(lists))) if lists else '', xbmcgui.Window(10000)
	if home.getProperty(REFRESHED) != text:
		home.setProperty(REFRESHED, text)


def refresh(keys=None, reserve=sources.RESERVE_USER, max_age=0):
	"""_refresh, then the MDBList usage it leaves (Lumen settings > Home) is published, and when this was."""
	try:
		return _refresh(keys, reserve, max_age)
	finally:
		publish_quota()
		publish_refreshed()


def _refresh(keys=None, reserve=sources.RESERVE_USER, max_age=0):
	"""Refresh the given widgets (default: all). Skips those checked less than max_age seconds ago (a Kodi
	restart does not refetch everything). Returns changed keys, or None if MDBList is unavailable (the rows that
	need only TMDb are refreshed anyway, and those that follow what you watch once Lumen has that; the home page says how to
	sign in). Raises RateLimited when the
	MDBList quota does not allow it (after saving what was done)."""
	s, defs, f = store(), widgets(), fetcher(None, reserve)
	publish_account(f.mdblist_token)
	todo = list(defs) if keys is None else keys
	if not f.mdblist_token:
		from lumen import library
		can = TMDB_ONLY + (config.PERSONAL if f.mine.on() else ('continue',) if library.have() else ())  # what was started in Kodi's library
		todo = [k for k in todo if (defs.get(k) or {}).get('source') in can]
	changed, limited, lost = [], None, 0
	monitor = xbmc.Monitor()
	lite = config.lite()
	for n, key in enumerate(todo):
		if monitor.abortRequested():
			break  # Kodi is shutting down: stop now instead of being killed mid-request (crash-prone)
		spec = defs.get(key)
		if not spec:
			FAILED.discard(key)
			continue
		if limited and spec['source'] not in TMDB_ONLY:
			continue  # it would be refused too
		with _fetching[key]:
			if time.time() - s.read_checked().get(key, 0) < max_age:
				continue
			try:
				new, first = _fetch(f, s, key, spec, lite)
			except RateLimited as e:
				limited = e
				continue
			except Exception as e:
				log('%s failed: %s' % (key, e), xbmc.LOGWARNING)
				FAILED.add(key)
				lost = lost + 1 if isinstance(e, OSError) and not isinstance(e, HTTPError) else 0
				if lost == 3:  # no connection: the rest would wait for nothing, one after the other
					FAILED.update(todo[n:])
					break
				continue
			finally:
				f.meta.save()  # row by row: nothing is lost when Kodi closes meanwhile
				f.meta.known.clear()  # the service lives long: not every row's titles in memory at once
			FAILED.discard(key)
			lost = 0
			with _checked:
				s.write_checked(dict(s.read_checked(), **{key: int(time.time())}))
		if new:
			changed.append(key)
			if first:  # Lumen's first start: Home shows its rows as they come
				publish()
	if changed:
		publish()
	if limited:
		raise limited
	return changed if f.mdblist_token or config.local_only() else None


def _fetch(f, s, key, spec, lite):
	"""Fetch a row and keep it: whether it changed, and whether it is there for the first time."""
	started = time.time()
	f.row_title = None
	items = build(f, spec)
	if not lite:  # the blur is the costliest part of a refresh; lite mode shows plain glass
		bar.attach([i for i in items if i.get('kind') != 'tile'], os.path.join(PROFILE, 'bar'), log)
	old = s.read_widget(key)
	more = bool(f.more.get(spec.get('list_id') or key)) or spec['source'] == 'discover'
	title = f.row_title or spec['title']
	new = not old or old.get('items') != items or old.get('more') != more or old.get('title') != title
	if new:
		s.write_widget(key, {'title': title, 'media': spec['media'], 'list_id': spec.get('list_id'), 'more': more,
		                     'more_path': more_path(spec, more), 'updated': int(time.time()), 'items': items})
		pictures.row(items, (old or {}).get('items') or [])
	log('%s: %d items in %.1fs' % (key, len(items), time.time() - started))
	return new, not old


def keys_for(source):
	return [k for k, v in widgets().items() if v['source'] == source]


def own_keys():
	"""The rows of what you have, filtered: they go by the titles' details, and have the downloads too (mine.row())."""
	return [k for k, v in widgets().items() if v['source'] == 'library' and v['mode'] == 'filter']


def account_keys():
	"""Rows that come from the MDBList account: what is left of them when nobody is signed in is out of date."""
	return [k for k, v in every_widget().items() if v['source'] not in TMDB_ONLY]


def forget_account():
	"""Signed out: the rows of whoever that was go from Home."""
	s, keys = store(), account_keys()
	for key in keys:
		with _fetching[key]:
			s.drop_widget(key)
	with _checked:
		s.write_checked({k: at for k, at in s.read_checked().items() if k not in keys})
	publish()


def personal_keys():
	"""Rows that follow what you watch: refreshed hourly and right after playback, not with the lists."""
	return [k for k, v in widgets().items() if v['source'] in config.PERSONAL]
