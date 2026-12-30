#!/usr/bin/env python3
"""Generates Lumen's source list (plugin.video.lumen lumen/sourcelist.py), opened by POV in place of its own results window, in its four looks, a window each:

  script-lumen-sources.xml           List: rows, and a panel with the title's picture and all that is known of the row's source
  script-lumen-sources-unfold.xml    Unfold: one line for each source, over the whole width; the selected one opens and has its buttons inside
  script-lumen-sources-shelves.xml   Shelves: a row of cards for each quality; the selected card opens
  script-lumen-sources-one.xml       One at a time: the selected source written large over the picture, all of them in a narrow list beside it

and Includes_LumenSources.xml, how a shelf's card opens. Lumen settings > Playback > Sources > Source list chooses one (skin string lumen_src_look). In each of them the picks
come first unless they are off (lumen_src_picks_off): up to four suggestions as cards, and a button that leads to the list; Back goes back to them.

Run: python3 tools/build_sources.py, then build_all_lights.py. The pills are build_srcpills.py's, the pictures make_textures.py's, the drawings of the looks in the settings
setting_art.py's source_looks().

The window's properties, set by sourcelist.py:
  src.stage: picks, or empty: the list; Home's lumen.src.picks: which set of cards it loads (PICK_SETS); src.pick: the open pick, from 1; src.picks: how many there are; src.wait: until its rows are there
  src.fanart / show / title / se (the header's line) / meta / mode; src.primary (Play, or Download); src.dl_mode; src.all (the button under the picks); src.inside (over Unfold's pills: whose they are)
  src.chip.<id>: a chip's label, none: hidden; src.filter: the chosen chip's id; src.cached_only, src.has_uncached; src.empty
  Home's lumen.src.p<n>.…: a pick (picks()); lumen.src.sh<n>.q / n: a shelf's quality and how many are on it
  while Play tries sources: src.start (set), src.start.head / src / note / count
A row's: tile_q, tile_sub, hdr, kind, sound, size, codec, need (the Mbps), found, group, status, on (whose status it is), what, line, fname, section; the pills (build_srcpills.py), or un,
what is said in their place; marks (the narrow list's two icons); cached, off (not cached); the panel's lower part: in_one (nothing to look inside: in_head, in_text) or in_two, with
s_off | s_reading | s_done for the subtitles (s_head, s_text) and a_ the same for the audio. What decides whether something shows is a property that is there or not: comparing one with
a text is slow, and Kodi asks on every frame. Each look gets only what it shows (sourcelist.py LOOKS).
It is over the curtain (Includes_LumenCurtain.xml), which has the picture and says what is being opened. Its parts come from the right, one after the other, and leave to the left when a
source is opened, to the right on Back (L_SrcComes, L_SrcGoes).
Ids: 3001-3005 quality chips, 3006 cached only, 3100 list (3110, 3120, 3130, 3140: the shelves), 3201 Play (or Download; Unfold's other one is 3204), 3202 Download, 3203 More, 3301-3304 the picks, or 3311-3314
when there are four, 3390 to the list."""
import os
import re
from xml.sax.saxutils import escape

import build_row_styles as styles  # which has the pages with plain numbers first (fit_screens.plain_pages)
from build_row_styles import KEEPS_ON, LITE, P, anim, box, group, image, use, vis, words

XML = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skin.lumen', 'xml')
STRINGS = {}
for _id, _text in re.findall(r'msgctxt "#(\d+)"\nmsgid "([^"]*)"', open(os.path.join(XML, '..', 'language', 'resource.language.en_gb', 'strings.po'), encoding='utf-8').read()):
	STRINGS.setdefault(_text, _id)
LOOKS = {'list': '', 'unfold': '-unfold', 'shelves': '-shelves', 'one': '-one'}
NOT_LITE = '!' + LITE
WHITE, INK, LIT = 'FFFFFFFF', 'FF141418', 'lumen_focus'
OUT = ' tween="cubic" easing="out"'
PICKS = 'String.IsEqual(Window.Property(src.stage),picks)'
LEAVES = '$EXP[L_Curtain] + $EXP[L_CurtainOpens]'
EMPTY = 'String.IsEqual(Window.Property(src.empty),1)'
SHELVES = 3110, 3120, 3130, 3140
CHIPS = 3001, 3002, 3003, 3004, 3005
HOMES = re.compile(r'Window\.Property\(src\.((?:p\d|sh\d)\.)')  # a pick's and a shelf's are Home's: many at once (sourcelist.py _tell)
WIN = 'Window.Property(src.%s)'


def loc(text):
	return '$LOCALIZE[%s]' % STRINGS[text]


def said(name):
	return '$INFO[%s]' % (WIN % name)


def of(id, name):
	return 'Container(%s).ListItem.Property(%s)' % (id, name)


def E(tag, text, **attrs):
	return '<%s%s>%s</%s>' % (tag, ''.join(' %s="%s"' % (k, escape(str(v), {'"': '&quot;'})) for k, v in attrs.items()), escape(str(text)), tag)


def label(x, y, w, h, font, text, colour=WHITE, when=None, align='left', aligny='center', more='', still=True):
	"""A line of text; still: it doesn't scroll when it is too long."""
	return words(x, y, w, h, font, text, colour, align, aligny, when, ('<scroll>false</scroll>' if still else '') + more)


def moves(when, effect, start, end, time=220, delay=0, back=None, center='auto'):
	"""A change that goes there while `when` holds, and back; at once in Lite."""
	return ''.join(use('L_SrcMove', lite, on=when, effect=effect, start=start, end=end, time=there, back=again, delay=late, center=center)
		for lite, there, again, late in ((NOT_LITE, time, back or time, delay), (LITE, 0, 0, 0)))


def comes(late):
	return use('L_SrcComes', NOT_LITE, late=late, whole=340 + late)


# --- What all of them have ------------------------------------------------------------------------------------------------


