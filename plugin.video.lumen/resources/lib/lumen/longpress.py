"""Long press on a card (setting: General > Long press a title, skin string lumen_longpress).

Kodi gives a long OK press to its context menu and a skin can't catch it on a list. So while the setting is anything
but Kodi's menu, Lumen keeps a keymap in the profile that turns a long OK press, on Home and the full-list page
only, into a Home property (lumen.longpress). The skin's timer lumen_longpress (Timers.xml, tools/build_foundation.py)
sees it the next frame: on a Lumen card it sends Select, and the card's click (Includes_Lumen.xml, L_RowClick) runs
the long-press choice instead of the click's, then clears the property; anywhere else it opens Kodi's menu as before.
Like backstop.py, the file is written or removed to match the setting: sync() runs when the setting changes
(action=longpress) and from the service's loop, and removes it when another skin is in use.

Remotes have to send a real hold for this: the box's IR and Bluetooth remotes come through as keys and do; many
TV remotes over HDMI-CEC send only short presses.
"""
import os

import xbmc
import xbmcvfs

FILE = 'special://profile/keymaps/lumen_longpress.xml'
ACTION = 'SetProperty(lumen.longpress,1,home)'
# OK as each input device names it (keyboard.xml maps every one of them to ContextMenu on a long press)
KEYS = ('return', 'enter', 'ok', 'select')
WINDOWS = ('home', 'window1153')  # Home and the full-list page (Custom_1153): the windows with Lumen's card rows


def _section(window):
	keys = ''.join('      <%s mod="longpress">%s</%s>\n' % (k, ACTION, k) for k in KEYS)
	return ('  <%s>\n    <keyboard>\n%s    </keyboard>\n    <remote>\n      <select mod="longpress">%s</select>\n'
	        '    </remote>\n  </%s>\n') % (window, keys, ACTION, window)


KEYMAP = ('<?xml version="1.0" encoding="UTF-8"?>\n'
          '<!-- Written by Lumen (plugin.video.lumen lumen/longpress.py): a long OK press on a card does what Lumen\'s\n'
          '     settings > General > Long press a title says. Set it to Kodi\'s menu there to remove this file. -->\n'
          '<keymap>\n%s</keymap>\n') % ''.join(_section(w) for w in WINDOWS)


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] long press: %s' % msg, level)


def wanted():
	return xbmc.getSkinDir() == 'skin.lumen' and xbmc.getInfoLabel('Skin.String(lumen_longpress)') != 'kodi'


def sync():
	"""Write or remove the keymap to match the setting; Kodi reloads its keymaps when it changed."""
	path = xbmcvfs.translatePath(FILE)
	try:
		with open(path, encoding='utf-8') as f:
			have = f.read()
	except OSError:
		have = None
	want = wanted()
	if want and have != KEYMAP:
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, 'w', encoding='utf-8') as f:
			f.write(KEYMAP)
		log('on')
	elif not want and have is not None:
		os.remove(path)
		log('off')
	else:
		return
	xbmc.executebuiltin('Action(reloadkeymaps)')
