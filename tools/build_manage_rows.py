#!/usr/bin/env python3
"""Generates skin.lumen/xml/script-lumen-rows.xml: Manage rows, where the rows of Movies, TV Shows and Music are put together (plugin.video.lumen lumen/builder.py).

Run: python3 tools/build_manage_rows.py, then build_all_lights.py. The drawings are setting_art.row_looks(), saved by make_textures.py.

At the left the page as Home has it, drawn small: what is over the rows, the rows, each in its style, and Add a row at the end. At the right the selected row:
its name, the styles it can have, and what else can be done with it; for Add a row, what there is to add. builder.py says it all in properties of the window:

  b.page   movie, tv or music      b.at      the id of the selected row's button        b.moving  a row is being moved
  b.held   it takes the ring along, until builder.py knows where the page has come to rest
  b.name, b.from   the selected row, and where its titles come from
  b.open, b.ready   the window has been loaded: its panel comes in; that has come to rest: what is on it fades in
  b.what, b.about   under the styles: the name of the one the focus is on, and what it is
  b.<n>.go    how row n comes to where it is and to its look (rides()), and b.<n>.was, .wasroom   the look it had; b.199.go   the same for Add a row
  b.numbered   it is a Top 10: at the right its few styles are in one line, and under them how it can show its numbers; b.chosen_n   its numbers
  b.turn, b.tell, b.grid, b.picked, b.pickedn   a, then b, then a: another row is selected, other words are under the styles, other styles are there, one was chosen; b.flip   the page changed: r or l
  b.ring.<part>, b.ring.<part>.<turn>   where each part of the ring is, and how it goes on from there (glides())
  b.<n>.name, .style, .label, .look, .room   row n: its name, the style, its name, which set of colours, and how much room it takes (ROOM)
  b.rooms   the last of all rows at once, for the length of the page: .0r180.1r198.

A page of rows that aren't all as tall, made as Home's is (build_row_styles.py): each row's group has the height of the tallest, SLOT, and the next one lies over
what it doesn't need; a style that takes more than the least has a gap after it. So a row that has the focus is always whole on the page, whatever style it gets."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SLOTS, FIRST = 24, 100  # lumen/config.py SLOTS; the first row's button
HEAD = 40  # a row's name, over its cards
ROOM = {'poster': 198, 'wide': 180, 'unfold': 198, 'spine': 198, 'bill': 336, 'logo': 128, 'facts': 198, 'double': 246}  # keep in sync with lumen/builder.py
ROOM.update({'cover': 198, 'round': 198, 'vinyl': 198, 'shelf': 198, 'stage': 336, 'tracks': 198, 'twin': 246, 'rank': 198, 'songs': 198})  # Music's
SLOT, LEAST = max(ROOM.values()), min(ROOM.values())
PART = LEAST - 4  # the ring round the selected row is of four parts, two ends and two pieces of its sides, which lie over each other as far as the row is low. They are all
CORNER = 16  # there in the lowest, as tall as this, so each leaves free the corners that aren't its own
TURNS = 3  # keep in sync with lumen/builder.py
TIME = 220  # ms, as long as the page takes to scroll
PLACE, WAIT, ADD, MOVIES, SHOWS, MUSIC, STYLES, FORMS, NUMBERS, MORE, ACTIONS, MOVE, RENAME, REMOVE = 21, 9, 199, 30, 31, 32, 50, 51, 52, 60, 9000, 41, 42, 43
W, H, PAD = 1760, 960, 48
PAGE_W, PAGE_Y, PAGE_H = 884, 116, 804
CARD_W, CARD_H, STEP, TALL = 228, 122, 251, 180  # a style's drawing, and from one to the next
FORM_W, FORM_H, FORM_STEP = 170, 91, 186  # and those of a Top 10, four in one line
SIDE, SIDE_W = PAD + PAGE_W + 40, W - 2 * PAD - PAGE_W - 40
LEFT, WIDE = SIDE + 10, SIDE_W - 10  # what is written at the right, and all of its three columns


def window():
	from build_dialogs import E, LITE, box, button, control, dialog, effect, fades, heading, image, label, pill_button, row_list, use, use_if, vis
	prop = lambda name: 'Window.Property(b.%s)' % name
	said = lambda name: '$INFO[%s]' % prop(name)
	moving = '!String.IsEmpty(%s)' % prop('moving')
	held = '!String.IsEmpty(%s)' % prop('held')
	there = lambda n: '!String.IsEmpty(%s)' % prop('%d.name' % n)
	selected = lambda id: 'String.IsEqual(%s,%d)' % (prop('at'), id)
	numbered = '!String.IsEmpty(%s)' % prop('numbered')  # a Top 10
	on_rows = 'ControlGroup(20).HasFocus()'
	back = E('onleft', 'SetFocus(%s)' % said('at'))
	bare = lambda id, w, h, *more: control('button', *box(0, 0, w, h), E('label', ''), E('texturefocus', ''), E('texturenofocus', ''), *more, id=id)

	def goes(n):
		"""From row n up and down. A row that is moved stays among those that can be."""
		up = [E('onup', MOVIES, condition='String.IsEqual(%s,movie)' % prop('page')), E('onup', SHOWS, condition='String.IsEqual(%s,tv)' % prop('page')), E('onup', MUSIC, condition='String.IsEqual(%s,music)' % prop('page'))] if n == 0 else [
			E('onup', FIRST + n - 1, condition='!' + moving if n == 1 else None)]
		if n == 1:
			up.append(E('onup', 'noop', condition=moving))
		down = [E('ondown', FIRST + n + 1, condition=there(n + 1))] if n + 1 < SLOTS else []
		return [*up, *down, E('ondown', ADD, condition='!' + moving + (' + !' + there(n + 1) if n + 1 < SLOTS else ''))]

	def starts(when, effect, start, end, time=TIME, **more):
		"""Once, as a property gets a word. builder.py gives no such words in Lite. Each comes in two, a and b, so that it can start again at once."""
		return E('animation', 'Conditional', effect=effect, start=start, end=end, time=str(time), tween='cubic', easing='out', reversible='false', condition=when, **more)
	turns = lambda key, effect, start, end, time=160: [starts('String.IsEqual(%s,%s)' % (prop(key), ab), effect, start, end, time) for ab in 'ab']
	word = lambda n, what: 'String.Contains(%s,.%s.)' % (prop('%d.go' % n), what)

	def rides(n):
		"""What a row does from where it was to where it is. How far that is has no place in a condition, so it is put together of slides of 4, 8, 16... to 128, each with a word of its own:
		d down, u up (a + in a condition is an and)."""
		return [starts(word(n, way + ab + str(far)), 'slide', '0,%s%d' % (sign, far), '0,0') for ab in 'ab' for way, sign in (('d', '-'), ('u', '')) for far in (2 ** k for k in range(2, 8))]
	def glides(part):
		"""Where a part of the ring is (0 to 1023 down the page, of 1, 2, 4...), and up to three ways it is still going, the last ones the user asked for: d down, u up. They add up, so that
		a key pressed before the ring is there sends it on from where it is."""
		bits = [2 ** k for k in range(10)]
		at = lambda key, what: 'String.Contains(%s,.%s.)' % (prop('ring.' + key), what)
		return [*[E('animation', 'Conditional', effect='slide', start='0,0', end='0,%d' % far, time='0', reversible='false', condition=at(part, far)) for far in bits],
			*[starts(at('%s.%d' % (part, turn), way + str(far)), 'slide', '0,0', '0,%s%d' % (sign, far)) for turn in range(TURNS) for way, sign in (('d', ''), ('u', '-')) for far in bits]]
	comes = lambda n, start, end: [starts(word(n, 'x' + ab), 'fade', start, end) for ab in 'ab']
	lit = lambda time=120: [E('animation', kind, effect='fade', start=start, end=end, time=str(time), condition='!%s + !%s' % (LITE, moving)) for kind, start, end in (('Visible', '0', '100'), ('Hidden', '100', '0'))]

	def slot(n):
		id = FIRST + n
		mine = selected(id)

		def look(style, room):
			"""A row without its name: the plate under it when it is selected, and its cards, darker when it isn't."""
			plate = lambda colour, when, *more: image(8, 0, 868, SLOT, 'lumen/settings/rows_plate_%s.png' % said('%d.%s' % (n, room)), colour, None, when, *more)
			cards = lambda colour, *more: image(20, HEAD, 845, 282, 'lumen/settings/rows_row_%s_%s.png' % (said('%d.%s' % (n, style)), said('%d.look' % n)), colour, None, *more)
			return [plate('FF45454F', '%s + %s' % (mine, moving), *lit()), plate('1FFFFFFF', '%s + !%s' % (mine, moving), *lit()), cards('99FFFFFF', '!' + mine, *lit()), cards(None, mine, *lit())]
		row = control('group', E('height', SLOT), E('width', PAGE_W), vis(there(n)), control('group', *rides(n),
			control('group', *comes(n, '0', '100'), *look('style', 'room')),
			control('group', vis('!String.IsEmpty(%s)' % prop('%d.was' % n)), *comes(n, '100', '0'), *look('was', 'wasroom')),
			# a row that is moved takes the ring along; else it goes from row to row, over all of them (glides())
			image(8, 0, 868, SLOT, 'lumen/settings/rows_ring_%s.png' % said('%d.room' % n), None, None, '%s + %s + %s' % (mine, on_rows, held), *lit()),
			label(28, 4, 560, 34, 'L_SrcL1', 'lumen_text', said('%d.name' % n)),
			label(596, 4, 260, 34, 'L_Small', 'lumen_text_dim', said('%d.label' % n), None, 'right', vis('![%s + %s]' % (mine, moving)), *comes(n, '0', '100')),
			label(596, 4, 260, 34, 'L_Small', 'lumen_text', said('place'), None, 'right', vis('%s + %s' % (mine, moving)))),
			bare(id, PAGE_W, SLOT, *goes(n), E('onleft', 'noop'), E('onright', STYLES, condition='!%s + !%s' % (moving, numbered)), E('onright', FORMS, condition='!%s + %s' % (moving, numbered))))
		gaps = [control('group', E('height', tall - LEAST + SLOT - LEAST), E('width', 1), vis('%s + String.Contains(%s,.%dr%d.)' % (there(n), prop('rooms'), n, tall)))
		        for tall in sorted(set(ROOM.values())) if tall > LEAST]
		return [row, *gaps]
	add = control('group', E('height', 104), E('width', PAGE_W), control('group', *rides(ADD),
		image(20, 16, 844, 64, 'lumen/pill.png', '1FFFFFFF', '32'), image(20, 16, 844, 64, 'lumen/pill.png', 'lumen_focus', '32', 'Control.HasFocus(%d)' % ADD, *fades(120)),
		*[label(20, 16, 844, 64, 'L_MenuFocus', ink, '+  ' + said('add'), None, 'center', vis('%sControl.HasFocus(%d)' % (no, ADD))) for ink, no in (('lumen_focus_text', ''), ('lumen_text', '!'))]),
		bare(ADD, PAGE_W, 104, *[E('onup', FIRST + n, condition=there(n)) for n in range(SLOTS - 1, -1, -1)], E('ondown', 'noop'), E('onleft', 'noop'), E('onright', MORE)))
	# from Movies to TV Shows and back: a small step to the side
	flips = [starts('String.IsEqual(%s,%s)' % (prop('flip'), way), effect, start, end) for way, by in (('r', 10), ('l', -10)) for effect, start, end in (('slide', '%d,0' % by, '0,0'), ('fade', '0', '100'))]
	plate = image(PAD, PAGE_Y, PAGE_W, PAGE_H, 'lumen/card22.png', 'FF0D0D10', '22')
	page = [
		control('group', *flips, control('grouplist', *box(PAD, PAGE_Y + 8, PAGE_W, PAGE_H - 16), E('orientation', 'vertical'), E('itemgap', LEAST - SLOT), E('usecontrolcoords', 'true'), use('L_Scroll', time='220'), E('pagecontrol', PLACE),
			# what is over the rows of Home; as with the rows, the next begins over its end
			control('group', E('height', 206 + SLOT - LEAST), E('width', PAGE_W), image(20, 0, 845, 210, 'lumen/settings/rows_top_%s.png' % said('page'), 'B3FFFFFF')),
			*[c for n in range(SLOTS) for c in slot(n)], add, id=20),
			# nobody sees it: Kodi tells it how far the page is scrolled, and builder.py reads that from its label
			control('scrollbar', *box(0, 0, 1, 1), E('texturesliderbackground', ''), E('texturesliderbar', ''), E('texturesliderbarfocus', ''), E('orientation', 'vertical'), E('showonepage', 'true'), id=PLACE),
			control('group', *box(PAD + 8, PAGE_Y + 8, 868, PAGE_H - 16), vis('%s + !%s' % (on_rows, selected(ADD))), *lit(), E('animation', 'Conditional', effect='fade', start='100', end='0', time='0', condition=held),
				*[image(0, y, 868, tall, 'lumen/settings/rows_ring_%s.png' % picture, None, None, None, *glides(part)) for part, picture, y, tall in (
					('high', 'side', CORNER, PART - 2 * CORNER), ('low', 'side', CORNER, PART - 2 * CORNER), ('top', 'top', 0, PART - CORNER), ('end', 'end', CORNER, PART - CORNER))]))]

	# the pages: the one that shows has a soft pill, the focus a white one. With Music, while Home has it, the others are one further to the left
	tab_w, tab_x, has_music = 190, PAD + PAGE_W - 2 * 190, 'Skin.HasSetting(lumen_music)'
	tab = lambda id, n, key, right, when=None: control('button', *box(tab_x + n * tab_w, 32, tab_w, 64), vis(when), E('font', 'L_MenuFocus'), E('textcolor', 'lumen_text'), E('focusedcolor', 'lumen_focus_text'),
		E('align', 'center'), E('aligny', 'center'), E('textoffsetx', 12), E('texturefocus', 'lumen/pill.png', border='32', colordiffuse='lumen_focus'), E('texturenofocus', ''), E('label', said(key)),
		E('onleft', (MOVIES, SHOWS)[n - 1] if n else 'noop'), *right, E('onup', 'noop'), E('ondown', FIRST), id=id)
	on_page = lambda *pages: ' | '.join('String.IsEqual(%s,%s)' % (prop('page'), page) for page in pages)
	tabs = [control('group', E('animation', 'Conditional', effect='slide', start='0,0', end='-%d,0' % tab_w, time='1', condition=has_music),
		image(tab_x, 32, 2 * tab_w, 64, 'lumen/pill.png', 'lumen_button', '32', '!' + has_music), image(tab_x, 32, 3 * tab_w, 64, 'lumen/pill.png', 'lumen_button', '32', has_music),
		control('group', *[use_if(lite, 'L_GlideStep', at=at, by='%d,0' % tab_w, time=time) for at in (on_page('tv', 'music'), on_page('music')) for lite, time in (('!' + LITE, 180), (LITE, 1))],
			image(tab_x, 32, tab_w, 64, 'lumen/pill.png', 'lumen_soft', '32')),
		tab(MOVIES, 0, 'movies', [E('onright', SHOWS)]), tab(SHOWS, 1, 'shows', [E('onright', MUSIC, condition=has_music), E('onright', 'noop', condition='!' + has_music)]),
		tab(MUSIC, 2, 'music', [E('onright', 'noop')], has_music))]

	# the selected row
	# three columns from LEFT to as far from the window's right side as the page is from its left: the styles, and the three buttons, each under one
	top, name_h = 186, 42
	acts = 'String.IsEmpty(%s)' % prop('first')

	def choices(id, x, y, step, tall, w, h, columns, rows, up, down, is_='chosen', picked='picked', when=None):
		"""Drawings to choose from, each with its name over it, and the ring that glides over them. is_: what says which one it is now; picked: which word starts its mark."""
		chosen = 'String.IsEqual(ListItem.Property(key),%s)' % prop(is_)

		def choice(on):
			look = lambda bright, when=None: [label(0, 0, w, 30, 'L_SrcL1' if bright and not on else 'L_Meta', 'lumen_text' if bright else 'lumen_text_dim', '$INFO[ListItem.Label]', None, None, vis(when)),
				image(0, name_h, w, h, 'lumen/settings/rows_style_$INFO[ListItem.Property(drawing)].png', None if bright else 'B3FFFFFF', None, when)]
			return [*(look(True) if on else [*look(True, chosen), *look(False, '!' + chosen)]),
				control('group', *box(w - 42, name_h + 8, 34, 34), vis(chosen), *turns(picked, 'fade', '0', '100'), *[starts('String.IsEqual(%s,%s)' % (prop(picked), ab), 'zoom', '60', '100', 200, center='%d,%d' % (w - 25, name_h + 25)) for ab in 'ab'],
					image(0, 0, 34, 34, 'lumen/disc.png', 'lumen_text'), image(1, 1, 32, 32, 'lumen/tick.png', 'lumen_focus_text'))]
		panel = control('panel', *box(x, y, step * columns, tall * rows), vis(when), E('orientation', 'vertical'), back, E('onright', 'noop'), up, *down,
			E('itemlayout', *choice(False), width=step, height=tall), E('focusedlayout', *choice(True), width=step, height=tall), id=id)
		further = lambda what, count, by: [(' | '.join('Container(%d).%s(%d)' % (id, what, n) for n in range(least, count)), by) for least in range(1, count)]
		ways = [use_if(lite, 'L_GlideStep', at=at, by=by, time=time) for lite, time in (('!' + LITE, 180), (LITE, 1)) for at, by in (*further('Column', columns, '%d,0' % step), *further('Row', rows, '0,%d' % tall))]
		return panel, control('group', vis('Control.HasFocus(%d)' % id), *fades(120), image(x - 10, y + name_h - 10, w + 20, h + 20, 'lumen/ring_style.png', None, '30', None, *ways))
	to_actions = lambda id: [*[E('ondown', to, condition='%s + Container(%d).Column(%d)' % (acts, id, n)) for n, to in enumerate((MOVE, RENAME, REMOVE))], E('ondown', 'noop', condition='!' + acts)]
	grid, ring = choices(STYLES, LEFT, top, STEP, TALL, CARD_W, CARD_H, 3, 3, E('onup', 'noop'), to_actions(STYLES), when='!' + numbered)
	# a Top 10: each choice is drawn with the other one as it is now (builder.py drawn())
	forms, forms_ring = choices(FORMS, LEFT, top, FORM_STEP, 150, FORM_W, FORM_H, 4, 1, E('onup', 'noop'), [E('ondown', NUMBERS)], when=numbered)
	numbers_y = 344
	numbers, numbers_ring = choices(NUMBERS, LEFT, numbers_y + 46, STEP, 172, CARD_W, CARD_H, 3, 2, E('onup', FORMS), to_actions(NUMBERS), 'chosen_n', 'pickedn', numbered)
	grids = [grid, forms, label(LEFT, numbers_y, WIDE, 36, 'L_SrcL1', 'lumen_text', said('numbers_title'), None, None, vis(numbered)), numbers]
	rings = [ring, forms_ring, numbers_ring]
	action = lambda id, key: pill_button(id, said(key), None, width=CARD_W)
	actions = control('grouplist', *box(LEFT, PAGE_Y + PAGE_H - 64, WIDE, 64), vis(acts), E('orientation', 'horizontal'), E('itemgap', STEP - CARD_W), E('usecontrolcoords', 'true'),
		back, E('onright', 'noop'), E('onup', STYLES, condition='!' + numbered), E('onup', NUMBERS, condition=numbered), E('ondown', 'noop'), action(MOVE, 'move'), action(RENAME, 'rename'), action(REMOVE, 'remove'), id=ACTIONS)
	under = 738
	about = [label(LEFT, under + 14, WIDE, 38, 'L_SrcL1', 'lumen_text', said('what')),
		label(LEFT, under + 52, WIDE, 36, 'L_Meta', 'lumen_text_dim', said('about'))]
	adding = selected(ADD)
	side = control('group', vis('!' + adding), *fades(),
		control('group', *turns('turn', 'fade', '0', '100'), label(LEFT, 70, WIDE, 56, 'L_PageTitle', 'lumen_text', said('name')), label(LEFT, 126, WIDE, 34, 'L_Meta', 'lumen_text_dim', said('from'))),
		control('group', E('animation', 'Conditional', effect='fade', start='100', end='30', time='160', condition=moving), control('group', *turns('grid', 'fade', '0', '100'), *grids), *rings, actions),
		image(LEFT, under, WIDE, 2, 'lumen/white.png', '1FFFFFFF'), control('group', vis('!' + moving), *turns('tell', 'fade', '0', '100'), *about),
		label(LEFT, under + 14, WIDE, 38, 'L_Meta', 'lumen_text', said('hint'), None, None, vis(moving)))
	more = control('group', vis(adding), *fades(),
		label(LEFT, 70, WIDE, 56, 'L_PageTitle', 'lumen_text', said('add')), label(LEFT, 126, WIDE, 34, 'L_Meta', 'lumen_text_dim', said('addto')),
		row_list(MORE, SIDE, 184, SIDE_W, 72, 10, 'plain', back, E('onright', 'noop'), E('onup', 'noop'), E('ondown', 'noop')))
	# the first time all of this is drawn takes long, so it is while nothing moves: 60 ms in which it can't be seen yet (the first effect: else Kodi gives it no focus)
	content = control('group', vis('!String.IsEmpty(%s)' % prop('ready')), E('animation', E('effect', type='fade', start='100', end='100', time='1'),
		E('effect', type='fade', start='0', end='100', delay='60', time='200'), type='Visible', condition='!' + LITE, reversible='false'), *page, side, more)
	window = dialog(control('group', *box((1920 - W) // 2, (1080 - H) // 2, W, H), use('L_Panel', width=str(W), height=str(H)), heading(PAD, 42, 400, None, said('title')),
		*tabs, plate, content), default=str(WAIT), once='!String.IsEmpty(%s)' % prop('open'))
	# has the focus until the rows are there
	next(c for c in window.children if getattr(c, 'tag', None) == 'controls').children.append(bare(WAIT, 1, 1, *[E('on' + way, 'noop') for way in ('up', 'down', 'left', 'right')]))
	return window


if __name__ == '__main__':
	from build_dialogs import write
	write('script-lumen-rows.xml', window(), 'Manage rows, the rows of Movies and TV Shows put together on a small drawing of their page')
	print('ok')
