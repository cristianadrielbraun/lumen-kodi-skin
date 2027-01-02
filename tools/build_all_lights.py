#!/usr/bin/env python3
"""The light of all other buttons: the lines of them in windows, over the full lists, in the Library tab and in the player, the seasons of a show, and
the ones that stand alone, as the keyboard's keys. The info pages have theirs from build_button_lights.py, which says how it works.

It reads the finished pages and writes the lights into them, so it runs after the scripts that write those pages (and before build_info_moves.py).
What it adds stands between two marks, and is taken out first when it runs again. A light takes its button's text from Kodi (Control.GetLabel), as in
many windows Kodi writes it, and is there while its button is (Control.IsVisible).

A line that can be longer than the screen scrolls, and the lights over it can't know how far. While it does (Container(id).HasNext), its buttons light
up at once, as they did (the variables L_Lit...).

python3 tools/build_all_lights.py [--list]"""
import glob
import os
import re
import sys
from xml.sax.saxutils import escape, unescape

from build_button_lights import LITE, PARTS, ROWS, XML, fill_of, fill_picture, fills, glides, seen, tapped, waits, ways
from button_widths import Widths

START, END = '<!-- its light -->', '<!-- /light -->'
OPEN, CLOSE = '<include content="L_NotLite" condition="!%s">' % LITE, '</include>'
LOOKS = ('lumen/pill.png', 'lumen/pill52.png', 'lumen/disc.png', 'lumen/card14.png', 'lumen/pill_check_fo.png')
PLACE = ('left', 'right', 'top', 'bottom', 'width', 'height', 'orientation', 'align', 'itemgap', 'usecontrolcoords')
DARK = 'lumen_focus_text'
ROOM = '___'  # for the check mark, in the text of a button that is on (build_pages.round_pill)
SEASONS, SLOTS = '1170', 14  # more seasons than these don't fit without scrolling
CHECKED = {'lumen/pill_check_nf.png': 'FF2B2B30', 'lumen/pill_check_sel.png': 'FF4A4A52'}  # the colour of their pill


def taps(page, b):
	"""It dips as OK is pressed. Kodi does what a button of its own is for before its onclicks, and some open a dialog there: those would dip once it has gone.
	So: the ones with onclicks, those of Lumen's own windows, which hear of it later, the keyboards', and the sorting ones over a list."""
	return 'onclick' in b.has or page.startswith(('script-lumen', 'DialogKeyboard', 'DialogNumeric')) or page.startswith('My') and b.id in ('2', '3', '4')


class Node:
	def __init__(self, tag, attrs, start):
		self.tag, self.attrs, self.start, self.kids, self.text = tag, attrs, start, [], ''

	def get(self, name):
		return self.attrs.get(name)

	def all(self):
		yield self
		for k in self.kids:
			yield from k.all()


def parse(text):
	"""The elements with their places in the text (start, inside, end), so the rest of a page stays as it is."""
	root = Node('', {}, 0)
	stack, last = [root], 0
	for m in re.finditer(r'<!--.*?-->|<\?.*?\?>|<(/?)([\w.]+)((?:\s+[\w:]+\s*=\s*(?:"[^"]*"|\'[^\']*\'))*)\s*(/?)>', text, re.S):
		stack[-1].text += text[last:m.start()]
		last = m.end()
		if not m.group(2):
			continue
		if m.group(1):
			n = stack.pop()
			assert n.tag == m.group(2), (n.tag, m.group(0))
			n.end = m.end()
			continue
		n = Node(m.group(2), {k: unescape(a or b, {'&quot;': '"'}) for k, a, b in re.findall(r'([\w:]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', m.group(3))}, m.start())
		n.inside = m.end()
		stack[-1].kids.append(n)
		if m.group(4):
			n.end = m.end()
		else:
			stack.append(n)
	assert len(stack) == 1
	return root


