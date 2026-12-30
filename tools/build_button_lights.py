#!/usr/bin/env python3
"""The light of the buttons in a line on the info pages and on Surprise (Includes_LumenButtons.xml), and its place in those pages.

A ring or a tab's pill is one picture that glides: it knows how far it is to the next one. These buttons are as wide as their texts, which a skin
can't know, so each has a light of its own, which fills its button from the side the focus comes from, and draws back to the side it goes to. From above or
below, or from elsewhere, it opens from the middle, and closes to it. Its ends are round all the way: a picture that grew would have them squashed. It is three
pills, each shorter than the button by the way it grows (fill_of): one at the left end, one in the middle, one at the right, together as wide as the button. With the
focus elsewhere all three lie over one another where the light will come from, and as it comes they spread. That they are shorter is in their pictures
(lumen/fill/, make_textures.py): empty at one end or at both, so that the buttons over the button are as wide as it is.

So over the buttons lie four more lines of them, with the same texts and so in the same places: three of pills, and one of dark texts, which don't move.
Under them the button itself doesn't change (L_ButtonUnder). Not in Lite, where a button changes at once.

Run it after changing those buttons, then build_info_moves.py."""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

from button_widths import Widths

import fit_screens

fit_screens.plain_pages()  # they are read, or written, with the plain numbers of 1920x1080

XML = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'skin.lumen', 'xml')
LITE = 'Skin.HasSetting(lumen_lite)'
FILLS = (16, 32, 48, 64, 80, 96, 112, 128, 144, 160, 192, 224, 256, 320)  # the ways a light can grow: each has its pictures
PARTS = ('l', 'm', 'r')
# When a page opens out of a card: the light then fills its button from the middle, late (build_info_moves.py lights_up())
OPENED = {1159: '$EXP[L_TripOpened]', 1179: '$EXP[L_TripOpened]', 1189: '$EXP[L_TripEpOpened]'}
IN, OUT = 220, 100  # ms
ROWS = {1159: 'Custom_1150_LumenShow.xml', 1179: 'Custom_1154_LumenMovie.xml', 1189: 'Custom_1155_LumenEpisode.xml', 1172: 'Custom_1157_LumenPerson.xml', 1700: 'Includes_Lumen.xml'}
TAP = re.compile(r'\n\t*<include content="L_(?:Tap|TapHolds|Tapped|Works)">.*?</include>')
UNDER = '<include condition="!%s">L_ButtonUnder</include>' % LITE


def glides(effect, there, away, when, back=180, time=180, delay=0, more=''):
	"""To `away` while the condition holds, and back; two animations, as Kodi plays one backwards on the way back, slow at first."""
	return ['<animation effect="%s" start="%s" end="%s"%s time="%d"%s tween="cubic" easing="out" reversible="false" condition="%s">Conditional</animation>' % (effect, a, b, more, ms, wait, c)
	        for a, b, ms, wait, c in ((there, away, time, ' delay="%d"' % delay if delay else '', when), (away, there, back, '', '![%s]' % when))]


def tapped(id, *names, held=False):
	"""Its part in the press (Includes_Lumen.xml). held: what the click does waits for it (L_TapHolds in place of L_Tap)."""
	return ['<include content="%s"><param name="id" value="%s" />%s</include>' % (name, id, '<param name="held" value="true" />' if held and name == 'L_Tapped' else '')
	        for name in [{'L_Tap': 'L_TapHolds'}.get(name, name) if held else name for name in names or ('L_Tapped',)]]


def waits(page, does):
	"""Its click goes on only once it is down: what it does opens a page or starts a script. Not over a video, nor in Kodi's own dialogs."""
	return page.startswith(('Custom_115', 'Custom_117', 'Includes_Lumen')) and any(re.search(r'(Activate|Replace)Window|Run(Script|Plugin|Addon)|PlayMedia|L_Run|L_Call|L_RowClick|L_PlayPath', d) for d in does)


def works(b):
	"""It has a script do something, and stays as it is meanwhile: not what the curtain comes down for."""
	return any('action=' in (o.text or '') for o in b.findall('onclick')) and 'L_CurtainUp' not in [i.get('content') or i.text for i in b.findall('include')]


def fill_of(width, height=64):
	"""How far a light grows: the pills are to overlap enough for their round ends not to be seen."""
	return max([f for f in FILLS if f <= (width - height) * 2 / 3], default=0)


