"""The pages of an album, an artist, a playlist and a genre: one window of the skin's (WINDOW, tools/build_records.py), over Home.

The window has two sides, a and b, which take turns: the page that is opened fills the one that isn't seen, and is seen once lumen.mus.at names it. What a side shows is
in Home properties, lumen.mus.a.title..., and its songs and covers in lists of their own (addon_data/.../page_music), as the rows of Home are (rowfiles.py); the same
cards as Lumen reads them (music.py) are beside those in a .json, as a press only says which list and which place.
  lumen.mus.first     the side that is seen first, as the window opens
  lumen.mus.way       how the cover gets to its place: in, from the card in lumen.mus.spot; back, to it; or empty, it fades
  lumen.mus.home      the spot on Home that the first page came from
  lumen.mus.near, far where that is on the screen, for the ways that have no table of the cards (marks()): near always, far only of a spot in the player or beside a screen of 16:9
  lumen.mus.over      the page lies over the player; own: and has its cover, that is of the album that plays
  lumen.mus.other     what is in that place is another picture than the page's: its cover fades on the way. These three with home. before them: of the first page
  lumen.mus.was       that other picture, when it goes with the page's own and becomes it; wasround: it is round
  lumen.mus.rolls     See all: the row goes on with the card
  lumen.mus.twice     Back was pressed on Home before the page was there again: it goes on to Home then
  lumen.mus.ring      the card in that spot has its ring round the picture, which goes with it
  lumen.mus.deep      there is a page to go back to in the window: Back is asked of the add-on then (back()), else the skin closes it
  lumen.mus.behind    the page Back from the player comes to, with its stack and its way home: pages opened over the player have their own
  lumen.mus.stack     those pages, the last one last: the key of each, the control that had the focus, the place in its list, the spot of the page after it
A page's key says all there is to make it again: album.12, artist.7, genre.4, or list.<crc> and folder.<crc>, a playlist and an add-on's
folder, of which PATHS knows the path; or all.albums.title, all there are, in that order (allmusic.py). What a page is is its kind: album; artist; playlist, songs of many, each with its cover; genre, which is also how the albums
or artists of a smart playlist are shown; every, all of them, as a wall or in one row.

A song of a playlist that can be changed is moved as one of the queue is (nowplaying.py): in the list as shown while button HOLDER has the focus, and in the playlist
once it is put down."""
import json
import os
import random
import re
import time
import zlib

import xbmc
import xbmcgui

from lumen import allmusic, config, liked as hearts, music, musicmenu, playlists, rowfiles, wrap
from lumen.lang import t
from lumen.store import save

WINDOW = 1180
SINCE, MANY, PAUSES = (0, 66), (0, 69), (0, 84)  # the skin's version that has the window, playlists and genres in it, and Play that turns to Pause
QUEUED = 'Player.HasAudio + MusicPlayer.PlaylistPlaying'  # as in tools/build_records.py
FOLDER = 'special://profile/addon_data/plugin.video.lumen/page_music/'
LISTS = {'a': 2700, 'b': 2800}
HOLDER = 2693  # has the focus while a song is moved
BACK = 2692  # goes back as it gets the focus
PILL = 2694  # what plays, at the top right
FIRST = 'near', 'far', 'other', 'ring', 'was', 'rolls'  # keep in sync with tools/build_records.py
LEAVES = 0, 100  # the skin whose Home goes before the player comes
PILL_LOW = 48  # as in tools/build_records.py
FLIES = 0, 95  # the skin's version whose player takes its cover from any place
ASIDE = 400  # keep in sync with tools/build_records.py
PLAY_AT = {'artist': (40, 500, 64), 'genre': (40, 410, 64)}  # that button, where the page has the large picture
ALL_LISTS = 'wall', 'rounds', 'line', 'faces'  # the last four: a wall of covers or of round pictures, one row of them
SONGS, COLUMNS, ALBUMS, PLAYED, MORE, OF_GENRE, ARTISTS, GENRE_PLAYED, PEOPLE, *ALL = EVERY = 30, 35, 40, 50, 60, 70, 75, 80, 85, 90, 91, 92, 93  # the lists' numbers on a side
SUNG = 'songs', 'played'  # those that are songs
TOP = 12  # songs of an artist
MOST = 200  # songs of an album or a folder
ROW = 30  # albums and artists of a genre
WALL = 12  # covers behind its name
KEPT = 24  # lists on the disk: more than the pages one goes through before going back
WORDS = 'kind', 'key', 'title', 'short', 'long', 'head', 'heads', 'who', 'facts', 'cover', 'icon', 'wide', 'back', 'plot', 'plot3', 'about', 'artist', 'songs', 'more', 'albums', 'played', 'played_title', 'low', 'artists', 'people', *['wall%d' % n for n in range(WALL)], *ALL_LISTS, 'rail', 'order', *['order%d' % n for n in range(1, 5)], 'ready', 'first'
SONG = music.SONG + ['track', 'disc', 'playcount']


def on():
	return config.lumen_skin() and not config.skin_before(*SINCE)


def many_on():
	return on() and not config.skin_before(*MANY)


def _home():
	return xbmcgui.Window(10000)


def _get(name):
	return _home().getProperty('lumen.mus.' + name)


def _set(name, value):
	if value:
		_home().setProperty('lumen.mus.' + name, str(value))
	else:
		_home().clearProperty('lumen.mus.' + name)


def _is(condition):
	return bool(xbmc.getCondVisibility(condition))


def _until(condition, seconds):
	end = time.time() + seconds
	while not _is(condition):
		if time.time() > end:
			return False
		xbmc.sleep(15)
	return True


def open_():
	return _is('Window.IsActive(%d)' % WINDOW)


