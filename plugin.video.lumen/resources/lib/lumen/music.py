"""Home's Music tab: its rows, what a press on one of their cards does, and what was played.

The tab is there while the skin bool ON is set: keep_tab() sets it once Kodi's music library has something, or switch() (Lumen settings >
Home > Rows > Show the Music tab), which also keeps in OFF that it is not wanted. Without it nothing here runs but keep_tab().

Its rows are not those of rows.json (config.py): rows_music.json has them, and they go to the skin in an index of their own, as an add-on that is
updated before the skin has to go on giving the other one what it knows. A row has a kind (KINDS): of Kodi's library, asked over JSON-RPC, or
addon, a folder of a music add-on, which Kodi reads as it does for its own windows. In addon_data/plugin.video.lumen/music:
  <row key>.json   a row's cards (_Rows), each with what (album, artist, genre, playlist, folder, song, radio), title, sub, facts, plot, cover...
  known.json       songs of add-ons that were put in a playlist (playlists.py)
  played.json      what was played from an add-on, or from Lumen: Kodi remembers only the songs of its library that were played to their end
  art/             of each cover and artist's picture (artwork()): it blurred, for behind the page, and the slice of that behind the top bar
and in rows_music the files Home reads, as rowfiles.py has them for the other rows.

What each row looks like is in one skin string, STYLES_SETTING: 2601cover.2602round, the row's place on Home (tools/build_music.py) and its style."""
import json
import os
import random
import re
import threading
import time
import zlib
from urllib.parse import quote

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, paths, rowfiles, wrap
from lumen.lang import t
from lumen.store import save

ON, OFF = 'lumen_music', 'lumen_no_music'  # skin bools
SINCE = 0, 65  # the skin's version that has the tab
STYLES_SETTING = 'lumen_music_styles'
FIRST = 2601  # the first row's list (tools/build_music.py)
PROPERTY = 'lumen.rows.music'  # Home property: its index
PLAYING = 'lumen.mus.song'  # Home property: the path of the song that plays, as a card has it. In a card Kodi takes Player.FilenameAndPath for the card's own
AWAITED = 'lumen.mus.awaited'  # Home property: who waits to show the player, until a song has begun (foreground())
FROM, FROM_AT = 'lumen.mus.from', 'lumen.mus.from.at'  # the page that the queue is of (records.py), and when that was said
FOLDER = 'special://profile/addon_data/plugin.video.lumen/rows_music/'
VERSION = 6  # bump when what a card holds changes
MOST = 40  # cards in a row
LINES = 8  # songs on a track card
PLAYED = 60  # kept of what was played
LONGEST = 20  # seconds that the player is waited for: a station can take some
PLAIN = 'addon', 'list'  # rows that aren't Kodi's library's
STYLES = (  # keep in sync with tools/build_music.py. None is part of another's name: the skin looks for them in STYLES_SETTING
	('cover', 'Covers', 'Square covers, with the name below'),
	('round', 'Circles', 'Round pictures, for artists and stations'),
	('vinyl', 'Records', 'The selected record slides out of its sleeve'),
	('shelf', 'Spines', 'A shelf; the selected one is pulled out'),
	('stage', 'Billboard', 'One at a time, large'),
	('tracks', 'Track cards', 'The cover with its songs beside it'),
	('twin', 'Two lines', 'Small covers in two lines, to see many at once'),
	('rank', 'Big numbers', 'The place in the ranking, as large as the cover'),
	('songs', 'Songs', 'A list in columns of four'),
)
NAMES = {key: name for key, name, _ in STYLES}
FITS = {  # what each can show
	'cover': None, 'round': ('artist', 'radio', 'mixed'), 'vinyl': ('album', 'mixed'), 'shelf': ('album', 'mixed'), 'stage': ('album', 'artist', 'mixed'), 'tracks': ('album',),
	'twin': ('album', 'artist', 'radio', 'mixed'), 'rank': ('album', 'song', 'mixed'), 'songs': ('song', 'mixed')}
KINDS = {  # a row's kind: what its cards are, its name
	'recent': ('mixed', 'Recently played'), 'added': ('album', 'Recently added'), 'artists': ('artist', 'Artists'), 'most': ('album', 'Most played'), 'random': ('album', 'Random albums'),
	'top': ('song', 'Most played songs'), 'albums': ('album', 'Albums A to Z'), 'genres': ('genre', 'Genres'), 'playlists': ('playlist', 'Playlists')}
ABOUT = {'recent': 'Always the first row', 'addon': 'From an add-on'}
BEGINS = 'recent', 'added', 'artists', 'most', 'random'  # until Manage rows changes them
_known = {}  # what the library said of an album or artist: until it changes


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] music: %s' % msg, level)


def base(*names):
	return os.path.join(paths.PROFILE, *names)


def rpc(method, **params):
	res = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
	if 'error' in res:
		raise RuntimeError('%s: %s' % (method, res['error'].get('message')))
	return res.get('result') or {}


def _read(path, default):
	try:
		with open(path, encoding='utf-8') as f:
			return json.load(f)
	except (OSError, ValueError):
		return default


# --- the tab ----------------------------------------------------------------------------------------------------------


def on():
	return config.lumen_skin() and config.skin_bool(ON) and not config.skin_before(*SINCE)


def has_library():
	return bool(xbmc.getCondVisibility('Library.HasContent(Music)'))


def keep_tab():
	"""The service: show the tab once there is music, unless it was switched off. True when it was shown now."""
	if not config.lumen_skin() or config.skin_before(*SINCE) or config.skin_bool(ON) or config.skin_bool(OFF) or not has_library():
		return False
	return switch(True, asked=False)


def switch(show=None, asked=True):
	"""Lumen settings > Home > Show the Music tab. The skin is loaded again: what isn't shown isn't loaded either."""
	from lumen import refresh
	show = not config.skin_bool(ON) if show is None else show
	xbmc.executebuiltin('Skin.SetBool(%s)' % ON if show else 'Skin.Reset(%s)' % ON)
	if asked:
		xbmc.executebuiltin('Skin.Reset(%s)' % OFF if show else 'Skin.SetBool(%s)' % OFF)
	xbmc.sleep(200)  # let them land
	if show:
		publish()
		xbmc.executebuiltin(_style_action(told()))
		xbmc.sleep(100)
	reload_skin()
	if not config.lite():  # the bar has another place and width: its glass is cut anew
		refresh.add_glass()
		refresh.publish()
	if show:
		wake('all')
	return True


def reload_skin():
	back = config.place()
	config.come_back(back)
	if back:  # rowstyles.sync() says why
		xbmc.executebuiltin('SetProperty(lumen.reloads,1,home)')
		xbmc.executebuiltin('SetFocus(9091)')
	else:
		xbmc.executebuiltin('ReloadSkin()')


# --- rows -------------------------------------------------------------------------------------------------------------


def ready_row(kind):
	return {'key': 'music_' + kind, 'kind': kind, 'title': KINDS[kind][1]}


def genre_row(genre):
	return {'key': 'music_genre_%s' % genre['genreid'], 'kind': 'genre', 'genre': genre['genreid'], 'title': genre['label']}


def list_row(path, title):
	"""A playlist of Kodi's: its songs."""
	return {'key': 'music_list_%08x' % zlib.crc32(path.encode()), 'kind': 'list', 'path': path, 'title': title}


def addon_row(path, title, addon, by):
	return {'key': 'music_addon_%08x' % zlib.crc32(path.encode()), 'kind': 'addon', 'path': path, 'title': title, 'addon': addon, 'by': by}


def rows():
	"""The tab's rows. The first is always what was played last."""
	kept = _read(base('rows_music.json'), None)
	if not isinstance(kept, list):
		kept = [ready_row(kind) for kind in BEGINS]
	first = next((r for r in kept if r['kind'] == 'recent'), None) or ready_row('recent')
	return [first] + [r for r in kept if r['kind'] != 'recent'][:config.SLOTS - 1]


def save_rows(new):
	save(base('rows_music.json'), json.dumps(new, ensure_ascii=False, indent=1))


