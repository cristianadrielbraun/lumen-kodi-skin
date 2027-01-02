"""Generates skin.lumen/xml/Includes_LumenRingWay.xml and Includes_LumenRingWayPlain.xml: the ring of Home's rows on its way from a row to one that looks otherwise.

Run: python3 tools/build_ring_way.py (after build_home.py, build_row_styles.py and build_music.py, whose expressions it asks)

Each look has a ring of its own size and shape (L_GlideRing, L_StyledRings, L_MusicRings), which glides from card to card and between rows of that look. From one
look to another there is this one: it goes from the place and size of the one to those of the other, at the pace of those. It is put together from corners and
lines that only slide, as the Overview's (build_library_tab.py tiles_ring()), for its corners to stay round and its lines as thick.

It has the steps of every look in use, each only while a row of that look has the focus: those of the look that is left go back as those of the other one come. They
have the same pace, so together they are the straight way between both, from any look to any other and any card to any other.

It is there from when the look changes until the other ring is all there (SHOWN; that is unseen meanwhile, L_WayHides), which then takes its place. When it changes:
Control.IsVisible of a control that comes later in the window says how it was one frame ago (L_WrapFlags). Not in Lite, where nothing glides."""
import os
from xml.sax.saxutils import escape

import build_home as home
import build_music as music
import build_row_styles as styles
from build_row_styles import anim, image, use, vis

OUT = os.path.join(home.ROOT, 'skin.lumen', 'xml', 'Includes_LumenRingWay%s.xml')  # Plain: for selected cards that don't grow (lumen_no_zoom)
CORNER, LINE, TIME = 32, 4, 180  # make_textures.py ring_tile_way.png; how thick; ms, as L_GlideRing
SHOWN, GOES = 280, 80  # ms: the other ring is all there (the one over two lines waits 180 ms and takes 80, double_ring()) and takes its place at once; back from turns_into()
ALIVE = SHOWN + 60  # what is inside a hidden group stands still: until all of it has arrived
TOP = home.ROWS_TOP + 40
"""look: (left, top, width, height of its ring on the first card; how much larger, around what in the card; pitch or None; lines and columns of a panel)
Keep in sync with L_GlidePosters, L_GlideWide (Includes_Lumen.xml), build_row_styles.py rings() and build_music.py rings()."""
B, M = styles.LIFT, music.LIFT
LOOKS = {
	'poster': (0, 0, 240, 350, 105, (130, 100), 248), 'wide': (0, 0, 420, 245, 104, (220, 132), 428),
	'unfold': (0, 0, 607, 350, 100, (0, 0), 248), 'spine': (0, 0, 607, 350, 100, (0, 0), 138), 'logo': (0, 0, 320, 190, 105, (170, 100), 328), 'facts': (0, -B, 610, 350, 100, (0, 0), 618),
	'num': (170, 0, 240, 350, 105, (130, 100), 410), 'bill': (0, -B, 1580, 660, 100, (0, 0), 0), 'double': (0, 0, 160, 230, 106, (90, 110), 160),
	'tab': (0, 0, 240, 350, 105, (130, 100), 248), 'slip': (0, 0, 316, 350, 105, (168, 100), 324), 'scene': (0, 0, 420, 245, 104, (220, 132), 428), 'broad': (150, 0, 420, 245, 104, (220, 132), 578),
	'slat': (0, 0, 496, 245, 104, (258, 132), 504), 'opens': (170, 0, 607, 350, 100, (0, 0), 410), 'flap': (0, 0, 683, 350, 100, (0, 0), 324), 'bord': (0, -B, 1580, 660, 100, (0, 0), 0),
	'cover': (0, 0, 290, 290, 105, (155, 90), 298), 'round': (0, 0, 280, 280, 105, (150, 90), 296), 'vinyl': (0, 0, 350, 350, 100, (0, 0), 358), 'tracks': (0, -M, 760, 350, 100, (0, 0), 768),
	'rank': (170, 0, 290, 290, 105, (155, 90), 460), 'stage': (0, -M, 1580, 660, 100, (0, 0), 0), 'shelf': (0, 0, 350, 350, 100, (0, 0), 70), 'twin': (0, 0, 195, 195, 106, (107, 100), 195),
	'songs': (0, -12, 610, 96, 100, (0, 0), 614)}  # the songs have a light, not a ring: this goes around it, 10 px