def backdrop(look):
	"""Behind the list the title's picture, dark: the curtain's own, or one just like it. Behind the picks and One at a time, whose texts are few and large, it is bright; that
	one is there for the curtain too, which has the dark one under it, and gives way to it as a source is opened."""
	picture = lambda mask: (image(0, 0, 1920, 1080, 'lumen/white.png', 'FF0A0A0C') +
		use('L_BackdropPicture', art=said('fanart'), left=0, top=0, width=1920, height=1080, mask=mask))
	around = lambda inside, *more: group('<include condition="%s">L_SrcBackdropMoves</include>' % NOT_LITE, *more, inside, when='![%s + %s]' % (LITE, LEAVES))
	seen = '<animation effect="fade" start="0" end="100" time="300" condition="%s">Visible</animation><animation effect="fade" start="100" end="0" time="300" condition="%s">Hidden</animation>' % (NOT_LITE, NOT_LITE)
	dark = group(use('L_DimBackdrop', art=said('fanart')), when='!$EXP[L_Curtain]')
	return dark + (around(picture('bd_one.png')) if look == 'one' else '') + group(seen, around(picture('bd_picks.png')), when=PICKS)


def header(wide):
	"""One line: the show (dim), the episode, "Season 4, Episode 3" (dim); a movie: its title, its year. Under it the counts."""
	word = lambda font, colour, text, when: '<control type="label"><width>auto</width><height>70</height><aligny>center</aligny><font>%s</font><textcolor>%s</textcolor><label>%s</label>%s</control>' % (font, colour, text, vis(when))
	show, se = '!String.IsEmpty(%s)' % (WIN % 'show'), '!String.IsEmpty(%s)' % (WIN % 'se')
	return group(comes(0),
		'<control type="grouplist">%s<orientation>horizontal</orientation><itemgap>18</itemgap><usecontrolcoords>false</usecontrolcoords>' % box(110, 46, 1400, 70),
		word('L_Search', '8CFFFFFF', said('show'), show), word('L_Header', '4DFFFFFF', '·', show), word('L_PageTitle', WHITE, said('title'), None),
		word('L_Header', '4DFFFFFF', '·', se), word('L_Header', '8CFFFFFF', said('se'), se), '</control>',
		label(110, 124, wide, 40, 'L_Meta', '%s$INFO[%s,   ·   [COLOR E6FFFFFF],[/COLOR]]' % (said('meta'), WIN % 'mode'), '99FFFFFF'),
		label(1510, 66, 300, 40, 'L_Clock', '$INFO[System.Time]', 'BFFFFFFF', align='right'))


def chip(id, inset, font, cached=None, when=None):
	# All and Cached only are on as the window opens, so their plain look is the one for on, and the other one for off. The other way round Kodi draws them, once off, as narrow as
	# their pictures' round ends: a togglebutton's plain pictures get the width of the text only if they are shown first
	on = cached or id == CHIPS[0]
	text = ['%s  %s' % (dot, loc(cached)) for dot in '●○'] if cached else [said('chip.%d' % id)] * 2
	chosen = 'String.IsEqual(%s,%s)' % (WIN % ('cached_only' if cached else 'filter'), 1 if cached else id)
	look = lambda tag, colour: E(tag, 'lumen/pill52.png', border=26, colordiffuse=colour)
	return ('<control type="togglebutton" id="%d"><width>auto</width><height>52</height><font>%s</font><textcolor>D9FFFFFF</textcolor><focusedcolor>FF141416</focusedcolor><textoffsetx>%d</textoffsetx><aligny>center</aligny>' % (id, font, inset) +
		E('label', text[0]) + E('altlabel', text[1]) + look('texturefocus', LIT) + look('texturenofocus', '38FFFFFF' if on else '14FFFFFF') + look('alttexturefocus', LIT) + look('alttexturenofocus', '14FFFFFF' if on else '38FFFFFF') +
		E('usealttexture', '!' + chosen if on else chosen) + vis('String.IsEqual(%s,1)' % (WIN % 'has_uncached') if cached else '!String.IsEmpty(%s)' % (WIN % ('chip.%d' % id))) + '</control>')


def chips(x, y, w, down, right='noop', inset=24, gap=14, font='L_Card', only_cached=False, align='left', cached='Cached only'):
	return group(comes(40), '<control type="grouplist" id="3000">%s<orientation>horizontal</orientation><align>%s</align><itemgap>%d</itemgap>%s%s' % (
		box(x, y, w, 52), align, gap, down, E('onright', right)), *([] if only_cached else [chip(id, inset, font) for id in CHIPS]), chip(3006, inset, font, cached), '</control>')


def button(id, text, first=False, when=None):
	"""first: Play, light without the focus too."""
	grows = '<animation effect="zoom" start="%d" end="%d" center="auto" time="120" condition="%s">%s</animation>'
	return ('<control type="button" id="%d"><width>auto</width><height>64</height><font>L_MenuFocus</font><textcolor>%s</textcolor><focusedcolor>FF141416</focusedcolor><textoffsetx>30</textoffsetx><aligny>center</aligny>' % (id, 'FF141416' if first else WHITE) +
		E('texturefocus', 'lumen/pill.png', border=32, colordiffuse=LIT) + E('texturenofocus', 'lumen/pill.png', border=32, colordiffuse='E6FFFFFF' if first else '1FFFFFFF') +
		(grows % (100, 104, NOT_LITE, 'Focus') + grows % (104, 100, NOT_LITE, 'Unfocus') if first else '') + E('label', text) + vis(when) + '</control>')


HAS_DOWNLOAD = '!String.IsEqual(%s,1) + !String.IsEmpty(Window(Home).Property(lumen.dl.enabled))' % (WIN % 'dl_mode')


def buttons(x, y, w, *ways):
	return ('<control type="grouplist" id="3200">%s<orientation>horizontal</orientation><itemgap>14</itemgap>' % box(x, y, w, 64) + ''.join(ways) +
		button(3201, said('primary'), True) + button(3202, loc('Download'), when=HAS_DOWNLOAD) + button(3203, loc('More')) + '</control>')


def opening():
	"""Play trying sources (sourcelist.start, lumen/fallback.py), without the curtain: what is being tried, and why the last one failed."""
	return group('<animation effect="fade" time="200" condition="%s">VisibleChange</animation>' % NOT_LITE, image(0, 0, 1920, 1080, 'lumen/white.png', 'C80A0A0C'),
		group(image(-40, -36, 880, 392, 'lumen/shadow_landscape.png', 'CCFFFFFF', border=56), image(0, 0, 800, 312, 'lumen/card22.png', 'FF1C1C21', border=22),
			label(44, 38, 712, 50, 'L_Header', said('start.head'), more='<animation effect="fade" start="100" end="55" time="700" pulse="true" condition="true">Conditional</animation>'),
			label(44, 98, 712, 36, 'L_SrcL1', said('start.src'), 'E6FFFFFF'), words(44, 146, 712, 80, 'L_Small', said('start.note'), 'A6FFFFFF', aligny='top', lines=True),
			label(44, 244, 712, 30, 'L_Small', '$INFO[%s,,   ·   ]$LOCALIZE[31983]' % (WIN % 'start.count'), '73FFFFFF'), x=560, y=380),
		when='!String.IsEmpty(%s) + !$EXP[L_Curtain]' % (WIN % 'start'))


