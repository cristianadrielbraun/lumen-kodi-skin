"""When a stream keeps buffering: a pill at Skip Intro's spot offers another source, and starts it where you were.

Watches a video that Lumen's source list handed to POV (releases.picked: Lumen knows which source it is, so it can
skip it), streamed (not a downloaded file), with Lumen's skin. Kodi says when playback waits for the stream
(Player.Caching); a wait right after a seek or the start is normal and doesn't count.

The pill shows after STALLS waits of STALL_MIN seconds or more within WINDOW seconds, after one wait of LONG
seconds, or after STALLED_FOR seconds of waiting within WINDOW (script-lumen-skip.xml, the Skip Intro pill; one of
Lumen's cards at a time, upnext.CARD_LOCK). OK: the source is noted as failed (fallback.py), the title opens again with
Lumen's automatic pick (the most similar source: quality, then release group, then subtitles in your language), and
POV starts it where this one was (Window(Home).Property(lumen.resume), read by the POV patch, povpatch.py; the
service seeks there itself if POV didn't). Back: not again for this video. Ignored for SHOW_FOR seconds: it goes,
and comes back only after as many waits again (MAX_OFFERS a video). Not in the last END_GAP seconds.
Setting: Sources > Offer another source when buffering (lumen_buffer_off).
"""
import json
import threading
import time

import xbmc
import xbmcgui

from lumen import config, curtain
from lumen.lang import t

GRACE = 20  # seconds after the start when waiting is normal
SEEK_GRACE = 6  # seconds after a seek
STALL_MIN = 2  # a wait shorter than this doesn't count
STALLS, WINDOW, LONG, STALLED_FOR = 3, 180, 12, 25
SHOW_FOR = 12
MAX_OFFERS = 3
END_GAP = 120
RESUME = 'lumen.resume'  # Home window property: {key, percent, time, t}, the start point of the next source
RESUME_KEEP = 15 * 60


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] buffering: %s' % msg, level)


def enabled():
	return not config.skin_bool('lumen_buffer_off')


class Watcher(threading.Thread):
	"""Follows one streamed video; ends when it ends, is stopped, or another starts (abort())."""

	def __init__(self, player, play, source, monitor):
		super().__init__(daemon=True, name='lumen-buffering')
		self.player, self.play, self.source, self.monitor = player, play, source, monitor
		self.aborted = threading.Event()

	def abort(self):
		self.aborted.set()

	def _wait(self, seconds):
		return self.aborted.wait(seconds) or self.monitor.abortRequested()

	def _playing(self):
		try:
			return not self.aborted.is_set() and self.player.isPlayingVideo()
		except RuntimeError:
			return False

	def run(self):
		try:
			self._run()
		except Exception as e:
			log('failed: %s' % e, xbmc.LOGWARNING)

	def _run(self):
		started = time.time()
		stalls = []  # (end time, seconds) of the waits that count
		since = None  # the wait going on: when it began
		offers = 0
		while not self._wait(0.5):
			if not self._playing():
				return
			caching = xbmc.getCondVisibility('Player.Caching') and not xbmc.getCondVisibility('Player.Paused')
			now = time.time()
			if caching and since is None:
				fresh = now - started < GRACE or xbmc.getCondVisibility('Player.HasPerformedSeek(%d)' % SEEK_GRACE)
				since = None if fresh else now
			elif not caching and since is not None:
				if now - since >= STALL_MIN:
					stalls.append((now, now - since))
					log('waited %.0f s for the stream' % (now - since))
				since = None
			stalls = [s for s in stalls if now - s[0] < WINDOW]
			waiting = now - since if since is not None else 0
			due = (len(stalls) + (1 if waiting >= STALL_MIN else 0) >= STALLS or waiting >= LONG
			       or sum(s[1] for s in stalls) + waiting >= STALLED_FOR)
			if not due:
				continue
			try:
				pos, total = self.player.getTime(), self.player.getTotalTime()
			except RuntimeError:
				return
			if total and total - pos < END_GAP:
				continue
			if not self._free():
				continue
			offers += 1
			choice = self._offer()
			log('pill: %s (%d waits, %.0f s waiting)' % (choice or 'gone', len(stalls), sum(s[1] for s in stalls) + waiting))
			if choice == 'skip':
				switch(self.player, self.play, self.source)
				return
			if choice == 'stop':
				curtain.stop(self.player)
				return
			if choice == 'cancel' or offers >= MAX_OFFERS:
				return
			stalls, since = [], None  # ignored: only after as many waits again

	def _free(self):
		return free()

	def _offer(self):
		"""The pill: 'skip' (OK), 'cancel' (Back), 'stop', or None (it went by itself)."""
		return pill(self.player, t('Keeps buffering'), t('Try another source'), self._playing, self._wait)


