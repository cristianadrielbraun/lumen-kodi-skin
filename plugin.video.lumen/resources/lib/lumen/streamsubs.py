"""Spanish subtitles while playing: found online for streams that have none inside, and Lumen's subtitles panel.

The engine is a4kSubtitles (its provider code and the accounts set up in it), through subs.py: search_api(),
spanish_rows(), gather(), download(). Lumen decides what to search for and which result to use, and shows them.

  action=stream_subs (from tracks.py when a stream starts with no Spanish subtitles and the audio isn't Spanish):
      searches, downloads up to a few candidates (the preferred Spanish variant first, told apart by the text) and
      turns on the best. Setting: Playback > Find Spanish subtitles online (lumen_streamsubs_off).
  action=subtitles (the player's Subtitles button): the panel. The tracks in the video, Off, and Search online;
      a result is downloaded, sorted (Latino / Castellano), saved and turned on. "Sync and style" opens Kodi's own
      subtitle settings (delay, size...).

Subtitles found for a title are kept in special://temp/lumen-subs/<title>/ for KEEP_DAYS, named so Kodi lists them
as "Latino", "Castellano" or "Español" (Kodi shows "<name> (External)", language Spanish), with index.json:
[{file, kind, sync, service, name}], best first. Watching the same title again loads them without searching.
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

from lumen import subs
from lumen.lang import t

XML = 'script-lumen-subtitles.xml'
ROOT = xbmcvfs.translatePath('special://temp/lumen-subs')
KEEP_DAYS = 14
AUTO_TRIES = 4  # downloads at most when searching by itself
LABEL = {'latam': 'Latino', 'spain': 'Castellano', 'unknown': 'Español'}
SERVICES = {'opensubtitles': 'OpenSubtitles', 'opensubtitles_quick': 'OpenSubtitles', 'subdl': 'SubDL',
            'subsource': 'SubSource', 'bsplayer': 'BSPlayer', 'podnadpisi': 'Podnadpisi', 'addic7ed': 'Addic7ed'}
LIST, STYLE = 3500, 3602


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] subtitles: %s' % msg, level)


def enabled():
	from lumen import config
	return not config.skin_bool('lumen_streamsubs_off')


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


def known(play):
	"""The subtitles found earlier for this title, best first: [{file (full path), kind, sync, service, name}]."""
	folder = _folder(play)
	try:
		with open(os.path.join(folder, 'index.json'), encoding='utf-8') as f:
			entries = json.load(f)
	except (OSError, ValueError):
		return []
	found = [dict(e, file=os.path.join(folder, e['file'])) for e in entries if os.path.exists(os.path.join(folder, e['file']))]
	order = subs.rank()
	return sorted(found, key=lambda e: (order.get(e['kind'], 1), not e.get('sync')))


def save(play, got):
	"""Write one downloaded subtitle (subs.download()'s dict) into the title's folder; returns its index entry."""
	folder = _folder(play)
	os.makedirs(folder, exist_ok=True)
	entries = [dict(e, file=os.path.basename(e['file'])) for e in known(play)]
	same = sum(1 for e in entries if e['kind'] == got['kind'])
	name = LABEL[got['kind']] + (' %d' % (same + 1) if same else '') + ' (%s)' % SERVICES.get(got['service'], got['service'])
	name = re.sub(r'[\\/:*?"<>|.]', ' ', name) + '.es' + got['ext']
	with open(os.path.join(folder, name), 'w', encoding='utf-8') as f:
		f.write(got['text'])
	entry = {'file': name, 'kind': got['kind'], 'sync': got['sync'], 'service': got['service'], 'name': got['name']}
	entries.append(entry)
	with open(os.path.join(folder, 'index.json'), 'w', encoding='utf-8') as f:
		json.dump(entries, f)
	return dict(entry, file=os.path.join(folder, name))


def _release_name(params, playing):
	"""The release's file name, which a4k ranks results by: the source list's pick, else the stream URL's tail."""
	name = params.get('name') or ''
	if not name and playing:
		name = unquote(urlparse(playing).path.rsplit('/', 1)[-1])
	return name


def _api(params, playing):
	from lumen import plugin
	job = {'media': params['media'], 'tmdb_id': params['tmdb'], 'season': params.get('season'),
	       'episode': params.get('episode'), 'title': xbmc.getInfoLabel('VideoPlayer.TVShowTitle') or
	       xbmc.getInfoLabel('VideoPlayer.Title'), 'year': xbmc.getInfoLabel('VideoPlayer.Year')}
	return subs.search_api(playing, subs.describe(plugin.PROFILE, job, _release_name(params, playing)))


def _playing():
	try:
		return xbmc.Player().getPlayingFile() if xbmc.Player().isPlayingVideo() else ''
	except RuntimeError:
		return ''


def turn_on(entry, quiet=False):
	player = xbmc.Player()
	player.setSubtitles(entry['file'])
	player.showSubtitles(True)
	label = '%s · %s' % (LABEL.get(entry['kind'], 'Español'), SERVICES.get(entry['service'], entry['service']))
	log('turned on %s (%s)' % (os.path.basename(entry['file']), entry.get('name') or ''))
	if not quiet:
		xbmcgui.Dialog().notification(t('Spanish subtitles'), label, xbmcgui.NOTIFICATION_INFO, 3500, False)


def auto(params):
	"""action=stream_subs&media=&tmdb=&season=&episode=&name=: the stream that just started has no Spanish
	subtitles; find some and turn on the best."""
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
	if found:
		log('%s: using the %d found earlier' % (tag, len(found)))
	else:
		try:
			api = _api(params, playing)
			kept = subs.gather(api, subs.spanish_rows(api, tag), 1, tag, tries=AUTO_TRIES)
		except Exception as e:
			log('%s: search failed: %s' % (tag, e), xbmc.LOGWARNING)
			return
		for got in kept:
			save(play, got)
		found = known(play)
	if not found:
		log('%s: no Spanish subtitles found' % tag)
		return
	if _playing() != playing:  # the user moved on while we searched
		return
	turn_on(found[0])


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
	name = re.sub(r'\s*\(External\)$', '', track['name'])
	external = name != track['name']
	spanish = tracks._spanish(track)
	if spanish:
		kind = LABEL[tracks._kind(track)] if not track['forced'] else _language_name('es')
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
	hint = 'latam' if subs.LATAM_HINT.search(r.get('name') or '') else 'spain' if subs.SPAIN_HINT.search(r.get('name') or '') else ''
	l2 = [SERVICES.get(r['service_name'], r['service_name'])]
	if r.get('sync') == 'true':
		l2.append(t('Made for this file'))
	if hint:
		l2.append(t('Says %s') % LABEL[hint])
	if r.get('impaired') == 'true':
		l2.append(t('For the hard of hearing'))
	return {'kind': 'result', 'row': r, 'l1': r.get('name') or t('No name'), 'l2': ' · '.join(l2), 'section': t('Online')}


class Panel(xbmcgui.WindowXMLDialog):
	def __init__(self, *args, **kwargs):
		super().__init__(*args)
		self.play = kwargs['subject']
		self.params = kwargs['query']
		self.playing = _playing()
		self.rows, self.results, self.api = [], None, None
		self.busy = False
		self.style = False

	def onInit(self):
		self.list = self.getControl(LIST)
		self.setProperty('subs.title', xbmc.getInfoLabel('VideoPlayer.TVShowTitle') or xbmc.getInfoLabel('VideoPlayer.Title'))
		self.getControl(STYLE).setLabel(t('Sync and style'))
		self._fill()
		self.list.selectItem(next((i for i, r in enumerate(self.rows) if r.get('on')), 0))
		self.setFocusId(LIST)
		if self.params.get('search'):  # the player's Download subtitles button
			self.list.selectItem(next((i for i, r in enumerate(self.rows) if r['kind'] == 'search'), 0))
			self._search()

	def _fill(self, keep=None):
		tracks, active = _tracks()
		rows = [{'kind': 'off', 'l1': t('Off'), 'l2': '', 'on': '' if active is not None else '1', 'section': t('In the video')}]
		rows += [_track_row(tr, active) for tr in tracks]
		if self.results is None:
			rows.append({'kind': 'search', 'l1': t('Search online'), 'l2': t('Spanish subtitles from your a4kSubtitles services'),
			             'section': t('Online')})
		else:
			rows += [_result_row(r) for r in self.results]
			if not self.results:
				rows.append({'kind': 'none', 'l1': t('Nothing found online'), 'l2': '', 'section': t('Online')})
		self.rows = rows
		now = next((r for r in rows if r.get('on') and r['kind'] == 'track'), None)
		self.setProperty('subs.now', now['l1'] if now else t('No subtitles'))
		pos = self.list.getSelectedPosition()
		self.list.reset()
		for r in rows:
			li = xbmcgui.ListItem(r['l1'])
			li.setProperties({k: r.get(k, '') for k in ('kind', 'l1', 'l2', 'on', 'section')})
			r['li'] = li
			self.list.addItem(li)
		self.list.selectItem(keep if keep is not None else max(0, pos))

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
		player = xbmc.Player()
		if row['kind'] == 'off':
			player.showSubtitles(False)
			self.close()
		elif row['kind'] == 'track':
			player.setSubtitleStream(row['index'])
			player.showSubtitles(True)
			self.close()
		elif row['kind'] == 'search':
			self._search()
		elif row['kind'] == 'result':
			self._get(row)

	def _status(self, text):
		self.setProperty('subs.busy', text)

	def _search(self):
		if self.busy:
			return
		self.busy = True
		self._status(t('Searching…'))
		threading.Thread(target=self._search_thread, daemon=True).start()

	def _search_thread(self):
		try:
			self.api = _api(self.params, self.playing)
			self.results = subs.spanish_rows(self.api, _key(self.play))
		except Exception as e:
			log('search failed: %s' % e, xbmc.LOGWARNING)
			self.results = []
		self.busy = False
		self._status('')
		first = next((i for i, r in enumerate(self.rows) if r['kind'] == 'search'), None)
		self._fill(keep=first)

	def _get(self, row):
		self.busy = True
		row['li'].setProperty('l2', t('Downloading…'))
		threading.Thread(target=self._get_thread, args=(row,), daemon=True).start()

	def _get_thread(self, row):
		got = None
		try:
			got = subs.download(self.api, row['row'], _key(self.play))
		except Exception as e:
			log('download failed: %s' % e, xbmc.LOGWARNING)
		self.busy = False
		if not got:
			row['li'].setProperty('l2', t('Could not download it: try another'))
			return
		entry = save(self.play, got)
		if _playing() == self.playing:
			turn_on(entry)
		self.close()


def panel(params):
	"""action=subtitles: the player's Subtitles button. Without a TMDb id (not played through POV) it lists the
	tracks, and Search online finds nothing."""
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
