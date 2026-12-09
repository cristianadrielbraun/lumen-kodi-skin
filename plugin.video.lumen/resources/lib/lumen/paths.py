"""Where Lumen keeps things, on CoreELEC and on any other Kodi (Android TV, Chromecast, Windows, Linux...).

CoreELEC (the box): the folders the box's own services use, outside Kodi. They read and write these paths, so
they must not move: tools/box/lumen-downloader.py and tools/box/lumen-watchdog.py.
  STATE      /storage/.lumen                 heartbeat (watchdog), source-check cache
  DL         /storage/.lumen/dl              download service: inbox, status, pending jobs, subtitles registry
  DOWNLOADS  /storage/downloads              the downloaded files
Anywhere else: under Lumen's own data folder (addon_data/plugin.video.lumen/). There is no download service
there, so DL does not exist and downloads are switched off (downloads.enabled()).
"""
import os

import xbmcvfs

PROFILE = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.lumen/')
COREELEC = xbmcvfs.translatePath('special://home/').rstrip('/\\') == '/storage/.kodi'

if COREELEC:
	STATE = '/storage/.lumen'
	DOWNLOADS = '/storage/downloads'
else:
	STATE = os.path.join(PROFILE, 'state')
	DOWNLOADS = os.path.join(PROFILE, 'downloads')
DL = os.path.join(STATE, 'dl')


def state(*parts):
	"""A file in STATE, creating STATE if needed."""
	os.makedirs(STATE, exist_ok=True)
	return os.path.join(STATE, *parts)