def clean(text):
	return re.sub(r'\n[\t ]*%s.*?%s' % (re.escape(START), re.escape(END)), '', text, flags=re.S)


class Skin:
	def __init__(self):
		self.texts = {os.path.basename(f): clean(open(f, encoding='utf-8').read()) for f in sorted(glob.glob(os.path.join(XML, '*.xml')))}
		self.parts = {}
		for name, text in self.texts.items():
			if name.startswith('Includes'):
				for n in parse(text).kids[0].kids:
					if n.tag == 'include' and n.get('name'):
						self.parts[n.get('name')] = (text, n)

	def body(self, use):
		"""What an <include> brings: its text with the parameters filled in."""
		text, n = self.parts[use.get('content') or use.text.strip()]
		values = {k.get('name'): k.get('default') or '' for k in n.kids if k.tag == 'param'}
		values.update({k.get('name'): k.get('value') or k.text for k in use.kids if k.tag == 'param'})
		inner = next((k for k in n.kids if k.tag == 'definition'), n)
		out = text[inner.inside:inner.end - len('</%s>' % inner.tag)]
		if inner is n:
			out = re.sub(r'(?m)^\t*<param [^>]*/>.*$', '', out)
		return re.sub(r'\$PARAM\[(\w+)\]', lambda m: escape(values.get(m.group(1), '')) if m.group(1) in values else m.group(0), out)

	def known(self, use):
		return (use.get('content') or use.text.strip()) in self.parts

	def resolved(self, n):
		"""A control's own elements, those of its includes among them. An include that only moves things stays one: (node, text)."""
		out = []
		for k, src in ((k, None) for k in n.kids):
			if k.tag != 'include' or not self.known(k) or k.get('condition') == LITE:
				out.append(k)
				continue
			got = parse(self.body(k))
			if k.get('condition') or all(x.tag in ('animation', 'include', '') for x in got.kids):
				out.append(k)
				k.moves = all(x.tag == 'animation' or x.tag == 'include' and 'onback' not in self.body_of(x) for x in got.kids) and bool(got.kids)
			else:
				out += self.resolved(got)
		return out

	def body_of(self, use):
		return self.body(use) if self.known(use) else 'onback'


class Button:
	"""A button as Kodi sees it: its elements by name, the first of two."""

	def __init__(self, skin, page, node):
		self.node, self.page = node, page
		if node.tag == 'include':
			inner = [k for k in parse(skin.body(node)).kids if k.tag == 'control'] if skin.known(node) else []
			self.source = skin.body(node) if inner else ''
			control = inner[0] if len(inner) == 1 else None
		else:
			self.source, control = page, node
		self.control = control
		self.id = control.get('id') if control else None
		self.kind = control.get('type') if control else None
		self.has, self.moves, self.does = {}, [], []
		for k in skin.resolved(control) if control else []:
			if k.tag == 'include' or k.tag == 'animation':
				if k.tag == 'animation' or getattr(k, 'moves', False):
					self.moves.append(self.source[k.start:k.end] if k in control.kids else None)
				continue
			if k.tag == 'onclick':
				self.does.append(k.text)
			self.has.setdefault(k.tag, k)

	def value(self, tag, default=''):
		return self.has[tag].text.strip() if tag in self.has else default

	@property
	def lights(self):
		return self.id is not None and self.kind in ('button', 'togglebutton', 'radiobutton') and self.value('texturefocus') in LOOKS


def element(tag, text='', **attrs):
	a = ''.join(' %s="%s"' % (k, escape(v, {'"': '&quot;'})) for k, v in attrs.items())
	return '<%s%s>%s</%s>' % (tag, a, text, tag) if text else '<%s%s />' % (tag, a)


def picture(tag, b, of, colour=None):
	k = b.has.get(of)
	if k is None or not k.text.strip():
		return element(tag)
	attrs = dict(k.attrs)
	if colour:
		attrs['colordiffuse'] = colour
	return element(tag, k.text.strip(), **attrs)


