"""The screen of the music that plays: Kodi's own window for that, drawn by the skin (tools/build_now_playing.py says what is in it and which Home properties it goes by).

Here is what the skin can't know by itself: the queue and the lyrics, as lists it can show (files, as Home's rows: rowfiles.py), where in them the music is, and what is done with
a song of the queue. The skin tells the service with NotifyAll(plugin.video.lumen,np....), which hears it at once. The work is a thread's, which is there while the
window is, or something is to be done.

The queue is Kodi's playlist. A long one is shown in part, from BEFORE the song that plays: Kodi reads a list in one go, on the thread that draws. A song that is moved is moved in
the list as shown, and in Kodi's only once it is put down.

The lyrics are the song's own: in its file, or in an .lrc file beside it; those can say when each line is sung. Looked for on the internet (lrclib.net) only if the setting says so."""
import json
import os
import queue
import re
import threading
import time
import zlib
from bisect import bisect_right
from urllib.parse import quote, urlencode

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, liked, music, rowfiles, wrap
from lumen.lang import t
from lumen.store import save

SINCE = 0, 67  # the skin's version that has the screen
WINDOW = 12006  # Kodi's WINDOW_VISUALISATION
FOLDER = 'special://profile/addon_data/plugin.video.lumen/playing/'
LISTS = {'queue': (3140, 3141), 'timed': (3142, 3143), 'plain': (3144, 3145)}  # as build_now_playing.py has them: in the first look, in the others
QUEUE_AT = {3140: (680, 1200), 3141: (1180, 700)}  # left, width: build_now_playing.py BESIDE, COLUMN
ACTS = {'side': (512, 713), 'mid': (1342, 773), 'disc': (1672, 395), 'photo': (1812, 801)}  # the button that adds the song to a playlist, in each look, and how far to the left
ASIDE = {'mid': 340, 'disc': 660, 'photo': 740}  # it goes when something comes beside it: build_now_playing.py ACTS, OPENED
SAVES = 1550, 44, 330, 64  # the button at the queue's head
HOLDER = 3150  # has the focus while a song is moved
BEFORE, AFTER, ROOM = 40, 260, 12  # songs shown of a long queue; so few left, and it is made anew
WIDTHS = {'timed': ((1152, 'L_PageTitle'), (652, 'L_Search')), 'plain': ((1152, 'L_Search'), (652, 'L_Search'))}  # a line of the lyrics: build_now_playing.py lyrics_list()
EARLY = 0.25  # seconds: the list takes a moment to get to a line
KEPT = 6  # lists on the disk
ITEM = ['title', 'artist', 'displayartist', 'album', 'albumid', 'year', 'duration', 'thumbnail', 'fanart', 'art', 'file']
NET, NET_SETTING = 'https://lrclib.net/api/get?', 'lumen_lyrics_net'
NONE_FOR = 30 * 86400  # seconds until a song without lyrics there is asked for again


screen = None  # the service's (Screen)


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] now playing: %s' % msg, level)


def on():
	return config.lumen_skin() and not config.skin_before(*SINCE)


def _get(name):
	return xbmcgui.Window(10000).getProperty('lumen.np.' + name)


def _set(**values):
	home = xbmcgui.Window(10000)
	for name, value in values.items():
		name = 'lumen.np.' + name.replace('__', '.')
		if value or value == 0:
			home.setProperty(name, str(value))
		else:
			home.clearProperty(name)


def _is(condition):
	return bool(xbmc.getCondVisibility(condition))


def _open():
	return xbmcgui.getCurrentWindowId() == WINDOW


def _folder(*names):
	return os.path.join(xbmcvfs.translatePath(FOLDER), *names)


def _write(kind, entries):
	"""A list under a name of its own, as Kodi reads a path only once."""
	text = ''.join(['#EXTM3U\n', *entries] + [rowfiles.HIDDEN] * (2 - len(entries)))
	name = '%s.%08x.m3u8' % (kind, zlib.crc32(text.encode()))
	path = _folder(name)
	try:
		os.utime(path)
	except FileNotFoundError:
		os.makedirs(_folder(), exist_ok=True)
		save(path, text)
		old = sorted((f for f in os.scandir(_folder()) if f.name.startswith(kind + '.') and f.name.endswith('.m3u8')), key=lambda f: -f.stat().st_mtime)
		for f in old[KEPT:]:
			try:
				os.remove(f.path)
			except FileNotFoundError:  # by the service before this one, which hasn't ended yet
				pass
	return FOLDER + name