MUSIC = tuple(music.STYLES)
PANELS = {'double': ('Column', 2, 226), 'twin': ('Column', 2, music.PANELS['twin']), 'songs': ('Column', 4, music.PANELS['songs']), 'shelf': ('Position', 1, 0)}  # what says where across; lines; how far down
WIDEST = 3840  # fit_screens.py: a place for each card on such a screen
ON, PLACE, NEW, WAS = 'L_Way_', 'L_WayTo_', 77110, 77150  # + the look's number: it has just come; it was there one frame ago
ROUND, LIGHT = (40, 100), (100, 100)  # ms: after how long it turns round, or into the songs' light, and for how long
CHANGES, LASTS, ANY = 77101, 77102, 77103  # from look to look; from none too; there was one


def used(look):
	"""As the skin loads (which it does again when these change); None: always."""
	if look in ('poster', 'wide'):
		return None
	if look in MUSIC:
		return home.MUSIC if look in music.FOUND else '%s + %s' % (home.MUSIC, music.used(look))  # the search page always has rows of those
	return 'String.Contains(%s,%s)' % (styles.SETTING, look)


def expressions():
	"""L_Way_<look>: the focus is on a row of it that has cards."""
	found = lambda look: [r for p in home.pages() for r in p['rows'] if 'n' not in r and r['include'] == {'poster': 'L_PosterRow', 'wide': 'L_LandscapeRow'}[look]]
	out = {}
	for look in LOOKS:
		if look in ('poster', 'wide'):
			out[look] = ' | '.join(['$EXP[%s]' % {'poster': 'L_OnPosterRow', 'wide': 'L_OnWideRow'}[look]] + ['[Control.HasFocus(%d) + %s]' % (r['id'], home.has_items(r['id'])) for r in found(look)])
		else:
			out[look] = ' | '.join(['$EXP[L_On_%s]' % look] + ['Control.HasFocus(%d)' % id for id in music.FOUND.get(look, ())])
	return ''.join('<expression name="%s%s">%s</expression>\n' % (ON, look, escape(what)) for look, what in out.items())


def edges(look, zoomed):
	"""Its ring's left, top, right and bottom, in the rows' group."""
	x, y, w, h, zoom, (cx, cy), _ = LOOKS[look]
	k = zoom / 100 if zoomed else 1
	return x + cx + (10 - cx) * k, y + cy + (10 - cy) * k, x + cx + (10 + w - cx) * k, y + cy + (10 + h - cy) * k


def step(look, at, x=0, y=0):
	return use('L_GlideStep', used(look), at=at, by='%d,%d' % (x, y), time=TIME) if x or y else ''


def places():
	"""To the selected card, for each look: L_GlideSteps has more on a wide screen (fit_screens.py)."""
	defined, asked = [], []
	for look, (*_, pitch) in LOOKS.items():
		on = '[$EXP[%s%s]]' % (ON, look)
		if look in PANELS:
			what, lines, down = PANELS[look]
			most = WIDEST // pitch + 1
			for k in range(1, most + 1):
				asked.append(step(look, '[%s] + %s' % (' | '.join('Container.%s(%d)' % (what, n) for n in range(k, most + 1)), on), pitch))
			for k in range(1, lines):
				asked.append(step(look, '[%s] + %s' % (' | '.join('Container.Row(%d)' % n for n in range(k, lines)), on), 0, down))
		elif pitch:
			defined.append('<include name="%s%s"><definition>%s</definition></include>' % (PLACE, look, use('L_GlideStep', at='[$PARAM[at]] + ' + on, by='$PARAM[by]', time='$PARAM[time]')))
			asked += [use(steps, used(look), step=PLACE + look, pitch=pitch, time=TIME) for steps in (('L_GlideSteps', 'L_GlideStepsTen') if look == 'spine' else ('L_GlideSteps',))]
	return defined, asked


ROWS_ = tuple(k for k in LOOKS if k not in MUSIC)
SETS = {  # the looks that a page can have, for no more pieces than those need
	'Few': ('poster', 'wide'), 'Rows': tuple(k for k in ROWS_ if k not in ('bill', 'bord')), 'RowsAll': ROWS_,
	'Music': tuple(k for k in MUSIC if k != 'stage'), 'MusicAll': MUSIC, 'Found': ('poster', 'wide', *music.FOUND)}


