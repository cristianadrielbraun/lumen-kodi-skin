"""Back stops the video (setting: Playback > Back stops the video, lumen_backstop_off).

Kodi's Back on the full-screen video goes to the menus and leaves the video playing behind them. With this on,
Lumen keeps a keymap in the profile that sends every Back key to Stop on that screen only (Back with the player
controls or a dialog open still closes them; the long press already stops). Kodi keymaps can't depend on a
setting, so the file is written or removed to match it. The skin's window 1164 (from 0.37.0 on) does the stopping, with the title's picture
over the video as it goes; the remote's Stop key gets there too. sync() runs when the setting is clicked
(action=backstop) and from the service's loop, and also removes it when another skin is in use.
"""
import os

import xbmc
import xbmcvfs

FILE = 'special://profile/keymaps/lumen_back.xml'
# Back as each input device names it: keyboards, and remotes that come through as keys (the box's IR and Bluetooth
# remotes and HDMI-CEC) send backspace / browser_back / escape; Kodi's remote mapping calls it back.
STOP = 'ActivateWindow(1164)'
KEYMAP = '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Written by Lumen (plugin.video.lumen lumen/backstop.py): Back stops the video. Turn it off in
     Lumen's settings > Playback, not here: Lumen writes this file again while the setting is on. -->
<keymap>
  <FullscreenVideo>
    <keyboard>
      <backspace>%(stop)s</backspace>
      <browser_back>%(stop)s</browser_back>
      <escape>%(stop)s</escape>%(key)s
    </keyboard>
    <remote>
      <back>%(stop)s</back>%(key)s
    </remote>
  </FullscreenVideo>
</keymap>
'''


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] back stops: %s' % msg, level)


def wanted():
	"""The keymap as it should be, None for none."""
	from lumen import config
	if xbmc.getSkinDir() != 'skin.lumen' or config.skin_bool('lumen_backstop_off'):
		return None
	if config.skin_before(0, 37):
		return KEYMAP % {'stop': 'Stop', 'key': ''}
	return KEYMAP % {'stop': STOP, 'key': '\n      <stop>%s</stop>' % STOP}


def sync():
	"""Write or remove the keymap to match the setting; Kodi reloads its keymaps when it changed."""
	path = xbmcvfs.translatePath(FILE)
	try:
		with open(path, encoding='utf-8') as f:
			have = f.read()
	except OSError:
		have = None
	want = wanted()
	if want and have != want:
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, 'w', encoding='utf-8') as f:
			f.write(want)
		log('on')
	elif not want and have is not None:
		os.remove(path)
		log('off')
	else:
		return
	xbmc.executebuiltin('Action(reloadkeymaps)')
