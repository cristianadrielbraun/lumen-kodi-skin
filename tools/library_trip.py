"""From a tile of the Library tab's Overview to its section and back, as one movement: what flies between both. build_library_tab.py writes it into
Includes_LumenOverTrip<view>.xml, which Kodi reads only while that view is chosen, and not in Lite.

The tile's posters become the first ones of the wall, or the small ones that its lines begin with, and those that aren't seen on the tile leave from behind its last one;
the ring goes to the first title, the tile's surface opens out into the page, its name and number go to the tab. The other tiles step aside (away()). Back is the same the other way.
All that flies is drawn here, over both pages, whose own things are hidden meanwhile (held()): nothing waits for the section's list, which takes over once it is there.

The add-on runs it (lumen/overview.py go()), by these properties of Home:
  lumen.over.left   the tile: new (Your library), or 1 to 8. It stays while the section shows
  lumen.over.trip   in, back: what flies is drawn. Set last, as everything starts then
  lumen.over.hold   in, back: the pages' own things are hidden. It is cleared a moment before trip, for what flies to cover the change
  lumen.over.cards  the tile has posters of titles
  lumen.over.grows  it has none, but its section does: they come from a little further down (Missing episodes)
  lumen.over.plain  it has words where others have posters: they fade
  lumen.over.many   how many titles there are to draw
  lumen.over.to     which tab, or line of the menu, its section is: from 0; or filter
  lumen.over.list   the section's list is there: lines of titles come in before the movement ends
  lumen.over.soft   the section was left with Home's Library button: nothing flies, as the focus stays there, and both pages cross over
  lumen.over.was    going back to another tile than the one that was opened: that one
Every control that flies has the same <visible>, and one animation for each place that a tile can have (plays()), of which the one whose condition holds plays. They
begin when they are seen, and a key that comes on the way waits for the end (go()): there is no turning around half way."""
import math

import fit_screens
from build_dialogs import E, LITE, anim, box, control, effect, image, include, label, use_if, vis

T, LAG, LINE_LAG, ASIDE = 380, 10, 4, 60  # ms; from poster to poster; from line to line; px that the other tiles move
OUT = dict(tween='cubic', easing='out')
PROP = 'Window(Home).Property(lumen.over.%s)'
is_ = lambda what, value: 'String.IsEqual(%s,%s)' % (PROP % what, value)
HOLD, FLIES = '!String.IsEmpty(%s)' % (PROP % 'hold'), '!String.IsEmpty(%s)' % (PROP % 'trip')
IN, BACK = is_('trip', 'in'), is_('trip', 'back')
HERE = '!$EXP[L_LibraryOver]'  # a section shows: one was opened, or there is no Overview
SOFT = '!String.IsEmpty(%s)' % (PROP % 'soft')
GROWS, PLAIN = ('!String.IsEmpty(%s)' % (PROP % what) for what in ('grows', 'plain'))
CARDS = '!String.IsEmpty(%s)' % (PROP % 'cards')
DL_ROWS = 5  # of the downloads that a poster can go to (lumen/overview.py: ROWS)
TITLES = 28  # posters that can fly (lumen/overview.py: FLYING): four rows of a wall, which a taller screen shows
MANY = 'Integer.IsGreater(%s,%%d)' % (PROP % 'many')
at = lambda part: str(round(T * part))
late = lambda ms: {'delay': str(round(ms))} if round(ms) else {}
fade = lambda a, b, time, delay=0, **more: effect('fade', str(a), str(b), str(round(time)), **late(delay), **more)
two = lambda *p: '%s,%s' % tuple(('%.2f' % v).rstrip('0').rstrip('.') for v in p)
slide = lambda a, b, time=T, delay=0: effect('slide', two(*a), two(*b), str(round(time)), **late(delay), **OUT)


def plays(*effects, condition):
	"""One of the ways a control can go: from when its condition holds. Not a Visible animation: Kodi leaves the last one of those applied as another one of the same control plays."""
	return anim('Conditional', *effects, condition=condition, reversible='false')


def zoom(place, a, b, time=T, delay=0):
	"""From a to b, (across, down) in %, with the upper left corner staying where it is."""
	return effect('zoom', two(*a), two(*b), str(round(time)), center=two(*place[:2]), **late(delay), **OUT)


def between(rect, start, end, delay=0, *more):
	"""What draws `rect` as it goes from the rectangle start to the rectangle end. The zoom comes last, as Kodi does the last one first."""
	x, y, w, h = rect
	far = lambda r: (r[0] - x, r[1] - y)
	size = lambda r: (100 * r[2] / w, 100 * r[3] / h)
	return [*more, slide(far(start), far(end), delay=delay), *([zoom(rect, size(start), size(end), delay=delay)] if size(start) != (100, 100) or size(end) != (100, 100) else [])]