# --- A list's rows ---------------------------------------------------------------------------------------------------------


COLOURS = {'white': dict(text=WHITE, dim='80FFFFFF', soft='99FFFFFF', lane=WHITE, chiptext='FF141416', ring='47FFFFFF'),
	'ink': dict(text='FF141416', dim='8C141416', soft='99141416', lane='FF08080A', chiptext=WHITE, ring='59141416')}


class Rows:
	"""The rows of list 3100 of a look, whose light glides under them (L_RowLight). also: other controls that belong to the row with the light: it stays while they have the focus."""

	def __init__(self, look, also=()):
		self.key = 'lumen.on.script-lumen-sources%s.3100' % LOOKS[look]
		here = ' | '.join('Control.HasFocus(%d)' % id for id in (3100, *also))
		self.has = '[%s]' % here
		# asked in the window on top: with a menu open over the list it isn't there, and what it wrote as the focus came to it counts (build_dialogs.py had_focus)
		self.on = '[%s | [!Control.IsVisible(3100) + !String.IsEmpty(Window(Home).Property(%s))]]' % (here, self.key)

	def remembers(self):
		"""Kodi does these only at the end of an animation of theirs."""
		still = '<animation effect="fade" start="100" end="100" time="0" reversible="false">%s</animation>'
		return still % 'Focus' + still % 'Unfocus' + '<onfocus>SetProperty(%s,1,home)</onfocus><onunfocus>ClearProperty(%s,home)</onunfocus>' % (self.key, self.key)

	def light(self, x, y, w, h, by, border, texture):
		return (use('L_ListClocks', NOT_LITE, of=3100) + use('L_RowLight', NOT_LITE, of=3100, left=x, top=y, w=w, h=h, at='Position', by='0,%d' % by, first='false', texture=texture, colour=LIT, border=border,
			shown=self.has + ' + Integer.IsGreater(Container(3100).NumAllItems,0)'))

	def selected(self, cells, plate, unlit, lit='', w=0, h=0, border=22):
		"""The selected row over the light. As it is without the focus: its plate only comes back as the light leaves, its texts are under the dark ones while those fade in
		(build_dialogs.py: blend)."""
		return (group(use('L_InkUnder', of=3100), plate, cells('white')) +
			group(use('L_InkOver', of=3100),
				group(use('L_RowLit', LITE, left=0, top=0, w=w, h=h, texture='lumen/card%d.png' % border, colour=LIT, border=border, on=self.on), lit, cells('ink'), when=self.on),
				group(unlit, cells('white'), when='!' + self.on)))

	def list(self, x, y, w, h, *body):
		return '<control type="list" id="3100">%s%s<orientation>vertical</orientation><pagecontrol>60</pagecontrol><scrolltime tween="cubic" easing="out">220</scrolltime>%s</control>' % (self.remembers(), box(x, y, w, h), ''.join(body))


def pills(x, y, c, extra=''):
	"""A row's pills at x, y, and what is said in their place."""
	return (group(use('L_SrcRowPills', lane=c['lane'], chiptext=c['chiptext'], ring=c['ring']), x=x - 150, y=y - 56) + label(x, y, 420, 34, 'L_Small', '$INFO[ListItem.Property(un)]', c['dim']) + extra)


NOTHING = label(110, 294, 1070, 100, 'L_Plot', '$LOCALIZE[31838]', '99FFFFFF', EMPTY, aligny='top')
UP = E('onup', 3000)


# --- List ------------------------------------------------------------------------------------------------------------------


def list_cells(name):
	"""A source's texts and marks, over its card with the quality tile (lumen/card_src.png). First line: the picture's format, then what else it is, and its size; second: the release
	name, or, once the file is read (or being read), the pills of the languages looked for inside; under the size, the release group. Kodi draws every row on every frame: each
	picture and text here counts some eight times, and a condition should be a yes or no (a property alone), not a comparison."""
	c = COLOURS[name]
	p = lambda what: '$INFO[ListItem.Property(%s)]' % what
	return (words(14, 18, 112, 36, 'L_SrcQ', p('tile_q'), c['text'], 'center', when=P % 'tile_sub') + words(14, 14, 112, 72, 'L_SrcQ', p('tile_q'), c['text'], 'center', when='!' + P % 'tile_sub') +
		words(16, 54, 108, 22, 'L_SrcTag', p('tile_sub'), c['dim'], 'center') +
		words(150, 16, 690, 38, 'L_SrcL1', '$INFO[ListItem.Label]$INFO[ListItem.Label2,   [COLOR %s],[/COLOR]]' % c['soft'], c['text']) +
		words(150, 56, 640, 28, 'L_SrcL2', p('l2'), c['dim'], when='!%s + !%s + !%s' % tuple(P % k for k in ('ps', 'pa', 'nochk'))) +
		# looking inside failed: where the pills would be, the subtitle icon and why
		group(image(0, 4, 26, 26, 'lumen/src_subs.png', c['dim']), words(36, 0, 604, 34, 'L_SrcL2', p('nochk'), c['dim']), x=150, y=56, when=P % 'nochk') +
		words(834, 16, 150, 38, 'L_SrcL1', p('size'), c['text'], 'right') + words(804, 56, 180, 28, 'L_SrcL2', p('prov'), c['dim'], 'right') +
		use('L_SrcRowPills', lane=c['lane'], chiptext=c['chiptext'], ring=c['ring']) + image(1000, 33, 34, 34, 'lumen/src_cached.png', c['text'], P % 'cached'))


