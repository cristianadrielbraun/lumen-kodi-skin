"""Manage rows (Lumen settings > Home > Rows): the rows of Movies, TV Shows and Music (music.py), while Home has that tab, on a small drawing of their page, where they get their style, are moved,
renamed and removed, and new ones are added. The window is the skin's script-lumen-rows.xml (tools/build_manage_rows.py), which says what the properties are.

What is changed is kept at once (config.save), but Home gets it as the window closes: all of it then, and the skin, which is loaded again when a style
changed, only once. The titles of a row that is added are fetched meanwhile, one row after the other, by a thread that may go on after that."""
import queue
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, manager, music, refresh, rowstyles, stage
from lumen.lang import t

XML = 'script-lumen-rows.xml'
# keep in sync with tools/build_manage_rows.py
PLACE, FIRST, ADD, TABS, STYLES, MORE, MOVE, RENAME, REMOVE = 21, 100, 199, {30: 'movie', 31: 'tv', 32: 'music'}, 50, 60, 41, 42, 43
ROOM = {'poster': 198, 'wide': 180, 'unfold': 198, 'spine': 198, 'bill': 336, 'logo': 128, 'facts': 198, 'double': 246, 'num': 198,
	'cover': 198, 'round': 198, 'vinyl': 198, 'shelf': 198, 'stage': 336, 'tracks': 198, 'twin': 246, 'rank': 198, 'songs': 198}
TOP, PAGE, SLOT, LAST = 206, 788, max(ROOM.values()), 104  # over the rows; how much of the page is seen; a row's button, and Add a row's, are as tall
LEAST, PARTS, TURNS = min(ROOM.values()), ('top', 'high', 'low', 'end'), 3  # the ring
FROM = {'continue': 'Always the first row', 'library': 'From your library', 'mdblist': 'A list from MDBList'}
WORDS = {'title': 'Manage rows', 'movies': 'Movies', 'shows': 'TV Shows', 'music': 'Music', 'add': 'Add a row', 'move': 'Move', 'rename': 'Rename', 'remove': 'Remove',
         'hint': 'Up and Down move the row, OK leaves it there'}
BACK = xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU
ENDS = {'movie': 'It goes to the end of Movies', 'tv': 'It goes to the end of TV Shows', 'music': 'It goes to the end of Music'}
NAMES = {key: name for key, name, _ in (*rowstyles.STYLES, *music.STYLES)}
ABOUT = {key: text for key, _, text in (*rowstyles.STYLES, *music.STYLES)}


def looks(row):
	"""What knows about a row's styles."""
	return music if 'kind' in row else rowstyles


def style_of(row):
	return looks(row).of(row)


def origin(row):
	if 'kind' not in row:
		return t(FROM.get(row['source'], 'A row Lumen makes'))
	return t('From %s') % row['by'] if row['kind'] == 'addon' else t(FROM['continue'] if row['kind'] == 'recent' else FROM['library'])


