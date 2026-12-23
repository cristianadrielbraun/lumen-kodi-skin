"""Small patches to POV so its sources feed Lumen's download service (see downloads.py).

Applied by the Lumen service at start and every hour, so a POV update (which overwrites them) is patched again.
Each patch is a text replacement anchored on POV's code and marked LUMEN-PATCH; already patched files are left
alone. The patches call each other across files, so they go in together or not at all: a missing anchor in any
file (POV changed that code) is logged once and nothing is patched. POV's own downloads change only where Lumen's
download service exists (the isdir checks on <DL>).

1. modules/sources.py, display_results: when Lumen's Download button opened the source list
   (Window(Home).Property(lumen.dl.mode)), picking a source resolves it exactly like playback would and downloads
   that file instead of playing it. The property is cleared whatever happens, so normal plays are never affected.
2. modules/downloader.py, Downloader.run: once POV has the final link and its size, hand the job to Lumen
   (writes it to <DL>/pending, runs plugin.video.lumen action=dl_add) instead of downloading
   inside Kodi. Also applies to POV's own "Download" context option.
3. modules/downloader.py, meta_downloader / _execute_downloads: no POV size confirmation or folder-name prompt
   (Lumen asks once, with free space). For a single-file download from a torrent: take the main video file.
4. modules/downloader.py, new functions before factory(): lumen_season (Lumen's Download season: every episode of
   the season from a pack, one Lumen confirmation; only the first episode gets its link now, the others when their
   turn comes) and lumen_relink (factory action=lumen.relink: a fresh link for a queued or expired download).
5. modules/player.py, POVPlayer.run: when Lumen switched sources in the middle of a video (it kept buffering, see
   buffering.py), start the new one where the old one was (Window(Home).Property(lumen.resume)), without POV's
   "Resume from…?" question. On its own (OPTIONAL): if POV changes this code, only that resume is lost.
6. modules/sources.py, play_source: when POV searched out of sight (background: Up Next getting the next episode
   ready, or a title's page opened, ahead.py), Lumen checks the top sources (sourcelist.precheck). An optional
   edit (a third item, True): if POV changes this line, only the checks ahead are lost. get_sources: Play takes that
   search's list, or waits for it (sourcelist.kept_results). Optional too.
"""
import os

import xbmc
import xbmcvfs

POV = 'special://home/addons/plugin.video.pov/resources/lib/'
MARK = 'LUMEN-PATCH'
PRECHECK = 'sourcelist.precheck('  # in POV's code once it is patched to say that a search ahead is over
DL_IN_PATCHES = '/storage/.lumen/dl'  # written as on the CoreELEC box; apply() puts in this device's paths.DL

