"""When a source has no audio in the title's original language (a dubbed-only release): say so as it starts.

tracks.py finds it (every audio track's language known, none the original one from TMDb, with Settings > Playback >
Original language audio on). A stream Lumen's source list handed over gets Skip Intro's pill: "No English audio
· Try another source"; OK swaps it like buffering.py does (starts where you were), and the automatic pick puts
sources with the original language first (fallback.audio_rank: what a check found inside, else the release name).
Anything else (a downloaded file, a source POV picked by itself) gets a notification. Once per video.
Setting: Playback > Warn when the original audio is missing (lumen_origaudio_off).
"""
import threading
import time

import xbmc
import xbmcgui

from lumen import config, curtain
from lumen.lang import t

WAIT_FOR_FREE = 90  # seconds after the start to find a moment with nothing else on the video
SHOW_FOR = 15


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] original audio: %s' % msg, level)


def enabled():
	return not config.skin_bool('lumen_origaudio_off')


def name(language):
	"""The language's name inside a sentence, in Lumen's language ('English', 'inglés')."""
	from lumen import lang, probe
	english = probe.LANGS.get(probe.LANGS2.get(language, language), '') or xbmc.convertLanguage(language, xbmc.ENGLISH_NAME) or language
	shown = t(english)
	return shown[:1].lower() + shown[1:] if lang.ui_spanish() else shown


def warn(play, source, missing):
	"""play: the service's play dict; source: releases.pending(play) (what the source list handed over) or None;
	missing: tracks.missing_original()."""
	if not enabled():
		return
	player = xbmc.Player()
	try:
		url = player.getPlayingFile()
	except RuntimeError:
		return
	swappable = bool(source and source.get('meta') and url.startswith(('http://', 'https://'))
	                 and time.time() - source.get('t', 0) < 600)
	threading.Thread(target=_warn, args=(player, url, dict(play), source if swappable else None, missing),
	                 daemon=True, name='lumen-origaudio').start()


def _warn(player, url, play, source, missing):
	from lumen import buffering
	monitor = xbmc.Monitor()
	started = time.time()

	def playing():
		try:
			return player.isPlayingVideo() and player.getPlayingFile() == url
		except RuntimeError:
			return False

	def wait(seconds):
		return monitor.waitForAbort(seconds)

	if wait(3):
		return
	while not buffering.free() or xbmc.getCondVisibility('Player.Caching'):
		if not playing() or time.time() - started > WAIT_FOR_FREE or wait(1):
			return
	if not playing():
		return
	language = name(missing['want'])
	heard = ', '.join(name(h) for h in missing['heard'])
	if not source:
		log('no %s audio (%s): notification' % (missing['want'], heard))
		xbmcgui.Dialog().notification(t('No %s audio') % language, t('This source has only: %s') % heard,
		                              xbmcgui.NOTIFICATION_INFO, 8000, False)
		return
	choice = buffering.pill(player, t('No %s audio') % language, t('Try another source'), playing, wait, SHOW_FOR)
	log('no %s audio (%s): pill %s' % (missing['want'], heard, choice or 'gone'))
	if choice == 'skip':
		buffering.switch(player, play, source, why={'want': missing['want'], 'heard': missing['heard']})
	elif choice == 'stop':
		curtain.stop(player)