def list_look():
	rows = Rows('list')
	card = image(0, 0, 1070, 100, 'lumen/card_src.png', border='128,0,22,0')
	tile = lambda colour: image(14, 14, 112, 72, 'lumen/card14.png', colour, border=14)
	selected = '<control type="group"><animation effect="zoom" start="100" end="101.5" center="535,50" time="140" tween="cubic" easing="out" reversible="false" condition="%s">Focus</animation>%s</control>' % (NOT_LITE, rows.selected(
		list_cells, card, image(0, 0, 1070, 100, 'lumen/card22.png', '2EFFFFFF', border=22) + tile('14FFFFFF'), tile('17000000'), 1070, 100))
	listed = group(comes(40),
		label(116, 252, 1060, 32, 'L_Small', '$INFO[%s]' % of(3100, 'section'), '73FFFFFF'),  # the section of the focused row
		use('L_ScrollBar', id=60, of=3100, left=1191, top=294, height=760),  # more sources than fit: a bar between the list and the panel
		rows.light(102, 289, 1086, 102, 110, 22, 'lumen/card22.png'),  # as large as the row is once it has grown
		rows.list(110, 290, 1070, 790, UP, E('ondown', 'noop'), E('onright', 3201), E('onleft', 'noop'),
			'<itemlayout height="110" width="1070">%s%s</itemlayout><focusedlayout height="110" width="1070">%s</focusedlayout>' % (card, list_cells('white'), selected)), NOTHING)
	return chips(110, 182, 1070, E('ondown', 3100), 3201) + listed + group(comes(80), group(panel(), x=1210, y=128, when='!' + EMPTY))


def panel():
	"""The focused source: the title's picture with its quality and size over it, what is known of it, what is inside the file, and the buttons."""
	p = lambda name: '$INFO[%s]' % of(3100, name)
	has = lambda name: of(3100, name)
	reading = lambda k: '<animation effect="fade" start="100" end="35" time="700" pulse="true" condition="%s">Conditional</animation>' % has(k + '_reading')
	fact = lambda n, name, what: label(40, 340 + n * 36, 146, 34, 'L_Card', name, '80FFFFFF') + label(190, 340 + n * 36, 420, 34, 'L_Card', p(what), 'F2FFFFFF')

	def inside(k, title, y):
		"""Its heading, which says what was found, the pills under it, and the other languages."""
		return (label(40, y, 560, 36, 'L_SrcHead', p(k + '_head'), WHITE, has(k + '_done'), still=False) + label(40, y, 560, 36, 'L_SrcHead', title, '99FFFFFF', has(k + '_off')) +
			label(40, y, 560, 36, 'L_SrcHead', p(k + '_head'), '99FFFFFF', has(k + '_reading'), more=reading(k)) +
			label(40, y + 42, 560, 50, 'L_Small', p(k + '_head'), '73FFFFFF', has(k + '_off'), aligny='top'))
	scrolled = lambda y, h, lines, text, var, when: use('L_PlotText', left=40, top=y, width=560, font='L_Small', color='A6FFFFFF', lines=lines, height=h, plot=p(text), scrolled='$VAR[%s]' % var, visible=has(when), rest='$EXP[L_RestSources]')
	return (image(0, 0, 640, 912, 'lumen/card30.png', 'FF14171D', border=30) +
		'<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/mask_still.png">%s</texture></control>' % (box(0, 0, 640, 344), said('fanart')) +
		label(38, 166, 420, 120, 'L_Initial', p('tile_q')) + label(400, 226, 200, 40, 'L_Header', p('size'), align='right') + label(40, 290, 560, 40, 'L_Header', p('what')) +
		fact(0, loc('Source'), 'source') + fact(1, loc('Sound'), 'sound') + fact(2, loc('Needs'), 'need') + fact(3, loc('Found by'), 'found') + fact(4, p('on'), 'status') +
		# nothing to look inside (not cached, checks off, unreadable): one block
		label(40, 542, 560, 36, 'L_SrcHead', p('in_head'), 'E6FFFFFF', has('in_one')) + scrolled(588, 103, 96, 'in_text', 'L_SrcTextScrolled', 'in_one') +
		inside('s', loc('Subtitles'), 542) + scrolled(636, 53, 48, 's_text', 'L_SrcSubsScrolled', 's_done') + inside('a', loc('Audio'), 692) + '<include>L_SrcCardPills</include>' +
		buttons(40, 812, 570, E('onleft', 3100), UP))


# --- Unfold ----------------------------------------------------------------------------------------------------------------


ROW, OPEN = 80, 272  # a line, and the open one


def unfold_cells(open=False):
	p = lambda what: '$INFO[ListItem.Property(%s)]' % what

	def cells(name):
		c = COLOURS[name]
		soft = {'white': 'B3FFFFFF', 'ink': 'B3141416'}[name]
		return (label(28, 20, 140, 40, 'L_Header', p('tile_q'), c['text']) + label(170, 20, 290, 40, 'L_SrcL1', p('hdr'), c['text']) + label(170, 20, 290, 40, 'L_Card', p('plain'), c['dim']) +
			label(470, 20, 300, 40, 'L_Card', p('kind'), soft) + label(780, 20, 320, 40, 'L_Card', p('sound'), soft) + label(1510, 20, 162, 40, 'L_SrcL1', p('size'), c['text'], align='right') +
			pills(1110, 23, c) + (group(detail(c), label(170, 80, 1474, 28, 'L_Small', p('fname'), c['dim']), label(170, 110, 1474, 36, 'L_Meta', p('line'), c['text'])) if open else ''))
	detail = lambda c: '<include condition="%s">L_SrcUnfoldText</include>' % NOT_LITE
	return cells


