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
  src.chip.<id>: a chip's label, none: hidden; src.filter: the chosen chip's id; src.cached_only, src.has_uncached; src.empty; src.bare: the curtain is behind it
  Home's lumen.src.p<n>.…: a pick (picks()); lumen.src.sh<n>.q / n: a shelf's quality and how many are on it
  while Play tries sources: src.start (set), src.start.head / src / note / count
A row's: tile_q, tile_sub, hdr, kind, sound, size, codec, need (the Mbps), found, group, status, on (whose status it is), what, line, fname, section; the pills (build_srcpills.py), or un,
what is said in their place; marks (the narrow list's two icons); cached, off (not cached); the panel's lower part: in_one (nothing to look inside: in_head, in_text) or in_two, with
s_off | s_reading | s_done for the subtitles (s_head, s_text, s_all: See all 14, when there are any) and a_ the same for the audio. What decides whether something shows is a property that is there or not: comparing one with
a text is slow, and Kodi asks on every frame. Each look gets only what it shows (sourcelist.py LOOKS).
It is over the curtain (Includes_LumenCurtain.xml), which has the picture and says what is being opened. Its parts come from the right, one after the other, and leave to the left when a
source is opened, to the right on Back (L_SrcComes, L_SrcGoes).
Ids: 3001-3005 quality chips, 3006 cached only, 3100 list (3110, 3120, 3130, 3140: the shelves), 3201 Play (or Download; Unfold's other one is 3204), 3202 Download, 3203 More, 3211 and 3212 List's subtitles and audio, 3301-3304 the picks, or 3311-3314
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
LEFT, RIGHT, BAR = 40, 1880, 1890  # the page's sides, and its scroll bar's, as every other page's
WHOLE = RIGHT - LEFT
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
	dark = group(use('L_DimBackdrop', art=said('fanart')), when='String.IsEmpty(%s)' % (WIN % 'bare'))  # not L_Curtain: on Back that ends first, and the list would be black for a picture, as this one isn't loaded
	return dark + (around(picture('bd_one.png')) if look == 'one' else '') + group(seen, around(picture('bd_picks.png')), when=PICKS)


def header(wide):
	"""One line: the show (dim), the episode, "Season 4, Episode 3" (dim); a movie: its title, its year. Under it the counts."""
	word = lambda font, colour, text, when, id=0: '<control type="label"%s><width>auto</width><height>70</height><aligny>center</aligny><font>%s</font><textcolor>%s</textcolor><label>%s</label>%s</control>' % (' id="%d"' % id if id else '', font, colour, text, vis(when))
	show, se = '!String.IsEmpty(%s)' % (WIN % 'show'), '!String.IsEmpty(%s)' % (WIN % 'se')
	return group(comes(0),
		'<control type="grouplist">%s<orientation>horizontal</orientation><itemgap>18</itemgap><usecontrolcoords>false</usecontrolcoords>' % box(LEFT, 46, WHOLE - 320, 70),
		word('L_Search', '8CFFFFFF', said('show'), show, 3011), word('L_Header', '4DFFFFFF', '·', show, 3012), word('L_PageTitle', WHITE, said('title'), None),
		word('L_Header', '4DFFFFFF', '·', se), word('L_Header', '8CFFFFFF', said('se'), se), '</control>',
		label(LEFT, 124, wide, 40, 'L_Meta', '%s$INFO[%s,   ·   [COLOR E6FFFFFF],[/COLOR]]' % (said('meta'), WIN % 'mode'), '99FFFFFF'),
		label(RIGHT - 300, 66, 300, 40, 'L_Clock', '$INFO[System.Time]', 'BFFFFFFF', align='right'))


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


def buttons_and_more(x, y, w, left, *ways):
	"""List's: Play and Download, which scroll in their own room if they are too long for it, and at the right, always in the same place, three dots for the rest. Their menu opens over
	them: build_dropup.py knows where they are."""
	size, gap = 64, 14
	return ('<control type="grouplist" id="3200">%s<orientation>horizontal</orientation><itemgap>%d</itemgap>%s' % (box(x, y, w - size - gap, size), gap, use('L_Scroll', time=200)) + E('onleft', left) + E('onright', 3203) + ''.join(ways) +
		button(3201, said('primary'), True) + button(3202, loc('Download'), when=HAS_DOWNLOAD) + '</control>' +
		'<control type="button" id="3203">%s<font>L_MenuFocus</font><textcolor>%s</textcolor><focusedcolor>FF141416</focusedcolor><align>center</align><aligny>center</aligny><textoffsetx>0</textoffsetx>' % (box(x + w - size, y, size, size), WHITE) +
		E('texturefocus', 'lumen/disc.png', colordiffuse=LIT) + E('texturenofocus', 'lumen/disc.png', colordiffuse='1FFFFFFF') + E('label', '•••') +
		E('onleft', 3202, condition='Control.IsVisible(3202)') + E('onleft', 3201) + E('onright', 'noop') + E('ondown', 'noop') + ''.join(ways) + '</control>')


def opening():
	"""Play trying sources (sourcelist.start, lumen/fallback.py), without the curtain: what is being tried, and why the last one failed."""
	return group('<animation effect="fade" time="200" condition="%s">VisibleChange</animation>' % NOT_LITE, image(0, 0, 1920, 1080, 'lumen/white.png', 'C80A0A0C'),
		group(image(-40, -36, 880, 392, 'lumen/shadow_landscape.png', 'CCFFFFFF', border=56), image(0, 0, 800, 312, 'lumen/card22.png', 'FF1C1C21', border=22),
			label(44, 38, 712, 50, 'L_Header', said('start.head'), more='<animation effect="fade" start="100" end="55" time="700" pulse="true" condition="true">Conditional</animation>'),
			label(44, 98, 712, 36, 'L_SrcL1', said('start.src'), 'E6FFFFFF'), words(44, 146, 712, 80, 'L_Small', said('start.note'), 'A6FFFFFF', aligny='top', lines=True),
			label(44, 244, 712, 30, 'L_Small', '$INFO[%s,,   ·   ]$LOCALIZE[31983]' % (WIN % 'start.count'), '73FFFFFF'), x=560, y=380),
		when='!String.IsEmpty(%s) + !$EXP[L_Curtain]' % (WIN % 'start'))


# --- A list's rows ---------------------------------------------------------------------------------------------------------


C = dict(text=WHITE, dim='80FFFFFF', soft='99FFFFFF', lane=WHITE, chiptext='FF141416', ring='47FFFFFF')  # the selected row's too: it has the ring, and is a little lighter

# the ring around a row: {its picture: x, y, w, h around the first one, and from one row to the next}. The one of Unfold also has what makes the open row lighter
LIST, PANEL = 1170, 640  # List: its rows' width and the panel's, with the scroll bar between them
SLIM = 590  # One at a time's list
RINGS = {'row': (LEFT - 7, 283, LIST + 14, 114, 110), 'line': (LEFT - 2, 288, WHOLE + 4, 268, 80), 'slim': (RIGHT - SLIM - 2, 254, SLIM + 4, 96, 96)}


class Rows:
	"""The rows of list 3100 of a look, and the ring that glides from one to the next. also: other controls that belong to the row with the ring: it stays while they have the focus."""

	def __init__(self, also=()):
		self.has = '[%s]' % ' | '.join('Control.HasFocus(%d)' % id for id in (3100, *also))

	def ring(self, name):
		"""In Lite it is at the next row at once."""
		(x, y, w, h, by), picture = RINGS[name], 'lumen/ring_landscape_%s.png' % name
		shown = self.has + ' + Integer.IsGreater(Container(3100).NumAllItems,0)'
		return (use('L_RowLight', NOT_LITE, of=3100, left=x, top=y, w=w, h=h, at='Position', by='0,%d' % by, first='false', texture=picture, colour=WHITE, border=32, shown=shown) +
			group(use('L_RowSteps', of=3100, at='Position', by='0,%d' % by, first='false', step='L_SnapStep'), image(0, 0, w, h, picture, border=32), x=x, y=y, when='%s + %s' % (LITE, shown)))

	def list(self, x, y, w, h, *body):
		return '<control type="list" id="3100">%s<orientation>vertical</orientation><pagecontrol>60</pagecontrol><scrolltime tween="cubic" easing="out">220</scrolltime>%s</control>' % (box(x, y, w, h), ''.join(body))


def lighter(w, h):
	"""What makes the selected row a little lighter, with the focus on it or not."""
	turns = NOT_LITE + ' + Control.HasFocus(3100) + [Container(3100).OnNext | Container(3100).OnPrevious]'  # not as the list loses the focus: which row the buttons are for is still seen
	return group(anim('Focus', 'fade', 0, 100, 140, turns) + anim('Unfocus', 'fade', 100, 0, 140, turns), image(0, 0, w, h, 'lumen/card22.png', '1FFFFFFF', border=22))


def pills(x, y, c, extra=''):
	"""A row's pills at x, y, and what is said in their place."""
	return (group(use('L_SrcRowPills', lane=c['lane'], chiptext=c['chiptext'], ring=c['ring']), x=x - 150, y=y - 56) + label(x, y, 420, 34, 'L_Small', '$INFO[ListItem.Property(un)]', c['dim']) + extra)


NOTHING = label(LEFT, 294, 1070, 100, 'L_Plot', '$LOCALIZE[31838]', '99FFFFFF', EMPTY, aligny='top')
UP = E('onup', 3000)


# --- List ------------------------------------------------------------------------------------------------------------------


def list_cells():
	"""A source's texts and marks, over its card with the quality tile (lumen/card_src.png). First line: the picture's format, then what else it is, and its size; second: the release
	name, or, once the file is read (or being read), the pills of the languages looked for inside; under the size, the release group. Kodi draws every row on every frame: each
	picture and text here counts some eight times, and a condition should be a yes or no (a property alone), not a comparison."""
	c = C
	p = lambda what: '$INFO[ListItem.Property(%s)]' % what
	return (words(14, 18, 112, 36, 'L_SrcQ', p('tile_q'), c['text'], 'center', when=P % 'tile_sub') + words(14, 14, 112, 72, 'L_SrcQ', p('tile_q'), c['text'], 'center', when='!' + P % 'tile_sub') +
		words(16, 54, 108, 22, 'L_SrcTag', p('tile_sub'), c['dim'], 'center') +
		words(150, 16, LIST - 380, 38, 'L_SrcL1', '$INFO[ListItem.Label]$INFO[ListItem.Label2,   [COLOR %s],[/COLOR]]' % c['soft'], c['text']) +
		words(150, 56, LIST - 506, 28, 'L_SrcL2', p('l2'), c['dim'], when='!%s + !%s + !%s' % tuple(P % k for k in ('ps', 'pa', 'nochk'))) +
		# looking inside failed: where the pills would be, the subtitle icon and why
		group(image(0, 4, 26, 26, 'lumen/src_subs.png', c['dim']), words(36, 0, LIST - 542, 34, 'L_SrcL2', p('nochk'), c['dim']), x=150, y=56, when=P % 'nochk') +
		words(LIST - 236, 16, 150, 38, 'L_SrcL1', p('size'), c['text'], 'right') + words(LIST - 346, 56, 260, 28, 'L_SrcL2', p('prov'), c['dim'], 'right') +
		use('L_SrcRowPills', lane=c['lane'], chiptext=c['chiptext'], ring=c['ring']) + image(LIST - 70, 33, 34, 34, 'lumen/src_cached.png', c['text'], P % 'cached'))


def list_look():
	rows = Rows()
	card = image(0, 0, LIST, 100, 'lumen/card_src.png', border='128,0,22,0')
	listed = group(comes(40),
		label(LEFT + 6, 252, LIST - 10, 32, 'L_Small', '$INFO[%s]' % of(3100, 'section'), '73FFFFFF'),  # the section of the focused row
		use('L_ScrollBar', id=60, of=3100, left=LEFT + LIST + 11, top=294, height=760),  # more sources than fit: a bar between the list and the panel
		rows.list(LEFT, 290, LIST, 790, UP, E('ondown', 'noop'), E('onright', 3201), E('onleft', 'noop'),
			'<itemlayout height="110" width="%d">%s%s</itemlayout><focusedlayout height="110" width="%d">%s</focusedlayout>' % (LIST, card, list_cells(), LIST, card + lighter(LIST, 100) + list_cells())), rows.ring('row'), NOTHING)
	return chips(LEFT, 182, LIST, E('ondown', 3100), 3201) + listed + group(comes(80), group(panel(), x=RIGHT - PANEL, y=128, when='!' + EMPTY))


def panel():
	"""The focused source: the title's picture with its quality and size over it, what is known of it, what is inside the file, and the buttons."""
	p = lambda name: '$INFO[%s]' % of(3100, name)
	has = lambda name: of(3100, name)
	reading = lambda k: '<animation effect="fade" start="100" end="35" time="700" pulse="true" condition="%s">Conditional</animation>' % has(k + '_reading')
	fact = lambda n, name, what: label(40, 340 + n * 36, 146, 34, 'L_Card', name, '80FFFFFF') + label(190, 340 + n * 36, 420, 34, 'L_Card', p(what), 'F2FFFFFF')

	def inside(k, title, y):
		"""Its heading, which says what was found, the pills under it, and the other languages."""
		return (label(40, y, 560, 36, 'L_SrcHead', p(k + '_head'), WHITE, has(k + '_done'), still=False) + label(400, y + 48, 200, 34, 'L_Small', p(k + '_all'), 'B3FFFFFF', align='right') + label(40, y, 560, 36, 'L_SrcHead', title, '99FFFFFF', has(k + '_off')) +
			label(40, y, 560, 36, 'L_SrcHead', p(k + '_head'), '99FFFFFF', has(k + '_reading'), more=reading(k)) +
			label(40, y + 42, 560, 50, 'L_Small', p(k + '_head'), '73FFFFFF', has(k + '_off'), aligny='top'))

	def whole(id, k, y, h, *ways):
		"""Behind a section with something in it (See all 14): what can be gone to, with the ring of the rows. OK opens the whole list."""
		shows = '<animation effect="fade" time="140" condition="%s">VisibleChange</animation>' % NOT_LITE
		return (group(shows, image(0, 0, 596, h, 'lumen/card22.png', '14FFFFFF', border=22), image(-7, -7, 610, h + 14, 'lumen/ring_landscape_row.png', border=32), x=22, y=y, when='Control.HasFocus(%d)' % id) +
			'<control type="button" id="%d">%s<texturefocus /><texturenofocus /><label>%s</label><font>L_Small</font><textcolor>00FFFFFF</textcolor><focusedcolor>00FFFFFF</focusedcolor>%s%s%s%s</control>' % (
				id, box(22, y, 596, h), title_of[k], E('onleft', 3100), E('onright', 'noop'), ''.join(ways), vis(has(k + '_all'))))
	title_of = {'s': loc('Subtitles'), 'a': loc('Audio')}
	up_to = lambda *ids: ''.join(E('onup', id, condition='Control.IsVisible(%d)' % id) for id in ids) + UP
	scrolled = lambda y, h, lines, text, var, when: use('L_PlotText', left=40, top=y, width=560, font='L_Small', color='A6FFFFFF', lines=lines, height=h, plot=p(text), scrolled='$VAR[%s]' % var, visible=has(when), rest='$EXP[L_RestSources]')
	return (image(0, 0, 640, 912, 'lumen/card30.png', 'FF14171D', border=30) +
		'<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/mask_still.png">%s</texture></control>' % (box(0, 0, 640, 344), said('fanart')) +
		label(38, 166, 420, 120, 'L_Initial', p('tile_q')) + label(400, 226, 200, 40, 'L_Header', p('size'), align='right') + label(40, 290, 560, 40, 'L_Header', p('what')) +
		fact(0, loc('Source'), 'source') + fact(1, loc('Sound'), 'sound') + fact(2, loc('Needs'), 'need') + fact(3, loc('Found by'), 'found') + fact(4, p('on'), 'status') +
		# nothing to look inside (not cached, checks off, unreadable): one block
		label(40, 542, 560, 36, 'L_SrcHead', p('in_head'), 'E6FFFFFF', has('in_one')) + scrolled(588, 103, 96, 'in_text', 'L_SrcTextScrolled', 'in_one') +
		whole(3211, 's', 529, 154, UP, E('ondown', 3212, condition='Control.IsVisible(3212)'), E('ondown', 3201)) + whole(3212, 'a', 688, 104, up_to(3211), E('ondown', 3201)) +
		inside('s', loc('Subtitles'), 532) + scrolled(626, 53, 48, 's_text', 'L_SrcSubsScrolled', 's_done') + inside('a', loc('Audio'), 694) + '<include>L_SrcCardPills</include>' +
		buttons_and_more(40, 812, 560, 3100, up_to(3212, 3211)))


# --- Unfold ----------------------------------------------------------------------------------------------------------------


ROW, OPEN = 80, 272  # a line, and the open one
QUALITY, PICTURE, KIND, SOUND, INSIDE, SIZE = COLUMNS = (28, 140), (170, 320), (510, 330), (860, 340), (1220, 420), (WHOLE - 190, 162)  # x, width


def unfold_cells(open=False):
	c, soft, p = C, 'B3FFFFFF', lambda what: '$INFO[ListItem.Property(%s)]' % what
	detail = '<include condition="%s">L_SrcUnfoldText</include>' % NOT_LITE
	return (label(QUALITY[0], 20, QUALITY[1], 40, 'L_Header', p('tile_q'), c['text']) + label(PICTURE[0], 20, PICTURE[1], 40, 'L_SrcL1', p('hdr'), c['text']) + label(PICTURE[0], 20, PICTURE[1], 40, 'L_Card', p('plain'), c['dim']) +
		label(KIND[0], 20, KIND[1], 40, 'L_Card', p('kind'), soft) + label(SOUND[0], 20, SOUND[1], 40, 'L_Card', p('sound'), soft) + label(SIZE[0], 20, SIZE[1], 40, 'L_SrcL1', p('size'), c['text'], align='right') +
		pills(INSIDE[0], 23, c) + (group(detail, label(170, 80, WHOLE - 226, 28, 'L_Small', p('fname'), c['dim']), label(170, 110, WHOLE - 226, 36, 'L_Meta', p('line'), c['text'])) if open else ''))


def unfold_look():
	"""The selected row opens in its place: those under it make room at once, and its texts go from where they were to where they are (L_SrcUnfolds), as the ring goes there. The
	buttons are real ones over the list, in the open row's place; Play is lit while the list itself has the focus, as OK plays."""
	rows = Rows((3202, 3203))
	dim = '<animation effect="fade" start="50" end="50" time="0" condition="ListItem.Property(off)">Conditional</animation>'
	line = image(28, 79, WHOLE - 56, 1, 'lumen/white.png', '17FFFFFF')
	first = image(28, -1, WHOLE - 56, 1, 'lumen/white.png', '40FFFFFF', P % 'starts')  # of its quality, or of those that aren't cached
	closed = group(dim, unfold_cells()) + line + first
	opened = '<control type="group"><include condition="%s">L_SrcUnfolds</include>%s</control>' % (NOT_LITE, unfold_cells(True))
	marks = lambda *names: ''.join(E('onup' if up else 'ondown', what) for up in (True, False) for what in ('SetFocus(3100)', 'Action(%s)' % ('Up' if up else 'Down')))
	look = lambda colour: ''.join(E(tag, 'lumen/list_pill.png', border=32, colordiffuse=c) for tag, c in (('texturefocus', LIT), ('texturenofocus', colour)))
	place = '<width>auto</width><height>64</height><font>L_MenuFocus</font><textoffsetx>32</textoffsetx><aligny>center</aligny>'
	inside = lambda id, text, *more: ('<control type="button" id="%d">%s<textcolor>FFFFFFFF</textcolor><focusedcolor>%s</focusedcolor>%s%s%s</control>' % (
		id, place, INK, look('1FFFFFFF'), E('label', text), ''.join(more)))
	# Play is no button to go to: OK on the row does it. Two, for its two looks. They have ids: Kodi looks for the next button to the left by going through them all
	buttons_on = 'Control.HasFocus(3202) | Control.HasFocus(3203)'
	play = ''.join('<control type="button" id="%d">%s%s<disabledcolor>%s</disabledcolor>%s%s<enable>false</enable>%s</control>' % (
		id, place, look(back), ink, E('textcolor', ink), E('label', said('primary')), vis(when)) for id, back, ink, when in ((3201, 'E6FFFFFF', INK, '!%s + !%s' % tuple(buttons_on.split(' | '))), (3204, '1FFFFFFF', WHITE, buttons_on)))
	line_of = ('<control type="grouplist" id="3200">%s<orientation>horizontal</orientation><itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords>' % box(170, 170, 1400, 64) + marks() + E('onleft', 3100) + E('onright', 'noop') + play +
		inside(3202, loc('Download'), vis(HAS_DOWNLOAD)) +
		inside(3203, loc('More')) + '</control>')
	parts = ['<animation effect="fade" start="0" end="100" delay="70" time="200" reversible="false" condition="%s + Integer.Is%s(Container(3100).CurrentItem)">Conditional</animation>' % (NOT_LITE, way) for way in ('Odd', 'Even')]
	heads = ''.join(label(LEFT + x, 250, w, 32, 'L_Small', text, '73FFFFFF') for (x, w), text in zip(COLUMNS, (loc('Quality'), loc('Picture'), loc('Source'), loc('Sound'), said('inside')))) + label(
		LEFT + SIZE[0], 250, SIZE[1], 32, 'L_Small', loc('Size'), '73FFFFFF', align='right')
	return (chips(LEFT, 176, 1400, E('ondown', 3100), font='L_Card') + group(comes(80), label(RIGHT - 400, 186, 400, 32, 'L_Small', '$INFO[%s]' % of(3100, 'section'), '99FFFFFF', align='right'), group(heads, when='!' + EMPTY),
		rows.ring('line'),
		rows.list(LEFT, 290, WHOLE, 790, UP, E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 3202, condition='Control.IsVisible(3202)'), E('onright', 3203),
			'<itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d" condition="%s">%s</focusedlayout><focusedlayout height="%d" width="%d" condition="!%s">%s</focusedlayout>' % (
				ROW, WHOLE, closed, OPEN, WHOLE, escape(rows.has), opened, ROW, WHOLE, escape(rows.has), closed)),
		use('L_ScrollBar', id=60, of=3100, left=BAR, top=294, height=760),
		group(use('L_RowSteps', of=3100, at='Position', by='0,%d' % ROW, first='false', step='L_SnapStep'), group(*parts, line_of), x=LEFT, y=290,
			when='%s + !%s + !Container(3100).ListItem.Property(full)' % (rows.has, EMPTY)), NOTHING))


# --- Shelves ---------------------------------------------------------------------------------------------------------------


CARD, WIDE, TALL, GAP = 300, 690, 256, 22
CARDS = LEFT + 200  # where a shelf's cards begin, after its quality
PITCH, PEEK, HEAD_TALL = 300, 105, 200  # from shelf to shelf, how much of the last one is seen over the one with the focus, and the page's head over them


OPENS = WIDE - CARD  # how much wider the card with the focus is, and so how far those after it move
ROWED = 260  # ms from shelf to shelf: the scroll, the ring, the card that opens and the one that closes
SHELF_CLOCK = 7731100  # a hidden group that says when the shelves have been there for a while
AFTER = 'Integer.IsGreater(ListItem.CurrentItem,Container($PARAM[id]).CurrentItem)'


def shelf_turns(id):
	"""(on, gained, lost): shelf id has the focus; it got it, or lost it, less than ROWED ms ago. The clocks (shelf_clocks) are groups that count as there only after a delay."""
	on = 'Control.HasFocus(%s)' % id
	since = '%s + Control.IsVisible(%d)' % (NOT_LITE, SHELF_CLOCK)
	return on, '%s + !Control.IsVisible(77%s1) + %s' % (on, id, since), '!%s + !Control.IsVisible(77%s2) + %s' % (on, id, since)


def shelf_clocks():
	clock = lambda id, when, late: '<control type="group" id="%s">%s%s</control>' % (id, vis(when), ''.join(
		'<animation effect="fade" start="100" end="100" delay="%d" time="1" reversible="false">%s</animation>' % (late, kind) for kind in ('WindowOpen', 'Visible')))
	return (clock(SHELF_CLOCK, '!String.IsEmpty(%s)' % (WIN % 'sh1.q'), 600) +
		''.join(clock('77%d1' % id, 'Control.HasFocus(%d)' % id, ROWED + 40) + clock('77%d2' % id, '!Control.HasFocus(%d)' % id, ROWED + 40) for id in SHELVES))


def once(when, *effects):
	"""Runs while `when` holds, and leaves nothing behind: it ends where things are without it."""
	return '<animation type="Conditional" reversible="false" condition="%s">%s</animation>' % (escape(when), ''.join(
		'<effect type="%s" start="%s" end="%s" time="%d"%s%s />' % (effect, start, end, time, OUT if effect != 'fade' else '', more) for effect, start, end, time, more in effects))


def parts(whole, time, every):
	"""[(ms, how much)]: `whole` in whole numbers, eased out. Kodi keeps a text ready to draw for as long as it moves by whole pixels and keeps its colour and strength; anything
	between has it laid out and sent to the graphics chip again, for every picture: as the shelves went by, that was each text of each card."""
	out, done = [], 0
	for at in range(0, time, every):
		to = round(whole * (1 - (1 - min(1, (at + every) / time)) ** 3))
		if to != done:
			out.append((at, to - done))
			done = to
	return out


def slides_in(x, y, time=ROWED, every=8):
	"""The effects of a slide from x,y to where things are; one of the two is 0."""
	return ''.join('<effect type="slide" start="%s" end="0,0" time="1" delay="%d" />' % ('%d,0' % n if x else '0,%d' % n, at) for at, n in parts(x or y, time, every))


def slides_to(y, time=ROWED, every=4):
	return ''.join('<effect type="slide" start="0,0" end="0,%d" time="1" delay="%d" />' % (n, at) for at, n in parts(y, time, every))


def shelf_goes(when, y):
	"""Down or up by y while `when` holds, and back."""
	conditional = '<animation type="Conditional" reversible="false" condition="%s">%s</animation>'
	return conditional % (escape('%s + [%s]' % (NOT_LITE, when)), slides_to(y)) + conditional % (escape('%s + ![%s]' % (NOT_LITE, when)), slides_in(0, y, every=4)) + use('L_SnapStep', LITE, at=when, by='0,%d' % y)


def shelf_dims(when, end):
	"""As strong as `end` % while `when` holds, in a few steps (parts)."""
	n = 5
	step = 100 * (end / 100) ** (1 / n)
	fades = lambda *ends: ''.join('<effect type="fade" start="%.4g" end="%.4g" time="1" delay="%d" />' % (*ends, 16 + k * 40) for k in range(n))
	conditional = '<animation type="Conditional" reversible="false" condition="%s">%s</animation>'
	return (conditional % (escape('%s + [%s]' % (NOT_LITE, when)), fades(100, step)) + conditional % (escape('%s + ![%s]' % (NOT_LITE, when)), fades(step, 100)) +
		conditional % (escape('%s + [%s]' % (LITE, when)), '<effect type="fade" start="%d" end="%d" time="0" />' % (end, end)))


def shelf_includes():
	"""How a shelf's cards open and close. A card has one layout with the focus and one without, whichever shelf the focus is on: a list whose layouts have conditions makes
	all of its cards anew as they change, which was most of what a step from shelf to shelf took, and new cards don't move. So all of them are as wide as a closed one, the
	open one lies over what is after it, and that is moved out of its way.
	Along a shelf Kodi says it with Focus and Unfocus; from shelf to shelf it is the clocks (shelf_turns)."""
	on, gained, lost = shelf_turns('$PARAM[id]')
	thin = '%.3f,100' % (100 * CARD / WIDE)
	left, right = (' center="%d,0"' % x for x in (20, 20 + WIDE))
	gone = 'fade', 100, 0, 40, ' delay="%d"' % (ROWED - 40)  # by then it lies under the closed one, whose corners are rounder
	turn, of = styles.turn, lambda name, *what: '<include name="L_Shelf%s"><definition>%s</definition></include>' % (name, ''.join(what))
	shuts, grows = lambda center: ('zoom', '100,100', thin, ROWED, center), lambda center: ('zoom', thin, '100,100', ROWED, center)
	_, _, plate = shelf_card()
	stepped = '%s + [Container($PARAM[id]).OnNext | Container($PARAM[id]).OnPrevious]' % on
	return (of('Shift', once('%s + %s' % (on, AFTER), ('slide', '%d,0' % OPENS, '%d,0' % OPENS, 0, ''))) +
		of('Shifts', *('<animation type="Conditional" reversible="false" condition="%s">%s</animation>' % (escape('%s + %s' % (when, AFTER)), slides_in(x, 0)) for when, x in ((gained, -OPENS), (lost, OPENS)))) +
		of('Turns', KEEPS_ON, turn('Unfocus', 'OnNext', shuts(left), gone), turn('Unfocus', 'OnPrevious', shuts(right), gone), turn('Focus', 'OnNext', grows(right)), turn('Focus', 'OnPrevious', grows(left))) +
		of('Opens', once(gained, grows(left)), once(lost, shuts(left), gone)) +
		of('Rides', KEEPS_ON, turn('Unfocus', 'OnPrevious', ('slide', '0,0', '%d,0' % OPENS, ROWED, '')), turn('Focus', 'OnNext', ('slide', '%d,0' % OPENS, '0,0', ROWED, ''))) +
		of('Closed', group('<animation effect="fade" start="100" end="0" delay="40" time="180" condition="%s">Focus</animation>' % stepped, anim('Unfocus', 'fade', 0, 100, 160, stepped, ' delay="60"'),
			group(anim('Focus', 'fade', 0, 0, 1, '![%s]' % stepped), plate(CARD)), when=on)) +
		of('Closes', once(gained, ('fade', 100, 0, 180, ' delay="40"')), once(lost, ('fade', 0, 100, 160, ' delay="60"'))) +
		of('Facts', anim('Focus', 'fade', 0, 100, 160, None, ' delay="130"'), anim('Unfocus', 'fade', 100, 0, 70)))


def shelf_card():
	"""(a card, the selected one, its plate)."""
	c, p = C, lambda what: '$INFO[ListItem.Property(%s)]' % what
	plate = lambda w: image(20, 14, w, TALL, 'lumen/card26.png', 'FF1B1E25', border=26)
	texts = (label(46, 34, 250, 40, 'L_MenuFocus', p('main')) + label(46, 74, 250, 34, 'L_Card', p('kind'), '99FFFFFF') + label(46, 108, 250, 34, 'L_Card', p('sound'), '99FFFFFF') +
		label(46, 156, 250, 44, 'L_Search', p('size')) + pills(46, 212, c))
	fact = lambda n, name, what: label(338, 34 + n * 42, 142, 36, 'L_Card', name, '80FFFFFF') + label(482, 34 + n * 42, 212, 36, 'L_Card', p(what), 'F2FFFFFF')
	facts = fact(0, loc('Release'), 'group') + fact(1, loc('Codec'), 'codec') + fact(2, loc('Needs'), 'need') + fact(3, loc('Found by'), 'found') + fact(4, p('on'), 'status')
	dim = '<animation effect="fade" start="50" end="50" time="0" condition="ListItem.Property(off)">Conditional</animation>'
	nl = lambda name: use(name, NOT_LITE, id='$PARAM[id]')
	on, gained, lost = shelf_turns('$PARAM[id]')
	open_, shut = '%s | [%s]' % (on, lost), '!%s | [%s]' % (on, gained)
	closed = group(use('L_ShelfShift', id='$PARAM[id]'), nl('L_ShelfShifts'), plate(CARD), group(dim, texts))
	opened = (group(nl('L_ShelfTurns'), group(nl('L_ShelfOpens'), plate(WIDE), when=open_)) +
		group(nl('L_ShelfRides'), nl('L_ShelfClosed'), group(nl('L_ShelfCloses'), plate(CARD), when=shut), texts, group(nl('L_ShelfFacts'), facts, when=open_)))
	return closed, opened, plate


def shelf_ring():
	"""One for all shelves: it goes along a shelf, and to the place on the next one. The first shelf stands higher than the others do once the page has scrolled to them."""
	has = lambda id: 'Control.HasFocus(%d)' % id
	others = ' | '.join(has(id) for id in SHELVES[1:])
	at = lambda what: ' | '.join('[%s + %s]' % (has(id), what % id) for id in SHELVES[1:]) + ' | [![%s] + %s]' % (others, what % SHELVES[0])  # stays on the first one as the focus goes up from it
	steps = ((others, '0,%d' % PEEK, ROWED), (at('Integer.IsGreater(Container(%d).Position,0)'), '%d,0' % (CARD + GAP), 180), (at('Integer.IsGreater(Container(%d).Position,1)'), '%d,0' % (CARD + GAP), 180),
		(at(FEW), '-%d,0' % (CARD + GAP), 180))
	return group(*(use(step, when, at=on, by=by, time=time) for on, by, time in steps for step, when in (('L_GlideStep', NOT_LITE), ('L_SnapStep', LITE))),
		image(0, 0, 706, 272, 'lumen/ring_landscape_src.png', border=40, when=' | '.join(has(id) for id in SHELVES)), x=CARDS + 12, y=HEAD_TALL + 15 + 6)


FEW = 'Integer.IsLess(Container(%d).NumItems,3)'  # Kodi begins such a list at its second place


def shelves_look():
	closed, opened, _ = shelf_card()
	at = lambda *some: ' | '.join('Control.HasFocus(%d)' % id for id in some)
	out = []
	for n, id in enumerate(SHELVES):
		there = lambda k: '!String.IsEmpty(%s)' % (WIN % ('sh%d.q' % (k + 1)))
		down = E('ondown', SHELVES[n + 1], condition=there(n + 1)) + E('ondown', 'noop', condition='!' + there(n + 1)) if n < 3 else E('ondown', 'noop')
		up = E('onup', SHELVES[n - 1]) if n else E('onup', 3006, condition='Control.IsVisible(3006)') + E('onup', 'noop')
		cards = lambda inside: inside.replace('$PARAM[id]', str(id))
		# the selected card is the second from the left, but for the first and the last ones: so a neighbour shows at both sides
		# one that has gone past the top, after some 30 ms, isn't drawn; it is there again before the focus can come back to it
		past = ('<visible allowhiddenfocus="true">%s + ![%s]</visible>' % (escape(there(n)), at(*SHELVES[n + 2:])) + '<animation effect="fade" start="100" end="100" time="%d" condition="%s">Hidden</animation>' % (90, NOT_LITE)) if n < 2 else vis(there(n))
		out.append('<control type="group">%s' % past + group((shelf_dims(at(*SHELVES[n + 1:]), 25) if n < 3 else '') + (shelf_dims(at(*SHELVES[:n]), 55) if n else ''),
			label(LEFT, 24, 210, 70, 'L_OSDTitle', said('sh%d.q' % (n + 1))), label(LEFT + 2, 92, 210, 34, 'L_Card', said('sh%d.n' % (n + 1)), '8CFFFFFF'),
			'<control type="fixedlist" id="%d"><focusposition>1</focusposition><movement>1</movement>%s%s%s<orientation>horizontal</orientation><scrolltime tween="cubic" easing="out">%d</scrolltime>%s%s<onleft>noop</onleft><onright>noop</onright>' % (
				id, ''.join('<animation effect="fade" start="100" end="100" time="0" reversible="false">%s</animation>' % k for k in ('Focus', 'Unfocus')),
				'<animation effect="slide" start="-%d,0" end="-%d,0" time="0" reversible="false" condition="%s">Conditional</animation>' % (CARD + GAP, CARD + GAP, FEW % id), box(CARDS, 0, 1920 - CARDS, 290), ROWED, up, down) +
			'<itemlayout width="%d" height="290">%s</itemlayout><focusedlayout width="%d" height="290">%s</focusedlayout></control>' % (CARD + GAP, cards(closed), CARD + GAP, cards(opened)),
			y=15 + n * PITCH) + '</control>')
	others = at(*SHELVES[1:])
	# the shelf before the one with the focus is seen up to the page's head: over the rest of it lies the page's own picture. A list's edges would do, but only if the list itself
	# scrolls, and that goes by parts of a pixel (parts); what moves in it takes them along. The grouplist here cuts the picture off, and stands still
	# always there, so that its picture is loaded with the page, but seen only when a shelf may be under it
	head = group('<animation effect="fade" start="100" end="0" time="1" delay="%d" reversible="false" condition="![%s]">Conditional</animation>' % (ROWED + 40, others),
		'<control type="grouplist">%s<orientation>vertical</orientation><control type="group"><height>%d</height>%s</control></control>' % (box(0, 0, 1920, HEAD_TALL), HEAD_TALL, use('L_DimBackdrop', art=said('fanart'))),
		when='!' + PICKS)
	return (shelf_clocks() + group(comes(80), group(*(shelf_goes(at(*SHELVES[n:]), PEEK - PITCH if n == 1 else -PITCH) for n in (1, 2, 3)), *out, y=HEAD_TALL), shelf_ring()), head,
		chips(RIGHT - 600, 122, 600, E('ondown', SHELVES[0]), only_cached=True, align='right') + NOTHING)


# --- One at a time ---------------------------------------------------------------------------------------------------------


def one_cells():
	c = C
	p = lambda what: '$INFO[ListItem.Property(%s)]' % what
	busy = '<animation effect="fade" start="100" end="25" time="600" pulse="true" condition="ListItem.Property(marks_busy)">Conditional</animation>'
	return (label(24, 14, 100, 36, 'L_SrcQ', p('tile_q'), c['text']) + label(126, 14, SLIM - 260, 36, 'L_SrcL1', p('main'), c['text']) + label(126, 48, SLIM - 230, 30, 'L_SrcL2', p('kind'), c['soft']) +
		label(SLIM - 164, 14, 140, 36, 'L_SrcL1', p('size'), c['text'], align='right') +
		group(busy, '<control type="image">%s<aspectratio align="right">keep</aspectratio><texture colordiffuse="%s">$INFO[ListItem.Property(marks),lumen/pills/m_,.png]</texture></control>' % (box(SLIM - 104, 48, 80, 34), c['lane']), when=P % 'marks'))


def one_look():
	rows = Rows()
	p = lambda name: '$INFO[%s]' % of(3100, name)
	dim = '<animation effect="fade" start="50" end="50" time="0" condition="ListItem.Property(off)">Conditional</animation>'
	turn = ''.join('<animation type="Conditional" reversible="false" condition="%s + Integer.Is%s(Container(3100).CurrentItem)"><effect type="fade" start="0" end="100" time="220"%s /><effect type="slide" start="0,10" end="0,0" time="220"%s /></animation>' % (NOT_LITE, way, OUT, OUT) for way in ('Odd', 'Even'))
	fact = lambda x, w, name, what: label(x, 414, w, 30, 'L_Small', name, '8CFFFFFF') + label(x, 444, w, 42, 'L_Header', p(what))
	big = group(turn, label(-8, 0, 1080, 240, 'L_SrcBig', p('tile_q')), label(0, 254, 1080, 72, 'L_OSDTitle', p('hero')), label(0, 336, 1080, 40, 'L_Clock', p('what'), 'BFFFFFFF'),
		group(fact(0, 170, loc('Size'), 'size'), fact(190, 320, loc('Sound'), 'sound'), fact(530, 250, loc('Needs'), 'need'), fact(800, 280, p('on'), 'status'), when='!' + of(3100, 'full')),
		'<include>L_SrcBigPills</include>', label(0, 536, 1000, 34, 'L_Meta', p('un'), '99FFFFFF'), label(0, 588, 1080, 32, 'L_Small', p('fname'), '80FFFFFF'), x=LEFT, y=210, when='!' + EMPTY)
	pane = group(chips(RIGHT - SLIM, 176, SLIM + 10, E('ondown', 3100), inset=14, gap=8, font='L_Small', cached='Cached'),
		group(comes(80), rows.list(RIGHT - SLIM, 256, SLIM, 824, UP, E('ondown', 'noop'), E('onleft', 3201), E('onright', 'noop'),
				'<itemlayout height="96" width="%d">%s</itemlayout><focusedlayout height="96" width="%d">%s</focusedlayout>' % (SLIM, group(dim, one_cells()), SLIM, lighter(SLIM, 92) + one_cells())),
			rows.ring('slim'),
			use('L_ScrollBar', id=60, of=3100, left=BAR, top=260, height=790), group(label(0, 0, 560, 60, 'L_Meta', '$LOCALIZE[31838]', '99FFFFFF', EMPTY), x=RIGHT - SLIM, y=262)))
	return group(comes(40), big, group(buttons(LEFT, 914, 1080, UP, E('onright', 3100), E('onleft', 'noop'), E('ondown', 'noop')), when='!' + EMPTY)) + pane


# --- The picks -------------------------------------------------------------------------------------------------------------


PICK, PICK_GAP, PICK_TALL = 700, 20, 400
PICK_SETS = {n: (first, n, (WHOLE - PICK - (n - 1) * PICK_GAP) // (n - 1)) for n, first in ((3, 3301), (4, 3311))}  # {name: the first one's id, how many, how wide one is}
LOADED = 'Window(Home).Property(lumen.src.picks)'  # which of them the window reads as it loads: 3, 4, or none, without picks. It is half of the window


def picks():
	"""Up to four cards; the one with the focus is open, the others make room. Two sets of them, as with four they are narrower. A plate is drawn in three parts, whose round ends keep
	their shape while it grows: the left end stays, the right one goes along, and what is between them is stretched."""
	return group(*['<include condition="%s">L_SrcPicks%d</include>' % (escape('String.IsEqual(%s,%d)' % (LOADED, n)), n) for n in PICK_SETS],
		'<control type="button" id="3390">%s<width>auto</width><height>52</height><font>L_Meta</font><textcolor>BFFFFFFF</textcolor><focusedcolor>FF141416</focusedcolor><textoffsetx>28</textoffsetx><aligny>center</aligny>%s%s%s%s%s<onleft>noop</onleft><onright>noop</onright><ondown>SendClick(3390)</ondown></control>' % (
			'<left>%d</left><top>998</top>' % LEFT, E('texturefocus', 'lumen/pill52.png', border=26, colordiffuse=LIT), E('texturenofocus', 'lumen/pill52.png', border=26, colordiffuse='14FFFFFF'), E('label', said('all')),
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

		def texts():
			c = C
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
		out.append('<control type="group">%s%s%s%s</control>' % (box(LEFT + (n - 1) * (w + PICK_GAP), 566, PICK, PICK_TALL), use('L_Tapped', id=id),
			moves(' | '.join(is_open(k) for k in range(1, n)), 'slide', '0,0', '%d,0' % by) if n > 1 else '', ''.join((
				vis('!String.IsEmpty(%s)' % (WIN % (q + 'title'))), plate('FF16191F'), group(moves(focus, 'fade', 0, 100), plate('FF282B33')), texts(), badge,
				'<control type="button" id="%d">%s%s<texturefocus /><texturenofocus /><label />%s%s%s<onup>noop</onup><ondown>3390</ondown><onfocus>SetProperty(src.pick,%d)</onfocus></control>' % (
					id, still, box(0, 0, w, PICK_TALL), use('L_Tap', id=id), left, right, n)))))
	# the open card is always as wide, and the nth one's left side is always in the same place, so one ring goes from one to the next
	ids = range(base, base + most)
	past = ''.join(moves(' | '.join(is_open(k) for k in range(n, most + 1)), 'slide', '0,0', '%d,0' % (w + PICK_GAP)) for n in range(2, most + 1))
	out.append(group(moves(' | '.join('Control.HasFocus(%d)' % id for id in ids), 'fade', 0, 100, 120), past,
		'<control type="group">%s%s%s</control>' % (box(0, 0, PICK + 16, PICK_TALL + 16), ''.join(use('L_Tapped', id=id) for id in ids), image(0, 0, PICK + 16, PICK_TALL + 16, 'lumen/ring_landscape_pick.png', border=44)), x=LEFT - 8, y=558))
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
	page = lambda inside: group(turns(('fade', 0, 100, 240, 'Visible'), ('slide', '0,16', '0,0', 240, 'Visible'), ('fade', 100, 0, 90, 'Hidden')), inside, when='!' + PICKS)
	under, over = (page(body[0]) + body[1], body[2]) if look == 'shelves' else ('', body)  # the shelves go under the page's head
	return ('<window><defaultcontrol always="true">%d</defaultcontrol>' % (SHELVES[0] if look == 'shelves' else 3100) + use('L_WinFade', open=220, close=100) + '<controls>' + backdrop(look) +
		group('<include condition="%s">L_SrcGoes</include>' % NOT_LITE, under, header(1070 if look != 'unfold' else 1400), page(over),
			group(turns(('fade', 0, 100, 240, 'Visible'), ('slide', '0,-16', '0,0', 240, 'Visible'), ('fade', 100, 0, 90, 'Hidden')), group(comes(40), '<include condition="!String.IsEmpty(%s)">L_SrcPicks</include>' % LOADED), when=PICKS)) + opening() + '</controls></window>')


# --- Back: the chosen source becomes the button, or the card, that the list was opened from -------------------------------------------------------------------

FOLD, FOLD_FILLS, FOLD_RING, FOLD_LABEL, FOLD_CODE, FOLD_NAME = 1850, 1860, 1870, 1880, 1885, 1886  # controls of the curtain, which the add-on moves (plugin.video.lumen lumen/fold.py)
AT_CARD = 'String.IsEqual(Window(Home).Property(lumen.curtain.at),card)'


def fold_plate():
	"""L_FoldPlate, on the curtain: a ring and a plate made of corners and lines, as the add-on says where from and where to; it goes from the selected source to the focus of the page. Their colour
	comes on the way to a button, and not on the way to a card, whose ring it becomes. And for an episode its name, from the list's first line to the page's."""
	goes = lambda start, end, time, delay, when=None: '<animation effect="fade" start="%d" end="%d" time="%d" delay="%d" reversible="false" condition="%s">Conditional</animation>' % (start, end, time, delay, escape(' + '.join(filter(None, ('$EXP[L_FoldGoes]', when)))))
	def made_of(first, texture, size, colour, lines):
		corner = lambda k: '<control type="image" id="%d"><width>%d</width><height>%d</height><texture%s%s colordiffuse="%s">lumen/%s</texture></control>' % (first + k, size, size, ' flipx="true"' if k & 1 else '', ' flipy="true"' if k & 2 else '', colour, texture)
		return ''.join(map(corner, range(4))) + ''.join('<control type="image" id="%d"><width>100</width><height>100</height><texture colordiffuse="%s">lumen/white.png</texture></control>' % (first + 4 + k, colour) for k in range(lines))
	veil = group(goes(100, 0, 180, 130), image(-960, 400, 3840, 150, 'lumen/grad_bottom.png'), image(-960, 550, 3840, 1100, 'lumen/white.png', 'FF000000'), when=AT_CARD)  # over Home's rows, which come a little later
	plate = '<control type="group" id="%d">%s%s%s</control>' % (FOLD,
		group(goes(25, 100, 200, 140, '!' + AT_CARD), goes(25, 0, 200, 140, AT_CARD), made_of(FOLD_FILLS, 'pill_corner.png', 32, LIT, 3)),
		group(goes(100, 0, 180, 120, '!' + AT_CARD), made_of(FOLD_RING, 'ring_tile_way.png', 32, WHITE, 4)),
		group(goes(0, 100, 90, 250), '<control type="label" id="%d"><width>900</width><height>64</height><font>L_MenuFocus</font><textcolor>%s</textcolor><aligny>center</aligny><label>$INFO[Window(Home).Property(lumen.fold.label)]</label></control>' % (FOLD_LABEL, INK)))  # not its own: the add-on gives it others
	line = lambda id, colour, name, more='': '<control type="label" id="%d"><left>40</left><top>262</top><width>1400</width><height>50</height><font>L_Header</font><textcolor>%s</textcolor><label>$INFO[Window(Home).Property(lumen.curtain.%s)]</label>%s</control>' % (id, colour, name, more)
	return '<include name="L_FoldPlate">%s%s%s</include>' % (veil, group(line(FOLD_CODE, '99FFFFFF', 'code', goes(0, 100, 180, 130)), line(FOLD_NAME, WHITE, 'name'), when='String.IsEqual(Window(Home).Property(lumen.curtain.at),ep)'), plate)


def includes():
	row = 'Control.HasFocus(3100)'
	turns = row + ' + [Container(3100).OnNext | Container(3100).OnPrevious]'  # not as the focus goes to the row's own buttons
	move = lambda start, end, time, when, delay='': '<animation effect="$PARAM[effect]" start="$PARAM[%s]" end="$PARAM[%s]" time="$PARAM[%s]"%s center="$PARAM[center]"%s reversible="false" condition="%s">Conditional</animation>' % (start, end, time, delay, OUT, when)
	return ('<includes><include name="L_SrcMove"><definition>%s%s</definition></include>' % (move('start', 'end', 'time', '$PARAM[on]', ' delay="$PARAM[delay]"'), move('end', 'start', 'back', '![$PARAM[on]]')) +
		'<include name="L_SrcBackdropMoves"><animation type="Conditional" condition="!String.IsEmpty(%s)"><effect type="fade" start="100" end="0" time="340" /></animation>' % (WIN % 'wait') +
		'<animation effect="fade" start="100" end="0" time="220" condition="%s">Conditional</animation></include>' % LEAVES +
		# Unfold: the texts of a row come from where the row was: 192 lower on the way down, and the row that closes on the way up from as much higher
		'<include name="L_SrcUnfolds">%s%s%s</include>' % (KEEPS_ON, anim('Focus', 'slide', '0,%d' % (OPEN - ROW), '0,0', 180, row + ' + Container(3100).OnNext', OUT), anim('Unfocus', 'slide', '0,-%d' % (OPEN - ROW), '0,0', 180, row + ' + Container(3100).OnPrevious', OUT)) +
		'<include name="L_SrcUnfoldText">%s%s</include>' % (anim('Focus', 'fade', 0, 100, 200, turns, ' delay="70"'), anim('Unfocus', 'fade', 100, 0, 100, turns)) +
		shelf_includes() + fold_plate() +
		''.join('<include name="L_SrcPicks%d">%s</include>' % (n, picks_of(*one)) for n, one in PICK_SETS.items()) + '<include name="L_SrcPicks">%s</include></includes>' % picks())


def main():
	for look, tail in LOOKS.items():
		open(os.path.join(XML, 'script-lumen-sources%s.xml' % tail), 'w', encoding='utf-8').write(HEAD % ABOUT[look] + pretty(window(look)))
	open(os.path.join(XML, 'Includes_LumenSources.xml'), 'w', encoding='utf-8').write(HEAD % "the source list's looks: how its rows and cards open" + pretty(includes()))
	print('ok')


if __name__ == '__main__':
	main()
