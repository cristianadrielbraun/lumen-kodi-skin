"""Builds widget files and publishes row slots for the skin. Runs in the service; the plugin calls it
when a file is missing or after the user edits rows."""
import json
import os
import time
import threading

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from lumen import bar, config, paths, sources
from lumen.sources import Fetcher, RateLimited
from lumen.store import Store

ADDON_ID = 'plugin.video.lumen'
PROFILE = xbmcvfs.translatePath('special://profile/addon_data/%s/' % ADDON_ID)
sources.RATE_FILE = os.path.join(PROFILE, 'mdblist_quota.json')
_lock = threading.Lock()


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] %s' % msg, level)


def store():
	return Store(PROFILE)


def rows():
	return config.load(PROFILE, xbmcaddon.Addon(ADDON_ID).getAddonInfo('path'))


def widgets():
	"""{key: spec} for every configured row."""
	return config.flat(rows())


ITEM_VERSION = 4  # bump when listitem() output changes, so Kodi reloads rows it already holds


def downloads_signature():
	"""Short fingerprint of every download's id and state, and of which have subtitles (the cards' badges)."""
	import zlib
	try:
		with open(os.path.join(paths.DL, 'status.json')) as f:
			jobs = json.load(f).get('jobs', [])
	except (OSError, ValueError):
		return 0
	from lumen import subs
	es = subs.with_subtitles()
	return zlib.crc32(','.join(sorted('%s=%s%s' % (j.get('id'), j.get('status'), '+' + es[j['id']] if j.get('id') in es else '')
	                                  for j in jobs)).encode()) % 100000


def publish():
	"""Set the skin's row-slot properties from the config and the widget files on disk. Cheap; a row's
	path only changes when its content changes ('updated' stamp), so Kodi reloads just those rows."""
	home = xbmcgui.Window(10000)
	s = store()
	all_rows = rows()
	dl = downloads_signature()  # rows reload (badges) when downloads change state
	from lumen import lang
	# a new mode / row size / language / original titles reloads every row
	language = lang.signature()
	mode = ('&lite=1' if config.lite() else '') + '&n=%s' % (config.row_limit() or '') + ('&lang=%s' % language if language != 'en-US' else '')
	for page in config.PAGES:
		page_rows = all_rows[page][:config.SLOTS]
		featured = next((n for n, r in enumerate(page_rows, 1) if r['source'] == 'top10'), None)
		if featured:  # the hero rotates through this row while the top bar has focus
			home.setProperty('lumen.%s.featured' % page, str(featured))
		else:
			home.clearProperty('lumen.%s.featured' % page)
		for n in range(1, config.SLOTS + 1):
			prefix = 'lumen.%s.%d.' % (page, n)
			if n <= len(page_rows):
				row = page_rows[n - 1]
				data = s.read_widget(row['key']) or {}
				stamp = data.get('updated', 0)
				# built-in and default row titles are translated here (lang.t); the user's own names have no entry and stay
				home.setProperty(prefix + 'title', data.get('title') if row['source'] == 'because' and data.get('title') else lang.t(row['title']))
				home.setProperty(prefix + 'path', 'plugin://plugin.video.lumen/?action=widget&key=%s&stamp=%s&v=%s&dl=%s%s' % (row['key'], stamp, ITEM_VERSION, dl, mode))
			else:
				home.clearProperty(prefix + 'title')
				home.clearProperty(prefix + 'path')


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
	keep = set(widgets())
	folder = os.path.join(PROFILE, 'widgets')
	for name in os.listdir(folder) if os.path.isdir(folder) else []:
		if name.endswith('.json') and name[:-5] not in keep:
			os.remove(os.path.join(folder, name))


TMDB_KEY = os.path.join(PROFILE, 'tmdb.json')  # your own TMDb key (Lumen settings > Metadata > TMDb key), optional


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
	"""Borrow POV's credentials. Read-only: POV owns the MDBList OAuth refresh cycle. TMDb: your own key when you set
	one, else POV's shared read token."""
	pov = xbmcaddon.Addon('plugin.video.pov')
	mdb = pov.getSetting('mdblist.token')
	expires = int(pov.getSetting('mdblist.expires') or 0)
	if expires and expires < time.time():
		log('POV MDBList token expired; waiting for POV to refresh it', xbmc.LOGWARNING)
		mdb = ''
	return mdb, own_tmdb_key() or pov.getSetting('tmdb_read_token')


def fetcher(meta=None, reserve=sources.RESERVE_USER):
	mdb, tmdb = tokens()
	return Fetcher(mdb, tmdb, meta if meta is not None else store().read_meta(), log, reserve)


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
	if source == 'genres':
		return f.genres_widget(media)
	raise ValueError('unknown source %s' % source)


