"""What you watched, where you stopped, and My List: Lumen's own copy of what MDBList has (history.db in the profile).

Everything in Lumen reads it here, so nothing waits for MDBList. A change made in Lumen (a mark, a video that stops, My List) is
written here first and shows at once; what MDBList has to be told goes into the outbox with it, in the same transaction, and is sent
right behind it, or when the network is back, in the order it happened. sync() brings the changes made elsewhere: one small question
(/sync/last_activities), and then only what moved: the journal of marks, the paused titles, My List.

It is there once Lumen is signed in to MDBList (account.py) and has been filled once: on(). Until then watched marks come from POV's
records, as show.py reads them; the tables here are like POV's, so the same questions do for both. While it is on, POV only plays:
  - pov_provider(): POV's Watched Status Provider goes from MDBList to POV's own list, or every play would be reported twice;
  - to_pov(): that list gets the titles stopped halfway, for POV's "Resume from...?".
Someone whose POV keeps what they watch on Trakt has their marks there: leads().

MDBList: a play within 12 hours of another of the same title is the same play to it, so sending one again does no harm.
"""
import calendar
import json
import os
import sqlite3
import threading
import time
from datetime import datetime, timezone
from urllib.parse import quote

import xbmc
import xbmcvfs

from lumen import account, config, net, paths, sources

FILE = os.path.join(paths.PROFILE, 'history.db')
POV_FILE = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.pov/watched.db')
TABLES = ('watched_status (db_type TEXT, media_id TEXT, season INTEGER, episode INTEGER, last_played TEXT, title TEXT, '
          'UNIQUE (db_type, media_id, season, episode))',
          'progress (db_type TEXT, media_id TEXT, season INTEGER, episode INTEGER, resume_point TEXT, curr_time TEXT, last_played TEXT, '
          'resume_id INTEGER, title TEXT, UNIQUE (db_type, media_id, season, episode))',
          'outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT, body TEXT, keys TEXT, at INTEGER)',
          'state (name TEXT PRIMARY KEY, value TEXT)')
WATCHED = 80  # % from which a title that stops counts as watched, as MDBList and POV have it
STARTED = 5  # and from which where it stopped is kept
AGE = {'upnext': 55 * 60, 'watchlist': 12 * 3600}  # seconds these are good for when nothing says they changed: episodes air
JOURNAL = 25 * 86400  # MDBList's journal goes back 30 days: after longer than this everything is fetched anew
RENEW = 27 * 86400  # and it forgets where a title was stopped after 30: told again before that
MANY = 1000  # records a page
SAME = 180  # seconds two times of one play may differ: Lumen's clock and MDBList's
MARK, PAUSE = '/sync/watched', '/scrobble/pause'
LIST = '/watchlist/items/add'
WAIT = 5  # seconds the page waits for MDBList to have a change (_told)
GIVE_UP = 2 * 86400  # a change MDBList's server fails on for this long is dropped: it holds up those behind it
THIS = 'db_type = ? AND media_id = ? AND season = ? AND episode = ?'  # _row's title

_net = threading.Lock()  # held while MDBList is asked or told: what is sent doesn't cross what is fetched
_refused = set()  # the keys of changes MDBList didn't take
_hopeless = False  # it couldn't be told, and that won't change within seconds: not signed in, or no calls left today


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] history: %s' % msg, level)


def epoch(when):
	"""'2026-12-10T20:31:00.000Z' as an epoch, 0 when it isn't one (time.strptime takes ten times as long)."""
	try:
		return calendar.timegm(tuple(int(when[a:b]) for a, b in ((0, 4), (5, 7), (8, 10), (11, 13), (14, 16), (17, 19))))
	except (TypeError, ValueError):
		return 0


