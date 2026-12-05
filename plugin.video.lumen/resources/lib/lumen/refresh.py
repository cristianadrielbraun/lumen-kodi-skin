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

from lumen import bar, config, sources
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


ITEM_VERSION = 2  # bump when listitem() output changes, so Kodi reloads rows it already holds


def downloads_signature():
	"""Short fingerprint of every download's id and state, and of which have Spanish subtitles (the cards' badges)."""
	import zlib
	try:
		with open('/storage/.lumen/dl/status.json') as f:
			jobs = json.load(f).get('jobs', [])
	except (OSError, ValueError):
		return 0
	from lumen import subs
	es = subs.with_spanish()
	return zlib.crc32(','.join(sorted('%s=%s%s' % (j.get('id'), j.get('status'), '+es' if j.get('id') in es else '')
	                                  for j in jobs)).encode()) % 100000


def publish():
	"""Set the skin's row-slot properties from the config and the widget files on disk. Cheap; a row's
	path only changes when its content changes ('updated' stamp), so Kodi reloads just those rows."""
	home = xbmcgui.Window(10000)
	s = store()
	all_rows = rows()
	dl = downloads_signature()  # rows reload (badges) when downloads change state
	for page in config.PAGES:
		page_rows = all_rows[page][:config.SLOTS]
		for n in range(1, config.SLOTS + 1):
			prefix = 'lumen.%s.%d.' % (page, n)
			if n <= len(page_rows):
				row = page_rows[n - 1]
				stamp = (s.read_widget(row['key']) or {}).get('updated', 0)
				home.setProperty(prefix + 'title', row['title'])
				home.setProperty(prefix + 'path', 'plugin://plugin.video.lumen/?action=widget&key=%s&stamp=%s&v=%s&dl=%s' % (row['key'], stamp, ITEM_VERSION, dl))
			else:
				home.clearProperty(prefix + 'title')
				home.clearProperty(prefix + 'path')


def prune():
	"""Delete widget files of rows that are no longer configured."""
	keep = set(widgets())
	folder = os.path.join(PROFILE, 'widgets')
	for name in os.listdir(folder) if os.path.isdir(folder) else []:
		if name.endswith('.json') and name[:-5] not in keep:
			os.remove(os.path.join(folder, name))


def tokens():
	"""Borrow POV's credentials. Read-only: POV owns the MDBList OAuth refresh cycle."""
	pov = xbmcaddon.Addon('plugin.video.pov')
	mdb = pov.getSetting('mdblist.token')
	expires = int(pov.getSetting('mdblist.expires') or 0)
	if expires and expires < time.time():
		log('POV MDBList token expired; waiting for POV to refresh it', xbmc.LOGWARNING)
		mdb = ''
	return mdb, pov.getSetting('tmdb_read_token')


def fetcher(meta=None, reserve=sources.RESERVE_USER):
	mdb, tmdb = tokens()
	return Fetcher(mdb, tmdb, meta if meta is not None else store().read_meta(), log, reserve)


def build(f, spec):
	if spec['source'] == 'mdblist':
		return f.mdblist_widget(spec['list_id'], spec['media'])
	if spec['source'] == 'continue':
		return f.continue_widget(spec['media'])
	raise ValueError('unknown source %s' % spec['source'])


def refresh(keys=None, reserve=sources.RESERVE_USER, max_age=0):
	"""Refresh the given widgets (default: all). Skips those checked less than max_age seconds ago (a Kodi
	restart does not refetch everything). Returns changed keys, or None if MDBList is unavailable. Raises
	RateLimited when the MDBList quota does not allow it (after saving what was done)."""
	with _lock:
		s = store()
		defs = widgets()
		f = fetcher(s.read_meta(), reserve)
		if not f.mdblist_token:
			return None
		checked = s.read_checked()
		changed, limited = [], None
		monitor = xbmc.Monitor()
		for key in keys or list(defs):
			if monitor.abortRequested():
				break  # Kodi is shutting down: stop now instead of being killed mid-request (crash-prone)
			spec = defs.get(key)
			if not spec or time.time() - checked.get(key, 0) < max_age:
				continue
			started = time.time()
			try:
				items = build(f, spec)
				bar.attach(items, os.path.join(PROFILE, 'bar'), log)
			except RateLimited as e:
				limited = e
				break  # every further call would be refused too
			except Exception as e:
				log('%s failed: %s' % (key, e), xbmc.LOGWARNING)
				continue
			checked[key] = int(time.time())
			old = s.read_widget(key) or {}
			more = bool(f.more.get(spec.get('list_id')))
			if old.get('items') != items or old.get('more') != more:
				s.write_widget(key, {'title': spec['title'], 'media': spec['media'], 'list_id': spec.get('list_id'), 'more': more,
				                     'updated': int(time.time()), 'items': items})
				changed.append(key)
			log('%s: %d items in %.1fs' % (key, len(items), time.time() - started))
		s.write_meta(f.meta)
		s.write_checked(checked)
		if changed:
			publish()
		if limited:
			raise limited
		return changed


def keys_for(source):
	return [k for k, v in widgets().items() if v['source'] == source]
