#!/usr/bin/env python3
"""Writes skin.lumen/xml/Includes_LumenSrcPills.xml: the source list's language pills (plugin.video.lumen
lumen/sourcelist.py), a row's (L_SrcRowPills, on its second line) and the panel's (L_SrcCardPills), and keeps their
measures for make_textures.py, which draws them.

A lane is an icon (subtitles or audio) and a pill per language looked for, up to three: solid when the file has it, an
outline struck through when it hasn't (or only forced subtitles), a pulsing outline while the file is being read. The pill
of a language with LATAM among its codes is wide.

A row's lane is one picture, whatever its pills say: media/lumen/pills/<lane>_n<pills>w<the wide one, 0: none>_<a letter per
pill>.png, y solid, n struck through, c being read. Kodi takes a draw for each picture of each row on every frame: a pill was
two or three of them, and a condition or two. The codes go over it, each in the place its pill has. A grouplist in a list row
does not get the row's properties, so the places are fixed (PLACES): pill 1, 2 or 3; w: it is the wide one; m: moved right by
a wide one before it.

Row (or focused row) properties, set by sourcelist.py lane(), s for the subtitles, a for the audio:
  p<lane>            the lane's picture, '' = no lane
  <lane>_busy        the file is being read
  <lane>v<n>         which pill is the wide one, 0 none: the places there are
  <lane><place>y/n   the code in that place, on a solid pill or in an outline
Window(Home).Property(lumen.src.aclass) = s<subtitle pills>: where the rows' audio pills start, after the widest lane of
that many.

Run after changing a measure: python3 tools/build_srcpills.py && python3 tools/make_textures.py
"""
import itertools
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skin.lumen', 'xml', 'Includes_LumenSrcPills.xml')
NARROW, WIDE, GAP, H = 50, 86, 6, 34
ICON, ICON_GAP, LANE_GAP = 26, 10, 30
ROW_LEFT, ROW_TOP = 150, 56
CARD_LEFT, CARD_SUBS_TOP, CARD_AUDIO_TOP = 40, 590, 740
LOOK_MAX = 3  # pills per lane: plugin.video.lumen sublang.LOOK_MAX
STRIKE = {NARROW: (12, 26), WIDE: (13, 60)}  # a missing language's line across its pill: left, width
STRIKE_TOP, STRIKE_H = 16, 2
RING, DIM = 0x47, 0x80  # how much of 255 an outline and the icon have in the picture
ACLASS = 'Window(Home).Property(lumen.src.aclass)'
PULSE = '<animation effect="fade" start="100" end="25" time="600" pulse="true" condition="%s">Conditional</animation>'


def widths(n, wide):
	return [WIDE if i == wide else NARROW for i in range(1, n + 1)]


def lefts(n, wide):
	"""Where each pill starts, from the first one."""
	return [sum(widths(n, wide)[:i]) + GAP * i for i in range(n)]


def lane(n, wide):
	return sum(widths(n, wide)) + GAP * (n - 1)


def lanes():
	"""Every lane a row can show: (pills, the wide one, a letter per pill)."""
	for n in range(1, LOOK_MAX + 1):
		for wide in range(n + 1):
			for states in list(itertools.product('yn', repeat=n)) + ['c' * n]:
				yield n, wide, ''.join(states)


# place -> (left, width): sourcelist.py place() gives them the same names
PLACES = {}
for _i in range(1, LOOK_MAX + 1):
	PLACES['%d' % _i] = (lefts(_i, 0)[-1], NARROW)
	if _i > 1:
		PLACES['%dm' % _i] = (lefts(_i, 1)[-1], NARROW)
	PLACES['%dw' % _i] = (lefts(_i, _i)[-1], WIDE)


def place(i, wide):
	return '%d%s' % (i, 'w' if i == wide else 'm' if 0 < wide < i else '')


def audio_left(subs):
	"""A row's audio lane: after the subtitle lane of that many pills, as wide as it can be (one wide pill)."""
	return ROW_LEFT + (ICON + ICON_GAP + lane(subs, 1) + LANE_GAP if subs else 0)


