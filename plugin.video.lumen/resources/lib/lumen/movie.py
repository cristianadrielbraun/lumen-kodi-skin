"""Data for the skin's movie and episode pages (Custom_1154_LumenMovie.xml, Custom_1155_LumenEpisode.xml).

The card's onclick copies what the row already knows (title, art, plot, year, genres, rating, runtime) into
Window(Home).Property(lumen.movie.*) so the page renders instantly. The page's cast row then calls
action=cast, which also publishes the details only TMDb's full record has: tagline, director(s), writers,
age rating. One TMDb call per movie, cached on disk for a week.
"""
import xbmcgui

from lumen.show import cached, _fetcher
from lumen import config
from lumen.lang import t
from lumen.sources import IMG

MOVIE_TTL = 7 * 86400
CAST = 20
PROFILE_SIZE = 'w185'
CERT_COUNTRIES = ('US', 'GB', 'CZ')  # first one TMDb has a rating for


def _details(profile, tmdb_id):
	from lumen import lang
	extra = ',translations' if lang.spanish() else ''
	return cached(profile, lang.key('movie_%s' % tmdb_id), MOVIE_TTL, lambda: lang.overlay(_fetcher().tmdb(
		'/movie/%s' % tmdb_id, language='en-US', append_to_response='credits,release_dates' + extra)))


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
	li = xbmcgui.ListItem(p.get('name') or '', role or '', offscreen=True)
	li.setProperties(owner)  # which movie / episode this is for, so the skin never shows a previous title's people
	if p.get('id'):
		li.setProperty('person', str(p['id']))  # the card opens the person page (Custom_1157, person.py)
	profile_path = p.get('profile_path')
	if profile_path:
		li.setArt({'thumb': IMG + PROFILE_SIZE + profile_path})
	return ('', li, False)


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
	"""Cast & crew ribbon (directors, writers, then cast); also sets lumen.movie.tagline / director / writer / cert on the Home window."""
	home = xbmcgui.Window(10000)
	for key in ('tagline', 'director', 'writer', 'cert'):
		home.clearProperty('lumen.movie.' + key)
	data = _details(profile, tmdb_id)
	credits = data.get('credits') or {}
	crew = credits.get('crew') or []
	home.setProperty('lumen.movie.tagline', data.get('tagline') or '')
	home.setProperty('lumen.movie.director', _names(crew, ('Director',)))
	home.setProperty('lumen.movie.writer', _names(crew, ('Screenplay', 'Writer', 'Story', 'Novel')))
	home.setProperty('lumen.movie.cert', _certification(data))
	home.setProperty('lumen.movie.watched', '1' if is_watched(tmdb_id) else '')
	from lumen import mylist, scores
	mylist.publish('movie', tmdb_id)
	scores.publish(profile, 'movie', tmdb_id)
	from lumen import downloads
	downloads.publish_state('lumen.movie', 'movie', tmdb_id)
	owner = {'tmdb_id': str(tmdb_id)}
	items = _crew_items(crew, (('Director', ('Director',)), ('Writer', ('Screenplay', 'Writer', 'Story', 'Novel'))), owner)
	return items + [_person(p, p.get('character'), owner) for p in (credits.get('cast') or [])[:CAST]]