PATCHES = [
	('modules/sources.py', [(
		"""		window_style = results_xml_style()
		chosen_item = open_window(
			('windows.sources', 'SourceResults'),
			'sources_results.xml',
			window_style=window_style,
			window_id=results_xml_window_number(window_style),
			results=results,
			meta=self.meta,
			scraper_settings=self.scraper_settings,
			prescrape=self.prescrape,
			filters_ignored=self.filters_ignored
		)
""",
		"""		window_style = results_xml_style()
		chosen_item = False
		try:  # LUMEN-PATCH: Lumen's own source list (lumen/sourcelist.py); POV's window if it can't open
			import sys
			lib = kodi_utils.translate_path('special://home/addons/plugin.video.lumen/resources/lib')
			if lib not in sys.path: sys.path.append(lib)
			from lumen import sourcelist
			hide_busy_dialog()
			chosen_item = sourcelist.run(results, self.meta, self.prescrape)
		except Exception:
			from traceback import format_exc
			kodi_utils.logger('lumen', 'Lumen source list failed, falling back to the POV window: %s' % format_exc())
		if chosen_item is False: chosen_item = open_window(
			('windows.sources', 'SourceResults'),
			'sources_results.xml',
			window_style=window_style,
			window_id=results_xml_window_number(window_style),
			results=results,
			meta=self.meta,
			scraper_settings=self.scraper_settings,
			prescrape=self.prescrape,
			filters_ignored=self.filters_ignored
		)
"""), (
		"""		if not chosen_item: return self.progress_dialog.kill()
		action, chosen_item = chosen_item
		if action == 'play':
			return self.play_file(results, chosen_item)
""",
		"""		lumen_dl = kodi_utils.get_property('lumen.dl.mode')  # LUMEN-PATCH
		kodi_utils.clear_property('lumen.dl.mode')  # LUMEN-PATCH
		if not chosen_item: return self.progress_dialog.kill()
		action, chosen_item = chosen_item
		kodi_utils.logger('lumen', 'source list closed: download mode=%r, action=%r' % (lumen_dl, action))  # LUMEN-PATCH
		if action == 'play' and lumen_dl == 'season':  # LUMEN-PATCH: Lumen's Download season: every episode of a pack
			self.progress_dialog.kill()
			try: from modules.downloader import lumen_season
			except ImportError: return kodi_utils.notification('Lumen: season downloads need an update for this POV version')  # its downloader isn't patched
			return lumen_season(chosen_item, self.meta)
		if action == 'play' and lumen_dl:  # LUMEN-PATCH: Lumen's Download button: download this source instead
			self.progress_dialog.kill()
			kodi_utils.show_busy_dialog()
			kodi_utils.logger('lumen', 'resolving %s / %s' % (chosen_item.get('cache_provider'), chosen_item.get('name')))
			try: link = chosen_item.get('unrestricted_link') or chosen_item.get('url_dl') if chosen_item.get('scrape_provider') == 'aiostreams' else chosen_item.get('unrestricted_link') or Source(chosen_item, self.meta).resolve_sources()
			except Exception:
				from traceback import format_exc
				kodi_utils.logger('lumen', 'resolve failed: %s' % format_exc())
				link = None
			kodi_utils.hide_busy_dialog()
			kodi_utils.logger('lumen', 'resolved: %s' % ('yes' if link else 'NO LINK'))
			if not link: return kodi_utils.notification(32692)
			from modules.downloader import factory
			return factory({'mode': 'downloader', 'action': 'meta.file', 'url': link, 'meta': json.dumps(self.meta),
				'source': json.dumps(chosen_item), 'name': self.meta.get('rootname', ''), 'highlight': '',
				'provider': chosen_item.get('cache_provider', 'None'), 'magnet_url': 'None', 'info_hash': 'None'})
		if action == 'play':
			return self.play_file(results, chosen_item)
""")]),
	('windows/sources.py', [
		("""class SourceResults(BaseDialog):
""",
		 """def lumen_t(text):  # LUMEN-PATCH: Lumen's translation of its own text (lumen/lang.py), English if anything fails
	try:
		import sys
		from modules.kodi_utils import translate_path
		lib = translate_path('special://home/addons/plugin.video.lumen/resources/lib')
		if lib not in sys.path: sys.path.append(lib)
		from lumen.lang import t
		return t(text)
	except Exception:
		return text

def lumen_subs_language():  # LUMEN-PATCH: Lumen's subtitle language is set (Settings > Playback)
	try:
		lumen_t('')  # puts Lumen on the path
		from lumen import sublang
		return bool(sublang.current())
	except Exception:
		return False

def lumen_subs_check(source, meta):  # LUMEN-PATCH: resolve the link as Play would, read the MKV's track list
	import sys
	from modules.kodi_utils import show_busy_dialog, logger, translate_path
	lib = translate_path('special://home/addons/plugin.video.lumen/resources/lib')
	if lib not in sys.path: sys.path.append(lib)
	show_busy_dialog()
	link = None
	try:
		if source.get('scrape_provider') == 'aiostreams': link = source.get('unrestricted_link') or source.get('url_dl')
		else: link = source.get('unrestricted_link') or Source(source, meta).resolve_sources()
		if link:
			from lumen import probe
			heading, text, good = probe.report(link)
		else: heading, text, good = lumen_t("Can't check this source"), lumen_t('No link for it: it may no longer be available.'), False
	except Exception:
		from traceback import format_exc
		logger('lumen', 'subtitle check failed: %s' % format_exc())
		heading, text, good = lumen_t("Can't check this source"), lumen_t('The check failed (details in the log).'), False
	finally: hide_busy_dialog()
	logger('lumen', 'subtitle check: %s | %s' % (source.get('name'), heading))
	if not link:
		ok_dialog(heading=heading, text=text, top_space=False)
		return None
	import xbmcgui
	button = getattr(xbmcgui, 'DLG_YESNO_YES_BTN' if good else 'DLG_YESNO_NO_BTN', 11 if good else 10)
	if xbmcgui.Dialog().yesno(heading, text, nolabel=lumen_t('Back'), yeslabel=lumen_t('Play'), defaultbutton=button): return link

class SourceResults(BaseDialog):
"""),
		("""			elif 'manual_add_magnet_to_cloud' in choice: Source(source, self.meta).manual_add_magnet_to_cloud()
""",
		 """			elif 'lumen_subs_check' in choice:  # LUMEN-PATCH
				link = lumen_subs_check(source, self.meta)
				if link:
					self.selected = ('play', {**source, 'unrestricted_link': link})
					return self.close()
			elif 'manual_add_magnet_to_cloud' in choice: Source(source, self.meta).manual_add_magnet_to_cloud()
"""),
		("""		if next((True for x in ('realdebrid', 'alldebrid') if x in cache_provider), False):
""",
		 """		if 'Uncached' not in cache_provider and lumen_subs_language(): append(self.make_contextmenu_item('[B]%s[/B]' % lumen_t('CHECK SUBTITLES'), run_plugin_str, {'mode': 'lumen_subs_check'}))  # LUMEN-PATCH
		if next((True for x in ('realdebrid', 'alldebrid') if x in cache_provider), False):
"""),
	]),
	('windows/progress.py', [
		("""class ProgressMedia(BaseDialog):
""",
		 """def lumen_progress(win, content, percent):  # LUMEN-PATCH: the numbers for Lumen's scraping screen (progress_media.xml)
	import re
	plain = re.sub(r'\\[/?(?:B|I|COLOR[^\\]]*|UPPERCASE|LOWERCASE|CAPITALIZE)\\]', '', content or '')
	lines = [l.strip() for l in re.split(r'\\[CR\\]|\\n', plain) if l.strip()]
	counts = {}
	for q, n in re.findall(r'(4K|1080p|720p|SD|Total): *(\\d+)', plain):
		counts[q] = counts.get(q, 0) + int(n)  # internal and external lines add up
	win.setProperty('lumen.p.scraping', '1' if counts else '')
	for q in ('4K', '1080p', '720p', 'SD', 'Total'):
		win.setProperty('lumen.p.%s' % q.lower(), str(counts.get(q, 0)))
	status = lines[-1] if counts and lines and not re.search(r'(4K|1080p|720p|SD|Total): *\\d', lines[-1]) else ''
	if ':' in status:
		head, _, names = status.partition(':')
		names = ', '.join(n.strip().title().replace('_', ' ') for n in names.split(',') if n.strip())
		status = '%s: %s' % (head.strip().capitalize(), names) if names else head.strip().capitalize()
	win.setProperty('lumen.p.status', status)
	win.setProperty('lumen.p.percent', str(int(percent or 0)))

class ProgressMedia(BaseDialog):
"""),
		("""			self.getControl(2000).setText(content)
			self.getControl(5000).setPercent(percent)
		except: pass
""",
		 """			self.getControl(2000).setText(content)
			self.getControl(5000).setPercent(percent)
		except: pass
		try: lumen_progress(self, content, percent)  # LUMEN-PATCH
		except: pass
"""),
	]),
	('modules/downloader.py', [
		("""		self.download_check()
		if not self.confirm_download(): return self.return_notification(notification=32736)
""",
		 """		if self.lumen_handoff(): return  # LUMEN-PATCH: Lumen checks the link itself (POV's check hides errors)
		self.download_check()
		if not self.confirm_download(): return self.return_notification(notification=32736)
"""),
		("""	def get_url_and_headers(self):
""",
		 """	def lumen_handoff(self):  # LUMEN-PATCH: queue the resolved download in Lumen's download service
		try:
			import time as _time
			if not os.path.isdir('/storage/.lumen/dl') or not self.meta or self.mediatype not in ('movie', 'episode'): return False
			meta = self.meta
			size, probe_error = 0, ''
			try:  # size from a 1-byte range request (also proves the link works)
				headers = dict(self.headers, **{'Range': 'bytes=0-0'})
				headers.setdefault('User-Agent', user_agent)
				resp = urlopen(Request(self.url, headers=headers), timeout=30)
				crange = resp.headers.get('Content-Range') or ''
				size = int(crange.rsplit('/', 1)[1]) if '/' in crange and not crange.endswith('*') else int(resp.headers.get('Content-Length') or 0)
				resp.close()
			except Exception as e:
				probe_error = '%s: %s' % (e.__class__.__name__, getattr(e, 'code', None) or e)
			kodi_utils.logger('lumen', 'link check: size=%s error=%s host=%s' % (size, probe_error or '-', self.url.split('/')[2] if '//' in self.url else '?'))
			job = {'url': self.url, 'headers': self.headers, 'size': size, 'probe_error': probe_error, 'ext': self.extension,
				'title': meta.get('title') or get_title(meta), 'year': meta.get('year'), 'media': self.mediatype,
				'tmdb_id': str(meta.get('tmdb_id')), 'season': meta.get('season'), 'episode': meta.get('episode'),
				'poster': self.image, 'source_name': self.final_name}
			pending = '/storage/.lumen/dl/pending'
			os.makedirs(pending, exist_ok=True)
			name = '%d.json' % int(_time.time() * 1000)
			with open(os.path.join(pending, name), 'w') as f: json.dump(job, f)
			kodi_utils.hide_busy_dialog()
			kodi_utils.execute_builtin('RunPlugin(plugin://plugin.video.lumen/?action=dl_add&pending=%s)' % name)
			kodi_utils.logger('lumen', 'handed to Lumen: %s' % name)
			return True
		except Exception:
			from traceback import format_exc
			kodi_utils.logger('lumen handoff failed', format_exc())
			return False

	def get_url_and_headers(self):
"""),
		("""	default_foldername = kodi_utils.dialog().input(ls(32228), defaultt=default_name)
""",
		 """	default_foldername = default_name if os.path.isdir('/storage/.lumen/dl') else kodi_utils.dialog().input(ls(32228), defaultt=default_name)  # LUMEN-PATCH: with Lumen's downloads, no folder prompt (Lumen names the files)
"""),
		("""	chosen_list = _select_pack_choices(params, source, pack_choices)
	if not chosen_list: return
	size_label = sum(i['size'] for i in chosen_list) / (1024 * 1024)
	text = '%s[CR]%s' % (ls(32688) % size_label, ls(32689))
	if not kodi_utils.confirm_dialog(text=text): return
""",
		 """	lumen = os.path.isdir('/storage/.lumen/dl')  # LUMEN-PATCH: Lumen's download service is on this device
	if lumen and params.get('action') == 'meta.file': chosen_list = [max(pack_choices, key=lambda i: i.get('size') or 0)]  # LUMEN-PATCH: main file
	else: chosen_list = _select_pack_choices(params, source, pack_choices)
	if not chosen_list: return
	if not lumen:  # LUMEN-PATCH: with Lumen's downloads, Lumen asks instead (with free space)
		size_label = sum(i['size'] for i in chosen_list) / (1024 * 1024)
		text = '%s[CR]%s' % (ls(32688) % size_label, ls(32689))
		if not kodi_utils.confirm_dialog(text=text): return
"""),
	]),
]


