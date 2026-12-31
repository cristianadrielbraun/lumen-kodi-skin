#!/usr/bin/env python3
"""A stand-in for TMDb and MDBList on this machine, for the test Kodis (tools/bench_local.py): every id is a title, a show with
seasons and episodes, or a person, made up from the number, so the info pages, search and the full lists work without the
internet and always look the same. Pictures come from the bench's (bench_local.pictures), whatever size is asked for.

    server = serve(pictures, delay=0.05)    # on a free port: server.port; server.asked: every request; server.close()
    point(addon, server.port)               # a copy of plugin.video.lumen asks it instead of TMDb and MDBList
    server.account = Account()              # what somebody has at MDBList: watched, stopped halfway, watchlist

Without an account those questions are refused.
"""
import calendar
import json
import os
import random
import re
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

FIRST = 900000  # bench_local.title's ids: FIRST + n is "Test title n"
PICTURES = 60  # bench_local.PICTURES
GENRES = ((18, 'Drama'), (9648, 'Mystery'), (35, 'Comedy'), (53, 'Thriller'), (878, 'Science Fiction'), (10751, 'Family'))
WORDS = {'en': '''a quiet story about people who keep the harbour running through long winter when young detective returns home after
	years away she finds that nothing in this small town is what it was and an old friend has gone missing with only one night left to
	learn why her father never spoke of island he must choose between family duty and truth while strangers arrive by sea their past
	follows them into war without end hope mysterious signal from deep beneath ice brings together unlikely crew whose captain hides
	secret of his own'''.split(), 'es': '''una historia tranquila sobre la gente que mantiene el puerto en marcha durante un largo invierno
	cuando joven detective regresa a su pueblo tras muchos años lejos descubre que nada es lo que era y su mejor amiga ha desaparecido
	con sólo noche para saber por qué padre nunca habló de isla debe elegir entre deber familiar verdad mientras llegan extraños mar
	pasado los persigue hasta guerra sin fin esperanza misteriosa señal bajo hielo reúne tripulación improbable cuyo capitán esconde
	propio secreto'''.split()}
JOBS = ('Director', 'Screenplay', 'Producer', 'Editor')
SEASON, EPISODES = 10, 9  # episodes in a season that is over; in the last one


def story(n, least=160, most=560, language='en'):
	"""A plot for title n, of its own words and as long as TMDb's are: Kodi 21 takes milliseconds to break one into lines, each
	time it changes, so a benchmark whose titles share one (or have a line each) doesn't see what moving along a row costs."""
	r = random.Random('%s%s' % (n, language))
	size, out = r.randint(least, most), []
	while sum(map(len, out)) < size:
		out.append(' '.join(r.choice(WORDS[language]) for _ in range(r.randint(8, 22))).capitalize() + '. ')
	return ''.join(out).strip()


def _n(tmdb_id):
	n = int(tmdb_id)
	return n - FIRST if n >= FIRST else n


def _pic(kind, n, ext='jpg'):
	return '/%s%d.%s' % (kind, n % PICTURES, ext)


def _credit(tmdb_id, media):
	n = _n(tmdb_id)
	name = 'Test title %d' % n
	return {'id': int(tmdb_id), 'media_type': media, 'title': name, 'name': name, 'vote_count': 9000 - n % 997, 'vote_average': 5 + n % 40 / 10,
	        'genre_ids': [GENRES[n % 6][0]], 'poster_path': _pic('poster', n), 'backdrop_path': _pic('fanart', n), 'overview': story(n),
	        'release_date': '%d-03-0%d' % (2000 + n % 25, 1 + n % 9), 'first_air_date': '%d-03-0%d' % (2000 + n % 25, 1 + n % 9)}


def _people(n, crew):
	person = lambda i: {'id': 5000 + (n * 7 + i) % 900, 'name': 'Person %d' % ((n * 7 + i) % 900),
	                    'profile_path': _pic('poster', n * 7 + i) if i % 6 else None}
	return {'cast': [dict(person(i), character='Role number %d' % i, order=i) for i in range(26)],
	        'crew': [dict(person(40 + i), job=job, department='Directing' if job == 'Director' else 'Writing') for i, job in enumerate(crew)]}