class Builder(stage.Stage):
	mark = 'b.'
	lock = threading.RLock()  # Kodi calls onFocus, onClick and onAction from this script's thread, and also while a dialog that one of them opened is there
	page, at, moving, trying, started = 'movie', FIRST, None, False, False
	shown, off = (None, []), 0  # move(), scroll()
	inside, ways, turned, rest = False, None, 0, None  # ring(): whether it is seen, how its parts go on, which turn is next, and rested() to come
	changed, after, waits = False, None, ()  # after: what to do once this is closed

	def onInit(self):
		if self.started:
			return
		self.started, self.choices, self.offers = True, [], []
		self.begin()
		opened = time.time()
		with self.together():
			for key, text in WORDS.items():
				self.say(key, t(text))
			self.say('open', '1')  # the panel comes in now that the window has been loaded; what is on it is kept until that has come to rest
		self.rows, self.fetch = refresh.rows(), queue.Queue()
		if music.on():
			self.rows['music'] = music.rows()
		self.fetcher = threading.Thread(target=self._fetch, name='lumen-rows', daemon=True)
		self.fetcher.start()
		self.draw()
		self.select(FIRST)
		if not self.still:
			xbmc.sleep(max(1, int(1000 * (opened + stage.COMES - time.time()))))
		self.say('ready', '1')
		self.settle(FIRST)

	@property
	def list(self):
		return self.rows[self.page]

	@property
	def row(self):
		"""The selected row; None: Add a row."""
		n = self.at - FIRST
		return self.list[n] if 0 <= n < len(self.list) else None

	# what the window shows
	def draw(self, style=None):
		"""The page. style: one the selected row is only shown with."""
		looks = [(row, style if style and row is self.row else style_of(row)) for row in self.list[:config.SLOTS]]
		with self.together():
			self.move([(row['key'], now) for row, now in looks])
			# in one word: were it one for each row, the page would get longer or shorter in between, and Kodi's scrollbar forgets where it is (rested())
			self.say('rooms', '.%s.' % '.'.join('%dr%d' % (n, ROOM[now]) for n, (_, now) in enumerate(looks)))
			self.say('page', self.page)
			self.say('addto', t(ENDS[self.page]))
			for n in range(config.SLOTS):
				row, now = looks[n] if n < len(looks) else (None, None)
				self.say('%d.name' % n, t(row['title']) if row else '')
				if row:
					self.say('%d.style' % n, now)
					self.say('%d.room' % n, ROOM[now])
					self.say('%d.label' % n, t(NAMES[now]))
					self.say('%d.look' % n, sum(map(ord, row['key'])) % 2)  # a row keeps its colours as it moves
			self.ring()

	def move(self, now):
		"""Say how the rows come from what was there to what is: slide, and fade when they look different or are new. now: [(key, style)]."""
		(page, before), self.shown = self.shown, (self.page, now)
		if self.still or page is None or (page == self.page and before == now):
			return
		if page != self.page:
			self.say('flip', 'r' if list(ENDS).index(self.page) > list(ENDS).index(page) else 'l')
		self.scroll(now)
		which, was, y = self.again('rows'), {}, TOP
		for key, style in before if page == self.page else ():
			was[key], y = (y, style), y + ROOM[style]
		was[ADD], y = (y, None), TOP
		for n, (key, style) in enumerate([*now, *[(None, None)] * (config.SLOTS - len(now)), (ADD, None)]):
			n = ADD if key == ADD else n
			words, old = [], None
			if page == self.page and key:
				far, old = was.get(key, (y, ''))
				far = round((far - y) / 4) * 4  # the slides are of 4 to 128
				top = y - self.off
				if abs(far) >= 256 or far and not (0 <= min(top, top + far) and max(top, top + far) + (ROOM[style] if style else LAST) <= PAGE):
					far, old = 0, ''  # Kodi cuts at the page's edge before it moves a row, which would be seen outside of it: it only fades
				words = ['%s%s%d' % ('u' if far > 0 else 'd', which, 2 ** k) for k in range(2, 8) if abs(far) & 2 ** k]
				if old != style or (words and self.moving and n != ADD and n != self.at - FIRST):
					words.append('x' + which)  # also the one that a row is carried past: it can be drawn over that
			if n != ADD:
				old = old if old and old != style else ''
				self.say('%d.was' % n, old)
				self.say('%d.wasroom' % n, ROOM[old] if old else '')
			self.say('%d.go' % n, '.%s.' % '.'.join(words) if words else '')
			y += ROOM[style] if style else 0

	def scroll(self, rows):
		"""How far the page is scrolled, as Kodi does it: until the one that has the focus is on it."""
		y = TOP + sum(ROOM[style] for _, style in rows[:self.at - FIRST])
		tall = LAST if self.at == ADD else SLOT
		self.off = 0 if self.at == FIRST else y if y < self.off else max(self.off, y + tall - PAGE)
		self.off = max(0, min(self.off, TOP + sum(ROOM[style] for _, style in rows) + LAST - PAGE))

	def ring(self):
		"""The ring goes to the selected row; with Add a row, which has none, it stays with the last. When it isn't seen it is there at once."""
		styles = [style for _, style in self.shown[1]]
		n = min(self.at - FIRST, len(styles) - 1)
		if n < 0:
			return
		self.soon()
		y, more = TOP + sum(ROOM[style] for style in styles[:n]) - self.off, ROOM[styles[n]] - LEAST
		goal = [y, y + round(more / 3), y + round(more * 2 / 3), y + more]
		if self.ways is None or self.still or not self.inside:
			self.base, self.ways = goal, [[0] * len(PARTS) for _ in range(TURNS)]
		else:
			far = [to - at - sum(way) for to, at, way in zip(goal, self.base, zip(*self.ways))]
			if not any(far):
				return
			self.ways[self.turned] = far
			# the turn after this one starts from nothing: what it did, long since done, is part of where the ring is
			self.turned = (self.turned + 1) % TURNS
			self.base = [at + done for at, done in zip(self.base, self.ways[self.turned])]
			self.ways[self.turned] = [0] * len(PARTS)
		words = lambda far, way='': '.%s.' % '.'.join('%s%d' % (way, 2 ** k) for k in range(10) if abs(far) & 2 ** k) if far else ''
		for p, part in enumerate(PARTS):
			self.say('ring.' + part, words(self.base[p]))
			for turn, way in enumerate(self.ways):
				self.say('ring.%s.%d' % (part, turn), words(way[p], 'u' if way[p] < 0 else 'd'))

	def soon(self):
		if self.rest:
			self.rest.cancel()
		self.rest = threading.Timer(.3, self.rested)
		self.rest.start()

	def rested(self):
		"""The page has come to rest where scroll() said, mostly; a focus that changes while it scrolls, or while a row is moved, can take it elsewhere."""
		place, before = '', None
		for _ in range(15):
			place = xbmc.getInfoLabel('Control.GetLabel(%d)' % PLACE).split('/')[0]
			if place == before:
				break
			before = place
			xbmc.sleep(50)
		with self.lock:
			if self.gone or threading.current_thread() is not self.rest:
				return
			known = place.isdigit() and (int(place) or not xbmc.getCondVisibility('Container(20).HasPrevious'))  # 0 also as the page has got longer or shorter, until it scrolls
			with self.together():
				if known and int(place) != self.off:
					self.off = int(place)
					self.inside = self.inside and not self.said.get('held')
					self.ring()
					self.inside = FIRST <= self.focused() < ADD
				if known and not self.moving:
					self.say('held', '')

	def select(self, id):
		"""What is at the right is about this one."""
		with self.together():
			self._select(id)

	def _select(self, id):
		before, self.at = self.said.get('name'), id
		row = self.row
		self.say('at', id)
		self.scroll(self.shown[1])
		self.ring()
		if not row:
			return self.offer()
		if before != t(row['title']):
			self.turn('turn')
		self.say('name', t(row['title']))
		self.say('from', origin(row))
		self.say('first', '1' if row.get('source') == 'continue' or row.get('kind') == 'recent' else '')
		self.say('place', t('%d of %d') % (id - FIRST + 1, len(self.list)))
		self.say('chosen', style_of(row))
		self.tell()
		keys, grid = looks(row).for_row(row), self.getControl(STYLES)
		if keys != self.choices:
			self.turn('grid')
			self.choices, items = keys, []
			for key in keys:
				items.append(xbmcgui.ListItem(t(NAMES[key]), offscreen=True))
				items[-1].setProperty('key', key)
			grid.reset()
			grid.addItems(items)
		grid.selectItem(keys.index(style_of(row)))

	def tell(self, style=None):
		"""Under the styles: what the row's is, or the one the focus is on."""
		now = style_of(self.row)
		if self.said.get('what') != t(NAMES[style or now]):
			self.turn('tell')
		self.say('what', t(NAMES[style or now]))
		self.say('about', t(ABOUT[style or now]))

	def offer(self):
		"""What can be added: (its name, whose it is, the row or how to get to one)."""
		if self.page == 'music':
			return self.offered(music.offers())
		have = {r['key'] for r in self.list}
		of_library = lambda row: row['source'] == 'library'
		mine = [(t(r['title']), t('Your library'), r) for r in config.ready(self.page) if r['key'] not in have] + [
			(t(name), t('Your library'), lambda what=what: manager.of_library(self.page, what)) for what, name in manager.KINDS]
		if config.local_only():
			offers = mine
		else:
			offers = [(t('Choose from MDBList'), 'MDBList', None)] + [(t(r['title']), 'Lumen', r) for r in config.BUILTIN[self.page] if r['key'] not in have and not of_library(r)] + mine
		self.offered(offers)

	def offered(self, offers):
		if [o[:2] for o in offers] != [o[:2] for o in self.offers]:
			grid = self.getControl(MORE)
			grid.reset()
			grid.addItems([xbmcgui.ListItem(name, whose, offscreen=True) for name, whose, _ in offers])
		self.offers = offers

	def keep(self):
		self.changed = True
		if self.page == 'music':
			music.save_rows(self.list)
		else:
			config.save(refresh.PROFILE, {page: rows for page, rows in self.rows.items() if page != 'music'})
		self.draw()

	def go(self, id):
		"""Select a row and put the focus on it; the page scrolls to it, also when it has the focus already."""
		self.select(id)
		xbmc.sleep(60)  # a row that is new has to be there first
		self.setFocusId(id)

	# what the user does
	def onFocus(self, id):
		with self.lock:
			if not self.started:
				return
			if self.trying and id != STYLES:  # a style that was looked at and not chosen
				self.trying = False
				self.draw()
				if self.row:
					self.tell()
			if id in TABS and TABS[id] != self.page:
				self.page = TABS[id]
				with self.together():
					self.draw()
					self.select(FIRST)
			elif FIRST <= id <= ADD and id != self.at:
				if self.moving:
					self.carry(id)
				else:
					self.select(id)
			elif id == STYLES:
				self.look()
			self.inside = FIRST <= id < ADD

	def carry(self, id):
		"""The focus went on to another place with a row that is moved: the row goes there, and the one of that place where it was."""
		a, b = self.at - FIRST, id - FIRST
		if not (0 < b < len(self.list)):
			return
		self.list.insert(b, self.list.pop(a))
		self.at = id
		self.scroll(self.shown[1])  # Kodi did so with the rows as they were, and does again in go()
		with self.together():
			self.draw()
			self.select(id)
		self.go(id)

	def look(self):
		"""Show the row with the style the focus is on."""
		n = self.getControl(STYLES).getSelectedPosition()
		if self.row and 0 <= n < len(self.choices):
			self.trying = self.choices[n] != style_of(self.row)
			with self.together():
				self.draw(self.choices[n])
				self.tell(self.choices[n])

	def onAction(self, action):
		with self.lock:
			if not self.started:
				return
			if action.getId() in BACK:
				if self.moving:
					self.rows[self.page], self.at = self.moving
					self.drop()
					self.draw()
					self.go(self.at)
				elif self.getFocusId() in (STYLES, MORE, MOVE, RENAME, REMOVE):
					self.setFocusId(self.at)
				else:
					self.close()
			elif self.getFocusId() == STYLES:
				self.look()

	def drop(self):
		self.moving = None
		self.say('moving', '')
		self.soon()

	def onClick(self, id):
		with self.lock:
			if self.moving:
				before = self.moving[0]
				self.drop()
				if before != self.list:
					self.keep()
			elif FIRST <= id < ADD:
				self.setFocusId(STYLES)
			elif id == ADD:
				self.setFocusId(MORE)
			elif id in TABS:
				self.setFocusId(FIRST)
			elif id == STYLES and self.row:
				looks(self.row).put(self.row, self.choices[self.getControl(STYLES).getSelectedPosition()])
				self.trying = False
				if self.said.get('chosen') != style_of(self.row):
					self.turn('picked')
					threading.Timer(.4, self.say, ('picked', '')).start()  # else it would start again where the list draws the card anew
				self.say('chosen', style_of(self.row))
				self.tell()
				self.keep()
			elif id == MORE:
				self.add()
			elif id == MOVE:
				self.moving = list(self.list), self.at
				self.say('held', '1')
				self.say('moving', '1')
				self.setFocusId(self.at)
			elif id == RENAME:
				title = manager.dialog.input(t('Row title'), t(self.row['title']))
				if title and title != t(self.row['title']):  # unchanged: the title stays as it is kept, in English
					self.row['title'] = title
					self.say('name', title)
					self.keep()
			elif id == REMOVE:
				if manager.dialog.yesno(t('Remove row'), t(manager.REMOVE[self.page]) % t(self.row['title'])):
					self.list.pop(self.at - FIRST)
					self.at = min(self.at, FIRST + len(self.list) - 1)
					self.keep()
					self.go(self.at)

	def add(self):
		n = self.getControl(MORE).getSelectedPosition()
		if not 0 <= n < len(self.offers):
			return
		if len(self.list) >= config.SLOTS:
			return manager.notify(t('A page holds up to %d lists; remove one first') % (config.SLOTS - 1))
		_, whose, row = self.offers[n]
		if row is None:
			return self.browse()
		if self.page == 'music':
			row = row() if callable(row) else row
			if callable(row):  # there is nothing to choose from yet, and Kodi's own window for that can't open over this one
				self.after = row
				return self.close()
		elif whose == t('Your library'):
			ok, self.after = manager.in_library(self.page)
			if self.after:
				self.close()
			if not ok:
				return
		if self.page != 'music':
			row = row() if callable(row) else config.builtin_row(self.page, row['key'])
		if not row:
			return
		if row['key'] in {r['key'] for r in self.list}:
			return manager.notify(t(manager.ALREADY[self.page]))
		self.list.append(row)
		self.keep()
		self.fetch.put(row['key'])
		self.go(FIRST + len(self.list) - 1)

	def browse(self):
		"""MDBList's lists, in a window of their own, which stays open while several are added."""
		from lumen import picker
		before = {r['key'] for r in self.list}
		self.waits = picker.run(self)
		new = [n for n, r in enumerate(self.list) if r['key'] not in before]
		self.draw()
		if new:
			self.go(FIRST + new[-1])
		else:
			self.offer()

	def put(self, row):
		"""From that window: a row goes to the end of the page. Whether there was room."""
		if len(self.list) >= config.SLOTS:
			manager.notify(t('A page holds up to %d lists; remove one first') % (config.SLOTS - 1))
			return False
		self.list.append(row)
		self.keep()
		self.fetch.put(row['key'])
		return True

	def take(self, key):
		"""From that window: a row goes from the page."""
		self.list[:] = [r for r in self.list if r['key'] != key]
		self.keep()

	def _fetch(self):
		"""The titles of the rows that were added."""
		while True:
			key = self.fetch.get()
			if not key:
				return
			try:
				music.wake(key) if key.startswith('music_') else refresh.refresh([key])
			except Exception as e:  # the service goes on with it
				refresh.log('building %s failed: %s' % (key, e), xbmc.LOGWARNING)


def run():
	"""action=manage. Returns what is left to do once Home has the rows."""
	try:
		window = Builder(XML, xbmcvfs.translatePath('special://home/addons/plugin.video.lumen'), 'Default', '1080i')
	except RuntimeError:  # the add-on is updated before the skin
		return manager.notify(t('Update the Lumen skin first'))
	window.doModal()
	changed, after, fetcher, waits = window.changed, window.after, window.fetcher, window.waits
	window.fetch.put(None)
	del window
	if changed:
		refresh.prune()
		refresh.publish()
		xbmc.sleep(200)  # until the window has gone: the loading sign's focus is on the page
		rowstyles.sync(refresh.rows())
	if after:
		after()
	if changed:
		fetcher.join()
		refresh.publish()
	for thread in waits:  # Kodi ends a script only once its threads have
		thread.join()
