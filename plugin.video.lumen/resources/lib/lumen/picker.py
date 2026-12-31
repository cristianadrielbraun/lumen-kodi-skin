"""Choosing lists of MDBList for a page of Home (Manage rows > Add a row): the window script-lumen-lists.xml (tools/build_list_picker.py), which says what its
properties are. lists.py asks MDBList. What takes time is done by threads, each for the last thing that was wanted of its kind (later())."""
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, lists, manager, net, refresh, sources, stage
from lumen.lang import t

XML = 'script-lumen-lists.xml'
# keep in sync with tools/build_list_picker.py
TABS = {31: 'official', 32: 'popular', 33: 'curated', 34: 'search', 35: 'mine', 36: 'liked'}
WAIT, FIELD, GRID, FOUND, ADD, MORE, LIKE = 9, 40, 50, 51, 41, 42, 43  # FOUND: the lists of a search, under its field
ACROSS = 2
ROWS = {GRID: 3, FOUND: 2}  # as many as are on the screen
WORDS = {'t.official': 'Official', 't.popular': 'Popular', 't.curated': 'Curated', 't.search': 'Search', 't.mine': 'Mine', 't.liked': 'Liked',
         'likes': 'Likes', 'updated': 'Last updated', 'kind': 'Kind of list', 'first': 'First titles', 'back': 'Back returns to where you were'}
KINDS = {'official': 'By MDBList', 'itself': 'Updates itself', 'hand': 'Made by hand', '': ''}
BACK = xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU


def number(n):
	return '' if n is None else '{:,}'.format(n) if t('Movies') == 'Movies' else '{:,}'.format(n).replace(',', '.')