def unfold_look():
	"""The selected row opens in its place: those under it make room at once, and its texts go from where they were to where they are (L_SrcUnfolds), as the light goes there. The
	buttons are real ones over the list, in the open row's place; Play is lit while the list itself has the focus, as OK plays."""
	rows = Rows('unfold', (3202, 3203))
	dim = '<animation effect="fade" start="50" end="50" time="0" condition="ListItem.Property(off)">Conditional</animation>'
	line = image(28, 79, 1644, 1, 'lumen/white.png', '17FFFFFF')
	first = image(28, -1, 1644, 1, 'lumen/white.png', '40FFFFFF', P % 'starts')  # of its quality, or of those that aren't cached
	closed = group(dim, unfold_cells()('white')) + line + first
	opened = '<control type="group"><include condition="%s">L_SrcUnfolds</include>%s</control>' % (NOT_LITE, rows.selected(unfold_cells(True), '', '', '', 1700, 264, 26))
	marks = lambda *names: ''.join(E('onup' if up else 'ondown', what) for up in (True, False) for what in ('SetFocus(3100)', 'Action(%s)' % ('Up' if up else 'Down')))
	look = lambda colour: ''.join(E(tag, 'lumen/list_pill.png', border=32, colordiffuse=c) for tag, c in (('texturefocus', INK), ('texturenofocus', colour)))
	place = '<width>auto</width><height>64</height><font>L_MenuFocus</font><textoffsetx>32</textoffsetx><aligny>center</aligny>'
	inside = lambda id, text, *more: ('<control type="button" id="%d">%s<textcolor>%s</textcolor><focusedcolor>FFFFFFFF</focusedcolor>%s%s%s%s</control>' % (
		id, place, INK, look('1C141418'), rows.remembers(), E('label', text), ''.join(more)))
	# Play is no button to go to: OK on the row does it. Two, for its two looks. They have ids: Kodi looks for the next button to the left by going through them all
	buttons_on = 'Control.HasFocus(3202) | Control.HasFocus(3203)'
	play = ''.join('<control type="button" id="%d">%s%s<disabledcolor>%s</disabledcolor>%s%s<enable>false</enable>%s</control>' % (
		id, place, look(back), ink, E('textcolor', ink), E('label', said('primary')), vis(when)) for id, back, ink, when in ((3201, INK, WHITE, '!%s + !%s' % tuple(buttons_on.split(' | '))), (3204, '1C141418', INK, buttons_on)))
	line_of = ('<control type="grouplist" id="3200">%s<orientation>horizontal</orientation><itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords>' % box(170, 170, 1400, 64) + marks() + E('onleft', 3100) + E('onright', 'noop') + play +
		inside(3202, loc('Download'), vis(HAS_DOWNLOAD)) +
		inside(3203, loc('More')) + '</control>')
	parts = ['<animation effect="fade" start="0" end="100" delay="70" time="200" reversible="false" condition="%s + Integer.Is%s(Container(3100).CurrentItem)">Conditional</animation>' % (NOT_LITE, way) for way in ('Odd', 'Even')]
	heads = ''.join(label(110 + x, 250, w, 32, 'L_Small', text, '73FFFFFF') for x, w, text in (
		(28, 140, loc('Quality')), (170, 290, loc('Picture')), (470, 300, loc('Source')), (780, 320, loc('Sound')), (1110, 380, said('inside')))) + label(1610, 250, 172, 32, 'L_Small', loc('Size'), '73FFFFFF', align='right')
	return (chips(110, 176, 1300, E('ondown', 3100), font='L_Card') + group(comes(80), label(1410, 186, 400, 32, 'L_Small', '$INFO[%s]' % of(3100, 'section'), '99FFFFFF', align='right'), group(heads, when='!' + EMPTY),
		rows.light(110, 290, 1700, 264, ROW, 26, 'lumen/card26.png'),
		rows.list(110, 290, 1700, 790, UP, E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 3202, condition='Control.IsVisible(3202)'), E('onright', 3203),
			'<itemlayout height="%d" width="1700">%s</itemlayout><focusedlayout height="%d" width="1700" condition="%s">%s</focusedlayout><focusedlayout height="%d" width="1700" condition="!%s">%s</focusedlayout>' % (
				ROW, closed, OPEN, escape(rows.has), opened, ROW, escape(rows.has), closed)),
		use('L_ScrollBar', id=60, of=3100, left=1826, top=294, height=760),
		group(use('L_RowSteps', of=3100, at='Position', by='0,%d' % ROW, first='false', step='L_SnapStep'), group(*parts, line_of), x=110, y=290,
			when='%s + !%s + !Container(3100).ListItem.Property(full)' % (rows.has, EMPTY)), NOTHING))


# --- Shelves ---------------------------------------------------------------------------------------------------------------


CARD, WIDE, TALL, GAP = 300, 690, 256, 22
PITCH, SEEN, PEEK = 300, 880, 105  # from shelf to shelf, how much of them is seen, and how much of the last one over the one with the focus


def shelf_card():
	"""(a card, the selected one). It opens as the cards of Home's Unfold do (build_row_styles.py turn_includes)."""
	c, p = COLOURS['white'], lambda what: '$INFO[ListItem.Property(%s)]' % what
	plate = lambda w: image(20, 14, w, TALL, 'lumen/card26.png', 'FF1B1E25', border=26)
	texts = (label(46, 34, 250, 40, 'L_MenuFocus', p('main')) + label(46, 74, 250, 34, 'L_Card', p('kind'), '99FFFFFF') + label(46, 108, 250, 34, 'L_Card', p('sound'), '99FFFFFF') +
		label(46, 156, 250, 44, 'L_Search', p('size')) + pills(46, 212, c))
	fact = lambda n, name, what: label(338, 34 + n * 42, 142, 36, 'L_Card', name, '80FFFFFF') + label(482, 34 + n * 42, 212, 36, 'L_Card', p(what), 'F2FFFFFF')
	facts = fact(0, loc('Release'), 'group') + fact(1, loc('Codec'), 'codec') + fact(2, loc('Needs'), 'need') + fact(3, loc('Found by'), 'found') + fact(4, p('on'), 'status')
	dim = '<animation effect="fade" start="50" end="50" time="0" condition="ListItem.Property(off)">Conditional</animation>'
	nl = lambda name: use(name, NOT_LITE, id='$PARAM[id]')
	closed = plate(CARD) + group(dim, texts)
	opened = group(nl('L_Turns300'), plate(WIDE)) + nl('L_Shuts300') + group(nl('L_Rides300'), nl('L_Closed300'), texts, group(nl('L_SrcCardFacts'), facts))
	return closed, opened, plate


