"""Home's rows as playlist files, which Kodi reads itself: a row loads in a few milliseconds, without Python (a plugin call
for each took 0.3 to 0.6 s of the box's processor), and Home has its rows at Kodi's start before the service runs.

In addon_data/plugin.video.lumen/rows:
  <row key>.<version>.m3u8  a row's cards (cards.py), each with row, the file's name: Home tells by it whether a list holds
                            what its slot shows now (build_home.py slot_var)
  index.m3u8                which file each row slot of Home shows, and its title: a list on Home (id 9900) loads it. An entry
                            for each slot: Movies 1, TV 1, Movies 2, TV 2... with path and row. A row without cards (nothing
                            in it, or not fetched yet: refresh.py publishes each one as it comes) has neither, and Home
                            leaves it out without loading it. hero marks the row of each page whose card the hero shows
                            while the focus is in the top bar; the page's first entry has turns when it goes through that
                            row's cards by itself (the Top 10); after: it has others below it
  index.<version>.m3u8      the same under a name of its own, given to Home as Window(Home).Property(lumen.rows) when it
                            changes: Kodi loads a list again when its path does. Same for a row's file
  state.json                what each file was made from: publish() writes only the rows that changed

An entry that Kodi doesn't play has a plain path (still()): Kodi 21 takes an entry's path apart each time the skin asks for one of
its properties as text, several times on every frame, and an address with options takes it ten times as long.

While a long press opens Kodi's own menu (Lumen settings > General) the rows are plugin calls (plugin.py action=widget): Kodi
offers Information, Play and the like only on cards with video details.
"""
import json
import os
import time
import zlib

import xbmc
import xbmcgui

from lumen import cards, config, lang, nav, rowstyles
from lumen.store import save

VERSION = 3  # bump when what a file holds changes, so that every row is written again
FOLDER = 'special://profile/addon_data/plugin.video.lumen/rows/'
NONE = 'none'  # a folder in it with nothing inside: a list that is given it loses its cards (build_home.py EMPTY_DIR)
PROPERTY = 'lumen.rows'
LINE = 3900  # bytes of a value: Kodi reads lines of up to 4094
FIRST = 3  # rows of each page written before the rest, when there are many to write (build_home.py ALWAYS: Home shows them)
HIDDEN = '#KODIPROP:node.visible=false\n#EXTINF:0,-\n/none\n'  # an entry Kodi leaves out
KEEP = 600  # seconds an old file stays: Home may be about to read it
NO_CARDS = {'path': '', 'title': '', 'row': ''}
PLUGIN = 'plugin://plugin.video.lumen/?action=widget&key=%s&v=%s'  # a row's cards by a plugin call (plugin.py)
PLAIN = str.maketrans('./\\', ',,,')


def clean(value):
	"""A value on one line of the file, cut to what Kodi reads."""
	line = str(value).replace('\r\n', '\n').replace('\r', '\n').replace('\n', '[CR]')
	raw = line.encode('utf-8')
	return line if len(raw) <= LINE else raw[:LINE].decode('utf-8', 'ignore')


def entry(label, path, props):
	if len(path.encode('utf-8')) > LINE:
		raise ValueError('path too long: %s' % path[:200])
	return ''.join('#KODIPROP:%s=%s\n' % (k, clean(v)) for k, v in props.items()) + '#EXTINF:0,%s\n%s\n' % (clean(label), path)


def still(path):
	"""A path for an entry that nothing plays or opens (the skin's clicks go by its properties), its own as the address was: Kodi finds
	the selected card again by it when a list loads anew."""
	return '/' + path.partition('?')[2].translate(PLAIN)


def plain():
	"""A long press opens Kodi's own menu (Lumen settings > General): cards with video details are wanted, so plugin calls."""
	return xbmc.getInfoLabel('Skin.String(lumen_longpress)') == 'kodi'


def row_name(key, version):
	"""What a row's cards say they are from, whoever makes them (a file, or plugin.py): Home compares it with the index's."""
	return '%s.%s' % (key, version)


class _Lock:
	"""One publish at a time: the service and plugin calls (a row edited, a title marked) can both be at it. Without file
	locks (Windows) the last one wins, as each index names only files that are there."""

	def __init__(self, folder):
		self.path = os.path.join(folder, 'lock')

	def __enter__(self):
		self.file = open(self.path, 'w')
		try:
			import fcntl
			fcntl.flock(self.file, fcntl.LOCK_EX)
		except (ImportError, OSError):
			pass

	def __exit__(self, *_):
		self.file.close()


