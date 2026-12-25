"""Subtitles while playing, in the subtitle language (sublang.py): found online for streams, and for files of yours, that have none,
and Lumen's subtitles panel.

The engine is Lumen's subtitle sites (subsites.py), through subs.py: search_api(), language_rows(), gather(),
download(). Lumen decides what to search for and which result to use, and shows them.

  action=stream_subs (from tracks.py when a stream or a file starts with no subtitles in the language and the audio is in
      another): searches, downloads up to a few candidates (for Spanish, the preferred variant first, told apart by
      the text) and turns on the best. Setting: Subtitles > Find subtitles online (lumen_streamsubs_off).
  action=subtitles (the player's Download subtitles button): the panel, only for downloads (the video's own tracks
      are in the player's Subtitles popover, osdtracks.py). It searches at once; a result is downloaded, sorted
      (Latino / Castellano), saved and turned on. "Sync and style" opens Kodi's own subtitle settings (delay, size...).

Subtitles found for a title are kept in special://temp/lumen-subs/<title>/ for KEEP_DAYS, named so Kodi lists them
as "Latino", "Castellano" or "Español" (Kodi shows "<name> (External)", language Spanish), or by the language's own
name ("Français (SubDL)"), with index.json: [{file, kind, sync, service, name, lang}], best first. Watching the same title again puts them all back in the player's
list (reload(), from tracks.py), and auto() uses them without searching.
"""
import json
import os
import re
import shutil
import threading
import time
from urllib.parse import unquote, urlparse

import xbmc
import xbmcgui
import xbmcvfs

from lumen import sublang, subs
from lumen.lang import t

XML = 'script-lumen-subtitles.xml'
ROW = ('n', 'kind', 'l1', 'l2', 'on', 'section', 'chip', 'chip_ok', 'getting', 'failed')  # a row's properties, described there
ROOT = xbmcvfs.translatePath('special://temp/lumen-subs')
KEEP_DAYS = 14
AUTO_TRIES = 4  # downloads at most when searching by itself
LABEL = {'latam': 'Latino', 'spain': 'Castellano', 'unknown': 'Español'}  # the clue's words ("Says Latino"), Spanish
SERVICES = {'opensubtitles': 'OpenSubtitles', 'opensubtitles_quick': 'OpenSubtitles', 'subdl': 'SubDL',
            'subsource': 'Subsource', 'bsplayer': 'BSPlayer', 'podnadpisi': 'Podnadpisi', 'addic7ed': 'Addic7ed'}
LIST, STYLE = 3500, 3602


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] subtitles: %s' % msg, level)


def enabled():
	"""Settings > Playback: find subtitles online (on unless switched off, with a language set and a site to search)."""
	from lumen import config
	from lumen import subsites
	return sublang.active() and not config.skin_bool('lumen_streamsubs_off') and subsites.available()


def _lang():
	return sublang.current() or sublang.make(sublang.DEFAULT)


def kind_label(kind, lang=None):
	"""How a subtitle of this kind is named: Latino / Castellano / Español, Português (Brasil)..., Chinese (Simplified)...
	(sublang.FAMILIES), or the language's own name."""
	return sublang.kind_name(kind, lang or _lang())


def _key(play):
	if play.get('media') == 'episode':
		return 'ep_%s_%s_%s' % (play['tmdb'], int(play.get('season') or 0), int(play.get('episode') or 0))
	return 'movie_%s' % play['tmdb']


def _folder(play):
	return os.path.join(ROOT, _key(play))


def _prune():
	try:
		for name in os.listdir(ROOT):
			path = os.path.join(ROOT, name)
			if time.time() - os.path.getmtime(path) > KEEP_DAYS * 86400:
				shutil.rmtree(path, ignore_errors=True)
	except OSError:
		pass