def ago(when):
	days = int((time.time() - when) // 86400)
	return t('%d months ago') % (days // 30) if days >= 60 else refresh.ago(max(0, time.time() - when))


class View:
	"""One of the places with lists, as far as it has been fetched."""

	def __init__(self, kind, what=''):
		self.kind, self.what = kind, what
		self.lists, self.next, self.at, self.top, self.error, self.asked = [], 0, 0, 0, '', False  # next: where to go on, None at the end


class Picker(stage.Stage):
	mark = 'l.'
	lock = threading.RLock()
	started, home = False, None  # home: Manage rows (builder.py), which has the page
	nothing = 'Nothing for this page in this list'
	names, opens = TABS, 32  # its tabs, and the one it opens on (tmdbpicker.py has others)

	def onInit(self):
		if self.started:
			return
		self.started, opened = True, time.time()
		self.begin()
		self.wants, self.threads, self.views, self.known = {}, [], {}, {}  # later(), and what is known of the lists' titles
		self.page, self.tab, self.person, self.fetcher, self.shown = self.home.page, self.opens, None, None, None
		self.dates, self.meta_lock = lists.Dates(), threading.Lock()
		with self.together():
			for key, text in self.words().items():
				self.say(key, text)
			self.tabs()
			self.say('open', '1')
		self.show()
		if not self.still:
			xbmc.sleep(max(1, int(1000 * (opened + stage.COMES - time.time()))))
		self.say('ready', '1')
		self.settle(self.tab)

	def words(self):
		movies = self.page == 'movie'
		return dict({key: t(text) for key, text in WORDS.items()}, movies=t('Movies') if movies else t('TV Shows'), query=t('Search MDBList lists'),
		            title=t('Add a list to Movies') if movies else t('Add a list to TV Shows'))

	# what is shown
	@property
	def view(self):
		key = ('person', self.person[0]) if self.person else (self.names[self.tab], '')
		if key not in self.views:
			self.views[key] = self.make(*key)
		return self.views[key]

	def make(self, kind, what=''):
		return View(kind, what)

	@property
	def grid(self):
		return FOUND if self.tab == 34 and not self.person else GRID

	@property
	def list(self):
		v = self.view
		return v.lists[v.at] if v.at < len(v.lists) else None

	def tabs(self):
		n = self.tab - 31
		self.say('at', '.%s.' % '.'.join(map(str, range(1, n + 1))))  # the pill has gone so many steps
		self.say('tab', self.names[self.tab])

	def show(self):
		"""The lists of the tab, or of the person."""
		v = self.view
		with self.together():
			self.tabs()
			self.say('person', t('Lists by %s') % self.person[0] if self.person else '')
			self.say('initial', self.person[0][:1].upper() if self.person else '')
			self.say('face', self.person[1] if self.person else '')
			self.turn('flip')
			self.fill()
		if not v.lists and (not v.asked or v.error) and v.next is not None and (v.kind != 'search' or v.what):
			self.fetch(v, .25)

	def fill(self):
		v, grid = self.view, self.getControl(self.grid)
		grid.reset()
		grid.addItems([self.card(l) for l in v.lists])
		if v.lists:
			grid.selectItem(v.at)
		self.note()
		self.detail()
		self.day()

	def card(self, l):
		if not l['posters']:
			l['posters'] = [m['poster'] for m in self.known.get(l['id']) or () if m['poster']]
		item = xbmcgui.ListItem(l['name'], self.subtitle(l), offscreen=True)
		item.setProperties(dict({'id': str(l['id']), 'added': '1' if self.on_page(l) else '', 'updated': self.updated(l)}, **self.posters(l)))
		l['item'] = item
		return item

	def subtitle(self, l):
		return ' · '.join(filter(None, (l['by'], self.many(l['count']))))

	@staticmethod
	def posters(l):
		return {'p%d' % (n + 1): p for n, p in enumerate(l['posters'])}

	def updated(self, l):
		when = l['updated'] or self.dates.get(l['id'])
		return ago(when) if when else ''

	def many(self, n):
		if n is None:
			return ''
		one, more = ('1 movie', '%s movies') if self.page == 'movie' else ('1 show', '%s shows')
		return t(one) if n == 1 else t(more) % number(n)

	def note(self):
		"""How many lists there are, or why there are none."""
		v = self.view
		n = len(v.lists)
		waiting = v.kind != 'search' or v.what
		self.say('further', '1' if n and v.next is not None and not v.error else '')
		loading = lambda: not v.lists and waiting and not v.error and v.next is not None
		if not loading():
			self.say('loading', '')
		elif not self.said.get('loading'):
			self.later('loading', .4, lambda: self.sign(v, loading))  # what comes sooner needs no sign
		self.say('count', '' if not n else t('1 list') if n == 1 and v.next is None else (t('%s lists') if v.next is None else t('%s+ lists')) % number(n))
		self.say('note', '' if n else v.error or (t('Press OK on the field to search by name') if not waiting else '' if v.next is not None else
		                                          t('No lists with movies here') if self.page == 'movie' else t('No lists with shows here')))

	def sign(self, v, loading):
		with self.lock:
			if v is self.view and loading() and not self.gone:
				self.say('loading', '1')

	def rows_of(self, l):
		"""The rows of the page it is there as."""
		return [r for r in self.home.list if r.get('list_id') == l['id']]

	def on_page(self, l):
		return bool(self.rows_of(l))

	def about(self, l):
		"""What the right side says of a list."""
		return (('name', l['name']), ('by', t('by %s') % l['by'] if l['by'] else ''), ('bface', l['face']), ('binitial', l['by'][:1].upper()),
		        ('text', l['text'] or t('No description')), ('n', number(l['count'])), ('nlikes', number(l['likes'])),
		        ('when', self.updated(l)), ('what', t(KINDS[l['kind']])), ('liked', '1' if l['liked'] else ''),
		        ('canlike', '' if l['mine'] or l['kind'] == 'official' else '1'),
		        ('canmore', '' if self.person or l['mine'] or l['kind'] == 'official' or not l['by'] else '1'), ('more', t('More by %s') % l['by']))

	def detail(self):
		"""What is at the right: at once what is known of the list the focus is on, its titles when the focus rests on it."""
		l = self.list
		with self.together():
			if not l:
				self.shown = None
				return self.say('has', '')
			new = l['id'] != self.shown
			if new:
				self.shown = l['id']
				self.turn('turn')
			self.say('has', '1')
			for key, text in self.about(l):
				self.say(key, text)
			self.button()
			self.titles(l, not new)
		if new:
			self.later('titles', .3, lambda: self.rested(l))
		if new and 'updated' in l and not l['updated'] and self.dates.get(l['id']) is None and l['kind'] != 'official':
			self.later('date', .3, lambda: self.ask_dates([l]))

	def button(self):
		on, movies = self.on_page(self.list), self.page == 'movie'
		self.say('on', '1' if on else '')
		self.say('add', t('On Movies' if movies else 'On TV Shows') if on else t('Add to Movies' if movies else 'Add to TV Shows'))

	def rested(self, l):
		if l['id'] not in self.known:
			return self.ask_titles(l)
		with self.lock:
			if self.shown == l['id'] and not self.gone:
				with self.together():
					self.titles(l)

	def titles(self, l, pictures=True):
		"""pictures: False as the focus comes to the list. The ones of the last list go first, or they would show again until the new ones are there."""
		found = self.known.get(l['id'])
		self.say('fan', next((m['fanart'] for m in found if m['fanart']), '') if found else '')
		if not pictures:
			found = None
		for n in range(5):
			m = found[n] if found and n < len(found) else None
			self.say('p%d' % (n + 1), m['poster'] if m else '')
			self.say('t%d' % (n + 1), m['title'] if m else '')
		self.say('empty', t(self.nothing) if found == [] else '')
		self.say('dloading', '1' if found is None else '')

	# what takes time
	def later(self, key, wait, do):
		"""do() in a thread after this many seconds, unless something else is wanted of this kind by then."""
		mine = self.wants[key] = object()

		def run():
			time.sleep(wait)
			if self.wants.get(key) is mine and not self.gone:
				try:
					do()
				except Exception as e:
					refresh.log('list picker, %s: %s' % (key, e), xbmc.LOGWARNING)
		self.threads = [th for th in self.threads if th.is_alive()] + [threading.Thread(target=run, name='lumen-lists', daemon=True)]
		self.threads[-1].start()

	def fetch(self, v, wait=0):
		"""The next lists of a view."""
		v.asked, v.error = True, ''
		start = v.next

		def do():
			found, error, after = [], '', start
			try:
				for _ in range(4):  # most of what comes can be for the other page
					new, after = lists.some(v.kind, v.what, self.page, after)
					found += new
					if after is None or len(found) >= 12:
						break
			except (sources.RateLimited, sources.NoAccount) as e:
				error = str(e)
			except Exception as e:
				refresh.log('lists not fetched: %s' % e, xbmc.LOGWARNING)
				error = t('Could not reach MDBList')
			with self.lock:
				if self.gone or start != v.next:
					return
				have = {l['id'] for l in v.lists}
				new = [l for l in found if l['id'] not in have and not have.add(l['id'])]
				v.lists += new
				v.error, v.asked = error, bool(error)
				v.next = None if not error and not new else after
				if v is not self.view:
					return
				if start or not new:
					if new:
						grid, cards = self.getControl(self.grid), [self.card(l) for l in new]
						at = grid.getSelectedPosition()  # Kodi goes back to the first one when any are added
						grid.addItems(cards)
						grid.selectItem(max(at, 0))
					self.note()
				else:
					with self.together():
						self.turn('flip')
						self.fill()
			if v.lists and self.focused() in (FIELD, WAIT, 0):
				self.settle(self.grid)
		self.note()
		self.later(('lists', v.kind, v.what), wait, do)

	def ask_titles(self, l, reserve=sources.RESERVE_SCORES):
		with self.meta_lock:
			if self.fetcher is None:
				self.fetcher = refresh.fetcher()
			try:
				found = lists.first_titles(self.fetcher, l['id'], self.page, reserve)
			except Exception as e:
				refresh.log('titles of list %s: %s' % (l['id'], e), xbmc.LOGWARNING)
				found = None
		with self.lock:
			if self.gone:
				return
			if found is not None:
				self.known[l['id']] = found
				if not l['posters']:  # MDBList didn't send any
					l['posters'] = [m['poster'] for m in found if m['poster']]
					l['item'].setProperties(self.posters(l))
			if self.shown == l['id']:
				with self.together():
					self.titles(l)
					if found is None:
						self.say('dloading', '')

	def day(self):
		"""For the lists on the screen: when they were last changed, and posters, where MDBList didn't say."""
		v = self.view
		row, rows = v.at // ACROSS, ROWS[self.grid]
		v.top = min(max(v.top, row - rows + 1), row)
		on_screen = v.lists[v.top * ACROSS:(v.top + rows) * ACROSS]
		seen = [l for l in on_screen if not l['updated'] and l['kind'] != 'official' and self.dates.get(l['id']) is None]
		if seen:
			self.later('days', .5, lambda: self.ask_dates(seen))
		visible = v.lists[v.top * ACROSS:(v.top + 3) * ACROSS]  # under the two rows of a search the third shows
		bare = [l for l in visible if not l['posters'] and l['id'] not in self.known]
		if bare:
			self.later('posters', .6, lambda: self.ask_posters(bare))

	def ask_posters(self, some):
		mine = self.wants['posters']
		for l in some:
			if not self.gone and self.wants['posters'] is mine and l['id'] not in self.known:
				self.ask_titles(l, sources.RESERVE_LISTS)

	def ask_dates(self, some):
		def ask(l):
			if self.gone or self.dates.get(l['id']) is not None:
				return
			try:
				self.dates.ask(l['id'])
			except sources.RateLimited:
				return
			except Exception as e:
				refresh.log('date of list %s: %s' % (l['id'], e), xbmc.LOGINFO)
				return
			with self.lock:
				if not self.gone:
					l['item'].setProperty('updated', self.updated(l))
					if self.shown == l['id']:
						self.say('when', self.updated(l))
		with net.ThreadPoolExecutor(3) as pool:
			list(pool.map(ask, some))

	# what the user does
	def onFocus(self, id):
		with self.lock:
			if self.started and not self.gone and id in self.names and id != self.tab and not self.person:
				self.tab = id
				self.show()

	def look(self):
		"""The focus may be on another list."""
		v, n = self.view, self.getControl(self.grid).getSelectedPosition()
		if not 0 <= n < len(v.lists) or n == v.at:
			return
		v.at = n
		self.detail()
		self.day()
		if v.next is not None and not v.asked and n >= len(v.lists) - 3 * ACROSS:
			self.fetch(v)

	def onAction(self, action):
		with self.lock:
			if not self.started or self.gone:
				return
			if action.getId() in BACK:
				if self.focused() in (ADD, MORE, LIKE):
					self.setFocusId(self.grid)
				elif self.person:
					self.person = None
					self.show()
					self.settle(self.grid)
				elif self.focused() in (GRID, FOUND, FIELD):
					self.setFocusId(self.tab)
				else:
					self.close()
			elif self.focused() == self.grid:
				self.look()

	def onClick(self, id):
		with self.lock:
			l = self.list
			if id in self.names:
				self.setFocusId(FIELD if self.names[id] == 'search' else self.grid)
			elif id == FIELD:
				self.search()
			elif not l:
				return
			elif id == self.grid:
				self.look()
				self.setFocusId(ADD)
			elif id == ADD:
				self.add(l)
			elif id == MORE:
				self.more(l)
			elif id == LIKE:
				self.like(l)

	def more(self, l):
		self.person = l['by'], l['face']
		self.view.at = 0
		self.show()
		if self.view.lists:
			self.settle(GRID)
		else:
			self.setFocusId(WAIT)  # the buttons go with the list they are of; fetch() gives the focus on

	def row(self, l):
		return config.list_row(self.page, l)

	def search(self):
		v = self.views.get(('search', '')) or self.view
		what = manager.dialog.input(t('Search MDBList lists'), v.what).strip()
		if not what or what == v.what and v.lists:
			return
		v.__init__('search', what)
		self.say('query', what)
		self.say('asked', '1')
		self.fill()
		self.fetch(v)

	def add(self, l):
		if self.on_page(l):
			if not manager.dialog.yesno(t('Remove row'), t(manager.REMOVE[self.page]) % l['name']):
				return
			for r in self.rows_of(l):
				self.home.take(r['key'])
		elif not self.home.put(self.row(l)):
			return
		with self.together():
			self.button()
			if self.on_page(l):
				self.say('pickedid', l['id'])
				self.turn('picked')
		l['item'].setProperty('added', '1' if self.on_page(l) else '')
		self.later('picked', .4, lambda: self.say('picked', ''))  # else it would start again where the grid draws the card anew

	def like(self, l):
		on = not l['liked']

		def put(on):
			l['liked'] = on
			l['likes'] = max(0, (l['likes'] or 0) + (1 if on else -1))
			if self.shown == l['id']:
				with self.together():
					self.say('liked', '1' if on else '')
					self.say('nlikes', number(l['likes']))
					self.turn('beat')

		def do():
			try:
				lists.like(l['id'], on)
			except Exception as e:
				refresh.log('like: %s' % e, xbmc.LOGWARNING)
				with self.lock:
					if not self.gone:
						put(not on)
				return manager.notify(str(e) if isinstance(e, sources.RateLimited) else t('MDBList did not save it'))
			if TABS[self.tab] != 'liked' or self.person:
				self.views.pop(('liked', ''), None)  # asked for again
		put(on)
		self.later(('like', l['id']), 0, do)


def run(home):
	"""Over Manage rows (home, builder.Builder). Returns the threads that aren't done."""
	if not refresh.tokens()[0]:
		manager.notify(t('Sign in to MDBList first, in Lumen settings > Home'))
		return ()
	return open_over(home, Picker, XML)


def open_over(home, kind, xml):
	try:
		window = kind(xml, xbmcvfs.translatePath('special://home/addons/plugin.video.lumen'), 'Default', '1080i')
	except RuntimeError:  # the add-on is updated before the skin
		manager.notify(t('Update the Lumen skin first'))
		return ()
	window.home = home
	window.doModal()
	window.gone = True
	window.dates.save()
	if window.fetcher and window.meta_lock.acquire(False):
		window.fetcher.meta.save()
		window.meta_lock.release()
	return [th for th in window.threads if th.is_alive()]
