"""What a card does when clicked or long-pressed (Lumen settings > General: Click a title, Long press a title, Playing
a show), and the card menu (skin.lumen Custom_1156_LumenCardMenu.xml).

The skin does most of it: a card's click (Includes_Lumen.xml, L_RowClick) copies the card into the Home properties
the info pages use (lumen.movie.* / lumen.show.* / lumen.ep.*), then opens an info page, plays, or opens the menu.
Here:
  - state(): what the menu needs that the card doesn't carry (My List, watched, download, a show's next episode),
    read from disk like the info pages do, then lumen.card.loaded = lumen.card.key.
  - play_show(): Play on a show card: the episode the show page's Play would offer (show.next_up).
  - play_own(): the file you have of a title: its download, else the one in Kodi's library (library.py).
  - play_start(): Play from the beginning, past POV's "Resume from…?" (the lumen.resume hand-off of buffering.py,
    read by the POV patch, at 0 %) or the question about a file of your own.
  - hide(): Remove from Continue Watching. MDBList has no way to hide an up-next show, so Lumen keeps its own list
    (continue_hidden.json): a title stays out of the row until it is played again (newer activity than the removal).
"""
import calendar
import json
import os
import time

import xbmc
import xbmcgui
import xbmcvfs

from lumen import curtain
from lumen.lang import t
from lumen.store import save

PROFILE = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.lumen/')
HIDDEN_FILE = os.path.join(PROFILE, 'continue_hidden.json')
HIDDEN_KEEP = 365 * 86400  # a removal older than this is forgotten (the title long gone from the row anyway)


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] card menu: %s' % msg, level)


# --- the menu's state ---------------------------------------------------------------------------------------------

def state(params):
	"""action=card_state: media movie | tvshow | episode, tmdb_id (the show's for an episode), season, episode, key."""
	home = xbmcgui.Window(10000)
	media, tmdb_id = params.get('media'), params.get('tmdb_id')
	media = {'tvshow': 'tv'}.get(media, media)  # the skin passes the card's DBType
	season, number = params.get('season'), params.get('episode')
	from lumen import downloads, files, follow, library, movie, mylist
	try:
		if media == 'movie':
			home.setProperty('lumen.movie.watched', '1' if movie.is_watched(tmdb_id) else '')
			mylist.publish('movie', tmdb_id)
			downloads.publish_state('lumen.movie', 'movie', tmdb_id)
			home.setProperty('lumen.movie.local', '1' if library.find('movie', tmdb_id) else '')
			home.setProperty('lumen.movie.versions', files.said('movie', tmdb_id)['versions'])
		elif media == 'episode':
			home.setProperty('lumen.show.auto', '1' if follow.on(tmdb_id) else '')
			home.setProperty('lumen.ep.watched', '1' if movie.is_watched(tmdb_id, season, number) else '')
			mylist.publish('tv', tmdb_id)
			downloads.publish_state('lumen.ep', 'episode', tmdb_id, season, number)
			home.setProperty('lumen.ep.local', '1' if library.find('episode', tmdb_id, season, number) else '')
			home.setProperty('lumen.ep.versions', files.said('episode', tmdb_id, season, number)['versions'])
		elif media == 'tv':
			mylist.publish('tv', tmdb_id)
			home.setProperty('lumen.show.auto', '1' if follow.on(tmdb_id) else '')
			from lumen import browse, show
			home.setProperty('lumen.show.missing', browse.lacks(tmdb_id))
			home.setProperty('lumen.show.local', '1' if library.has_show(tmdb_id) else '')
			up = show.next_up(PROFILE, tmdb_id)  # the show's details from TMDb, cached a day: a moment the first time
			if up:
				home.setProperty('lumen.show.next_own', up['own'])
				home.setProperty('lumen.show.next_label', up['label'])
				home.setProperty('lumen.show.next_path', up['path'])
	except Exception as e:  # the menu still offers what doesn't need it
		log('state of %s %s: %s' % (media, tmdb_id, e), xbmc.LOGWARNING)
	home.setProperty('lumen.card.loaded', params.get('key') or '')


# --- playing from a card ------------------------------------------------------------------------------------------

def has_own(media, tmdb_id, season=None, episode=None):
	"""Where you have a title's file: 'download' or 'library' (Kodi's), else ''."""
	from lumen import downloads, library
	if downloads.state_of(downloads.index(), media, tmdb_id, season, episode)[0] == 'done':
		return 'download'
	return 'library' if library.find(media, tmdb_id, season, episode) else ''


