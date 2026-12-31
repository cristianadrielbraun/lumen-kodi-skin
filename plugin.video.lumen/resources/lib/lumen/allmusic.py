"""All albums, artists or playlists: what the last card of a row of the Music tab opens, a page of the same window as an album's (records.py, kind every).

The albums and artists are kept in music/every.json, as Kodi takes a while to say the picture of each: the service makes it anew once the library changed (Keeper), a page
only when it finds it out of date. So all orders come from the same list; only how often something was played is asked for each time."""
import json
import os
import re
import time
import unicodedata

import xbmc

from lumen import config, music
from lumen.lang import t
from lumen.store import save

SINCE = 0, 88  # the skin's version that has the page
ORDERS = {'albums': (('title', 'A to Z'), ('year', 'Newest'), ('added', 'Last added'), ('played', 'Most played')), 'artists': (('title', 'A to Z'), ('added', 'Last added'))}
ORDERS['playlists'] = ORDERS['artists']
NAMES = {'albums': ('Albums', '1 album', '%d albums'), 'artists': ('Artists', '1 artist', '%d artists'), 'playlists': ('Playlists', '1 playlist', '%d playlists')}
OF_ROW = {'added': 'albums.added', 'most': 'albums.played', 'albums': 'albums.title', 'random': 'albums.title', 'artists': 'artists.title', 'playlists': 'playlists.title'}  # what a row's opens
FEW = 6  # a row of so many is all there is to see
STEP = 100  # asked of Kodi at a time
LETTERS = 27  # as many as there is room for (tools/build_records.py)
ARTICLES = r'(the|a|an)\s+', r'(the|a|an|el|la|los|las|un|una|unos|unas)\s+'
VERSION = 1
MARK = 'albumslastadded', 'albumsmodified', 'artistslastadded', 'artistsmodified', 'songslastadded'
PLACE = 999  # of that card, whatever its row has: music.press()


def on():
	return config.lumen_skin() and not config.skin_before(*SINCE)


def _path():
	return music.base('music', 'every.json')


def _mark():
	"""Changes with the library, not as something is played."""
	return [VERSION, music.rpc('AudioLibrary.GetProperties', properties=list(MARK))]


def _asked(method, name, pause, **more):
	"""All of them, some at a time: the service lets others go first."""
	out = []
	while True:
		got = music.rpc(method, limits={'start': len(out), 'end': len(out) + STEP}, **more)
		out += got.get(name) or []
		if not got.get(name) or len(out) >= got['limits']['total'] or pause and pause(.05):
			return out


def _made(mark, pause=None):
	began, order = time.time(), {'method': 'title', 'order': 'ascending'}
	albums = []
	for it in _asked('AudioLibrary.GetAlbums', 'albums', pause, properties=['title', 'artist', 'displayartist', 'year', 'genre', 'thumbnail', 'fanart', 'art', 'dateadded', 'artistid'], sort=order):
		card = music.album(it, lean=True)
		albums.append(dict({k: card[k] for k in ('what', 'id', 'title', 'sub', 'year', 'cover', 'wide', 'facts')}, added=it.get('dateadded') or '', who=it.get('artistid') or [], genres=(it.get('genre') or [])[:2]))
	theirs = {}
	for it in sorted(albums, key=lambda it: -(it['year'] or 0)):
		for id in it['who']:
			theirs.setdefault(id, []).append(it)
	artists = []
	for it in _asked('AudioLibrary.GetArtists', 'artists', pause, albumartistsonly=True, properties=['genre', 'thumbnail', 'fanart', 'art', 'dateadded'], sort={'method': 'artist', 'order': 'ascending'}):
		(cover, wide), own = music._pictures(it), theirs.get(it['artistid']) or []
		count = music.many(len(own), '1 album', '%d albums') if own else ''
		genres = (it.get('genre') or list(dict.fromkeys(g for one in own for g in one['genres'])))[:2]
		artists.append({'what': 'artist', 'id': it['artistid'], 'title': it.get('label') or it.get('artist'), 'sub': count, 'facts': music._dots(music._said(genres), count),
			'cover': cover or next((one['cover'] for one in own if one['cover']), ''), 'wide': wide, 'added': it.get('dateadded') or ''})
	new = {'mark': mark, 'albums': albums, 'artists': artists}
	if not (pause and pause(.01)):  # not 0: Kodi waits for ever then
		os.makedirs(music.base('music'), exist_ok=True)
		save(_path(), json.dumps(new, ensure_ascii=False))
		music.log('everything: %d albums, %d artists in %.1f s' % (len(albums), len(artists), time.time() - began))
	return new


def keep(pause):
	"""In the service: the list as the library is now."""
	mark = _mark()
	if music._read(_path(), {}).get('mark') != mark:
		_made(mark, pause)


def _all():
	kept, mark = music._read(_path(), {}), _mark()
	return kept if kept.get('mark') == mark else _made(mark)


