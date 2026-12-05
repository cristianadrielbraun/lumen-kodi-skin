"""Directory provider. Hot path: read a JSON file and hand ListItems to Kodi. No network."""
import json
import os
import time
from urllib.parse import parse_qsl, quote_plus, urlencode

import xbmcgui
import xbmcplugin
import xbmcvfs

PROFILE = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.lumen/')
CONTENT = {'movie': 'movies', 'tv': 'tvshows', 'episode': 'episodes'}


def read_widget(key):
	try:
		with open(os.path.join(PROFILE, 'widgets', key + '.json'), encoding='utf-8') as f:
			return json.load(f)
	except (OSError, ValueError):
		from lumen import refresh  # cold start only: build it now
		refresh.refresh([key])
		try:
			with open(os.path.join(PROFILE, 'widgets', key + '.json'), encoding='utf-8') as f:
				return json.load(f)
		except (OSError, ValueError):
			return None


def _downloads():
	try:
		with open('/storage/.lumen/dl/status.json') as f:
			return {j['id']: j for j in json.load(f).get('jobs', [])}
	except (OSError, ValueError):
		return {}


DOWNLOADS = {}
SUBS_ES = set()  # downloads with Spanish subtitles (subs.py registry)


def listitem(it):
	m = it['meta']
	li = xbmcgui.ListItem(it['label'], it.get('label2', ''), offscreen=True)
	tag = li.getVideoInfoTag()
	tag.setMediaType(it['mediatype'])
	tag.setTitle(it.get('episode_title') if it['mediatype'] == 'episode' else m['title'])
	tag.setYear(m['year'])
	tag.setPlot(m['plot'])
	tag.setGenres(m['genres'])
	tag.setPremiered(m['premiered'])
	tag.setRating(m['rating'], m['votes'], 'tmdb', True)
	tag.setUniqueIDs({'tmdb': str(m['tmdb_id'])}, 'tmdb')
	if m['duration']:
		tag.setDuration(m['duration'])
	if m['media'] == 'tv':
		tag.setTvShowTitle(m['title'])
		tag.setTvShowStatus(m['status'])
	if it['mediatype'] == 'episode':
		tag.setSeason(it['season'])
		tag.setEpisode(it['episode'])
	if it.get('resume'):
		tag.setResumePoint(*it['resume'])
	li.setArt(it['art'])
	li.setProperties({'tmdb_id': str(m['tmdb_id']), 'media': m['media']})
	dl = DOWNLOADS.get(('movie:%s' % m['tmdb_id']) if it['mediatype'] == 'movie' else
	                   ('episode:%s:%s:%s' % (m['tmdb_id'], it.get('season'), it.get('episode'))) if it['mediatype'] == 'episode' else '')
	if dl:
		# done | downloading | queued | failed: the skin's badge (relink: waiting for a fresh link, still downloading)
		li.setProperty('download', 'downloading' if dl['status'] == 'relink' else dl['status'])
		if dl['status'] == 'done' and dl['id'] in SUBS_ES:
			li.setProperty('subs_es', '1')
	if it['mediatype'] == 'episode' and it.get('episode'):
		li.setProperty('ep_index', str(int(it['episode']) - 1))  # the show page puts the cursor on this episode
	return it['path'], li, it['folder']


def more_item(title, list_id, media):
	"""The 'See all' card at the end of a long row; the skin opens the full-list page for it."""
	li = xbmcgui.ListItem(title, offscreen=True)
	li.getVideoInfoTag().setPlot('See the full list')
	li.setArt({'poster': 'special://skin/media/lumen/more_poster.png'})
	li.setProperty('more', 'true')
	path = 'plugin://plugin.video.lumen/?' + urlencode({'action': 'list', 'list_id': list_id, 'media': media})
	return path, li, True


def full_list(profile, list_id, media):
	"""Up to FULL_LIMIT titles of one MDBList list, cached on disk for 30 minutes."""
	from lumen import refresh, show
	from lumen.sources import FULL_LIMIT
	def fetch():
		f = refresh.fetcher()
		items = f.mdblist_widget(list_id, media, FULL_LIMIT)
		refresh.store().write_meta(f.meta)  # the ~160 new titles' details are reused next time
		return items
	return show.cached(profile, 'list_%s_%s' % (list_id, media), 1800, fetch)


HISTORY_FILE = os.path.join(PROFILE, 'search_history.json')
HISTORY_MAX = 15


def _history():
	try:
		with open(HISTORY_FILE, encoding='utf-8') as f:
			return [q for q in json.load(f) if isinstance(q, str) and q.strip()]
	except (OSError, ValueError):
		return []


def _save_history(queries):
	os.makedirs(PROFILE, exist_ok=True)
	with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
		json.dump(queries[:HISTORY_MAX], f, ensure_ascii=False)


