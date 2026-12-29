"""Data for the skin's movie and episode pages (Custom_1154_LumenMovie.xml, Custom_1155_LumenEpisode.xml).

The card's onclick copies what the row already knows (title, art, plot, year, genres, rating, runtime) into
Window(Home).Property(lumen.movie.*) so the page renders instantly. The page's cast row then calls
action=cast, which also publishes the details only TMDb's full record has: tagline, director(s), writers,
age rating. One TMDb call per movie, cached on disk for a week; an older copy is shown while it is fetched again (show.cached).

The lists' cards are cards.Card, for whoever asked (pages.py). A page's properties are worked out first and set together: each
one set makes the screen wait a little.
"""
import xbmcgui

from lumen.show import OLD, cached, publish, settled, _fetcher
from lumen import cards, config, nav, wrap
from lumen.lang import t
from lumen.sources import IMG

MOVIE_TTL = 7 * 86400
CAST = 20
PROFILE_SIZE = 'w185'
CERT_COUNTRIES = ('US', 'GB', 'CZ')  # first one TMDb has a rating for


def details(profile, tmdb_id):
	from lumen import lang
	extra = ',translations' if lang.spanish() else ''
	return cached(profile, lang.key('movie_%s' % tmdb_id), MOVIE_TTL, lambda: lang.overlay(_fetcher().tmdb(
		'/movie/%s' % tmdb_id, language='en-US', append_to_response='credits,release_dates' + extra)),
	              settled('release_date'))


def _certification(data):
	by_country = {r.get('iso_3166_1'): r.get('release_dates') or [] for r in (data.get('release_dates') or {}).get('results') or []}
	for country in CERT_COUNTRIES:
		for release in by_country.get(country, []):
			if release.get('certification'):
				return release['certification']
	return ''


def _names(people, jobs, limit=3):
	seen = []
	for p in people:
		if p.get('job') in jobs and p.get('name') not in seen:
			seen.append(p['name'])
	return ', '.join(seen[:limit])


def _person(p, role, owner):
	"""owner: which movie / episode this is for, so the skin never shows a previous title's people. The card opens the person
	page (Custom_1157, person.py)."""
	return cards.Card(p.get('name') or '', '%sperson=%s' % (cards.PLUGIN, p.get('id')), dict(
		owner, person=p.get('id'), label2=role, thumb=IMG + PROFILE_SIZE + p['profile_path'] if p.get('profile_path') else ''))


def _crew_items(crew, groups, owner, limit=3):
	"""Directors then writers as ribbon items; someone in both groups appears once as 'Director, Writer'."""
	order, roles, photos = [], {}, {}
	for role, jobs in groups:
		for p in crew:
			if p.get('job') not in jobs:
				continue
			key = p.get('id')
			if key not in roles:
				if sum(1 for k in order if role in roles[k]) >= limit:
					continue
				order.append(key)
				roles[key] = []
				photos[key] = p
			if role not in roles[key]:
				roles[key].append(role)
	return [_person(photos[k], ', '.join(t(r) for r in roles[k]), owner) for k in order]


def cast(profile, tmdb_id):
	"""Cast & crew ribbon (directors, writers, then cast); also sets lumen.movie.tagline / director / writer / cert / watched /
	inlist and the download's state on the Home window; the scores as soon as they are in, and what is in your file (files.py)."""
	from lumen import downloads, files, library, mylist, scores, trailers
	arriving, trailer = scores.start(profile, 'movie', tmdb_id), trailers.start(profile, 'movie', tmdb_id)
	data = details(profile, tmdb_id)
	credits = data.get('credits') or {}
	crew = credits.get('crew') or []
	yours = files.versions('movie', tmdb_id)
	values = {'tagline': data.get('tagline'), 'director': _names(crew, ('Director',)),
	          'writer': _names(crew, ('Screenplay', 'Writer', 'Story', 'Novel')), 'cert': _certification(data),
	          'watched': '1' if is_watched(tmdb_id) else '', 'inlist': '1' if mylist.contains('movie', tmdb_id) else '',
	          'local': '1' if any(version.number for version in yours) else '', **files.said('movie', tmdb_id, some=yours), **library.late('movie', tmdb_id)}
	values.update(downloads.page_state('movie', tmdb_id))
	publish('lumen.movie', values, ('lumen.movie.id', tmdb_id))
	reading = files.follow('movie', tmdb_id, some=yours)
	scores.wait(arriving)
	trailers.wait(trailer)
	files.wait(reading)
	owner = {'tmdb_id': tmdb_id}
	items = _crew_items(crew, (('Director', ('Director',)), ('Writer', ('Screenplay', 'Writer', 'Story', 'Novel'))), owner)
	return items + [_person(p, p.get('character'), owner) for p in (credits.get('cast') or [])[:CAST]]