def _translations(n, **extra):
	return {'translations': [{'iso_639_1': 'es', 'iso_3166_1': country, 'data': dict(
		{'title': 'Título de prueba %d' % n, 'name': 'Título de prueba %d' % n, 'overview': story(n, language='es'), 'tagline': 'Hay lugares que te retienen.'}, **extra)}
		for country in ('MX', 'ES')]}


def _title(tmdb_id, media):
	n = _n(tmdb_id)
	d = dict(_credit(tmdb_id, media), tagline='Some places keep you, number %d.' % n, status='Released', runtime=80 + n % 60, original_language='en',
	         original_title='Test title %d' % n, original_name='Test title %d' % n, belongs_to_collection=None,
	         genres=[{'id': g, 'name': name} for g, name in (GENRES[n % 6], GENRES[(n + 1) % 6])],
	         images={'logos': [{'file_path': _pic('logo', n, 'png'), 'iso_639_1': 'en'}] if n % 5 not in (1, 3) else []},
	         credits=_people(n, JOBS), translations=_translations(n),
	         release_dates={'results': [{'iso_3166_1': 'US', 'release_dates': [{'certification': 'PG-13'}]}]})
	return d


def _date(days):
	return time.strftime('%Y-%m-%d', time.localtime(time.time() + days * 86400))


def _episode(tmdb_id, season, number):
	n = _n(tmdb_id)
	last = 1 + n % 4
	k = n * 100 + season * 20 + number
	# the last season is on air: its first five are out, the sixth airs in three days, one a week
	aired = _date(3 + 7 * (number - 6)) if season == last else '%d-0%d-1%d' % (2010 + season, 1 + number % 9, number % 9)
	return {'id': k, 'season_number': season, 'episode_number': number, 'name': 'Episode name %d' % k, 'overview': story(k, 90, 420),
	        'still_path': _pic('fanart', k), 'air_date': aired, 'runtime': 42 + number, 'vote_average': 7.2, 'vote_count': 80,
	        'crew': _people(k, ('Director', 'Writer'))['crew'], 'guest_stars': _people(k + 3, ())['cast'][:5]}


def _show(tmdb_id):
	d = _title(tmdb_id, 'tv')
	n = _n(tmdb_id)
	last = 1 + n % 4
	seasons = [{'season_number': s, 'episode_count': EPISODES if s == last else SEASON, 'name': 'Season %d' % s, 'poster_path': _pic('poster', n + s)}
	           for s in range(0 if n % 3 == 0 else 1, last + 1)]
	return dict(d, seasons=seasons, number_of_seasons=last, episode_run_time=[45], status='Returning Series',
	            last_episode_to_air=_episode(tmdb_id, last, 5), next_episode_to_air=_episode(tmdb_id, last, 6), last_air_date=_date(-4))


def _person(person_id):
	n = int(person_id) - 5000
	ids = [FIRST + (n * 13 + i * 17) % 1600 for i in range(45)]
	return {'id': int(person_id), 'name': 'Person %d' % n, 'biography': story(n, 500, 1800), 'birthday': '19%02d-04-0%d' % (40 + n % 50, 1 + n % 9),
	        'deathday': None, 'place_of_birth': 'A harbour, somewhere', 'profile_path': _pic('poster', n), 'known_for_department': 'Acting' if n % 4 else 'Directing',
	        'combined_credits': {'cast': [dict(_credit(i, 'tv' if k % 4 == 3 else 'movie'), character='Role number %d' % k, episode_count=12) for k, i in enumerate(ids)],
	                             'crew': [dict(_credit(i, 'movie'), job='Director') for i in ids[::3]]}, 'translations': _translations(n, biography=story(n, 500, 1800, 'es'))}