def iso(at):
	return datetime.fromtimestamp(at, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def key(media, tmdb, season=None, episode=None):
	return ('movie', str(tmdb)) if media == 'movie' else ('episode', str(tmdb), int(season or 0), int(episode or 0))


def _row(k):
	return k if k[0] == 'episode' else (k[0], k[1], '', '')


# --- The file -----------------------------------------------------------------------------------------------------

def _run(work):
	"""work(connection) in one transaction, on a connection of its own (it belongs to the thread that made it)."""
	for again in (True, False):
		con = None
		try:
			os.makedirs(os.path.dirname(FILE), exist_ok=True)
			con = sqlite3.connect(FILE, timeout=10)
			if not con.execute('PRAGMA user_version').fetchone()[0]:
				for table in TABLES:
					con.execute('CREATE TABLE IF NOT EXISTS ' + table)
				con.execute('PRAGMA user_version = 1')
				con.commit()
			with con:
				con.execute('BEGIN IMMEDIATE')  # what work reads is still so when it writes
				return work(con)
		except sqlite3.DatabaseError as e:
			if type(e) is not sqlite3.DatabaseError:  # busy, no space...
				raise
			# Not a database (any more): MDBList has it all
			log('%s; starting anew' % e, xbmc.LOGWARNING)
			if con:
				con.close()
			con = None
			wipe()
			if not again:
				raise
		finally:
			if con:
				con.close()


def read(ask, missing):
	"""ask(connection) without changing anything; missing when it can't be read."""
	con = None
	try:  # not mode=ro: after a power cut in the middle of a change SQLite has to undo that first
		con = sqlite3.connect('file:%s?mode=rw' % quote(FILE), uri=True, timeout=5)
		return ask(con)
	except sqlite3.Error:
		return missing
	finally:
		if con:
			con.close()


def on():
	"""Lumen has its own copy: it has been filled once."""
	return os.path.exists(FILE) and bool(read(lambda con: _get(con, 'whole'), None))


def leads():
	"""Lumen's pages take the watched marks from here: always while it is on, except where POV keeps them on Trakt."""
	return _provider() != '1' and on()


def pov_keeps():
	"""POV keeps its own list, by the user's choice: not because Lumen set it so."""
	return _provider() == '0' and not os.path.exists(paths.state('pov_watched_switched'))


def _provider():
	"""POV's Watched Status Provider: 0 POV, 1 Trakt, 2 MDBList; None without POV."""
	try:
		return config.pov_setting('watched_indicators') or '0'
	except RuntimeError:
		return None


def _get(con, name, missing=None):
	found = con.execute('SELECT value FROM state WHERE name = ?', (name,)).fetchone()
	return json.loads(found[0]) if found else missing


def _set(con, **values):
	con.executemany('INSERT OR REPLACE INTO state VALUES (?, ?)', [(k, json.dumps(v, separators=(',', ':'))) for k, v in values.items()])


def _stale(con, name):
	"""Have the next one who wants it ask MDBList for it."""
	kept = _get(con, name)
	if kept:
		_set(con, **{name: [kept[0], 0]})


def wipe():
	for path in (FILE, FILE + '-journal'):
		try:
			os.remove(path)
		except OSError:
			pass


def forget():
	"""Signed out: nothing of the account stays."""
	with _net:  # not in the middle of a sync, which would write it again
		wipe()
	pov_provider()


def owner(user):
	"""Lumen is about to be signed in as this MDBList user (their number, '' when it isn't known): a copy of someone else's goes, with
	what MDBList was still to be told about them."""
	if os.path.exists(FILE) and (not user or read(lambda con: _get(con, 'user'), None) != user):
		wipe()
	if user:
		_run(lambda con: _set(con, user=user))


# --- What is there ------------------------------------------------------------------------------------------------

def watched():
	"""{key: when} of everything watched."""
	return read(lambda con: {key(kind, tmdb, s, e): epoch(when) for kind, tmdb, s, e, when in con.execute(
		'SELECT db_type, media_id, season, episode, last_played FROM watched_status')}, {})


def titles(media):
	"""[tmdb id] of the movies watched, or of the shows with an episode watched, the last one first."""
	return read(lambda con: [int(i) for i, _ in con.execute(
		'SELECT media_id, MAX(last_played) AS at FROM watched_status WHERE db_type = ? GROUP BY media_id ORDER BY at DESC',
		('movie' if media == 'movie' else 'episode',))], [])


def shows():
	"""{show: ((season, episode) furthest watched, when one was last)}, specials aside."""
	return read(lambda con: {int(i): (divmod(last, 100000), when) for i, last, when in con.execute(
		"SELECT media_id, MAX(season * 100000 + episode), MAX(last_played) FROM watched_status "
		"WHERE db_type = 'episode' AND season > 0 GROUP BY media_id")}, {})


def paused(media):
	"""[(when, tmdb id, season, episode, episode's name, percent, seconds the whole takes)] of the titles stopped halfway."""
	def ask(con):
		found = []
		for tmdb, s, e, name, percent, seconds, when in con.execute(
				'SELECT media_id, season, episode, title, resume_point, curr_time, last_played FROM progress WHERE db_type = ?',
				('movie' if media == 'movie' else 'episode',)):
			percent = float(percent)
			found.append((when, int(tmdb), s, e, name or '', percent, round(float(seconds or 0) * 100 / percent) if percent else 0))
		return found
	return read(ask, [])


def stopped_at(k):
	"""How far into a title the last play got, in percent; 0 when it isn't stopped halfway."""
	found = read(lambda con: con.execute('SELECT resume_point FROM progress WHERE ' + THIS, _row(k)).fetchone(), None)
	return float(found[0]) if found else 0


def going_on(show):
	"""The episode of a show it was last stopped halfway in, (season, episode, percent), unless one has been watched since; else None."""
	def ask(con):
		at = con.execute("SELECT season, episode, resume_point, last_played FROM progress WHERE db_type = 'episode' AND media_id = ? "
		                 "ORDER BY last_played DESC LIMIT 1", (str(show),)).fetchone()
		if not at:
			return None
		since = con.execute("SELECT MAX(last_played) FROM watched_status WHERE db_type = 'episode' AND media_id = ?", (str(show),)).fetchone()[0]
		return None if epoch(since) > epoch(at[3]) else (at[0], at[1], float(at[2]))
	return read(ask, None)


def upnext(ask):
	"""[(when the show was last watched, show, season, episode, name, minutes)]: MDBList's next episodes, and when it was asked for
	them. ask(path): MDBList; when it can't be asked now, what it said last."""
	return _kept('upnext', lambda: [
		(r.get('last_watched_at') or '', _tmdb(r.get('show')), ep.get('season'), ep.get('episode'), ep.get('title') or '', ep.get('runtime') or 0)
		for r in ask('/upnext?limit=100').get('items') or [] for ep in [r.get('next_episode') or {}]])


def mylist(ask, media):
	"""[tmdb id] of My List (MDBList's watchlist), the last one added first."""
	def fetch():
		answer, out = ask('/watchlist/items?limit=500'), {}
		for kind, name in (('movie', 'movies'), ('tv', 'shows')):
			rows = sorted(answer.get(name) or [], key=lambda r: r.get('watchlisted_at') or '', reverse=True)
			out[kind] = [int(i) for i in (r.get('id') or _tmdb(r) for r in rows) if i]
		return out
	return _kept('watchlist', fetch)[0][media]


def in_mylist(media, tmdb):
	"""Whether a title is in My List as it is kept here; None when it isn't kept yet."""
	kept = read(lambda con: _get(con, 'watchlist'), None)
	return int(tmdb) in kept[0][media] if kept else None


def _kept(name, fetch):
	"""[what fetch() gave, when], again once it is AGE old or sync() found it changed."""
	kept = read(lambda con: _get(con, name), None)
	if kept and 0 <= time.time() - kept[1] < AGE[name]:
		return kept
	try:
		found = [None, time.time()]
		found[0] = fetch()
	except Exception as e:
		if not kept:
			raise
		log('%s not asked: %s' % (name, e))
		return kept

	def work(con):
		if name in _unsent(con):  # changed here, and MDBList doesn't know yet
			return _get(con, name) or found
		_set(con, **{name: found})
		return found
	return _run(work)


# --- Changes made here --------------------------------------------------------------------------------------------

def mark(plays, wait=0):
	"""{key: when} have been watched. wait: for MDBList to have it, and what is returned (_told)."""
	_run(lambda con: _mark(con, plays))
	return _told(plays, wait)


def _mark(con, plays):
	con.executemany('INSERT OR REPLACE INTO watched_status VALUES (?, ?, ?, ?, ?, ?)', [_row(k) + (iso(at), '') for k, at in plays.items()])
	con.executemany('DELETE FROM progress WHERE ' + THIS, [_row(k) for k in plays])
	for body, keys in _bodies(plays):
		_queue(con, MARK, body, keys)


def unmark(keys, wait=0):
	def work(con):
		con.executemany('DELETE FROM watched_status WHERE ' + THIS, [_row(k) for k in keys])
		for body, some in _bodies(dict.fromkeys(keys)):
			_queue(con, '/sync/watched/remove', body, some)
	_run(work)
	return _told(keys, wait)


def _bodies(plays):
	"""[(what MDBList is told, the keys in it)]: 100 movies, or 20 shows, at a time."""
	films, series = [], {}
	for k, at in plays.items():
		when = {'watched_at': iso(at)} if at else {}
		if k[0] == 'movie':
			films.append((dict(when, ids={'tmdb': int(k[1])}), k))
		else:
			series.setdefault(k[1], {}).setdefault(k[2], []).append((dict(when, number=k[3]), k))
	out = []
	for i in range(0, len(films), 100):
		some = films[i:i + 100]
		out.append(({'movies': [body for body, _ in some]}, [k for _, k in some]))
	series = list(series.items())
	for i in range(0, len(series), 20):
		some = series[i:i + 20]
		out.append(({'shows': [{'ids': {'tmdb': int(tmdb)}, 'seasons': [{'number': s, 'episodes': [body for body, _ in eps]} for s, eps in seasons.items()]}
		                       for tmdb, seasons in some]}, [k for _, seasons in some for eps in seasons.values() for _, k in eps]))
	return out


def stopped(play):
	"""A video stopped (the service's player monitor): {'media', 'tmdb', 'season', 'episode', 'percent', 'total', 'title'}. True when
	that changes something."""
	k, percent = key(play['media'], play['tmdb'], play.get('season'), play.get('episode')), play.get('percent') or 0
	if percent >= WATCHED:
		if not play.get('marked'):  # while it still played (servicemain Player.sample)
			mark({k: time.time()})
	elif percent >= STARTED:
		pause(k, percent, play.get('total') or 0, play.get('title') or '')
	else:
		return False
	return True


def pause(k, percent, total=0, name=''):
	"""Keep where a title stopped: percent of total seconds."""
	def work(con):
		con.execute('INSERT OR REPLACE INTO progress VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', _row(k) + (
			str(round(percent, 1)), str(round(total * percent / 100)), iso(time.time()), int(time.time()), name))
		_queue_pause(con, k, percent)
	_run(work)
	_told()


def _queue_pause(con, k, percent):
	if k[0] == 'movie':
		body = {'movie': {'ids': {'tmdb': int(k[1])}}}
	else:
		body = {'show': {'ids': {'tmdb': int(k[1])}, 'season': {'number': k[2], 'episode': {'number': k[3]}}}}
	_queue(con, PAUSE, dict(body, progress=round(float(percent), 1)), [k])


def listed(media, tmdb, add, wait=0):
	"""Put a title in My List, or take it out."""
	tmdb = int(tmdb)

	def work(con):
		kept = _get(con, 'watchlist')
		if kept:
			ids = [i for i in kept[0][media] if i != tmdb]
			kept[0][media] = [tmdb] + ids if add else ids
			_set(con, watchlist=kept)
		_queue(con, LIST if add else '/watchlist/items/remove', {'movies' if media == 'movie' else 'shows': [{'tmdb': tmdb}]}, ['watchlist'])
	_run(work)
	return _told(['watchlist'], wait)


def renew():
	"""Tell MDBList again where titles were stopped before it forgets them (it keeps them 30 days). The service, once a day."""
	def work(con):
		old = [(key(*r[:4]), r[4]) for r in con.execute('SELECT db_type, media_id, season, episode, resume_point, resume_id FROM progress')
		       if r[5] < time.time() - RENEW]
		waits = _unsent(con)
		old = [(k, percent) for k, percent in old if k not in waits]
		for k, percent in old:
			_queue_pause(con, k, percent)
		return len(old)
	told = _run(work) if on() else 0
	if told:
		log('%d titles stopped halfway told again' % told)
		_told()
	return told


# --- The outbox ---------------------------------------------------------------------------------------------------

def _queue(con, path, body, keys):
	_refused.difference_update(keys)
	con.execute('INSERT INTO outbox (path, body, keys, at) VALUES (?, ?, ?, ?)', (
		path, json.dumps(body, separators=(',', ':')), json.dumps(keys, separators=(',', ':')), int(time.time())))


def _keys(kept):
	return {tuple(k) if isinstance(k, list) else k for k in kept}


def _unsent(con):
	"""The keys of what MDBList hasn't been told yet: what it says about those is out of date."""
	return {k for keys, in con.execute('SELECT keys FROM outbox') for k in _keys(json.loads(keys))}


def waiting():
	"""How many changes MDBList hasn't been told."""
	return read(lambda con: con.execute('SELECT COUNT(*) FROM outbox').fetchone()[0], 0) if os.path.exists(FILE) else 0


def _told(keys=(), wait=0):
	"""After a change: POV's list, and MDBList, in the background when this is the service (else it finds it within seconds). wait: seconds to
	wait for MDBList to have the change to these keys: 'told', 'refused' (it answered no), or 'later' (it can't be reached, or hasn't answered yet:
	it stays in the outbox, and what is being sent goes on). What fails sooner is tried again until then."""
	to_pov()

	def begin():
		sends = threading.Thread(target=send, name='lumen-outbox', daemon=True)
		sends.start()
		return sends
	sends = begin() if config.service else None
	keys, end = set(keys), time.monotonic() + wait
	while wait:
		done = sends and not sends.is_alive()  # before the outbox is read: what it sent last is seen then
		waits = read(_unsent, None)
		if waits is not None and not keys & waits:
			return 'refused' if keys & _refused else 'told'
		if time.monotonic() >= end or done and _hopeless:
			return 'later'
		if done and time.monotonic() + 1 < end:
			time.sleep(1)
			sends = begin()
		time.sleep(.05)


def send():
	"""Tell MDBList what waits. True when nothing does any more."""
	with _net:
		return _send()


def _send():
	global _hopeless
	_hopeless = False
	while True:
		first = read(lambda con: con.execute('SELECT id, path, body, keys, at FROM outbox ORDER BY id LIMIT 1').fetchone(), None)
		if not first:
			return True
		number, path, body, keys, at = first
		doubt = False
		try:
			answer = _ask(path, json.loads(body), 0)
			if any(((answer or {}).get('not_found') or {}).values()):
				log('MDBList knows not all of %s: %s' % (path, answer['not_found']), xbmc.LOGWARNING)
				if path in (MARK, LIST):  # what it is to forget it needn't know
					_refused.update(_keys(json.loads(keys)))
		except net.error.HTTPError as e:
			if e.code in (401, 408, 429) or e.code >= 500 and time.time() - at < GIVE_UP:
				log('not sent yet: %s' % e)
				_hopeless = e.code in (401, 429)
				return False
			if e.code != 409:  # 409: it had that already
				log('MDBList refused %s: %s' % (path, e), xbmc.LOGWARNING)
				doubt = True  # what is here may not be what it has: fetched anew
				_refused.update(_keys(json.loads(keys)))
		except (sources.RateLimited, sources.NoAccount, OSError, ValueError) as e:
			log('not sent yet: %s' % e)
			_hopeless = isinstance(e, (sources.RateLimited, sources.NoAccount))
			return False

		def done(con):
			con.execute('DELETE FROM outbox WHERE id = ?', (number,))
			if doubt:
				_set(con, doubt=True)
			if path == PAUSE:
				con.executemany('UPDATE progress SET resume_id = ? WHERE ' + THIS, [(int(time.time()),) + _row(k) for k in _keys(json.loads(keys))])
			elif path == MARK:
				_stale(con, 'watchlist')  # MDBList takes a title out of it once it has been watched
		_run(done)


def _ask(path, body=None, reserve=sources.RESERVE_CONTINUE):
	return sources.mdblist_call(account.token(), path, body, reserve)


# --- Changes made elsewhere ---------------------------------------------------------------------------------------

def need(reserve=sources.RESERVE_CONTINUE):
	"""Before the first use: fill it."""
	if not on():
		sync(reserve)


def sync(reserve=sources.RESERVE_CONTINUE):
	"""Bring what changed on MDBList since the last time. Returns what did: some of watched, paused, watchlist. Raises when MDBList
	can't be asked, or RateLimited."""
	with _net:
		_send()
		moved = _ask('/sync/last_activities', reserve=reserve)
		seen, since, doubt = read(lambda con: (_get(con, 'seen'), _get(con, 'since', 0), _get(con, 'doubt')), (None, 0, None))
		new = lambda *names: not seen or any(moved.get(n) != seen.get(n) for n in names)
		now = epoch(moved.get('server_time')) or time.time()
		changed, all_of_it = set(), not on() or doubt or now - since > JOURNAL
		if all_of_it or new('journal_at', 'watched_at', 'episode_watched_at'):
			if all_of_it or not _journal(since, reserve, changed):
				_all(reserve)
				changed.add('watched')
		if all_of_it or new('paused_at', 'episode_paused_at'):
			_paused(reserve, changed)
		if new('watchlisted_at'):
			changed.add('watchlist')

		def keep(con):
			if not _unsent(con):  # else what came in about those was left out: asked for again the next time
				_set(con, seen=moved, since=now, doubt=False)
			for name, why in (('watchlist', 'watchlist'), ('upnext', 'watched')):
				if why in changed:
					_stale(con, name)
		_run(keep)
		if not account.signed_in():  # signed out meanwhile, and all this forgotten: again
			wipe()
			return set()
	if 'paused' in changed or all_of_it:
		to_pov()
	mylist(lambda path: _ask(path, reserve=reserve), 'movie')  # both kinds; asked for only when that is due
	if changed:
		log('changed on MDBList: %s' % ', '.join(sorted(changed)))
	return changed


def _pages(path, reserve, **first):
	"""The answers of a list that comes in pages; first: what only the first question has."""
	more = ''.join('&%s=%s' % (k, quote(str(v), safe='')) for k, v in first.items())
	seen = 0
	for _ in range(500):
		answer = _ask('%s&limit=%d%s' % (path, MANY, more), reserve=reserve)
		yield answer
		page = answer.get('pagination') or {}
		seen += MANY
		if page.get('next_cursor'):
			more = '&cursor=' + quote(str(page['next_cursor']), safe='')
		elif page.get('has_more'):  # as it was before there were cursors
			more = '&offset=%d' % seen
		else:
			return
	raise ValueError('no end of %s' % path)


def _all(reserve):
	"""Everything watched, in place of what is here."""
	rows = {}
	for page in _pages('/sync/watched?extended=ids_only', reserve):
		for m in page.get('movies') or []:
			tmdb = m.get('tmdb') or _tmdb(m.get('movie'))
			if tmdb:
				rows[key('movie', tmdb)] = m.get('last_watched_at') or ''
		for e in page.get('episodes') or []:
			ep = e if 'show' in e else e.get('episode') or {}
			show = ep.get('show')
			tmdb = _tmdb(show) if isinstance(show, dict) else show
			number = ep.get('number') if isinstance(show, dict) else ep.get('episode')
			if tmdb and number is not None:
				rows[key('episode', tmdb, ep.get('season'), number)] = e.get('last_watched_at') or ''

	def work(con):
		unsent = _unsent(con)
		mine = [r for r in con.execute('SELECT * FROM watched_status') if key(*r[:4]) in unsent]
		con.execute('DELETE FROM watched_status')
		con.executemany('INSERT INTO watched_status VALUES (?, ?, ?, ?, ?, ?)',
		                [_row(k) + (when, '') for k, when in rows.items() if k not in unsent] + mine)
		_set(con, whole=True)
	_run(work)
	log('%d watched' % len(rows))


def _tmdb(title):
	return ((title or {}).get('ids') or {}).get('tmdb')


def _journal(since, reserve, changed):
	"""The marks set and removed since then. False when MDBList no longer knows."""
	rows = []
	for page in _pages('/sync/journal?statuses=partial', reserve, since=iso(since - SAME)):
		if page.get('requires_full_sync'):
			return False
		rows += [r for r in page.get('journal') or [] if r.get('category') == 'watched' and r.get('item_type') in ('movie', 'episode') and _tmdb(r)]

	gone = set()

	def work(con):
		unsent = _unsent(con)
		for r in sorted(rows, key=lambda r: r.get('action_at') or ''):
			k = key(r['item_type'], _tmdb(r), r.get('season'), r.get('episode'))
			if k in unsent:
				continue
			here = con.execute('SELECT last_played FROM watched_status WHERE ' + THIS, _row(k)).fetchone()
			if r.get('status') == 'added':
				when = r.get('value_at') or r.get('action_at') or ''
				if here and abs(epoch(here[0]) - epoch(when)) <= SAME:
					continue  # Lumen's own mark, coming back
				gone.discard(k)
				con.execute('INSERT OR REPLACE INTO watched_status VALUES (?, ?, ?, ?, ?, ?)', _row(k) + (when, ''))
			elif here:
				con.execute('DELETE FROM watched_status WHERE ' + THIS, _row(k))
				gone.add(k)
			else:
				continue
			changed.add('watched')
	_run(work)
	if gone:  # Kodi's library too, or it would still count as watched here
		from lumen import library
		for k in gone:
			library.mark(k[0], k[1], *(k[2:] or (None, None)), False)
	return True


def _paused(reserve, changed):
	"""The titles stopped halfway, in place of what is here."""
	answer = _ask('/sync/playback', reserve=reserve)
	rows = {}
	for i in answer if isinstance(answer, list) else answer.get('items') or []:
		film = i.get('type') == 'movie'
		tmdb, ep, percent = _tmdb(i.get('movie' if film else 'show')), i.get('episode') or {}, float(i.get('progress') or 0)
		if tmdb and percent > 0:
			seconds, at = (i.get('runtime') or 0) * 60 * percent / 100, i.get('paused_at') or ''
			rows[key('movie' if film else 'episode', tmdb, ep.get('season'), ep.get('number'))] = (
				str(round(percent, 1)), str(round(seconds)), at, epoch(at), ep.get('title') or ep.get('name') or '')

	def work(con):
		unsent, here = _unsent(con), {key(*r[:4]): r[4:] for r in con.execute('SELECT * FROM progress')}
		new = {k: r for k, r in here.items() if k in unsent}
		for k, r in rows.items():
			old = here.get(k)
			if k in unsent:
				continue
			if old and abs(old[3] - r[3]) <= SAME and abs(float(old[0]) - float(r[0])) < 1:  # what Lumen told it: that to the second
				new[k] = (old[0], old[1] if float(old[1] or 0) else r[1], old[2], r[3], old[4] or r[4])
			else:
				new[k] = r
				changed.add('paused')
		if set(here) - set(new):
			changed.add('paused')
		con.execute('DELETE FROM progress')
		con.executemany('INSERT INTO progress VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', [_row(k) + tuple(r) for k, r in new.items()])
	_run(work)


# --- POV ----------------------------------------------------------------------------------------------------------

def to_pov():
	"""Where titles were stopped, to POV's own list: its "Resume from...?" when it plays one. What else it has there stays, except for
	titles watched since, and those that came from here."""
	if _provider() != '0' or not on() or not os.path.exists(POV_FILE):
		return
	con = None
	try:
		rows, seen, gave = read(lambda c: (c.execute('SELECT * FROM progress').fetchall(), {key(*r) for r in c.execute(
			'SELECT db_type, media_id, season, episode FROM watched_status')}, _keys(_get(c, 'pov', []))), (None, None, None))
		if rows is None:
			return
		con = sqlite3.connect(POV_FILE, timeout=5)
		with con:
			there = [r for r in con.execute('SELECT db_type, media_id, season, episode FROM progress')]
			con.executemany('DELETE FROM progress WHERE ' + THIS, [r for r in there if key(*r) in seen or key(*r) in gave])
			con.executemany('INSERT OR REPLACE INTO progress VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', [
				r[:6] + (datetime.fromtimestamp(epoch(r[6])).strftime('%Y-%m-%d %H:%M:%S'), 0, r[8]) for r in rows])
		now = [key(*r[:4]) for r in rows]
		if set(now) != gave:
			_run(lambda c: _set(c, pov=now))
	except sqlite3.Error as e:  # POV hasn't made it yet, or is writing: the next change does it
		log('POV not told where titles stopped: %s' % e)
	finally:
		if con:
			con.close()


def pov_provider():
	"""While Lumen keeps the history, POV's Watched Status Provider isn't MDBList but POV itself; when it no longer does, MDBList again,
	if Lumen was what changed it. The service, and on signing in and out."""
	import xbmcaddon
	marker, now = paths.state('pov_watched_switched'), _provider()
	if now is None:
		return
	if on():
		if now == '2':
			xbmcaddon.Addon('plugin.video.pov').setSetting('watched_indicators', '0')
			with open(marker, 'w') as f:
				f.write('1')
			log("POV's Watched Status Provider is POV now (it was MDBList)")
			to_pov()
	elif os.path.exists(marker):
		if now == '0':
			xbmcaddon.Addon('plugin.video.pov').setSetting('watched_indicators', '2')
			log("POV's Watched Status Provider is MDBList again")
		os.remove(marker)
