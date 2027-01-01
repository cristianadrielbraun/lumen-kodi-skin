#!/usr/bin/env python3
"""Generates skin.lumen/xml/Custom_1180_LumenRecords.xml, the pages of an album, an artist, a playlist and a genre, and Includes_LumenRecords.xml, what they are made of.

Run: python3 tools/build_records.py, after build_music.py, whose cards they use, and before build_all_lights.py (their buttons).

They are all one window, a dialog over whatever is open: that stays as it is, so Back is there at once (Includes_Lumen.xml L_Covered). It has two sides, a and b.
Each holds a page, and lumen.mus.at says which side is seen: from one page to the next the other side is filled and then seen
(plugin.video.lumen lumen/records.py), and going out there is none. So all ways between pages are one movement: the texts fade over, and the cover goes from
its card to its place on the page, or back. The card's place is lumen.mus.spot (spots()), lumen.mus.way which way it goes.

As the window opens neither side is seen: button 2691 gets the focus then, and brings the first (lumen.mus.first). Kodi does what is true as a window loads without
moving anything. Back is a button too, 2692: a row's onback can only move the focus.

An album's and an artist's page have two looks, which are chosen in Lumen settings > Home (build_settings.py): lumen_album_page: below, songs under the title; else beside the cover.
lumen_artist_page: wide, the artist's large picture; else a round one, as also for artists that have no large one.
A playlist's page (songs of many, each with its cover) goes by the album's, a genre's (rows of albums, artists and songs) by the artist's; for wide it has a wall of its covers instead of
a large picture. Their own picture is made of four covers (lumen/music.py whole()).

A side's controls, from 2700 and from 2800: 01, 02 the buttons beside a cover (11 Play, 12 Shuffle; 13 artist, 14 about), 03 the same in one line (15 to 18), 04 an artist's (21 Play, 22 Shuffle,
23 biography), 05 a genre's (25 Shuffle, 26 Play), 30 an album's songs, 35 a playlist's below its picture, 40 an artist's albums, 50 the songs played most, 60 more by an album's
artist; of a genre 70 albums, 75 artists, 80 songs, 85 artists alone, a smart playlist's. Button 2693 has the focus while a song of a playlist is moved (lumen/records.py carry()).
All there are of a kind (every(), lumen/allmusic.py): 06 its orders (41 to 44), 90 a wall of covers, 91 of round pictures, 92 and 93 the same in one row, as the setting lumen_all_page wants
it; beside a wall its letters, 95 and 96, and the button that has the focus on them, 97 and 98.
What plays, 2694, is at the top right of all pages, as Home has it beside its tabs.

It writes plugin.video.lumen/resources/places.json too: where the cards and songs are, for the menu that opens beside them (lumen/musicmenu.py)."""
import json
import os
import re
import sys
import xml.dom.minidom

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_home as home  # noqa: E402
import build_music as music  # noqa: E402
import build_row_styles as styles  # noqa: E402
from build_dialogs import pill_button  # noqa: E402
from build_row_styles import KEEPS_ON, LITE, P, anim, box, group, image, use, vis, words  # noqa: E402

XML = os.path.join(home.ROOT, 'skin.lumen', 'xml')
WINDOW, GROUP, STARTS, BACK, HOLDS, PLAYING, WAITS, AFTER, MARKS = 1180, 2690, 2691, 2692, 2693, 2694, 2695, 2696, 2697
FIRST = 'other', 'near', 'far', 'ring', 'was', 'rolls'  # of the way of the page that came first, which Back to Home takes again: lumen.mus.home.other... Keep in sync with lumen/records.py
SIDES = {'a': 2700, 'b': 2800}
BELOW, WIDE = 'String.IsEqual(Skin.String(lumen_album_page),below)', 'String.IsEqual(Skin.String(lumen_artist_page),wide)'
TIME, FADE, LEAVES, LATER = 320, 260, 120, 90  # the cover's way, a page's words coming, going; they come once most of the others are gone
ROLLS = TIME + 60  # See all: a whole row goes with the card
RISE = 36  # the words go up as a page opens, and come from below; down on the way back
LASTS = 200  # how long a page is still drawn as it goes: all there are go a little later than words
HANDS = TIME - 20  # what flew gives way to the card itself, which lies under it: at its place but for a part of a pixel
SMOOTH = ' tween="cubic" easing="out"'
prop = lambda name: 'Window(Home).Property(lumen.mus.%s)' % name
is_ = lambda name, value: 'String.IsEqual(%s,%s)' % (prop(name), value)
some = lambda name: '!String.IsEmpty(%s)' % prop(name)
SOFT, DIM = 'CCFFFFFF', 'B3FFFFFF'
FREE = 'String.IsEmpty(%s)' % prop('holds')  # not as the page comes back from the player: it is as it was, also when it is up for its last row
WALL = 12  # covers of it: as lumen/records.py has them

# where a page has its cover: x, y, how large, its mask. The songs beside it: x, y, w, a row's height, how many
PLACES = {'side': (40, 90, 480, 'mask_record.png'), 'below': (40, 86, 320, 'mask_sleeve.png'), 'round': (40, 86, 320, 'mask_round.png'),
	# where one goes that has no place on the page, and melts into what is there: the large picture, the first card of all there are, on their wall and in their row
	'wide': (1010, 20, 720, 'mask_round.png'), 'wall': (33, 214, 284, 'mask_record.png'), 'line': (33, 556, 284, 'mask_record.png')}
FIRSTS = 'wall', 'line'
MELTS = ('wide', *FIRSTS)
ASIDE = 400  # a point's x is said as so much more: a cover can begin beside the screen. Keep in sync with lumen/records.py marks()
# and where the player has it, when a page opens over that: as in build_now_playing.py COVER, COVERS, OPENED, LABEL, and in its queue, wide and narrow
PLAYER = {'npside': (40, 90, 540), 'npmid': (660, 70, 600), 'npmido': (320, 70, 600), 'npphoto': (40, 692, 220), 'npphotoo': (40, 692, 220), 'npdisc': (333, 413, 254), 'npdisco': (-287, 413, 254),
	'npks': (40, 90, 480), 'npkb': (40, 86, 320),  # the cover of a page here, which another page takes on
	**{'%s%d' % (name, n): (x + 12, 182 + 88 * n, 60) for name, x in (('npq', 680), ('npr', 1180)) for n in range(10)}}
SONGS = 700, 78, 1180, 82, 11
LINE = 84, 5  # below: a line's height, how many in a column
TEXT = 400  # beside the smaller cover
ALBUMS_TOP, WIDE_BY = 596, 54  # the first row's covers on an artist's page, and how much lower with the large picture
MORE_TOP, MORE_UP = 1080, 560  # the last row of the album page with songs below, and how far the page goes up for it
SONGS_UP = 446  # and an artist's for the songs
LIST_LINES, LIST_TOP = 6, 480  # a playlist below its picture: songs in a column, and where they begin
LIST_UP, GENRE_UP = 40, 84  # how much higher the buttons of a playlist beside its songs, and of a genre and a playlist beside its smaller picture, are than an album's
PILL_X, PILL_LOW = 1880 - home.PLAYING_W, 48  # what plays, and how much lower the songs beside the cover are under it
WALL_TOP, WALL_PITCH, ACROSS = 218, 372, 298  # of all there are: the first covers, from one to the next
RAIL_X, RAIL_TOP, LETTER = 1842, 214, (52, 32)  # its letters
GENRE_TOP, GENRE_WIDE, ARTISTS_AT = 560, 620, 274  # a genre's albums, with the wall too, and its artists once the page went up for them


def not_lite(*parts):
	return '<include content="L_NotLite" condition="!%s">%s</include>' % (LITE, ''.join(parts))


def only(condition, *parts):
	"""Read by Kodi only with that setting: it reads the window again as it opens after a change."""
	return '<include content="L_NotLite" condition="%s">%s</include>' % (condition, ''.join(parts))


# in what can have the focus, which has to know by itself that its page went (Kodi would give it the focus inside a hidden group): it stays to be seen as the page fades
STAYS = not_lite(anim('Hidden', 'fade', 100, 100, LASTS))


# --- the cover's way ------------------------------------------------------------------------------------------------------


def spots(wide=False):
	"""{style of a row of Home, or 'page': {spot: (x, y, how large the cover is there)}}. wide: with those that only a wider screen shows (beyond())."""
	many = lambda some, more: more if wide else some
	top = music.TOP + 20
	row = lambda style, x, pitch, side, count, y=top: {'%s%d' % (style, n): (x + pitch * n, y, side) for n in range(count)}
	zoomed = lambda some, by, up: {k: (x - s * (by - 1) / 2, y - (up - 20) * (by - 1), s * by) for k, (x, y, s) in some.items()}  # up: the zoom's centre in its card
	return {
		'cover': zoomed(row('cover', 40, 298, 270, many(6, 8)), 1.05, 90), 'round': zoomed(row('round', 40, 296, 260, many(6, 8)), 1.05, 90), 'vinyl': row('vinyl', 40, 358, 330, many(5, 7)), 'shelf': row('shelf', 40, 70, 330, many(23, 32)),
		'stage': row('stage', 96, 1588, 300, 1, music.TOP - music.LIFT + 304), 'tracks': row('tracks', 40, 768, 330, many(2, 3), top - music.LIFT), 'rank': zoomed(row('rank', 210, 460, 270, many(4, 5)), 1.05, 90),
		'twin': {'twin%d_%d' % (c, r): (40 + 195 * c, top + music.PANELS['twin'] * r, 175) for c in range(many(9, 12)) for r in range(2)},
		'songs': {'songs%d_%d' % (c, r): (50 + 614 * c, music.TOP + 16 + music.PANELS['songs'] * r, 60) for c in range(many(3, 4)) for r in range(4)},
		'page': {**zoomed(row('albums', 40, 298, 270, many(6, 8), ALBUMS_TOP), 1.05, 90), **zoomed(row('lower', 40, 298, 270, many(6, 8), ALBUMS_TOP + WIDE_BY), 1.05, 90), **zoomed(row('more', 40, 298, 270, many(6, 8), MORE_TOP - MORE_UP), 1.05, 90),
			**zoomed(row('genre', 40, 298, 270, many(6, 8), GENRE_TOP), 1.05, 90), **zoomed(row('genrew', 40, 298, 270, many(6, 8), GENRE_WIDE), 1.05, 90), **zoomed(row('artists', 40, 296, 260, many(6, 8), ARTISTS_AT), 1.05, 90),
			**zoomed({'wall%d_%d' % (c, r): (40 + ACROSS * c, WALL_TOP + WALL_PITCH * r, 270) for c in range(many(6, 8)) for r in range(2)}, 1.05, 90), **zoomed(row('people', 40, 296, 260, many(6, 8), GENRE_TOP), 1.05, 90), **zoomed(row('peoplew', 40, 296, 260, many(6, 8), GENRE_WIDE), 1.05, 90)}}