def pieces(name, zoomed):
	"""The ring for some of the looks: the more they differ, the more pieces its lines need to reach from corner to corner. It starts as the ring of a row of posters."""
	looks = SETS[name]
	at = {look: edges(look, zoomed) for look in looks}
	first = edges('poster', zoomed)
	inner = lambda look, k: at[look][k + 2] - at[look][k] - 2 * CORNER
	def parts(k):
		sizes = [inner(look, k) for look in looks]
		long = int(min(sizes))
		assert long >= 16, (name, k, long)
		return long, max(2, int(-(-(max(sizes) - long) // (long - 2))) + 1)
	(wide, many), (high, several) = parts(0), parts(1)
	def moved(k, t):
		"""The steps of what is so far between the first edge (0) and the second one (1)."""
		far = lambda look: round(at[look][k] - first[k] + t * (at[look][k + 2] - at[look][k] - first[k + 2] + first[k]))
		return ''.join(step(look, '$EXP[%s%s]' % (ON, look), **{'xy'[k]: far(look)}) for look in looks)
	w, h = round(first[2] - first[0]), round(first[3] - first[1])
	line = lambda *place: image(*place, 'lumen/white.png')
	corner = lambda right, low: '<control type="image"><width>%d</width><height>%d</height><texture%s%s>lumen/ring_tile_way.png</texture></control>' % (CORNER, CORNER, ' flipx="true"' if right else '', ' flipy="true"' if low else '')
	put = lambda x, y, *what: '<control type="group"><left>%d</left><top>%d</top>%s</control>' % (x, y, ''.join(what))
	sides = [put(w - CORNER if right else 0, 0, moved(0, right), put(0, 0, moved(1, 0), corner(right, False)), put(0, h - CORNER, moved(1, 1), corner(right, True)),
	             *[put(CORNER - LINE if right else 0, CORNER + round(t * (h - 2 * CORNER - high)), moved(1, t), line(0, 0, LINE, high)) for t in (k / (several - 1) for k in range(several))]) for right in (0, 1)]
	lines = [put(0, h - LINE if low else 0, moved(1, low), *[put(CORNER + round(t * (w - 2 * CORNER - wide)), 0, moved(0, t), line(0, 0, wide, LINE)) for t in (k / (many - 1) for k in range(many))]) for low in (0, 1)]
	return put(round(first[0]), round(first[1]), *sides, *lines)


def turns_into(look, delay, time, shows=False):
	"""On its way to a row where the ring is round, or where a light is, not a ring, these corners go (shows: what is there instead comes); from there they are back at once."""
	on, (rest, there) = '$EXP[%s%s]' % (ON, look), (0, 100) if shows else (100, 0)
	return anim('Conditional', 'fade', rest, there, time, on, ' delay="%d"' % delay) + anim('Conditional', 'fade', there, rest, GOES, '![%s]' % on)


def round_ring(zoomed):
	"""The one of round pictures (build_music.py rings()): its size, at the place of the one that is on its way."""
	x, y, right, low = edges('round', zoomed)
	return '<control type="group">%s%s</control>' % (turns_into('round', *ROUND, shows=True), image(round(x), round(y), round(right - x), round(low - y), 'lumen/ring_face_big.png'))


def seen(id):
	return 'Control.IsVisible(%d)' % id


def flag(id, when, more='', condition=None):
	inside = '<control type="group" id="%d">%s%s</control>' % (id, vis(when), more)
	return inside if not condition else '<include condition="%s">L_WayFlag%d</include>' % (escape(condition), id), '' if not condition else '<include name="L_WayFlag%d">%s</include>' % (id, inside)


def flags():
	"""(before what asks them, after it, the includes they need)"""
	lasts = lambda time: '<animation effect="fade" start="100" end="100" time="%d" reversible="false">Hidden</animation>' % time
	new, was = [], []
	for k, look in enumerate(LOOKS):
		on = '[$EXP[%s%s]]' % (ON, look)
		new.append(flag(NEW + k, '%s + !%s' % (on, seen(WAS + k)), condition=used(look)))
		was.append(flag(WAS + k, on, condition=used(look)))
	of = lambda first: '[%s]' % ' | '.join(seen(first + k) for k in range(len(LOOKS)))
	before = ''.join(a for a, _ in new) + flag(CHANGES, '%s + %s' % (seen(ANY), of(NEW)), lasts(SHOWN))[0] + flag(LASTS, of(NEW), lasts(ALIVE))[0]
	return before, ''.join(a for a, _ in was) + flag(ANY, of(WAS))[0], ''.join(b for _, b in new + was)


def build(zoomed):
	defined, asked = places()
	before, after, more = flags()
	bill, stage, page = '[String.Contains({0},bill) | String.Contains({0},bord)]'.format(styles.SETTING), music.used('stage'), lambda name: home.PAGE % name
	pages = (('![%s | %s]' % (page('music'), page('search')), (('Few', '![%s]' % styles.STYLED), ('Rows', '%s + !%s' % (styles.STYLED, bill)), ('RowsAll', bill))),
	         (page('music'), (('Music', '%s + !%s' % (home.MUSIC, stage)), ('MusicAll', '%s + %s' % (home.MUSIC, stage)))),
	         (page('search'), (('Few', '!' + home.MUSIC), ('Found', home.MUSIC))))
	shows = anim('Conditional', 'fade', 0, 100, 0, seen(CHANGES)) + anim('Conditional', 'fade', 100, 0, 0, '!' + seen(CHANGES))
	ring = ('<include name="L_RingWay">%s<control type="group"><left>20</left><top>%d</top>%s%s%s<include condition="%s">L_WayRound_</include><control type="group"><include condition="%s">L_WayTurns</include>%s</control></control></include>' % (before, TOP, vis(seen(LASTS)), shows, ''.join(asked), home.MUSIC, home.MUSIC,
		''.join('<control type="group">%s%s</control>' % (vis(on), ''.join('<include condition="%s">L_Way%s</include>' % (escape(when), name) for name, when in which)) for on, which in pages)))
	parts = [expressions(), '<include name="L_WayRound_">%s</include>' % round_ring(zoomed), '<include name="L_WayTurns">%s%s</include>' % (turns_into('round', *ROUND), turns_into('songs', *LIGHT)), *defined, more, ring, '<include name="L_RingWayWas">%s</include>' % after,
	         '<include name="L_WayHides">%s</include>' % (anim('Conditional', 'fade', 100, 0, 0, seen(CHANGES)) + anim('Conditional', 'fade', 0, 100, 0, '!' + seen(CHANGES))),
	         *['<include name="L_Way%s">%s</include>' % (name, pieces(name, zoomed)) for name in SETS]]
	return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- GENERATED by tools/build_ring_way.py: the ring of Home\'s rows from one look of a row to another -->\n<includes>\n%s\n</includes>\n' % '\n'.join(filter(None, parts))


RINGS = os.path.join(home.ROOT, 'plugin.video.lumen', 'resources', 'lib', 'lumen', 'rings.json')


def rings():
	"""Where the ring of each look is, for the add-on (lumen/fold.py): how its flag() is numbered, its left, top, width and height on the first card on the screen, with cards that grow and with those that
	don't, and how far to the next one; or of a panel, what says where across, and how far down."""
	import json
	out = {}
	for k, (look, (*_, pitch)) in enumerate(LOOKS.items()):
		place = lambda zoomed: [round(v) for x, y, right, low in [edges(look, zoomed)] for v in (20 + x, TOP + y, right - x, low - y)]
		out[look] = {'flag': WAS + k, 'grown': place(True), 'plain': place(False), 'pitch': pitch, **({'across': PANELS[look][0], 'down': PANELS[look][2]} if look in PANELS else {})}
	with open(RINGS, 'w', encoding='utf-8') as f:
		f.write('{\n%s\n}\n' % ',\n'.join('"%s": %s' % (look, json.dumps(o)) for look, o in out.items()))


if __name__ == '__main__':
	rings()
	import xml.dom.minidom
	for plain in ('', 'Plain'):
		text = build(not plain)
		xml.dom.minidom.parseString(text.encode('utf-8'))
		with open(OUT % plain, 'w', encoding='utf-8') as f:
			f.write(text)
		print('wrote', os.path.abspath(OUT % plain))
