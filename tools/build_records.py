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
import sys
import xml.dom.minidom

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_home as home  # noqa: E402
import build_music as music  # noqa: E402
import build_row_styles as styles  # noqa: E402
from build_dialogs import pill_button  # noqa: E402
from build_row_styles import KEEPS_ON, LITE, P, anim, box, group, image, use, vis, words  # noqa: E402

XML = os.path.join(home.ROOT, 'skin.lumen', 'xml')
WINDOW, GROUP, STARTS, BACK, HOLDS, PLAYING = 1180, 2690, 2691, 2692, 2693, 2694
SIDES = {'a': 2700, 'b': 2800}
BELOW, WIDE = 'String.IsEqual(Skin.String(lumen_album_page),below)', 'String.IsEqual(Skin.String(lumen_artist_page),wide)'
TIME, FADE, LEAVES = 320, 260, 200  # the cover's way, a page coming, a page going
SMOOTH = ' tween="cubic" easing="out"'
prop = lambda name: 'Window(Home).Property(lumen.mus.%s)' % name
is_ = lambda name, value: 'String.IsEqual(%s,%s)' % (prop(name), value)
some = lambda name: '!String.IsEmpty(%s)' % prop(name)
SOFT, DIM = 'CCFFFFFF', 'B3FFFFFF'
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
STAYS = not_lite(anim('Hidden', 'fade', 100, 100, LEAVES))


# --- the cover's way ------------------------------------------------------------------------------------------------------


def spots():
	"""{style of a row of Home, or 'page': {spot: (x, y, how large the cover is there)}}."""
	top = music.TOP + 20
	row = lambda style, x, pitch, side, count, y=top: {'%s%d' % (style, n): (x + pitch * n, y, side) for n in range(count)}
	zoomed = lambda some, by, up: {k: (x - s * (by - 1) / 2, y - (up - 20) * (by - 1), s * by) for k, (x, y, s) in some.items()}  # up: the zoom's centre in its card
	return {
		'cover': zoomed(row('cover', 40, 298, 270, 6), 1.05, 90), 'round': zoomed(row('round', 40, 296, 260, 6), 1.05, 90), 'vinyl': row('vinyl', 40, 358, 330, 5), 'shelf': row('shelf', 40, 70, 330, 23),
		'stage': row('stage', 96, 1588, 300, 1, music.TOP - music.LIFT + 304), 'tracks': row('tracks', 40, 768, 330, 2, top - music.LIFT), 'rank': zoomed(row('rank', 210, 460, 270, 4), 1.05, 90),
		'twin': {'twin%d_%d' % (c, r): (40 + 195 * c, top + music.PANELS['twin'] * r, 175) for c in range(9) for r in range(2)},
		'page': {**zoomed(row('albums', 40, 298, 270, 6, ALBUMS_TOP), 1.05, 90), **zoomed(row('lower', 40, 298, 270, 6, ALBUMS_TOP + WIDE_BY), 1.05, 90), **zoomed(row('more', 40, 298, 270, 6, MORE_TOP - MORE_UP), 1.05, 90),
			**zoomed(row('genre', 40, 298, 270, 6, GENRE_TOP), 1.05, 90), **zoomed(row('genrew', 40, 298, 270, 6, GENRE_WIDE), 1.05, 90), **zoomed(row('artists', 40, 296, 260, 6, ARTISTS_AT), 1.05, 90),
			**zoomed({'wall%d_%d' % (c, r): (40 + ACROSS * c, WALL_TOP + WALL_PITCH * r, 270) for c in range(6) for r in range(2)}, 1.05, 90), **zoomed(row('people', 40, 296, 260, 6, GENRE_TOP), 1.05, 90), **zoomed(row('peoplew', 40, 296, 260, 6, GENRE_WIDE), 1.05, 90)}}


