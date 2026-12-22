"""What TMDb said about titles, kept on disk: meta.db in the add-on's folder, an SQLite file with a line per record.

It used to be one JSON file (meta.json, about 4 MB after some weeks of use) that every page read and wrote whole. Now a page
reads the records it needs and writes those it fetched, and pages that load at once don't undo each other's.

Meta works like the dict it replaces (sources.Fetcher: get, [key] = record, pop); a record is {'t': when it was fetched,
'd': the data}. Records read or set stay in memory while the object lives; load() reads many at once, save() writes what
changed. Only a cache: a file that can't be read is started anew.
"""
import json
import os
import sqlite3
import time

KEEP = 30 * 86400  # seconds a record stays: out of date long before that (sources.META_TTL), but better than nothing offline
WAIT = 10  # seconds to wait for another call that is writing
MANY = 500  # keys per query: SQLite takes up to 999 values in one


class Meta:
	def __init__(self, base, log=None):
		self.path, self.old = os.path.join(base, 'meta.db'), os.path.join(base, 'meta.json')
		self.log = log or (lambda text: None)
		self.known = {}  # key: record, or None when there is none
		self.changed = set()

	# ---- as a dict -----------------------------------------------------

	def get(self, key, default=None):
		if key not in self.known:
			self.load([key])
		record = self.known.get(key)
		return default if record is None else record

	def __setitem__(self, key, record):
		self.known[key] = record
		self.changed.add(key)

	def pop(self, key, default=None):
		record = self.get(key, default)
		self[key] = None
		return record

	# ---- on disk -------------------------------------------------------

	def load(self, keys):
		"""Read the records of keys into memory. sources.Fetcher does it before its threads ask for them one by one."""
		keys = [k for k in dict.fromkeys(keys) if k not in self.known]
		if not keys:
			return
		found = {}
		for i in range(0, len(keys), MANY):
			part = keys[i:i + MANY]
			for key, t, d in self._run(lambda con: con.execute(
					'SELECT key, t, d FROM meta WHERE key IN (%s)' % ','.join('?' * len(part)), part).fetchall()) or ():
				try:
					found[key] = {'t': t, 'd': json.loads(d)}
				except ValueError:
					pass
		for key in keys:
			self.known.setdefault(key, found.get(key))

	def save(self):
		"""Write the records set since the last save."""
		changed, self.changed = self.changed, set()
		if not changed:
			return
		rows = [(k, self.known[k]['t'], _text(self.known[k]['d'])) for k in changed if self.known[k]]
		gone = [(k,) for k in changed if not self.known[k]]

		def write(con):
			con.executemany('INSERT OR REPLACE INTO meta VALUES (?, ?, ?)', rows)
			con.executemany('DELETE FROM meta WHERE key = ?', gone)
		self._run(write)

	def prune(self):
		"""Delete the records older than KEEP."""
		self._run(lambda con: con.execute('DELETE FROM meta WHERE t < ?', (time.time() - KEEP,)))

	def _run(self, work):
		"""work(connection) in one transaction. A connection for each: it belongs to the thread that made it, and the
		service lives long. None when the file can't be used now (busy, no space)."""
		for again in (True, False):
			con = None
			try:
				con = sqlite3.connect(self.path, timeout=WAIT)
				con.execute('PRAGMA synchronous=OFF')  # losing the last records in a power cut costs a few requests
				self._prepare(con)
				with con:
					return work(con)
			except sqlite3.OperationalError as e:
				self.log('titles kept on disk: %s' % e)
				return None
			except sqlite3.DatabaseError as e:  # not a database (any more)
				self.log('titles kept on disk: %s; starting anew' % e)
				con = con and con.close()
				for path in (self.path, self.path + '-journal'):
					try:
						os.remove(path)
					except OSError:
						pass
				if not again:
					return None
			finally:
				if con:
					con.close()

	def _prepare(self, con):
		"""The table, and once the records of the JSON file it replaces."""
		if con.execute('PRAGMA user_version').fetchone()[0]:
			return
		con.execute('BEGIN IMMEDIATE')  # one call does it, others wait for it
		if not con.execute('PRAGMA user_version').fetchone()[0]:
			con.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, t REAL, d TEXT)')
			con.executemany('INSERT OR REPLACE INTO meta VALUES (?, ?, ?)', self._from_json())
			con.execute('PRAGMA user_version = 1')
		con.commit()
		try:
			os.remove(self.old)
		except OSError:
			pass

	def _from_json(self):
		try:
			with open(self.old, encoding='utf-8') as f:
				records = json.load(f)
			since = time.time() - KEEP
			return [(k, v['t'], _text(v['d'])) for k, v in records.items() if isinstance(v, dict) and (v.get('t') or 0) > since]
		except (OSError, ValueError, AttributeError, KeyError):
			return []


def _text(data):
	return json.dumps(data, ensure_ascii=False, separators=(',', ':'))