class Trip:
	"""lib: build_library_tab. name: of the view. cells: (rect of the n-th title's picture, column, row); first: that of the first one while it has the focus;
	manage: (x, y, width) of what Manage has; sign: where the drawing of the menu's first line is, or Manage's if its tab were the first; page: what the tile's surface opens out to; ring: where the ring ends, and whether it fades there into a light; to(n): where the n-th tab's, or line's, name is."""

	def __init__(self, lib, name, lists, cells, first, page, ring, fades, to, filter_, thumbs, light, manage, sign):
		self.lib, self.name, self.lists, self.cells, self.first, self.page, self.ring, self.fades = lib, name, lists, cells, first, page, ring, fades
		self.to, self.filter, self.thumbs, self.light, self.manage, self.sign = to, filter_, thumbs, light, manage, sign


def places(lib):
	"""{(x, y, w, h): [(tile, [with so many tiles])]}. Your library's first: (tile new, True: beside Continue)."""
	out = {(964, lib.FIRST_Y, 916, lib.FIRST_H): [('new', True)], (40, lib.FIRST_Y, 1840, lib.FIRST_H): [('new', False)]}
	for n in range(1, lib.SLOTS_ + 1):
		for k, place in enumerate(lib.tile_places(n)):
			mine = out.setdefault(place, [])
			if mine and mine[-1][0] == k + 1:
				mine[-1][1].append(n)
			else:
				mine.append((k + 1, [n]))
	return out


def n_is(some):
	return '[%s]' % ' | '.join(is_('n', n) for n in some)


def from_which(tile, ns, lib):
	return '%s + %s' % (is_('left', tile), (lib.GO if ns else '!' + lib.GO) if tile == 'new' else n_is(ns))


def expressions(lib):
	"""Where the tile is: L_OverFrom<n>, by places(); and only across, or down."""
	every = places(lib)
	of = lambda test: ' | '.join('[%s]' % from_which(tile, ns, lib) for place, who in every.items() if test(place) for tile, ns in who)
	out = [E('expression', of(lambda p: p == place), name='L_OverFrom%d' % n) for n, place in enumerate(every)]
	for name, pick in (('X', lambda p: (p[0], p[2])), ('Y', lambda p: (p[1], p[3]))):
		out += [E('expression', of(lambda p: pick(p) == way), name='L_OverFrom%s%d_%d' % (name, *way)) for way in dict.fromkeys(map(pick, every))]
	return out


def slots(lib, place):
	"""[(x, y, w, h)] of the posters of a tile that has the focus, on the page, and how many of them are seen: the others lie behind the last one. How much of that one shows."""
	x, y, w, h = place
	small = h != lib.FIRST_H
	high = (h - lib.TITLED_Y - 20) // 3 * 3 if small else 309
	wide, down = high * 2 // 3 if small else 206, lib.TITLED_Y if small else 84
	line = [far for _, far in lib.in_line(w - 56, wide, 'small' if small else 'big') if far is not None]
	return [(x + 28 + line[min(k, len(line) - 1)], y + down, wide, high) for k in range(TITLES)], len(line), line[1]


def titled(lib):
	"""The places of tiles that can have posters of titles: [(its number, place)]."""
	return [(n, place) for n, (place, who) in enumerate(places(lib).items()) if any(tile == 'new' or tile <= len(lib.TITLED) for tile, _ in who)]


def pictures(trip):
	"""L_OverPic<k>: the k-th title's poster: the tile's, or back, what the list shows there now."""
	return [trip.lib.variable('L_OverPic%d' % k, *[('$INFO[Container(%d).ListItemPosition(%d).Property(poster)]' % (id, k), '%s + %s' % (BACK, when)) for id, when in trip.lists],
	                          *[('$INFO[%s]' % (PROP % ('%s.p%d' % (tile, k + 1))), is_('left', tile)) for tile in ('new', *range(1, trip.lib.SLOTS_))]) for k in range(len(trip.cells))]


def on_screen(y, h, lined):
	"""A condition, where a taller screen has room for what is at y: a wall runs out below, of lines there are only whole ones."""
	low = lambda high: y + (h + 6 if lined else 0) < high + (1 if lined else 0)
	some = [(w, high) for w, high in fit_screens.SHAPES if low(high)]
	return '' if low(1080) else ' + [%s]' % (' | '.join('String.IsEqual(Skin.AspectRatio,%d:%d)' % shape for shape in some) or 'false')


def shade(trip, cell, k, every, mask):
	"""What lies over the last poster that a tile shows, on that poster: gone at once, and there again before the end. The number on it: more()."""
	last = [n for n, _, seen, _ in every if seen == k + 1]
	return control('image', *box(*cell), E('texture', mask, colordiffuse=trip.lib.MORE), vis('[%s] + %s + ![%s]' % (' | '.join('$EXP[L_OverFrom%d]' % n for n in last), MANY % (k + 1), GROWS)),
	               plays(fade(100, 0, .2 * T), condition=IN), plays(fade(0, 100, .35 * T, .65 * T), condition=BACK)) if last else None