def seen():
	"""The key of the page that is there."""
	return _get(_get('at') + '.key') if _get('at') and open_() else ''


# --- what is on a page ------------------------------------------------------------------------------------------------


def _album(id):
	it = music.rpc('AudioLibrary.GetAlbumDetails', albumid=id, properties=music.ALBUM + ['artistid', 'compilation'])['albumdetails']
	got = music.rpc('AudioLibrary.GetSongs', filter={'albumid': id}, properties=SONG, limits={'start': 0, 'end': MOST}).get('songs') or []
	got.sort(key=lambda s: (s.get('disc') or 0, s.get('track') or 0))
	card, who = music.album(it), it.get('artistid') or []
	songs = [dict(music.song(s), number=s.get('track') or n + 1, disc=s.get('disc') or 0) for n, s in enumerate(got)]
	page = dict(_record(card, songs), key='album.%d' % id, id=id)
	if len(who) == 1 and not it.get('compilation') and any(s['sub'] == page['who'] for s in songs):  # not Various artists
		page['artist'] = who[0]
		others = [music.album(a) for a in music.albums_of(who[0], music.ALBUM) if a['albumid'] != id]
		page['lists']['more'] = others
	return page


def _record(card, songs):
	"""An album's page. A song says whose it is where that isn't the album's artist, and the first of each disc which one that is."""
	discs, last, by = len({s['disc'] for s in songs}) > 1, None, card.get('sub') or ''
	for s in songs:
		s['under'] = music._dots(t('Disc %d') % s['disc'] if discs and s['disc'] != last else '', s.get('sub') if s.get('sub') != by else '')
		last = s['disc']
	facts = [part for part in (card.get('facts') or '').split(music.DOT) if part and part != by]
	return {'kind': 'album', 'title': card['title'], 'who': by, 'facts': music.DOT.join(facts), 'text': card.get('plot') or '', 'cover': card.get('cover'), 'wide': card.get('wide'), 'what': 'album', 'lists': {'songs': songs}}


def _artist(id):
	it = music.rpc('AudioLibrary.GetArtistDetails', artistid=id, properties=music.ARTIST)['artistdetails']
	card, albums = music.artist(dict(it, label=it.get('label') or it.get('artist'))), [music.album(a) for a in music.albums_of(id, music.ALBUM)]
	got = music.rpc('AudioLibrary.GetSongs', filter={'artistid': id}, properties=SONG, sort={'method': 'playcount', 'order': 'descending'}, limits={'start': 0, 'end': TOP})
	songs, total = got.get('songs') or [], (got.get('limits') or {}).get('total') or 0
	facts = music._dots(card['facts'], music.many(total, '1 song', '%d songs') if total else '', _years(a['year'] for a in albums))
	return {'kind': 'artist', 'key': 'artist.%d' % id, 'id': id, 'title': card['title'], 'who': '', 'facts': facts, 'text': card['plot'], 'cover': card['cover'], 'wide': card['wide'], 'what': 'artist',
		'played_title': t('Most played songs') if any(s.get('playcount') for s in songs) else t('Songs'), 'lists': {'albums': albums, 'played': [music.song(s) for s in songs]}}


def _paths():
	return music.base('page_music', 'paths.json')


def _folder(key):
	"""An add-on's folder that holds only songs. None: it is another kind."""
	card = music._read(_paths(), {}).get(key)
	if not card:
		return None
	got = music.rpc('Files.GetDirectory', directory=card['path'], media='music', properties=music.FILE + ['track'], limits={'start': 0, 'end': MOST}).get('files') or []
	songs = [music.entry(it) for it in got]
	if not songs or any(s['what'] != 'song' for s in songs):
		return None
	whose, length = {s['sub'] for s in songs}, music.long(sum(s.get('seconds') or 0 for s in songs))
	if len(whose) > 1:  # many artists': as a playlist
		return _songs(key, card['title'], music._dots(card.get('by'), music.many(len(songs), '1 song', '%d songs'), length), songs, card.get('cover')) if many_on() else None
	card = dict(card, sub=whose.pop() if len(whose) == 1 else '', facts=music._dots(got[0].get('year') or '' if len({it.get('year') for it in got}) == 1 else '', music.many(len(songs), '1 song', '%d songs'),
		length, card.get('by')))
	return dict(_record(card, [dict(s, number=n + 1, disc=0) for n, s in enumerate(songs)]), key=key)


def _songs(key, title, facts, songs, cover=''):
	"""A page of songs of many: a playlist's. Without a picture of its own (an add-on's folder may have one) it has those of four of its songs."""
	seen, marked = {}, []
	for s in songs:  # its mark stays with it as it is moved, also past the same song: Kodi knows it by that
		path = '%08x' % zlib.crc32((s.get('path') or s['title']).encode())
		seen[path] = seen.get(path, 0) + 1
		marked.append(dict(s, under=music._dots(s.get('sub'), s.get('album_name')), mark='%s.%d' % (path, seen[path])))
	songs = marked
	return {'kind': 'playlist', 'key': key, 'title': title, 'who': '', 'facts': facts, 'text': '', 'wide': '', 'what': 'playlist', 'lists': {'songs': songs},
		'cover': cover or next((s['cover'] for s in songs if s.get('cover')), ''), 'four': [] if cover else music.four(songs)}


def _playlist(key):
	card = music._read(_paths(), {})[key]
	got = music._list(card['path'])
	if not got['items']:
		return None
	count, length = music.list_facts(got)
	name = t('Smart playlist') if got['smart'] else t('Playlist')
	if got['kind'] == 'songs':
		return _songs(key, card['title'], music._dots(name, count, length), got['items'], hearts.COVER if hearts.is_it(card['path']) else '')
	years = got['kind'] == 'albums' and _years(it.get('year') for it in got['items'])
	return _many(key, card['title'], music._dots(name, count, years), {'albums' if got['kind'] == 'albums' else 'people': got['items']})


