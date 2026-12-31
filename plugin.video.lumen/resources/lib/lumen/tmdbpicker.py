"""Choosing rows made of TMDb's filters for a page of Home (Manage rows > Add a row): the window script-lumen-tmdb.xml (tools/build_list_picker.py), which is that of
MDBList's lists (picker.py) with other tabs. tmdbrows.py says what the rows are and asks TMDb. All of them are known from the start; only their titles take time."""
import contextlib

import xbmc

from lumen import config, manager, net, picker, refresh, tmdbrows
from lumen.lang import t

XML = 'script-lumen-tmdb.xml'
WORDS = {'t.lumen': 'Lumen', 't.new': 'New', 't.best': 'Best', 't.services': 'Services', 't.topics': 'Topics', 't.studios': 'Studios', 't.genres': 'Genres',
         'movies': 'titles', 'updated': 'updated', 'kind': 'order', 'first': 'First titles'}


class TmdbPicker(picker.Picker):
	names = {31 + n: tab for n, tab in enumerate(tmdbrows.TABS)}  # keep in sync with tools/build_list_picker.py
	opens = 31
	nothing = 'TMDb has nothing for this now'
	grid = picker.GRID

	def words(self):
		words = {key: t(text) for key, text in WORDS.items()}
		if self.page != 'movie':
			words['t.studios'] = t('Networks')
		return dict(words, title=t('Add a row to Movies') if self.page == 'movie' else t('Add a row to TV Shows'))

	def make(self, tab, _=''):
		"""The rows of a tab, as the lists of a View."""
		if not hasattr(self, 'where'):
			letters, name = tmdbrows.country()
			self.where = t('In %s') % name if name else '%s (%s)' % (t('In your country'), letters)
		have = {r['what']: r for r in self.home.list if r['source'] == 'tmdb'}
		v = picker.View(tab)
		v.next, v.asked = None, True
		v.lists = [{'id': what, 'title': name, 'name': t(name), 'by': t(by) if by else self.where, 'posters': [], 'n': None,
		            'text': t(about) % tmdbrows.BRANDS.get(what, name) if '%s' in about else t(about),
		            'sort': (have.get(what) or {}).get('sort') or 'popular', 'ordered': tab in tmdbrows.ORDERED}
		           for what, name, by, about in tmdbrows.rows(self.page, tab)]
		return v

	# what is shown
	def subtitle(self, l):
		return l['by']

	def updated(self, l):
		return ''

	def note(self):
		self.say('count', t('%d rows') % len(self.view.lists))

	def rows_of(self, l):
		own = tmdbrows.built(self.page, l['id'])
		if own:
			return [r for r in self.home.list if r['key'] == own]
		return [r for r in self.home.list if r['source'] == 'tmdb' and r['what'] == l['id']]

	def order(self, l):
		if l['ordered']:
			return tmdbrows.ORDERS[l['sort']]
		return tmdbrows.OWN.get(l['id']) or tmdbrows.ORDERS['rated' if self.names[self.tab] == 'best' else 'popular']

	def about(self, l):
		hours, mine = tmdbrows.every(), l['id'] in tmdbrows.MINE
		return (('name', l['name']), ('by', t('%s, from TMDb') % l['by']), ('text', l['text']), ('n', self.amount(l)), ('what', t(self.order(l))),
		        ('when', t('As you watch') if mine else t('Every hour') if hours == 1 else t('Every %d hours') % hours), ('canmore', '1' if l['ordered'] else ''),
		        ('more', t('Order: %s') % t(self.order(l))))

	@staticmethod
	def amount(l):
		"""How many titles the row would have; of Lumen's own it isn't known before they are there."""
		if l['n'] is None and l['id'] in tmdbrows.BUILT:
			return ''
		most = config.row_limit() or picker.sources.LIST_LIMIT
		return str(most if l['n'] is None else min(most, l['n']))

	def titles(self, l, pictures=True):
		super().titles(l, pictures)
		if pictures and self.known.get(l['id']) == [] and l['id'] in tmdbrows.MINE:
			self.say('empty', t('Nothing yet: it follows what you watch'))

	# what takes time
	def ask_titles(self, l, _=None):
		sort, found, why = l['sort'], None, t('Could not reach TMDb')
		try:
			with self.meta_lock:
				if self.fetcher is None:
					self.fetcher = refresh.fetcher()
			if l['id'] in tmdbrows.BUILT:
				with self.meta_lock if l['id'] in tmdbrows.MINE else contextlib.nullcontext():  # what you watched is read once, and kept
					found, every = tmdbrows.preview(self.fetcher, self.page, l['id'])
			else:
				found, every = tmdbrows.first_titles(self.fetcher, self.page, l['id'], sort)
		except (picker.sources.RateLimited, picker.sources.NoAccount) as e:  # what you watched is at MDBList
			why = str(e)
		except Exception as e:
			refresh.log('titles of TMDb row %s: %s' % (l['id'], e), xbmc.LOGWARNING)
		with self.lock:
			if self.gone or l['sort'] != sort:  # another order was wanted meanwhile
				return
			if found is not None:
				self.known[l['id']], l['n'] = found, every
				l['posters'] = [m['poster'] for m in found if m['poster']]
				l['item'].setProperties(dict({'p%d' % (n + 1): '' for n in range(5)}, **self.posters(l)))
			if self.shown == l['id']:
				with self.together():
					self.titles(l)
					self.say('n', self.amount(l))
					if found is None:
						self.say('dloading', '')
						self.say('empty', why)

	def day(self):
		"""Posters for the cards on the screen, and for the row under them, of which a part shows."""
		v = self.view
		row, rows = v.at // picker.ACROSS, picker.ROWS[picker.GRID]
		v.top = min(max(v.top, row - rows + 1), row)
		bare = [l for l in v.lists[v.top * picker.ACROSS:(v.top + rows + 1) * picker.ACROSS] if l['id'] not in self.known]
		if bare:
			self.later('posters', .15, lambda: self.ask_posters(bare))

	def ask_posters(self, some):
		mine = self.wants['posters']
		with net.ThreadPoolExecutor(4) as pool:
			list(pool.map(lambda l: None if self.gone or self.wants['posters'] is not mine or l['id'] in self.known else self.ask_titles(l), some))

	# what the user does
	def row(self, l):
		own = tmdbrows.built(self.page, l['id'])
		if own:
			return config.builtin_row(self.page, own)
		return tmdbrows.spec(self.page, l['id'], l['sort'], l['title'])

	def more(self, l):
		"""The next order. A row that is on the page already gets it too."""
		orders = list(tmdbrows.ORDERS)
		l['sort'] = orders[(orders.index(l['sort']) + 1) % len(orders)]
		self.known.pop(l['id'], None)
		with self.together():
			for key, text in self.about(l):
				self.say(key, text)
			self.titles(l)
		for r in self.rows_of(l):
			r['sort'] = l['sort']
			self.home.remake(r)
		self.later('titles', .25, lambda: self.rested(l))


def run(home):
	"""Over Manage rows (home, builder.Builder). Returns the threads that aren't done."""
	if not refresh.tokens()[1]:
		manager.notify(t('Could not reach TMDb'))
		return ()
	if config.skin_before(*tmdbrows.SINCE):  # the add-on is updated before the skin
		manager.notify(t('Update the Lumen skin first'))
		return ()
	return picker.open_over(home, TmdbPicker, XML)
