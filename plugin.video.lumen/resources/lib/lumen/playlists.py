"""Kodi's music playlists: what is in them, and changes to them.

Kodi's own (.m3u8, .m3u) are read here and not through Kodi: of a song whose line in the file has a name, as in all that Kodi saves, it says only that name. So the songs are
looked up in the library by their files, and one that isn't there (an add-on's) is as it was when Lumen put it in (music/known.json), or as the file has it.
A change moves, takes out or adds a song's lines, and leaves all others as they are: they may hold what Lumen doesn't know.

Smart ones (.xsp) are found by Kodi: songs, albums or artists. Those and other kinds (.pls, .wpl...) are only read."""
import json
import os
import re
import zlib
from urllib.parse import unquote
from xml.etree import ElementTree

import xbmcvfs

from lumen import music
from lumen.lang import t
from lumen.store import save

OWN, OTHER = ('.m3u8', '.m3u'), ('.xsp', '.pls', '.wpl', '.asx', '.xspf', '.b4s')
MOST = 500  # songs on a page, or played at once
ASKED = 60  # files looked up at once
SONGS = music.SONG + ['artistid']


def folders():
	"""Where Kodi has them, as it names what it finds there. The first is for new ones; the other has smart ones of music and videos together."""
	real = xbmcvfs.translatePath('special://musicplaylists/')
	some = [unquote(part) for part in real[len('multipath://'):].split('/') if part] if real.startswith('multipath://') else [real]
	return [f if f.endswith(('/', '\\')) else f + '/' for f in some]


def _real(path):
	return xbmcvfs.translatePath(path)


def _bytes(path):
	path = _real(path)
	if '://' not in path:  # not through Kodi, which may remember how long it was
		with open(path, 'rb') as f:
			return f.read()
	f = xbmcvfs.File(path)
	try:
		return bytes(f.readBytes())
	finally:
		f.close()


def _write(path, data):
	path = _real(path)
	if '://' not in path:
		os.makedirs(os.path.dirname(path), exist_ok=True)
		return save(path, data)
	f = xbmcvfs.File(path, 'w')
	try:
		if not f.write(bytearray(data)):
			raise OSError('not written: %s' % path)
	finally:
		f.close()


def _text(data):
	try:
		return data.decode('utf-8-sig')
	except UnicodeDecodeError:
		return data.decode('cp1252', 'replace')


def _end(path):
	return os.path.splitext(path)[1].lower()


def own(path):
	"""It can be changed."""
	return _end(path) in OWN


def name(path):
	if _end(path) == '.xsp':
		try:
			said = ElementTree.fromstring(_bytes(path)).findtext('name')
			if said and said.strip():
				return said.strip()
		except (OSError, ElementTree.ParseError):
			pass
	return os.path.splitext(re.split(r'[/\\]', path)[-1])[0]


def every(change=False):
	"""[(name, path)]. change: only those that can be changed."""
	out = []
	for base in folders():
		real = _real(base)
		files = xbmcvfs.listdir(base)[1] if '://' in real else [f.name for f in os.scandir(real) if f.is_file()] if os.path.isdir(real) else []
		out += [(name(base + f), base + f) for f in files if _end(f) in OWN or not change and _end(f) in OTHER]
	return sorted(out, key=lambda p: p[0].casefold())


# --- a file of Kodi's -------------------------------------------------------------------------------------------------


def _parts(data):
	"""(what is before the first song, [a song's lines], what is after the last one), as bytes: line by line as it was."""
	head, songs, now = [], [], []
	for line in data.splitlines(keepends=True):
		said = line.strip()
		if not songs and not now and (not said or said.lstrip(b'\xef\xbb\xbf').startswith((b'#EXTM3U', b'#EXTENC', b'#PLAYLIST', b'#EXTIMG'))):
			head.append(line)
			continue
		now.append(line)
		if said and not said.startswith(b'#'):
			songs.append(now)
			now = []
	return head, songs, now


def _entries(path, data):
	"""[(file, name, seconds)] of its songs."""
	out, base = [], re.split(r'[^/\\]*$', path)[0]
	for lines in _parts(data)[1]:
		file, label, seconds = _text(lines[-1]).strip(), '', 0
		for line in lines[:-1]:
			told = re.match(r'#EXTINF:\s*(-?\d+)[^,]*,(.*)', _text(line).strip())
			if told:
				seconds, label = max(0, int(told[1])), told[2].strip()
		if '://' not in file and not re.match(r'[/\\]|[A-Za-z]:', file):  # beside the playlist
			file = os.path.normpath(os.path.join(_real(base), file)) if '://' not in _real(base) else _real(base) + file
		out.append((_real(file) if file.startswith('special://') else file, label, seconds))
	return out


def _library(files):
	"""{file: song} of those that are in Kodi's library."""
	names, found = list(dict.fromkeys(re.split(r'[/\\]', f)[-1] for f in files if not f.startswith(('plugin://', 'http://', 'https://')))), {}
	for n in range(0, len(names), ASKED):
		rules = [{'field': 'filename', 'operator': 'is', 'value': one} for one in names[n:n + ASKED] if one]
		if rules:
			for s in music.rpc('AudioLibrary.GetSongs', filter={'or': rules}, properties=SONGS).get('songs') or []:
				found.setdefault(s['file'], s)
	return found


