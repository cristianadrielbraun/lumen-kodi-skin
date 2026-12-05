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


VERSION = 4  # bump whenever PATCHES change: files are re-patched from the original POV code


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
