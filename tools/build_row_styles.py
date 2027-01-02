"""Generates skin.lumen/xml/Includes_LumenRowStyles.xml: the looks a row of Movies and TV Shows can have besides posters and wide cards.

Run: python3 tools/build_row_styles.py (build_home.py takes the expressions and the page's geometry from here: run it after)

Which row has which is in the skin string lumen_styles, "1102spine.1204bill": the row's id and its style, only of those that aren't as
they come (lumen/rowstyles.py, Manage rows). It is read as the skin loads, which it does again when it changes. Kodi reads this file only
when there is one (Includes.xml), before the one that says how it is without (Includes_LumenSlots.xml, build_home.py home_rows()): of two
expressions with one name it keeps the first. So who has no styles pays nothing for them.

A page of Home scrolls right as long as each row's group is as tall as the page's window (build_home.py). A row that takes more or less
room than ROW_HEIGHT has a gap after it, a group with nothing in it, while there is a row below (after, lumen/rowfiles.py): how far
it is from one row to the next is ROW_HEIGHT and that. A billboard and fact cards take the place of the hero, as they say the same:
while the focus is on them the page's rows are LIFT higher, and the hero is gone (bare). Then the window has to reach down to
the bottom of the screen from there, so all the groups are taller (tall).

A card that opens (unfold, spine) is Kodi's focusedlayout, which is wider than the itemlayout. Kodi changes the widths at once and draws the selected card over all
others, so nothing may be wider than its share at any moment (opens()): the edge between the card that closes and the one that opens travels, and the pictures of
both are zoomed to end at it. Their other edges, and all the other cards, stand still.
"""
import os
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

import fit_screens

fit_screens.plain_pages()  # they are read, or written, with the plain numbers of 1920x1080
from build_dialogs import had_focus  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'skin.lumen', 'xml', 'Includes_LumenRowStyles.xml')
SETTING = 'Skin.String(lumen_styles)'
LITE = 'Skin.HasSetting(lumen_lite)'
SLOTS, FIRST = 24, (1101, 1201)  # keep in sync with build_home.py and lumen/rowstyles.py
IDS = [first + n for first in FIRST for n in range(SLOTS)]
ROW_HEIGHT, PEEK = 440, 110  # build_home.py
LIFT = 380  # a bare row's title is this much higher
TALL, TALL_PEEK = 940, 500  # the page's window with a bare row in it: from there to the bottom of the screen; ROW_HEIGHT + TALL_PEEK
STYLES = {  # from one row to the next, the list's height
	'unfold': (440, 370), 'spine': (440, 370), 'bill': (780, 680), 'logo': (340, 220), 'facts': (450, 370), 'double': (560, 482), 'num': (440, 370),
	# a Top 10 whose numbers need cards of their own (lumen/rowstyles.py LOOKS): posters with them in the corner, on a strip; wide cards with them on the picture or in the corner, beside it, on a
	# strip; unfold and billboard with them beside and on a strip. No name may be in another's: they are looked for in one text
	'tab': (440, 370), 'slip': (440, 370), 'scene': (440, 310), 'broad': (440, 310), 'slat': (440, 310), 'opens': (440, 370), 'flap': (440, 370), 'bord': (780, 680)}
BARE = 'bill', 'facts', 'bord'
TOP10 = 'num', 'tab', 'slip', 'scene', 'broad', 'slat', 'opens', 'flap', 'bord'  # only a Top 10 can have these
AWAY = {'num': 170, 'broad': 150, 'opens': 170}  # how far the picture is from the card's left, for the number beside it
STRIP, WIDE_STRIP = 76, 150  # the one with the number on it; on a billboard
OPEN = 587  # as wide as a picture 330 tall is
TURN = 260  # ms: one card closes and the next one opens


def has(id, style=''):
	return 'String.Contains(%s,%s%s)' % (SETTING, id, style)


STYLED = '!String.IsEmpty(%s)' % SETTING
IS_TOP = '[%s]' % ' | '.join('String.Contains(%s,%s)' % (SETTING, style) for style in TOP10)
IS_TALL = '[%s]' % ' | '.join('String.Contains(%s,%s)' % (SETTING, style) for style in BARE)


def on(style):
	"""The focus is on a row that looks so. Kodi works each Control.HasFocus out once a frame, and doesn't ask the rest when it is false."""
	return ' | '.join('[Control.HasFocus(%d) + %s]' % (id, has(id, style)) for id in IDS)


def on_poster():
	return ' | '.join('[Control.HasFocus(%d) + %s]' % (id, has(id, 'poster') if id in FIRST else '!' + has(id)) for id in IDS)


def on_wide():
	return ' | '.join('[Control.HasFocus(%d) + %s]' % (id, '!' + has(id) if id in FIRST else has(id, 'wide')) for id in IDS)


def moved(way):
	return ' | '.join('Container(%d).%s' % (id, way) for id in IDS)


def param(name, value):
	return '<param name="%s" value=%s />' % (name, quoteattr(str(value)))


def use(name, when=None, **params):
	return '<include content="%s"%s>%s</include>' % (name, ' condition=%s' % quoteattr(when) if when else '', ''.join(param(k, v) for k, v in params.items()))


def anim(kind, effect, start, end, time, when=None, more=''):
	return '<animation effect="%s" start="%s" end="%s" time="%d" reversible="false"%s%s>%s</animation>' % (effect, start, end, time, more, ' condition=%s' % quoteattr(when) if when else '', kind)


OUTWARD = ' tween="cubic" easing="out"'


def there_and_back(at, by, time, effect='slide', at_rest='0,0'):
	return anim('Conditional', effect, at_rest, by, time, at, OUTWARD) + anim('Conditional', effect, by, at_rest, time, '![%s]' % at, OUTWARD)


def not_lite(name):
	"""An include doesn't know the parameters of the one it is in: it is given the row's id, which the conditions need."""
	return use(name, '!' + LITE, id='$PARAM[id]')


# --- What cards are made of ---------------------------------------------------------------------------------------------

P = 'ListItem.Property(%s)'
ID = '$PARAM[id]'
TO_TOP = '<onback condition="$EXP[L_ToTop] + !$EXP[L_CurtainHolds]">SetFocus($VAR[L_TopRow])</onback>'  # before the way to the page's tab (build_home.py hero_vars())
ON = 'Control.HasFocus(%s)' % ID


def box(x, y, w, h):
	return '<left>%d</left><top>%d</top><width>%d</width><height>%d</height>' % (x, y, w, h)


def vis(when):
	return '<visible>%s</visible>' % escape(when) if when else ''


def group(*parts, x=0, y=0, when=None):
	return '<control type="group">%s%s%s</control>' % ('<left>%d</left><top>%d</top>' % (x, y) if x or y else '', vis(when), ''.join(parts))


def image(x, y, w, h, texture, colour=None, when=None, border=None, mask=None, more=''):
	attrs = ''.join(' %s="%s"' % (k, v) for k, v in (('border', border), ('diffuse', mask and 'lumen/' + mask), ('colordiffuse', colour)) if v)
	return '<control type="image">%s<texture%s>%s</texture>%s%s</control>' % (box(x, y, w, h), attrs, texture, vis(when), more)


NO_POSTER, NO_SPINE, NO_WIDE = 'lumen/card_no_film.png', 'lumen/card_no_spine.png', 'lumen/card_no_wide.png'  # drawn where a title has none (make_textures.py nothing())


def picture(x, y, w, h, of, mask, how='arrives', id=ID):
	"""A picture of the title. how: 'arrives': it comes in over what is under it (Includes_Lumen.xml L_PicArrives); 'stays': the same in the card with the focus, which Kodi makes anew: what
	was there already is there at once; 'plain': for what is only seen while something moves. All cards of a list that is read again are made anew: L_PicAgain."""
	none = '' if of != 'poster' else NO_SPINE if mask == 'mask_spine.png' else NO_POSTER
	of = '$VAR[L_CardStill]' if of == 'fanart' else '$INFO[%s]' % (P % of)  # an episode's own in Continue Watching (Includes_Lumen.xml)
	return ('<control type="image">%s%s<texture background="true" diffuse="lumen/%s"%s>%s</texture></control>' % (
		box(x, y, w, h), '<aspectratio scalediffuse="false">scale</aspectratio>' if how == 'plain' else '<include>L_PicArrives</include>', mask, ' fallback="%s"' % none if none else '', of) +
		(use({'stays': 'L_PicStays', 'arrives': 'L_PicAgain'}[how], id=id, left=x, top=y, w=w, h=h, mask=mask, none=none, picture=of) if how != 'plain' else ''))


def blank(x, y, w, h, mask):
	"""Under a picture that may still be missing."""
	return image(x, y, w, h, 'lumen/white.png', '1FFFFFFF', mask=mask)


