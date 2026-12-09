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


def _person(name, role, profile_path, owner):
	li = xbmcgui.ListItem(name or '', role or '', offscreen=True)
	li.setProperties(owner)  # which movie / episode this is for, so the skin never shows a previous title's people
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
				photos[key] = (p.get('name'), p.get('profile_path'))
			if role not in roles[key]:
				roles[key].append(role)
	return [_person(photos[k][0], ', '.join(t(r) for r in roles[k]), photos[k][1], owner) for k in order]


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
	from lumen import mylist
	mylist.publish('movie', tmdb_id)
	from lumen import downloads
	downloads.publish_state('lumen.movie', 'movie', tmdb_id)
	owner = {'tmdb_id': str(tmdb_id)}
	items = _crew_items(crew, (('Director', ('Director',)), ('Writer', ('Screenplay', 'Writer', 'Story', 'Novel'))), owner)
	return items + [_person(p.get('name'), p.get('character'), p.get('profile_path'), owner) for p in (credits.get('cast') or [])[:CAST]]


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
	home.setProperty('lumen.ep.plot', data.get('overview') or '')
	home.setProperty('lumen.ep.watched', '1' if is_watched(tmdb_id, season, number) else '')
	from lumen import downloads
	downloads.publish_state('lumen.ep', 'episode', tmdb_id, season, number)
	if data.get('still_path'):
		home.setProperty('lumen.ep.still', config.shrink(IMG + 'w1280' + data['still_path']))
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
	return items + [_person(p.get('name'), p.get('character'), p.get('profile_path'), owner) for p in people[:CAST]]


# --- Watched toggle -------------------------------------------------------------------------------------------
# POV does the marking (its own watched list + MDBList, the provider it is set to); Lumen reads POV's database to
# know the current state and refreshes its own rows afterwards.

POV_DB = 'special://profile/addon_data/plugin.video.pov/mdblcache.db'
POV_OLD_DB = 'special://profile/addon_data/plugin.video.pov/watched.db'


def is_watched(tmdb_id, season=None, episode=None):
	import os
	import sqlite3
	import xbmcvfs
	path = xbmcvfs.translatePath(POV_DB)
	if not os.path.exists(path):
		path = xbmcvfs.translatePath(POV_OLD_DB)
		if not os.path.exists(path):
			return False
	con = sqlite3.connect(path, timeout=5)
	try:
		if season is None:
			row = con.execute("SELECT 1 FROM watched_status WHERE db_type = 'movie' AND media_id = ?", (str(tmdb_id),)).fetchone()
		else:
			row = con.execute("SELECT 1 FROM watched_status WHERE db_type = 'episode' AND media_id = ? AND season = ? AND episode = ?",
			                  (str(tmdb_id), int(season), int(episode))).fetchone()
		return bool(row)
	except sqlite3.Error:
		return False
	finally:
		con.close()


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
	from lumen import refresh, sources
	try:
		refresh.refresh(refresh.personal_keys(), reserve=sources.RESERVE_CONTINUE)
	except sources.RateLimited:
		pass  # the service catches up within the hour
	except Exception as e:
		refresh.log('continue refresh after mark failed: %s' % e, xbmc.LOGWARNING)
