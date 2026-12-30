"""The Overview: what Home's Library tab opens with, unless Lumen settings > Home > Library > Show overview is off.

It lists no titles. It is a page of tiles, each of which leads to its section of the library, in the view that the settings have
(skin.lumen, tools/build_library_tab.py): what you can go on with, what came last, and then as many of the others as have something in
them. publish() says which those are:
  lumen.over.n             how many tiles there are below the two at the top; empty: there is no title, and no Overview
  lumen.over.<n>.kind      what the n-th is, from 1: movies, tv, unwatched, sets, downloads (downloading while there are some to come), missing, space, manage
  lumen.over.<n>.name, .big, .line    its name, its number, and what it says under that
  lumen.over.<n>.warn      that line is in amber
  lumen.over.<n>.step      a bar this full (the picture's name: downloads._step)
  lumen.over.<n>.p1 to p28 posters, in the order of the section that the tile leads to, for them to become its first ones (go()): the last one that
                           came first, unless that wall is sorted by title or year. As many as four rows of it have; three for the downloads
  lumen.over.<n>.many      how many titles there are
  lumen.over.<n>.more<k>   how many titles there are besides k that are seen; empty: none. For each k that a tile of the skin has room for (SEEN)
  lumen.over.new.p<n>, .more<k>    the same of what came last, always in that order
  lumen.over.new.big       how many titles you have: the tile shows the last ones, whenever they came
  lumen.over.go            there is something to go on with, that you have; it changes when that does. The tile is a list of that one card
                           (action=mine_continue), so that it opens as any card does
  lumen.manage.<n>.do, .name, .line, .icon    the n-th of what Manage has, from 1, for its section (identify.py: choices())
go() is what the tiles do, and what leads back to them. The way there and back is one movement: tools/library_trip.py says how, and by which properties.
"""
import os
import threading
import time
import zlib

import xbmc
import xbmcgui

from lumen import cards, config, paths
from lumen.lang import t

SLOTS = 8  # tiles the skin has room for, below the first two
MANAGE = 8  # and what Manage's list has room for (tools/build_library_tab.py: CHOICES)
HERE, TILES = 'lumen.lib.in', 1500  # set while one of the sections shows; the skin's group of tiles
OFF = 'lumen_no_overview'
FLYING, LOADED = 28, 3  # posters that a tile takes to its section (tools/library_trip.py: TITLES), 20 of which it shows (build_library_tab.py: CARDS); on the downloads'
TRIP = .38  # seconds from a tile to its section (tools/library_trip.py: T)
OPENS, ROWS = .26, 5  # until a tile has opened under its light (build_library_tab.py: OPEN_MS); of the downloads that a poster can go to (library_trip.py: DL_ROWS)
SEEN = (4, 5, 6, 8, 9, 14, 20)  # how many posters stay in sight with the focus, on tiles of the widths there are (tools/build_library_tab.py: in_line())
NEW_SEEN = (5, 12)  # and on Recently added
WAIT = 2.5  # seconds for a section to have its titles
_said = {'sig': None}

# where each section is: under the tabs (the tab, its list), and in the side menu (its list). tools/build_library_tab.py
TABS = {'all': (1409, 1414), 'movies': (1401, 1411), 'tv': (1402, 1412), 'sets': (1408, 1413), 'downloads': (1403, 1160), 'manage': (1407, 1491)}  # Manage has a button in place of a tab
ALONE = 1410  # Manage's button in a section without a wall to put in order or to filter
SIDE = {'all': 1457, 'movies': 1451, 'tv': 1452, 'unwatched': 1453, 'sets': 1456, 'downloading': 1454, 'downloaded': 1455, 'manage': 1490}
MENU = 1440  # that menu
# its lines from the top, and what each needs to be there
LINES = (('all', ('lumen.lib.all',)), ('movies', ('lumen.lib.movies',)), ('tv', ('lumen.lib.shows',)), ('unwatched', ('lumen.lib.unwatched',)), ('sets', ('lumen.lib.sets',)),
         ('downloading', ('lumen.dl.enabled', 'lumen.lib.running')), ('downloaded', ('lumen.dl.enabled',)), ('manage', ('lumen.lib.rev',)))
SORTED = ('movie', 'tv', 'all', 'both')  # the walls that can be in another order (mine.py: order())
WALL = {'all': 'all', 'movies': 'movie', 'tv': 'tv'}  # a section's name as a wall's (browse.py)