def words(x, y, w, h, font, text, colour='FFFFFFFF', align='left', aligny='center', when=None, more='', lines=False):
	return '<control type="%s">%s<align>%s</align><aligny>%s</aligny><font>%s</font><textcolor>%s</textcolor><label>%s</label>%s%s</control>' % (
		'textbox' if lines else 'label', box(x, y, w, h), align, aligny, font, colour, text, vis(when), more)


NAME = '$INFO[ListItem.Label]'
SHADED = '<shadowcolor>99000000</shadowcolor>'
FACTS = '$INFO[ListItem.Property(label2),,  •  ]$INFO[ListItem.Property(genre),,  •  ]$INFO[ListItem.Property(rating),TMDb ,]$INFO[ListItem.Property(mins),  •  , $LOCALIZE[31810]]'


def logo(x, y, w, h, align='left', aligny='bottom', font='L_Header'):
	"""The title's logo, or its name."""
	return ('<control type="image">%s<aspectratio align="%s" aligny="%s">keep</aspectratio><texture background="true">$INFO[%s]</texture></control>' % (box(x, y, w, h), align, aligny, P % 'clearlogo') +
	        words(x, y, w, h, font, NAME, align=align, aligny=aligny, when='!%s + !%s' % (P % 'clearlogo', P % 'tile'), more=SHADED))


def bar(x, y, w):
	"""How much of it was watched."""
	return ('<control type="progress">%s<texturebg border="4" colordiffuse="59FFFFFF">lumen/bar.png</texturebg><midtexture border="4" colordiffuse="FFFFFFFF">lumen/bar.png</midtexture><info>%s</info>%s</control>' % (
		box(x, y, w, 8), P % 'percent', vis(P % 'percent')))


def chip(x, y, w, of, font='L_SrcL2', when=None):
	"""A small dark label over a picture."""
	when = when or P % of
	return image(x, y, w, 40, 'lumen/chip9.png', 'E60B0B0F', when, 9) + words(x - 3, y, w + 6, 40, font, '$INFO[%s]' % (P % of), align='center', when=when)


def lit(plain, bright):
	"""What is another colour on the card with the focus."""
	return plain + group(not_lite('L_Lights'), bright, when=ON)


def corner(right, y=20, big=False):
	"""Its place in a Top 10 on a tab in the picture's corner, at the right, as its marks are at the left (lumen/cards.py: corner). (a card's, the selected one's)"""
	if not big:  # the number is in the picture (make_textures.py places())
		of = lambda on: image(right - 78, y, 78, 78, 'lumen/card_tab_$INFO[%s]%s.png' % (P % 'corner', on))
		return group(of(''), when=P % 'corner'), group(lit(of(''), of('_on')), when=P % 'corner')
	side = 150
	of = lambda ground, ink: image(right - side, y, side, side, 'lumen/card_tab_big.png', ground) + words(right - side, y, side, side, 'L_SrcPick', '$INFO[%s]' % (P % 'corner'), ink, 'center')
	plain = of('E60B0B0F', 'FFFFFFFF')
	return group(plain, when=P % 'corner'), group(lit(plain, of('FFFFFFFF', 'FF141418')), when=P % 'corner')


def on_picture(x, w, bottom, shade=None):
	"""Its place, large, on the lower right of a wide picture, whose logo is at the left (rank)."""
	if shade == 'grad_rank_wide.png':
		return image(x, bottom - 140, w, 140, 'lumen/grad_rank_wide_$INFO[%s].png' % (P % 'rank'), when=P % 'rank')
	return group((image(x, bottom - 140, w, 140, 'lumen/' + shade) if shade else '') + words(x + w - 220, bottom - 137, 200, 120, 'L_Rank', '$INFO[%s]' % (P % 'rank'), align='right', aligny='bottom', more='<shadowcolor>B3000000</shadowcolor>'), when=P % 'rank')


def strip(h, wide=STRIP, big=False):
	"""Its place on a strip at the card's left side, so that nothing is over the picture. (a card's, the selected one's)"""
	of = lambda ground, ink: image(20, 20, wide, h, 'lumen/card_left_big.png' if big else 'lumen/mask_poster_left.png', ground, border=32 if big else 24) + words(20, 20, wide, h, 'L_Initial' if big else 'L_SrcNum', '$INFO[%s]' % (P % 'rank'), ink, 'center')
	return of('FF26262B', 'FFD9D9DD'), lit(of('FF26262B', 'FFD9D9DD'), of('FFFFFFFF', 'FF141418'))


def beside(x, y, w, h):
	"""Its place, as large as the picture, the right side behind that. (a card's, the selected one's)"""
	of = lambda on: image(x, y, w, h, 'lumen/place_$INFO[%s]%s.png' % (P % 'rank', '_on' if on else ''), when=P % 'rank' + (' + ' + ON if on else ''), more=not_lite('L_Lights') if on else '')
	return of(False), of(False) + of(True)


def tile(x, y, w, h, mask, font='L_Header', only=('dark', 'name')):
	"""A genre: its name over the picture, dim. only: these parts of it."""
	return ((image(x, y, w, h, 'lumen/white.png', '99000000', P % 'tile', mask=mask) if 'dark' in only else '') +
		(words(x + 10, y, w - 20, h, font, NAME, align='center', when=P % 'tile', more=SHADED, lines=True) if 'name' in only else ''))


def extras(*parts):
	"""Most cards have none of these: one question instead of many, each frame."""
	return group(*parts, when=P % 'extra')


def marks(**params):
	return extras(use('L_DlBadge', **params))


def dim(w, h, mask):
	return use('L_CardDim', id=ID, w=w, h=h, mask=mask)


def settle(w, h, mask, dark='47000000'):
	return use('L_CardSettle', id=ID, w=w, h=h, mask=mask, dark=dark)


def shadow(w, h, texture):
	return use('L_CardShadow', id=ID, w=w + 80, h=h + 80, texture=texture)


def grows(zoom, x, y, mid):
	return use('L_CardGlide', zoom=zoom, center='%d,%d' % (x, y), mid=mid, id=ID)


# the middle of the selected card, which dips around it as OK is pressed (Includes_Lumen.xml L_CardPressed)
MIDDLE = {'unfold': '313,185', 'spine': '313,185', 'bill': '800,340', 'logo': '170,105', 'facts': '315,185', 'double': '90,125', 'num': '130,185',
	'tab': '130,185', 'slip': '168,185', 'scene': '220,132', 'broad': '220,132', 'slat': '258,132', 'opens': '313,185', 'flap': '351,185', 'bord': '800,340'}  # from where its picture is (AWAY)

POSTER = 20, 20, 220, 330
a_poster = lambda how='arrives': blank(*POSTER, 'mask_poster.png') + picture(*POSTER, 'poster', 'mask_poster.png', how)
NAMED = '<include>L_PosterExtras</include><include>L_PosterBare</include>'  # what a few posters have on them, and the name of a title without one


def its_name(x, y, w, h, when=''):
	"""The same name, on a card of another size than L_PosterBare's or without a number over it."""
	return words(x, y, w, h, 'L_Small', '$INFO[%s]' % (P % 'bare'), 'FFC9C8CE', 'center', 'top', P % 'bare' + when, lines=True)


ROW_ITSELF = '%s + !%s' % (P % 'more', P % 'tile')  # the card See all, not a genre's


MORE_GROUND = 'FF2B2B32'  # make_textures.py more_card()


