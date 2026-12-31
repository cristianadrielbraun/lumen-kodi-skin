"""The menu of a card or a song of music: beside it, while the rest of the page goes dark (the skin's script-lumen-cardmenu.xml, tools/build_card_menu.py). Kodi's own would
cover what it is of. Where a card is, is in places.json (tools/build_records.py places()): the skin says only which place in its row it has.

A row of the menu is (its name, its picture, which group it is in, what it does); instead of doing something it can lead to more: a function that gives (title, rows), and is asked
once it is chosen. With an older skin it is Kodi's menu."""
import json
import os
import threading

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, music
from lumen.lang import t

XML = 'script-lumen-cardmenu.xml'
SINCE = 0, 88
LIST, SUB, DARKS, HOLES, PANELS = 9000, 9001, 9101, {'cover': 9111, 'face': 9112, 'sleeve': 9113, 'tracks': 9114, 'small': 9115, 'bill': 9116, 'song': 9117, 'pill': 9118}, (9200, 9300)  # keep in sync with tools/build_card_menu.py
WIDE, ROW, PAD, HEAD, MOST = 528, 72, 14, 52, 10  # the panel, with what is around its rows
GAP, EDGE = 26, 24  # to the card, to the screen's edge
FAR = 1200  # beyond the page, on a screen that is wider or taller
BACK = xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU, xbmcgui.ACTION_CONTEXT_MENU
ADDON = xbmcvfs.translatePath('special://home/addons/plugin.video.lumen')
ONE = threading.Lock()  # a second OK, before the menu is there, would open one more behind it


def _get(name):
	return xbmcgui.Window(10000).getProperty(name)


def _set(name, value=''):
	home = xbmcgui.Window(10000)
	home.setProperty('lumen.menu.' + name, value) if value else home.clearProperty('lumen.menu.' + name)


# --- where the card is ----------------------------------------------------------------------------------------------------


def place(row, params):
	"""(x, y, w, h, the shape it leaves lit) of the card that was pressed; row: of the Music tab, None on a page. None: it isn't known."""
	if config.skin_before(*SINCE):
		return None
	some = music._read(os.path.join(ADDON, 'resources', 'places.json'), None)
	if not some:
		return None
	of, down = None, 0
	if row is not None:
		of = some['home'].get(music.style_of(row))
	else:
		prop = lambda name: _get('lumen.mus.' + name)
		name = ((params.get('row') or '').split('.')[2:3] or [''])[0]
		at = prop('at')
		kind, wide, below = prop(at + '.kind'), xbmc.getInfoLabel('Skin.String(lumen_artist_page)') == 'wide', xbmc.getInfoLabel('Skin.String(lumen_album_page)') == 'below'
		if (params.get('row') or '').startswith('find.'):
			name, of = '', some['home'].get({'artists': 'round', 'songs': 'songs'}.get(params['row'].split('.')[1], 'cover'))
		elif name == 'songs':
			name = ('listed' if kind == 'playlist' else 'below') if below else 'beside'
			down = some['page']['low'] if name == 'beside' and xbmc.getCondVisibility('Player.HasAudio') else 0
		elif kind == 'genre' and name in ('albums', 'people', 'played'):
			name = 'genre_played' if name == 'played' else {'albums': 'genre', 'people': 'people'}[name] + ('w' if wide else '')
		elif kind == 'artist' and wide and prop(at + '.wide'):
			name = {'albums': 'lower', 'played': 'playedw'}.get(name, name)
		of = of or some['page'].get(name)
	if not of:
		return None
	n, column, line = (int(params[k]) if (params.get(k) or '').isdigit() else 0 for k in ('at', 'column', 'line'))
	across, lower = (column, line) if of['by'] == 'column' else (n, n)
	return of['x'] + of['across'] * across, of['y'] + of['down'] * lower + down, of['w'], of['h'], of['hole']


def _beside(card, high):
	"""(x, y, the side of the card it comes from) of a panel so high."""
	most_x, most_y = 1920 - EDGE - WIDE, 1080 - EDGE - high
	if not card:
		return (1920 - WIDE) // 2, (1080 - high) // 2, 'down'
	x, y, w, h, hole = card
	if hole in ('song', 'pill') or w > 1000:  # a line: under it, at its right end, or over it; to its left where neither has room
		right = round(min(x + w - WIDE, most_x))
		if y + h + 12 <= most_y:
			return right, round(y + h + 12), 'up'
		if y - 12 - high >= EDGE:
			return right, round(y - 12 - high), 'down'
	beside = round(min(max(EDGE, y + 4), most_y))
	if x + w + GAP <= most_x:
		return round(x + w + GAP), beside, 'left'
	if x - GAP - WIDE >= EDGE:
		return round(x - GAP - WIDE), beside, 'right'
	return most_x, beside, 'left'  # a card nearly as wide as the screen: over its right end, as what it says is at its left


# --- the window -----------------------------------------------------------------------------------------------------------