def _stamp(path):
	try:
		return os.stat(path).st_mtime_ns
	except OSError:
		return None


def _row(media):
	return os.path.join(paths.PROFILE, 'widgets', config.CONTINUE[media] + '.json')


def going_on():
	"""The stored title you watched last and haven't finished, of those you have; None without any."""
	import json
	from lumen import mine
	some = []
	for media in config.PAGES:
		try:
			with open(_row(media), encoding='utf-8') as f:
				some += mine.owned(json.load(f).get('items') or [])[:1]
		except (OSError, ValueError):
			pass
	return max(some, key=lambda item: item.get('when') or '', default=None)


def continue_(params):
	"""action=mine_continue: [Card]."""
	from lumen import downloads
	item = going_on()
	if not item:
		return []
	card, resume = cards.of(dict(item, cw=True), cards.Look(), mine=True), item.get('resume')
	code = item.get('label2') if item['mediatype'] == 'episode' else ''
	left = downloads._duration(max(0, resume[1] - resume[0])) if resume and resume[1] > 100 else ''  # of 100: only the percent is known
	card.props.update(line='  ·  '.join(filter(None, (code, left))) or t('Next episode'), step=downloads._step(*resume) if resume else '', name='' if card.props.get('clearlogo') else card.label)
	return [card]


def _jobs():
	"""The downloads: ([those done, the last first], how many are to come, how many failed)."""
	from lumen import downloads
	every = downloads.status().get('jobs', [])
	return (sorted((job for job in every if job['status'] == 'done'), key=lambda job: job.get('finished') or 0, reverse=True),
	        sum(job['status'] in downloads.ACTIVE for job in every), sum(job['status'] == 'failed' for job in every))


def _downloads():
	"""The tile of the downloads, there as long as they are on."""
	from lumen import downloads, mine
	done, coming, failed = _jobs()
	if coming:  # how far they are is the downloads page's to say, once a second: the skin has it from there
		return dict(kind='downloading', name=t('Downloading'), big=mine._number(coming))
	titles = list(dict.fromkeys(('tv' if job['media'] == 'episode' else 'movie', job['tmdb_id']) for job in done))  # a show once, however many episodes
	known = downloads._titles(titles[:3 * LOADED])
	shown = [title for title in titles[:3 * LOADED] if known[title].get('poster')][:LOADED]
	rows = [{('tv' if job['media'] == 'episode' else 'movie', job['tmdb_id']) for job in jobs} for jobs in (
		[[job] for job in done] if _side() else [group['jobs'] for group in downloads.groups(downloads.status().get('jobs', []))])]
	return dict(kind='downloads', name=t('Downloads'), big=mine._number(len(done)), line=t('%d failed') % failed if failed else '' if done else t('Nothing downloaded yet'),
	            warn='1' if failed else '', **{'p%d' % n: known[title]['poster'] for n, title in enumerate(shown, 1)},
	            **{'r%d' % n: str(min(ROWS - 1, next((at for at, row in enumerate(rows) if title in row), 0))) for n, title in enumerate(shown, 1)})  # the row it is in, where it goes to


