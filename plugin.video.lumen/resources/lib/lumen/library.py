"""Kodi's own library: the movies and shows on your disks that Kodi has scanned (its VideoLibrary questions).

An episode goes by its show's TMDb id everywhere in Lumen (history.py, show.py, Up Next, the subtitles), as POV and Lumen's downloads
hand it to the player. A library episode comes with ids of its own instead, and the same number is some other show's: ids() has the
show's.
"""
import json

import xbmc


def _rpc(method, **params):
	try:
		return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result') or {}
	except ValueError:
		return {}


def _show_ids(episode_id):
	"""{'tmdb', 'imdb', 'tvdb'...: the id} of the show a library episode belongs to, those Kodi knows."""
	episode = _rpc('VideoLibrary.GetEpisodeDetails', episodeid=episode_id, properties=['tvshowid']).get('episodedetails') or {}
	if not episode.get('tvshowid'):
		return {}
	show = _rpc('VideoLibrary.GetTVShowDetails', tvshowid=episode['tvshowid'], properties=['uniqueid']).get('tvshowdetails') or {}
	return show.get('uniqueid') or {}


def ids(tag):
	"""(TMDb id, IMDb id) of the movie, or of the episode's show, that a video's details (an InfoTagVideo) are about; '' for one that
	isn't known."""
	if tag.getMediaType() == 'episode' and tag.getDbId() > 0:
		of = _show_ids(tag.getDbId())
		return of.get('tmdb') or '', of.get('imdb') or ''
	return tag.getUniqueID('tmdb'), tag.getUniqueID('imdb')
