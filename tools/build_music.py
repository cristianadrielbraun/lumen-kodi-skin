#!/usr/bin/env python3
"""Generates skin.lumen/xml/Includes_LumenMusic.xml: Home's Music tab, which Kodi reads only while it is there (Includes.xml; plugin.video.lumen lumen/music.py).

Run: python3 tools/build_music.py, after build_home.py, which has what this page shares with Movies and TV Shows: how its rows are shown and loaded, the hero, the
top bar. What is drawn in a card, and how one opens, is put together with the pieces of build_row_styles.py.

Every row is in the skin string lumen_music_styles with its style, "2601cover.2602round" (lumen/music.py told()), and Kodi reads only what the string names. Two
styles take the place of the hero, as they say the same (BARE): build_row_styles.py says how the page is then."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_home as home  # noqa: E402
import build_row_styles as styles  # noqa: E402
from build_row_styles import ID, TO_TOP, KEEPS_ON, LITE, ON, P, anim, box, chip, dim, grows, group, image, not_lite, param, picture, shadow, there_and_back, turn, use, vis, words  # noqa: E402

OUT = os.path.join(home.ROOT, 'skin.lumen', 'xml', 'Includes_LumenMusic.xml')
SETTING = 'Skin.String(lumen_music_styles)'
IDS = [home.MUSIC_ROWS + n for n in range(1, home.SLOTS + 1)]
HEIGHT, PEEK, TALL, TALL_PEEK, LIFT = home.ROW_HEIGHT, home.PEEK, styles.TALL, styles.TALL_PEEK, styles.LIFT
STYLES = {  # keep in sync with lumen/music.py. From one row to the next, the list's height
	'cover': (440, 370), 'round': (440, 370), 'vinyl': (440, 370), 'shelf': (440, 370), 'stage': (780, 680), 'tracks': (450, 370), 'twin': (500, 422), 'rank': (440, 370), 'songs': (440, 352)}
BARE = 'stage', 'tracks'
PANELS = {'twin': 211, 'songs': 86}  # of several lines: how tall each is
TOP = home.ROWS_TOP + 40  # the lists of the row that has the focus
OUTWARD = styles.OUTWARD
INK, DIM, DARK = 'FFFFFFFF', '99FFFFFF', 'FF141418'


def has(id, style):
	return 'String.Contains(%s,%s%s)' % (SETTING, id, style)


def used(style):
	return 'String.Contains(%s,%s)' % (SETTING, style)


def on(style):
	return ' | '.join('[Control.HasFocus(%d) + %s]' % (id, has(id, style)) for id in IDS)


FOUND = {style: [r['id'] for r in home.find_rows(1310, '') + home.find_rows(1320, '') if r['style'] == style] for _, style, _ in home.FINDS}  # the search page's
IS_TALL = '[%s]' % ' | '.join(used(style) for style in BARE)
NAME, WHO = '$INFO[ListItem.Label]', '$INFO[%s]' % (P % 'whose')


# --- the cards --------------------------------------------------------------------------------------------------------


def cover(x, y, side, mask, how='arrives'):
	"""A cover, or what stands for one. how: build_row_styles.py picture()."""
	icon = side * 5 // 9
	return (image(x, y, side, side, 'lumen/white.png', 'FF26262B', mask=mask) + image(x + (side - icon) // 2, y + (side - icon) // 2, icon, icon, '$INFO[%s]' % (P % 'icon')) +
		picture(x, y, side, side, 'cover', mask, how))


def dims(least):
	"""A text of the selected card goes back to how bright the others' are as the focus leaves, not once the card has settled."""
	return use('L_MusicInk', '!' + LITE, least=least)


def settle(w, h, mask):
	"""The dark as the focus leaves a card for another (build_row_styles.py). Not on the one that is selected: Kodi took it for just left as Home came back from the player with a page over it, and it was dark for half a second."""
	return group(vis('Integer.IsGreater(Container(%s).CurrentItem,0) + !Integer.IsEqual(ListItem.CurrentItem,Container(%s).CurrentItem)' % (ID, ID)), styles.settle(w, h, mask))


def named(x, y, w, focused, align='left', by=8):
	"""A card's name and whose it is, under its picture, which grows down to them."""
	moves = not_lite('L_MusicNames') if focused and by else ''
	ink = lambda least: dims(least) if focused else ''
	return group(moves, words(x, y, w, 34, 'L_SrcL2', NAME, INK if focused else 'CCFFFFFF', align, more='<scroll>true</scroll>' + ink(80) if focused else ''), words(x, y + 30, w, 30, 'L_Small', WHO, 'B3FFFFFF' if focused else '80FFFFFF', align, more=ink(71)))


def covers():
	side, mask = 270, 'mask_cover.png'
	one = lambda how='arrives': cover(20, 20, side, mask, how)
	return (one() + dim(side, side, mask) + named(20, 296, side, False), group(TAKEN_AWAY, grows(105, 155, 90, MIDDLE['cover']), shadow(side, side, 'shadow_cover.png'), one('stays'), settle(side, side, mask)) + named(20, 296, side, True), 298, 298)


