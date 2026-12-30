#!/usr/bin/env python3
"""Generates skin.lumen/xml/script-lumen-picks.xml: Choose picks, where the suggestions before the source list are switched on and off and put in order (plugin.video.lumen
lumen/choosepicks.py).

Run: python3 tools/build_choose_picks.py, then build_all_lights.py and fit_screens.py.

Eight places, one under the other; each has three buttons nobody sees: its switch (the whole row), its arrows, and, where the question about speed is, that. The questions
lie over them and go from place to place. At the right the cards an episode could show. choosepicks.py says it all in properties of Home, lumen.picks.:

  open, ready   as in build_manage_rows.py       moving  a question is being moved
  <question>.at   the places over it, .1.2.3. in the fourth       speed.is  the place (from 0) of the one about speed
  <question>.name, .about, .on, .no   its texts, whether it is asked, and the how manieth then
  p<n>.title, .line, .also   the nth card: what it is, the file, what else that answers; p<n>.turn   a, then b: it is another one"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

RULES = 'best', 'last', 'subs', 'light', 'speed', 'hd', 'sound', 'dub'  # keep in sync with lumen/picks.py
SWITCH, MOVE, SPEED, PLACES, WAIT = 100, 200, 300, 400, 9  # keep in sync with lumen/choosepicks.py; PLACES: the groups the three are in
W, H, PAD = 1760, 960, 48
TOP, ROW, STEP, WIDE = 146, 86, 94, 1080  # the rows
SWITCH_X, MOVE_X, SPEED_X, SPEED_W = WIDE - 28 - 72, WIDE - 28 - 72 - 32 - 52, WIDE - 28 - 72 - 32 - 52 - 16 - 150, 150
SIDE, SIDE_W, CARD, CARD_STEP = PAD + WIDE + 40, W - 2 * PAD - WIDE - 40, 156, 168
TIME = 180


def window():
	from build_dialogs import E, LITE, anim, box, control, dialog, effect, fades, heading, image, label, use, use_if, vis
	prop = lambda name: 'Window(Home).Property(lumen.picks.%s)' % name
	said = lambda name: '$INFO[%s]' % prop(name)
	has = lambda name: '!String.IsEmpty(%s)' % prop(name)
	moving = has('moving')
	in_place = lambda *places: ' | '.join('ControlGroup(%d).HasFocus()' % (PLACES + n) for n in places)
	focused = lambda kind: '[%s]' % ' | '.join('Control.HasFocus(%d)' % (kind + n) for n in range(len(RULES)))
	goes = lambda at, by: [use_if(lite, 'L_GlideStep' if lite[0] == '!' else 'L_SnapStep', at=at, by=by, time=TIME) for lite in ('!' + LITE, LITE)]
	lit = lambda time=120: fades(time)
	last = len(RULES) - 1

	def slot(n):
		bare = lambda id, x, w, *more: control('button', *box(x, 0, w, ROW), E('label', ''), E('texturefocus', ''), E('texturenofocus', ''), *more, id=id + n)
		up = lambda kind: E('onup', kind + n - 1) if n else E('onup', 'noop')
		down = lambda kind: E('ondown', kind + n + 1) if n < last else E('ondown', 'noop')
		speed_here = 'String.IsEqual(%s,%d)' % (prop('speed.is'), n)
		return control('group', *box(0, n * STEP, WIDE, ROW), image(0, 0, WIDE, ROW, 'lumen/card26.png', '12FFFFFF', '26'), image(0, 0, WIDE, ROW, 'lumen/card26.png', '1FFFFFFF', '26', in_place(n), *lit()),
			image(0, 0, WIDE, ROW, 'lumen/card26.png', '24FFFFFF', '26', '[%s] + %s' % (in_place(n), moving), *lit()),
			bare(SWITCH, 0, WIDE, up(SWITCH), down(SWITCH), E('onleft', MOVE + n), E('onright', 'noop')),
			bare(MOVE, MOVE_X, 52, up(MOVE), down(MOVE), E('onleft', 'noop', condition='%s | !%s' % (moving, speed_here)), E('onleft', SPEED + n, condition='!%s + %s' % (moving, speed_here)),
				E('onright', SWITCH + n, condition='!' + moving), E('onright', 'noop', condition=moving)),
			# the speed's place has no neighbours of its kind
			bare(SPEED, SPEED_X, SPEED_W, vis(speed_here), up(MOVE), down(MOVE), E('onleft', 'noop'), E('onright', MOVE + n)), id=PLACES + n)

	def question(rule):
		on = has(rule + '.on')
		ease = dict(tween='sine', easing='inout')
		turns = lambda kind, start, end, no='': [anim('Conditional', effect(kind, start, end, time, **more), condition='%s + %s%s' % (lite, no, on)) for lite, time, more in (('!' + LITE, '200', ease), (LITE, '0', {}))]
		part = lambda x, y, w, h, name: image(x, y, w, h, 'lumen/%s.png' % name, 'lumen_text')
		words = control('group', *[anim('Conditional', effect('fade', '100', '45', time), condition='%s + !%s' % (lite, on)) for lite, time in (('!' + LITE, '160'), (LITE, '0'))],
			label(22, 0, 52, ROW, 'L_Header', 'lumen_text_dim', said(rule + '.no'), None, 'center'),
			label(88, 9, MOVE_X - 110 if rule != 'speed' else SPEED_X - 110, 38, 'L_MenuFocus', 'lumen_text', said(rule + '.name')),
			label(88, 45, MOVE_X - 110 if rule != 'speed' else SPEED_X - 110, 32, 'L_Small', 'lumen_text_dim', said(rule + '.about')))
		switch = control('group', *box(SWITCH_X, (ROW - 40) // 2, 72, 40), control('group', *turns('fade', '100', '0', '!'), part(0, 0, 72, 40, 'switch_fill')), part(0, 0, 72, 40, 'switch_track'),
			control('group', *turns('slide', '0,0', '32,0'), part(6, 6, 28, 28, 'switch_knob')))
		pill = []
		if rule == 'speed':
			there, y = focused(SPEED), (ROW - 52) // 2
			pill = [image(SPEED_X, y, SPEED_W, 52, 'lumen/pill52.png', 'lumen_button', '26'), image(SPEED_X, y, SPEED_W, 52, 'lumen/pill52.png', 'lumen_focus', '26', there, *lit()),
				*[label(SPEED_X, y, SPEED_W, 52, 'L_Meta', ink, said('speed.mbps'), None, 'center', vis(no + there)) for ink, no in (('lumen_focus_text', ''), ('lumen_text', '!'))]]
		return control('group', *[g for n in range(1, len(RULES)) for g in goes('String.Contains(%s,.%d.)' % (prop(rule + '.at'), n), '0,%d' % STEP)], words, *pill, switch)

	def arrows(y, ink, *more):
		"""Up and down, one over the other."""
		one = lambda top, up: control('image', *box(MOVE_X + 14, y + top, 24, 24), E('texture', 'lumen/icon_down.png', colordiffuse=ink, flipy='true' if up else None))
		return control('group', *more, one(3, True), one(25, False))
	y = (ROW - 52) // 2
	at_move = focused(MOVE)
	# the ring goes from place to place, and with it the light on the arrows
	ring = control('group', *[g for n in range(1, len(RULES)) for g in goes(in_place(*range(n, len(RULES))), '0,%d' % STEP)],
		image(-8, -8, WIDE + 16, ROW + 16, 'lumen/ring_landscape_src.png', None, '40', in_place(*range(len(RULES))), *lit()),
		control('group', vis(at_move), *lit(), image(MOVE_X, y, 52, 52, 'lumen/pill52.png', 'lumen_focus', '26'), arrows(y, 'lumen_focus_text')))
	rows = control('group', *box(PAD, TOP), *[slot(n) for n in range(len(RULES))], *[arrows(n * STEP + y, 'lumen_text_dim') for n in range(len(RULES))], *[question(rule) for rule in RULES], ring)

	def card(n):
		p = lambda what: 'p%d.%s' % (n, what)
		turns = [E('animation', 'Conditional', effect='fade', start='20', end='100', time='220', reversible='false', condition='String.IsEqual(%s,%s)' % (prop(p('turn')), ab)) for ab in 'ab']
		return control('group', *box(24, 70 + n * CARD_STEP, SIDE_W - 48, CARD), vis(has(p('title'))), *fades(160), image(0, 0, SIDE_W - 48, CARD, 'lumen/card22.png', '14FFFFFF', '22'), control('group', *turns,
			label(24, 14, SIDE_W - 96, 40, 'L_MenuFocus', 'lumen_text', said(p('title'))), label(24, 54, SIDE_W - 96, 36, 'L_Meta', 'lumen_text_dim', said(p('line'))),
			control('group', vis(has(p('also'))), image(22, 102, 28, 28, 'lumen/tick.png', 'lumen_text'), label(58, 98, SIDE_W - 130, 36, 'L_Small', 'lumen_text', said(p('also'))))))
	tall = len(RULES) * STEP - (STEP - ROW)
	side = control('group', *box(SIDE, TOP, SIDE_W, tall), image(0, 0, SIDE_W, tall, 'lumen/card26.png', 'FF0D0D10', '26'), label(28, 18, SIDE_W - 56, 36, 'L_Small', 'lumen_text_dim', said('preview')),
		*[card(n) for n in range(4)], label(28, 80, SIDE_W - 56, 40, 'L_Meta', 'lumen_text', said('none'), None, None, vis(has('empty'))))
	# as in build_manage_rows.py: the first time all of this is drawn takes long, so it is while nothing moves
	content = control('group', vis(has('ready')), E('animation', E('effect', type='fade', start='100', end='100', time='1'),
		E('effect', type='fade', start='0', end='100', delay='60', time='200'), type='Visible', condition='!' + LITE, reversible='false'), rows, side,
		*[label(PAD + 28, TOP + tall + 14, WIDE, 34, 'L_Small', ink, said('hint'), None, None, vis(when)) for ink, when in (('lumen_text_dim', '!' + moving), ('lumen_text', moving))])
	window = dialog(control('group', *box((1920 - W) // 2, (1080 - H) // 2, W, H), use('L_Panel', width=str(W), height=str(H)), heading(PAD, 34, 900, None, said('title')),
		label(PAD, 82, W - 2 * PAD, 36, 'L_Meta', 'lumen_text_dim', said('sub')), content), default=str(WAIT), once=has('open'))
	# has the focus until the rows are there
	next(c for c in window.children if getattr(c, 'tag', None) == 'controls').children.append(control('button', *box(0, 0, 1, 1), E('label', ''), E('texturefocus', ''), E('texturenofocus', ''),
		*[E('on' + way, 'noop') for way in ('up', 'down', 'left', 'right')], id=WAIT))
	return window


if __name__ == '__main__':
	from build_dialogs import write
	write('script-lumen-picks.xml', window(), 'Choose picks, the suggestions before the source list: which, and in what order')
	print('ok')
