"""Small patches to POV so its sources feed Lumen's download service (see downloads.py).

Applied by the Lumen service at start and every hour, so a POV update (which overwrites them) is patched again.
Each patch is a text replacement anchored on POV's code and marked LUMEN-PATCH; already patched files are left
alone, and a missing anchor (POV changed that code) is logged and skipped, never half-applied.

1. modules/sources.py, display_results: when Lumen's Download button opened the source list
   (Window(Home).Property(lumen.dl.mode)), picking a source resolves it exactly like playback would and downloads
   that file instead of playing it. The property is cleared whatever happens, so normal plays are never affected.
2. modules/downloader.py, Downloader.run: once POV has the final link and its size, hand the job to Lumen
   (writes it to /storage/.lumen/dl/pending, runs plugin.video.lumen action=dl_add) instead of downloading
   inside Kodi. Also applies to POV's own "Download" context option.
3. modules/downloader.py, meta_downloader / _execute_downloads: no POV size confirmation or folder-name prompt
   (Lumen asks once, with free space). For a single-file download from a torrent: take the main video file.
4. modules/downloader.py, new functions before factory(): lumen_season (Lumen's Download season: every episode of
   the season from a pack, one Lumen confirmation; only the first episode gets its link now, the others when their
   turn comes) and lumen_relink (factory action=lumen.relink: a fresh link for a queued or expired download).
"""
import os

import xbmc
import xbmcvfs

POV = 'special://home/addons/plugin.video.pov/resources/lib/'
MARK = 'LUMEN-PATCH'

PATCHES = [
	('modules/sources.py', [(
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
			from modules.downloader import lumen_season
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
		 """	default_foldername = default_name  # LUMEN-PATCH: no folder prompt (Lumen names the files)
"""),
		("""	chosen_list = _select_pack_choices(params, source, pack_choices)
	if not chosen_list: return
	size_label = sum(i['size'] for i in chosen_list) / (1024 * 1024)
	text = '%s[CR]%s' % (ls(32688) % size_label, ls(32689))
	if not kodi_utils.confirm_dialog(text=text): return
""",
		 """	if params.get('action') == 'meta.file': chosen_list = [max(pack_choices, key=lambda i: i.get('size') or 0)]  # LUMEN-PATCH: main file
	else: chosen_list = _select_pack_choices(params, source, pack_choices)
	if not chosen_list: return
	# LUMEN-PATCH: no POV size confirmation (Lumen asks, with free space)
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

def lumen_season(source, meta):  # LUMEN-PATCH: queue every episode of this season from a pack in Lumen's downloads
	import time as _time
	from traceback import format_exc
	season = int(meta.get('season') or 1)
	package = source.get('package')
	if not package:
		return kodi_utils.dialog().ok('Download season', 'This source is a single episode.[CR]Pick a season or complete-series pack.')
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
		return kodi_utils.dialog().ok('Download season', 'No episodes of season %d found in this source.[CR]Pick another pack.' % season)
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
PATCHES[1][1].append((FACTORY_ANCHOR, SEASON_CODE))


VERSION = 5  # bump whenever PATCHES change: files are re-patched from the original POV code


def apply(log=None):
	"""Returns {file: 'patched' | 'already' | 'missing anchor' | 'absent'}. Keeps POV's original next to each
	file (.lumen-orig) so a newer patch version is applied to the original code, not on top of an older patch."""
	log = log or (lambda m: xbmc.log('[lumen] ' + m, xbmc.LOGINFO))
	stamp = '# %s v%d' % (MARK, VERSION)
	result = {}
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
		if any(old not in text for old, _ in edits):
			result[rel] = 'missing anchor'
			log('POV patch skipped for %s: its code changed (POV update?); downloads from POV need a new patch' % rel)
			continue
		for old, new in edits:
			text = text.replace(old, new, 1)
		text += '\n%s\n' % stamp
		with open(path + '.lumen-tmp', 'w', encoding='utf-8') as f:
			f.write(text)
		os.replace(path + '.lumen-tmp', path)
		result[rel] = 'patched'
		log('POV patched: %s (v%d)' % (rel, VERSION))
	return result