# --- the queue ----------------------------------------------------------------------------------------------------------


class Queue:
	"""Kodi's playlist as it is shown."""

	def __init__(self):
		self.items, self.first, self.total, self.at, self.held, self.path = [], 0, 0, -1, None, ''
		self.covers = {}  # of albums
		self.heard = {}  # what a file without a place in the library says of itself, once it has played

	def position(self):
		return xbmc.PlayList(xbmc.PLAYLIST_MUSIC).getposition()

	def read(self):
		self.at, self.held = max(0, self.position()), None
		self.first = max(0, self.at - BEFORE)
		got = music.rpc('Playlist.GetItems', playlistid=0, properties=ITEM, limits={'start': self.first, 'end': self.at + AFTER})
		self.items, self.total, seen = [], (got.get('limits') or {}).get('total') or 0, {}
		for it in got.get('items') or []:
			one = self.song(it)
			path = one['path']
			seen[path] = seen.get(path, 0) + 1
			self.items.append(dict(one, key='%08x.%d' % (zlib.crc32(path.encode()), seen[path])))  # the same song twice is two
		self.show()

	def song(self, it):
		"""A song of Kodi's playlist, as Lumen's cards are."""
		path = it.get('file') or ''
		known = music.queued(path) or self.heard.get(path) or {}
		return {'what': 'song', 'title': it.get('title') or known.get('title') or it.get('label') or os.path.basename(path), 'sub': it.get('displayartist') or music._said(it.get('artist')) or known.get('sub') or '',
			'seconds': it.get('duration') or known.get('seconds') or 0, 'cover': music._pictures(it)[0] or self.cover_of(it.get('albumid') or 0) or known.get('cover') or '', 'id': it['id'] if (it.get('id') or 0) > 0 else None, 'album': it.get('albumid') or 0,
			'album_name': it.get('album') or known.get('album_name') or '', 'path': path}

	def all(self):
		"""Every song in it, not only those that are shown."""
		return [one for one in (self.song(it) for it in music.rpc('Playlist.GetItems', playlistid=0, properties=ITEM).get('items') or []) if one['path']]

	def cover_of(self, album):
		"""Kodi leaves the covers out when the queue has songs of the library and others."""
		if album > 0 and album not in self.covers:
			try:
				self.covers[album] = music._pictures(music.rpc('AudioLibrary.GetAlbumDetails', albumid=album, properties=['thumbnail', 'art'])['albumdetails'])[0]
			except (RuntimeError, KeyError):
				self.covers[album] = ''
		return self.covers.get(album) or ''

	def show(self):
		"""The rows say only what they are of: what depends on the song that plays the skin asks itself, or the whole list would be read again with each song."""
		self.path = _write('queue', [rowfiles.entry(it['title'], '/np,%s' % it['key'], {k: v for k, v in {
			'dbtype': 'music', 'n': str(self.first + n), 'sub': it['sub'], 'time': music.clock(it['seconds']), 'cover': it['cover'], 'liked': '1' if liked.has(it['path']) else ''}.items() if v}) for n, it in enumerate(self.items)]) if self.items else ''
		self.tell()
		_set(queue=self.path)

	def tell(self):
		"""Where the music is in it, and what is left."""
		left = self.total - self.at - 1
		rest = self.items[self.at - self.first + 1:]
		seconds = sum(it['seconds'] for it in rest)
		_set(at=self.at, row=self.at - self.first, left=(music.many(left, '1 more song', '%d more songs') + (', %s' % music.long(seconds) if seconds >= 60 and len(rest) == left else '')) if left > 0 else t('The last song'))

	def moved(self):
		"""The music went on. True: the list has to be read again."""
		at = self.position()
		if at < 0 or at == self.at:
			return False
		self.at = at
		if self.held is not None and self.first + self.start <= at:  # it is its turn, or it has been
			return True
		row = at - self.first
		if row < 0 or row >= len(self.items) - 1 and self.first + len(self.items) < self.total or row < ROOM and self.first or len(self.items) - row < ROOM and self.first + len(self.items) < self.total:
			return self.held is None
		self.tell()
		return False

	# a song is moved

	def hold(self, n):
		self.held = self.start = n - self.first
		_set(held='1')

	def carry(self, by):
		to = self.held + by
		if self.at - self.first < to < len(self.items):
			self.items[self.held], self.items[to] = self.items[to], self.items[self.held]
			self.held = to

	def drop(self):
		"""To Kodi, a step at a time: it has nothing else that keeps a song as it is."""
		start, to = self.start, max(self.held, self.at - self.first + 1)
		self.held = None
		_shift(self.first + start, self.first + to)
		_set(held='')
		return to