def cards(trip):
	lib, out = trip.lib, []
	every = [(n, *slots(lib, place)) for n, place in titled(lib)]
	columns = max(c for _, c, _ in trip.cells) + 1
	for k, (cell, column, row) in enumerate(trip.cells):
		lined = columns == 1
		moves = []
		for n, slot, seen, _ in every:
			start = slot[k]
			below = row and not lined  # from below the poster of the same column: little travels
			if below:
				x, y, w, h = slot[column]
				start = (x, y + row * (h + 14), w, h)
			when = '$EXP[L_OverFrom%d]' % n
			lag = k * LINE_LAG if lined else column * LAG + row * 2 * LAG
			moves.append(plays(*between(cell, start, trip.first if k == 0 else cell, lag, *([fade(0, 100, .45 * T, .25 * T + lag)] if below else [])), condition='%s + %s + ![%s]' % (IN, when, GROWS)))
			lag = ((len(trip.cells) - 1 - k) * LINE_LAG if lined else (columns - 1 - column) * LAG) * .35
			moves.append(plays(*between(cell, cell, start, lag, *([fade(100, 0, .35 * T)] if below else [])), condition='%s + %s + ![%s]' % (BACK, when, GROWS)))
		lag = k * LINE_LAG if lined else column * LAG + row * 2 * LAG
		low = cell[0], cell[1] + 40, *cell[2:]
		moves += [plays(*between(cell, low, trip.first if k == 0 else cell, lag, fade(0, 100, .45 * T, .15 * T + lag)), condition='%s + %s' % (IN, GROWS)),
		          plays(*between(cell, cell, low, 0, fade(100, 0, .35 * T)), condition='%s + %s' % (BACK, GROWS))]
		x, y, w, h = cell
		there = '%s + %s' % (FLIES, MANY % k) + on_screen(y, h, lined)
		mask = 'lumen/mask_poster%s.png' % ('_small' if lined else '')
		out.append(control('group', *box(0, 0, 1920, 1080), vis('%s + %s' % (there, CARDS)), *moves,
		                   image(x, y, w, h, 'lumen/slot_poster%s.png' % ('_small' if lined else ''), None, None, HOLD),  # not as the poster fades: it would be darker
		                   control('image', *box(x, y, w, h), E('aspectratio', 'scale', scalediffuse='false'), E('texture', '$VAR[L_OverPic%d]' % k, background='true', diffuse=mask, fallback=lib.NO_POSTER)),
		                   shade(trip, cell, k, every, mask)))
	return out[::-1]


def stay(trip):
	"""The posters that the tile shows and the first row has no room for: they go, and come back, where they lie."""
	lib, out = trip.lib, []
	across = max(c for _, c, _ in trip.cells) + 1
	every = [(n, *slots(lib, place)) for n, place in titled(lib)]
	if across == 1:
		return []
	for k in range(across, max(seen for _, _, seen, _ in every)):
		x, y, w, h = cell = trip.cells[k][0]
		moves = []
		for n, line, seen, _ in every:
			if k < seen:
				there = lambda *f: [*f, slide((line[k][0] - x, line[k][1] - y), (line[k][0] - x, line[k][1] - y), 0), zoom(cell, *[(100 * line[k][2] / w, 100 * line[k][3] / h)] * 2, 0)]
				moves += [plays(*there(fade(100, 0, .36 * T)), condition='%s + $EXP[L_OverFrom%d]' % (IN, n)), plays(*there(fade(0, 100, .4 * T, .55 * T)), condition='%s + $EXP[L_OverFrom%d]' % (BACK, n))]
		some = ' | '.join('$EXP[L_OverFrom%d]' % n for n, _, seen, _ in every if k < seen)
		out.append(control('group', *box(0, 0, 1920, 1080), vis('%s + %s + ![%s] + %s + [%s]' % (FLIES, CARDS, GROWS, MANY % k, some)), *moves, control('image', *box(*cell), E('aspectratio', 'scale', scalediffuse='false'),
		                   E('texture', '$VAR[L_OverPic%d]' % k, background='true', diffuse='lumen/mask_poster.png', fallback=lib.NO_POSTER)), shade(trip, cell, k, every, 'lumen/mask_poster.png')))
	return out[::-1]


