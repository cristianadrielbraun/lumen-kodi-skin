"""What the lists of Lumen's pages hold. The skin's lists ask for an action (cast, tmdb_id=...): of the running service
(lane.py), or by a plugin call while that isn't there (plugin.py). page() makes the cards, and sets what the page says about
its title on the Home window.
"""
import json
import os
import time
from urllib.parse import parse_qsl

import xbmc
import xbmcgui
import xbmcvfs

from lumen import cards, config, lang
from lumen.lang import t

PROFILE = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.lumen/')
CONTENT = {'movie': 'movies', 'tv': 'tvshows', 'episode': 'episodes'}
FULL = 'list', 'discover', 'library', 'similar', 'mine', 'mine_set'  # what the full-list page asks for
SETTLE = 1.5  # seconds a page is left alone before its sources are looked for (the service: ahead.py)


class Page:
	"""A list's cards, their kind (Kodi's content type), and what is left to do once Kodi has them: gone(), what the page is told
	then, and ahead(), slow work of another add-on."""

	def __init__(self, made=(), content='videos', gone=None, ahead=None):
		self.cards, self.content, self.gone, self.ahead = list(made), content, gone, ahead


def page(asked):
	"""The page's list; asked: the call, as it came (action=...&...). One that can't be had is empty, and says why (_failed)."""
	params = dict(parse_qsl(asked))
	action = params.get('action', 'root')
	fresh()
	try:
		made = _page(action, params)
	except Exception as e:
		_failed(action, e)
		made = Page()
	_mark(action, params)
	if action in FULL and 'v' not in params and 'row' not in params:
		xbmcgui.Window(10000).setProperty('lumen.jump.list.of', asked if action in ('library', 'mine') else '')  # whose the letters are (browse.py)
	if action in FULL and made.cards:
		made.cards[0].props['owner'] = asked.partition('&v=')[0] if action == 'mine_set' else asked  # the full-list page hides the last list's cards until these are there (the skin's L_ListOther)
	if action == 'movie_more':
		# the row's call is done, even empty or failed: the skin stops keeping its place. Only once Kodi has the cards, or
		# the row would close for a moment
		made.gone = lambda: _set('lumen.movie.more_%s' % params.get('kind'), params.get('tmdb_id'), 'lumen.movie.id')
	return made


def fresh():
	"""The service lives long: the settings, the language and the interface's size as they are now."""
	config._gui.clear()
	lang.forget()


