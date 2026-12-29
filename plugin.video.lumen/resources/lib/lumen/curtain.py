"""The curtain: the title's picture and logo, on the screen from Play until the video is there (skin.lumen: Includes_LumenCurtain.xml has
its properties).

A click on Play raises it in the skin, at once; a play that starts here does it with begin(). Everything in between only says what is going on
(step()). It has one owner, who takes it away when nothing gets played: the value of Window(Home).Property(lumen.curtain) says whose it is, so that a
play that ends late doesn't take away the next one's. Once a video shows, the service does (servicemain.py onAVStarted), whoever played it.

What it showed stays known while that video plays, as Stop brings it back for a moment (the skin's Custom_1164); forget() ends that.
"""
import threading
import time

import xbmc
import xbmcgui

UP = 'lumen.curtain'
ABOUT = ('art', 'logo', 'title', 'translated', 'code', 'name', 'at')
DOING = ('head', 'src', 'note', 'count')
WAY = ('from', 'over')  # the way back: the page Play was on, whether it is time for it
SHOWN = UP + '.shown'  # when a video last came out of it
BACK = 'back'  # the video is being stopped: the skin raised it, and takes it away
LEFT = 'lumen.stopping'  # Home window property: the video that was left and is still open, paused, until the skin stops it


def _home():
	return xbmcgui.Window(10000)


def _put(home, names, values):
	for name in names:
		home.setProperty('%s.%s' % (UP, name), str(values.get(name) or ''))


def up():
	"""Whose it is, '' while there is none (or only the one of a video being stopped)."""
	whose = _home().getProperty(UP)
	return '' if whose == BACK else whose


def begin(step='search', **about):
	"""Raise it, with what it shows (ABOUT). Returns whose it is."""
	home, whose = _home(), '%.3f' % time.time()
	_put(home, ABOUT, about)
	_put(home, DOING + WAY, {})
	home.setProperty(UP + '.step', step)
	home.setProperty(UP, whose)
	return whose


def of(meta, step='search'):
	"""The one that is up, for the title POV is about to look for (its meta); raised if there is none. What a click couldn't know of an episode is
	added: a show's Play has its next one."""
	home, episode = _home(), meta.get('mediatype') == 'episode'
	about = {'art': meta.get('fanart') or meta.get('fanart2'), 'logo': meta.get('clearlogo'), 'title': meta.get('title')}
	if episode:
		about.update(code='S%s · E%s' % (meta.get('season'), meta.get('episode')), name=meta.get('ep_name'))
	whose = up()
	if not whose:
		return begin(step, **about)
	if not home.getProperty(UP + '.name'):
		_put(home, ('code', 'name'), about)
	for name in ('art', 'title'):
		if not home.getProperty('%s.%s' % (UP, name)):
			_put(home, (name,), about)
	return whose


def of_page(media, name=''):
	"""For a file of yours that was chosen in a list (files.py): as Play raises it on the page the list was opened from, or on a card's menu.
	media: movie, episode, or tv (a show's own page). name: what it is called, if it isn't the title itself."""
	home, seen = _home(), xbmc.getCondVisibility
	of = lambda what: home.getProperty('lumen.' + what)
	if media == 'movie':
		return begin('file', art=of('movie.fanart'), logo=of('movie.logo'), title=of('movie.title'), translated=of('movie.translated'), name=name,
		             at='movie' if seen('Window.IsVisible(1154)') else 'card')
	if media == 'tv':
		return begin('file', art=of('show.fanart'), logo=of('show.logo'), title=of('show.title'), translated=of('show.translated'), name=name, at='show')
	page = seen('Window.IsVisible(1155)')
	whose = begin('file', art=page and of('ep.still') or of('show.fanart'), logo=of('show.logo'), title=of('show.title'), code=of('ep.code'),
	              name=name or of('ep.title'), at='ep' if page else 'card')
	home.setProperty(UP + '.from', 'ep' if page else '')
	return whose


def again():
	"""The same title once more: what is there stays, under another owner."""
	home = _home()
	if home.getProperty(UP + '.art'):
		home.clearProperty(UP + '.over')
		step('search')
		home.setProperty(UP, '%.3f' % time.time())


def step(name, **doing):
	"""What is going on now; for open what of (DOING)."""
	home = _home()
	if doing or name == 'search':
		_put(home, DOING, doing)
	home.setProperty(UP + '.step', name)


def now():
	"""The step it is at."""
	return _home().getProperty(UP + '.step')


def end(whose=None, shown=False):
	"""Take it away; whose: only if it is still that one. shown: a video is there; else nothing gets played, and the skin goes back to the page Play was on."""
	home = _home()
	there = home.getProperty(UP)
	if there and there != BACK and (whose is None or whose == there):
		if shown:
			home.setProperty(SHOWN, '%d' % time.time())
		else:
			home.setProperty(UP + '.over', '1')
		home.clearProperty(UP)


def end_soon(whose, seconds, shown=False):
	"""The same, in a while: by then someone else may have taken it on."""
	timer = threading.Timer(seconds, end, (whose, shown))
	timer.daemon = True
	timer.start()


def cancel():
	"""Back, as on the page under it (the skin's L_CurtainOff): what is to play isn't to any more."""
	if up():
		_home().setProperty(UP + '.over', 'cancel')
		_home().clearProperty(UP)


def cancelled():
	"""Whether Back was pressed before what was to play was there: then it isn't to. True only once."""
	home = _home()
	if home.getProperty(UP + '.over') != 'cancel' or up():
		return False
	home.setProperty(UP + '.over', '1')
	return True


def stop(player):
	"""Stop the video as Back does: the skin's window 1164 brings the picture back over it first."""
	from lumen import config
	if config.lumen_skin() and not config.skin_before(0, 37):
		xbmc.executebuiltin('ActivateWindow(1164)')
	else:
		player.stop()


def way_clear():
	"""Before a play opens anything: a video that was left may still be open behind the page (the skin's Custom_1164). The skin stops it as it sees
	the curtain, and that would hit the new one if it were already there. Stopped here if there is no curtain."""
	home, player, end_by = _home(), xbmc.Player(), time.time() + 15
	if home.getProperty(LEFT) and not up():
		player.stop()
	while home.getProperty(LEFT) and player.isPlaying() and time.time() < end_by:
		xbmc.sleep(20)


def forget():
	"""Nothing of it is left for a Stop to bring back. Not right after a video came out of it: several can hear of the same one (the plugin call that
	played it, the service)."""
	home = _home()
	if not home.getProperty(UP) and time.time() - float(home.getProperty(SHOWN) or 0) > 5:
		_put(home, ABOUT + WAY, {})