def row_lane(kind, left, more='', top=ROW_TOP, of='ListItem.Property(%s)', there='%s'):
	"""of: the property of that name; there: it isn't empty."""
	xml = f'''			<control type="group">
				<left>{left}</left>
				<top>{top}</top>
				<visible>{there % (of % ('p' + kind))}</visible>{more}
				{PULSE % (there % (of % (kind + '_busy')))}
				<control type="image"><width>{ICON + ICON_GAP + lane(LOOK_MAX, 1)}</width><height>{H}</height><aspectratio align="left">keep</aspectratio><texture colordiffuse="$PARAM[lane]">$INFO[{of % ('p' + kind)},lumen/pills/,.png]</texture></control>
'''
	code = lambda name: (f'				<control type="label"><left>{ICON + ICON_GAP + PLACES[name][0]}</left><width>{PLACES[name][1]}</width><height>{H}</height><align>center</align><aligny>center</aligny>'
		f'<font>L_SrcChip</font><textcolor>$PARAM[chiptext]</textcolor><label>$INFO[{of % (kind + name + "y")}]$INFO[{of % (kind + name + "n")},[COLOR $PARAM[ring]],[/COLOR]]</label></control>\n')
	for wide in range(LOOK_MAX + 1):  # only the places of the lane's kind are there: Kodi goes through each text of each card for every picture, empty ones too
		xml += f'				<control type="group"><visible>{there % (of % (kind + "v%d" % wide))}</visible>\n' + ''.join(code(place(i, wide)) for i in range(1, LOOK_MAX + 1)) + '				</control>\n'
	return xml + '			</control>\n'


def after(base):
	"""The audio lane's place, after the subtitles'. 0 ms: with 1 a row that gets its focused layout shows it over the subtitles for a frame."""
	return ''.join('\n				<animation effect="slide" end="%d,0" time="0" condition="String.IsEqual(%s,s%d)">Conditional</animation>' % (
		audio_left(subs) - base, ACLASS, subs) for subs in range(1, LOOK_MAX + 1))


def row():
	base = audio_left(0)
	slides = after(base)
	return row_lane('s', ROW_LEFT) + row_lane('a', base, slides)


def big():
	"""One at a time's, from 0,536: both lanes of the list's row."""
	of = 'Container(3100).ListItem.Property(%s)'
	return ''.join(row_lane(kind, 0, more, 536, of).replace('$PARAM[lane]', 'FFFFFFFF').replace('$PARAM[chiptext]', 'FF141416').replace('$PARAM[ring]', '47FFFFFF') for kind, more in (('s', ''), ('a', after(audio_left(0)))))


def pick():
	"""A pick's, whose words are the window's: $PARAM[of] is what their names begin with."""
	return row_lane('s', '$PARAM[left]', '', '$PARAM[top]', 'Window(Home).Property($PARAM[of].%s)', '!String.IsEmpty(%s)')


def card():
	"""The panel's lanes: one of each, so each pill can be a picture of its own, without the icon."""
	xml = ''
	for kind, top in (('s', CARD_SUBS_TOP), ('a', CARD_AUDIO_TOP)):
		busy = 'Container(3100).ListItem.Property(%s_busy)' % kind
		for name, (x, w) in PLACES.items():
			for on in (True, False):
				code = 'Container(3100).ListItem.Property(%s%s%s)' % (kind, name, 'y' if on else 'n')
				color = 'FFFFFFFF' if on else '59FFFFFF'
				pulse = '' if on else '\n				' + PULSE % (code + ' + ' + busy)
				strike = '' if on else (f'\n				<control type="image"><left>{STRIKE[w][0]}</left><top>{STRIKE_TOP}</top><width>{STRIKE[w][1]}</width><height>{STRIKE_H}</height>'
				                        f'<texture colordiffuse="{color}">lumen/white.png</texture><visible>!{busy}</visible></control>')
				xml += f'''			<control type="group">
				<left>{CARD_LEFT + x}</left>
				<top>{top}</top>
				<visible>{code}</visible>{pulse}
				<control type="image"><width>{w}</width><height>{H}</height><texture border="17" colordiffuse="{color}">lumen/{'disc34' if on else 'ring34'}.png</texture></control>
				<control type="label"><width>{w}</width><height>{H}</height><align>center</align><aligny>center</aligny><font>L_SrcChip</font><textcolor>{'FF141416' if on else color}</textcolor><label>$INFO[{code}]</label></control>{strike}
			</control>
'''
	return xml


def main():
	xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- Written by tools/build_srcpills.py: change that, not this. The source list's language pills (see the script). -->
<includes>
	<include name="L_SrcRowPills">
		<!-- a source list row's second line (L_SrcRow): subtitles, then audio; params lane: the pills' and icons' tint; chiptext: a
		     solid pill's text; ring: an outlined one's -->
		<definition>
{row()}		</definition>
	</include>
	<include name="L_SrcCardPills">
		<!-- the panel's (script-lumen-sources.xml): the focused row's pills over its subtitle and audio sections -->
		<definition>
{card()}		</definition>
	</include>
	<include name="L_SrcBigPills">
{big()}	</include>
	<include name="L_SrcPickPills">
		<definition>
{pick()}		</definition>
	</include>
</includes>
'''
	with open(OUT, 'w') as f:
		f.write(xml)
	print('ok', os.path.relpath(OUT), len(list(lanes())) * 2, 'lane pictures')


if __name__ == '__main__':
	main()
