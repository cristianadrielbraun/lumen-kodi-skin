"""Directory provider. Hot path: read a JSON file and hand ListItems to Kodi. No network."""
import json
import os
import time
from urllib.parse import parse_qsl, quote_plus, urlencode

import xbmcgui
import xbmcplugin
import xbmcvfs

from lumen import paths
from lumen.lang import t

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
		with open(os.path.join(paths.DL, 'status.json')) as f:
			return {j['id']: j for j in json.load(f).get('jobs', [])}
	except (OSError, ValueError):
		return {}


DOWNLOADS = {}
SUBS_ES = {}  # downloads with subtitles in the subtitle language: {id: chip text} (subs.py registry)


LITE = False


def tile(it):
	"""A genre tile: the genre's name over a dimmed poster; opens the full-list page."""
	li = xbmcgui.ListItem(it['label'], offscreen=True)
	from lumen.config import card_art
	li.setArt(card_art({'poster': it['poster'], 'fanart': it['fanart']}, LITE))
	li.getVideoInfoTag().setPlot(t('Browse %s') % it['label'])
	li.setProperties({'more': 'true', 'tile': '1'})
	return it['path'], li, True


def listitem(it):
	if it.get('kind') == 'tile':
		return tile(it)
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
	from lumen.config import card_art  # smaller images in lite mode, and no blurred glass behind the top bar
	li.setArt(card_art({k: v for k, v in it['art'].items() if k != 'bar'} if LITE else it['art'], LITE))
	li.setProperties({'tmdb_id': str(m['tmdb_id']), 'media': m['media']})
	if m.get('translated'):
		li.setProperty('translated', m['translated'])  # original title shown: the translated one, under the logo
	if it.get('rank'):
		li.setProperty('rank', str(it['rank']))  # Top 10: the skin draws the number
	if it.get('badge'):
		li.setProperty('badge', it['badge'])  # New · S2 E4 / Fri 12 Dec · S2 E5
	dl = DOWNLOADS.get(('movie:%s' % m['tmdb_id']) if it['mediatype'] == 'movie' else
	                   ('episode:%s:%s:%s' % (m['tmdb_id'], it.get('season'), it.get('episode'))) if it['mediatype'] == 'episode' else '')
	if dl:
		# done | downloading | queued | failed: the skin's badge (relink: waiting for a fresh link, still downloading)
		li.setProperty('download', 'downloading' if dl['status'] == 'relink' else dl['status'])
		if dl['status'] == 'done' and dl['id'] in SUBS_ES:
			li.setProperty('subs_es', '1')
			li.setProperty('subs_code', SUBS_ES[dl['id']])
	if it['mediatype'] == 'episode' and it.get('episode'):
		li.setProperty('ep_index', str(int(it['episode']) - 1))  # the show page puts the cursor on this episode
	return it['path'], li, it['folder']


def more_item(title, path):
	"""The 'See all' card at the end of a long row; the skin opens the full-list page for it."""
	li = xbmcgui.ListItem(t(title), offscreen=True)  # row titles are stored in English; user-written ones pass through
	li.getVideoInfoTag().setPlot(t('See the full list'))
	li.setArt({'poster': 'special://skin/media/lumen/more_poster.png'})
	li.setProperty('more', 'true')
	return path, li, True


def discover_list(profile, params):
	"""A genre / filter page (TMDb discover): 100 titles, cached on disk for a day."""
	from lumen import refresh, show
	media = params.get('media', 'movie')
	query = {k: v for k, v in params.items() if k not in ('action', 'media', 'title')}
	if 'genre' in query:
		query['with_genres'] = query.pop('genre')
	def fetch():
		f = refresh.fetcher()
		items = f.discover_widget(media, query, limit=100)
		refresh.store().write_meta(f.meta)
		return items
	name = 'discover_%s_%s' % (media, '_'.join('%s-%s' % kv for kv in sorted(query.items())))
	return show.cached(profile, name.replace('.', '').replace('|', '-'), 86400, fetch)


def similar_list(profile, media, tmdb_id):
	"""TMDb's recommendations for a title (its similar titles when it has none), cached on disk for a day."""
	from lumen import refresh, show
	def fetch():
		f = refresh.fetcher()
		items = f.similar_widget(media, tmdb_id)
		refresh.store().write_meta(f.meta)
		return items
	return show.cached(profile, 'similar_%s_%s' % (media, tmdb_id), 86400, fetch)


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
		options = [t('New search…')] + history + [t('Clear search history')]
		choice = dialog.select(t('Search'), options)
		if choice < 0:
			return
		if choice == len(options) - 1:
			if dialog.yesno(t('Search'), t('Clear all %d recent searches?') % len(history)):
				_save_history([])
			return
		if choice > 0:
			query = history[choice - 1]
	if query is None:
		query = dialog.input(t('Search movies and TV shows'), home.getProperty('lumen.query_raw'))
	query = (query or '').strip()
	if not query:
		return
	_save_history([query] + [q for q in history if q.lower() != query.lower()])
	home.setProperty('lumen.query_raw', query)
	home.setProperty('lumen.query', quote_plus(query))
	home.setProperty('lumen.page', 'search')