def more(trip):
	"""How many more titles there are, over the last poster that the tile shows: there again as they come back to it."""
	lib, out = trip.lib, []
	for n, place in titled(lib):
		line, seen, apart = slots(lib, place)
		x, y, w, h = line[seen - 1]
		small, who = place[3] != lib.FIRST_H, places(lib)[place]
		says = [control('group', *box(0, 0, 1920, 1080), vis(is_('left', tile) + ' + Control.HasFocus(%d)' % (1502 if tile == 'new' else 1510 + tile) + ' + !String.IsEmpty(%s)' % (PROP % ('%s.more%d' % (tile, seen)))), label(x + w - apart, y, apart, h, 'L_SrcQ' if small else 'L_SrcTitle', 'FFFFFFFF', '$INFO[%s,+]' % (PROP % ('%s.more%d' % (tile, seen))), None, 'center')) for tile, _ in who]
		out.append(control('group', *box(0, 0, 1920, 1080), vis('%s + ![%s] + $EXP[L_OverFrom%d]' % (BACK, PLAIN, n)), plays(fade(0, 100, .35 * T, .65 * T), condition=BACK), *says))
	return out


def surfaces(trip):
	"""The tile's surface, which opens out into the page. One for each place: its corners are the tile's."""
	out = []
	for n, place in enumerate(places(trip.lib)):
		x, y, w, h = place
		out.append(control('group', *box(0, 0, 1920, 1080), vis('%s + [%s | ![%s]] + $EXP[L_OverFrom%d]' % (HOLD, IN, PLAIN, n)),
		                   plays(*between(place, place, trip.page, 0, fade(100, 0, .6 * T, .05 * T)), condition=IN),
		                   plays(*between(place, trip.page, place, 0, fade(0, 100, .55 * T, .25 * T)), condition=BACK),
		                   *[image(x, y, w, h, 'lumen/over_tile.png', '14FFFFFF', '32') for _ in range(2)]))
	return out


def ring(trip, end, when, fades):
	"""The ring, from the tile to the first title and back: corners that only slide and lines that get longer, so that it stays as thick and as round."""
	lib = trip.lib
	corner, thick, out = lib.RING_CORNER, lib.RING_LINE, lib.RING_OUT
	across, down = (list(dict.fromkeys(pick(p) for p in places(lib))) for pick in (lambda p: (p[0], p[2]), lambda p: (p[1], p[3])))
	ex, ey, ew, eh = end
	shown = vis('%s + %s + %s' % (FLIES, HOLD, when))  # the page's own takes over in one frame
	def slides(name, ways, side):
		"""side: 0 for the left or upper edge, 1 for the other one."""
		a, size = (ex, ew) if name == 'X' else (ey, eh)
		moves = []
		for from_, long in ways:
			by = from_ - out - a if not side else from_ + long + out - a - size
			far = (by, 0) if name == 'X' else (0, by)
			for way, ends in ((IN, (far, (0, 0))), (BACK, ((0, 0), far))):
				moves.append(plays(slide(*ends), condition='%s + $EXP[L_OverFrom%s%d_%d]' % (way, name, from_, long)))
		return moves
	def grows(name, ways, rect):
		moves = []
		for from_, long in ways:
			start = (from_ - out + corner, rect[1], long + 2 * out - 2 * corner, rect[3]) if name == 'X' else (rect[0], from_ - out + corner, rect[2], long + 2 * out - 2 * corner)
			for way, ends in ((IN, (start, rect)), (BACK, (rect, start))):
				moves.append(plays(*between(rect, *ends), condition='%s + $EXP[L_OverFrom%s%d_%d]' % (way, name, from_, long)))
		return moves
	whole, parts = lambda: box(0, 0, 1920, 1080), []
	for right in (0, 1):
		x = ex + right * (ew - corner)
		parts.append(control('group', *whole(), shown, *slides('X', across, right),
		                     *[control('group', *whole(), shown, *slides('Y', down, low), control('image', *box(x, ey + low * (eh - corner), corner, corner), E('texture', 'lumen/ring_tile_corner.png', **(
			                     {'flipx': 'true'} if right else {}), **({'flipy': 'true'} if low else {})))) for low in (0, 1)],
		                     (lambda rect: control('group', *whole(), shown, *grows('Y', down, rect), image(*rect, 'lumen/white.png')))((ex + right * (ew - thick), ey + corner, thick, max(2, eh - 2 * corner)))))
	for low in (0, 1):
		rect = (ex + corner, ey + low * (eh - thick), ew - 2 * corner, thick)
		parts.append(control('group', *whole(), shown, *slides('Y', down, low), control('group', *whole(), shown, *grows('X', across, rect), image(*rect, 'lumen/white.png'))))
	return control('group', *whole(), shown, plays(fade(0, 100, .2 * T), condition=BACK), plays(fade(100, 0, .4 * T, .6 * T), condition=IN) if fades else None, *parts)