def _page(seed, media, page):
	return {'page': page, 'total_pages': 9, 'results': [_credit(FIRST + (seed * 31 + (page - 1) * 20 + i) * 7 % 1601, media) for i in range(20)]}


def _images(tmdb_id):
	"""Pictures to choose from: the title's own first."""
	n = _n(tmdb_id)
	some = lambda kind, w, h, many, ext='jpg': [{'file_path': _pic(kind, n + 7 * i, ext), 'width': w, 'height': h, 'iso_639_1': ('en', 'es', None)[i % 3]} for i in range(many)]
	return {'posters': some('poster', 2000, 3000, 21), 'backdrops': some('fanart', 3840, 2160, 17), 'logos': some('logo', 800, 310, 6, 'png')}


def _videos(tmdb_id):
	"""Its videos on YouTube (real ones: Blender's open movies); every fifth title has none, every fifth one's best isn't there."""
	n = _n(tmdb_id)
	one = lambda key, type='Trailer', language='en', published='2008-05-20', official=True: {'site': 'YouTube', 'key': key, 'type': type, 'iso_639_1': language, 'official': official, 'published_at': published + 'T10:00:00.000Z'}
	return [] if n % 5 == 4 else [one('aqz-KE-bpKQ', 'Teaser'), *([one('xxxxxxxxxxx', published='%d-03-01' % (2000 + n % 25))] if n % 5 == 3 else []), one('eRsGyueVLvQ'), one('R6MlUcmOul8', language='es', published='2012-09-26')]