def _directory(action, params):
	"""The ListItems of a directory action, and its content type. Raises when the page's data can't be had."""
	global DOWNLOADS, SUBS_ES, LITE
	content = 'videos'
	items = []
	from lumen import config
	LITE = config.lite()
	DOWNLOADS = _downloads()
	from lumen import subs
	SUBS_ES = subs.with_subtitles()
	if action == 'widget':
		data = read_widget(params['key']) or {}
		rows = data.get('items', [])
		limit = config.row_limit()
		cut = bool(limit) and len(rows) > limit
		items = [listitem(i) for i in rows[:limit]]
		if params['key'] in config.CONTINUE.values():  # the card menu offers Remove from Continue Watching
			for _, li, _ in items:
				li.setProperty('continue', '1')
		more = data.get('more_path') or (data.get('list_id') and 'plugin://plugin.video.lumen/?' + urlencode(
			{'action': 'list', 'list_id': data['list_id'], 'media': data.get('media')}))
		if (data.get('more') or cut) and more:
			items.append(more_item(data.get('title') or t('More'), more))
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
	elif action == 'discover':
		media = params.get('media', 'movie')
		items = [listitem(i) for i in discover_list(PROFILE, params)]
		content = CONTENT.get(media, 'videos')
	elif action == 'similar':  # the card menu's More like this
		media = params.get('media', 'movie')
		items = [listitem(i) for i in similar_list(PROFILE, media, params['tmdb_id'])]
		content = CONTENT.get(media, 'videos')
	elif action == 'surprise':
		media = params.get('media')
		if media in ('movie', 'tv'):
			from lumen import surprise
			for entry, why in surprise.pick(media, params.get('roll') or ''):
				url, li, folder = listitem(entry['item'])
				li.setProperty('why', why)
				items.append((url, li, folder))
			content = CONTENT[media]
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
		from lumen import ahead
		ahead.request('movie', params['tmdb_id'])
	elif action == 'episode_cast':
		from lumen import movie
		items = movie.episode(PROFILE, params['tmdb_id'], params.get('season') or 0, params.get('episode') or 0)
		from lumen import ahead
		ahead.request('episode', params['tmdb_id'], params.get('season'), params.get('episode'))
	elif action == 'movie_more':  # the movie page's rows under the cast: More like this, the director's, the genres'
		from lumen import movie
		items = movie.more(PROFILE, params['tmdb_id'], params.get('kind'))
		content = 'movies'
	elif action == 'person':  # the person page: their details, and the titles they are known for
		from lumen import person
		items = person.page(PROFILE, params['tmdb_id'])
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
			li = xbmcgui.ListItem('%s: %s' % (t('Movies') if spec['media'] == 'movie' else t('TV'), t(spec['title'])), offscreen=True)
			items.append(('plugin://plugin.video.lumen/?' + urlencode({'action': 'widget', 'key': key}), li, True))

	return items, content


FAILED_SAID = 'lumen.failed_said'  # Home property: when the last "couldn't load" notification showed


def _failed(action, e):
	"""A page whose data can't be had: an empty page and one short notification (not Kodi's script error)."""
	import xbmc
	from lumen import sources
	import traceback
	xbmc.log('[lumen] %s failed: %s' % (action, traceback.format_exc()), xbmc.LOGWARNING)
	if action == 'widget':  # a home row: the service retries; a notification per row would pile up
		return
	import socket
	import urllib.error
	if isinstance(e, (sources.RateLimited, sources.NoAccount)):
		msg = str(e)
	elif isinstance(e, urllib.error.HTTPError):
		msg = t("The server answered with error %d.") % e.code
	elif isinstance(e, (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError)):
		msg = t("No connection. Try again in a moment.")
	else:
		msg = t("Lumen couldn't load this page.")
	home = xbmcgui.Window(10000)
	try:
		last = float(home.getProperty(FAILED_SAID) or 0)
	except ValueError:
		last = 0
	if time.time() - last > 20:
		home.setProperty(FAILED_SAID, str(time.time()))
		xbmcgui.Dialog().notification('Lumen', msg, xbmcgui.NOTIFICATION_WARNING, 6000)


