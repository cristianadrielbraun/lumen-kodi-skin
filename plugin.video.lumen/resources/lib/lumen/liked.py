"""The songs you like: a playlist of Kodi's like any other, so that other skins and add-ons play it too. The last one liked is the first in it.

It is made with the first song. liked.json says which file it is; without that it is the one that has its name. The skin has a heart for the song that plays (Home property
lumen.np.liked, tools/build_now_playing.py) and a mark on songs in lists (their property liked), which are written anew as that changes: changed() below."""
import json
import os
import time

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, music, playlists
from lumen.lang import t
from lumen.store import save

SINCE = 0, 90  # the skin's version that shows them
NAMES = 'Liked songs', 'Canciones que te gustan'  # in the languages Lumen has (es.py)
COVER = 'special://home/addons/plugin.video.lumen/resources/liked.png'
GROUND = 'special://home/addons/plugin.video.lumen/resources/liked_ground.png'  # the same without the heart: what is behind a page is made of that
SHORT = 2  # seconds that a file on a share, whose changes can't be told, is taken as it was

_seen = None  # (its path, its stamp, when it was read, the files in it)


def on():
	return not config.skin_before(*SINCE)


def _file():
	return music.base('music', 'liked.json')


def _there(path):
	real = xbmcvfs.translatePath(path)
	return os.path.isfile(real) if '://' not in real else bool(xbmcvfs.exists(path))


def path():
	"""Empty: there is none yet."""
	kept = music._read(_file(), {}).get('path')
	return next((p for p in (*([kept] if kept else []), *(base + name + end for base in playlists.folders() for name in NAMES for end in playlists.OWN)) if _there(p)), '')


def is_it(playlist):
	return bool(playlist) and playlist == path()


def _real(file):
	return xbmcvfs.translatePath(file) if file.startswith('special://') else file


def files():
	"""The files of the songs in it."""
	global _seen
	at = path()
	if not at:
		return frozenset()
	stamp = playlists.stamp(at)
	if not _seen or _seen[:2] != (at, stamp) or not stamp and time.monotonic() - _seen[2] > SHORT:
		try:
			_seen = at, stamp, time.monotonic(), playlists.files(at)
		except OSError as e:
			music.log('liked songs: %s' % e, xbmc.LOGWARNING)
			return frozenset()
	return _seen[3]


def has(file):
	return bool(file) and _real(file) in files()


def mark():
	"""Changes as what is in it does."""
	at = path()
	return [at, playlists.stamp(at) or sorted(files())] if at else 0


def toggle(it):
	"""Like a song, or no longer. True: it is liked now."""
	at, liked = path(), has(it['path'])
	try:
		if liked:
			playlists.take(at, _real(it['path']))
		elif at:
			playlists.add(at, [it], first=True)
		else:
			at = playlists.create(t(NAMES[0]), [it])
			os.makedirs(music.base('music'), exist_ok=True)
			save(_file(), json.dumps({'path': at}))
	except OSError as e:
		music.log('liked songs: %s' % e, xbmc.LOGWARNING)
		xbmcgui.Dialog().notification('Lumen', t('Kodi could not write the playlist'), xbmcgui.NOTIFICATION_ERROR, 4000, False)
		return liked
	changed(at, it['path'])
	return not liked


def changed(at, file):
	"""What shows it: the player at once, then the pages, the results of a search and the rows of Home."""
	global _seen
	from lumen import findmusic, records
	_seen = None
	home = xbmcgui.Window(10000)
	if home.getProperty(music.PLAYING) == file:
		tell(file)
	xbmc.executebuiltin('NotifyAll(plugin.video.lumen,np.marks)')
	records.changed(at, file)
	findmusic.again()
	music.lists_changed()


def tell(file):
	"""To the skin: whether the song that plays is liked."""
	home = xbmcgui.Window(10000)
	if has(file):
		home.setProperty('lumen.np.liked', '1')
	else:
		home.clearProperty('lumen.np.liked')
