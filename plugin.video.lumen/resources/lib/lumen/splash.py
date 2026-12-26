"""The picture Kodi shows while it starts, before it has a skin: Lumen's (tools/make_splash.py), as long as Lumen is the skin and
Lumen settings > Appearance > Screen > Lumen start picture is on.

Kodi takes the first there is of splash.jpg and splash.png in the media folder of the user's data, then its own. So Lumen's is put there and
counts from the next start; it goes again when another skin is chosen, or the switch is off. One that the user put there stays as it is.
On CoreELEC Kodi shows none (its advancedsettings.xml says so), only the skin's first picture, which is the same (Startup.xml).
"""
import os
import shutil
import threading

import xbmcaddon
import xbmcvfs

from lumen import config

MARKER = b'Lumen splash'  # the picture's comment: this one is Lumen's, of whichever version
FOLDER = xbmcvfs.translatePath('special://home/media/')
_lock = threading.Lock()  # the service's own turn and the switch can come together
_seen = None  # the skin's picture then: nothing to do until that changes


def _ours(path):
	with open(path, 'rb') as f:
		return MARKER in f.read(4096)


def _same(a, b):
	with open(a, 'rb') as one, open(b, 'rb') as other:
		return one.read() == other.read()


def sync(log):
	"""From the service, every few seconds and as the switch is used: puts it there, renews it or takes it away. Costs a look at one file when
	nothing changed."""
	with _lock:
		_sync(log)


def _sync(log):
	global _seen
	picture = mine = None
	if config.lumen_skin() and not config.skin_bool('lumen_no_splash'):
		picture = os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon('skin.lumen').getAddonInfo('path')), 'media', 'lumen', 'splash.jpg')
		try:
			mine = os.path.getmtime(picture)
		except OSError:  # a skin from before there was one, or in the middle of an update
			return
	if _seen == (mine,):
		return
	_seen = (mine,)  # also when it fails below: not again every few seconds
	there = os.path.join(FOLDER, 'splash.jpg')
	if os.path.exists(there):
		if not _ours(there):
			return
		if not picture:
			os.remove(there)
			log("start picture: Kodi's own again")
			return
		if _same(picture, there):
			return
	elif not picture or os.path.exists(os.path.join(FOLDER, 'splash.png')):  # the user's; Kodi would take the .jpg first
		return
	os.makedirs(FOLDER, exist_ok=True)
	shutil.copyfile(picture, there + '.lumen-tmp')
	os.replace(there + '.lumen-tmp', there)
	log("start picture: Lumen's")
