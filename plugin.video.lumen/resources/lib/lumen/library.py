"""Kodi's own library: the movies and shows on your disks that Kodi has scanned.

Lumen goes by TMDb ids, and Kodi can't be asked for a title by one. So the service keeps an index (library.db in the profile;
Keeper): the library's movies, shows and episodes with their TMDb id, when each was added, and whether and how far Kodi has played it.
From it:
  - the cards and the pages know that a title is a file of yours (have(): their "local" property), and Play plays that file (play());
  - the rows New in Your Library, Not Watched in Your Library and Your Library, and their full lists (row(), full());
  - Home's Library tab, together with Lumen's downloads (mine.py);
  - Up Next goes on with the next episode's file (upnext.py), and no sources are looked for ahead (ahead.py);
  - what was watched or stopped in Kodi before Lumen, or in another Kodi with the same library, counts in Lumen too (marks(), elsewhere()).
What an add-on put in the library as a stream (.strm files, plugin:// addresses) isn't a file: it is left out.
Files that Kodi couldn't identify and you did (identify.py) are in the index too, under numbers below 0: Kodi has none for them.

An episode goes by its show's TMDb id everywhere in Lumen (history.py, show.py, Up Next, the subtitles), as POV and Lumen's downloads
hand it to the player. A library episode comes with ids of its own instead, and the same number is some other show's: ids() has the
show's.
"""
import collections
import json
import os
import re
import sqlite3
import threading
import time
import unicodedata
from urllib.parse import quote, unquote, urlencode

import xbmc
import xbmcgui
import xbmcvfs

from lumen import curtain, paths
from lumen.lang import t

FILE = os.path.join(paths.PROFILE, 'library.db')
TABLES = ('movie (id INTEGER PRIMARY KEY, tmdb TEXT, title TEXT, year INTEGER, added TEXT, seen INTEGER, percent REAL, poster TEXT, fanart TEXT, original TEXT, '
          'played TEXT, length INTEGER, path TEXT)',
          'show (id INTEGER PRIMARY KEY, tmdb TEXT, title TEXT, year INTEGER, poster TEXT, fanart TEXT, original TEXT)',
          'episode (id INTEGER PRIMARY KEY, show INTEGER, season INTEGER, number INTEGER, added TEXT, seen INTEGER, percent REAL, played TEXT, length INTEGER, path TEXT)',
          'found (ids TEXT PRIMARY KEY, tmdb TEXT)',  # the TMDb id of a title that came with IMDb's or TVDB's only
          'state (name TEXT PRIMARY KEY, value TEXT)',
          # what TMDb says that the Library tab goes by (browse.py): a movie's collection; how many episodes of a show have aired
          'fact (media TEXT, tmdb TEXT, collection INTEGER, aired TEXT, PRIMARY KEY (media, tmdb))',
          'saga (id INTEGER PRIMARY KEY, lang TEXT, name TEXT, plot TEXT, poster TEXT, fanart TEXT, parts TEXT, at INTEGER)',  # the collections
          'measured (path TEXT PRIMARY KEY, size INTEGER, lines INTEGER)')  # how big each file is, and how fine its picture (sizes())
LAYOUT = 6  # of these tables; 1: without the pictures; 2: without fact and saga; 3: without the original titles; 4: without when Kodi played them;
# 5: without the paths and what was measured
ADDED = ((2, ('movie', 'show'), ('poster', 'fanart')), (4, ('movie', 'show'), ('original',)), (5, ('movie', 'episode'), ('played', 'length')), (6, ('movie', 'episode'), ('path',)))  # columns, and since which layout
PAGE = 1000  # titles asked of Kodi at once
WHOLE = 24 * 3600  # seconds after which the index is made anew, whatever Kodi said meanwhile
SETTLE = 3  # seconds Keeper waits for more news: a scan, or a mark of a whole season, brings many
SOME = 50  # more titles than this changed: the whole index is made anew
FULL = 200  # titles of a full list TMDb is asked about while the user waits; the others show with what Kodi has until Keeper has them
AHEAD = 40  # titles Keeper asks TMDb about at once
DAILY = 24 * 3600  # seconds after which Keeper looks again what TMDb says about them: a show has new episodes
MEASURES = 15  # seconds Keeper measures files before it says what it knows by then
REACHED = ('', 'file', 'special', 'smb', 'nfs', 'ftp', 'ftps', 'sftp', 'dav', 'davs')  # kinds of addresses that say whether a file is there


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] library: %s' % msg, level)


# --- Kodi's answers -------------------------------------------------------------------------------------------------

def _rpc(method, **params):
	"""What Kodi answers; {} when it can't."""
	try:
		return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result') or {}
	except ValueError:
		return {}


def _every(method, name, *properties):
	"""Every title of a kind, a page at a time. LookupError when Kodi doesn't answer: half a library must not pass for all of it."""
	at = 0
	while True:
		got = _rpc(method, properties=list(properties), limits={'start': at, 'end': at + PAGE})
		if 'limits' not in got:
			raise LookupError('%s: no answer' % method)
		found = got.get(name) or []
		yield from found
		at += PAGE
		if at >= got['limits'].get('total', 0) or not found:
			return


def _count(method):
	return (_rpc(method, limits={'start': 0, 'end': 1}).get('limits') or {}).get('total', 0)


def _now():
	"""How many titles of each kind there are: it tells most changes made while nobody listened (another Kodi on the same library)."""
	return [_count('VideoLibrary.Get' + kind) for kind in ('Movies', 'TVShows', 'Episodes')]


def _file(path):
	"""Whether a title is a file, not a stream some add-on put in the library."""
	return bool(path) and not path.lower().endswith('.strm') and not path.startswith(('plugin://', 'pvr://'))


def _halfway(resume):
	"""Kodi's resume point as a percent."""
	return 100.0 * resume['position'] / resume['total'] if resume and resume.get('total') else 0


def _seen(title):
	"""Whether Kodi has it as watched, or stopped as near its end as counts for that in Lumen."""
	from lumen import history
	return int(bool(title.get('playcount')) or _halfway(title.get('resume')) >= history.WATCHED)


def _pictures(art):
	"""(poster, fanart): Kodi's, for as long as TMDb's details of a title aren't there."""
	return tuple(_address((art or {}).get(kind) or '') for kind in ('poster', 'fanart'))


