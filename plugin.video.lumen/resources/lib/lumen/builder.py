"""Manage rows (Lumen settings > Home > Rows): the rows of Movies and TV Shows on a small drawing of their page, where they get their style, are moved,
renamed and removed, and new ones are added. The window is the skin's script-lumen-rows.xml (tools/build_manage_rows.py), which says what the properties are.

What is changed is kept at once (config.save), but Home gets it as the window closes: all of it then, and the skin, which is loaded again when a style
changed, only once. The titles of a row that is added are fetched meanwhile, one row after the other, by a thread that may go on after that."""
import queue
import threading

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, manager, refresh, rowstyles
from lumen.lang import t

XML = 'script-lumen-rows.xml'
# keep in sync with tools/build_manage_rows.py
FIRST, ADD, TABS, STYLES, MORE, MOVE, RENAME, REMOVE = 100, 199, {30: 'movie', 31: 'tv'}, 50, 60, 41, 42, 43
ROOM = {'poster': 198, 'wide': 180, 'unfold': 198, 'spine': 198, 'bill': 336, 'logo': 128, 'facts': 198, 'double': 246, 'num': 198}
FROM = {'continue': 'Always the first row', 'library': 'From your library', 'mdblist': 'A list from MDBList'}
WORDS = {'title': 'Manage rows', 'movies': 'Movies', 'shows': 'TV Shows', 'add': 'Add a row', 'move': 'Move', 'rename': 'Rename', 'remove': 'Remove',
         'hint': 'Up and Down move the row, OK leaves it there'}
BACK = xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU
ABOUT = {key: text for key, _, text in rowstyles.STYLES}