def cards_of(row):
	"""What a row's cards are: album, artist, song..., as FITS has it."""
	if row['kind'] in KINDS:
		return KINDS[row['kind']][0]
	if row['kind'] == 'genre':
		return 'album'
	kinds = {item['what'] for item in (_read(_file(row['key']), {}).get('items') or [])}
	if row['kind'] == 'list':  # a smart one can have albums or artists
		return next(iter(kinds)) if len(kinds) == 1 else 'song'
	return {'song': 'song', 'radio': 'radio'}.get(next(iter(kinds)), 'mixed') if len(kinds) == 1 else 'mixed'


def default_style(row):
	return 'round' if cards_of(row) in ('artist', 'radio') else 'songs' if row['kind'] == 'top' or row['kind'] == 'list' and cards_of(row) == 'song' else 'cover'


def for_row(row):
	"""The styles a row can have."""
	what = cards_of(row)
	return [key for key, _, _ in STYLES if FITS[key] is None or what in FITS[key]]


def style_of(row):
	return row['style'] if row.get('style') in for_row(row) else default_style(row)


def put_style(row, style):
	row.pop('style', None)
	if style != default_style(row):
		row['style'] = style


of, put = style_of, put_style  # as rowstyles.py has them


def told(some=None):
	return '.'.join('%d%s' % (FIRST + n, style_of(row)) for n, row in enumerate(some or rows()))


def _style_action(new):
	return 'Skin.SetString(%s,%s)' % (STYLES_SETTING, new)


def sync():
	"""Give the skin the rows' styles. True when they changed: it has to be loaded again."""
	if not on():
		return False
	new = told()
	if new == xbmc.getInfoLabel('Skin.String(%s)' % STYLES_SETTING):
		return False
	xbmc.executebuiltin(_style_action(new))
	return True


# --- what is in them --------------------------------------------------------------------------------------------------


ALBUM = ['title', 'artist', 'displayartist', 'year', 'genre', 'thumbnail', 'fanart', 'art', 'description', 'lastplayed', 'albumduration']
ARTIST = ['genre', 'description', 'thumbnail', 'fanart', 'art']
SONG = ['title', 'artist', 'displayartist', 'album', 'albumid', 'year', 'genre', 'duration', 'thumbnail', 'fanart', 'art', 'file']
FILE = ['title', 'artist', 'album', 'year', 'genre', 'duration', 'thumbnail', 'fanart', 'art', 'description']
DOT = '  •  '


def _file(key):
	return base('music', key + '.json')


def _dots(*parts):
	return DOT.join(str(p) for p in parts if p)


def _said(value):
	return ' / '.join(value) if isinstance(value, list) else str(value or '')


def many(n, one, more):
	return t(one) if n == 1 else t(more) % n


def long(seconds):
	minutes = round((seconds or 0) / 60)
	if minutes < 60:
		return t('%d min') % minutes if minutes else ''
	return t('%d h %d min') % divmod(minutes, 60)


def clock(seconds):
	return '%d:%02d' % divmod(int(seconds), 60) if seconds else ''


def _pictures(it, own='thumb'):
	"""(cover, wide picture): of an album, song or artist. The wide one is its artist's."""
	real = lambda url: '' if (url or '').startswith('image://Default') else url  # Kodi's own drawing for what has none
	art = {k: real(url) for k, url in (it.get('art') or {}).items()}
	it = dict(it, thumbnail=real(it.get('thumbnail')), fanart=real(it.get('fanart')))
	return art.get(own) or it.get('thumbnail') or art.get('icon') or '', next((art[k] for k in ('fanart', 'albumartist.fanart', 'artist.fanart') if art.get(k)), '') or it.get('fanart') or ''


def _songs_of(album):
	"""[(title, seconds)] of an album."""
	key = 'songs', album
	if key not in _known:
		got = rpc('AudioLibrary.GetSongs', filter={'albumid': album}, properties=['title', 'duration', 'track'], sort={'method': 'track'}).get('songs') or []
		_known[key] = [(s['title'], s.get('duration') or 0) for s in got]
	return _known[key]


def album(it, lean=False):
	"""lean: without its songs, which take a question to Kodi for each album."""
	songs, artist = [] if lean else _songs_of(it['albumid']), it.get('displayartist') or _said(it.get('artist'))
	cover, wide = _pictures(it)
	year = it.get('year') or ''
	return {'what': 'album', 'id': it['albumid'], 'title': it.get('title') or it['label'], 'sub': artist, 'year': year, 'plot': it.get('description') or '', 'cover': cover, 'wide': wide,
		'facts': _dots(artist, year, _said((it.get('genre') or [])[:2]), many(len(songs), '1 song', '%d songs') if songs else '', long(sum(s for _, s in songs))), 'songs': songs[:LINES], 'count': len(songs)}


def albums_of(id, properties):
	"""An artist's albums, the newest first. Kodi also has those of others where they are on a song: only when there is nothing else."""
	got = rpc('AudioLibrary.GetAlbums', filter={'artistid': id}, properties=properties + ['artistid'], sort={'method': 'year', 'order': 'descending'}).get('albums') or []
	return [a for a in got if id in (a.get('artistid') or [])] or got


def artist(it):
	"""One without a picture has the cover of its newest album."""
	key = 'albums', it['artistid']
	if key not in _known:
		got = albums_of(it['artistid'], ['thumbnail', 'genre'])
		_known[key] = len(got), next((one['thumbnail'] for one in got if one.get('thumbnail')), ''), list(dict.fromkeys(g for one in got for g in one.get('genre') or []))[:2]
	(many_, newest, genres), (cover, wide) = _known[key], _pictures(it)
	cover, count = cover or newest, many(many_, '1 album', '%d albums') if many_ else ''
	return {'what': 'artist', 'id': it['artistid'], 'title': it['label'], 'sub': count, 'facts': _dots(_said((it.get('genre') or genres)[:2]), count), 'plot': it.get('description') or '', 'cover': cover, 'wide': wide}


def song(it):
	by = it.get('displayartist') or _said(it.get('artist'))
	cover, wide = _pictures(it)
	return {'what': 'song', 'id': it['songid'], 'title': it.get('title') or it['label'], 'sub': by, 'facts': _dots(by, it.get('album'), it.get('year') or '', clock(it.get('duration'))),
		'time': clock(it.get('duration')), 'cover': cover, 'wide': wide, 'path': it.get('file') or '', 'album': it.get('albumid'), 'album_name': it.get('album') or '', 'seconds': it.get('duration') or 0}


def entry(it, by=''):
	"""A line of a folder: a song, a station (it has no length), or a folder in it."""
	cover, wide = _pictures(it)
	title = re.sub(r'\[/?(?:B|I|COLOR|UPPERCASE|LOWERCASE|CAPITALIZE|LIGHT)[^\]]*\]', '', it.get('title') or it['label']).strip()
	who, seconds = _said(it.get('artist')), it.get('duration') or 0
	what = 'folder' if it.get('filetype') == 'directory' else 'song' if seconds or it.get('album') else 'radio'
	return {'what': what, 'title': title, 'sub': who or (by if what != 'song' else ''), 'facts': _dots(who, it.get('album'), it.get('year') or '', _said((it.get('genre') or [])[:2]) if isinstance(it.get('genre'), list) else it.get('genre'), clock(seconds), by),
		'time': clock(seconds), 'seconds': seconds, 'plot': it.get('description') or '', 'cover': cover, 'wide': wide, 'path': it['file'], 'by': by, 'album_name': it.get('album') or ''}


def _albums(method='AudioLibrary.GetAlbums', most=MOST, **more):
	return [album(it) for it in rpc(method, properties=ALBUM, limits={'start': 0, 'end': most}, **more).get('albums') or []]


def _when(text):
	"""Kodi's 2026-12-29 21:04:11 in seconds."""
	try:
		return time.mktime(time.strptime(text, '%Y-%m-%d %H:%M:%S'))
	except (TypeError, ValueError, OverflowError):
		return 0