def _movie(m):
	return (m['movieid'], _known(m.get('uniqueid')), m.get('title') or m.get('label') or '', m.get('year') or 0, m.get('dateadded') or '',
	        _seen(m), _halfway(m.get('resume')), *_pictures(m.get('art')), m.get('originaltitle') or '',
	        m.get('lastplayed') or '', int((m.get('resume') or {}).get('total') or 0), m.get('file') or '')


def _extras(movies):
	"""The numbers of those of Kodi's movies that are an extra of another one: it looks for a movie in each file of an Interviews folder, and may find one."""
	from lumen import identify
	titles, some = {}, []
	for movie in movies:
		of = identify.beside(movie['file'])
		if of:
			some.append((movie['movieid'], of))
		else:
			titles.setdefault(movie['file'][:-len(identify._tail(movie['file']))], set()).add((movie['title'], movie.get('year')))
	return {number for number, of in some if len(titles.get(of, ())) == 1}  # the folder is a movie's own


def _versions_seen(rows):
	"""_movie()s, with what Kodi has of the movies' other versions: its calls only tell about the main one. Watched is watched in any; how far, and when,
	is of the one played last."""
	from lumen import identify
	later = {}
	try:
		con = identify.database()
		try:
			for number, count, played, at, total in con.execute(
					'SELECT v.idMedia, f.playCount, f.lastPlayed, b.timeInSeconds, b.totalTimeInSeconds FROM videoversion v JOIN movie m ON m.idMovie = v.idMedia AND m.idFile != v.idFile '
					"JOIN files f ON f.idFile = v.idFile LEFT JOIN bookmark b ON b.idFile = v.idFile AND b.type = 1 WHERE v.media_type = 'movie' AND v.itemType = " + identify.A_VERSION +
					" AND (f.playCount > 0 OR b.timeInSeconds > 0) ORDER BY f.lastPlayed"):
				resume = {'position': at or 0, 'total': total or 0}
				seen = _seen({'playcount': count, 'resume': resume}) or (later.get(number) or (0,))[0]
				later[number] = seen, _halfway(resume), played or '', int(total or 0)
		finally:
			con.close()
	except (LookupError, sqlite3.Error):  # on a server; before Kodi 21
		pass
	out = []
	for row in rows:
		if row and row[0] in later:
			seen, percent, played, length = later[row[0]]
			row = list(row)
			row[5] = int(bool(row[5] or seen))
			if played > row[10]:
				row[6], row[10], row[11] = percent, played, length or row[11]
			row = tuple(row)
		out.append(row)
	return out


def _episode(e):
	return (e['episodeid'], e.get('tvshowid') or 0, e.get('season') or 0, e.get('episode') or 0, e.get('dateadded') or '',
	        _seen(e), _halfway(e.get('resume')), e.get('lastplayed') or '', int((e.get('resume') or {}).get('total') or 0), e.get('file') or '')


def _show(s):
	return s['tvshowid'], _known(s.get('uniqueid')), s.get('title') or s.get('label') or '', s.get('year') or 0, *_pictures(s.get('art')), s.get('originaltitle') or ''


OF_MOVIE = ('title', 'originaltitle', 'year', 'uniqueid', 'dateadded', 'playcount', 'lastplayed', 'resume', 'file', 'art')
OF_EPISODE = ('tvshowid', 'season', 'episode', 'dateadded', 'playcount', 'lastplayed', 'resume', 'file')
OF_SHOW = ('title', 'originaltitle', 'year', 'uniqueid', 'art')


def _known(ids):
	"""The TMDb id among a title's, else those that TMDb can be asked by, as 'imdb=tt123 tvdb=456' (_resolve), else ''."""
	ids = ids or {}
	if str(ids.get('tmdb') or '').isdigit():
		return str(ids['tmdb'])
	imdb = next((i for i in (ids.get('imdb'), ids.get('unknown')) if str(i or '').startswith('tt')), '')
	return ' '.join('%s=%s' % (k, v) for k, v in (('imdb', imdb), ('tvdb', ids.get('tvdb'))) if v)


# --- The index ------------------------------------------------------------------------------------------------------

def _run(work):
	"""work(connection) in one transaction, on a connection of its own (it belongs to the thread that made it)."""
	for again in (True, False):
		con = None
		try:
			os.makedirs(paths.PROFILE, exist_ok=True)
			con = sqlite3.connect(FILE, timeout=10)
			con.execute('PRAGMA synchronous=OFF')  # Kodi has it all: after a power cut it is made anew
			layout = con.execute('PRAGMA user_version').fetchone()[0]
			if layout < LAYOUT:
				if layout:
					for since, tables, columns in ADDED:
						for table, column in ((table, column) for table in tables for column in columns if layout < since):
							con.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, column, 'INTEGER DEFAULT 0' if column == 'length' else "TEXT DEFAULT ''"))
					con.execute("DELETE FROM state WHERE name = 'count'")  # Keeper.check makes it anew, with them
				for table in TABLES:
					con.execute('CREATE TABLE IF NOT EXISTS ' + table)
				con.execute('PRAGMA user_version = %d' % LAYOUT)
				con.commit()
			with con:
				con.execute('BEGIN IMMEDIATE')
				return work(con)
		except sqlite3.DatabaseError as e:
			if type(e) is not sqlite3.DatabaseError or not again:  # busy, no space...
				raise
			log('%s; starting anew' % e, xbmc.LOGWARNING)  # not a database (any more)
			if con:
				con.close()
			con = None
			for path in (FILE, FILE + '-journal'):
				try:
					os.remove(path)
				except OSError:
					pass
		finally:
			if con:
				con.close()


def _read(question, values=()):
	"""The rows of an answer; none while there is no index."""
	con = None
	try:
		con = sqlite3.connect('file:%s?mode=rw' % quote(FILE), uri=True, timeout=5)
		return con.execute(question, values).fetchall()
	except sqlite3.Error:
		return []
	finally:
		if con:
			con.close()


def _state(name, missing=None):
	found = _read('SELECT value FROM state WHERE name = ?', (name,))
	return json.loads(found[0][0]) if found else missing


def note(name, value):
	"""Keep something with the index (_state)."""
	_run(lambda con: con.execute('INSERT OR REPLACE INTO state VALUES (?, ?)', (name, json.dumps(value))))


def there():
	"""The index has been made."""
	return bool(_state('made'))


def titles(media):
	"""(how many movies or shows Kodi's library has, how many of them Lumen knows)."""
	from lumen import refresh
	has = _now()[0 if media == 'movie' else 1]
	if has and not there():
		build()
		_resolve(refresh.fetcher())
	return has, len(known(media))