# 4. downloader.py: whole seasons from a pack, and fresh links on request (Lumen asks just before each episode
#    starts, or after a link expired). Plain text spliced in front of POV's factory(); raw string: no escaping.
FACTORY_ANCHOR = """def factory(params):
	action = params.get('action')
"""
SEASON_CODE = r'''def lumen_episode_of(filename, season, package):  # LUMEN-PATCH: (season, episode) from a pack file name
	import re
	name = filename.replace('\\', '/').rsplit('/', 1)[-1]
	m = re.search(r'(?i)(?<![a-z0-9])s(\d{1,2})[ ._-]*e(\d{1,3})(?!\d)', name) or re.search(r'(?<!\d)(\d{1,2})x(\d{2,3})(?!\d)', name)
	if m: return int(m.group(1)), int(m.group(2))
	if package == 'season':
		m = re.search(r'(?i)(?:^|[ ._-])(?:e|ep|episode)[ ._-]*(\d{1,3})(?!\d)', name)
		if m: return int(season), int(m.group(1))
	return None

def lumen_unrestrict(debrid_name, link):  # LUMEN-PATCH
	url = debrid.import_debrid(debrid_name).unrestrict_link(link)
	if not isinstance(url, str) or not url.startswith('http'): return None, {}
	url, *headers = url.rsplit('|', 1)
	try: headers = dict(parse_qsl(*headers))
	except Exception: headers = {}
	return url, headers

def lumen_probe(url, headers):  # LUMEN-PATCH: (size, error) from a 1-byte range request
	try:
		h = dict(headers, **{'Range': 'bytes=0-0'})
		h.setdefault('User-Agent', user_agent)
		resp = urlopen(Request(url, headers=h), timeout=30)
		crange = resp.headers.get('Content-Range') or ''
		size = int(crange.rsplit('/', 1)[1]) if '/' in crange and not crange.endswith('*') else int(resp.headers.get('Content-Length') or 0)
		resp.close()
		return size, ''
	except Exception as e:
		return 0, '%s: %s' % (e.__class__.__name__, getattr(e, 'code', None) or e)

def lumen_write(folder, name, data):  # LUMEN-PATCH
	os.makedirs(folder, exist_ok=True)
	path = os.path.join(folder, name)
	with open(path + '.tmp', 'w') as f: json.dump(data, f)
	os.replace(path + '.tmp', path)

def lumen_t(text):  # LUMEN-PATCH: Lumen's translation of its own text (lumen/lang.py), English if anything fails
	try:
		import sys
		from modules.kodi_utils import translate_path
		lib = translate_path('special://home/addons/plugin.video.lumen/resources/lib')
		if lib not in sys.path: sys.path.append(lib)
		from lumen.lang import t
		return t(text)
	except Exception:
		return text

def lumen_season(source, meta):  # LUMEN-PATCH: queue every episode of this season from a pack in Lumen's downloads
	import time as _time
	from traceback import format_exc
	season = int(meta.get('season') or 1)
	package = source.get('package')
	if not package:
		return kodi_utils.dialog().ok(lumen_t('Download season'), lumen_t('This source is a single episode.[CR]Pick a season or complete-series pack.'))
	try:
		src = debrid.Source(source, meta)
		pack, debrid_name = src.browse_packs(download=True) or [], src.debrid
	except Exception:
		kodi_utils.logger('lumen', 'season pack listing failed: %s' % format_exc())
		pack, debrid_name = [], None
	best = {}
	for item in pack:
		if 'sample' in item['filename'].lower() or int(item.get('size') or 0) < 50 * 1048576: continue
		found = lumen_episode_of(item['filename'], season, package)
		if not found or found[0] != season: continue
		if found[1] not in best or item['size'] > best[found[1]]['size']: best[found[1]] = item
	kodi_utils.logger('lumen', 'season pack %s (%s): %d files, %d episodes of season %d' % (source.get('name'), debrid_name, len(pack), len(best), season))
	if not best:
		return kodi_utils.dialog().ok(lumen_t('Download season'), lumen_t('No episodes of season %d found in this source.[CR]Pick another pack.') % season)
	kodi_utils.show_busy_dialog()
	first = min(best)
	try: url, headers = lumen_unrestrict(debrid_name, best[first]['link'])
	except Exception: url, headers = None, {}
	size, probe_error = lumen_probe(url, headers) if url else (0, 'no link from %s' % debrid_name)
	kodi_utils.hide_busy_dialog()
	kodi_utils.logger('lumen', 'season first link: size=%s error=%s' % (size, probe_error or '-'))
	title = meta.get('title') or get_title(meta)
	jobs = []
	for number in sorted(best):
		item = best[number]
		jobs.append({'url': url if number == first else None, 'headers': headers if number == first else {},
			'size': int(item['size']), 'ext': os.path.splitext(item['filename'])[1].lower() or '.mkv',
			'title': title, 'year': meta.get('year'), 'media': 'episode', 'tmdb_id': str(meta.get('tmdb_id')),
			'season': season, 'episode': number, 'poster': meta.get('poster'),
			'relink': {'debrid': debrid_name, 'link': item['link']}})
	name = '%d.json' % int(_time.time() * 1000)
	lumen_write('/storage/.lumen/dl/pending', name, {'batch': True, 'jobs': jobs, 'title': title, 'season': season,
		'probe_error': probe_error, 'source_name': source.get('name')})
	kodi_utils.execute_builtin('RunPlugin(plugin://plugin.video.lumen/?action=dl_add&pending=%s)' % name)

def lumen_relink(params):  # LUMEN-PATCH: a fresh link for a Lumen download
	import time as _time
	try: url, headers = lumen_unrestrict(params.get('debrid'), params.get('link'))
	except Exception: url, headers = None, {}
	job_id = params.get('id') or ''
	cmd = {'cmd': 'relink', 'id': job_id, 'url': url, 'headers': headers} if url else {'cmd': 'relink_failed', 'id': job_id}
	lumen_write('/storage/.lumen/dl/inbox', '%d-%s.json' % (int(_time.time() * 1000), job_id.replace(':', '_')), cmd)
	kodi_utils.logger('lumen', 'relink %s: %s' % (job_id, 'ok' if url else 'FAILED'))

def factory(params):
	action = params.get('action')
	if action == 'lumen.relink': return lumen_relink(params)  # LUMEN-PATCH
'''
dict(PATCHES)['modules/downloader.py'].append((FACTORY_ANCHOR, SEASON_CODE))


