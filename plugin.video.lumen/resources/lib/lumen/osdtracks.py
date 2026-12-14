"""The player's track popovers (skin: Includes_LumenTracks.xml, written by tools/build_osd_tracks.py).

Kodi's skins can list neither the audio nor the subtitle tracks, nor switch to one by its index. While the player
controls (VideoOSD) are open, a thread of Lumen's service publishes both lists as Home window properties and
applies what is picked from them:
    lumen.osd.<kind>.<n> / .<n>.on / .<n>.id, lumen.osd.<kind>.active, lumen.osd.<kind>.rows   (kind: subs | audio)
    lumen.osd.pick = <kind>:<id>, set by the skin; id is a track index, or 'off' for subtitles.
While an icon has focus, its popover's list is kept on the active row (follow(): Control.Move), so cycling scrolls
along and Up lands on it. The icons' OK sets <kind>:next: the next row, round. The check mark moves at once; the
player switches SETTLE seconds after the last press, since each switch stalls the picture a moment and skipping five
tracks shouldn't stall it five times. (Kodi's own NextSubtitle / AudioNextLanguage would also show its notification
over the popover; they are the fallback when the lists can't be read.)
"""
import re
import threading
import time

import xbmc
import xbmcgui

from lumen.lang import t

ROWS, VISIBLE = 40, 8  # as in tools/build_osd_tracks.py
EVERY = 0.1  # seconds between looks while the controls are open
IDLE_EVERY = 20  # loops between looks while they are closed (2 s), so the popover is ready when they open
GENERIC = re.compile(r'^\s*(forced|forzados?|sdh|cc|full|completos?|default|subtitles?|subt[ií]tulos?|audio|stereo|'
                     r'mono|surround|\d\.\d)\s*$', re.I)
PICK = 'lumen.osd.pick'
SETTLE = 1.0  # seconds after the last OK on an icon before the track really switches
LISTS = {'subs': 7401, 'audio': 7501}  # the popovers' lists (tools/build_osd_tracks.py)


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


def _with_active(state, kind, rid):
	"""state with row rid of kind marked active (what was just picked, before the player reports it)."""
	if not state or not state.get(kind):
		return state
	state = dict(state)
	state[kind] = [(r[0], r[1], r[0] == rid) for r in state[kind]]
	return state


def apply(pick, state=None):
	"""pick: <kind>:<id>, or <kind>:next (the icon's OK: Kodi's own cycling shows a notification over the popover).
	Returns (kind, id) switched to, or None."""
	kind, _, rid = pick.partition(':')
	player = xbmc.Player()
	if rid == 'next':
		rid = _next(kind, state or snapshot())
		if rid is None:
			xbmc.executebuiltin('Action(%s)' % ('NextSubtitle' if kind == 'subs' else 'AudioNextLanguage'))
			return None
	try:
		if kind == 'subs':
			if rid == 'off':
				player.showSubtitles(False)
			else:
				player.setSubtitleStream(int(rid))
				player.showSubtitles(True)
		elif kind == 'audio':
			player.setAudioStream(int(rid))
		log('picked %s: %s' % (pick, rid))
		return kind, rid
	except (ValueError, RuntimeError) as e:
		log('pick %s failed: %s' % (pick, e), xbmc.LOGWARNING)
	return None


def follow(state, wait):
	"""Moves each popover's list to its active row, unless the user is in that list. wait: {kind: loops to let a
	move land before looking again}."""
	for kind, lst in LISTS.items():
		if wait.get(kind):
			wait[kind] -= 1
			continue
		active = next((n for n, r in enumerate((state or {}).get(kind) or [], 1) if r[2]), None)
		if not active or xbmc.getCondVisibility('Control.HasFocus(%d)' % lst):
			continue
		try:
			now = int(xbmc.getInfoLabel('Container(%d).CurrentItem' % lst) or 0)
		except ValueError:
			continue
		if now and now != active:
			xbmc.executebuiltin('Control.Move(%d,%d)' % (lst, active - now))
			wait[kind] = 3


class Watcher(threading.Thread):
	"""Runs while a video plays (servicemain.py starts it in onAVStarted and stops it when playback ends)."""

	def __init__(self):
		super().__init__(name='lumen-osd-tracks', daemon=True)
		self.done = threading.Event()

	def abort(self):
		self.done.set()

	def run(self):
		home = xbmcgui.Window(10000)
		shown, idle, wait = None, 0, {}
		pending = {}  # kind: (id, time of the last OK): cycling with OK switches once the presses stop (SETTLE)
		marked = {}  # kind: (id, until): shown as active while the player catches up
		while not self.done.wait(EVERY):
			try:
				now = time.time()
				pick = home.getProperty(PICK)
				if pick:
					home.clearProperty(PICK)
					kind, _, rid = pick.partition(':')
					if rid == 'next':
						rid = _next(kind, shown)
						if rid is None:  # the lists aren't known: Kodi's own cycling
							apply(pick, shown)
						else:  # move the check mark now, switch later: each switch stalls the picture a moment
							pending[kind] = (rid, now)
					else:  # picked from the list: at once
						pending.pop(kind, None)
						apply(pick, shown)
					if rid is not None:
						marked[kind] = (rid, now + SETTLE + 2)
						shown = _with_active(shown, kind, rid)
						publish(shown)
				for kind, (rid, when) in list(pending.items()):
					if now - when >= SETTLE:
						del pending[kind]
						apply('%s:%s' % (kind, rid), shown)
						marked[kind] = (rid, now + 2)
				idle += 1
				if not xbmc.getCondVisibility('Window.IsVisible(videoosd)') and idle < IDLE_EVERY and not pick:
					continue  # controls closed: a look every 2 s, so the popover is ready when they open
				idle = 0
				state = snapshot()
				for kind, (rid, until) in list(marked.items()):
					if now > until and kind not in pending:
						del marked[kind]
					else:
						state = _with_active(state, kind, rid)
				if state != shown:
					publish(state)
					shown = state
				if xbmc.getCondVisibility('Window.IsVisible(videoosd)'):
					follow(shown, wait)
			except Exception as e:
				log('failed: %s' % e, xbmc.LOGWARNING)
				self.done.wait(2)
		publish(None)
