"""POV's search and playback, run by Lumen: plays that start in Lumen load POV's code in a process of Lumen's own and take over
where it matters, in memory. Nothing of POV's is changed on disk, so a POV update has nothing to undo.

POV finds the sources (its scrapers, its debrid services with the accounts signed in there), sorts and filters them, gets the
links and plays. Lumen steps in at a few names of POV's (HOOKS):

  open_window     POV opens its results window: Lumen's source list opens instead (sourcelist.run).
  Sources         play_file: a source picked with Window(Home).Property(lumen.dl.mode) set is downloaded, not played.
                  play_source: a search out of sight is over (ahead.py, Up Next): its list is kept, its top sources checked; or fetch.py
                  takes it from there, for the automatic downloads.
                  get_sources: Play takes the list such a search found, or waits for it.
  POVPlayer       check_bookmarks: a title Lumen switched sources of starts where it was, without POV's question.
                  run, play: Back while the source is opened stops that. onPlayBackStopped: a source that failed is told from it.
                  play: says what kind of file it is, or Kodi would stand still until the server has said so.
  ProgressMedia   update: the numbers for Lumen's search screen (progress_media.xml). run: a question (where to resume).
                  onAction: Back, while the source is opened, as on the page under it.

All of them also say how far it is to the curtain that is up meanwhile (curtain.py).

If POV has changed so much that one of them is gone, or its code can't be loaded, POV plays the title itself (play()).

What starts from POV's own menus doesn't come through here: there povpatch.py still puts Lumen's list into POV's files, until this
has proven itself. Both can be there at once: the patches step aside where this module is loaded.

url() makes the address of such a play, and is all other modules need: only a plugin call of its own (default.py) runs the rest,
never the service, as POV's modules and the add-on they believe to be would stay in it.
"""
import json
import os
import re
import sys
import threading
import time
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlencode, urlparse

import xbmc
import xbmcgui
import xbmcvfs

from lumen.lang import t

POV = 'plugin.video.pov'
MODE = 'lumen.dl.mode'  # Home window property: '1' the source picked is downloaded, 'season' the whole season of its pack
HOOKS = (('modules.sources', ('Sources', 'POVPlayer', 'DialogProgress', 'open_window')), ('windows.progress', ('ProgressMedia',)),
         ('modules.entry', ('routing',)))
METHODS = (('modules.sources', 'Sources', ('get_sources', 'play_source', 'play_file')), ('modules.sources', 'POVPlayer', ('check_bookmarks', 'run')),
           ('windows.progress', 'ProgressMedia', ('update', 'run', 'onAction')))
MIMES = {'.mkv': 'video/x-matroska', '.mp4': 'video/mp4', '.m4v': 'video/mp4', '.avi': 'video/x-msvideo', '.webm': 'video/webm'}
QUALITIES = ('4K', '1080p', '720p', 'SD', 'Total')
_picks = []  # POV picks the source by itself: what it writes of each one it tries is what is being opened
_off = []  # Back while the source was opened: the page is back already, and what is open on it stays
_unattended = {}  # a search for the automatic downloads (search()): the list isn't shown, nor played from
_again = []  # Search all providers was chosen in the source list: the search under way is still for the MODE it was opened with


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] POV: %s' % msg, level)


def url(**params):
	"""The address that plays a title through here: POV's own parameters (mode=play_media, mediatype, tmdb_id, season, episode...)."""
	return 'plugin://plugin.video.lumen/?' + urlencode(dict(params, action='pov'))


def start(**params):
	"""Play a title through here. Not PlayMedia: Kodi would wait for an answer that never comes, and stand still while this starts."""
	xbmc.executebuiltin('RunPlugin(%s)' % url(**params))


def pov_url(**params):
	"""The same, played by POV itself."""
	return 'plugin://%s/?%s' % (POV, urlencode(params))


def searches(path):
	"""Whether a card's address searches for sources (through here, or POV's own as rows kept from before have it), not a file of yours."""
	return path.startswith('plugin://%s/' % POV) or path.endswith('action=pov')


# --- loading POV's code --------------------------------------------------------------------------------------------

def _as_pov():
	"""POV asks for its settings and folders with Addon() and no id, which means the add-on that runs: here that would be Lumen.
	Lumen's own code always gives an id."""
	import xbmcaddon
	real = xbmcaddon.Addon
	if getattr(real, 'lumen', False):
		return

	def addon(id=None):
		return real(id or POV)
	addon.lumen = True
	xbmcaddon.Addon = addon