def recent():
	"""What was played last: Kodi's albums, by when the last of their songs was, and what played.json has."""
	found = {}
	for it in rpc('AudioLibrary.GetRecentlyPlayedAlbums', properties=ALBUM, limits={'start': 0, 'end': MOST}).get('albums') or []:
		found['album', it['albumid']] = _when(it.get('lastplayed')), it, None
	for play in _read(base('music', 'played.json'), []):
		key = (play['what'], play.get('id') or play.get('path'))
		if key in found:
			found[key] = max(play['t'], found[key][0]), found[key][1], play
		elif play['what'] == 'album':
			try:
				found[key] = play['t'], rpc('AudioLibrary.GetAlbumDetails', albumid=play['id'], properties=ALBUM)['albumdetails'], play
			except (RuntimeError, KeyError):  # no longer in the library
				continue
		else:
			found[key] = play['t'], None, play
	some = sorted(found.values(), key=lambda f: -f[0])[:MOST]
	return [album(it) if it else {k: v for k, v in play.items() if k != 't'} for _, it, play in some]


def fetch(row, old):
	"""A row's cards. old: those it has."""
	kind, order = row['kind'], lambda method, way='ascending': {'method': method, 'order': way, 'ignorearticle': True}
	if kind == 'addon':
		return [entry(it, row.get('by') or '') for it in rpc('Files.GetDirectory', directory=row['path'], media='music', properties=FILE, limits={'start': 0, 'end': MOST}).get('files') or []]
	if kind == 'list':
		return _list(row['path'])['items'][:MOST]
	if kind == 'recent':
		return recent()
	if kind == 'added':
		return _albums('AudioLibrary.GetRecentlyAddedAlbums')
	if kind == 'albums':
		return _albums(sort=order('title'))
	if kind == 'most':
		return _albums(sort=order('playcount', 'descending'), filter={'field': 'playcount', 'operator': 'greaterthan', 'value': '0'})
	if kind == 'genre':
		return _albums(filter={'genreid': row['genre']}, sort=order('year', 'descending'))
	if kind == 'random':  # others each day
		return old if old and _read(_file(row['key']), {}).get('day') == time.strftime('%j') else _albums(sort=order('random'))
	if kind == 'artists':
		return [artist(it) for it in rpc('AudioLibrary.GetArtists', albumartistsonly=True, properties=ARTIST, sort=order('artist'), limits={'start': 0, 'end': MOST}).get('artists') or []]
	if kind == 'top':
		got = rpc('AudioLibrary.GetSongs', properties=SONG, sort=order('playcount', 'descending'), filter={'field': 'playcount', 'operator': 'greaterthan', 'value': '0'}, limits={'start': 0, 'end': MOST})
		return [song(it) for it in got.get('songs') or []]
	if kind == 'genres':
		got = rpc('AudioLibrary.GetGenres', properties=['thumbnail'], sort=order('label'), limits={'start': 0, 'end': MOST}).get('genres') or []
		return [_genre(it) for it in got if it.get('label')]
	if kind == 'playlists':
		from lumen import playlists
		from lumen import liked
		some, first = playlists.every(), liked.path()
		some.sort(key=lambda one: one[1] != first)  # that one first, the others as they are
		return [it for it in (playlist(path, name) for name, path in some[:MOST]) if it]
	raise ValueError('unknown row %s' % kind)


def four(some):
	"""The covers that stand for many cards: the first four that differ. Empty with fewer than that."""
	covers = list(dict.fromkeys(it['cover'] for it in some if it.get('cover')))[:4]
	return covers if len(covers) == 4 else []


def genre_albums(id, most):
	"""([albums, the newest first], how many there are)."""
	got = rpc('AudioLibrary.GetAlbums', filter={'genreid': id}, properties=ALBUM + ['artistid'], sort={'method': 'year', 'order': 'descending'}, limits={'start': 0, 'end': most})
	return got.get('albums') or [], (got.get('limits') or {}).get('total') or 0


def _genre(it):
	"""A genre, with the covers of its newest albums."""
	key = 'genre', it['genreid']
	if key not in _known:
		got, count = genre_albums(it['genreid'], 24)
		_known[key] = [album(a, lean=True) for a in got], count
	some, count = _known[key]
	said = many(count, '1 album', '%d albums')
	return {'what': 'genre', 'id': it['genreid'], 'title': it['label'], 'sub': said, 'facts': said, **_first(some)}


def _first(some):
	"""The pictures of what is made of many cards."""
	return {'cover': next((it['cover'] for it in some if it.get('cover')), ''), 'wide': next((it['wide'] for it in some if it.get('wide')), ''), 'four': four(some)}


def _list(path):
	"""What is in a playlist (playlists.read()), read again only once it has changed."""
	from lumen import playlists
	stamp = playlists.stamp(path)
	key = 'list', path, str(stamp)
	if stamp and key in _known:
		return _known[key]
	got = playlists.read(path)
	if stamp:
		_known[key] = got
	return got


def list_facts(got):
	"""How much is in it: 22 songs, 1 h 15 min."""
	kind, one, more = {'songs': ('song', '1 song', '%d songs'), 'albums': ('album', '1 album', '%d albums'), 'artists': ('artist', '1 artist', '%d artists')}[got['kind']]
	seconds = sum(it.get('seconds') or 0 for it in got['items']) if kind == 'song' and got['total'] == len(got['items']) else 0
	return many(got['total'], one, more), long(seconds)


def playlist(path, name):
	"""None: there is nothing in it."""
	try:
		got = _list(path)
	except (OSError, RuntimeError) as e:  # a list Kodi can't read
		log('%s: %s' % (path, e), xbmc.LOGWARNING)
		return None
	if not got['items']:
		return None
	from lumen import liked
	count, length = list_facts(got)
	own = {'title': t(liked.NAMES[0]) if name in liked.NAMES else name, 'cover': liked.COVER, 'wide': '', 'four': []} if liked.is_it(path) else {}
	return {'what': 'playlist', 'title': name, 'sub': count, 'facts': _dots(t('Smart playlist') if got['smart'] else t('Playlist'), count, length), 'path': path, **_first(got['items']), **own}


# --- pictures ---------------------------------------------------------------------------------------------------------


ART_VERSION = 1
SMALL = 64  # a cover is looked at this wide
GREY = 'FF3A3A42'  # without a cover


def _bytes(url):
	"""A picture as Kodi keeps it: that of a file on a share or the web is read once."""
	f = xbmcvfs.File(url if url.startswith('image://') else 'image://%s/' % quote(url, safe=''))
	try:
		return bytes(f.readBytes())
	finally:
		f.close()


def _shrunk(data, wide):
	"""(width, height, [r, g, b, ...]) of a picture, about that wide."""
	from lumen import blur, jpegthumb
	pil = blur.pillow()
	if pil:
		import io
		img = pil.Image.open(io.BytesIO(data))
		img.draft('RGB', (wide * 2, wide * 2))
		img = img.convert('RGB')
		img = img.resize((wide, max(1, round(img.height * wide / img.width))), pil.Image.BOX)
		return img.width, img.height, list(img.tobytes())
	w, h, px = jpegthumb.quarters(data)
	step = max(1, w // wide)
	if step == 1:
		return w, h, px
	nw, nh, out = w // step, h // step, []
	for y in range(nh):
		lines = [px[3 * w * (y * step + k):3 * w * (y * step + k + 1)] for k in {0, step // 2}]  # two of its lines will do: what comes of it is blurred
		for x in range(nw):
			for c in range(3):
				out.append(sum(sum(line[3 * x * step + c:3 * (x + 1) * step + c:3]) for line in lines) // (step * len(lines)))
	return nw, nh, out


TILE = 240  # the most a cover takes of a picture of four


def _square(data):
	"""(width, its pixels as bytes) of a cover, cut to a square."""
	from lumen import blur, jpegthumb
	pil = blur.pillow()
	if pil:
		import io
		img = pil.Image.open(io.BytesIO(data))
		img.draft('RGB', (TILE, TILE))
		img = img.convert('RGB')
		side = min(img.size)
		x, y = (img.width - side) // 2, (img.height - side) // 2
		side = min(side, TILE)
		return side, img.crop((x, y, img.width - x, img.height - y)).resize((side, side), pil.Image.LANCZOS).tobytes()
	w, h, px = jpegthumb.quarters(data)
	side = min(w, h)
	x, y = (w - side) // 2, (h - side) // 2
	return side, b''.join(bytes(px[3 * (w * k + x):3 * (w * k + x + side)]) for k in range(y, y + side))


def _sized(px, w, side):
	"""A square picture of another size: each point between the two nearest, first across, then down."""
	if w == side:
		return px
	at = [min(w - 1, max(0, (k + .5) * w / side - .5)) for k in range(side)]
	near = [(int(a), min(w - 1, int(a) + 1), int((a - int(a)) * 256)) for a in at]
	across = [(3 * a + c, 3 * b + c, f) for a, b, f in near for c in range(3)]
	lines = {}

	def line(y):
		if y not in lines:
			row = px[3 * w * y:3 * w * (y + 1)]
			lines[y] = [(row[a] * (256 - f) + row[b] * f) >> 8 for a, b, f in across]
		return lines[y]
	return b''.join(bytes((u * (256 - f) + v * f) >> 8 for u, v in zip(line(a), line(b))) for a, b, f in near)


def _png(width, rows):
	import struct
	chunk = lambda kind, body: struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xFFFFFFFF)
	return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, len(rows), 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b''.join(b'\0' + row for row in rows), 6)) + chunk(b'IEND', b''))