def prompt():
	"""RunPlugin target for the skin's search field: pick a recent search or type a new one, publish it as Home
	properties. Recent searches are kept newest first, without duplicates (case-insensitive)."""
	home = xbmcgui.Window(10000)
	dialog = xbmcgui.Dialog()
	history = _history()
	query = None
	if history:
		options = ['New search…'] + history + ['Clear search history']
		choice = dialog.select('Search', options)
		if choice < 0:
			return
		if choice == len(options) - 1:
			if dialog.yesno('Search', 'Clear all %d recent searches?' % len(history)):
				_save_history([])
			return
		if choice > 0:
			query = history[choice - 1]
	if query is None:
		query = dialog.input('Search movies and TV shows', home.getProperty('lumen.query_raw'))
	query = (query or '').strip()
	if not query:
		return
	_save_history([query] + [q for q in history if q.lower() != query.lower()])
	home.setProperty('lumen.query_raw', query)
	home.setProperty('lumen.query', quote_plus(query))
	home.setProperty('lumen.page', 'search')


def run(argv):
	handle = int(argv[1])
	params = dict(parse_qsl(argv[2].lstrip('?')))
	action = params.get('action', 'root')
	if action == 'prompt':
		return prompt()
	if action == 'publish':  # re-set the skin's row paths (e.g. after an update)
		from lumen import refresh
		return refresh.publish()
	if action == 'subs':
		from lumen import subs
		return subs.run(params, PROFILE)
	if action == 'subs_retry':
		from lumen import subs
		subs.retry(params)
		from lumen import downloads
		time.sleep(1)
		return downloads.bump()
	if action in ('dl_menu', 'dl_group_menu', 'dl_pause'):
		from lumen import downloads
		return {'dl_menu': downloads.item_menu, 'dl_group_menu': downloads.group_menu,
		        'dl_pause': downloads.pause_toggle}[action](params)
	if action in ('dl_add', 'dl_cancel', 'dl_retry', 'dl_start', 'dl_play', 'dl_season'):
		from lumen import downloads
		return {'dl_add': downloads.add, 'dl_cancel': downloads.cancel, 'dl_retry': downloads.retry,
		        'dl_start': downloads.start, 'dl_play': downloads.play, 'dl_season': downloads.season}[action](params)
	if action == 'povpatch':
		from lumen import povpatch
		return povpatch.apply()
	if action == 'mark':
		from lumen import movie
		return movie.mark(params)
	if action in ('menu', 'manage', 'send_history'):
		from lumen import manager
		return {'menu': manager.main_menu, 'manage': manager.manage, 'send_history': manager.send_history}[action]()
	content = 'videos'
	items = []

	global DOWNLOADS, SUBS_ES
	DOWNLOADS = _downloads()
	from lumen import subs
	SUBS_ES = subs.with_spanish()
	if action == 'widget':
		data = read_widget(params['key']) or {}
		items = [listitem(i) for i in data.get('items', [])]
		if data.get('more') and data.get('list_id'):
			items.append(more_item(data.get('title') or 'More', data['list_id'], data.get('media')))
		first = data.get('items', [{}])[0] if data.get('items') else {}
		content = CONTENT.get(first.get('mediatype') == 'episode' and 'episode' or data.get('media'), 'videos')
	elif action == 'dl_groups':
		from lumen import downloads
		items = downloads.page_groups()
	elif action == 'dl_items':
		from lumen import downloads
		items = downloads.page_items(params.get('group') or '')
	elif action == 'list':
		media = params.get('media', 'movie')
		items = [listitem(i) for i in full_list(PROFILE, params['list_id'], media)]
		content = CONTENT.get(media, 'videos')
	elif action == 'seasons':
		from lumen import show
		items = show.seasons(PROFILE, params['tmdb_id'])
	elif action == 'episodes':
		from lumen import show
		items = show.episodes(PROFILE, params['tmdb_id'], params.get('season', ''))
		content = 'episodes'
	elif action == 'cast':
		from lumen import movie
		items = movie.cast(PROFILE, params['tmdb_id'])
	elif action == 'episode_cast':
		from lumen import movie
		items = movie.episode(PROFILE, params['tmdb_id'], params.get('season') or 0, params.get('episode') or 0)
	elif action == 'search':
		query = params.get('query') or ''
		if query:
			from lumen import refresh
			media = params.get('media', 'movie')
			items = [listitem(i) for i in refresh.fetcher().search(media, query)]
			content = CONTENT[media]
	else:
		from lumen import refresh
		for key, spec in refresh.widgets().items():
			li = xbmcgui.ListItem('%s: %s' % ('Movies' if spec['media'] == 'movie' else 'TV', spec['title']), offscreen=True)
			items.append(('plugin://plugin.video.lumen/?' + urlencode({'action': 'widget', 'key': key}), li, True))

	# Tell the skin this page's data is in (it shows skeletons until the marker matches what is open).
	done = {'seasons': ('lumen.show.loaded', params.get('tmdb_id')),
	        'cast': ('lumen.movie.loaded', params.get('tmdb_id')),
	        'episode_cast': ('lumen.ep.loaded', '%s_%s_%s' % (params.get('tmdb_id'), params.get('season'), params.get('episode')))}
	home = xbmcgui.Window(10000)
	if action in done:
		home.setProperty(*done[action])
	elif action == 'episodes':
		home.setProperty('lumen.show.eps_id', params.get('tmdb_id', ''))
		home.setProperty('lumen.show.eps_season', params.get('season', ''))
	xbmcplugin.setContent(handle, content)
	xbmcplugin.addDirectoryItems(handle, items, len(items))
	xbmcplugin.endOfDirectory(handle, succeeded=True, cacheToDisc=False)