def play_path(path):
	"""As the skin's L_PlayPath does."""
	xbmc.executebuiltin('%s("%s")' % ('RunPlugin' if path.endswith('action=pov') else 'PlayMedia', path))


def play_own(media, tmdb_id, season=None, episode=None, start=''):
	"""Play the file you have of a title, its download first; start='1': from the beginning, without asking. False when there is none."""
	from lumen import downloads, library
	where = has_own(media, tmdb_id, season, episode)
	if where:
		curtain.step('file')
	if where == 'download':
		downloads.play({'id': downloads.job_id(media, tmdb_id, season, episode), 'start': start})
	elif where:
		library.play({'media': media, 'tmdb_id': tmdb_id, 'season': season, 'episode': episode, 'start': start})
	return bool(where)


def play_show(params):
	"""action=play_show: play the episode the show page's Play offers."""
	from lumen import show
	tmdb_id = params.get('tmdb_id')
	try:
		up = show.next_up(PROFILE, tmdb_id)
	except Exception as e:
		log('next episode of %s: %s' % (tmdb_id, e), xbmc.LOGWARNING)
		up = None
	if not up:
		xbmcgui.Dialog().notification('Lumen', t('No episode to play yet'), xbmcgui.NOTIFICATION_WARNING, 3000)
		return curtain.end()
	xbmcgui.Window(10000).clearProperty('lumen.dl.mode')
	if not play_own('episode', tmdb_id, up['season'], up['episode']):
		play_path(up['path'])


def play_start(params):
	"""action=play_start: media movie | episode, tmdb_id, season, episode: your own file, else POV's path from the card
	(lumen.movie.path / lumen.ep.path, set by its click)."""
	home = xbmcgui.Window(10000)
	home.clearProperty('lumen.dl.mode')
	if play_own(*(params.get(k) for k in ('media', 'tmdb_id', 'season', 'episode')), start='1'):
		return
	from lumen import buffering, fallback
	meta = {'media': params.get('media'), 'tmdb_id': params.get('tmdb_id'), 'season': params.get('season'),
	        'episode': params.get('episode')}
	# POV's patch starts the title at this percent without asking; buffering.resumed() forgets it once it plays
	home.setProperty(buffering.RESUME, json.dumps({'key': fallback.title_key(meta), 'percent': 0, 'time': 0, 't': time.time()}))
	path = params.get('path') or home.getProperty('lumen.movie.path' if meta['media'] == 'movie' else 'lumen.ep.path')
	play_path(path)


# --- Remove from Continue Watching --------------------------------------------------------------------------------

def _read_hidden():
	try:
		with open(HIDDEN_FILE, encoding='utf-8') as f:
			data = json.load(f)
		return data if isinstance(data, dict) else {}
	except (OSError, ValueError):
		return {}


def hidden():
	"""{'movie:<tmdb>' | 'tv:<tmdb>': when it was removed (epoch)}."""
	return _read_hidden()


def epoch(stamp):
	"""MDBList's activity time (2026-12-10T20:31:00Z, maybe with milliseconds) as an epoch; 0 when unreadable."""
	try:
		return calendar.timegm(time.strptime(str(stamp)[:19], '%Y-%m-%dT%H:%M:%S'))
	except (TypeError, ValueError):
		return 0


def is_hidden(table, media, tmdb_id, activity):
	"""Removed from Continue Watching, and not played since (activity: MDBList's paused_at / last_watched_at)."""
	when = table.get('%s:%s' % (media, tmdb_id))
	return bool(when) and epoch(activity) <= when


def hide(params):
	"""action=cw_hide: media movie | tv, tmdb_id."""
	media, tmdb_id = params.get('media'), params.get('tmdb_id')
	if media not in ('movie', 'tv') or not tmdb_id:
		return
	now = int(time.time())
	table = {k: v for k, v in _read_hidden().items() if now - v < HIDDEN_KEEP}
	table['%s:%s' % (media, tmdb_id)] = now
	os.makedirs(PROFILE, exist_ok=True)
	save(HIDDEN_FILE, table)
	# out of the row on disk now, so Home shows it without asking MDBList (the next refresh leaves it out too)
	from lumen import config, refresh
	s = refresh.store()
	key = config.CONTINUE[media]
	data = s.read_widget(key) or {}
	items = data.get('items') or []
	kept = [i for i in items if str((i.get('meta') or {}).get('tmdb_id')) != str(tmdb_id)]
	if len(kept) != len(items):
		data.update(items=kept, updated=now)
		s.write_widget(key, data)
		refresh.publish()
	xbmcgui.Dialog().notification('Lumen', t('Removed from Continue Watching'), xbmcgui.NOTIFICATION_INFO, 2000, False)