PATCHES[0][1].append((
	"""		if self.background: self.pov_background_url = bool(results)
""",
	"""		if self.background:
			self.pov_background_url = bool(results)
			try:  # LUMEN-PATCH: Lumen checks the top sources ahead (lumen/sourcelist.py, precheck)
				import sys
				lib = kodi_utils.translate_path('special://home/addons/plugin.video.lumen/resources/lib')
				if lib not in sys.path: sys.path.append(lib)
				from lumen import sourcelist
				if results and not self.prescrape: sourcelist.keep_results(results, getattr(self, 'orig_results', None), self.meta)
				sourcelist.precheck(results or [], self.meta)
			except Exception:
				from traceback import format_exc
				kodi_utils.logger('lumen', 'Lumen check ahead failed: %s' % format_exc())
""", True))

PATCHES[0][1].append((
	"""		self.progress_dialog = DialogProgress(getattr(self, 'full_screen', False))
		if self.prescrape and any(x in self.active_internal_scrapers for x in default_internal_scrapers):
""",
	"""		self.progress_dialog = DialogProgress(getattr(self, 'full_screen', False))
		kept = None
		if not self.background and self.prescrape:
			try:  # LUMEN-PATCH: the list the search ahead found a moment ago (lumen/sourcelist.py, kept_results): no search screen
				import sys
				lib = kodi_utils.translate_path('special://home/addons/plugin.video.lumen/resources/lib')
				if lib not in sys.path: sys.path.append(lib)
				from lumen import sourcelist
				kept = sourcelist.kept_results(self.meta, self)
			except Exception:
				from traceback import format_exc
				kodi_utils.logger('lumen', 'Lumen kept sources failed: %s' % format_exc())
		if kept:
			results, self.orig_results = kept
			self.prescrape = False
			self.meta.update({'scrape_time': 0})
			return results
		if self.prescrape and any(x in self.active_internal_scrapers for x in default_internal_scrapers):
""", True))