def tmdb(path, query):
	"""TMDb's answer to a path (without /3), or None (404)."""
	p = path.strip('/').split('/')
	page = int(query.get('page') or 1)
	if p[0] in ('movie', 'tv') and len(p) == 2:
		about = _show(p[1]) if p[0] == 'tv' else _title(p[1], 'movie')
		return dict(about, images=_images(p[1])) if about and query.get('append_to_response') == 'images' else about
	if p[0] in ('movie', 'tv') and len(p) == 3 and p[2] == 'videos':
		return {'results': _videos(p[1])}
	if p[0] in ('movie', 'tv') and len(p) == 3 and p[2] == 'images':
		return _images(p[1])
	if p[0] in ('movie', 'tv') and len(p) == 3 and p[2] in ('recommendations', 'similar'):
		return _page(_n(p[1]) + (500 if p[2] == 'similar' else 0), p[0], page)
	if p[0] == 'tv' and len(p) in (4, 6) and p[2] == 'season':
		show, season = _show(p[1]), int(p[3])
		found = next((s for s in show['seasons'] if s['season_number'] == season), None)
		if not found:
			return None
		spanish = (query.get('language') or '').startswith('es')
		if len(p) == 4:
			episodes = [_episode(p[1], season, i + 1) for i in range(found['episode_count'])]
			if spanish:
				episodes = [dict(e, name='Nombre del episodio %d' % e['id'], overview=story(e['id'], 90, 420, 'es')) for e in episodes]
			return {'id': int(p[1]), 'season_number': season, 'overview': '', 'episodes': episodes}
		if 0 < int(p[5]) <= found['episode_count']:
			return dict(_episode(p[1], season, int(p[5])), credits=_people(_n(p[1]), ()), translations=_translations(0, name='Nombre del episodio'))
		return None
	if p[0] == 'person':
		return _person(p[1])
	if p[0] == 'search':
		if (query.get('query') or '').startswith(('zz', 'only shows') if p[1] == 'movie' else 'zz'):  # nothing, or shows only
			return dict(_page(1, p[1], page), results=[], total_results=0, total_pages=1)
		return _page(sum(map(ord, query.get('query') or '')), p[1], page)
	if p[0] == 'discover':
		if query.get('with_companies') == '3172':  # a studio with nothing
			return dict(_page(1, p[1], page), results=[], total_results=0, total_pages=1)
		seed, what = int(re.sub(r'\D', '', query.get('with_genres') or '7') or 7), [(k, v) for k, v in sorted(query.items()) if k.startswith('with_w') or k in ('with_companies', 'with_networks', 'with_keywords')]
		if what:  # tmdbrows.py: another row, or order, has other titles
			seed += sum(map(ord, str(what) + query.get('sort_by', '')))
		return dict(_page(seed % 400, p[1], page), total_results=180)
	if p[0] == 'watch' and p[-1] == 'regions':
		return {'results': [{'iso_3166_1': a, 'english_name': b, 'native_name': b} for a, b in (
			('AR', 'Argentina'), ('ES', 'Spain'), ('US', 'United States of America'), ('AX', 'Åland Islands'), ('CD', 'Congo, DR'))]}
	if p[0] == 'watch':
		return {'results': [{'provider_id': n, 'provider_name': name} for n, name in (
			(8, 'Netflix'), (1796, 'Netflix Standard with Ads'), (119, 'Amazon Prime Video'), (10, 'Amazon Video'), (337, 'Disney Plus'), (1899, 'HBO Max'),
			(1825, 'HBO Max Amazon Channel'), (2, 'Apple TV Store'), (350, 'Apple TV'), (531, 'Paramount Plus'), (11, 'MUBI'))]}
	if p[0] == 'trending':
		return _page(int(time.time() // 86400) % 100, p[1], page)
	if p[0] == 'collection':
		return {'parts': []}
	if p[0] == 'find':  # by IMDb's or TVDB's number: the title of that number
		number = FIRST + int(re.sub(r'\D', '', p[1]) or 0)
		return {'movie_results': [_credit(number, 'movie')], 'tv_results': [_credit(number, 'tv')]}
	if p[0] == 'configuration':
		return {}
	return None


class Account:
	"""One person's MDBList: watched and paused titles, the watchlist, and the journal of changes, as api.mdblist.com answers for them
	(docs: api.mdblist.com/docs). A title is ('movie', tmdb) or ('episode', show's tmdb, season, episode)."""

	def __init__(self, user=1, name='Some Person'):
		self.user, self.name = user, name
		self.watched, self.paused, self.watchlist = {}, {}, {}  # title: when; title: (percent, when); (movie|show, tmdb): when
		self.journal, self.moved = {}, {}  # title: (status, when, value); /sync/last_activities
		self.sent, self.page, self.fail = [], 1000, None  # what it was told: (path, body); fail(method, path): an HTTP status, or None
		self.unknown = set()  # tmdb ids it doesn't know
		self.lock = threading.RLock()

	@staticmethod
	def now():
		t = time.time()
		return time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(t)) + '.%03dZ' % (t % 1 * 1000)

	def mark(self, title, when=None, removed=False):
		"""Watched, or no longer, on another device."""
		with self.lock:
			now = self.now()
			if removed:
				self.watched.pop(title, None)
			else:
				self.watched[title] = when or now
				if self.paused.pop(title, None):
					self.moved.update(paused_at=now, episode_paused_at=now)
				if self.watchlist.pop((title[0].replace('episode', 'show'), title[1]), None):
					self.moved['watchlisted_at'] = now
			self.journal[title] = ('removed' if removed else 'added', now, None if removed else self.watched[title])
			self.moved['journal_at'] = now
			if not removed:
				self.moved['watched_at' if title[0] == 'movie' else 'episode_watched_at'] = now

	def pause(self, title, percent, when=None):
		with self.lock:
			self.paused[title] = (percent, when or self.now())
			self.moved['paused_at' if title[0] == 'movie' else 'episode_paused_at'] = self.now()

	def want(self, media, tmdb_id, add=True, when=None):
		with self.lock:
			if add:
				self.watchlist[media, tmdb_id] = when or self.now()
			else:
				self.watchlist.pop((media, tmdb_id), None)
			self.moved['watchlisted_at'] = self.now()

	def answer(self, method, path, query, body):
		"""(status, answer)."""
		status = self.fail and self.fail(method, path)
		if status:
			return status, {'error': 'made to fail'}
		with self.lock:
			if method == 'POST':
				self.sent.append((path, body))
			found = getattr(self, '_' + (method + path).lower().replace('/', '_'), None)
			return found(query, body) if found else (404, {})

	def _pages(self, rows, query, name):
		size, start = min(int(query.get('limit') or 100), self.page), int(query.get('cursor') or query.get('offset') or 0)
		more = start + size < len(rows)
		return rows[start:start + size], {name: dict({'has_more': more, 'limit': size}, **({'next_cursor': str(start + size)} if more else {}))}

	def _get_user(self, query, body):
		return 200, {'username': self.name, 'user_id': self.user}

	def _get_sync_last_activities(self, query, body):
		return 200, dict(self.moved, server_time=self.now())

	def _get_sync_watched(self, query, body):
		rows, page = self._pages(sorted(self.watched.items(), key=str), query, 'pagination')
		if query.get('extended') == 'ids_only':
			return 200, dict(page, movies=[{'id': 1, 'tmdb': k[1], 'last_watched_at': at} for k, at in rows if k[0] == 'movie'], shows=[], seasons=[],
			                 episodes=[{'tmdb': 7, 'last_watched_at': at, 'season': k[2], 'episode': k[3], 'show': k[1]} for k, at in rows if k[0] != 'movie'])
		shows = {}
		for k, at in rows:
			if k[0] != 'movie':
				shows[k[1]] = max(at, shows.get(k[1], ''))
		title = lambda i: {'title': 'Test title %d' % _n(i), 'ids': {'tmdb': i}}
		return 200, dict(page, movies=[{'last_watched_at': at, 'movie': title(k[1])} for k, at in rows if k[0] == 'movie'], seasons=[],
		                 shows=[{'last_watched_at': at, 'show': title(i)} for i, at in shows.items()],
		                 episodes=[{'last_watched_at': at, 'episode': {'season': k[2], 'number': k[3], 'show': title(k[1])}} for k, at in rows if k[0] != 'movie'])

	def _get_sync_journal(self, query, body):
		if query.get('since') and query.get('cursor'):
			return 400, {'error': 'since and cursor'}
		if query.get('since') and time.time() - 30 * 86400 > _epoch(query['since']):
			return 200, {'requires_full_sync': True, 'reason': 'sync_window_expired'}
		rows = sorted(((at, k, status, value) for k, (status, at, value) in self.journal.items() if at > query.get('since', '')), key=str)
		rows, page = self._pages(rows, query, 'pagination')
		return 200, dict(page, server_time=self.now(), journal=[dict(
			{'category': 'watched', 'item_type': k[0], 'ids': {'tmdb': k[1]}, 'status': status, 'action_at': at, 'value_at': value},
			**({'season': k[2], 'episode': k[3]} if len(k) > 2 else {})) for at, k, status, value in rows])

	def _get_sync_playback(self, query, body):
		out = []
		for i, (k, (percent, at)) in enumerate(self.paused.items()):
			row = {'id': i + 1, 'progress': percent, 'paused_at': at, 'runtime': 80 + _n(k[1]) % 60 if k[0] == 'movie' else 45, 'type': k[0], 'movie': None, 'show': None, 'episode': None}
			title = {'title': 'Test title %d' % _n(k[1]), 'ids': {'tmdb': k[1]}}
			if k[0] == 'movie':
				row['movie'] = title
			else:
				row.update(show=title, episode={'season': k[2], 'number': k[3], 'title': 'Episode name'})
			out.append(row)
		return 200, out

	def _get_upnext(self, query, body):
		last = {}
		for k, at in self.watched.items():
			if k[0] == 'episode':
				last[k[1]] = max(at, last.get(k[1], ''))
		items, today = [], time.strftime('%Y-%m-%d')
		for show, at in sorted(last.items(), key=lambda r: r[1], reverse=True):
			for s in _show(show)['seasons']:
				ep = next((e for e in range(1, s['episode_count'] + 1) if s['season_number'] and ('episode', show, s['season_number'], e) not in self.watched
				           and _episode(show, s['season_number'], e)['air_date'] <= today), None)
				if ep:
					items.append({'show': {'title': 'Test title %d' % _n(show), 'ids': {'tmdb': show}}, 'last_watched_at': at,
					              'next_episode': {'season': s['season_number'], 'episode': ep, 'title': 'Episode name', 'runtime': 45}})
					break
		return 200, {'items': items[:int(query.get('limit') or 20)]}

	def _get_watchlist_items(self, query, body):
		out = {'movies': [], 'shows': []}
		for (media, i), at in self.watchlist.items():
			out[media + 's'].append({'id': i, 'title': 'Test title %d' % _n(i), 'watchlisted_at': at, 'ids': {'tmdb': i}})
		return 200, out

	def _titles(self, body):
		"""[(title, when)] in a body of /sync/watched, and how many of them aren't known."""
		found = []
		for m in body.get('movies') or []:
			found.append((('movie', m['ids']['tmdb']), m.get('watched_at')))
		for s in body.get('shows') or []:
			for season in s.get('seasons') or []:
				found += [(('episode', s['ids']['tmdb'], season['number'], e['number']), e.get('watched_at')) for e in season['episodes']]
		known = [f for f in found if f[0][1] not in self.unknown]
		return known, len(found) - len(known)

	def _post_sync_watched(self, query, body):
		known, lost = self._titles(body)
		for title, when in known:
			if when or title not in self.watched:
				self.mark(title, when)
		return 200, {'updated': {'movies': len(known)}, 'not_found': {'movies': lost}}

	def _post_sync_watched_remove(self, query, body):
		known, lost = self._titles(body)
		for title, _ in known:
			self.mark(title, removed=True)
		return 200, {'deleted': {'movies': len(known)}, 'not_found': {'movies': lost}}

	def _post_scrobble_pause(self, query, body):
		if body.get('movie'):
			title = ('movie', body['movie']['ids']['tmdb'])
		else:
			show = body['show']
			title = ('episode', show['ids']['tmdb'], show['season']['number'], show['season']['episode']['number'])
		if title[1] in self.unknown:
			return 404, {'error': 'not found'}
		self.pause(title, body['progress'])
		return 200, {'action': 'pause', 'progress': body['progress']}

	def _post_watchlist_items_add(self, query, body, add=True):
		for name in ('movies', 'shows'):
			for i in body.get(name) or []:
				self.want(name[:-1], i['tmdb'], add)
		return 200, {'added' if add else 'removed': {'movies': 1}}

	def _post_watchlist_items_remove(self, query, body):
		return self._post_watchlist_items_add(query, body, False)


def _epoch(when):
	return calendar.timegm(time.strptime(when[:19], '%Y-%m-%dT%H:%M:%S'))


LISTS, OFFICIAL = 137, ('popular', 'trending', 'most-watched', 'most-watched-week', 'moviemeter', 'justwatch-streaming-charts', 'anticipated')
PEOPLE = 'marlowe', 'nadia.k', 'tapehead', 'a_rather_long_user_name', 'lena.v'
liked = {}  # list: whether it was liked, in here


def _list(n, posters):
	"""A public list as api.mdblist.com/schema/ has it (ListSerializerModel): without the day it was changed."""
	kind, count = ('movie', 'show', None)[n % 7 // 5 if n % 7 < 6 else 2], 20 + n * 37 % 480
	name = ('Heists and Cons', 'Slow Burn Thrillers', 'Under 90 Minutes', 'Great Last Shots of the Seventies and Eighties', 'Space, Mostly')[n % 5]
	found = {'id': 5000 + n, 'user_id': n % 5, 'user_name': PEOPLE[n % 5], 'user_avatar_url': None, 'name': '%s %d' % (name, n), 'slug': 'list-%d' % n,
	         'description': '' if n % 4 == 3 else story(n, 40, 230), 'mediatype': kind, 'items': count, 'movies': count if kind == 'movie' else count // 2 if not kind else 0,
	         'shows': count if kind == 'show' else count // 2 if not kind else 0, 'likes': 4000 - n * 29, 'private': False, 'dynamic': n < 100, 'liked': liked.get(5000 + n, n % 11 == 0)}
	return dict(found, poster=[{'poster': _title(FIRST + n * 13 + i, 'movie')['poster_path']} for i in range(n % 6 and 5)]) if posters else found


def _lists(p, query):
	"""(answer, headers) for MDBList's lists to choose from, None for what else is asked."""
	start, size, posters = int(query.get('offset') or 0), int(query.get('limit') or 100), 'poster' in (query.get('append_to_response') or '')
	paged = lambda found: ([_list(n, posters and p[1] != 'search') for n in found[start:start + size]], {'X-Has-More': str(start + size < len(found)).lower(), 'X-Total-Items': str(len(found))})
	if p[1:] == ['top']:
		return paged(range(100))
	if p[1:] == ['curated']:
		return paged(range(100, LISTS))
	if p[1:] == ['search']:
		return paged([n for n in range(LISTS) if query['query'].lower() in _list(n, False)['name'].lower()])
	if p[1:] == ['user']:
		return [dict(_list(n, posters), user_name='Some Person') for n in (3, 8)], {}
	if p[1:] == ['liked']:
		mine = [n for n in range(LISTS) if _list(n, False)['liked']]
		return {'lists': [dict(_list(n, posters), last_updated_at='2026-12-%02dT08:00:00Z' % (1 + n % 27)) for n in mine[start:start + size]],
		        'pagination': {'page': 1, 'limit': size, 'offset': start, 'total': len(mine), 'has_more': start + size < len(mine)}}, {}
	if p[1:] == ['official']:
		return [{'id': i, 'user_name': 'MDBList', 'name': '%s %s' % (slug.replace('-', ' ').title(), 'Movies' if query.get('mediatype') == 'movie' else 'Shows'), 'slug': slug, 'mediatype': query.get('mediatype'),
		         'description': 'What people watch and vote for right now.', 'updated': '2026-12-28T0%d:00:00Z' % (i + 1), 'items': 100, 'movies': 100, 'shows': 100} for i, slug in enumerate(OFFICIAL)], {}
	if len(p) == 3 and p[1] == 'user':
		return [_list(n, posters) for n in range(LISTS) if PEOPLE[n % 5] == p[2]], {}
	if len(p) == 3 and p[2] == 'changes':
		n = int(p[1])
		return {'id': n, 'added_ids': [], 'removed_ids': [], 'updated': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() - (n * 7919 % 9000) * 900 - 60))}, {}
	return None


def mdblist(path, query):
	p = path.strip('/').split('/')
	if p[0] == 'lists' and len(p) == 4 and p[1] == 'official':
		p = ['lists', str(OFFICIAL.index(p[2]) + 1), 'items']
	if p[0] == 'lists' and len(p) == 3:
		return [{'ids': {'tmdb': FIRST + (int(p[1]) * 211 + i) % 1600}} for i in range(min(int(query.get('limit') or 40), 180))]
	if p[0] == 'tmdb' and len(p) == 3:
		n = _n(p[2])
		return {'ratings': [{'source': 'imdb', 'value': 5 + n % 40 / 10}, {'source': 'tomatoes', 'value': 40 + n % 60}, {'source': 'metacritic', 'value': 45 + n % 50}]}
	return None


class _Handler(BaseHTTPRequestHandler):
	protocol_version = 'HTTP/1.1'  # connections are kept, as TMDb's
	disable_nagle_algorithm = True  # no 40 ms wait between an answer's headers and its body

	def setup(self):
		super().setup()
		self.server.connections += 1

	def do_GET(self):
		url = urlsplit(self.path)
		self.server.asked.append(self.path)
		if url.path.startswith('/t/p/'):
			try:
				with open(os.path.join(self.server.pictures, os.path.basename(url.path)), 'rb') as f:
					return self.answer(200, f.read(), 'image/png' if url.path.endswith('.png') else 'image/jpeg')
			except OSError:
				return self.answer(404, b'', 'image/jpeg')
		time.sleep(self.server.delay)
		query = dict(parse_qsl(url.query))
		if 'None' in self.path:
			self.server.failed.append('asked for ' + self.path)
		lists = _lists(url.path[5:].strip('/').split('/'), query) if url.path.startswith('/mdb/lists/') else None
		if lists:
			return self.answer(200, json.dumps(lists[0]).encode(), 'application/json', lists[1])
		found = tmdb(url.path[2:], query) if url.path.startswith('/3/') else mdblist(url.path[4:], query) if url.path.startswith('/mdb/') else None
		if found is None and self.server.account and url.path.startswith('/mdb/'):
			status, found = self.server.account.answer('GET', url.path[4:], query, None)
			return self.answer(status, json.dumps(found).encode(), 'application/json')
		self.answer(200 if found is not None else 404, json.dumps(found or {}).encode(), 'application/json')

	def do_POST(self):
		url = urlsplit(self.path)
		body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
		self.server.asked.append('POST ' + self.path)
		time.sleep(self.server.delay)
		status, found = 404, {}
		if self.server.account and url.path.startswith('/mdb/'):
			status, found = self.server.account.answer('POST', url.path[4:], dict(parse_qsl(url.query)), json.loads(body))
		self.answer(status, json.dumps(found).encode(), 'application/json')

	def do_PUT(self, on=True):
		self.server.asked.append('%s %s' % (self.command, self.path))
		p = self.path.strip('/').split('/')
		time.sleep(self.server.delay)
		if p[-1] != 'like' or p[-2] == '5004':  # one that can't be liked
			return self.answer(403, b'{}', 'application/json')
		liked[int(p[-2])] = on
		self.answer(200, b'{"liked": %s}' % (b'true' if on else b'false'), 'application/json')

	def do_DELETE(self):
		self.do_PUT(False)

	def answer(self, status, body, kind, heads=()):
		self.send_response(status)
		self.send_header('Content-Type', kind)
		self.send_header('Content-Length', str(len(body)))
		for name in heads:
			self.send_header(name, heads[name])
		if kind == 'application/json':
			self.send_header('x-ratelimit-limit', '1000')
			self.send_header('x-ratelimit-remaining', '900')
		self.end_headers()
		try:
			self.wfile.write(body)
		except OSError:
			pass

	def log_message(self, *args):
		pass


def serve(pictures, delay=0.05):
	"""delay: seconds every answer but a picture takes, like a server far away."""
	ThreadingHTTPServer.request_queue_size = 128  # with its 5, some of a page's pictures came a second late
	server = ThreadingHTTPServer(('127.0.0.1', 0), _Handler)
	server.daemon_threads = True
	server.failed = []  # what went wrong in here; Kodi also drops connections when it closes
	server.handle_error = lambda *_: server.failed.append(traceback.format_exc())
	server.pictures, server.delay, server.asked, server.connections, server.port = pictures, delay, [], 0, server.server_address[1]
	server.account = None
	server.close = lambda: (server.shutdown(), server.server_close())
	threading.Thread(target=server.serve_forever, daemon=True).start()
	return server


def point(addon, port):
	"""Make a copy of plugin.video.lumen (its folder) ask the server on port."""
	path = os.path.join(addon, 'resources', 'lib', 'lumen', 'sources.py')
	with open(path, encoding='utf-8') as f:
		text = f.read()
	for name, there in (('MDBLIST', 'mdb'), ('TMDB', '3'), ('IMG', 't/p/')):
		text, n = re.subn(r"(?m)^%s = '[^']*'" % name, "%s = 'http://127.0.0.1:%d/%s'" % (name, port, there), text)
		if n != 1:
			raise RuntimeError('%s is not set once in %s' % (name, path))
	with open(path, 'w', encoding='utf-8') as f:
		f.write(text)


if __name__ == '__main__':
	import sys
	print(json.dumps(tmdb(sys.argv[1], dict(parse_qsl(sys.argv[2] if len(sys.argv) > 2 else ''))), indent=1)[:4000])
