#!/usr/bin/env python3
"""Generates skin.lumen/xml/MusicVisualisation.xml, the screen of the music that plays, and Includes_LumenNowPlaying.xml, what it asks and what it is made of.

Run: python3 tools/build_now_playing.py, after build_library.py and before build_all_lights.py (its buttons).

It is Kodi's own window for that (WINDOW_VISUALISATION; GUIWindowVisualisation.cpp), so every way into the player leads here. Kodi has nothing in it that takes the focus and gives
the arrow keys to the player; Lumen's keymap gives them back to the window (plugin.video.lumen lumen/longpress.py PLAYER). The rest is lumen/nowplaying.py's: the queue's and the
lyrics' lists, the line that is sung, and what is done with a song of the queue. MusicOSD.xml still opens with the mouse and with the key m: all of this steps aside then.

Four looks (LOOKS), in the skin string lumen_np, empty for the first; while the panel that chooses one is open lumen.np.look goes before it, so the screen shows each as the focus
comes to it. What they share is there once and moves from one's place to the other's: the cover, the buttons. The texts and the line are drawn for each, and fade over.

  lumen.np.from, to  where the cover comes from (FROM; spot: from any point, lumen.np.way, build_records.py digits()), and where it goes as the screen closes: the pill, or an album's page
  lumen.np.returns   from a song's line (spot): where that is as one comes back. Only while that song plays (lumen/music.py started()): the cover goes there again
  lumen.np.back      what is behind the screen: the picture that plays, blurred (lumen/nowplaying.py)
  lumen.np.landed    where it went, for what is there then, which has it until its own is seen: line, pill, corner (lumen.np.keeps: the picture, place: a line's)
  lumen.np.other     what was in that place is another picture, as a playlist's: this one fades in on its way
  lumen.np.cover     the picture there, which is loaded already
  lumen.np.home      what is behind Home, while the player comes from there and goes back
  lumen.np.beside    what is beside it: queue, lyrics or nothing; in the first look the queue is there when the lyrics aren't
  lumen.np.words     timed or plain: the song has lyrics
  lumen.np.radio     a station plays: it has no length and no queue. The first look, which would be half empty, is the second then
  lumen.np.at, row   the place of the song that plays, in the queue and in the list, which has only some of a long queue
  lumen.np.line      the line of the lyrics that is sung; lumen.np.lrow the row of the list it begins in
  lumen.np.held      a song of the queue is being moved
  lumen.np.placed    the queue beside the cover is at the song that plays: until then it isn't seen, as Kodi reads it from its first song and goes down from there
  lumen.np.rest      nobody pressed a key for a while: the buttons are gone, and the next key only brings them back
  lumen.np.panel     the looks are open"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_home as home  # noqa: E402
from build_dialogs import had_focus  # noqa: E402
import build_records as pages  # noqa: E402
from build_records import pretty  # noqa: E402
from build_row_styles import LITE, OUTWARD, P, anim, box, group, image, use, vis, words  # noqa: E402

XML = os.path.join(home.ROOT, 'skin.lumen', 'xml')
LOOKS = {'side': 31332, 'mid': 31333, 'disc': 31334, 'photo': 31335}  # keep in sync with build_settings.py PLAYERS
ALL, ROW, SHUFFLE, PREV, PLAY, NEXT, REPEAT, QUEUE, LINES, LOOK, STOP = 3100, 3110, 3111, 3112, 3113, 3114, 3115, 3116, 3118, 3119, 3120
LINE, HOLDS, SLEEPS, BACK, PANEL = 3130, 3150, 3151, 3152, 3160
LIKE, KEEP, BOTH, SAVE = 3121, 3122, 3123, (3146, 3147)  # beside the artist: the heart, and to a playlist; at the queue's head
LISTS = {'queue': (3140, 3141), 'timed': (3142, 3143), 'plain': (3144, 3145)}  # beside the cover, and in the narrower column
TIME, CLOSES, SMOOTH = 320, 240, ' tween="cubic" easing="out"'
WARM, DARK, SOFT, DIM = 'FFF0B9A0', 'FF141418', 'CCFFFFFF', '99FFFFFF'

prop = lambda name: 'Window(Home).Property(lumen.np.%s)' % name
some = lambda name: '!String.IsEmpty(%s)' % prop(name)
none = lambda name: 'String.IsEmpty(%s)' % prop(name)
is_ = lambda name, value: 'String.IsEqual(%s,%s)' % (prop(name), value)
exp = lambda name: '$EXP[L_Np%s]' % name
tells = lambda what: 'NotifyAll(plugin.video.lumen,np.%s)' % what  # the service hears it at once
SIDE, MID, DISC, PHOTO, OPEN, RADIO, REST = map(exp, ('Side', 'Mid', 'Disc', 'Photo', 'Open', 'Radio', 'Rest'))

# where the cover is: x, y, how large. OPENED: how far what is there goes to the left as something comes beside it
COVER = 40, 90, 540
COVERS = {MID: (660, 70, 600), PHOTO: (40, 692, 220)}
OPENED = {MID: 340, DISC: 660}
FROM = {'pill': (1376, 48, 48), 'side': (40, 90, 480), 'below': (40, 86, 320), 'corner': (1612, 48, 48)}  # where it comes from: the pill on Home (build_music.py), an album's page or the pill at its top right (build_records.py)
RECORD = 70, 150, 780
LABEL = (333, 413, 254)  # the record's: where the cover becomes it
# the buttons: how large, the one that plays, a pill's width, the gap; and where their line is in each look
SMALL, LARGE, GAP = 68, 84, 8
AT = 40, 918
ROW_W = 8 * SMALL + LARGE + 8 * GAP  # in the look with the large cover, where they are centred
ROWS = {MID: (510 + (900 - ROW_W) // 2, 948), DISC: (960, 640), PHOTO: (40, 978)}
BESIDE, COLUMN = (680, 1200), (1180, 700)  # left, width
ACTS = {SIDE: (436, 713), MID: (1266, 773), DISC: (1596, 395), PHOTO: (1736, 801)}  # the two beside the artist, at the right end of the texts: keep in sync with lumen/nowplaying.py ACTS, ASIDE, SAVES
ACTS_W, ACTS_BY = 2 * SMALL + GAP, {**OPENED, PHOTO: 740}
LIKED, LIKED_LIT = 'FFFF8F7D', 'FFD2422D'  # a heart, and on the light


def not_lite(*parts):
	return '<include content="L_NotLite" condition="!%s">%s</include>' % (LITE, ''.join(parts))


def lite(*parts):
	return '<include content="L_NotLite" condition="%s">%s</include>' % (LITE, ''.join(parts))


def pair(when, effect, rest, there, time=TIME, more=''):
	return anim('Conditional', effect, rest, there, time, when, SMOOTH + more) + anim('Conditional', effect, there, rest, time, '![%s]' % when, SMOOTH + more)


def goes(when, effect, rest, there, more='', time=TIME):
	"""There while when is true; at once in Lite."""
	return not_lite(pair(when, effect, rest, there, time, more)) + lite(pair(when, effect, rest, there, 1, more))


def nested(moves, *parts):
	"""Each move on a group of its own: they add up."""
	inside = ''.join(parts)
	for move in reversed(moves):
		inside = group(move, inside)
	return inside


def fades(when, *parts, by=None):
	"""Comes and goes with when. by: from where."""
	ways = lambda kind, a, b, time, start, end: '<animation type="%s" reversible="false"><effect type="fade" start="%d" end="%d" time="%d" />%s</animation>' % (
		kind, a, b, time, '<effect type="slide" start="%s" end="%s" time="%d"%s />' % (start, end, TIME if kind == 'Visible' else time, SMOOTH) if by else '')
	return group(vis(when), not_lite(ways('Visible', 0, 100, 260, by, '0,0'), ways('Hidden', 100, 0, 180, '0,0', by)), *parts)


def expressions():
	look = lambda name: '[%s | %s + String.IsEqual(Skin.String(lumen_np),%s)]' % (is_('look', name), none('look'), name)
	one = lambda name, what: '<expression name="L_Np%s">%s</expression>' % (name, what)
	return ''.join((one('Radio', some('radio')), one('Rest', some('rest')), one('Disc', look('disc')), one('Photo', look('photo')),
		one('Side', '![%s | %s | %s | %s]' % (look('mid'), DISC, PHOTO, RADIO)), one('Mid', '![%s | %s | %s]' % (SIDE, DISC, PHOTO)),
		one('Lyrics', '%s + %s + !%s' % (is_('beside', 'lyrics'), some('words'), RADIO)), one('Queue', '!%s + [%s + !%s | !%s + %s]' % (RADIO, SIDE, exp('Lyrics'), SIDE, is_('beside', 'queue'))),
		one('Lands', '[%s] + %s' % (' | '.join(is_('to', n) for n in ('side', 'below')), lands('album'))), one('Open', '!%s + [%s | %s]' % (SIDE, exp('Lyrics'), exp('Queue')))))


def variables():
	one = lambda name, *some_: '<variable name="L_Np%s">%s</variable>' % (name, ''.join('<value%s>%s</value>' % (' condition="%s"' % when if when else '', what) for when, what in some_))
	title = 'MusicPlayer.Title'
	return (one('Title', ('%s + %s' % (RADIO, some('station')), '$INFO[%s]' % prop('station')), (None, '$INFO[%s]' % title)) +
		one('Artist', ('%s + !String.IsEqual(%s,%s)' % (RADIO, title, prop('station')), '$INFO[MusicPlayer.Artist,,  •  ]$INFO[%s]' % title), (None, '$INFO[MusicPlayer.Artist]')) +
		'')


# --- behind, and the cover --------------------------------------------------------------------------------------------


def at_home():
	"""What is behind Home (lumen.np.home, build_home.py): L_Backdrop as Home has it, but there at once."""
	small = '[%s | String.IsEqual(Skin.String(lumen_backdrop),small)]' % LITE
	card, large = 'String.IsEqual(Skin.String(lumen_backdrop),card)', '!%s' % small
	one = lambda when, x, y, w, h, mask, flip='': '<include content="L_NotLite" condition="%s"><control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true"%s diffuse="lumen/%s">$INFO[%s]</texture></control></include>' % (when, box(x, y, w, h), flip, mask, prop('home'))
	return group(vis('%s + String.IsEmpty(%s)' % (some('home'), pages.prop('veil'))), '<include>L_ShadedPage</include>', one('%s + !%s' % (large, card), 480, 0, 1440, 810, 'bd_large.png'), one(card, 1080, 128, 800, 450, 'card_backdrop.png'),
		one('%s + !%s' % (small, card), 1060, 150, 860, 484, 'bd_small.png'), one('%s + !%s' % (small, card), 1060, -334, 860, 484, 'bd_small_top.png', ' flipy="true"'))


def behind():
	photo = '%s + %s + !Visualisation.Enabled' % (PHOTO, some('wide'))
	full = lambda texture, colour='FFFFFFFF', more='': '<control type="image">%s<aspectratio>scale</aspectratio>%s<texture background="true" colordiffuse="%s">%s</texture></control>' % (box(0, 0, 1920, 1080), more, colour, texture)
	fade = use('L_FadeTime', time='400')
	return ('<include>L_ShadedPage</include>' + not_lite(full('$INFO[%s]' % prop('back'), '6EFFFFFF', fade)) +
		fades(photo, full('$INFO[%s]' % prop('wide'), more=fade)) +
		# it draws all the time: only where it is what is looked at
		group(vis('Window.IsActive(musicosd) | %s' % PHOTO), '<control type="visualisation" id="2">%s</control>' % box(0, 0, 1920, 1080)) +
		fades(PHOTO, image(0, 330, 1920, 750, 'lumen/grad_bottom.png'), image(0, 580, 1920, 500, 'lumen/grad_bottom.png', '99FFFFFF')) +
		fades('%s + %s' % (PHOTO, OPEN), *('<control type="image">%s<texture flipx="true">lumen/grad_left.png</texture></control>' % box(x, 0, 1920 - x, 1080) for x in (720, 980)), by='60,0'))


def art(x, y, side, mask):
	# as the music ends the screen closes, and the page's cover below is what is left: nothing in its place then
	return (image(x, y, side, side, 'lumen/white.png', 'FF26262B', mask=mask, when='Player.HasAudio') + image(x + (side - side * 5 // 9) // 2, y + (side - side * 5 // 9) // 2, side * 5 // 9, side * 5 // 9, 'lumen/cover_none.png', when='Player.HasAudio + [String.IsEmpty(MusicPlayer.Cover) | String.Contains(MusicPlayer.Cover,DefaultAlbumCover)]') +
		'<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio>%s<texture background="true" diffuse="lumen/%s">$INFO[MusicPlayer.Cover]</texture></control>' % (box(x, y, side, side), use('L_FadeTime', time='300'), mask))


def lands(name):
	"""Where the cover goes as the screen closes. An album's page takes it back while a song of that album plays, else it is in what plays, at the page's top right."""
	# by its name, as it is asked when what played may have ended
	its = '[%s]' % ' | '.join('[%s + String.IsEmpty(%s) + String.IsEqual(%s,MusicPlayer.Album)]' % (pages.is_('veil', side), pages.prop(side + '.low'), pages.prop(side + '.title')) for side in pages.SIDES)
	line = '%s + %s + Player.HasAudio' % (is_('from', 'spot'), some('returns'))
	if name == 'line':
		return line
	if name == 'pill':
		return '![%s] + Player.HasAudio + [%s | %s]' % (line, is_('from', 'pill'), is_('to', 'pill'))
	if name == 'corner':
		return '![%s] + Player.HasAudio + ![%s] + [%s]' % (line, exp('Lands'), ' | '.join(is_('to', n) for n in ('side', 'below', 'corner')))
	return its if name == 'album' else '%s + %s' % (exp('Lands'), is_('to', name))


ANYWHERE = ' | '.join('[%s]' % lands(name) for name in (*FROM, 'line'))
ROUND = lambda name: '[%s | %s]' % (is_('from', 'pill'), is_('from', 'corner')) if name == 'from' else '[[%s] | [%s]]' % (lands('pill'), lands('corner'))


def flights(places, x, y):
	"""The cover's ways into places ({when: (x, y, how large)}) as the screen opens, and out of them as it closes: groups around it, as Kodi begins only one such movement of a control."""
	corner = ' center="%d,%d"' % (x, y)
	slides, sizes = [], []
	for when, (px, py, large) in places.items():
		for name, (fx, fy, small) in FROM.items():
			slides += [anim('WindowOpen', 'slide', '%d,%d' % (fx - px, fy - py), '0,0', TIME, '%s + %s' % (is_('from', name), when), SMOOTH), anim('WindowClose', 'slide', '0,0', '%d,%d' % (fx - px, fy - py), CLOSES, '%s + %s' % (lands(name), when), SMOOTH)]
			sizes += [anim('WindowOpen', 'zoom', '%.2f' % (100 * small / large), '100', TIME, '%s + %s' % (is_('from', name), when), SMOOTH + corner), anim('WindowClose', 'zoom', '100', '%.2f' % (100 * small / large), CLOSES, '%s + %s' % (lands(name), when), SMOOTH + corner)]
		slides.append(anim('WindowOpen', 'slide', '%d,%d' % (-px - pages.ASIDE, -py), '0,0', TIME, '%s + %s' % (is_('from', 'spot'), when), SMOOTH))
		slides.append(anim('WindowClose', 'slide', '0,0', '%d,%d' % (-px - pages.ASIDE, -py), CLOSES, '%s + %s' % (lands('line'), when), SMOOTH))
		sizes.append(anim('WindowClose', 'zoom', '100', '%.2f' % (100 * 60 / large), CLOSES, '%s + %s' % (lands('line'), when), SMOOTH + corner))
		sizes += [anim('WindowOpen', 'zoom', '%.2f' % (100 * small / large), '100', TIME, '%s + String.Contains(%s,z%d.) + %s' % (is_('from', 'spot'), prop('way'), small, when), SMOOTH + corner) for small in pages.sizes()]
	steps = {}
	for mark, dx, dy in pages.digits():
		steps.setdefault(mark[0], []).extend((anim('WindowOpen', 'slide', '%d,%d' % (dx, dy), '0,0', TIME, 'String.Contains(%s,%s)' % (prop('way'), mark), SMOOTH),
			anim('WindowClose', 'slide', '0,0', '%d,%d' % (dx, dy), CLOSES, '%s + String.Contains(%s,%s)' % (is_('from', 'spot'), prop('returns'), mark), SMOOTH)))
	return [not_lite(*some_) for some_ in (*steps.values(), slides)], not_lite(*sizes)


