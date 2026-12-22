"""Where Lumen keeps things, on CoreELEC and on any other Kodi (Android TV, Chromecast, Windows, Linux...).

CoreELEC (the box): the folders the box's own services use, outside Kodi. They read and write these paths, so
they must not move: the download service (lumen/downloader.py, run outside Kodi) and tools/box/lumen-watchdog.py.
  STATE      /storage/.lumen                 heartbeat (watchdog), source-check cache
  DL         /storage/.lumen/dl              downloader: inbox, status, pending jobs, subtitles registry, config
  DOWNLOADS  /storage/downloads              the default download folder
Anywhere else: under Lumen's own data folder (addon_data/plugin.video.lumen/); the downloader runs inside Lumen's
service there (servicemain). Either way Lumen settings > Downloads > Download folder can put new downloads
elsewhere (download_root()).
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


POV_SETTINGS = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.pov/settings.xml')
DL_CONFIG = os.path.join(DL, 'config.json')  # {"root": the download folder}, read by the downloader too


def download_root():
	"""The folder new downloads go to: Lumen's setting, or DOWNLOADS."""
	import json
	try:
		with open(DL_CONFIG) as f:
			return json.load(f).get('root') or DOWNLOADS
	except (OSError, ValueError, AttributeError):
		return DOWNLOADS


def state(*parts):
	"""A file in STATE, creating STATE if needed."""
	os.makedirs(STATE, exist_ok=True)
	return os.path.join(STATE, *parts)