def known(play, every=False):
	"""The subtitles found earlier for this title in the subtitle language (every: in any), best first:
	[{file (full path), kind, sync, service, name, lang}]."""
	folder = _folder(play)
	try:
		with open(os.path.join(folder, 'index.json'), encoding='utf-8') as f:
			entries = json.load(f)
	except (OSError, ValueError):
		return []
	found = [dict(e, file=os.path.join(folder, e['file'])) for e in entries if os.path.exists(os.path.join(folder, e['file']))
	         and (every or sublang.same_language(e.get('lang', 'Spanish'), _lang()))]
	order = subs.rank()
	return sorted(found, key=lambda e: (order.get(e['kind'], 1), not e.get('sync')))


def save(play, got):
	"""Write one downloaded subtitle (subs.download()'s dict) into the title's folder; returns its index entry."""
	folder = _folder(play)
	os.makedirs(folder, exist_ok=True)
	lang = _lang()
	entries = [dict(e, file=os.path.basename(e['file'])) for e in known(play, every=True)]
	same = sum(1 for e in entries if e['kind'] == got['kind'] and sublang.same_language(e.get('lang', 'Spanish'), lang))
	name = kind_label(got['kind'], lang) + (' %d' % (same + 1) if same else '') + ' (%s)' % SERVICES.get(got['service'], got['service'])
	name = re.sub(r'[\\/:*?"<>|.]', ' ', name) + '.' + sublang.kind_file(got['kind'], lang) + got['ext']
	with open(os.path.join(folder, name), 'w', encoding='utf-8') as f:
		f.write(got['text'])
	entry = {'file': name, 'kind': got['kind'], 'sync': got['sync'], 'service': got['service'], 'name': got['name'],
	         'lang': lang['name']}
	entries.append(entry)
	with open(os.path.join(folder, 'index.json'), 'w', encoding='utf-8') as f:
		json.dump(entries, f)
	return dict(entry, file=os.path.join(folder, name))


def _release_name(params, playing):
	"""The release's file name, which results are ranked by: the source list's pick, else the stream URL's tail."""
	name = params.get('name') or ''
	if not name and playing:
		name = unquote(urlparse(playing).path.rsplit('/', 1)[-1])
	return name


def _api(params, playing):
	from lumen import pages
	job = {'media': params['media'], 'tmdb_id': params['tmdb'], 'season': params.get('season'),
	       'episode': params.get('episode'), 'title': xbmc.getInfoLabel('VideoPlayer.TVShowTitle') or
	       xbmc.getInfoLabel('VideoPlayer.Title'), 'year': xbmc.getInfoLabel('VideoPlayer.Year')}
	return subs.search_api(playing, subs.describe(pages.PROFILE, job, _release_name(params, playing)))


def _playing():
	try:
		return xbmc.Player().getPlayingFile() if xbmc.Player().isPlayingVideo() else ''
	except RuntimeError:
		return ''


def strip_external(name):
	"""(name without Kodi's "(External)" suffix, in English or Kodi's language, whether it had it)."""
	for word in ('(External)', xbmc.getLocalizedString(21602)):
		if word and name.endswith(word):
			return name[:-len(word)].rstrip(), True
	return name, False


def _kodi_name(path):
	"""The name Kodi lists a subtitle file under: "Latino (SubDL).es.srt" -> "Latino (SubDL)"."""
	stem = os.path.splitext(os.path.basename(path))[0]
	return re.sub(r'\.[a-z]{2,3}$', '', stem)


def _loaded(entry, tracks_list):
	"""The player's index of a saved subtitle already in its list, or None."""
	want = _kodi_name(entry['file'])
	for track in tracks_list:
		name, external = strip_external(track['name'])
		if external and name == want:
			return track['index']
	return None