def appears():
	"""From nowhere, and to it: with the rest."""
	return not_lite(anim('WindowOpen', 'fade', 0, 100, 260, none('from')), anim('WindowOpen', 'fade', 0, 100, 140, '%s + %s' % (some('from'), some('other'))), anim('WindowClose', 'fade', 100, 0, 200, '![%s]' % ANYWHERE))


def picture(x, y, side, label=False):
	# the player's own takes a moment to load: until then the one that was there already, from which the cover comes, lies below it
	first = while_('WindowOpen', 900, '<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture diffuse="lumen/mask_record.png">$INFO[%s]</texture></control>' % (box(x, y, side, side), prop('cover')), when=some('cover')).replace('5000', '90000')  # so far that it is beside the screen at the size of the pill's cover too
	# what plays has it round: square and round lie over each other, and the corners come, or go, on the way
	circle = ''.join(while_(kind, time, '<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/mask_round.png">$INFO[MusicPlayer.Cover]</texture></control>' % box(x, y, side, side), when=None if kind == 'WindowClose' else some('cover')).replace('5000', '90000')
		for kind, time in (('WindowOpen', LABELS + MELTS if label else TIME), ('WindowClose', CLOSES)))
	corners = not_lite(anim('WindowOpen', 'fade', 0, 100, 160, ROUND('from')), anim('WindowClose', 'fade', 100, 0, 160, ROUND('to')))
	if label:  # the other way round: it is round here
		corners = not_lite(*(anim(kind, 'fade', start, end, 160, when) for kind, way, ends in (('WindowOpen', 'from', (100, 0)), ('WindowClose', 'to', (0, 100))) for when, (start, end) in ((ROUND(way), (0, 0)), ('![%s]' % ROUND(way), ends))))
	return circle + group(corners, image(x - side * 40 // 270, y - side * 40 // 270, side * 350 // 270, side * 350 // 270, 'lumen/shadow_cover.png', '99FFFFFF') + art(x, y, side, 'mask_record.png').replace('</control><control type="image">', '</control>' + first + '<control type="image">', 1))


def cover():
	x, y, side = COVER
	corner = ' center="%d,%d"' % (x, y)
	places = {SIDE: COVER, '%s + !%s' % (MID, OPEN): COVERS[MID], '%s + %s' % (MID, OPEN): (COVERS[MID][0] - OPENED[MID],) + COVERS[MID][1:], PHOTO: COVERS[PHOTO]}
	slides, sizes = flights(places, x, y)
	moves = [*slides, *(goes(when, 'slide', '0,0', '%d,%d' % (px - x, py - y)) for when, (px, py, _) in COVERS.items()), goes('%s + %s' % (MID, OPEN), 'slide', '0,0', '-%d,0' % OPENED[MID]),
		sizes, *(goes(when, 'zoom', '100', '%.2f' % (100 * large / side), corner) for when, (_, _, large) in COVERS.items())]
	# a page of the album that plays lies over this and has the cover itself, until it has brought it back
	return fades('!' + DISC, group(not_lite(anim('Conditional', 'fade', 100, 0, 160, '%s + !%s' % (PAGED, OWN)), anim('Conditional', 'fade', 0, 100, 160, '%s + !%s' % (PAGE_GOES, OWN), ' delay="84"')), group(taken(OWN), nested([appears()] + moves, picture(x, y, side)))))


# a page lies over the player (build_records.py): what this says goes before it and comes as it goes, and one of them has the cover
PAGED, PAGE_GOES = '%s + %s' % (pages.some('over'), pages.some('at')), '%s + String.IsEmpty(%s) + %s' % (pages.some('over'), pages.prop('at'), pages.is_('way', 'back'))


def under_page():
	"""What the player says."""
	return not_lite(anim('Conditional', 'fade', 100, 0, pages.LEAVES, PAGED), anim('Conditional', 'fade', 0, 100, pages.FADE, PAGE_GOES, ' delay="%d"' % pages.LATER),
		anim('Conditional', 'slide', '0,0', '0,-%d' % pages.RISE, TIME, PAGED, SMOOTH), anim('Conditional', 'slide', '0,-%d' % pages.RISE, '0,0', TIME, PAGE_GOES, SMOOTH))


def taken(when, late=pages.HANDS, time=1):
	"""A picture that the page has now: from the second one on, as Kodi draws none as it is asked for, until it has brought it back."""
	return vis('![%s + %s]' % (PAGED, when)) + not_lite(anim('Hidden', 'fade', 100, 100, 1), anim('Visible', 'fade', 0, 100, time, PAGE_GOES, ' delay="%d"' % late))


OWN = pages.some('own')  # the page's cover came from here
LINE_FLIES = '[%s]' % ' | '.join('String.StartsWith(%s,np%s)' % (pages.prop('home'), name) for name in 'qr')

BESIDE_SCREEN = '<animation effect="slide" start="0,0" end="-5000,0" time="0" condition="true">Conditional</animation>'


def while_(kind, time, *parts, when=None):
	"""There only while the screen opens, or closes; else it is beside it."""
	back = '<effect type="slide" start="0,0" end="-5000,0" delay="%d" time="0" />' % time if kind == 'WindowOpen' else ''
	return not_lite(group(vis(when), BESIDE_SCREEN, '<animation type="%s"><effect type="slide" start="5000,0" end="5000,0" time="%d" />%s</animation>' % (kind, time, back), *parts))


LABELS, MELTS = TIME - 40, 80  # when the label takes over, and for how long both are there


def becomes_label():
	"""In the look with the record the cover becomes its label, and leaves as a cover again: it turns round on its way, and the label lies under it before it goes."""
	x, y, side = LABEL
	slides, sizes = flights({'%s + !%s' % (DISC, OPEN): LABEL, '%s + %s' % (DISC, OPEN): (x - OPENED[DISC] + 40, y, side)}, x, y)
	moves = [appears(), *slides, goes(OPEN, 'slide', '0,0', '-%d,0' % (OPENED[DISC] - 40)), sizes]
	some_ = '[%s]' % ANYWHERE
	melts = not_lite('<animation type="WindowOpen"><effect type="fade" start="100" end="100" time="%d" /><effect type="fade" start="100" end="0" delay="%d" time="%d" /></animation>' % (LABELS, LABELS, MELTS))  # Kodi draws nothing of what begins with a delay
	return (while_('WindowOpen', LABELS + MELTS, nested([melts] + moves, picture(x, y, side, True)), when='%s + %s' % (DISC, some('from'))) +
		while_('WindowClose', CLOSES, nested([not_lite(anim('WindowClose', 'fade', 0, 100, 60))] + moves, picture(x, y, side, True)), when='%s + %s' % (DISC, some_)))


def record():
	x, y, side = RECORD
	k = side / 320
	label = round(104 * k / 2) * 2
	lx, ly, mx, my = x + (side - label) // 2, y + (side - label) // 2, x + side // 2, y + side // 2
	turns = 'Player.Playing + !%s' % LITE
	# not there while its cover is on the way to it, from a card or back from a page; not quite gone, as Kodi asks for it only once it is drawn, and it fades in from then on
	face = group(not_lite('<animation type="WindowOpen" reversible="false" condition="%s"><effect type="fade" start="100" end="100" time="%d" /><effect type="fade" start="1" end="100" delay="%d" time="1" /></animation>' % (some('from'), LABELS, LABELS), anim('WindowClose', 'fade', 100, 0, 60, '[%s]' % ANYWHERE)), group(taken(OWN, TIME - MELTS, MELTS), art(lx, ly, label, 'record_face.png')))
	over = lambda when, inside: group(vis(when), not_lite('<animation effect="fade" start="0" end="100" time="300" reversible="false">Visible</animation><animation effect="fade" start="100" end="0" time="300" reversible="false">Hidden</animation>'), inside)
	return fades(DISC, group(goes(OPEN, 'slide', '0,0', '-%d,0' % (OPENED[DISC] - 40)),
		# what is held still is always the same way up, so a pause turns nothing back: one fades into the other. Only the label turns, a record looks the same all around
		over('![%s]' % turns, face),
		over(turns, group('<animation effect="rotate" start="0" end="360" center="%d,%d" time="9000" loop="true" condition="%s">Conditional</animation>' % (mx, my, turns), face)),
		image(x, y, side, side, 'lumen/record_big.png'), image(mx - 9, my - 9, 18, 18, 'lumen/record_label.png', 'FF0B0B0F')), by='-60,0')


# --- the texts and the line -----------------------------------------------------------------------------------------------


def texts(x, y, w, font, size, align='left', acts_in=0):
	down, less = round(size * 1.18), ACTS_W + 24
	# beside the two buttons; a station has none of them
	under = lambda x, w: words(x, y + down + 4, w, 40, 'L_Header', '$VAR[L_NpArtist]', 'E6FFFFFF', align) + words(x, y + down + 46, w, 36, 'L_Meta', '$INFO[MusicPlayer.Album]$INFO[MusicPlayer.Year,  •  ]', DIM, align)
	return (words(x, y, w, round(size * 1.3), font, '$VAR[L_NpTitle]', align=align) + group(vis('!' + RADIO), under(x + (less if align == 'center' else 0), w - less * (2 if align == 'center' else 1) - (acts_in or 0))) + group(vis(RADIO), under(x, w)))


def line(x, y, w, beside=False):
	"""How far the song is; beside: the times at its ends, else under it."""
	bx, bw = (x + 100, w - 200) if beside else (x, w)
	on = 'Control.HasFocus(%d)' % LINE
	part = lambda colour, under: '<control type="progress">%s<info>Player.Progress</info><texturebg border="4" colordiffuse="%s">lumen/osd_track.png</texturebg><midtexture border="4" colordiffuse="%s">lumen/osd_track.png</midtexture></control>' % (box(bx, y + 10, bw, 8), under, colour)
	knob = group(vis(on), not_lite(anim('Visible', 'fade', 0, 100, 140), anim('Hidden', 'fade', 100, 0, 120)),
		'<control type="slider">%s<texturesliderbar colordiffuse="00FFFFFF">lumen/osd_nib_big.png</texturesliderbar><textureslidernib>lumen/osd_nib_big.png</textureslidernib><textureslidernibfocus>lumen/osd_nib_big.png</textureslidernibfocus><info>Player.Seekbar</info><action>seek</action></control>' % box(bx, y - 6, bw, 40))
	ty = y - 3 if beside else y + 28
	return group(vis('!' + RADIO), part('FFECEBEE', '33FFFFFF'), knob, words(x, ty, 120, 34, 'L_SrcL2', '$INFO[Player.Time]', DIM), words(x + w - 120, ty, 120, 34, 'L_SrcL2', '$INFO[Player.Duration]', DIM, 'right'))


def said():
	"""The texts and the line of each look."""
	left = lambda look, *parts: group(goes(OPEN, 'slide', '0,0', '-%d,0' % OPENED[look]), *parts)
	photo = lambda w, lw, when: group(vis(when), texts(300, 716, w, 'L_SrcTitle', 64), group(goes(REST, 'fade', '100', '0', time=600), line(40, 930, lw, True)))
	return (fades(SIDE, texts(40, 652, 600, 'L_PageTitle', 44, acts_in=60), line(40, 822, 540)) + fades(MID, left(MID, texts(510, 698, 900, 'L_OSDTitle', 56, 'center'), line(510, 864, 900))) +
		fades(DISC, left(DISC, texts(960, 310, 780, 'L_SrcTitle', 64), line(960, 530, 780))) + fades(PHOTO, photo(1580, 1840, '!' + OPEN), photo(840, 1100, OPEN)))


# --- the buttons ------------------------------------------------------------------------------------------------------------


def leaves():
	"""Back: what is beside closes first."""
	return '<onback condition="%s | %s">%d</onback>' % (OPEN, exp('Lyrics'), BACK)


def round_(id, icon, size, does, when=None, on=None, *more):
	"""on: lit while that is true, dim while it isn't. icon None: its picture is not its own."""
	inks = ('FF141418', '80141418' if on else 'FF141418', 'FFFFFFFF', '80FFFFFF' if on else 'FFFFFFFF')
	pictures = icon if isinstance(icon, tuple) else (icon, icon)
	radio = ''.join('<textureradio%s colordiffuse="%s">%s</textureradio%s>' % (part, ink, pictures[n % 2], part) for n, (part, ink) in enumerate(zip(('onfocus', 'offfocus', 'onnofocus', 'offnofocus'), inks))) if icon else ''
	made = ('<control type="radiobutton" id="%d">%s%s<label /><font /><texturefocus colordiffuse="lumen_focus">lumen/disc.png</texturefocus><texturenofocus colordiffuse="%s">lumen/disc.png</texturenofocus>%s'
		'<radioposx>1</radioposx><radioposy>1</radioposy><radiowidth>%d</radiowidth><radioheight>%d</radioheight>%s%s%s%s</control>') % (
		id, box(0, (LARGE - size) // 2, size, size).replace('<left>0</left>', ''), vis(when), '40FFFFFF' if size == LARGE else '1FFFFFFF', radio, size - 2, size - 2,
		'<selected>%s</selected>' % on if on else '', ''.join('<onclick%s>%s</onclick>' % (' condition="%s"' % c if c else '', d) for d, c in does), leaves(), ''.join(more))
	return made if icon else re.sub(r'<radio.*</radioheight>', '', made).replace('radiobutton', 'button')


def play():
	return round_(PLAY, ('lumen/osd_play.png', 'lumen/osd_pause.png'), LARGE, [('PlayerControl(Play)', None)], None, 'Player.Paused | Player.Forwarding | Player.Rewinding').replace('80141418', 'FF141418').replace('80FFFFFF', 'FFFFFFFF')


def repeats(x, y):
	"""That one has three states, a button two: its picture lies over it. x, y: of the row of buttons."""
	on, rx = 'Control.HasFocus(%d)' % REPEAT, x + 3 * SMALL + LARGE + 4 * GAP
	icon = lambda name, ink, when: image(rx + 1, y + (LARGE - SMALL) // 2 + 1, SMALL - 2, SMALL - 2, 'lumen/osd_%s.png' % name, ink, when)
	return group(vis('!' + RADIO), icon('repeat1', DARK, '%s + Playlist.IsRepeatOne' % on), icon('repeat1', 'FFFFFFFF', '!%s + Playlist.IsRepeatOne' % on), icon('repeat', DARK, '%s + Playlist.IsRepeat' % on), icon('repeat', 'FFFFFFFF', '!%s + Playlist.IsRepeat' % on),
		icon('repeat', '80141418', '%s + !Playlist.IsRepeat + !Playlist.IsRepeatOne' % on), icon('repeat', '80FFFFFF', '!%s + !Playlist.IsRepeat + !Playlist.IsRepeatOne' % on))


def hearts(x, y, id, size=SMALL):
	"""The heart's picture, over its button: it is full while the song is one of the liked, and beats once as it was pressed (lumen.np.pop), not as the next song comes."""
	on = 'Control.HasFocus(%d)' % id
	icon = lambda name, ink, when: image(x + 1, y + 1, size - 2, size - 2, 'lumen/osd_%s.png' % name, ink, when)
	beats = '<animation effect="zoom" start="138" end="100" center="%d,%d" time="260" tween="back" easing="out" reversible="false" condition="%s">Visible</animation>' % (x + size // 2, y + size // 2, some('pop'))
	return group(vis('!' + RADIO), group(vis(none('liked')), icon('heart', DARK, on), icon('heart', 'FFFFFFFF', '!' + on)), group(vis(some('liked')), not_lite(beats), icon('heart_on', LIKED_LIT, on), icon('heart_on', LIKED, '!' + on)))


def heart(id):
	return round_(id, None, SMALL, [('SetProperty(lumen.np.pop,1,home)', None), (tells('like'), None)], '!' + RADIO, None, '<onunfocus>ClearProperty(lumen.np.pop,home)</onunfocus>')


def acts():
	"""The two beside the artist: Up from the line, which is over the buttons."""
	x, y = ACTS[SIDE]
	ways = lambda tag: ''.join('<%s condition="%s">%s</%s>' % (tag, when, does, tag) for when, does in into())
	# up to the queue's head: past a long queue's songs it is a long way there
	up = ''.join('<onup condition="%s + %s">%d</onup>' % (exp('Queue'), look, id) for look, id in zip((SIDE, '!' + SIDE), SAVE)) + ''.join('<onup condition="%s">%s</onup>' % (when, does) for when, does in into() if exp('Queue') not in when)
	pair = '<control type="grouplist" id="%d">%s%s<orientation>horizontal</orientation><itemgap>%d</itemgap><usecontrolcoords>true</usecontrolcoords>%s<ondown>%d</ondown><onleft>noop</onleft>%s%s</control>' % (
		BOTH, box(x, y - (LARGE - SMALL) // 2, ACTS_W, LARGE), vis('!' + RADIO), GAP, up, LINE, ways('onright'), heart(LIKE) + round_(KEEP, 'lumen/osd_list_add.png', SMALL, [(tells('add'), None)]))
	moves = [goes(REST, 'fade', '100', '0', time=600), *(goes(when, 'slide', '0,0', '%d,%d' % (ax - x, ay - y)) for when, (ax, ay) in ACTS.items() if when != SIDE), *(goes('%s + %s' % (look, OPEN), 'slide', '0,0', '-%d,0' % by) for look, by in ACTS_BY.items())]
	return nested(moves, pair, hearts(x, y, LIKE))


def shows(what):
	"""What a button for the queue or the lyrics does: it opens it, or closes it."""
	return [('SetProperty(lumen.np.beside,%s,home)' % what, '!' + is_('beside', what)), ('ClearProperty(lumen.np.beside,home)', is_('beside', what))]


def into():
	"""To what is beside: on the song that plays, or the line that is sung."""
	out = []
	for name, (wide, narrow) in LISTS.items():
		there = exp('Queue') if name == 'queue' else '%s + %s' % (exp('Lyrics'), is_('words', name))
		place = {'queue': 'row', 'timed': 'lrow'}.get(name)
		for id, look in ((wide, SIDE), (narrow, '!' + SIDE)):
			out.append(('%s + %s' % (there, look), 'SetFocus(%d,$INFO[%s],absolute)' % (id, prop(place)) if place else 'SetFocus(%d)' % id))
	return out


def buttons():
	ways = lambda tag: ''.join('<%s condition="%s">%s</%s>' % (tag, when, does, tag) for when, does in into())
	song = '!' + RADIO
	row = ('<control type="grouplist" id="%d">%s<orientation>horizontal</orientation><itemgap>%d</itemgap><usecontrolcoords>true</usecontrolcoords><onup condition="%s">%d</onup><ondown>noop</ondown><onleft>noop</onleft>%s%s</control>' % (
		ROW, box(AT[0], AT[1], 1100, LARGE), GAP, song, LINE, ways('onright'), ''.join((
			round_(SHUFFLE, 'lumen/osd_shuffle.png', SMALL, [('PlayerControl(Random)', None)], song, 'Playlist.IsRandom'),
			round_(PREV, 'lumen/osd_prev.png', SMALL, [('PlayerControl(Previous)', None)], song),
			play(),
			round_(NEXT, 'lumen/osd_next.png', SMALL, [('PlayerControl(Next)', None)], song),
			round_(REPEAT, None, SMALL, [('PlayerControl(Repeat)', None)], song),
			# not next to the one that plays: nobody stops on the way to the next song
			round_(STOP, 'lumen/osd_stop.png', SMALL, [('PlayerControl(Stop)', None)]),
			round_(QUEUE, 'lumen/osd_queue.png', SMALL, shows('queue'), '%s + !%s' % (song, SIDE), exp('Queue')),
			round_(LINES, 'lumen/osd_lyrics.png', SMALL, shows('lyrics'), '%s + %s' % (song, some('words')), exp('Lyrics')),
			round_(LOOK, 'lumen/osd_layout.png', SMALL, [('SetProperty(lumen.np.panel,1,home)', None), *(('SetFocus(%d)' % (PANEL + n), exp(name)) for n, name in enumerate(('Side', 'Mid', 'Disc', 'Photo'), 1))])))))
	x, y = AT
	fewer = lambda less: '%d,0' % (less // 2)
	moves = [goes(REST, 'fade', '100', '0', time=600), *(goes(when, 'slide', '0,0', '%d,%d' % (rx - x, ry - y)) for when, (rx, ry) in ROWS.items()), *(goes('%s + %s' % (look, OPEN), 'slide', '0,0', '-%d,0' % by) for look, by in OPENED.items()),
		goes('%s + !%s + %s' % (MID, RADIO, none('words')), 'slide', '0,0', fewer(SMALL + GAP)), goes('%s + %s' % (MID, RADIO), 'slide', '0,0', fewer(ROW_W - LARGE - 2 * SMALL - 2 * GAP))]
	seek = ('<control type="button" id="%d">%s%s<label /><texturefocus /><texturenofocus /><onleft>Seek(-10)</onleft><onright>Seek(10)</onright><onclick>PlayerControl(Play)</onclick><ondown>%d</ondown><onup>%d</onup>%s</control>' % (
		LINE, box(0, 0, 1, 1), vis(song), ROW, BOTH, leaves()))
	return nested(moves, row, repeats(x, y)) + seek


# --- beside it --------------------------------------------------------------------------------------------------------------


def queue_list(id, x, w, shown):
	pitch, many, top = 88, 10, 170
	tall = pitch - 4
	has = '[Control.HasFocus(%d) | Control.HasFocus(%d)]' % (id, HOLDS)
	# the rows are asked in the window on top: with the menu open they go by what the list wrote (build_dialogs.py had_focus())
	lit = '[%s | %s]' % (had_focus(id, 'lumen.on.np'), some('held'))
	n, at = P % 'n', prop('at')
	now, was = 'String.IsEqual(%s,%s)' % (n, at), 'Integer.IsLess(%s,%s)' % (n, at)
	bar = lambda k, high, time: group('<animation effect="zoom" start="100,35" end="100,100" center="42,60" time="%d" tween="sine" easing="inout" pulse="true" condition="Player.Playing + !%s">Conditional</animation>' % (time, LITE),
		image(27 + 11 * k, 60 - high, 7, high, 'lumen/white.png', WARM))
	picture = (image(12, 12, 60, 60, 'lumen/white.png', 'FF26262B', mask='mask_song.png') + image(12, 12, 60, 60, 'lumen/cover_none.png', mask='mask_song.png', when='String.IsEmpty(%s)' % (P % 'cover')) + '<control type="image">%s<aspectratio scalediffuse="false">scale</aspectratio><texture background="true" diffuse="lumen/mask_song.png">$INFO[%s]</texture></control>' % (box(12, 12, 60, 60), P % 'cover') +
		group(vis(now), image(12, 12, 60, 60, 'lumen/white.png', '99000000', mask='mask_song.png'), *(bar(k, high, time) for k, (high, time) in enumerate(((24, 420), (32, 560), (18, 350))))))
	text = lambda ink, soft, more='': group(more, words(92, 9, w - 262, 38, 'L_SrcL1', '$INFO[ListItem.Label]', ink), words(92, 45, w - 262, 30, 'L_Small', '$INFO[%s]' % (P % 'sub'), soft), words(w - 124, 22, 100, 40, 'L_Meta', '$INFO[%s]' % (P % 'time'), soft, 'right'), image(w - 160, 28, 28, 28, 'lumen/icon_heart_on.png', LIKED_LIT if ink == DARK else LIKED, '!String.IsEmpty(%s)' % (P % 'liked')))
	plain = (group(vis('![%s] + ![%s]' % (now, was)), text('F2FFFFFF', '80FFFFFF')) + group(vis(now), text(WARM, '99F0B9A0')) + group(vis(was), text('80FFFFFF', '4DFFFFFF')))
	held = goes(some('held'), 'slide', '0,0', '26,0')
	# the words get dark as the light comes to them; not as the rows are made anew with the next song, when nothing moves. The light words under them go once they are covered,
	# and are there at once as the focus leaves. Each in its own group: of two such animations in one Kodi only takes back the first
	moved = '[Container(%d).OnNext | Container(%d).OnPrevious]' % (id, id)
	stays = lambda when, time, more='': not_lite(anim('Focus', 'fade', 100, 0, time, when, more), anim('Unfocus', 'fade', 100, 100, 0))
	# at once, and nothing for the way back: its rows are made anew with each step it is carried, and as another becomes the selected one
	selected = group('<animation effect="slide" start="0,0" end="26,0" time="0" condition="%s">Conditional</animation>' % some('held'), group(taken(LINE_FLIES), picture),
		group(vis('![%s] | !%s + %s' % (lit, LITE, none('held'))), stays('![%s]' % moved, 0), group(stays(moved, 1, ' delay="180"'), plain)),
		group(vis('%s + %s' % (lit, none('held'))), not_lite(anim('Focus', 'fade', 0, 100, 180, moved, OUTWARD), anim('Unfocus', 'fade', 100, 0, 180, None, OUTWARD)), text(DARK, 'B3141418')),
		group(vis(some('held')), text(DARK, 'B3141418')))  # the focus is on a button then
	steps = ''.join(goes(' | '.join('Container(%d).Position(%d)' % (id, k) for k in range(n_, many)), 'slide', '0,0', '0,%d' % pitch, time=180) for n_ in range(1, many))
	light = group(vis(has), not_lite('<animation effect="fade" start="0" end="100" time="120" reversible="false">Visible</animation>'), group(held, group(steps, '<control type="image">%s<texture border="14">lumen/card14.png</texture></control>' % box(0, 0, w, tall))), x=x, y=top)
	# Kodi puts the rows of a list that has fewer than its cursor can go through around where that is at rest, the fourth: up to the top
	up = ''.join('<animation effect="slide" end="0,-%d" time="0" condition="Integer.IsGreater(Container(%d).NumItems,0) + !Integer.IsGreater(Container(%d).NumItems,%d)">Conditional</animation>' % (pitch, id, id, n_) for n_ in (2, 4, 6))
	pressed = 'Window(Home).Property(lumen.longpress)'
	keeps = ''.join(anim(kind, 'fade', 100, 100, 0) for kind in ('Focus', 'Unfocus')) + '<onfocus>SetProperty(lumen.on.np,1,home)</onfocus><onunfocus>ClearProperty(lumen.on.np,home)</onunfocus>'
	click = ''.join('<onclick condition="%s">%s</onclick>' % (when, tells('%s.$INFO[Container(%d).ListItem.Property(n)]' % (what, id))) for what, when in (('play', '!!String.IsEmpty(%s)' % pressed), ('menu', '!String.IsEmpty(%s)' % pressed)))
	hides = ''.join(kind('<animation effect="fade" start="100" end="0" time="%d" condition="%s">Conditional</animation>' % (time, none('placed'))) for kind, time in ((not_lite, 200), (lite, 0))) if id == LISTS['queue'][0] else ''
	save = ('<control type="button" id="%d">%s<label>$LOCALIZE[31384]</label><font>L_MenuFocus</font><align>center</align><aligny>center</aligny><textcolor>lumen_text</textcolor><focusedcolor>lumen_focus_text</focusedcolor><textoffsetx>12</textoffsetx>'
		'<texturefocus border="32" colordiffuse="lumen_focus">lumen/pill.png</texturefocus><texturenofocus border="32" colordiffuse="lumen_button">lumen/pill.png</texturenofocus>%s<onclick>%s</onclick><onup>noop</onup><ondown>%d</ondown><onright>noop</onright><onleft>%d</onleft>%s</control>') % (
		SAVE[LISTS['queue'].index(id)], box(x + w - 330, 44, 330, 64), vis(some('queue')), tells('save'), id, BOTH, leaves())
	return fades(shown, save, words(x + 24, 66, w - 48 - 346, 48, 'L_PageTitle', '$LOCALIZE[31340]'), words(x + 24, 116, w - 48, 36, 'L_Meta', '$INFO[%s]' % prop('left'), DIM), group(hides, up, light,
		'<control type="fixedlist" id="%d">%s%s<orientation>vertical</orientation><focusposition>3</focusposition><movement>6</movement>%s<onup>%d</onup><ondown>noop</ondown><onright>noop</onright><onleft>%d</onleft>%s%s<onclick>ClearProperty(lumen.longpress,home)</onclick>%s'
		'<preloaditems>2</preloaditems><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout><content target="music" sortby="playlist">$INFO[%s]</content></control>' % (
			id, box(x, top, w, pitch * many), vis(shown), use('L_Scroll', time='260'), SAVE[LISTS['queue'].index(id)], ROW, leaves(), click, keeps, w, pitch, picture + plain, w, pitch, selected, prop('queue'))), by='80,0')


def lyrics_list(id, kind, x, w, shown):
	font, pitch, many = ('L_PageTitle', 66, 14) if kind == 'timed' and w > 1000 else ('L_Search', 54, 18) if kind == 'timed' else ('L_Search', 50, 19)
	n = P % 'n'
	text = lambda colour, more='': group(more, words(24, 0, w - 48, pitch, font, '$INFO[%s]' % (P % 'line'), colour))
	sung = 'String.IsEqual(%s,%s)' % (n, prop('line'))
	picked = 'Control.HasFocus(%d) + String.IsEqual(%s,Container(%d).ListItem.Property(n))' % (id, n, id)
	if kind == 'timed':
		# not with a pair of Conditional ones: a row that becomes the selected one is made anew, and would flash as those begin at what they come from
		over = lambda when, colour: text(colour, vis(when) + not_lite(anim('Visible', 'fade', 0, 100, 240)))
		row = text('4DFFFFFF') + over('%s + ![%s]' % (sung, picked), 'FFFFFFFF') + over(picked, WARM)
	else:
		row = text('D9FFFFFF')
	click = '<onclick>%s</onclick>' % tells('line.$INFO[Container(%d).ListItem.Property(t)]' % id) if kind == 'timed' else ''
	own = 'wide' if w > 1000 else 'narrow'
	return fades(shown, '<control type="fixedlist" id="%d">%s%s<orientation>vertical</orientation><focusposition>%d</focusposition><movement>0</movement>%s<onup>noop</onup><ondown>noop</ondown><onright>noop</onright><onleft>%d</onleft>%s%s<preloaditems>2</preloaditems>'
		'<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout><content target="music" sortby="playlist">$INFO[%s]</content></control>' % (
			id, box(x, 1080 // 2 - pitch * many // 2, w, pitch * many), vis(shown), 5 if kind == 'timed' else 2, use('L_Scroll', time='400'), ROW, leaves(), click, w, pitch, row, w, pitch, row, prop('lyrics.' + own)), by='80,0')


def beside():
	out = []
	for look, n, (x, w) in ((SIDE, 0, BESIDE), ('!' + SIDE, 1, COLUMN)):
		out.append(queue_list(LISTS['queue'][n], x, w, '%s + %s' % (exp('Queue'), look)))
		out += [lyrics_list(LISTS[kind][n], kind, x, w, '%s + %s + %s' % (exp('Lyrics'), is_('words', kind), look)) for kind in ('timed', 'plain')]
	return ''.join(out)


# --- the looks, and buttons nobody sees ---------------------------------------------------------------------------------------


def invisible(id, *does, when=None):
	return '<control type="button" id="%d">%s<label /><texturefocus /><texturenofocus />%s%s</control>' % (id, box(0, 0, 1, 1), vis(when), ''.join(does))


def panel():
	"""The four looks. The screen is each as the focus comes to it (lumen.np.look); OK keeps one, Back goes to the one that was there."""
	x, y, w, step, side = 1540, 112, 320, 236, 40
	shuts = 'ClearProperty(lumen.np.look,home)', 'ClearProperty(lumen.np.panel,home)', 'SetFocus(%d)' % LOOK
	cards, takes = [], []
	for n, (name, text) in enumerate(LOOKS.items(), 1):
		top, on = y + (n - 1) * step, 'Control.HasFocus(%d)' % (PANEL + n)
		cards.append(image(x, top, w, 180, 'lumen/settings/view_np_%s.png' % name, 'FFFFFFFF', on) + image(x, top, w, 180, 'lumen/settings/view_np_%s.png' % name, 'A6FFFFFF', '!' + on) +
			words(x + 2, top + 184, w, 40, 'L_SrcL2', '$LOCALIZE[%d]' % text, 'FFFFFFFF', when=on) + words(x + 2, top + 184, w, 40, 'L_SrcL2', '$LOCALIZE[%d]' % text, DIM, when='!' + on))
		takes.append('<control type="button" id="%d">%s<visible allowhiddenfocus="true">%s</visible><label /><texturefocus /><texturenofocus /><onfocus>SetProperty(lumen.np.look,%s,home)</onfocus><onup>%s</onup><ondown>%s</ondown><onleft>noop</onleft><onright>noop</onright><onback>%d</onback>%s</control>' % (
			PANEL + n, box(x, top, w, 180), some('panel'), name, PANEL + n - 1 if n > 1 else 'noop', PANEL + n + 1 if n < len(LOOKS) else 'noop', PANEL + 9, ''.join('<onclick>%s</onclick>' % do for do in ('Skin.SetString(lumen_np,%s)' % name, *shuts))))
	steps = ''.join(goes(' | '.join('Control.HasFocus(%d)' % (PANEL + k) for k in range(n, len(LOOKS) + 1)), 'slide', '0,0', '0,%d' % step, time=180) for n in range(2, len(LOOKS) + 1))
	ring = group(steps, image(x - 10, y - 10, w + 20, 200, 'lumen/ring_landscape.png', border=30))
	return fades(some('panel'), image(x - side, 20, w + 2 * side, 1040, 'lumen/card14.png', 'F21C1C21', border=14), words(x, 44, w, 48, 'L_Header', '$LOCALIZE[31345]'), *cards, ring, by='60,0') + ''.join(takes)


def hidden():
	quick = '<animation effect="fade" start="100" end="100" time="0">Focus</animation>'  # Kodi lets a control give the focus away as it gets it only with one
	wakes = ''.join('<%s>%d</%s>' % (way, ALL, way) for way in ('onup', 'ondown', 'onleft', 'onright', 'onback'))
	return (
		invisible(HOLDS, '<onup>%s</onup><ondown>%s</ondown><onleft>noop</onleft><onright>noop</onright><onclick>%s</onclick><onback>%s</onback>' % tuple(map(tells, ('carry.up', 'carry.down', 'drop', 'drop')))),
		invisible(SLEEPS, '<onfocus>SetProperty(lumen.np.rest,1,home)</onfocus><onunfocus>ClearProperty(lumen.np.rest,home)</onunfocus>%s<onclick>SetFocus(%d)</onclick>' % (wakes, ALL)),
		invisible(BACK, quick, '<onfocus>ClearProperty(lumen.np.beside,home)</onfocus><onfocus>SetFocus(%d)</onfocus>' % ROW),
		invisible(PANEL + 9, quick, *('<onfocus>%s</onfocus>' % do for do in ('ClearProperty(lumen.np.look,home)', 'ClearProperty(lumen.np.panel,home)', 'SetFocus(%d)' % LOOK))))


def window():
	clears = ''.join('<onunload condition="%s">ClearProperty(lumen.np.%s,home)</onunload>' % (some(name), name) for name in ('look', 'beside', 'panel', 'rest', 'held', 'from', 'to', 'other', 'way', 'cover', 'placed', 'queue', 'pop'))
	alone = lambda *parts: group(vis('!Window.IsActive(musicosd)'), *parts)
	moves = lambda kind, a, b, y0, y1, out: '<animation type="%s"><effect type="fade" start="%d" end="%d" time="%d" /><effect type="slide" start="0,%d" end="0,%d" time="%d"%s /></animation>' % (kind, a, b, out, y0, y1, TIME if kind == 'WindowOpen' else CLOSES, SMOOTH)
	comes = not_lite(anim('WindowOpen', 'fade', 0, 100, 260), anim('WindowClose', 'fade', 100, 0, 180), anim('WindowOpen', 'slide', '-60,0', '0,0', TIME, None, SMOOTH), anim('WindowClose', 'slide', '0,0', '-60,0', 180, None, SMOOTH))
	paged = not_lite(anim('Conditional', 'fade', 100, 0, 180, PAGED), anim('Conditional', 'fade', 0, 100, 200, PAGE_GOES, ' delay="60"'), anim('Conditional', 'slide', '0,0', '-60,0', 180, PAGED, SMOOTH), anim('Conditional', 'slide', '-60,0', '0,0', 260, PAGE_GOES, SMOOTH + ' delay="60"'))
	said_ = not_lite(moves('WindowOpen', 0, 100, pages.RISE, 0, 260), moves('WindowClose', 100, 0, 0, pages.RISE, pages.LEAVES))
	known = '[%s | %s]' % (some('home'), 'String.StartsWith(%s,a) | String.StartsWith(%s,b)' % ((pages.prop('veil'),) * 2))
	# nothing fades Kodi's visualisation: as the page closes, black comes over it, which is beside the screen until then. Unless it is known what comes back: that comes over it
	black = group(vis('Visualisation.Enabled + !%s + %s' % (known, PHOTO)), not_lite('<animation type="WindowClose"><effect type="slide" start="1920,0" end="1920,0" time="200" /><effect type="fade" start="0" end="100" time="180" /></animation>'),
		image(-1920, 0, 1920, 1080, 'lumen/white.png', 'FF000000'))
	# what was behind the page this was opened from, while one goes over into the other; else it is beside the screen
	under = while_('WindowOpen', TIME + 20, at_home(), '<include>L_RecordsVeil</include>', group(use('L_RecordsCover'), when=some('other')),
		group(vis(is_('from', 'spot')), not_lite(anim('WindowOpen', 'fade', 100, 0, 180)), use('L_RecordsCover')))  # a playlist's own, as one of its songs comes
	over = while_('WindowClose', CLOSES, group(not_lite(anim('WindowClose', 'fade', 0, 100, 200)), at_home(), '<include>L_RecordsVeil</include>', group(use('L_RecordsCover'), when='!%s + Player.HasAudio' % exp('Lands'))), group(use('L_RecordsCover'), when='!Player.HasAudio'),  # the music ended: the page's cover is whole at once, under the one that goes
		group(not_lite('<animation type="WindowClose"><effect type="fade" start="0" end="100" delay="60" time="%d" /><effect type="slide" start="0,-%d" end="0,0" time="%d"%s /></animation>' % (CLOSES - 60, pages.RISE, CLOSES, SMOOTH)), use('L_RecordsWords')), when=known)
	# Kodi's visualisation can't fade: what was there before lies over it and goes
	over_it = while_('WindowOpen', TIME, group(not_lite(anim('WindowOpen', 'fade', 100, 0, TIME)), at_home(), '<include>L_RecordsVeil</include>', group(use('L_RecordsCover'), when=some('other'))), when='Visualisation.Enabled + %s + %s' % (PHOTO, known))
	landed = ''.join('<onunload condition="%s">SetProperty(lumen.np.%s,home)</onunload>' % (lands(name), what) for name, whats in (('line', ('place,$INFO[Window(Home).Property(lumen.np.returns)]', 'landed,line', 'keeps,$INFO[MusicPlayer.Cover]')), ('pill', ('landed,pill', 'keeps,$INFO[MusicPlayer.Cover]'))) for what in whats) + (
		'<onunload>SetProperty(lumen.np.opens,1,home)</onunload><onunload condition="%s">SetProperty(lumen.mus.words,1,home)</onunload>' % pages.some('veil'))
	stays = not_lite(anim('WindowOpen', 'fade', 0, 100, TIME), anim('WindowClose', 'fade', 100, 0, 200, '!' + known))
	return ('<window><defaultcontrol always="true">%d</defaultcontrol><onload>%s</onload><onload>ClearProperty(lumen.mus.over,home)</onload><onload condition="%s">ClearProperty(lumen.np.leaves,home)</onload>%s<controls>' % (PLAY, tells('open'), some('leaves'), landed + clears) +
		under + group(stays, behind()) + over_it + black + over + alone(group(comes, group(paged, record())), becomes_label(), cover(), group(said_, group(under_page(), said(), '<control type="group" id="%d">%s</control>' % (ALL, buttons() + acts() + beside())), panel())) + ''.join(hidden()) + '</controls></window>')


# --- on Home ----------------------------------------------------------------------------------------------------------------

MINI, MINI_IDS, MINI_LINE, MINI_LOST = 1186, dict(zip((SHUFFLE, PREV, PLAY, NEXT, REPEAT, STOP, LIKE), range(1861, 1868))), 1868, 1869


def mini():
	"""Custom_1186: the controls of the music, under what plays in Home's top bar, on a long press of that (build_pages.py card_key(), card_does()): they come down out of it. The
	light goes with the focus: over the white pill, which keeps Home's, one lies as it is without. Up from the line, or Back, and they are gone. Stop closes it first: Home gets the
	focus back on something that is about to go, so it is put on the tab of its page then, as it is when the music ends by itself.
	The heart is there unless the settings say no: Kodi asks for that as the window opens."""
	import build_music
	import build_records as records
	# on the pages of the music, where what plays is at the top right: the pill's copy goes there, and what is under it as far as the edge lets it
	paged = 'Window.IsActive(%d)' % records.WINDOW
	there = lambda by: '<animation effect="slide" start="0,0" end="%d,0" time="0" condition="%s">Conditional</animation>' % (by, paged)
	song, closes = '!' + RADIO, 'Dialog.Close(%d)' % MINI
	ours = lambda text: re.sub(r'<onback condition=.*?</onback>', '', re.sub(r'\b(%s)\b' % '|'.join(map(str, (*MINI_IDS, LINE))), lambda m: str({**MINI_IDS, LINE: MINI_LINE}[int(m[0])]), text))
	quick = '<animation effect="fade" start="100" end="100" time="0">Focus</animation>'
	lost = invisible(MINI_LOST, quick, '<onfocus condition="%s">SetFocus(%d)</onfocus><onfocus condition="!%s">%s</onfocus>' % (home.PLAYS, MINI_IDS[PLAY], home.PLAYS, closes))
	ends, tabs = '[!String.IsEmpty(Window(Home).Property(lumen.mini.stop)) | !%s] + !%s' % (home.PLAYS, paged), {'search': 9001, 'tv': 9003, 'library': 9004, 'surprise': 9005, 'music': 9007}
	gone = lambda do, when: '<onunload condition="%s">%s</onunload>' % (when, do)
	leaves_ = ''.join(gone('SetFocus(%d)' % tab, '%s + %s' % (ends, home.PAGE % page)) for page, tab in tabs.items()) + ''.join(gone('SetFocus(%d)' % id, '%s + %s' % (ends.replace('!' + paged, paged), when)) for side in records.SIDES for when, id in records.ways_in(side)) + gone('SetFocus(9002)', ' + '.join([ends] + ['!' + home.PAGE % page for page in tabs])) + gone(
		'PlayerControl(Stop)', '!String.IsEmpty(Window(Home).Property(lumen.mini.stop))') + '<onunload>ClearProperty(lumen.mini.stop,home)</onunload><onunload>ClearProperty(lumen.np.pop,home)</onunload>'
	falls = not_lite('<animation type="WindowOpen"><effect type="fade" start="0" end="100" time="180" /><effect type="slide" start="0,-20" end="0,0" time="220"%s /></animation>' % SMOOTH,
		'<animation type="WindowClose"><effect type="fade" start="100" end="0" time="140" /><effect type="slide" start="0,0" end="0,-12" time="140" /></animation>')
	over = not_lite(anim('WindowOpen', 'fade', 0, 100, 180), anim('WindowClose', 'fade', 100, 0, 140))
	def panel_(with_heart):
		row_w, edge = (5 + with_heart) * SMALL + LARGE + (5 + with_heart) * GAP, 28
		w, h = row_w + 2 * edge, 206
		x, y = home.PLAYING_X + home.PLAYING_W // 2 - w // 2, 116
		rx, ry = x + edge, y + 98
		made = ours(''.join((
			heart(LIKE) if with_heart else '',
			round_(SHUFFLE, 'lumen/osd_shuffle.png', SMALL, [('PlayerControl(Random)', None)], song, 'Playlist.IsRandom'),
			round_(PREV, 'lumen/osd_prev.png', SMALL, [('PlayerControl(Previous)', None)], song),
			play(),
			round_(NEXT, 'lumen/osd_next.png', SMALL, [('PlayerControl(Next)', None)], song),
			round_(REPEAT, None, SMALL, [('PlayerControl(Repeat)', None)], song),
			round_(STOP, 'lumen/osd_stop.png', SMALL, [('SetProperty(lumen.mini.stop,1,home)', None), (closes, None)]))))
		row = '<control type="grouplist" id="1860">%s<orientation>horizontal</orientation><align>center</align><itemgap>%d</itemgap><usecontrolcoords>true</usecontrolcoords><onup condition="%s">%d</onup><onup condition="%s">%s</onup><ondown>noop</ondown><onleft>noop</onleft><onright>noop</onright>%s</control>' % (
			box(rx, ry, row_w, LARGE), GAP, song, MINI_LINE, RADIO, closes, made)
		seek = '<control type="button" id="%d">%s%s<label /><texturefocus /><texturenofocus /><onleft>Seek(-10)</onleft><onright>Seek(10)</onright><onclick>PlayerControl(Play)</onclick><ondown>1860</ondown><onup>%s</onup></control>' % (MINI_LINE, box(0, 0, 1, 1), vis(song), closes)
		said_ = words(rx, y + 30, row_w, 40, 'L_Header', '$VAR[L_NpTitle]', align='center', when=RADIO)
		return group(there(1880 - x - w), falls, image(x, y, w, h, 'lumen/panel.png', 'lumen_panel', border=32), said_, ours(line(rx, y + 26, row_w)), group(vis(home.PLAYS), row, seek,
			ours(repeats(rx + with_heart * (SMALL + GAP), ry) + (hearts(rx, ry + (LARGE - SMALL) // 2, LIKE) if with_heart else ''))))
	return '<window type="dialog" id="%d"><defaultcontrol always="true">%d</defaultcontrol>%s<controls>' % (MINI, MINI_LOST, leaves_) + group(over, there(records.PILL_X - home.PLAYING_X), build_music.pill(True)) + ''.join('<include content="L_NotLite" condition="%s">%s</include>' % (when, panel_(heart_)) for heart_, when in ((True, '!Skin.HasSetting(lumen_no_mini_heart)'), (False, 'Skin.HasSetting(lumen_no_mini_heart)'))) + lost + '</controls></window>'


def write(name, about, text):
	with open(os.path.join(XML, name), 'w', encoding='utf-8') as f:
		f.write('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Generated by tools/build_now_playing.py: %s -->\n%s\n' % (about, pretty(text)))


if __name__ == '__main__':
	write('Includes_LumenNowPlaying.xml', 'what the screen of the music that plays asks, and its texts', '<includes>%s%s</includes>' % (expressions(), variables()))
	write('MusicVisualisation.xml', 'the music that plays, over the whole screen', window())
	write('Custom_1186_LumenMiniPlayer.xml', "the controls of the music, under what plays in Home's top bar", mini())
	print('ok')
