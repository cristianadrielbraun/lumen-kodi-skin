"""Search in Kodi's music library: the rows Artists, Albums, Songs, Playlists and genres of Home's search page, while there is a Music tab (music.py).

A name is found as find.py finds a film's: without its accents, its punctuation or the end of its words. An artist's name finds their albums and most played songs too.
The names are read once and kept until the library changes; no network. The search field (actions.prompt()) looks before the page is shown, so that only rows with
something in them are there. Each is a file in addon_data/plugin.video.lumen/find_music, as a row of the Music tab is, and a Home property says which:
  lumen.find.artists, .albums, .songs, .sets   empty: nothing found
  lumen.find.first                             music: these rows are above films and shows, as it was looked for from the Music tab
  lumen.find.from                              music: that is the page you were on last (the skin's Timers.xml: the way to the search field goes past the other tabs)
found.json has the cards, for a press on one."""
import json
import os
import threading
import time

import xbmc
import xbmcgui

from lumen import find, music, playlists, rowfiles
from lumen.store import save

ROWS = {'artists': 'artists', 'albums': 'albums', 'songs': 'top', 'sets': 'playlists'}  # each looks as this kind of the Music tab's
MOST = {'artists': 20, 'albums': 40, 'songs': 24, 'sets': 40}
THEIRS = 3  # artists whose albums and songs are there too
PLAYED = 8  # songs of each
FOLDER = 'special://profile/addon_data/plugin.video.lumen/find_music/'
_lock = threading.Lock()


def _home():
	return xbmcgui.Window(10000)


def names():
	"""{'artists': [(id, words)], 'albums':, 'songs':, 'genres':} of the whole library. music._known goes when that changes."""
	with _lock:
		got = music._known.get('names')
		if not got:
			began = time.time()
			ask = lambda method, key, id, **more: [(it[id], find.words(it.get('title') or it['label'])) for it in music.rpc('AudioLibrary.' + method, **more).get(key) or []]
			got = {'artists': ask('GetArtists', 'artists', 'artistid', albumartistsonly=False), 'albums': ask('GetAlbums', 'albums', 'albumid', properties=['title']),
				'songs': ask('GetSongs', 'songs', 'songid', properties=['title']), 'genres': ask('GetGenres', 'genres', 'genreid')}
			music.log('%d names of music in %.2f s' % (sum(len(some) for some in got.values()), time.time() - began), xbmc.LOGDEBUG)
			music._known['names'] = got
		return got


def _hits(asked, some):
	"""[(how well, what)] of [(what, words)], the closest first."""
	out = [(fit, n, what) for n, (what, name) in enumerate(some) if name for fit in (find._fits(asked, name),) if fit is not None]
	return [(fit, what) for fit, _, what in sorted(out, key=lambda one: one[:2])]


def _details(what, id, properties):
	try:
		return music.rpc('AudioLibrary.Get%sDetails' % what.title(), **{what + 'id': id, 'properties': properties}).get(what + 'details')
	except RuntimeError:  # it has gone
		return None


def look(query):
	"""{row: [cards]}."""
	asked, some = find.words(query), names()
	if not asked:
		return {}
	who = [id for _, id in _hits(asked, some['artists'])][:MOST['artists']]
	albums, songs = [id for _, id in _hits(asked, some['albums'])], [id for _, id in _hits(asked, some['songs'])]
	artists = [it for it in (_details('artist', id, music.ARTIST) for id in who) if it]
	theirs = {}
	for it in artists[:THEIRS]:
		albums += [a['albumid'] for a in music.albums_of(it['artistid'], ['year'])]
		for s in music.rpc('AudioLibrary.GetSongs', filter={'artistid': it['artistid']}, properties=music.SONG, sort={'method': 'playcount', 'order': 'descending'}, limits={'start': 0, 'end': PLAYED}).get('songs') or []:
			theirs[s['songid']] = s
	once = lambda ids, most: list(dict.fromkeys(ids))[:most]
	sets = [(('list', path), find.words(name)) for name, path in playlists.every()] + [(('genre', id), name) for id, name in some['genres']]
	titles, genres, made = {path: name for name, path in playlists.every()}, None, []
	for _, (kind, what) in _hits(asked, sets)[:MOST['sets']]:
		if kind == 'list':
			made.append(music.playlist(what, titles[what]))
		else:
			genres = genres or {it['genreid']: it for it in music.rpc('AudioLibrary.GetGenres').get('genres') or []}
			made.append(music._genre(genres[what]) if what in genres else None)
	return {'artists': [music.artist(it) for it in artists], 'albums': [music.album(it, lean=True) for it in (_details('album', id, music.ALBUM) for id in once(albums, MOST['albums'])) if it],
		'songs': [music.song(it) for it in (theirs.get(id) or _details('song', id, music.SONG) for id in once(songs + list(theirs), MOST['songs'])) if it], 'sets': [it for it in made if it]}