def more_path(spec, more):
	"""Where the row's 'See all' card goes, if it has one."""
	from urllib.parse import urlencode
	if spec['source'] == 'mdblist' and spec.get('list_id'):
		return 'plugin://plugin.video.lumen/?' + urlencode({'action': 'list', 'list_id': spec['list_id'], 'media': spec['media']})
	if spec['source'] == 'discover':
		return 'plugin://plugin.video.lumen/?' + urlencode(dict({'action': 'discover', 'media': spec['media'], 'title': spec['title']}, **(spec.get('params') or {})))
	return ''


TMDB_ONLY = ('top10', 'discover', 'genres')  # rows that need no MDBList account
SETUP = 'lumen.setup'  # Home property: what the home page asks the user to do (empty: nothing)
NO_MDBLIST = "Most of Lumen's rows come from your MDBList account. Sign in in Lumen settings > Rows > MDBList account and they fill in."
MDBLIST = 'lumen.mdblist'  # Home property: in (POV holds an MDBList sign-in), out; empty until known (Lumen settings > Rows)


QUOTA, QUOTA_RESET = 'lumen.mdblist.quota', 'lumen.mdblist.reset'  # Home properties: Lumen settings > Rows > MDBList usage
QUOTA_FRESH = 10 * 60  # older than this, opening Lumen settings asks MDBList again (one call)


def publish_quota():
	"""Today's MDBList calls (Lumen's and POV's: the account's daily quota is shared) as of MDBList's last answer to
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
	"""The quota state when no more than the last calls Lumen leaves for what the user does (or POV) are left: Lumen
	will not ask MDBList again today. Else None."""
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
	text = lang.t('Only %s MDBList calls left, kept for POV.') % left if left else lang.t('No MDBList calls left today.')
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


def refresh(keys=None, reserve=sources.RESERVE_USER, max_age=0):
	"""_refresh, then the MDBList usage it leaves (Lumen settings > Rows) is published."""
	try:
		return _refresh(keys, reserve, max_age)
	finally:
		publish_quota()


def _refresh(keys=None, reserve=sources.RESERVE_USER, max_age=0):
	"""Refresh the given widgets (default: all). Skips those checked less than max_age seconds ago (a Kodi
	restart does not refetch everything). Returns changed keys, or None if MDBList is unavailable (the rows that
	need only TMDb are refreshed anyway, and the home page says how to sign in). Raises RateLimited when the
	MDBList quota does not allow it (after saving what was done)."""
	with _lock:
		s = store()
		defs = widgets()
		f = fetcher(s.read_meta(), reserve)
		from lumen import lang
		xbmcgui.Window(10000).setProperty(SETUP, '' if f.mdblist_token else lang.t(NO_MDBLIST))
		xbmcgui.Window(10000).setProperty(MDBLIST, 'in' if f.mdblist_token else 'out')
		todo = list(defs) if keys is None else keys
		if not f.mdblist_token:
			todo = [k for k in todo if (defs.get(k) or {}).get('source') in TMDB_ONLY]
		checked = s.read_checked()
		changed, limited = [], None
		monitor = xbmc.Monitor()
		lite = config.lite()
		for key in todo:
			if monitor.abortRequested():
				break  # Kodi is shutting down: stop now instead of being killed mid-request (crash-prone)
			spec = defs.get(key)
			if not spec or time.time() - checked.get(key, 0) < max_age:
				continue
			started = time.time()
			f.row_title = None
			try:
				items = build(f, spec)
				if not lite:  # the blur is the costliest part of a refresh; lite mode shows plain glass
					bar.attach([i for i in items if i.get('kind') != 'tile'], os.path.join(PROFILE, 'bar'), log)
			except RateLimited as e:
				limited = e
				break  # every further call would be refused too
			except Exception as e:
				log('%s failed: %s' % (key, e), xbmc.LOGWARNING)
				continue
			checked[key] = int(time.time())
			old = s.read_widget(key) or {}
			more = bool(f.more.get(spec.get('list_id'))) or spec['source'] == 'discover'
			title = f.row_title or spec['title']
			if old.get('items') != items or old.get('more') != more or old.get('title') != title:
				s.write_widget(key, {'title': title, 'media': spec['media'], 'list_id': spec.get('list_id'), 'more': more,
				                     'more_path': more_path(spec, more), 'updated': int(time.time()), 'items': items})
				changed.append(key)
			log('%s: %d items in %.1fs' % (key, len(items), time.time() - started))
		s.write_meta(f.meta)
		s.write_checked(checked)
		if changed:
			publish()
		if limited:
			raise limited
		return changed if f.mdblist_token else None


def keys_for(source):
	return [k for k, v in widgets().items() if v['source'] == source]


def personal_keys():
	"""Rows that follow what you watch: refreshed hourly and right after playback, not with the lists."""
	return [k for k, v in widgets().items() if v['source'] in config.PERSONAL]