PATCHES.append(('modules/player.py', [
	("""class POVPlayer(MediaPlayer):
""",
	 """def lumen_resume(meta):  # LUMEN-PATCH: Lumen switched sources mid-video (it kept buffering): start where it was
	try:
		import json, time, xbmcgui
		data = json.loads(xbmcgui.Window(10000).getProperty('lumen.resume') or '{}')
		if meta.get('mediatype') == 'episode':
			key = 'ep_%s_%s_%s' % (meta.get('tmdb_id'), int(meta.get('season') or 0), int(meta.get('episode') or 0))
		else: key = 'movie_%s' % meta.get('tmdb_id')
		if data.get('key') != key or time.time() - data.get('t', 0) > 900: return None
		return str(round(float(data['percent']), 3))
	except Exception: return None

class POVPlayer(MediaPlayer):
"""),
	("""			else: bookmark = self.check_bookmarks()
""",
	 """			else: bookmark = lumen_resume(self.meta) or self.check_bookmarks()  # LUMEN-PATCH
"""),
]))
OPTIONAL = {'modules/player.py'}  # patched on their own: the others call each other, so they go in together


VERSION = 18  # bump whenever PATCHES change: files are re-patched from the original POV code


_state = {'missing': None, 'reports': True}


def reports():
	"""Whether POV tells Lumen when a search ahead is over, as far as the service knows: a POV update can change that code (6)."""
	return _state['reports']


