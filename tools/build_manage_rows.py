#!/usr/bin/env python3
"""Generates skin.lumen/xml/script-lumen-rows.xml: Manage rows, where the rows of Movies and TV Shows are put together (plugin.video.lumen lumen/builder.py).

Run: python3 tools/build_manage_rows.py, then build_all_lights.py. The drawings are setting_art.row_looks(), saved by make_textures.py.

At the left the page as Home has it, drawn small: what is over the rows, the rows, each in its style, and Add a row at the end. At the right the selected row:
its name, the styles it can have, and what else can be done with it; for Add a row, what there is to add. builder.py says it all in properties of the window:

  b.page   movie or tv      b.at      the id of the selected row's button        b.moving  a row is being moved
  b.name, b.from, b.about   the selected row, where its titles come from, and what the style is that the focus is on
  b.<n>.name, .style, .label, .look, .room   row n: its name, the style, its name, which set of colours, and how much room it takes (ROOM)

A page of rows that aren't all as tall, made as Home's is (build_row_styles.py): each row's group has the height of the tallest, SLOT, and the next one lies over
what it doesn't need; a style that takes more than the least has a gap after it. So a row that has the focus is always whole on the page, whatever style it gets."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SLOTS, FIRST = 24, 100  # lumen/config.py SLOTS; the first row's button
HEAD = 40  # a row's name, over its cards
ROOM = {'poster': 198, 'wide': 180, 'unfold': 198, 'spine': 198, 'bill': 336, 'logo': 128, 'facts': 198, 'double': 246, 'num': 198}  # keep in sync with lumen/builder.py
SLOT, LEAST = max(ROOM.values()), min(ROOM.values())
ADD, MOVIES, SHOWS, STYLES, MORE, ACTIONS, MOVE, RENAME, REMOVE = 199, 30, 31, 50, 60, 9000, 41, 42, 43
W, H, PAD = 1760, 960, 48
PAGE_W, PAGE_Y, PAGE_H = 884, 116, 804
SIDE, SIDE_W = PAD + PAGE_W + 40, W - 2 * PAD - PAGE_W - 40


def window():
	from build_dialogs import E, LITE, box, button, control, dialog, effect, fades, heading, image, label, pill_button, row_list, use, use_if, vis
	prop = lambda name: 'Window.Property(b.%s)' % name
	said = lambda name: '$INFO[%s]' % prop(name)
	moving = '!String.IsEmpty(%s)' % prop('moving')
	there = lambda n: '!String.IsEmpty(%s)' % prop('%d.name' % n)
	selected = lambda id: 'String.IsEqual(%s,%d)' % (prop('at'), id)
	on_rows = 'ControlGroup(20).HasFocus()'
	back = E('onleft', 'SetFocus(%s)' % said('at'))
	bare = lambda id, w, h, *more: control('button', *box(0, 0, w, h), E('label', ''), E('texturefocus', ''), E('texturenofocus', ''), *more, id=id)

	def goes(n):
		"""From row n up and down. A row that is moved stays among those that can be."""
		up = [E('onup', MOVIES, condition='String.IsEqual(%s,movie)' % prop('page')), E('onup', SHOWS, condition='String.IsEqual(%s,tv)' % prop('page'))] if n == 0 else [
			E('onup', FIRST + n - 1, condition='!' + moving if n == 1 else None)]
		if n == 1:
			up.append(E('onup', 'noop', condition=moving))
		down = [E('ondown', FIRST + n + 1, condition=there(n + 1))] if n + 1 < SLOTS else []
		return [*up, *down, E('ondown', ADD, condition='!' + moving + (' + !' + there(n + 1) if n + 1 < SLOTS else ''))]

	def slot(n):
		id = FIRST + n
		mine = selected(id)
		plate = lambda colour, when: image(8, 0, 868, SLOT, 'lumen/settings/rows_plate_%s.png' % said('%d.room' % n), colour, None, when)
		row = control('group', E('height', SLOT), E('width', PAGE_W), vis(there(n)),
			plate('FF45454F', '%s + %s' % (mine, moving)), plate('1FFFFFFF', '%s + !%s' % (mine, moving)),
			image(8, 0, 868, SLOT, 'lumen/settings/rows_ring_%s.png' % said('%d.room' % n), None, None, '%s + %s' % (mine, on_rows), *fades(120)),
			label(28, 4, 560, 34, 'L_SrcL1', 'lumen_text', said('%d.name' % n)),
			label(596, 4, 260, 34, 'L_Small', 'lumen_text_dim', said('%d.label' % n), None, 'right', vis('![%s + %s]' % (mine, moving))),
			label(596, 4, 260, 34, 'L_Small', 'lumen_text', said('place'), None, 'right', vis('%s + %s' % (mine, moving))),
			image(20, HEAD, 845, 282, 'lumen/settings/rows_row_%s_%s.png' % (said('%d.style' % n), said('%d.look' % n)), None, None, mine),
			image(20, HEAD, 845, 282, 'lumen/settings/rows_row_%s_%s.png' % (said('%d.style' % n), said('%d.look' % n)), '99FFFFFF', None, '!' + mine),
			bare(id, PAGE_W, SLOT, *goes(n), E('onleft', 'noop'), E('onright', STYLES, condition='!' + moving)))
		gaps = [control('group', E('height', tall - LEAST + SLOT - LEAST), E('width', 1), vis('%s + String.IsEqual(%s,%d)' % (there(n), prop('%d.room' % n), tall)))
		        for tall in sorted(set(ROOM.values())) if tall > LEAST]
		return [row, *gaps]
	add = control('group', E('height', 104), E('width', PAGE_W),
		image(20, 16, 844, 64, 'lumen/pill.png', '1FFFFFFF', '32'), image(20, 16, 844, 64, 'lumen/pill.png', 'lumen_focus', '32', 'Control.HasFocus(%d)' % ADD, *fades(120)),
		*[label(20, 16, 844, 64, 'L_MenuFocus', ink, '+  ' + said('add'), None, 'center', vis('%sControl.HasFocus(%d)' % (no, ADD))) for ink, no in (('lumen_focus_text', ''), ('lumen_text', '!'))],
		bare(ADD, PAGE_W, 104, *[E('onup', FIRST + n, condition=there(n)) for n in range(SLOTS - 1, -1, -1)], E('ondown', 'noop'), E('onleft', 'noop'), E('onright', MORE)))
	page = [image(PAD, PAGE_Y, PAGE_W, PAGE_H, 'lumen/card22.png', 'FF0D0D10', '22'),
		control('grouplist', *box(PAD, PAGE_Y + 8, PAGE_W, PAGE_H - 16), E('orientation', 'vertical'), E('itemgap', LEAST - SLOT), E('usecontrolcoords', 'true'), use('L_Scroll', time='220'),
			# what is over the rows of Home; as with the rows, the next begins over its end
			control('group', E('height', 206 + SLOT - LEAST), E('width', PAGE_W), image(20, 0, 845, 210, 'lumen/settings/rows_top_%s.png' % said('page'), 'B3FFFFFF')),
			*[c for n in range(SLOTS) for c in slot(n)], add, id=20)]

	# the pages: the one that shows has a soft pill, the focus a white one
	tab_w, tab_x = 210, PAD + PAGE_W - 2 * 210
	tab = lambda id, n, key: control('button', *box(tab_x + n * tab_w, 32, tab_w, 64), E('font', 'L_MenuFocus'), E('textcolor', 'lumen_text'), E('focusedcolor', 'lumen_focus_text'),
		E('align', 'center'), E('aligny', 'center'), E('texturefocus', 'lumen/pill.png', border='32', colordiffuse='lumen_focus'), E('texturenofocus', ''), E('label', said(key)),
		E('onleft', MOVIES if n else 'noop'), E('onright', 'noop' if n else SHOWS), E('onup', 'noop'), E('ondown', FIRST), id=id)
	tabs = [image(tab_x, 32, 2 * tab_w, 64, 'lumen/pill.png', 'lumen_button', '32'),
		control('group', use_if('!' + LITE, 'L_GlideStep', at='String.IsEqual(%s,tv)' % prop('page'), by='%d,0' % tab_w, time=180), use_if(LITE, 'L_GlideStep', at='String.IsEqual(%s,tv)' % prop('page'), by='%d,0' % tab_w, time=1),
			image(tab_x, 32, tab_w, 64, 'lumen/pill.png', 'lumen_soft', '32')),
		tab(MOVIES, 0, 'movies'), tab(SHOWS, 1, 'shows')]

	# the selected row
	step, tall = SIDE_W // 3, 178

	def choice(on):
		ink = 'lumen_text' if on else 'lumen_text_dim'
		chosen = 'String.IsEqual(ListItem.Property(key),%s)' % prop('chosen')
		return [image(10, 10, 228, 122, 'lumen/settings/rows_style_$INFO[ListItem.Property(key)].png', None if on else 'B3FFFFFF'),
			label(14, 142, 190, 32, 'L_Meta', ink, '$INFO[ListItem.Label]'),
			control('group', *box(206, 142, 32, 32), vis(chosen), image(0, 0, 32, 32, 'lumen/disc.png', 'lumen_text'), image(0, 0, 32, 32, 'lumen/tick.png', 'lumen_focus_text'))]
	grid = control('panel', *box(SIDE, 196, step * 3, tall * 3), E('orientation', 'vertical'), back, E('onright', 'noop'), E('onup', 'noop'),
		E('ondown', ACTIONS, condition='String.IsEmpty(%s)' % prop('first')), E('ondown', 'noop', condition='!String.IsEmpty(%s)' % prop('first')),
		E('itemlayout', *choice(False), width=step, height=tall), E('focusedlayout', *choice(True), width=step, height=tall), id=STYLES)
	ways = [use_if(lite, 'L_GlideStep', at=at, by=by, time=time) for lite, time in (('!' + LITE, 180), (LITE, 1)) for at, by in (
		('Container(50).Column(1) | Container(50).Column(2)', '%d,0' % step), ('Container(50).Column(2)', '%d,0' % step),
		('Container(50).Row(1) | Container(50).Row(2)', '0,%d' % tall), ('Container(50).Row(2)', '0,%d' % tall))]
	ring = control('group', vis('Control.HasFocus(%d)' % STYLES), *fades(120), image(SIDE, 196, 248, 142, 'lumen/ring_style.png', None, '30', None, *ways))
	action = lambda id, key: pill_button(id, said(key), None)
	actions = control('grouplist', *box(SIDE + 10, H - PAD - 64 + 8, SIDE_W, 64), vis('String.IsEmpty(%s)' % prop('first')), E('orientation', 'horizontal'), E('itemgap', 16), E('usecontrolcoords', 'true'),
		back, E('onright', 'noop'), E('onup', STYLES), E('ondown', 'noop'), action(MOVE, 'move'), action(RENAME, 'rename'), action(REMOVE, 'remove'), id=ACTIONS)
	adding = selected(ADD)
	side = control('group', vis('!' + adding), *fades(),
		label(SIDE + 10, 96, SIDE_W - 20, 56, 'L_PageTitle', 'lumen_text', said('name')), label(SIDE + 10, 152, SIDE_W - 20, 34, 'L_Meta', 'lumen_text_dim', said('from')),
		control('group', E('animation', 'Conditional', effect='fade', start='100', end='30', time='160', condition=moving), grid, ring,
			label(SIDE + 10, 196 + 3 * tall + 6, SIDE_W - 20, 40, 'L_Meta', 'lumen_text_dim', said('about'), None, None, vis('!' + moving)), actions),
		label(SIDE + 10, 196 + 3 * tall + 6, SIDE_W - 20, 40, 'L_Meta', 'lumen_text', said('hint'), None, None, vis(moving)))
	more = control('group', vis(adding), *fades(),
		label(SIDE + 10, 96, SIDE_W - 20, 56, 'L_PageTitle', 'lumen_text', said('add')), label(SIDE + 10, 152, SIDE_W - 20, 34, 'L_Meta', 'lumen_text_dim', said('addto')),
		row_list(MORE, SIDE, 200, SIDE_W, 72, 10, 'plain', back, E('onright', 'noop'), E('onup', 'noop'), E('ondown', 'noop')))
	return dialog(control('group', *box((1920 - W) // 2, (1080 - H) // 2, W, H), use('L_Panel', width=str(W), height=str(H)), heading(PAD, 42, 400, None, said('title')),
		*tabs, *page, side, more), default=str(FIRST))


if __name__ == '__main__':
	from build_dialogs import write
	write('script-lumen-rows.xml', window(), 'Manage rows, the rows of Movies and TV Shows put together on a small drawing of their page')
	print('ok')
