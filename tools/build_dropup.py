#!/usr/bin/env python3
"""Generates skin.lumen/xml/script-lumen-dropup.xml: the menu that opens over the three dots of the source list's List look, out of them (plugin.video.lumen lumen/dropup.py).

Run: python3 tools/build_dropup.py, also when build_sources.py's measures of that button change; then build_all_lights.py and fit_screens.py.

Its right side is the button's, and its lower side stands a little over it, however many rows it has: Home's lumen.dropup says how many. All is laid out for the most there can
be, and what is less goes down."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LIST, MOST = 9000, 7  # keep in sync with lumen/dropup.py
RIGHT, BUTTON, SIZE = 1840, 940, 64  # the button's right side, its top, how large it is: build_sources.py buttons_and_more(), in the panel at RIGHT - PANEL, 128
WIDE, ROW, PAD, OVER = 536, 72, 12, 14  # the rows; around them, so that it is as wide as what is written in the panel; between the menu and the button


def window():
	from build_dialogs import E, LITE, anim, box, control, effect, image, row_list, use, vis
	w, high = WIDE + 2 * PAD, lambda n: n * ROW + 2 * PAD
	x, bottom = RIGHT - w, BUTTON - OVER
	top = bottom - high(MOST)
	has = lambda n: 'String.IsEqual(Window(Home).Property(lumen.dropup),%d)' % n
	middle = '%d,%d' % (RIGHT - SIZE // 2, BUTTON + SIZE // 2)  # of the button: it grows out of it, and goes back there
	moves = [anim('WindowOpen', effect('fade', '0', '100', '120'), effect('zoom', '70', '100', '220', center=middle, tween='cubic', easing='out'), condition='!' + LITE, reversible='false'),
		anim('WindowClose', effect('fade', '100', '0', '120'), effect('zoom', '100', '85', '120', center=middle, tween='sine', easing='in'), condition='!' + LITE, reversible='false')]
	lower = [E('animation', 'Conditional', effect='slide', end='0,%d' % ((MOST - n) * ROW), time='0', condition=has(n)) for n in range(1, MOST)]
	panels = [control('group', vis(has(n)), image(x - 40, bottom - high(n) - 36, w + 80, high(n) + 80, 'lumen/shadow_landscape.png', 'CCFFFFFF', '56'), use('L_Panel', left=str(x), top=str(bottom - high(n)), width=str(w), height=str(high(n)))) for n in range(1, MOST + 1)]
	menu = row_list(LIST, 0, 0, WIDE, ROW, MOST, 'plain', *[E(way, LIST) for way in ('onup', 'ondown')], *[E(way, 'noop') for way in ('onleft', 'onright')])

	def longer(e):
		"""Its texts, up to the end of the row: no check mark can come after them."""
		for k in e.children:
			if isinstance(k, E):
				longer(k)
				if k.tag == 'width' and [str(c) for c in k.children] == [str(WIDE - 112)]:
					k.children = [str(WIDE - 52)]
	longer(menu)
	return E('window', E('defaultcontrol', LIST, always='true'), E('controls', control('group', *box(0, 0, 1920, 1080), *moves, *panels,
		control('group', *box(x + PAD, top + PAD), *lower, menu))),
		type='dialog')


if __name__ == '__main__':
	from build_dialogs import write
	write('script-lumen-dropup.xml', window(), "the menu over the source list's three dots")
	print('ok')