def run(argv):
	handle = int(argv[1])
	params = dict(parse_qsl(argv[2].lstrip('?')))
	action = params.get('action', 'root')
	if action in ('nav_push', 'nav_back', 'nav_snap'):  # the info pages' own history (person page and back)
		from lumen import nav
		return {'nav_push': nav.push, 'nav_back': lambda _: nav.back(), 'nav_snap': nav.snap}[action](params)
	if action == 'prompt':
		return prompt()
	if action == 'publish':  # re-set the skin's row paths (e.g. after an update)
		from lumen import refresh
		return refresh.publish()
	if action == 'subs':
		from lumen import subs
		return subs.run(params, PROFILE)
	if action == 'backstop':  # the setting was clicked: the keymap follows it at once
		from lumen import backstop
		return backstop.sync()
	if action == 'longpress':  # General > Long press a title was changed: the keymap follows it at once
		from lumen import longpress
		return longpress.sync()
	if action == 'subs_style':  # Settings > Subtitles: size, colour, background...
		from lumen import subsstyle
		return subsstyle.press(params)
	if action == 'subsites':  # Settings > Subtitles > Subtitle sites
		from lumen import subsites
		return subsites.settings()
	if action == 'subs_lang':  # Settings > Subtitles > Preferred language
		from lumen import sublang
		return sublang.pick()
	if action == 'subs_look':  # Settings > Sources > Show if files have subtitles in
		from lumen import sublang
		return sublang.pick_look()
	if action == 'audio_look':  # Settings > Sources > Show if files have audio in
		from lumen import sublang
		return sublang.pick_audio()
	if action == 'stream_subs':
		from lumen import streamsubs
		return streamsubs.auto(params)
	if action == 'subtitles':
		from lumen import streamsubs
		return streamsubs.panel(params)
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
	if action == 'dl_folder':
		from lumen import downloads  # Lumen settings > Downloads > Download folder
		return downloads.pick_folder(tv=params.get('kind') == 'tv')
	if action in ('dl_add', 'dl_cancel', 'dl_retry', 'dl_start', 'dl_play', 'dl_season'):
		from lumen import downloads
		return {'dl_add': downloads.add, 'dl_cancel': downloads.cancel, 'dl_retry': downloads.retry,
		        'dl_start': downloads.start, 'dl_play': downloads.play, 'dl_season': downloads.season}[action](params)
	if action == 'povpatch':
		from lumen import povpatch
		return povpatch.apply()
	if action == 'glass':  # rebuild the top bar's blurred glass for every row (after its size changed, or Lumen settings >
		from lumen import config, refresh  # Advanced > Blur with Pillow was switched); Lite mode has none
		if not config.lite():
			refresh.add_glass()
		return refresh.publish()
	if action == 'mylist':
		from lumen import mylist
		return mylist.toggle(params)
	if action == 'mark':
		from lumen import movie
		return movie.mark(params)
	if action in ('card_state', 'play_show', 'play_start', 'cw_hide'):
		from lumen import cardmenu  # a card's click / long press, and its menu (Custom_1156)
		return {'card_state': cardmenu.state, 'play_show': cardmenu.play_show, 'play_start': cardmenu.play_start,
		        'cw_hide': cardmenu.hide}[action](params)
	if action in ('corners', 'corners_custom', 'corners_section'):
		from lumen import corners  # Lumen settings > Appearance: Corners, and per section
		if action == 'corners_section':
			return corners.pick_section(params.get('section'))
		return corners.pick() if action == 'corners' else corners.toggle_custom()
	if action in ('manage', 'send_history', 'refresh_now', 'display_mode', 'toggle_downloads', 'language',
	              'meta_language', 'mdblist', 'tmdb_key', 'mdblist_quota'):
		from lumen import manager, refresh  # the gear menu's entries (Custom_1103), the buttons of the skin's settings page
		return {'manage': manager.manage, 'send_history': manager.send_history,
		        'mdblist': manager.mdblist_signin, 'tmdb_key': manager.tmdb_key,
		        'mdblist_quota': lambda: refresh.check_quota(params.get('force') == '1'),
		        'refresh_now': manager.refresh_now, 'display_mode': manager.display_mode,
		        'toggle_downloads': manager.toggle_downloads, 'language': manager.language,
		        'meta_language': manager.meta_language}[action]()
	try:
		items, content = _directory(action, params)
	except Exception as e:
		items, content = [], 'videos'
		_failed(action, e)

	# Tell the skin this page's data is in (it shows skeletons until the marker matches what is open).
	done = {'seasons': ('lumen.show.loaded', params.get('tmdb_id')),
	        'cast': ('lumen.movie.loaded', params.get('tmdb_id')),
	        'episode_cast': ('lumen.ep.loaded', '%s_%s_%s' % (params.get('tmdb_id'), params.get('season'), params.get('episode'))),
	        'person': ('lumen.person.loaded', params.get('tmdb_id'))}
	home = xbmcgui.Window(10000)
	if action in done:
		home.setProperty(*done[action])
	elif action == 'episodes':
		home.setProperty('lumen.show.eps_id', params.get('tmdb_id', ''))
		home.setProperty('lumen.show.eps_season', params.get('season', ''))
	xbmcplugin.setContent(handle, content)
	xbmcplugin.addDirectoryItems(handle, items, len(items))
	xbmcplugin.endOfDirectory(handle, succeeded=True, cacheToDisc=False)
	if action == 'movie_more':
		# the row's call is done, even empty or failed: the skin stops keeping its place (after the cards, which Kodi
		# has now, or the row would close for a moment). Then save the titles' details it fetched.
		home.setProperty('lumen.movie.more_%s' % params.get('kind'), params.get('tmdb_id', ''))
		from lumen import movie
		movie.flush()