def there():
	return os.path.isdir(xbmcvfs.translatePath('special://home/addons/%s/resources/lib' % POV))


def load():
	"""POV's modules by name, with Lumen's hooks in place. Raises if POV isn't there or a hook's place is gone."""
	import importlib
	folder = xbmcvfs.translatePath('special://home/addons/%s/resources/lib' % POV)
	if not there():
		raise RuntimeError('not installed')
	_as_pov()
	if folder not in sys.path:
		sys.path.append(folder)
	pov = {}
	for name, needed in HOOKS:
		pov[name] = importlib.import_module(name)
		gone = [n for n in needed if not hasattr(pov[name], n)]
		if gone:
			raise RuntimeError('%s has no %s' % (name, ', '.join(gone)))
	for name, cls, needed in METHODS:
		gone = [n for n in needed if not hasattr(getattr(pov[name], cls), n)]
		if gone:
			raise RuntimeError('%s.%s has no %s' % (name, cls, ', '.join(gone)))
	_hook(pov)
	return pov


def _hook(pov):
	from lumen import curtain
	sources, progress = pov['modules.sources'], pov['windows.progress']
	if sources.Sources.__module__ == __name__:  # there already
		return
	pov_window, home = sources.open_window, xbmcgui.Window(10000)

	def open_window(import_info, *args, **kwargs):
		if tuple(import_info) != ('windows.sources', 'SourceResults'):
			return pov_window(import_info, *args, **kwargs)
		try:
			from lumen import sourcelist
			xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
			xbmc.executebuiltin('Dialog.Close(busydialog)')
			curtain.of(kwargs['meta'])
			chosen = sourcelist.run(kwargs['results'], kwargs['meta'], kwargs.get('prescrape'))
		except Exception:
			from traceback import format_exc
			log('Lumen\'s source list failed, POV\'s opens: %s' % format_exc(), xbmc.LOGERROR)
			chosen = pov_window(import_info, *args, **kwargs)
		_again[:] = [True] if chosen and chosen[0] == 'perform_full_search' else []
		if not _again and not (chosen and chosen[0] == 'play'):  # closed: the next play is one again
			home.clearProperty(MODE)
			curtain.end()
		return chosen

	class Sources(sources.Sources):
		def get_sources(self):
			if not self.background:
				curtain.of(self.meta)
				curtain.step('search')
			if not self.background and self.prescrape:
				try:
					from lumen import sourcelist
					self.progress_dialog = sources.DialogProgress(getattr(self, 'full_screen', False))
					kept = sourcelist.kept_results(self.meta, self)
				except Exception as e:
					log('the list found ahead can\'t be used: %r' % e, xbmc.LOGWARNING)
					kept = None
				if kept:
					results, self.orig_results = kept
					self.prescrape = False
					self.meta.update({'scrape_time': 0})
					return results
			return super().get_sources()

		def play_source(self, results):
			if _unattended:
				_unattended.update(results=results or [], meta=self.meta)
				return None
			out = super().play_source(results)
			if self.background:
				try:
					from lumen import sourcelist
					if results and not self.prescrape:
						sourcelist.keep_results(results, getattr(self, 'orig_results', None), self.meta)
					sourcelist.precheck(results or [], self.meta)
				except Exception as e:
					log('check ahead failed: %r' % e, xbmc.LOGWARNING)
			return out

		def play_file(self, results, source=None):
			mode = home.getProperty(MODE)
			home.clearProperty(MODE)
			if source is None or not mode:
				_picks[:] = [True] if source is None else []
				if _picks or curtain.now() != 'open':
					curtain.step('open', head=t('Opening the source…'))
				return super().play_file(results, source)
			self.progress_dialog.kill()
			curtain.end()
			return (_season if mode == 'season' else _download)(source, self.meta)

	class Player(sources.POVPlayer):
		def check_bookmarks(self):
			percent = _switched(self.meta)
			return super().check_bookmarks() if percent is None else percent

		def opening(self):
			return getattr(self, 'playback_event', None) is False

		def run(self, *args, **kwargs):
			if curtain.cancelled():  # while the link was got
				return
			curtain.way_clear()
			return super().run(*args, **kwargs)

		def play(self, path='', listitem=None, *args, **kwargs):
			mime = MIMES.get(os.path.splitext(urlparse(_split(path)[0]).path)[1].lower())
			if mime and listitem:
				listitem.setMimeType(mime)
			self.began = time.time()
			super().play(path, listitem, *args, **kwargs)
			threading.Thread(target=self.watch, daemon=True).start()

		def watch(self):
			from lumen import fallback
			while not curtain.cancelled():
				if not self.opening() or xbmc.Monitor().abortRequested():
					return
				xbmc.sleep(50)
			_off[:], off = [True], time.time()
			fallback.note_start('cancelled')
			while self.opening() and time.time() - off < 0.4:  # Kodi may stand still as it stops: the page first
				xbmc.sleep(50)
			self.stop()

		def onPlayBackStopped(self):  # run() waits for this, then closes every dialog, Kodi's "Playback failed" too
			if self.opening():
				from lumen import fallback
				fallback.box_came(self.began)
			super().onPlayBackStopped()

		def onAVStarted(self):
			super().onAVStarted()
			curtain.end_soon(curtain.up(), 1, True)  # the service does it at once (servicemain.py)

	class ProgressMedia(progress.ProgressMedia):
		def update(self, content='', percent=0):
			super().update(content, percent)
			try:
				_progress(self, content, percent)
			except RuntimeError:  # the window has closed
				pass

		def clearProperties(self):  # POV does it as the window begins to close: what they say would change while it can be seen
			if not self.enable_buttons:
				xbmc.sleep(150)
			super().clearProperties()

		def onAction(self, action):
			super().onAction(action)
			if self.is_canceled and not self.enable_buttons and curtain.now() == 'open':
				curtain.cancel()

		def run(self):
			if not self.enable_buttons:
				return super().run()
			curtain.step('ask')
			try:
				return super().run()
			finally:
				if self.selected is None:  # Back: nothing gets played
					curtain.end()
				curtain.step('open')

	utils = sys.modules.get('modules.kodi_utils')
	close_all = getattr(utils, 'close_all_dialog', None)
	if close_all:
		utils.close_all_dialog = lambda: None if _off else close_all()
	sources.open_window, sources.Sources, sources.POVPlayer, progress.ProgressMedia = open_window, Sources, Player, ProgressMedia