def build():
	"""Make the index anew from all of Kodi's library, without what you left out of it."""
	from lumen import identify
	began = time.time()
	now = _now()
	movies = [m for m in _every('VideoLibrary.GetMovies', 'movies', *OF_MOVIE) if _file(m.get('file'))]
	extras = _extras(movies)
	movies = _versions_seen([_movie(m) for m in movies if m['movieid'] not in extras])
	shows = [_show(s) for s in _every('VideoLibrary.GetTVShows', 'tvshows', *OF_SHOW)]
	episodes = [_episode(e) for e in _every('VideoLibrary.GetEpisodes', 'episodes', *OF_EPISODE) if _file(e.get('file'))]
	every = {'movie': movies, 'show': shows, 'episode': episodes}
	out = identify.left_out({(kind, row[0]) for kind, rows in every.items() for row in rows})
	movies, shows, episodes = ([row for row in rows if (kind, row[0]) not in out] if out else rows for kind, rows in every.items())

	def write(con):
		for table, rows in (('movie', movies), ('show', shows), ('episode', episodes)):
			con.execute('DELETE FROM ' + table)
			if rows:
				con.executemany('INSERT OR REPLACE INTO %s VALUES (%s)' % (table, ','.join('?' * len(rows[0]))), rows)
		_take_in(con)
		con.execute('DELETE FROM measured WHERE path NOT IN (SELECT path FROM movie UNION SELECT path FROM episode)')
		_remember(con)
		con.executemany('INSERT OR REPLACE INTO state VALUES (?, ?)', [('made', json.dumps(int(began))), ('count', json.dumps(now))])
	_run(write)
	log('%d movies, %d shows, %d episodes in %.1fs' % (len(movies), len(shows), len(episodes), time.time() - began))


def update(some):
	"""Some titles changed: {(kind, Kodi's id)}. A show's own details only change with a scan (build)."""
	from lumen import identify
	ask = {'movie': ('VideoLibrary.GetMovieDetails', 'movieid', 'moviedetails', OF_MOVIE, _movie),
	       'episode': ('VideoLibrary.GetEpisodeDetails', 'episodeid', 'episodedetails', OF_EPISODE, _episode),
	       'show': ('VideoLibrary.GetTVShowDetails', 'tvshowid', 'tvshowdetails', OF_SHOW, _show)}
	rows, out = [], identify.left_out()
	for kind, number in some:
		method, name, answer, properties, shape = ask[kind]
		one = _rpc(method, properties=list(properties), **{name: number}).get(answer)
		row = shape(one) if one and (kind == 'show' or _file(one.get('file'))) and (kind, number) not in out else None
		if row and kind == 'movie' and identify.beside(one['file']):
			by = {'field': 'path', 'operator': 'is', 'value': identify.beside(one['file'])}
			if number in _extras([one] + (_rpc('VideoLibrary.GetMovies', properties=['title', 'year', 'file'], filter=by).get('movies') or [])):
				row = None
		rows.append((kind, number, _versions_seen([row])[0] if kind == 'movie' else row))
	now = _now()

	def write(con):
		for kind, number, row in rows:
			con.execute('DELETE FROM %s WHERE id = ?' % kind, (number,))
			if row:
				con.execute('INSERT INTO %s VALUES (%s)' % (kind, ','.join('?' * len(row))), row)
		_remember(con)
		con.execute('INSERT OR REPLACE INTO state VALUES (?, ?)', ('count', json.dumps(now)))
	_run(write)


def _take_in(con):
	"""The files you identified yourself."""
	from lumen import identify
	for table in ('movie', 'show', 'episode'):
		con.execute('DELETE FROM %s WHERE id < 0' % table)
	for path, one in identify.own():
		if one['media'] == 'movie':
			con.execute('INSERT INTO movie VALUES (?, ?, ?, ?, ?, 0, 0, ?, ?, ?, ?, 0, ?)', (-one['id'], one['tmdb'], one['title'], one['year'], one['added'], '', '', '', '', path))
		else:
			con.execute('INSERT OR REPLACE INTO show VALUES (?, ?, ?, ?, ?, ?, ?)', (-int(one['tmdb']), one['tmdb'], one['title'], one['year'], '', '', ''))
			con.execute("INSERT INTO episode VALUES (?, ?, ?, ?, ?, 0, 0, '', 0, ?)", (-one['id'], -int(one['tmdb']), one['season'], one['episode'], one['added'], path))


def adopt():
	"""You said what a file is, or took it back."""
	_run(_take_in)


def spread(others=True, further=True):
	"""The index has changed: what is made from it follows. The cards' "local" and the open pages (others: there are other titles in it than before),
	the Library tab, the library's rows, Continue Watching (further: something else goes on where it was left in Kodi)."""
	from lumen import downloads, mine, refresh
	if others:
		refresh.publish()
		downloads.bump()
	mine.publish()
	rows = refresh.keys_for('library') + (refresh.keys_for('continue') if further else [])
	if rows:
		refresh.refresh(rows)


def nameless():
	"""[(kind, Kodi's id, title, year)] of the titles that TMDb doesn't know by what Kodi has of them. Not those it hasn't been asked about yet."""
	asked = set(_state('nobody') or [])
	return [(kind, number, title, year) for kind, only in (('movie', ''), ('show', ' AND EXISTS (SELECT 1 FROM episode WHERE show = show.id)'))
	        for number, title, year, ids in _read("SELECT id, title, year, tmdb FROM %s WHERE id > 0 AND tmdb NOT GLOB '[0-9]*'%s" % (kind, only))
	        if not ids or '%s %s' % (kind, ids) in asked]


def numbers(kind, some):
	"""{Kodi's id: TMDb's} of those of some titles that have one."""
	return {number: tmdb for number, tmdb in _read("SELECT id, tmdb FROM %s WHERE tmdb GLOB '[0-9]*'" % kind) if number in some}


def number_it(kind, number, tmdb):
	"""You said which title one of Kodi's library is: Kodi's library has TMDb's number of it from now on. Whether it took it."""
	name = 'movieid' if kind == 'movie' else 'tvshowid'
	taken = _rpc('VideoLibrary.Set%sDetails' % ('Movie' if kind == 'movie' else 'TVShow'), uniqueid={'tmdb': str(tmdb)}, **{name: number}) == 'OK'
	if taken:
		update({(kind, number)})
	return taken


def _remember(con):
	"""The TMDb ids found earlier for titles that have others only."""
	for table in ('movie', 'show'):
		con.execute("UPDATE {0} SET tmdb = (SELECT tmdb FROM found WHERE ids = '{0} ' || {0}.tmdb) "
		            "WHERE EXISTS (SELECT 1 FROM found WHERE ids = '{0} ' || {0}.tmdb)".format(table))