def _years(some):
	years = sorted({y for y in some if y})
	return '' if not years else str(years[0]) if len(years) == 1 else t('%d to %d') % (years[0], years[-1])


def _many(key, title, facts, lists, played=''):
	"""A page of many albums or artists: a genre's."""
	first = lists.get('albums') or lists['people']
	covers = list(dict.fromkeys(it['cover'] for it in first if it.get('cover')))[:WALL]
	return {'kind': 'genre', 'key': key, 'title': title, 'who': '', 'facts': facts, 'text': '', 'what': 'genre', 'played_title': played, 'lists': lists, **music._first(first), 'wide': '',
		'wall': [covers[n % len(covers)] for n in range(WALL)] if covers else []}  # few of them more than once


def _genre(id):
	name = {g['genreid']: g['label'] for g in music.rpc('AudioLibrary.GetGenres').get('genres') or []}[id]
	of = {'genreid': id}
	(got, count), every = music.genre_albums(id, ROW), music.rpc('AudioLibrary.GetAlbums', filter=of, properties=['year']).get('albums') or []
	albums = [music.album(a, lean=True) for a in got]
	if count > len(albums):
		more = allmusic.card({'kind': 'genre', 'genre': id}, count)
		albums.append(more or {'what': 'all', 'title': t('All %d albums') % count, 'path': 'musicdb://genres/%d/-1/' % id})
	who = music.rpc('AudioLibrary.GetArtists', filter=of, albumartistsonly=True, properties=music.ARTIST, sort={'method': 'artist', 'order': 'ascending', 'ignorearticle': True}, limits={'start': 0, 'end': ROW})
	songs = music.rpc('AudioLibrary.GetSongs', filter=of, properties=SONG, sort={'method': 'playcount', 'order': 'descending'}, limits={'start': 0, 'end': TOP})
	total = lambda got: (got.get('limits') or {}).get('total') or 0
	if not albums and not total(songs):
		return None
	facts = music._dots(music.many(count, '1 album', '%d albums'), music.many(total(who), '1 artist', '%d artists'), music.many(total(songs), '1 song', '%d songs'), _years(a['year'] for a in every))
	some = songs.get('songs') or []
	return dict(_many('genre.%d' % id, name, facts, {'albums': albums, 'artists': [music.artist(a) for a in who.get('artists') or []], 'played': [music.song(s) for s in some]},
		t('Most played songs') if any(s.get('playcount') for s in some) else t('Songs')), id=id)


def folder_key(it, kind='folder'):
	"""Keep an add-on's folder, or a playlist, where its page finds it."""
	key, known = '%s.%08x' % (kind, zlib.crc32(it['path'].encode())), music._read(_paths(), {})
	if known.get(key) != it:
		known.pop(key, None)
		known[key] = it
		os.makedirs(music.base('page_music'), exist_ok=True)
		save(_paths(), json.dumps(dict(list(known.items())[-200:]), ensure_ascii=False))
	return key


def make(key):
	"""None: there is nothing to make it of."""
	kind, _, id = key.partition('.')
	if kind == 'all':
		return allmusic.page(key) if allmusic.on() else None
	return {'folder': _folder, 'list': _playlist}[kind](key) if kind in ('folder', 'list') else {'album': _album, 'artist': _artist, 'genre': _genre}[kind](int(id))


# --- to the skin ------------------------------------------------------------------------------------------------------


def _lines(name, items, owner, row, art):
	many = not owner.startswith(('album.', 'artist.'))
	for n, it in enumerate(items):
		at = str(n)
		if name in (*ALL_LISTS, 'rail'):
			yield rowfiles.entry(it['title'], '/%s,%s,%s' % (owner, name, at), _lean(it, n, owner, row, art))
			continue
		if name in ('albums', 'more'):
			props = music.card(it, n, None, 'cover', art)
			props['whose'] = it.get('sub') or '' if many else str(it.get('year') or '')
		elif name in ('artists', 'people'):
			props = music.card(it, n, None, 'round', art)
		elif name == 'played':
			props = music.card(it, n, None, 'songs', art)
			props['whose'] = music._dots(it.get('sub') if many else '', it.get('album_name'))
		else:
			props = {'dbtype': 'music', 'n': str(n), 'time': it.get('time') or '', 'two' if it.get('under') else 'one': it['title'], 'under': it.get('under') or ''}
			if 'number' in it:
				props['number'] = str(it['number'])
			else:  # of a playlist
				props.update({'cover': it['cover']} if it.get('cover') else {'icon': 'lumen/cover_none.png'})
				at = props['mark'] = it['mark']
			props['liked'] = '1' if hearts.has(it.get('path')) else ''
		props.update(owner=owner, row=row, file=it.get('path') or '')
		yield rowfiles.entry(it['title'], '/%s,%s,%s' % (owner, name, at), {k: v for k, v in props.items() if v})


def _lean(it, n, owner, row, art):
	"""A card where there can be thousands: only what is seen of it."""
	if 'what' not in it:  # a letter
		return {'owner': owner}
	props = {'dbtype': 'music', 'n': n, 'whose': it.get('sub'), 'facts': it.get('facts'), 'cover': art.whole(it, False).get('cover'), 'fanart': art.of(it, False).get('back'), 'owner': owner, 'row': row,
		'letter': it.get('letter'), 'before': it.get('before'), 'after': it.get('after')}
	if not props['cover']:
		props['icon'] = music.ICONS[it['what']]
	return {k: str(v) for k, v in props.items() if v not in (None, '')}