ABOUT_BUTTONS = '1191', '1192', '1193'  # the plain page's, which opens out of Kodi's list: their light comes last, from the middle, as on the other pages (build_info_moves.py lights_up())
GLYPHS = [('textureradio%sfocus' % s, 'textureradio%snofocus' % s, 'textureradio%sdisabled' % s) for s in ('on', 'off')]


class Lines:
	def __init__(self):
		self.vars = {}

	def either(self, row, lit, not_lit):
		"""A colour: `lit` while the line scrolls, else as without the focus."""
		if lit == not_lit:
			return lit
		return '$VAR[%s]' % self.vars.setdefault((row, lit, not_lit), 'L_Lit%s_%d' % (row, len(self.vars)))

	def under(self, b, row=None):
		"""The button under its light: with the focus it looks as without. row: the line's id when it can scroll."""
		pick = (lambda a, c: self.either(row, a, c)) if row else (lambda a, c: c)
		out = [element('focusedcolor', pick(b.value('focusedcolor', DARK), b.value('textcolor', 'FFFFFFFF')))]
		for on, off in [('texturefocus', 'texturenofocus'), ('alttexturefocus', 'alttexturenofocus')] + [g[:2] for g in GLYPHS]:
			if on not in b.has:
				continue
			f, n = b.has[on], b.has.get(off)
			if n is None or not n.text.strip():
				if row:
					attrs = dict(f.attrs, colordiffuse=pick(f.get('colordiffuse') or 'FFFFFFFF', '00FFFFFF'))
					out.append(element(on, f.text.strip(), **attrs))
				else:
					out.append(element(on))
				continue
			if n.text.strip() in CHECKED:
				# with a check mark: the picture of the lit one, tinted. Another one, picked while it is seen, would come a frame late, and leave a gap
				out.append(element(on, f.text.strip(), **dict(f.attrs, colordiffuse=pick(f.get('colordiffuse') or 'FFFFFFFF', CHECKED[n.text.strip()]))))
				continue
			assert f.text.strip() == n.text.strip() or not row, (b.id, on)
			attrs = dict(n.attrs, colordiffuse=pick(f.get('colordiffuse') or 'FFFFFFFF', n.get('colordiffuse') or 'FFFFFFFF'))
			out.append(element(on, n.text.strip(), **attrs))
		return out


def pill_or_disc(b):
	"""Which light: 'pill' fills its button, 'disc' (round, no room to fill) grows a little, 'key' only fades, as do the keyboard's many."""
	name = b.value('texturefocus')
	return 'pill' if 'pill' in name else 'disc' if 'disc' in name else 'key'