def _source(path, stamp):
	"""The POV code a file would be patched from: None if it is patched at this version already, '' if absent."""
	if not os.path.exists(path):
		return ''
	with open(path, encoding='utf-8') as f:
		text = f.read()
	if stamp in text:
		return None
	if MARK in text:  # an older patch version: the original next to it
		try:
			with open(path + '.lumen-orig', encoding='utf-8') as f:
				return f.read()
		except OSError:
			return ''
	return text


def _optional(edit):
	return len(edit) > 2 and edit[2]


def _missing_anchors(stamp):
	"""The files that would need patching but whose code no longer has the text the patches replace."""
	missing = []
	for rel, edits in PATCHES:
		if rel in OPTIONAL:
			continue
		text = _source(xbmcvfs.translatePath(POV + rel), stamp)
		if text is None:
			continue
		if any(e[0] not in text for e in edits if not _optional(e)):
			missing.append(rel)
	return missing


def apply(log=None):
	"""Returns {file: 'patched' | 'already' | 'missing anchor' | 'absent'}. Keeps POV's original next to each
	file (.lumen-orig) so a newer patch version is applied to the original code, not on top of an older patch."""
	log = log or (lambda m: xbmc.log('[lumen] ' + m, xbmc.LOGINFO))
	stamp = '# %s v%d' % (MARK, VERSION)
	result = {}
	missing = _missing_anchors(stamp)
	if missing:  # the patches call each other across files: all of them or none
		if missing != _state.get('missing'):  # once, not every hour
			log('POV not patched: its code changed in %s (POV update?); Lumen needs a new patch for it' % ', '.join(missing))
		_state['missing'] = missing
		return {rel: 'missing anchor' if rel in missing else 'skipped' for rel, _ in PATCHES if rel not in OPTIONAL}
	_state['missing'] = None
	for rel, edits in PATCHES:
		path = xbmcvfs.translatePath(POV + rel)
		orig = path + '.lumen-orig'
		if not os.path.exists(path):
			result[rel] = 'absent'
			continue
		with open(path, encoding='utf-8') as f:
			text = f.read()
		if stamp in text:
			result[rel] = 'already'
			if rel == 'modules/sources.py':
				_state['reports'] = PRECHECK in text
			continue
		if MARK in text:  # an older patch version: start again from the original
			if not os.path.exists(orig):
				result[rel] = 'missing anchor'
				log('POV patch: %s has an old patch and no original copy; reinstall POV to re-patch' % rel)
				continue
			with open(orig, encoding='utf-8') as f:
				text = f.read()
		else:  # unpatched (fresh install or POV update): this is the original
			with open(orig, 'w', encoding='utf-8') as f:
				f.write(text)
		if any(e[0] not in text for e in edits if not _optional(e)):
			result[rel] = 'missing anchor'
			log('POV patch skipped for %s: its code changed (POV update?); downloads from POV need a new patch' % rel)
			continue
		from lumen import paths
		dl = paths.DL.replace('\\', '/')  # a Python string literal in POV's code; Windows accepts forward slashes
		for edit in edits:
			old, new = edit[:2]
			if old not in text:  # an optional edit whose code POV changed
				log('POV patch: one optional change skipped in %s (its code changed)' % rel)
				continue
			text = text.replace(old, new.replace(DL_IN_PATCHES, dl), 1)
		text += '\n%s\n' % stamp
		with open(path + '.lumen-tmp', 'w', encoding='utf-8') as f:
			f.write(text)
		os.replace(path + '.lumen-tmp', path)
		result[rel] = 'patched'
		if rel == 'modules/sources.py':
			_state['reports'] = PRECHECK in text
		log('POV patched: %s (v%d)' % (rel, VERSION))
	return result
