"""Back from the source list as one movement: the chosen source becomes the button, or the card, that the list was opened from.

The skin moves the rest by itself: the title and the picture are the page's own, which it brings from where the list has them (skin.lumen: Includes_LumenCurtain.xml L_FoldGoes). Only where the source is, and how wide the button, no skin can say. So its ring and its plate are controls of
the curtain, made of corners and lines (the skin's tools/build_sources.py fold_plate()), and get their way from here: ahead, a moment after the list is there, as Kodi takes
some time for it; Back then only says from which row.

look() first, while the page still is what Kodi answers for; arm() once the list is there, and as it changes between the suggestions and its rows; go() on Back. Without it,
as in Lite, or when Back comes too soon, the curtain fades away as ever. Every question to a control, and every word to it, waits for Kodi to be between two pictures: so nothing of that while the list
is about to open."""
import json
import os
import threading

import xbmc
import xbmcgui

from lumen import config, curtain

HELD, GOES = 'lumen.fold', 'lumen.folding'  # Home window properties
CURTAIN, HOME, LIST, MOVIE, SHOW, EPISODE = 11165, 10000, 11153, 11154, 11150, 11155
# L_FoldGoes: from here Kodi knows no $EXP. An episode's page opens again first, and clears HELD then
ON = '!String.IsEmpty(Window(Home).Property({0}))+[!String.IsEqual(Window(Home).Property({1}.at),ep)|String.IsEmpty(Window(Home).Property({2}))]'.format(GOES, curtain.UP, HELD)
T, LATE = 260, 100  # as the page's (tools/build_info_moves.py FOLD_T)
OUTER, FILLS, RING, LABEL, NAME = 1850, 1860, 1870, 1880, 1886
CORNER, LINE = 32, 4
BESIDE, MOVED = 'Control.IsVisible(77230)', 'Control.IsVisible(77231)'  # More like this, in the full list: its row starts beside the card it is about (276), and is a card further on
PAGES = {'movie': MOVIE, 'show': SHOW, 'ep': EPISODE}  # lumen.curtain.at
BUTTONS = {  # the page's: its buttons in their order, top, and the room between them
	MOVIE: ((1180, 1184, 1189, 1187, 1182, 1188, 1183, 1185, 1186), 588, 20),
	SHOW: ((1160, 1161, 1157, 1158), 510, 16),
	EPISODE: ((1190,), 588, 20)}
# The ring around the selected source, in the first place, and from one to the next: tools/build_sources.py RINGS, shelf_ring() and picks_of()
ROWS = {'list': (33, 283, 1184, 114, 110), 'unfold': (38, 288, 1844, 268, 80), 'one': (1288, 254, 594, 96, 96)}
SHELF, ACROSS, DOWN = (252, 221, 706, 272), 322, 105
PICK, PICK_STEP = (32, 558, 716, 416), {3: 570, 4: 380}


def _number(text):
	try:
		return int(text)
	except ValueError:
		return 0


def look():
	"""Where Back leads to, as far as only the page can tell: {'at': x, y, w, h of the card's ring, or None, 'label', 'card'}, or {'page': the window} (arm() looks there itself). None: nowhere."""
	at = xbmcgui.Window(HOME).getProperty(curtain.UP + '.at') if curtain.up() else ''
	return _card() if at == 'card' else {'page': PAGES[at]} if at in PAGES else None


def look_ahead():
	"""look(), while the list is being put together. What it returns waits for it."""
	found = []

	def do():
		try:
			found.append(look())
		except Exception as e:
			xbmc.log('[lumen] sources: where the list was opened from: %s' % e, xbmc.LOGINFO)
	thread = threading.Thread(target=do, daemon=True)
	thread.start()

	def get():
		thread.join(1)
		return found[0] if found else None
	return get


def _button(id):
	"""The page's button with the focus."""
	if id != EPISODE and xbmcgui.getCurrentWindowId() != id:
		return None
	window, (ids, top, gap) = xbmcgui.Window(id), BUTTONS[id]
	focus, x = ids[0] if id == EPISODE else window.getFocusId(), 40
	if focus not in ids:
		focus = ids[0]
	for one in ids:
		control = window.getControl(one)
		if one == focus:
			return {'at': (x, top, control.getWidth(), 64), 'label': control.getLabel(), 'card': False}
		if control.isVisible():
			x += control.getWidth() + gap
	return None


def _card():
	"""The ring of Home's rows, or of the full list; where the focus is on something else there is none, and the source goes out in its place."""
	asks = lambda what, names: json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'XBMC.GetInfo' + what, 'params': {what.lower(): names}}))).get('result', {})
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rings.json'), encoding='utf-8') as f:
		rings = json.load(f)
	flags = {'Control.IsVisible(%d)' % ring['flag']: name for name, ring in rings.items()}
	home, full = 'Window.IsActive(%d)' % HOME, 'Window.IsActive(%d)' % LIST
	grown = '!Skin.HasSetting(lumen_no_zoom)'
	said = asks('Booleans', [home, full, grown, BESIDE, MOVED, *flags])
	if not said.get(home) and not said.get(full):
		return None
	place, name = None, 'poster' if said.get(full) else next((n for flag, n in flags.items() if said.get(flag)), None)
	if name:
		ring, id = rings[name], _number(asks('Labels', ['System.CurrentControlID']).get('System.CurrentControlID'))
		names = {what: 'Container(%d).%s' % (id, what) for what in ('Position', 'Column', 'Row')}
		there = asks('Labels', list(names.values()))
		at = lambda what: _number(there.get(names[what]))
		x, y, w, h = ring['grown' if said.get(grown) else 'plain']
		if said.get(full) and said.get(BESIDE):
			x += 276 - ring['pitch'] * bool(said.get(MOVED))
		place = x + ring['pitch'] * at(ring.get('across', 'Position')), y + ring.get('down', 0) * at('Row'), w, h
	return {'at': place, 'label': '', 'card': True}