def _write(page, art):
	"""{list: its path}: a page's lists, each under a new name when what is in it changed, as Kodi reads a path only once."""
	folder, out = music.base('page_music'), {}
	os.makedirs(folder, exist_ok=True)
	for name, items in page['lists'].items():
		if not items:
			continue
		sign = '%08x' % zlib.crc32(json.dumps([items, music.VERSION, config.gui_font(), list(art.of(items[0], False)), sum('back' in art.of(it, False) for it in items) if name in ALL_LISTS else 0, [n for n, it in enumerate(items) if hearts.has(it.get('path'))] if name in SUNG else 0], default=str).encode())
		row = 'page.%s.%s.%s' % (page['key'].replace('.', '_'), name, sign)
		path = os.path.join(folder, row)
		if not os.path.exists(path + '.m3u8'):
			save(path + '.json', json.dumps(items, ensure_ascii=False))
			save(path + '.m3u8', ''.join(['#EXTM3U\n', *_lines(name, items, page['key'], row, art)] + [rowfiles.HIDDEN] * (2 - len(items))))
		else:
			os.utime(path + '.m3u8')
		out[name] = FOLDER + row + '.m3u8'
	return out


def _tidy():
	folder = music.base('page_music')
	some = sorted((f for f in os.scandir(folder) if f.name.endswith('.m3u8')), key=lambda f: -f.stat().st_mtime)
	for f in some[4 * KEPT:]:
		for path in (f.path, f.path[:-5] + '.json'):
			if os.path.exists(path):
				os.remove(path)


def _fill(side, page, art, first=False):
	"""first: it is the one that opens over Home, which has the picture behind it ready by then."""
	page = art.whole(page, False)
	lists, title, text, got = _write(page, art), page['title'], page['text'], art.of(page, False)
	wide = page['kind'] == 'genre' and xbmc.getInfoLabel('Skin.String(lumen_artist_page)') == 'wide' or page['wide'] and page['kind'] == 'artist'
	fits = '[CR]' not in wrap.lines(title, 620, 'L_PageTitle')  # beside the songs
	large = '[CR]' not in wrap.lines(title, 1100 if wide else 1160, 'L_Title')  # the other pages: up to where it says what plays
	new = {'kind': page['kind'], 'key': page['key'], 'title': title, 'short': title if fits else '', 'long': '' if fits else wrap.lines(title, 620, 'L_Header', 2), 'head': title if large else '', 'heads': '' if large else wrap.lines(title, 1080, 'L_PageTitle', 2), 'who': page['who'], 'facts': page['facts'],
		'cover': page['cover'], 'icon': '' if page['cover'] else music.ICONS[page['what']], 'wide': page['wide'], 'back': got.get('back') or _behind(page, art), 'plot': wrap.lines(text, 1080, 'L_Plot', 4), 'plot3': wrap.lines(text, 880, 'L_Plot', 3),
		'about': text, 'artist': page.get('artist'), 'played_title': page.get('played_title'), 'low': '', **lists, **{'wall%d' % n: url for n, url in enumerate(page.get('wall') or [])},
		'ready': first and got.get('back'), 'first': next((it.get('cover') for name in ALL_LISTS for it in (page['lists'].get(name) or [])[:1]), ''), 'order': page.get('order'), **{'order%d' % n: name for n, name in enumerate(page.get('orders') or [], 1)}}
	for name in WORDS:
		_set('%s.%s' % (side, name), new.get(name) or '')


def _behind(page, art):
	"""Of all there is: what is made of the first cover that has been in a row."""
	return next((back for back in (art.of(it, False).get('back') for name in ALL_LISTS for it in page['lists'].get(name) or []) if back), '') if page['kind'] == 'every' else ''


def _sharpen(side, page, art):
	"""What is made of its cover, once it is seen: that takes a while the first time."""
	if page['cover'] and art.of(art.whole(page, False), False).get('back') is None or page.get('four') and art.whole(page, False)['cover'] == page['cover']:
		page = art.whole(page, True)
		back = art.of(page, True).get('back')
		if back and _get(side + '.key') == page['key']:
			_set(side + '.cover', page['cover'])
			_set(side + '.back', back)
	art.close()


def _other():
	return 'b' if _get('at') == 'a' else 'a'


def _first(side, kind):
	"""What has the focus first: the button Play, of a genre Shuffle, of all there is the first card."""
	if kind == 'every':
		return LISTS[side] + next(id for id, name in zip(ALL, ALL_LISTS) if _get('%s.%s' % (side, name))), 0
	below = xbmc.getInfoLabel('Skin.String(lumen_album_page)') == 'below'
	return (LISTS[side] + (21 if kind == 'artist' else 25 if kind == 'genre' else 15 if below else 11),)


def _focus(id, place=None):
	"""A control of the side that is seen now: it can have the focus with the next picture. A list only once its cards are there."""
	end = time.time() + 5
	want = 'Control.HasFocus(%d)' % id
	while time.time() < end and open_() and not _get('wants'):  # Back was pressed meanwhile (tools/build_records.py WAITS)
		if place is None or _is('Control.IsVisible(%d)' % id):
			xbmc.executebuiltin('SetFocus(%d)' % id if place is None else 'SetFocus(%d,%d,absolute)' % (id, place), True)
		if _is(want):
			return True
		xbmc.sleep(20)
	return False


# --- the ways -----------------------------------------------------------------------------------------------------------


def _stack():
	try:
		return json.loads(_get('stack') or '[]')
	except ValueError:
		return []


def _keep(stack):
	_set('stack', json.dumps(stack) if stack else '')
	_set('deep', '1' if stack else '')


def _places():
	return music._read(os.path.join(musicmenu.ADDON, 'resources', 'places.json'), None) or {}