def _more(tile, many, seen):
	from lumen import mine
	for k in seen:
		left = many - k
		mine._set('%smore%d' % (tile, k), '' if left < 1 else '%d' % left if left < 1000 else '%dk' % (left // 1000))  # there is room for three figures


def _side():
	"""The sections are in a menu, not in tabs."""
	return xbmc.getInfoLabel('Skin.String(lumen_library_view)') in ('columns', 'details_side')


def _sort(wall):
	return xbmc.getInfoLabel('Skin.String(lumen_library_sort_%s)' % wall)


def _first(some, wall=None):
	"""The posters of the first of these titles, as that wall has them (mine.page()); None: the last ones that came."""
	from lumen import mine
	some, by = sorted(some, key=lambda title: title.added, reverse=True), mine.ORDERS.get(_sort(wall)) if wall else None
	items = mine.shown(some if by else some[:FLYING])
	if by:
		items = [item for _, item in sorted(zip(some, items), key=lambda pair: by(*pair))[:FLYING]]
	return [item['art'].get('poster') or '' for item in items]


def _tiles(movies, shows):
	"""[{kind, name...}] of what there is."""
	from lumen import browse, downloads, identify, mine
	pictures = lambda some, wall: {'p%d' % n: poster for n, poster in enumerate(_first(some, wall), 1)}
	out = []
	unseen = [title for title in movies + shows if not title.done]
	for kind, name, some, wall in (('movies', t('Movies'), movies, 'movie'), ('tv', t('TV Shows'), shows, 'tv'),
	                               ('unwatched', t('Not watched'), unseen, 'both' if _side() else 'all' if movies and shows else 'movie' if movies else 'tv')):
		if some:
			out.append(dict(kind=kind, name=name, big=mine._number(len(some)), many=len(some), **pictures(some, wall)))
	sagas = browse.sagas(movies)
	if sagas:
		out.append(dict(kind='sets', name=t('Collections'), big=mine._number(len(sagas)), many=len(sagas), **{'p%d' % n: saga.poster or saga.yours[0].poster for n, saga in enumerate(sagas[:FLYING], 1)}))
	on, jobs = downloads.enabled(), downloads.index().values()
	if on:
		out.append(_downloads())
	gaps = browse.gaps()
	missing = [len(gap.missing) for gap in gaps.values() if gap.missing]
	if missing:
		some = [title for title in shows if title.tmdb in gaps and gaps[title.tmdb].missing]
		out.append(dict(kind='missing', name=t('Missing episodes'), big=mine._number(sum(missing)), line=t('In 1 show') if len(missing) == 1 else t('In %d shows') % len(missing), many=len(some), **pictures(some, 'tv')))
	if on and any(job['status'] == 'done' for job in jobs):
		out.append(dict(kind='space', name=t('Space')))
	left = len(identify.waiting())
	out.append(dict(kind='manage', name=t('Manage'), big='', line=(t('1 file to identify') if left == 1 else t('%d files to identify') % left) if left else t('Folders and new files'), warn='1' if left else ''))
	return out[:SLOTS]


def publish(sig, movies, shows, force=False):
	"""Say what there is, when it has changed. sig: what the library's lists are made from (mine.py). force: also if not, as there are more details."""
	from lumen import downloads
	sig = sig, _side(), [_sort(wall) for wall in SORTED], downloads.enabled(), _jobs()[1:], time.strftime('%j'), [_stamp(_row(media)) for media in config.PAGES]
	if sig == _said['sig'] and not force:
		return
	from lumen import identify, mine
	offers = identify.choices()
	for n in range(MANAGE):
		what, name, line = offers[n] if n < len(offers) else ('', '', '')
		for of, text in (('name', name), ('line', line), ('icon', identify.icon(what) if what else ''), ('do', what)):
			mine._set('lumen.manage.%d.%s' % (n + 1, of), text)
	movies, shows = movies or mine.titles('movie'), shows or mine.titles('tv')
	some = _tiles(movies, shows) if movies or shows else []
	for n in range(SLOTS):
		tile = some[n] if n < len(some) else {}
		for what in ('kind', 'name', 'big', 'line', 'warn', 'many', *('p%d' % k for k in range(1, FLYING + 1)), *('r%d' % k for k in range(1, LOADED + 1))):
			mine._set('lumen.over.%d.%s' % (n + 1, what), str(tile.get(what) or ''))
		_more('lumen.over.%d.' % (n + 1), tile.get('many') or 0, SEEN)
	came = _first(movies + shows)
	for n in range(FLYING):
		mine._set('lumen.over.new.p%d' % (n + 1), came[n] if n < len(came) else '')
	every = len(movies) + len(shows)
	mine._set('lumen.over.new.big', mine._number(every) if every else '')
	mine._set('lumen.over.new.many', str(every))
	_more('lumen.over.new.', every, NEW_SEEN)
	item = going_on() if some else None
	mine._set('lumen.over.go', '%x' % zlib.crc32(str((item['path'], item.get('resume'), item.get('label2'), item['art'])).encode()) if item else '')
	if not item and _is('Control.HasFocus(1501)'):
		_focus(1502)  # that tile is gone
	mine._set('lumen.over.n', str(len(some)) if some else '')
	_said['sig'] = sig


# --- To a section, and back ------------------------------------------------------------------------------------------------

def _is(condition):
	return xbmc.getCondVisibility(condition)


def _until(condition, seconds=1.0):
	"""Whether it holds, once it does or that long after."""
	until = time.monotonic() + seconds
	while not _is(condition):
		if time.monotonic() > until:
			return False
		time.sleep(0.02)
	return True


def _focus(control, *more):
	xbmc.executebuiltin('SetFocus(%s)' % ','.join(str(one) for one in (control, *more)), True)


def _manage_button(home):
	"""Manage's under the tabs: beside the order and the filter, or alone where there is no wall of titles (tools/build_library_tab.py: BUTTONS)."""
	beside = home.getProperty('lumen.lib.beside')
	return TABS['manage'][0] if beside in ('all', 'tv') or beside == 'movies' and home.getProperty('lumen.lib.movies') else ALONE


def _tile(home, section, side):
	"""The tile that a section goes back to: the one that led to it, or if you went on to another one, that one's: 'new', or 1 to 8."""
	was = home.getProperty('lumen.over.left')
	kinds = {home.getProperty('lumen.over.%d.kind' % n): str(n) for n in range(1, SLOTS + 1)}
	if was and home.getProperty('lumen.over.section') == section and (was == 'new' or was in kinds.values()):
		return was
	return kinds.get({'downloading': 'downloads', 'downloaded': 'downloads'}.get(section, section)) or kinds.get(section) or 'new'


def _sections(home, side):
	"""The names of the sections that there are, as they are one after the other."""
	if side:
		return [name for name, needs in LINES if all(home.getProperty(one) for one in needs)]
	from lumen import mine
	there = {at: bool(home.getProperty(needs)) for at, needs in mine.WHERE}
	there['movies'] = there.get('movies') or not home.getProperty('lumen.lib.shows')
	return [at for at in TABS if there.get(at)]


class Trip:
	"""What the skin draws between a tile and its section (tools/library_trip.py). with: it is over by the end, whatever happens."""

	def __init__(self, home, way, tile, section, side, to=None):
		self.home, self.way, self.off = home, way, config.lite()
		if self.off:
			return
		kind = home.getProperty('lumen.over.%s.kind' % tile)
		titled = tile == 'new' or kind in ('movies', 'tv', 'unwatched', 'sets')
		self.cards = titled or kind == 'missing'
		managed = kind == 'manage'  # no posters, but all that it has flies
		some = _sections(home, side)
		was = home.getProperty('lumen.over.left')
		said = {'was': was if way == 'back' and was != tile else '', 'left': tile, 'section': section, 'cards': '1' if self.cards else '', 'grows': '' if titled or not self.cards else '1', 'plain': '' if titled or managed else '1',
		        'many': home.getProperty('lumen.over.%s.many' % tile),
		        'to': to or str(some.index(section) if section in some else 0), 'list': ''}
		for name, value in {**said, 'hold': way, 'trip': way}.items():  # trip last: everything starts then
			home.setProperty('lumen.over.' + name, value)
		home.clearProperty('lumen.over.soft')
		self.since = time.monotonic()

	def __enter__(self):
		return self

	def rest(self, seconds=TRIP):
		"""Waits until so long after it began."""
		if not self.off:
			time.sleep(max(0, self.since + seconds - time.monotonic()))

	def listed(self):
		"""The section's list is there: what comes after the posters can come."""
		if not self.off:
			self.rest(.42 * TRIP)
			self.home.setProperty('lumen.over.list', '1')

	def __exit__(self, *_):
		if self.off:
			return
		try:
			if self.home.getProperty('lumen.over.trip') == self.way:
				self.rest()
				self.home.setProperty('lumen.over.list', '1')
				self.home.clearProperty('lumen.over.hold')
				time.sleep(.15)
		finally:
			for name in ('hold', 'trip', 'was'):
				self.home.clearProperty('lumen.over.' + name)


_going = threading.Lock()


def go(params):
	"""action=mine_go: to a section of the library (to: a tile's kind, or recent), or back to the tiles (over). A key on the way there waits for its end."""
	with _going:
		_go(params.get('to'), xbmcgui.Window(10000))


def _back(home):
	if config.skin_bool(OFF) or not home.getProperty('lumen.over.n'):
		_focus(9004)
		return
	if not home.getProperty(HERE):
		return  # a second Back while the first one went
	side = _side()
	section = xbmc.getInfoLabel('Container(%d).ListItem.Property(key)' % MENU) if side else home.getProperty('lumen.lib.at')
	tile = _tile(home, section, side)
	with Trip(home, 'back', tile, section, side):
		home.clearProperty(HERE)
		if _until('Control.IsVisible(%d)' % TILES):
			at = 1502 if tile == 'new' else 1510 + int(tile)
			_focus(at)
			until = time.monotonic() + OPENS
			while not config.lite() and time.monotonic() < until and _is('Control.HasFocus(%d)' % at):  # the tile opens under what comes back, unless you go on
				time.sleep(.02)


def _go(to, home):
	if to == 'over':
		_back(home)
		return
	side = _side()
	if to == 'manage' and not side and (home.getProperty(HERE) or config.skin_bool(OFF) or not home.getProperty('lumen.over.n')):  # not from a tile: its button under the tabs, which has opened it
		tab, target = _manage_button(home), TABS[to][1]
		if _until('Control.IsVisible(%d)' % target) and _is('Control.HasFocus(%d)' % tab):
			_focus(target, 0, 'absolute')
		return
	if home.getProperty(HERE):
		return  # OK twice
	there = lambda name: all(home.getProperty(needs) for needs in dict(LINES)[name])
	everything = next((name for name in ('all', 'movies', 'tv') if there(name)), 'movies')
	section, by = {'recent': (everything, {}), 'missing': ('tv', {'gaps': '1'}), 'unwatched': ('unwatched', {}) if side else (everything, {'only': 'unwatched'}),
	               'downloading': ('downloading' if side else 'downloads', {}),
	               'downloads': (('downloading' if there('downloading') else 'downloaded') if side else 'downloads', {})}.get(to, (to, {}))
	tile = 'new' if to == 'recent' else next((str(n) for n in range(1, SLOTS + 1) if home.getProperty('lumen.over.%d.kind' % n) == to), 'new')
	with Trip(home, 'in', tile, section, side, 'filter' if by and not side else 'manage' if section == 'manage' and not side else None) as trip:
		_open(to, home, trip, section, by, side, there)


def _open(to, home, trip, section, by, side, there):
	from urllib.parse import urlencode
	from lumen import browse
	wall = WALL.get(section)
	if wall:
		was = browse._chosen(wall), home.getProperty('lumen.lib.o.' + wall)
		now = by, '&sort=added' if to == 'recent' else ''
		other = was != now
		if other:  # its cards go before it is seen, for the others to start at the first one
			home.setProperty('lumen.lib.empty', wall)
			home.setProperty('lumen.lib.f.' + wall, '&' + urlencode(by) if by else '')
			home.setProperty('lumen.lib.said.' + wall, browse.said(by))
			home.setProperty('lumen.lib.o.' + wall, now[1])
	else:
		other = False
	try:
		if side:
			home.setProperty(HERE, '1')
			if not _until('Control.IsVisible(%d)' % MENU):
				return
			_focus(MENU, [name for name, _ in LINES if there(name)].index(section), 'absolute')
			target, at = SIDE[section], MENU
		else:
			if section == 'manage':  # its button is with those of the first section
				home.setProperty('lumen.lib.beside', next((name for name in ('all', 'movies', 'tv') if there(name)), 'movies'))
				home.setProperty('lumen.lib.tiled', '1')  # Back from its button goes to its tile
			home.setProperty('lumen.lib.at', section)
			home.setProperty(HERE, '1')
			at, target = TABS[section]
			if section == 'manage':
				at = _manage_button(home)
			if not _until('Control.IsVisible(%d)' % at):
				return
			_focus(at)
		shown = _until('Control.IsVisible(%d)' % target)
		if other:
			_until('Integer.IsEqual(Container(%d).NumItems,0)' % target)
	finally:
		if wall:
			home.clearProperty('lumen.lib.empty')
	if shown and _until('Integer.IsGreater(Container(%d).NumItems,0) + Control.HasFocus(%d) | !Control.HasFocus(%d)' % (target, at, at), WAIT) and _is('Control.HasFocus(%d)' % at):
		_focus(target, *(() if trip.off and not other else (0, 'absolute')))  # unless you went on meanwhile. From the first title on: the tile's posters are the first ones
		trip.listed()
		until = time.monotonic() + .2  # its ring and its card settle under what flew, unless you go on
		while not trip.off and time.monotonic() < until and _is('Control.HasFocus(%d) + Integer.IsEqual(Container(%d).CurrentItem,1)' % (target, target)):
			time.sleep(.02)