def rounds(side=260):
	mask = 'mask_round.png'
	one = lambda how='arrives': cover(20, 20, side, mask, how)
	return (one() + dim(side, side, mask) + named(20, side + 28, side, False, 'center'), group(TAKEN_AWAY, grows(105, 20 + side // 2, 90, '%d,%d' % (20 + side // 2, 20 + side // 2)), one('stays'), settle(side, side, mask)) + named(20, side + 28, side, True, 'center'), side + 36, side + 36)


def ranks():
	side, mask, x = 270, 'mask_cover.png', 170
	number = lambda lit: image(0, 28, 230, 270, 'lumen/place_$INFO[%s]%s.png' % (P % 'rank', '_on' if lit else ''), when=P % 'rank' + (' + ' + ON if lit else ''), more=not_lite('L_MusicLights') if lit else '')
	one = lambda how='arrives': cover(20, 20, side, mask, how)
	return (number(False) + group(one(), dim(side, side, mask), named(20, 296, side, False), x=x),
	        number(False) + number(True) + group(group(TAKEN_AWAY, grows(105, 155, 90, MIDDLE['rank']), shadow(side, side, 'shadow_cover.png'), one('stays'), settle(side, side, mask)), named(20, 296, side, True), x=x), 460, 460)


def vinyl():
	"""The selected record is half out of its sleeve. To the right, the list has already put the next one 160 further left as it is selected: so its record stays where it
	is seen to be, and its sleeve goes left from there, off it, while the one before goes back into its own. To the left the other way round."""
	side, mask, out, time = 330, 'mask_sleeve.png', 160, styles.TURN
	disc = image(30, 25, 320, 320, 'lumen/record.png') + image(138, 133, 104, 104, 'lumen/record_label.png', '$INFO[%s]' % (P % 'colour')) + image(184, 179, 12, 12, 'lumen/record_label.png', 'FF0B0B0F')
	sleeve = lambda how='arrives': cover(20, 20, side, mask, how)
	slides = lambda kind, way, start, end: turn(kind, way, ('slide', '%d,0' % start, '%d,0' % end, time, ''))
	return (sleeve() + dim(side, side, mask),
		group(group(KEEPS_ON, slides('Focus', 'OnPrevious', -out, 0), slides('Unfocus', 'OnNext', 0, -out), slides('Unfocus', 'OnPrevious', -out, -out), disc, x=out),
			group(KEEPS_ON, slides('Focus', 'OnNext', out, 0), slides('Unfocus', 'OnPrevious', -out, 0), group(TAKEN_AWAY, shadow(side, side, 'shadow_sleeve.png'), sleeve('stays'), settle(side, side, mask)))), 358, 358 + out)


TAKEN_AWAY = use('L_RecTaken', '!' + LITE)  # not there while its picture is over the page that it opened (build_records.py at_home())
CLOSED = {}


def shelf():
	"""Records seen from the side, each in its cover's colour, its name along it."""
	mask, wide = 'mask_cd.png', 330
	def name(x):  # twice, as Kodi cuts a turned text where it would be if it weren't: build_row_styles.py spine()
		return group('<animation effect="rotate" start="90" end="90" center="%d,185" time="1" condition="true">Conditional</animation>' % (51 + x),
			words(x - 99, 160, 300, 50, 'L_SrcL1', NAME + '$INFO[%s,$LBRACKETCOLOR 99FFFFFF$RBRACKET   ,$LBRACKET/COLOR$RBRACKET]' % (P % 'whose')))
	names = lambda: group(name(0), group('<animation effect="slide" start="0,0" end="-102,0" time="1" condition="true">Conditional</animation>', name(102)))
	side = lambda: image(20, 20, 62, 330, 'lumen/white.png', '$INFO[%s]' % (P % 'colour'), mask=mask) + image(20, 20, 3, 330, 'lumen/white.png', '26FFFFFF') + names()
	opened = lambda how='stays': shadow(wide, wide, 'shadow_sleeve.png') + cover(20, 20, wide, 'mask_sleeve.png', how) + settle(wide, wide, 'mask_sleeve.png')
	near = group(*('<control type="image">%s<texture background="true" colordiffuse="01FFFFFF">$INFO[Container(%s).ListItem(%d).Property(cover)]</texture></control>' % (box(24, 24, 1, 1), ID, n) for n in (1, -1)), when=ON)
	CLOSED['opened'] = opened('plain')
	return side() + dim(62, 330, mask), styles.opens(side(), 62, mask, group(TAKEN_AWAY, opened()), wide, '', near, CLOSED), 70, 70 + wide - 62


def stage():
	w, h, mask = 1560, 640, 'mask_bill.png'
	card = lambda how='arrives': image(20, 20, w, h, 'lumen/white.png', 'FF1C1C21', mask=mask) + picture(20, 20, w, h, 'fanart', mask, how)
	text = group(not_lite('L_MusicWords'), image(20, 20, w, h, 'lumen/bill_left.png', mask=mask), group(TAKEN_AWAY, cover(76, 304, 300, 'mask_cover.png', 'stays')),
		words(416, 330, 1100, 90, 'L_Title', NAME, more=styles.SHADED), words(416, 436, 1100, 40, 'L_Meta', '$INFO[%s]' % (P % 'facts'), 'E6FFFFFF'), words(416, 490, 920, 93, 'L_Plot', '$INFO[%s]' % (P % 'plot'), 'CCFFFFFF', aligny='top'))
	return card() + dim(w, h, mask), card('stays') + text + settle(w, h, mask), 1588, 1588


def tracks():
	mask = 'mask_tracks.png'
	def card(ink, lit='', more='', how='arrives'):
		return (image(350, 20, 410, 330, 'lumen/card_right.png', 'FF1C1C21', border=24) + lit + (group(TAKEN_AWAY, cover(20, 20, 330, 'mask_cover_left.png', how)) if lit else cover(20, 20, 330, 'mask_cover_left.png', how)) + words(374, 32, 364, 40, 'L_Header', NAME) +
			words(374, 72, 364, 30, 'L_Small', WHO + '$INFO[%s,  •  ,]' % (P % 'year'), 'B3FFFFFF') + words(374, 114, 300, 224, 'L_Small', '$INFO[%s]' % (P % 'songs'), ink, aligny='top', more=more) +
			words(668, 114, 70, 224, 'L_Small', '$INFO[%s]' % (P % 'times'), '80FFFFFF', 'right', aligny='top'))
	return card('A6FFFFFF') + dim(740, 330, mask), card('E6FFFFFF', image(350, 20, 410, 330, 'lumen/card_right.png', 'FF33333A', ON, 24, more=not_lite('L_MusicLights')), dims(72), 'stays') + settle(740, 330, mask), 768, 768


def twin():
	side, mask = 175, 'mask_cover_small.png'
	one = lambda how='arrives': cover(20, 20, side, mask, how)
	return one() + dim(side, side, mask), group(TAKEN_AWAY, grows(106, 107, 100, MIDDLE['twin']), one('stays'), settle(side, side, mask)), 195, 195


def liked(x, y, ink):
	"""A small heart: the song is one of the liked (plugin.video.lumen lumen/liked.py)."""
	return image(x, y, 28, 28, 'lumen/icon_heart_on.png', 'FFD2422D' if ink == DARK else 'FFFF8F7D', '!String.IsEmpty(%s)' % (P % 'liked'))


def songs():
	"""A line: its cover, its name over whose it is, how long it takes. The light is not in it but goes from one to the next (light())."""
	def line(ink, soft, more=''):
		return group(more, words(108, 12, 366, 36, 'L_SrcL1', NAME, ink), words(108, 44, 366, 30, 'L_Small', WHO, soft), liked(482, 32, ink), words(500, 8, 86, 76, 'L_Small', '$INFO[%s]' % (P % 'time'), soft, 'right'))
	art = lambda how='arrives': cover(30, 16, 60, 'mask_song.png', how)
	shown = lambda fade: not_lite(fade)
	return (art() + line('E6FFFFFF', '80FFFFFF'),
	        group(use('L_CardPressed', '!' + LITE, mid=MIDDLE['songs'], id=ID), group(TAKEN_AWAY, art('stays')), group(line('E6FFFFFF', '80FFFFFF'), when='!' + ON), group(line('E6FFFFFF', '80FFFFFF', shown('L_MusicGoes')), line(DARK, 'B3141418', shown('L_MusicLights')), when=ON)), 614, 614)


# the middle of the selected card, which dips around it as OK is pressed
MIDDLE = {'cover': '155,155', 'round': '150,150', 'rank': '155,155', 'vinyl': '185,185', 'shelf': '185,185', 'stage': '800,340', 'tracks': '390,185', 'twin': '107,107', 'songs': '315,46'}
CARDS = {'cover': covers, 'round': rounds, 'vinyl': vinyl, 'shelf': shelf, 'stage': stage, 'tracks': tracks, 'twin': twin, 'rank': ranks, 'songs': songs}


# --- the rows ---------------------------------------------------------------------------------------------------------


TAKEN = 'id', 'path', 'up', 'down', 'back', 'far', 'cards'
CARD = 'Container(%s).ListItem.Property(%%s)' % ID
LONG = '!String.IsEmpty(Window(Home).Property(lumen.longpress))'


def find_row():
	"""L_FindRow: one of what a search found in the music library (build_home.py FINDS), always in the same style."""
	given = {k: '$PARAM[%s]' % k for k in TAKEN}
	return ('<include name="L_FindRow"><definition><control type="group">%s<height>%d</height>' % (use('L_StyledBack', '!' + LITE, id=ID), HEIGHT + PEEK) +
		'<animation effect="fade" start="100" end="0" time="150" condition="$PARAM[passed]">Conditional</animation><visible>$PARAM[shown]</visible><include>L_RowGoes</include>' +
		'<control type="label"><left>40</left><top>-10</top><width>1200</width><height>40</height><font>L_Header</font><textcolor>E6FFFFFF</textcolor><label>$PARAM[title]</label></control>' +
		use('L_Music_$PARAM[style]', **given) + '</control></definition></include>')


def find_hero():
	"""On the search page: the cover of a card of music, and what was looked for, which the search field says only while it has the focus."""
	return ('<include name="L_FindHero"><control type="group">%s%s' % (home.layer('search', 0), '<control type="group"><visible>%s</visible>%s</control>' % (home.SEARCHED, use('L_MusicCrisp', page='search'))) +
		'<control type="group">%s<control type="group"><include condition="!%s">L_HomeBarBack</include>%s</control></control></control></include>' % (home.gives_way(home.SEARCH), LITE, words(40, 40, 490, 64, 'L_Menu', '"$INFO[Window(Home).Property(lumen.query_raw)]"', 'E6FFFFFF', when='!String.IsEmpty(Window(Home).Property(lumen.query_raw))')))


def plays(item):
	"""OK on this card plays it, a song or a station, and opens the player once it plays, no page. A song's line on a page has its name as one or two (records.py _lines())."""
	return '[%s]' % ' | '.join(['String.IsEqual(%s,%s)' % (item % 'what', what) for what in ('song', 'radio')] + ['!String.IsEmpty(%s)' % (item % line) for line in ('one', 'two')])


def click():
	"""L_MusicClick: OK opens an album, an artist, a list, and plays a song or a station; a long press opens a menu (lumen/music.py press())."""
	does = '$VAR[L_Run]action=music&amp;row=$INFO[%s]&amp;n=$INFO[%s]%%s&amp;at=$INFO[Container(%s).Position]&amp;column=$INFO[Container(%s).Column]&amp;line=$INFO[Container(%s).Row])' % (CARD % 'row', CARD % 'n', ID, ID, ID)
	return ('<include name="L_MusicClick"><definition>' + use('L_Press', what=ID, when='!' + LONG, whole=plays(CARD)) + '<onclick condition="!%s">%s</onclick><onclick condition="%s">%s</onclick>' % (LONG, does % '', LONG, does % '&amp;do=menu') +
		'<onclick>ClearProperty(lumen.longpress,home)</onclick></definition></include>')


def remembers(*layouts):
	return styles.remembers('lumen.on.music.', *layouts)


def cards_of(style):
	"""L_Music_<style>: the row's list."""
	one, selected, pitch, wide = CARDS[style]()
	if 'L_CardGlide' not in selected and style != 'songs':  # it doesn't grow, but dips as the others do
		selected = group(use('L_CardPressed', '!' + LITE, mid=MIDDLE[style], id=ID), selected)
	(one, selected), keeps = remembers(one, selected)
	height = STYLES[style][1]
	each = PANELS.get(style, height)
	return ('<include name="L_Music_%s"><definition>%s<control type="%s" id="%s">' % (style, (light() if style == 'songs' else '') + use('L_ReadAgain', id=ID), 'panel' if style in PANELS else 'list', ID) +
		'<visible allowhiddenfocus="$PARAM[cards]">![$PARAM[far]] + $PARAM[cards]</visible>' + box(20, 40, 1900, height) + '<orientation>horizontal</orientation>' +
		keeps + TO_TOP + '<onback>$PARAM[back]</onback><onup>$PARAM[up]</onup><ondown>$PARAM[down]</ondown><include content="L_MusicClick">%s</include>' % param('id', ID) + use('L_Scroll', time=300) +
		'<preloaditems>%d</preloaditems>' % (1 if style == 'stage' else 2) +
		'<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>' % (pitch, each, one, wide, each, selected) +
		'<content target="music" sortby="playlist">$PARAM[path]</content></control></definition></include>')


def row():
	"""L_MusicRow: its title, its cards in its style, and the gap after it."""
	given = {k: '$PARAM[%s]' % k for k in TAKEN}
	return ('<include name="L_MusicRow"><definition><control type="group"><include condition="%s">L_MusicTall</include>%s<height>%d</height>' % (IS_TALL, use('L_RecHomeNotThis', '!' + LITE, id=ID), HEIGHT + PEEK) +
		'<animation effect="fade" start="100" end="0" time="150" condition="$PARAM[passed]">Conditional</animation><visible>$PARAM[shown]</visible><include>L_RowGoes</include>' +
		'<control type="label"><left>40</left><top>-10</top><width>1200</width><height>40</height><font>L_Header</font><textcolor>E6FFFFFF</textcolor><label>$PARAM[title]</label>%s</control>' % not_in_lite('L_RecHomeElse') +
		''.join(use('L_Music_' + style, has(ID, style), **given) for style in STYLES) + '</control>' +
		''.join(use('L_MusicGap', '%s + %s%s' % (has(ID, style), '' if tall else '!', IS_TALL), height=room - TALL_PEEK + TALL_PEEK * 2 - HEIGHT if tall else room - HEIGHT + PEEK, shown='$PARAM[shown]', after='$PARAM[after]')
		        for style, (room, _) in STYLES.items() if room != HEIGHT for tall in (True, False) if tall or style not in BARE) + '</definition></include>' +
		'<include name="L_MusicGap"><definition><control type="group"><height>$PARAM[height]</height><visible>[$PARAM[shown]] + $PARAM[after]</visible></control></definition></include>' +
		'<include name="L_MusicTall"><height>%d</height></include><include name="L_MusicTallPage"><height>%d</height><itemgap>-%d</itemgap></include>' % (TALL, TALL, TALL_PEEK))


# --- what goes from card to card ----------------------------------------------------------------------------------------


def places(of, columns, rows, dx, dy, time):
	"""To the place of the selected card: a step for each column and line it has to go past."""
	past = lambda what, k, most: ' | '.join('Container%s.%s(%d)' % (of, what, n) for n in range(k, most))
	return (''.join(there_and_back(past('Column', k, columns), '%d,0' % dx, time) for k in range(1, columns)) + ''.join(there_and_back(past('Row', k, rows), '0,%d' % dy, time) for k in range(1, rows)))


def over_panel(name, shown, columns, rows, dx, dy, look, set, position='Column', y=None):
	"""A ring over many cards (build_row_styles.py double_ring): as the focus comes to such a row it waits until it is at the place, as it starts from where it last was."""
	steps = lambda time: places('', columns, rows, dx, dy, time).replace('Container.Column', 'Container.' + position)
	return ('<include name="%s"><control type="group"><left>20</left><top>%d</top><visible>%s</visible>' % (name, TOP, shown) +
		'<animation effect="fade" start="0" end="100" delay="180" time="80" reversible="false" condition="!%s">Visible</animation>' % LITE +
		use('L_WrapList', '!' + LITE, set=set, next='$EXP[L_Music_next]', prev='$EXP[L_Music_prev]', first='Container.%s(0)' % position) +
		'<control type="group"><visible>![Control.IsVisible(76%d1) | Control.IsVisible(76%d2)]</visible><animation effect="fade" start="0" end="100" time="80" reversible="false" condition="!%s">Visible</animation>' % (set, set, LITE) +
		'<include condition="!%s">%sSteps</include><include condition="%s">%sStepsLite</include>%s</control></control></include>' % (LITE, name, LITE, name, look) +
		'<include name="%sSteps">%s</include><include name="%sStepsLite">%s</include>' % (name, steps(180), name, steps(1)))


def light():
	"""Behind the songs of a row: the light on the selected one, in the row itself, as the words lie on it."""
	return ('<control type="group"><left>20</left><top>40</top><visible>%s + $PARAM[cards]</visible>' % ON + '<animation effect="fade" start="0" end="100" time="120" reversible="false" condition="!%s">Visible</animation>' % LITE +
		'<control type="group">' + ''.join(use('L_MusicSteps', cond, id=ID, time=time) for cond, time in (('!' + LITE, 180), (LITE, 1))) +
		'<control type="image">%s<texture border="14" colordiffuse="FFFFFFFF">lumen/card14.png</texture>%s</control></control></control>' % (box(20, 8, 590, 76), use('L_CardPressed', '!' + LITE, mid=MIDDLE['songs'], id=ID)))


def rings():
	"""L_MusicRings: over the rows, one for each style in use (Includes_Lumen.xml L_GlideRing)."""
	ring = lambda style, set, when=None, **more: use('L_GlideRing', when or used(style), **{**dict(set=set, next='$EXP[L_Music_next]', prev='$EXP[L_Music_prev]', left=20, top=TOP - (LIFT if style in BARE else 0), shown='$EXP[L_On_%s]' % style, zoom=100, center='0,0', mid=MIDDLE[style]), **more})
	goes = group(not_in_lite('L_RecHomeRing'), '@')  # with the picture of the card; round a whole card it stays and leaves with that
	return '<include name="L_MusicRings">' + goes.replace('@', ''.join((
		ring('cover', 91, pitch=298, w=290, h=290, texture='ring_square_cover.png', zoom=105, center='155,90'),
		ring('round', 92, pitch=296, w=280, h=280, texture='ring_face_big.png', zoom=105, center='150,90'),
		ring('vinyl', 93, pitch=358, w=350, h=350, texture='ring_square_sleeve.png'),
		ring('rank', 95, pitch=460, left=190, w=290, h=290, texture='ring_square_cover.png', zoom=105, center='155,90'),
		*[ring(style, set, 'true', shown=' | '.join('Control.HasFocus(%d)' % id for id in FOUND[style]), next='$EXP[L_Find_next]', prev='$EXP[L_Find_prev]', top=TOP, zoom=105, **more) for style, set, more in (
			('cover', 761, dict(pitch=298, w=290, h=290, texture='ring_square_cover.png', center='155,90')), ('round', 762, dict(pitch=296, w=280, h=280, texture='ring_face_big.png', center='150,90')))],
		*[use('L_MusicRing_' + style, used(style)) for style in ('shelf', 'twin')]))) + ring('tracks', 94, pitch=768, w=760, h=350, texture='ring_landscape_tracks.png') + use('L_MusicRing_stage', used('stage')) + '</include>' + (
		'<include name="L_MusicRing_stage"><control type="group"><left>20</left><top>%d</top><visible>$EXP[L_On_stage]</visible>%s%s</control></include>' % (
			TOP - LIFT, '<animation effect="fade" start="0" end="100" time="150" reversible="false" condition="!%s">Visible</animation>' % LITE, use('L_RingLook', w=1580, h=660, texture='ring_landscape_bill.png', border=40, zoom=100, center='0,0', mid=MIDDLE['stage']))) + (
		over_panel('L_MusicRing_shelf', '$EXP[L_On_shelf]', 24, 1, 70, 0, use('L_RingLook', w=350, h=350, texture='ring_square_sleeve.png', zoom=100, center='0,0', mid=MIDDLE['shelf']), 96, 'Position') +
		over_panel('L_MusicRing_twin', '$EXP[L_On_twin]', 10, 2, 195, PANELS['twin'], use('L_RingLook', w=195, h=195, texture='ring_square_small.png', zoom=106, center='107,100', mid=MIDDLE['twin']), 97))


# --- the page ---------------------------------------------------------------------------------------------------------


def not_in_lite(name):
	return '<include condition="!%s">%s</include>' % (LITE, name)


def page():
	p = home.music_page()
	rows = p['rows']
	out = ['<include name="L_MusicPage"><control type="group">', home.layer('music', 2), not_in_lite('L_RecHomeRolls'), '<control type="group"><top>%d</top><include condition="%s">L_MusicLift</include>' % (home.ROWS_TOP, IS_TALL),
		'<control type="grouplist" id="%d"><width>1920</width><include condition="%s">L_MusicTallPage</include><height>%d</height><itemgap>%d</itemgap>' % (p['group'], IS_TALL, HEIGHT + PEEK, -PEEK),
		use('L_Scroll', time=250), '<orientation>vertical</orientation>']
	for i, r in enumerate(rows):
		block = rows[i // home.BLOCK * home.BLOCK]['id']  # by fours, as many as there are: the skin string has each row (lumen/music.py told())
		when = ' condition="String.IsEmpty(%s) | String.Contains(%s,%d)"' % (SETTING, SETTING, block) if i >= home.BLOCK else ''
		out.append('<include content="L_MusicRow"%s>' % when + ''.join(home.param(k, v) for k, v in (
			('id', str(r['id'])), ('title', r['title']), ('path', r['path']), ('shown', home.shown_condition(rows, i)), ('up', str(rows[i - 1]['id'] if i else p['tab'])), ('down', str(rows[i + 1]['id']) if i + 1 < len(rows) else 'noop'),
			('back', 'SetFocus(%d)' % p['tab']), ('passed', home.on_rows(rows[i + 1:])), ('far', home.far_condition(rows, i)), ('cards', home.has_cards(r)), ('after', home.after_condition(rows, i)))) + '</include>')
	return ''.join(out) + '</control></control>' + empty() + '</control></include>'


def empty():
	"""Shown before there is any music: what to do about it."""
	from build_dialogs import pill_button
	as_text = lambda element: '\n'.join(element.lines())
	button = lambda id, text, does: as_text(pill_button(id, text, None)).replace('</control>', '<onclick>$VAR[L_Run]action=music&amp;do=%s)</onclick></control>' % does)
	return ('<control type="group"><top>380</top><visible>%s</visible>' % home.MUSIC_NONE + words(0, 0, 1920, 60, 'L_PageTitle', '$LOCALIZE[31307]', align='center') + words(0, 66, 1920, 40, 'L_Meta', '$LOCALIZE[31308]', 'B3FFFFFF', 'center') +
		'<control type="grouplist" id="2680"><left>0</left><top>150</top><width>1920</width><height>64</height><orientation>horizontal</orientation><align>center</align><itemgap>20</itemgap><usecontrolcoords>true</usecontrolcoords><onup>9007</onup><onback>9007</onback>' +
		button(home.MUSIC_EMPTY, '$LOCALIZE[31309]', 'add_folder') + button(home.MUSIC_EMPTY + 1, '$LOCALIZE[31310]', 'add_addon') + '</control></control>')


def hero():
	"""What is said of the card that has the focus, and its cover, when what is behind the page is only that, blurred."""
	text = home.HERO_IDS['music']
	return ('<include name="L_MusicHero"><control type="group">' + not_in_lite('L_RecHomeElse') + '<include condition="%s">L_MusicFades</include>' % IS_TALL + '<include content="L_MusicHeroText" condition="!%s" />' % LITE +
		'<control type="group">%s%s</control></control></include>' % (home.layer('music', 0), use('L_MusicCrisp', page='music')) +
		'<include name="L_MusicHeroText"><definition><control type="group">%s<include content="L_HeroText">%s</include></control></definition></include>' % (home.layer('music', 0), ''.join(
			[home.param(n, '$VAR[L_Hero_music_%s]' % n) for n in ('logo', 'name', 'translated', 'meta', 'plot', 'scrolled')] + [home.param('rest', '$EXP[L_Rest]'), home.param('home', 'false'), home.param('ids', str(text))])) +
		'<include name="L_MusicCrisp"><definition>%s%s</definition></include>' % tuple('<control type="image">%s%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/mask_cover.png">$VAR[L_Hero_$PARAM[page]_crisp]</texture></control>' % (box(1490, 150, 340, 340), how)
			for how in (use('L_FadeTime', time=300), '<include>L_HeldNow</include>')))


def index():
	return ('<include name="L_MusicIndex"><control type="list" id="%d"><left>-20</left><top>-20</top><width>10</width><height>10</height><orientation>horizontal</orientation><itemlayout width="10" height="10" /><focusedlayout width="10" height="10" />'
		'<content sortby="playlist">$VAR[L_Rows_index_music]</content></control></include>' % home.MUSIC_INDEX)


def not_lite_here(text):
	return '<include content="L_NotLite" condition="!%s">%s</include>' % (LITE, text)


SEEN = 'String.IsEmpty(Window(Home).Property(lumen.mus.starts))'  # not while the first song is about to open the player (lumen/music.py foreground())


def pill(whole=False, x=None, id=None, keys='', shade='FF4A4A52'):
	"""Beside the tabs while music plays, on every page of Home: what plays; OK opens the player. id, x, keys: on the pages of the music, at the top right (build_records.py)."""
	x, w = x or home.PLAYING_X, home.PLAYING_W
	on = home.ON % (id or home.PLAYING)
	# the bars move while it plays (plays.gif, make_textures.py) and lie low and still while it is paused; in Lite they stand still, high or low
	three = lambda colour, of=1, *more: group(*more, *(image(x + w - 52 + 9 * k, 80 - tall, 5, tall, 'lumen/white.png', colour) for k, tall in enumerate(round(tall * of) for tall in (12, 22, 16))))
	sinks = anim('Visible', 'fade', 0, 100, 200) + anim('Hidden', 'fade', 100, 0, 200)
	bars_ = lambda colour: three(colour, .35) + three(colour, 1, vis('!Player.Paused + ' + LITE)) + group(vis('!Player.Paused + !' + LITE), sinks, image(x + w - 52, 48, 32, 32, 'lumen/plays.gif', colour))
	said = lambda ink, soft, when: group(home.gives_way(when), words(x + 64, 44, w - 128, 32, 'L_SrcL2', '$INFO[MusicPlayer.Title]', ink), words(x + 64, 70, w - 128, 28, 'L_Small', '$INFO[MusicPlayer.Artist]', soft), bars_(ink))
	cover = image(x + 8, 48, 48, 48, 'lumen/white.png', 'FF3A3A42', mask='mask_round.png') + '<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/mask_round.png">$INFO[MusicPlayer.Cover]</texture></control>' % box(x + 8, 48, 48, 48)
	if whole:  # by itself, as it is without the focus but for its colour: over it, while its controls are open under it (build_now_playing.py mini()). shade: another one
		return image(x, 40, w, 64, 'lumen/pill.png', shade, border=32) + cover + (said(DARK, 'B3141418', 'false') if shade == 'lumen_focus' else said(INK, DIM, 'false'))
	if id:
		lit = '<control type="image">%s<texture border="32" colordiffuse="lumen_focus">lumen/pill.png</texture><visible>%s</visible>%s</control>' % (box(x, 40, w, 64), on, not_lite_here(anim('Visible', 'fade', 0, 100, 160) + anim('Hidden', 'fade', 100, 0, 160)))
		return group(vis('%s + %s' % (home.PLAYS, SEEN)), not_lite_here(anim('Visible', 'fade', 0, 100, 240) + anim('Hidden', 'fade', 100, 0, 240)), image(x, 40, w, 64, 'lumen/pill.png', 'CC2B2B30', border=32), lit, cover, said(INK, DIM, on), said(DARK, 'B3141418', '!' + on),
			'<control type="button" id="%d">%s<label /><texturefocus /><texturenofocus /><visible>%s</visible>%s</control>' % (id, box(x, 40, w, 64), home.PLAYS, keys))
	starts = '<control type="group"><visible>%s + !%s + %s</visible>' % (home.PLAYS, home.SEARCH, SEEN) + ''.join(not_in_lite(n) for n in ('L_HomeClock', 'L_HomePill', 'L_HomeClockBack', 'L_TabFades', 'L_RecHomePill'))
	# Under: below the tabs' light, which glides over it to its place here, or on to the settings icon (build_home.py marks)
	return ('<include name="L_MusicPillUnder">' + starts + image(x, 40, w, 64, 'lumen/pill.png', 'CC2B2B30', border=32) + '</control></include>\n<include name="L_MusicPill">' + starts +
		'<control type="group">%s%s</control>' % (home.rests(home.PLAYING), image(x, 40, w, 64, 'lumen/pill.png', 'lumen_focus', border=32)) +
		cover +
		said(INK, DIM, on) + said(DARK, 'B3141418', '!' + on) +
		'<control type="button" id="9011">%s<label /><texturefocus /><texturenofocus />%s%s<onleft>9007</onleft><onright>9010</onright><onback>9007</onback>%s</control></control></include>' % (
			box(x, 40, w, 64), '<onclick condition="%s">SetProperty(lumen.np.from,pill,home)</onclick><onclick condition="%s">ActivateWindow(visualisation)</onclick><onclick condition="!%s">NotifyAll(plugin.video.lumen,np.player)</onclick>' % ((LITE,) * 3), home.leaves_down(home.PLAYING), ''.join('<ondown condition="%s">%s</ondown>' % (home.PAGE % page, to) for page, to in (('movies', 1100), ('tv', 1200), ('surprise', 1721), ('search', 1300), ('library', 9004), ('music', home.MUSIC_ROWS)))))


def fades():
	"""What the cards and the page do with the focus."""
	bare = '$EXP[L_MusicOnBare]'
	step = lambda name, by, effect='slide', rest='0,0': '<include name="%s"><include condition="!%s">%sSlow</include><include condition="%s">%sNow</include></include><include name="%sSlow">%s</include><include name="%sNow">%s</include>' % (
		name, LITE, name, LITE, name, name, there_and_back(bare, by, 250, effect, rest), name, there_and_back(bare, by, 1, effect, rest))
	return ('<include name="L_MusicNames">%s%s</include>' % (anim('Focus', 'slide', '0,0', '0,14', 180, '!Skin.HasSetting(lumen_no_zoom)', OUTWARD), anim('Unfocus', 'slide', '0,14', '0,0', 180, '!Skin.HasSetting(lumen_no_zoom)', OUTWARD)) +
		'<include name="L_MusicLights">%s%s</include>' % (anim('Focus', 'fade', 0, 100, 180, None, OUTWARD), anim('Unfocus', 'fade', 100, 0, 180, None, OUTWARD)) +
		# under the dark words, in the pace of the light (OUTWARD): whole until they cover them, and at once as the focus leaves. Were they to fade, the row left would be dark with no light behind it
		'<include name="L_MusicGoes">%s%s</include>' % (anim('Focus', 'fade', 100, 0, 1, None, ' delay="180"'), anim('Unfocus', 'fade', 100, 100, 0)) +
		'<include name="L_MusicInk"><definition>%s%s</definition></include>' % tuple(anim(kind, 'fade', 0, 0, 180, None, OUTWARD).replace('start="0" end="0"', way) for kind, way in (('Focus', 'start="$PARAM[least]" end="100"'), ('Unfocus', 'start="100" end="$PARAM[least]"'))) +
		'<include name="L_MusicWords"><definition>%s</definition></include>' % anim('Focus', 'fade', 0, 100, 220, styles.STEPPED, ' delay="160"') +
		'<include name="L_MusicSteps"><definition>%s</definition></include>' % places('($PARAM[id])', 3, 4, 614, PANELS['songs'], 0).replace('time="0"', 'time="$PARAM[time]"') +
		step('L_MusicLift', '0,-%d' % LIFT) + step('L_MusicFades', '0', 'fade', '100') + '<include name="L_MusicBareFades"><include condition="%s">L_MusicFades</include></include>' % IS_TALL)


def expressions():
	moved = lambda way, ids=IDS: ' | '.join('Container(%d).%s' % (id, way) for id in ids)
	found = [id for ids in FOUND.values() for id in ids]
	named_ = {**{'L_On_' + style: on(style) for style in STYLES}, 'L_MusicOnBare': ' | '.join('$EXP[L_On_%s]' % style for style in BARE), 'L_Music_next': moved('OnNext'), 'L_Music_prev': moved('OnPrevious'), 'L_Find_next': moved('OnNext', found), 'L_Find_prev': moved('OnPrevious', found)}
	return '\n'.join('<expression name="%s">%s</expression>' % item for item in named_.items())


def build():
	parts = [expressions(), index(), page(), hero(), find_hero(), pill(), row(), find_row(), click(), *[cards_of(style) for style in STYLES], styles.turn_includes(62, 330, CLOSED['opened']), CLOSED[62], rings(), fades()]
	return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- GENERATED by tools/build_music.py: the Music tab of Home -->\n<includes>\n%s\n</includes>\n' % '\n'.join(parts)


if __name__ == '__main__':
	import xml.dom.minidom
	text = build()
	xml.dom.minidom.parseString(text.encode('utf-8'))
	with open(OUT, 'w', encoding='utf-8') as f:
		f.write(text)
	print('wrote', os.path.abspath(OUT))
