"""The card in focus on Home keeps its light when Kodi's library changes.

Kodi tells its Home of every change, a song's play count too, and that makes the cards of all rows anew; the one in focus then stays
small and dark in its ring, as the row takes it for lit. The skin's window 1187 gives the row its focus once more, in one frame (tools/build_pages.py
lights_again()). While Home isn't there it is only noted, in the property lumen.unlit: Home sees to it as it opens."""
import json
import threading

import xbmc
import xbmcgui

from lumen import config

NOTED, WINDOW, NOWHERE = 'lumen.unlit', 1187, 9016  # that: a button of Home's that does nothing (tools/build_pages.py)
BELOW = 10  # times
_lock, _thread, _latest = threading.Lock(), None, None


def told(method, data):
	global _thread
	if method.endswith(('OnScanStarted', 'OnCleanStarted')) or config.skin_before(0, 84) or not config.lumen_skin():
		return
	try:
		if (json.loads(data or '{}') or {}).get('transaction'):  # one of many: Kodi's Home waits for the last too
			return
	except (ValueError, AttributeError):
		pass
	with _lock:
		xbmcgui.Window(10000).setProperty(NOTED, '1')
		if not (_thread and _thread.is_alive()):
			_thread = threading.Thread(target=_light, name='lumen-relight', daemon=True)
			_thread.start()


def rows(full, of):
	"""Home's Music tab gets or loses rows: these places of so many have cards then. The rows below move, and Kodi leaves the one in focus wherever that
	takes it, with the ring round nothing. The window has the page go to it as well. While a page of the music lies over Home it is done below that, so nothing of it is seen."""
	global _latest
	if not config.skin_before(0, 84):
		_latest = full, of
		threading.Thread(target=_settle, args=(_latest,), name='lumen-rows', daemon=True).start()


def _settle(this):
	full, of = this
	monitor, seen, below = xbmc.Monitor(), 0, 0
	there = ' + '.join(['String.IsEqual(Window(Home).Property(lumen.page),music)'] + [
		'%sString.IsEmpty(Container(9901).ListItemAbsolute(%d).Property(path))' % ('!' if n in full else '', n) for n in range(of)])
	while _latest is this and not monitor.waitForAbort(.1 if seen else .3):  # Home may come much later: the player is there
		if config.in_front(10000) and not xbmc.getCondVisibility('System.HasActiveModalDialog') and xbmc.getCondVisibility(there):
			seen += 1
			if seen > 2:  # and has drawn them
				return xbmc.executebuiltin('ActivateWindow(%d)' % WINDOW)
		else:
			seen = 0
			# what Home's rows have can't be asked while a dialog is over it: again for as long as they take to load
			if below < BELOW and config.in_front(10000) and xbmc.getCondVisibility('Window.IsActive(1180) + !String.IsEmpty(Window(Home).Property(lumen.mus.at))'):
				below += 1
				_again()


def _again():
	"""What the window does, on Home under a dialog: SetFocus would go to that."""
	home = xbmcgui.Window(10000)
	try:
		id = home.getFocusId()
	except RuntimeError:  # nothing has it
		return
	if id in range(2601, 2700):
		home.setFocusId(NOWHERE)
		home.setFocusId(id)


def _light():
	monitor, home = xbmc.Monitor(), xbmcgui.Window(10000)
	wait, covered = .1, False  # Kodi's Home hears of it at the same time, and is to be first
	while not monitor.waitForAbort(wait):
		with _lock:
			if not home.getProperty(NOTED) or not config.in_front(10000):
				global _thread
				_thread = None
				return
		over = xbmc.getCondVisibility('System.HasActiveModalDialog')
		if over or covered:  # SetFocus would go to that, also while it closes
			wait, covered = .4, over
			continue
		xbmc.executebuiltin('ActivateWindow(%d)' % WINDOW)
		wait = .4
