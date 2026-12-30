"""Lumen's keymap: what holding OK down does (setting: General > Long press a title, skin string lumen_longpress), and with that
how soon a short press works.

Kodi does what a key says as it goes down, except for a key that also has a long press: that one waits until it is let go, 0.1
seconds later with most remotes, 0.3 with infrared ones. In Kodi's own keymap OK, Back and the menu key have one on every screen.
So Lumen keeps a keymap in the profile (with Kodi's menu as the setting only what VIDEOS says is in it):

- Home and the full-list page (CARDS) have Lumen's card rows: there a long OK press and the menu key do what the setting says, and
  the Info key opens the title's page. Kodi gives them to its context menu, which has little to offer on these cards (they have no
  video details: rowfiles.py), and a skin can't catch them on a list. So the keymap opens an empty dialog of the skin's (Custom_1158
  to 1160; tools/build_pages.py card_key), which sends the card a Select while Home property lumen.longpress is 1, or info for the
  Info key: the card's click (Includes_Lumen.xml L_RowClick) then does that instead of the click's own. On anything but a card the
  key does what it always did.
  On the box OK works as it goes down there too (OK_CARD, while heldkeys.py runs): the card dips at once, and what it was is asked
  when it is up again. Anything but a card has no long press there then.
- In Kodi's video lists (VIDEOS) the Info key opens Lumen's page of what has the focus too (about.py), by the same dialog: Kodi's way there
  would first look a file up by itself that isn't in its library, and put it there. This one is kept whatever the setting says.
- Where holding OK is of no use, it gets no long press ("noop", which Kodi takes for none) and OK works as it goes down: Lumen's
  other pages (PAGES) and menus (MENUS), Kodi's settings, questions and pickers, the player's controls (OTHERS). Holding it does
  nothing more there.
- In the skin's empty dialogs that a click waits for (WAITS) OK does nothing: a repeat would be kept for the page that comes next.
- The screen of the music that plays (PLAYER; tools/build_now_playing.py) is Kodi's own window, where the arrows skip songs and OK opens Kodi's controls: there they are
  the window's again, as anywhere else, and a long OK press is the queue's menu. Whatever the setting says.
- So does Back on all of Lumen's pages and menus: holding it no longer goes Home, as it does in the rest of Kodi. Not in dialogs
  that can open over a video: a Back held a little too long would reach the video next, and stop it.

Back on Home (HOME_BACK) goes by way of a window of the skin's too, whatever the setting says: Kodi would go to the player with it while music plays.
Then the service sends it again as a key held for a second (press_back()), which Kodi leaves to the page.

A key that worked as it went down is still down when its menu has closed, and held on for a quarter of a second it would count as a
long press on what is then in front: a card's menu would open again, or the video that Back on Home returns to would stop. So long
presses there (LONG_OK, LONG_STOP) do nothing in the first second after a dialog or Home has gone (tools/build_foundation.py
let_go_timers), and the source list looks out for it itself. A remote that repeats early needs more, or a long press counts twice: on
the box (watched) both keys go by way of windows of the skin's that know (OK_ONCE, BACK_ONCE; heldkeys.py).

Kodi's <remote> sections (TV remotes through HDMI-CEC, LIRC) know no long press, and take a line that has one for the key itself:
nothing about OK there. OK works at once on those anyway.

Like backstop.py, the file is written or removed to match the setting: sync() runs when the setting changes
(action=longpress) and from the service's loop, and removes it when another skin is in use.
"""
import json
import os

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, paths

FILE = 'special://profile/keymaps/lumen_longpress.xml'
CARD_MENU, INFO, LONG_OK, BACK_ONCE, OK_ONCE, LONG_STOP = ('ActivateWindow(%d)' % window for window in range(1158, 1164))
CARDS = ('home', 'window1153', 'window1180')
VIDEOS = 'videos'
WAITS = ('window1174', 'window1175', 'window1177')
MENUS = ('window1102', 'window1103', 'window1104', 'window1151', 'window1155', 'window1156', 'window1171')
PAGES = ('window1150', 'window1154', 'window1157', 'skinsettings')
# Kodi's own, and Lumen's menu over the player (1101). Not the windows where holding OK opens a menu: Kodi's libraries, its add-on
# and file lists, profiles, subtitles, bookmarks, TV. Nor that menu: it closes on such a list, where nothing looks out for a held key.
OTHERS = ('window1101', 'settings', 'systemsettings', 'servicesettings', 'playersettings', 'mediasettings', 'interfacesettings', 'pvrsettings',
          'gamesettings', 'addonsettings', 'addoninformation', 'selectdialog', 'yesnodialog', 'okdialog', 'sliderdialog',
          'textviewer', 'shutdownmenu', 'videoosd', 'musicosd', 'fullscreeninfo', 'osdvideosettings', 'osdaudiosettings', 'osdsubtitlesettings')
OK_CARD, HOME_BACK = 'ActivateWindow(1173)', 'ActivateWindow(1184)'
AGAIN = 'f15'  # Back again, from the service: a name that no key has, as with Back's own it would come by HOME_BACK once more
OK, BACK, MENU, INFO_KEYS = ('return', 'enter'), ('browser_back', 'escape'), ('menu', 'c'), ('i', 'info')  # as keyboard.xml names them
VIDEO = ('fullscreenvideo', 'visualisation')
PLAYER = 'visualisation'  # the screen of the music that plays