def episode(profile, tmdb_id, season, number):
	"""Cast & crew ribbon for the episode page (directors, writers, guest stars, then the regular cast); also sets lumen.ep.title / plot / still /
	aired / runtime / rating / director / writer on the Home window from TMDb's episode record."""
	home = xbmcgui.Window(10000)
	for key in ('plot', 'aired', 'runtime', 'rating', 'director', 'writer'):
		home.clearProperty('lumen.ep.' + key)
	from lumen import lang
	extra = ',translations' if lang.spanish() else ''
	data = cached(profile, lang.key('episode_%s_%s_%s' % (tmdb_id, season, number)), MOVIE_TTL, lambda: lang.overlay(_fetcher().tmdb(
		'/tv/%s/season/%s/episode/%s' % (tmdb_id, season, number), language='en-US', append_to_response='credits' + extra)))
	crew = data.get('crew') or []
	if data.get('name'):
		home.setProperty('lumen.ep.title', data['name'])
	watched = is_watched(tmdb_id, season, number)
	from lumen import spoilers
	hide = not watched and spoilers.on()  # Lumen settings > General > Hide episode spoilers
	home.setProperty('lumen.ep.plot', '' if hide else data.get('overview') or '')
	home.setProperty('lumen.ep.spoiler', '1' if hide else '')
	home.setProperty('lumen.ep.watched', '1' if watched else '')
	from lumen import downloads
	downloads.publish_state('lumen.ep', 'episode', tmdb_id, season, number)
	still = config.shrink(IMG + 'w1280' + data['still_path']) if data.get('still_path') else ''
	# what the page's Show anyway button puts back (Custom_1155_LumenEpisode.xml), and mark() once it is watched
	home.setProperty('lumen.ep.plot_full', (data.get('overview') or '') if hide else '')
	home.setProperty('lumen.ep.still_full', still if hide else '')
	if hide:
		home.setProperty('lumen.ep.still', spoilers.one(data.get('still_path')))
	elif still:
		home.setProperty('lumen.ep.still', still)
	aired = data.get('air_date') or ''
	if aired:
		import time
		try:
			aired = lang.date(aired)
		except ValueError:
			pass
	home.setProperty('lumen.ep.aired', aired)
	home.setProperty('lumen.ep.runtime', str(data.get('runtime') or ''))
	if data.get('vote_average'):
		home.setProperty('lumen.ep.rating', '%.1f' % data['vote_average'])
	home.setProperty('lumen.ep.director', _names(crew, ('Director',)))
	home.setProperty('lumen.ep.writer', _names(crew, ('Writer', 'Screenplay', 'Teleplay', 'Story')))
	people, seen = [], set()
	for person in (data.get('guest_stars') or []) + ((data.get('credits') or {}).get('cast') or []):
		if person.get('id') in seen:
			continue
		seen.add(person.get('id'))
		people.append(person)
	owner = {'tmdb_id': str(tmdb_id), 'season': str(season), 'episode': str(number)}
	items = _crew_items(crew, (('Director', ('Director',)), ('Writer', ('Writer', 'Screenplay', 'Teleplay', 'Story'))), owner)
	return items + [_person(p, p.get('character'), owner) for p in people[:CAST]]


# --- More rows under the cast: More like this, More from <director>, the movie's genres -----------------------
# Each row is its own call (action=movie_more&kind=...), made once the cast row has loaded. Every card carries the
# movie it belongs to (owner) and the row's name (row_title): the skin shows a row only once its cards are this
# movie's, and takes the row's name from its first card.

MORE = 20  # cards per row; More like this and the genres row end with a 'See all' card past that
MORE_TTL = 86400


PENDING = {}  # titles' details fetched by this call, saved once the row is on screen (flush)


def _fetch_items(get):
	"""get(fetcher) -> items, with the titles' details from the shared metadata cache (meta.json, ~4 MB). What this
	call fetched is saved by flush(), after the row has been handed to Kodi: on the box, reading and writing that file
	while the other rows' calls do the same took ~4 s, the row waiting on it."""
	import time
	from lumen import refresh
	start = time.time()
	f = refresh.fetcher()
	items = get(f)
	PENDING.update({k: v for k, v in f.meta.items() if isinstance(v, dict) and (v.get('t') or 0) >= start})
	return items


def flush():
	"""Merge what this call fetched into meta.json as it is now: the rows' calls run at once, and writing a whole
	copy read earlier would drop what the others added."""
	if not PENDING:
		return
	from lumen import refresh
	store = refresh.store()
	meta = store.read_meta()
	meta.update(PENDING)
	store.write_meta(meta)
	PENDING.clear()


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
		d = person._details(profile, person_id)
		votes = {}
		for c in (d.get('combined_credits') or {}).get('crew') or []:
			if c.get('job') == 'Director' and c.get('media_type') == 'movie' and c.get('id') and str(c['id']) != str(tmdb_id):
				votes[c['id']] = max(votes.get(c['id'], 0), c.get('vote_count') or 0)
		ids = sorted(votes, key=votes.get, reverse=True)[:MORE]
		return _fetch_items(lambda f: f._items('movie', ids, limit=MORE))
	return cached(profile, lang.key('movie_dir_%s_%s' % (person_id, tmdb_id), titled=True), MORE_TTL, fetch)