def marks(x, y, size):
	"""A point of the screen and how large the picture there is, as the skin's movements add it up (tools/build_records.py digits(), bits())."""
	x, y = round(x) + ASIDE, round(y)
	if not (0 <= x < 4096 and 0 <= y < 4096):
		return ''
	steps = ['%s%d%d' % (letter, x >> 2 * k & 3, y >> 2 * k & 3) for k, letter in enumerate('abcdef')]
	return ' '.join(['p', *steps, *(axis + letter for axis, n in (('x', x), ('y', y)) for k, letter in enumerate('abcdefghijkl') if n >> k & 1), 'z%d.' % round(size)])


def origin(row, params, spot, cover=''):
	"""(x, y, how large, the file): the picture of the song or the card that was pressed, which goes on to the player. None: it has none, or it isn't known where."""
	if spot:
		at = _places().get('spots', {}).get(spot)
		return at and (*at, cover, 'round' if re.match(r'round|artists|people', spot) else '')
	card = musicmenu.place(row, params)
	if not card or card[4] != 'song' or row is None and (params.get('row') or '').startswith('page.') and _get(_get('at') + '.kind') == 'album':  # an album's songs have none
		return None
	return card[0] + 10, card[1] + 8, 60, cover, 'song'


def _comes(spot, other=False, first=False, was=('', False), rolls=False):
	"""Where the next cover comes from, or goes back to. was: the other picture that is in that place, when it goes with it, and whether it is round. rolls: See all."""
	places = _places()
	at = places.get('spots', {}).get(spot) if spot else None
	near, spot = (marks(*at), spot) if at else ('', '')
	for name, value in (('spot', spot), ('near', near), ('far', near if spot.startswith('np') or spot in places.get('beyond', ()) else ''), ('other', '1' if other else ''), ('ring', '' if spot.startswith(('np', 'stage', 'tracks', 'songs')) else spot and '1'),
			('was', was[0]), ('wasround', was[1] and '1'), ('rolls', rolls and '1')):
		_set(name, value)
		if first:
			_set('home' if name == 'spot' else 'home.' + name, value)


def spot_of(row, params):
	"""Where the card is that was pressed (build_records.py spots()). Empty: nowhere the cover could come from."""
	place, column, line = (int(params[k]) if (params.get(k) or '').isdigit() else 0 for k in ('at', 'column', 'line'))
	if row is None:  # of a page
		name = (params.get('row') or '').split('.')[2:3]
		if name == ['more']:
			return 'more%d' % place
		if name and name[0] in ALL_LISTS:
			return 'wall%d_%d' % (column, line) if name[0] in ('wall', 'rounds') else '%s%d' % ('people' if name[0] == 'faces' else 'genre', place)
		genre, wide = _get(_get('at') + '.kind') == 'genre', xbmc.getInfoLabel('Skin.String(lumen_artist_page)') == 'wide'
		if genre:
			return '%s%d' % ({'albums': 'genrew' if wide else 'genre', 'people': 'peoplew' if wide else 'people', 'artists': 'artists'}[name[0]], place) if name and name[0] in ('albums', 'people', 'artists') else ''
		wide = wide and _get(_get('at') + '.wide')
		return '%s%d' % ('lower' if wide else 'albums', place) if name == ['albums'] else ''
	style = music.style_of(row)
	return '%s%d_%d' % (style, column, line) if style in ('twin', 'songs') else '%s%d' % (style, place)


def _large(page):
	return xbmc.getInfoLabel('Skin.String(lumen_artist_page)') == 'wide' and bool(page['kind'] == 'genre' or page['kind'] == 'artist' and page['wide'])


def show(key, spot='', page=None, other=False, was=('', False)):
	"""Open a page, over Home or over the one that is there. other: what is in that spot is another picture. False: it can't be made."""
	page = page or make(key)
	if not page:
		return False
	art, over = music.Artwork(), open_()
	if was[0] and _large(page):  # it has no place for a cover: that of the player fades
		spot, other, was = '', False, ('', False)
	side = _other() if over and _get('at') else 'b' if _get('again') == 'a' else 'a'  # not the one that Back from the player comes to (_behind_player())
	if over:
		now = _get('at')
		if _get(now + '.key') == key:
			return True
		stack = _stack()
		stack.append({'key': _get(now + '.key'), 'focus': _focused(now), 'spot': spot, 'other': other, 'was': was, 'low': _get(now + '.low')})
		_keep(stack)
	else:
		_keep([])
		_set('at', '')
		_set('way', '')  # the last one's: Home would do as if it came back, with what follows
	_fill(side, page, art, not over)
	_comes(spot, other, not over, was, page['kind'] == 'every')
	if not over:
		_set('over', '1' if _is('Window.IsActive(visualisation)') else '')
		_set('own', '1' if re.match(r'np(side|mid|photo|disc)', spot) and (was[0] or not other) else '')
	_set('way', 'in')
	_see(side, page['kind'], over)
	_sharpen(side, page, art)
	_tidy()
	return True


def _see(side, kind, over, focus=None):
	if over:
		_home().clearProperty('lumen.press')
		_set('at', side)
	else:
		_set('first', side)
		xbmc.executebuiltin('ActivateWindow(%d)' % WINDOW)
		if not _until('String.IsEqual(Window(Home).Property(lumen.mus.at),%s)' % side, 5):
			return
	if not focus:
		_from_the_top(side)
	_focus(*(focus or _first(side, kind)))


def _from_the_top(side):
	"""Kodi keeps a list's place when what is in it changes: an album would begin where the one before was left. Not with Control.Move,
	which goes through a list of columns a column at a time."""
	window = xbmcgui.Window(10000 + WINDOW)  # kept: Kodi crashes when a control is used after its window's object is gone
	for name in EVERY:
		id = LISTS[side] + name
		place = xbmc.getInfoLabel('Container(%d).CurrentItem' % id)
		if place.isdigit() and int(place) > 1:
			try:
				window.getControl(id).selectItem(0)
			except (RuntimeError, AttributeError):  # the window closed
				return