def names(trip):
	"""The tile's name and number, on their way to the tab's, or to the line of the menu: they are gone before they are there, as it comes."""
	lib, every = trip.lib, places(trip.lib)
	(nx, ny), (cx, cy), step, stops = trip.to
	of = lambda what: trip.lib.variable('L_OverSays' + what, *[('$INFO[%s]' % (PROP % ('%s.%s' % (tile, what.lower()))), is_('left', tile)) for tile in range(1, lib.SLOTS_ + 1)],
	                                    *([(lib.LIBRARY, None)] if what == 'Name' else [('$INFO[%s]' % (PROP % 'new.big'), None)]))
	whole = lambda: box(0, 0, 1920, 1080)
	shown = '%s + [%s | ![%s]]' % (HOLD, IN, PLAIN)  # one with words fades in as it is
	def text(what, end, from_, colour, font, w, high, align, when=None):
		moves, stopped = [], []
		for n, (x, y, tw, h) in enumerate(every):
			sx, sy = from_(x, y, tw, h)
			for way, ends in ((IN, ((sx - end[0], sy - end[1]), (0, 0))), (BACK, ((0, 0), (sx - end[0], sy - end[1])))):
				moves.append(plays(slide(*ends), condition='%s + $EXP[L_OverFrom%d]' % (way, n)))
		for n in range(1, stops):
			far = (step[0] * n, step[1] * n)
			for way, ends in ((IN, ((0, 0), far)), (BACK, (far, (0, 0)))):
				stopped.append(plays(slide(*ends), condition='%s + %s' % (way, is_('to', n))))
		if trip.filter:
			for when, by in lib.FEWER:  # the tabs are in the middle: with fewer of them the first one is further to the right
				for way, ends in ((IN, ((0, 0), (by, 0))), (BACK, ((by, 0), (0, 0)))):
					stopped.append(plays(slide(*ends), condition='%s + !%s + [%s]' % (way, is_('to', 'filter'), when)))
			far = (trip.filter[0] - end[0], trip.filter[1] - end[1])
			for way, ends in ((IN, ((0, 0), far)), (BACK, (far, (0, 0)))):
				stopped.append(plays(slide(*ends), condition='%s + %s' % (way, is_('to', 'filter'))))
		seen = '%s + %s' % (shown, when) if when else shown
		if trip.filter:  # a button says no number, and Manage's tab no name: they stay where they are, and go
			other = is_('to', 'filter') if what == 'Big' else '$EXP[L_OverToManage]'
			stays = [plays(slide((from_(*place)[0] - end[0], from_(*place)[1] - end[1]), (from_(*place)[0] - end[0], from_(*place)[1] - end[1]), 0), condition='%s + $EXP[L_OverFrom%d]' % (FLIES, n)) for n, place in enumerate(every)]
			alone = '%s + %s' % (seen, other)
			seen += ' + ![%s]' % other
			return control('group', *whole(), control('group', *whole(), vis(alone), plays(fade(100, 0, .3 * T), condition=IN), plays(fade(0, 100, .3 * T, .6 * T), condition=BACK), *stays,
			                                          label(end[0], end[1], w, high, font, colour, '$VAR[L_OverSays%s]' % what, None, align)), moving(seen, moves, stopped, end, w, high, font, colour, what, align))
		return moving(seen, moves, stopped, end, w, high, font, colour, what, align)
	def moving(seen, moves, stopped, end, w, high, font, colour, what, align):
		return control('group', *whole(), vis(seen), plays(fade(100, 0, .45 * T, .2 * T), condition=IN), plays(fade(0, 100, .45 * T, .35 * T), condition=BACK),
		               control('group', *whole(), vis(seen), *moves, control('group', *whole(), vis(seen), *stopped, label(end[0], end[1], w, high, font, colour, '$VAR[L_OverSays%s]' % what, None, align))))
	return [of('Name'), of('Big')], [
		text('Name', (nx, ny), lambda x, y, w, h: (x + 28, y + 22), 'E6FFFFFF', 'L_Header', 400, 40, None),
		text('Big', (cx - 300, cy), lambda x, y, w, h: (x + w - 28 - 300, y + 14), 'FFFFFFFF', 'L_PageTitle', 300, 56, 'right', '![%s]' % PLAIN)]