class Builder(xbmcgui.WindowXMLDialog):
	lock = threading.RLock()  # Kodi calls onFocus, onClick and onAction from this script's thread, and also while a dialog that one of them opened is there
	page, at, moving, trying, started = 'movie', FIRST, None, False, False
	changed, after = False, None  # after: what to do once this is closed

	def onInit(self):
		if self.started:
			return
		self.started, self.said, self.choices, self.offers = True, {}, [], []
		self.rows, self.fetch = refresh.rows(), queue.Queue()
		self.fetcher = threading.Thread(target=self._fetch, name='lumen-rows', daemon=True)
		self.fetcher.start()
		for key, text in WORDS.items():
			self.say(key, t(text))
		self.draw()
		self.select(FIRST)
		self.setFocusId(FIRST)

	def say(self, key, value):
		value = str(value)
		if self.said.get(key, '') != value:
			self.said[key] = value
			self.setProperty('b.' + key, value)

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
		self.say('page', self.page)
		self.say('addto', t('It goes to the end of Movies') if self.page == 'movie' else t('It goes to the end of TV Shows'))
		for n in range(config.SLOTS):
			row = self.list[n] if n < len(self.list) else None
			now = row and (style if style and row is self.row else rowstyles.of(row))
			self.say('%d.name' % n, t(row['title']) if row else '')
			if row:
				self.say('%d.style' % n, now)
				self.say('%d.label' % n, t(rowstyles.NAMES[now]))
				self.say('%d.room' % n, ROOM[now])
				self.say('%d.look' % n, sum(map(ord, row['key'])) % 2)  # a row keeps its colours as it moves

	def select(self, id):
		"""What is at the right is about this one."""
		self.at = id
		row = self.row
		self.say('at', id)
		if not row:
			return self.offer()
		self.say('name', t(row['title']))
		self.say('from', t(FROM.get(row['source'], 'A row Lumen makes')))
		self.say('first', '1' if row['source'] == 'continue' else '')
		self.say('place', t('%d of %d') % (id - FIRST + 1, len(self.list)))
		self.say('chosen', rowstyles.of(row))
		self.tell()
		keys, grid = rowstyles.for_row(row), self.getControl(STYLES)
		if keys != self.choices:
			self.choices, items = keys, []
			for key in keys:
				items.append(xbmcgui.ListItem(t(rowstyles.NAMES[key]), offscreen=True))
				items[-1].setProperty('key', key)
			grid.reset()
			grid.addItems(items)
		grid.selectItem(keys.index(rowstyles.of(row)))

	def tell(self, style=None):
		"""Under the styles: what the row's is, or the one the focus is on."""
		now = rowstyles.of(self.row)
		self.say('what', t(rowstyles.NAMES[style or now]))
		self.say('about', t(ABOUT[style or now]))
		self.say('use', t('In use') if style in (None, now) else t('OK to use it'))

	def offer(self):
		"""What can be added: (its name, whose it is, the row or how to get to one)."""
		have = {r['key'] for r in self.list}
		of_library = lambda row: row['source'] == 'library'
		mine = [(t(r['title']), t('Your library'), r) for r in config.ready(self.page) if r['key'] not in have] + [
			(t(name), t('Your library'), lambda what=what: manager.of_library(self.page, what)) for what, name in manager.KINDS]
		if config.local_only():
			offers = mine
		else:
			offers = [(t(r['title']), 'Lumen', r) for r in config.BUILTIN[self.page] if r['key'] not in have and not of_library(r)] + mine + [
				(t(name), 'MDBList', lambda n=n: manager.of_mdblist(self.page, self.list, n)) for n, (name, _, _) in enumerate(manager.SOURCES)]
		if [o[:2] for o in offers] != [o[:2] for o in self.offers]:
			grid = self.getControl(MORE)
			grid.reset()
			grid.addItems([xbmcgui.ListItem(name, whose, offscreen=True) for name, whose, _ in offers])
		self.offers = offers

	def keep(self):
		self.changed = True
		config.save(refresh.PROFILE, self.rows)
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
				self.draw()
				self.select(FIRST)
			elif FIRST <= id <= ADD and id != self.at:
				if self.moving:
					self.carry(id)
				else:
					self.select(id)
			elif id == STYLES:
				self.look()

	def carry(self, id):
		"""The focus went on to another place with a row that is moved: the row goes there, and the one of that place where it was."""
		a, b = self.at - FIRST, id - FIRST
		if not (0 < b < len(self.list)):
			return
		self.list.insert(b, self.list.pop(a))
		self.at = id
		self.draw()
		self.go(id)

	def look(self):
		"""Show the row with the style the focus is on."""
		n = self.getControl(STYLES).getSelectedPosition()
		if self.row and 0 <= n < len(self.choices):
			self.trying = self.choices[n] != rowstyles.of(self.row)
			self.draw(self.choices[n])
			self.tell(self.choices[n])

	def onAction(self, action):
		with self.lock:
			if not self.started:
				return
			if action.getId() in BACK:
				if self.moving:
					self.rows[self.page], at = self.moving
					self.drop()
					self.draw()
					self.go(at)
				elif self.getFocusId() in (STYLES, MORE, MOVE, RENAME, REMOVE):
					self.setFocusId(self.at)
				else:
					self.close()
			elif self.getFocusId() == STYLES:
				self.look()

	def drop(self):
		self.moving = None
		self.say('moving', '')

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
				rowstyles.put(self.row, self.choices[self.getControl(STYLES).getSelectedPosition()])
				self.trying = False
				self.say('chosen', rowstyles.of(self.row))
				self.tell()
				self.keep()
			elif id == MORE:
				self.add()
			elif id == MOVE:
				self.moving = list(self.list), self.at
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
					self.keep()
					self.go(min(self.at, FIRST + len(self.list) - 1))

	def add(self):
		n = self.getControl(MORE).getSelectedPosition()
		if not 0 <= n < len(self.offers):
			return
		if len(self.list) >= config.SLOTS:
			return manager.notify(t('A page holds up to %d lists; remove one first') % (config.SLOTS - 1))
		_, whose, row = self.offers[n]
		if whose == t('Your library'):
			ok, self.after = manager.in_library(self.page)
			if self.after:
				self.close()
			if not ok:
				return
		row = row() if callable(row) else config.builtin_row(self.page, row['key'])
		if not row:
			return
		if row['key'] in {r['key'] for r in self.list}:
			return manager.notify(t(manager.ALREADY[self.page]))
		self.list.append(row)
		self.keep()
		self.fetch.put(row['key'])
		self.go(FIRST + len(self.list) - 1)

	def _fetch(self):
		"""The titles of the rows that were added."""
		while True:
			key = self.fetch.get()
			if not key:
				return
			try:
				refresh.refresh([key])
			except Exception as e:  # the service goes on with it
				refresh.log('building %s failed: %s' % (key, e), xbmc.LOGWARNING)


def run():
	"""action=manage. Returns what is left to do once Home has the rows."""
	try:
		window = Builder(XML, xbmcvfs.translatePath('special://home/addons/plugin.video.lumen'), 'Default', '1080i')
	except RuntimeError:  # the add-on is updated before the skin
		return manager.notify(t('Update the Lumen skin first'))
	window.doModal()
	changed, after, fetcher = window.changed, window.after, window.fetcher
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