def _focused(side):
	"""(control, place) of what has the focus, as numbers a side has them."""
	n = LISTS[side]
	for name in EVERY:
		if _is('Control.HasFocus(%d)' % (n + name)):
			return name, int(xbmc.getInfoLabel('Container(%d).CurrentItem' % (n + name)) or 1) - 1
	if _is('Control.HasFocus(%d)' % PILL):
		return PILL - n, None
	for button in (*range(11, 27), *range(41, 45)):
		if _is('Control.HasFocus(%d)' % (n + button)):
			return button, None
	return None


def back():
	"""To the page before. The other side has it as it was, unless there was another since."""
	stack = _stack()
	if not stack:
		return xbmc.executebuiltin('Dialog.Close(%d)' % WINDOW)
	before, side, now = stack.pop(), _other(), _get('at')
	kept, page, art = _get(side + '.key') == before['key'], None, music.Artwork()
	if not kept:
		page = make(before['key'])
		if not page:
			_keep(stack)
			return back() if stack else None
		_fill(side, page, art)
	focus = before.get('focus')
	place = focus[1] if focus else None
	_keep(stack)
	_set(now + '.low', '')
	_set(side + '.low', before.get('low') or '')
	# a list that was read anew has its card elsewhere, but for the first ones
	still = place in range(6) if before['spot'].startswith('wall') else not place or re.sub(r'\D', '', before['spot']) == str(place)
	_comes(before['spot'] if kept or still else '', before.get('other'), was=before.get('was') or ('', False))
	_set('way', 'back')
	kind = _get(side + '.kind')
	_see(side, kind, True, (LISTS[side] + focus[0], place) if focus else None)
	if page:
		_sharpen(side, page, art)
	_behind_player()


def again():
	"""Home came back from the player, which was opened from a page: that is there again."""
	side = _get('again')
	_set('again', '')
	if side not in LISTS or open_() or not _get(side + '.key'):
		_set('twice', '')
		return _set('veil', '')
	focus = json.loads(_get('focus') or 'null')
	_behind_player()
	was = _from_behind()
	if was:  # a page over the player had its own ways
		_keep(was['stack'])
		for name, value in was['home'].items():
			_set('home' + name, value)
	_set('holds', '1')  # what gets the focus until then doesn't take the page back to its top
	_set('at', '')
	_set('way', 'again')
	_set('over', '')
	try:
		_see(side, _get(side + '.kind'), False, (LISTS[side] + focus[0], focus[1]) if focus else None)
		xbmc.sleep(300)  # it fades in over the veil
	finally:
		if not _get('again'):  # not gone again by now
			_set('veil', '')
			_set('words', '')
			_set('holds', '')
			if _get('twice'):  # Back once more, before the page was there (Custom_1184): now that its cover is
				_set('twice', '')
				_home().clearProperty('lumen.np.landed')
				xbmc.executebuiltin('SetFocus(%d)' % BACK)
			xbmc.sleep(300)
			_home().clearProperty('lumen.np.landed')


def _leads(place, at=None, other=False, to='', lower=0):
	"""Where the player's cover comes from, and where it goes (tools/build_now_playing.py): one of its FROM, or 'spot', which is at. lower: how much lower that is once one comes back."""
	cover = at[3] if at and len(at) > 3 else '' if other or place not in ('side', 'below') else _get(_get('at') + '.cover')
	if place in ('pill', 'corner'):  # that of what plays
		cover = xbmc.getInfoLabel('MusicPlayer.Cover')
	for name, value in (('from', place), ('way', marks(*at[:3]) if at else ''), ('other', '1' if other else ''), ('to', to), ('cover', cover), ('shape', at[4] if at and len(at) > 4 else ''),
			('returns', marks(at[0], at[1] + lower, at[2]) if at and at[2] == 60 else ''), ('song', _home().getProperty(music.PLAYING))):
		_home().setProperty('lumen.np.' + name, value) if value else _home().clearProperty('lumen.np.' + name)


def _cover(at):
	"""_leads() from the picture of the page that is there: only an album's is what plays too. A page with the large picture has none: out of its button Play."""
	kind, wide = _get(at + '.kind'), xbmc.getInfoLabel('Skin.String(lumen_artist_page)') == 'wide'
	below = xbmc.getInfoLabel('Skin.String(lumen_album_page)') == 'below'
	if kind == 'album':
		return 'below' if below else 'side',
	if config.skin_before(*FLIES) or kind == 'every':
		return '',
	if kind == 'playlist':
		return 'below' if below else 'side', None, True
	if wide and (kind == 'genre' or _get(at + '.wide')):
		return 'spot', PLAY_AT[kind], True
	return 'below', None, True


def _back_to(at):
	"""The page takes its cover back, if it is an album's; the skin knows whether that still plays."""
	return ('below' if xbmc.getInfoLabel('Skin.String(lumen_album_page)') == 'below' else 'side') if _get(at + '.kind') == 'album' else 'corner'