def lit(b, on, part, way):
	"""The picture of a part of the light, in the colour of the button's own."""
	k = b.has.get(on)
	if k is None or not k.text.strip():
		return None
	name, border = fill_picture(part, way, int(b.value('height', '64')) // 2 if 'pill52' in k.text else 32) if way else ('lumen/pill52.png', '26') if 'pill52' in k.text else ('lumen/pill.png', '32')
	return name, dict(k.attrs, border=border)


def light(b, layer, focus, shift=(), place=(), there=None, way=0, page=''):
	"""One light. layer: a part of the pill (PARTS), 'disc', 'text' (or the picture on it), or 'both' for a key."""
	kind = b.kind if b.kind != 'radiobutton' or 'textureradioofffocus' in b.has else 'button'
	inks = layer in ('text', 'both')
	# Kodi draws the text of a disabled one in one colour, the invisible room for the check mark too. One that isn't disabled: out of the mouse's way
	inked = inks and any('[COLOR' in b.value(t) for t in ('label', 'altlabel'))
	out = ['<control type="%s">' % kind, *place, *b.moves, *(tapped(b.id, held=waits(page, b.does)) if taps(page, b) else []), '<hitrect x="-9" y="-9" w="1" h="1" />' if inked else '<enable>false</enable>']
	# in a line of buttons that aren't equally tall each says how much lower it is
	out += [element(t, b.has[t].text.strip(), **b.has[t].attrs) for t in (() if place else ('top',)) + ('width', 'height') if t in b.has]
	out += [element(t, escape(unescape(b.has[t].text.strip()))) for t in ('font', 'align', 'aligny', 'textoffsetx', 'textoffsety', 'radioposx', 'radioposy', 'radiowidth', 'radioheight', 'selected', 'usealttexture') if t in b.has]
	if kind == 'togglebutton':
		if 'selected' not in b.has and 'usealttexture' not in b.has:  # Kodi turns it on and off, but not its lights: they see it by its text
			assert ROOM in b.value('altlabel'), b.id  # else a light has another width than its button, and all after it are beside theirs
			out.append(element('selected', 'String.Contains(Control.GetLabel(%s),%s)' % (b.id, ROOM)))
		out += [element(t, b.has[t].text.strip()) for t in ('label', 'altlabel') if t in b.has]
	elif kind == 'radiobutton':
		out.append('<label />')
	else:
		out.append('<label>$INFO[Control.GetLabel(%s)]</label>' % b.id)
	ink = b.value('focusedcolor', DARK) if inks else '00FFFFFF'
	out += [element(t, ink) for t in ('textcolor', 'focusedcolor', 'disabledcolor')]
	for on, off in (('texturefocus', 'texturenofocus'), ('alttexturefocus', 'alttexturenofocus')):
		if on not in b.has and on != 'texturefocus':
			continue
		if layer in PARTS:
			got = lit(b, on, layer, way)
			out += [element(t, got[0], **got[1]) if got else element(t) for t in (on, off)]
		elif layer == 'text' and 'pill_check' in b.value(on):  # the check mark: on the pill, but not a part of what grows
			out += [element(t, 'lumen/pill_check_ink.png', **b.has[on].attrs) for t in (on, off)]
		else:
			out += [picture(t, b, on) if layer != 'text' else element(t) for t in (on, off)]
	if kind == 'radiobutton':
		for names in GLYPHS:
			out += [picture(t, b, names[0]) if inks else element(t) for t in names]
	out.append('<visible>%s</visible>' % (there or 'Control.IsVisible(%s)' % b.id))
	if page.startswith('Custom_1171') and b.id in ABOUT_BUTTONS:
		by = {'l': way // 2, 'r': -way // 2}.get(layer)
		out.append('<include content="L_Lit_%s" condition="!Skin.HasSetting(lumen_lite)"><param name="where" value="$EXP[L_TripEpFiles]" />%s</include>' % (layer, '<param name="by" value="%d,0" />' % by if by else ''))
	focus = '[%s]' % focus if '|' in focus else focus
	if layer == 'both':
		out += glides('fade', '100', '0', '!' + focus)
	elif layer == 'disc':
		out += glides('fade', '100', '0', '!' + focus, 180, 80) + glides('zoom', '100', '70', '!' + focus, 180, 80, more=' center="auto"')
	else:
		out += seen(focus, layer in PARTS)
	return out + list(shift) + ['</control>']


def room(b, there):
	"""In the lines of the light's other two pills a disc only takes its place."""
	return ['<control type="group">', *[element(t, b.has[t].text.strip(), **b.has[t].attrs) for t in ('top', 'width', 'height') if t in b.has], '<visible>%s</visible>' % (there or 'Control.IsVisible(%s)' % b.id), '</control>']


def indent(lines, depth):
	out = []
	for l in lines:
		if l.startswith('</'):
			depth -= 1
		out.append('\t' * depth + l)
		if re.match(r'<(control|include|definition|variable)\b[^>]*(?<!/)>$', l):
			depth += 1
	return out


def simple_ways(ids, i):
	focus = lambda some: ' | '.join('Control.HasFocus(%s)' % k for k in some)
	return ['[%s]' % focus(x) if x else '' for x in (ids[:i], ids[i + 1:])]


def place_ways(row, n):
	"""As ways(), for the n-th of a long line, by the place of the one with the focus."""
	at, last = 'Container(%s).CurrentItem' % row, 'Container(%s).NumItems' % row
	here, many = 'ControlGroup(%s).HasFocus()' % row, 'Integer.IsGreater(%s,2)' % last
	from_first = '%s + Integer.IsEqual(%s,1) + Integer.IsEqual(%s,%d)' % (many, at, last, n)  # this one is the last, the first has the focus
	left, right = '[%s + Integer.IsLess(%s,%d) + ![%s]]' % (here, at, n, from_first), '[%s + Integer.IsGreater(%s,%d)]' % (here, at, n)
	if n == 1:
		around = '%s + Integer.IsEqual(%s,%s)' % (many, at, last)
		return ['[%s + %s]' % (here, around), '[%s + Integer.IsGreater(%s,1) + ![%s]]' % (here, at, around)]
	return [left, '%s | [%s + %s]' % (right, here, from_first)]


def main():
	skin, lines = Skin(), Lines()
	widths = Widths(skin.texts.values())

	def grows(name, b):
		w = b.has['width']
		return fill_of(widths.of(name, b.id, b.value, w.text.strip(), w.get('min')), int(b.value('height', '64'))) if pill_or_disc(b) == 'pill' else 0
	shown = '--list' in sys.argv
	done_parts, count = set(), 0
	edits = {name: [] for name in skin.texts}  # (place, text)

	def under_in(name, text, control, b, row):
		look = [START, *(tapped(b.id, 'L_Tap', 'L_Tapped', held=waits(name, b.does)) if taps(name, b) else []), OPEN, *lines.under(b, row), CLOSE, END]
		at = control.inside
		depth = len(re.search(r'\t*$', text[:control.start]).group(0)) + 1
		edits[name].append((at, '\n' + '\n'.join(indent(look, depth))))

	def dress(name, text, b, row):
		"""The button's own look: in its place, or in the include it comes from (once; every line it is used in has lights)."""
		if b.node.tag == 'control':
			return under_in(name, text, b.node, b, row)
		part = b.node.get('content') or b.node.text.strip()
		if part in done_parts:
			return
		done_parts.add(part)
		src, n = skin.parts[part]
		where = next(k for k, v in skin.texts.items() if v is src)
		control = next(k for k in n.all() if k.tag == 'control')
		under_in(where, src, control, Button(skin, src, control), None)

	def lay(name, text, after, made):
		depth = len(re.search(r'\t*$', text[:after.start]).group(0))
		edits[name].append((after.end, '\n' + '\n'.join(indent([START, OPEN, *made, CLOSE, END], depth))))

	for name, text in skin.texts.items():
		if name in ('Includes_LumenButtons.xml', 'Includes_LumenTrip.xml', 'Includes_LumenTripTabs.xml', 'Includes_LumenTripColumns.xml', 'Includes_LumenTripDetails.xml', 'Includes_LumenTripDetailsSide.xml', 'Defaults.xml'):
			continue
		root = parse(text)
		in_rows = set()
		for g in root.all():
			if g.tag != 'control' or g.get('type') != 'grouplist':
				continue
			for k in g.all():
				in_rows.add(id(k))
			row = g.get('id')
			if row and row.isdigit() and int(row) in ROWS:
				continue
			letters = [k for k in g.kids if k.tag == 'include' and (k.get('content') or '').startswith('L_Letters')]
			if letters:
				first = {k.tag: k for k in reversed(g.kids)}
				at = [element(t, first[t].text.strip()) for t in PLACE if t in first]
				theirs = text[letters[0].start:letters[0].end]
				lay(name, text, g, ['<control type="grouplist">', *at, *[text[k.start:k.end] for k in g.kids if k.tag == 'visible'], theirs.replace(letters[0].get('content'), letters[0].get('content') + 'Lit', 1), '</control>'])
				count += 1
				if shown:
					print(name, g.get('id'), 'letters')
				continue
			kids = [Button(skin, text, k) for k in g.kids if k.tag == 'control' or k.tag == 'include' and re.search(r'<control\b', skin.body_of(k))]
			if not any(b.lights for b in kids):
				continue
			own = skin.resolved(g)
			first = {}
			for k in own:
				first.setdefault(k.tag, k)
			up = first['orientation'].text.strip() != 'horizontal' if 'orientation' in first else True
			scrolls = row if any(k.tag == 'include' and k.get('content') == 'L_Scroll' for k in g.kids) else None
			if shown:
				print(name, row, 'down' if up else 'across', len(kids), 'scrolls' if scrolls else '', [b.id or b.kind for b in kids if not b.lights], {t for b in kids for t in b.has if t.startswith('on') is False and t in ('selected', 'usealttexture', 'label2')})
			others = [b for b in kids if not b.lights]
			assert not others, (name, row, [(b.id, b.kind) for b in others])
			if any(m is None for b in kids for m in b.moves):
				print('  moves in a part:', name, row)
			ids = [b.id for b in kids]
			moves = [text[k.start:k.end] for k in g.kids if k.tag == 'animation' or getattr(k, 'moves', False)]
			at = [element(t, first[t].text.strip(), **first[t].attrs) for t in PLACE if t in first]
			when = [text[k.start:k.end] for k in own if k.tag == 'visible']
			if scrolls:
				when.append('<visible>!Container(%s).HasNext + !Container(%s).HasPrevious</visible>' % (row, row))
			made = []
			grow = [grows(name, b) for b in kids]
			if shown:
				print('   ', dict(zip(ids, grow)))
			for layer in (*(PARTS if any(grow) else PARTS[:1]), 'text'):
				made += ['<control type="grouplist">', *at, *moves, *when]
				for i, b in enumerate(kids):
					focus, there = 'Control.HasFocus(%s)' % b.id, None
					if row == SEASONS:
						slot, part = divmod(i, 3)
						if slot >= SLOTS or part == 2:
							continue
						if part == 1:  # a season that has been watched is one of two buttons
							focus = 'Control.HasFocus(%s) | Control.HasFocus(%s)' % (ids[i], ids[i + 1])
							there = 'Control.IsVisible(%s) | Control.IsVisible(%s)' % (ids[i], ids[i + 1])
					if layer in PARTS and pill_or_disc(b) == 'disc':
						made += light(b, 'disc', focus, there=there, page=name) if layer == 'l' else room(b, there)
						continue
					shift = ()
					if layer in PARTS:
						if up or len(kids) == 1:
							where = ('', '', '![%s]' % focus)
						elif row == SEASONS:
							where = (*place_ways(row, slot + 1), '!ControlGroup(%s).HasFocus()' % row)
						elif row:
							where = (*ways(row, ids, i), '!ControlGroup(%s).HasFocus()' % row)
						else:
							where = (*simple_ways(ids, i), ' + '.join('!Control.HasFocus(%s)' % k for k in ids))
						shift = fills(layer, grow[i], *where)
					made += light(b, layer, focus, shift, there=there, way=grow[i], page=name)
				made.append('</control>')
			for b in kids:
				dress(name, text, b, scrolls)
			lay(name, text, g, made)
			count += len(kids)
		for c in root.all():
			if c.tag != 'control' or c.get('type') not in ('button', 'togglebutton', 'radiobutton') or id(c) in in_rows or not c.get('id') or '$PARAM' in c.get('id'):
				continue
			b = Button(skin, text, c)
			if not b.lights:
				continue
			if shown:
				print(name, 'alone', b.id, b.kind, b.value('texturefocus'), b.moves)
			place = [element(t, b.has[t].text.strip()) for t in ('left', 'right', 'top', 'bottom') if t in b.has]
			if b.kind == 'radiobutton':  # Kodi says which of its two pictures it shows, and nobody else: the light goes under it
				f = b.has['texturefocus']
				lit = ['<control type="image">', *place, *[element(t, b.value(t)) for t in ('width', 'height')], element('texture', f.text.strip(), **f.attrs),
				       '<visible>Control.IsVisible(%s)</visible>' % b.id, *(tapped(b.id, held=waits(name, b.does)) if taps(name, b) else []), *glides('fade', '100', '0', '!Control.HasFocus(%s)' % b.id), '</control>']
				lay(name, text, c, lit)
				glyph = [START, *(tapped(b.id, 'L_Tap', 'L_Tapped', held=waits(name, b.does)) if taps(name, b) else []), OPEN, *[l for l in lines.under(b) if not l.startswith('<focusedcolor') and 'radio' not in l], CLOSE, END]
				# the light has to be drawn first
				after, made = edits[name].pop()
				depth = len(re.search(r'\t*$', text[:c.start]).group(0))
				edits[name].append((c.start - depth - 1, made))
				edits[name].append((c.inside, '\n' + '\n'.join(indent(glyph, depth + 1))))
			else:
				focus = 'Control.HasFocus(%s)' % b.id
				way = grows(name, b)
				if shown:
					print('   ', way)
				lay(name, text, c, sum([light(b, part, focus, fills(part, way, '', '', '!' + focus), place, way=way, page=name) for part in PARTS], []) + light(b, 'text', focus, place=place, page=name) if way else light(b, 'both', focus, place=place, page=name))
				under_in(name, text, c, b, None)
			count += 1
	if shown:
		return
	out = ['<include name="L_NotLite">', '<definition>', '<nested />', '</definition>', '</include>']
	for (row, lit, not_lit), var in lines.vars.items():
		out += ['<variable name="%s">' % var, '<value condition="Container(%s).HasNext | Container(%s).HasPrevious">%s</value>' % (row, row, lit), '<value>%s</value>' % not_lit, '</variable>']
	for size in ('Small', 'Large'):  # the letters: many, all as wide, so each light only fades
		src, n = skin.parts['L_Letter' + size]
		letter = Button(skin, src, next(k for k in n.all() if k.tag == 'control'))
		under_in('Includes_LumenLibraryTab.xml', src, letter.control, letter, None)
		out += ['<include name="L_Letter%sLit">' % size, *light(letter, 'both', 'Control.HasFocus($PARAM[id])'), '</include>']
		src, n = skin.parts['L_Letters' + size]
		out += ['<include name="L_Letters%sLit">' % size, *[re.sub(r'\s*\n\s*', '', src[k.start:k.end]).replace('L_Letter' + size, 'L_Letter%sLit' % size) for k in n.kids if k.tag == 'include'], '</include>']
	at = skin.texts['Includes.xml'].index('\t<include file="Includes_LumenButtons.xml"')
	edits['Includes.xml'].append((at - 1, '\n\t%s\n\t<include file="Includes_LumenLights.xml" />\n\t%s' % (START, END)))
	for name, text in skin.texts.items():
		for place, add in sorted(edits[name], key=lambda e: -e[0]):
			text = text[:place] + add + text[place:]
		path = os.path.join(XML, name)
		if name != 'Includes_LumenLights.xml' and open(path, encoding='utf-8').read() != text:
			open(path, 'w', encoding='utf-8').write(text)
	with open(os.path.join(XML, 'Includes_LumenLights.xml'), 'w', encoding='utf-8') as f:
		f.write('\n'.join(['<?xml version="1.0" encoding="UTF-8"?>', '<!-- Generated by tools/build_all_lights.py -->', '<includes>', *indent(out, 1), '</includes>']) + '\n')
	print('ok', count, 'buttons', len(lines.vars), 'variables')


if __name__ == '__main__':
	sys.exit(main())