def _progress(window, content, percent):
	"""What POV writes as text into its search screen, as numbers for Lumen's."""
	plain = re.sub(r'\[/?(?:B|I|COLOR[^\]]*|UPPERCASE|LOWERCASE|CAPITALIZE)\]', '', content or '')
	lines = [part.strip() for part in re.split(r'\[CR\]|\n', plain) if part.strip()]
	counts = {}
	for quality, n in re.findall(r'(4K|1080p|720p|SD|Total): *(\d+)', plain):
		counts[quality] = counts.get(quality, 0) + int(n)  # internal and external lines add up
	window.setProperty('lumen.p.scraping', '1' if counts else '')
	for quality in QUALITIES:
		window.setProperty('lumen.p.%s' % quality.lower(), str(counts.get(quality, 0)))
	status = lines[-1] if counts and lines and not re.search(r'(4K|1080p|720p|SD|Total): *\d', lines[-1]) else ''
	if ':' in status:
		head, _, names = status.partition(':')
		names = ', '.join(n.strip().title().replace('_', ' ') for n in names.split(',') if n.strip())
		status = '%s: %s' % (head.strip().capitalize(), names) if names else head.strip().capitalize()
	window.setProperty('lumen.p.status', status)
	if _picks and len(lines) == 3 and not counts:
		from lumen import curtain
		curtain.step('open', head=t('Opening the source…'), src=lines[1])
	window.setProperty('lumen.p.percent', str(int(percent or 0)))


def _switched(meta):
	"""Where a title Lumen switched sources of was (buffering.py), in percent as POV's own answer; None for any other."""
	from lumen import buffering, fallback
	try:
		data = json.loads(xbmcgui.Window(10000).getProperty(buffering.RESUME) or '{}')
		if data.get('key') != fallback.title_key(meta) or time.time() - data.get('t', 0) > buffering.RESUME_KEEP:
			return None
		return str(round(float(data['percent']), 3))
	except (ValueError, TypeError, KeyError):
		return None


def search(pov, **title):
	"""(POV's results, its details of the title) of a full search out of sight, for whoever picks a source without asking (fetch.py)."""
	_unattended.update(results=[], meta={})
	try:
		_route(pov, dict(title, mode='play_media', background='true', prescrape='false'))
		return _unattended['results'], _unattended['meta']
	finally:
		_unattended.clear()


