"""Directory provider. Hot path: read a JSON file and hand ListItems to Kodi. No network."""
import json
import os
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


def prompt():
	"""RunPlugin target for the skin's search field: ask for text, publish it as Home properties."""
	home = xbmcgui.Window(10000)
	query = xbmcgui.Dialog().input('Search movies and TV shows', home.getProperty('lumen.query_raw'))
	if query:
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
	if action == 'mark':
		from lumen import movie
		return movie.mark(params)
	if action in ('menu', 'manage', 'send_history'):
		from lumen import manager
		return {'menu': manager.main_menu, 'manage': manager.manage, 'send_history': manager.send_history}[action]()
	content = 'videos'
	items = []

	if action == 'widget':
		data = read_widget(params['key']) or {}
		items = [listitem(i) for i in data.get('items', [])]
		if data.get('more') and data.get('list_id'):
			items.append(more_item(data.get('title') or 'More', data['list_id'], data.get('media')))
		first = data.get('items', [{}])[0] if data.get('items') else {}
		content = CONTENT.get(first.get('mediatype') == 'episode' and 'episode' or data.get('media'), 'videos')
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