def shelves_look():
	closed, opened, _ = shelf_card()
	at = lambda *some: ' | '.join('Control.HasFocus(%d)' % id for id in some)
	out = []
	for n, id in enumerate(SHELVES):
		there = lambda k: '!String.IsEmpty(%s)' % (WIN % ('sh%d.q' % (k + 1)))
		on = 'Control.HasFocus(%d)' % id
		down = E('ondown', SHELVES[n + 1], condition=there(n + 1)) + E('ondown', 'noop', condition='!' + there(n + 1)) if n < 3 else E('ondown', 'noop')
		up = E('onup', SHELVES[n - 1]) if n else E('onup', 3006, condition='Control.IsVisible(3006)') + E('onup', 'noop')
		cards = lambda inside: inside.replace('$PARAM[id]', str(id))
		# as tall as the line of shelves, the last one's lower part at its top: so Kodi goes there with the shelf that gets the focus, on the way down and up
		out.append('<control type="group"><height>%d</height>%s' % (SEEN if n else SEEN - PEEK, vis(there(n))) + group((moves(at(*SHELVES[n + 1:]), 'fade', 100, 25) if n < 3 else '') + (moves(at(*SHELVES[:n]), 'fade', 100, 55) if n else ''),
			label(110, 24, 210, 70, 'L_OSDTitle', said('sh%d.q' % (n + 1))), label(112, 92, 210, 34, 'L_Card', said('sh%d.n' % (n + 1)), '8CFFFFFF'),
			'<control type="list" id="%d">%s%s<orientation>horizontal</orientation><scrolltime tween="cubic" easing="out">260</scrolltime>%s%s<onleft>noop</onleft><onright>noop</onright>' % (
				id, ''.join('<animation effect="fade" start="100" end="100" time="0" reversible="false">%s</animation>' % k for k in ('Focus', 'Unfocus')), box(310, 0, 1610, 290), up, down) +
			'<itemlayout width="%d" height="290">%s</itemlayout><focusedlayout width="%d" height="290" condition="%s">%s</focusedlayout><focusedlayout width="%d" height="290" condition="!%s">%s</focusedlayout></control>' % (
				CARD + GAP, closed, WIDE + GAP, on, cards(opened), CARD + GAP, on, closed),
			use('L_RowLight', NOT_LITE, of=id, left=322, top=6, w=706, h=272, at='Position', by='%d,0' % (CARD + GAP), first='false', texture='lumen/ring_landscape_src.png', colour=WHITE, border=40, shown=on),
			*([use('L_SrcShelfRing', LITE, id=id)]), y=15 if n == 0 else PEEK + 15) + '</control>')
	return (chips(1210, 122, 600, E('ondown', SHELVES[0]), only_cached=True, align='right') +
		group(comes(80), '<control type="grouplist">%s<orientation>vertical</orientation><itemgap>%d</itemgap>%s%s</control>' % (
			box(0, 200, 1920, SEEN), PITCH - SEEN, use('L_Scroll', time=220), ''.join(out)), NOTHING))


# --- One at a time ---------------------------------------------------------------------------------------------------------


def one_cells(name):
	c = COLOURS[name]
	p = lambda what: '$INFO[ListItem.Property(%s)]' % what
	busy = '<animation effect="fade" start="100" end="25" time="600" pulse="true" condition="ListItem.Property(marks_busy)">Conditional</animation>'
	return (label(24, 14, 100, 36, 'L_SrcQ', p('tile_q'), c['text']) + label(126, 14, 300, 36, 'L_SrcL1', p('main'), c['text']) + label(126, 48, 330, 30, 'L_SrcL2', p('kind'), c['soft']) +
		label(396, 14, 140, 36, 'L_SrcL1', p('size'), c['text'], align='right') +
		group(busy, '<control type="image">%s<aspectratio align="right">keep</aspectratio><texture colordiffuse="%s">$INFO[ListItem.Property(marks),lumen/pills/m_,.png]</texture></control>' % (box(456, 48, 80, 34), c['lane']), when=P % 'marks'))


def one_look():
	rows = Rows('one')
	p = lambda name: '$INFO[%s]' % of(3100, name)
	dim = '<animation effect="fade" start="50" end="50" time="0" condition="ListItem.Property(off)">Conditional</animation>'
	turn = ''.join('<animation type="Conditional" reversible="false" condition="%s + Integer.Is%s(Container(3100).CurrentItem)"><effect type="fade" start="0" end="100" time="220"%s /><effect type="slide" start="0,10" end="0,0" time="220"%s /></animation>' % (NOT_LITE, way, OUT, OUT) for way in ('Odd', 'Even'))
	fact = lambda x, w, name, what: label(x, 414, w, 30, 'L_Small', name, '8CFFFFFF') + label(x, 444, w, 42, 'L_Header', p(what))
	big = group(turn, label(-8, 0, 1080, 240, 'L_SrcBig', p('tile_q')), label(0, 254, 1080, 72, 'L_OSDTitle', p('hero')), label(0, 336, 1080, 40, 'L_Clock', p('what'), 'BFFFFFFF'),
		group(fact(0, 170, loc('Size'), 'size'), fact(190, 320, loc('Sound'), 'sound'), fact(530, 250, loc('Needs'), 'need'), fact(800, 280, p('on'), 'status'), when='!' + of(3100, 'full')),
		'<include>L_SrcBigPills</include>', label(0, 536, 1000, 34, 'L_Meta', p('un'), '99FFFFFF'), label(0, 588, 1080, 32, 'L_Small', p('fname'), '80FFFFFF'), x=110, y=210, when='!' + EMPTY)
	pane = group(chips(1250, 176, 570, E('ondown', 3100), inset=14, gap=8, font='L_Small', cached='Cached'),
		group(comes(80), rows.light(1250, 256, 560, 92, 96, 22, 'lumen/card22.png'),
			rows.list(1250, 256, 560, 824, UP, E('ondown', 'noop'), E('onleft', 3201), E('onright', 'noop'),
				'<itemlayout height="96" width="560">%s</itemlayout><focusedlayout height="96" width="560">%s</focusedlayout>' % (group(dim, one_cells('white')),
					rows.selected(one_cells, '', image(0, 0, 560, 92, 'lumen/card22.png', '24FFFFFF', border=22), '', 560, 92))),
			use('L_ScrollBar', id=60, of=3100, left=1826, top=260, height=790), group(label(0, 0, 560, 60, 'L_Meta', '$LOCALIZE[31838]', '99FFFFFF', EMPTY), x=1250, y=262)))
	return group(comes(40), big, group(buttons(110, 914, 1080, UP, E('onright', 3100), E('onleft', 'noop'), E('ondown', 'noop')), when='!' + EMPTY)) + pane


# --- The picks -------------------------------------------------------------------------------------------------------------


PICK, PICK_GAP, PICK_TALL = 700, 20, 400
PICK_SETS = {3: (3301, 3, 400), 4: (3311, 4, 313)}  # {name: the first one's id, how many, how wide one is}
LOADED = 'Window(Home).Property(lumen.src.picks)'  # which of them the window reads as it loads: 3, 4, or none, without picks. It is half of the window