def loaded(trip):
	"""The downloads' three posters. Each goes to the picture of the row that its title is in, which overview.py says (r1 to r3: all the films are one row), and gives way to it."""
	lib, out = trip.lib, []
	says = lambda n, k, row: '[%s + %s]' % (is_('left', n), is_('%d.r%d' % (n, k), row))
	kinds = '[%s]' % ' | '.join('[%s + %s]' % (is_('left', n), is_('%d.kind' % n, 'downloads')) for n in range(1, lib.SLOTS_ + 1))
	some = [(n, place) for n, (place, who) in enumerate(places(lib).items()) if any(tile != 'new' for tile, _ in who)]
	x, y, w, h, pitch = trip.thumbs
	pics = [lib.variable('L_OverDl%d' % k, *[('$INFO[%s]' % (PROP % ('%d.p%d' % (n, k))), is_('left', n)) for n in range(1, lib.SLOTS_ + 1)]) for k in (1, 2, 3)]
	for k in (2, 1, 0):
		cell = (x + (w - h * 2 / 3) / 2, y, h * 2 / 3, h)
		moves, down = [], []  # to the first row, and from there down to its own
		for row in range(1, DL_ROWS):
			when = '[%s]' % ' | '.join(says(n, k + 1, row) for n in range(1, lib.SLOTS_ + 1))
			down += [plays(slide((0, 0), (0, row * pitch), delay=k * LAG), condition='%s + %s' % (IN, when)), plays(slide((0, row * pitch), (0, 0), delay=k * LAG * .35), condition='%s + %s' % (BACK, when))]
		for n, (tx, ty, tw, th) in some:
			mid = tx + tw - 20 - lib.STACK * k - 50 + lib.opened(tw)[k], ty + (th - 150) // 2 + 75
			big = lib.GROWN
			start = (mid[0] - big / 2, mid[1] - big * .75, big, big * 1.5)
			moves += [plays(*between(cell, start, cell, k * LAG, fade(100, 0, .4 * T, .5 * T)), condition='%s + $EXP[L_OverFrom%d]' % (IN, n)),
			          plays(*between(cell, cell, start, k * LAG * .35, fade(0, 100, .3 * T, .05 * T)), condition='%s + $EXP[L_OverFrom%d]' % (BACK, n))]
		cell = tuple(round(v) for v in cell)
		out.append(control('group', *box(0, 0, 1920, 1080), vis('%s + %s' % (FLIES, kinds)), *down, control('group', *box(0, 0, 1920, 1080), *moves, control('image', *box(*cell), E('aspectratio', 'scale', scalediffuse='false'), E(
			'texture', '$VAR[L_OverDl%d]' % (k + 1), background='true', diffuse='lumen/mask_poster_small.png')))))
	return pics, out