def _route(pov, params):
	"""What POV does with a call of these parameters."""
	pov['modules.entry'].routing(SimpleNamespace(argv=['plugin://%s/' % POV, '-1', '?' + urlencode(params)]))


# --- downloads -----------------------------------------------------------------------------------------------------

def _busy(on):
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)' if on else 'Dialog.Close(busydialognocancel)')


def _split(link):
	"""POV's links carry the headers they need after a bar: (address, headers)."""
	address, _, headers = str(link or '').partition('|')
	return address, dict(parse_qsl(headers))


def _probe(address, headers):
	"""(size, error) of a link, from asking for its first byte, which also proves that it works."""
	from urllib.request import Request, urlopen
	try:
		ask = dict(headers, Range='bytes=0-0')
		ask.setdefault('User-Agent', xbmc.getUserAgent())
		with urlopen(Request(address, headers=ask), timeout=30) as answer:
			total = (answer.headers.get('Content-Range') or '').rpartition('/')[2]
			return int(total if total.isdigit() else answer.headers.get('Content-Length') or 0), ''
	except Exception as e:
		return 0, '%s: %s' % (e.__class__.__name__, getattr(e, 'code', None) or e)


def _hand_over(job):
	"""To the download queue, which asks first (downloads.add)."""
	from lumen import downloads
	os.makedirs(downloads.PENDING, exist_ok=True)
	name = '%d.json' % int(time.time() * 1000)
	path = os.path.join(downloads.PENDING, name)
	with open(path + '.tmp', 'w') as f:
		json.dump(job, f)
	os.replace(path + '.tmp', path)
	xbmc.executebuiltin('RunPlugin(plugin://plugin.video.lumen/?action=dl_add&pending=%s)' % name)
	log('handed to the downloads: %s' % name)


def _about(meta):
	from indexers.metadata import get_title
	return {'title': meta.get('title') or get_title(meta), 'year': meta.get('year'), 'tmdb_id': str(meta.get('tmdb_id')),
	        'poster': meta.get('poster') or meta.get('poster2') or ''}


def _download(source, meta):
	"""The source picked, for this movie or episode: its link as playing it would get it."""
	from modules.debrid import Source
	from modules.source_utils import clean_file_name
	log('getting %s / %s' % (source.get('cache_provider'), source.get('name')))
	_busy(True)
	try:
		link = source.get('unrestricted_link') or (source.get('url_dl') if source.get('scrape_provider') == 'aiostreams' else None) or \
			Source(source, meta).resolve_sources()
		address, headers = _split(link)
		size, error = _probe(address, headers) if address else (0, '')
	except Exception as e:
		log('no link: %r' % e, xbmc.LOGWARNING)
		address = ''
	finally:
		_busy(False)
	if not address:
		xbmcgui.Dialog().notification('Lumen', t('No link for it: it may no longer be available.'), xbmcgui.NOTIFICATION_WARNING, 5000)
		return
	log('link: size=%s error=%s host=%s' % (size, error or '-', urlparse(address).netloc))
	name, ext = os.path.splitext(urlparse(address).path.rpartition('/')[2])
	_hand_over(dict(_about(meta), url=address, headers=headers, size=size, probe_error=error, ext=ext.lower() if _video(ext) else '.mp4',
	                media=meta.get('mediatype'), season=meta.get('season'), episode=meta.get('episode'), source_name=clean_file_name(name, False)))


def _video(ext):
	return bool(ext) and ext.lower() in xbmc.getSupportedMedia('video').split('|')


def _episode_of(filename, season, package):
	"""(season, episode) of a file of a pack, from its name."""
	name = filename.replace('\\', '/').rpartition('/')[2]
	m = re.search(r'(?i)(?<![a-z0-9])s(\d{1,2})[ ._-]*e(\d{1,3})(?!\d)', name) or re.search(r'(?<!\d)(\d{1,2})x(\d{2,3})(?!\d)', name)
	if m:
		return int(m.group(1)), int(m.group(2))
	if package == 'season':
		m = re.search(r'(?i)(?:^|[ ._-])(?:e|ep|episode)[ ._-]*(\d{1,3})(?!\d)', name)
		if m:
			return int(season), int(m.group(1))
	return None