class Menu(xbmcgui.WindowXMLDialog):
	card, rows, more, chosen, started, focused = None, (), None, None, False, 0
	title, first = '', 0  # with a title it is only the second panel, as it opens behind a row

	def onInit(self):
		if self.started:
			return
		self.started = True
		self._darken()
		if self.title:
			self.more = self.rows
			_set('title', self.title)
			_set('alone', '1')
			self._put(1, SUB, self.rows)
			_set('sub', '1')
		else:
			self._put(0, LIST, self.rows)
		_set('on', '1')
		self._focus(SUB if self.title else LIST, min(self.first, len(self.rows) - 1))

	def _focus(self, id, at):
		"""What was hidden until now can have the focus with the next picture."""
		self.getControl(id).selectItem(at)
		for _ in range(60):
			self.setFocusId(id)
			if self.getFocusId() == id:
				return
			xbmc.sleep(15)

	def _darken(self):
		x, y, w, h = (round(v) for v in self.card[:4]) if self.card else (0, 0, 0, 0)
		for n, (left, top, wide, high) in enumerate(((-FAR, -FAR, 1920 + 2 * FAR, FAR + y), (-FAR, y + h, 1920 + 2 * FAR, FAR + 1080 - y - h), (-FAR, y, FAR + x, h), (x + w, y, FAR + 1920 - x - w, h))):
			self._lay(DARKS + n, left, top, wide, high)
		if self.card:
			self._lay(HOLES[self.card[4]], x, y, w, h)

	def _lay(self, id, x, y, w, h):
		control = self.getControl(id)
		control.setPosition(x, y)
		control.setWidth(max(0, w))
		control.setHeight(max(0, h))

	def _put(self, n, list_, rows):
		"""A panel, as high as its rows."""
		high = min(len(rows), MOST) * ROW + 2 * PAD + (HEAD if n else 0)
		x, y, way = _beside(self.card, high)
		if not n or self.title:
			_set('from', way)
		group = PANELS[n]
		self.getControl(group).setPosition(x, y)
		self.getControl(group + 1).setHeight(high + 80)
		self.getControl(group + 2).setHeight(high)
		items = []
		for k, (name, icon, part, does) in enumerate(rows):
			item = xbmcgui.ListItem(name, offscreen=True)
			item.setProperty('lumen.icon', 'lumen/circle/%s.png' % icon)
			if k and part != rows[k - 1][2]:
				item.setProperty('line', '1')
			if isinstance(does, More):
				item.setProperty('more', '1')
			items.append(item)
		self.getControl(list_).reset()
		self.getControl(list_).addItems(items)

	def _into(self, n):
		title, self.more = self.rows[n][3].asked()
		_set('title', title)
		self._put(1, SUB, self.more)
		_set('sub', '1')
		self._focus(SUB, min(1, len(self.more) - 1))

	def onClick(self, id):
		n = self.getControl(id).getSelectedPosition() if id in (LIST, SUB) else -1
		if n < 0 or not _get('lumen.menu.on'):
			return
		if id == LIST and isinstance(self.rows[n][3], More):
			return self._into(n)
		self.chosen = (self.more if id == SUB else self.rows)[n][3]
		self._leave()

	def onAction(self, action):
		what, sub = action.getId(), bool(_get('lumen.menu.sub'))
		if what in BACK or what == xbmcgui.ACTION_MOVE_LEFT and sub and not self.title:
			if not sub or self.title:
				return self._leave()
			_set('sub')
			self._focus(LIST, self.getControl(LIST).getSelectedPosition())
		elif what == xbmcgui.ACTION_MOVE_RIGHT and not sub:
			n = self.getControl(LIST).getSelectedPosition()
			if n >= 0 and isinstance(self.rows[n][3], More):
				self._into(n)

	def _leave(self):
		_set('on')
		if not config.lite():
			xbmc.sleep(110)  # it fades
		self.close()


class More:
	"""What is behind a row: asked() gives its title and its rows."""

	def __init__(self, asked):
		self.asked = asked


def _clear():
	for name in ('on', 'sub', 'title', 'hole', 'from', 'alone'):
		_set(name)


def show(rows, card, title='', first=1):
	"""Open it, and do what is chosen once it is gone. title: only a panel with that over its rows, on row first."""
	if not rows or not ONE.acquire(blocking=False):
		return
	try:
		does = _ask(rows, card, title, first)
	finally:
		ONE.release()
	if does:
		does()


def _ask(rows, card, title, first):
	"""What was chosen."""
	window = None
	if not config.skin_before(*SINCE):
		try:
			window = Menu(XML, ADDON, 'Default', '1080i')
		except RuntimeError:  # not with this skin
			pass
	if window is None:
		return _plain(rows)
	_clear()
	_set('hole', card[4] if card else '')
	window.card, window.rows, window.title, window.first = card, rows, title, first if title else 0
	try:
		window.doModal()
	finally:
		_clear()
	return window.chosen


def _plain(rows):
	while True:
		n = xbmcgui.Dialog().contextmenu([row[0] for row in rows])
		if n < 0:
			return None
		does = rows[n][3]
		if not isinstance(does, More):
			return does
		rows = does.asked()[1]