class _Publisher:
	def __init__(self, rows, store):
		self.folder = os.path.join(store.base, 'rows')
		self.store = store
		self.mine = {row['key'] for page in config.PAGES for row in rows[page] if row['source'] == 'library'}
		self.large = {row['key'] for page in config.PAGES for row in rows[page] if rowstyles.of(row) == 'bill'}
		self.brief = {row['key'] for page in config.PAGES for row in rows[page] if rowstyles.of(row) == 'facts'}
		self.number = {row['key']: rowstyles.told_as(row) for page in config.PAGES for row in rows[page] if row['source'] == 'top10'}
		self.pages = [rows[page][:config.SLOTS] for page in config.PAGES]
		self.look = cards.Look()
		self.limit = config.row_limit()
		config._gui.clear()  # the service lives long: the interface's size as it is now
		self.plain = plain()
		self.local = config.local_only()
		if self.local:  # what is in Continue Watching goes by what you have, all of it: its cards needn't say so
			from lumen import mine
			self.mine.update(config.CONTINUE.values())
			self.have = zlib.crc32(','.join(sorted(mine.files())).encode())
		self.basis = [VERSION, self.look.lite, config.small_gui(), list(config.gui_font()), self.limit, lang.signature(), sorted(self.look.hidden), self.plain]

	def version(self):
		return '%x' % int(time.time() * 1000)

	def sign(self, key, ids):
		"""What a row's file depends on; ids: its titles' download ids."""
		return self.basis + [self.store.stamp(key), {i: list(self.look.badge(i)) for i in ids if i in self.look.jobs},
		                     [i for i in ids if i in self.look.own]] + ([self.have] if self.local and key in config.CONTINUE.values() else []) + (['brief'] if key in self.brief else []) + (
			[self.number[key]] if self.number.get(key, 'rank') != 'rank' else []) + (
			[self.look.guard, key in self.large] if key == config.CONTINUE['tv'] else [])  # its cards show stills

	def write(self, name, text):
		"""Whole or not at all: Kodi may be reading."""
		save(os.path.join(self.folder, name), text)

	def there(self, made):
		"""A row's file still exists (a plugin call needs none)."""
		return not made['path'].startswith(FOLDER) or os.path.exists(os.path.join(self.folder, made['path'][len(FOLDER):]))

	def build(self, key):
		"""Write a row's file: {'path', 'title' (as its titles were found: Because you watched...), 'ids', 'sign'}."""
		data = self.store.read_widget(key)
		row = cards.row(data, key, self.limit) if data else []
		if not row:
			return dict(NO_CARDS, sign=self.sign(key, []))
		ids = [i for i in (cards.job_id(it) for it in row) if i]
		made = {'title': data.get('title') or '', 'ids': ids, 'sign': self.sign(key, ids)}
		version = self.version()
		made['row'] = name = row_name(key, version)
		if self.look.guard:  # Hide episode spoilers: Continue Watching's pictures are blurred copies
			from lumen import spoilers
			spoilers.blurred([it['still'] for it in row if it.get('still')], xbmc.log)
		if not self.plain:
			try:
				self.write(name + '.m3u8', self.text(row, name, key in self.mine, key in self.brief, key in self.large, self.number.get(key, 'rank')))
				return dict(made, path=FOLDER + name + '.m3u8')
			except (OSError, ValueError) as e:
				xbmc.log('[lumen] row %s not written: %s' % (key, e), xbmc.LOGWARNING)
		return dict(made, path=PLUGIN % (key, version))

	def text(self, row, name, mine, brief, large=False, number='rank'):
		"""A row's file; name: row_name(); mine, brief, large, number: cards.facts()."""
		out = ['#EXTM3U\n']
		for it in row:
			label, props, _ = cards.facts(it, self.look, mine, brief, large, number)
			path = it['path']
			if it.get('mediatype') in ('movie', 'episode'):
				props['isplayable'] = 'true'  # for the remote's Play key
			else:
				path = still(path)
			out.append(entry(label, path, dict(props, row=name)))
		return ''.join(out + [HIDDEN] * (2 - len(row)))  # a playlist of one is no folder to Kodi

	@staticmethod
	def title(row, made):
		"""Built-in and default row titles are translated here (lang.t); the user's own names have no entry and stay."""
		return (made[row['key']]['title'] if row['source'] == 'because' else '') or lang.t(row['title'])

	def index(self, made):
		"""The index's text. made: {row key: build()'s}."""
		out, hero = ['#EXTM3U\n'], {}
		for page, rows in zip(config.PAGES, self.pages):
			full = [n for n, r in enumerate(rows) if made[r['key']]['path']]
			top = [n for n in full if rows[n]['source'] == 'top10']
			hero[page] = (top or full or [-1])[0], bool(top)
		for n in range(max(len(rows) for rows in self.pages)):
			for page, rows in zip(config.PAGES, self.pages):
				title, props = '-', {}
				if n < len(rows):
					row = rows[n]
					title = self.title(row, made)
					props.update((k, made[row['key']][k]) for k in ('path', 'row') if made[row['key']][k])
				if any(made[r['key']]['path'] for r in rows[n + 1:]):
					props['after'] = '1'
				if n == hero[page][0]:
					props['hero'] = '1'
				if n == 0 and hero[page][1]:
					props['turns'] = '1'
				out.append(entry(title, '/%s%d' % (page, n + 1), props))
		return ''.join(out)

	def show(self, made, state):
		"""Give Home the index if it changed (True then). Without the property Home reads index.m3u8: right after a start there
		is nothing to tell it."""
		home = xbmcgui.Window(10000)
		text = self.index(made)
		shown = home.getProperty(PROPERTY)
		try:
			with open(os.path.join(self.folder, 'index.m3u8'), encoding='utf-8') as f:
				same = f.read() == text
		except OSError:
			same = False
		if same and shown in ('', state.get('index')):
			return False
		name = 'index.%s.m3u8' % self.version()
		self.write(name, text)
		self.write('index.m3u8', text)
		state['index'] = FOLDER + name
		home.setProperty(PROPERTY, state['index'])
		nav.peek()
		return True

	def slots(self, made):
		"""The rows as a skin from before 0.6.0 finds them, until it is updated too: a plugin call and a title in Home's properties for
		each slot, and which row the hero goes through."""
		home = xbmcgui.Window(10000)
		for page, rows in zip(config.PAGES, self.pages):
			props = {'featured': next((str(n) for n, r in enumerate(rows, 1) if r['source'] == 'top10'), '')}
			for n in range(1, config.SLOTS + 1):
				row = rows[n - 1] if n <= len(rows) else None
				props['%d.title' % n] = self.title(row, made) if row else ''
				props['%d.path' % n] = PLUGIN % (row['key'], made[row['key']]['row'].rpartition('.')[2]) if row else ''
			for name, value in props.items():
				home.setProperty('lumen.%s.%s' % (page, name), value)

	def publish(self):
		"""True when rows appeared on Home, or went from it, or changed places."""
		try:
			with open(os.path.join(self.folder, 'state.json'), encoding='utf-8') as f:
				state = json.load(f)
		except (OSError, ValueError):
			state = {}
		before, index = state.get('rows') or {}, state.get('index')
		made, todo = {}, []
		for n in range(config.SLOTS):  # the first rows of both pages first
			for rows in self.pages:
				if n < len(rows):
					key = rows[n]['key']
					old = before.get(key)
					if old and old.get('sign') == self.sign(key, old.get('ids') or []) and self.there(old):
						made[key] = old
					else:
						todo.append((n, key))
		if len(todo) > 2 * FIRST:  # the first start, or Lite switched: what Home shows first, then the rest
			first = [key for n, key in todo if n < FIRST]
			made.update((key, self.build(key)) for key in first)
			waiting = {key: before[key] if key in before and self.there(before[key]) else NO_CARDS
			           for _, key in todo if key not in made}
			self.show(dict(made, **waiting), state)
			todo = [t for t in todo if t[1] in waiting]
		made.update((key, self.build(key)) for _, key in todo)
		if config.old_skin():
			self.slots(made)
		shown, showed = [[r['key'] for r in rows if made[r['key']]['path']] for rows in self.pages], state.get('shown')
		if self.show(made, state) or made != before:
			state.update(rows=made, shown=shown)
			self.write('state.json', json.dumps(state, ensure_ascii=False, separators=(',', ':')))
			self.prune({m['path'] for rows in (made, before) for m in rows.values()} | {state.get('index'), index})
		return shown != showed

	def prune(self, keep):
		"""Delete the files that neither this index nor the one before names, once they are KEEP old."""
		now = time.time()
		for f in os.scandir(self.folder):
			if f.name in ('index.m3u8', 'state.json', 'lock', NONE) or FOLDER + f.name in keep:
				continue
			try:
				if now - f.stat().st_mtime > KEEP:
					os.remove(f.path)
			except OSError:
				pass


def publish(rows, store):
	"""Write what changed in the configured rows (config.load) and show it on Home. Cheap when nothing did. When the files
	can't be written (a full disk) Home keeps the rows it has."""
	folder = os.path.join(store.base, 'rows')
	try:
		os.makedirs(os.path.join(folder, NONE), exist_ok=True)
		with _Lock(folder):
			moved = _Publisher(rows, store).publish()
	except OSError as e:
		xbmc.log('[lumen] rows not published: %s' % e, xbmc.LOGERROR)
		return
	if moved and config.in_front(10000):
		_follow()


def _follow():
	"""Rows came or went on the open Home. Kodi leaves the page where it was: when that happened above the row with the focus,
	another one is on screen. Focused again, it comes back."""
	xbmc.sleep(300)  # until Home has read the index
	try:
		focus = xbmcgui.Window(10000).getFocusId()
	except RuntimeError:  # nothing has it
		return
	if 1100 < focus < 1300:  # a row (tools/build_home.py)
		xbmc.executebuiltin('SetFocus(%d)' % focus)
