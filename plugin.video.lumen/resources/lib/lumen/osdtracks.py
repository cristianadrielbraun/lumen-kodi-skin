"""The player's track popovers (skin: Includes_LumenTracks.xml, written by tools/build_osd_tracks.py).

Kodi's skins can list neither the audio nor the subtitle tracks, nor switch to one by its index. While the player
controls (VideoOSD) are open, a thread of Lumen's service publishes both lists as Home window properties and
applies what is picked from them:
    lumen.osd.<kind>.<n> / .<n>.on / .<n>.id, lumen.osd.<kind>.active, lumen.osd.<kind>.rows   (kind: subs | audio)
    lumen.osd.pick = <kind>:<id>, set by the skin; id is a track index, or 'off' for subtitles.
The icons' OK sets <kind>:next: the next row, round (Kodi's own NextSubtitle / AudioNextLanguage would also show
its notification over the popover; they are the fallback when the lists can't be read).
"""
import re
import threading

import xbmc
import xbmcgui

from lumen.lang import t

ROWS, VISIBLE = 16, 8  # as in tools/build_osd_tracks.py
EVERY = 0.1  # seconds between looks while the controls are open
IDLE_EVERY = 20  # loops between looks while they are closed (2 s), so the popover is ready when they open
GENERIC = re.compile(r'^\s*(forced|forzados?|sdh|cc|full|completos?|default|subtitles?|subt[ií]tulos?|audio|stereo|'
                     r'mono|surround|\d\.\d)\s*$', re.I)
PICK = 'lumen.osd.pick'


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] osd tracks: %s' % msg, level)


def _channels(n):
	return {1: 'Mono', 2: '2.0', 3: '2.1', 6: '5.1', 7: '6.1', 8: '7.1'}.get(n or 0, '')


def audio_label(s):
	from lumen import streamsubs
	from lumen import probe
	name = (s.get('name') or '').strip()
	language = (s.get('language') or '').lower()
	english = probe.LANGS.get(probe.LANGS2.get(language, language), '')
	parts = [streamsubs._language_name(language), _channels(s.get('channels'))]
	if name and not GENERIC.match(name) and name.lower() not in (parts[0].lower(), english.lower(), language):
		parts.append(name)
	if s.get('isimpaired'):
		parts.append(t('Audio description'))
	return ' · '.join(p for p in parts if p)


def snapshot():
	"""{'subs': [(id, label, on)], 'audio': [...]}, or None when nothing is playing."""
	from lumen import streamsubs, tracks
	player = tracks._video_player()
	if player is None:
		return None
	props = tracks._rpc('Player.GetProperties', playerid=player,
	                    properties=['audiostreams', 'currentaudiostream']) or {}
	current = (props.get('currentaudiostream') or {}).get('index')
	audio = [(str(s['index']), audio_label(s), s['index'] == current) for s in props.get('audiostreams') or []]
	subs_tracks, active = streamsubs._tracks()
	subs = [('off', t('Off'), active is None)]
	for track in subs_tracks:
		if GENERIC.match(track['name'] or ''):
			track = dict(track, name='')  # "Forced", "SDH"...: said below, in Lumen's words
		row = streamsubs._track_row(track, active)
		extra = [p for p in (t('Forced') if track['forced'] else '', t('For the hard of hearing') if track['impaired'] else '') if p]
		label = ' · '.join([row['l1']] + [e for e in extra if e not in row['l1']])
		subs.append((str(track['index']), label, track['index'] == active))
	return {'subs': subs, 'audio': audio}


def publish(state):
	home = xbmcgui.Window(10000)
	for kind in ('subs', 'audio'):
		rows = ((state or {}).get(kind) or [])[:ROWS]
		for n, (rid, label, on) in enumerate(rows, 1):
			home.setProperty('lumen.osd.%s.%d' % (kind, n), label)
			home.setProperty('lumen.osd.%s.%d.id' % (kind, n), rid)
			home.setProperty('lumen.osd.%s.%d.on' % (kind, n), '✓' if on else '')
		for n in range(len(rows) + 1, ROWS + 1):
			for suffix in ('', '.id', '.on'):
				home.clearProperty('lumen.osd.%s.%d%s' % (kind, n, suffix))
		active = next((n for n, r in enumerate(rows, 1) if r[2]), None)
		home.setProperty('lumen.osd.%s.active' % kind, str(active) if active else '')
		home.setProperty('lumen.osd.%s.rows' % kind, str(min(len(rows), VISIBLE)) if rows else '')


def _next(kind, state):
	"""The row after the active one, round (subtitles: Off, then each track); None if the lists aren't known."""
	rows = (state or {}).get(kind) or []
	if len(rows) < 2:
		return None
	at = next((i for i, r in enumerate(rows) if r[2]), -1)
	return rows[(at + 1) % len(rows)][0]


def apply(pick, state=None):
	"""pick: <kind>:<id>, or <kind>:next (the icon's OK: Kodi's own cycling shows a notification over the popover)."""
	kind, _, rid = pick.partition(':')
	player = xbmc.Player()
	if rid == 'next':
		rid = _next(kind, state or snapshot())
		if rid is None:
			xbmc.executebuiltin('Action(%s)' % ('NextSubtitle' if kind == 'subs' else 'AudioNextLanguage'))
			return
	try:
		if kind == 'subs':
			if rid == 'off':
				player.showSubtitles(False)
			else:
				player.setSubtitleStream(int(rid))
				player.showSubtitles(True)
		elif kind == 'audio':
			player.setAudioStream(int(rid))
		log('picked %s' % pick)
	except (ValueError, RuntimeError) as e:
		log('pick %s failed: %s' % (pick, e), xbmc.LOGWARNING)


class Watcher(threading.Thread):
	"""Runs while a video plays (service.py starts it in onAVStarted and stops it when playback ends)."""

	def __init__(self):
		super().__init__(name='lumen-osd-tracks', daemon=True)
		self.done = threading.Event()

	def abort(self):
		self.done.set()

	def run(self):
		home = xbmcgui.Window(10000)
		shown, idle = None, 0
		while not self.done.wait(EVERY):
			try:
				pick = home.getProperty(PICK)
				if pick:
					home.clearProperty(PICK)
					apply(pick, shown)
					xbmc.sleep(120)  # let the player switch before reading it back
				idle += 1
				if not xbmc.getCondVisibility('Window.IsVisible(videoosd)') and idle < IDLE_EVERY and not pick:
					continue  # controls closed: a look every 2 s, so the popover is ready when they open
				idle = 0
				state = snapshot()
				if state != shown:
					publish(state)
					shown = state
			except Exception as e:
				log('failed: %s' % e, xbmc.LOGWARNING)
				self.done.wait(2)
		publish(None)