def episode_record(profile, tmdb_id, season, number):
	"""TMDb's record of an episode, with its people."""
	from lumen import lang
	extra = ',translations' if lang.spanish() else ''
	return cached(profile, lang.key('episode_%s_%s_%s' % (tmdb_id, season, number)), MOVIE_TTL, lambda: lang.overlay(_fetcher().tmdb(
		'/tv/%s/season/%s/episode/%s' % (tmdb_id, season, number), language='en-US', append_to_response='credits' + extra)),
	              settled('air_date'))


def still(data):
	"""The picture behind an episode's page."""
	return config.shrink(IMG + 'w1280' + data['still_path']) if data.get('still_path') else ''


def episode(profile, tmdb_id, season, number):
	"""Cast & crew ribbon for the episode page (directors, writers, guest stars, then the regular cast); also sets lumen.ep.title / plot / still /
	aired / runtime / rating / director / writer on the Home window from TMDb's episode record."""
	from lumen import downloads, files, lang, spoilers
	data = episode_record(profile, tmdb_id, season, number)
	crew = data.get('crew') or []
	plot = wrap.lines(data.get('overview'))
	watched = is_watched(tmdb_id, season, number)
	hide = not watched and spoilers.on()  # Lumen settings > General > Hide episode spoilers
	picture = still(data)
	yours = files.versions('episode', tmdb_id, season, number)
	values = {
		'plot': '' if hide else plot, 'spoiler': '1' if hide else '', 'watched': '1' if watched else '',
		# what the page's Show anyway button puts back (Custom_1155_LumenEpisode.xml), and mark() once it is watched
		'plot_full': plot if hide else '', 'still_full': picture if hide else '',
		'aired': lang.date(data.get('air_date') or ''), 'runtime': str(data.get('runtime') or ''),
		'rating': '%.1f' % data['vote_average'] if data.get('vote_average') else '', 'director': _names(crew, ('Director',)),
		'writer': _names(crew, ('Writer', 'Screenplay', 'Teleplay', 'Story')),
		'local': '1' if any(version.number for version in yours) else '', **files.said('episode', tmdb_id, season, number, some=yours)}
	if data.get('name'):
		values['title'] = data['name']
	if hide or picture:
		values['still'] = spoilers.one(data.get('still_path')) if hide else picture
	values.update(downloads.page_state('episode', tmdb_id, season, number))
	publish('lumen.ep', values, ('lumen.ep.key', '%s_%s_%s' % (tmdb_id, season, number)))
	files.wait(files.follow('episode', tmdb_id, season, number, yours))
	people, seen = [], set()
	for person in (data.get('guest_stars') or []) + ((data.get('credits') or {}).get('cast') or []):
		if person.get('id') in seen:
			continue
		seen.add(person.get('id'))
		people.append(person)
	owner = {'tmdb_id': tmdb_id, 'season': season, 'episode': number}
	items = _crew_items(crew, (('Director', ('Director',)), ('Writer', ('Writer', 'Screenplay', 'Teleplay', 'Story'))), owner)
	return items + [_person(p, p.get('character'), owner) for p in people[:CAST]]


# --- More rows under the cast: More like this, More from <director>, the movie's genres -----------------------
# Each row is its own call (action=movie_more&kind=...), made once the cast row has loaded. Every card carries the
# movie it belongs to (owner) and the row's name (row_title): the skin shows a row only once its cards are this
# movie's, and takes the row's name from its first card.

MORE = 20  # cards per row; More like this and the genres row end with a 'See all' card past that
MORE_TTL = 86400


def _fetch_items(get):
	"""get(fetcher) -> items, with the titles' details kept on disk (metadb.py); those it had to fetch are kept too."""
	from lumen import refresh
	f = refresh.fetcher()
	items = get(f)
	f.meta.save()
	return items


def _director(data):
	"""The movie's first director: (TMDb person id, name), or (None, '')."""
	for p in (data.get('credits') or {}).get('crew') or []:
		if p.get('job') == 'Director' and p.get('id'):
			return p['id'], p.get('name') or ''
	return None, ''


def _director_items(profile, data, tmdb_id):
	"""The other movies the director directed, best known first (TMDb's vote count), through the person record the
	person page also reads."""
	person_id, _ = _director(data)
	if not person_id:
		return []
	from lumen import lang, person

	def fetch():
		d = person.details(profile, person_id)
		votes = {}
		for c in (d.get('combined_credits') or {}).get('crew') or []:
			if c.get('job') == 'Director' and c.get('media_type') == 'movie' and c.get('id') and str(c['id']) != str(tmdb_id):
				votes[c['id']] = max(votes.get(c['id'], 0), c.get('vote_count') or 0)
		ids = sorted(votes, key=votes.get, reverse=True)[:MORE]
		return _fetch_items(lambda f: f._items('movie', ids, limit=MORE))
	return cached(profile, lang.key('movie_dir_%s_%s' % (person_id, tmdb_id), titled=True), MORE_TTL, fetch, OLD)


