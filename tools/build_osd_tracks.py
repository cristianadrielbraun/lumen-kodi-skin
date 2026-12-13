"""Writes skin.lumen/xml/Includes_LumenTracks.xml: the player's track popovers (subtitles and audio).

Each popover sits above the player's right-hand icons while its icon (or the popover itself) has focus. The rows
come from Lumen's service (plugin.video.lumen lumen/osdtracks.py), as Home window properties:
    lumen.osd.<kind>.<n>       row n's label (1-based; empty = no row)
    lumen.osd.<kind>.<n>.on    a check mark on the active row
    lumen.osd.<kind>.<n>.id    what picking it means (a track index, or 'off')
    lumen.osd.<kind>.active    the active row's n (Up from the icon lands on it)
    lumen.osd.<kind>.rows      how many rows to show at once (1-VISIBLE): the card's height
Picking a row sets lumen.osd.pick = <kind>:<id>; the service switches the track and clears it.

Run after changing the layout: python3 tools/build_osd_tracks.py
"""
import os

OUT = os.path.join(os.path.dirname(__file__), '..', 'skin.lumen', 'xml', 'Includes_LumenTracks.xml')
ROWS = 16  # rows at most (the service fills up to this many)
VISIBLE = 8  # rows shown at once; more scroll
ROW_H, ROW_GAP = 56, 4
HEAD = 70  # header height (title and hint)
PAD = 14
WIDTH = 600
BOTTOM = 940  # the card's bottom edge (the icons start at 960)

KINDS = {
	# kind: (icon id, group id, grouplist id, first row id, title)
	'subs': (70046, 7400, 7401, 7411, '$LOCALIZE[32358]'),
	'audio': (70049, 7500, 7501, 7511, '$LOCALIZE[32359]'),
}


def height(n):
	return HEAD + n * (ROW_H + ROW_GAP) - ROW_GAP + PAD


def prop(kind, suffix=''):
	return 'Window(Home).Property(lumen.osd.%s%s)' % (kind, suffix)


def icon_onup(kind):
	"""The <onup> lines for the player icon: to the active row, else the first."""
	_, _, grouplist, first, _ = KINDS[kind]
	lines = ['<onup condition="String.IsEqual(%s,%d)">%d</onup>' % (prop(kind, '.active'), n, first + n - 1)
	         for n in range(1, ROWS + 1)]
	lines.append('<onup condition="String.IsEmpty(%s)">%d</onup>' % (prop(kind, '.active'), first))
	return lines


def popover(kind):
	icon, group, grouplist, first, title = KINDS[kind]
	x = []
	x.append('\t<include name="L_TrackPopover_%s">' % kind)
	x.append('\t\t<control type="group" id="%d">' % group)
	x.append('\t\t\t<right>80</right>')
	x.append('\t\t\t<top>%d</top>' % BOTTOM)
	x.append('\t\t\t<width>%d</width>' % WIDTH)
	x.append('\t\t\t<visible>[Control.HasFocus(%d) | ControlGroup(%d).HasFocus()] + !String.IsEmpty(%s)</visible>'
	         % (icon, group, prop(kind, '.rows')))
	x.append('\t\t\t<animation effect="fade" time="150">VisibleChange</animation>')
	for n in range(1, VISIBLE + 1):  # the card grows upwards from BOTTOM
		x.append('\t\t\t<animation effect="slide" start="0,0" end="0,-%d" time="0" condition="String.IsEqual(%s,%d)">Conditional</animation>'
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
	x.append('\t\t\t<control type="label">')
	x.append('\t\t\t\t<left>28</left><top>20</top><width>260</width><height>32</height>')
	x.append('\t\t\t\t<font>L_Small</font><textcolor>B3FFFFFF</textcolor>')
	x.append('\t\t\t\t<label>[UPPERCASE]%s[/UPPERCASE]</label>' % title)
	x.append('\t\t\t</control>')
	x.append('\t\t\t<control type="label">')
	x.append('\t\t\t\t<right>28</right><top>20</top><width>320</width><height>32</height><align>right</align>')
	x.append('\t\t\t\t<font>L_Small</font><textcolor>73FFFFFF</textcolor>')
	x.append('\t\t\t\t<label>$LOCALIZE[32382]</label>')
	x.append('\t\t\t</control>')
	x.append('\t\t\t<control type="grouplist" id="%d">' % grouplist)
	x.append('\t\t\t\t<left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
	         % (PAD, HEAD - 8, WIDTH - 2 * PAD, VISIBLE * (ROW_H + ROW_GAP)))
	x.append('\t\t\t\t<orientation>vertical</orientation><itemgap>%d</itemgap>' % ROW_GAP)
	x.append('\t\t\t\t<scrolltime tween="cubic" easing="out">160</scrolltime>')
	x.append('\t\t\t\t<onup>noop</onup><onleft>noop</onleft><onright>noop</onright>')
	x.append('\t\t\t\t<ondown>%d</ondown>' % icon)
	for n in range(1, ROWS + 1):
		row = prop(kind, '.%d' % n)
		x.append('\t\t\t\t<control type="button" id="%d">' % (first + n - 1))
		x.append('\t\t\t\t\t<width>%d</width><height>%d</height>' % (WIDTH - 2 * PAD, ROW_H))
		x.append('\t\t\t\t\t<font>L_Card</font><textcolor>FFFFFFFF</textcolor><focusedcolor>FF141416</focusedcolor>')
		x.append('\t\t\t\t\t<textoffsetx>22</textoffsetx><aligny>center</aligny>')
		x.append('\t\t\t\t\t<texturefocus border="22" colordiffuse="FFFFFFFF">lumen/card22.png</texturefocus>')
		x.append('\t\t\t\t\t<texturenofocus />')
		x.append('\t\t\t\t\t<label>$INFO[%s]</label>' % row)
		x.append('\t\t\t\t\t<label2>$INFO[%s]</label2>' % prop(kind, '.%d.on' % n))
		x.append('\t\t\t\t\t<onclick>SetProperty(lumen.osd.pick,%s:$INFO[%s],home)</onclick>' % (kind, prop(kind, '.%d.id' % n)))
		x.append('\t\t\t\t\t<onclick>SetFocus(%d)</onclick>' % icon)
		x.append('\t\t\t\t\t<visible>!String.IsEmpty(%s)</visible>' % row)
		x.append('\t\t\t\t</control>')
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
	lines.append('</includes>')
	with open(OUT, 'w', encoding='utf-8') as f:
		f.write('\n'.join(lines) + '\n')
	print('ok')


if __name__ == '__main__':
	main()
