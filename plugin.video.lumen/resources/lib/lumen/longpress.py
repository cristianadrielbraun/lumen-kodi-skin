"""Lumen's keymap: what holding OK down does (setting: General > Long press a title, skin string lumen_longpress), and with that
how soon a short press works.

Kodi does what a key says as it goes down, except for a key that also has a long press: that one waits until it is let go, 0.1
seconds later with most remotes, 0.3 with infrared ones. In Kodi's own keymap OK, Back and the menu key have one on every screen.
So while the setting is anything but Kodi's menu, Lumen keeps a keymap in the profile:

- Home and the full-list page (CARDS) have Lumen's card rows: there a long OK press and the menu key do what the setting says, and
  the Info key opens the title's page. Kodi gives them to its context menu, which has little to offer on these cards (they have no
  video details: rowfiles.py), and a skin can't catch them on a list. So the keymap opens an empty dialog of the skin's (Custom_1158
  to 1160; tools/build_pages.py card_key), which sends the card a Select while Home property lumen.longpress is 1, or info for the
  Info key: the card's click (Includes_Lumen.xml L_RowClick) then does that instead of the click's own. On anything but a card the
  key does what it always did.
- Where holding OK is of no use, it gets no long press ("noop", which Kodi takes for none) and OK works as it goes down: Lumen's
  other pages (PAGES) and menus (MENUS), Kodi's settings, questions and pickers, the player's controls (OTHERS). Holding it does
  nothing more there. So does Back on Lumen's menus and the episode page, where holding it did nothing. Not in dialogs that can open
  over a video: a Back held a little too long would reach the video next, and stop it.
- On the pages holding Back goes Home, as in all of Kodi, so there it waits.

A key that worked as it went down is still down when its menu has closed, and held on for a quarter of a second it would count as a
long press on the page under it: the menu would open again, or Back go Home. So long presses there (LONG_OK, LONG_BACK) do nothing in
the first second after a dialog has gone (tools/build_foundation.py let_go_timer), and the source list looks out for it itself.

Kodi's <remote> sections (TV remotes through HDMI-CEC, LIRC) know no long press, and take a line that has one for the key itself:
nothing about OK there. OK works at once on those anyway.

Like backstop.py, the file is written or removed to match the setting: sync() runs when the setting changes
(action=longpress) and from the service's loop, and removes it when another skin is in use.
"""
import os

import xbmc
import xbmcvfs

from lumen import config

FILE = 'special://profile/keymaps/lumen_longpress.xml'
CARD_MENU, INFO, LONG_OK, LONG_BACK = ('ActivateWindow(%d)' % window for window in (1158, 1159, 1160, 1161))
CARDS = ('home', 'window1153')
MENUS = ('window1102', 'window1103', 'window1104', 'window1151', 'window1155', 'window1156')
PAGES = ('window1150', 'window1154', 'window1157', 'skinsettings')
# Kodi's own, and Lumen's menu over the player (1101). Not the windows where holding OK opens a menu: Kodi's libraries, its add-on
# and file lists, profiles, subtitles, bookmarks, TV. Nor that menu: it closes on such a list, where nothing looks out for a held key.
OTHERS = ('window1101', 'settings', 'systemsettings', 'servicesettings', 'playersettings', 'mediasettings', 'interfacesettings', 'pvrsettings',
          'gamesettings', 'addonsettings', 'addoninformation', 'movieinformation', 'selectdialog', 'yesnodialog', 'okdialog', 'sliderdialog',
          'textviewer', 'shutdownmenu', 'videoosd', 'musicosd', 'fullscreeninfo', 'osdvideosettings', 'osdaudiosettings', 'osdsubtitlesettings')
OK, BACK, MENU, INFO_KEYS = ('return', 'enter'), ('browser_back', 'escape'), ('menu', 'c'), ('i', 'info')  # as keyboard.xml names them
ESCAPE = BACK[1:]  # held, it goes back as well: nothing is lost on a page


def _section(window, **devices):
	return '  <%s>\n%s  </%s>\n' % (window, ''.join(
		'    <%s>\n%s    </%s>\n' % (device, ''.join('      %s\n' % line for line in lines), device) for device, lines in devices.items()), window)


def _held(keys, action='noop'):
	return ['<%s mod="longpress">%s</%s>' % (k, action, k) for k in keys]


def _press(keys, action):
	return ['<%s>%s</%s>' % (k, action, k) for k in keys]


def keymap(setting):
	"""The keymap for a value of the setting (off: OK does nothing more when it is held, and works at once on the cards too)."""
	home = _held(BACK[:1], LONG_BACK)
	keys = _held(OK, 'noop' if setting == 'off' else LONG_OK) + home + _held(MENU) + _press(MENU, CARD_MENU) + _press(INFO_KEYS, INFO)
	remote = _press(('menu', 'title'), CARD_MENU) + _press(('info',), INFO)
	return ('<?xml version="1.0" encoding="UTF-8"?>\n'
	        '<!-- Written by Lumen (plugin.video.lumen lumen/longpress.py): a long OK press or the menu key on a card does what\n'
	        '     Lumen\'s settings > General > Long press a title says, Info opens its page, and OK works as soon as it is pressed\n'
	        '     where holding it has no use. Set it to Kodi\'s menu there to remove this file. -->\n<keymap>\n%s</keymap>\n') % ''.join(
		[_section(w, keyboard=keys + (_held(ESCAPE) if w != 'home' else []), remote=remote) for w in CARDS] +
		[_section(w, keyboard=lines) for windows, lines in (
			(MENUS, _held(OK + BACK)), (PAGES, _held(OK + MENU + ESCAPE) + home), (OTHERS, _held(OK))) for w in windows])


def old_keymap():
	"""For a skin from before 0.6.0, until it is updated too: a long OK press sets the property its timer looks at."""
	action = 'SetProperty(lumen.longpress,1,home)'
	return '<?xml version="1.0" encoding="UTF-8"?>\n<keymap>\n%s</keymap>\n' % ''.join(_section(w, keyboard=_held(OK, action)) for w in CARDS)


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] long press: %s' % msg, level)


def wanted():
	"""The keymap as it should be, None for none."""
	setting = xbmc.getInfoLabel('Skin.String(lumen_longpress)')
	if not config.lumen_skin() or setting == 'kodi':
		return None
	return old_keymap() if config.old_skin() else keymap(setting)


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
