#!/usr/bin/env python3
"""Generates skin.lumen/xml/script-lumen-lists.xml: choosing lists of MDBList for a page of Home (plugin.video.lumen lumen/picker.py), over Manage rows; and
script-lumen-tmdb.xml: the same window for rows made of TMDb's filters (lumen/tmdbpicker.py), with other tabs, and without a search, people and likes.

Run: python3 tools/build_list_picker.py, then build_all_lights.py. The ring, the mask and the shade are made by make_textures.py from the sizes here.

At the left the lists, as cards: posters, name, whose it is, how many titles, when it was last changed. At the right the one with the focus. picker.py says it all in
properties of the window:

  l.open, l.ready   the window has been loaded: its panel comes in; that has come to rest: what is on it fades in
  l.tab, l.at       which tab, and the steps its pill has gone: .1.2.
  l.person          someone's lists are shown instead of a tab's: the heading; l.face, l.initial   their picture, or a letter
  l.query, l.asked  the search
  l.count, l.note, l.loading    how many lists, why there are none, they are being fetched
  l.further         MDBList has more lists than are here
  l.has             there is a list with the focus: l.name, .by, .bface, .binitial, .text, .n, .nlikes, .when, .what, .fan, .p1-5, .t1-5, .empty, .dloading
  l.add, l.on, l.more, l.canmore, l.canlike, l.liked     its buttons
  l.flip, l.turn, l.beat, l.picked    a, then b, then a: other lists, another list with the focus, liked, added (l.pickedid): their movements start
  a card's: id, added, updated, p1-5"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

WAIT, FIRST_TAB, FIELD, GRID, FOUND, ADD, MORE, LIKE, ACTIONS = 9, 31, 40, 50, 51, 41, 42, 43, 9000  # keep in sync with lumen/picker.py
TABS = 'official', 'popular', 'curated', 'search', 'mine', 'liked'
OF_TMDB = 'lumen', 'new', 'best', 'services', 'topics', 'studios', 'genres'  # keep in sync with lumen/tmdbrows.py
W, H, PAD = 1760, 960, 48
LEFT_W = 884
CARD_W, CARD_H, ACROSS, DOWN = 428, 232, 456, 248  # a list's card, and from one to the next
POSTER_W, POSTER_H, POSTER_STEP = 96, 144, 76
GRID_Y, FIELD_Y, FOUND_Y = 180, 180, 264
SIDE, SIDE_W, HERO_H = PAD + LEFT_W + 48, W - 2 * PAD - LEFT_W - 48, 306
BOTTOM = GRID_Y + 2 * DOWN + CARD_H


def window(tmdb=False):
	tabs_of = OF_TMDB if tmdb else TABS
	from build_dialogs import E, LITE, backlight, box, control, dialog, fades, heading, image, label, pill_button, use, use_if, vis
	prop = lambda name: 'Window.Property(l.%s)' % name
	said = lambda name: '$INFO[%s]' % prop(name)
	has = lambda name: '!String.IsEmpty(%s)' % prop(name)
	item = lambda name: 'ListItem.Property(%s)' % name
	searching = 'String.IsEqual(%s,search) + !%s' % (prop('tab'), has('person'))

	def starts(when, effect, start, end, time, **more):
		return E('animation', 'Conditional', effect=effect, start=start, end=end, time=str(time), tween='cubic', easing='out', reversible='false', condition=when, **more)
	turns = lambda key, effect, start, end, time=180, also='', **more: [starts('String.IsEqual(%s,%s)%s' % (prop(key), ab, also), effect, start, end, time, **more) for ab in 'ab']
	# for what changes places with something else there: a fade out would lie under what comes, and l.flip would light it up again
	comes = lambda when: () if when is None else (vis(when), E('animation', 'Visible', effect='fade', start='0', end='100', time='160', condition='!' + LITE))
	bare = lambda id, w, h, *more: control('button', *box(0, 0, w, h), E('label', ''), E('texturefocus', ''), E('texturenofocus', ''), *more, id=id)
	shown = lambda texture, mask, x, y, w, h, *more: control('image', *box(x, y, w, h), E('aspectratio', 'scale', scalediffuse='false'), *more, E('texture', texture, background='true', diffuse=mask))

	def face(x, y, size, picture, letter, font):
		"""Someone's picture; under it the first letter of their name, for who has none."""
		return [image(x, y, size, size, 'lumen/mask_face.png', 'FF565662'), label(x, y, size, size, font, 'lumen_text', letter, None, 'center'),
			shown(picture, 'lumen/mask_face.png', x, y, size, size)]

	# the tabs, or whose lists these are
	tab_w = LEFT_W // len(tabs_of)
	bar_w = tab_w * len(tabs_of)

	def tab(n, key):
		id = FIRST_TAB + n
		return control('button', *box(PAD + n * tab_w, 96, tab_w, 64), E('font', 'L_SrcL1'), E('textcolor', 'lumen_text'), E('focusedcolor', 'lumen_focus_text'),
			E('align', 'center'), E('aligny', 'center'), E('textoffsetx', 0), E('texturefocus', 'lumen/pill.png', border='32', colordiffuse='lumen_focus'), E('texturenofocus', ''), E('label', said('t.' + key)),
			E('onleft', id - 1 if n else FIRST_TAB + len(tabs_of) - 1), E('onright', id + 1 if n < len(tabs_of) - 1 else FIRST_TAB), E('onup', 'noop'),
			*([E('ondown', FIELD)] if key == 'search' and not tmdb else [E('ondown', GRID, condition='Integer.IsGreater(Container(%d).NumItems,0)' % GRID), E('ondown', 'noop')]), id=id)
	steps = [use_if(lite, 'L_GlideStep', at='String.Contains(%s,.%d.)' % (prop('at'), n), by='%d,0' % tab_w, time=time) for lite, time in (('!' + LITE, 180), (LITE, 1)) for n in range(1, len(tabs_of))]
	tabs = control('group', vis('!' + has('person')), *fades(), image(PAD, 96, bar_w, 64, 'lumen/pill.png', 'lumen_button', '32'),
		control('group', *steps, image(PAD, 96, tab_w, 64, 'lumen/pill.png', 'lumen_soft', '32')), *[tab(n, key) for n, key in enumerate(tabs_of)])
	person = control('group', vis(has('person')), *fades(), *face(PAD, 100, 56, said('face'), said('initial'), 'L_MenuFocus'),
		label(PAD + 74, 96, 760, 64, 'L_Meta', 'lumen_text_dim', said('back')))
	heads = [control('group', vis('!' + has('person')), *fades(), heading(PAD, 40, 620, None, said('title'))),
		control('group', vis(has('person')), *fades(), heading(PAD, 40, 620, None, said('person'))),
		label(PAD + 584, 40, 300, 44, 'L_Small', 'lumen_text_dim', said('count'), None, 'right')]

	# the lists
	def card(on):
		ink, dim = ('lumen_text', 'lumen_text_dim') if on else ('E6FFFFFF', '99FFFFFF')
		posters = []
		for n in range(4, -1, -1):
			x, there = 14 + n * POSTER_STEP, '!String.IsEmpty(%s)' % item('p%d' % (n + 1))
			posters += [image(x, 14, POSTER_W + (8 if n < 4 else 0), POSTER_H, 'lumen/mask_poster_small.png', '66000000', None, there),
				control('image', *box(x, 14, POSTER_W, POSTER_H), E('aspectratio', 'scale', scalediffuse='false'), vis(there),  # no fadetime: it would run again as the focus leaves the card
					E('texture', '$INFO[%s]' % item('p%d' % (n + 1)), background='true', diffuse='lumen/mask_poster_small.png', colordiffuse=None if on else 'C8FFFFFF'))]
		check = control('group', *box(CARD_W - 50, 14, 36, 36), vis('!String.IsEmpty(%s)' % item('added')),
			*turns('picked', 'fade', '0', '100', 160, ' + String.IsEqual(%s,%s)' % (item('id'), prop('pickedid'))),
			*turns('picked', 'zoom', '60', '100', 200, ' + String.IsEqual(%s,%s)' % (item('id'), prop('pickedid')), center='%d,%d' % (CARD_W - 32, 32)),
			image(0, 0, 36, 36, 'lumen/disc.png', 'lumen_text'), image(2, 2, 32, 32, 'lumen/tick.png', 'lumen_focus_text'))
		return [image(0, 0, CARD_W, CARD_H, 'lumen/card22.png', '1FFFFFFF' if on else '0DFFFFFF', '22'), image(14, 14, 4 * POSTER_STEP + POSTER_W, POSTER_H, 'lumen/mask_poster_small.png', '0DFFFFFF', '12', 'String.IsEmpty(%s)' % item('p1')),
			*posters, check, label(16, 164, CARD_W - 32, 32, 'L_SrcL1', ink, '$INFO[ListItem.Label]'),
			*([label(16, 196, CARD_W - 32, 28, 'L_Small', dim, '$INFO[ListItem.Label2]', None, None, E('scroll', 'false'))] if tmdb else [label(16, 196, 250, 28, 'L_Small', dim, '$INFO[ListItem.Label2]', None, None, E('scroll', 'false')),
			# in a group of its own: Kodi makes room between the labels of one
			control('group', label(CARD_W - 166, 196, 150, 28, 'L_Small', dim, '$INFO[%s]' % item('updated'), None, 'right', E('scroll', 'false')))])]

	def grid(id, y, rows, up, when):
		"""rows: as many as are whole on the screen; a part of the next one shows under them when there is room. The ring goes from one place to the next, the lists pass under it."""
		here = lambda what: 'Container(%d).%s' % (id, what)
		ways = [use_if(lite, 'L_GlideStep', at=at, by=by, time=time) for lite, time in (('!' + LITE, 180), (LITE, 1)) for at, by in (
			(here('Column(1)'), '%d,0' % ACROSS), *[(' | '.join(here('Row(%d)' % k) for k in range(n, rows)), '0,%d' % DOWN) for n in range(1, rows)])]
		ends, more = y + rows * DOWN - 8, '%s | %s' % (here('HasNext'), has('further'))
		return control('group', *comes(when), control('group', *turns('flip', 'fade', '0', '100'), *turns('flip', 'slide', '10,0', '0,0'),
			control('panel', *box(PAD, y, 2 * ACROSS, H - 2 - y), E('orientation', 'vertical'), E('scrolltime', 200, tween='cubic', easing='out'),
				*up, E('ondown', 'noop'), E('onleft', 'noop'), E('onright', ADD, condition=has('has')), E('onright', 'noop'),
				E('itemlayout', *card(False), width=ACROSS, height=DOWN), E('focusedlayout', *card(True), width=ACROSS, height=DOWN), id=id),
				# the row after the last whole one shows and goes into the panel, and an arrow between its cards says that it goes on
				image(PAD, ends, LEFT_W, H - 2 - ends, 'lumen/fade_under.png', 'lumen_panel'),
				image(PAD + (CARD_W + ACROSS) // 2 - 16, H - 38, 32, 32, 'lumen/icon_down.png', 'E6FFFFFF', None, more, *fades(120))),
			control('group', vis('Control.HasFocus(%d)' % id), *fades(120), image(PAD - 6, y - 6, CARD_W + 12, CARD_H + 12, 'lumen/ring_list.png', None, None, None, *ways)))
	to_tab = [E('onup', FIRST_TAB + n, condition='String.IsEqual(%s,%s) + !%s' % (prop('tab'), key, has('person'))) for n, key in enumerate(tabs_of)]
	field = control('group', *comes(searching),
		control('button', *box(PAD, FIELD_Y, bar_w, 64), E('font', 'L_MenuFocus'), E('textcolor', 'lumen_text'), E('focusedcolor', 'lumen_focus_text'), E('align', 'left'), E('aligny', 'center'), E('textoffsetx', 78),
			E('texturefocus', 'lumen/pill.png', border='32', colordiffuse='lumen_focus'), E('texturenofocus', 'lumen/pill.png', border='32', colordiffuse='lumen_soft'), E('label', said('query')),
			E('onup', FIRST_TAB + TABS.index('search')), E('ondown', FOUND, condition='Integer.IsGreater(Container(%d).NumItems,0)' % FOUND), E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 'noop'), id=FIELD),
		*[image(PAD + 28, FIELD_Y + 14, 36, 36, 'lumen/icon_search.png', ink, None, '%sControl.HasFocus(%d)' % (no, FIELD), *fades(120)) for ink, no in (('lumen_focus_text', ''), ('lumen_text', '!'))])
	left = [grid(GRID, GRID_Y, 3, to_tab, None)] if tmdb else [field, grid(GRID, GRID_Y, 3, [*to_tab, E('onup', 'noop')], '![%s]' % searching), grid(FOUND, FOUND_Y, 2, [E('onup', FIELD)], searching),
		backlight(PAD + LEFT_W // 2, 540, 84, has('loading')), control('group', *comes(has('note')), label(PAD + 40, 480, LEFT_W - 80, 120, 'L_Meta', 'lumen_text_dim', said('note'), None, 'center', E('wrapmultiline', 'true')))]

	# the list with the focus
	x = SIDE
	hero = control('group', image(x, 48, SIDE_W, HERO_H, 'lumen/mask_hero.png', 'FF2A2A31'),
		control('image', *box(x, 48, SIDE_W, HERO_H), E('aspectratio', 'scale', scalediffuse='false', aligny='top'), E('fadetime', '260'), E('texture', said('fan'), background='true', diffuse='lumen/mask_hero.png')),
		image(x, 48, SIDE_W, HERO_H, 'lumen/shade_hero.png'),
		control('group', *turns('turn', 'fade', '0', '100'), label(x + 28, 232, SIDE_W - 56, 56, 'L_PageTitle', 'lumen_text', said('name')),
			label(x + 28, 292, SIDE_W - 56, 40, 'L_Meta', 'lumen_text', said('by')) if tmdb else
			control('group', vis(has('by')), *face(x + 28, 298, 36, said('bface'), said('binitial'), 'L_Small'), label(x + 76, 296, 600, 40, 'L_Meta', 'lumen_text', said('by')))))
	fact = lambda at, wide, key, name, *more: control('group', *more, label(x + at, 454, wide, 36, 'L_SrcL1', 'lumen_text', said(key)), label(x + at, 488, wide, 28, 'L_Small', 'lumen_text_dim', said(name), None, None, vis(has(key))))
	facts = [fact(0, 150, 'n', 'movies'), fact(170, 240, 'what', 'kind'), fact(430, SIDE_W - 430, 'when', 'updated')] if tmdb else [fact(0, 130, 'n', 'movies'), fact(140, 140, 'nlikes', 'likes', *turns('beat', 'fade', '30', '100')), fact(290, 210, 'when', 'updated'), fact(520, SIDE_W - 520, 'what', 'kind')]
	wide, step, tall = 130, (SIDE_W - 130) // 4, 195
	titles = [label(x, 532, 400, 38, 'L_SrcL1', 'lumen_text', said('first')), label(x, 620, SIDE_W, 40, 'L_Meta', 'lumen_text_dim', said('empty'))]
	for n in range(5):
		p = 'p%d' % (n + 1)
		titles += [image(x + n * step, 580, wide, tall, 'lumen/mask_poster_small.png', '14FFFFFF', None, '%s | %s' % (has('dloading'), has(p))),
			# Kodi keeps a picture on until the next one is there: without a new one it goes unseen (not by visible, as Kodi would keep it then)
			control('group', E('animation', 'Conditional', effect='fade', start='100', end='0', time='0', condition='String.IsEmpty(%s)' % prop(p)),
				control('image', *box(x + n * step, 580, wide, tall), E('aspectratio', 'scale', scalediffuse='false'), E('fadetime', '200'), E('texture', said(p), background='true', diffuse='lumen/mask_poster_small.png'))),
			label(x + n * step, 780, wide + 8, 28, 'L_Small', 'lumen_text_dim', said('t%d' % (n + 1)))]
	to_grid = [E('onleft', GRID)] if tmdb else [E('onleft', FOUND, condition=searching), E('onleft', GRID)]
	icons = [image(24, 14, 36, 36, 'lumen/icon_heart%s.png' % name, ink, None, '%s%s + %sControl.HasFocus(%d)' % (liked, has('liked'), no, LIKE), *fades(120))
		for name, liked in (('_on', ''), ('', '!')) for ink, no in (('lumen_focus_text', ''), ('lumen_text', '!'))]
	actions = control('grouplist', *box(x, BOTTOM - 64, SIDE_W, 64), E('orientation', 'horizontal'), E('itemgap', 16), E('usecontrolcoords', 'true'),
		*to_grid, E('onright', 'noop'), E('onup', 'noop'), E('ondown', 'noop'),
		pill_button(ADD, said('add'), None, width=320), pill_button(MORE, said('more'), has('canmore'), width=SIDE_W - 320 - 16 if tmdb else SIDE_W - 320 - 84 - 32), *([] if tmdb else [pill_button(LIKE, '', has('canlike'), width=84)]), id=ACTIONS)
	# the heart lies over its button, whose place follows from whether the one before is there
	hearts = [] if tmdb else [control('group', *box(x + at, BOTTOM - 64, 84, 64), vis('%s + %s%s' % (has('canlike'), no, has('canmore'))),
		*turns('beat', 'zoom', '70', '100', 220, center='%d,%d' % (x + at + 42, BOTTOM - 32)), *icons) for at, no in ((SIDE_W - 84, ''), (336, '!'))]
	side = control('group', vis(has('has')), *fades(), hero,
		control('group', *turns('turn', 'fade', '0', '100'), control('textbox', *box(x, 372, SIDE_W, 62), E('font', 'L_Meta'), E('textcolor', 'lumen_text_dim'), E('label', said('text'))), *facts, *titles),
		actions, *hearts)

	content = control('group', vis(has('ready')), E('animation', E('effect', type='fade', start='100', end='100', time='1'),
		E('effect', type='fade', start='0', end='100', delay='60', time='200'), type='Visible', condition='!' + LITE, reversible='false'), *left, side)
	page = dialog(control('group', *box((1920 - W) // 2, (1080 - H) // 2, W, H), use('L_Panel', width=str(W), height=str(H)), *heads, tabs, person, content),
		default=str(WAIT), once=has('open'))
	next(c for c in page.children if getattr(c, 'tag', None) == 'controls').children.append(bare(WAIT, 1, 1, *[E('on' + way, 'noop') for way in ('up', 'down', 'left', 'right')]))
	return page


if __name__ == '__main__':
	from build_dialogs import write
	write('script-lumen-lists.xml', window(), "Choosing MDBList's lists for a page of Home")
	write('script-lumen-tmdb.xml', window(True), "Choosing rows made of TMDb's filters for a page of Home")
	print('ok')