def see_all(x, y, w, h, mask, large=False, only=('ground', 'mark', 'name')):
	"""The card See all of a shape other than a poster's (make_textures.py more_card()), which has no picture of its own: the same arrow and words in the middle of it. large: a billboard's, with the
	name of the row below, as its words at the top of the page are gone. only: these parts of it."""
	_, top, size, _ = arrow_at(x, y, w, h)
	mid = top + size // 2
	said = mid + (132 if large else 68 if h < 200 else 74)  # the middle of the words
	return group(image(x, y, w, h, 'lumen/white.png', MORE_GROUND, mask=mask) if 'ground' in only else '',
		image(x + (w - size) // 2, top, size, size, 'lumen/card_more.png') + words(x + 20, said - 45, w - 40, 90, 'L_Title' if large else 'L_SrcL1', '$LOCALIZE[31375]', 'FFFFFFFF' if large else 'E6FFFFFF', 'center') if 'mark' in only else '',
		words(x + 20, said + 46, w - 40, 40, 'L_Meta', NAME, 'B3FFFFFF', 'center') if large and 'name' in only else '', when=ROW_ITSELF)


def arrow_at(x, y, w, h):
	"""Where its arrow is: x, y, width, height."""
	size, up = (128, 84) if h > 600 else (80, 24) if h < 200 else (80, 26) if h < 300 else (80, 22)  # the last: on a poster
	return x + (w - size) // 2, y + h // 2 - up - size // 2, size, size


# --- The cards: (a card, the selected one, how far from one to the next, how wide the selected one is) ----------------------


STEPPED = '%s + [Container(%s).OnNext | Container(%s).OnPrevious]' % (ON, ID, ID)  # along the row, not into it


def turn(kind, way, *effects):
	return '<animation type="%s" reversible="false" condition="%s">%s</animation>' % (kind, escape('%s + Container(%s).%s' % (ON, ID, way)), ''.join(
		'<effect type="%s" start="%s" end="%s" time="%d"%s%s />' % (effect, start, end, time, OUTWARD if start != end else '', more) for effect, start, end, time, more in effects))


# first of a control's animations: Kodi stops the first Focus one as the focus goes on, whatever its condition says. So the ones after it go on to their
# end: with a second key before that, the card goes on opening while it closes already, instead of being all open for a moment
KEEPS_ON = anim('Focus', 'fade', 100, 100, 1, 'false')


CLOSED = {}  # how wide: its include


def turn_includes(narrow, OPEN=OPEN, card=None, tag=''):
	"""L_Turns<narrow>: the open picture grows out of the closed card's width, and shrinks to it. To the right (OnNext) the edge that moves is the left one of the card that
	opens and the right one of the card that closes; to the left the other way round. L_Rides<narrow>: what keeps its size goes with the left edge.
	By the time a card closes to the left Kodi has already put it where it will be, further right. So L_Shuts<narrow> has the open picture a second time, only for that, as much
	further left; not the first one moved there, as Kodi cuts at the list's edge what is beyond it before it is moved."""
	card = card or open_card('plain')
	by, thin = OPEN - narrow, '%.3f,100' % (100 * narrow / OPEN)
	center = lambda x: ' center="%d,0"' % x
	gone = 'fade', 100, 0, 40, ' delay="%d"' % (TURN - 40)  # under the closed card by then, whose corners are rounder
	hidden = 'fade', 0, 0, TURN, ''
	grows = lambda x: turn('Focus', 'OnNext', ('zoom', thin, '100,100', TURN, center(x + OPEN))) + turn('Focus', 'OnPrevious', ('zoom', thin, '100,100', TURN, center(x)))
	of = lambda name, what: '<include name="L_%s%d%s"><definition>%s</definition></include>' % (name, narrow, tag, what)
	return (of('Turns', KEEPS_ON + turn('Unfocus', 'OnNext', ('zoom', '100,100', thin, TURN, center(20)), gone) + turn('Unfocus', 'OnPrevious', hidden) + grows(20)) +
		of('Shuts', group(anim('Focus', 'fade', 0, 0, 1), turn('Unfocus', 'OnPrevious', ('zoom', '100,100', thin, TURN, center(20 - by + OPEN)), gone), turn('Unfocus', 'OnNext', hidden), grows(20 - by),
			group(card, x=-by), when=ON)) +
		of('Rides', KEEPS_ON + turn('Unfocus', 'OnPrevious', ('slide', '-%d,0' % by, '0,0', TURN, '')) + turn('Focus', 'OnNext', ('slide', '%d,0' % by, '0,0', TURN, ''))))


def open_card(how='stays', numbers=True, strip=False):
	"""numbers: a Top 10's place can be on it; strip: it goes on at the left with a strip."""
	mask, left = ('mask_open_right.png', 'white.png') if strip else ('mask_open.png', 'mask_poster_left.png')
	return (('' if strip else shadow(OPEN, 330, 'shadow_open.png')) + blank(20, 20, OPEN, 330, mask) + image(20, 20, OPEN, 330, 'lumen/white.png', 'FF26262B', mask=mask) +
		picture(20, 20, OPEN, 330, 'fanart', mask, how) + group(picture(20, 20, 220, 330, 'poster', left, how), when='!' + P % 'fanart') +
		group(not_lite('L_OpenWords'),
			extras(on_picture(20, OPEN, 350, 'grad_rank_open.png')) if numbers else '',
			group(logo(46, 210, 330, 110), when=P % 'fanart'), words(262, 20, 320, 330, 'L_Header', NAME, when='!' + P % 'fanart'),
			bar(46, 328, 535), extras(tile(20, 20, OPEN, 330, mask), chip(382, 290, 210, 'badge'), corner(20 + OPEN)[1] if numbers else '')) +
		settle(OPEN, 330, mask))


def opens(closed, narrow, mask, card=None, wide=OPEN, marked=None, near=None, keep=CLOSED, tag=''):
	"""A card that opens into its wide picture, or another (card, wide; the Music tab's: build_music.py, which keeps what is written once itself). closed: what is seen of it closed, which goes with the picture's left edge and dissolves in it; narrow: how wide that is."""
	keep['%d%s' % (narrow, tag) if tag else narrow] = closed_include(narrow, closed, mask, tag)
	return (group(not_lite('L_Turns%d%s' % (narrow, tag)), card or open_card()) + not_lite('L_Shuts%d%s' % (narrow, tag)) +
		group(not_lite('L_Rides%d%s' % (narrow, tag)), not_lite('L_Closed%d%s' % (narrow, tag)), marks() if marked is None else marked) + (nearby() if near is None else near))


def closed_include(narrow, closed, mask, tag=''):
	"""Over the open picture, and only seen while it opens or closes. Reversible: closed again half way, it comes back from as far as it was gone."""
	return ('<include name="L_Closed%d%s"><definition>' % (narrow, tag) + group('<animation effect="fade" start="100" end="0" delay="40" time="180" condition="%s">Focus</animation>' % escape(STEPPED),
		anim('Unfocus', 'fade', 0, 100, 160, STEPPED, ' delay="60"'),
		group(anim('Focus', 'fade', 0, 0, 1, '![%s]' % STEPPED), closed, settle(narrow, 330, mask)), when=ON) + '</definition></include>')


def nearby():
	"""The wide pictures of the cards at both sides, a dot each that isn't seen: Kodi has them loaded then when one of them opens."""
	return group(*('<control type="image">%s<texture background="true" colordiffuse="01FFFFFF">$INFO[Container(%s).ListItem(%d).Property(%s)]</texture>%s</control>' % (box(24, 24, 1, 1), ID, n, what, vis('!Container(%s).ListItem(%d).Property(still)' % (ID, n)) if what == 'fanart' else '') for n in (1, -1) for what in ('fanart', 'still')), when=ON)


AHEAD = not_lite('L_PosterAhead')  # in a selected card that shows no poster: it becomes one as its full list opens


def unfold():
	number, lit_one = corner(240)
	return (a_poster() + bar(36, 330, 188) + extras(NAMED, number) + dim(220, 330, 'mask_poster.png') + marks(),
	        opens(a_poster('plain') + extras(NAMED, lit_one), 220, 'mask_poster.png'), 248, 248 + OPEN - 220)


BARE_NAME = its_name(33, 262, 194, 80)
right_poster = lambda how='arrives': blank(*POSTER, 'mask_poster_right.png') + picture(*POSTER, 'poster', 'mask_poster_right.png', how)  # it goes on at the left


def number_opens():
	"""Unfold with the number beside the picture, whose left edge it goes with."""
	number, lit_one = beside(0, 80, 230, 270)
	at = AWAY['opens']
	return (number + group(a_poster(), extras(BARE_NAME), dim(220, 330, 'mask_poster.png'), marks(), x=at),
	        group(not_lite('L_Rides220top'), lit_one) + group(opens(a_poster('plain') + extras(BARE_NAME), 220, 'mask_poster.png', open_card(numbers=False), tag='top'), x=at), 410, 410 + OPEN - 220)


def strip_opens():
	"""Unfold with the number on a strip."""
	number, lit_one = strip(330)
	return (number + group(right_poster(), extras(BARE_NAME), dim(220, 330, 'mask_poster_right.png'), marks(), x=STRIP),
	        group(not_lite('L_Rides220side'), lit_one) + group(opens(right_poster('plain') + extras(BARE_NAME), 220, 'mask_poster_right.png', open_card(numbers=False, strip=True), tag='side'), x=STRIP), 324, 324 + OPEN - 220)


def spine():
	# Its name runs up it: a label turned around its middle. Kodi cuts a text at the list's edge as if it weren't turned, which takes the beginning of the first spine's.
	# So it is there twice, in the same place: one as it is, and one that begins further right and is moved back. What one lacks at an edge the other has
	mask = 'mask_spine.png'
	name = lambda x: group('<animation effect="rotate" start="90" end="90" center="%d,185" time="1" condition="true">Conditional</animation>' % (81 + x), words(x - 69, 160, 300, 50, 'L_MenuFocus', NAME))
	# A row's other cards have it as a picture (lumen/sheets.py), which needs neither: as_spine()
	names = group(name(0), group('<animation effect="slide" start="0,0" end="-72,0" time="1" condition="true">Conditional</animation>', name(72)), when='!' + P % 'more')
	side = lambda how='arrives': blank(20, 20, 122, 330, mask) + picture(20, 20, 122, 330, 'poster', mask, how) + SPINE_DARK + names
	return side() + dim(122, 330, mask) + marks(), opens(side('plain'), 122, mask), 138, 138 + OPEN - 122


SPINE_DARK = image(20, 20, 122, 330, 'lumen/white.png', '8C000000', '!' + P % 'more', mask='mask_spine.png')


def as_spine(card):
	"""A spine of a row: the dark under its name is a colour of its poster (L_DimSpine), and the name a picture, where the add-on made one."""
	start, end = card.index(SPINE_DARK), card.index(dim(122, 330, 'mask_spine.png'))
	names = card[start + len(SPINE_DARK):end]
	assert names.startswith('<control type="group"><visible>!%s</visible>' % (P % 'more'))
	return (card[:start].replace('1FFFFFFF', '0EFFFFFF') + use('L_SpineDark', LITE) +  # Lite has no colours that change
		'<control type="image">%s<texture background="true">$INFO[%s]</texture></control>' % (box(56, 35, 50, 300), P % 'spine') + names.replace(vis('!' + P % 'more'), vis('!%s + !%s' % (P % 'more', P % 'spine')), 1) + card[end:])


def on_bill():
	"""Its place in a Top 10, large, on a billboard."""
	return (words(1128, 368, 400, 300, 'L_SrcBig', '$INFO[%s]' % (P % 'rank'), align='right', aligny='bottom', when=P % 'rank', more='<shadowcolor>B3000000</shadowcolor>') +
		image(1150, 164, 378, 444, 'lumen/place_big_$INFO[%s].png' % (P % 'big'), when=P % 'big'))


def bill(side=0):
	"""side: how wide the strip with the number is, at the picture's left."""
	w, h = 1560 - side, 640
	mask, x = ('mask_bill_right.png', 20 + side) if side else ('mask_bill.png', 20)
	card = lambda how='arrives': blank(x, 20, w, h, mask) + image(x, 20, w, h, NO_WIDE, when=P % 'nofanart', mask=mask) + picture(x, 20, w, h, 'fanart', mask, how)
	text = group(not_lite('L_BillWords'),
		image(x, 20, w, h, 'lumen/bill_left.png', mask=mask),
		logo(x + 56, 260, 700, 170, font='L_Title'), words(x + 56, 452, 1100, 40, 'L_Meta', FACTS, 'E6FFFFFF'),
		words(x + 56, 500, 920, 93, 'L_Plot', '$INFO[%s]' % (P % 'plot'), 'CCFFFFFF', aligny='top'), bar(x + 56, 628, 600), when='!' + P % 'more')
	more = words(20, 20, 1560, h, 'L_Title', NAME, align='center', when=P % 'tile') + see_all(x, 20, w, h, mask, large=True)
	mark = marks(left=x + 16, top=36, es_left=x + 74, es_top=40)
	if side:
		number, lit_one = strip(h, side, True)
	else:  # on the picture (rank), its outline as tall as two thirds of it (big), or in the corner. The digits of a text of 250 end 60 above its lower edge
		tab, lit_tab = corner(1580, big=True)
		number, lit_one = extras(on_bill(), tab), extras(on_bill(), lit_tab)
	dark = lambda what: group(what, x=side) if side else what
	return (card() + more + (number if side else '') + dark(dim(w, h, mask)) + ('' if side else number) + mark,
	        card('stays') + text + more + extras(chip(1340, 44, 210, 'badge')) + dark(settle(w, h, mask)) + lit_one + mark + AHEAD, 1588, 1588)


def logos():
	w, h, mask = 300, 170, 'mask_logo.png'
	ground = lambda how='arrives': image(20, 20, w, h, 'lumen/white.png', 'FF26262B', mask=mask) + picture(20, 20, w, h, 'bar', mask, how)
	on_it = lambda: group(logo(50, 45, 240, 120, 'center', 'center'), when='!' + P % 'more') + see_all(20, 20, w, h, mask)
	extra = lambda: bar(40, 172, 260) + extras(tile(20, 20, w, h, mask), chip(65, 142, 210, 'badge'))
	return (ground() + on_it() + extra() + dim(w, h, mask) + marks(),
	        group(grows(105, 170, 100, MIDDLE['logo']), shadow(w, h, 'shadow_landscape.png'), ground('stays'),
	              group(not_lite('L_LogoPicture'), picture(20, 20, w, h, 'fanart', mask, 'stays'), image(20, 20, w, h, 'lumen/white.png', '66000000', mask=mask)), on_it(), extra(), settle(w, h, mask), marks(), AHEAD), 328, 328)


FACTS_PANEL = image(240, 20, 370, 330, 'lumen/card_right.png', 'FF1C1C21', border=24)


def fact_lines(ink):
	return (words(262, 36, 330, 40, 'L_Header', NAME) + words(262, 78, 330, 30, 'L_Small', '$INFO[ListItem.Property(label2),,  •  ]$INFO[ListItem.Property(rating),TMDb ,]', 'D9FFFFFF') +
		words(262, 108, 330, 30, 'L_Small', '$INFO[%s]' % (P % 'genre'), '99FFFFFF') + words(262, 146, 340, 160, 'L_Small', '$INFO[%s]' % (P % 'brief'), ink, aligny='top'))


def facts():
	def card(ink, lit='', how='arrives'):
		return (FACTS_PANEL + lit + blank(*POSTER, 'mask_poster_left.png') + picture(*POSTER, 'poster', 'mask_poster_left.png', how) + fact_lines(ink) +
			bar(262, 326, 326) + extras('<include>L_PosterExtras</include>'))
	return (card('A6FFFFFF') + dim(590, 330, 'mask_facts.png') + marks(),
	        card('D9FFFFFF', image(240, 20, 370, 330, 'lumen/card_right.png', 'FF33333A', ON, 24), 'stays') + settle(590, 330, 'mask_facts.png') + marks(), 618, 618)


def as_sheet(card):
	"""A fact card of a row: its text, and the panel under it, as the one picture that the add-on made of them (lumen/sheets.py), where it did."""
	lines = fact_lines('A6FFFFFF')
	assert card.startswith(FACTS_PANEL) and card.count(lines) == 1
	return (group(FACTS_PANEL, lines, when='!' + P % 'sheet') + group(FACTS_PANEL.replace('</texture></control>', '</texture><include>L_BlankGoes</include></control>'), picture(240, 20, 370, 330, 'sheet', 'mask_card_right.png'), when=P % 'sheet') +
		card[len(FACTS_PANEL):].replace(lines, ''))


def double():
	w, h, mask = 140, 210, 'mask_poster_small.png'
	card = lambda how='arrives': (blank(20, 20, w, h, mask) + picture(20, 20, w, h, 'poster', mask, how) + extras(its_name(24, 156, 132, 52), tile(20, 20, w, h, mask, 'L_SrcL1')))
	mark = marks(left=17, top=17, size=52, es_left=62, es_top=22, es_h=44, es_w=68, es_wide=94, es_font='L_SrcL2')
	return card() + dim(w, h, mask) + mark, group(grows(106, 90, 110, MIDDLE['double']), card('stays'), settle(w, h, mask), mark), 160, 160


def num():
	number, lit_one = beside(0, 80, 230, 270)
	mark = extras(BARE_NAME, use('L_DlBadge'))
	return (number + group(a_poster(), dim(220, 330, 'mask_poster.png'), mark, x=AWAY['num']),
	        lit_one + group(group(grows(105, 130, 100, MIDDLE['num']), shadow(220, 330, 'shadow_poster.png'), a_poster('stays'), settle(220, 330, 'mask_poster.png'), mark), x=AWAY['num']), 410, 410)


def tab():
	number, lit_one = corner(240)
	return (a_poster() + extras(BARE_NAME) + dim(220, 330, 'mask_poster.png') + extras(number) + marks(),
	        group(grows(105, 130, 100, MIDDLE['tab']), shadow(220, 330, 'shadow_poster.png'), a_poster('stays'), extras(BARE_NAME), settle(220, 330, 'mask_poster.png'), extras(lit_one), marks()), 248, 248)


def slip():
	number, lit_one = strip(330)
	rest = lambda how, over: group(right_poster(how), extras(BARE_NAME), over, marks(), x=STRIP)
	return (number + rest('arrives', dim(220, 330, 'mask_poster_right.png')),
	        group(grows(105, 168, 100, MIDDLE['slip']), shadow(220 + STRIP, 330, 'shadow_poster.png'), rest('stays', settle(220, 330, 'mask_poster_right.png')), lit_one), 324, 324)


def wide_card(how='arrives', mask='mask_landscape.png'):
	"""As L_LandscapeCard (Includes_Lumen.xml), of a film or a show."""
	return (blank(20, 20, 400, 225, mask) + image(20, 20, 400, 225, 'lumen/card_no_still.png', when=P % 'nofanart', mask=mask) + picture(20, 20, 400, 225, 'fanart', mask, how) +
		'<control type="image">%s<aspectratio align="left" aligny="bottom">keep</aspectratio><texture background="true">$INFO[%s]</texture></control>' % (box(40, 135, 200, 70), P % 'clearlogo') +
		see_all(20, 20, 400, 225, mask) + words(22, 258, 396, 34, 'L_Card', '$VAR[L_CardCaption]'))


def scene():
	(number, lit_one), mask = corner(420), 'mask_landscape.png'
	large = on_picture(20, 400, 245, 'grad_rank_wide.png')
	return (wide_card() + extras(large) + dim(400, 225, mask) + extras(number) + marks(),
	        group(grows(104, 220, 132, MIDDLE['scene']), shadow(400, 225, 'shadow_landscape.png'), wide_card('stays'), extras(large), settle(400, 225, mask), extras(lit_one), marks(), AHEAD), 428, 428)


def broad():
	(number, lit_one), mask, at = beside(22, 27, 186, 218), 'mask_landscape.png', AWAY['broad']
	return (number + group(wide_card(), dim(400, 225, mask), marks(), x=at),
	        lit_one + group(group(grows(104, 220, 132, MIDDLE['broad']), shadow(400, 225, 'shadow_landscape.png'), wide_card('stays'), settle(400, 225, mask), marks(), AHEAD), x=at), 428 + at, 428 + at)


def slat():
	(number, lit_one), mask = strip(225), 'mask_landscape_right.png'
	rest = lambda how, over: group(wide_card(how, mask), over, marks(), x=STRIP)
	return (number + rest('arrives', dim(400, 225, mask)),
	        group(grows(104, 258, 132, MIDDLE['slat']), shadow(400 + STRIP, 225, 'shadow_landscape.png'), rest('stays', settle(400, 225, mask)), lit_one, AHEAD), 428 + STRIP, 428 + STRIP)


CARDS = {'unfold': unfold, 'spine': spine, 'bill': bill, 'logo': logos, 'facts': facts, 'double': double, 'num': num,
	'tab': tab, 'slip': slip, 'scene': scene, 'broad': broad, 'slat': slat, 'opens': number_opens, 'flap': strip_opens, 'bord': lambda: bill(WIDE_STRIP)}
# the selected card of those that open, all open: for a page that draws it where it stands
STANDS = {'unfold': lambda: open_card() + marks(), 'spine': lambda: open_card() + marks(),
	'opens': lambda: beside(0, 80, 230, 270)[1] + group(open_card(numbers=False), marks(), x=AWAY['opens']), 'flap': lambda: strip(330)[1] + group(open_card(numbers=False, strip=True), marks(), x=STRIP)}


# --- The selected card, taken apart ------------------------------------------------------------------------------------

POSTER_NAME = extras(tile(*POSTER, '', only=['name']))


def as_poster(name):
	"""The title of a card of that look as its poster, or See all as its own: there only the ground, when its arrow goes along by itself (apart(), mark). A genre without its name (POSTER_NAME), which goes along too."""
	own = picture(*POSTER, 'poster', 'mask_poster.png', 'plain')
	if 'mark' in apart(name):
		own = group(own, when='![%s]' % ROW_ITSELF) + group(image(*POSTER, 'lumen/white.png', MORE_GROUND, mask='mask_poster.png'), when=ROW_ITSELF)
	return own + extras(tile(*POSTER, 'mask_poster.png', only=['dark']), BARE_NAME)


def apart(name):
	"""The selected card of a look, standing still, in the parts that go their own way as it becomes a poster, between its row and the full list (build_info_moves.py Shape). All from its picture's corner, which is at 20, 20,
	and with no more than is seen of it then: {closes: its wide picture, whose right edge closes; panel: what closes behind the poster; stays: what is a poster's shape already; words: on it; corner, beside, strip, place: its
	place in a Top 10, on the picture, beside it, or that on a strip; mark: the arrow and words of See all, named: the row's name below them; tiled: a genre's name}."""
	side = {'slip': STRIP, 'slat': STRIP, 'flap': STRIP, 'bord': WIDE_STRIP}.get(name, 0)
	if side:
		big, h = name == 'bord', {'slat': 225, 'bord': 640}.get(name, 330)
		on_strip = dict(strip=image(20, 20, side, h, 'lumen/card_left_big.png' if big else 'lumen/mask_poster_left.png', 'FFFFFFFF', border=32 if big else 24),
			place=words(20, 20, side, h, 'L_Initial' if big else 'L_SrcNum', '$INFO[%s]' % (P % 'rank'), 'FF141418', 'center'))
	else:
		on_strip = {}
	next_to = lambda x, *place: dict(beside=image(place[0] - x, *place[1:], 'lumen/place_$INFO[%s]_on.png' % (P % 'rank'), when=P % 'rank'))
	tab_ = lambda right, side=78, font='L_PageTitle', texture='card_tab.png': group(image(right - side, 20, side, side, 'lumen/' + texture, 'FFFFFFFF') + words(right - side, 20, side, side, font, '$INFO[%s]' % (P % 'corner'), 'FF141418', 'center'), when=P % 'corner')
	on_tab = lambda right: dict(corner=tab_(right))
	if name in ('unfold', 'spine', 'opens', 'flap'):
		mask, left = ('mask_open_right.png', 'white.png') if side else ('mask_open.png', 'mask_poster_left.png')
		numbers = name in ('unfold', 'spine')
		return dict(closes=image(20, 20, OPEN, 330, 'lumen/white.png', 'FF26262B', mask=mask) + picture(20, 20, OPEN, 330, 'fanart', mask, 'plain') + extras(tile(20, 20, OPEN, 330, mask, only=['dark'])), tiled=extras(tile(20, 20, OPEN, 330, mask, only=['name'])),
			stays=group(picture(*POSTER, 'poster', left, 'plain'), when='!' + P % 'fanart'),
			words=group(logo(46, 210, 330, 110), when=P % 'fanart') + words(262, 20, 320, 330, 'L_Header', NAME, when='!' + P % 'fanart') + bar(46, 328, 535) +
				extras(on_picture(20, OPEN, 350, 'grad_rank_open.png') if numbers else '', chip(382, 290, 210, 'badge')) + marks(),
			**(on_tab(20 + OPEN) if numbers else next_to(AWAY['opens'], 0, 80, 230, 270) if name == 'opens' else {}), **on_strip)
	if name in ('wide', 'scene', 'broad', 'slat'):
		mask = 'mask_landscape_right.png' if side else 'mask_landscape.png'
		return dict(closes=image(20, 20, 400, 225, 'lumen/white.png', 'FF1F1F1F', mask=mask) + picture(20, 20, 400, 225, 'fanart', mask, 'plain').replace('<texture ', '<texture fallback="lumen/card_no_still.png" ') + see_all(20, 20, 400, 225, mask, only=['ground']), mark=see_all(20, 20, 400, 225, mask, only=['mark']),
			words='<control type="image">%s<aspectratio align="left" aligny="bottom">keep</aspectratio><texture background="true">$INFO[%s]</texture></control>' % (box(40, 135, 200, 70), P % 'clearlogo') +
				(image(350, 22, 68, 68, 'lumen/badge_check.png', when=P % 'watched') + bar(40, 220, 360) if name == 'wide' else '') + words(22, 258, 396, 34, 'L_Card', '$VAR[L_CardCaption]') +
				(extras(on_picture(20, 400, 245, 'grad_rank_wide.png')) if name == 'scene' else '') + marks(**({'show': '!String.IsEqual(ListItem.Property(dbtype),episode)'} if name == 'wide' else {})),
			**(on_tab(420) if name == 'scene' else next_to(AWAY['broad'], 22, 27, 186, 218) if name == 'broad' else {}), **on_strip)
	if name == 'logo':
		w, h, mask = 300, 170, 'mask_logo.png'
		return dict(closes=image(20, 20, w, h, 'lumen/white.png', 'FF26262B', mask=mask) + group(picture(20, 20, w, h, 'bar', mask, 'plain'), when='!' + P % 'fanart') + picture(20, 20, w, h, 'fanart', mask, 'plain') +
				image(20, 20, w, h, 'lumen/white.png', '66000000', mask=mask) + see_all(20, 20, w, h, mask, only=['ground']) + extras(tile(20, 20, w, h, mask, only=['dark'])), tiled=extras(tile(20, 20, w, h, mask, only=['name'])), mark=see_all(20, 20, w, h, mask, only=['mark']),
			words=group(logo(50, 45, 240, 120, 'center', 'center'), when='!' + P % 'more') + bar(40, 172, 260) + extras(chip(65, 142, 210, 'badge')) + marks())
	if name in ('bill', 'bord'):
		w, h, mask = 1560 - side, 640, 'mask_bill_right.png' if side else 'mask_bill.png'
		return dict(closes=image(20, 20, w, h, 'lumen/white.png', 'FF1F1F1F', mask=mask) + image(20, 20, w, h, NO_WIDE, when=P % 'nofanart', mask=mask) + picture(20, 20, w, h, 'fanart', mask, 'plain') + image(20, 20, w, h, 'lumen/bill_left.png', when='!' + P % 'more', mask=mask) + see_all(20, 20, w, h, mask, True, ['ground']), mark=see_all(20, 20, w, h, mask, True, ['mark']), named=see_all(20, 20, w, h, mask, True, ['name']),
			words=group(logo(76, 260, 700, 170, font='L_Title'), words(76, 452, 1100, 40, 'L_Meta', FACTS, 'E6FFFFFF'), words(76, 500, 920, 93, 'L_Plot', '$INFO[%s]' % (P % 'plot'), 'CCFFFFFF', aligny='top'), bar(76, 628, 600), when='!' + P % 'more') +
				words(20, 20, w, h, 'L_Title', NAME, align='center', when=P % 'tile') +
				extras(chip(1340 - side, 44, 210, 'badge'), '' if side else on_bill(), '' if side else tab_(1580, 150, 'L_SrcPick', 'card_tab_big.png')) + marks(left=36, top=36, es_left=94, es_top=40), **on_strip)
	if name == 'facts':
		lines = lambda y, h, text, ink, **more: words(262, y, 330, h, 'L_Small', text, ink, **more)
		return dict(panel=image(240, 20, 370, 330, 'lumen/card_right.png', 'FF33333A', border=24), stays=picture(*POSTER, 'poster', 'mask_poster_left.png', 'plain') + extras(tile(*POSTER, 'mask_poster_left.png')),
			words=words(262, 36, 330, 40, 'L_Header', NAME) + lines(78, 30, '$INFO[ListItem.Property(label2),,  •  ]$INFO[ListItem.Property(rating),TMDb ,]', 'D9FFFFFF') + lines(108, 30, '$INFO[%s]' % (P % 'genre'), '99FFFFFF') +
				words(262, 146, 340, 160, 'L_Small', '$INFO[%s]' % (P % 'brief'), 'D9FFFFFF', aligny='top') + bar(262, 326, 326) + extras(chip(25, 300, 210, 'badge')) + marks())
	if name == 'double':
		w, h, mask = 140, 210, 'mask_poster_small.png'
		return dict(stays=picture(20, 20, w, h, 'poster', mask, 'plain') + extras(its_name(24, 156, 132, 52), tile(20, 20, w, h, mask, 'L_SrcL1')), words=marks(left=17, top=17, size=52, es_left=62, es_top=22, es_h=44, es_w=68, es_wide=94, es_font='L_SrcL2'))
	mask = 'mask_poster_right.png' if side else 'mask_poster.png'
	return dict(stays=picture(*POSTER, 'poster', mask, 'plain') + extras(BARE_NAME), words=marks(), **(next_to(AWAY['num'], 0, 80, 230, 270) if name == 'num' else on_tab(240) if name == 'tab' else {}), **on_strip)


# --- The rows ---------------------------------------------------------------------------------------------------------


TAKEN = 'id', 'path', 'up', 'down', 'back', 'far', 'cards'
STAYS_LIT = 'facts', 'unfold', 'bill', *TOP10  # what is lit in the card with the focus stays so under a dialog. What else asks for the focus only loads pictures (nearby())


def remembers(key, *layouts):
	"""(the layouts, what their list needs for it): they still know that the list has the focus with a dialog over it, a menu or the one that holds a click
	(build_dialogs.py had_focus())."""
	key += ID
	told = [text.replace(ON, had_focus(ID, key)) for text in layouts]
	return told, '' if told == list(layouts) else ''.join(anim(kind, 'fade', 100, 100, 0, None) for kind in ('Focus', 'Unfocus')) + '<onfocus>SetProperty(%s,1,home)</onfocus><onunfocus>ClearProperty(%s,home)</onunfocus>' % (key, key)


# --- What a card without the focus costs --------------------------------------------------------------------------------
# A row of two lines has some 26 of them on the screen, all drawn again in every picture of a movement, and what a weak TV can't keep up with is how many things are drawn (tools/weak.py). So
# thrifty() has Kodi draw the picture of a card and nothing else, as long as it has nothing else to show. What a card shows is the same. Not in the cards drawn by the pages (build_info_moves.py).

DARKER = 6, 40  # steps of the dark that comes over the other cards, and ms from one to the next
DIMMED = .28  # how dark (Includes_Lumen.xml L_CardDimOn)
SHADED_BY_COLOUR = 'facts', 'double', 'num', 'tab', 'slip', 'unfold', 'opens', 'flap', 'scene', 'broad', 'slat', 'spine', 'logo'  # whose dark lies over pictures and nothing else, but for what MORE says


MARKED = '%s + !%s' % (P % 'extra', P % 'ranked')
MORE = '[%s] | %s' % (MARKED, P % 'percent')  # something is drawn over its picture that can't take a colour: then the dark has to be over that too (Includes_Lumen.xml L_DimOverMore)
# The same for a card that shows no bar; and where more than that isn't a picture: See all, a name in place of the logo or the spine's. {a name for its variables: (when, how light its picture is to begin with)}
KINDS = {'L_Dim': (MORE, 1), 'L_DimBarless': (MARKED, 1), 'L_DimWide': ('%s | %s' % (MORE, P % 'more'), 1), 'L_DimLogo': ('%s | %s | !%s | !%s' % (MORE, P % 'more', P % 'clearlogo', P % 'bar'), 1),
         'L_DimSpine': ('%s | !%s | %s' % (MORE, P % 'spine', P % 'more'), 1 - 0x8C / 255)}
KIND = {'scene': 'L_DimWide', 'broad': 'L_DimWide', 'slat': 'L_DimWide', 'logo': 'L_DimLogo', 'spine': 'L_DimSpine'}


def dims(ids):
	"""L_DimClocks, before a row's list, and L_Dims, in the picture of its cards: the dark over them (L_CardDim) as a colour of the picture itself, not as a second one over it: black over an opaque picture is the
	picture, darker. A colour can't fade, so it goes in steps. What is in a card asks in the window on top (build_dialogs.py had_focus()): with a menu open, where the clocks can't be seen, the row that had the
	focus stays as it was (lumen.dims)."""
	steps, wait = DARKER
	there = '[Control.HasFocus({0}) | String.IsEqual(Window(Home).Property(lumen.press),{0})]'
	clock = lambda k: ('<control type="group" id="%s7%d"><visible>%s</visible><animation effect="fade" start="100" end="100" delay="%d" time="1">Visible</animation><animation effect="fade" start="100" end="100" time="%d">Hidden</animation></control>' % (
		ID, k, there.format(ID), wait * (k - 1) + 1, wait * (steps - k) + 1))
	def steps_of(name, shade, first='', then=''):
		"""A colour for each row, by its clocks: none of the dark as it begins, all of it in the row that had the focus."""
		return ''.join('<variable name="%s%d">%s<value condition="Control.IsVisible(%d70) + !Control.IsVisible(%d71)">%s</value>%s<value condition="!Control.IsVisible(%d70) + String.IsEqual(Window(Home).Property(lumen.dims),%d)">%s</value>%s<value>%s</value></variable>' % (
			name, id, first, id, id, shade(0), then, id, id, shade(steps), ''.join('<value condition="Control.IsVisible(%d7%d)">%s</value>' % (id, k, shade(k)) for k in range(steps, 0, -1)), shade(0)) for id in ids)
	def colours(name, more, light):
		shade = lambda k: 'FF' + '%02X' % round(255 * light * (1 - DIMMED * k / steps)) * 3
		return steps_of(name, shade, '' if light == 1 else '<value condition="%s">FFFFFFFF</value>' % (P % 'more'),  # See all
			'<value condition="%s">%s</value>' % (more, shade(0)))
	over = image(20, 20, 0, 0, 'lumen/white.png', mask='MASK').replace('<width>0</width><height>0</height>', '<width>$PARAM[w]</width><height>$PARAM[h]</height>').replace('MASK', '$PARAM[mask]')
	return (''.join(colours(name, *kind) for name, kind in KINDS.items()) + steps_of('L_Over', lambda k: '%02X000000' % round(255 * DIMMED * k / steps)) +
		'<include name="L_DimClocks"><definition><control type="group" id="%s70" />%s</definition></include>' % (ID, ''.join(clock(k) for k in range(1, steps + 1))) +
		'<include name="L_Dims"><param name="shade">L_Dim</param><definition><colordiffuse>$VAR[$PARAM[shade]%s]</colordiffuse></definition></include>' % ID +
		'<include name="L_DimOver"><definition>%s</definition></include>' % over.replace('</texture>', '</texture><colordiffuse>$VAR[L_Over%s]</colordiffuse>' % ID))


ON_POSTER, TAB, SPINE_NAME = '$INFO[%s]' % (P % 'poster'), 'lumen/card_tab_$INFO[%s].png' % (P % 'corner'), '$INFO[%s]' % (P % 'spine')
WIDE_ONES = ['$VAR[L_CardStill]', 'lumen/card_no_still.png', '$INFO[%s]' % (P % 'clearlogo')]
# The pictures of each of them that the dark lies over. The numbers beside a picture are as light as ever
COLOURED = {**dict.fromkeys(('double', 'num', 'slip', 'opens', 'flap'), [ON_POSTER]), 'facts': [ON_POSTER, '$INFO[%s]' % (P % 'sheet')], 'tab': [ON_POSTER], 'unfold': [ON_POSTER, TAB], 'broad': WIDE_ONES, 'slat': WIDE_ONES,
            'scene': WIDE_ONES + ['lumen/grad_rank_wide_$INFO[%s].png' % (P % 'rank')], 'spine': [ON_POSTER, SPINE_NAME], 'logo': ['$INFO[%s]' % (P % 'bar'), '$INFO[%s]' % (P % 'clearlogo')]}


def thrifty(style, card):
	"""The card without the focus, for its row."""
	white = ' colordiffuse="1FFFFFFF">lumen/white.png</texture>'
	assert white in card or 'FF26262B' in card, style
	kind = KIND.get(style, 'L_Dim' if P % 'percent' in card else 'L_DimBarless')
	if style in ('facts', 'spine'):
		card = (as_sheet if style == 'facts' else as_spine)(card)
	card = card.replace(white + '</control>', white + '<include>L_BlankGoes</include></control>').replace(white.replace('1F', '0E') + '</control>', white.replace('1F', '0E') + '<include>L_BlankGoes</include></control>')
	if style == 'logo':
		ground = ' colordiffuse="FF26262B">lumen/white.png</texture>'
		assert card.count(ground) == 1
		card = card.replace(ground, ground + '<include>L_GroundGoes</include>')
	if style in SHADED_BY_COLOUR:
		found = re.findall(r'<include content="L_CardDim">.*?</include>', card)
		assert len(found) == 1, style
		more = '' if kind == 'L_Dim' else param('when', KINDS[kind][0])
		shade = param('shade', kind) if kind != 'L_Dim' else ''
		card = card.replace(found[0], found[0].replace('"L_CardDim">', '"L_DimOverMore" condition="!%s">%s' % (LITE, more))).replace('<include content="L_PicAgain">', '<include content="L_PicAgain">' + param('dims', 'true') + shade)
		for of in COLOURED[style]:
			end = of + '</texture>'
			assert card.count(end) == 1, (style, of)
			# a spine's name lies on the dark, not under it: it has the colour of the others
			dims = use('L_Dims', '!' + LITE, id=ID, **({} if kind == 'L_Dim' or of == SPINE_NAME else {'shade': kind}))
			card = card.replace(end, end + dims)
		if style == 'unfold':
			card = card.replace('<include>L_PosterExtras</include>', use('L_PosterRank', id=ID, dims='!' + LITE) + '<include>L_PosterMore</include>')
	return at_once(style, card)


def at_once(style, card):
	"""What only few cards have, in one group where there were several in a row (extras()): one question for each card, not one for each. The dark over such a card too (L_DimOverMore), unless it is also for
	a bar or a name. A Top 10's have their place, all of them: what else they may have isn't asked for where it is the only thing (ranked)."""
	root, asks, alone = ET.fromstring('<r>%s</r>' % card), P % 'extra', '!' + P % 'ranked'
	few = lambda e: e.tag == 'control' and e.get('type') == 'group' and [c.text for c in e if c.tag == 'visible'] == [asks] and not any(c.tag in ('left', 'top', 'animation') for c in e)
	under = None
	for parent in list(root.iter()):
		into = None
		for e in list(parent):
			if e.get('content') == 'L_DimOverMore' and into is not None and any((c.get('name'), c.get('value')) == ('when', MARKED) for c in e):
				e.remove(next(c for c in e if c.get('name') == 'when'))
				e.set('content', 'L_DimOver')
				parent.remove(e)
				into.append(e)
				under = e
			elif few(e):
				if into is None:
					into = e
				else:
					parent.remove(e)
					into.extend([c for c in e if c.tag != 'visible'])
			else:
				into = None
	if style in TOP10 or style == 'unfold':
		for e in [e for e in root.iter() if few(e)]:
			what = [c for c in e if c.tag != 'visible']
			places = [c for c in what if c.get('content') == 'L_PosterRank' or any(x.text and 'lumen/' in x.text and ('(rank)' in x.text or '(corner)' in x.text or '(big)' in x.text) for x in c.iter())]
			rest = [c for c in what if c not in places]
			if not places:
				e.find('visible').text = '%s + %s' % (asks, alone)
			elif rest:
				for c in what:
					e.remove(c)
				others = ET.fromstring('<control type="group"><visible>%s</visible></control>' % alone)
				others.extend(rest)
				first = [c for c in places if under is None or what.index(c) < what.index(under)] if under in what else places  # the dark lies over these
				e.extend(first + [others] + [c for c in places if c not in first])
	return ''.join(ET.tostring(e, encoding='unicode') for e in root)


def cards_of(style):
	"""L_Cards_<style>: the row's list."""
	one, selected, pitch, wide = CARDS[style]()
	one = thrifty(style, one)
	if 'L_CardGlide' not in selected:  # it doesn't grow, but dips as the others do
		selected = group(use('L_CardPressed', '!' + LITE, mid='%d,%s' % (int(MIDDLE[style].split(',')[0]) + AWAY.get(style, 0), MIDDLE[style].split(',')[1]), id=ID), selected)
	(one, selected), keeps = remembers('lumen.on.row.', one, selected) if style in STAYS_LIT else ((one, selected), '')
	height = STYLES[style][1]
	each = 226 if style == 'double' else height
	return ('<include name="L_Cards_%s"><definition>%s<control type="%s" id="%s">%s' % (style, use('L_ReadAgain', id=ID) + (not_lite('L_DimClocks') if style in SHADED_BY_COLOUR else ''), 'panel' if style == 'double' else 'list', ID, use('L_StyledBack', '!' + LITE, id=ID)) +
		'<visible allowhiddenfocus="$PARAM[cards]">![$PARAM[far]] + $PARAM[cards]</visible>' + box(20, 40, 1900, height) + '<orientation>horizontal</orientation>' +
		keeps + (not_lite('L_DimKeeps') if style in SHADED_BY_COLOUR else '') + use('L_CurtainOff', to=ID) + TO_TOP + '<onback condition="!$EXP[L_CurtainHolds]">$PARAM[back]</onback><onup>$PARAM[up]</onup><ondown>$PARAM[down]</ondown>' +
		use('L_RowClick', id=ID, **({'place': 'Column'} if style == 'double' else {})) + use('L_Scroll', time=300) +
		'<preloaditems>%d</preloaditems>' % (1 if style in ('bill', 'bord') else 2) +
		'<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>' % (pitch, each, one, wide, each, selected) +
		'<content target="videos" sortby="playlist">$PARAM[path]</content></control></definition></include>')


def styled_row():
	"""L_StyledRow: as L_PosterRow, with the cards of its style, and the gap after it."""
	given = {k: '$PARAM[%s]' % k for k in TAKEN}
	return ('<include name="L_StyledRow"><definition><control type="group"><include condition="%s">L_TallRow</include><height>%d</height>' % (escape(IS_TALL), ROW_HEIGHT + PEEK) +
		'<animation effect="fade" start="100" end="0" time="150" condition="$PARAM[passed]">Conditional</animation><visible>$PARAM[shown]</visible><include>L_RowGoes</include>' +
		'<control type="label"><left>40</left><top>-10</top><width>1200</width><height>40</height><font>L_Header</font><textcolor>E6FFFFFF</textcolor><label>$PARAM[title]</label>' +
		use('L_RowTitleBack', '!' + LITE, id=ID) + '</control>' + ''.join(use('L_Cards_' + style, has(ID, style), **given) for style in STYLES if style not in TOP10) + use('L_Cards_Top', IS_TOP, **given) + '</control>' +
		''.join(use('L_Gap', '%s + %s%s' % (has(ID, style), '' if tall else '!', IS_TALL), height=room - TALL_PEEK + TALL_PEEK * 2 - ROW_HEIGHT if tall else room - ROW_HEIGHT + PEEK, shown='$PARAM[shown]', after='$PARAM[after]')
		        for style, (room, _) in STYLES.items() if room != ROW_HEIGHT for tall in (True, False) if tall or style not in BARE) + '</definition></include>' +
		'<include name="L_Cards_Top"><definition>%s</definition></include>' % ''.join(use('L_Cards_' + style, has(ID, style), **given) for style in TOP10))


def rings():
	"""L_StyledRings: one for each style in use, over the rows (Includes_Lumen.xml L_GlideRing)."""
	top = 570
	ring = lambda style, set, **more: use('L_GlideRing', 'String.Contains(%s,%s)' % (SETTING, style), **{**dict(set=set, next='$EXP[L_Rows_next]', prev='$EXP[L_Rows_prev]', left=20 + AWAY.get(style, 0), top=top - (LIFT if style in BARE else 0), shown='$EXP[L_On_%s]' % style, zoom=100, center='0,0', mid=MIDDLE[style]), **more})
	return '<include name="L_StyledRings">' + ''.join((
		ring('unfold', 81, pitch=248, w=607, h=350, texture='ring_landscape_open.png'),
		ring('spine', 82, pitch=138, ten='true', w=607, h=350, texture='ring_landscape_open.png'),
		ring('logo', 83, pitch=328, w=320, h=190, texture='ring_landscape_logo.png', zoom=105, center='170,100'),
		ring('facts', 84, pitch=618, w=610, h=350, texture='ring_landscape_facts.png'),
		ring('num', 85, pitch=410, w=240, h=350, texture='ring_poster.png', zoom=105, center='130,100'),
		ring('tab', 871, pitch=248, w=240, h=350, texture='ring_poster.png', zoom=105, center='130,100'), ring('slip', 872, pitch=324, w=316, h=350, texture='ring_poster_strip.png', zoom=105, center='168,100'),
		ring('scene', 873, pitch=428, w=420, h=245, texture='ring_landscape.png', zoom=104, center='220,132'), ring('broad', 874, pitch=578, w=420, h=245, texture='ring_landscape.png', zoom=104, center='220,132'),
		ring('slat', 875, pitch=504, w=496, h=245, texture='ring_landscape_strip.png', zoom=104, center='258,132'),
		ring('opens', 876, pitch=410, w=607, h=350, texture='ring_landscape_open.png'), ring('flap', 877, pitch=324, w=683, h=350, texture='ring_landscape_open_strip.png'),
		use('L_BillRing', 'String.Contains({0},bill) | String.Contains({0},bord)'.format(SETTING)), use('L_DoubleRing', 'String.Contains(%s,double)' % SETTING))) + '</include>' + (
		# one card at a time: it stays where it is
		'<include name="L_BillRing"><control type="group"><left>20</left><top>%d</top><visible>$EXP[L_On_bill] | $EXP[L_On_bord]</visible>%s%s</control></include>' % (
			top - LIFT, '<animation effect="fade" start="0" end="100" time="150" reversible="false" condition="!%s">Visible</animation>' % LITE, use('L_RingLook', w=1580, h=660, texture='ring_landscape_bill.png', border=40, zoom=100, center='0,0', mid=MIDDLE['bill']))) + double_ring(top)


def double_ring(top):
	"""Over a panel of two lines. As the focus comes to such a row it waits until it is at the place (it starts from where it last was), and around the ends too."""
	steps = lambda time: ''.join(there_and_back(' | '.join('Container.Column(%d)' % c for c in range(k, 11)), '160,0', time) for k in range(1, 11)) + there_and_back('Container.Row(1)', '0,226', time)
	look = use('L_RingLook', w=160, h=230, texture='ring_poster_small.png', zoom=106, center='90,110', mid=MIDDLE['double'])
	return ('<include name="L_DoubleRing"><control type="group"><left>20</left><top>%d</top><visible>$EXP[L_On_double]</visible>' % top +
		'<animation effect="fade" start="0" end="100" delay="180" time="80" reversible="false" condition="!%s">Visible</animation>' % LITE +
		use('L_WrapList', '!' + LITE, set=86, next='$EXP[L_Rows_next]', prev='$EXP[L_Rows_prev]', first='Container.Column(0)') +
		'<control type="group"><visible>![Control.IsVisible(76861) | Control.IsVisible(76862)]</visible><animation effect="fade" start="0" end="100" time="80" reversible="false" condition="!%s">Visible</animation>' % LITE +
		'<include condition="!%s">L_DoubleSteps</include><include condition="%s">L_DoubleStepsLite</include>%s</control></control></include>' % (LITE, LITE, look) +
		'<include name="L_DoubleSteps">%s</include><include name="L_DoubleStepsLite">%s</include>' % (steps(180), steps(1)))


def bare():
	"""While the focus is on a row that takes the hero's place."""
	each = lambda name, *args: '<include name="%s"><include condition="!%s">%sSlow</include><include condition="%s">%sNow</include></include><include name="%sSlow">%s</include><include name="%sNow">%s</include>' % (
		name, LITE, name, LITE, name, name, there_and_back('$EXP[L_OnBare]', args[0], 250, *args[1:]), name, there_and_back('$EXP[L_OnBare]', args[0], 1, *args[1:]))
	return each('L_BareLift', '0,-%d' % LIFT) + each('L_BareFades', '0', 'fade', '100')


def expressions():
	named = {'L_OnPosterRow': on_poster(), 'L_OnWideRow': on_wide(), **{'L_On_' + style: on(style) for style in STYLES},
	         'L_OnStyledRow': ' | '.join('[Control.HasFocus(%d) + %s + !%s]' % (id, has(id), has(id, 'poster' if id in FIRST else 'wide')) for id in IDS), 'L_OnBare': ' | '.join('$EXP[L_On_%s]' % style for style in BARE),
	         'L_NextStyled': ' | '.join('[%s + $EXP[L_TripJust%d]]' % (has(id), id) for id in IDS if id not in FIRST),  # it isn't drawn on the info page
	         'L_Rows_next': moved('OnNext'), 'L_Rows_prev': moved('OnPrevious')}
	return ''.join('<expression name="%s">%s</expression>\n' % (name, escape(what)) for name, what in named.items())


def build():
	parts = [expressions(), styled_row(), '<include name="L_Gap"><definition><control type="group"><height>$PARAM[height]</height><visible>[$PARAM[shown]] + $PARAM[after]</visible></control></definition></include>',
		*[cards_of(style) for style in STYLES], *[turn_includes(narrow) for narrow in (220, 122)],
		turn_includes(220, card=open_card('plain', numbers=False), tag='top'), turn_includes(220, card=open_card('plain', numbers=False, strip=True), tag='side'), *CLOSED.values(),
		'<include name="L_OpenWords"><definition>%s%s</definition></include>' % (anim('Focus', 'fade', 0, 100, 160, STEPPED, ' delay="130"'), anim('Unfocus', 'fade', 100, 0, 70, STEPPED)),
		'<include name="L_BillWords"><definition>%s</definition></include>' % anim('Focus', 'fade', 0, 100, 220, STEPPED, ' delay="160"'),
		'<include name="L_SpineDark">%s</include>' % SPINE_DARK,
		'<include name="L_LogoPicture">%s%s</include>' % (anim('Focus', 'fade', 0, 100, 180), anim('Unfocus', 'fade', 100, 0, 180)),
		'<include name="L_Lights">%s%s</include>' % (anim('Focus', 'fade', 0, 100, 180), anim('Unfocus', 'fade', 100, 0, 180)),
		rings(), bare()]
	return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- GENERATED by tools/build_row_styles.py: the other looks of the rows of Movies and TV Shows -->\n<includes>\n%s\n</includes>\n' % '\n'.join(parts)


if __name__ == '__main__':
	import xml.dom.minidom
	text = build()
	xml.dom.minidom.parseString(text.encode('utf-8'))
	with open(OUT, 'w', encoding='utf-8') as f:
		f.write(text)
	print('wrote', os.path.abspath(OUT))
