"""A title of yours that is another one: Kodi took the file for a movie, a show or an episode that it isn't.

  action=mine_fix   the card menu's Wrong title: media movie, tv (the show, or an episode you pick) or episode, tmdb_id, season, episode

You choose the right one among TMDb's, and it goes into Kodi's library in place of the other: its names, texts, people, numbers and pictures, for
the player and for other skins too. Kodi's own way (Refresh) isn't used: it deletes the title before it has asked for the new one, so without a
connection it would be gone, and it takes the first title found. Here nothing changes until TMDb has answered, and the title stays the same one
in the library, with when it was added, whether it was watched and where it was stopped. Only the cast stays the old one's there, as Kodi doesn't
let it be changed; Lumen takes that from TMDb.
"""
import json
import re

import xbmc
import xbmcgui

from lumen import identify, lang, library, net, paths
from lumen.lang import t

ORIGINAL = 'https://image.tmdb.org/t/p/original'  # as Kodi's scrapers give pictures
MANY = 8  # more episodes than this to set: how far it is shows
dialog = xbmcgui.Dialog()


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] correct: %s' % msg, level)


def fix(params):
	"""action=mine_fix."""
	from lumen import refresh
	media, tmdb = params.get('media'), str(params.get('tmdb_id'))
	f = refresh.fetcher()
	if media == 'episode':
		at = dialog.select(t('What is it?'), [identify._row(t('Another episode of this show'), t('Only this file changes'), 'DefaultTVShows.png'),
		                                      identify._row(t('Another show'), t('All of its episodes change'), 'DefaultTVShows.png')], useDetails=True)
		if at < 0:
			return None
		media = 'tv' if at else media
	elif media == 'tv':
		at = dialog.select(t('What is wrong?'), [identify._row(t('The show'), t('All of its episodes change'), 'DefaultTVShows.png'),
		                                         identify._row(t('One of its episodes'), t('Only that file changes'), 'DefaultTVShows.png')], useDetails=True)
		which = _which(tmdb) if at == 1 else None
		if at < 0 or at == 1 and not which:
			return None
		if which:
			media, params = 'episode', dict(params, season=which[0], episode=which[1])
	done = {'movie': _movie, 'tv': _show, 'episode': _episode}[media](f, tmdb, params)
	if not done:
		return None
	library.adopt()
	if done != 'out':
		dialog.notification(t('Corrected'), done, xbmcgui.NOTIFICATION_INFO, 3000, False)
	if media != 'movie':
		from lumen import show
		show._again(tmdb)
	return library.spread


def _one_of(numbers, path):
	"""The file it is about, when a title has several. None: none chosen."""
	if len(numbers) < 2:
		return numbers[0] if numbers else None
	files = [path(number) for number in numbers]
	at = dialog.select(t('Which file?'), [identify._row(identify._short(identify._tail(file)), file, 'DefaultVideo.png') for file in files], useDetails=True)
	return numbers[at] if at >= 0 else None


def _which(tmdb):
	"""(season, episode) of the one you pick among those you have of a show; None: none."""
	some = library._read('SELECT DISTINCT season, number FROM episode JOIN show ON show.id = episode.show WHERE tmdb = ? ORDER BY season = 0, season, number', (tmdb,))
	rows = []
	for season, number in some:
		file = library._about('episode', library.find('episode', tmdb, season, number)).get('file') or ''
		rows.append(identify._row(t('S%d · E%d  %s') % (season, number, library.episode_name(tmdb, season, number)), identify._tail(file), 'DefaultVideo.png'))
	at = dialog.select(t('Which episode?'), rows, useDetails=True) if rows else -1
	return some[at] if at >= 0 else None


def _group(media, path, number, files=()):
	"""What identify.py asks about: named as the file, or the show's folder, is."""
	if media == 'movie':
		above = path.rstrip('/\\')[:-len(identify._tail(path))].rstrip('/\\')
		name, year = identify._named({'path': path, 'folder': identify._tail(above), 'root': above})
	else:
		name, year = identify.guess(identify._tail(path))
	return identify.Group(media, name, year, '', list(files), '', number)