def _shift(start, to):
	step = 1 if to > start else -1
	for n in range(start, to, step):
		music.rpc('Playlist.Swap', playlistid=0, position1=n, position2=n + step)


# --- the lyrics -----------------------------------------------------------------------------------------------------------

STAMP = re.compile(r'\[(\d+):(\d+(?:[.:]\d+)?)\]')


def parse(text):
	"""('timed', [(seconds, line)]) or ('plain', [(None, line)]); ('', []) when there is nothing in it."""
	timed, plain, offset = [], [], 0
	for line in text.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
		line = line.strip().lstrip('\ufeff')
		tag = re.match(r'\[([a-zA-Z#]+):(.*)\]$', line)
		if tag:
			if tag[1].lower() == 'offset' and re.match(r'\s*[+-]?\d+\s*$', tag[2]):
				offset = int(tag[2]) / 1000
			continue
		stamps = []
		while True:
			one = STAMP.match(line)
			if not one:
				break
			stamps.append(int(one[1]) * 60 + float(one[2].replace(':', '.')))
			line = line[one.end():].lstrip()
		line = re.sub(r'<\d+:\d+(?:[.:]\d+)?>\s*', '', line).strip()  # times of single words
		timed += [(max(0, at - offset), line) for at in stamps]
		plain.append((None, line))
	lines = sorted(timed, key=lambda one: one[0]) if timed else plain
	while lines and not lines[-1][1]:
		lines.pop()
	while not timed and lines and not lines[0][1]:
		lines.pop(0)
	out = []
	for one in lines:  # one empty line between verses
		if one[1] or not out or out[-1][1]:
			out.append(one)
	return ('timed' if timed else 'plain', out) if any(line for _, line in out) else ('', [])