def _kept():
	return music.base('music', 'known.json')


def _songs(path, data, most):
	got = _entries(path, data)
	some, known = _library([f for f, _, _ in got[:most]]), music._read(_kept(), {})
	out = []
	for file, label, seconds in got[:most]:
		if file in some:
			it = music.song(some[file])
		elif file in known:
			it = known[file]
		else:
			who, dash, title = label.partition(' - ')
			it = {'what': 'song', 'title': (title if dash else label) or os.path.splitext(re.split(r'[/\\]', file.rstrip('/\\'))[-1])[0], 'sub': who if dash else '', 'facts': who if dash else '', 'time': music.clock(seconds), 'seconds': seconds, 'cover': '', 'wide': '', 'path': file}
		out.append(it)
	return out, len(got)


def _found(path, most):
	"""What Kodi finds: (songs, albums or artists, [cards], how many)."""
	got = music.rpc('Files.GetDirectory', directory=path, media='music', properties=music.FILE + ['displayartist', 'albumid', 'artistid', 'track'], limits={'start': 0, 'end': most})
	files, total = got.get('files') or [], (got.get('limits') or {}).get('total') or 0
	kinds = {it.get('type') for it in files if it.get('id')}
	if kinds == {'album'}:
		return 'albums', [music.album(dict(it, albumid=it['id']), lean=True) for it in files], total
	if kinds == {'artist'}:
		return 'artists', [music.artist(dict(it, artistid=it['id'])) for it in files], total
	return 'songs', [dict(music.song(dict(it, songid=it['id'])) if it.get('id') else music.entry(it), path=it['file']) for it in files if it.get('filetype') == 'file'], total


def read(path, most=MOST):
	"""{'kind': songs, albums or artists, 'items': their cards, 'total', 'smart'}. The place of a song in items is its place in the file."""
	if own(path):
		kind, (items, total) = 'songs', _songs(path, _bytes(path), most)
	else:
		kind, items, total = _found(path, most)
	return {'kind': kind, 'items': items, 'total': total, 'smart': _end(path) == '.xsp'}


def stamp(path):
	"""Changes as the file does. None: it can't be told, or what is in it depends on more than that."""
	if not own(path) or '://' in _real(path):
		return None
	return music._stamp(_real(path)) or None


# --- changes ----------------------------------------------------------------------------------------------------------


class Changed(Exception):
	"""The file is no longer as it was shown."""


def _changed(path, how, n=None, file=None):
	"""how: is given the songs' lines, and changes them; n, file: the song in question, and where it has to be. Every line ends as the others do: the last one may have
	had no end."""
	data = _bytes(path)
	if n is not None and [f for f, _, _ in _entries(path, data)][n:n + 1] != [file]:
		raise Changed(path)
	head, songs, tail = _parts(data)
	end = b'\r\n' if b'\r\n' in data else b'\n'
	for lines in songs:
		if not lines[-1].endswith((b'\n', b'\r')):
			lines[-1] += end
	how(songs)
	_write(path, b''.join(head) + b''.join(b''.join(lines) for lines in songs) + b''.join(tail))


def move(path, start, to, file):
	_changed(path, lambda songs: songs.insert(to, songs.pop(start)), start, file)


def remove(path, n, file):
	_changed(path, lambda songs: songs.pop(n), n, file)


def _lines(songs):
	one = lambda s: ' '.join(s.split())
	return [[('#EXTINF:%d,%s\n' % (s.get('seconds') or 0, one(' - '.join(p for p in (s.get('sub'), s['title']) if p)))).encode(), (s['path'] + '\n').encode()] for s in songs]


def _keep(songs):
	"""What an add-on said of its songs: the file has no place for a cover or an album."""
	new = {s['path']: {k: v for k, v in s.items() if k not in ('number', 'disc', 'under', 'mark')} for s in songs if not s.get('id')}
	if new:
		known = {**music._read(_kept(), {}), **new}
		os.makedirs(music.base('music'), exist_ok=True)
		save(_kept(), json.dumps(dict(list(known.items())[-2000:]), ensure_ascii=False))


def add(path, songs, first=False):
	"""At its end, or before all others."""
	_keep(songs)

	def how(there):
		there[len(there) if not first else 0:0] = _lines(songs)
	_changed(path, how)


def files(path):
	"""Of all its songs."""
	return frozenset(file for file, _, _ in _entries(path, _bytes(path)))


def take(path, file):
	"""A song out of it, wherever it is."""
	data = _bytes(path)
	gone = {n for n, (one, _, _) in enumerate(_entries(path, data)) if one == file}

	def how(there):
		there[:] = [lines for n, lines in enumerate(there) if n not in gone]
	_changed(path, how)


def create(title, songs):
	"""A new one, whose name isn't taken: its path."""
	_keep(songs)
	base, clean = folders()[0], re.sub(r'[\\/:*?"<>|\x00-\x1f]', ' ', title).strip(' .') or t('Playlist')
	taken, path, n = {p.casefold() for _, p in every()}, base + clean + '.m3u8', 2
	while path.casefold() in taken:
		path, n = '%s%s %d.m3u8' % (base, clean, n), n + 1
	_write(path, b'#EXTM3U\n' + b''.join(b''.join(lines) for lines in _lines(songs)))
	return path


def key(path):
	return '%08x' % zlib.crc32(path.encode())