def flights():
	"""L_RecSlides_<place>_<from> and L_RecSizes_...: of a cover in its place, which comes from a card's, and goes back to it."""
	out = []
	for place, (x, y, side, _) in PLACES.items():
		out.append(from_anywhere(place))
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
		return ''.join(anim('Conditional', effect, *ends, TIME, '$EXP[L_Rec%s_$PARAM[side]] + %s' % (way, said(mark)), SMOOTH + more) for way, ends in (('In', (there, rest)), ('Out', (rest, there))))
	slides = both('slide', '%d,%d' % (-x - ASIDE, -y), '0,0', 'p') + use('L_RecBits', side='$PARAM[side]', at='$PARAM[at]')
	home_ = [there for style, there in spots().items() if style != 'page']
	zooms = ''.join(both('zoom', '%.2f' % (100 * size / side), '100', 'z%d.' % size, ' center="%d,%d"' % (x, y)) for size in (sizes(*home_) if place in MELTS else sizes(PLAYER)))
	return ('<include name="L_RecBits"><definition>%s</definition></include>' % ''.join(both('slide', '%d,%d' % (dx, dy), '0,0', mark) for mark, dx, dy in bits()) if place == 'side' else '') + ''.join(
		'<include name="L_RecAny%s_%s"><definition>%s</definition></include>' % (name, place, moves) for name, moves in (('Slides', slides), ('Sizes', zooms)))


def expressions(side):
	at = is_('at', side)
	return ('<expression name="L_RecIn_%s">%s + %s</expression>' % (side, at, is_('way', 'in')) + '<expression name="L_RecOut_%s">!%s + %s</expression>' % (side, at, is_('way', 'back')))


ONE_ROW = 'String.IsEqual(Skin.String(lumen_all_page),row)'
FIRST_IS = {'wall': '![%s]' % ONE_ROW, 'line': ONE_ROW}