def _decoded(data):
	for name in ('utf-16' if data[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig', 'cp1252'):
		try:
			return data.decode(name)
		except UnicodeDecodeError:
			pass
	return data.decode('latin-1')


def beside(path):
	"""What the .lrc file beside a song says."""
	if not path or path.startswith(('plugin://', 'http://', 'https://', 'pvr://', 'cdda://')) or '.' not in path.replace('\\', '/').rpartition('/')[2]:
		return ''
	for end in ('.lrc', '.LRC'):
		other = path.rpartition('.')[0] + end
		if '://' not in other:  # not through Kodi: it remembers what was there when it first looked, and 22 how long a file was too
			try:
				with open(other, 'rb') as f:
					return _decoded(f.read())
			except OSError:
				continue
		if xbmcvfs.exists(other):
			f = xbmcvfs.File(other)
			try:
				return _decoded(bytes(f.readBytes()))
			finally:
				f.close()
	return ''


def from_net(it):
	"""What lrclib.net has for a song. It is told its name, artist, album and length, nothing of who asks."""
	artist, title, seconds = (it.get('artist') or [''])[0] if isinstance(it.get('artist'), list) else it.get('artist') or '', it.get('title') or '', it.get('duration') or 0
	if not artist or not title or not seconds:
		return ''
	asked = urlencode([(k, v) for k, v in (('artist_name', artist), ('track_name', title), ('album_name', it.get('album') or ''), ('duration', seconds)) if v], quote_via=quote)
	path = _folder('lyrics', '%08x%08x.json' % (zlib.crc32(asked.encode()), zlib.crc32(asked[::-1].encode())))
	known = music._read(path, None)
	if known and (known.get('text') or time.time() - known.get('at', 0) < NONE_FOR):
		return known['text']
	from urllib.error import HTTPError
	from lumen import net
	try:
		body, _ = net.ask(NET + asked, {'User-Agent': 'Lumen', 'Accept': 'application/json'}, timeout=10)
		got = json.loads(body.decode('utf-8'))
		text = got.get('syncedLyrics') or got.get('plainLyrics') or ''
	except HTTPError as e:
		if e.code != 404:
			raise
		text = ''
	os.makedirs(_folder('lyrics'), exist_ok=True)
	save(path, json.dumps({'text': text, 'at': int(time.time())}, ensure_ascii=False))
	return text


class Lyrics:
	def __init__(self):
		self.kind, self.lines, self.times, self.starts, self.now = '', [], [], ([], []), None

	def put(self, text):
		self.kind, self.lines = parse(text or '')
		self.times, self.now = [at for at, _ in self.lines], None
		paths, self.starts = [], ([], [])
		for (width, font), starts in zip(WIDTHS.get(self.kind, ()), self.starts):
			rows = []
			for n, (at, line) in enumerate(self.lines):
				starts.append(len(rows))
				for part in wrap.lines(line, width, font).split('[CR]') if line else ['']:
					rows.append(rowfiles.entry('-', '/np,%d' % len(rows), {'n': str(n), 'line': part, **({'t': '%.2f' % at} if at is not None else {})}))
			paths.append(_write('lyrics', rows))
		_set(words=self.kind, lyrics__wide=paths[0] if paths else '', lyrics__narrow=paths[1] if paths else '', line='', lrow=0)

	def follow(self, seconds, side):
		"""The line that is sung. Its row in the list of the look that is there."""
		n = bisect_right(self.times, seconds + EARLY) - 1
		row = self.starts[side][max(0, n)]
		if (n, row) != self.now:
			self.now = n, row
			_set(line=n if n >= 0 else '', lrow=row)
		return row


# --- the screen -----------------------------------------------------------------------------------------------------------


class Screen:
	"""One for the service (servicemain.py)."""

	def __init__(self, pause, player):
		self.pause, self.player = pause, player
		self.todo, self.lock, self.thread = queue.Queue(), threading.Lock(), None
		self.queue, self.lyrics, self.song, self.window = Queue(), Lyrics(), None, None
		self.card = None  # the song that plays, as one of music.py's; None: a station does
		self.fresh, self.went = False, 0  # the queue was read for the window that opened; when its list is at the song it was sent to

	def tell(self, what):
		if not on():
			return
		with self.lock:
			self.todo.put(what)
			if not self.thread or not self.thread.is_alive():
				self.thread = threading.Thread(target=self._run, name='lumen-now-playing', daemon=True)
				self.thread.start()

	def told(self, method, data):
		"""Of Kodi: Playlist.On..., Player.OnPropertyChanged."""
		try:
			said = json.loads(data or '{}') or {}
		except ValueError:
			said = {}
		if method.startswith('Playlist.'):
			if said.get('playlistid') == 0 and _open():
				self.tell('list')
		elif 'shuffled' in (said.get('property') or {}) and _open():
			self.tell('list')

	def _run(self):
		while True:
			is_open = _open()
			try:
				what = self.todo.get(timeout=.1 if is_open and not self.fresh else .02)
			except queue.Empty:
				what = None
			try:
				if what:
					self.do(what)
				elif is_open:
					self.tick()
			except Exception as e:  # the screen does without
				log('%s: %s' % (what or 'tick', e), xbmc.LOGWARNING)
				self.pause(.5)
			if self.pause(.01):
				return
			with self.lock:
				if not is_open and not what and self.todo.empty():
					self.window = self.thread = None
					return

	def do(self, what):
		what, _, more = what.partition('.')
		if what == 'song':
			self.started()
		elif what in ('ready', 'open', 'list'):  # ready: the window is about to open (music.py foreground())
			if what == 'list':
				self.pause(.15)  # an album that is added says so for each song
				while self._next('list'):
					self.todo.get()
			if self.queue.held is None:
				self.queue.read()
			self.fresh = self.fresh or what == 'open'
			if what == 'open' and self.song is None:  # the service began while it played
				self.started()
		elif what == 'player':  # what plays was pressed, on Home
			from lumen import records
			threading.Thread(target=records.to_player, name='lumen-player', daemon=True).start()
		elif what == 'play':
			if int(more) == self.queue.position():
				xbmc.executebuiltin('PlayerControl(Play)')
			else:
				music.rpc('Player.GoTo', playerid=0, to=int(more))
		elif what == 'line' and more:
			self.player.seekTime(float(more))
			if _is('Player.Paused'):
				self.player.pause()
		elif what == 'menu':
			threading.Thread(target=self.menu, args=(int(more),), name='lumen-queue-menu', daemon=True).start()
		elif what == 'like':
			if self.card:
				liked.toggle(self.card)
		elif what == 'marks':  # a song is one of the liked now, or no longer
			if self.card:
				liked.tell(self.card['path'])
			if _open() and self.queue.held is None:
				self.queue.read()
		elif what in ('add', 'save'):
			threading.Thread(target=self.add if what == 'add' else self.save, name='lumen-to-playlist', daemon=True).start()
		elif what == 'hold':
			self.queue.hold(int(more))
			xbmc.executebuiltin('SetFocus(%d)' % HOLDER)
		elif what == 'carry' and self.queue.held is not None:
			self.queue.carry(-1 if more == 'up' else 1)
			if not self._next('carry'):
				self.queue.show()
				self.follow()
		elif what == 'drop' and self.queue.held is not None:
			to = self.queue.drop()
			xbmc.executebuiltin('SetFocus(%d,%d,absolute)' % (LISTS['queue'][self.side()], to))
		elif what == 'remove':
			music.rpc('Playlist.Remove', playlistid=0, position=int(more))
			self.queue.read()
			if len(self.queue.items) < 10:
				self.top(min(int(more) - self.queue.first, len(self.queue.items) - 1))
		elif what == 'clear':
			total = music.rpc('Playlist.GetProperties', playlistid=0, properties=['size'])['size']
			for n in range(total - 1, self.queue.position(), -1):
				music.rpc('Playlist.Remove', playlistid=0, position=n)
			self.queue.read()
			self.top(self.queue.at - self.queue.first)
		elif what in ('pick', 'carry_song', 'put'):  # of a playlist's page
			from lumen import records
			records.carry(what.partition('_')[0], more, self._next(what))
		elif what == 'next':
			_shift(int(more), self.queue.position() + 1)
			self.queue.read()

	def top(self, row):
		"""The list got shorter than its page: Kodi leaves it where it was, with nothing above its rows."""
		self.pause(.4)
		for n in (0, row):
			xbmc.executebuiltin('SetFocus(%d,%d,absolute)' % (LISTS['queue'][self.side()], n))

	def _next(self, what):
		"""The next thing to do is of this kind too."""
		with self.todo.mutex:
			return bool(self.todo.queue) and self.todo.queue[0].partition('.')[0] == what

	# what plays

	def started(self):
		"""A song began: what is behind it, whether it is a station, its lyrics. The words of the one before are gone only once this one has none, or its own."""
		if not self.player.isPlayingAudio():
			return
		it = music.rpc('Player.GetItem', playerid=0, properties=ITEM + ['lyrics']).get('item') or {}
		known = music.queued(it.get('file')) or {}
		length = it.get('duration') or music.rpc('Player.GetProperties', playerid=0, properties=['totaltime']).get('totaltime') or 0
		length = length if isinstance(length, int) else length['hours'] * 3600 + length['minutes'] * 60 + length['seconds']
		self.song = it.get('file')
		self.card = dict(self.queue.song(it), seconds=length, **({'path': known['path'], 'wide': known.get('wide') or ''} if known else {})) if length and self.song else None
		liked.tell(self.card['path'] if self.card else '')
		cover, wide = music._pictures(it)
		card = {'cover': cover or known.get('cover') or '', 'wide': wide or known.get('wide') or ''}
		_set(radio='' if length else '1', station='' if length else known.get('title') or it.get('label') or '', wide=card['wide'])
		art = music.Artwork()
		if not card['cover']:
			_set(back='')
		elif art.of({'cover': card['cover']}, False).get('back'):
			_set(back=art.of({'cover': card['cover']}, False)['back'])
		if not (it.get('id') or 0) > 0 and length and not known and it.get('title') and it.get('file') not in self.queue.heard:
			self.queue.heard[it['file']] = {'title': it['title'], 'sub': music._said(it.get('artist')), 'seconds': length, 'cover': card['cover']}
			if _open():
				self.tell('list')
		if _open() and self.queue.moved():
			self.queue.read()
		text = '' if not length else beside(it.get('file')) or it.get('lyrics') or ''
		if text or not length or not config.skin_bool(NET_SETTING):
			self.lyrics.put(text)
		else:
			self.lyrics.put('')
			threading.Thread(target=self._ask, args=(dict(it, duration=length), self.song), name='lumen-lyrics', daemon=True).start()
		if card['cover'] and not art.of({'cover': card['cover']}, False).get('back'):  # it takes a while the first time, and the queue waits for nothing
			threading.Thread(target=self._behind, args=(card['cover'], self.song), name='lumen-behind', daemon=True).start()
		art.close()

	def _behind(self, cover, song):
		art = music.Artwork()
		try:
			back = art.of({'cover': cover}, True).get('back') or ''
		finally:
			art.close()
		if song == self.song:
			_set(back=back)

	def _ask(self, it, song):
		try:
			text = from_net(it)
		except Exception as e:  # no connection: it is asked for again the next time the song plays
			return log('no lyrics: %s' % e, xbmc.LOGDEBUG)
		if text and song == self.song:
			self.lyrics.put(text)

	# where the lists are

	def side(self):
		"""1: the look has the narrower column (build_now_playing.py L_NpSide)."""
		look = _get('look') or xbmc.getInfoLabel('Skin.String(lumen_np)') or 'side'
		return 0 if look == 'side' else 1

	def tick(self):
		if self.queue.moved():
			self.queue.read()
		self.follow()
		if self.fresh:
			self.place()

	def place(self):
		"""The queue beside the cover is seen from when it is at its song, not on its way there."""
		if not self.side() and self.queue.items and not _get('radio'):
			there = xbmc.getInfoLabel('Container(%d).CurrentItem' % LISTS['queue'][0]) == str(self.queue.at - self.queue.first + 1)
			if not _is('Control.HasFocus(%d)' % LISTS['queue'][0]) and (not there or time.monotonic() < self.went):
				return
		self.fresh = False
		_set(placed='1')

	def follow(self):
		"""The list that is there stays with the music while nobody goes through it: on the song, or the line that is sung."""
		side, what = self.side(), _get('beside')
		if what == 'lyrics' and self.lyrics.kind:
			if self.lyrics.kind == 'plain' or not self.player.isPlayingAudio():
				return
			id, row = LISTS['timed'][side], self.lyrics.follow(self.player.getTime(), side)
		elif what == 'queue' or not side:
			id = LISTS['queue'][side]
			row = self.queue.held if self.queue.held is not None else self.queue.at - self.queue.first
		else:
			return
		place = xbmc.getInfoLabel('Container(%d).CurrentItem' % id)
		if place == str(row + 1) or not place.isdigit() or place == '0' or _is('Control.HasFocus(%d) | System.HasActiveModalDialog' % id):
			return
		try:
			self.window = self.window or xbmcgui.Window(WINDOW)  # kept: Kodi crashes when a control is used after its window's object is gone
			self.window.getControl(id).selectItem(row)
			self.went = time.monotonic() + (.28 if abs(row + 1 - int(place)) > 10 else .18)  # the last of a short way isn't seen, as the songs only begin to appear
		except (RuntimeError, AttributeError):  # it closed
			self.window = None

	# a song of the queue

	def _lies(self):
		"""Where the selected one is on the screen (tools/build_now_playing.py queue_list()): (x, y, w, h, its shape)."""
		id = next((id for id in LISTS['queue'] if _is('Control.HasFocus(%d)' % id)), None)
		place, many = (xbmc.getInfoLabel('Container(%s).%s' % (id, what)) for what in ('Position', 'NumItems'))
		if not id or not place.isdigit():
			return None
		x, w = QUEUE_AT[id]
		up = sum(int(many or 0) <= n for n in (2, 4, 6))  # a short one is moved up
		return x, 170 + 88 * (int(place) - up), w, 84, 'song'

	def _spot(self, n):
		"""Where a page's cover comes from (tools/build_records.py PLAYER): that of the song that plays, else the one in its row."""
		from lumen import records
		if config.skin_before(*records.FLIES):
			return ''
		look, what = _get('look') or xbmc.getInfoLabel('Skin.String(lumen_np)') or 'side', _get('beside')
		if n == self.queue.position():
			look = 'mid' if look == 'side' and _get('radio') else look
			return 'np' + look + ('o' if look != 'side' and (what == 'queue' or what == 'lyrics' and _get('words')) else '')
		at = self._lies()
		row = (at[1] - 170) // 88 if at else -1
		return 'np%s%d' % ('r' if at[0] > 1000 else 'q', row) if 0 <= row < 10 else ''

	def _acts(self):
		"""Where the button is that adds the song that plays."""
		look, what = _get('look') or xbmc.getInfoLabel('Skin.String(lumen_np)'), _get('beside')
		look = look if look in ACTS else 'side'
		x, y = ACTS[look]
		return x - (ASIDE.get(look, 0) if what == 'queue' or what == 'lyrics' and _get('words') else 0), y, 68, 68, 'face'

	def add(self):
		if self.card:
			from lumen import musicmenu
			title, rows = music.add_to(self.card)
			musicmenu.show(rows, self._acts(), title)

	def save(self):
		"""The whole queue, to a playlist."""
		from lumen import musicmenu
		title, rows = music.add_to({'what': 'queue', 'title': '%s %s' % (t('Queue'), time.strftime('%Y-%m-%d')), 'songs': self.queue.all})
		musicmenu.show(rows, SAVES + ('pill',), title, first=0)  # a quick OK doesn't fill a playlist that is there

	def menu(self, n):
		q = self.queue
		row = n - q.first
		if not 0 <= row < len(q.items):
			return
		from lumen import musicmenu
		it, at, some, spot = q.items[row], q.position(), [], self._spot(n)
		if n > at:
			some.append((t('Move'), 'move', 0, lambda: self.tell('hold.%d' % n)))
		if n > at + 1:
			some.append((t('Play next'), 'next', 0, lambda: self.tell('next.%d' % n)))
		elif n < at:
			some.append((t('Play next'), 'next', 0, lambda: music.play_next({'what': 'song', 'id': it['id'], 'title': it['title'], 'sub': it['sub'], 'seconds': it['seconds'], 'cover': it['cover'], 'path': it['path']})))
		if n != at:
			some.append((t('Remove'), 'list_off', 0, lambda: self.tell('remove.%d' % n)))
		if it['path'] and it['seconds']:
			some.append(music.like_row(it, 1))
			some.append((t('Add to a playlist'), 'playlist', 1, musicmenu.More(lambda: music.add_to(it))))
		# the song's cover becomes the picture of the page, or the record's label the cover
		label = spot.startswith('npdisc')
		was = ((xbmc.getInfoLabel('MusicPlayer.Cover') if n == at else '') or it.get('cover') or '', label) if spot else ('', False)
		if it['album'] > 0:
			some.append((t('Open the album'), 'disc', 2, lambda: music.page({'what': 'album', 'id': it['album']}, spot, label, was if label else ('', False))))
		who = music.rpc('AudioLibrary.GetSongDetails', songid=it['id'], properties=['artistid']).get('songdetails', {}).get('artistid') if (it['id'] or 0) > 0 else None
		if who:
			some.append((t('Go to the artist'), 'person', 2, lambda: music.page({'what': 'artist', 'id': who[0]}, spot, True, was)))
		if q.total > at + 1:
			some.append((t('Clear what comes next'), 'trash', 3, lambda: self.tell('clear')))
		if not some:
			return
		musicmenu.show(some, self._lies())
