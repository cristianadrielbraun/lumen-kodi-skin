#!/usr/bin/env python3
"""Generates skin.lumen/xml/script-lumen-cardmenu.xml: the menu of a card or a song of music, beside it (plugin.video.lumen lumen/musicmenu.py).

Run: python3 tools/build_card_menu.py, then build_button_lights.py, build_all_lights.py and fit_screens.py.

The page goes dark but for the card: four dark rectangles around it, and in its place a dark picture with a hole in the shape of its corners (over_hole_*.png, make_textures.py).
The add-on puts them where they belong, and the panel beside, as high as its rows, before anything is seen: lumen.menu.on says so. A second panel in the same place holds what
"Add to a playlist" leads to: lumen.menu.sub."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LIST, SUB, DARKS, HOLES, PANELS = 9000, 9001, 9101, {'cover': 9111, 'face': 9112, 'sleeve': 9113, 'tracks': 9114, 'small': 9115, 'bill': 9116, 'song': 9117, 'pill': 9118}, (9200, 9300)  # keep in sync with lumen/musicmenu.py
WIDE, ROW, PAD, HEAD, MOST = 500, 72, 14, 52, 10
BORDERS = {'bill': 40, 'song': 14, 'pill': 32}
DARK = 'A6000000'
WAYS = ('left', '-26,0'), ('right', '26,0'), ('up', '0,-20'), ('down', '0,20')


def window():
	from build_dialogs import E, LITE, anim, box, control, effect, image, label, row_list, vis
	prop = lambda name: 'Window(Home).Property(lumen.menu.%s)' % name
	some = lambda name: '!String.IsEmpty(%s)' % prop(name)
	w = WIDE + 2 * PAD

	def numbered(id, picture):
		picture.attrs['id'] = str(id)
		return picture
	fades = lambda came=160, goes=120: [anim('Visible', effect('fade', '0', '100', str(came)), condition='!' + LITE), anim('Hidden', effect('fade', '100', '0', str(goes)), condition='!' + LITE)]
	dark = control('group', vis(some('on')), *fades(), *[numbered(DARKS + n, image(0, 0, 10, 10, 'lumen/white.png', DARK)) for n in range(4)],
		*[numbered(id, image(0, 0, 10, 10, 'lumen/over_hole_%s.png' % name, DARK, BORDERS.get(name), 'String.IsEqual(%s,%s)' % (prop('hole'), name))) for name, id in HOLES.items()])
	# out of the card's side
	from_there = [anim('Visible', effect('slide', by, '0,0', '220', tween='cubic', easing='out'), condition='!%s + String.IsEqual(%s,%s)' % (LITE, prop('from'), way), reversible='false')
		for way, by in WAYS]

	# the second panel has no way of its own, but where it is the only one
	from_there_alone = [anim('Visible', effect('slide', by, '0,0', '220', tween='cubic', easing='out'), condition='!%s + %s + String.IsEqual(%s,%s)' % (LITE, some('alone'), prop('from'), way), reversible='false')
		for way, by in WAYS]

	def with_marks(menu):
		"""A line above the first row of a group, and an arrow where there is more behind a row."""
		for layout in menu.children:
			if getattr(layout, 'tag', None) in ('itemlayout', 'focusedlayout'):
				layout.children = [*layout.children, image(20, 0, WIDE - 40, 2, 'lumen/white.png', '1FFFFFFF', None, 'ListItem.Property(line)'),
					image(WIDE - 50, (ROW - 24) // 2, 24, 24, 'lumen/icon_down.png', '99FFFFFF' if layout.tag == 'itemlayout' else '99141418', None, 'ListItem.Property(more)',
						E('animation', 'Conditional', effect='rotate', start='90', end='90', center='%d,%d' % (WIDE - 38, ROW // 2), time='0', condition='true'))]
		return menu

	def panel(id, lst, top, shown, *more):
		ways = [E('onup', lst), E('ondown', lst), E('onleft', 'noop'), E('onright', 'noop')]
		return control('group', *box(0, 0), control('group', vis(shown), *fades(180), *more,
			numbered(id + 1, image(-40, -36, w + 80, 100, 'lumen/shadow_landscape.png', 'CCFFFFFF', '56')), numbered(id + 2, image(0, 0, w, 100, 'lumen/panel.png', 'lumen_panel', '32')),
			label(PAD + 20, PAD, WIDE - 40, HEAD, 'L_Meta', 'lumen_text_dim', '$INFO[%s]' % prop('title')) if top else None,
			with_marks(row_list(lst, PAD, PAD + top, WIDE, ROW, MOST, 'menu', *ways, soft=False))), id=id)
	return E('window', E('defaultcontrol', LIST, always='true'), E('controls', dark, panel(PANELS[0], LIST, 0, '%s + !%s' % (some('on'), some('sub')), *from_there), panel(PANELS[1], SUB, HEAD, '%s + %s' % (some('on'), some('sub')), *from_there_alone)), type='dialog')


if __name__ == '__main__':
	from build_dialogs import write
	write('script-lumen-cardmenu.xml', window(), 'the menu of a card or a song of music, beside it')
	print('ok')