def _colour(px):
	"""The colour a record's spine has: its cover's, neither too dark nor too light to read white on it."""
	n = len(px) // 3
	r, g, b = (sum(px[c::3]) / n for c in range(3))
	mid = (r + g + b) / 3
	r, g, b = (mid + (v - mid) * 1.5 for v in (r, g, b))
	light = max(.3 * r + .59 * g + .11 * b, 1)
	k = 1 if 45 <= light <= 105 else (45 if light < 45 else 105) / light
	return 'FF' + ''.join('%02X' % max(0, min(255, round(v * k))) for v in (r, g, b))


def _backdrop(size):
	"""The middle of a cover, as wide as the screen's picture, softened."""
	from lumen import softpng
	w, h, px = size
	tall = max(1, min(h, round(w * 9 / 16)))
	top = (h - tall) // 2
	cut = [v * 7 // 10 for v in px[3 * w * top:3 * w * (top + tall)]]
	return softpng.png(w, tall, softpng.soften(w, tall, cut, 5))


def _glass(size, blurred):
	"""The slice of it behind the top bar (bar.py), at a quarter of a picture 300 or so wide. blurred: it is already."""
	from lumen import bar, softpng
	w, h, px = size
	tall = max(1, min(h, round(w * 9 / 16)))
	px, h = px[3 * w * ((h - tall) // 2):3 * w * ((h - tall) // 2 + tall)], tall
	x0, y0, x1, y1 = bar._slice(4 * w, 4 * h)
	low = max(0, min(h, int(y1 + bar.MARGIN) // 4 + 1))
	left, right = max(0, int(x0 - bar.MARGIN) // 4), min(w, int(x1 + bar.MARGIN) // 4 + 1)
	part = [int(v * bar.DARKEN * (.7 if blurred else 1)) for y in range(low) for v in px[3 * (y * w + left):3 * (y * w + right)]]
	crop = (max(0, round(x0) - 4 * left), max(0, round(y0)), min(4 * (right - left), round(x1) - 4 * left), min(4 * low, round(y1)))
	return softpng.png(right - left, low, softpng.soften(right - left, low, part, 5 if blurred else bar.SOFTEN), crop=crop)


class Artwork:
	"""What is made of the pictures, once for each."""

	def __init__(self):
		from lumen import bar
		self.folder, self.lite = base('music', 'art'), config.lite()
		self.index = _read(os.path.join(self.folder, 'index.json'), {})
		self.mark = '%d_%d' % (ART_VERSION, bar.pill()[2])
		if self.index.get('mark') != self.mark:
			self.index = {'mark': self.mark}
		self.changed = False

	def whole(self, it, make):
		"""A card with the picture it is shown with: four covers as one, when it has four. Until that is made, the first of them."""
		some = it.get('four')
		if not some:
			return it
		key = 'm%08x' % zlib.crc32('|'.join(some).encode())
		if make and key not in self.index:
			self.changed = True
			try:
				self.index[key] = self._four(some, key)
			except Exception as e:
				log('%s: %s' % (it['title'], e), xbmc.LOGDEBUG)
				self.index[key] = False
		return dict(it, cover=self.index.get(key) or it['cover'])

	def _four(self, some, key):
		os.makedirs(self.folder, exist_ok=True)
		tiles = [_square(_bytes(url)) for url in some]
		side = max(80, min(TILE, max(w for w, _ in tiles)))
		tiles = [_sized(px, w, side) for w, px in tiles]
		rows = [tiles[k][3 * side * y:3 * side * (y + 1)] + tiles[k + 1][3 * side * y:3 * side * (y + 1)] for k in (0, 2) for y in range(side)]
		path = os.path.join(self.folder, '%s_four_%s.png' % (key, self.mark))
		save(path, _png(2 * side, rows))
		step = max(1, 2 * side // SMALL)  # what is behind it is made of it here, as its file could not be read without Pillow
		small = [row[3 * x + c] for row in rows[step // 2::step] for x in range(step // 2, 2 * side, step) for c in range(3)]
		wide = len(range(step // 2, 2 * side, step))
		self.index['c%08x' % zlib.crc32(path.encode())] = self._from((wide, len(small) // 3 // wide, small), 'c%08x' % zlib.crc32(path.encode()), 'cover')
		return path

	def of(self, item, make):
		"""{'back', 'bar', 'colour'} of a card's pictures; make: also those that aren't there yet, which takes a while."""
		cover, wide = item.get('cover') or '', item.get('wide') or ''
		out = {}
		for url, name in ((cover, 'cover'), (wide, 'wide')):
			if not url:
				continue
			key = '%s%08x' % (name[0], zlib.crc32(url.encode()))
			if make and (key not in self.index or (not self.lite and self.index[key] is not False and 'bar' not in self.index[key])):
				self.changed = True
				try:
					self.index[key] = self._make(url, key, name)
				except Exception as e:  # no such picture, or one Lumen can't read: the page does without
					log('%s: %s' % (url, e), xbmc.LOGDEBUG)
					self.index[key] = False
			out.update({k: v for k, v in (self.index.get(key) or {}).items() if k != 'bar' or v})
		return out

	def _make(self, url, key, name):
		os.makedirs(self.folder, exist_ok=True)
		from lumen import liked
		data = _bytes(liked.GROUND if url == liked.COVER else url)
		if not data:
			raise ValueError('empty')
		return self._from(_shrunk(data, SMALL if name == 'cover' else 80), key, name)

	def _from(self, small, key, name):
		made = {}

		def keep(what, picture):
			path = os.path.join(self.folder, '%s_%s_%s.png' % (key, what, self.mark))
			save(path, picture)
			made[what] = path
		if name == 'cover':
			made['colour'] = _colour(small[2])
			keep('back', _backdrop(small))
		if not self.lite:
			keep('bar', _glass(small, name == 'cover'))
		return made

	def close(self, used=None):
		if self.changed:
			os.makedirs(self.folder, exist_ok=True)
			save(os.path.join(self.folder, 'index.json'), self.index)


def sweep():
	"""Once a day: the pictures of what is in no row any more go, once they are old."""
	folder, index = base('music', 'art'), _read(base('music', 'art', 'index.json'), {})
	art, some = Artwork(), [it for row in rows() for it in _read(_file(row['key']), {}).get('items') or []]
	used = {'%s%08x' % (n, zlib.crc32(url.encode())) for it in some for n, url in (('c', it.get('cover') or ''), ('c', art.whole(it, False).get('cover') or ''), ('w', it.get('wide') or ''), ('m', '|'.join(it.get('four') or ()))) if url}
	mark, before = index.get('mark') or '', time.time() - 30 * 86400
	for f in os.scandir(folder) if os.path.isdir(folder) else ():
		if f.name.endswith('.png') and f.stat().st_mtime < before and not (f.name.split('_')[0] in used and f.name.endswith(mark + '.png')):
			index.pop(f.name.split('_')[0], None)
			os.remove(f.path)
	if index:
		save(os.path.join(folder, 'index.json'), index)
	keep = {row['key'] + '.json' for row in rows()} | {'played.json', 'known.json', 'every.json', 'liked.json'}
	for f in os.scandir(base('music')) if os.path.isdir(base('music')) else ():
		if f.is_file() and f.name not in keep:
			os.remove(f.path)


# --- to the skin ------------------------------------------------------------------------------------------------------


_lock = threading.Lock()
ICONS = {'album': 'DefaultMusicAlbums.png', 'artist': 'DefaultMusicArtists.png', 'genre': 'DefaultMusicGenres.png', 'playlist': 'DefaultMusicPlaylists.png', 'folder': 'DefaultFolder.png',
	'song': 'DefaultMusicSongs.png', 'all': 'DefaultMusicAlbums.png', 'radio': 'DefaultAddonMusic.png'}  # for what has no picture


def card(it, n, row, style, art):
	"""A card's properties. fanart: behind the page, its artist's picture or the cover, blurred, which then is also there as it is (crisp)."""
	it = art.whole(it, False)
	got = art.of(it, False)
	wide = it.get('wide') or ''
	props = {'dbtype': 'music', 'what': it['what'], 'n': str(n), 'whose': it.get('sub'), 'facts': it.get('facts'), 'plot': wrap.lines(it.get('plot') or ''), 'cover': it.get('cover'),
		'icon': '' if it.get('cover') else ICONS[it.get('of', 'album').rstrip('s')] if it['what'] == 'all' else ICONS[it['what']], 'fanart': wide or got.get('back'), 'crisp': '' if wide else it.get('cover'), 'bar': got.get('bar'), 'time': it.get('time'),
		'colour': got.get('colour') or GREY, 'year': it.get('year')}
	if style == 'rank':
		props['rank'] = n + 1
	if style == 'tracks':
		songs = it.get('songs') or []
		room = LINES if it.get('count', 0) <= LINES else LINES - 1
		props['songs'] = '[CR]'.join('%d   %s' % (k + 1, wrap.lines(title, 270, 'L_Small', 1)) for k, (title, _) in enumerate(songs[:room])) + (
			'[CR]' + t('+ %d more') % (it['count'] - room) if it.get('count', 0) > room else '')
		props['times'] = '[CR]'.join(clock(s) for _, s in songs[:room])
	if it['what'] == 'song':
		from lumen import liked
		props['liked'] = '1' if liked.has(it.get('path')) else ''
	return {k: str(v) for k, v in props.items() if v not in (None, '')}


def _stamp(path):
	try:
		st = os.stat(path)
		return [st.st_mtime_ns, st.st_size]
	except OSError:
		return 0


def _address(row, n, label, props):
	"""An entry's path (rowfiles.still): one that stays the same as the row changes, as Kodi finds the selected card again by it."""
	return '/%s,%s,%08x%s' % (row['key'], props['what'], zlib.crc32((label + props.get('whose', '')).encode()), '' if row['kind'] == 'recent' else ',%d' % n)


def publish():
	"""Write what changed in the rows and show it on Home. Cheap when nothing did."""
	if not config.lumen_skin():
		return
	with _lock:
		_publish()


def _publish():
	from lumen import allmusic, liked
	folder = base('rows_music')
	os.makedirs(os.path.join(folder, rowfiles.NONE), exist_ok=True)
	state, made, art = _read(os.path.join(folder, 'state.json'), {}), {}, Artwork()
	before, some, limit = state.get('rows') or {}, rows(), min(config.row_limit() or MOST, MOST)
	home = xbmcgui.Window(10000)
	from lumen import lang
	basis = [VERSION, allmusic.on(), limit, lang.signature(), list(config.gui_font()), _stamp(os.path.join(art.folder, 'index.json')), liked.mark()]
	for row in some:
		style, old = style_of(row), before.get(row['key'])
		sign = json.dumps(basis + [style, _stamp(_file(row['key']))])
		if old and old['sign'] == sign and (not old['row'] or os.path.exists(os.path.join(folder, old['row'] + '.m3u8'))):
			made[row['key']] = old
			continue
		kept = _read(_file(row['key']), {})
		items = (kept.get('items') or [])[:10 if style == 'rank' else limit]
		lines = [(it['title'], card(it, n, row, style, art)) for n, it in enumerate(items)]
		more = items and allmusic.card(row, kept.get('total'))
		if more:
			lines.append((more['title'], card(more, allmusic.PLACE, row, 'cover', art)))
		text = zlib.crc32(json.dumps(lines).encode())
		if not items:
			made[row['key']] = {'sign': sign, 'path': '', 'row': ''}
		elif old and old.get('text') == text and old['row'] and os.path.exists(os.path.join(folder, old['row'] + '.m3u8')):
			made[row['key']] = dict(old, sign=sign)
		else:
			name = rowfiles.row_name(row['key'], '%x' % int(time.time() * 1000))
			save(os.path.join(folder, name + '.m3u8'), ''.join(['#EXTM3U\n'] + [
				rowfiles.entry(label, _address(row, n, label, props), dict(props, row=name)) for n, (label, props) in enumerate(lines)] + [rowfiles.HIDDEN] * (2 - len(lines))))
			made[row['key']] = {'sign': sign, 'text': text, 'path': FOLDER + name + '.m3u8', 'row': name}
	full = [n for n, row in enumerate(some) if made[row['key']]['path']]
	out = ['#EXTM3U\n']
	for n in range(max(2, len(some))):
		props = {}
		if n < len(some):
			row = some[n]
			props.update((k, made[row['key']][k]) for k in ('path', 'row') if made[row['key']][k])
			if row.get('by'):
				props['by'] = row['by']
			if any(k > n for k in full):
				props['after'] = '1'
		if full and n == full[0]:
			props['hero'] = '1'
		if not full and not n:
			props['none'] = '1'
		out.append(rowfiles.entry(t(some[n]['title']) if n < len(some) else '-', '/music%d' % n, props))
	text = ''.join(out)
	try:
		with open(os.path.join(folder, 'index.m3u8'), encoding='utf-8') as f:
			same = f.read() == text
	except OSError:
		same = False
	if not same or home.getProperty(PROPERTY) not in ('', state.get('index')):
		name = 'index.%x.m3u8' % int(time.time() * 1000)
		save(os.path.join(folder, name), text)
		save(os.path.join(folder, 'index.m3u8'), text)
		state['index'] = FOLDER + name
		home.setProperty(PROPERTY, state['index'])
		if home.getProperty(PROPERTY + '.full') not in ('', str(full)):  # a row came or went: those below it move
			from lumen import relight
			relight.rows(full, max(2, len(some)))
		home.setProperty(PROPERTY + '.full', str(full))
	state['rows'] = made
	save(os.path.join(folder, 'state.json'), state)
	keep = {m['row'] + '.m3u8' for some_ in (made, before) for m in some_.values()} | {os.path.basename(state.get('index') or ''), 'index.m3u8', 'state.json'}
	for f in os.scandir(folder):
		if f.is_file() and f.name not in keep and time.time() - f.stat().st_mtime > rowfiles.KEEP:
			os.remove(f.path)


# --- the service's part -----------------------------------------------------------------------------------------------


class Keeper:
	"""Keeps the rows as they should be, in a thread that is there only while the tab is."""
	SETTLE = 4  # seconds after the library said that something changed

	def __init__(self, pause):
		self.pause, self.todo, self.lock, self.thread, self.at, self.behind = pause, {}, threading.Lock(), None, {}, True

	def due(self, what, wait=0):
		"""what: a kind of row, a row's key, library (all of Kodi's), or all."""
		with self.lock:
			when = time.time() + wait
			self.todo[what] = when if what in ('library', 'recent') else min(when, self.todo.get(what, when))
		self.begin()

	def begin(self):
		if on() and not (self.thread and self.thread.is_alive()):
			self.thread = threading.Thread(target=self._run, name='lumen-music', daemon=True)
			self.thread.start()

	def told(self, method):
		"""AudioLibrary.*: Kodi says so for every song of a scan."""
		if method.endswith(('OnScanFinished', 'OnCleanFinished', 'OnUpdate', 'OnRemove')):
			_known.clear()
			self.due('library', self.SETTLE)

	def _run(self):
		from lumen import allmusic
		self.at = _read(base('music', 'checked.json'), {}) if not self.at else self.at
		publish()
		while on():
			now, every = time.time(), config.lists_every()
			with self.lock:
				ready = {w for w, at in self.todo.items() if at <= now and not (w == 'recent' and (config.in_front(10000) or xbmc.getCondVisibility('Window.IsActive(1180)')) and not xbmc.getCondVisibility('System.IdleTime(20)'))}
				for w in ready:
					del self.todo[w]
			some = [row for row in rows() if ready & {'all', row['key'], row['kind']} or ('library' in ready and row['kind'] not in PLAIN) or now - self.at.get(row['key'], 0) > every]
			if some:
				try:
					self.refresh(some)
				except Exception as e:
					log('rows: %s' % e, xbmc.LOGWARNING)
			if (self.behind or 'library' in ready) and allmusic.on():
				self.behind = False
				try:
					allmusic.keep(self.pause)
				except Exception as e:
					log('everything: %s' % e, xbmc.LOGWARNING)
			if self.pause(1):
				return

	def refresh(self, some):
		changed = False
		for row in some:
			self.at[row['key']] = time.time()
			try:
				changed = store(row) or changed
			except Exception as e:  # an add-on that doesn't answer: the row keeps what it has
				log('%s: %s' % (row['key'], e), xbmc.LOGWARNING)
		if changed:
			publish()
		art = Artwork()
		for row in some:
			for it in _read(_file(row['key']), {}).get('items') or []:
				if self.pause(0.01):
					return art.close()
				art.of(art.whole(it, True), True)
		if art.changed:
			art.close()
			publish()


def store(row):
	"""Fetch a row and keep it: whether it changed."""
	began, old = time.time(), _read(_file(row['key']), {})
	items = fetch(row, old.get('items'))
	from lumen import allmusic
	new = {'items': json.loads(json.dumps(items)), 'day': time.strftime('%j'), 'total': allmusic.total(row)}
	if new == old:
		return False
	os.makedirs(base('music'), exist_ok=True)
	save(_file(row['key']), new)
	log('%s: %d in %.1f s' % (row['key'], len(items), time.time() - began))
	return True


keeper = None  # the service's


def wake(what, wait=0):
	"""Have rows fetched again, in the service; elsewhere they are at once."""
	if keeper:
		return keeper.due(what, wait)
	for row in rows():
		if what in ('all', row['key'], row['kind']):
			try:
				store(row)
			except Exception as e:
				log('%s: %s' % (row['key'], e), xbmc.LOGWARNING)
	publish()


_queued = {}  # {path: card} of what Lumen put in the queue


def queued(path):
	"""What Lumen knows of a song it put in the queue itself, whose file says little (an add-on's)."""
	return _queued.get(path)


def started(player):
	"""The player began something. Music: it goes to Recently played."""
	if not player.isPlayingAudio():
		return
	path = xbmc.getInfoLabel('Player.FilenameAndPath')
	known = _queued.get(path) or _queued.get(xbmc.getInfoLabel('MusicPlayer.Title'))
	home, now = xbmcgui.Window(10000), known['path'] if known else path
	home.setProperty(PLAYING, now)
	if home.getProperty('lumen.np.song') != now:  # the player's cover goes back to the line of the song it came from only while that plays (tools/build_now_playing.py)
		home.clearProperty('lumen.np.returns')
	home.clearProperty(AWAITED)
	it = rpc('Player.GetItem', playerid=0, properties=['title', 'artist', 'album', 'albumid', 'duration', 'thumbnail', 'fanart', 'art']).get('item') or {}
	if (it.get('albumid') or 0) > 0:
		note({'what': 'album', 'id': it['albumid']})
	else:
		if known or path.startswith('plugin://'):
			note(known or dict(entry(dict(it, file=path, label=it.get('label') or it.get('title') or path)), by=_addon_name(path)))


def _addon_name(path):
	return xbmc.getInfoLabel('System.AddonTitle(%s)' % path.split('/')[2]) if path.startswith('plugin://') else ''


def note(it):
	key = lambda p: (p['what'], p.get('id') or p.get('path'))
	path = base('music', 'played.json')
	os.makedirs(base('music'), exist_ok=True)
	save(path, [dict(it, t=int(time.time()))] + [p for p in _read(path, []) if key(p) != key(it)][:PLAYED - 1])
	wake('recent', 3)  # not while the player opens: Home, on its way out, would come back without its place


# --- a press on a card ------------------------------------------------------------------------------------------------


def press(params):
	"""action=music: row (a card's property) and n, its place; do: menu for a long press; player: the menu of what plays; add_addon, add_folder: the empty page's buttons; tab: the setting."""
	do = params.get('do')
	if do == 'player':
		return player_menu()
	if do == 'tab':
		return switch() and None
	if do and do.startswith('page_'):
		from lumen import records
		return records.press(do)
	if do == 'add_folder':
		return add_folder()
	if do == 'add_addon':
		row = pick_addon()
		if callable(row):
			return row()
		if row:
			save_rows(rows() + [row])
			wake(row['key'])
			xbmc.sleep(300)
			if sync():
				reload_skin()
		return None
	from lumen import allmusic, records
	key, row = (params.get('row') or '').rpartition('.')[0], None
	if key.startswith('page.'):  # of an album's or artist's page
		items = records.cards(params['row'])
	else:
		row = next((r for r in rows() if r['key'] == key), None)
		items = _read(_file(key), {}).get('items') or [] if row else []
	if not (params.get('n') or '').isdigit():
		return None
	n = int(params['n'])
	spot = records.spot_of(row, params)
	if row and n == allmusic.PLACE:
		more = allmusic.card(row, _read(_file(key), {}).get('total'))
		return page(more, spot) if more else None
	if key.startswith('find.'):  # of the search page
		from lumen import findmusic
		row, items, n = findmusic.pressed(key, n)
	if n >= len(items):
		return None
	spot = records.spot_of(row, params)
	seen = records.origin(row if not key.startswith('find.') else None, params, spot, items[n].get('cover') or '')
	of = records.whole(params.get('row') or '')
	if do == 'menu':
		from lumen import musicmenu
		return menu(items, n, spot, of, musicmenu.place(row if not key.startswith('find.') else None, params), seen)
	return act(items, n, spot, of, seen)


def _where(it):
	"""The folder of Kodi's that a card opens."""
	return {'album': 'musicdb://albums/%s/', 'artist': 'musicdb://artists/%s/', 'genre': 'musicdb://genres/%s/'}[it['what']] % it['id'] if 'id' in it and it['what'] != 'song' else it['path']


def opens(path):
	xbmc.executebuiltin('ActivateWindow(Music,"%s",return)' % path.replace('"', '%22'))


def _plays(it):
	return bool(it.get('path')) and xbmc.getCondVisibility('Player.HasAudio') and xbmcgui.Window(10000).getProperty(PLAYING) == it['path']


def act(items, n, spot='', of='', seen=None):
	from lumen import records
	it = items[n]
	if it['what'] in ('song', 'radio'):
		if records.on() and _plays(it):
			records.to_player(seen)
		else:
			foreground(lambda: queue(items, n, of), seen)
	else:
		page(it, spot)


def foreground(start, seen=None):
	"""Play something, and show the player once its first song has begun: Kodi leaves that window again while nothing plays, and a song that was
	playing would be seen there for a moment. Not when it takes too long, when something else was pressed, or in another window by then. seen: where its picture is (records.py origin())."""
	from lumen import nowplaying, records
	if not records.on():
		return start()
	home, mark = xbmcgui.Window(10000), os.urandom(4).hex()
	there = lambda: (xbmcgui.getCurrentWindowId(), records.seen())
	home.setProperty(AWAITED, mark)
	began, here = time.monotonic(), there()
	if not xbmc.getCondVisibility('Player.HasAudio'):  # what shows what plays waits until one comes back
		home.setProperty('lumen.mus.starts', '1')
	try:
		_foreground(start, seen, home, mark, began, here, there)
	finally:
		home.clearProperty('lumen.mus.starts')


def _foreground(start, seen, home, mark, began, here, there):
	from lumen import nowplaying, records
	start()
	while home.getProperty(AWAITED) == mark:
		if time.monotonic() - began > LONGEST or there() != here:
			return home.clearProperty(AWAITED)
		xbmc.sleep(20)
	if nowplaying.screen:
		nowplaying.screen.tell('ready')
	# a song pressed while the one before was still opening: that one began, and this one comes in its place
	if not home.getProperty(AWAITED) and there() == here and records._until('Player.HasAudio', 3):
		records.to_player(seen)


def page(it, spot='', other=False, was=('', False)):
	"""Open an album, an artist, a folder that is an album on Lumen's page; what has none in Kodi's list."""
	from lumen import records
	if records.on() and it['what'] in ('album', 'artist') and it.get('id'):
		try:
			if records.show('%s.%d' % (it['what'], it['id']), spot, other=other, was=was):
				return
		except (RuntimeError, KeyError) as e:  # no longer in the library
			log('%s %s: %s' % (it['what'], it['id'], e), xbmc.LOGWARNING)
	elif records.many_on() and (it['what'] == 'playlist' or it['what'] == 'genre' and it.get('id')):
		try:
			if records.show('genre.%d' % it['id'] if it['what'] == 'genre' else records.folder_key(it, 'list'), spot):
				return
		except (OSError, RuntimeError, KeyError) as e:  # it is gone
			log('%s: %s' % (it['title'], e), xbmc.LOGWARNING)
	elif it['what'] == 'all':
		if it.get('key'):
			records.show(it['key'], spot)
			return
		return records.away(it['path'])
	elif records.on() and it['what'] == 'folder':
		found, key = None, records.folder_key(it)
		xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
		try:
			found = records.make(key)
		except RuntimeError as e:
			log('%s: %s' % (it['path'], e), xbmc.LOGWARNING)
		finally:
			xbmc.executebuiltin('Dialog.Close(busydialognocancel)', True)
		if found and records.show(key, spot, found):
			return
	opens(_where(it))


def _item(it):
	"""A card as Kodi's Player.Open and Playlist.Add take it."""
	if it['what'] in ('album', 'artist', 'genre', 'song') and it.get('id'):
		return {it['what'] + 'id': it['id']}
	return {'directory': it['path'], 'media': 'music'} if it['what'] == 'folder' else {'file': it['path']}


def _listitem(it):
	out = xbmcgui.ListItem(it['title'], path=it['path'], offscreen=True)
	out.setArt({k: v for k, v in (('thumb', it.get('cover')), ('fanart', it.get('wide'))) if v})
	tag = out.getMusicInfoTag()
	tag.setMediaType('song')
	tag.setTitle(it['title'])
	if it.get('sub'):
		tag.setArtist(it['sub'])
	if it.get('seconds'):
		tag.setDuration(int(it['seconds']))
	out.setProperty('IsPlayable', 'true')
	return out


def _from(key):
	"""What is played now comes from this page of Lumen's, or from none ('')."""
	home = xbmcgui.Window(10000)
	home.setProperty(FROM_AT, '%d' % time.time())
	home.setProperty(FROM, key)


def emptied():
	"""The queue was cleared: by something else than Lumen, when it didn't say so just before. What plays then isn't of a page."""
	home = xbmcgui.Window(10000)
	if home.getProperty(FROM) and time.time() - int(home.getProperty(FROM_AT) or 0) > 5:
		home.clearProperty(FROM)


def page_key(it):
	from lumen import records
	if it['what'] in ('album', 'artist', 'genre') and it.get('id'):
		return '%s.%d' % (it['what'], it['id'])
	return records.folder_key(it, 'list') if it['what'] == 'playlist' else ''


def queue(items, n, of=''):
	"""Play a song, and after it the rest of its row; a station by itself. of: the page it is the queue of."""
	_from(of)
	it = items[n]
	some = [i for i in items if i['what'] == 'song'] if it['what'] == 'song' else [it]
	first = some.index(it)
	if all(i.get('id') for i in some):
		rpc('Playlist.Clear', playlistid=0)
		rpc('Playlist.Add', playlistid=0, item=[{'songid': i['id']} for i in some])
		rpc('Player.Open', item={'playlistid': 0, 'position': first}, options={'shuffled': False})
		return
	_queued.clear()
	_queued.update({i['path']: i for i in some if not i.get('id')})
	_queued.update({i['title']: i for i in some if not i.get('id')})
	playlist = xbmc.PlayList(xbmc.PLAYLIST_MUSIC)
	playlist.clear()
	for i in some:
		playlist.add(i['path'], _listitem(i))
	xbmc.Player().play(playlist, startpos=first)


def play_all(songs, mixed=False, of=''):
	songs = list(songs)
	if mixed:
		random.shuffle(songs)
	queue(songs, 0, of)


def play_next(it):
	"""Right after what plays now: a song, or all those of an album, an artist or a playlist."""
	playlist = xbmc.PlayList(xbmc.PLAYLIST_MUSIC)
	at = playlist.getposition()
	if not xbmc.getCondVisibility('Player.HasAudio') or at < 0:
		return play(it)
	for n, one in enumerate(songs_of(it), at + 1):
		if one.get('id'):
			rpc('Playlist.Insert', playlistid=0, position=n, item=_item(one))
		else:
			_queued.update({one['path']: one, one['title']: one})
			playlist.add(one['path'], _listitem(one), n)
	xbmcgui.Dialog().notification('Lumen', t('It plays next'), xbmcgui.NOTIFICATION_INFO, 2000, False)


def songs_of(it):
	"""The songs of a card that Lumen puts in the queue, or in a playlist, itself."""
	if it['what'] == 'song':
		return [it]
	if it['what'] == 'queue':  # nowplaying.py
		return it['songs']()
	if it['what'] == 'album':
		got = rpc('AudioLibrary.GetSongs', filter={'albumid': it['id']}, properties=SONG + ['track', 'disc']).get('songs') or []
		return [song(s) for s in sorted(got, key=lambda s: (s.get('disc') or 0, s.get('track') or 0))]
	if it['what'] == 'artist':  # of a smart playlist of artists, which Kodi 22 doesn't play
		return [song(s) for s in rpc('AudioLibrary.GetSongs', filter={'artistid': it['id']}, properties=SONG).get('songs') or []]
	got = _list(it['path'])
	return got['items'] if got['kind'] == 'songs' else [s for one in got['items'] if one['what'] in ('album', 'artist') for s in songs_of(one)]


def play(it, shuffled=False):
	if it['what'] == 'playlist':
		some = songs_of(it)
		if some:
			return play_all(some, shuffled, page_key(it))
	if it['what'] in ('song', 'radio') and not it.get('id'):
		return queue([it], 0)
	_from(page_key(it))
	rpc('Player.Open', item=_item(it), options={'shuffled': shuffled})


def enqueue(it):
	playing = xbmc.getCondVisibility('Player.HasAudio')
	if not playing:
		return play(it)
	for one in songs_of(it) or [it] if it['what'] == 'playlist' else [it]:
		if one['what'] in ('song', 'radio') and not one.get('id'):
			_queued.update({one['path']: one, one['title']: one})
			xbmc.PlayList(xbmc.PLAYLIST_MUSIC).add(one['path'], _listitem(one))
		else:
			rpc('Playlist.Add', playlistid=0, item=_item(one))
	xbmcgui.Dialog().notification('Lumen', t('Added to the queue'), xbmcgui.NOTIFICATION_INFO, 2000, False)


def add_to(it):
	"""For its menu: the playlists it can be put in, at their end, a new one first. (title, rows), as musicmenu.py has them. Not the liked songs: that is what the heart is for."""
	from lumen import liked, playlists
	return t('Save the queue') if it['what'] == 'queue' else t('Add to a playlist'), [(t('New playlist'), 'list_add', 0, lambda: _add(it, None, None))] + [
		(name, 'playlist', 1, lambda name=name, path=path: _add(it, name, path)) for name, path in playlists.every(change=True) if not liked.is_it(path)]


def like_row(it, group=1):
	"""For the menu of a song."""
	from lumen import liked
	return (t('Take out of Liked songs'), 'unlike', group, lambda: liked.toggle(it)) if liked.has(it['path']) else (t('Like'), 'like', group, lambda: liked.toggle(it))


def _add(it, name, path):
	from lumen import playlists, records
	dialog = xbmcgui.Dialog()
	name = name or dialog.input(t('New playlist'), defaultt=it['title'] if it['what'] in ('album', 'queue') else '').strip()
	if not name:
		return
	some = songs_of(it)
	try:
		if path:
			playlists.add(path, some)
		else:
			playlists.create(name, some)
	except OSError as e:
		log('%s: %s' % (name, e), xbmc.LOGWARNING)
		return dialog.notification('Lumen', t('Kodi could not write the playlist'), xbmcgui.NOTIFICATION_ERROR, 4000, False)
	lists_changed()
	if path:
		records.changed(path)
	dialog.notification('Lumen', t('Added to %s') % name, xbmcgui.NOTIFICATION_INFO, 2000, False)


def lists_changed():
	"""A playlist isn't as it was: the rows that show it."""
	wake('playlists')
	wake('list')


def menu(items, n, spot='', of='', where=None, seen=None):
	"""A long press on a card or a song. where: it is on the screen (musicmenu.place()); seen: its picture (records.py origin())."""
	from lumen import liked, musicmenu, records
	it, what = items[n], items[n]['what']
	if what == 'all':
		return page(it, spot)
	some, playing = [], xbmc.getCondVisibility('Player.HasAudio')
	if what in ('song', 'radio'):
		some.append((t('Play'), 'play', 0, lambda: foreground(lambda: queue(items, n, of), seen)))
	else:
		some += [(t('Play'), 'play', 0, lambda: foreground(lambda: play(it), seen)), (t('Shuffle'), 'shuffle', 0, lambda: foreground(lambda: play(it, True), seen))]
	if what == 'song' and len(items) > 1:
		some.append((t('Play only this one'), 'note', 0, lambda: foreground(lambda: play(it), seen)))
	if playing and (what in ('song', 'playlist') or what in ('album', 'artist') and it.get('id')):
		some.append((t('Play next'), 'next', 1, lambda: play_next(it)))
	if what != 'radio':
		some.append((t('Add to the queue'), 'list_add', 1, lambda: enqueue(it)))
	if what == 'song' and it.get('path') and liked.on():
		some.append(like_row(it))
	if what == 'song' and it.get('path') or what == 'album' and it.get('id'):
		some.append((t('Add to a playlist'), 'playlist', 1, musicmenu.More(lambda: add_to(it))))
	here = records.seen()  # the page that is there: it isn't offered
	if what not in ('song', 'radio'):
		some.append((t({'album': 'Open the album', 'artist': 'Go to the artist'}.get(what, 'Open')), {'album': 'disc', 'artist': 'person', 'playlist': 'playlist', 'genre': 'collection'}.get(what, 'folder'), 2, lambda: page(it, spot)))
	if what == 'song' and (it.get('album') or 0) > 0 and here != 'album.%d' % it['album']:
		some.append((t('Open the album'), 'disc', 2, lambda: page({'what': 'album', 'id': it['album']})))
	if what in ('album', 'song') and it.get('id'):
		who = (rpc('AudioLibrary.GetAlbumDetails', albumid=it['id'], properties=['artistid']).get('albumdetails') if what == 'album' else
			rpc('AudioLibrary.GetSongDetails', songid=it['id'], properties=['artistid']).get('songdetails')) or {}
		if who.get('artistid') and here != 'artist.%d' % who['artistid'][0]:
			some.append((t('Go to the artist'), 'person', 2, lambda: page({'what': 'artist', 'id': who['artistid'][0]})))
	musicmenu.show(some + records.own_menu(it, n), where)


TABS = {'search': 9001, 'movies': 9002, 'tv': 9003, 'library': 9004, 'surprise': 9005, 'music': 9007}  # tools/build_home.py


def player_menu():
	"""A long press on what plays, in Home's top bar: without going to the player."""
	if not xbmc.getCondVisibility('Player.HasAudio'):
		return
	paused = xbmc.getCondVisibility('Player.Paused')
	some = [(t('Play') if paused else t('Pause'), 'PlayerControl(Play)'), (t('Stop'), 'PlayerControl(Stop)')]
	chosen = xbmcgui.Dialog().contextmenu([name for name, _ in some])
	if chosen < 0 or not xbmc.getCondVisibility('Player.HasAudio'):  # the last song may have ended meanwhile
		return
	if chosen:  # it goes, and would keep the focus where nothing is seen any more: to the tab of the page that is there
		xbmc.executebuiltin('SetFocus(%d)' % TABS.get(xbmc.getInfoLabel('Window(Home).Property(lumen.page)'), 9002))
	if chosen or paused == xbmc.getCondVisibility('Player.Paused'):
		xbmc.executebuiltin(some[chosen][1])


# --- adding -----------------------------------------------------------------------------------------------------------


REPOSITORY = 'addons://repository.xbmc.org/xbmc.addon.audio/'


def _busy(what):
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
	try:
		return what()
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
		xbmc.sleep(100)


def pick_addon():
	"""Go through a music add-on's folders to the one a row is to show. None: nothing was chosen; or what is left to do, once no window of ours is in front."""
	dialog = xbmcgui.Dialog()
	some = rpc('Addons.GetAddons', type='xbmc.addon.audio', enabled=True, properties=['name', 'thumbnail', 'summary']).get('addons') or []
	if not some:
		if dialog.yesno(t('Add a row from an add-on'), t('No music add-on is installed yet. Kodi has some in its repository: Bandcamp, SoundCloud, radio and others.'), nolabel=t('Back'), yeslabel=t('Show them')):
			return lambda: xbmc.executebuiltin('ActivateWindow(AddonBrowser,%s,return)' % REPOSITORY)
		return None

	def line(name, more='', picture=''):
		item = xbmcgui.ListItem(name, more, offscreen=True)
		item.setArt({'icon': picture, 'thumb': picture} if picture else {})
		return item
	while True:
		n = dialog.select(t('Add a row from an add-on'), [line(a['name'], a.get('summary') or '', a.get('thumbnail') or '') for a in some], useDetails=True)
		if n < 0:
			return None
		addon, way = some[n], []
		way.append(('plugin://%s/' % addon['addonid'], addon['name']))
		while way:
			path, title = way[-1]
			try:
				got = _busy(lambda: rpc('Files.GetDirectory', directory=path, media='music', properties=['title', 'artist', 'thumbnail']).get('files') or [])
			except RuntimeError:
				got = []
			if not got:
				dialog.notification('Lumen', t('There is nothing in it'), xbmcgui.NOTIFICATION_INFO, 3000, False)
				way.pop()
				continue
			folders = [it for it in got if it.get('filetype') == 'directory']
			take = len(way) > 1
			lines = ([line(t('Make a row of this'), t('%d in it') % len(got))] if take else []) + [line(it['label'], '', it.get('thumbnail') or '') for it in folders]
			if not folders and not take:
				lines, take = [line(t('Make a row of this'), t('%d in it') % len(got))], True
			chosen = dialog.select(title, lines, useDetails=True)
			if chosen < 0:
				way.pop()
			elif take and not chosen:
				return addon_row(path, title, addon['addonid'], addon['name'])
			else:
				it = folders[chosen - (1 if take else 0)]
				way.append((it['file'], it['label']))


def add_folder():
	"""A folder with music: Kodi reads what is in it into its library, and the rows follow."""
	folder = xbmcgui.Dialog().browse(0, t('The folder your music is in'), 'music')
	if folder:
		rpc('AudioLibrary.Scan', directory=folder)
		xbmcgui.Dialog().notification('Lumen', t('Kodi is reading your music. The rows fill in as it goes'), xbmcgui.NOTIFICATION_INFO, 5000, False)


def offers():
	"""For Manage rows: [(name, whose, row or what asks for one)]."""
	have = {r['key'] for r in rows()}
	mine = t('Your library')
	out = [(t('From an add-on'), t('Music or radio'), pick_addon)]
	out += [(t(name), mine, ready_row(kind)) for kind, (_, name) in KINDS.items() if 'music_' + kind not in have]
	return out + [(t('One genre'), mine, pick_genre), (t('One playlist'), mine, pick_list)]


def pick_genre():
	got = [g for g in rpc('AudioLibrary.GetGenres', sort={'method': 'label'}).get('genres') or [] if g.get('label')]
	n = xbmcgui.Dialog().select(t('One genre'), [g['label'] for g in got]) if got else -1
	return genre_row(got[n]) if n >= 0 else None


def pick_list():
	from lumen import playlists
	got = playlists.every()
	if not got:
		xbmcgui.Dialog().notification('Lumen', t('Kodi has no music playlists yet'), xbmcgui.NOTIFICATION_INFO, 3000, False)
		return None
	n = xbmcgui.Dialog().select(t('One playlist'), [name for name, _ in got])
	return list_row(got[n][1], got[n][0]) if n >= 0 else None