def _similar_items(profile, tmdb_id):
	"""TMDb's recommendations (else its similar titles): the row's worth, one more to know whether to add See all (the
	full list, action=similar, fetches its 60 when opened)."""
	from lumen import lang
	return cached(profile, lang.key('similar_row_movie_%s' % tmdb_id, titled=True), MORE_TTL,
	              lambda: _fetch_items(lambda f: f.similar_widget('movie', tmdb_id, limit=MORE + 1)), OLD)


def _genre_items(profile, data, tmdb_id):
	"""Popular movies in the movie's first two genres together, or in its first genre alone when that finds too few:
	the row's worth (See all opens the genre's full list, action=discover). Returns (items, the discover parameters,
	[(genre id, name)] used)."""
	from lumen import lang
	genres = [(g['id'], g.get('name') or '') for g in data.get('genres') or [] if g.get('id')][:2]
	items, params, use = [], None, []
	for use in ([genres, genres[:1]] if len(genres) > 1 else [genres] if genres else []):
		params = {'media': 'movie', 'genre': ','.join(str(g) for g, _ in use)}
		query = {'with_genres': params['genre']}
		# query=query: this turn's, as the service can fetch it after the loop (cached)
		found = cached(profile, lang.key('genre_row_movie_%s' % params['genre'].replace(',', '-'), titled=True), MORE_TTL,
		               lambda query=query: _fetch_items(lambda f: f.discover_widget('movie', query, limit=MORE + 2)), OLD)
		items = [i for i in found if str(i['meta']['tmdb_id']) != str(tmdb_id)]
		if len(items) >= 10:
			break
	return items, params, use


def _genre_title(use):
	from lumen import lang
	names = [lang.genre(g, name) for g, name in use]
	if lang.ui_chain():
		names = [n.lower() for n in names]
	return (t('More %s') % t('%s & %s') % tuple(names)) if len(names) > 1 else t('More %s') % names[0]


def more(profile, tmdb_id, kind):
	"""action=movie_more: one of the rows under the cast."""
	data = details(profile, tmdb_id)
	see_all = None
	if kind == 'similar':
		items = _similar_items(profile, tmdb_id)
		title = t('More like this')
		see_all = {'action': 'similar', 'media': 'movie', 'tmdb_id': tmdb_id}
	elif kind == 'director':
		items = _director_items(profile, data, tmdb_id)
		title = t('More from %s') % _director(data)[1]
	elif kind == 'genre':
		items, params, use = _genre_items(profile, data, tmdb_id)
		title = _genre_title(use) if use else ''
		if params:
			see_all = dict(params, action='discover', title=title)
	else:
		return []
	shown = items[:MORE]
	if see_all and len(items) > MORE:
		from urllib.parse import urlencode
		shown.append(cards.more(title, cards.PLUGIN + urlencode(see_all)))
	look = cards.Look()
	return [cards.of(item, look, owner=tmdb_id, row_title=title) for item in shown]


# --- Watched toggle -------------------------------------------------------------------------------------------

def is_watched(tmdb_id, season=None, episode=None, kodi=True):
	"""As the show page reads it (show._records)."""
	from lumen import show
	return show.is_watched(tmdb_id, season, episode, kodi)


def reveal(home):
	"""The episode page's plot and still as Hide episode spoilers kept them (lumen.ep.plot_full / still_full)."""
	home.setProperty('lumen.ep.plot', home.getProperty('lumen.ep.plot_full'))
	if home.getProperty('lumen.ep.still_full'):
		home.setProperty('lumen.ep.still', home.getProperty('lumen.ep.still_full'))
	home.clearProperty('lumen.ep.spoiler')


def _key(media, tmdb_id, season, number):
	"""What the open page has in lumen.movie.id or lumen.ep.key."""
	return str(tmdb_id) if media == 'movie' else '%s_%s_%s' % (tmdb_id, season, number)


def _page(media, tmdb_id, season, number, now):
	"""The open pages follow a title that has just been watched, or marked, or unmarked (now: whether it is watched). By now they can show another one."""
	import time
	home = xbmcgui.Window(10000)
	if home.getProperty('lumen.movie.id' if media == 'movie' else 'lumen.ep.key') == _key(media, tmdb_id, season, number):
		home.setProperty('lumen.movie.watched' if media == 'movie' else 'lumen.ep.watched', '1' if now else '')
	if media == 'episode':  # show page reloads its seasons / episodes / Play button
		home.setProperty('lumen.show.rev', str(int(time.time())))
		nav.peek()
		if now and home.getProperty('lumen.ep.spoiler') and home.getProperty('lumen.ep.key') == '%s_%s_%s' % (tmdb_id, season, number):
			reveal(home)  # watched now: its open page shows what Hide episode spoilers hid