def _page(action, params):
	if action == 'widget':  # a row of Home, when its file won't do (rowfiles.py)
		from lumen import refresh, rowfiles, rowstyles
		data = read_widget(params['key']) or {}
		first = data.get('items', [{}])[0] if data.get('items') else {}
		of = refresh.widgets().get(params['key']) or {'source': ''}
		# row: which row they are from (build_home.py slot_var)
		return Page(_titles(cards.row(data, params['key'], config.row_limit()), mine='_library_' in params['key'] or config.local_only(), brief=rowstyles.of(of) == 'facts', spine=rowstyles.of(of) == 'spine', number=rowstyles.told_as(of), row=rowfiles.row_name(params['key'], params.get('v', ''))),
		            CONTENT.get(first.get('mediatype') == 'episode' and 'episode' or data.get('media'), 'videos'))
	media = params.get('media', 'movie')
	content = CONTENT.get(media, 'videos')
	if action == 'list':
		return Page(_titles(full_list(PROFILE, params['list_id'], media)), content)
	if action == 'discover':
		return Page(_titles(discover_list(PROFILE, params)), content)
	if action == 'library':  # what Kodi's library has (a row's See all)
		from lumen import browse, library
		every, mode = library.full(media, params.get('mode') or 'all'), params.get('mode') or 'all'
		made, at = _titles(every, mine=True), browse.publish_marks('list', [(item['label'], 0) for item in every], 'title' if mode == 'all' else '')
		for n, letter in at.items():
			made[n].props['jump'] = letter
		return Page(made, content)
	if action in ('mine_sets', 'mine_set'):  # the collections of what you have, and the movies of one
		from lumen import browse
		return Page((browse.sets if action == 'mine_sets' else browse.set_)(params), 'movies')
	if action == 'mine_continue':  # the Overview's first tile
		from lumen import overview
		return Page(overview.continue_(params), 'videos')
	if action in ('mine', 'mine_jobs'):  # Home's Library tab
		from lumen import mine
		return Page(mine.page(params) if action == 'mine' else mine.jobs(params), content if 'media' in params else 'videos')
	if action == 'mine_find':  # what you have, on the search page
		from lumen import find
		return Page(find.page(params), 'videos')
	if action == 'similar':  # the card menu's More like this
		return Page(_titles(similar_list(PROFILE, media, params['tmdb_id'])), content)
	if action == 'search':
		if not params.get('query') or config.local_only():
			return Page()
		from lumen import refresh
		found = []
		try:
			found = refresh.fetcher().search(media, params['query'])
		finally:  # the search page's row goes when it has nothing and another has (tools/build_home.py something)
			home = xbmcgui.Window(10000)
			if home.getProperty('lumen.query_raw') == params['query']:
				home.setProperty('lumen.found.' + media, 'some' if found else 'none')
		return Page(_titles(found), content)
	if action == 'surprise':
		from lumen import surprise
		look, own = cards.Look(), bool(params.get('own')) or config.local_only()
		return Page([cards.of(title, look, mine=own, why=why) for title, why in surprise.pick(media, params.get('roll') or '', own=own)], content)
	if action in ('dl_groups', 'dl_items'):
		from lumen import downloads
		return Page(downloads.page_groups() if action == 'dl_groups' else downloads.page_items(params.get('group') or ''))
	if action == 'person':  # the person page: their details, and the titles they are known for
		from lumen import person
		return Page(person.page(PROFILE, params['tmdb_id']))
	tmdb_id = params.get('tmdb_id')
	if action == 'seasons':
		from lumen import show
		made, offered = show.seasons(PROFILE, params['tmdb_id'])
		return Page(made, ahead=offered and _look_ahead(1150, ('lumen.show.id', tmdb_id), 'episode', tmdb_id, *offered))
	if action == 'episodes':
		from lumen import nav, show, warm
		made, season = show.episodes(PROFILE, params['tmdb_id'], params.get('season', '')), params.get('season')
		nav.aim(made, tmdb_id, season)
		return Page(made, 'episodes', ahead=warm.seasons(tmdb_id, season) if season else None)
	if action == 'cast':
		from lumen import movie
		return Page(movie.cast(PROFILE, params['tmdb_id']), ahead=_look_ahead(1154, ('lumen.movie.id', tmdb_id), 'movie', tmdb_id))
	if action == 'episode_cast':
		from lumen import movie
		season, number = params.get('season'), params.get('episode')
		return Page(movie.episode(PROFILE, params['tmdb_id'], season or 0, number or 0), ahead=_look_ahead(
			1155, ('lumen.ep.key', '%s_%s_%s' % (tmdb_id, season, number)), 'episode', tmdb_id, season, number))
	if action == 'movie_more':  # the movie page's rows under the cast: More like this, the director's, the genres'
		from lumen import movie
		return Page(movie.more(PROFILE, params['tmdb_id'], params.get('kind')), 'movies')
	return Page(_root())


def _titles(items, mine=False, **more):
	look = cards.Look()
	return [cards.of(it, look, mine, **more) for it in items]


def _root():
	"""Lumen opened as an add-on: its rows."""
	from urllib.parse import urlencode
	from lumen import refresh
	return [cards.Card('%s: %s' % (t('Movies') if spec['media'] == 'movie' else t('TV'), t(spec['title'])),
	                   cards.PLUGIN + urlencode({'action': 'widget', 'key': key}), {'more': 'true'}) for key, spec in refresh.widgets().items()]


def _set(name, value, still):
	"""Home property name = value, if the property still (what the open page is about) is that value too: a page left meanwhile
	must not mark the next one as loaded."""
	home = xbmcgui.Window(10000)
	if value and home.getProperty(still) == value:
		home.setProperty(name, value)


