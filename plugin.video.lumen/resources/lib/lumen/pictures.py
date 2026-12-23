"""Pictures in Kodi's own cache before they are shown: from there one is on screen a moment after it is wanted, from TMDb's server only
once it has been downloaded, made smaller and saved.

A card the focus rests on: its page's (warm.py). A row whose titles changed (refresh.py): the new ones' posters, so that moving along
the row finds them there. One at a time, and only while nobody presses a key and nothing plays: they are for later. The first cards of
every row first, and no more than MOST in all: on Lumen's first start each poster is new.
"""
import heapq
import threading
from urllib.parse import quote

import xbmc
import xbmcvfs

from lumen import cards, config

QUIET = 3  # seconds without a key before the next one is fetched
PAUSE = 0.1  # seconds between two: Kodi's other work comes first
SCREEN = 8  # about as many cards as a row shows at once
MOST = 300
LOST = 3  # that many failed, one after the other: no connection
_waiting, _lock = [], threading.Lock()  # [(how far along its row in screens, count, address)], a heap
_state = {'count': 0, 'working': False}


def keep(url):
	"""Have Kodi fetch a picture into its cache, as if it had been shown; one that is there already costs next to nothing. Whether it
	could."""
	if not (url or '').startswith('http'):
		return False
	picture = xbmcvfs.File('image://%s/' % quote(url, safe=''))
	try:
		return picture.size() > 0
	finally:
		picture.close()


def row(new, old):
	"""A row's titles changed from old to new: the posters that weren't in it are fetched when there is time. Only in the service, and for
	Lumen's skin."""
	if not config.service or not config.lumen_skin():
		return
	lite, limit = config.lite(), config.row_limit()
	posters = lambda items: [cards.art(it, lite).get('poster') for it in items]
	had = set(posters(old))
	with _lock:
		for n, url in enumerate(posters(new[:limit])):
			if url and url not in had:
				_state['count'] += 1
				heapq.heappush(_waiting, (n // SCREEN, _state['count'], url))
		if len(_waiting) > MOST:
			_waiting[:] = heapq.nsmallest(MOST, _waiting)
		if not _waiting or _state['working']:
			return
		_state['working'] = True
	threading.Thread(target=_work, name='lumen-posters', daemon=True).start()


def _work():
	monitor, player, done, lost = xbmc.Monitor(), xbmc.Player(), 0, 0
	while not monitor.waitForAbort(PAUSE):
		if xbmc.getGlobalIdleTime() < QUIET or player.isPlaying():
			monitor.waitForAbort(1)
			continue
		with _lock:
			if lost == LOST:
				_waiting.clear()
			if not _waiting:
				_state['working'] = False
				break
			url = heapq.heappop(_waiting)[2]
		if keep(url):
			done, lost = done + 1, 0
		else:
			lost += 1
	xbmc.log('[lumen] %d posters fetched ahead' % done, xbmc.LOGINFO)