def played(play):
	"""A video stopped, and Lumen's history has it (the service): the page it was started from shows it."""
	from lumen import show
	home = xbmcgui.Window(10000)
	media, tmdb_id, season, number = play['media'], str(play['tmdb']), play['season'], play['episode']
	if media == 'movie' and home.getProperty('lumen.movie.id') == tmdb_id:
		_page(media, tmdb_id, None, None, is_watched(tmdb_id))
	elif media == 'episode' and home.getProperty('lumen.ep.key') == '%s_%s_%s' % (tmdb_id, season, number):
		_page(media, tmdb_id, season, number, is_watched(tmdb_id, season, number))
	elif media == 'episode':  # another one than its page shows: Up Next
		show._again(tmdb_id)


def _pov_mark(params, was):
	"""Have POV toggle it: in its own list, on Trakt or on MDBList, as it is set."""
	import time
	import xbmc
	from urllib.parse import urlencode
	media, tmdb_id, season, number = (params.get(k) for k in ('media', 'tmdb_id', 'season', 'episode'))
	pov = {'mode': 'mark_as_watched_unwatched_%s' % media, 'action': 'mark_as_unwatched' if was else 'mark_as_watched',
	       'tmdb_id': tmdb_id, 'title': params.get('title', ''), 'year': params.get('year', ''), 'refresh': 'false'}
	if media == 'episode':
		pov.update(season=season, episode=number)
	xbmc.executebuiltin('RunPlugin(plugin://plugin.video.pov/?%s)' % urlencode(pov))
	for _ in range(40):  # POV runs separately; wait (max ~10 s) until its database shows the change
		time.sleep(0.25)
		if is_watched(tmdb_id, season if media == 'episode' else None, number, kodi=False) != was:
			return True
	return False


def mark(params):
	"""Toggle watched for a movie (media=movie) or an episode (media=episode, season, episode): in Lumen's history, which tells MDBList
	(history.py). Not signed in, or with POV on Trakt, POV does it. MDBList is waited for, for some seconds, and the button
	says so (actions.Telling); if it doesn't answer, Lumen has the mark, and tells it later. Nothing else on the page changes before. page=1: from a page's button. What is returned, the
	rows that follow it, is done afterwards: the button isn't to look busy for them (actions.py done())."""
	import time
	import xbmc
	from lumen import account, actions, history, library, mine as library_tab, refresh, sources
	media, tmdb_id = params.get('media'), params.get('tmdb_id')
	season = params.get('season') if media == 'episode' else None
	number = params.get('episode') if media == 'episode' else None
	was = is_watched(tmdb_id, season, number)
	mine = history.on()
	if account.signed_in() and not mine:  # not filled yet: MDBList couldn't be asked when Lumen signed in
		try:
			history.need(sources.RESERVE_USER)
			mine, was = True, is_watched(tmdb_id, season, number)
		except Exception as e:
			refresh.log('no history yet: %s' % e, xbmc.LOGWARNING)
	now = not was
	leads = history.leads()
	text = (t('Marking as watched on MDBList') if now else t('Marking as unwatched on MDBList')) if leads else t('Marking as watched') if now else t('Marking as unwatched')
	telling = actions.Telling('movie.marking' if media == 'movie' else 'ep.marking', _key(media, tmdb_id, season, number), now, params.get('page') == '1', text, 'mdblist' if leads else '')
	try:
		with telling:
			# POV has nothing to take back of what only Kodi's library has as watched
			if not leads and is_watched(tmdb_id, season, number, kodi=False) == was and not _pov_mark(params, was):
				xbmcgui.Dialog().notification('Lumen', t('POV did not confirm the change'), xbmcgui.NOTIFICATION_WARNING, 3000)
				return
			how = 'told'
			if mine:
				title = history.key(media, tmdb_id, season, number)
				how = history.mark({title: time.time()}, history.WAIT) if now else history.unmark([title], history.WAIT)
			library.mark(media, tmdb_id, season, number, now)  # before the page: it asks Kodi's library too
		_page(media, tmdb_id, season, number, now)
	finally:
		telling.end()
	actions.told(how, t('Marked as watched') if now else t('Marked as unwatched'), t('Marked as watched in Lumen') if now else t('Marked as unwatched in Lumen'))

	def rows():
		library_tab.publish()  # the Library tab, if it is what this was marked from
		try:
			refresh.refresh(refresh.personal_keys(), reserve=sources.RESERVE_CONTINUE)
		except sources.RateLimited:
			pass  # the service catches up within the hour
		except Exception as e:
			refresh.log('continue refresh after mark failed: %s' % e, xbmc.LOGWARNING)
	return rows