def _similar_items(profile, tmdb_id):
	"""TMDb's recommendations (else its similar titles): the row's worth, one more to know whether to add See all (the
	full list, action=similar, fetches its 60 when opened)."""
	from lumen import lang
	return cached(profile, lang.key('similar_row_movie_%s' % tmdb_id, titled=True), MORE_TTL,
	              lambda: _fetch_items(lambda f: f.similar_widget('movie', tmdb_id, limit=MORE + 1)))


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
		found = cached(profile, lang.key('genre_row_movie_%s' % params['genre'].replace(',', '-'), titled=True), MORE_TTL,
		               lambda: _fetch_items(lambda f: f.discover_widget('movie', query, limit=MORE + 2)))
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
	"""action=movie_more: one of the rows under the cast, as [(url, ListItem, folder)]."""
	from lumen import plugin
	data = _details(profile, tmdb_id)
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
	out = []
	for item in items[:MORE]:
		url, li, folder = plugin.listitem(item)
		out.append((url, li, folder))
	if see_all and len(items) > MORE:
		from urllib.parse import urlencode
		out.append(plugin.more_item(title, 'plugin://plugin.video.lumen/?' + urlencode(see_all)))
	for _, li, _ in out:
		li.setProperties({'owner': str(tmdb_id), 'row_title': title})
	return out


# --- Watched toggle -------------------------------------------------------------------------------------------
# POV does the marking (its own watched list + MDBList, the provider it is set to); Lumen reads POV's database to
# know the current state and refreshes its own rows afterwards.

def is_watched(tmdb_id, season=None, episode=None):
	"""From POV's watched records for its "Watched Status Provider" (POV, Trakt or MDBList), as the show page reads them."""
	from lumen import show
	key = ('movie', str(tmdb_id)) if season is None else ('episode', str(tmdb_id), int(season), int(episode))
	return key in show.watched_all()


def reveal(home):
	"""The episode page's plot and still as Hide episode spoilers kept them (lumen.ep.plot_full / still_full)."""
	home.setProperty('lumen.ep.plot', home.getProperty('lumen.ep.plot_full'))
	if home.getProperty('lumen.ep.still_full'):
		home.setProperty('lumen.ep.still', home.getProperty('lumen.ep.still_full'))
	home.clearProperty('lumen.ep.spoiler')


def mark(params):
	"""Toggle watched for a movie (media=movie) or an episode (media=episode, season, episode) via POV."""
	import time
	import xbmc
	from urllib.parse import urlencode
	home = xbmcgui.Window(10000)
	media, tmdb_id = params.get('media'), params.get('tmdb_id')
	season = params.get('season') if media == 'episode' else None
	number = params.get('episode') if media == 'episode' else None
	was = is_watched(tmdb_id, season, number)
	pov = {'mode': 'mark_as_watched_unwatched_%s' % media, 'action': 'mark_as_unwatched' if was else 'mark_as_watched',
	       'tmdb_id': tmdb_id, 'title': params.get('title', ''), 'year': params.get('year', ''), 'refresh': 'false'}
	if media == 'episode':
		pov.update(season=season, episode=number)
	xbmc.executebuiltin('RunPlugin(plugin://plugin.video.pov/?%s)' % urlencode(pov))
	for _ in range(40):  # POV runs separately; wait (max ~10 s) until its database shows the change
		time.sleep(0.25)
		if is_watched(tmdb_id, season, number) != was:
			break
	now = is_watched(tmdb_id, season, number)
	prop = 'lumen.movie.watched' if media == 'movie' else 'lumen.ep.watched'
	home.setProperty(prop, '1' if now else '')
	if now == was:
		xbmcgui.Dialog().notification('Lumen', t('POV did not confirm the change'), xbmcgui.NOTIFICATION_WARNING, 3000)
		return
	xbmcgui.Dialog().notification('Lumen', t('Marked as watched') if now else t('Marked as unwatched'), xbmcgui.NOTIFICATION_INFO, 2000, False)
	if media == 'episode':  # show page reloads its seasons / episodes / Play button
		home.setProperty('lumen.show.rev', str(int(time.time())))
		if now and home.getProperty('lumen.ep.spoiler') and home.getProperty('lumen.ep.key') == '%s_%s_%s' % (tmdb_id, season, number):
			reveal(home)  # watched now: its open page shows what Hide episode spoilers hid
	from lumen import refresh, sources
	try:
		refresh.refresh(refresh.personal_keys(), reserve=sources.RESERVE_CONTINUE)
	except sources.RateLimited:
		pass  # the service catches up within the hour
	except Exception as e:
		refresh.log('continue refresh after mark failed: %s' % e, xbmc.LOGWARNING)