def fill_picture(part, way, round_=32):
	"""(name, border) of a pill of the light."""
	left, right = {'l': (0, way), 'm': (way // 2, way // 2), 'r': (way, 0)}[part]
	return 'lumen/fill/%s%s%d.png' % ('' if round_ == 32 else 'chip_', part, way), '%d,%d,%d,%d' % (round_ + left, round_, round_ + right, round_)


def fills(part, way, left, right, elsewhere):
	"""Where a pill of the light is while its button hasn't the focus. left, right, elsewhere: when the focus is there ('': never)."""
	out = []
	for when, by in {'l': ((right, way), (elsewhere, way // 2)), 'm': ((left, -way // 2), (right, way // 2)), 'r': ((left, -way), (elsewhere, -way // 2))}[part]:
		if when and way:
			out += glides('slide', '0,0', '%d,0' % by, when, IN, OUT)
	return out


def seen(focus, part):
	"""A pill is there at once and grows; it goes once it has drawn back: while they are apart one could see them through each other. The text only fades."""
	return glides('fade', '100', '0', '!' + focus, 50, 90, 50) if part else glides('fade', '100', '0', '!' + focus, 150, 120)


def moves_with(e):
	"""What moves a button, or the line, as its page opens and closes: the light over it goes with it."""
	return ['<include>%s</include>' % i.text for i in e.findall('include') if i.get('condition') == '!' + LITE and i.text and i.text not in ('L_ButtonUnder', 'L_EpToShow')]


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


def light(row, b, ids, i, part, way):
	"""part: of the light (PARTS), or None for the text."""
	look = '00FFFFFF' if part else 'FF141418'
	out = ['<control type="button">', *moves_with(b), *tapped(ids[i], held=any(i.get('content') == 'L_TapHolds' for i in b.findall('include'))), '<enable>false</enable>']
	out += ['<%s>%s</%s>' % (tag, escape(b.findtext(tag)), tag) for tag in ('width', 'height', 'label', 'font', 'textoffsetx', 'aligny')]
	out += ['<%s>%s</%s>' % (tag, look, tag) for tag in ('textcolor', 'focusedcolor', 'disabledcolor')]
	picture, border = fill_picture(part, way) if part else ('', '')
	out += ['<%s border="%s" colordiffuse="lumen_focus">%s</%s>' % (tag, border, picture, tag) if part else '<%s />' % tag for tag in ('texturefocus', 'texturenofocus')]
	out += ['<visible>%s</visible>' % escape(v.text) for v in b.findall('visible')]
	if int(row) in OPENED:
		by = {'l': way // 2, 'r': -way // 2}.get(part)
		out += ['<include content="L_Lit_%s">' % (part or 'text'), '<param name="where" value="%s" />' % OPENED[int(row)], *(['<param name="by" value="%d,0" />' % by] if by else []), '</include>']
	out += seen('Control.HasFocus(%s)' % ids[i], part)
	if part:
		out += fills(part, way, *(ways(row, ids, i) if len(ids) > 1 else ('', '')), '!ControlGroup(%s).HasFocus()' % row)
	return out + ['</control>']


def line(row, widths):
	buttons = row.findall('control')
	ids = [b.get('id') for b in buttons]
	of = lambda b: fill_of(widths.of('', b.get('id'), lambda tag: b.findtext(tag) or '', b.findtext('width')))
	grow = [of(b) for b in buttons]
	assert all(grow), (row.get('id'), grow)
	print(row.get('id'), dict(zip(ids, grow)))
	out = ['<include name="L_Lights%s">' % row.get('id')]
	for part in (*PARTS, None):
		out += ['<control type="grouplist">', *moves_with(row)]
		out += ['<%s>%s</%s>' % (tag, escape(row.findtext(tag)), tag) for tag in ('left', 'top', 'width', 'height', 'orientation', 'itemgap')]
		out += ['<visible>%s</visible>' % escape(v.text) for v in row.findall('visible')]
		for i, b in enumerate(buttons):
			out += light(row.get('id'), b, ids, i, part, grow[i])
		out += ['</control>']
	return out + ['</include>']


OUTSIDE = 9  # px from a button to the outer edge of the light that runs round it (make_textures.py run_pill)
WORKING = '!String.IsEmpty(Window(Home).Property(lumen.working))'
ASKS = ' | '.join('Window.IsActive(%s)' % w for w in ('selectdialog', 'yesnodialog', 'okdialog', 'contextmenu', 'busydialog', 'busydialognocancel'))


def runs(row, page):
	"""A page's line of buttons once more, each OUTSIDE larger on every side, for the light that runs round the one whose script is at work (L_Works)."""
	number = lambda e, tag, more: '<%s>%d</%s>' % (tag, int(e.findtext(tag)) + more, tag)
	out = ['<control type="grouplist">', number(row, 'left', -OUTSIDE), number(row, 'top', -OUTSIDE), number(row, 'width', 2 * OUTSIDE), number(row, 'height', 2 * OUTSIDE), '<orientation>%s</orientation>' % row.findtext('orientation'),
	       number(row, 'itemgap', -2 * OUTSIDE), '<visible>Window.IsActive(%s)</visible>' % page, *['<visible>%s</visible>' % escape(v.text) for v in row.findall('visible')]]
	for b in row.findall('control'):
		picture = '<%s border="41">lumen/run_pill.gif</%s>' if works(b) else '<%s />'
		out += ['<control type="button">', '<enable>false</enable>', *['<%s>%s</%s>' % (tag, escape(b.findtext(tag)), tag) for tag in ('width', 'label', 'font', 'aligny')], number(b, 'height', 2 * OUTSIDE), number(b, 'textoffsetx', OUTSIDE),
		        *['<%s>00FFFFFF</%s>' % (tag, tag) for tag in ('textcolor', 'focusedcolor', 'disabledcolor')], *[picture % ((tag, tag) if works(b) else tag) for tag in ('texturefocus', 'texturenofocus')],
		        *['<visible>%s</visible>' % escape(v.text) for v in b.findall('visible')],
		        '<animation effect="fade" start="0" end="0" time="1" condition="!String.IsEqual(Window(Home).Property(lumen.working.at),%s)">Conditional</animation>' % b.get('id'),
		        # Kodi doesn't draw a button again because its picture has moved on: this one, which nobody sees, makes it
		        *['<animation effect="fade" start="100" end="99" time="1000" loop="true" condition="String.IsEqual(Window(Home).Property(lumen.working.at),%s)">Conditional</animation>' % b.get('id')] * works(b), '</control>']
	return out + ['</control>']


def works_window(rows):
	"""Custom_1172_LumenWorks.xml: over the info pages, the light round a button whose script is at work. A window of its own, that Kodi only loads then: its picture
	moves, and all its frames would be loaded with every page. No dialog that takes the keys, as it has a <visible>. Not while the script asks something, or Kodi's own sign is there. Only from .4 s on: what is done sooner
	shows by itself, and a light that comes for a moment says nothing."""
	pages = [(row, re.search(r'\d+', ROWS[int(row.get('id'))]).group(0)) for row in rows if any(works(b) for b in row.findall('control'))]
	return ['<window type="dialog" id="1172">', '<visible>%s + [%s] + ![%s]</visible>' % (WORKING, ' | '.join('Window.IsActive(%s)' % page for _, page in pages), ASKS), '<zorder>0</zorder>',
	        '<animation effect="fade" start="0" end="100" time="160" delay="400">WindowOpen</animation>', '<animation effect="fade" start="100" end="0" time="160">WindowClose</animation>',
	        '<controls>', *[l for row, page in pages for l in runs(row, page)], '</controls>', '</window>']


def put_in(name, id):
	"""The page itself: the lights after its line of buttons, and each button's look under them."""
	path = os.path.join(XML, name)
	text = open(path, encoding='utf-8').read()
	lights = '<include condition="!%s">L_Lights%d</include>' % (LITE, id)
	text = re.sub(r'\n\t*%s' % re.escape(lights), '', text)
	m = re.search(r'(?m)^(\t*)<control type="grouplist" id="%d">.*?^\1</control>' % id, text, re.S)
	row = TAP.sub('', re.sub(r'\n\t*%s' % re.escape(UNDER), '', m.group(0)))
	slow = {b.get('id') for b in ET.fromstring(row).findall('control') if waits(name, [o.text or '' for o in b.findall('onclick')] + [i.get('content') or '' for i in b.findall('include')])}
	at_work = {b.get('id') for b in ET.fromstring(row).findall('control') if works(b)}
	row = re.sub(r'(?m)^(\t*)(<control type="button" id="(\d+)">.*)$', lambda f: '\n'.join([f.group(0), *('\t%s%s' % (f.group(1), l) for l in tapped(f.group(3), 'L_Tap', *['L_Works'] * (f.group(3) in at_work), 'L_Tapped', held=f.group(3) in slow))]), row)
	row = re.sub(r'(?m)^(\t*)(<focusedcolor>FF141418</focusedcolor>)', lambda f: '%s%s\n%s' % (f.group(1), UNDER, f.group(0)), row)  # Kodi takes the first of two
	text = text[:m.start()] + row + '\n' + m.group(1) + lights + text[m.end():]
	open(path, 'w', encoding='utf-8').write(text)
	return next(e for e in ET.fromstring(text).iter('control') if e.get('id') == str(id) and e.get('type') == 'grouplist')


def laid_out(lines):
	depth, out = 0, []
	for l in lines:
		if l.startswith('</'):
			depth -= 1
		out.append('\t' * depth + l)
		if re.match(r'<(control|controls|includes|include name|include content|window)\b[^>]*(?<!/)>$', l):
			depth += 1
	return out


def main():
	widths = Widths(open(f, encoding='utf-8').read() for f in glob.glob(os.path.join(XML, '*.xml')))
	out = ['<include name="L_ButtonUnder">', '<focusedcolor>FFFFFFFF</focusedcolor>', '<texturefocus border="32" colordiffuse="40FFFFFF">lumen/pill.png</texturefocus>', '</include>']
	rows = []
	for id, name in ROWS.items():
		row = put_in(name, id)
		rows.append(row)
		assert all((b.find('texturenofocus').get('colordiffuse'), b.findtext('textcolor')) == ('40FFFFFF', 'FFFFFFFF') for b in row.findall('control')), id
		out += line(row, widths)
	for name, what, all_ in (('Includes_LumenButtons.xml', '', ['<includes>', *out, '</includes>']), ('Custom_1172_LumenWorks.xml', ': the light that runs round a button while its script is at work', works_window(rows))):
		with open(os.path.join(XML, name), 'w', encoding='utf-8') as f:
			f.write('\n'.join(['<?xml version="1.0" encoding="UTF-8"?>', '<!-- Generated by tools/build_button_lights.py%s -->' % what, *laid_out(all_)]) + '\n')
	print('ok')


if __name__ == '__main__':
	sys.exit(main())