def to_player(of=None):
	"""The player, with nothing over it; Back from there comes to the page again (Home.xml). of: where the picture is that it was opened with (origin())."""
	at = _get('at')
	if open_():
		if _is('Window.IsActive(visualisation)'):  # it was opened from there
			if not _stack():  # the cover goes back, as with Back
				for name in FIRST:
					_set(name, _get('home.' + name))
				_set('spot', _get('home'))
				_set('way', 'back')
				_set('at', '')
			xbmc.executebuiltin('Dialog.Close(%d)' % WINDOW, True)
			return _behind_player()
		if _is('Control.HasFocus(%d)' % PILL) and not (_get(at + '.kind') == 'album' and not _get(at + '.low') and _get(at + '.title') == xbmc.getInfoLabel('MusicPlayer.Album')):  # its own cover then
			_leads('corner', to=_back_to(at))
		else:
			# songs beside a cover go a little lower while music plays, for what says so: they are there as one comes back
			lower = PILL_LOW if of and _get('starts') and _get(at + '.kind') == 'playlist' and xbmc.getInfoLabel('Skin.String(lumen_album_page)') != 'below' else 0
			_leads(*(('spot', of) if of and not config.skin_before(*FLIES) else _cover(at)), to=_back_to(at), lower=lower)
		_step_out(at)
	elif xbmcgui.getCurrentWindowId() == 10000:  # out of the pill that is there while music plays, and into it again
		_leads(*(('spot', of) if of and not config.skin_before(*FLIES) else ('pill',)), to='pill')
		if not config.skin_before(*LEAVES) and not _is('Skin.HasSetting(lumen_lite)'):
			_home().setProperty('lumen.np.leaves', '1')  # what Home says goes first; the cover stays
			xbmc.sleep(110)
	for _ in range(3):  # Kodi opens no window under a dialog, and its own can be up for a moment, or while a stream opened
		_until('!Window.IsActive(busydialog) + !Window.IsActive(busydialognocancel)', 2)
		xbmc.executebuiltin('ActivateWindow(visualisation)')
		if _until('Window.IsActive(visualisation) | !Player.HasAudio', .6):
			break
	opened = _is('Window.IsActive(visualisation)')
	if not opened:
		_home().clearProperty('lumen.np.leaves')
	if opened and _get('starts') and _get('veil'):
		xbmc.sleep(350)  # the page is still seen below, and had none of it
	_set('starts', '')
	if _get('again') and not _is('Window.IsActive(visualisation)') and xbmcgui.getCurrentWindowId() == 10000:  # it ended, or Kodi won't: the page is there again
		again()


def _from_behind():
	"""What Back from the player comes to (_step_out())."""
	try:
		return json.loads(_get('behind') or '{}')
	except ValueError:
		return {}


def _behind_player():
	"""The page that Back from the player comes to, as it was: of two pages opened over the player the second took its side."""
	side, was = _get('again'), _from_behind()
	if side in LISTS and was and _get(side + '.key') not in ('', was['key']) and not (open_() and _get('at') == side):
		page, art = make(was['key']), music.Artwork()
		if page:
			_fill(side, page, art)
			_set(side + '.low', was['low'])
			_sharpen(side, page, art)


def _step_out(at):
	_set('behind', json.dumps({'key': _get(at + '.key'), 'low': _get(at + '.low'), 'stack': _stack(), 'home': {name: _get('home' + name) for name in ('', *('.' + name for name in FIRST))}}))
	_set('over', '')
	xbmc.executebuiltin('CancelAlarm(lumen_veil,true)')
	_set('veil', at)  # what is behind the page stays, over Home (build_records.py veil()): drawn below the page first, as its picture has to be there
	_set('focus', json.dumps(_focused(at)))
	_set('again', at)
	xbmc.sleep(80)
	_set('way', 'out')
	_set('at', '')
	xbmc.executebuiltin('Dialog.Close(%d)' % WINDOW, True)
	_until('!Window.IsActive(%d)' % WINDOW, 2)


def away(path):
	"""A list of Kodi's, from a page; Back from there comes to it again."""
	if open_():
		_step_out(_get('at'))
	music.opens(path)


# --- a playlist is changed ----------------------------------------------------------------------------------------------

_move = {}  # the song that is being moved: its side, the songs as shown, where it was, where it is


def _own():
	"""The path of the playlist that is there, if it can be changed."""
	key = seen()
	path = (music._read(_paths(), {}).get(key) or {}).get('path') or '' if key.startswith('list.') else ''
	return path if playlists.own(path) else ''


def own_menu(it, n):
	"""For the menu of a song, of a playlist that is there: its rows (musicmenu.py)."""
	path = _own() if it['what'] == 'song' else ''
	if not path:
		return []
	some = [(t('Remove from the playlist'), 'list_off', 3, lambda: _remove(path, n, it['path']))] if not hearts.is_it(path) else []
	if len(cards(os.path.basename(_get(_get('at') + '.songs'))[:-5])) > 1:
		some.insert(0, (t('Move'), 'move', 3, lambda: xbmc.executebuiltin('NotifyAll(plugin.video.lumen,np.pick.%d)' % n)))
	return some


def _songs_list():
	at = _get('at')
	return LISTS[at] + (COLUMNS if xbmc.getInfoLabel('Skin.String(lumen_album_page)') == 'below' else SONGS)


def _anew(place=None):
	"""The page that is there, made again. place: the song that gets the focus."""
	side, key, art = _get('at'), seen(), music.Artwork()
	page = make(key) if key else None
	if not page:
		return back() if key else None
	art.whole(page, True)  # before it is seen: the picture is there, and would change twice
	_fill(side, page, art)
	_sharpen(side, page, art)
	if place is not None:
		_focus(_songs_list(), max(0, min(place, len(page['lists']['songs']) - 1)))


def _failed(e):
	music.log('playlist: %s' % e, xbmc.LOGWARNING)
	xbmcgui.Dialog().notification('Lumen', t('The playlist was changed elsewhere') if isinstance(e, playlists.Changed) else t('Kodi could not write the playlist'), xbmcgui.NOTIFICATION_ERROR, 4000, False)


def _remove(path, n, file):
	try:
		playlists.remove(path, n, file)
	except (OSError, playlists.Changed) as e:
		_failed(e)
	_anew(n)
	music.lists_changed()