def total(row):
	"""How many there are of what a row shows some of. 0: it has no such card."""
	count = lambda method, **more: (music.rpc(method, limits={'start': 0, 'end': 1}, **more).get('limits') or {}).get('total') or 0
	if row['kind'] == 'playlists':
		from lumen import playlists
		return len(playlists.every())
	if row['kind'] == 'artists':
		return count('AudioLibrary.GetArtists', albumartistsonly=True)
	return count('AudioLibrary.GetAlbums', **({'filter': {'genreid': row['genre']}} if row['kind'] == 'genre' else {})) if row['kind'] in (*OF_ROW, 'genre') else 0


def card(row, many):
	"""The last card of a row, None: there isn't more to see."""
	if not many or many <= FEW or not on():
		return None
	what, _, order = OF_ROW.get(row['kind'], 'genre_%s.year' % row.get('genre')).partition('.')
	said = music.many(many, *NAMES.get(what, NAMES['albums'])[1:])
	return {'what': 'all', 'of': what if what in NAMES else 'albums', 'title': t('See all'), 'sub': said, 'facts': said, 'key': 'all.%s.%s' % (what, order)}


# --- the page ---------------------------------------------------------------------------------------------------------


def _plain(title):
	"""As it is put in order: without its article, accents and signs."""
	text = ''.join(c for c in unicodedata.normalize('NFKD', title) if not unicodedata.combining(c)).casefold().strip()
	text = re.sub(r'^[\W_]+', '', text) or text
	return re.sub('^' + ARTICLES['Spanish' in xbmc.getLanguage()], '', text) or text


def _letter(plain):
	return plain[0].upper()[0] if plain and plain[0].isalpha() else '#'


def _by(order):
	name = lambda it: (_letter(it['plain']) != '#', it['plain'], it.get('sub') or '')
	return {'title': name, 'year': lambda it: (-(it.get('year') or 0), name(it)), 'played': lambda it: (-it.get('played', 0), name(it)), 'added': None}[order]


def _sorted(items, order):
	items = [dict(it, plain=_plain(it['title'])) for it in items]
	items.sort(key=_by('title' if order == 'added' else order))
	if order == 'added':
		items.sort(key=lambda it: it.get('added') or '', reverse=True)
	return items


def _lettered(items):
	"""Each card with its letter and where the letters beside that begin. The letters: [(letter, place)]."""
	first = {}
	for n, it in enumerate(items):
		first.setdefault(_letter(it['plain']), n)
	some = sorted(first.items(), key=lambda one: one[1])
	while len(some) > LETTERS:  # two alphabets: the one with the fewest goes with the letter before it
		ends = [n for _, n in some[1:]] + [len(items)]
		some.pop(min(range(1, len(some)), key=lambda k: ends[k] - some[k][1]))
	at = 0
	for n, it in enumerate(items):
		if at + 1 < len(some) and some[at + 1][1] <= n:
			at += 1
		it['letter'] = some[at][0]
		if at:
			it['before'] = some[at - 1][1]
		if at + 1 < len(some):
			it['after'] = some[at + 1][1]
	return some


def page(key):
	"""all.albums.title, all.genre_4.year... None: there is nothing."""
	_, what, order = key.split('.')
	genre = int(what[6:]) if what.startswith('genre_') else None
	kind = 'albums' if genre else what
	title, one, more = NAMES[kind]
	title = t(title)
	if kind == 'playlists':
		from lumen import playlists
		items = [dict(it, added=str(playlists.stamp(path) or '')) for it, path in ((music.playlist(path, name), path) for name, path in playlists.every()) if it]
	else:
		items = _all()[kind]
	if genre:
		ids = {it['albumid'] for it in _asked('AudioLibrary.GetAlbums', 'albums', None, filter={'genreid': genre})}
		items = [it for it in items if it['id'] in ids]
		title = next((g['label'] for g in music.rpc('AudioLibrary.GetGenres').get('genres') or [] if g['genreid'] == genre), title)
	if order == 'played':
		often = {it['albumid']: it.get('playcount') or 0 for it in _asked('AudioLibrary.GetAlbums', 'albums', None, properties=['playcount'])}
		items = [dict(it, played=often.get(it['id'], 0)) for it in items]
	if not items:
		return None
	items = _sorted(items, order)
	wall = xbmc.getInfoLabel('Skin.String(lumen_all_page)') != 'row'
	letters = _lettered(items) if order == 'title' and wall else []
	items = [{k: v for k, v in it.items() if k not in ('plain', 'added', 'who', 'genres', 'played') and v not in ('', None, [])} for it in items]
	lists = {{(True, True): 'rounds', (True, False): 'wall', (False, True): 'faces', (False, False): 'line'}[wall, kind == 'artists']: items}
	if len(letters) > 1:
		lists['rail'] = [{'title': letter} for letter, _ in letters]
	return {'kind': 'every', 'key': key, 'title': title, 'who': '', 'facts': music.many(len(items), one, more), 'text': '', 'cover': '', 'wide': '', 'what': kind.rstrip('s'), 'lists': lists, 'orders': [t(name) for _, name in ORDERS[kind]],
		'order': [o for o, _ in ORDERS[kind]].index(order) + 1}


def other(key, n):
	"""The same in another order, n: which of its buttons."""
	_, what, _ = key.split('.')
	orders = ORDERS.get(what, ORDERS['albums'])
	return 'all.%s.%s' % (what, orders[n - 1][0]) if 0 < n <= len(orders) else key