def picks():
	"""Up to four cards; the one with the focus is open, the others make room. Two sets of them, as with four they are narrower. A plate is drawn in three parts, whose round ends keep
	their shape while it grows: the left end stays, the right one goes along, and what is between them is stretched."""
	return group(*['<include condition="%s">L_SrcPicks%d</include>' % (escape('String.IsEqual(%s,%d)' % (LOADED, n)), n) for n in PICK_SETS],
		'<control type="button" id="3390">%s<width>auto</width><height>52</height><font>L_Meta</font><textcolor>BFFFFFFF</textcolor><focusedcolor>FF141416</focusedcolor><textoffsetx>28</textoffsetx><aligny>center</aligny>%s%s%s%s%s<onleft>noop</onleft><onright>noop</onright><ondown>SendClick(3390)</ondown></control>' % (
			'<left>110</left><top>998</top>', E('texturefocus', 'lumen/pill52.png', border=26, colordiffuse=LIT), E('texturenofocus', 'lumen/pill52.png', border=26, colordiffuse='14FFFFFF'), E('label', said('all')),
			''.join(E('onup', base + n - 1, condition='String.IsEqual(%s,%d) + %sString.IsEqual(%s,4)' % (WIN % 'pick', n, no, WIN % 'picks')) for base, no in ((3301, '!'), (3311, '')) for n in range(1, 5 if base == 3311 else 4)), ''))


def picks_of(base, most, w):
	by, out = PICK - w, []
	is_open = lambda n: 'String.IsEqual(%s,%d)' % (WIN % 'pick', n)
	for n in range(1, most + 1):
		id, q = base + n - 1, 'p%d.' % n
		focus = 'Control.HasFocus(%d)' % id
		end = 40
		middle = w - 2 * end
		# the middle goes 1 under both ends: where a canvas isn't drawn at 1920x1080 they don't meet on a whole pixel, and a line would show
		under = middle + 2
		plate = lambda colour: (image(end - 1, 0, under, PICK_TALL, 'lumen/white.png', colour, more=moves(is_open(n), 'zoom', '100,100', '%.4f,100' % (100 * (under + by) / under), center='%d,0' % (end - 1))) +
			image(0, 0, end, PICK_TALL, 'lumen/card30_l.png', colour, border='30,30,0,30') +
			group(moves(is_open(n), 'slide', '0,0', '%d,0' % by), image(w - end, 0, end, PICK_TALL, 'lumen/card30_r.png', colour, border='0,30,30,30')))

		def texts(name):
			c = COLOURS[name]
			fact = lambda name_, what, when_=None: group(label(0, 0, 112, 34, 'L_Card', name_, c['dim']), label(112, 0, 238, 34, 'L_Card', said(q + what), c['text']), when=when_).replace('<control type="group">', '<control type="group"><height>36</height>', 1)
			why = ''.join('<control type="label"><width>350</width><height>%d</height><font>L_Meta</font><textcolor>%s</textcolor><aligny>top</aligny><label>%s</label>%s</control>' % (
				k * 34 + 14, c['text'], said(q + 'why%d' % k), vis('!String.IsEmpty(%s)' % (WIN % (q + 'why%d' % k)))) for k in (1, 2, 3))
			ticks = ''.join('<control type="group"><height>38</height>%s%s%s</control>' % (vis('!String.IsEmpty(%s)' % (WIN % (q + 't%d' % k))), image(-3, 6, 28, 28, 'lumen/tick.png', c['text']), label(34, 0, 316, 38, 'L_SrcL1', said(q + 't%d' % k), c['text'])) for k in range(1, 6))
			more = ('<control type="grouplist">%s<orientation>vertical</orientation><itemgap>0</itemgap>%s%s<control type="group"><height>16</height></control>%s</control>' % (
				box(322, 30, 350, 356), why, ticks, fact(loc('Sound'), 'sound') + fact(loc('Release'), 'group', '!String.IsEmpty(%s)' % (WIN % (q + 'group'))) + fact(loc('Needs'), 'need')))
			return (label(32, 26, w - 60, 32, 'L_OSDTime', said(q + 'title'), c['soft']) + label(30, 72, 290, 96, 'L_SrcPick', said(q + 'q'), c['text']) + label(32, 176, w - 48, 38, 'L_SrcL1', said(q + 'main'), c['text']) +
				label(32, 214, w - 48, 34, 'L_Card', said(q + 'kind'), c['soft']) + label(32, 276, w - 60, 38, 'L_MenuFocus', said(q + 'size'), c['text']) +
				use('L_SrcPickPills', of='lumen.src.' + q[:-1], left=32, top=334, lane=c['lane'], chiptext=c['chiptext'], ring=c['ring']) + label(32, 334, w - 60, 34, 'L_Small', said(q + 'un'), c['dim']) +
				group(moves(is_open(n), 'fade', 0, 100, 200, delay=80, back=120), more))
		badge = group(moves(is_open(n), 'fade', 100, 0, 120), group(image(w - 82, 24, 58, 36, 'lumen/pill52.png', '26FFFFFF', border=18), label(w - 82, 24, 58, 36, 'L_SrcQ', said(q + 'more'), align='center'), when='!String.IsEmpty(%s)' % (WIN % (q + 'more'))))
		left = E('onleft', id - 1) if n > 1 else E('onleft', 'noop')
		there = '!String.IsEmpty(%s)' % (WIN % ('p%d.title' % (n + 1)))
		right = E('onright', id + 1, condition=there) + E('onright', 'noop', condition='![%s]' % there) if n < most else E('onright', 'noop')
		still = ''.join('<animation effect="fade" start="100" end="100" time="0" reversible="false">%s</animation>' % k for k in ('Focus', 'Unfocus'))
		out.append('<control type="group">%s%s%s%s</control>' % (box(110 + (n - 1) * (w + PICK_GAP), 566, PICK, PICK_TALL), use('L_Tapped', id=id),
			moves(' | '.join(is_open(k) for k in range(1, n)), 'slide', '0,0', '%d,0' % by) if n > 1 else '', ''.join((
				vis('!String.IsEmpty(%s)' % (WIN % (q + 'title'))), plate('FF16191F'), group(moves(focus, 'fade', 100, 0), texts('white')), group(moves(focus, 'fade', 0, 100), plate(LIT), texts('ink')), badge,
				'<control type="button" id="%d">%s%s<texturefocus /><texturenofocus /><label />%s%s%s<onup>noop</onup><ondown>3390</ondown><onfocus>SetProperty(src.pick,%d)</onfocus></control>' % (
					id, still, box(0, 0, w, PICK_TALL), use('L_Tap', id=id), left, right, n)))))
	return group(*out)


