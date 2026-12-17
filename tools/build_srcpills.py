#!/usr/bin/env python3
"""Writes skin.lumen/xml/Includes_LumenSrcPills.xml: the source list's language pills (plugin.video.lumen
lumen/sourcelist.py), a row's (L_SrcRowPills, on its second line) and the panel's (L_SrcCardPills).

A grouplist in a list row does not get the row's properties, so every pill has a fixed place for each layout the
window can be in, chosen by Window(Home) properties the list sets (SourceList._look_props):
  lumen.src.layout   the subtitle pills: n<count>w<the wide one, 0: none>, '' = none (LATAM needs a wider pill);
  lumen.src.alayout  the audio pills, likewise;
  lumen.src.aclass   s<subtitle pills>: where a row's audio pills start (after the widest subtitle lane of that count).
Row (or focused row) properties: ls<n> / as<n> = yes | no | forced | checking | '' (no pill), lc<n> / ac<n> = the code
found (LATAM, ESP, EN...); Window(Home) lumen.src.lc<n> / ac<n> = the language's own code, for the empty pills.
Solid: the file has it. Outline, struck: it hasn't (or only forced subtitles). Pulsing outline: being read.

Run after changing the geometry below: python3 tools/build_srcpills.py
"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skin.lumen', 'xml', 'Includes_LumenSrcPills.xml')
NARROW, WIDE, GAP, H = 50, 86, 6, 34
ICON, ICON_GAP, LANE_GAP = 26, 10, 30
ROW_LEFT, ROW_TOP = 150, 56
CARD_LEFT, CARD_SUBS_TOP, CARD_AUDIO_TOP = 40, 422, 630
LAYOUTS = [(n, w) for n in (1, 2, 3) for w in range(n + 1)]
HOME = 'Window(Home).Property(lumen.src.%s)'


def widths(n, w):
	return [WIDE if i + 1 == w else NARROW for i in range(n)]


def lane(n, w):
	return sum(widths(n, w)) + GAP * (n - 1)


def audio_left(subs):
	"""A row's audio lane: after the subtitle lane of that many pills, as wide as it can be (one wide pill)."""
	return ROW_LEFT + (ICON + ICON_GAP + lane(subs, 1) + LANE_GAP if subs else 0)


def pill(src, kind, i, left, top, w, cond, chip, chiptext, ring):
	st, code = ('ls', 'lc') if kind == 's' else ('as', 'ac')
	prop = '%s.Property(%s%d)' % (src, st, i)
	strike = (12, 26) if w == NARROW else (13, 60)
	return f'''			<control type="group">
				<left>{left}</left>
				<top>{top}</top>
				<visible>{cond} + !String.IsEmpty({prop})</visible>
				<control type="group">
					<visible>String.IsEqual({prop},yes)</visible>
					<control type="image"><width>{w}</width><height>{H}</height><texture border="17" colordiffuse="{chip}">lumen/disc34.png</texture></control>
					<control type="label"><width>{w}</width><height>{H}</height><align>center</align><aligny>center</aligny><font>L_SrcChip</font><textcolor>{chiptext}</textcolor><label>$INFO[{src}.Property({code}{i})]</label></control>
				</control>
				<control type="group">
					<visible>!String.IsEqual({prop},yes)</visible>
					<animation effect="fade" start="100" end="25" time="600" pulse="true" condition="String.IsEqual({prop},checking)">Conditional</animation>
					<control type="image"><width>{w}</width><height>{H}</height><texture border="17" colordiffuse="{ring}">lumen/ring34.png</texture></control>
					<control type="label"><width>{w}</width><height>{H}</height><align>center</align><aligny>center</aligny><font>L_SrcChip</font><textcolor>{ring}</textcolor><label>$INFO[{HOME % (code + str(i))}]</label></control>
					<control type="image"><left>{strike[0]}</left><top>16</top><width>{strike[1]}</width><height>2</height><texture colordiffuse="{ring}">lumen/white.png</texture><visible>!String.IsEqual({prop},checking)</visible></control>
				</control>
			</control>
'''


def lane_pills(src, kind, left, top, cond, colors):
	out = ''
	layout = 'layout' if kind == 's' else 'alayout'
	for n, w in LAYOUTS:
		x = left
		for i, width in enumerate(widths(n, w)):
			out += pill(src, kind, i + 1, x, top, width, '%s + String.IsEqual(%s,n%dw%d)' % (cond, HOME % layout, n, w), *colors)
			x += width + GAP
	return out


def icon(texture, left, top, cond, color):
	return f'''			<control type="image">
				<left>{left}</left>
				<top>{top + (H - ICON) // 2}</top>
				<width>{ICON}</width>
				<height>{ICON}</height>
				<texture colordiffuse="{color}">{texture}</texture>
				<visible>{cond}</visible>
			</control>
'''


def row():
	colors = ('$PARAM[chip]', '$PARAM[chiptext]', '$PARAM[ring]')
	out = '			<!-- subtitles: an icon, then a pill per language -->\n'
	out += icon('lumen/src_subs.png', ROW_LEFT, ROW_TOP, '!String.IsEmpty(%s) + !String.IsEmpty(ListItem.Property(ls1))' % (HOME % 'layout'), '$PARAM[dim]')
	out += lane_pills('ListItem', 's', ROW_LEFT + ICON + ICON_GAP, ROW_TOP, 'true', colors)
	for subs in range(4):
		cls = 'String.IsEqual(%s,s%d)' % (HOME % 'aclass', subs)
		out += '			<!-- audio, after %d subtitle pill(s) -->\n' % subs
		out += icon('lumen/src_audio.png', audio_left(subs), ROW_TOP, '%s + !String.IsEmpty(%s) + !String.IsEmpty(ListItem.Property(as1))' % (cls, HOME % 'alayout'), '$PARAM[dim]')
		out += lane_pills('ListItem', 'a', audio_left(subs) + ICON + ICON_GAP, ROW_TOP, cls, colors)
	return out.replace('true + ', '')


def card():
	colors = ('FFFFFFFF', 'FF141416', '59FFFFFF')
	src = 'Container(3100).ListItem'
	return (lane_pills(src, 's', CARD_LEFT, CARD_SUBS_TOP, 'true', colors) +
	        lane_pills(src, 'a', CARD_LEFT, CARD_AUDIO_TOP, 'true', colors)).replace('true + ', '')


def main():
	xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- Written by tools/build_srcpills.py: change that, not this. The source list's language pills (see the script). -->
<includes>
	<include name="L_SrcRowPills">
		<!-- a source list row's second line (L_SrcRow); params chip, chiptext, ring, dim: the row's colours -->
		<definition>
{row()}		</definition>
	</include>
	<include name="L_SrcCardPills">
		<!-- the panel's (script-lumen-sources.xml): the focused row's pills over its subtitle and audio sections -->
		<definition>
{card()}		</definition>
	</include>
</includes>
'''
	with open(OUT, 'w') as f:
		f.write(xml)
	print('ok', os.path.relpath(OUT), xml.count('<control type="group">\n'), 'pills')


if __name__ == '__main__':
	main()