def managed(trip):
	"""What Manage's tile has: its sign goes to the line of the menu, or fades where there is none; the drawings of what is in Manage come out of it, one after the other, as posters do out of the others; its line of text fades."""
	lib, whole = trip.lib, lambda: box(0, 0, 1920, 1080)
	some = [(n, place) for n, (place, who) in enumerate(places(lib).items()) if any(tile != 'new' for tile, _ in who)]
	shown = '%s + $EXP[L_OverToManage]' % FLIES
	x, y, w = trip.manage
	sign = lambda place: (place[0] + place[2] - 28 - 64, place[1] + 28, 64, 60)
	out, high = [], lib.CHOICE_H
	for k in range(min(lib.CHOICES, (1080 - y) // high)):
		cell, moves = (x + 12, y + k * high + 16, 72, 72), []
		for n, place in some:
			start = sign(place)
			start = start[0], start[1] - 2, 64, 64
			lag, back = k * 1.6 * LAG, k * .6 * LAG
			moves += [plays(*between(cell, start, cell, lag, fade(0, 100, .3 * T, lag)), condition='%s + $EXP[L_OverFrom%d]' % (IN, n)),
			          plays(*between(cell, cell, start, back, fade(100, 0, .3 * T, .55 * T + back)), condition='%s + $EXP[L_OverFrom%d]' % (BACK, n))]
		out.append(control('group', *whole(), vis('%s + !String.IsEmpty(Window(Home).Property(lumen.manage.%d.do))' % (shown, k + 1)), *moves, image(*cell, '$INFO[Window(Home).Property(lumen.manage.%d.icon)]' % (k + 1))))
	end = trip.sign  # in the menu it is gone before it would cross the name, which goes to its right
	moves, stopped = [], []
	for n, place in some:
		start = sign(place)
		to = trip.sign
		moves += [plays(*between(end, start, to, 0, fade(100, 0, .3 * T, (.55 if trip.filter else .1) * T)), condition='%s + $EXP[L_OverFrom%d]' % (IN, n)),
		          plays(*between(end, to, start, 0, fade(0, 100, .4 * T, .15 * T)), condition='%s + $EXP[L_OverFrom%d]' % (BACK, n))]
	_, _, step, stops = trip.to
	for n in range(1, stops):
		far = step[0] * n, step[1] * n
		stopped += [plays(slide(*ends), condition='%s + %s' % (way, is_('to', n))) for way, ends in ((IN, ((0, 0), far)), (BACK, (far, (0, 0))))]
	for when, by in lib.FEWER if trip.filter else ():
		stopped += [plays(slide(*ends), condition='%s + [%s]' % (way, when)) for way, ends in ((IN, ((0, 0), (by, 0))), (BACK, ((by, 0), (0, 0))))]
	out.append(control('group', *whole(), vis(shown), *stopped, control('group', *whole(), vis(shown), *moves, image(*end, 'lumen/lib_folder.png', '59FFFFFF'))))
	for n, (tx, ty, tw, th) in some:
		here = '%s + $EXP[L_OverFrom%d]' % (shown, n)
		tiles = sorted({tile for tile, _ in places(lib)[(tx, ty, tw, th)] if tile != 'new'})
		out.append(control('group', *whole(), vis(here), plays(fade(100, 0, .25 * T), condition=IN), plays(fade(0, 100, .35 * T, .65 * T), condition=BACK),
		                   *[label(tx + 28, ty + th - 56, tw - 56, 36, 'L_Meta', colour, '$INFO[%s]' % (PROP % ('%d.line' % tile)), None, None, vis('%s + %sString.IsEmpty(%s)' % (is_('left', tile), no, PROP % ('%d.warn' % tile))))
		                     for tile in tiles for colour, no in (('B3FFFFFF', ''), ('FFF59E0B', '!'))]))
	return out


def resets(drawn):
	"""What is in a group that isn't seen isn't told that its conditions no longer hold, and an animation that has played stays as it ended: the next time it would begin there.
	So each group with some further in stays, dark, until the trip is over. After a way in that isn't followed by a way back, as Home was left or its Library button pressed."""
	def moves(e):
		return any(getattr(c, 'tag', '') == 'animation' for c in e.children) or any(moves(c) for c in e.children if hasattr(c, 'children'))
	for e in drawn:
		if e is None or not hasattr(e, 'children'):
			continue
		inner = [c for c in e.children if getattr(c, 'tag', '') == 'control']
		if any(moves(c) for c in inner) and any(getattr(c, 'tag', '') == 'visible' for c in e.children):
			e.children.insert(next(k for k, c in enumerate(e.children) if getattr(c, 'tag', '') == 'visible') + 1, anim('Hidden', fade(0, 0, 500), reversible='false'))  # not reversible: what holds them goes before these are over, and Kodi would play the rest backwards the next time
		resets(inner)
	return drawn


READY = 200  # ms on a tile before its section's first posters are loaded: its own have come to rest by then, and it isn't only passed


def ready(trip):
	"""The posters that a tile doesn't show but its section begins with, beside the screen: Kodi loads what is drawn, and keeps it for two seconds more. Without them what flies the first time
	are empty cards, and all the posters are there at once at the end."""
	some = {}
	for (n, place), (_, who) in zip(titled(trip.lib), [(p, w) for p, w in places(trip.lib).items() if any(tile == 'new' or tile <= len(trip.lib.TITLED) for tile, _ in w)]):
		for tile, _ in who:
			if tile == 'new' or tile <= len(trip.lib.TITLED):
				some[tile] = min(some.get(tile, TITLES), slots(trip.lib, place)[1])
	last = sum(cell[1] < 1080 for cell, _, _ in trip.cells)
	return include('L_OverReady', *[control('group', *box(1960, 0, 220, 330), vis('%s + Control.HasFocus(%d)' % (trip.lib.PAGE, 1502 if tile == 'new' else 1510 + tile)), anim('Visible', fade(0, 100, 1, READY)),
	                                        *[control('image', *box(0, 0, 220, 330), E('texture', '$INFO[%s]' % (PROP % ('%s.p%d' % (tile, k + 1))), background='true')) for k in range(seen, last)]) for tile, seen in some.items() if seen < last])


def flying(trip):
	"""[what the view's file has]."""
	says, texts = names(trip)
	pics, posters_ = loaded(trip)
	is_dl = '[%s]' % ' | '.join('[%s + [%s | %s]]' % (is_('left', n), is_('%d.kind' % n, 'downloads'), is_('%d.kind' % n, 'downloading')) for n in range(1, trip.lib.SLOTS_ + 1))
	is_manage = '[%s]' % ' | '.join('[%s + %s]' % (is_('left', n), is_('%d.kind' % n, 'manage')) for n in range(1, trip.lib.SLOTS_ + 1))
	mx, my, mw = trip.manage
	light = mx - 12, my - 8, mw + 24, trip.lib.CHOICE_H + 16  # around the first of its rows, whose light is there then
	return [*pictures(trip), *says, *pics, ready(trip), E('expression', is_dl, name='L_OverToJobs'), E('expression', is_manage, name='L_OverToManage'),
	        include('L_OverTrip', control('group', *box(0, 0, 1920, 1080), vis('%s + %s' % (trip.lib.PAGE, FLIES)), E('animation', 'Hidden', effect='fade', start='100', end='100', time='60'),
	                                      anim('Conditional', fade(100, 0, 90, 50), condition='![%s] + ![%s]' % (HOLD, BACK), reversible='false'),
			                              anim('Conditional', fade(100, 0, 0, 34), condition='![%s] + %s' % (HOLD, BACK), reversible='false'),  # at once: cards that lie over each other, twice and half there, are darker than once
	                                      *resets([*surfaces(trip), *texts, *posters_, *managed(trip), *stay(trip), *cards(trip), *more(trip), ring(trip, trip.ring, '!$EXP[L_OverToJobs] + !$EXP[L_OverToManage]', trip.fades), ring(trip, trip.light, '$EXP[L_OverToJobs]', True), ring(trip, light, '$EXP[L_OverToManage]', True)])))]


# --- What the pages' own things do meanwhile ----------------------------------------------------------------------------

def aside(mine, place):
	"""How far the tile at mine moves, as the one at place is opened."""
	(ax, ay), (bx, by) = ((p[0] + p[2] / 2, p[1] + p[3] / 2) for p in (place, mine))
	far = ((bx - ax) ** 2 + (by - ay) ** 2) ** .5
	return round(ASIDE * (bx - ax) / far), round(ASIDE * (by - ay) / far)


def eighth(by):
	"""The nearest of the eight directions: a tile has two movements for each way it can go, which Kodi works out in every picture, also when none is under way."""
	turn = round(math.atan2(by[1], by[0]) / (math.pi / 4)) * math.pi / 4
	return round(ASIDE * math.cos(turn)), round(ASIDE * math.sin(turn))


def away(mine, others):
	"""What the tile at mine does as another one is opened, and as that one closes. others: [(condition that it is that one, its place)]."""
	ways, out = {}, []
	for when, place in others:
		ways.setdefault(eighth(aside(mine, place)), []).append(when)
	for by, some in ways.items():
		gone = '[%s] + [%s | %s]' % (' | '.join('[%s]' % s for s in some), HERE, is_('hold', 'in'))
		out.append(use_if('!' + LITE, 'L_OverAside', by='%d,%d' % by, gone=gone))
	return out


def shared():
	"""Includes of both pages, in the file of the Overview."""
	held = lambda when, *effects: anim('Conditional', *effects, condition=when, reversible='false')
	closed = '[%s | ![%s]]' % (is_('hold', 'back'), HERE)  # going back, and for as long as the Overview shows
	def held_so(comes, *more, until='', when=''):
		"""Hidden at once as the section opens, faded out as it closes, and there again in so many ms. until: a condition that it needn't wait for the end."""
		opens, closes = '[%s%s]' % (is_('hold', 'in'), until + when), '[%s%s]' % (closed, when)
		return [held(opens, fade(100, 0, 0)), held(closes, fade(100, 0, .3 * T)), held('![%s | %s]' % (opens, closes), fade(0, 100, comes), *more)]
	return [include('L_OverKeeps', E('animation', 'Hidden', effect='fade', start='100', end='100', time=str(T + 40))),
	        include('L_OverAside', held('$PARAM[gone]', effect('fade', '100', '0', '$PARAM[ms]'), effect('slide', '0,0', '$PARAM[by]', str(T), **OUT)),
	                held('![$PARAM[gone]]', fade(0, 100, .55 * T, .2 * T), effect('slide', '$PARAM[by]', '0,0', str(T), **OUT)), params={'ms': at(.36)}),
	        # the tile that is opened: it isn't there while its section is, nor while what it has flies. was: it was opened, and another one closes
	        include('L_OverItself', held('%s + [%s | %s] + ![%s]' % (is_('left', '$PARAM[tile]'), HERE, HOLD, PLAIN), fade(100, 0, 0)),
	                *(lambda gone: (held(gone, fade(100, 0, .3 * T)), held('![%s]' % gone, fade(0, 100, .45 * T, .3 * T))))('%s + [%s | %s] + %s' % (is_('left', '$PARAM[tile]'), HERE, is_('hold', 'in'), PLAIN)),
	                held('%s + %s' % (is_('was', '$PARAM[tile]'), is_('hold', 'back')), fade(0, 100, .75 * T)), held('%s + %s + ![%s | %s]' % (is_('left', '$PARAM[tile]'), SOFT, HERE, HOLD), fade(0, 100, .55 * T, .2 * T))),
	        include('L_OverButtonsHeld', held('%s + !$EXP[L_LibraryButtons]' % HOLD, fade(100, 0, 0))),  # not hidden: what goes with the section before it would else only go once they are there
	        include('L_OverRingHeld', held(HOLD, fade(100, 0, 0))),
	        # the bar with the tabs, the menu: from above, or from the left
	        include('L_OverBar', anim('Visible', fade(0, 100, .5 * T, .35 * T), effect('slide', '$PARAM[by]', '0,0', at(.6), **late(.21 * T), **OUT)), anim('Hidden', fade(100, 0, .3 * T)), params={'by': '0,-20'}),
	        include('L_OverHeld', held('[%s | ![%s | %s]] + %s' % (HOLD, HERE, SOFT, CARDS), fade(100, 0, 0)), held('%s + ![%s | %s] + %s' % (SOFT, HERE, HOLD, CARDS), fade(100, 0, .3 * T)), *held_so(190, when=' + ![%s]' % CARDS, until=' + String.IsEmpty(%s)' % (PROP % 'list'))),
	        include('L_OverHeldSoft', *held_so(200)),
	        include('L_OverHeldLines', *held_so(190, slide((-24, 0), (0, 0), 260), until=' + String.IsEmpty(%s)' % (PROP % 'list')))]