def _write(found, art):
	"""The rows' files, as {row: its path}."""
	folder, version, out = music.base('find_music'), '%x' % int(time.time() * 1000), {}
	os.makedirs(folder, exist_ok=True)
	for name, kind in ROWS.items():
		items = found.get(name) or []
		out[name] = ''
		if not items:
			continue
		row = {'key': 'find.' + name, 'kind': kind}
		said, style = rowfiles.row_name(row['key'], version), music.style_of(row)
		lines = [(it['title'], music.card(it, n, row, style, art)) for n, it in enumerate(items)]
		save(os.path.join(folder, said + '.m3u8'), ''.join(['#EXTM3U\n'] + [rowfiles.entry(label, music._address(row, n, label, props), dict(props, row=said)) for n, (label, props) in enumerate(lines)] +
			[rowfiles.HIDDEN] * (2 - len(lines))))
		out[name] = FOLDER + said + '.m3u8'
	return out


def _tell(paths):
	for name in ROWS:
		_home().setProperty('lumen.find.' + name, paths.get(name) or '')


def show(query, page):
	"""Before the results come. page: the one that it is looked for from; search: after another search."""
	home = _home()
	if page != 'search':  # a search after another stays as it was
		home.setProperty('lumen.find.first', 'music' if page == 'music' or home.getProperty('lumen.find.from') == 'music' else '')
	if not music.on():
		return _tell({})
	began = time.time()
	try:
		found = look(query)
		paths = _write(found, music.Artwork())
		save(music.base('find_music', 'found.json'), found)
	except (OSError, RuntimeError, KeyError) as e:
		music.log('search: %s' % e, xbmc.LOGWARNING)
		return _tell({})
	_tell(paths)
	music.log('search: %s in %.2f s' % (', '.join('%d %s' % (len(some), name) for name, some in found.items()), time.time() - began))
	threading.Thread(target=_pictures, args=(found, paths), name='lumen-find', daemon=True).start()


def again():
	"""The same results: what is said of a song in them changed."""
	if not any(_home().getProperty('lumen.find.' + name) for name in ROWS):
		return
	found = music._read(music.base('find_music', 'found.json'), None)
	if found and found.get('songs'):
		_tell(_write(found, music.Artwork()))


def _pictures(found, paths):
	"""What is behind the page is made of the covers: of those that were never on a page of music, once the rows are there. First what is seen first."""
	art, there = music.Artwork(), lambda: any(paths.values()) and all(_home().getProperty('lumen.find.' + name) == path for name, path in paths.items())
	xbmc.sleep(300)
	for some in ([it for items in found.values() for it in items[:3]], [it for items in found.values() for it in items[3:]]):
		art.changed = False
		for it in some:
			if not there():
				break
			art.of(art.whole(it, True), True)
		if art.changed:
			art.close()
			if there():
				new = _write(found, art)
				paths.update(new)
				_tell(new)
	_tidy()


def _tidy():
	folder, now = music.base('find_music'), {os.path.basename(_home().getProperty('lumen.find.' + name)) for name in ROWS}
	for f in os.scandir(folder):
		if f.name.endswith('.m3u8') and f.name not in now and time.time() - f.stat().st_mtime > rowfiles.KEEP:
			os.remove(f.path)


def pressed(key, n):
	"""(the row, its cards, which of them) for a press on one. After a song comes the rest of its album."""
	name = key.partition('.')[2]
	items = music._read(music.base('find_music', 'found.json'), {}).get(name) or []
	if name == 'songs' and n < len(items) and (items[n].get('album') or 0) > 0:
		of = music.songs_of({'what': 'album', 'id': items[n]['album']})
		at = next((k for k, it in enumerate(of) if it['id'] == items[n]['id']), None)
		if at is not None:
			items, n = of, at
	return {'key': key, 'kind': ROWS.get(name, 'albums')}, items, n