def art_of(side, place, mask=None):
	(x, y, w, its), own = PLACES[place], lambda name: prop('%s.%s' % (side, name))
	icon, mask = w * 5 // 9, mask or its
	return (image(x, y, w, w, 'lumen/white.png', 'FF26262B', mask=mask) + image(x + (w - icon) // 2, y + (w - icon) // 2, icon, icon, '$INFO[%s]' % own('icon')) +
		'<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/%s">$INFO[%s]</texture></control>' % (box(x, y, w, w), mask, own('cover')))


def cover_at(side, place, when, art=None):
	"""A side's cover, over both pages. The way of one that comes begins at its card, so it is there at once; one that has no way fades with its page, and one that comes from another picture
	(lumen.mus.other) fades on its way. To and from the player it goes and comes at once: the veil has the same one below it (veil())."""
	at, art, melts = is_('at', side), art or art_of(side, place), place in MELTS
	flies = '[%s + %s]' % (some('spot'), '[%s]' % ' | '.join('$EXP[L_Rec%s_%s]' % (way, side) for way in ('In', 'Out')))
	comes, goes = '$EXP[L_RecIn_%s] + %s' % (side, some('spot')), '$EXP[L_RecOut_%s] + %s' % (side, some('spot'))
	if melts:
		fades = anim('Conditional', 'fade', 100, 0, TIME, comes, ' tween="cubic" easing="in"') + anim('Conditional', 'fade', 0, 100, 140, goes)
	else:
		fades = (anim('Conditional', 'fade', 100, 0, LEAVES, '!%s + !%s + %s' % (at, flies, BARE)) + anim('Conditional', 'fade', 100, 0, 0, '!%s + !%s + !%s' % (at, flies, BARE)) +
			anim('Conditional', 'fade', 0, 100, 180, '%s + %s' % (comes, some('other'))) + anim('Conditional', 'fade', 100, 0, 180, '%s + %s' % (goes, some('other')), ' delay="%d"' % (TIME - 180)))
	# that it comes is asked once, as it is there: the veil goes a moment later, and a condition that turns true then would fade it in again
	return group(vis(at), not_lite(anim('Hidden', 'fade', 100, 100, TIME), '' if melts else anim('Visible', 'fade', 0, 100, FADE, '!%s + %s' % (flies, BARE))), group(vis('%s + %s' % (when, flies + ' + !' + LITE) if melts else when), '' if melts else not_lite(roll(side)) + rolls_at_once(side), group(not_lite(fades), group(not_lite(way('Slides', place, side)), group(not_lite(way('Sizes', place, side)), art)))))


def way(what, place, side):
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
	return (image(30, mid - 30, 60, 60, '$INFO[%s]' % (P % 'icon'), mask=mask) + styles.picture(30, mid - 30, 60, 60, 'cover', mask, how) +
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
	keys = '<onback>%d</onback><onup>$PARAM[up]</onup><ondown>$PARAM[down]</ondown><onleft>$PARAM[left]</onleft><onfocus>$PARAM[focus]</onfocus><include content="L_MusicClick">%s</include>' % (BACK, home.param('id', '$PARAM[id]'))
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
		(one, selected), keeps_ = music.remembers(one, selected)
		out.append('<include name="%s"><definition>%s<control type="panel" id="$PARAM[id]">%s%s<orientation>vertical</orientation>%s<onback>%d</onback><onup>$PARAM[up]</onup><ondown>noop</ondown><onleft>noop</onleft>%s<onfocus>$PARAM[focus]</onfocus><include content="L_MusicClick">%s</include>%s'
			'<preloaditems>2</preloaditems><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>%s</control></definition></include>' % (
				name, again, shown, box(20, WALL_TOP - 20, 6 * ACROSS + 24, 1100 - WALL_TOP), keeps_, BACK, either('onright', '$PARAM[lettered]', '$PARAM[letters]', 'noop'), home.param('id', '$PARAM[id]'), use('L_Scroll', time=300), ACROSS, WALL_PITCH, one, ACROSS, WALL_PITCH, selected, content))
	for name, style in (('L_RecAlbums', 'cover'), ('L_RecPlayed', 'songs'), ('L_RecPeople', 'round')):
		text = music.cards_of(style).replace(styles.use('L_ReadAgain', id='$PARAM[id]'), again).replace('L_Music_' + style, name, 1).replace('![$PARAM[far]] + $PARAM[cards]', '$PARAM[cards]')
		assert '<ondown>' in text and '$PARAM[far]' not in text
		assert '<onup>$PARAM[up]</onup><ondown>$PARAM[down]</ondown>' in text
		text = text.replace('<onup>$PARAM[up]</onup><ondown>$PARAM[down]</ondown>', STAYS + '<onfocus>$PARAM[focus]</onfocus>' + either('onup', '$PARAM[above]', '$PARAM[up]', '$PARAM[upper]') + either('ondown', '$PARAM[below]', '$PARAM[down]', '$PARAM[lower]'))
		out.append(text.replace('<definition>', ''.join('<param name="%s">%s</param>' % pair for pair in (('above', 'true'), ('upper', 'noop'), ('below', 'true'), ('lower', 'noop'))) + '<definition>', 1))
	return ''.join(out)


# --- a page ---------------------------------------------------------------------------------------------------------------


def roll(side):
	"""The page goes up for its last row."""
	step = lambda when, by: styles.there_and_back(when, '0,-%d' % by, 260)
	return step('%s + %s' % (some(side + '.low'), is_(side + '.kind', 'album')), MORE_UP) + step('%s + %s' % (some(side + '.low'), is_(side + '.kind', 'artist')), SONGS_UP) + ''.join(
		step('%s + %s + %s' % (some(side + '.low'), is_(side + '.kind', 'genre'), when), top + 440 - ARTISTS_AT) for when, top in ((WIDE, GENRE_WIDE), ('!' + WIDE, GENRE_TOP)))


def rolls_at_once(side):
	return '<include content="L_NotLite" condition="%s">%s</include>' % (LITE, roll(side).replace('time="260"', 'time="1"'))


def play_or_pause(side):
	"""The word on Play while the page's own songs are the queue (plugin.video.lumen music.py FROM): the button pauses them, and goes on with them (records.py press())."""
	return '<variable name="L_RecPlay_%s"><value condition="Player.HasAudio + MusicPlayer.PlaylistPlaying + !Player.Paused + !String.IsEmpty(%s) + String.IsEqual(%s,%s)">$LOCALIZE[31369]</value><value>$LOCALIZE[208]</value></variable>' % (
		side, prop('from'), prop('from'), prop('%s.key' % side))


def button(id, text, does, when, *more):
	"""does: what the add-on is asked for, or other actions."""
	from xml.sax.saxutils import escape
	do = lambda d: '<onclick>%s</onclick>' % (d if isinstance(d, str) and '(' in d else '$VAR[L_Run]action=music&amp;do=%s)' % d)
	made = '\n'.join(pill_button(id, text, when).lines())
	return made.replace('</control>', ''.join(map(do, does)) + ''.join(more) + STAYS + '</control>')


def line(id, x, y, w, up, down, right, focus, *buttons):
	up = '<onup condition="%s">%d</onup><onup condition="!%s">noop</onup>' % (home.PLAYS, PLAYING, home.PLAYS) if up == 'noop' else '<onup>%s</onup>' % up
	return ('<control type="grouplist" id="%d">%s<orientation>horizontal</orientation><itemgap>16</itemgap><usecontrolcoords>true</usecontrolcoords>%s%s<onright>%s</onright><onback>%d</onback>%s</control>' % (
		id, box(x, y, w, 64), up, down if str(down).startswith('<') else '<ondown>%s</ondown>' % down, right, BACK, ''.join(b.replace('</control>', '<onfocus>%s</onfocus></control>' % focus) for b in buttons)))


def page(side):
	n, own = SIDES[side], lambda name: prop('%s.%s' % (side, name))
	at = is_('at', side)
	has = lambda name: '!String.IsEmpty(%s)' % own(name)
	album, artist = ('%s + %s' % (at, is_(side + '.kind', kind)) for kind in ('album', 'artist'))
	wide = '[%s]' % has('wide')
	low = 'SetProperty(lumen.mus.%s.low,1,home)' % side
	high = 'ClearProperty(lumen.mus.%s.low,home)' % side
	reads = lambda title, text: ('SetProperty(lumen.text.title,$ESCINFO[%s],home)' % own(title), 'SetProperty(lumen.text,$ESCINFO[%s],home)' % own(text), 'ActivateWindow(1102)')
	mine = lambda id: 'String.IsEqual(Container(%d).ListItemAbsolute(0).Property(owner),%s)' % (id, own('key'))  # its cards are this page's, no longer those of the page before
	# a list that is hidden isn't filled: until its cards are this page's it is there, and nothing of it is seen
	filled = lambda id, *parts, y=None: group('<animation effect="fade" start="100" end="0" time="0" condition="!%s">Conditional</animation>' % mine(id), *parts, y=y)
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
		group(*(only(when, styles.there_and_back(home.PLAYS, '0,%d' % PILL_LOW, time)) for when, time in (('!' + LITE, 260), (LITE, 1))), filled(songs, use('L_RecSongs', id=songs, cards=shows(songs_there, 'songs'), path='$INFO[%s]' % own('songs'), focus=high, **dict(common, left=n + 1)))))
	more = n + 60
	below = group(
		group('<animation effect="slide" start="0,0" end="0,24" time="0" condition="%s">Conditional</animation>' % listed, title(TEXT, 78, 1480), words(TEXT, 192, 1480, 36, 'L_Meta', '$INFO[%s,,  •  ]$INFO[%s]' % (own('who'), own('facts')), SOFT)), plot(TEXT, 246, 1100, 146, 'plot'),
		up(GENRE_UP, line(n + 3, TEXT, 414, 1480, 'noop', either('ondown', listed, n + 35, songs), 'noop', high, *(buttons(n + 15, songs_there)[:2] + buttons(n + 15, album)[2:]))),
		filled(n + 35, use('L_RecLines', id=n + 35, top=LIST_TOP - 8, high=LINE[0] * LIST_LINES, cards=shows('%s + %s' % (at, listed), 'songs'), path='$INFO[%s]' % own('songs'), focus=high, **dict(common, up=n + 3))),
		filled(songs, use('L_RecLines', id=songs, top=532, high=LINE[0] * LINE[1], cards=shows(album, 'songs'), path='$INFO[%s]' % own('songs'), focus=high, **dict(common, up=n + 3, down=more))),
		group(words(40, MORE_TOP - 60, 1200, 40, 'L_Header', '$LOCALIZE[31318] $INFO[%s]' % own('who'), 'E6FFFFFF', when=mine(more)),
			filled(more, use('L_RecAlbums', id=more, cards=shows(album, 'more'), path='$INFO[%s]' % own('more'), focus=low, up=songs, down='noop', back=BACK), y=MORE_TOP - 60),
			ring(more, MORE_TOP - 20)))
	albums, played = n + 40, n + 50
	lower = '<animation effect="slide" start="0,0" end="0,%d" time="1" condition="%s">Conditional</animation>'
	both = '%s + %s' % (WIDE, some(side + '.wide'))
	rows = group(
		lower % (WIDE_BY, both),
		words(40, ALBUMS_TOP - 56, 1200, 40, 'L_Header', '$LOCALIZE[31317]', 'E6FFFFFF', when=mine(albums)),
		filled(albums, use('L_RecAlbums', id=albums, cards=shows(artist, 'albums'), path='$INFO[%s]' % own('albums'), focus=high, up=n + 4, down=played, back=BACK), y=ALBUMS_TOP - 60),
		ring(albums, ALBUMS_TOP - 20),
		words(40, ALBUMS_TOP + 384, 1200, 40, 'L_Header', '$INFO[%s]' % own('played_title'), 'E6FFFFFF', when=mine(played)),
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
	covers = lambda name, id, of, y, **more: filled(id, use(name, id=id, cards=shows(genre, of), path='$INFO[%s]' % own(of), back=BACK, **more), y=y - 60)
	head = lambda y, text, id: words(40, y, 1200, 40, 'L_Header', text, 'E6FFFFFF', when=mine(id))
	many = group(
		group(title(TEXT, 102, 1480), words(TEXT, 222, 1480, 36, 'L_Meta', '$INFO[%s]' % own('facts'), SOFT), when='!' + WIDE), only(WIDE, title(40, 194, 1000), words(40, 312, 1100, 36, 'L_Meta', '$INFO[%s]' % own('facts'), SOFT)),
		group('<animation effect="slide" start="0,0" end="%d,%d" time="1" condition="%s">Conditional</animation>' % (40 - TEXT, 80, WIDE), lines),
		group(lower % (GENRE_WIDE - GENRE_TOP, WIDE),
			head(GENRE_TOP - 56, '$LOCALIZE[31317]', lists), covers('L_RecAlbums', lists, 'albums', GENRE_TOP, focus=high, up=n + 5, down=whos, below=has('artists'), lower=plays), ring(lists, GENRE_TOP - 20),
			head(GENRE_TOP - 56, '$LOCALIZE[133]', alone), covers('L_RecPeople', alone, 'people', GENRE_TOP, focus=high, up=n + 5, down='noop'), ring(alone, GENRE_TOP - 20, 'round'),
			head(GENRE_TOP + 384, '$LOCALIZE[133]', whos), covers('L_RecPeople', whos, 'artists', GENRE_TOP + 440, focus=low, up=lists, down=plays), ring(whos, GENRE_TOP + 420, 'round'),
			head(GENRE_TOP + 814, '$INFO[%s]' % own('played_title'), plays), covers('L_RecPlayed', plays, 'played', GENRE_TOP + 874, focus=low, up=whos, above=has('artists'), upper=lists, down='noop')))
	body = group(vis(is_(side + '.kind', 'every')), every(side, filled)) + group(vis('[%s | %s]' % (is_(side + '.kind', 'album'), listed)), only('![%s]' % BELOW, beside), only(BELOW, below)) + group(vis(is_(side + '.kind', 'artist')), person) + group(vis(is_(side + '.kind', 'genre')), many)
	return group(vis(at), not_lite(anim('Hidden', 'fade', 100, 0, LEAVES), anim('Visible', 'fade', 0, 100, FADE)), group(not_lite(roll(side)), rolls_at_once(side), body))


def every(side, filled):
	"""All albums, artists or playlists."""
	n, own = SIDES[side], lambda name: prop('%s.%s' % (side, name))
	here = '%s + %s' % (is_('at', side), is_(side + '.kind', 'every'))
	has = lambda name: '!String.IsEmpty(%s)' % own(name)
	lists_ = {'wall': n + 90, 'rounds': n + 91, 'line': n + 92, 'faces': n + 93}
	one_row = '[%s | %s]' % (has('line'), has('faces'))
	down = ''.join('<ondown condition="%s">%d</ondown>' % (has(name), id) for name, id in lists_.items())
	orders = line(n + 6, 40, 124, 1200, 'noop', down, 'noop', '-', *(button(n + 40 + k, '$INFO[%s]' % own('order%d' % k), ('page_order_%d' % k,), '%s + %s' % (here, has('order%d' % k))).replace('colordiffuse="lumen_button"', 'colordiffuse="$VAR[L_RecOrder_%s_%d]"' % (side, k)) for k in range(1, 5)))
	orders = orders.replace('<onfocus>-</onfocus>', '')
	out = [group('<animation effect="slide" start="0,0" end="0,-84" time="0" condition="%s">Conditional</animation>' % one_row, orders),
		group(words(40, 36, 1200, 64, 'L_PageTitle', '$INFO[%s]' % own('title')), words(1240, 124, 640, 64, 'L_Meta', '$INFO[%s]' % own('facts'), DIM, 'right'), when='!' + one_row),
		words(40, GENRE_TOP - 56, 1200, 40, 'L_Header', '$INFO[%s]$INFO[%s,  •  ]' % (own('title'), own('facts')), 'E6FFFFFF', when=one_row)]
	came = lambda place, *parts: only(FIRST_IS[place], group(not_lite(way('Slides', place, side)), *parts))  # the row it was opened from rolls on: the card See all is the first one here
	of = dict(focus='ClearProperty(lumen.mus.%s.low,home)' % side, up='SetFocus(%d$INFO[%s])' % ((n + 40) // 10, own('order')))  # the order it is in
	for (name, id), style, ring_ in zip(list(lists_.items())[:2], ('L_RecWall', 'L_RecRounds'), ('ring_square_cover.png', 'ring_face_big.png')):
		rail, spot = id + 5, id + 7
		out += [came('wall', filled(id, use(style, id=id, cards='%s + %s' % (here, has(name)), path='$INFO[%s]' % own(name), lettered=has('rail'), letters=spot, **of)),
			use('L_GlideRing', wall='true', of=id, left=20, top=WALL_TOP - 20, pitch=ACROSS, drop=WALL_PITCH, w=290, h=290, texture=ring_, zoom=105, center='155,90', mid='155,155', shown='Control.HasFocus(%d)' % id)),
			letters(id, rail, spot, own('rail'), '%s + %s + %s' % (here, has(name), has('rail')))]
	for (name, id), style, round_ in zip(list(lists_.items())[2:], ('L_RecAlbums', 'L_RecPeople'), ('cover', 'round')):
		out += [came('line', filled(id, use(style, id=id, cards='%s + %s' % (here, has(name)), path='$INFO[%s]' % own(name), back=BACK, down='noop', **of), y=GENRE_TOP - 60), ring(id, GENRE_TOP - 20, round_)),
			group(words(40, 196, 1840, 100, 'L_Title', '$INFO[Container(%d).ListItem.Label]' % id), words(40, 312, 1840, 36, 'L_Meta', '$INFO[Container(%d).ListItem.Property(facts)]' % id, SOFT), when=has(name))]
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
	return group(vis(is_(of, side)), not_lite(anim('Hidden', 'fade', 100, 0, 300, BARE), anim('Visible', 'fade', 0, 100, 300, BARE)) if of == 'at' else '',
		group(not_lite('<control type="image">%s<aspectratio>scale</aspectratio>%s colordiffuse="6EFFFFFF">$INFO[%s]</texture></control>' % (box(0, 0, 1920, 1080), '<fadetime>300</fadetime><texture background="true"' if of == 'at' else '<texture', own('back'))).replace('$INFO[%s]' % own('back'), '$VAR[L_RecBack_%s]' % side if of == 'at' else '$INFO[%s]' % own('back')), when='![%s]' % large),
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
	are on the page: they stay where they are while the page goes and comes over them. In the player that says itself when the cover is there (build_now_playing.py), as its own flies from there."""
	made = lambda when, text: only(when, text) if when else text
	covers_ = ''.join(group(vis('%s + !%s' % (is_('veil', side), some(side + '.low'))), *(made(set_, group(art_of(side, place), when=when)) for set_, place, when in places_of(side))) for side in SIDES)
	return ('<include name="L_RecordsVeil">' + group(vis(some('veil')), not_lite(anim('Hidden', 'fade', 100, 0, 200)), '<include>L_ShadedPage</include>', *(behind(side, 'veil') for side in SIDES),
		group(use('L_RecordsCover'), when='!Window.IsActive(visualisation)'), group(music.pill(True, x=PILL_X), when=home.PLAYS)) + '</include><include name="L_RecordsCover">' + covers_ + '</include>')


def window():
	invisible = lambda id, *does, when=None: '<control type="button" id="%d">%s<label /><texturefocus /><texturenofocus />%s%s</control>' % (id, box(0, 0, 1, 1), vis(when), ''.join(does))
	none = 'String.IsEmpty(%s)' % prop('at')
	starts = invisible(STARTS, '<onfocus condition="%s">SetProperty(lumen.mus.at,$INFO[%s],home)</onfocus>' % (none, prop('first')), when=none)
	deep = some('deep')
	back = invisible(BACK, *('<onfocus condition="%s">%s</onfocus>' % ('!' + deep, do) for do in (
		'SetProperty(lumen.mus.way,back,home)', 'SetProperty(lumen.mus.spot,$INFO[%s],home)' % prop('home'), *('SetProperty(lumen.mus.%s,$INFO[%s],home)' % (name, prop('home.' + name)) for name in ('other', 'near', 'far')), 'ClearProperty(lumen.mus.at,home)', 'Dialog.Close(%d)' % WINDOW)),
		'<onfocus condition="%s">$VAR[L_Run]action=music&amp;do=page_back)</onfocus>' % deep)
	tells = lambda what: 'NotifyAll(plugin.video.lumen,np.%s)' % what
	holds = invisible(HOLDS, '<onup>%s</onup><ondown>%s</ondown><onleft>noop</onleft><onright>noop</onright><onclick>%s</onclick><onback>%s</onback>' % tuple(map(tells, ('carry_song.up', 'carry_song.down', 'put', 'put'))))
	base = group(vis(some('at')), not_lite(anim('Hidden', 'fade', 100, 0, 240, BARE), anim('Visible', 'fade', 0, 100, 240, BARE)), '<include>L_ShadedPage</include>', *map(behind, SIDES))
	return ('<window type="dialog" id="%d"><defaultcontrol always="true">%d</defaultcontrol><onload>ClearProperty(lumen.press,home)</onload><onunload>ClearProperty(lumen.mus.at,home)</onunload><onunload>ClearProperty(lumen.mus.held,home)</onunload><onunload>ClearProperty(lumen.mus.own,home)</onunload>' % (WINDOW, GROUP) +
		'<animation effect="fade" start="100" end="100" time="%d" condition="!%s">WindowClose</animation><controls>' % (TIME, LITE) + base +
		'<control type="group" id="%d">%s%s</control>' % (GROUP, starts, ''.join(map(page, SIDES)) + playing()) + ''.join(map(covers, SIDES)) + holds + back + '</controls></window>')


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
	return group(vis(some('at')), not_lite(anim('Hidden', 'fade', 100, 0, LEAVES, BARE), anim('Visible', 'fade', 0, 100, FADE, BARE)), music.pill(x=PILL_X, id=PLAYING, keys=keys + STAYS))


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
		'spots': {name: [round(v) for v in at] for there in (*spots().values(), PLAYER) for name, at in there.items()},  # and their pictures, for the player (lumen/records.py origin())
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
	write('Includes_LumenRecords.xml', 'what the pages of an album, an artist, a playlist and a genre are made of', '<includes>%s%s%s%s%s%s</includes>' % (''.join(map(play_or_pause, SIDES)), ''.join(order_colours(side) + backdrop(side) for side in SIDES), ''.join(map(expressions, SIDES)), lists(), flights(), veil()))
	write('Custom_%d_LumenRecords.xml' % WINDOW, 'the pages of an album, an artist, a playlist, a genre, and of all there are', window())
	with open(os.path.join(home.ROOT, 'plugin.video.lumen', 'resources', 'places.json'), 'w', encoding='utf-8') as f:
		f.write(json.dumps(places(), indent=1) + '\n')
	print('ok')