def beyond():
	"""{spot: where}: what only a wider screen shows. No table has these: a cover finds them by lumen.mus.far, as those in the player."""
	known = [name for there in spots().values() for name in there]
	return {name: at for there in spots(True).values() for name, at in there.items() if name not in known}


def flights():
	"""L_RecSlides_<place>_<from> and L_RecSizes_...: of a cover in its place, which comes from a card's, and goes back to it."""
	out = []
	for place, (x, y, side, _) in PLACES.items():
		out.append(from_anywhere(place) if place != 'wide' else held(place))
		if place in MELTS:
			continue
		for style, there in spots().items():
			slides, sizes = [], []
			for spot, (sx, sy, small) in there.items():
				at = is_('spot', spot)
				for when, there_first in (('$EXP[L_RecIn_$PARAM[side]]', True), ('$EXP[L_RecOut_$PARAM[side]]', False)):
					ends = lambda a, b: (a, b) if there_first else (b, a)
					when = '%s + %s' % (when, at)
					slides.append(anim('Conditional', 'slide', *ends('%d,%d' % (round(sx - x), round(sy - y)), '0,0'), TIME, when, SMOOTH))
					sizes.append(anim('Conditional', 'zoom', *ends('%.2f' % (100 * small / side), '100'), TIME, when, SMOOTH + ' center="%d,%d"' % (x, y)))
			for name, moves in (('Slides', slides), ('Sizes', sizes)):
				out.append('<include name="L_Rec%s_%s_%s"><definition>%s</definition></include>' % (name, place, style, ''.join(moves)))
		for name in ('Slides', 'Sizes'):
			out.append('<include name="L_Rec%s_%s"><definition>%s</definition></include>' % (name, place, ''.join(use('L_Rec%s_%s_%s' % (name, place, style), None if style in ('page', *music.FOUND) else music.used(style), side='$PARAM[side]') for style in spots()) + use('L_RecAny%s_%s' % (name, place), side='$PARAM[side]', at='far')))
	return ''.join(out)


def digits():
	"""[(mark, x, y)]: a point of the screen as steps that add up to it (plugin.video.lumen lumen/records.py marks()), for where Kodi begins one movement of a control only: six groups, four
	steps across and four down in each. Of a table with a line for each card there would be one for each place."""
	return [('%s%d%d' % (letter, x, y), x * 4 ** k, y * 4 ** k) for k, letter in enumerate('abcdef') for x in range(4) for y in range(4) if x or y]


def bits():
	"""The same for movements that go by a condition, which add up by themselves."""
	return [('%s%s' % (axis, letter), *((2 ** k, 0) if axis == 'x' else (0, 2 ** k))) for axis in 'xy' for k, letter in enumerate('abcdefghijkl')]


def sizes(*some_):
	return sorted({round(size) for there in some_ or (*spots().values(), PLAYER) for _, _, size in there.values()} | (set() if some_ else {48, 60, 64, 320, 480}))


def from_anywhere(place):
	"""L_RecAnySlides_<place>, L_RecAnySizes_...: from where lumen.mus.<at> says: 'near' the place on Home, 'far' what no table has, in the player."""
	x, y, side, _ = PLACES[place]
	said = lambda mark: 'String.Contains(Window(Home).Property(lumen.mus.$PARAM[at]),%s)' % mark
	def both(effect, there, rest, mark, more=''):
		return ''.join(anim('Conditional', effect, *ends, ROLLS if place in FIRSTS else TIME, '$EXP[L_Rec%s_$PARAM[side]] + %s' % (way, said(mark)), SMOOTH + more) for way, ends in (('In', (there, rest)), ('Out', (rest, there))))
	slides = both('slide', '%d,%d' % (-x - ASIDE, -y), '0,0', 'p') + use('L_RecBitsFirst' if place in FIRSTS else 'L_RecBits', side='$PARAM[side]', at='$PARAM[at]')
	home_ = [there for style, there in spots().items() if style != 'page']
	zooms = ''.join(both('zoom', '%.2f' % (100 * size / side), '100', 'z%d.' % size, ' center="%d,%d"' % (x, y)) for size in (sizes(*home_) if place in MELTS else sizes(PLAYER, beyond())))
	return ('<include name="%s"><definition>%s</definition></include>' % ('L_RecBits' if place == 'side' else 'L_RecBitsFirst', ''.join(both('slide', '%d,%d' % (dx, dy), '0,0', mark) for mark, dx, dy in bits())) if place in ('side', FIRSTS[0]) else '') + ''.join(
		'<include name="L_RecAny%s_%s"><definition>%s</definition></include>' % (name, place, moves) for name, moves in (('Slides', slides), ('Sizes', zooms)))


def held(place):
	"""L_RecHold...: the same, for a picture that stays where its card is."""
	x, y, side, _ = PLACES[place]
	said = lambda mark: 'String.Contains(%s,%s)' % (prop('near'), mark)
	stays = lambda effect, there, mark, more='': anim('Conditional', effect, there, there, 1, '$EXP[L_RecFlies_$PARAM[side]] + %s' % said(mark), more)
	return ('<include name="L_RecHoldSlides_%s"><definition>%s</definition></include>' % (place, stays('slide', '%d,%d' % (-x - ASIDE, -y), 'p') + ''.join(stays('slide', '%d,%d' % (dx, dy), mark) for mark, dx, dy in bits())) +
		'<include name="L_RecHoldSizes_%s"><definition>%s</definition></include>' % (place, ''.join(stays('zoom', '%.2f' % (100 * size / side), 'z%d.' % size, ' center="%d,%d"' % (x, y)) for size in sizes(*[there for style, there in spots().items() if style != 'page'], spots()['page']))))


def expressions(side):
	at = is_('at', side)
	return ('<expression name="L_RecGoes_%s">!%s + [%s | %s]</expression>' % (side, at, is_('way', 'in'), is_('way', 'out')) + '<expression name="L_RecReturns_%s">%s + %s</expression>' % (side, at, is_('way', 'back')) +
		'<expression name="L_RecFlies_%s">%s + [[%s + %s] | [!%s + %s]]</expression>' % (side, some('spot'), at, is_('way', 'in'), at, is_('way', 'back')) + '<expression name="L_RecIn_%s">%s + %s</expression>' % (side, at, is_('way', 'in')) + '<expression name="L_RecOut_%s">!%s + %s</expression>' % (side, at, is_('way', 'back')))


ONE_ROW = 'String.IsEqual(Skin.String(lumen_all_page),row)'
FIRST_IS = {'wall': '![%s]' % ONE_ROW, 'line': ONE_ROW}


