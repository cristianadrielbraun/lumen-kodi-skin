"""Writes skin.lumen/xml/Includes_LumenTracks.xml: the player's track popovers (subtitles and audio).

Each popover sits above the player's right-hand icons while its icon (or the popover itself) has focus. The rows
come from Lumen's service (plugin.video.lumen lumen/osdtracks.py), as Home window properties:
    lumen.osd.<kind>.<n>       row n's label (1-based; empty = no row)
    lumen.osd.<kind>.<n>.on    a check mark on the active row
    lumen.osd.<kind>.<n>.id    what picking it means (a track index, or 'off')
    lumen.osd.<kind>.active    the active row's n
    lumen.osd.<kind>.rows      how many rows to show at once (1-VISIBLE): the card's height
Picking a row sets lumen.osd.pick = <kind>:<id>; the service switches the track and clears it.
The rows are a list (static content) so that it scrolls on its own: while the icon has focus, the service keeps the
list's selected row on the active track (Control.Move), so cycling with OK scrolls along, and Up lands on it.

Run after changing the layout: python3 tools/build_osd_tracks.py
"""
import os

from build_dialogs import LITE, list_clocks, row_light, use_if

OUT = os.path.join(os.path.dirname(__file__), '..', 'skin.lumen', 'xml', 'Includes_LumenTracks.xml')
ROWS = 40  # rows at most (the service fills up to this many)
VISIBLE = 8  # rows shown at once; more scroll
ROW_H, ROW_GAP = 56, 4
HEAD = 70  # header height (title and hint)
PAD = 14
WIDTH = 600
BOTTOM = 940  # the card's bottom edge (the icons start at 960)

KINDS = {
	# kind: (icon id, group id, list id, scrollbar id, title)
	'subs': (630, 7400, 7401, 7402, '$LOCALIZE[31958]'),
	'audio': (631, 7500, 7501, 7502, '$LOCALIZE[31959]'),
}


def height(n):
	return HEAD + n * (ROW_H + ROW_GAP) - ROW_GAP + PAD


LIGHT = ('lumen/card22.png', 'FFFFFFFF', '22')  # the focused row's


def prop(kind, suffix=''):
	return 'Window(Home).Property(lumen.osd.%s%s)' % (kind, suffix)


def icon_onup(kind):
	"""The <onup> line for the player icon: into the list (the service keeps it on the active row)."""
	_, _, lst, _, _ = KINDS[kind]
	return ['<onup condition="!String.IsEmpty(%s)">%d</onup>' % (prop(kind, '.rows'), lst)]


def row_layout(tag, focused):
	"""A row: label and check mark; the focused one is a white card with dark text while the list has focus."""
	_, w = None, WIDTH - 2 * PAD
	x = ['\t\t\t\t<%s height="%d" width="%d">' % (tag, ROW_H + ROW_GAP, w)]
	looks = [('FFFFFFFF', '!Control.HasFocus($PARAM[list])' if focused else '')]
	if focused:
		x += use_if(LITE, 'L_RowLit', left=0, top=0, w=w, h=ROW_H, texture=LIGHT[0], colour=LIGHT[1], border=LIGHT[2], on='Control.HasFocus($PARAM[list])').lines(5)
		looks.append(('FF141416', 'Control.HasFocus($PARAM[list])'))
		x.append('\t\t\t\t\t<control type="image"><width>%d</width><height>%d</height>'
		         '<texture border="22" colordiffuse="1FFFFFFF">lumen/card22.png</texture>'
		         '<visible>!Control.HasFocus($PARAM[list])</visible></control>' % (w, ROW_H))  # the active track, cycling
	if focused:  # its text before it had the focus, under the dark one while that fades in
		x.append('\t\t\t\t\t<control type="group"><include content="L_InkUnder"><param name="of" value="$PARAM[list]" /></include>')
		x += row_layout('itemlayout', False)[1:-1]
		x.append('\t\t\t\t\t</control>')
	for n, (color, cond) in enumerate(looks):
		if n:  # only the dark text fades: the row that was left keeps it faded out, and the service can go back to that row
			x.append('\t\t\t\t\t<control type="group"><include content="L_InkOver"><param name="of" value="$PARAM[list]" /></include>')
		vis = '<visible>%s</visible>' % cond if cond else ''
		x.append('\t\t\t\t\t<control type="label"><left>22</left><width>%d</width><height>%d</height><aligny>center</aligny>'
		         '<font>L_Card</font><textcolor>%s</textcolor><label>$INFO[ListItem.Label]</label>%s</control>'
		         % (w - 80, ROW_H, color, vis))
		x.append('\t\t\t\t\t<control type="label"><right>22</right><width>40</width><height>%d</height><aligny>center</aligny>'
		         '<align>right</align><font>L_Card</font><textcolor>%s</textcolor><label>$INFO[ListItem.Label2]</label>%s</control>'
		         % (ROW_H, color, vis))
	if focused:
		x.append('\t\t\t\t\t</control>')
	x.append('\t\t\t\t</%s>' % tag)
	return x