def _unrestrict(debrid, link):
	from modules.debrid import import_debrid
	found = import_debrid(debrid).unrestrict_link(link)
	return _split(found) if isinstance(found, str) and found.startswith('http') else ('', {})


def _season(source, meta):
	"""Every episode of the season from the pack picked, asked about once. Only the first gets its link now, the others when their turn
	comes (relink)."""
	from modules.debrid import Source
	season, package = int(meta.get('season') or 1), source.get('package')
	if not package:
		xbmcgui.Dialog().ok(t('Download season'), t('This source is a single episode.[CR]Pick a season or complete-series pack.'))
		return
	try:
		pack, debrid = Source(source, meta).browse_packs(download=True) or [], source.get('debrid')
	except Exception as e:
		log('no list of the pack: %r' % e, xbmc.LOGWARNING)
		pack, debrid = [], None
	best = {}
	for item in pack:
		if 'sample' in item['filename'].lower() or int(item.get('size') or 0) < 50 << 20:
			continue
		found = _episode_of(item['filename'], season, package)
		if found and found[0] == season and (found[1] not in best or item['size'] > best[found[1]]['size']):
			best[found[1]] = item
	log('season pack %s (%s): %d files, %d episodes of season %d' % (source.get('name'), debrid, len(pack), len(best), season))
	if not best:
		xbmcgui.Dialog().ok(t('Download season'), t('No episodes of season %d found in this source.[CR]Pick another pack.') % season)
		return
	first = min(best)
	_busy(True)
	try:
		address, headers = _unrestrict(debrid, best[first]['link'])
	except Exception as e:
		log('no first link: %r' % e, xbmc.LOGWARNING)
		address, headers = '', {}
	error = _probe(address, headers)[1] if address else 'no link from %s' % debrid
	_busy(False)
	about = _about(meta)
	jobs = [dict(about, url=address if n == first and address else None, headers=headers if n == first else {}, size=int(item['size']),
	             ext=os.path.splitext(item['filename'])[1].lower() or '.mkv', media='episode', season=season, episode=n,
	             relink={'debrid': debrid, 'link': item['link']}) for n, item in sorted(best.items())]
	_hand_over({'batch': True, 'jobs': jobs, 'title': about['title'], 'season': season, 'probe_error': error, 'source_name': source.get('name')})


def relink(params):
	"""action=pov_relink: a fresh link for a queued or expired download (downloads.request_relinks)."""
	from lumen import downloads
	address, headers = '', {}
	try:
		load()
		address, headers = _unrestrict(params.get('debrid'), params.get('link'))
	except Exception as e:
		log('no new link: %r' % e, xbmc.LOGWARNING)
	log('new link for %s: %s' % (params.get('id'), 'ok' if address else 'FAILED'))
	if address:
		downloads.send('relink', id=params.get('id'), url=address, headers=headers)
	else:
		downloads.send('relink_failed', id=params.get('id'))


# --- the plugin call -----------------------------------------------------------------------------------------------

def _over(whose, began):
	"""POV is done with a title: the video has ended, or there was none. If its source didn't start, the service may be about to look for another
	(servicemain.py failed), and then the curtain is its own."""
	from lumen import curtain, releases
	now = curtain.up()
	if not now or whose and now != whose:
		return
	picked = releases.picked()
	if picked and picked.get('t', 0) >= int(began):
		curtain.end_soon(now, 1.5)
		xbmc.sleep(1700)
	else:
		curtain.end(now)


def play(params):
	"""action=pov: what POV does with these parameters, with Lumen's hooks. In a plugin call of its own only."""
	from lumen import curtain
	params = {k: v for k, v in params.items() if k != 'action'}
	try:
		pov = load()
	except Exception as e:
		log('Lumen can\'t run it (%s): POV does it itself' % e, xbmc.LOGERROR)
		if params.get('background') != 'true':
			if curtain.cancelled():
				return
			curtain.end()  # nobody here hears how it goes on, nor whether it ends in nothing
		xbmc.executebuiltin(('RunPlugin(%s)' if params.get('background') == 'true' else 'PlayMedia(%s)') % pov_url(**params))
		return
	if params.get('background') != 'true' and curtain.cancelled():  # while POV's code was loading
		return
	whose, began = curtain.up(), time.time()
	try:
		_route(pov, params)
	finally:
		if params.get('background') != 'true':
			_over(whose, began)
	if _again:  # and that search found nothing
		xbmcgui.Window(10000).clearProperty(MODE)
