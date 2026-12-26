#!/usr/bin/env python3
"""The light of the buttons in a line on the info pages and on Surprise (Includes_LumenButtons.xml), and its place in those pages.

A ring or a tab's pill is one picture that glides: it knows how far it is to the next one. These buttons are as wide as their texts, which a skin
can't know, so each has a light of its own. Over the buttons lie two more lines of them, with the same texts and so in the same places:
one of white pills, and one of dark texts, which stay where they are (a text that slid would be seen twice). There each one is seen while its button
has the focus. As that moves on, the light that is left goes a little way (WAY) towards the
one that comes, fading, and that one comes from there: together they look like one that goes over. The time and easing are the ring's
(L_GlideStep). Under it the button itself doesn't change (L_ButtonUnder). Not in Lite, where a button changes at once.

Run it after changing those buttons, then build_info_moves.py."""
import os
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

XML = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'skin.lumen', 'xml')
LITE = 'Skin.HasSetting(lumen_lite)'
WAY = 16
ROWS = {1159: 'Custom_1150_LumenShow.xml', 1179: 'Custom_1154_LumenMovie.xml', 1189: 'Custom_1155_LumenEpisode.xml', 1172: 'Custom_1157_LumenPerson.xml', 1700: 'Includes_Lumen.xml'}
UNDER = '<include condition="!%s">L_ButtonUnder</include>' % LITE


def glides(effect, there, away, when):
	"""To `away` while the condition holds, and back; two animations, as Kodi plays one backwards on the way back, slow at first."""
	return ['<animation effect="%s" start="%s" end="%s" time="180" tween="cubic" easing="out" reversible="false" condition="%s">Conditional</animation>' % (effect, a, b, c)
	        for a, b, c in ((there, away, when), (away, there, '![%s]' % when))]


def moves_with(e):
	"""What moves a button, or the line, as its page opens and closes: the light over it goes with it."""
	return ['<include>%s</include>' % i.text for i in e.findall('include') if i.get('condition') == '!' + LITE and i.text and i.text != 'L_ButtonUnder']


def ways(row, ids, i):
	"""When the light of the i-th button is a little to the left, and to the right: where the focus is. From the first to the last and back Kodi goes
	around the end, and so do they, when there are more than two (as L_WrapFlags in Includes_Lumen.xml has it)."""
	focus = lambda some: ' | '.join('Control.HasFocus(%s)' % k for k in some)
	none = lambda some: ''.join(' + !Control.IsVisible(%s)' % k for k in some)
	at = 'Integer.IsGreater(Container({0}).NumItems,2) + Integer.IsEqual(Container({0}).CurrentItem,%s)'.format(row)
	before, after = ids[:i], ids[i + 1:]
	around_left = '%s%s' % (at % ('Container(%s).NumItems' % row), none(before))  # this one is the first, the last has the focus
	around_right = '%s%s' % (at % 1, none(after))
	left = ['[%s] + ![%s]' % (focus(before), around_right)] if before else []
	right = ['[%s] + ![%s]' % (focus(after), around_left)] if after else []
	return (' | '.join('[%s]' % c for c in left + (['[%s] + %s' % (focus(after), around_left)] if after else [])),
	        ' | '.join('[%s]' % c for c in right + (['[%s] + %s' % (focus(before), around_right)] if before else [])))


def light(row, b, ids, i, pill):
	look = '00FFFFFF' if pill else 'FF141418'
	out = ['<control type="button">', *moves_with(b), '<enable>false</enable>']
	out += ['<%s>%s</%s>' % (tag, escape(b.findtext(tag)), tag) for tag in ('width', 'height', 'label', 'font', 'textoffsetx', 'aligny')]
	out += ['<%s>%s</%s>' % (tag, look, tag) for tag in ('textcolor', 'focusedcolor', 'disabledcolor')]
	out += ['<%s border="32" colordiffuse="lumen_focus">lumen/pill.png</%s>' % (tag, tag) if pill else '<%s />' % tag for tag in ('texturefocus', 'texturenofocus')]
	out += ['<visible>%s</visible>' % escape(v.text) for v in b.findall('visible')]
	out += glides('fade', '100', '0', '!Control.HasFocus(%s)' % ids[i])
	if pill and len(ids) > 1:
		for when, way in zip(ways(row, ids, i), (-WAY, WAY)):
			out += glides('slide', '0,0', '%d,0' % way, when)
	return out + ['</control>']


def line(row):
	buttons = row.findall('control')
	ids = [b.get('id') for b in buttons]
	out = ['<include name="L_Lights%s">' % row.get('id')]
	for pill in (True, False):
		out += ['<control type="grouplist">', *moves_with(row)]
		out += ['<%s>%s</%s>' % (tag, escape(row.findtext(tag)), tag) for tag in ('left', 'top', 'width', 'height', 'orientation', 'itemgap')]
		out += ['<visible>%s</visible>' % escape(v.text) for v in row.findall('visible')]
		for i, b in enumerate(buttons):
			out += light(row.get('id'), b, ids, i, pill)
		out += ['</control>']
	return out + ['</include>']


def put_in(name, id):
	"""The page itself: the lights after its line of buttons, and each button's look under them."""
	path = os.path.join(XML, name)
	text = open(path, encoding='utf-8').read()
	lights = '<include condition="!%s">L_Lights%d</include>' % (LITE, id)
	text = re.sub(r'\n\t*%s' % re.escape(lights), '', text)
	m = re.search(r'(?m)^(\t*)<control type="grouplist" id="%d">.*?^\1</control>' % id, text, re.S)
	row = re.sub(r'\n\t*%s' % re.escape(UNDER), '', m.group(0))
	row = re.sub(r'(?m)^(\t*)(<focusedcolor>FF141418</focusedcolor>)', lambda f: '%s%s\n%s' % (f.group(1), UNDER, f.group(0)), row)  # Kodi takes the first of two
	text = text[:m.start()] + row + '\n' + m.group(1) + lights + text[m.end():]
	open(path, 'w', encoding='utf-8').write(text)
	return next(e for e in ET.fromstring(text).iter('control') if e.get('id') == str(id) and e.get('type') == 'grouplist')


def main():
	out = ['<include name="L_ButtonUnder">', '<focusedcolor>FFFFFFFF</focusedcolor>', '<texturefocus border="32" colordiffuse="40FFFFFF">lumen/pill.png</texturefocus>', '</include>']
	for id, name in ROWS.items():
		row = put_in(name, id)
		assert all((b.find('texturenofocus').get('colordiffuse'), b.findtext('textcolor')) == ('40FFFFFF', 'FFFFFFFF') for b in row.findall('control')), id
		out += line(row)
	depth, lines = 1, []
	for l in out:
		if l.startswith('</'):
			depth -= 1
		lines.append('\t' * depth + l)
		if re.match(r'<(control|include name)\b[^>]*>$', l):
			depth += 1
	with open(os.path.join(XML, 'Includes_LumenButtons.xml'), 'w', encoding='utf-8') as f:
		f.write('\n'.join(['<?xml version="1.0" encoding="UTF-8"?>', '<!-- Generated by tools/build_button_lights.py -->', '<includes>', *lines, '</includes>']) + '\n')
	print('ok')


if __name__ == '__main__':
	sys.exit(main())