SHOWN = 7600  # one of the two is there; a moment late (WAS), so that a card can tell whether it comes after the other one
WAS = 60


def shown(kind):
	icon, group = KINDS[kind][:2]
	return '[Control.HasFocus(%d) | ControlGroup(%d).HasFocus()] + !String.IsEmpty(%s)' % (icon, group, prop(kind, '.rows'))


def either_shown():
	"""Nothing to see: whether one of the cards is there, and has been for a moment."""
	return ['\t<include name="L_TrackPopovers">', '\t\t<control type="group" id="%d">' % SHOWN,
	        '\t\t\t<visible>%s</visible>' % ' | '.join('[%s]' % shown(k) for k in KINDS),
	        '\t\t\t<animation effect="fade" start="100" end="100" delay="%d" time="1" reversible="false">Visible</animation>' % WAS, '\t\t</control>',
	        *['\t\t<include>L_TrackPopover_%s</include>' % k for k in KINDS], '\t</include>']


def moves(kind):
	"""A card comes up out of its icon and goes back towards it. From the one to the other the card stays: the new one fades in over the other, which is
	only slowly less at first, and only what is written moves a little, to the side its icon is on. Not in Lite. Only one Hidden: Kodi forgets to take back
	a second one, and the card would be gone the next time."""
	neither = '![%s]' % ' | '.join('[%s]' % shown(k) for k in KINDS)
	slide = lambda start, end, time, tween, when: '\t\t\t<animation effect="slide" start="%s" end="%s" time="%d" %s reversible="false" condition="!%s + %s">Conditional</animation>' % (start, end, time, tween, LITE, when)
	return ['\t\t\t<animation effect="fade" start="0" end="100" time="150" reversible="false" condition="!%s">Visible</animation>' % LITE,
	        '\t\t\t<animation effect="fade" start="100" end="0" time="150" tween="quadratic" easing="in" reversible="false" condition="!%s">Hidden</animation>' % LITE,
	        slide('0,0', '0,16', 150, 'tween="sine" easing="in"', neither), slide('0,16', '0,0', 260, 'tween="cubic" easing="out"', '!' + neither)]


def drifts(kind):
	way = {'subs': -14, 'audio': 14}[kind]
	return ['\t\t\t\t<animation effect="slide" start="%d,0" end="0,0" time="260" tween="cubic" easing="out" reversible="false" condition="Control.IsVisible(%d) + !%s">Visible</animation>' % (way, SHOWN, LITE),
	        '\t\t\t\t<animation effect="fade" start="100" end="100" time="200" condition="!%s">Hidden</animation>' % LITE]  # there until its card has gone