def changed(path, file=''):
	"""A playlist isn't as it was: its page is made anew, also the one that is gone back to from the player. file: a song that is one of the liked now, or no longer
	(liked.py): so is each page that has it."""
	key, at = 'list.%s' % playlists.key(path), _get('at') if open_() else _get('again')
	for side in LISTS:
		if not (_get(side + '.key') == key or file and any(it.get('path') == file for name in SUNG for it in cards(os.path.basename(_get('%s.%s' % (side, name)))[:-5]))):
			continue
		if side != at:
			_set(side + '.key', '')  # it is made as it is gone back to
			continue
		page, art = make(_get(side + '.key')), music.Artwork()
		if page:
			low = _get(side + '.low')
			art.whole(page, True)  # before it is seen: the picture is there, and would change twice
			_fill(side, page, art)
			_set(side + '.low', low)
			_sharpen(side, page, art)
		elif open_():  # its last song is gone
			back()
		else:
			_set('again', '')


def carry(what, more, others):
	"""In the service's thread, one after the other (nowplaying.py Screen). what: pick, carry or put. others: more steps are waiting."""
	if what == 'pick':
		side, path = _get('at'), _own()
		songs = cards(os.path.basename(_get(side + '.songs'))[:-5]) if path else []
		if int(more) < len(songs):
			_move.update(side=side, path=path, key=seen(), songs=songs, start=int(more), at=int(more), file=songs[int(more)]['path'])
			_set('held', songs[int(more)]['mark'])
			xbmc.executebuiltin('SetFocus(%d)' % HOLDER)
		return
	if not _move:
		return
	songs, at, art = _move['songs'], _move['at'], music.Artwork()
	if seen() != _move['key']:  # the page was left
		_move.clear()
		return
	if what == 'carry':
		to = at + (-1 if more == 'up' else 1)
		if 0 <= to < len(songs):
			songs[at], songs[to], _move['at'] = songs[to], songs[at], to
		if not others:
			_set(_move['side'] + '.songs', _write({'key': _move['key'], 'lists': {'songs': songs}}, art)['songs'])
	else:
		start, path, file = _move['start'], _move['path'], _move['file']
		_move.clear()
		_focus(_songs_list(), at)
		_set('held', '')
		if at != start:
			try:
				playlists.move(path, start, at, file)
			except (OSError, playlists.Changed) as e:
				_failed(e)
			_anew(at)
			music.lists_changed()
		_tidy()


# --- a press --------------------------------------------------------------------------------------------------------------


def cards(row):
	"""The cards of a page's list, by what a card says it is of."""
	return music._read(music.base('page_music', os.path.basename(row) + '.json'), []) if row.startswith('page.') else []


def whole(row):
	"""The page that is seen, if this is the list of all its songs: pressing one plays the page from there."""
	at = _get('at')
	return _get(at + '.key') if at in LISTS and _get(at + '.kind') in ('album', 'playlist') and row and row == os.path.basename(_get(at + '.songs'))[:-5] else ''


def _all_songs(page, mixed):
	"""mixed: any of them, as many as can be played at once."""
	if page['kind'] in ('album', 'playlist'):
		return page['lists']['songs']
	if page['kind'] == 'genre' and 'id' not in page:  # a smart playlist's
		of = [{'albumid' if it['what'] == 'album' else 'artistid': it['id']} for it in page['lists'].get('albums') or page['lists']['people']]
	else:
		of = [{'genreid' if page['kind'] == 'genre' else 'artistid': page['id']}]
	limit = {'sort': {'method': 'random'}, 'limits': {'start': 0, 'end': playlists.MOST}} if mixed else {}
	got = [s for one in of for s in music.rpc('AudioLibrary.GetSongs', filter=one, properties=SONG, **limit).get('songs') or []]
	got.sort(key=lambda s: (-(s.get('year') or 0), s.get('album') or '', s.get('albumid') or 0, s.get('disc') or 0, s.get('track') or 0))
	return [music.song(s) for s in ([] if mixed else got[:playlists.MOST]) or random.sample(got, min(len(got), playlists.MOST))]


def _to_artist(key, at):
	"""From an album's page: its cover becomes the artist's picture on its way there. Not when that is the large one."""
	page = make(key)
	below = xbmc.getInfoLabel('Skin.String(lumen_album_page)') == 'below'
	return show(key, page=page) if page and _large(page) or not _get(at + '.cover') else show(key, 'npkb' if below else 'npks', page, True, (_get(at + '.cover'), False))


def press(do):
	"""The buttons of the page that is seen: page_play, page_shuffle, page_artist, page_back, page_again; page_player: what plays; page_order_2: all there is in that order."""
	if do == 'page_back':
		return back()
	if do == 'page_again':
		return again()
	at = _get('at')
	if at not in LISTS:
		return None
	if do == 'page_artist':
		return _to_artist('artist.%s' % _get(at + '.artist'), at)
	key = _get(at + '.key')
	if do == 'page_player':
		return to_player()
	if do.startswith('page_order_'):
		new = allmusic.other(key, int(do[-1]))
		page = make(new) if new != key else None
		if page and seen() == key:
			_fill(at, page, music.Artwork())
			_from_the_top(at)
		return None
	if do == 'page_play' and not config.skin_before(*PAUSES) and _get('from') == key and xbmc.getCondVisibility(QUEUED):  # the button says Pause, or Play while it is paused
		return xbmc.executebuiltin('PlayerControl(Play)')
	page = make(key)
	songs = page and _all_songs(page, do == 'page_shuffle')
	if songs:
		music.foreground(lambda: music.play_all(songs, do == 'page_shuffle', key))
	return None