HEAD = ('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!-- Written by Lumen (plugin.video.lumen lumen/longpress.py): a long OK press or the menu key on a card does what\n'
        '     Lumen\'s settings > General > Long press a title says, Info opens Lumen\'s page, and OK and Back work as soon as they are\n'
        '     pressed where holding them has no use. It goes when another skin is in use. -->\n')


def _section(window, **devices):
	return '  <%s>\n%s  </%s>\n' % (window, ''.join(
		'    <%s>\n%s    </%s>\n' % (device, ''.join('      %s\n' % line for line in lines), device) for device, lines in devices.items()), window)


def _held(keys, action='noop'):
	return ['<%s mod="longpress">%s</%s>' % (k, action, k) for k in keys]


def _press(keys, action):
	return ['<%s>%s</%s>' % (k, action, k) for k in keys]


def keymap(setting, watched, cards=False):
	"""The keymap for a value of the setting (off: OK does nothing more when it is held, and works at once on the cards too).
	watched: on the box; cards: what a press on a card was can be asked (heldkeys.py lumen.keys)."""
	player, at_home = _player(watched), not config.skin_before(0, 71)  # it has the window for that
	home_back = _press(BACK + ('backspace',), HOME_BACK) + _press((AGAIN,), 'Back') + _held((AGAIN,), 'Back')
	videos = _section(VIDEOS, keyboard=_press(INFO_KEYS, INFO), remote=_press(('info',), INFO))
	if setting == 'kodi':
		return HEAD + '<keymap>\n%s</keymap>\n' % (videos + player + (_section('home', keyboard=home_back, remote=_press(('back',), HOME_BACK)) if at_home else ''))

	def once(keys, action):
		return _held(keys) + (_press(keys, action) if watched else [])
	ok, back = once(OK, OK_ONCE), once(BACK, BACK_ONCE)
	keys = (ok if setting == 'off' else _held(OK) + _press(OK, OK_CARD) if cards else _held(OK, LONG_OK)) + _held(MENU) + _press(MENU, CARD_MENU) + _press(INFO_KEYS, INFO)
	home = lambda w: at_home and w == 'home'
	remote = _press(('menu', 'title'), CARD_MENU) + _press(('info',), INFO)
	return HEAD + '<keymap>\n%s</keymap>\n' % ''.join(
		[videos, player] + [_section(w, keyboard=keys + (_held(BACK) + home_back if home(w) else back), remote=remote + (_press(('back',), HOME_BACK) if home(w) else [])) for w in CARDS] +
		[_section(w, keyboard=lines) for windows, lines in (
			(WAITS, _held(OK) + _press(OK, 'noop')), (MENUS, ok + back), (PAGES, ok + back + _held(MENU)), (OTHERS, ok), (VIDEO, _held(BACK, LONG_STOP))) for w in windows if w != PLAYER or not player])


def _player(watched):
	"""The keys of the screen of the music that plays, if the skin has it."""
	if config.skin_before(0, 67):
		return ''
	arrows = [line for key in ('left', 'right', 'up', 'down') for line in _press((key,), key.capitalize())]
	return _section(PLAYER,
		keyboard=_held(('left', 'right')) + arrows + _held(OK, LONG_OK) + _press(OK, 'Select') + _held(BACK, LONG_STOP) + _press(BACK + ('backspace',), 'Back') + _held(MENU) + _press(MENU, CARD_MENU) + _press(INFO_KEYS, 'noop'),
		remote=arrows + _press(('select',), 'Select') + _press(('back',), 'Back') + _press(('menu', 'title'), CARD_MENU) + _press(('info',), 'noop'))


def press_back():
	"""Back on Home, held for so long that Kodi doesn't go to the player with it. Once for each press (Home property lumen.back): after an update the service from before it may hear of it too."""
	home = xbmcgui.Window(10000)
	if not home.getProperty('lumen.back'):
		return
	home.clearProperty('lumen.back')
	xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Input.ButtonEvent', 'params': {'button': AGAIN, 'keymap': 'KB', 'holdtime': 1500}}))


def old_keymap():
	"""For a skin from before 0.6.0, until it is updated too: a long OK press sets the property its timer looks at."""
	action = 'SetProperty(lumen.longpress,1,home)'
	return '<?xml version="1.0" encoding="UTF-8"?>\n<keymap>\n%s</keymap>\n' % ''.join(_section(w, keyboard=_held(OK, action)) for w in CARDS)


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] long press: %s' % msg, level)


def wanted():
	"""The keymap as it should be, None for none."""
	setting = xbmc.getInfoLabel('Skin.String(lumen_longpress)')
	if not config.lumen_skin():
		return None
	if config.old_skin():
		return None if setting == 'kodi' else old_keymap()
	asks = xbmc.getInfoLabel('Window(Home).Property(lumen.keys)') and not config.skin_before(0, 62)  # its windows for that
	return keymap(setting, paths.COREELEC, paths.COREELEC and bool(asks))


def sync():
	"""Write or remove the keymap to match the setting; Kodi reloads its keymaps when it changed."""
	path = xbmcvfs.translatePath(FILE)
	try:
		with open(path, encoding='utf-8') as f:
			have = f.read()
	except OSError:
		have = None
	want = wanted()
	if want == have:
		return
	if want:
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, 'w', encoding='utf-8') as f:
			f.write(want)
	else:
		os.remove(path)
	log('on' if want else 'off')
	xbmc.executebuiltin('Action(reloadkeymaps)')