def _failed(e):
	log('nothing changed: %s' % e, xbmc.LOGWARNING)
	dialog.notification('Lumen', t('No connection. Try again in a moment.'), xbmcgui.NOTIFICATION_WARNING, 3000)


def _movie(f, tmdb, _):
	path = lambda number: library._about('movie', number).get('file') or ''
	number = _one_of(library.copies('movie', tmdb), path)
	if not number or not path(number):
		return None
	if number < 0:  # one you identified: say it again
		return identify._identify(f, _group('movie', path(number), 0, [path(number)])) and 'out'
	picked = identify._choose(f, _group('movie', path(number), number))
	if picked == 'out':
		identify._leave_out(['movie:%d' % number])
	if picked in (None, 'out') or picked['tmdb'] == tmdb:
		return picked if picked == 'out' else None
	try:
		with identify._Busy():
			about = record(f, 'movie', picked['tmdb'])
			_set('Movie', 'movieid', number, _of_movie(about))
			library.update({('movie', number)})
	except Exception as e:
		return _failed(e)
	return _called(about)


def _show(f, tmdb, _):
	numbers = [number for number, in library._read('SELECT id FROM show WHERE tmdb = ? AND EXISTS (SELECT 1 FROM episode WHERE show = show.id) ORDER BY id < 0', (tmdb,))]
	mine = [path for path, one in identify.own() if one['media'] == 'episode' and str(one['tmdb']) == tmdb]
	folder = lambda number: (library._rpc('VideoLibrary.GetTVShowDetails', tvshowid=number, properties=['file']).get('tvshowdetails') or {}).get('file') or '' if number > 0 else \
		_above(mine[0]) if mine else ''
	number = _one_of(numbers, folder)
	if not number:
		return None
	if number < 0:
		return identify._identify(f, _group('tv', folder(number), 0, mine)) and 'out'
	picked = identify._choose(f, _group('tv', folder(number), number))
	if picked == 'out':
		identify._leave_out(['show:%d' % number])
	if picked in (None, 'out') or picked['tmdb'] == tmdb:
		return picked if picked == 'out' else None
	episodes = library._rpc('VideoLibrary.GetEpisodes', tvshowid=number, properties=['season', 'episode', 'uniqueid', 'ratings', 'art']).get('episodes') or []
	try:
		with identify._Busy():
			about = record(f, 'tv', picked['tmdb'])
			seasons = sorted({e['season'] for e in episodes})
			with net.ThreadPoolExecutor(4) as pool:
				every = dict(zip(seasons, pool.map(lambda season: _season(picked['tmdb'], season), seasons)))
			_set('TVShow', 'tvshowid', number, _of_show(about))
			library.update({('show', number)})
	except Exception as e:
		return _failed(e)
	bar = xbmcgui.DialogProgressBG() if len(episodes) > MANY else None
	if bar:
		bar.create('Lumen', _called(about))
	for n, e in enumerate(episodes):
		try:
			_set('Episode', 'episodeid', e['episodeid'], _of_episode(every[e['season']].get(e['episode']) or {}, e['episode']), e)
		except LookupError as error:  # it went meanwhile: the others still get theirs
			log(str(error), xbmc.LOGWARNING)
		if bar:
			bar.update(100 * (n + 1) // len(episodes))
	for season in library._rpc('VideoLibrary.GetSeasons', tvshowid=number, properties=['season', 'art']).get('seasons') or []:
		poster = next((s.get('poster_path') for s in about.get('seasons') or [] if s.get('season_number') == season['season']), None)
		_set('Season', 'seasonid', season['seasonid'], {'art': {'poster': poster and ORIGINAL + poster}}, season)
	if bar:
		bar.close()
	return _called(about)


def _episode(f, tmdb, params):
	path = lambda number: library._about('episode', number).get('file') or ''
	number = _one_of(library.copies('episode', tmdb, params.get('season'), params.get('episode')), path)
	if not number or not path(number):
		return None
	picked = identify._choose_episode(f, tmdb, path(number))
	if picked == 'out':
		identify._leave_out([path(number) if number < 0 else 'episode:%d' % number])
	if picked in (None, 'out') or picked == (int(params['season']), int(params['episode'])):
		return picked if picked == 'out' else None
	season, episode = picked
	try:
		about = _season(tmdb, season).get(episode) or {}
		if number < 0:
			identify.renumber(path(number), season, episode)
		else:
			_set('Episode', 'episodeid', number, dict(_of_episode(about, episode), season=season, episode=episode))
			library.update({('episode', number)})
	except Exception as e:
		return _failed(e)
	return t('S%d · E%d  %s') % (season, episode, about.get('name') or '')


def _above(path):
	"""The folder of a show, from one of its files."""
	parts = path.replace('\\', '/').split('/')[:-1]
	return '/'.join(parts[:-1] if len(parts) > 1 and identify.SEASON.search(parts[-1]) else parts)


# --- The same title again (artwork.py) --------------------------------------------------------------------------------------

def renew(kind, name, number, values, was=None):
	"""Put a title's newer details in Kodi's library. Nothing goes that TMDb doesn't have, nor a picture that is there."""
	have = (was or library._rpc('VideoLibrary.Get%sDetails' % kind, properties=['art'], **{name: number}).get(kind.lower() + 'details') or {}).get('art') or {}
	values = {k: v for k, v in values.items() if v and k != 'episodeguide'}
	if 'art' in values:
		values['art'] = {k: v for k, v in values['art'].items() if not have.get(k)}
	for one in (values.get('ratings') or {}).values():
		one.pop('default', None)
	_set(kind, name, number, values, {})


def renew_show(about, number, tmdb):
	"""A show's, with its episodes'."""
	episodes = library._rpc('VideoLibrary.GetEpisodes', tvshowid=number, properties=['season', 'episode', 'art']).get('episodes') or []
	renew('TVShow', 'tvshowid', number, _of_show(about))
	bar = xbmcgui.DialogProgressBG() if len(episodes) > MANY else None
	if bar:
		bar.create('Lumen', _called(about))
	every = {}
	try:
		for n, e in enumerate(episodes):
			if e['season'] not in every:
				every[e['season']] = _season(tmdb, e['season'])
			known = every[e['season']].get(e['episode'])
			if known:
				renew('Episode', 'episodeid', e['episodeid'], _of_episode(known, e['episode']), e)
			if bar:
				bar.update(100 * (n + 1) // len(episodes))
	except Exception as e:  # it went meanwhile, or the connection did: the others keep what they have
		log('not all episodes: %s' % e, xbmc.LOGWARNING)
	finally:
		if bar:
			bar.close()


# --- What TMDb has, as Kodi's library has it ------------------------------------------------------------------------------

def record(f, media, tmdb):
	more = 'external_ids,credits,translations' if lang.spanish() else 'external_ids,credits'
	return lang.overlay(f.tmdb('/%s/%s' % (media, tmdb), language='en-US', append_to_response=more))


def _season(tmdb, season):
	"""{number: TMDb's record} of a season's episodes; none of a season that a show doesn't have."""
	from lumen import show
	try:
		return {e.get('episode_number'): e for e in show.season_data(paths.PROFILE, tmdb, season).get('episodes') or []}
	except net.error.HTTPError as e:
		if e.code != 404:
			raise
		return {}


def _called(about):
	year = (about.get('release_date') or about.get('first_air_date') or '')[:4]
	name = about.get('title') or about.get('name') or ''
	return '%s (%s)' % (name, year) if year else name


def _names(some):
	return [one['name'] for one in some or [] if one.get('name')]


def _crew(people, *jobs):
	return list(dict.fromkeys(p['name'] for p in people or [] if p.get('job') in jobs and p.get('name')))


def _numbers(about, *kinds):
	"""TMDb's number, and those that others have."""
	others = about.get('external_ids') or {}
	return dict({'tmdb': str(about['id'])}, **{kind: str(others[kind + '_id']) for kind in kinds if others.get(kind + '_id')})


def _rated(about):
	return {'themoviedb': {'rating': float(about.get('vote_average') or 0), 'votes': int(about.get('vote_count') or 0), 'default': True}}


def _pictures(about):
	return {kind: ORIGINAL + about[name] for kind, name in (('poster', 'poster_path'), ('fanart', 'backdrop_path'), ('thumb', 'still_path')) if about.get(name)}


def _of_movie(d):
	crew = (d.get('credits') or {}).get('crew')
	return {'title': d.get('title') or '', 'originaltitle': d.get('original_title') or '', 'sorttitle': '', 'plot': d.get('overview') or '', 'plotoutline': '',
	        'tagline': d.get('tagline') or '', 'genre': _names(d.get('genres')), 'studio': _names(d.get('production_companies')),
	        'country': _names(d.get('production_countries')), 'runtime': int(d.get('runtime') or 0) * 60, 'director': _crew(crew, 'Director'),
	        'writer': _crew(crew, 'Screenplay', 'Writer', 'Story', 'Novel'), 'mpaa': '', 'trailer': '', 'top250': 0,
	        'set': (d.get('belongs_to_collection') or {}).get('name') or '', 'uniqueid': _numbers(d, 'imdb'), 'ratings': _rated(d), 'art': _pictures(d),
	        **({'premiered': d['release_date']} if d.get('release_date') else {'year': 0})}


def _of_show(d):
	numbers = _numbers(d, 'imdb', 'tvdb')
	return {'title': d.get('name') or '', 'originaltitle': d.get('original_name') or '', 'sorttitle': '', 'plot': d.get('overview') or '',
	        'genre': _names(d.get('genres')), 'studio': _names(d.get('networks')), 'mpaa': '', 'status': d.get('status') or '', 'uniqueid': numbers, 'ratings': _rated(d),
	        'art': _pictures(d), 'episodeguide': json.dumps(numbers), **({'premiered': d['first_air_date']} if d.get('first_air_date') else {})}


def _of_episode(e, number):
	return {'title': e.get('name') or t('Episode %d') % number, 'plot': e.get('overview') or '', 'runtime': int(e.get('runtime') or 0) * 60,
	        'director': _crew(e.get('crew'), 'Director'), 'writer': _crew(e.get('crew'), 'Writer', 'Screenplay', 'Teleplay', 'Story'),
	        'uniqueid': {'tmdb': str(e['id'])} if e.get('id') else {}, 'ratings': _rated(e), 'art': _pictures(e),
	        **({'firstaired': e['air_date']} if e.get('air_date') else {})}


def _set(kind, name, number, values, was=None):
	"""Put it in Kodi's library, and take out the old title's numbers, ratings and pictures that the new one has none of. was: those, when they are
	known. LookupError when Kodi doesn't take it."""
	groups = [group for group in ('uniqueid', 'ratings', 'art') if group in values]
	if was is None:
		ask = groups + (['episodeguide'] if 'episodeguide' in values else [])
		was = library._rpc('VideoLibrary.Get%sDetails' % kind, properties=ask, **{name: number}).get(kind.lower() + 'details') or {}
	if 'episodeguide' in values:  # where Kodi's scan asks for the show's new episodes: as TMDb's scraper writes it; another's is its own
		try:
			ours = isinstance(json.loads(re.sub(r'</?episodeguide[^>]*>', '', was.get('episodeguide') or '')), dict)
		except ValueError:
			ours = False
		values = {k: v for k, v in values.items() if k != 'episodeguide' or ours}
	values = dict(values, **{group: {**{k: None for k in was.get(group) or {} if '.' not in k}, **values[group]} for group in groups})
	if library._rpc('VideoLibrary.Set%sDetails' % kind, **{name: number}, **values) != 'OK':
		raise LookupError("Kodi didn't take %s %d" % (kind, number))