# --- The files -------------------------------------------------------------------------------------------------------------


def pretty(text):
	"""A tag to a line, and what holds only a text in one."""
	out, depth = [], 0
	for m in re.finditer(r'<!--.*?-->|<([\w.]+)([^>]*?)(/?)>(?:([^<]*)</\1>)?|</([\w.]+)>', text, re.S):
		if m.group(5):
			depth -= 1
		out.append('\t' * depth + m.group(0))
		if m.group(1) and not m.group(3) and m.group(4) is None:
			depth += 1
	assert depth == 0, depth
	return HOMES.sub(r'Window(Home).Property(lumen.src.\1', '\n'.join(out)) + '\n'


HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Generated by tools/build_sources.py: %s -->\n'
ABOUT = {'list': 'the source list', 'unfold': 'the source list, Unfold', 'shelves': 'the source list, Shelves', 'one': 'the source list, One at a time'}


def window(look):
	body = {'list': list_look, 'unfold': unfold_look, 'shelves': shelves_look, 'one': one_look}[look]()
	turns = lambda *effects: ''.join('<animation effect="%s" start="%s" end="%s" time="%d" condition="%s">%s</animation>' % (*e[:4], NOT_LITE, e[4]) for e in effects)
	return ('<window><defaultcontrol always="true">%d</defaultcontrol>' % (SHELVES[0] if look == 'shelves' else 3100) + use('L_WinFade', open=220, close=100) + '<controls>' + backdrop(look) +
		group('<include condition="%s">L_SrcGoes</include>' % NOT_LITE, header(1070 if look != 'unfold' else 1400),
			group(turns(('fade', 0, 100, 240, 'Visible'), ('slide', '0,16', '0,0', 240, 'Visible'), ('fade', 100, 0, 90, 'Hidden')), body, when='!' + PICKS),
			group(turns(('fade', 0, 100, 240, 'Visible'), ('slide', '0,-16', '0,0', 240, 'Visible'), ('fade', 100, 0, 90, 'Hidden')), group(comes(40), '<include condition="!String.IsEmpty(%s)">L_SrcPicks</include>' % LOADED), when=PICKS)) + opening() + '</controls></window>')


def includes():
	on = 'Control.HasFocus($PARAM[id])'
	step = '%s + [Container($PARAM[id]).OnNext | Container($PARAM[id]).OnPrevious]' % on
	_, _, plate = shelf_card()
	# the second plate, for the card that closes, only on that one: the list changes its layouts as it gets the focus, and in a new layout Kodi doesn't do what a Focus animation says
	turned = styles.turn_includes(CARD, WIDE, group(plate(WIDE), when='!Integer.IsEqual(ListItem.CurrentItem,Container($PARAM[id]).CurrentItem)'))
	closed = '<include name="L_Closed300"><definition>%s</definition></include>' % group('<animation effect="fade" start="100" end="0" delay="40" time="180" condition="%s">Focus</animation>' % step,
		anim('Unfocus', 'fade', 0, 100, 160, step, ' delay="60"'), group(anim('Focus', 'fade', 0, 0, 1, '![%s]' % step), plate(CARD)), when=on)
	row = 'Control.HasFocus(3100)'
	move = lambda start, end, time, when, delay='': '<animation effect="$PARAM[effect]" start="$PARAM[%s]" end="$PARAM[%s]" time="$PARAM[%s]"%s center="$PARAM[center]"%s reversible="false" condition="%s">Conditional</animation>' % (start, end, time, delay, OUT, when)
	return ('<includes><include name="L_SrcMove"><definition>%s%s</definition></include>' % (move('start', 'end', 'time', '$PARAM[on]', ' delay="$PARAM[delay]"'), move('end', 'start', 'back', '![$PARAM[on]]')) +
		'<include name="L_SrcBackdropMoves"><animation type="Conditional" condition="!String.IsEmpty(%s)"><effect type="fade" start="100" end="0" time="340" /></animation>' % (WIN % 'wait') +
		'<animation effect="fade" start="100" end="0" time="220" condition="%s">Conditional</animation></include>' % LEAVES +
		# Unfold: the texts of a row come from where the row was: 192 lower on the way down, and the row that closes on the way up from as much higher
		'<include name="L_SrcUnfolds">%s%s%s</include>' % (KEEPS_ON, anim('Focus', 'slide', '0,%d' % (OPEN - ROW), '0,0', 180, row + ' + Container(3100).OnNext', OUT), anim('Unfocus', 'slide', '0,-%d' % (OPEN - ROW), '0,0', 180, row + ' + Container(3100).OnPrevious', OUT)) +
		'<include name="L_SrcUnfoldText">%s%s</include>' % (anim('Focus', 'fade', 0, 100, 200, None, ' delay="70"'), anim('Unfocus', 'fade', 100, 0, 100)) +
		'<include name="L_SrcCardFacts"><definition>%s%s</definition></include>' % (anim('Focus', 'fade', 0, 100, 160, None, ' delay="130"'), anim('Unfocus', 'fade', 100, 0, 70)) +
		'<include name="L_SrcShelfRing"><definition>%s</definition></include>' % group(use('L_RowSteps', of='$PARAM[id]', at='Position', by='%d,0' % (CARD + GAP), first='false', step='L_SnapStep'),
			image(0, 0, 706, 272, 'lumen/ring_landscape_src.png', border=40), x=322, y=6, when=on) + closed + turned +
		''.join('<include name="L_SrcPicks%d">%s</include>' % (n, picks_of(*one)) for n, one in PICK_SETS.items()) + '<include name="L_SrcPicks">%s</include></includes>' % picks())


def main():
	for look, tail in LOOKS.items():
		open(os.path.join(XML, 'script-lumen-sources%s.xml' % tail), 'w', encoding='utf-8').write(HEAD % ABOUT[look] + pretty(window(look)))
	open(os.path.join(XML, 'Includes_LumenSources.xml'), 'w', encoding='utf-8').write(HEAD % "the source list's looks: how its rows and cards open" + pretty(includes()))
	print('ok')


if __name__ == '__main__':
	main()