def reload(play):
	"""When a title starts: put the subtitles saved for it (downloaded from the panel, or found by auto()) back in
	the player's list, leaving the one chosen as it was. Kodi's setSubtitles() also turns the file on, so the choice
	is put back afterwards."""
	found = known(play, every=True)
	if not found:
		return
	from lumen import tracks
	player_id = tracks._video_player()
	props = tracks._rpc('Player.GetProperties', playerid=player_id,
	                    properties=['subtitles', 'currentsubtitle', 'subtitleenabled']) if player_id is not None else None
	if not props:
		return
	have = [{'index': t_['index'], 'name': t_.get('name') or ''} for t_ in props.get('subtitles') or []]
	missing = [e for e in found if _loaded(e, have) is None]
	if not missing:
		return
	current = (props.get('currentsubtitle') or {}).get('index')
	enabled = props.get('subtitleenabled')
	player = xbmc.Player()
	for entry in missing:
		player.setSubtitles(entry['file'])
	xbmc.sleep(300)
	if current is not None and have:
		player.setSubtitleStream(current)
	player.showSubtitles(bool(enabled))
	log('%s: %d saved subtitles back in the list' % (_key(play), len(missing)))


def turn_on(entry, quiet=False, earlier=False):
	"""Turn on a saved subtitle and say so: downloaded just now (with the downloads left today, where the site says),
	or downloaded earlier for this title."""
	player = xbmc.Player()
	index = _loaded(entry, _tracks()[0])
	if index is None:
		player.setSubtitles(entry['file'])
	else:  # already in the list (reload()): no second copy
		player.setSubtitleStream(index)
	player.showSubtitles(True)
	log('turned on %s (%s)' % (os.path.basename(entry['file']), entry.get('name') or ''))
	if not quiet:
		heading, line = notice(entry, earlier)
		xbmcgui.Dialog().notification(heading, line, xbmcgui.NOTIFICATION_INFO, 5000, False)


def notice(entry, earlier=False):
	"""(heading, line) for the notification: "Subtitles downloaded" / "Latino from OpenSubtitles · 17 left today"
	(one line, DialogNotification.xml: a longer one scrolls)."""
	from lumen import subsites
	line = t('%s from %s') % (kind_label(entry['kind']), SERVICES.get(entry['service'], entry['service']))
	if earlier:
		return t('Subtitles downloaded earlier'), line
	quota = subsites.QUOTA.get(entry['service'])
	if quota and time.time() - quota['t'] < 600:
		line += ' · ' + t('%d left today') % quota['left']
	return t('Subtitles downloaded'), line


def auto(params):
	"""action=stream_subs&media=&tmdb=&season=&episode=&name=: what just started has no subtitles in the
	language; find some and turn on the best."""
	if not enabled():
		return
	playing = _playing()
	if not playing:
		return
	play = {'media': params.get('media'), 'tmdb': params.get('tmdb'), 'season': params.get('season'),
	        'episode': params.get('episode')}
	tag = _key(play)
	_prune()
	found = known(play)
	earlier = bool(found)
	if found:
		log('%s: using the %d found earlier' % (tag, len(found)))
	else:
		try:
			api = _api(params, playing)
			kept = subs.gather(api, subs.language_rows(api, tag), 1, tag, tries=AUTO_TRIES)
		except Exception as e:
			log('%s: search failed: %s' % (tag, e), xbmc.LOGWARNING)
			return
		for got in kept:
			save(play, got)
		found = known(play)
	if not found:
		log('%s: no %s subtitles found' % (tag, _lang()['name']))
		return
	if _playing() != playing:  # the user moved on while we searched
		return
	turn_on(found[0], earlier=earlier)


# ---- the panel ----------------------------------------------------------------------------------------------------