def art_of(side, place, mask=None):
	(x, y, w, its), own = PLACES[place], lambda name: prop('%s.%s' % (side, name))
	icon, mask = w * 5 // 9, mask or its
	return (image(x, y, w, w, 'lumen/white.png', 'FF26262B', mask=mask) + image(x + (w - icon) // 2, y + (w - icon) // 2, icon, icon, '$INFO[%s]' % own('icon')) +
		'<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/%s">$INFO[%s]</texture></control>' % (box(x, y, w, w), mask, own('cover')))


def cover_at(side, place, when, art=None):
	"""A side's cover, over both pages. The way of one that comes begins at its card, so it is there at once; one that has no way fades with its page, and one that comes from another picture
	(lumen.mus.other) fades on its way, over that one if it goes with it (lumen.mus.was). To and from the player it goes and comes at once: the veil has the same one below it (veil())."""
	at, art, melts = is_('at', side), art or art_of(side, place), place in MELTS
	flies = '$EXP[L_RecFlies_%s]' % side
	comes, goes = '$EXP[L_RecIn_%s] + %s' % (side, some('spot')), '$EXP[L_RecOut_%s] + %s' % (side, some('spot'))
	fade = lambda start, end, time, when, delay=0: anim('Conditional', 'fade', start, end, time, when, ' delay="%d"' % delay if delay else '')
	lifts = ''
	if place == 'wide':
		# the artist's portrait has no place on a page with the large picture: it lifts a little out of its card and melts while that one comes, and comes down into it again
		fades = fade(100, 0, 180, comes, 40) + fade(0, 100, 180, goes, TIME - 180 - 50)
		x, y, w, _ = PLACES[place]
		lifts = anim('Conditional', 'slide', '0,0', '0,-%d' % LIFTS, TIME, comes, SMOOTH) + anim('Conditional', 'slide', '0,-%d' % LIFTS, '0,0', TIME, goes, SMOOTH)
		grows = ' center="%d,%d"' % (x + w // 2, y + w // 2)
		art = group(not_lite(anim('Conditional', 'zoom', 100, 108, TIME, comes, SMOOTH + grows) + anim('Conditional', 'zoom', 108, 100, TIME, goes, SMOOTH + grows)), art + ring_round(side, place))
	elif melts:
		# the card See all: it has become the first of all there are as it moves off, and that lies under it until they have come
		fades = ''
		x, y, w, its = PLACES[place]
		first = '<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/%s">$INFO[%s]</texture></control>'
		faces = '[%s | %s]' % (some(side + '.rounds'), some(side + '.faces'))
		under = ''.join(group(vis(when_), first % (box(x, y, w, w), mask, prop(side + '.first'))) for when_, mask in ((faces, 'mask_round.png'), ('!' + faces, its)))
		art = (group(vis(comes), not_lite(fade(100, 0, 1, comes, ROLLS)), under) + group(not_lite(fade(100, 0, 140, comes), fade(0, 100, 140, goes)), art) + ring_round(side, place))
	else:
		mixed = some('other') + ' + ' + some('was')
		fades = (fade(100, 0, LEAVES, '!%s + !%s + %s' % (at, flies, BARE)) + fade(100, 0, 0, '!%s + !%s + !%s' % (at, flies, BARE)) +
			fade(0, 100, 180, '%s + %s + !%s' % (comes, some('other'), some('was'))) + fade(100, 0, 180, '%s + %s + !%s' % (goes, some('other'), some('was')), TIME - 180))
		x, y, w, its = PLACES[place]
		was = lambda when_, mask: '<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/%s">$INFO[%s]</texture>%s</control>' % (box(x, y, w, w), mask, prop('was'), vis(when_))
		round_ = is_('wasround', '1')
		art = (group(vis('%s + %s' % (flies, mixed)), not_lite(fade(100, 0, 150, comes, 110), fade(0, 100, 150, goes, 40)), was(round_, 'mask_round.png') + was('!' + round_, its if its != 'mask_round.png' else 'mask_sleeve.png')) +
			group(not_lite(fade(0, 100, 150, '%s + %s' % (comes, mixed), 40), fade(100, 0, 150, '%s + %s' % (goes, mixed), 110)), art) + ring_round(side, place))
	# that it comes is asked once, as it is there: the veil goes a moment later, and a condition that turns true then would fade it in again
	returns = '%s + $EXP[L_RecReturns_%s]' % (BARE, side)
	visible = '' if melts else (anim('Visible', 'fade', 0, 100, 1, '%s + %s' % (returns, some('was')), ' delay="%d"' % HANDS) +  # its picture is on its way back, as another page's
		anim('Visible', 'fade', 0, 100, FADE, '!%s + %s + %s' % (flies, BARE, some('way')), ' delay="%d"' % LATER) + anim('Visible', 'fade', 0, 100, FADE, '!%s + %s' % (flies, BARE)))
	return group(vis(at), not_lite(anim('Hidden', 'fade', 100, 100, ROLLS if place in FIRSTS else TIME), visible),
		group(vis('%s + %s' % (when, flies + ' + !' + LITE) if melts else when), '' if melts else not_lite(roll(side)) + rolls_at_once(side), group(not_lite(fades, lifts), group(not_lite(way('Slides', place, side)), group(not_lite(way('Sizes', place, side)), art)))))


LIFTS = 40


def ring_round(side, place):
	"""The ring of the card that was pressed goes with its picture, and is gone before one sees that it grows; on the way back it is there again as the picture lands."""
	x, y, w, _ = PLACES[place]
	def one(texture, size, when):
		k = w / size
		return image(round(x - 10 * k), round(y - 10 * k), round(w + 20 * k), round(w + 20 * k), 'lumen/' + texture, when=when)
	faces = is_(side + '.kind', 'artist')
	look = one('ring_face_big.png', 260, None) if place == 'round' else one('ring_square_cover.png', 270, None) if place != 'wide' else one('ring_face_big.png', 260, faces) + one('ring_square_cover.png', 270, '!' + faces)
	if place in FIRSTS:  # it stays, and becomes the ring of the first one there
		faces = '[%s | %s]' % (some(side + '.rounds'), some(side + '.faces'))
		look = one('ring_face_big.png', 270, faces) + one('ring_square_cover.png', 270, '!' + faces)
	goes = (1, ROLLS) if place in FIRSTS else (LEAVES, 0)
	return group(vis('%s + $EXP[L_RecFlies_%s] + !%s' % (some('ring'), side, LITE)), anim('Conditional', 'fade', 100, 0, goes[0], '$EXP[L_RecIn_%s]' % side, ' delay="%d"' % goes[1]) +
		anim('Conditional', 'fade', 0, 100, LEAVES, '$EXP[L_RecOut_%s]' % side, ' delay="%d"' % ((ROLLS if place in FIRSTS else TIME) - LEAVES)), look)


def way(what, place, side):
	if place == 'wide':
		return use('L_RecHold%s_wide' % what, side=side)
	return use('L_RecAny%s_%s' % (what, place), side=side, at='near') if place in MELTS else use('L_Rec%s_%s' % (what, place), side=side)


def places_of(side):
	"""[(what the skin is set to, the cover's place, when)]: only one is true of a page."""
	kind = lambda *some_: '[%s]' % ' | '.join(is_(side + '.kind', k) for k in some_)
	return [('![%s]' % BELOW, 'side', kind('album', 'playlist')), (None, 'below', '[%s + %s] | [%s + %s]' % (kind('genre'), '!' + WIDE, BELOW, kind('album', 'playlist'))),
		(None, 'round', '%s + ![%s + %s]' % (kind('artist'), WIDE, some(side + '.wide')))]


def covers(side):
	made = lambda when, text: only(when, text) if when else text
	shaped = lambda place, round_, mask: group(art_of(side, place, 'mask_round.png'), when=round_) + group(art_of(side, place, mask), when='![%s]' % round_)
	of, theirs = lambda k: is_(side + '.kind', k), lambda name: some('%s.%s' % (side, name))
	return (''.join(made(set_, cover_at(side, place, when)) for set_, place, when in places_of(side)) + only(WIDE, cover_at(side, 'wide', '[%s + %s | %s]' % (of('artist'), theirs('wide'), of('genre')), shaped('wide', of('artist'), 'mask_sleeve.png'))) +
		''.join(only(FIRST_IS[place], cover_at(side, place, of('every'), shaped(place, '[%s | %s]' % (theirs('rounds'), theirs('faces')), 'mask_record.png'))) for place in FIRSTS))


# --- the songs ------------------------------------------------------------------------------------------------------------

PLAY_WIDE = 168  # room for Pause
PLAYS_SEEN = '%s + !%s' % (home.PLAYS, some('starts'))  # not yet while the first song opens the player: nothing moves on a page that is about to go
PLAYS = 'Player.HasAudio + String.IsEqual(ListItem.Property(file),Window(Home).Property(lumen.mus.song))'  # lumen/music.py started()
WARM = 'FFF0B9A0'


def bars(x, y, colour):
	"""In place of the number of the song that plays, or over its cover: three bars, which move while it does."""
	bar = lambda k, tall, time: group('<animation effect="zoom" start="100,35" end="100,100" center="%d,%d" time="%d" tween="sine" easing="inout" pulse="true" condition="Player.Playing + !%s">Conditional</animation>' % (x, y + 24, time, LITE),
		image(x + 10 * k, y + 24 - tall, 6, tall, 'lumen/white.png', colour))
	return ''.join(bar(k, tall, time) for k, (tall, time) in enumerate(((18, 420), (24, 560), (14, 350))))


def face(h, how='arrives'):
	"""A song's cover, and what lies on it while it plays. Drawn once where one line fades into another: the cover of the upper one would hide what lies on the other's. how:
	build_row_styles.py picture()."""
	mid, mask = 8 + h // 2, 'mask_song.png'
	return (group(vis('![%s + %s + %s]' % (is_('way', 'out'), 'String.IsEqual(Window(Home).Property(lumen.np.from),spot)', PLAYS)), image(30, mid - 30, 60, 60, '$INFO[%s]' % (P % 'icon'), mask=mask) + styles.picture(30, mid - 30, 60, 60, 'cover', mask, how)) +  # not while it is on its way to the player
		group(vis(PLAYS), group(image(30, mid - 30, 60, 60, 'lumen/white.png', '99000000', mask=mask), bars(47, mid - 13, WARM), when=COVERED)))


COVERED = '!String.IsEmpty(%s)' % (P % 'cover')  # of a playlist. An album's songs have neither cover nor icon, so nothing is drawn


def song(w, h, ink, soft, playing, more=''):
	"""A song's line, without its cover: its number, its name (over whose it is, when that isn't the album's artist), how long it takes."""
	name = lambda y, tall, of, font, colour: words(108, y, w - 262, tall, font, '$INFO[%s]' % (P % of), colour)
	mid = 8 + h // 2
	return group(more, group(words(30, mid - 20, 60, 40, 'L_Meta', '$INFO[%s]' % (P % 'number'), soft, 'center'), when='![%s]' % PLAYS), group(vis(PLAYS), group(bars(46, mid - 13, playing), when='!' + COVERED)),
		name(mid - 20, 40, 'one', 'L_SrcL1', ink), name(mid - 32, 36, 'two', 'L_SrcL1', ink), name(mid + 1, 30, 'under', 'L_Small', soft), words(w - 110, mid - 20, 104, 40, 'L_Meta', '$INFO[%s]' % (P % 'time'), soft, 'right'), music.liked(w - 140, mid - 14, ink))


HELD = some('held')  # a song of a playlist is being moved


def held_aside():
	"""At once, and nothing for the way back: the row is made anew with each step."""
	return '<animation effect="slide" start="0,0" end="26,0" time="0" condition="%s">Conditional</animation>' % HELD


def songs_row(w, h):
	shown = lambda fade: use(fade, '!' + LITE, id='$PARAM[id]')
	on = '[Control.HasFocus($PARAM[id]) | %s]' % HELD
	line = lambda more='': song(w, h, 'E6FFFFFF', '80FFFFFF', WARM, more)
	return face(h) + line(), group(held_aside(), use('L_CardPressed', '!' + LITE, mid='%d,%d' % (20 + w // 2, 8 + h // 2), id='$PARAM[id]'), face(h, 'stays'), group(line(), when='!' + on), group(line(shown('L_MusicGoes')), song(w, h, music.DARK, 'B3141418', music.DARK, shown('L_MusicLights')), when='%s + !%s' % (on, HELD)),
		group(song(w, h, music.DARK, 'B3141418', music.DARK), when=HELD))  # the others go by who has the focus: that is a button now


def light(w, h, steps, id='$PARAM[id]'):
	return group('<visible>[Control.HasFocus(%s) | %s] + $PARAM[cards]</visible>' % (id, HELD), '<animation effect="fade" start="0" end="100" time="120" reversible="false" condition="!%s">Visible</animation>' % LITE,
		group(held_aside(), *steps, '<control type="image">%s<texture border="14" colordiffuse="FFFFFFFF">lumen/card14.png</texture>%s</control>' % (box(20, 8, w, h), use('L_CardPressed', '!' + LITE, mid='%d,%d' % (20 + w // 2, 8 + h // 2), id=id))))


def either(way, when, one, other):
	"""Where a key goes: to one of two."""
	return '<%s condition="%s">%s</%s><%s condition="![%s]">%s</%s>' % (way, when, one, way, way, when, other, way)


# a list that is read again has cards of the page it still shows (L_ReadAgain): theirs is its first card's
SAME = '[%s]' % ' | '.join('String.IsEqual(Container($PARAM[id]).ListItemAbsolute(0).Property(owner),%s)' % prop('%s.key' % side) for side in SIDES)


def lists():
	"""L_RecSongs: beside the cover, L_RecLines: below it, in columns. L_RecAlbums, L_RecPlayed: build_music.py's rows of covers and of songs."""
	x, y, w, pitch, count = SONGS
	to_pill = '<onup condition="%s">%d</onup><onup condition="!%s">noop</onup>' % (home.PLAYS, PLAYING, home.PLAYS)
	keys = '<onback>%d</onback><onup>$PARAM[up]</onup><ondown>$PARAM[down]</ondown><onleft>$PARAM[left]</onleft><onfocus condition="String.IsEmpty(Window(Home).Property(lumen.mus.holds))">$PARAM[focus]</onfocus><include content="L_MusicClick">%s</include>' % (BACK, home.param('id', '$PARAM[id]'))
	shown = '<visible allowhiddenfocus="$PARAM[cards]">$PARAM[cards]</visible>' + STAYS
	content = '<content target="music" sortby="playlist">$PARAM[path]</content>'
	again = styles.use('L_ReadAgain', id='$PARAM[id]', same=SAME)
	down = lambda time: ''.join(styles.there_and_back(' | '.join('Container($PARAM[id]).Position(%d)' % n for n in range(k, count)), '0,%d' % pitch, time) for k in range(1, count))
	(one, selected), keeps = music.remembers(*songs_row(w, pitch - 6))  # both lists' rows ask the same
	keys += keeps
	steps = [use('L_RecSteps', cond, id='$PARAM[id]') for cond in ('!' + LITE,)] + [use('L_RecStepsLite', LITE, id='$PARAM[id]')]
	out = ['<include name="L_RecSteps"><definition>%s</definition></include>' % down(180), '<include name="L_RecStepsLite"><definition>%s</definition></include>' % down(1),
		'<include name="L_RecSongs"><definition><control type="group">%s%s<control type="list" id="$PARAM[id]">%s%s<orientation>vertical</orientation>%s%s<preloaditems>2</preloaditems><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>%s</control></control></definition></include>' % (
			'<left>%d</left><top>%d</top>' % (x - 20, y), light(w, pitch - 6, steps) + again, shown, box(0, 0, w + 40, pitch * count), keys.replace('<onup>$PARAM[up]</onup>', to_pill), use('L_Scroll', time=180), w + 40, pitch, one, w + 40, pitch, selected, content)]
	tall, many = LINE
	across = lambda time: music.places('($PARAM[id])', 3, LIST_LINES, 614, tall, time)
	(one, selected), _ = music.remembers(*songs_row(590, tall - 8))
	# Kodi draws no row of a panel as the selected one while something else has the focus: here the one that is moved knows it by its mark
	this = '[%s + String.IsEqual(%s,%s)]' % (HELD, P % 'mark', prop('held'))
	one = group(one, when='!' + this) + group(vis(this), held_aside(), face(tall - 8, 'plain'), song(590, tall - 8, music.DARK, 'B3141418', music.DARK))
	out += ['<include name="L_RecAcross"><definition>%s</definition></include>' % across(180), '<include name="L_RecAcrossLite"><definition>%s</definition></include>' % across(1),
		'<include name="L_RecLines"><definition><control type="group"><left>20</left><top>$PARAM[top]</top>%s<control type="panel" id="$PARAM[id]">%s%s<orientation>horizontal</orientation>%s%s<preloaditems>1</preloaditems><itemlayout width="614" height="%d">%s</itemlayout><focusedlayout width="614" height="%d">%s</focusedlayout>%s</control></control></definition></include>' % (
			light(590, tall - 8, [use('L_RecAcross', '!' + LITE, id='$PARAM[id]'), use('L_RecAcrossLite', LITE, id='$PARAM[id]')]) + again, shown, box(0, 0, 1900, 777).replace('777', '$PARAM[high]'), keys, use('L_Scroll', time=300), tall, one, tall, selected, content)]
	for name, (one, selected, *_) in (('L_RecWall', music.covers()), ('L_RecRounds', music.rounds(270))):
		(one, selected), keeps_ = music.remembers(one, selected.replace(music.TAKEN_AWAY, use('L_RecTakenHere', '!' + LITE, side='$PARAM[side]')))
		out.append('<include name="%s"><definition>%s<control type="panel" id="$PARAM[id]">%s%s<orientation>vertical</orientation>%s<onback>%d</onback><onup>$PARAM[up]</onup><ondown>noop</ondown><onleft>noop</onleft>%s<onfocus condition="String.IsEmpty(Window(Home).Property(lumen.mus.holds))">$PARAM[focus]</onfocus><include content="L_MusicClick">%s</include>%s'
			'<preloaditems>2</preloaditems><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>%s</control></definition></include>' % (
				name, again, shown, box(20, WALL_TOP - 20, 6 * ACROSS + 24, 1100 - WALL_TOP), keeps_, BACK, either('onright', '$PARAM[lettered]', '$PARAM[letters]', 'noop'), home.param('id', '$PARAM[id]'), use('L_Scroll', time=300), ACROSS, WALL_PITCH, one, ACROSS, WALL_PITCH, selected, content))
	for name, style in (('L_RecAlbums', 'cover'), ('L_RecPlayed', 'songs'), ('L_RecPeople', 'round')):
		text = music.cards_of(style).replace(styles.use('L_ReadAgain', id='$PARAM[id]'), again).replace('L_Music_' + style, name, 1).replace('![$PARAM[far]] + $PARAM[cards]', '$PARAM[cards]')
		assert '<ondown>' in text and '$PARAM[far]' not in text
		assert '<onup>$PARAM[up]</onup><ondown>$PARAM[down]</ondown>' in text
		text = text.replace('<onup>$PARAM[up]</onup><ondown>$PARAM[down]</ondown>', STAYS + '<onfocus condition="String.IsEmpty(Window(Home).Property(lumen.mus.holds))">$PARAM[focus]</onfocus>' + either('onup', '$PARAM[above]', '$PARAM[up]', '$PARAM[upper]') + either('ondown', '$PARAM[below]', '$PARAM[down]', '$PARAM[lower]'))
		assert '<include content="L_RecTaken"' in text or style == 'songs'
		text = text.replace(music.TAKEN_AWAY, use('L_RecTakenHere', '!' + LITE, side='$PARAM[side]'))
		out.append(text.replace('<definition>', ''.join('<param name="%s">%s</param>' % pair for pair in (('above', 'true'), ('upper', 'noop'), ('below', 'true'), ('lower', 'noop'))) + '<definition>', 1))
	return ''.join(out)


# --- a page ---------------------------------------------------------------------------------------------------------------


def roll(side):
	"""The page goes up for its last row."""
	step = lambda when, by: styles.there_and_back(when, '0,-%d' % by, 260)
	return step('%s + %s' % (some(side + '.low'), is_(side + '.kind', 'album')), MORE_UP) + step('%s + %s' % (some(side + '.low'), is_(side + '.kind', 'artist')), SONGS_UP) + ''.join(
		step('%s + %s + %s' % (some(side + '.low'), is_(side + '.kind', 'genre'), when), top + 440 - ARTISTS_AT) for when, top in ((WIDE, GENRE_WIDE), ('!' + WIDE, GENRE_TOP)))


def drifts(side):
	"""The words of a page go up as the next one opens, and its own come from below; back the other way round. Not as Visible ones: what begins with a delay there can't have the focus until then."""
	comes = lambda when: anim('Conditional', 'fade', 0, 100, FADE, when % side, ' delay="%d"' % LATER)
	slide = lambda start, end, when, time=TIME, more='': anim('Conditional', 'slide', '0,%d' % start, '0,%d' % end, time, when % side, SMOOTH + more)
	return (slide(RISE, 0, '$EXP[L_RecIn_%s]', TIME - LATER // 2, ' delay="%d"' % (LATER // 2)) + slide(-RISE, 0, '$EXP[L_RecReturns_%s]', TIME - LATER // 2, ' delay="%d"' % (LATER // 2)) +
		slide(0, -RISE, '$EXP[L_RecGoes_%s]') + slide(0, RISE, '$EXP[L_RecOut_%s]') + comes('$EXP[L_RecIn_%s]') + comes('$EXP[L_RecReturns_%s]') +
		anim('Conditional', 'fade', 100, 0, LEAVES, '$EXP[L_RecGoes_%s]' % side) + anim('Conditional', 'fade', 100, 0, LEAVES, '$EXP[L_RecOut_%s]' % side))


def rolls_at_once(side, always=False):
	return '<include content="L_NotLite" condition="%s">%s</include>' % ('true' if always else LITE, roll(side).replace('time="260"', 'time="1"'))


def play_or_pause(side):
	"""The word on Play while the page's own songs are the queue (plugin.video.lumen music.py FROM): the button pauses them, and goes on with them (records.py press())."""
	return '<variable name="L_RecPlay_%s"><value condition="%s + MusicPlayer.PlaylistPlaying + !Player.Paused + !String.IsEmpty(%s) + String.IsEqual(%s,%s)">$LOCALIZE[31369]</value><value>$LOCALIZE[208]</value></variable>' % (
		side, PLAYS_SEEN, prop('from'), prop('from'), prop('%s.key' % side))


def button(id, text, does, when, *more):
	"""does: what the add-on is asked for, or other actions."""
	from xml.sax.saxutils import escape
	do = lambda d: '<onclick>%s</onclick>' % (d if isinstance(d, str) and '(' in d else '$VAR[L_Run]action=music&amp;do=%s)' % d)
	made = '\n'.join(pill_button(id, text, when).lines())
	if 'L_RecPlay_' in text:  # Kodi measures it once: as long as the longer of the two
		made = made.replace('min="140"', 'min="%d"' % PLAY_WIDE)
	return made.replace('</control>', ''.join(map(do, does)) + ''.join(more) + STAYS + '</control>')


def line(id, x, y, w, up, down, right, focus, *buttons):
	up = '<onup condition="%s">%d</onup><onup condition="!%s">noop</onup>' % (home.PLAYS, PLAYING, home.PLAYS) if up == 'noop' else '<onup>%s</onup>' % up
	return ('<control type="grouplist" id="%d">%s<orientation>horizontal</orientation><itemgap>16</itemgap><usecontrolcoords>true</usecontrolcoords>%s%s<onright>%s</onright><onback>%d</onback>%s</control>' % (
		id, box(x, y, w, 64), up, down if str(down).startswith('<') else '<ondown>%s</ondown>' % down, right, BACK, ''.join(b.replace('</control>', '<onfocus condition="%s">%s</onfocus></control>' % (FREE, focus)) for b in buttons)))


def page(side, still=False):
	"""still: only what it says and its buttons, as a picture of it: behind the page as it comes back from the player (words_still())."""
	n, own = SIDES[side], lambda name: prop('%s.%s' % (side, name))
	at = is_('veil' if still else 'at', side)
	has = lambda name: '!String.IsEmpty(%s)' % own(name)
	ring = (lambda *a, **b: '') if still else globals()['ring']
	again = '%s + %s' % (at, is_('way', 'again'))  # back from the player: the words are there already, songs and covers follow
	album, artist = ('%s + %s' % (at, is_(side + '.kind', kind)) for kind in ('album', 'artist'))
	wide = '[%s]' % has('wide')
	low = 'SetProperty(lumen.mus.%s.low,1,home)' % side
	high = 'ClearProperty(lumen.mus.%s.low,home)' % side
	reads = lambda title, text: ('SetProperty(lumen.text.title,$ESCINFO[%s],home)' % own(title), 'SetProperty(lumen.text,$ESCINFO[%s],home)' % own(text), 'ActivateWindow(1102)')
	mine = lambda id: 'String.IsEqual(Container(%d).ListItemAbsolute(0).Property(owner),%s)' % (id, own('key'))  # its cards are this page's, no longer those of the page before
	# a list that is hidden isn't filled: until its cards are this page's it is there, and nothing of it is seen
	filled = (lambda *a, **b: '') if still else lambda id, *parts, y=None: group('<animation effect="fade" start="100" end="0" time="0" condition="!%s">Conditional</animation>' % mine(id), not_lite(anim('Conditional', 'fade', 0, 100, FADE, again)), *parts, y=y)
	heads = lambda *a, when: '' if still else group(not_lite(anim('Conditional', 'fade', 0, 100, FADE, again)), words(*a, when=when))
	shows = lambda kind, name: '%s + %s' % (kind, has(name))
	buttons = lambda first, when: [button(first, '$VAR[L_RecPlay_%s]' % side, ('page_play',), when), button(first + 1, '$LOCALIZE[31314]', ('page_shuffle',), when),
		button(first + 2, '$LOCALIZE[31315]', ('page_artist',), when + ' + ' + has('artist')), button(first + 3, '$LOCALIZE[31316]', reads('title', 'about'), when + ' + ' + has('about'))]
	text = lambda *a, when=None: words(*a, when=when)
	title = lambda x, y, w: text(x, y, min(w, PILL_X - 20 - x), 100, 'L_Title', '$INFO[%s]' % own('head')) + words(x, y, 1100, 108, 'L_PageTitle', '$INFO[%s]' % own('heads'), lines=True)
	plot = lambda x, y, w, h, of: words(x, y, w, h, 'L_Plot', '$INFO[%s]' % own(of), DIM, aligny='top')
	common = dict(down='noop', left='noop', up='noop')
	listed = is_(side + '.kind', 'playlist')
	songs_there = '%s + [%s | %s]' % (at, is_(side + '.kind', 'album'), listed)  # both have Play and Shuffle, and their songs
	up = lambda by, *parts: group('<animation effect="slide" start="0,0" end="0,-%d" time="0" condition="%s">Conditional</animation>' % (by, listed), *parts)

	songs = n + 30
	beside = group(
		words(40, 590, 620, 56, 'L_PageTitle', '$INFO[%s]' % own('short')), words(40, 584, 620, 76, 'L_Header', '$INFO[%s]' % own('long'), lines=True),
		words(40, 658, 620, 40, 'L_Menu', '$INFO[%s]' % own('who'), 'E6FFFFFF'), up(LIST_UP, words(40, 704, 640, 40, 'L_Meta', '$INFO[%s]' % own('facts'), DIM),
			line(n + 1, 40, 776, 640, 'noop', n + 2, songs, high, *buttons(n + 11, songs_there)[:2])), line(n + 2, 40, 858, 640, n + 1, 'noop', songs, high, *buttons(n + 11, album)[2:]),
		group(*(only(when, styles.there_and_back(PLAYS_SEEN, '0,%d' % PILL_LOW, time)) for when, time in (('!' + LITE, 260), (LITE, 1))), filled(songs, use('L_RecSongs', id=songs, cards=shows(songs_there, 'songs'), path='$INFO[%s]' % own('songs'), focus=high, **dict(common, left=n + 1)))))
	more = n + 60
	below = group(
		group('<animation effect="slide" start="0,0" end="0,24" time="0" condition="%s">Conditional</animation>' % listed, title(TEXT, 78, 1480), words(TEXT, 192, 1480, 36, 'L_Meta', '$INFO[%s,,  •  ]$INFO[%s]' % (own('who'), own('facts')), SOFT)), plot(TEXT, 246, 1100, 146, 'plot'),
		up(GENRE_UP, line(n + 3, TEXT, 414, 1480, 'noop', either('ondown', listed, n + 35, songs), 'noop', high, *(buttons(n + 15, songs_there)[:2] + buttons(n + 15, album)[2:]))),
		filled(n + 35, use('L_RecLines', id=n + 35, top=LIST_TOP - 8, high=LINE[0] * LIST_LINES, cards=shows('%s + %s' % (at, listed), 'songs'), path='$INFO[%s]' % own('songs'), focus=high, **dict(common, up=n + 3))),
		filled(songs, use('L_RecLines', id=songs, top=532, high=LINE[0] * LINE[1], cards=shows(album, 'songs'), path='$INFO[%s]' % own('songs'), focus=high, **dict(common, up=n + 3, down=more))),
		group(heads(40, MORE_TOP - 60, 1200, 40, 'L_Header', '$LOCALIZE[31318] $INFO[%s]' % own('who'), 'E6FFFFFF', when=mine(more)),
			filled(more, use('L_RecAlbums', side=side, id=more, cards=shows(album, 'more'), path='$INFO[%s]' % own('more'), focus=low, up=songs, down='noop', back=BACK), y=MORE_TOP - 60),
			ring(more, MORE_TOP - 20)))
	albums, played = n + 40, n + 50
	lower = '<animation effect="slide" start="0,0" end="0,%d" time="1" condition="%s">Conditional</animation>'
	both = '%s + %s' % (WIDE, some(side + '.wide'))
	rows = group(
		lower % (WIDE_BY, both),
		heads(40, ALBUMS_TOP - 56, 1200, 40, 'L_Header', '$LOCALIZE[31317]', 'E6FFFFFF', when=mine(albums)),
		filled(albums, use('L_RecAlbums', side=side, id=albums, cards=shows(artist, 'albums'), path='$INFO[%s]' % own('albums'), focus=high, up=n + 4, down=played, back=BACK), y=ALBUMS_TOP - 60),
		ring(albums, ALBUMS_TOP - 20),
		heads(40, ALBUMS_TOP + 384, 1200, 40, 'L_Header', '$INFO[%s]' % own('played_title'), 'E6FFFFFF', when=mine(played)),
		filled(played, use('L_RecPlayed', id=played, cards=shows(artist, 'played'), path='$INFO[%s]' % own('played'), focus=low, up=albums, down='noop', back=BACK), y=ALBUMS_TOP + 384))
	theirs = [button(n + 21, '$VAR[L_RecPlay_%s]' % side, ('page_play',), artist), button(n + 22, '$LOCALIZE[31314]', ('page_shuffle',), artist), button(n + 23, '$LOCALIZE[31889]', reads('title', 'about'), artist + ' + ' + has('about'))]
	person = group(
		group(title(TEXT, 78, 1480), words(TEXT, 192, 1480, 36, 'L_Meta', '$INFO[%s]' % own('facts'), SOFT), plot(TEXT, 246, 1100, 146, 'plot'), when='![%s]' % both),
		only(WIDE, group(title(40, 206, 1100), words(40, 318, 1100, 36, 'L_Meta', '$INFO[%s]' % own('facts'), SOFT), plot(40, 364, 900, 112, 'plot3'), when=wide)),
		group('<animation effect="slide" start="0,0" end="%d,%d" time="1" condition="%s">Conditional</animation>' % (40 - TEXT, 86, both), line(n + 4, TEXT, 414, 1480, 'noop', albums, 'noop', high, *theirs)),
		rows)
	genre = '%s + %s' % (at, is_(side + '.kind', 'genre'))
	lists, whos, plays, alone = n + 70, n + 75, n + 80, n + 85
	lines = line(n + 5, TEXT, 414 - GENRE_UP, 1480, 'noop', either('ondown', has('people'), alone, lists), 'noop', high, button(n + 25, '$LOCALIZE[31314]', ('page_shuffle',), genre), button(n + 26, '$VAR[L_RecPlay_%s]' % side, ('page_play',), genre))
	covers = lambda name, id, of, y, **more: filled(id, use(name, side=side, id=id, cards=shows(genre, of), path='$INFO[%s]' % own(of), back=BACK, **more), y=y - 60)
	head = lambda y, text, id: heads(40, y, 1200, 40, 'L_Header', text, 'E6FFFFFF', when=mine(id))
	many = group(
		group(title(TEXT, 102, 1480), words(TEXT, 222, 1480, 36, 'L_Meta', '$INFO[%s]' % own('facts'), SOFT), when='!' + WIDE), only(WIDE, title(40, 194, 1000), words(40, 312, 1100, 36, 'L_Meta', '$INFO[%s]' % own('facts'), SOFT)),
		group('<animation effect="slide" start="0,0" end="%d,%d" time="1" condition="%s">Conditional</animation>' % (40 - TEXT, 80, WIDE), lines),
		group(lower % (GENRE_WIDE - GENRE_TOP, WIDE),
			head(GENRE_TOP - 56, '$LOCALIZE[31317]', lists), covers('L_RecAlbums', lists, 'albums', GENRE_TOP, focus=high, up=n + 5, down=whos, below=has('artists'), lower=plays), ring(lists, GENRE_TOP - 20),
			head(GENRE_TOP - 56, '$LOCALIZE[133]', alone), covers('L_RecPeople', alone, 'people', GENRE_TOP, focus=high, up=n + 5, down='noop'), ring(alone, GENRE_TOP - 20, 'round'),
			head(GENRE_TOP + 384, '$LOCALIZE[133]', whos), covers('L_RecPeople', whos, 'artists', GENRE_TOP + 440, focus=low, up=lists, down=plays), ring(whos, GENRE_TOP + 420, 'round'),
			head(GENRE_TOP + 814, '$INFO[%s]' % own('played_title'), plays), covers('L_RecPlayed', plays, 'played', GENRE_TOP + 874, focus=low, up=whos, above=has('artists'), upper=lists, down='noop')))
	all_ = group(vis(is_(side + '.kind', 'every')), every(side, filled, still))
	body = group(vis('[%s | %s]' % (is_(side + '.kind', 'album'), listed)), only('![%s]' % BELOW, beside), only(BELOW, below)) + group(vis(is_(side + '.kind', 'artist')), person) + group(vis(is_(side + '.kind', 'genre')), many)
	if still:  # as no one goes there its buttons have no number, so what is asked of those isn't true here, and nothing happens with them
		return re.sub(r'<on\w+[^>]*>.*?</on\w+>', '', re.sub(r' id="\d+"', '', group(vis(at), group(rolls_at_once(side, True), body), all_)))
	return group(vis(at), not_lite(anim('Hidden', 'fade', 100, 0, LEAVES, 'String.IsEmpty(%s)' % prop('way')), anim('Hidden', 'fade', 100, 100, LASTS), anim('Visible', 'fade', 0, 100, FADE, 'String.IsEmpty(%s)' % prop('way'))),
		group(not_lite(drifts(side)), group(not_lite(roll(side)), rolls_at_once(side), body)), all_)


def every(side, filled, still=False):
	"""All albums, artists or playlists."""
	n, own = SIDES[side], lambda name: prop('%s.%s' % (side, name))
	here = '%s + %s' % (is_('veil' if still else 'at', side), is_(side + '.kind', 'every'))
	has = lambda name: '!String.IsEmpty(%s)' % own(name)
	lists_ = {'wall': n + 90, 'rounds': n + 91, 'line': n + 92, 'faces': n + 93}
	one_row = '[%s | %s]' % (has('line'), has('faces'))
	down = ''.join('<ondown condition="%s">%d</ondown>' % (has(name), id) for name, id in lists_.items())
	orders = line(n + 6, 40, 124, 1200, 'noop', down, 'noop', '-', *(button(n + 40 + k, '$INFO[%s]' % own('order%d' % k), ('page_order_%d' % k,), '%s + %s' % (here, has('order%d' % k))).replace('colordiffuse="lumen_button"', 'colordiffuse="$VAR[L_RecOrder_%s_%d]"' % (side, k)) for k in range(1, 5)))
	orders = orders.replace('<onfocus condition="%s">-</onfocus>' % FREE, '')
	out = [group(not_lite(drifts(side)), group('<animation effect="slide" start="0,0" end="0,-84" time="0" condition="%s">Conditional</animation>' % one_row, orders)),
		group(not_lite(drifts(side)), words(40, 36, 1200, 64, 'L_PageTitle', '$INFO[%s]' % own('title')), words(1240, 124, 640, 64, 'L_Meta', '$INFO[%s]' % own('facts'), DIM, 'right'), when='!' + one_row),
		group(not_lite(drifts(side)), words(40, GENRE_TOP - 56, 1200, 40, 'L_Header', '$INFO[%s]$INFO[%s,  •  ]' % (own('title'), own('facts')), 'E6FFFFFF', when=one_row))]
	if still:
		return group(*out)
	quick = ''.join(anim('Conditional', 'fade', start, end, 140 if end else LASTS - 40, '$EXP[L_Rec%s_%s]' % (of, side), '' if end else ' delay="40"') for of, start, end in (('In', 0, 100), ('Returns', 0, 100), ('Out', 100, 0), ('Goes', 100, 0)))
	came = lambda place, *parts: only(FIRST_IS[place], group(not_lite(way('Slides', place, side), quick), *parts))  # the row it was opened from rolls on: the card See all is the first one here
	of = dict(focus='ClearProperty(lumen.mus.%s.low,home)' % side, up='SetFocus(%d$INFO[%s])' % ((n + 40) // 10, own('order')))  # the order it is in
	for (name, id), style, ring_ in zip(list(lists_.items())[:2], ('L_RecWall', 'L_RecRounds'), ('ring_square_cover.png', 'ring_face_big.png')):
		rail, spot = id + 5, id + 7
		out += [came('wall', filled(id, use(style, side=side, id=id, cards='%s + %s' % (here, has(name)), path='$INFO[%s]' % own(name), lettered=has('rail'), letters=spot, **of)),
			use('L_GlideRing', wall='true', of=id, left=20, top=WALL_TOP - 20, pitch=ACROSS, drop=WALL_PITCH, w=290, h=290, texture=ring_, zoom=105, center='155,90', mid='155,155', shown='Control.HasFocus(%d)' % id)),
			letters(id, rail, spot, own('rail'), '%s + %s + %s' % (here, has(name), has('rail')))]
	for (name, id), style, round_ in zip(list(lists_.items())[2:], ('L_RecAlbums', 'L_RecPeople'), ('cover', 'round')):
		out += [came('line', filled(id, use(style, side=side, id=id, cards='%s + %s' % (here, has(name)), path='$INFO[%s]' % own(name), back=BACK, down='noop', **of), y=GENRE_TOP - 60), ring(id, GENRE_TOP - 20, round_)),
			group(not_lite(drifts(side)), words(40, 196, 1840, 100, 'L_Title', '$INFO[Container(%d).ListItem.Label]' % id), words(40, 312, 1840, 36, 'L_Meta', '$INFO[Container(%d).ListItem.Property(facts)]' % id, SOFT), when=has(name))]
	return group(*out)


def letters(id, rail, spot, path, when):
	"""Beside a wall in its order from A to Z: Up and Down go from letter to letter, and the wall with them. A button has the focus, the list only shows them: which is lit is that of the card
	that is selected on the wall. A card knows where the letters beside its own begin (lumen/allmusic.py)."""
	w, h = LETTER
	card = lambda name: 'Container(%d).ListItem.Property(%s)' % (id, name)
	on, this = 'Control.HasFocus(%d)' % spot, 'String.IsEqual(ListItem.Label,%s)' % card('letter')
	text = lambda colour, when: words(0, 0, w, h, 'L_Small', '$INFO[ListItem.Label]', colour, 'center', when=when)
	item = text('80FFFFFF', '!' + this) + text('FFFFFFFF', '%s + !%s' % (this, on)) + group(vis('%s + %s' % (this, on)), image(0, 0, w, h, 'lumen/chip9.png', 'lumen_focus', border=9), text(music.DARK, None))
	goes = lambda way, name: ''.join('<%s condition="!String.IsEmpty(%s)">%s</%s>' % (way, card(name), does, way) for does in ('SetFocus(%d,$INFO[%s],absolute)' % (id, card(name)), 'SetFocus(%d)' % spot)) + '<%s condition="String.IsEmpty(%s)">noop</%s>' % (way, card(name), way)
	back = lambda *ways: ''.join('<%s>%d</%s>' % (way, id, way) for way in ways)
	return (group(vis(when), '<control type="list" id="%d">%s<orientation>vertical</orientation><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout><content target="music" sortby="playlist">$INFO[%s]</content></control>' % (
			rail, box(RAIL_X, RAIL_TOP, w, 27 * h), w, h, item, w, h, item, path),
		'<control type="button" id="%d">%s<label /><texturefocus /><texturenofocus />%s%s<onright>noop</onright>%s%s</control>' % (spot, box(RAIL_X, RAIL_TOP, 1, 1), goes('onup', 'before'), goes('ondown', 'after'), back('onleft', 'onback'), back('onclick').replace('>%d<' % id, '>SetFocus(%d)<' % id))) +
		group(vis('%s + %s' % (when, on)), not_lite(anim('Visible', 'fade', 0, 100, 160), anim('Hidden', 'fade', 100, 0, 160)), image(800, 420, 280, 240, 'lumen/panel.png', 'lumen_panel', border=32), words(800, 420, 280, 240, 'L_InitialLarge', '$INFO[%s]' % card('letter'), align='center')))


def ring(id, top, style='cover'):
	"""Over a row of covers, or of round pictures."""
	if style == 'round':
		return use('L_GlideRing', set=id, next='Container(%d).OnNext' % id, prev='Container(%d).OnPrevious' % id, left=20, top=top, shown='Control.HasFocus(%d)' % id, pitch=296, w=280, h=280, texture='ring_face_big.png', zoom=105, center='150,90', mid=music.MIDDLE['round'])
	return use('L_GlideRing', set=id, next='Container(%d).OnNext' % id, prev='Container(%d).OnPrevious' % id, left=20, top=top, shown='Control.HasFocus(%d)' % id, pitch=298, w=290, h=290, texture='ring_square_cover.png', zoom=105, center='155,90', mid=music.MIDDLE['cover'])


BARE = '[String.IsEmpty(%s) | %s]' % (prop('veil'), some('over'))  # over the veil the same comes and goes at once: a fade would be darker halfway. Not over the player (lumen.mus.over), whose own page has a veil waiting


def behind(side, of='at'):
	"""The cover, softened; the artist's large picture, when that is the look of their page. of: the property that names the side."""
	own = lambda name: prop('%s.%s' % (side, name))
	large = '%s + %s + %s' % (WIDE, is_(side + '.kind', 'artist'), some(side + '.wide'))
	# from page to page one fades into the other; as the first one opens all of it comes as one, over Home
	turns = '[%s | %s]' % (some('deep'), is_('way', 'back'))
	first = '[%s + String.IsEqual(%s,%s)]' % (some(side + '.ready'), own('ready'), own('back'))
	shown = '$VAR[L_RecBack_%s]' % side if of == 'at' else '$INFO[%s]' % own('back')
	soft = lambda more, texture: '<control type="image">%s<aspectratio>scale</aspectratio>%s<texture%s colordiffuse="6EFFFFFF">%s</texture></control>' % (box(0, 0, 1920, 1080), more, texture, shown)
	return group(vis(is_(of, side)), not_lite(anim('Hidden', 'fade', 100, 0, 300, '%s + %s' % (BARE, some('at'))), anim('Hidden', 'fade', 100, 100, 300, BARE), anim('Visible', 'fade', 0, 100, 300, '%s + %s' % (BARE, turns))) if of == 'at' else '',
		group(not_lite(group(vis(first), anim('Hidden', 'fade', 100, 0, 300), soft('', ' background="true"')) + group(vis('!' + first), soft('<fadetime>300</fadetime>', ' background="true"')) if of == 'at' else soft('', '')), when='![%s]' % large),
		only(WIDE, group(group(use('L_InfoBackdrop', art='$INFO[%s]' % own('wide'))) if of == 'at' else '', group('' if of != 'at' else vis(some('veil')) + not_lite(anim('Hidden', 'fade', 100, 100, 400)), at_once('$INFO[%s]' % own('wide'))), when=large)), only(WIDE, wall(side)))


def at_once(art):
	"""L_InfoBackdrop, which fades in as it loads: while the page goes to the player or comes from there the same picture is there already, and has to stay."""
	name, lite = lambda value: 'String.IsEqual(Skin.String(lumen_info_backdrop),%s)' % value, '[%s | %s]' % (LITE, 'String.IsEqual(Skin.String(lumen_info_backdrop),small)')
	one = lambda when, x, y, w, h, mask, flip='': only(when, '<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture%s diffuse="lumen/%s">%s</texture></control>' % (box(x, y, w, h), flip, mask, art))
	return (one('!%s + !%s + !%s' % (lite, name('large'), name('card')), 0, 0, 1920, 1080, 'bd_full.png') + one('!%s + %s' % (LITE, name('large')), 480, 0, 1440, 810, 'bd_large.png') + one(name('card'), 1080, 128, 800, 450, 'card_backdrop.png') +
		one('%s + !%s' % (lite, name('card')), 920, 130, 1000, 563, 'bd_info.png') + one('%s + !%s' % (lite, name('card')), 920, -433, 1000, 563, 'bd_info_top.png', ' flipy="true"'))


def wall(side):
	"""Behind a genre's name: its covers, tilted, darker to the left and to the bottom."""
	step, w = 226, 212
	tiles = [image(870 + step * c, -130 + step * r, w, w, '$INFO[%s]' % prop('%s.wall%d' % (side, (c * 3 + r * 5) % WALL)), mask='mask_cover.png') for r in range(4) for c in range(10)]  # the last five are only seen on wider screens
	# gone while the page is up for its other rows, whose names would lie on it
	goes = lambda time: '<animation effect="fade" start="100" end="0" time="%d" condition="%s">Conditional</animation>' % (time, some(side + '.low'))
	fades = ''.join('<include content="L_NotLite" condition="%s">%s</include>' % (when, goes(time)) for when, time in (('!' + LITE, 260), (LITE, 1)))
	return group(vis(is_(side + '.kind', 'genre')), group(fades + '<animation effect="rotate" start="8" end="8" center="1435,322" time="0" condition="true">Conditional</animation>', *tiles), image(0, 0, 1920, 1080, 'lumen/wall.png'))


def veil():
	"""L_RecordsVeil: what is behind a page, over Home (build_home.py) and under the player (build_now_playing.py), from when a page closes for the
	player until it is there again (lumen/records.py): a page is a dialog on Home, and Home would be seen between the two. With the page's cover, and what plays, as they
	are on the page: they stay where they are while the page goes and comes over them. In the player that says itself when the cover is there (build_now_playing.py), as its own flies from there. What it
	says comes as one comes back (lumen.mus.words); it is there from the start, seen by nobody, as Kodi only knows a picture later how wide its buttons are."""
	made = lambda when, text: only(when, text) if when else text
	covers_ = ''.join(group(vis('%s + !%s' % (is_('veil', side), some(side + '.low'))), *(made(set_, group(art_of(side, place), when=when)) for set_, place, when in places_of(side))) for side in SIDES)
	return ('<include name="L_RecordsVeil">' + group(vis(some('veil')), not_lite(anim('Hidden', 'fade', 100, 0, 200)), '<include>L_ShadedPage</include>', *(behind(side, 'veil') for side in SIDES),
		group(use('L_RecordsCover'), when='!Window.IsActive(visualisation)'), group(music.pill(True, x=PILL_X, shade='CC2B2B30'), when=PLAYS_SEEN)) + group(vis(some('veil')), '<animation effect="fade" start="100" end="0" time="0" condition="!%s">Conditional</animation>' % some('words'),
			use('L_RecordsWords')) +
		'</include><include name="L_RecordsCover">' + covers_ + '</include><include name="L_RecordsWords">' + ''.join(page(side, True) for side in SIDES) + '</include>')


def kept():
	"""L_RecKept: a cover that was pressed stays where it is while all around it goes, until the player has it; and where it comes down again until what it belongs to is back. at: the property that says
	where (plugin.video.lumen lumen/records.py marks()), cover: the picture, shape: song, round, or another."""
	said = lambda mark: 'String.Contains(Window(Home).Property($PARAM[at]),%s)' % mark
	stays = lambda effect, there, mark, more='': anim('Conditional', effect, there, there, 1, said(mark), more)
	slides = stays('slide', '%d,0' % -ASIDE, 'p') + ''.join(stays('slide', '%d,%d' % (dx, dy), mark) for mark, dx, dy in bits())
	zooms = ''.join(stays('zoom', '%.3f' % (100 * size / 320), 'z%d.' % size, ' center="0,0"') for size in sizes())
	shape = lambda name: 'String.IsEqual(Window(Home).Property(lumen.np.shape),%s)' % name
	one = lambda mask, when: group('<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/%s">$PARAM[cover]</texture></control>' % (box(0, 0, 320, 320), mask), when=when)
	return '<include name="L_RecKept"><definition>%s</definition></include>' % group(slides, group(zooms, one('mask_round.png', shape('round')) + one('mask_song.png', shape('song')) + one('mask_record.png', '!%s + !%s' % (shape('round'), shape('song')))))


def window():
	invisible = lambda id, *does, when=None: '<control type="button" id="%d">%s<label /><texturefocus /><texturenofocus />%s%s</control>' % (id, box(0, 0, 1, 1), vis(when), ''.join(does))
	none = 'String.IsEmpty(%s)' % prop('at')
	# Back while the cover is still on its way waits until it is there: the focus stays on a button that is gone then, and Kodi gives it to the group's own, which goes back
	flying = '[%s]' % ' | '.join('[%s + Control.IsVisible(%d)]' % (is_('at', side), MARKS + n) for n, side in enumerate(SIDES))
	marks_ = '' if not SIDES else ''.join(group(vis('!' + is_('at', side)), not_lite(anim('Hidden', 'fade', 100, 100, TIME))).replace('type="group"', 'type="group" id="%d"' % (MARKS + n), 1) for n, side in enumerate(SIDES))
	quick = '<animation effect="fade" start="100" end="100" time="0">Focus</animation>'  # Kodi lets a control give the focus away as it gets it only with one
	nothing = ''.join('<%s>noop</%s>' % (way_, way_) for way_ in ('onup', 'ondown', 'onleft', 'onright', 'onback', 'onclick'))
	waits = invisible(WAITS, '<onunfocus>ClearProperty(lumen.mus.wants,home)</onunfocus>', nothing, when=flying)
	after = invisible(AFTER, quick, '<onfocus>SetFocus(%d)</onfocus>' % BACK, when='%s + !%s' % (some('wants'), flying))
	starts = invisible(STARTS, '<onfocus condition="%s">SetProperty(lumen.mus.at,$INFO[%s],home)</onfocus>' % (none, prop('first')), when=none)
	deep = some('deep')
	back = invisible(BACK, quick, *('<onfocus condition="%s">%s</onfocus>' % (flying, do) for do in ('SetProperty(lumen.mus.wants,1,home)', 'SetFocus(%d)' % WAITS)), *('<onfocus condition="%s">%s</onfocus>' % ('!%s + !%s' % (deep, flying), do) for do in (
		'SetProperty(lumen.mus.way,back,home)', 'SetProperty(lumen.mus.spot,$INFO[%s],home)' % prop('home'), *('SetProperty(lumen.mus.%s,$INFO[%s],home)' % (name, prop('home.' + name)) for name in FIRST), 'ClearProperty(lumen.mus.at,home)', 'Dialog.Close(%d)' % WINDOW)),
		'<onfocus condition="%s">$VAR[L_Run]action=music&amp;do=page_back)</onfocus>' % ('%s + !%s' % (deep, flying)))
	tells = lambda what: 'NotifyAll(plugin.video.lumen,np.%s)' % what
	holds = invisible(HOLDS, '<onup>%s</onup><ondown>%s</ondown><onleft>noop</onleft><onright>noop</onright><onclick>%s</onclick><onback>%s</onback>' % tuple(map(tells, ('carry_song.up', 'carry_song.down', 'put', 'put'))))
	base = group(vis(some('at')), not_lite(anim('Hidden', 'fade', 100, 0, TIME * 7 // 10, BARE), anim('Visible', 'fade', 0, 100, TIME, BARE)), '<include>L_ShadedPage</include>', *map(behind, SIDES))
	return ('<window type="dialog" id="%d"><defaultcontrol always="true">%d</defaultcontrol><onload>ClearProperty(lumen.press,home)</onload><onunload>ClearProperty(lumen.mus.at,home)</onunload><onunload>ClearProperty(lumen.mus.held,home)</onunload>' % (WINDOW, GROUP) +
		''.join('<animation effect="fade" start="100" end="100" time="%d" condition="%s!%s">WindowClose</animation>' % (time, when, LITE) for time, when in ((ROLLS, some('home.rolls') + ' + ' + is_('way', 'back') + ' + '), (TIME, ''))) + '<controls>' + base +
		marks_ + '<control type="group" id="%d"><defaultcontrol always="true">%d</defaultcontrol>%s%s</control>' % (GROUP, AFTER, after + starts, ''.join(map(page, SIDES)) + playing()) + ''.join(map(covers, SIDES)) + not_lite(group(vis('%s + %s' % (is_('way', 'again'), 'String.IsEqual(Window(Home).Property(lumen.np.landed),line)')), use('L_RecKept', at='lumen.np.place', cover='$INFO[Window(Home).Property(lumen.np.keeps)]'))) + holds + waits + back + '</controls></window>')


def order_colours(side):
	return ''.join('<variable name="L_RecOrder_%s_%d"><value condition="%s">59FFFFFF</value><value>lumen_button</value></variable>' % (side, k, is_(side + '.order', k)) for k in range(1, 5))


def backdrop(side):
	"""Behind all there is: what goes with the selected card, when there is something of it."""
	n = SIDES[side]
	own = '$INFO[%s]' % prop(side + '.back')
	return '<variable name="L_RecBack_%s">%s<value>%s</value></variable>' % (side, ''.join('<value condition="%s + !String.IsEmpty(%s) + !String.IsEmpty(Container(%d).ListItem.Property(fanart))">$INFO[Container(%d).ListItem.Property(fanart)]</value>' % (
		is_(side + '.kind', 'every'), prop('%s.%s' % (side, name)), id, id) for id, name in ((n + 90, 'wall'), (n + 91, 'rounds'), (n + 92, 'line'), (n + 93, 'faces'))), own)


def ways_in(side):
	"""[(when, the control)]: where the focus goes to from what plays, by what page is there."""
	n, kind = SIDES[side], lambda *some: '[%s]' % ' | '.join(is_(side + '.kind', k) for k in some)
	return [('%s + %s' % (is_('at', side), when), id) for when, id in ((kind('album', 'playlist') + ' + !' + BELOW, n + 1), (kind('album', 'playlist') + ' + ' + BELOW, n + 3), (kind('artist'), n + 4), (kind('genre'), n + 5), (kind('every'), n + 6))]


def playing():
	"""What plays. OK opens the player, a long press its controls (1186, build_now_playing.py mini()). Down: to the songs when they are beside the cover, right below it; else as Left and Back, to the buttons."""
	ways = [way for side in SIDES for way in ways_in(side)]
	songs = [('%s + [%s | %s] + !%s + %s' % (is_('at', side), is_(side + '.kind', 'album'), is_(side + '.kind', 'playlist'), BELOW, some(side + '.songs')), n + 30) for side, n in SIDES.items()]
	to = lambda tag, some_, unless='': ''.join('<%s condition="%s%s">%s</%s>' % (tag, when, unless, id if tag != 'onback' else 'SetFocus(%d)' % id, tag) for when, id in some_)
	keys = '<onclick>$VAR[L_Run]action=music&amp;do=page_player)</onclick><onup>noop</onup><onright>noop</onright>' + to('onleft', ways) + to('onback', ways) + to('ondown', songs) + to('ondown', ways, ''.join(' + ![%s]' % when for when, _ in songs))
	# one of it: from its place beside Home's tabs to this one, and back. The player has none
	home_, by = '%s + %s' % (BARE, 'String.IsEmpty(%s)' % prop('over')), home.PLAYING_X - PILL_X
	return group(vis(some('at')), not_lite(anim('Hidden', 'fade', 100, 0, LEAVES, some('over')), anim('Hidden', 'fade', 100, 100, TIME, home_), anim('Visible', 'fade', 0, 100, FADE, some('over'))),
		group(vis(some('at')), not_lite(anim('Hidden', 'slide', '0,0', '%d,0' % by, TIME, '%s + %s' % (home_, is_('way', 'back')), SMOOTH), anim('Visible', 'slide', '%d,0' % by, '0,0', TIME, home_, SMOOTH)), music.pill(x=PILL_X, id=PLAYING, keys=keys + STAYS)))


def at_home():
	"""What Home does as a page opens over it, and closes: all it says goes up and comes down again. What is behind stays, the page comes over that.
	L_RecHomeGoes, L_RecHomeFades (the top bar, which stays where it is), L_RecHomeRolls, L_RecHomeNotThis, L_RecHomeElse: See all (lumen.mus.home.rolls); L_RecHomePill: what plays, which the page has from its first picture on, and leads back. L_RecTaken: the picture of the card, which
	is over the page then, from the second picture on, as Kodi draws none as it is asked for; Here: of a card on a page. L_RecHomeRing: and its ring."""
	over, back, rolls = some('at'), 'String.IsEmpty(%s) + %s' % (prop('at'), is_('way', 'back')), some('home.rolls')
	fade = lambda start, end, time, when, delay=0: anim('Conditional', 'fade', start, end, time, when, ' delay="%d"' % delay if delay else '')
	leaves = lambda more='': fade(100, 0, LEAVES, over + more) + fade(0, 100, TIME - LATER, back + more, LATER)
	hands = lambda goes, more='': fade(100, 0, 1, goes) + fade(0, 100, 1, back + more, HANDS)
	taken = lambda gone, *back_: vis('![%s]' % gone) + anim('Hidden', 'fade', 100, 100, 1) + ''.join(anim('Visible', 'fade', 0, 100, 1, when, ' delay="%d"' % at) for when, at in back_)
	one = lambda name, text: '<include name="L_Rec%s">%s</include>' % (name, text)
	rises = anim('Conditional', 'slide', '0,0', '0,-%d' % RISE, TIME, over + ' + !' + rolls, SMOOTH) + anim('Conditional', 'slide', '0,-%d' % RISE, '0,0', TIME, back + ' + !' + rolls, SMOOTH)
	# See all: the row rolls on as all there are come, by the same way, and back; the rest of the page goes as ever
	x, y, *_ = PLACES['wall']
	lower = PLACES['line'][1] - y
	said = lambda mark: 'String.Contains(%s,%s)' % (prop('home.near'), mark)
	rolled = lambda by, more: anim('Conditional', 'slide', '0,0', by, ROLLS, '%s + %s + %s' % (over, rolls, more), SMOOTH) + anim('Conditional', 'slide', by, '0,0', ROLLS, '%s + %s + %s' % (back, rolls, more), SMOOTH)
	row_ = rolled('%d,%d' % (x + ASIDE, y), said('p')) + rolled('0,%d' % lower, ONE_ROW) + ''.join(rolled('%d,%d' % (-dx, -dy), said(mark)) for mark, dx, dy in bits())
	here = is_('at', '$PARAM[side]')
	early = ''.join('<control type="image">%s<texture background="true" colordiffuse="01FFFFFF">$INFO[%s]</texture></control>' % (box(0, 0, 1, 1), prop('%s.%s' % (side, name))) for side in SIDES for name in ('ready', 'cover', 'first'))
	# the cover that was pressed, until the player has it, and where it came down, until what has it there is back
	np = lambda name: 'Window(Home).Property(lumen.np.%s)' % name
	on_pill = '<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/mask_round.png">$INFO[MusicPlayer.Cover]</texture></control>' % box(home.PLAYING_X + 8, 48, 48, 48)
	came = lambda where, *parts: group(vis('String.IsEqual(%s,%s) + String.IsEmpty(%s) + String.IsEmpty(%s)' % (np('landed'), where, prop('veil'), prop('at'))), anim('Hidden', 'fade', 100, 100, 300), *parts)
	kept_ = (group(vis('!String.IsEmpty(%s) + String.IsEqual(%s,spot)' % (np('leaves'), np('from'))), use('L_RecKept', at='lumen.np.way', cover='$INFO[%s]' % np('cover'))) + group(vis('!String.IsEmpty(%s) + String.IsEqual(%s,pill)' % (np('leaves'), np('from'))), on_pill) +
		came('line', use('L_RecKept', at='lumen.np.place', cover='$INFO[%s]' % np('keeps'))) + came('pill', on_pill) +
		group(vis('%s + String.IsEqual(%s,spot) + !%s' % (some('veil'), np('from'), some('words'))), use('L_RecKept', at='lumen.np.way', cover='$INFO[%s]' % np('cover'))))
	# the same over the veil, from when the player is gone until the page is there
	lands_ = group(vis('String.IsEqual(%s,line) + %s + %s' % (np('landed'), some('veil'), 'String.IsEmpty(%s)' % prop('at'))), anim('Hidden', 'fade', 100, 100, 100), use('L_RecKept', at='lumen.np.place', cover='$INFO[%s]' % np('keeps')))
	# and what plays, pressed on a page: its light goes out before the player comes
	lands_ += group(vis('%s + String.IsEqual(%s,corner) + %s' % (some('veil'), np('from'), some('at'))), anim('Hidden', 'fade', 100, 0, 60), music.pill(True, x=PILL_X, shade='lumen_focus'))
	return (one('HomeKept', kept_) + one('HomeLands', lands_) + one('HomeGoes', leaves(' + !' + rolls) + rises) + one('HomeFades', leaves()) + one('HomeElse', leaves(' + ' + rolls)) + one('HomeRolls', row_) +
		one('HomeNotThis', '<definition>%s</definition>' % leaves(' + %s + !Control.HasFocus($PARAM[id])' % rolls)) +
		one('HomePill', hands(over)) + one('HomeRing', fade(100, 0, 1, '%s + %s' % (over, some('home'))) + fade(0, 100, 1, '%s + !%s' % (back, rolls), HANDS) + fade(0, 100, 1, '%s + %s' % (back, rolls), ROLLS - 20)) +
		one('HomeReady', group(early)) + one('Taken', taken('%s + %s' % (over, some('home')), ('%s + %s' % (back, rolls), ROLLS - 20), (back, HANDS))) +
		one('TakenHere', '<definition>%s</definition>' % taken('%s + !%s + %s' % (over, here, some('spot')), ('%s + %s' % (here, is_('way', 'back')), HANDS))))


# --- where the cards are, for their menu ------------------------------------------------------------------------------------


def places():
	"""{row: how its cards lie}: x, y, w, h of the first one's light or ring, how far to the next (across, down), whether columns and lines are counted, or places in a line; the picture that leaves it lit."""
	def ringed(left, top, w, h, hole, across, down=0, zoom=100, cx=0, cy=0, by='at'):
		k = zoom / 100
		x, y = cx + (10 - cx) * k, cy + (10 - cy) * k
		return dict(x=round(left + x, 1), y=round(top + y, 1), w=round(w * k, 1), h=round(h * k, 1), across=across, down=down, by=by, hole=hole)
	top, lift = music.TOP, music.LIFT
	cover = lambda y, left=20, across=298, **more: ringed(left, y - 20, 290, 290, 'cover', across, zoom=105, cx=155, cy=90, **more)
	face = lambda y: ringed(20, y - 20, 280, 280, 'face', 296, zoom=105, cx=150, cy=90)
	line = lambda x, y, w, h, across, down, by: dict(x=x, y=y, w=w, h=h, across=across, down=down, by=by, hole='song')
	x, y, w, pitch, _ = SONGS
	songs = lambda y: line(40, y + 48, 590, 76, 614, music.PANELS['songs'], 'column')  # y: of the group the row is in
	return {
		'spots': {name: [round(v) for v in at] for there in (*spots(True).values(), PLAYER) for name, at in there.items()}, 'beyond': list(beyond()),  # and their pictures, for the player (lumen/records.py origin())
		'home': {'cover': cover(top + 20), 'round': face(top + 20), 'vinyl': ringed(20, top, 350, 350, 'sleeve', 358), 'shelf': ringed(20, top, 350, 350, 'sleeve', 70), 'stage': ringed(20, top - lift, 1580, 660, 'bill', 0),
			'tracks': ringed(20, top - lift, 760, 350, 'tracks', 768), 'rank': cover(top + 20, 190, 460), 'twin': ringed(20, top, 195, 195, 'small', 195, music.PANELS['twin'], 106, 107, 100, 'column'), 'songs': songs(top - 40)},
		'page': {'albums': cover(ALBUMS_TOP), 'lower': cover(ALBUMS_TOP + WIDE_BY), 'more': cover(MORE_TOP - MORE_UP), 'genre': cover(GENRE_TOP), 'genrew': cover(GENRE_WIDE), 'artists': face(ARTISTS_AT), 'people': face(GENRE_TOP), 'peoplew': face(GENRE_WIDE),
			'wall': cover(WALL_TOP, down=WALL_PITCH, by='column'), 'rounds': ringed(20, WALL_TOP - 20, 290, 290, 'face', ACROSS, WALL_PITCH, 105, 155, 90, 'column'), 'line': cover(GENRE_TOP), 'faces': face(GENRE_TOP),
			'beside': line(x, y + 8, w, pitch - 6, 0, pitch, 'at'), 'below': line(40, 540, 590, LINE[0] - 8, 614, LINE[0], 'column'), 'listed': line(40, LIST_TOP, 590, LINE[0] - 8, 614, LINE[0], 'column'),
			'played': songs(ALBUMS_TOP + 384 - SONGS_UP), 'playedw': songs(ALBUMS_TOP + 384 - SONGS_UP + WIDE_BY), 'genre_played': songs(GENRE_TOP + 874 - 60 - (GENRE_TOP + 440 - ARTISTS_AT)), 'low': PILL_LOW}}


def pretty(text):
	"""Lines of their own, as build_all_lights.py reads them."""
	lines = xml.dom.minidom.parseString(text.encode('utf-8')).toprettyxml(indent='\t').split('\n')[1:]
	return '\n'.join(line for line in lines if line.strip())


def write(name, about, text):
	with open(os.path.join(XML, name), 'w', encoding='utf-8') as f:
		f.write('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Generated by tools/build_records.py: %s -->\n%s\n' % (about, pretty(text)))


if __name__ == '__main__':
	write('Includes_LumenRecords.xml', 'what the pages of an album, an artist, a playlist and a genre are made of', '<includes>%s%s%s%s%s%s%s</includes>' % (at_home(), ''.join(map(play_or_pause, SIDES)), ''.join(order_colours(side) + backdrop(side) for side in SIDES), ''.join(map(expressions, SIDES)), lists(), flights(), veil() + kept()))
	write('Custom_%d_LumenRecords.xml' % WINDOW, 'the pages of an album, an artist, a playlist, a genre, and of all there are', window())
	with open(os.path.join(home.ROOT, 'plugin.video.lumen', 'resources', 'places.json'), 'w', encoding='utf-8') as f:
		f.write(json.dumps(places(), indent=1) + '\n')
	print('ok')