def free():
	"""Nothing else on the video: no menu, no player controls, no dialog."""
	return not xbmc.getCondVisibility('Window.IsActive(videoosd) | System.HasActiveModalDialog | '
	                                  'System.HasVisibleModalDialog | Window.IsActive(fullscreeninfo)')


def pill(player, why, action, playing, wait, show_for=SHOW_FOR):
	"""Skip Intro's pill, saying "why · action", for show_for seconds: 'skip' (OK), 'cancel' (Back), 'stop', or None
	(it went by itself, the video ended, or another of Lumen's cards is showing). playing(): still worth showing;
	wait(seconds): True to stop waiting."""
	from lumen import upnext
	if not upnext.CARD_LOCK.acquire(blocking=False):  # Skip Intro or Up Next is showing
		return None
	try:
		card = upnext.Card(upnext.SKIP_XML, upnext._addon_path(), 'Default', '1080i', focus=upnext.SKIP, player=player)
		card.setProperty('skip.label', '[COLOR 8C141418]%s  ·  [/COLOR]%s' % (why, action))

		def tick():
			card.ready.wait(5)
			end = time.time() + show_for
			while not card.closed:
				if time.time() > end or not playing() or wait(0.25):
					card.close()
					return

		ticker = threading.Thread(target=tick, daemon=True)
		ticker.start()
		try:
			card.doModal()
		finally:
			card.closed = True
			card.ready.set()  # a timer still waiting for the window lets go
			ticker.join(2)  # before the window goes: its timer reads it
			choice = card.choice
			del card
		return choice
	finally:
		upnext.CARD_LOCK.release()


def switch(player, play, source, why=None):
	"""Stop this source and start the most similar other one where this one was. why: more about what to avoid, for
	fallback.candidates (the audio: {'want': original language, 'heard': [languages in this one]})."""
	from lumen import fallback, povhost
	meta = source['meta']
	try:
		pos, total = player.getTime(), player.getTotalTime()
	except RuntimeError:
		pos, total = 0, 0
	home = xbmcgui.Window(10000)
	if total > 0:
		home.setProperty(RESUME, json.dumps({'key': fallback.title_key(meta), 'percent': pos / total * 100.0,
		                                     'time': pos, 't': time.time()}))
	fallback.swap(meta, source.get('file'))
	fallback.note(meta, source.get('file'), retry=dict(why or {}, bucket=source.get('bucket'), group=source.get('group')))
	log('switching from %s at %.0f s' % (source.get('name'), pos))
	curtain.again()
	xbmc.sleep(300)  # it has come over the video
	xbmcgui.Dialog().notification(t('Trying another source'), t('It starts where you were.'), xbmcgui.NOTIFICATION_INFO, 5000, False)
	player.stop()
	for _ in range(50):
		if not player.isPlaying():
			break
		xbmc.sleep(200)
	xbmc.sleep(500)
	home.clearProperty('lumen.dl.mode')
	home.setProperty('lumen.autopick', fallback.title_key(meta))
	params = {'mode': 'play_media', 'mediatype': meta['media'], 'tmdb_id': meta['tmdb']}
	if meta['media'] == 'episode':
		params.update(season=meta['season'], episode=meta['episode'])
	povhost.start(**params)


def resumed(player, play):
	"""A video started: if it is the title Lumen switched away from, check it starts where the old source was (POV
	does it through its patch; without the patch, or if POV asked and you chose the start, seek there), then forget."""
	from lumen import fallback
	home = xbmcgui.Window(10000)
	try:
		data = json.loads(home.getProperty(RESUME) or '{}')
	except ValueError:
		data = {}
	if not data:
		return
	if time.time() - data.get('t', 0) > RESUME_KEEP:
		home.clearProperty(RESUME)
		return
	if data.get('key') != fallback.title_key(play):
		return
	home.clearProperty(RESUME)
	for _ in range(20):  # the position is known a moment after the start
		try:
			if player.getTotalTime() > 0:
				break
		except RuntimeError:
			return
		xbmc.sleep(250)
	try:
		now = player.getTime()
		if now < data['time'] - 20:
			player.seekTime(max(data['time'] - 3, 0))
			log('seeked to %.0f s (the new source started at %.0f s)' % (data['time'], now))
	except RuntimeError:
		pass