def _tracks():
	"""The video's subtitle tracks: [{index, name, language, forced, impaired, external}], and the active index
	(None = off). JSON-RPC names them; it lists them only for the video player (1): else Kodi's languages."""
	from lumen import tracks
	player = tracks._video_player()
	props = tracks._rpc('Player.GetProperties', playerid=player, properties=['subtitles', 'currentsubtitle', 'subtitleenabled']) \
		if player is not None else None
	props = props or {}
	streams = props.get('subtitles') or []
	if streams:
		current = props.get('currentsubtitle') or {}
		active = current.get('index') if props.get('subtitleenabled') else None
		return [{'index': s['index'], 'name': s.get('name') or '', 'language': s.get('language') or '',
		         'forced': tracks._forced(s), 'impaired': bool(s.get('isimpaired'))} for s in streams], active
	p = xbmc.Player()
	languages = p.getAvailableSubtitleStreams()
	return [{'index': i, 'name': '', 'language': lang, 'forced': False, 'impaired': False}
	        for i, lang in enumerate(languages)], None


def _language_name(code):
	from lumen import probe
	code = (code or '').lower()
	return t(probe.LANGS.get(probe.LANGS2.get(code, code), 'Unknown language'))


def _track_row(track, active):
	from lumen import tracks
	name, external = strip_external(track['name'])
	if tracks._in_language(track):
		kind = kind_label(tracks._kind(track)) if not track['forced'] else _language_name(track['language'])
		l1 = name if name and kind.lower() in name.lower() else ' · '.join(p for p in (kind, name) if p)
	else:
		l1 = ' · '.join(p for p in (_language_name(track['language']), name) if p)
	l2 = [t('Downloaded') if external else t('In the video')]
	if track['forced']:
		l2.append(t('Forced'))
	if track['impaired']:
		l2.append(t('For the hard of hearing'))
	return {'kind': 'track', 'index': track['index'], 'l1': l1, 'l2': ' · '.join(l2),
	        'on': '1' if track['index'] == active else '', 'section': t('In the video')}


def _result_row(r):
	lang = _lang()
	fam = sublang.family(lang)  # Spanish, Portuguese, Chinese: which variant (sublang.FAMILIES)
	name = r.get('name') or ''
	hint = next((k for k in fam['kinds'] if fam['hint'][k].search(name)), '') if fam else ''
	hint = hint or (r.get('tagged') if fam else '') or ''
	known = r.get('variant') if fam else None  # the site's own data says which variant: a fact
	l2 = [SERVICES.get(r['service_name'], r['service_name'])]
	if r.get('sync') == 'true':
		l2.append(t('Made for this file'))
	if hint and hint != known:  # the name's clue, unless the pill already says the same
		l2.append(t('Says %s') % (LABEL[hint] if hint in LABEL else sublang.kind_name(hint, lang)))
	if r.get('impaired') == 'true':
		l2.append(t('For the hard of hearing'))
	# the pill (script-lumen-subtitles.xml): filled ✓ LATAM / ✓ BR / ✓ SC... when known, outlined ES / POR / ZH when
	# only the language is
	chip = sublang.kind_chip(known or 'unknown', lang) if fam else ''
	return {'kind': 'result', 'row': r, 'l1': r.get('name') or t('No name'), 'l2': ' · '.join(l2), 'section': t('Online'),
	        'chip': chip, 'chip_ok': '1' if known else ''}