def _way(slide, zoom=None):
	"""The animations of a piece: from, to."""
	how = ' time=%d delay=%d tween=sine easing=inout reversible=false condition=%s' % (T, LATE, ON)
	out = [('Conditional', 'effect=slide start=%.2f,%.2f end=%.2f,%.2f' % slide + how)]
	return out + [('Conditional', 'effect=zoom center=0,0 start=%.3f,%.3f end=%.3f,%.3f' % zoom + how)] if zoom else out


def _first(style, picks):
	"""The ring of the first source on the screen."""
	if picks:
		return PICK
	return SHELF if style == 'shelves' else ROWS[style][:4]


def arm(source_list, ground):
	"""Everything but which source it will be. source_list: lumen/sourcelist.py's window."""
	home, picks = xbmcgui.Window(HOME), source_list.picking
	home.clearProperty(HELD)
	home.clearProperty(GOES)
	if config.lite() or config.skin_before(0, 108):
		return
	if 'page' in ground:
		ground = _button(ground['page'])
		if not ground:
			return
	a = _first(source_list.style, picks)
	b = ground['at'] or (a[0] + a[2] * .04, a[1] + a[3] * .04, a[2] * .92, a[3] * .92)
	window = xbmcgui.Window(CURTAIN)
	put = lambda id, *way: window.getControl(id).setAnimations(_way(*way))
	(x, y, w, h), (x1, y1, w1, h1) = a, b
	c, low = CORNER, 2 * CORNER
	for first, line in ((FILLS, None), (RING, LINE)):
		for k in range(4):
			right, under = k & 1, k >> 1
			put(first + k, (x + right * (w - c), y + under * (h - c), x1 + right * (w1 - c), y1 + under * (h1 - c)))
	# the plate: its middle, and its two sides between the corners
	put(FILLS + 4, (x + c, y, x1 + c, y1), (w - low, h, w1 - low, h1))
	for k in (0, 1):
		put(FILLS + 5 + k, (x + k * (w - c), y + c, x1 + k * (w1 - c), y1 + c), (c, h - low, c, max(h1 - low, .01)))
		put(RING + 4 + k, (x + c, y + k * (h - LINE), x1 + c, y1 + k * (h1 - LINE)), (w - low, LINE, w1 - low, LINE))
		put(RING + 6 + k, (x + k * (w - LINE), y + c, x1 + k * (w1 - LINE), y1 + c), (LINE, h - low, LINE, max(h1 - low, .01)))
	put(LABEL, (x + 40, y + h / 2 - 32, x1 + 40, y1))
	if home.getProperty(curtain.UP + '.at') == 'ep':
		_name(window.getControl(NAME), source_list, home)
	home.setProperty('lumen.fold.label', ground['label'])
	bright = picks or source_list.style == 'one'
	folds = 'picks' if picks else 'one' if bright else 'panel' if source_list.style == 'list' else 'full'
	home.setProperty(HELD, 'panel' if folds == 'panel' else 'full')
	source_list.folds = folds


def _name(control, source_list, home):
	"""The episode's, from the list's first line to after its number on the page."""
	from lumen import wrap
	code = wrap.width(home.getProperty(curtain.UP + '.code') + '   ', 'L_Header')
	x = 40
	for id in (3011, 3012):  # the show's name, and the dot after it
		x += source_list.getControl(id).getWidth() + 18
	control.setPosition(round(40 + code), 262)
	how = ' time=%d delay=%d tween=sine easing=inout reversible=false condition=%s' % (T, LATE, ON)
	control.setAnimations([('Conditional', 'effect=slide start=%.2f,%.2f end=0,0' % (x - 40 - code, 81 - 281) + how), ('Conditional', 'effect=zoom center=%.2f,281 start=%.2f end=100' % (40 + code, 4400 / 30) + how)])


def _from(source_list):
	"""How far the chosen source is from the first place."""
	count = lambda id, what: _number(xbmc.getInfoLabel('Container(%d).%s' % (id, what)))
	if source_list.picking:
		return PICK_STEP[len(source_list.pick_ids)] * source_list.pick, 0
	if source_list.style == 'shelves':
		id = source_list.on_shelf
		few = count(id, 'NumItems') < 3
		return ACROSS * (min(2, count(id, 'Position')) - few), DOWN * (id != 3110)
	return 0, ROWS[source_list.style][4] * count(3100, 'Position')


def go(source_list):
	"""Back was pressed."""
	if not source_list.folds:  # not ready yet
		return
	home = xbmcgui.Window(HOME)
	try:
		x, y = _from(source_list)
		window = xbmcgui.Window(CURTAIN)  # a name of its own: once this is gone, asking its control for something crashes Kodi
		window.getControl(OUTER).setAnimations(_way((x, y, 0, 0)))  # from the first place too: the one before stays on it
		home.setProperty(GOES, source_list.folds)
	except RuntimeError:
		home.clearProperty(HELD)