def _resolve(f):
	"""Ask TMDb which titles those are that Kodi knows by IMDb's or TVDB's id only. Whether any was found."""
	from lumen import net
	asked = [(table, ids) for table in ('movie', 'show') for ids, in _read("SELECT DISTINCT tmdb FROM %s WHERE tmdb LIKE '%%=%%'" % table)]
	if not asked:
		return False
	with net.ThreadPoolExecutor(4) as pool:
		tmdb = list(pool.map(lambda a: f.find_tmdb('movie' if a[0] == 'movie' else 'tv', dict(i.split('=', 1) for i in a[1].split())), asked))
	found = [('%s %s' % title, str(i)) for title, i in zip(asked, tmdb) if i]
	if found:
		def write(con):
			con.executemany('INSERT OR REPLACE INTO found VALUES (?, ?)', found)
			_remember(con)
		_run(write)
	nobody = ['%s %s' % title for title, i in zip(asked, tmdb) if not i]
	if nobody:
		try:
			f.tmdb('/configuration')
			_run(lambda con: con.execute('INSERT OR REPLACE INTO state VALUES (?, ?)', ('nobody', json.dumps(nobody))))
		except Exception:  # no connection: they may be there
			pass
	log('%d of %d titles without a TMDb id found there' % (len(found), len(asked)))
	return bool(found)


_have = (None, frozenset())  # (the index's file as it was read, the ids in it)


def have():
	"""{'movie:<tmdb>', 'episode:<show's tmdb>:<season>:<episode>'}: the titles in the library, named as downloads are (cards.job_id)."""
	global _have
	try:
		st = os.stat(FILE)
		stamp = st.st_mtime_ns, st.st_size
	except OSError:
		return frozenset()
	if _have[0] != stamp:
		_have = stamp, frozenset(
			['movie:' + i for i, in _read("SELECT tmdb FROM movie WHERE tmdb GLOB '[0-9]*'")] +
			['episode:%s:%d:%d' % e for e in _read(
				"SELECT show.tmdb, season, number FROM episode JOIN show ON show.id = episode.show WHERE tmdb GLOB '[0-9]*'")])
	return _have[1]


def find(media, tmdb, season=None, episode=None):
	"""Kodi's id of a movie or an episode in its library, the one added last when it is there twice; below 0: one you identified (identify.py);
	0 when it isn't there."""
	return next(iter(copies(media, tmdb, season, episode)), 0)


def has_show(tmdb):
	return bool(_read('SELECT 1 FROM episode JOIN show ON show.id = episode.show WHERE tmdb = ? LIMIT 1', (str(tmdb),)))


def copies(media, tmdb, season=None, episode=None):
	"""[find()'s number] of every file of a movie or an episode, the one added last first."""
	if media == 'movie':
		found = _read('SELECT id FROM movie WHERE tmdb = ? ORDER BY id < 0, added DESC, id DESC', (str(tmdb),))
	else:
		found = _read('SELECT episode.id FROM episode JOIN show ON show.id = episode.show WHERE tmdb = ? AND season = ? AND number = ? '
		              'ORDER BY episode.id < 0, added DESC, episode.id DESC', (str(tmdb), int(season or 0), int(episode or 0)))
	return [number for number, in found]


# --- What plays -----------------------------------------------------------------------------------------------------

def ids(tag):
	"""(TMDb id, IMDb id) of the movie, or of the episode's show, that a video's details (an InfoTagVideo) are about; '' for one that
	isn't known."""
	kind, number = tag.getMediaType(), tag.getDbId()
	if kind == 'episode' and number > 0:
		show = _rpc('VideoLibrary.GetEpisodeDetails', episodeid=number, properties=['tvshowid']).get('episodedetails') or {}
		if not show.get('tvshowid'):
			return '', ''
		of = _rpc('VideoLibrary.GetTVShowDetails', tvshowid=show['tvshowid'], properties=['uniqueid']).get('tvshowdetails') or {}
		of = of.get('uniqueid') or {}
		return of.get('tmdb') or _found('show', show['tvshowid']), of.get('imdb') or ''
	return tag.getUniqueID('tmdb') or (_found('movie', number) if kind == 'movie' and number > 0 else ''), tag.getUniqueID('imdb')


def _found(table, number):
	"""The TMDb id Lumen found for a title that came without one, or ''."""
	found = _read("SELECT tmdb FROM %s WHERE id = ? AND tmdb GLOB '[0-9]*'" % table, (number,))
	return found[0][0] if found else ''


def _reached(path):
	"""Whether a title's file is there now, as far as that can be asked."""
	if path.startswith('stack://'):  # a movie in parts: its first
		path = path[8:].split(' , ')[0]
	kind = path.partition('://')[0].lower() if '://' in path else ''
	return kind not in REACHED or xbmcvfs.exists(path)


def _about(media, number, *properties):
	"""What Kodi has of a movie or an episode in its library; of a file you identified, where it is. {} when it isn't there any more."""
	if number < 0:
		from lumen import identify
		path = identify.file(number)
		return {'file': path} if path else {}
	return number and _rpc('VideoLibrary.Get%sDetails' % media.capitalize(), properties=['file', *properties], **{media + 'id': number}).get(media + 'details') or {}


def reached(media, tmdb, season=None, episode=None):
	"""The number of a title (find()) whose file is there now, else 0."""
	return next((number for number in copies(media, tmdb, season, episode) if _reached(_about(media, number).get('file') or 'gone')), 0)


def _there(media, some, *properties):
	"""(the first of a title's files (files.versions) that is there now, what Kodi has of it); without any, None and what it has of the first."""
	first = {}
	for version in some:
		about = _about(media, version.number, *properties) if version.main else {'resume': version.resume, 'file': version.path}
		if about and _reached(about['file']):
			return version, about
		first = first or about
	return None, first


def _stopped(title, about):
	"""(percent, seconds or 0) where the last play stopped: as Lumen has it for every title (downloads.resume_percent), else as Kodi has it."""
	from lumen import downloads, show
	resume = about.get('resume') or {}
	kodi, seconds = _halfway(resume), resume.get('position') or 0
	percent = downloads.resume_percent(title)
	if not percent:
		seen = show.is_watched(title['tmdb_id'], title.get('season'), title.get('episode'), kodi=False)
		return (0, 0) if seen else (kodi, seconds)
	if abs(percent - kodi) < 2:  # the same place: Kodi has it to the second
		return kodi, seconds
	return percent, percent * (resume.get('total') or about.get('runtime') or 0) / 100