def popover(kind):
	icon, group, lst, bar, title = KINDS[kind]
	x = []
	x.append('\t<include name="L_TrackPopover_%s">' % kind)
	x.append('\t\t<control type="group" id="%d">' % group)
	x.append('\t\t\t<right>80</right>')
	x.append('\t\t\t<top>%d</top>' % BOTTOM)
	x.append('\t\t\t<width>%d</width>' % WIDTH)
	x.append('\t\t\t<visible>%s</visible>' % shown(kind))
	x += moves(kind)
	# the card grows upwards from BOTTOM; 1 ms, not 0: a 0 ms Conditional animation whose condition is false keeps Kodi
	# redrawing the whole screen every frame
	for n in range(1, VISIBLE + 1):
		x.append('\t\t\t<animation effect="slide" start="0,0" end="0,-%d" time="1" condition="String.IsEqual(%s,%d)">Conditional</animation>'
		         % (height(n), prop(kind, '.rows'), n))
	x.append('\t\t\t<!-- shadow and card, one per height -->')
	for n in range(1, VISIBLE + 1):
		h = height(n)
		cond = 'String.IsEqual(%s,%d)' % (prop(kind, '.rows'), n)
		x.append('\t\t\t<control type="image"><left>-40</left><top>-36</top><width>%d</width><height>%d</height>'
		         '<texture border="56" colordiffuse="CCFFFFFF">lumen/shadow_landscape.png</texture><visible>%s</visible></control>'
		         % (WIDTH + 80, h + 80, cond))
		x.append('\t\t\t<control type="image"><width>%d</width><height>%d</height>'
		         '<texture border="22" colordiffuse="FF1C1C21">lumen/card22.png</texture><visible>%s</visible></control>'
		         % (WIDTH, h, cond))
	x.append('\t\t\t<control type="group">')
	x.append('\t\t\t<visible>%s</visible>' % shown(kind))
	x += drifts(kind)
	x.append('\t\t\t<control type="label">')
	x.append('\t\t\t\t<left>28</left><top>20</top><width>260</width><height>32</height>')
	x.append('\t\t\t\t<font>L_Small</font><textcolor>B3FFFFFF</textcolor>')
	x.append('\t\t\t\t<label>[UPPERCASE]%s[/UPPERCASE]</label>' % title)
	x.append('\t\t\t</control>')
	x.append('\t\t\t<control type="label">')
	x.append('\t\t\t\t<right>28</right><top>20</top><width>320</width><height>32</height><align>right</align>')
	x.append('\t\t\t\t<font>L_Small</font><textcolor>73FFFFFF</textcolor>')
	x.append('\t\t\t\t<label>$LOCALIZE[31982]</label>')
	x.append('\t\t\t</control>')
	h = VISIBLE * (ROW_H + ROW_GAP)
	x += list_clocks(lst).lines(3)
	x += row_light(lst, PAD, HEAD - 8, WIDTH - 2 * PAD, ROW_H, ('Position', '0,%d' % (ROW_H + ROW_GAP)), look=LIGHT, shown='Control.HasFocus(%d)' % lst).lines(3)
	x.append('\t\t\t<control type="list" id="%d">' % lst)
	x.append('\t\t\t\t<left>%d</left><top>%d</top><width>%d</width><height>%d</height>' % (PAD, HEAD - 8, WIDTH - 2 * PAD, h))
	x.append('\t\t\t\t<orientation>vertical</orientation><pagecontrol>%d</pagecontrol>' % bar)
	x.append('\t\t\t\t<scrolltime tween="cubic" easing="out">160</scrolltime>')
	x.append('\t\t\t\t<onup>noop</onup><onleft>noop</onleft><onright>noop</onright>')
	x.append('\t\t\t\t<ondown>%d</ondown>' % icon)
	x += [l.replace('$PARAM[list]', str(lst)) for l in row_layout('itemlayout', False) + row_layout('focusedlayout', True)]
	x.append('\t\t\t\t<content>')
	for n in range(1, ROWS + 1):
		row = prop(kind, '.%d' % n)
		x.append('\t\t\t\t\t<item>')
		x.append('\t\t\t\t\t\t<label>$INFO[%s]</label>' % row)
		x.append('\t\t\t\t\t\t<label2>$INFO[%s]</label2>' % prop(kind, '.%d.on' % n))
		x.append('\t\t\t\t\t\t<onclick>SetProperty(lumen.osd.pick,%s:$INFO[%s],home)</onclick>' % (kind, prop(kind, '.%d.id' % n)))
		x.append('\t\t\t\t\t\t<onclick>SetFocus(%d)</onclick>' % icon)
		x.append('\t\t\t\t\t\t<visible>!String.IsEmpty(%s)</visible>' % row)
		x.append('\t\t\t\t\t</item>')
	x.append('\t\t\t\t</content>')
	x.append('\t\t\t</control>')
	x.append('\t\t\t<!-- a thin scrollbar when there are more rows than fit -->')
	x.append('\t\t\t<control type="scrollbar" id="%d">' % bar)
	x.append('\t\t\t\t<right>5</right><top>%d</top><width>4</width><height>%d</height>' % (HEAD - 8, h - ROW_GAP))
	x.append('\t\t\t\t<texturesliderbackground colordiffuse="1AFFFFFF">lumen/white.png</texturesliderbackground>')
	x.append('\t\t\t\t<texturesliderbar colordiffuse="80FFFFFF">lumen/white.png</texturesliderbar>')
	x.append('\t\t\t\t<texturesliderbarfocus colordiffuse="80FFFFFF">lumen/white.png</texturesliderbarfocus>')
	x.append('\t\t\t\t<orientation>vertical</orientation><showonepage>false</showonepage>')
	x.append('\t\t\t\t<onleft>%d</onleft><onright>noop</onright><ondown>%d</ondown>' % (lst, icon))
	x.append('\t\t\t</control>')
	x.append('\t\t\t</control>')
	x.append('\t\t</control>')
	x.append('\t</include>')
	return x


def main():
	lines = ['<?xml version="1.0" encoding="UTF-8"?>',
	         '<!-- Generated by tools/build_osd_tracks.py: edit that, not this. The player\'s track popovers. -->',
	         '<includes>']
	for kind in KINDS:
		lines += popover(kind)
		lines.append('\t<include name="L_TrackIcon_%s_onup">' % kind)
		lines += ['\t\t' + l for l in icon_onup(kind)]
		lines.append('\t</include>')
	lines += either_shown()
	lines.append('</includes>')
	with open(OUT, 'w', encoding='utf-8') as f:
		f.write('\n'.join(lines) + '\n')
	print('ok')


if __name__ == '__main__':
	main()