class Panel(xbmcgui.WindowXMLDialog):
	def __init__(self, *args, **kwargs):
		super().__init__(*args)
		self.play = kwargs['subject']
		self.params = kwargs['query']
		self.playing = _playing()
		self.rows, self.results, self.api, self.failed = [], None, None, ''
		self.busy = False
		self.style = False

	def onInit(self):
		self.list = self.getControl(LIST)
		self.setProperty('subs.title', xbmc.getInfoLabel('VideoPlayer.TVShowTitle') or xbmc.getInfoLabel('VideoPlayer.Title'))
		self.getControl(STYLE).setLabel(t('Sync and style'))
		self.setProperty('subs.now', t('Download subtitles'))
		self._fill()
		self.setFocusId(LIST)
		self._search()

	def _fill(self):
		"""Only what can be downloaded: the online results (a placeholder row while searching)."""
		online = t('Subtitles in %s from your subtitle sites') % sublang.in_sentence(_lang())
		if self.results is None:
			rows = [{'kind': 'none', 'l1': t('Searching…'), 'l2': online, 'section': t('Online')}]
		elif not self.results:
			rows = [{'kind': 'search', 'l1': t('Nothing found online'), 'l2': t('Search again'), 'section': t('Online')}]
		else:
			rows = [_result_row(r) for r in self.results]
			for r in rows:
				r.update(section='%s · %s' % (t('Online'), t('%d found') % len(rows)), getting=t('Downloading…'),
				         failed=t('Could not download it: try another'))
		self.rows, items = rows, []
		for n, r in enumerate(rows):
			r['n'] = ',%d,' % n
			# offscreen: else each waits for Kodi's next frame. Such an item can't be changed once it is in the list, so
			# it has all it may say from the start: subs.getting and subs.failed choose
			items.append(xbmcgui.ListItem(r['l1'], offscreen=True))
			items[-1].setProperties({k: r.get(k, '') for k in ROW})
		self.setProperty('subs.getting', '')
		self._failed('')
		self.list.reset()
		self.list.addItems(items)  # all at once: Kodi lays the whole list out for each call
		self.list.selectItem(0)

	def _failed(self, rows):
		"""The numbers of the rows that couldn't be downloaded, one after the other: ",3,,12,"."""
		self.failed = rows
		self.setProperty('subs.failed', rows)

	def onClick(self, cid):
		if cid == STYLE:
			self.style = True
			self.close()
			return
		if cid != LIST or self.busy:
			return
		pos = self.list.getSelectedPosition()
		row = self.rows[pos] if 0 <= pos < len(self.rows) else None
		if not row:
			return
		if row['kind'] == 'search':
			self.results = None
			self._fill()
			self._search()
		elif row['kind'] == 'result':
			self._get(row)

	def _status(self, text):
		self.setProperty('subs.busy', text)

	def _search(self):
		if self.busy:
			return
		self.busy = True  # the list's only row says "Searching…"
		threading.Thread(target=self._search_thread, daemon=True).start()

	def _search_thread(self):
		try:
			self.api = _api(self.params, self.playing)
			self.results = subs.language_rows(self.api, _key(self.play))
		except Exception as e:
			log('search failed: %s' % e, xbmc.LOGWARNING)
			self.results = []
		self.busy = False
		self._status('')
		self._fill()

	def _get(self, row):
		self.busy = True
		self._failed(self.failed.replace(row['n'], ''))
		self.setProperty('subs.getting', row['n'])
		threading.Thread(target=self._get_thread, args=(row,), daemon=True).start()

	def _get_thread(self, row):
		got = None
		try:
			got = subs.download(self.api, row['row'], _key(self.play))
		except Exception as e:
			log('download failed: %s' % e, xbmc.LOGWARNING)
		self.busy = False
		if not got:
			self.setProperty('subs.getting', '')
			self._failed(self.failed + row['n'])
			return
		entry = save(self.play, got)
		if _playing() == self.playing:
			turn_on(entry)
		self.close()


def panel(params):
	"""action=subtitles: the player's Download subtitles button. Without a TMDb id (not played through POV) the
	search finds nothing."""
	if not _playing():
		return
	try:  # the service's description of what is playing (tracks.py)
		params = dict(json.loads(xbmcgui.Window(10000).getProperty('lumen.playing') or '{}'), **params)
	except ValueError:
		pass
	play = {'media': params.get('media') or 'movie', 'tmdb': params.get('tmdb') or '0', 'season': params.get('season'),
	        'episode': params.get('episode')}
	path = xbmcvfs.translatePath('special://home/addons/plugin.video.lumen')
	window = Panel(XML, path, 'Default', '1080i', subject=play, query=dict(params, **play))
	window.doModal()
	style = window.style
	del window
	if style:
		xbmc.executebuiltin('ActivateWindow(osdsubtitlesettings)')