def play(params):
	"""action=lib_play: media movie | episode, tmdb_id, season, episode: play the file Kodi's library has; start=1: from the beginning,
	without asking."""
	from lumen import downloads, files
	media = 'movie' if params.get('media') == 'movie' else 'episode'
	title = {k: params.get(k) for k in (('tmdb_id',) if media == 'movie' else ('tmdb_id', 'season', 'episode'))}
	which = title['tmdb_id'], title.get('season'), title.get('episode')
	title['media'] = media
	every = [version for version in files.versions(media, *which) if version.number]
	version, about = _there(media, every, 'title', 'resume', 'runtime')
	if not version:
		log('%s: %s' % (title, 'not there: ' + about['file'] if about else 'not in the library any more'), xbmc.LOGWARNING)
		from lumen import folders
		if folders.offer(media, copies(media, *which), about):
			curtain.step('search')
			downloads.search_online(title)
		else:
			curtain.end()
		return
	number = version.number
	if not _halfway(about.get('resume')):  # another one of them was stopped: from there
		about['resume'] = next((resume for resume in (other.resume if not other.main else _about(media, other.number, 'resume').get('resume')
		                                              for other in every if other.path != version.path) if _halfway(resume)), {})
	if not version.main:
		about['runtime'] = files.facts_of(version, media, fresh=False).get('seconds') or 0
	percent, seconds = (0, 0) if params.get('start') == '1' else _stopped(title, about)
	if 0 < percent < 95:  # ask, like Kodi does
		where = downloads._clock(seconds) if seconds else '%d%%' % percent
		choice = xbmcgui.Dialog().contextmenu([t('Resume from %s') % where, t('Play from the beginning')])
		if choice < 0:
			return curtain.end()
		if choice == 1:
			percent = 0
	if number < 0:
		return downloads.play_file(dict(title, title=_name(media, number)), about['file'], percent)
	resume = False
	if 0 < percent < 95:
		whole = int(seconds)
		resume = {'hours': whole // 3600, 'minutes': whole % 3600 // 60, 'seconds': whole % 60} if seconds else float(percent)
	xbmcgui.Window(10000).clearProperty('lumen.dl.mode')
	curtain.way_clear()
	_rpc('Player.Open', item={media + 'id': number} if version.main else {'file': version.path}, options={'resume': resume})


def _name(media, number):
	"""A movie's title, or that of an episode's show, as the index has it."""
	found = _read('SELECT title FROM movie WHERE id = ?' if media == 'movie' else 'SELECT title FROM show JOIN episode ON show.id = episode.show WHERE episode.id = ?', (number,))
	return found[0][0] if found else ''


def mark(media, tmdb, season, episode, seen):
	"""A title was marked as watched, or not, in Lumen: Kodi's library has it so too, every file of it, and no longer as stopped halfway."""
	name, kind, changed = media + 'id', media.capitalize(), set()
	for number in copies(media, tmdb, season, episode):
		if number < 0:  # only here: Lumen's own history has it
			continue
		about = _rpc('VideoLibrary.Get%sDetails' % kind, properties=['playcount', 'resume'], **{name: number}).get(media + 'details')
		if about and (bool(about.get('playcount')) != seen or _halfway(about.get('resume'))):
			_rpc('VideoLibrary.Set%sDetails' % kind, playcount=int(seen), resume={'position': 0, 'total': 0}, **{name: number})
			changed.add((media, number))
	if media == 'movie':  # its other versions count as well (_versions_seen); Kodi lets the files of its sources be changed
		from lumen import files
		for version in files.versions(media, tmdb):
			if not version.main and (version.resume or not seen):
				_rpc('Files.SetFileDetails', file=version.path, media='video', resume={'position': 0, 'total': 0}, **({} if seen else {'playcount': 0}))
				changed.add((media, version.number))
	if changed:
		update(changed)  # now: the rows are made again right after this


# --- What was watched in Kodi, and Lumen's history doesn't know -----------------------------------------------------

LATELY = 365 * 86400  # what was last played longer ago than this doesn't come back to Continue Watching
SLACK = 10 * 60  # seconds: Lumen and Kodi both note when a video stops


def _when(played):
	"""Kodi's '2026-12-25 21:30:00', in local time, as an epoch; 0 when it has none."""
	try:
		return time.mktime(time.strptime(played, '%Y-%m-%d %H:%M:%S'))
	except (TypeError, ValueError, OverflowError):
		return 0


def marks(tmdb):
	"""({(season, episode)} watched, {(season, episode): percent} stopped halfway) of a show's episodes, as Kodi has them."""
	from lumen import history
	seen, halfway = set(), {}
	for season, number, played, percent in _read(
			'SELECT season, number, seen, percent FROM episode JOIN show ON show.id = episode.show WHERE tmdb = ? AND (seen OR percent)', (str(tmdb),)):
		if played:
			seen.add((season, number))
		if history.STARTED <= percent < history.WATCHED:
			halfway[season, number] = percent
	return seen, halfway


def _as_kodi_has(some):
	"""{(media, tmdb, season, episode, watched, percent)} of some titles, {(kind, Kodi's id)}. Percent: only while Lumen keeps no history, which has
	it as soon as a video stops."""
	from lumen import history
	percent, out = '0' if history.on() else 'percent', set()
	for kind, number in some:
		if kind == 'movie':
			out |= {('movie', tmdb, None, None, watched, at) for tmdb, watched, at in _read('SELECT tmdb, seen, %s FROM movie WHERE id = ?' % percent, (number,))}
		elif kind == 'episode':
			out |= {('episode', *row) for row in _read('SELECT tmdb, season, number, seen, %s FROM episode JOIN show ON show.id = episode.show WHERE episode.id = ?' % percent, (number,))}
	return out


def seen(media, tmdb, season=None, episode=None):
	"""Whether Kodi has a movie or an episode as watched."""
	if media == 'movie':
		return bool(_read('SELECT 1 FROM movie WHERE tmdb = ? AND seen LIMIT 1', (str(tmdb),)))
	return bool(_read('SELECT 1 FROM episode JOIN show ON show.id = episode.show WHERE tmdb = ? AND season = ? AND number = ? AND seen LIMIT 1',
	                  (str(tmdb), int(season or 0), int(episode or 0))))


def episode_name(tmdb, season, episode):
	"""As Lumen has it, else Kodi."""
	from lumen import downloads
	name = downloads._episodes(tmdb, season).get(int(episode), ('', ''))[0]
	return name or _about('episode', max(find('episode', tmdb, season, episode), 0), 'title').get('title') or ''


def elsewhere(media, tmdb=None):
	"""What goes on where it was left in Kodi, and not in Lumen: before Lumen, or in another Kodi with the same library. [(when, tmdb, season,
	episode, percent, seconds the whole takes)], as history.paused() has them: the movies stopped halfway; of each show the episode stopped halfway,
	or the next one you have after the last one watched (percent 0). tmdb: of this title only. What Lumen's history knows something later about
	isn't there."""
	from lumen import history, show
	only, one = (' AND tmdb = ?', (str(tmdb),)) if tmdb else ('', ())
	table = 'movie' if media == 'movie' else 'episode JOIN show ON show.id = episode.show'
	rows = _read("SELECT tmdb, %s, seen, percent, played, length FROM %s WHERE tmdb GLOB '[0-9]*'%s" % (
		"'', ''" if media == 'movie' else 'season, number', table, only), one)
	if not any(played for *_, played, _ in rows):
		return []
	last, own = {}, {}  # when Lumen last had something of a title; the episodes it has as watched
	for key, at in show.watched_all(one or None).items():
		if (key[0] == 'movie') == (media == 'movie'):
			last[key[1]] = max(at, last.get(key[1], 0))
			if media != 'movie':
				own.setdefault(key[1], set()).add(key[2:])
	for at, title, *_ in history.paused(media):
		last[str(title)] = max(history.epoch(at), last.get(str(title), 0))
	titles, oldest = {}, time.time() - LATELY
	for title, season, number, watched, percent, played, length in rows:
		if media == 'movie' or season:  # specials don't count
			titles.setdefault(title, []).append((_when(played), season, number, watched, percent, length))
	out = []
	for title, some in titles.items():
		at, season, number, _, percent, length = max(some, key=lambda one: one[0])  # the last one played
		if at < oldest or at <= last.get(title, 0) + SLACK:
			continue
		if not history.STARTED <= percent < history.WATCHED:
			if media == 'movie':
				continue
			watched = own.get(title, set()) | {(s, e) for _, s, e, done, _, _ in some if done}
			after = min(((s, e) for _, s, e, *_ in some if watched and (s, e) > max(watched)), default=None)
			if not after:
				continue
			(season, number), percent, length = after, 0, 0
		out.append((history.iso(at), int(title), season, number, percent, length))
	return out


# --- The rows -------------------------------------------------------------------------------------------------------

ARTICLES = re.compile(r'^(the|an?|el|la|los|las|una?)\s+(?=\S)')


def alphabetical(title):
	plain = ''.join(c for c in unicodedata.normalize('NFD', title.casefold()) if not unicodedata.combining(c))
	return ARTICLES.sub('', plain.lstrip('¿¡"\'([ '))


# A movie or a show you have. id: Kodi's number (0: only a download of Lumen's, mine.py; below 0: only a file you identified); percent: how far a movie was watched; poster, fanart:
# Kodi's; added: when the last file of it came, to sort by; done: watched (a show: every episode you have)
Title = collections.namedtuple('Title', 'media tmdb title year id percent poster fanart added done')


def known(media):
	"""{tmdb: Title} of the library's movies or shows. Watched: here, on another device, or in Kodi before Lumen."""
	from lumen import history, show
	seen, titles = show.watched_all(), {}
	if media == 'movie':
		halfway = {str(p[1]): p[5] for p in history.paused('movie')} if history.leads() else {}
		for tmdb, title, year, added, played, percent, number, poster, fanart in _read(
				"SELECT tmdb, title, year, added, seen, percent, id, poster, fanart FROM movie WHERE tmdb GLOB '[0-9]*' ORDER BY id > 0, added, id"):
			done = bool(played) or history.key('movie', tmdb) in seen
			titles[tmdb] = Title(media, tmdb, title, year, number, halfway.get(tmdb) or (0 if done else percent), poster, fanart, (added, number), done)
		return titles
	for tmdb, title, year, number, poster, fanart, season, episode, added, played in _read(
			'SELECT tmdb, title, year, show.id, poster, fanart, season, number, added, seen FROM episode JOIN show ON show.id = episode.show '
			"WHERE tmdb GLOB '[0-9]*' ORDER BY show.id > 0"):
		done = bool(played) or not season or history.key('episode', tmdb, season, episode) in seen  # specials don't count
		before = titles.get(tmdb)
		last = (added, number)
		titles[tmdb] = Title(media, tmdb, title, year, number, 0, poster, fanart, max(before.added, last) if before else last,
		                     done and (not before or before.done))
	return titles


def sizes(media):
	"""{tmdb: (how big its files are together, how fine the best picture is)} of the library's movies or shows; 0 for what isn't known yet (Keeper.measure)."""
	joined = 'movie' if media == 'movie' else 'episode JOIN show ON show.id = episode.show'
	return {tmdb: (size or 0, lines or 0) for tmdb, size, lines in _read(
		"SELECT tmdb, SUM(size), MAX(lines) FROM %s JOIN measured USING (path) WHERE tmdb GLOB '[0-9]*' GROUP BY tmdb" % joined)}


def _measure(kind, number, path):
	"""(path, size, lines) of a file; None when it can't be reached now."""
	from lumen import files
	stamp = files._stamp(path)
	if not stamp:
		return None
	if kind == 'episode':  # a show doesn't say it
		return path, stamp[0], 0
	facts = files._known([path]).get(path) or files._by_name(path)
	if not files._lines(facts) and number > 0:  # Kodi knows it of what it has played
		facts = files._of_streams(_about('movie', number, 'streamdetails').get('streamdetails') or {})
	return path, stamp[0], files._lines(facts)


def originals():
	"""{(media, tmdb): the original title} of the library's movies and shows, where Kodi has one."""
	return {(media, tmdb): original for media, table in (('movie', 'movie'), ('tv', 'show')) for tmdb, original in _read(
		"SELECT tmdb, original FROM %s WHERE original != '' AND tmdb GLOB '[0-9]*'" % table)}


def begun(media):
	"""{tmdb} of the library's movies that Kodi has as watched, or of its shows with an episode that it has so."""
	return {tmdb for tmdb, in _read("SELECT tmdb FROM movie WHERE seen AND tmdb GLOB '[0-9]*'" if media == 'movie' else
	                                "SELECT DISTINCT tmdb FROM episode JOIN show ON show.id = episode.show WHERE seen AND tmdb GLOB '[0-9]*'")}


def _pick(media, mode):
	"""[Title] of the library's movies or shows. mode: recent (what was added last first), unwatched (the same, without those watched), all
	(by title)."""
	found = [title for title in known(media).values() if mode != 'unwatched' or not title.done]
	if mode == 'all':
		found.sort(key=lambda title: alphabetical(title.title))
	else:
		found.sort(key=lambda title: title.added, reverse=True)
	return found


def _address(picture):
	"""Kodi's image:// address of a picture as the address itself, at the size Lumen's cards take when it is TMDb's."""
	address = unquote(picture[8:].rstrip('/')) if picture.startswith('image://') and '@' not in picture else picture
	return address.replace('/t/p/original/', '/t/p/w500/')


def _own(title, whole=True):
	"""A title's details from what Kodi has (as sources._meta makes them), while TMDb's aren't there. whole: ask Kodi for more than the index has."""
	about = {}
	if whole and title.id > 0:
		kind = 'movie' if title.media == 'movie' else 'tvshow'
		about = _rpc('VideoLibrary.Get%sDetails' % ('Movie' if title.media == 'movie' else 'TVShow'), properties=[
			'plot', 'rating', 'genre', 'runtime', 'premiered', 'art'], **{kind + 'id': title.id}).get(kind + 'details') or {}
	art = {k: _address(v) for k, v in (about.get('art') or {}).items()}
	return {'media': title.media, 'tmdb_id': int(title.tmdb), 'title': title.title, 'translated': '', 'year': title.year, 'premiered': about.get('premiered') or '',
	        'plot': about.get('plot') or '', 'rating': round(float(about.get('rating') or 0), 1), 'votes': 0, 'genres': about.get('genre') or [],
	        'duration': about.get('runtime') or 0, 'status': '', 'seasons': 0, 'poster': art.get('poster') or title.poster or '',
	        'fanart': art.get('fanart') or title.fanart or '', 'clearlogo': art.get('clearlogo', ''), 'collection': None}


def _item(meta, title):
	from lumen import sources
	item = sources._item(meta)
	if title.percent:
		item['resume'] = [title.percent, 100]
	return item


def row(f, key, media, mode):
	"""A row's titles (refresh.build); f.more[key]: there are more than it holds."""
	from lumen import sources
	if not there():  # just added, or the service hasn't come to it yet
		build()
		_resolve(f)
	titles = _pick(media, mode)
	f.more[key] = len(titles) > sources.LIST_LIMIT
	titles = titles[:sources.LIST_LIMIT]
	metas = f.details_many([(media, title.tmdb) for title in titles])
	if keeper:
		keeper.look()
	return [_item(meta or _own(title), title) for meta, title in zip(metas, titles)]


def full(media, mode):
	"""A row's full list: every title, however many."""
	from lumen import refresh
	titles = _pick(media, mode)
	made = items(refresh.fetcher(), titles, FULL)
	return sorted(made, key=lambda i: alphabetical(i['label'])) if mode == 'all' else made  # as they are called here, not in Kodi


def items(f, titles, fetch):
	"""Titles (Title) as they are stored in a row. Those whose details aren't kept yet: TMDb is asked about the first `fetch` of them now, and the
	others show with what Kodi has until Keeper has fetched them."""
	kept = _kept(f, titles)
	missing = [(title.media, title.tmdb) for title in titles if (title.media, title.tmdb) not in kept][:fetch]
	if missing:
		kept.update((pair, meta) for pair, meta in zip(missing, f.details_many(missing)) if meta)
		f.meta.save()
	return [_item(kept.get((title.media, title.tmdb)) or _own(title, len(titles) <= FULL), title) for title in titles]


def late(media, tmdb):
	"""What the page of a movie or a show lacks when it was opened from a card that didn't have its details yet: {name: value} of lumen.movie.* or
	lumen.show.*. {} when there is nothing to add."""
	home, prefix = xbmcgui.Window(10000), 'lumen.movie.' if media == 'movie' else 'lumen.show.'
	if home.getProperty(prefix + 'id') != str(tmdb) or home.getProperty(prefix + 'plot') or home.getProperty(prefix + 'fanart'):
		return {}
	from lumen import cards, refresh
	label, props, _ = cards.facts(items(refresh.fetcher(), [Title(media, str(tmdb), '', 0, 0, 0, '', '', '', False)], 1)[0], cards.Look())
	if not props.get('plot') and not props.get('fanart'):
		return {}
	values = {'title': label, 'logo': props.get('clearlogo'), **{name: props.get(name) for name in ('translated', 'fanart', 'plot', 'year', 'genre', 'rating')}}
	if media == 'movie':
		values['runtime'] = props.get('mins')
	return {name: value for name, value in values.items() if value}


def _kept(f, titles):
	"""{(media, tmdb): its details} of the titles whose details are on disk, however old."""
	from lumen import lang
	keys = {(title.media, title.tmdb): lang.key('%s:%s' % (title.media, title.tmdb), titled=True) for title in titles}
	f._load(keys.values())
	return {pair: hit['d'] for pair, hit in ((pair, f.meta.get(key)) for pair, key in keys.items()) if hit}


def path(mode, media, title):
	"""The full list's address (the row's See all)."""
	return 'plugin://plugin.video.lumen/?' + urlencode({'action': 'library', 'media': media, 'mode': mode, 'title': title})


# --- The service ----------------------------------------------------------------------------------------------------

class Keeper:
	"""Keeps the index as Kodi's library is: Kodi tells what changed (told()), and now and then it is asked whether something did (check()).
	The work is a thread's, which ends when there is none left. Not while a video plays: that comes first."""

	def __init__(self, pause):
		if os.path.exists(FILE):
			try:
				_run(lambda con: None)  # an index from before Lumen's last update gets what this one reads
			except sqlite3.Error as e:
				log('not brought up to date: %s' % e, xbmc.LOGWARNING)
		self.pause = pause  # wait some seconds; true when the service ends
		self.lock, self.busy = threading.Lock(), False
		self.whole, self.some = False, set()  # what changed
		self.rows = False  # the filtered rows of Home have to be made again
		self.walk = False  # Kodi went through its folders: what did it leave out? (identify.py)
		self.looked, self.missing = None, []  # look(): what there was then; the titles to fetch, None: to be found out
		self.at = 0  # when that was
		self.sizes, self.away = False, set()  # measure(): the files' sizes are wanted; those that couldn't be reached

	def told(self, method, data):
		"""A notification of Kodi's library (servicemain.onNotification)."""
		what = method.partition('VideoLibrary.')[2]
		if what in ('OnScanFinished', 'OnCleanFinished', 'OnRefresh'):
			self.walk = self.walk or what != 'OnRefresh'
			self.change(whole=True)
		elif what in ('OnUpdate', 'OnRemove'):
			try:
				data = json.loads(data)
				item = data.get('item') or data
				kind, number = {'tvshow': 'show'}.get(item['type'], item['type']), int(item['id'])
			except (KeyError, TypeError, ValueError, AttributeError):
				return
			if kind in ('movie', 'show', 'episode') and number > 0:  # -1: a video that isn't in its library was stopped (here those have numbers too)
				self.change(some=(kind, number))

	def check(self):
		"""Has something changed that Kodi didn't tell? The service: some time after it starts, then every hour."""
		if not there() or time.time() - _state('made') > WHOLE or _state('count') != _now():
			self.change(whole=True)

	def look(self):
		"""A row of the library, or its tab, was made: every title's details are wanted on disk, for its full list to open at once."""
		from lumen import downloads
		now = have(), frozenset(job['id'] for job in downloads.status().get('jobs', []) if job['status'] == 'done')
		if self.looked != now or time.time() - self.at > DAILY:
			self.looked, self.missing, self.at = now, None, time.time()
			self.change()

	def measure(self):
		"""A list that says how big the files are was made (mine.py, files=1)."""
		if self._unmeasured() or self._unread():
			self.sizes = True
			self.change()

	def _unmeasured(self):
		return [one for one in _read(
			"SELECT 'movie', id, path FROM movie WHERE path != '' AND path NOT IN (SELECT path FROM measured) "
			"UNION ALL SELECT 'episode', id, path FROM episode WHERE path != '' AND path NOT IN (SELECT path FROM measured)") if one[2] not in self.away]

	def _unread(self):
		"""The movies Lumen downloaded of which nobody has looked yet what is in the file. How big they are is known."""
		from lumen import downloads, files
		some = {downloads.local_path(job): job for job in downloads.status().get('jobs', []) if job['status'] == 'done' and job['media'] == 'movie' and job.get('dest')}
		known = files._known(some) if some else {}
		return [files.Version(path, 0, '', True, {}, job['id']) for path, job in some.items() if path not in known and path not in self.away]

	def change(self, whole=False, some=None, rows=False):
		with self.lock:
			self.rows = self.rows or rows
			self.whole = self.whole or whole
			if some:
				self.some.add(some)
			if self.busy:
				return
			self.busy = True
		threading.Thread(target=self._work, name='lumen-library', daemon=True).start()

	def _work(self):
		try:
			while not self.pause(SETTLE):
				if xbmc.getCondVisibility('Library.IsScanningVideo | Player.HasVideo'):
					continue
				with self.lock:
					whole, some = self.whole or len(self.some) > SOME, self.some
					self.whole, self.some = False, set()
					if not (whole or some or self.rows or self.walk or self.missing or self.missing is None or self.sizes):
						self.busy = False
						return
				if whole or some:
					self._follow(whole, some)
				elif self.rows:
					self.rows = False
					self._rows()
				elif self.walk:
					self._left_out()
				elif self.missing or self.missing is None:
					self._fetch()
				else:
					self._sizes()
		except Exception:
			import traceback
			log('not followed: %s' % traceback.format_exc(), xbmc.LOGERROR)
			with self.lock:
				self.busy, self.missing, self.rows, self.sizes = False, [], False, False

	def _follow(self, whole, some):
		"""The index, and what is made from it."""
		from lumen import identify, movie, refresh, show
		goes_on = lambda: [sorted(elsewhere(media)) for media in ('movie', 'tv')]
		before, left, was = have(), goes_on(), _as_kodi_has(some)
		if whole:
			build()
			self.away.clear()
			self.looked = None  # details are forgotten after a month
			self.walk = self.walk or not identify.looked()
		else:
			update(some)
		_resolve(refresh.fetcher())
		spread(have() != before, goes_on() != left)
		if not whole:
			for media, tmdb, season, number, *_ in _as_kodi_has(some) ^ was:  # an open page of it, too
				if not show.is_watched(tmdb, season, number, kodi=False):  # else it is Lumen's history that the page has it from
					movie.played({'media': media, 'tmdb': tmdb, 'season': season, 'episode': number})

	def _rows(self):
		from lumen import refresh
		keys = refresh.own_keys()
		if keys:
			refresh.refresh(keys)

	def _left_out(self):
		"""The files Kodi left out of its library. Not while a video plays: again after it."""
		from lumen import identify
		self.walk, before, kodi = False, have(), xbmc.Monitor()
		if not identify.look(lambda: kodi.abortRequested() or xbmc.getCondVisibility('Player.HasVideo | Library.IsScanningVideo')):
			self.walk = True
			return
		adopt()
		changed = have() != before
		spread(changed, changed)
		identify.finished()

	def _sizes(self):
		"""Some of the files are measured; then the lists that say it load again."""
		from lumen import files, mine
		read = 0
		for version in self._unread():
			self.away.add(version.path)  # once is enough
			read += bool(files.facts_of(version, 'movie'))
		kodi, until, found = xbmc.Monitor(), time.monotonic() + MEASURES, []
		left = self._unmeasured()
		while left and time.monotonic() < until and not (kodi.abortRequested() or xbmc.getCondVisibility('Player.HasVideo')):
			one = left.pop(0)
			what = _measure(*one)
			if what:
				found.append(what)
			else:
				self.away.add(one[2])
		self.sizes = bool(left)
		if found:
			_run(lambda con: con.executemany('INSERT OR REPLACE INTO measured VALUES (?, ?, ?)', found))
		if found or read:
			mine.publish(force=True)

	def _fetch(self):
		"""TMDb's details of a few of the titles that have none on disk, or old ones where that matters; then what the Library tab goes by."""
		from lumen import browse, mine, refresh
		f = refresh.fetcher()
		first = self.missing is None
		if first:
			self.missing = browse.wanted(f)
			if self.missing:
				log('fetching the details of %d titles' % len(self.missing))
				return
		else:
			some, self.missing = self.missing[:AHEAD], self.missing[AHEAD:]
			if not browse.fetch(f, some):
				self.missing = []  # no connection
			f.meta.save()
		if not self.missing:
			learned = browse.learn(f)
			if learned or not first:
				mine.publish(force=True)  # the Library tab shows them
				self.rows = True


keeper = None  # the service's