def _mark(action, params):
	"""Tell the skin that the page's data is in: it shows skeletons until the mark is what the page is about."""
	tmdb_id = params.get('tmdb_id') or ''
	if action == 'seasons':
		_set('lumen.show.loaded', tmdb_id, 'lumen.show.id')
	elif action == 'episodes':
		_set('lumen.show.eps_season', params.get('season'), 'lumen.show.season')
		_set('lumen.show.eps_id', tmdb_id, 'lumen.show.id')
	elif action == 'cast':
		_set('lumen.movie.loaded', tmdb_id, 'lumen.movie.id')
	elif action == 'episode_cast':
		_set('lumen.ep.loaded', '%s_%s_%s' % (tmdb_id, params.get('season'), params.get('episode')), 'lumen.ep.key')
	elif action == 'person':
		_set('lumen.person.loaded', tmdb_id, 'lumen.person.id')


def _look_ahead(window, still, *title):
	"""ahead.request for the title of a page. From the service a moment after the page opened, if it still is: POV's search is
	heavy, and the page moves in meanwhile."""
	def request():
		from lumen import ahead
		if config.service:
			if xbmc.Monitor().waitForAbort(SETTLE) or not xbmc.getCondVisibility('Window.IsActive(%d)' % window) or \
					xbmcgui.Window(10000).getProperty(still[0]) != still[1]:
				return
		ahead.request(*title)
	return request


FAILED_SAID = 'lumen.failed_said'  # Home property: when the last "couldn't load" notification showed


def _failed(action, e):
	"""A page whose data can't be had: an empty page and one short notification (not Kodi's script error)."""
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


def discover_list(profile, params):
	"""A genre / filter page (TMDb discover): 100 titles, cached on disk for a day; up to three days old they show while they are
	fetched again (show.cached)."""
	from lumen import refresh, show
	media = params.get('media', 'movie')
	query = {k: v for k, v in params.items() if k not in ('action', 'media', 'title')}
	ready = params.get('what')  # a row of tmdbrows.py
	if ready:
		from lumen import tmdbrows
		query = {'what': ready, 'sort': params.get('sort') or 'popular', **({'in': tmdbrows.country()[0]} if tmdbrows.by_country(ready) else {})}
	if 'genre' in query:
		query['with_genres'] = query.pop('genre')
	def fetch():
		f = refresh.fetcher()
		items = tmdbrows.widget(f, dict(params, media=media), 100) if ready else f.discover_widget(media, query, limit=100)
		f.meta.save()
		return items
	name = 'discover_%s_%s' % (media, '_'.join('%s-%s' % kv for kv in sorted(query.items())))
	return show.cached(profile, lang.key(name.replace('.', '').replace('|', '-'), titled=True), 86400, fetch, 3 * 86400)


def similar_list(profile, media, tmdb_id):
	"""TMDb's recommendations for a title (its similar titles when it has none), cached on disk for a day; older ones show while they
	are fetched again."""
	from lumen import refresh, show
	def fetch():
		f = refresh.fetcher()
		items = f.similar_widget(media, tmdb_id)
		f.meta.save()
		return items
	return show.cached(profile, lang.key('similar_%s_%s' % (media, tmdb_id), titled=True), 86400, fetch, show.OLD)


def full_list(profile, list_id, media):
	"""Up to FULL_LIMIT titles of one MDBList list, cached on disk for 30 minutes; up to six hours old, as its row on Home can be, they
	show while they are fetched again."""
	from lumen import refresh, show
	from lumen.sources import FULL_LIMIT
	def fetch():
		f = refresh.fetcher()
		items = f.mdblist_widget(list_id, media, FULL_LIMIT)
		f.meta.save()  # the ~160 new titles' details are reused next time
		return items
	return show.cached(profile, lang.key('list_%s_%s' % (str(list_id).replace('/', '-'), media), titled=True), 1800, fetch, 6 * 3600)
