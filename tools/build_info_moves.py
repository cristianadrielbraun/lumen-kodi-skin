"""Generates skin.lumen/xml/Includes_LumenTrip.xml: from a card on Home, or in the full list behind See all, to its film's or show's page and back, and
from Home to that list and back, each as one movement. And Includes_LumenTripTabs.xml and Includes_LumenTripColumns.xml, the same from the posters of
Home's Library tab in those two views (walls()). From its views with lines, and from the Overview, a page opens without a card (STYLED).

On a screen wider than 16:9 the rows hold more cards (fit_screens.py): the same three files once more, Includes_LumenTrip*Wide.xml, for as many as the
widest one shows, and for the third row of the Library's walls that a taller one has. This script runs itself again with --wide for them.

The rows of Movies and TV Shows with another look (build_row_styles.py) have files of their own, Includes_LumenTripStyles.xml and one for each look, which Kodi
only reads while a row has it (styled()).

Run: python3 tools/build_info_moves.py (after a change to Home's rows, its top bar, the Library tab or a card's look)

The card goes up with its ring and fades, a little larger, and all that was around it goes with it; the page's buttons and rows follow from below, the picture
grows into the page's, the title slides to its place there, and then Play lights up in its own place (MOVES, UP, LIT); and all of it back again. Kodi would wait for a page that closes with an
animation, so none does: each page draws for a moment what was on the other one. What Home had on the screen it leaves in properties as it closes
(lumen.trip.*, home_leaves()); the pages' own texts are properties anyway. Not in Lite.

The card is on one of three stages: Home's rows, the full list (Custom_1153), which has one row in the same place, and Home's Surprise page, where the
title is lower, the row is lower still, and Open does what a card does. Between Home and the list the row moves on: the card that was chosen goes to
the first place, and back from there. The same between those pages: people, the films and shows they are known for, a film's rows and their full lists.

An episode's page is a dialog: its show's page stays under it, so that one is drawn for a moment more as the dialog opens, and again as it closes;
its parts move with UNDER, whether the dialog is there (over_show()). The same with Home, from the menu of a card in Continue Watching (over_home()). From
there its button Go to show passes on to the show's page (to_show()): Home, between the two, isn't seen.
"""
import copy
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

import build_home as home
import build_library_tab as library
import build_media as media
import build_row_styles as styles
import fit_screens
from build_dialogs import AHEAD, E, LEAVE, LITE, ONLY_BUILT, OUT as XML, anim, control, box, effect, image, include, label, use, use_if, vis, write
from build_pages import OUT, settled
from whole_pixels import step_all
import build_pages

OPENS = 'lumen.info.opens'  # as build_pages.py's OPENS: holds only while the page opens
OPENING = '!String.IsEmpty(Window(Home).Property(%s))' % OPENS
MOVIE, SHOW, LIST, PERSON, EPISODE = 1154, 1150, 1153, 1157, 1155
TURN = 1149  # an empty window: a film opened from the rows of a film's page has the same page, which closes for this one and opens again in the same frame
MORE = 1191, 1193, 1195  # the rows under a film's cast
LIST_ROW, KNOWN, CAST, EP_CAST = 1170, 1171, 1181, 1192  # the rows of the list, of a person's page, and the cast on a film's and an episode's
OTHER = '$EXP[L_ListOther]'  # Includes_Lumen.xml: its cards are still those of the list before
ON_LIBRARY = home.PAGE % 'library'
PAGES = '[%s]' % ' | '.join(home.PAGE % name for name in ('movies', 'tv', 'search'))  # with rows; the Surprise page has its own places
KEPT = 'lumen.trip.'
kept = lambda name: 'Window(Home).Property(%s%s)' % (KEPT, name)
FROM_HOME, BACK, FROM_MOVIE, FROM_SHOW = ('$EXP[L_Trip%s]' % name for name in ('Out', 'Back', 'Film', 'Show'))  # expressions():
COMES, UNROLLS, ROLLS = ('$EXP[L_Trip%s]' % name for name in ('Comes', 'Unrolls', 'Rolls'))
FROM_WALL, ON_WALL, WALL_LEAVES = ('$EXP[L_Trip%s]' % name for name in ('Wall', 'OnWall', 'WallLeaves'))
FROM_PERSON, OPENED, TO_PERSON, TO_CAST = ('$EXP[L_Trip%s]' % name for name in ('Titled', 'Opened', 'Person', 'Cast'))
FROM_THEM, RETURNS, FILM_OFF, SHOW_OFF, EP_AGAIN, EP_TO_CAST = ('$EXP[L_Trip%s]' % name for name in ('Again', 'Returns', 'FilmOff', 'ShowOff', 'EpAgain', 'EpCast'))
FROM_FILM, TO_ROW = ('$EXP[L_Trip%s]' % name for name in ('More', 'Less'))
EP_IN, ON_EPISODE = '$EXP[L_TripEpIn]', '$EXP[L_OnEpisode]'
EP_HOME, EP_TILE, EP_OPENED, TO_SHOW = ('$EXP[L_Trip%s]' % name for name in ('EpHome', 'EpTile', 'EpOpened', 'ToShow'))
OWN_STILL, EP_GROWS, ITS_CARD = ('$EXP[L_Trip%s]' % name for name in ('OwnStill', 'EpGrows', 'ItsCard'))
ELSE, CLOSING, FROM_SOMEONE = ('$EXP[L_Trip%s]' % name for name in ('Else', 'Closing', 'Someone'))
FOLDS, IN_PLACE = ('$EXP[L_Trip%s]' % name for name in ('Folds', 'InPlace'))
# More like this of a card (like_parts()). ASKS: the list that lumen.list.* says is one; LIKE: and it is on the screen; MOVED: its row is at its second place. Of the list that was left: LIKED, HAD_MOVED,
# and HAD_LIGHT: the light was on the card that stays. UNLIKES: on the list, back from another one's
# ON_IT: that light is on it now; STEPS: it goes on to the first of the list; STOOD: what stands for the cards of the list that comes back is still there
ASKS, LIKE, MOVED, ON_IT, STEPS, STOOD, LIKED, UNLIKES = ('$EXP[L_%s]' % name for name in ('LikeAsked', 'Like', 'LikeMoved', 'LikeLit', 'LikeSteps', 'LikeStood', 'TripLiked', 'TripUnlikes'))
EP_OPENS = 'lumen.trip.ep'  # as OPENS, for the episode's page: a dialog, which opens after the window under it
LEFT = '[%s] + %s' % (' | '.join('Window.Previous(%d)' % w for w in (MOVIE, SHOW, LIST, PERSON)), OPENING)
WAITS = 'Window(Home).Property(lumen.nav.focus)'  # Back through Lumen's own history (lumen/nav.py): the row that gets the focus
WAITS_AT = 'Window(Home).Property(lumen.nav.pos)'  # that card's place in the row
WAY = lambda name: 'String.IsEqual(%s,%s)' % (kept('way'), name)  # cast, episode: from a cast card on a film's or an episode's page to
# the person; title: from a person's page to a title; back; more: from a film's rows to another film, less: and back; all: from them to the full list, row: and back; home: from a person's page straight to Home
SAME = 'String.IsEqual(%s.ListItem.Property(tmdb_id),Window(Home).Property(lumen.%s.id))'
CHOSEN = 'String.IsEqual(Window(Home).Property(lumen.%s.id),%s.ListItem.Property(tmdb_id))'  # the same for onunload: Kodi works a condition out once in a
# frame, and what it said before the click that sets the title still holds as the page closes: this one isn't asked before
ON_THEM = 'String.IsEqual(Container(%d).ListItem.Property(person),Window(Home).Property(lumen.person.id))' % CAST + ' + ' + SAME % ('Container(%d)' % CAST, 'movie')
EP_ON_THEM = ' + '.join('String.IsEqual(Container(%d).ListItem.Property(%s),Window(Home).Property(lumen.%s))' % (EP_CAST, a, b) for a, b in (('person', 'person.id'), ('tmdb_id', 'show.id'), ('season', 'ep.season'), ('episode', 'ep.number')))
FROM_OVER, TO_OVER, ON_OVER = ('$EXP[L_Trip%s]' % name for name in ('Over', 'OverBack', 'OnOver'))  # the Overview's tile Continue (over_to_page()): on a page, from it; on Home, back to it; the focus is on it
FROM_FILES, FILES_BACK, EP_FILES, OVER_FILES, PLAIN = ('$EXP[L_Trip%s]' % name for name in ('Files', 'FilesBack', 'EpFiles', 'OverFiles', 'Plain'))  # Kodi's own list of videos (files_left()): on a page, from it; on the
# list, back from one; on a page that is a dialog, over it; on the list, one of these is over it; PLAIN: the one for what isn't a film or a show (build_about.py)
STYLED = 'styled'  # as stage: a row of Home with another look (styled())
HAS_STYLES = styles.STYLED  # for what is in the file of those looks
BARE_OUT, ON_BARE = '$EXP[L_TripBareOut]', '$EXP[L_TripOnBare]'  # a billboard or fact cards, which take the place of the title and the picture at the top: on a page, it came from one; on Home, the focus is on one
FROM_TITLED = '%s + !%s' % (FROM_HOME, BARE_OUT)
ROWS, FULL, SURPRISE, KNOWN_FOR, MORE_ROWS, WALLED, TILED, OF_FILES = 'rows', 'list', 'surprise', 'person', 'film', 'wall', 'tile', 'files'  # the stage the card was on
ON_LIST = 'Window.IsActive(%d)' % LIST
ON_PERSON = 'Window.IsActive(%d)' % PERSON
ON_SURPRISE = '!%s + !%s + %s' % (ON_LIST, ON_PERSON, home.PAGE % 'surprise')
PICKS = {media: 'Container(%d)' % of for media, of in home.SURPRISE.items()}
of_picks = lambda said: '[%s]' % ' | '.join('%s + %s' % (on, said(PICKS[media])) for media, on in home.ON_PICKS.items())  # a condition about the list of the tab that is chosen there
FLIGHT = 360  # the light's
LIFTS = dict(tween='sine', easing='inout')  # it lifts off from one and settles on the other
GOING, COMING = 420, 470  # how long the info page draws what was on Home, and Home its cards one by one before the row takes over
GONE = 210  # by then the cards of the row that was left have faded out, also the chosen one
GROWS = 400  # the picture
# From a card to its page, as the user tuned it on 2026-12-30: nothing flies. What was there goes up with its ring and fades, what comes follows it from below, all
# by the same way, the picture and the title carry over, and Play lights up in its place. Back is the same downwards.
MOVES, UP = 400, 120  # how long, and how far
BIG = '105'  # as large as the card gets, in %
SHRUNK = 250  # by then a picture that shrinks into its card is no longer in the way of what comes around it
LIT, FILLS = 260, 220  # the button's light starts, and how long it takes (build_button_lights.py)
AN_EPISODE = 'String.IsEqual(%s,episode)' % kept('kind')  # of Continue Watching
SCREEN_W, SCREEN_H = 1920, 1080
# Continue Watching opens a show's page on that episode (Includes_Lumen.xml L_RowClick): there its card isn't left behind, it goes to the episode's place in the
# row as it is, and is that card from then on; and back. TO_EP: on the page, as it opens so; GOES_TO_EP: it did; OF_EP: on Home, the row's card is that of the
# episode that the page was left on; FLIES: and the light was on it. Only from wide cards, which are the page's own.
TO_EP, OF_EP, FLIES = ('$EXP[L_Trip%s]' % name for name in ('ToEp', 'OfEp', 'Flies'))
GOES_TO_EP = '!String.IsEmpty(%s)' % kept('to')
CARDS = home.ROWS_TOP + 40  # where the list of the row with the focus is
KNOWN_TOP = 640  # where the list of a person's page is
MORE_TOP, MORE_PITCH = 180, 480  # where the film's page brings that row with the focus, and from one to the next (L_MvScroll)
SCROLLED = '!String.IsEmpty(%s)' % kept('scrolled')  # a film's page was left in those rows
PHOTO = 40, 80, 280, 420  # the person's, on their page


AIRED, LOWERS = '$EXP[L_ShowAired]', 38  # a show with a line about its next episode: its plot is that much lower
HAS_STILL = '!String.IsEmpty(Window(Home).Property(lumen.ep.still))'
CARD_STILL = kept('still')  # the card's own, as the page gets a larger one a moment after it opens
HAD_STILL = '!String.IsEmpty(%s)' % CARD_STILL
EPISODES = 1201  # Continue Watching's row on TV Shows, whose cards show the episodes' own pictures in most looks
SHOWS_STILL = '![%s]' % ' | '.join(styles.has(EPISODES, name) for name in ('poster', 'facts', 'double', 'num'))
VIDEOS = 'videos'  # Kodi's window of them (build_media.py my_video_nav())
ON_FILES = 'Window.IsActive(%s)' % VIDEOS
UNDER = 'Window.IsActive(%d)' % EPISODE  # an episode's page is a dialog: a show's page stays under it, on the screen for 300 ms more (L_Covered), and
UNCOVERED = '!' + UNDER  # is there again as it closes
UNCOVERED_LOGO = '![%s + $EXP[L_TripLogo]]' % UNDER  # the same for a title with a logo. Not UNCOVERED + L_TripLogo: that becomes true at each change of page or row that brings a logo, and the title moved again


def from_there(where, *effects):
	"""build_pages.py's; on a show's page, under an episode's, the effects themselves, each time that where starts to hold."""
	if UNDER not in where:
		return build_pages.from_there(where, *effects)
	return anim('Conditional', *effects, condition=where, reversible='false')


def covered(goes_, comes, when='', stays=False):
	"""What a part of a show's page, or of Home, does as an episode's opens over it, and as it closes. stays: it is on the screen without them too, so its way
	back is ![UNDER + when], as UNCOVERED_LOGO: UNCOVERED + when starts with every step on Home that makes when true (0.45.0: the posters of a row went and came back)."""
	return [from_there(UNDER + when, *goes_), from_there('![%s%s]' % (UNDER, when) if stays else UNCOVERED + when, *comes)]


def landing(time, *controls):
	"""What such a page draws itself meanwhile. It is there under the episode's too, for what is in it to notice that this closes: hidden() until then."""
	return control('group', vis(UNDER), anim('Hidden', effect('fade', '100', '100', str(time))), *controls)


def hidden():
	return from_there(UNDER, effect('fade', '0', '0', '1'))


def rows_of(look):
	"""Home's rows of these cards."""
	return [r for r in [r for p in home.pages() for r in p['rows']] if r['include'] == ('L_LandscapeRow' if look is WIDE else 'L_PosterRow')]


def on_look(look):
	"""The focus is on such cards. A row of Movies or TV Shows can have another look (build_row_styles.py): of those this draws posters and wide cards only."""
	return ' | '.join(['$EXP[%s]' % ('L_OnWideRow' if look is WIDE else 'L_OnPosterRow')] + [home.on_rows([r]) for r in rows_of(look) if 'n' not in r])


def leaves(what='Leaves'):
	return '$EXP[L_Trip%s]' % what


def stage(name):
	return 'String.IsEqual(%s,%s)' % (kept('stage'), name)


def same(which, leaving=False):
	"""The card with the focus is of the title whose page it was, or as Home closes will be; on the Surprise page the pick, wherever the focus is."""
	is_it = lambda of: CHOSEN % (which, of) if leaving else SAME % (of, which)
	return '[[%s + !%s | %s | %s] + [!%s | $EXP[L_PersonCards]] + %s | %s + %s]' % (ON_LIST, OTHER, PAGES, ON_WALL, ON_PERSON, is_it('Container'), ON_SURPRISE, of_picks(is_it))


def loads_at(p):
	"""Where Kodi puts the cursor in a row of posters just loaded (lumen/nav.py): in the p-th place."""
	return ('Integer.IsGreaterOrEqual(%s,%d)' if p == POSTERS.stops - 1 else 'Integer.IsEqual(%s,%d)') % (WAITS_AT, p)


def expressions():
	"""FROM_HOME: on a page, from Home or the list; FROM_WALL: from a wall of Home's Library tab. On these, back from a page: only if the focus is still on that title's card. leaves(): Home closes for a
	page or the list, with the focus on a row of these cards. ELSE: on Home, from the page of someone or of another title than that card's, by the button Home; CLOSING: that or BACK; FROM_SOMEONE and
	Page.home: from which. UNROLLS: on the list, from Home; ROLLS: on Home, from the list. TO_PERSON: on a person's
	page, from a cast card; RETURNS: on it, back from a title's page (FILM_OFF, SHOW_OFF: which), also when its row has to be loaded again; FROM_THEM: back from it, and
	TO_CAST: when the row still stands on their card (it gets the focus a moment later); EP_AGAIN, EP_TO_CAST: the same on an episode's page. FROM_PERSON: on a
	page, from a person's; FROM_FILM: on a film's, from the rows of another film's; TO_ROW: on that one, back; OPENED: from any of these cards. UNROLLS is
	also from a film's rows (stage MORE_ROWS); ON_EPISODE (Includes_Lumen.xml): on a show's page, the focus is on its
	episodes, or will be a moment later (Timers.xml), as an episode's page that a person's led back to closes; EP_IN, EP_HOME: on an episode's page, from its
	card on the show's page or on Home, OWN_STILL: that card showed the episode's own picture, EP_GROWS: both, ITS_CARD: on Home, the card with the focus is of the episode whose page it was, and shows its picture as that page did, EP_TILE: from the Overview's tile Continue, EP_OPENED: any of them; TO_SHOW: on the show's page, from the episode's over Home; FOLDS: on that film's page, back, IN_PLACE: when the row still has its cards, L_TripPlace0..: its card's place on the screen."""
	back = lambda window, which: '[Window.Previous(%d) + %s + !%s + !%s + %s]' % (window, OPENING, WAY('cast'), WAY('all'), same(which))
	film, show = back(MOVIE, 'movie'), back(SHOW, 'show')
	rolls = '[Window.Previous(%d) + %s + !%s + [$EXP[L_OnRow] | %s]]' % (LIST, OPENING, ON_LIST, ON_WALL)
	there = '[%s]' % ' | '.join('Window.Next(%d)' % w for w in (MOVIE, SHOW, LIST))
	elsewhere = '[[%s] + %s + String.IsEmpty(Window(Home).Property(%s)) + Window.IsActive(home) + !%s + !%s + !%s]' % (' | '.join('Window.Previous(%d)' % w for w in (MOVIE, SHOW, PERSON)), OPENING, EP_OPENS, FROM_MOVIE, FROM_SHOW, TO_OVER)
	ids = ' | '.join('Control.HasFocus(%d)' % id for wall in WALLS for id in wall.ids)
	walls = '[Window.IsActive(home) + %s + [%s]]' % (ON_LIBRARY, ids)
	of_tile = 'String.IsEqual(Container(%d).ListItem.Property(tmdb_id),Window(Home).Property(lumen.%%s.id))' % library.TOP_ONE
	to_tile = '[%s + String.IsEmpty(Window(Home).Property(%s)) + %s + [%s]]' % (OPENING, EP_OPENS, ON_OVER, ' | '.join('Window.Previous(%d) + %s' % (w, of_tile % what) for w, what in ((MOVIE, 'movie'), (SHOW, 'show'))))
	wide = on_look(WIDE)
	return [E('expression', what, name='L_Trip' + name) for name, what in (
		('BareOut', 'false'), ('OnBare', 'false'),   # styled() has others, read before these
		('Out', '[[Window.Previous(home) + !%s + !%s + !%s | Window.Previous(%d) + !%s] + %s]' % (stage(WALLED), stage(TILED), WAY('toshow'), LIST, WAY('row'), OPENING)), ('ToShow', '[Window.Previous(home) + %s + %s]' % (OPENING, WAY('toshow'))), ('Wall', '[Window.Previous(home) + %s + %s]' % (stage(WALLED), OPENING)), ('OnWall', walls), ('WallLeaves', '%s + %s' % (there, ON_WALL)), ('Titled', '[Window.Previous(%d) + %s + %s]' % (PERSON, OPENING, WAY('title'))),
		*((name, '[Window.Previous(%d) + %s + %s]' % (TURN, OPENING, WAY(way))) for name, way in (('More', 'more'), ('Less', 'less'))),
		('Over', '[Window.Previous(home) + %s + !%s + %s]' % (stage(TILED), WAY('toshow'), OPENING)), ('OnOver', '[Window.IsActive(home) + %s + Control.HasFocus(%d)]' % (ON_LIBRARY, library.TOP_ONE)), ('OverBack', to_tile),
		('Opened', '[%s | %s | %s | %s | %s | %s]' % (FROM_HOME, FROM_OVER, FROM_WALL, FROM_PERSON, FROM_FILM, FROM_FILES)), *files_expressions(), ('Person', '[%s + [Window.Previous(%d) + %s | %s]]' % (OPENING, MOVIE, WAY('cast'), WAY('episode'))),
		('Again', '[Window.Previous(%d) + %s + %s]' % (PERSON, OPENING, WAY('back'))), ('Cast', '[%s + %s]' % (FROM_THEM, ON_THEM)),
		('EpAgain', '[!String.IsEmpty(Window(Home).Property(%s)) + %s]' % (EP_OPENS, WAY('back'))), ('EpCast', '[%s + %s]' % (EP_AGAIN, EP_ON_THEM)), *((name, '[!String.IsEmpty(Window(Home).Property(%s)) + %s]' % (EP_OPENS, WAY(way))) for name, way in (('EpIn', 'in'), ('EpHome', 'menu'), ('EpTile', 'tile'), ('EpFiles', 'files'))), ('EpOpened', '[%s | %s | %s | %s]' % (EP_IN, EP_HOME, EP_TILE, EP_FILES)),
		('OwnStill', '[%s + %s]' % (HAD_STILL, SHOWS_STILL)), ('EpGrows', '[%s + %s]' % (EP_HOME, OWN_STILL)),
		('ItsCard', '[Control.HasFocus({0}) + Container({0}).ListItem.Property(still) + {1} + {2} + {3}]'.format(EPISODES, HAS_STILL, SHOWS_STILL, ' + '.join('String.IsEqual(Container(%d).ListItem.Property(%s),Window(Home).Property(%s))' % (EPISODES, a, b) for a, b in (('episode', 'lumen.ep.number'), ('season', 'lumen.ep.season'), ('tmdb_id', 'lumen.show.id'))))),
		*((name, '[Window.Previous(%d) + %s + !%s + !%s]' % (window, OPENING, WAY('cast'), WAY('episode'))) for name, window in (('FilmOff', MOVIE), ('ShowOff', SHOW))), ('Returns', '[%s | %s]' % (FILM_OFF, SHOW_OFF)),
		('Film', film), ('Show', show), ('Back', '[%s | %s]' % (film, show)), ('Else', elsewhere), ('Closing', '[%s | %s]' % (BACK, ELSE)),
		*((name, '[%s%s + Window.Previous(%d)]' % (same_title, '[%s | %s]' % (ELSE, TO_OVER) if same_title else ELSE, window)) for name, same_title, window in (('FilmHome', FROM_MOVIE + ' | ', MOVIE), ('ShowHome', FROM_SHOW + ' | ', SHOW), ('Someone', '', PERSON))),
		('Rolls', rolls), ('Unrolls', '[[Window.Previous(home) | Window.Previous(%d) + %s | Window.Previous(%d) + %s] + %s + %s]' % (MOVIE, WAY('all'), TURN, WAY('like'), OPENING, ON_LIST)),
		('Unlikes', '[Window.Previous(%d) + %s + %s + %s]' % (TURN, WAY('unlike'), OPENING, ON_LIST)), ('Liked', '[%s + !String.IsEmpty(%s)]' % (stage(FULL), kept('ref'))),
		('Folds', '[Window.Previous(%d) + %s + %s]' % (LIST, OPENING, WAY('row'))), ('InPlace', '[%s + [%s]]' % (FOLDS, ' | '.join('$EXP[L_MvAt%d] + $EXP[L_MvRow%d]' % (n, n) for n in (1, 2, 3)))),
		*(('Place%d' % p, '[%s + [%s] | !%s + %s]' % (IN_PLACE, ' | '.join('$EXP[L_MvAt%d] + Container(%d).Position(%d)' % (n + 1, id, p) for n, id in enumerate(MORE)), IN_PLACE, loads_at(p))) for p in range(POSTERS.stops)), ('Comes', '[%s | %s | %s | %s | %s]' % (film, show, ELSE, TO_OVER, rolls)),
		('ToEp', '[%s + Window.IsActive(%d) + %s]' % (FROM_HOME, SHOW, GOES_TO_EP)), ('OfEp', '[%s + String.IsEqual(Container.ListItem.Property(dbtype),episode) + String.IsEqual(Container.ListItem.Property(season),%s) + String.IsEqual(Container.ListItem.Property(episode),%s)]' % (on_look(WIDE), kept('es'), kept('en'))), ('Flies', '[%s + [%s]]' % (OF_EP, ' | '.join(had('e%d' % c) for c in range(WIDE.stops)))),
		('Logo', '[Container.ListItem.Property(clearlogo) | %s + %s]' % (ON_SURPRISE, of_picks('{}.ListItem.Property(clearlogo)'.format))),
		('OnWide', '[%s | %s]' % (wide, ' | '.join('Control.HasFocus(%d)' % of for of in home.SURPRISE.values()))), ('Leaves', there), ('Picks', '%s + %s' % (there, home.PAGE % 'surprise')), *((look.name.title(), '%s + [%s]' % (there, on_look(look))) for look in LOOKS))]


class Look:
	"""Home's two kinds of cards: from one to the next, how many are on the screen, in how many of those places the focus can be."""

	def __init__(self, name, pitch, height, places, stops, picture, zoom, centre, ring, shadow, mask):
		self.name, self.pitch, self.height, self.places, self.stops, self.picture = name, pitch, height, places, stops, picture
		self.zoom, self.centre, self.ring, self.shadow, self.mask = zoom, centre, ring, shadow, mask
		w, h = picture
		grown = lambda at, c: c + (at - c) * zoom / 100
		self.lit = grown(20, centre[0]), grown(20, centre[1]), w * zoom / 100, h * zoom / 100  # the picture of the one with the focus


WIDER = '--wide' in sys.argv  # the files for screens wider than 16:9, up to 32:9: 960 more to the right of the 1920
POSTERS = Look('poster', 248, 370, *((12, 11) if WIDER else (8, 7)), (220, 330), 105, (130, 100), ('ring_poster.png', 240, 350), ('shadow_poster.png', 300, 410), 'mask_poster.png')
WIDE = Look('wide', 428, 310, *((7, 6) if WIDER else (5, 4)), (400, 225), 104, (220, 132), ('ring_landscape.png', 420, 245), ('shadow_landscape.png', 480, 305), 'mask_landscape.png')
LOOKS = POSTERS, WIDE
LAST_PLACES = {}  # {the last whole wide card of a row, counted from 0: the screens where it is that one}
for w, h in fit_screens.SHAPES if WIDER else [(1920, 1080)]:
	LAST_PLACES.setdefault((1900 + (w - 1920) // 2) // WIDE.pitch - 1, []).append('String.IsEqual(Skin.AspectRatio,%d:%d)' % (w, h))
LAST_PLACES = {e: ' | '.join(LAST_PLACES[e]) for e in LAST_PLACES}


class Wall:
	"""The posters of Home's Library tab, in the look that has tabs and in the one with a list of sections: when it is chosen, the lists, where the first of them
	is, how many are in a row and from one to the next. Two rows and the top of a third; the focus is in the first two. A card is as POSTERS', but not dimmed."""
	high, rows, stops = 372, *((4, 3) if '--wide' in sys.argv else (3, 2))  # a taller screen shows one more

	def __init__(self, name, when, ids, x, y, across, pitch, facts):
		self.name, self.when, self.ids, self.x, self.y, self.across, self.pitch, self.facts = name, when, ids, x, y, across, pitch, facts
		self.places = [(x + pitch * c, y + self.high * r) for r in range(self.rows) for c in range(across)]
		self.lit = [(px + POSTERS.lit[0], py + POSTERS.lit[1]) for px, py in self.places[:across * self.stops]]  # the picture, with the focus


WALLS = Wall('Tabs', library.WALL, (1414, 1411, 1412, 1413), 20, library.WALL_Y, 7, 262, 'facts'), Wall('Columns', library.COLUMNS, (1457, 1451, 1452, 1453, 1456), 452, 216, 5, 278, 'brief')
A_WALL = '!' + LITE  # for an include that is in the files of all four views


class Lines:
	"""The views with lines, in the same way: the lines on the screen, one under the other, and the panel beside them (build_library_tab.py lines(), Panel)."""

	def __init__(self, name, panel, ids, var):
		self.name, self.panel, self.ids, self.var = name, panel, ids, var
		self.count = ((1536 if '--wide' in sys.argv else 1080) - panel.y) // panel.row  # a taller screen shows more


LINES = Lines('Details', library.PANEL, WALLS[0].ids, 'L_Library'), Lines('DetailsSide', library.PANEL_SIDE, WALLS[1].ids, 'L_LibraryList')


def surprise():
	"""The Surprise page's body, and the top of its buttons and of its row's cards."""
	body = next(i for i in LUMEN if i.tag == 'include' and i.get('name') == 'L_SurpriseBody')
	buttons = next(c for c in body.iter('control') if c.get('id') == '1700')
	row = next(c for c in body if any(i.get('content') == 'L_LandscapeRow' for i in c.iter('include')))
	return body, int(buttons.findtext('top')), int(row.findtext('top')) + 40


# --- A card drawn by itself, out of its list: made from what the list draws -----------------------------------------------------------------

LUMEN = ET.parse(os.path.join(XML, 'Includes_Lumen.xml')).getroot()
with open(os.path.join(XML, 'Includes.xml'), encoding='utf-8') as f:
	FILES = f.read()


def drawn(e, params=()):
	"""An element of Includes_Lumen.xml as this file writes them, the includes in it written out."""
	def said(text):
		for k, v in dict(params).items():
			text = text.replace('$PARAM[%s]' % k, v)
		return text
	if e.tag == 'include':
		name = e.get('content') or e.text.strip()
		if name in ('L_FadeTime', 'L_PicStays', 'L_PicAgain', 'L_ReadAgain', 'L_BlankGoes', 'L_GroundGoes', 'L_Dims', 'L_BareFades', 'L_MusicBareFades') or name.startswith('L_Tab'):  # these pictures are on the screen already, and no tab changes (build_home.py tab_moves)
			return []
		found = next(i for i in LUMEN if i.tag == 'include' and i.get('name') == name)
		given = {p.get('name'): p.get('default') or p.text or '' for p in found if p.tag == 'param'}
		given.update({p.get('name'): said(p.get('value') or p.text or '') for p in e if p.tag == 'param'})
		body = found.find('definition')
		return [d for c in (found if body is None else body) if c.tag != 'param' for d in drawn(c, given)]
	text = (e.text or '').strip() if len(e) == 0 else None
	return [E(e.tag, *([said(text)] if text else []), *[d for c in e if isinstance(c.tag, str) for d in drawn(c, params)], **{k: said(v) for k, v in e.attrib.items()})]


NTH, NEXT = '$PARAM[c]', '$PARAM[d]'  # what is the same for each place is written once, an include of its own: Kodi keeps all of them in its memory
made = {}  # variables like those of the cards, but for one place on the screen


def in_text(text, told, place):
	"""What a text or a condition says about a card (ListItem.x) taken from elsewhere: told(what, asked), asked: as a yes or no. place: a name for it."""
	there = lambda text: in_text(text, told, place)
	for name in re.findall(r'\$VAR\[(\w+)\]', text):
		made['%s_%s' % (name, place)] = [(there(v.get('condition').replace('!Window.IsActive(1150)', 'false' if 'episode' in place else 'true')) if v.get('condition') else None, there(v.text)) for v in variable(name)]
		text = text.replace('$VAR[%s]' % name, '$VAR[%s_%s]' % (name, place))
	out, last = [], 0
	text = text.replace('Container(1152).ListItem', 'ListItem')
	for m in re.finditer(r'(?<!Container\.)ListItem\.(Property\((\w+)\)|Label)', text):  # not what told() has said already
		value = text[:m.start()].endswith(('$INFO[', 'IsEqual(', 'IsEmpty('))
		out += [text[last:m.start()], told(m.group(2) or 'label', not value)]
		last = m.end()
	return ''.join(out) + text[last:]


def of_card(e, told, place):
	"""A control that draws a card, so."""
	there = lambda text: in_text(text, told, place)
	e.attrs = {k: there(v) if isinstance(v, str) else v for k, v in e.attrs.items()}
	e.children = [there(c) if isinstance(c, str) else of_card(c, told, place) if hasattr(c, 'children') else c for c in e.children]
	return e


BODY, OPEN_TOP, PICKS_TOP = surprise()
OPEN, AGAIN = 1702, 1703  # its buttons
LOWER = home.LOWER  # its title, facts and plot


def variable(name):
	return next(v for v in LUMEN if v.tag == 'variable' and v.get('name') == name)


def pieces(look, marks=False):
	"""What a card of this kind is made of: [(part, asked for only when the card has extras)]. marks: an episode has its own too, as on its show's page; on Home it has none."""
	badge = drawn(ET.fromstring('<include content="L_DlBadge">%s</include>' % (
		'<param name="show" value="!String.IsEqual(ListItem.Property(dbtype),episode)" />' if look is WIDE and not marks else '')))
	if look is WIDE:
		return drawn(ET.fromstring('<include content="L_LandscapeCard" />')), [], badge
	w, h = look.picture
	card = [masked(look, 'lumen/white.png', '1FFFFFFF'), control('image', *box(20, 20, w, h), E('aspectratio', 'scale', scalediffuse='false'), E('texture', '$INFO[ListItem.Property(poster)]', background='true', diffuse='lumen/' + look.mask, fallback=NO_POSTER))]
	return card, drawn(ET.fromstring('<include>L_PosterExtras</include>')) + drawn(ET.fromstring('<include>L_PosterBare</include>')), badge


def masked(look, texture, colour, cond=None):
	return control('image', *box(20, 20, *look.picture), E('texture', texture, diffuse='lumen/' + look.mask, colordiffuse=colour), vis(cond))


CONTINUES = 'Control.HasFocus(1101) | Control.HasFocus(1201)', ' | '.join('String.IsEqual(%s,%d)' % (kept('from'), id) for id in (1101, 1201))  # Continue Watching: on Home, and on the page


def watched(here):
	"""On a poster: only Continue Watching shows it there (Includes_Lumen.xml L_PosterWatched). here: on Home itself."""
	return [control('group', vis(CONTINUES[0 if here else 1]), *drawn(ET.fromstring('<include>L_PosterWatched</include>')))]


def progress(e, told):
	"""How far the card was watched, by what is left of it on the other page: a progress bar can't read that there, so it is a picture for each per cent
	(make_textures.py watched_bars()), of the width that is nearest."""
	x, y, w = (int(next(c.children[0] for c in e.children if c.tag == what)) for what in ('left', 'top', 'width'))
	return image(x, y, w, 8, 'lumen/prog/w%d_$INFO[%s].png' % (188 if w < 230 else 360, told('percent', False)), None, None, told('percent', True))


# --- Home, as it closes, and what the info page draws of it ----------------------------------------------------------------------------------

asked_for = {}  # what the pages draw of the other one's cards: {first letter of their names: {what: only of a card with extras}}
of_extras = [False]  # while what only such a card has is being made


def from_kept(letter, c=NTH):
	def told(what, asked):
		mine = asked_for.setdefault(letter, {})
		mine[what] = mine.get(what, True) and of_extras[0]
		return ('!String.IsEmpty(%s)' if asked else '%s') % kept('%s%s.%s' % (letter, c, what))
	told.of, told.label = kept('%s%s.' % (letter, c))[:-1], kept('%s%s.label' % (letter, c))  # shared()
	return told


def from_list(what, asked):
	"""On Home itself: the row's own cards."""
	return 'Container.ListItemPosition(%s).%s' % (NTH, 'Label' if what == 'label' else 'Property(%s)' % what)


def keeps(letter, places, of, cond):
	"""The onunload actions for them, few of them as each takes its time before the page shows. of: the list they are in."""
	card = lambda c, what: '%s.ListItemPosition(%d).%s' % (of, c, 'Label' if what == 'label' else 'Property(%s)' % what)
	return [put('%s%d.%s' % (letter, c, what), '$ESCINFO[%s]' % card(c, what), ' + '.join([*([cond] if cond else []), *([card(c, 'extra')] if extras else [])]) or None)
	        for c in range(places) for what, extras in sorted(asked_for[letter].items())]


def put(name, value, cond):
	return E('onunload', 'SetProperty(%s%s,%s,home)' % (KEPT, name, value), condition=cond)


def at(p):
	return 'String.IsEqual(%s,%s)' % (kept('at'), p)


def is_a(look):
	return 'String.IsEqual(%s,%s)' % (kept('row'), look.name)


PRESSED = '[!String.IsEmpty({0}) + !String.StartsWith({0},button)]'.format(kept('pressed'))  # OK had just been pressed on that card, and it was still down (Includes_Lumen.xml L_Press), when the page began to open
DOWN_TO = '96.4'  # as large as the card is then, in % (L_Pressed)


def chosen_leaves(where, big):
	"""The card that was chosen, with its ring: from as large as it was."""
	return [from_there('%s + %s' % (where, how), effect('zoom', start, BIG, '280', **big), effect('fade', '100', '0', '152', delay='40')) for how, start in ((PRESSED, DOWN_TO), ('!' + PRESSED, '100'))]


def chosen_comes(where, big):
	return from_there(where, effect('zoom', BIG, '100', '280', **big), effect('fade', '0', '100', '160', delay='40'))


OTHERS_GO, OTHERS_COME = effect('fade', '100', '0', '120'), effect('fade', '0', '100', '120', delay='144')


def parts(name, where, here, back=False, flies=None):
	"""How the c-th card on the screen leaves, or comes back: name0..7. here(p): the chosen one was, or is, in place p. $PARAM[centre]: a card's. All of
	them move together: row_moves(). flies: when the chosen one isn't among them (flying())."""
	big, out = dict(center='$PARAM[centre]', **OUT), []
	stops = max(look.stops for look in LOOKS)
	for c in range(max(look.places for look in LOOKS)):
		mine = '%s + %s' % (where, here(c))
		moves_ = ([chosen_comes(mine, big)] if back else chosen_leaves(mine, big)) if c < stops else []
		out.append(include('%s%d' % (name, c), *moves_, from_there('%s + !%s' % (where, here(c)) if c < stops else where, OTHERS_COME if back else OTHERS_GO), vis('![%s + %s]' % (flies, here(c))) if flies and c < WIDE.stops else None, params={'centre': '0,0'}))
	return out


def row_moves(where, back=False):
	return from_there(where, slides(*(('0,-%d' % UP, '0,0') if back else ('0,0', '0,-%d' % UP)), MOVES))


def there_is_one(told):
	"""A poster's card in this place, not past the last one: a title can be without a poster, and its card is grey; then there is one after it."""
	poster = '!String.IsEmpty(%s)' % told('poster', False)
	return ' | '.join((poster, told('extra', True), poster.replace(NTH, NEXT)))


def bars_told(e, told):
	if e.attrs.get('type') == 'progress':
		return progress(e, told)
	e.children = [bars_told(c, told) if hasattr(c, 'attrs') else c for c in e.children]
	return e


def card(name, look, told, here, ring, place, bright=None, ringed='false', marks=False):
	"""An include: the $PARAM[c]-th card on the screen; here: it is the one with the focus; ring: with it, or when that holds (ringed: its $PARAM[ring] when nobody says it); bright: it isn't dimmed."""
	body, extras, badge = pieces(look, marks)
	there = not place.startswith('list')  # on the other page
	if look is POSTERS:
		body += watched(not there)
	if there:
		body = [bars_told(e, told) for e in body]
	own = lambda es: [of_card(e, told, '%s_%s%s' % (place, look.name, NTH)) for e in es]
	body = own(body)
	of_extras[0] = not marks  # an episode says nothing of having any
	extras, badge = own(extras), own(badge)
	of_extras[0] = False
	shadow, sw, sh = look.shadow
	texture, rw, rh = look.ring
	is_one = '!String.IsEmpty(%s)' % told('label', False) if look is WIDE else there_is_one(told)
	return include(name, control('group', vis(is_one),
		anim('Conditional', effect('zoom', '100', str(look.zoom), '1', center='%d,%d' % look.centre), condition='%s + !Skin.HasSetting(lumen_no_zoom)' % here),
		image(-20, 6, sw, sh, 'lumen/' + shadow, None, None, here),
		*body, control('group', vis(told('extra', True)), *extras) if extras else None,
		masked(look, 'lumen/white.png', '47000000', '![%s]' % (bright or here)), control('group', vis(None if marks else told('extra', True)), *badge),
		*([] if not ring else [image(10, 10, rw, rh, 'lumen/' + texture, None, None, here if ring is True else '%s + %s' % (here, ring))])), params={'c': '0', 'd': '1', **({} if ring in (True, False) else {'ring': ringed})})


def one_poster(name, told, place, bar=True):
	"""An include: a poster with all that is on it, at 20, 20, as large as beside the one with the focus, and nothing around it. bar: with how far it was watched."""
	body, extras, badge = pieces(POSTERS)
	own = lambda es: [of_card(bars_told(e, told), told, place) for e in es]
	body = own(body + (watched(False) if bar else []))
	of_extras[0] = True
	extras, badge = own(extras), own(badge)
	of_extras[0] = False
	return include(name, *body, control('group', vis(told('extra', True)), *extras, *badge))


def middle(look, c, top):
	"""Of the c-th card's picture, on the page: a control zooms around a point of what it is in, not its own."""
	return '%d,%d' % (40 + look.pitch * c + look.picture[0] // 2, top + 20 + look.picture[1] // 2)


def cards(name, look, moves_=None, top=CARDS, shown=None, **more):
	"""All of them, in their places. moves_: parts(); shown(c): when there is a c-th."""
	return [control('group', *box(20 + look.pitch * c, top, look.pitch, look.height), vis(shown(c)) if shown else None, use('%s%d' % (moves_, c), centre=middle(look, c, top)) if moves_ else None, use(name, c=c, d=c + 1, **more)) for c in range(look.places)]


def flying():
	"""The card of Continue Watching that is an episode's on its show's page: L_EpFlies, there; L_EpFliesBack, on Home. It is drawn twice on its way, as the one page has it
	and as the other does: the same picture and light, so what is seen is that one name goes and the other comes. What it says goes first. And the row around it, as the
	list itself is hidden meanwhile (L_ShList)."""
	of_page = lambda which: lambda what, asked: 'Container(1152).%s.%s' % (which % NTH if '%' in which else which, 'Label' if what == 'label' else 'Property(%s)' % what)
	# those of an episode far into the season by how far they are from it, not by their places: Kodi still scrolls there
	from_it = {'Flies': 'ListItem', 'Comes': 'ListItemPosition(%s)', 'Before': 'ListItem(-%s)', 'After': 'ListItem(%s)'}
	stops, down = range(WIDE.stops), EPISODES_TOP - CARDS
	# the last place of the row depends on the screen; Kodi scrolls no further than it has to, so an episode after it is there too
	ends = sorted(LAST_PLACES)
	far = lambda e: '[%sInteger.IsGreater(%s,%d)]' % ('[%s] + ' % LAST_PLACES[e] if len(ends) > 1 else '', kept('to'), e - 1)
	scrolled = ' | '.join(far(e) for e in ends)
	to = lambda p: '[%s]' % ' | '.join((['String.IsEqual(%s,%d)' % (kept('to'), p) + ''.join(' + ![%s]' % LAST_PLACES[e] for e in ends if e < p)] if p < ends[-1] else []) + ([far(p)] if p in ends else []))
	here = lambda c: 'Container.Position(%d)' % c
	place = lambda c, top: box(20 + WIDE.pitch * c, top, WIDE.pitch, WIDE.height)
	away = lambda c, p, by: '%d,%d' % (WIDE.pitch * (c - p), by)
	there = '[String.IsEmpty(Window(Home).Property(lumen.show.focus_index)) + $EXP[L_EpisodesLoaded]]'  # the row has its cards, and the light is on that one
	def says(drawn_, *moves_):
		"""Its name and logo do so."""
		for e in all_controls(drawn_):
			if e.attrs.get('type') == 'label' or any('clearlogo' in str(t) for c in e.children if getattr(c, 'tag', '') == 'texture' for t in c.children):
				e.children += moves_
		return drawn_
	lies = lambda by, when: anim('Conditional', effect('slide', '0,0', by, '1'), condition=when)
	pressed = from_there('%s + %s' % (TO_EP, PRESSED), effect('zoom', DOWN_TO, '100', '280', center='%d,%d' % WIDE.centre, **OUT))  # in a group at the card's place: from there
	SOFT = {'tween': 'sine', 'easing': 'inout'}
	def flight(c, p, by, back=False, comes=True):
		"""Between the places c and p, and by so much up or down, in an arc: across first and then down, and the same way back. comes: it ends where it is."""
		x, across, up = WIDE.pitch * (c - p), *((SOFT, OUT) if back else (OUT, SOFT))
		if not x:
			return [slides('0,%d' % by, '0,0', MOVES) if comes else slides('0,0', '0,%d' % by, MOVES)]
		return [effect('slide', *(('%d,%d' % d, '0,0') if comes else ('0,0', '%d,%d' % d)), str(MOVES), **how) for d, how in (((x, 0), across), ((0, by), up))]
	leaves_ = says(card('L_CardFlies', WIDE, from_kept('w'), 'true', True, 'kept'), goes(TO_EP, 160))
	comes_ = says(card('L_CardFliesBack', WIDE, from_list, 'true', True, 'list'), from_there(FROM_SHOW, effect('fade', '0', '100', '160', delay='160')))
	return [leaves_, comes_, *[card('L_Episode' + name, WIDE, of_page(which), str(name == 'Flies').lower(), name == 'Flies', 'list_episode' + ('' if name == 'Comes' else name.lower())) for name, which in from_it.items()],
		include('L_EpFlies',
			standing(TO_EP, GOING, *[control('group', vis('%s + %s' % (there, when)), anim('Visible', effect('fade', '0', '100', '120')), *place(c, EPISODES_TOP), from_there(TO_EP, *from_below()), use(name, c=n))
				for c, when, name, n in [(c, '![%s | %s]' % (to(c), scrolled) if c < ends[-1] else '![%s]' % scrolled, 'L_EpisodeComes', c) for c in range(WIDE.places)] + [(c, far(e), 'L_EpisodeBefore' if c < e else 'L_EpisodeAfter', abs(e - c)) for e in ends for c in range(min(e + 2, WIDE.places)) if c != e]]),
			control('group', vis('%s | %s + !$EXP[L_EpisodesLoaded] + Control.HasFocus(1160)' % (TO_EP, GOES_TO_EP)), anim('Hidden', effect('fade', '100', '100', str(GOING))),
				*[control('group', vis(at(c)), *place(c, CARDS), *[lies(away(p, c, down), to(p)) for p in stops], *[from_there('%s + %s' % (TO_EP, to(p)), *flight(c, p, -down)) for p in stops],
					control('group', pressed, use('L_CardFlies', c=c))) for c in stops],
				*[control('group', vis('%s + %s' % (there, to(p))), anim('Visible', effect('fade', '0', '100', '120')), *place(p, EPISODES_TOP), *[from_there('%s + %s' % (TO_EP, at(c)), *flight(c, p, -down)) for c in stops],
					control('group', pressed, from_there(TO_EP, effect('fade', '0', '100', '200', delay='120')), E('include', 'L_EpisodeFlies'))) for p in stops])),
		include('L_EpFliesBack', standing('%s + %s' % (FROM_SHOW, FLIES), COMING,
			*[control('group', vis(here(c)), *place(c, CARDS), *[from_there('%s + %s' % (FROM_SHOW, had('e%d' % p)), *flight(p, c, down, True)) for p in stops], use('L_CardFliesBack', c=c)) for c in stops],
			*[control('group', vis(had('e%d' % p)), *place(p, EPISODES_TOP), *[from_there('%s + %s' % (FROM_SHOW, here(c)), *flight(c, p, -down, True, False)) for c in stops], control('group', goes(FROM_SHOW, 160, late=60), use('L_TripEpisode', c=p))) for p in stops]))]


def leaves_up(where, time=120):
	"""What was there, as a card's page opens."""
	return goes(where, time, slides('0,0', '0,-%d' % UP, MOVES))


def goes_down(where):
	"""What the page had, on the way back."""
	return goes(where, 130, slides('0,0', '0,%d' % UP, MOVES))


def from_below(delay=72):
	"""What comes with the page."""
	return effect('fade', '0', '100', '180', delay=str(delay)), slides('0,%d' % UP, '0,0', MOVES), settled(MOVES)


def from_above(delay=144):
	"""What comes again on the way back."""
	return effect('fade', '0', '100', '120', delay=str(delay)), slides('0,-%d' % UP, '0,0', MOVES), settled(MOVES)


def gives_way(time, delay=None):
	"""A text that fades out under the same one fading in evenly: so the two together stay as bright as one."""
	return effect('fade', '100', '0', str(time), tween='quadratic', easing='in', **({'delay': str(delay)} if delay else {}))


def standing(where, time, *controls):
	"""build_pages.py's visiting(), for the pages here. Kodi goes through what has faded out in every picture as through the rest, only without drawing it: so not much longer than it is seen."""
	return control('group', vis(where), anim('Hidden', effect('fade', '100', '100', str(time))), *controls)


def comes_back(e, cond):
	"""A fade in for when the focus has left (build_home.py gives_way): over for good on a page that never has it."""
	return e.tag == 'animation' and e.get('effect') == 'fade' and e.get('end') == '100' and re.fullmatch(r'!\[(Control\.HasFocus\(\d+\)|ControlGroup\(\d+\)\.HasFocus\(\))\]', cond)


def bar(look):
	"""Home's top bar, as it looks with the focus on a row."""
	root = ET.fromstring('<r>%s</r>' % '\n'.join(home.top_bar_background(look) + unplayed(home.top_bar(lambda name: '', look))))
	never = re.compile(r'Control\.HasFocus\(\d+\)|ControlGroup\(\d+\)\.HasFocus\(\)')
	lasting = lambda cond: all(re.fullmatch(r'!Control\.HasFocus\(\d+\)|!ControlGroup\(\d+\)\.HasFocus\(\)', c) for c in cond.split(' + '))  # always true on the other page
	def kept_ones(e):
		for c in list(e):
			if c.tag != 'control':
				if c.tag == 'animation' and (never.fullmatch(c.get('condition')) or comes_back(c, c.get('condition'))):
					e.remove(c)
				continue
			gone = any(a.get('effect') == 'fade' and a.get('end') == '0' and lasting(a.get('condition')) for a in c.findall('animation'))
			if gone or c.get('type') in ('button', 'grouplist'):
				e.remove(c)
				continue
			c.attrib.pop('id', None)
			kept_ones(c)
			if c.get('type') == 'group' and not c.findall('control'):
				e.remove(c)
	kept_ones(root)
	gear = home.top_bar(lambda name: '', look)
	out = [d for c in root for d in drawn(c)]
	x, y, w, h = (int(re.search(r'id="9010">.*?<%s>(\d+)' % side, '\n'.join(gear), re.S).group(1)) for side in ('left', 'top', 'width', 'height'))
	return [of_bar(e) for e in out] + [image(x, y, w, h, 'lumen/gear_nf.png')]


def unplayed(lines):
	"""Without what plays, the pill beside the tabs: that isn't there while Home comes and goes (build_music.py pill). And without the gear, which bar() draws."""
	return [line for line in lines if 'L_MusicPill' not in line and 'lumen/gear_' not in line]


def bars():
	"""L_TripBar: with the Music tab, or without."""
	return [include('L_TripBar', use_if('!' + home.MUSIC, 'L_TripBarPlain'), use_if(home.MUSIC, 'L_TripBarMusic')), include('L_TripBarPlain', *bar(home.PLAIN)), include('L_TripBarMusic', *bar(home.WITH_MUSIC))]


def of_bar(e):
	e.children = [c.replace('$VAR[L_Hero_bar]', '$INFO[%s]' % kept('bar')) if isinstance(c, str) else of_bar(c) for c in e.children]
	return e


def goes(where, time, *more, late=0):
	return from_there(where, effect('fade', '100', '0', str(time), **({'delay': str(late)} if late else {})), *more)


def late(delay):
	return {'delay': str(delay)} if delay else {}


def slides(start, end, time=FLIGHT, delay=0):
	return effect('slide', start, end, str(time), **late(delay), **OUT)


NO_POSTER, NO_PERSON = 'lumen/card_no_film.png', 'lumen/card_no_person.png'  # what is drawn of someone, or of a film, without a picture (make_textures.py nothing())


def poster(x, y, w, h, texture, cond=None, look=POSTERS, none=None):
	return control('image', *box(x, y, w, h), E('aspectratio', 'scale', scalediffuse='false'), E('texture', texture, background='true', diffuse='lumen/' + look.mask, fallback=none), vis(cond))


def blank(x, y, w, h):
	"""Under a picture that may still be missing."""
	return control('image', *box(x, y, w, h), E('texture', 'lumen/white.png', diffuse='lumen/mask_poster.png', colordiffuse='1FFFFFFF'))


def lowered(by, when):
	"""by px lower while when says so, at once."""
	return anim('Conditional', effect('slide', '0,0', '0,%d' % by, '1'), condition=when)


def titles(count):
	"""How many titles the list has, as Custom_1153 says it."""
	return label(40, 40, 1200, 40, 'L_Meta', '99FFFFFF', '$INFO[%s,, $LOCALIZE[31833]]' % count)


def heading(y, text, *more):
	return label(40, y, 1200, 40, 'L_Header', 'E6FFFFFF', text, None, None, *more)


def surprise_tabs():
	"""Its Movies and TV Shows, as they look with the focus elsewhere."""
	bar, light, *tabs = BODY.find('control').findall('control')
	x, y, tv = 40, int(BODY.find('control').findtext('top')), light.find("include/param[@name='at']").get('value')
	pill = lambda left, on: image(left, y + 4, 244, 64, 'lumen/pill.png', 'FF4A4A52', '32', on)
	return [image(x, y, 496, 72, 'lumen/pill.png', '14FFFFFF', '32'), pill(x + 4, '!' + tv), pill(x + 248, tv), *[
		control('label', *box(x + int(tab.findtext('left')), y + 4, 244, 64), *[E(tag, words.findtext(tag)) for tag in ('label', 'font', 'align', 'aligny', 'textcolor')]) for tab in tabs for words in tab.findall('control')[1:2]]]


def surprise_buttons():
	out = []
	opened = 'String.IsEmpty(%s)' % kept('at')  # by that button, not by a card
	made['L_TripOpenPill'], made['L_TripOpenInk'] = [(opened, 'lumen_focus'), (None, '40FFFFFF')], [(opened, 'FF141418'), (None, 'FFFFFFFF')]
	for b in next(c for c in BODY.iter('control') if c.get('id') == '1700').findall('control'):
		is_open = b.get('id') == str(OPEN)
		ink = '$VAR[L_TripOpenInk]' if is_open else 'FFFFFFFF'
		shown = b.findtext('visible')
		out.append(control('button', vis(None if shown == '$EXP[L_SurprisePicked]' else shown), E('width', 'auto'), E('height', 64), E('label', b.findtext('label')), E('font', 'L_MenuFocus'), E('textcolor', ink), E('focusedcolor', ink), E('textoffsetx', 40), E('aligny', 'center'),
			*[E(texture, 'lumen/pill.png', border='32', colordiffuse='$VAR[L_TripOpenPill]' if is_open else b.find('texturenofocus').get('colordiffuse')) for texture in ('texturefocus', 'texturenofocus')]))
	return control('grouplist', *box(40, OPEN_TOP, 1700, 64), E('orientation', 'horizontal'), E('itemgap', 20), *out)


def tops(where):
	"""What goes up as Home closes: its bar, and what it says next to its rows; the list's count."""
	panel = [d for c in ET.fromstring('<r>%s</r>' % '\n'.join(home.setup_panel())) for d in drawn(c)]
	return control('group', leaves_up(where), control('group', vis('!%s + !%s' % (stage(FULL), stage(KNOWN_FOR))), E('include', 'L_TripBar'), *panel,
		label(40, 40, 490, 64, 'L_Menu', 'E6FFFFFF', '"$INFO[Window(Home).Property(lumen.query_raw)]"', None, None, vis('%s + %s + %s + !String.IsEmpty(Window(Home).Property(lumen.query_raw))' % (home.MUSIC, home.PAGE % 'search', stage(ROWS))))), control('group', vis(stage(FULL)), titles(kept('count'))))


def sinking(where):
	"""The next row, too; from there to the full list it goes down."""
	below = home.ROWS_TOP + home.ROW_HEIGHT
	return control('group', vis('[%s | %s]' % (stage(ROWS), stage(STYLED))), goes(where, 120, slides('0,0', '$PARAM[by]', MOVES)), E('include', 'L_StyledRoom', condition=HAS_STYLES), heading(below - 10, '$INFO[%s]' % kept('next')),
		control('group', vis('String.IsEqual(%s,%s)' % (kept('nis'), POSTERS_BELOW)), *[control('group', vis('!String.IsEmpty(%s)' % kept('n%d' % c)), *box(20 + 248 * c, below + 40), use('L_CardBelow', c=c)) for c in range(POSTERS.places)]),
		E('include', 'L_WideSinks'), E('include', 'L_StyledSinks', condition=HAS_STYLES))


def other_sinks():
	"""A row below that isn't of posters: wide cards, on the search page, or its music (build_music.py find_row()), of which only the top is on the screen."""
	below = home.ROWS_TOP + home.ROW_HEIGHT
	picture = lambda texture, colour=None, **more: control('image', *box(20, 20, *WIDE.picture), E('aspectratio', 'scale', scalediffuse='false') if more else None, E('texture', texture, diffuse='lumen/' + WIDE.mask, colordiffuse=colour, **more))
	return [include('L_WideSinks', control('group', vis('String.IsEqual(%s,%s)' % (kept('nis'), WIDE_BELOW)),
			*[control('group', vis('!String.IsEmpty(%s)' % kept('n%d' % c)), *box(20 + WIDE.pitch * c, below + 40), picture('lumen/white.png', '1FFFFFFF'), picture('$INFO[%s]' % kept('n%d' % c), background='true')) for c in range(WIDE.places)]),
			*[control('group', vis('String.IsEqual(%s,%s)' % (kept('nis'), style)), *[control('group', vis('!String.IsEmpty(%s)' % kept('n%d' % c)), *box(20 + pitch * c, below + 40), *found_card(c, *place)) for c in range(POSTERS.places) if c < len(MUSIC_NAMES) or style != 'songs'])
			  for style, (pitch, *place) in MUSIC_BELOW.items()])]


MUSIC_BELOW = {'round': (296, 20, 20, 260, 'mask_round.png'), 'cover': (298, 20, 20, 270, 'mask_cover.png'), 'songs': (614, 30, 16, 60, 'mask_song.png')}  # from one to the next, and where the cover is (build_music.py)
MUSIC_NAMES, NO_COVER = range(4 if WIDER else 3), 'none'  # the first song of each column


def found_card(c, x, y, side, mask):
	face = lambda texture, colour=None, *more, **how: control('image', *box(x, y, side, side), E('aspectratio', 'scale', scalediffuse='false') if how else None, E('texture', texture, diffuse='lumen/' + mask, colordiffuse=colour, **how), *more)
	cover = kept('n%d' % c)
	return [face('lumen/white.png', 'FF26262B'), face('$INFO[%s]' % cover, None, vis('!String.IsEqual(%s,%s)' % (cover, NO_COVER)), background='true'), *([label(108, 12, 390, 36, 'L_SrcL1', 'E6FFFFFF', '$INFO[%s]' % kept('s%d' % c))] if side == 60 else [])]


POSTERS_BELOW, WIDE_BELOW = 'posters', 'wide'


OUT_OF = {look: 'L_CardOut_' + look.name for look in LOOKS}


def home_left():
	"""L_HomeLeft: over the info page, what was on Home or in the list, on its way out."""
	peek = include('L_CardBelow', poster(20, 20, 220, 330, '$INFO[%s]' % kept('$PARAM[of]' + NTH)), params={'c': '0', 'of': 'n'})
	return [peek, *parts('L_PartOut', OPENED, at, flies=GOES_TO_EP), *flying(), *[card(OUT_OF[look], look, from_kept(look.name[0]), at(NTH), '$PARAM[ring]' if look is POSTERS else True, 'kept', ringed='true') for look in LOOKS],
	        include('L_HomeTops', tops('$PARAM[where]'), params={'where': 'false'}), include('L_HomeSinks', sinking('$PARAM[where]'), params={'where': 'false', 'by': '0,-%d' % UP}), *other_sinks(), *bars(),
	        include('L_HomeLeft', standing(OPENED, GOING, standing(OPENED, GONE, control('group', vis('!' + stage(WALLED)), use('L_HomeTops', where=FROM_HOME))), use('L_HomeSinks', where=FROM_HOME),
		control('group', leaves_up(FROM_HOME), heading(home.ROWS_TOP - 10, '$INFO[%s]' % kept('title'), vis(stage(ROWS))), heading(home.ROWS_TOP - 10, '$INFO[Window(Home).Property(lumen.list.title)]', vis(stage(FULL)))),
		control('group', vis(stage(KNOWN_FOR)), use('L_PersonLeft', where=FROM_PERSON, by='0,-%d' % UP, low='0,-%d' % UP)),
		control('group', vis(stage(SURPRISE)),
			control('group', leaves_up(FROM_HOME), *surprise_parts())),
		standing(OPENED, GONE, control('group', lowered(PICKS_TOP - CARDS, stage(SURPRISE)), lowered(KNOWN_TOP - CARDS, stage(KNOWN_FOR)), row_moves(OPENED),
			*[control('group', vis(is_a(look)), *(beside_kept() if look is POSTERS else []), *cards(OUT_OF[look], look, 'L_PartOut', shown=over_it if look is POSTERS else None)) for look in LOOKS],
			control('group', vis(LIKED), from_there(OPENED, OTHERS_GO), *the_one()))), E('include', 'L_StyledLeft', condition=HAS_STYLES)))]


def had(name):
	return 'String.IsEqual(%s,%s)' % (kept('from'), name)


def focus_on(look):
	"""The focus is on a card of this kind."""
	return '$EXP[L_TripOnWide]' if look is WIDE else '!$EXP[L_TripOnWide] + !$EXP[L_OnStyledRow] + !%s + !Control.HasFocus(%d)' % (ON_WALL, OPEN)


def lights_up():
	"""L_Lit...: the light of a page's button (build_button_lights.py), as the page opens: it fills it from the middle, once the button is nearly in its place."""
	where = '$PARAM[where]'
	pill = effect('fade', '0', '100', '90', delay=str(LIT))
	grows_ = lambda: slides('$PARAM[by]', '0,0', FILLS, LIT)
	return [*[include('L_Lit_' + part, from_there(where, pill, *([] if part == 'm' else [grows_()])), params={'where': 'false', 'by': '0,0'}) for part in 'lmr'],
		include('L_Lit_text', from_there(where, effect('fade', '0', '100', '120', delay=str(LIT + 30))), params={'where': 'false', 'by': '0,0'})]


def other_title(page):
	"""On Home, whose cursor is on another title: that of the page that was left."""
	where = '%s + Window.Previous(%d)' % (ELSE, page.window)
	return standing(where, 360, page.head(goes_down(where)))


# --- The pages' own parts ---------------------------------------------------------------------------------------------------------------------

def row_again(name, where, there):
	"""A cast row that Back leads to, and its ring. there: it still stands on their card, and L_PersonLands draws it as it closes around that; else it comes as
	the photo lands."""
	return [include('L_%sCast' % name, from_there(there, effect('fade', '0', '100', '1', delay=str(COMING - 1))), from_there('%s + !%s' % (where, there), effect('fade', '0', '100', '180', delay='240'))),
		include('L_%sCastRing' % name, from_there(where, effect('fade', '0', '100', '120', delay='300')))]


class Page:
	"""A film's or a show's page. title: how much further down its title is on Home; meta, plot: where its facts and its plot are; buttons: its row of them."""

	def __init__(self, name, window, what, back, title, meta, plot, lines, buttons):
		self.home = back and back.replace(']', 'Home]')  # on Home, also when the cursor there is on another title
		self.name, self.window, self.what, self.back, self.title, self.meta, self.plot, self.lines, self.buttons = name, window, what, back, title, meta, plot, lines, buttons
		self.logo_h = 200 if window == MOVIE else 220  # of the room for its logo
		self.root = ET.parse(os.path.join(XML, {MOVIE: 'Custom_1154_LumenMovie.xml', SHOW: 'Custom_1150_LumenShow.xml', PERSON: 'Custom_1157_LumenPerson.xml', EPISODE: 'Custom_1155_LumenEpisode.xml'}[window])).getroot()
		self.row = next(e for e in self.root.iter('control') if e.get('id') == str({MOVIE: 1179, SHOW: 1159, PERSON: 1172, EPISODE: 1189}[window]))

	def moves(self):
		"""Its parts as it opens from a card, each an include of animations; and the film's as it opens again from a person's page."""
		n = self.name
		comes = lambda *effects: from_there(OPENED, *effects)
		passes = lambda *effects: from_there(TO_SHOW, *effects) if self.window == SHOW else None
		again = lambda *effects: from_there(FROM_THEM, *effects) if self.window == MOVIE else None
		low = from_there('%s + %s' % (FROM_HOME, stage(SURPRISE)), slides('0,%d' % LOWER, '0,0', MOVES))
		at_home = lambda *effects: from_there(FROM_TITLED, *effects)
		new = [from_there('[%s | %s | %s | %s]' % (FROM_PERSON, FROM_FILM, FROM_WALL, FROM_FILES), *from_below()), from_there('%s + %s' % (FROM_HOME, BARE_OUT), *from_below(140))]  # where the title wasn't written out before
		under_it = covered((effect('fade', '100', '0', '120'), slides('0,0', '0,-%d' % UP, MOVES)), from_above(SHRUNK)) if self.window == SHOW else []
		def lower(part, delay, by=110, *more):
			return include('L_%s%s' % (n, part), comes(*from_below()), again(effect('fade', '0', '100', '200', delay='100')), passes(effect('fade', '0', '100', '200', **late(delay)), slides('0,%d' % by, '0,0', 400, delay), settled(delay + 400)), *more)
		told = from_there(FROM_OVER, *from_below())  # which the Overview's tile doesn't say
		anew = [*new, again(effect('fade', '0', '100', '200', delay='60'), slides('0,-50', '0,0', 340), settled(340))]
		under = again(effect('fade', '0', '100', '200', delay='80'), slides('0,-40', '0,0', 320, 20), settled(340))
		rises = lambda k: again(effect('fade', '0', '100', '180', delay=str(100 + 20 * k)), slides('0,50', '0,0', 280, 60 + 20 * k), settled(340 + 20 * k))
		moved = lambda by: slides('0,%d' % by, '0,0', MOVES)
		# the plot makes room for the line about the next episode as soon as it is known: later, or from the first frame on, in which Kodi takes it as done
		makes_room = lambda start, end: [anim('Conditional', effect('slide', start, end, str(MOVES), **OUT), condition=AIRED, reversible='false'), from_there('%s + %s' % (FROM_TITLED, AIRED), slides('0,-%d' % LOWERS, '0,0', MOVES))]
		return [
			include('L_%sLogo' % n, low, from_there(FROM_OVER, slides('%d,%d' % (TILE[0] + 28 - 40, TILE[1] + 320 - (310 - self.title)), '0,0', OVER_T), effect('zoom', '%.2f' % (15000 / self.logo_h), '100', str(OVER_T), center='0,%d' % (310 - self.title), **OUT)), at_home(moved(self.title), effect('zoom', '90', '100', str(MOVES), center='0,%d' % (310 - self.title), **OUT)), *anew, passes(slides('0,-%d' % TITLE_HOME, '0,0'), effect('zoom', '82', '100', str(FLIGHT), center='0,310', **OUT))),
			include('L_%sName' % n, low, from_there(FROM_OVER, slides('%d,%d' % (TILE[0] + 28 - 40, TILE[1] + 290 - (280 - self.title)), '0,0', OVER_T)), at_home(moved(self.title)), *anew, passes(slides('0,-%d' % TITLE_HOME, '0,0'))),
			include('L_%sMeta' % n, low, at_home(effect('fade', '0', '100', '160', delay='88'), moved(330 - self.meta), settled(MOVES)), *new, told, under, passes(effect('fade', '0', '100', '160'), slides('0,-%d' % META_Y, '0,0'), settled(FLIGHT))),
			include('L_%sPlot' % n, low, at_home(effect('fade', '0', '100', '160', delay='140'), moved(374 - self.plot), settled(MOVES)), *new, told, under, passes(effect('fade', '0', '100', '160'), slides('0,-%d' % PLOT_Y, '0,0'), settled(FLIGHT))),
			include('L_ShPlotLower', *makes_room('0,-%d' % LOWERS, '0,0')) if self.window == SHOW else None,
			include('L_%sLate' % n, comes(effect('fade', '0', '100', '180', delay='160')), again(effect('fade', '0', '100', '200', delay='140')), passes(effect('fade', '0', '100', '200', delay='140')),
				*(covered((effect('fade', '100', '0', '90'),), (effect('fade', '0', '100', '200', delay='140'),)) if self.window == SHOW else [])),
			include('L_%sPlay' % n, comes(*from_below()), passes(effect('fade', '0', '100', '200', delay='160')), rises(0), *under_it),
			*[include('L_%sButton%d' % (n, k), comes(*from_below()), passes(effect('fade', '0', '100', '160', **late(190 + 35 * k)), slides('-40,0', '0,0', 260, 190 + 35 * k), settled(450 + 35 * k)), rises(k), *under_it) for k in range(1, 5)],
			lower('Lower', 100, 110, *under_it), lower('Lowest', 150),
			*(row_again('Mv', FROM_THEM, TO_CAST) if self.window == MOVIE else []),
			include('L_%sTrip' % n, use('L_PersonLeft', where=FROM_THEM) if self.window == MOVIE else None, use('L_PersonLands', where=FROM_THEM, there=TO_CAST, cast=CAST) if self.window == MOVIE else None, use('L_MoreTrip') if self.window == MOVIE else None, use('L_FoldBack') if self.window == MOVIE else None, use('L_ShFromEp') if self.window == SHOW else None, standing(OPENED, GOING, control('group', vis('!%s + !%s + !%s + !%s + !%s + !%s' % (stage(KNOWN_FOR), stage(MORE_ROWS), stage(WALLED), stage(TILED), stage(OF_FILES), BARE_OUT)), low,
				*([vis('!' + ON_EPISODE), anim('Hidden', effect('fade', '100', '0', '120'))] if self.window == SHOW else []), *words('$INFO[%s]' % kept('meta'), 330, '$INFO[Window(Home).Property(lumen.%s.plot)]' % self.what, 374, 93, FROM_HOME, self.meta, self.plot, fade=80, late=140, more=makes_room('0,0', '0,%d' % LOWERS) if self.window == SHOW else ()),
					self.same_facts(FROM_HOME, 330, self.meta, 80, 88, 160, '!String.IsEmpty(%s) + !%s' % (kept('meta'), AN_EPISODE))),
				control('group', vis('!%s + !%s + !%s' % (stage(MORE_ROWS), stage(TILED), stage(OF_FILES))), E('include', 'L_HomeLeft')), control('group', vis(stage(OF_FILES)), E('include', 'L_FilesLeft')), control('group', vis(stage(TILED)), E('include', 'L_OverLeft')), E('include', 'L_WallLeft', condition=A_WALL)), E('include', 'L_EpFlies') if self.window == SHOW else None)]

	def same_facts(self, where, y, to, comes, goes_, time, when=None):
		"""What Home's line of facts and the page's begin with alike: it stays while the rest of the one goes, before that of the other comes. Under both, for as long as neither is all there."""
		of = lambda name: '$INFO[Window(Home).Property(lumen.%s.%s)' % (self.what, name)
		same_ = of('year')[:-1] + ')]' + ('$INFO[Window(Home).Property(lumen.movie.genre),  •  ]' if self is FILM else '')
		return control('label', *box(40, y, 1700, 36), E('font', 'L_Meta'), E('textcolor', 'CCFFFFFF'), E('label', same_), vis(when),
			from_there(where, effect('fade', '0', '100', str(comes)), effect('fade', '100', '0', str(time), delay=str(goes_), tween='quadratic', easing='in'), slides('0,0', '0,%d' % (to - y), MOVES)))

	def head(self, *moves_):
		"""Its title, as it leaves where nothing takes it over."""
		out, within = [], {c: g.findtext('visible') for g in self.root.iter('control') for c in g if ON_EPISODE in (g.findtext('visible') or '')}
		on_episode = '[%s]' % ' | '.join(had('e%d' % c) for c in range(WIDE.stops))
		for e in self.root.iter('control'):
			if any('lumen.%s.%s)' % ('show' if self.window == EPISODE else self.what, name) in (e.findtext('texture') or e.findtext('label') or '') for name in ('logo', 'title', 'translated')) and e.get('type') in ('image', 'textbox', 'label'):
				out.append(control(e.get('type'), *[d for c in e if isinstance(c.tag, str) and c.tag not in ('animation', 'include') for d in drawn(c)], vis(within[e].replace(ON_EPISODE, on_episode)) if e in within else None))
		return control('group', E('left', 40), *moves_, *out)

	def focus_kept(self, there):
		return [put('from', b.get('id'), '%s + Control.HasFocus(%s)' % (there, b.get('id'))) for b in self.row.findall('control')]

	def button_row(self, left=40):
		"""Its buttons, as they looked."""
		out = []
		for b in self.row.findall('control'):
			mine = had(b.get('id'))
			made['L_TripPill%s' % b.get('id')] = [(mine, 'lumen_focus'), (None, b.find('texturenofocus').get('colordiffuse'))]
			made['L_TripInk%s' % b.get('id')] = [(mine, 'FF141418'), (None, 'FFFFFFFF')]
			colour = lambda what: '$VAR[L_Trip%s%s]' % (what, b.get('id'))
			out.append(control('button', E('width', 'auto'), E('height', 64), E('label', b.findtext('label')), E('font', 'L_MenuFocus'), E('textcolor', colour('Ink')), E('focusedcolor', colour('Ink')), E('textoffsetx', 40), E('aligny', 'center'),
				*[E(texture, 'lumen/pill.png', border='32', colordiffuse=colour('Pill')) for texture in ('texturefocus', 'texturenofocus')], vis(b.findtext('visible'))))
		return control('grouplist', *box(left, self.buttons, 1840, 64), E('orientation', 'horizontal'), E('itemgap', self.row.findtext('itemgap')), *out)

	def facts(self):
		return next(e.findtext('label') for e in self.root.iter('control') if e.get('type') == 'label' and 'lumen.%s.%s' % (self.what, 'aired' if self.window == EPISODE else 'genre') in (e.findtext('label') or ''))

	def copy(self, when, *moves_, without=()):
		"""Its labels when(their top), as they are."""
		out = []
		for e in self.root.iter('control'):
			if e.get('type') == 'label' and e.findtext('top') and when(int(e.findtext('top')), e):
				at_left = [] if e.find('left') is not None else [E('left', 40)]
				out.append(control('label', *at_left, *[d for c in e if isinstance(c.tag, str) and c.tag not in ('animation', 'include', *without) for d in drawn(c)]))
		return control('group', *moves_, *out)


def dimmed(*more):
	"""Over the film's picture while the page is in its rows, as Custom_1154 has it."""
	return image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'C70B0B0F', None, None, *more)


def words(meta, meta_y, plot, plot_y, lines, where, meta_to, plot_to, fade=None, late=None, more=()):
	"""One page's facts and plot, drawn by the other as its own come. fade: of the facts, when it is the same title's (Page.same_facts()); late: the plot's, whose last line comes then."""
	off = lambda time, by, late=None: from_there(where, *((gives_way(time, late), slides('0,0', '0,%d' % by, MOVES)) if fade else (effect('fade', '100', '0', '160'), slides('0,0', '0,%d' % by))))
	return [control('label', *box(40, meta_y, 1700, 36), E('font', 'L_Meta'), E('textcolor', 'CCFFFFFF'), E('label', meta), off(fade, meta_to - meta_y)),
	        control('label', *box(40, plot_y, 900, lines), E('aligny', 'top'), E('font', 'L_Plot'), E('textcolor', 'B3FFFFFF'), E('label', plot), off(160, plot_to - plot_y, late), *more)]


def lower_there(where, *controls):
	"""The page's words, as they go to their place on the Surprise page."""
	return control('group', from_there('%s + %s + !%s' % (where, ON_SURPRISE, ON_FILES), slides('0,0', '0,%d' % LOWER, MOVES)), E('include', 'L_BareWords', condition=HAS_STYLES), *controls)


CLOSES = '[%s]' % ' | '.join('Window.Next(%s)' % w for w in ('home', LIST, PERSON, TURN, VIDEOS))
FILM = Page('Mv', MOVIE, 'movie', FROM_MOVIE, 40, 290, 378, 124, 588)
SERIES = Page('Sh', SHOW, 'show', FROM_SHOW, 0, 332, 380, 93, 510)
PEOPLE = 17 if WIDER else 11


def person_card(name, told, here=None, ring=None):
	"""An include: a card of a cast row. here: the light is on it; ring: with it."""
	return include(name, control('group', vis('!String.IsEmpty(%s)' % told('label', False)),
		control('group', anim('Conditional', effect('zoom', '100', '%.2f' % (100 * CARD[2] / 150), '1', center='95,112'), condition=ring) if ring else None, blank(20, 0, 150, 225), poster(20, 0, 150, 225, '$INFO[%s]' % told('thumb', False), none=NO_PERSON),
			image(14, -6, 162, 237, 'lumen/ring_poster.png', None, None, ring) if ring else None),
		control('group', lowered(6, here) if here else None,
			control('label', *box(20, 236, 150, 30), E('font', 'L_Small'), E('textcolor', 'CCFFFFFF'), E('label', '$INFO[%s]' % told('label', False))),
			control('label', *box(20, 266, 150, 30), E('font', 'L_Small'), E('textcolor', '80FFFFFF'), E('label', '$INFO[%s]' % told('label2', False))))), params={'c': '0', **({} if here is None or ring else {'cast': str(CAST)})})


def facts_stay(page, *when):
	"""On Home and in the list, on the way back: see same_facts()."""
	return control('group', vis(' + '.join(('!' + ON_WALL, '!' + ON_BARE, *when))), standing(page.back, 360, lower_there(page.back, page.same_facts(page.back, page.meta, 330, 130, 160, 80))))


def film_left():
	"""L_FilmLeft: over Home, what was on the film's page: L_FilmGoes, and its people. And that page's onunload actions."""
	where = '$PARAM[where]'
	people = [control('group', *box(20 + 176 * k, 740), use('L_TripPerson', c=k)) for k in range(PEOPLE)]
	left = [person_card('L_TripPerson', from_kept('c'), had('c' + NTH), had('c' + NTH)),
		include('L_FilmGoes', standing(where, 360, lower_there(where, *words(FILM.facts(), 290, '$INFO[Window(Home).Property(lumen.movie.plot)]', 378, 124, where, 330, 374, fade=130), FILM.copy(lambda top, e: top in (334, 522, 658, 662), goes(where, 130))),
			control('group', goes_down(where), FILM.button_row())), params={'where': FROM_MOVIE}),
		include('L_FilmPeople', standing(where, 360, control('group', goes_down(where), FILM.copy(lambda top, e: top == 690, without=['visible']), *people)), params={'where': FROM_MOVIE}),
		include('L_FilmLeft', control('group', vis('!' + SCROLLED), use('L_FilmGoes', where=FILM.home), use('L_FilmPeople', where=FILM.home), other_title(FILM), E('include', 'L_FilmBare', condition=HAS_STYLES), facts_stay(FILM)), control('group', vis(SCROLLED), use('L_MoreLeft', where=FILM.home)))]
	in_rows = '[%s]' % ' | '.join('Control.HasFocus(%d)' % id for id in MORE)
	there, rows, to_person = '%s + !%s' % (CLOSES, in_rows), '%s + %s' % (CLOSES, in_rows), 'Window.Next(%d) + String.IsEmpty(%s)' % (PERSON, WAITS)
	left += more_left()
	return left, [E('onunload', 'SetProperty(%s,1,home)' % OPENS), E('onunload', 'ClearProperty(%sway,home)' % KEPT), put('way', 'cast', to_person), *more_leaves(rows),
	              put('hold', '$INFO[Window(Home).Property(lumen.person.id)]', to_person), put('under', '$ESCINFO[Window(Home).Property(lumen.movie.fanart)]', 'Window.Next(%d)' % PERSON), put('castat', '$INFO[Container(%d).Position]' % CAST, to_person),
	              *FILM.focus_kept(there),
	              *[put('from', 'c%d' % k, '%s + Control.HasFocus(%d) + Container(%d).Position(%d)' % (there, CAST, CAST, k)) for k in range(PEOPLE - 1)],
	              *keeps('c', PEOPLE, 'Container(%d)' % CAST, there)]


def was(e):
	"""A part of the film's page that says what the one just left said: lumen.was.*, which the way back keeps before the page takes the other's
	(build_foundation.py turn_timer)."""
	there = lambda text: text.replace('lumen.movie.', 'lumen.was.').replace('$EXP[L_MovieLoaded]', 'true')
	e.attrs = {k: there(v) if isinstance(v, str) else v for k, v in e.attrs.items()}
	e.children = [there(c) if isinstance(c, str) else was(c) if hasattr(c, 'children') else c for c in e.children]
	return e


def more_said():
	"""The title under the card that was chosen in those rows."""
	return label(40, MORE_TOP + 372, 1840, 40, 'L_Meta', 'CCFFFFFF', '[COLOR FFFFFFFF]$INFO[%s][/COLOR]$INFO[%s, (,)]' % (kept('said'), kept('saidyear')))


def more_goes(where, *first, above='0,-60', under='0,60'):
	"""What was around that row: first, the end of the row above, and the next row; and where these go."""
	below = MORE_TOP + MORE_PITCH
	return [*first, control('group', vis('!String.IsEmpty(%s)' % kept('above')), goes(where, 130, slides('0,0', above, MOVES)),
		*[control('group', vis('!String.IsEmpty(%s)' % kept('u%d' % c)), *box(20 + 248 * c, MORE_TOP - MORE_PITCH), use('L_CardBelow', c=c, of='u')) for c in range(POSTERS.places)]),
		 control('group', vis('!String.IsEmpty(%s)' % kept('next')), goes(where, 130, slides('0,0', under, MOVES)), heading(below - 40, '$INFO[%s]' % kept('next')),
		*[control('group', vis('!String.IsEmpty(%s)' % kept('n%d' % c)), *box(20 + 248 * c, below), use('L_CardBelow', c=c)) for c in range(POSTERS.places)])]


def more_left():
	"""From the rows of a film's page to another film's, the same page again, and back. L_MoreLeft: the row, on a
	page that isn't one of its own; L_MoreTrip: what the page draws. The page's rows as they come back, the shade under them."""
	where = '$PARAM[where]'
	said_ = lambda way: control('group', goes(where, 130, slides('0,0', way, MOVES)), heading(MORE_TOP - 40, '$INFO[%s]' % kept('title')), more_said())
	down, up = ('0,%d' % by for by in (UP, -UP))
	rest, rest_up = (more_goes(where, said_(way), above=way, under=way) for way in (down, up))
	row = cards(OUT_OF[POSTERS], POSTERS, top=MORE_TOP)
	of_was = [was(e) for e in words('$INFO[Window(Home).Property(lumen.was.facts)]', 290, '$INFO[Window(Home).Property(lumen.movie.plot)]', 378, 124, TO_ROW, 290 + UP, 378 + UP)] + [was(FILM.head(goes_down(TO_ROW))), was(FILM.copy(lambda top, e: top in (334, 522), goes_down(TO_ROW)))]
	comes = lambda *effects: from_there(TO_ROW, *effects)
	made['L_TripFacts'] = [(None, FILM.facts())]
	return [include('L_MoreLeft', standing(where, 360, *rest, control('group', goes_down(where), *row)), params={'where': 'false'}),
		include('L_MoreTrip', standing(FROM_FILM, GOING, *rest_of(rest_up, FROM_FILM), control('group', row_moves(FROM_FILM), *cards(OUT_OF[POSTERS], POSTERS, 'L_PartOut', top=MORE_TOP))),
			standing(TO_ROW, 360, control('group', vis('!' + SCROLLED), *of_was, control('group', goes_down(TO_ROW), FILM.button_row()), use('L_FilmPeople', where=TO_ROW)),
				control('group', vis(SCROLLED), use('L_MoreLeft', where=TO_ROW)))),
		include('L_MvRows', comes(*from_above()), from_there('%s + !%s' % (FOLDS, IN_PLACE), effect('fade', '0', '100', '220', delay='80'), slides('0,110', '0,0', 380, 60), settled(440))),
		include('L_MvRowsRing', comes(*from_above()), from_there('%s + !%s' % (FOLDS, IN_PLACE), effect('fade', '0', '100', '120', delay='300')), from_there(IN_PLACE, effect('fade', '0', '100', '1', delay=str(COMING - 1)))),
		include('L_MvShade', from_there('[%s + !%s | %s]' % (TO_ROW, SCROLLED, FOLDS), effect('fade', '0', '100', '260'))),
		include('L_MvShadeLeft', standing(FROM_FILM, 300, dimmed(goes(FROM_FILM, 260))))]


def folds():
	"""Back from the full list to the row of the film's page it was opened from: L_FoldBack, what that page draws of the list, and L_MvRow..., what its own
	rows do: the one that was left ($PARAM[at]) rolls back from its last card as it goes up, the others come from below."""
	was, place = lambda q: '%s + %s + !%s' % (FOLDS, at(q), LIKED), lambda p: '%s + $EXP[L_TripPlace%d]' % (FOLDS, p)
	x = lambda n: '%d,0' % (POSTERS.pitch * n)
	up, up_there = slides('0,0', '0,-%d' % DOWN, ROLLING), '%s + $PARAM[at]' % IN_PLACE
	rolls_out = [*[from_there(was(q), slides('0,0', '-' + x(q), ROLLING)) for q in range(1, POSTERS.stops)], *[from_there(place(p) + ' + !' + LIKED, slides('0,0', x(p), ROLLING)) for p in range(1, POSTERS.stops)]]
	w, h = POSTERS.ring[1:]
	return [
		include('L_FoldBack', standing(FOLDS, COMING,
			control('group', goes(FOLDS, 130, slides('0,0', '0,-50', 300)), titles(kept('count'))), hero_left(FOLDS, '0,-60', 100),
			control('group', goes(FOLDS + ' + !' + LIKED, 200, late=40), goes('%s + %s' % (FOLDS, LIKED), 140), from_there(FOLDS, up), *rolls_out, *beside_kept(), *cards(OUT_OF[POSTERS], POSTERS, shown=over_it, ring='!' + LIKED)),
			control('group', vis(LIKED), from_there(FOLDS, up), control('group', goes(FOLDS, 120), plate()),
				control('group', goes(FOLDS, 200, late=40), *[from_there(place(p), slides('0,0', x(p), ROLLING)) for p in range(1, POSTERS.stops)], control('group', *box(20, CARDS), E('include', 'L_CardOne')))),
			control('group', *box(20, CARDS), use('L_RingFrom', where=FOLDS), from_there('%s + !%s' % (FOLDS, IN_PLACE), effect('fade', '100', '0', '120', delay='300')), from_there(FOLDS, up),
				*[from_there(was(q), slides(x(q), '0,0', ROLLING)) for q in range(1, POSTERS.stops)], *[from_there(place(p), slides('0,0', x(p), ROLLING)) for p in range(1, POSTERS.stops)],
				control('group', anim('Conditional', effect('zoom', '100', str(POSTERS.zoom), '1', center='%d,%d' % POSTERS.centre), condition='!Skin.HasSetting(lumen_no_zoom)'), image(10, 10, w, h, 'lumen/' + POSTERS.ring[0]))))),
		include('L_MvRowComes', from_there('%s + !$PARAM[at]' % IN_PLACE, effect('fade', '0', '100', '200', delay='120'), slides('0,80', '0,0', 380, 120), settled(500)), params={'at': 'false'}),
		include('L_MvRowTitle', from_there(up_there, slides('0,%d' % (DOWN - 10), '0,0', ROLLING)), params={'at': 'false'}),
		include('L_MvRowSaid', from_there(up_there, effect('fade', '0', '100', '200', delay='240')), params={'at': 'false'}),
		include('L_MvRowRolls', from_there(up_there, effect('fade', '0', '100', '200', delay='20')), from_there(up_there, slides('0,%d' % DOWN, '0,0', ROLLING)),
			*[from_there('%s + %s + !%s' % (up_there, at(q), LIKED), slides(x(q), '0,0', ROLLING)) for q in range(1, POSTERS.stops)],
			*[from_there('%s + $EXP[L_TripPlace%d]' % (up_there, p), slides('-' + x(p), '0,0', ROLLING)) for p in range(1, POSTERS.stops)], params={'at': 'false'})]


def rest_of(controls, where):
	"""An include's $PARAM[where], written out."""
	def said(e):
		e = copy.copy(e)
		e.attrs = {k: v.replace('$PARAM[where]', where) if isinstance(v, str) else v for k, v in e.attrs.items()}
		e.children = [c if isinstance(c, str) or not hasattr(c, 'children') else said(c) for c in e.children]
		return e
	return [said(c) for c in controls]


def more_leaves(rows):
	"""The page's onunload actions as it is left in those rows, and on the way back to them."""
	turn, back = 'Window.Next(%d)' % TURN, 'String.StartsWith(%s,119)' % WAITS  # not asked before (see CHOSEN)
	to_list = 'Window.Next(%d) + %s + !String.StartsWith(%s,117)' % (LIST, rows[len(CLOSES) + 3:], WAITS)
	owner = 'Container(%d).ListItemAbsolute(0).Property(owner)'
	theirs = lambda a, b: 'String.IsEqual(%s,%s)' % (owner % a, owner % b)  # one film's: its number isn't the page's any more
	first, second, third = MORE
	on = 'Control.HasFocus(%d)'
	nexts = [(second, '%s + %s + %s' % (rows, on % first, theirs(second, first))), (third, '%s + [%s + %s | %s + !%s + %s]' % (rows, on % second, theirs(third, second), on % first, theirs(second, first), theirs(third, first)))]
	aboves = [(first, '%s + %s + %s' % (rows, on % second, theirs(first, second))), (second, '%s + %s + %s' % (rows, on % third, theirs(second, third))), (first, '%s + %s + !%s + %s' % (rows, on % third, theirs(second, third), theirs(first, third)))]
	return [put('way', 'more', '%s + !%s' % (turn, back)), put('way', 'less', '%s + %s' % (turn, back)), put('under', '$ESCINFO[Window(Home).Property(lumen.was.fanart)]', '%s + %s' % (turn, back)),
	        put('way', 'all', to_list), put('turning', '1', to_list), put('under', '$ESCINFO[Window(Home).Property(lumen.movie.fanart)]', to_list),
	        E('onunload', 'ClearProperty(%sscrolled,home)' % KEPT), put('scrolled', '1', rows), put('stage', MORE_ROWS, rows), put('row', POSTERS.name, rows), E('onunload', 'ClearProperty(%sat,home)' % KEPT, condition=rows),
	        *[put(name, value, '%s + Container.Position(%d)' % (rows, p)) for p in range(POSTERS.stops) for name, value in (('at', p), ('from', 'm%d' % p))],
	        put('kind', '$INFO[Container.ListItem.Property(dbtype)]', rows), put('title', '$ESCINFO[Container.ListItemAbsolute(0).Property(row_title)]', rows), put('said', '$ESCINFO[Container.ListItem.Label]', rows), put('saidyear', '$INFO[Container.ListItem.Property(year)]', rows),
	        E('onunload', 'ClearProperty(%snext,home)' % KEPT, condition=rows), *[p for id, cond in nexts for p in (put('next', '$ESCINFO[Container(%d).ListItemAbsolute(0).Property(row_title)]' % id, cond), put('nat', '$INFO[Container(%d).Position]' % id, cond),
	                                                                                                 *[put('n%d' % c, '$ESCINFO[Container(%d).ListItemPosition(%d).Property(poster)]$INFO[Container(%d).ListItemPosition(%d).Property(noposter)]' % (id, c, id, c), cond) for c in range(POSTERS.places)])],
	        E('onunload', 'ClearProperty(%sabove,home)' % KEPT, condition=rows), *[p for id, cond in aboves for p in (put('above', '1', cond), put('uat', '$INFO[Container(%d).Position]' % id, cond),
	                                                                                                  *[put('u%d' % c, '$ESCINFO[Container(%d).ListItemPosition(%d).Property(poster)]$INFO[Container(%d).ListItemPosition(%d).Property(noposter)]' % (id, c, id, c), cond) for c in range(POSTERS.places)])],
	        *keeps('p', POSTERS.places, 'Container', rows)]


FROM_EP = 'String.StartsWith(%s,episode)' % kept('way')  # as WAY('episode'), but not asked before the click that says so (see CHOSEN)
SEASONS, FIRST = 8, 1400  # as many as fit; build_season_row.py


def show_left():
	"""L_ShowLeft: the same of a show's page, with its seasons and episodes; while one of these had the focus, the top was about it."""
	where = '$PARAM[where]'
	there = CLOSES + ' + !' + FROM_EP  # under an episode's page it isn't seen
	plot = '$INFO[Window(Home).Property(lumen.show.plot)]'
	of_show = words(SERIES.facts(), 332, plot, 380, 93, where, 330, 374, fade=130)
	of_show[1].children.append(vis('!' + AIRED))
	of_show.append(words('', 0, plot, 418, 62, where, 0, 374, fade=130)[1])
	of_show[2].children.append(vis(AIRED))
	texts = [e.findtext('label') for e in SERIES.root.iter('control') if e.get('type') == 'label' and 'Container(1152)' in (e.findtext('label') or '')]  # its number and name; its facts
	name, state = (in_text(text, from_kept('f', 0), '_episode') for text in (text.replace('Container(1152).ListItem', 'ListItem') for text in texts))
	of_episode = words(state, 332, '$INFO[%s]' % kept('plot'), 380, 93, where, 330, 374)
	of_episode.append(control('label', *box(40, 250, 1300, 60), E('font', 'L_Search'), E('label', name), goes(where, 90)))
	told = from_kept('s')
	seasons = []
	for i in range(SEASONS):
		chosen = '[%s]' % ' | '.join('String.IsEqual(Window(Home).Property(lumen.show.season_btn),%d)' % (FIRST + 3 * i + k) for k in (0, 2))
		lit_ = '%s + %s' % (had('season'), chosen)
		made['L_TripSeason%d' % i] = [(lit_, 'lumen_focus'), (chosen, 'FF4A4A52'), (None, 'FF2B2B30')]
		made['L_TripSeasonInk%d' % i] = [(lit_, 'FF141418'), (None, 'DDFFFFFF')]
		made['L_TripSeasonCheck%d' % i] = [(lit_, 'lumen/pill_check_fo.png'), (chosen, 'lumen/pill_check_sel.png'), (None, 'lumen/pill_check_nf.png')]
		seasons.append(use('L_TripSeasonPill', c=i))
	look = lambda text, texture, border, colour, cond: control('button', E('width', 'auto'), E('height', 64), E('label', text), E('font', 'L_Menu'), *[E(name, '$VAR[L_TripSeasonInk%s]' % NTH) for name in ('textcolor', 'focusedcolor')], E('textoffsetx', 40), E('aligny', 'center'),
		*[E(name, texture, border=border, colordiffuse=colour) for name in ('texturefocus', 'texturenofocus')], vis(cond))
	pill = include('L_TripSeasonPill', look('$INFO[%s]' % told('label', False), 'lumen/pill.png', '32', '$VAR[L_TripSeason%s]' % NTH, '%s + !%s' % (told('label', True), told('complete', True))),
		look('$INFO[%s][COLOR 00FFFFFF]__[/COLOR]' % told('label', False), '$VAR[L_TripSeasonCheck%s]' % NTH, '32,0,64,0', None, '%s + %s' % (told('label', True), told('complete', True))), params={'c': '0'})
	lit = lambda c: had('e%d' % c)
	elsewhere = '!String.StartsWith(%s,e)' % kept('from')  # the focus isn't in that row, so none of it is dimmed
	episode = card('L_TripEpisode', WIDE, from_kept('e'), had('e' + NTH), True, 'episode', 'String.IsEqual(%s,%s) | %s' % (kept('episode'), NTH, elsewhere), marks=True)
	episodes = cards('L_TripEpisode', WIDE, top=710, shown=lambda c: '!String.IsEmpty(%s)' % kept('e%d.label' % c) + (' + ![%s + %s]' % (OF_EP, lit(c)) if c < WIDE.stops else ''))
	on_episode = '[%s]' % ' | '.join(lit(c) for c in range(WIDE.stops))
	left = [pill, episode, include('L_ShowGoes', standing(where, 360,
		control('group', vis('!' + on_episode), lower_there(where, *of_show), SERIES.copy(lambda top, e: top == 372, goes(where, 130))), control('group', vis(on_episode), lower_there(where, *of_episode)),
		SERIES.copy(lambda top, e: top == 584, goes(where, 130)),
		control('group', goes_down(where), SERIES.button_row()),
		control('group', goes_down(where), control('grouplist', *box(40, 624, 1840, 64), E('orientation', 'horizontal'), E('itemgap', 16), *seasons)),
		control('group', goes_down(where), *episodes)), params={'where': FROM_SHOW}),
		include('L_ShowLeft', use('L_ShowGoes', where=SERIES.home), other_title(SERIES), E('include', 'L_ShowBare', condition=HAS_STYLES), facts_stay(SERIES, '!' + on_episode), E('include', 'L_EpFliesBack'))]
	on_list = '%s + Control.HasFocus(1152)' % there
	return left, [E('onunload', 'SetProperty(%s,1,home)' % OPENS), E('onunload', 'ClearProperty(%sway,home)' % KEPT, condition='!' + FROM_EP), put('under', '$ESCINFO[Window(Home).Property(lumen.show.fanart)]', 'Window.Next(%d) + !%s' % (PERSON, FROM_EP)), *SERIES.focus_kept(there), put('from', 'season', there + ' + ControlGroup(1170).HasFocus()'),
	              *[put('from', 'e%d' % c, '%s + Container(1152).Position(%d)' % (on_list, c)) for c in range(WIDE.stops)], E('onunload', 'ClearProperty(%sto,home)' % KEPT), *[put(name, '$INFO[Container(1152).ListItem.Property(%s)]' % what, on_list) for name, what in (('es', 'season'), ('en', 'episode'))], put('episode', '$INFO[Container(1152).Position]', there),
	              put('plot', '$ESCVAR[L_EpisodePlot]', on_list), *[put('f0.' + what, '$ESCINFO[Container(1152).ListItem.Property(%s)]' % what, on_list) for what in sorted(asked_for['f'])],
	              *[put('s%d.%s' % (i, what), '$ESCINFO[Container(1151).ListItemAbsolute(%d).%s]' % (i, 'Label' if what == 'label' else 'Property(%s)' % what), there) for i in range(SEASONS) for what in sorted(asked_for['s'])],
	              *keeps('e', WIDE.places, 'Container(1152)', there)]


# --- A person's page: from a cast card, and to the titles they are known for ----------------------------------------------------------------------

SOMEONE = Page('Pn', PERSON, 'person', None, 0, 192, 250, 186, 500)
THAT_EPISODE = Page('Ep', EPISODE, 'ep', None, 0, 322, 372, 124, 588)
CARD = 15.5, -6.7, 159, 238.5  # the picture of the cast card with the light, from the card's place; a card is at 20 + 176 n, 740
AT_CARD = lambda k: (20 + 176 * k + CARD[0], 740 + CARD[1])


def photo(*more):
	"""Their photo as the page has it: the small one of the cast row under the large one."""
	w, h = PHOTO[2:]
	return [blank(0, 0, w, h), *[poster(0, 0, w, h, '$INFO[Window(Home).Property(lumen.person.%s)]' % which, none=none) for which, none in (('thumb', NO_PERSON), ('photo', None))], *more]


def photo_ring(*moves_):
	"""The light around the cast card, as large as it is around the photo."""
	s = PHOTO[2] / 150
	return image(*(round(v * s) for v in (-6, -6, 162, 237)), 'lumen/ring_poster.png', None, None, None, *moves_)


def person_left():
	"""L_PersonLeft: on a title's page, what was on the person's. L_PersonLands: on the film's page that Back leads to, the photo goes into its card and
	takes the light with it, and the row closes around it, or comes with it if it has to load again. L_CastParts: on the person's page, the cast row parts around the card the photo comes from. And the page's onunload actions."""
	where, w = '$PARAM[where]', PHOTO[2]
	loaded = '$EXP[L_PersonLoaded]'
	of = lambda name: '$INFO[Window(Home).Property(lumen.person.%s)]' % name
	row_is = 'Container($PARAM[cast])'  # the cast row
	from_cast = lambda what, asked: '%s.ListItemPosition(%s).%s' % (row_is, NTH, 'Label' if what == 'label' else 'Property(%s)' % what)
	here = lambda k: '%s.Position(%s)' % (row_is, k)
	row_there, last = '$PARAM[there]', PEOPLE - 2  # the last card that fits
	# else where Kodi puts the cursor in a row just loaded (lumen/nav.py)
	lands = lambda k: ('%s + %s' % (row_there, here(k)), *(('%s + !%s + %s' % (where, row_there, ('Integer.IsGreaterOrEqual(%s,%d)' if k == last else 'Integer.IsEqual(%s,%d)') % (WAITS_AT, k)),) if k <= last else ()))
	size = '%.2f' % (100 * CARD[2] / w)
	aside = lambda when, c, nth, back: [from_there('%s + Integer.%s(%s,%d)' % (when, test, nth, c),
		*((effect('fade', '0', '100', '180', delay='120'), effect('slide', '%d,0' % by, '0,0', '330', delay='60', **OUT)) if back else (effect('fade', '100', '0', '150'), effect('slide', '0,0', '%d,0' % by, '320', **OUT)))) for test, by in (('IsGreater', -70), ('IsLess', 70))]
	left = [
		person_card('L_TripPersonIn', from_cast, here(NTH)),
		include('L_PersonLeft', standing(where, 360, control('group', goes(where, 130, slides('0,0', '$PARAM[by]', MOVES)),
				control('group', *box(*PHOTO[:2]), vis('!' + WAY('back')), *photo()),
				control('group', E('left', 360), control('label', *box(0, 78, 1500, 100), E('aligny', 'center'), E('font', 'L_Title'), E('label', of('name'))),
					label(0, 192, 1500, 36, 'L_Meta', 'CCFFFFFF', of('meta'), None, None, vis(loaded)),
					control('label', *box(0, 250, 1100, 186), E('aligny', 'top'), E('font', 'L_Plot'), E('textcolor', 'B3FFFFFF'), E('label', of('bio')), vis(loaded)))),
			control('group', goes(where, 110, slides('0,0', '$PARAM[low]', MOVES)), heading(KNOWN_TOP - 50, '$LOCALIZE[31888]'), SOMEONE.button_row(360)),
			control('group', vis('!' + WAY('title')), goes(where, 120, slides('0,0', '0,110', 320)), *cards(OUT_OF[POSTERS], POSTERS, top=KNOWN_TOP))), params={'where': 'false', 'by': '0,-50', 'low': '0,0'}),
		include('L_PersonLands', standing(row_there, COMING,
			*[control('group', *box(20 + 176 * k, 740), *aside(row_there, k, row_is + '.Position', True), from_there('%s + %s' % (row_there, here(k)), effect('fade', '0', '100', '100', delay='300')), use('L_TripPersonIn', c=k, cast='$PARAM[cast]')) for k in range(PEOPLE)]),
			standing(where, COMING, control('group', *box(*PHOTO[:2]), *[from_there(cond, effect('slide', '0,0', '%g,%g' % tuple(b - a for a, b in zip(PHOTO, AT_CARD(k))), str(FLIGHT), **LIFTS)) for k in range(PEOPLE) for cond in lands(k)],
				control('group', from_there(where, effect('zoom', '100', size, str(FLIGHT), center='0,0', **LIFTS)), *photo(photo_ring(from_there(where, effect('fade', '0', '100', '200', delay='60'))))))), params={'where': 'false', 'there': 'false', 'cast': str(CAST)}),
		include('L_CastParts', standing(TO_PERSON, 360, control('group', goes(TO_PERSON, 120), FILM.copy(lambda top, e: top == 690, without=['visible'])),
			*[control('group', *box(20 + 176 * k, 740), vis('!' + had('c%d' % k)), *aside(TO_PERSON, k, kept('castat'), False), use('L_TripPerson', c=k)) for k in range(PEOPLE)]))]
	to_title, there = '[Window.Next(%d) | Window.Next(%d)] + String.IsEmpty(%s)' % (MOVIE, SHOW, WAITS), '[Window.Next(%d) | Window.Next(%d) | Window.Next(home) | Window.Next(%s) | !String.IsEmpty(%s)]' % (MOVIE, SHOW, VIDEOS, WAITS)
	left.append(include('L_SomeoneLeft', use('L_PersonLeft', where=FROM_SOMEONE, by='0,%d' % UP, low='0,%d' % UP)))
	row = 'Container(%d)' % KNOWN
	return left, [E('onunload', 'SetProperty(%s,1,home)' % OPENS), E('onunload', 'SetProperty(%s,1,home)' % EP_OPENS, condition='String.IsEqual(%s,%d)' % (WAITS, EP_CAST)), E('onunload', 'ClearProperty(%sway,home)' % KEPT), put('way', 'title', to_title), put('way', 'back', '!String.IsEmpty(%s)' % WAITS), put('way', 'home', 'Window.Next(home) + String.IsEmpty(%s)' % WAITS),
	              put('stage', KNOWN_FOR, there), put('row', POSTERS.name, there), E('onunload', 'ClearProperty(%sat,home)' % KEPT), put('kind', '$INFO[%s.ListItem.Property(dbtype)]' % row, there),
	              *[put('at', p, '%s + %s.Position(%d)' % (there, row, p)) for p in range(POSTERS.stops)], *SOMEONE.focus_kept(there),
	              *[put('from', 'p%d' % p, '%s + Control.HasFocus(%d) + %s.Position(%d)' % (there, KNOWN, row, p)) for p in range(POSTERS.stops)], *keeps('p', POSTERS.places, row, there)]


def person_moves():
	"""The parts of a person's page as it opens from a cast card, or again from a title's page."""
	comes = lambda *effects: from_there(TO_PERSON, *effects)
	again = lambda *effects: from_there(RETURNS, *effects)
	down = lambda: [again(*from_above()), from_there(FROM_FILES, *from_below())]
	size = '%.2f' % (100 * CARD[2] / PHOTO[2])
	film, episode = '[%s | %s + %s]' % (FILM_OFF, TO_PERSON, WAY('cast')), '%s + %s' % (TO_PERSON, WAY('episode'))
	part = lambda name, *moves_: include('L_Pn' + name, *moves_)
	pressed = '%s + %s' % (TO_PERSON, PRESSED)
	return [
		part('Opens', anim('WindowOpen', effect('fade', '40', '100', '200'), condition='![%s | %s | %s]' % (TO_PERSON, RETURNS, FROM_FILES))),
		part('Photo', *[from_there('%s + %s' % (TO_PERSON, had('c%d' % k)), effect('slide', '%g,%g' % tuple(b - a for a, b in zip(PHOTO, AT_CARD(k))), '0,0', str(FLIGHT), **LIFTS)) for k in range(PEOPLE)], *down()),
		part('Grows', comes(effect('zoom', size, '100', str(FLIGHT), center='0,0', **LIFTS)), from_there(pressed, effect('zoom', DOWN_TO, '100', '240', center='%d,%d' % (PHOTO[2] // 2, PHOTO[3] // 2), **OUT))),
		part('Ring', standing(TO_PERSON, GOING, control('group', goes(TO_PERSON, 160, late=200), photo_ring()))),
		part('Name', comes(effect('fade', '0', '100', '220', delay='100'), slides('-70,0', '0,0', 340, 60), settled(400)), *down()),
		part('Text', comes(effect('fade', '0', '100', '220', delay='160'), slides('0,40', '0,0', 320, 120), settled(440)), *down()),
		part('Button', comes(effect('fade', '0', '100', '200', delay='220'), slides('0,40', '0,0', 300, 180), settled(480)), *down()),
		part('Row', comes(effect('fade', '0', '100', '220', delay='140'), slides('0,110', '0,0', 380, 100), settled(480)), from_there('%s + !%s' % (RETURNS, BACK), *from_above()), from_there(FROM_FILES, *from_below())),
		part('Role', again(effect('fade', '0', '100', '200', delay='240'))),
		part('Trip', standing(BACK, COMING, control('group', row_moves(BACK, True), *cards(IN_OF[POSTERS], POSTERS, 'L_PartIn', top=KNOWN_TOP, ring='true'))), use('L_CastParts'), E('include', 'L_FilesPersonLeft'),
			use('L_FilmGoes', where=film), standing(film, 360, FILM.head(goes_down(FILM_OFF), goes('%s + %s' % (TO_PERSON, WAY('cast')), 140, slides('0,0', '0,-50', 300)))), use('L_FilmPeople', where=FILM_OFF),
			use('L_ShowGoes', where=SHOW_OFF), standing(SHOW_OFF, 360, SERIES.head(goes_down(SHOW_OFF))),
			standing(episode, 360, THAT_EPISODE.head(goes(episode, 140, slides('0,0', '0,-50', 300))), THAT_EPISODE.copy(lambda top, e: top in (262, 522, 658, 662), goes(episode, 110, slides('0,0', '0,-40', 300))),
				*words(THAT_EPISODE.facts(), 322, '$INFO[Window(Home).Property(lumen.ep.plot)]', 372, 124, episode, 292, 342), control('group', goes(episode, 120, slides('0,0', '0,60', 320)), THAT_EPISODE.button_row())))]


def episode_moves():
	"""An episode's page, back from a person's; and L_EpLeaves, which keeps what that page draws and opens it: the actions of a button
	without looks that a click on a cast card gives the focus to. In the click every card of a list is the one clicked, a dialog that closes can't ask its lists,
	and a focus's actions run once the click's have: so the button opens the page too."""
	again = lambda *effects: from_there(EP_AGAIN, *effects)
	opens, close = effect('fade', '0', '100', '200'), effect('fade', '100', '0', '100')
	comes = lambda *effects: from_there(EP_OPENED, *effects)
	over = '[Window.IsActive(%d) | Window.IsActive(home)] + !%s + !$EXP[L_Curtain]' % (SHOW, FROM_EP)
	gives_back = anim('WindowClose', effect('fade', '100', '0', '1'), condition='[%s | %s] + !%s + !$EXP[L_Curtain]' % (over.split(' + ')[0][1:-1], ON_FILES, FROM_EP))
	at_once, sinks = anim('WindowClose', effect('fade', '100', '0', '1'), condition=over), anim('WindowClose', effect('slide', '0,0', '0,70', '100', **OUT), condition=over)  # the page under it draws it from then on
	row = 'Container(%d)' % EP_CAST
	left = [E('onfocus', 'SetProperty(%s,1,home)' % OPENS), put('way', 'episode', None), put('hold', '$INFO[%s.ListItem.Property(person)]' % row, None), put('under', '$ESCINFO[Window(Home).Property(lumen.show.fanart)]', None),
		put('under', '$ESCINFO[Window(Home).Property(lumen.ep.still)]', '!String.IsEmpty(Window(Home).Property(lumen.ep.still))'), put('castat', '$INFO[%s.Position]' % row, None),
		*[put('from', 'c%d' % k, '%s.Position(%d)' % (row, k)) for k in range(PEOPLE - 1)], *keeps('c', PEOPLE, row, None)]
	for e in left:
		e.tag = 'onfocus'
	then = next(i for i in LUMEN.iter('include') if i.get('name') == 'L_PersonOpen')
	said = lambda text: text.replace('$PARAM[id]', str(EP_CAST)).replace('$PARAM[dialog]', 'true')
	left += [E('onfocus', said(a.text), condition=said(a.get('condition'))) for a in then.iter('onclick')]
	return [include('L_EpOpens', anim('WindowOpen', opens, condition='![%s | %s] + !Window.IsVisible(1165)' % (EP_AGAIN, EP_OPENED)), anim('WindowClose', close, condition='!%s + !$EXP[L_Curtain]' % FROM_EP),
			anim('WindowClose', effect('fade', '100', '100', '250'), condition='$EXP[L_Curtain]')),  # Play: it stays until the curtain is there (Includes_LumenCurtain.xml)
		include('L_EpLeaves', *left),
		include('L_EpTop', again(effect('fade', '0', '100', '200', delay='60'), slides('0,-50', '0,0', 340), settled(340))),
		include('L_EpButtons', again(effect('fade', '0', '100', '200', delay='100'), slides('0,50', '0,0', 280, 60), settled(340)), sinks),
		include('L_EpLate', again(effect('fade', '0', '100', '200', delay='140')), comes(effect('fade', '0', '100', '200', delay='140'))),
		include('L_EpArt', again(effect('fade', '0', '100', '300')), from_there('%s + !%s' % (EP_IN, HAD_STILL), effect('fade', '0', '100', '200')), *[from_there(when, effect('fade', '0', '100', '1', delay=str(GROWS - 1))) for when in ('%s + %s' % (EP_IN, HAD_STILL), EP_GROWS)], E('include', 'L_EpArtGrows'), gives_back),
		*row_again('Ep', EP_AGAIN, EP_TO_CAST), *over_show(comes, at_once, sinks, gives_back),
		include('L_EpTrip', use('L_PersonLeft', where=EP_AGAIN), use('L_PersonLands', where=EP_AGAIN, there=EP_TO_CAST, cast=EP_CAST)), *over_home(), *to_show()]


EPISODES_TOP = 710  # their cards on the show's page
AT_EPISODE = lambda p: (20 + WIDE.pitch * p + WIDE.lit[0], EPISODES_TOP + WIDE.lit[1], *WIDE.lit[2:])  # the picture of the one with the focus
EP_FROM = 'epfrom'  # what had the focus on the episode's page: its onunload is too late for this, as it only runs once the page has faded out
LOGO_THERE = 75  # the show's logo is so much smaller there, in %, and as many px lower here
LOGO_Y = 20
HEAD_Y, META_Y, PLOT_Y = 12, 10, 8  # these texts are so many px away from each other
HOME_META, HOME_PLOT = 8, 2  # and on Home so much lower
TITLE_HOME, LOGO_HOME = 70, 106  # Home's title is so much lower than an episode's page has it, its logo about so large, in %
EP_LOGO_H = 170  # of the room for the logo there
ON_BILL = 20 + 76 - 40, CARDS - styles.LIFT + 260 + 170 - 240  # and on a billboard, whose logo is as high (build_row_styles.py bill()), so much further to the right and down
TITLED_TWICE = '[Skin.HasSetting(lumen_original_titles) + Skin.HasSetting(lumen_translated_titles) + !String.IsEmpty(Window(Home).Property(lumen.show.translated))]'  # with the translated one below, 40 px higher


def of_home(*more):
	"""The title of an episode's page, from its place on Home; from a billboard, which has it itself, from there; fact cards have it small, beside the poster."""
	on_top = '![%s | %s] + ' % (styles.has(EPISODES, 'bill'), styles.has(EPISODES, 'facts'))
	return [*[from_there('%s + %s' % (EP_HOME, on_top + when), slides('0,%d' % by, '0,0'), *more) for when, by in (('!' + TITLED_TWICE, TITLE_HOME), (TITLED_TWICE, TITLE_HOME - 40))],
		from_there('%s + %s' % (EP_HOME, styles.has(EPISODES, 'bill')), slides('%d,%d' % ON_BILL, '0,0', MOVES)), from_there('%s + %s' % (EP_HOME, styles.has(EPISODES, 'facts')), *from_below(140))]


def covered_card(c, here, centre, come=OTHERS_COME, stops=None):
	"""The c-th card of a row under an episode's page, as parts(): what the chosen one does, by when it opens and when it closes, and what it does as another one."""
	big = dict(center=centre, **OUT)
	mine = lambda out='', back='': [from_there('%s + %s%s' % (UNDER, here(c), out), effect('zoom', '100', BIG, '280', **big), effect('fade', '100', '0', '152', delay='40')), chosen_comes('%s + %s%s' % (UNCOVERED, here(c), back), big)]
	when = ' + !' + here(c) if c < (stops or WIDE.stops) else ''
	return mine, covered((OTHERS_GO,), (come,), when)


def over_show(comes, at_once, sinks, gives_back):
	"""From an episode's card on its show's page to its own page, which opens over it, and back. The card's picture grows into the page's and shrinks into the
	card again, the texts at the top pass into each other. Both pages are on the screen meanwhile and each draws its
	own parts: the show's do as Window.IsActive(1155) says, UNDER."""
	in_, home_ = lambda *effects: from_there(EP_IN, *effects), lambda *effects: from_there(EP_HOME, *effects)
	tile_ = lambda y, *more: from_there(EP_TILE, slides('%d,%d' % (TILE[0] + 28 - 40, TILE[1] + y - (y - 10 - TITLE_HOME)), '0,0', OVER_T), *more)  # y: where the tile has the bottom of its logo, or the middle of its title, which Home has 10 higher up
	told = from_there('[%s | %s]' % (EP_TILE, EP_FILES), *from_below())  # which the tile, or Kodi's list, doesn't say
	anew = from_there(EP_FILES, *from_below())
	both = lambda of, *effects: of(effect('fade', '0', '100', '160'), *effects, settled(FLIGHT))
	small = str(LOGO_THERE)
	large = '%.2f' % (10000 / LOGO_THERE)
	drifts = lambda by: covered((effect('fade', '100', '0', '160'), slides('0,0', '0,%d' % by)), (effect('fade', '0', '100', '160'), slides('0,%d' % by, '0,0'), settled(FLIGHT)))
	here = lambda p: 'Container(1152).Position(%s)' % p
	own = lambda what, asked: 'Container(1152).ListItemPosition(%s).%s' % (NTH, 'Label' if what == 'label' else 'Property(%s)' % what)
	sides = []
	for c in range(WIDE.places):
		mine, others = covered_card(c, here, middle(WIDE, c, EPISODES_TOP), effect('fade', '0', '100', '120', delay=str(SHRUNK)))
		out, back = '%s + %s' % (UNDER, here(c)), '%s + %s' % (UNCOVERED, here(c))
		if c < WIDE.stops:  # the picture comes out of it, and goes into it, if it has one of its own
			others += [from_there('%s + %s' % (out, HAD_STILL), effect('fade', '100', '0', '120')), from_there('%s + %s' % (back, HAS_STILL), effect('fade', '0', '100', '120', delay=str(SHRUNK))), *mine(' + !' + HAD_STILL, ' + !' + HAS_STILL)]
		sides.append(include('L_EpPart%d' % c, *others, params={'centre': '0,0'}))
	pics, grows_, shrinks = [], [], []
	grown, there_ = '$INFO[Window(Home).Property(lumen.ep.still)]', '$INFO[%s]' % CARD_STILL
	for i, (info_is, place) in enumerate(pictures('L_InfoBackdrop')):
		x, y, w, h = as_one(place)
		way = lambda p: grows((x, y, w, h), AT_EPISODE(p))
		size = lambda p: '%.3f' % (100 * way(p)[0])
		rounded = lambda art, *moves_: control('group', *moves_, control('image', *box(x, y, w, h), E('aspectratio', 'scale', scalediffuse='false'), E('texture', art, background='true', diffuse='lumen/' + WIDE.mask)))
		all_out, part_out = whole_there((x, y, w, h), '%s + %s' % (EP_IN, HAD_STILL), GROWS, **OUT)
		all_back, part_back = whole_there((x, y, w, h), UNCOVERED, FLIGHT, True, **LIFTS)
		pics += [include('L_EpGrows%d' % i, standing('%s + %s' % (EP_IN, HAD_STILL), GROWS, control('group', *[from_there('%s + %s' % (EP_IN, at(p)), effect('zoom', size(p), '100', str(GROWS), center=way(p)[1], **OUT)) for p in range(WIDE.stops)],
				control('group', from_there(EP_IN, effect('fade', '0', '100', '160')), part_out, *still(there_, place)), rounded(there_, from_there(EP_IN, effect('fade', '100', '0', '240', delay='40')), all_out)))),
			include('L_ShShrinks%d' % i, landing(GROWS, hidden(), from_there('%s + !%s' % (UNCOVERED, ON_EPISODE), effect('fade', '100', '0', '200')), control('group', *[from_there('%s + %s + %s' % (UNCOVERED, ON_EPISODE, here(p)), effect('zoom', '100', size(p), str(FLIGHT), center=way(p)[1], **LIFTS)) for p in range(WIDE.stops)],
				control('group', from_there(UNCOVERED, effect('fade', '100', '0', '160', delay='60')), part_back, *still(grown, place)), rounded(grown, from_there(UNCOVERED, effect('fade', '0', '100', '140'), effect('fade', '100', '0', '60', delay='360')), all_back))))]
		grows_ += [E('include', 'L_EpGrows%d' % i, condition=info_is), E('include', 'L_EpCardGrows%d_wide' % i, condition='[%s] + !%s' % (info_is, styles.has(EPISODES)))]
		shrinks.append(E('include', 'L_ShShrinks%d' % i, condition=info_is))
	card_there = card('L_EpisodeHere', WIDE, own, here(NTH), True, 'list_episode')
	return [*sides, *pics, include('L_EpGrows', control('group', at_once, *grows_, E('include', 'L_StyledEpCard', condition=HAS_STYLES))), include('L_ShShrinks', *shrinks), card_there,
		# the episode's page
		include('L_EpBase', comes(effect('fade', '0', '100', '1', delay='299')), gives_back),  # until then the page it opened from is under it
		include('L_EpLogo', in_(effect('zoom', small, '100', str(FLIGHT), center='0,240', **OUT), slides('0,-%d' % LOGO_Y, '0,0')), *of_home(effect('zoom', str(LOGO_HOME), '100', str(FLIGHT), center='0,240', **OUT)), tile_(320, effect('zoom', '%.2f' % (15000 / EP_LOGO_H), '100', str(OVER_T), center='0,240', **OUT)), anew, at_once),
		include('L_EpName', in_(effect('fade', '0', '100', '200', delay='60')), *of_home(), tile_(290), anew, anim('WindowClose', effect('fade', '100', '0', '1'), condition='Window.IsActive(home) + !%s + !$EXP[L_Curtain]' % FROM_EP)),  # Home's is the same text in the same place
		*[include('L_Ep' + name, both(in_, slides('0,%d' % by, '0,0')), both(home_, slides('0,%d' % up, '0,0')), told) for name, by, up in (('Head', -HEAD_Y, 50), ('Meta', META_Y, HOME_META), ('Plot', PLOT_Y, HOME_PLOT))],
		*[include('L_Ep' + name, comes(*from_below())) for name in ('Play', *('Button%d' % k for k in range(1, 5)))],
		include('L_EpLower', comes(*from_below()), sinks),
		include('L_EpFocus', E('onfocus', 'SetProperty(%s%s,$PARAM[id],home)' % (KEPT, EP_FROM)), params={'id': '0'}),
		include('L_EpCastLeft', E('onback', 'SetProperty(%s%s,c$INFO[Container(%d).Position],home)' % (KEPT, EP_FROM, EP_CAST))),
		# the show's
		include('L_ShEpisode', *[E('onclick', do, condition='!$EXP[L_CurtainHolds]') for do in ('SetProperty(%sstill,$ESCINFO[Container(1152).ListItem.Property(thumb)],home)' % KEPT, 'SetProperty(%sat,$INFO[Container(1152).Position],home)' % KEPT, 'SetProperty(%sway,in,home)' % KEPT, 'SetProperty(%s,1,home)' % EP_OPENS)]),
		include('L_ShArt', anim('Conditional', effect('fade', '100', '0', '260'), condition='%s + %s' % (UNDER, HAD_STILL))),
		include('L_ShEpLogo', *covered((effect('fade', '100', '0', '60'),), (effect('zoom', large, '100', str(FLIGHT), center='0,220', **OUT), slides('0,%d' % LOGO_Y, '0,0')))),
		include('L_ShEpName', *covered((effect('fade', '100', '0', '120'),), (effect('fade', '0', '100', '200', delay='60'),))),
		*[include('L_ShEp' + name, *drifts(by)) for name, by in (('Head', HEAD_Y), ('Meta', -META_Y), ('Plot', -PLOT_Y))],
		# the list goes in the second frame, when these cards know which one has the light
		include('L_ShList', from_there(TO_EP, effect('fade', '0', '100', '1', delay=str(GOING - 1))), *covered((effect('fade', '100', '0', '1'),), (effect('fade', '0', '100', '1', delay=str(COMING - 1)),))),
		include('L_ShRing', from_there(TO_EP, effect('fade', '0', '100', '1', delay=str(GOING - 1))), *covered((effect('fade', '100', '0', '1'),), (effect('fade', '0', '100', '1', delay=str(COMING - 1)),))),
		include('L_ShCards', landing(COMING, from_there(UNDER, effect('fade', '0', '100', '1')), row_moves(UNDER), row_moves(UNCOVERED, True), *[control('group', *box(20 + WIDE.pitch * c, EPISODES_TOP, WIDE.pitch, WIDE.height), use('L_EpPart%d' % c), use('L_EpisodeHere', c=c)) for c in range(WIDE.places)])),
		]


class Shown:
	"""The card of an episode in Continue Watching that shows its own picture, the same as its page has behind it: so that grows out of the card, and shrinks into it again.
	Without a style: the wide cards. off: the card's place in the row, by its number; picture: its place in the card; zoom, centre: how the one with the focus is larger."""

	def __init__(self, style=None):
		self.name, self.late, self.title = style.name if style else 'wide', 0, None
		self.stops, self.off = (style.stops, lambda p: (20 + style.off(p)[0], style.top + style.off(p)[1])) if style else (WIDE.stops, lambda p: (20 + WIDE.pitch * p, CARDS))
		self.zoom, self.centre = 100, (0, 0)
		ring = lambda x, y, w, h, texture: image(x, y, w, h, 'lumen/' + texture)
		logo = lambda x, y, w, h, align, aligny: control('image', *box(x, y, w, h), E('aspectratio', 'keep', align=align, aligny=aligny), E('texture', '$INFO[Window(Home).Property(lumen.show.logo)]', background='true'))
		name = lambda x, y, w, h, align, aligny: control('label', *box(x, y, w, h), E('font', 'L_Header'), E('textcolor', 'FFFFFFFF'), E('shadowcolor', '99000000'), E('align', align), E('aligny', aligny), E('label', '$INFO[Window(Home).Property(lumen.show.title)]'), vis('String.IsEmpty(Window(Home).Property(lumen.show.logo))'))
		seen = lambda x, y, w: image(x, y, w, 8, 'lumen/prog/w360_$INFO[Window(Home).Property(lumen.card.percent)].png', None, None, '!String.IsEmpty(Window(Home).Property(lumen.card.percent))')
		if not style:
			self.picture, self.mask, self.zoom, self.centre = (20, 20, *WIDE.picture), WIDE.mask, WIDE.zoom, WIDE.centre
			self.on_it = [logo(40, 135, 200, 70, 'left', 'bottom'), seen(40, 220, 360), ring(10, 10, *WIDE.ring[1:], WIDE.ring[0])]
		elif self.name == 'logo':
			self.picture, self.mask, self.zoom, self.centre = (20, 20, 300, 170), 'mask_logo.png', 105, (170, 100)
			at_ = 50, 45, 240, 120, 'center', 'center'
			self.on_it = [control('image', *box(*self.picture), E('texture', 'lumen/white.png', diffuse='lumen/' + self.mask, colordiffuse='66000000')), logo(*at_), name(*at_), seen(40, 172, 260), ring(10, 10, 320, 190, 'ring_landscape_logo.png')]
		elif self.name == 'bill':  # with too much on it to draw it here as well: the picture comes over the card, which stays that long
			self.picture, self.mask, self.on_it, self.late = (20, 20, 1560, 640), 'mask_bill.png', [], 70
			# but its title goes from the one to the other: there of_home(), and here back
			self.title = [logo(40, 70, 560, 170, 'left', 'bottom'), control('label', *box(40, 100, 1000, 140), E('font', 'L_Title'), E('textcolor', 'FFFFFFFF'), E('aligny', 'bottom'), E('label', '$INFO[Window(Home).Property(lumen.show.title)]'), vis('String.IsEmpty(Window(Home).Property(lumen.show.logo))'))]
		else:
			self.picture, self.mask = (20, 20, styles.OPEN, 330), 'mask_open.png'
			at_ = 46, 210, 330, 110, 'left', 'bottom'
			self.on_it = [logo(*at_), name(*at_), seen(46, 328, 535), ring(10, 10, styles.OPEN + 20, 350, 'ring_landscape_open.png')]

	def grows(self, i):
		"""L_EpCardGrows<i>_<name>, on the page, by the i-th setting of its backdrop, and L_HomeShrinks<i>_<name>, on Home."""
		place = pictures('L_InfoBackdrop')[i][1]
		b = as_one(place)
		x, y, w, h = self.picture
		whole = (x, y - (w * 9 / 16 - h) / 2, w, w * 9 / 16) if w * 9 / 16 >= h else (x - (h * 16 / 9 - w) / 2, y, h * 16 / 9, h)  # the card shows the middle of it
		k = b[2] / whole[2]
		crop = tuple(round(v, 2) for v in (b[0] + (x - whole[0]) * k, b[1] + (y - whole[1]) * k, w * k, h * k))  # what the card shows of it, on the page
		def way(p):
			(left, top), z = self.off(p), self.zoom / 100
			lit = lambda n, at, off: off + self.centre[n] + (at - self.centre[n]) * z
			return grows(b, (lit(0, whole[0], left), lit(1, whole[1], top), whole[2] * z, whole[3] * z))
		size = lambda s: '%.3f' % (100 * s)
		middle_ = lambda p: '%g,%g' % (self.off(p)[0] + x + w / 2, self.off(p)[1] + y + h / 2)
		rounded = lambda art, *moves_: control('group', *moves_, control('image', *box(*crop), E('aspectratio', 'scale', scalediffuse='false'), E('texture', art, background='true', diffuse='lumen/' + self.mask)))
		each = range(self.stops)
		here = lambda p: 'Container(%d).Position(%d)' % (EPISODES, p)
		smaller = [(PRESSED, DOWN_TO), *([('Skin.HasSetting(lumen_no_zoom)', '%.2f' % (10000 / self.zoom))] if self.zoom != 100 else [])]  # as the card was then
		out = lambda p, start, end: from_there('%s + %s' % (EP_GROWS, at(p)), effect('zoom', start, end, str(GROWS), center=way(p)[1], **OUT))
		page, art = '$INFO[Window(Home).Property(lumen.ep.still)]', '$INFO[%s]' % CARD_STILL
		all_out, part_out = whole_there(b, EP_GROWS, GROWS, **OUT)
		all_back, part_back = whole_there(b, UNCOVERED, FLIGHT, True, **LIFTS)
		def with_it(of_card):
			"""What is on the card, larger and larger with its picture."""
			if not all_out:
				return [*[out(p, '100', size(1 / way(p)[0])) for p in each], of_card]
			return [*[out(p, size(way(p)[0]), '100') for p in each], control('group', all_out, control('group', *[anim('Conditional', effect('zoom', '100', size(1 / way(p)[0]), '0', center=way(p)[1]), condition=at(p)) for p in each], of_card))]
		return [include('L_EpCardGrows%d_%s' % (i, self.name), standing(EP_GROWS, GROWS, control('group', *[from_there('%s + %s + %s' % (EP_GROWS, at(p), when), effect('zoom', start, '100', str(GROWS), center=middle_(p), **OUT)) for when, start in smaller for p in each],
				from_there(EP_GROWS, effect('fade', '0', '100', str(self.late))) if self.late else None,
				control('group', *[out(p, size(way(p)[0]), '100') for p in each],
					control('group', from_there(EP_GROWS, effect('fade', '0', '100', '160')), part_out, *still(art, place)), rounded(art, from_there(EP_GROWS, effect('fade', '100', '0', '240', delay='40')), all_out)),
				control('group', goes(EP_GROWS, 110), *with_it(control('group', *[anim('Conditional', effect('slide', '0,0', '%d,%d' % self.off(p), '0'), condition=at(p)) for p in each],
					control('group', anim('Conditional', effect('zoom', '100', str(self.zoom), '0', center='%d,%d' % self.centre), condition='true') if self.zoom != 100 else None, *self.on_it)))) if self.on_it else None))),
			include('L_HomeShrinks%d_%s' % (i, self.name), landing(GROWS + 50, hidden(), control('group', vis('[%s | %s]' % (UNDER, ITS_CARD)),  # it is gone as the focus goes on, instead of beginning again there
				*[from_there('%s + %s + Skin.HasSetting(lumen_no_zoom)' % (UNCOVERED, here(p)), effect('zoom', '100', '%.2f' % (10000 / self.zoom), str(FLIGHT), center=middle_(p), **LIFTS)) for p in each if self.zoom != 100],
				control('group', *[from_there('%s + %s' % (UNCOVERED, here(p)), effect('zoom', '100', size(way(p)[0]), str(FLIGHT), center=way(p)[1], **LIFTS)) for p in each],
					control('group', from_there(UNCOVERED, effect('fade', '100', '0', '160', delay='60')), part_back, *still(page, place)), rounded(page, from_there(UNCOVERED, effect('fade', '0', '100', '140'), effect('fade', '100', '0', '60', delay='390')), all_back)),
				control('group', from_there(UNCOVERED, effect('slide', '0,0', '%d,%d' % ON_BILL, str(FLIGHT), **LIFTS), effect('fade', '100', '0', '60', delay='390')), *self.title) if self.title else None)))]


def beside_it(when=''):
	"""The cards around it: later, once the picture that shrinks is no longer in their way."""
	return [from_there(UNDER + when, OTHERS_GO), from_there('%s%s + !%s' % (UNCOVERED, when, ITS_CARD), OTHERS_COME), from_there('%s%s + %s' % (UNCOVERED, when, ITS_CARD), effect('fade', '0', '100', '120', delay=str(SHRUNK)))]


def chosen_covered(where, big, shows=True, stays=0):
	"""The chosen card of Continue Watching under its episode's page. shows: it can be that its picture grows into the page's: then it only goes, under that, as large as it was, and
	comes once that has shrunk. stays: how long it is there before it goes. where: that it is this one, ' + ...'."""
	if not shows:
		return [*chosen_leaves(UNDER + where, big), chosen_comes(UNCOVERED + where, big)]
	time = 120 if stays else 40  # the picture is over it from the start: it isn't left behind as that goes to a smaller place than the whole page
	gone = effect('fade', '100', '0', str(time), **late(stays)), slides('0,0', '0,%d' % UP, MOVES)  # it doesn't go up with its row
	return [*chosen_leaves('%s%s + !%s' % (UNDER, where, OWN_STILL), big), from_there('%s%s + %s + !%s' % (UNDER, where, OWN_STILL, PRESSED), *gone), from_there('%s%s + %s + %s' % (UNDER, where, OWN_STILL, PRESSED), effect('zoom', DOWN_TO, DOWN_TO, str(time + stays), center=big['center']), *gone),
		chosen_comes('%s%s + !%s' % (UNCOVERED, where, ITS_CARD), big), from_there('%s%s + %s' % (UNCOVERED, where, ITS_CARD), effect('fade', '0', '100', '120', delay=str(SHRUNK + 40)))]  # its ring would be seen inside the picture before


def over_home():
	"""From a card of Continue Watching on Home to its episode's page, by its menu or by OK (Includes_Lumen.xml L_ToEpisode), and back. Home does as for a show's page, but draws its part itself, as it
	stays under this one: what its includes do for that is in home_back() and backdrop(). Here its row."""
	here = lambda p: 'Container.Position(%s)' % p
	sides = []
	for look in LOOKS:
		for c in range(look.places):
			_, others = covered_card(c, here, middle(look, c, CARDS), stops=look.stops)
			mine = chosen_covered(' + ' + here(c), dict(center=middle(look, c, CARDS), **OUT), look is WIDE) if c < look.stops else []
			if look is WIDE:
				others = beside_it(' + !' + here(c) if c < look.stops else '')
			sides.append(include('L_PartUnder_%s%d' % (look.name, c), *mine, *others, params={'centre': '0,0'}))
	return [*sides, *[e for i in range(len(pictures('L_InfoBackdrop'))) for e in Shown().grows(i)],
		include('L_HomeShrinks', *[E('include', 'L_HomeShrinks%d_wide' % i, condition='[%s] + !%s' % (info_is, styles.has(EPISODES))) for i, (info_is, _) in enumerate(pictures('L_InfoBackdrop'))], E('include', 'L_StyledShrinks', condition=HAS_STYLES)),
		include('L_HomeUnder', control('group', vis('$EXP[L_OnRow]'),
		landing(COMING, from_there(UNDER, effect('fade', '0', '100', '1')), row_moves(UNDER), row_moves(UNCOVERED, True),
			*[control('group', vis(focus_on(look)), *cards(IN_OF[look], look, 'L_PartUnder_%s' % look.name, ring='true')) for look in LOOKS]), E('include', 'L_StyledUnder', condition=HAS_STYLES)))]


def to_show():
	"""From an episode's page over Home to its show's, by the button. L_EpToShow: what that button does first. L_ShFromEp: on the show's page, what was on the episode's; its picture is in person_art()."""
	row = 'Container(%d)' % EP_CAST
	keep = [put('way', 'toshow', None), put('from', '1191', None), *keeps('c', PEOPLE, row, None)]
	first = [E('onclick', 'SetProperty(%s,1,home)' % OPENS, condition='Window.IsActive(home)'), *[E('onclick', e.children[0], condition='Window.IsActive(home)') for e in keep]]
	sinks = lambda time, by: goes(TO_SHOW, time, slides('0,0', '0,%d' % by, 320))
	return [include('L_EpToShow', *first), include('L_ShFromEp', standing(TO_SHOW, 360,
		THAT_EPISODE.copy(lambda top, e: top in (522, 658, 662), goes(TO_SHOW, 90)), THAT_EPISODE.copy(lambda top, e: top == 262, goes(TO_SHOW, 160, slides('0,0', '0,-%d' % HEAD_Y))),
		*words(THAT_EPISODE.facts(), 322, '$INFO[Window(Home).Property(lumen.ep.plot)]', 372, 124, TO_SHOW, 322 + META_Y, 372 + PLOT_Y),
		control('group', sinks(120, 60), THAT_EPISODE.button_row()),
		control('group', sinks(120, 110), THAT_EPISODE.copy(lambda top, e: top == 690, without=['visible']), *[control('group', *box(20 + 176 * k, 740), use('L_TripPerson', c=k)) for k in range(PEOPLE)])))]


def person_art():
	"""The backdrops: a person's and a title's are in the same place, so one passes into the other. While the person's isn't known the film's stays."""
	out, lists = [], {name: [] for name in ('L_PnArtUnder', 'L_PersonArt', 'L_EpArtLeft', 'L_ElseArt')}
	passes = lambda where, art, place: standing(where, 340, control('group', goes(where, 300), *still('$INFO[%s]' % art, place)))
	under = kept('under')  # what the page before had there
	for i, (info_is, place) in enumerate(pictures('L_InfoBackdrop')):
		bodies = {'L_PnArtUnder': [passes('[%s + $EXP[L_PersonLoaded] | %s]' % (TO_PERSON, RETURNS), under, place),
				control('group', vis('String.IsEqual(%s,Window(Home).Property(lumen.person.id)) + !$EXP[L_PersonLoaded]' % kept('hold')), anim('Hidden', effect('fade', '100', '0', '400')), *still('$INFO[%s]' % under, place))],
			'L_PersonArt': [passes('[%s | %s | %s]' % (FROM_PERSON, FROM_THEM, EP_AGAIN), 'Window(Home).Property(lumen.person.fanart)', place), passes('[%s | %s]' % (FROM_FILM, TO_ROW), under, place)],
			'L_EpArtLeft': [passes('%s + %s' % (TO_SHOW, HAS_STILL), 'Window(Home).Property(lumen.ep.still)', place)],
			'L_ElseArt': [standing('%s + Window.Previous(%d)' % (ELSE, window), 340, control('group', goes(ELSE, 300), *still('$INFO[Window(Home).Property(lumen.%s.fanart)]' % what, place), dimmed(vis(SCROLLED)) if window == MOVIE else None)) for window, what in ((MOVIE, 'movie'), (SHOW, 'show'), (PERSON, 'person'))]}
		for name, body in bodies.items():
			out.append(include('%s%d' % (name, i), *body))
			lists[name].append(E('include', '%s%d' % (name, i), condition=info_is))
	return [*out, *[include(name, *each) for name, each in lists.items()], include('L_PnArt', from_there('[%s | %s | %s]' % (TO_PERSON, RETURNS, FROM_FILES), effect('fade', '0', '100', '300')))]


# --- Home, on the way back --------------------------------------------------------------------------------------------------------------------

def home_back():
	"""What the parts of Home and of the list do as they open from one of those pages, or Home from the list, and what they draw themselves meanwhile."""
	comes = lambda *effects: from_there(COMES, *effects)
	each = lambda *of_page: [*[from_there(p.back, *effects(p)) for p in (FILM, SERIES) for effects in of_page], from_there(ELSE, *from_above())]
	# back from a page, everything comes from above; from the list, what is below the row that rolls back rises
	rises = lambda cond: [from_there('%s + %s' % (CLOSING, cond), *from_above()), from_there('%s + %s' % (ROLLS, cond), effect('fade', '0', '100', '200', delay='120'), slides('0,80', '0,0', 380, 120), settled(500))]
	either = lambda *of_list: [from_there(CLOSING, *from_above()), from_there(ROLLS, *of_list)]
	# under an episode's page
	up = effect('fade', '100', '0', '120'), slides('0,0', '0,-%d' % UP, MOVES)
	above = covered(up, from_above())
	row = lambda cond: covered(up, from_above(), ' + ' + cond, stays=True)
	drifts = lambda by: covered((effect('fade', '100', '0', '160'), slides('0,0', '0,-%d' % by)), (effect('fade', '0', '100', '160'), slides('0,-%d' % by, '0,0'), settled(FLIGHT)))
	at_once = lambda *back: covered((effect('fade', '100', '0', '1'),), back)
	ours = lambda cond, *effects: from_there(cond, *effects)
	by_itself = '[%s]' % ON_SURPRISE  # that row comes itself, not cards drawn in its place: the ring with it
	focus = 'Control.HasFocus($PARAM[id])'
	here = lambda p: 'Container.Position(%s)' % p
	on_episode = '[%s]' % ' | '.join(had('e%d' % c) for c in range(WIDE.stops))
	waits = [ours('%s + %s' % (COMES, focus), effect('fade', '0', '100', '1', delay=str(COMING - 1))), *covered((effect('fade', '100', '0', '1'),), (effect('fade', '0', '100', '1', delay=str(COMING - 1)),), ' + ' + focus, stays=True)]  # L_StyledIn, L_StyledUnder, L_StyledFromList draw it
	return [
		*parts('L_PartIn', CLOSING, here, back=True, flies=FLIES), *[card(IN_OF[look], look, from_list, here(NTH), '$PARAM[ring]', 'list') for look in LOOKS],
		include('L_HomeOpensElse', from_there('%s + !%s' % (LEFT, COMES), effect('fade', '40', '100', '200'))),
		*[include('L_Home%sBack' % part, comes(*from_above()), *above) for part in ('Bar', 'Clock', 'Gear')],
		include('L_BackHero', from_there('%s + %s' % (CLOSING, ON_SURPRISE), slides('0,-%d' % LOWER, '0,0', MOVES)), from_there(ROLLS, effect('fade', '0', '100', '240', delay='140'), slides('-90,0', '0,0', 380, 60), settled(440))),
		include('L_BackTitle', from_there(ELSE, *from_above()), from_there('%s + %s' % (FROM_MOVIE, SCROLLED), effect('fade', '0', '100', '200', delay='60')), from_there(FROM_MOVIE, slides('0,-40', '0,0', MOVES)), from_there('%s + %s' % (FROM_SHOW, on_episode), slides('0,-90', '0,0', MOVES)),
			*[from_there('%s + $EXP[L_TripLogo]' % when, effect('zoom', size, '100', str(MOVES), center='0,310', **OUT)) for when, size in (('%s + !%s' % (BACK, on_episode), '111'), ('%s + %s' % (FROM_SHOW, on_episode), '72'))],
			*[a for when, by in ((' + !' + TITLED_TWICE, TITLE_HOME), (' + ' + TITLED_TWICE, TITLE_HOME - 40)) for a in covered((effect('fade', '100', '0', '1'),), (slides('0,-%d' % by, '0,0'),), when, stays=True)],
			from_there(UNCOVERED_LOGO, effect('zoom', '%.2f' % (10000 / LOGO_HOME), '100', str(FLIGHT), center='0,310', **OUT))),
		include('L_BackName', *[from_there(when, effect('fade', '0', '100', '1', delay='100')) for when in (COMES + ' + $EXP[L_TripLogo]', UNCOVERED_LOGO)]),  # until its logo is there it would take the logo's place
		include('L_BackTranslated', from_there(UNCOVERED, effect('fade', '0', '100', '160', delay='100'))),  # an episode's page has its name there
		include('L_BackMeta', *each(lambda p: [effect('fade', '0', '100', '80', delay='160'), slides('0,%d' % (p.meta - 330), '0,0', MOVES), settled(MOVES)]), *drifts(HOME_META)),
		include('L_BackPlot', *each(lambda p: [effect('fade', '0', '100', '160'), slides('0,%d' % (p.plot - 374), '0,0', MOVES), settled(MOVES)]), from_there('%s + %s + !%s' % (SERIES.back, AIRED, on_episode), slides('0,%d' % LOWERS, '0,0', MOVES)), *drifts(HOME_PLOT)),
		include('L_RowTitleBack', from_there(CLOSING, *from_above()), ours('%s + !%s + !%s + %s' % (ROLLS, SAME_ROW, ON_BARE, focus), effect('fade', '0', '100', '200', delay='100')), ours('%s + %s + %s' % (ROLLS, ON_BARE, focus), effect('fade', '0', '100', '140', delay='180')), from_there('%s + !%s' % (ROLLS, focus), effect('fade', '0', '100', '200', delay='120'), slides('0,80', '0,0', 380, 120), settled(500)), *above, params={'id': '0'}),
		include('L_RowBack', ours('%s + %s' % (COMES, focus), effect('fade', '0', '100', '1', delay=str(COMING - 1))), *rises('!' + focus),
			*covered((effect('fade', '100', '0', '1'),), (effect('fade', '0', '100', '1', delay=str(COMING - 1)),), ' + ' + focus, stays=True), *row('!' + focus), params={'id': '0'}),  # in the second frame, as L_ShList
		include('L_StyledBack', *waits, from_there('%s + !%s' % (CLOSING, focus), *from_above()), from_there('%s + !%s' % (ROLLS, focus), effect('fade', '0', '100', '200', delay='120'), slides('0,80', '0,0', 380, 120), settled(500)), *row('!' + focus), params={'id': '0'}),
		include('L_RingBack', ours(ROLLS, effect('fade', '0', '100', '1', delay=str(COMING - 1))), from_there('%s + !%s' % (CLOSING, by_itself), effect('fade', '0', '100', '1', delay=str(COMING - 1))), from_there('%s + %s' % (CLOSING, by_itself), *from_above()), *at_once(effect('fade', '0', '100', '1', delay=str(COMING - 1)))),
		include('L_CardsBack', standing('%s + ![%s] + !%s + [%s | $EXP[L_OnRow]]' % (CLOSING, ON_SURPRISE, ON_WALL, BACK), COMING, row_moves(CLOSING, True), *[control('group', vis(focus_on(look)), *(beside_it_now() if look is POSTERS else []), *cards(IN_OF[look], look, 'L_PartIn', shown=(lambda c: None if c else '!' + MOVED) if look is POSTERS else None, ring='true')) for look in LOOKS],
			control('group', vis(LIKE), from_there(CLOSING, OTHERS_COME), *the_one()), E('include', 'L_StyledIn', condition=HAS_STYLES))),
		include('L_JobsBack', *rises('Window.IsActive(home)')),
		# the walls of the Library tab, and what is around them: the wall itself waits until L_WallBack has drawn it on its way
		include('L_WallsBack', ours('%s + %s' % (COMES, ON_WALL), effect('fade', '0', '100', '1', delay=str(COMING - 1))), *rises('!' + ON_WALL)),
		include('L_WallTitleBack', *either(effect('fade', '0', '100', '200', delay='160'))),
		include('L_WallEdgeBack', *either(effect('fade', '0', '100', '200', delay='200'), slides('40,0', '0,0', 300, 200), settled(500))),
		include('L_WallSideBack', *either(effect('fade', '0', '100', '200', delay='60'), slides('-70,0', '0,0', 380, 60), settled(440))),
		# the Surprise page's own parts
		*[include('L_Picks%sBack' % part, from_there(CLOSING, *from_above()), from_there(ROLLS, effect('fade', '0', '100', '200', delay='140'))) for part in ('Tabs', 'Why', 'Open')],
		include('L_PicksRowBack', from_there(CLOSING, *from_above()), from_there(ROLLS, effect('fade', '0', '100', '1', delay=str(COMING - 1))))]


# --- Home and the full list: the row moves on ----------------------------------------------------------------------------------------------------

IN_OF = {look: 'L_CardIn_' + look.name for look in LOOKS}
SAME_ROW = 'String.IsEqual(%s,Window(Home).Property(lumen.list.title))' % kept('title')  # See all; not a card's More like this
ROLLING = 380
DOWN = CARDS - MORE_TOP  # from a film's rows to the list's
EMPTY = '[!Integer.IsGreater(Container(%d).NumItems,0) | %s]' % (LIST_ROW, OTHER)
LOADING = '%s + [Container(%d).IsUpdating | %s]' % (EMPTY, LIST_ROW, OPENING)
TURNING = '!String.IsEmpty(%s)' % kept('turning')  # the list was opened from Home, and its first cards aren't there yet
FROM_ROW = '[%s | %s | %s | %s]' % (stage(ROWS), stage(STYLED), stage(FULL), stage(SURPRISE))  # or from another full list
LOW = PICKS_TOP - CARDS  # how much lower the row of the Surprise page is, under its tabs and buttons
OF_ROW = '[%s | %s]' % (stage(ROWS), stage(STYLED))  # from a row of Home: not from a film's rows, nor from a wall
HOLDS, QUICK, SLOW, EARLY = 77201, 77202, 77203, 77204  # on the list (list_holds()): the chosen card is on its way to the first place, or waits there; until its own way is over; until the list is there; until about half of the list shows
HAD_MOVED, HAD_LIGHT = ('!String.IsEmpty(%s)' % kept(name) for name in ('moved', 'lit'))
ON_ITS_WAY = '!String.IsEmpty(%s)' % kept('soon')  # on Home: Back came while that card still stood for the list's first one
QUICK_ONE, SLOW_ONE, GOES_ON, COMES_HOME, READS, READS_FAR, STANDS, SECOND = range(77205, 77213)  # the same for a card that stays beside its list (like_parts())
WAITED = 'String.IsEqual(%s,waited)' % kept('soon')  # before the list had any cards: Home's picture was still there
SOON = '[String.IsEqual(%s,early) | %s]' % (kept('soon'), WAITED)  # then or before its cards showed, so there is nothing of the list to go
TAKES_OVER = 140  # ms: the chosen card fades out over the list's own first one
ROW_COMES = 420  # ms: by then the list's cards are all there (L_ListRow)


def from_surprise(where, by=None):
	"""What is lower on the Surprise page, on its way up from there to where a list has it."""
	return from_there('%s + %s' % (where, stage(SURPRISE)), slides('0,%d' % (LOW if by is None else by), '0,0', ROLLING))


def to_surprise(by=None):
	"""The same on Home, down to there."""
	by = LOW if by is None else by
	return lowered(by, ON_SURPRISE), from_there('%s + %s' % (ROLLS, ON_SURPRISE), slides('0,-%d' % by, '0,0', ROLLING))


def surprise_parts():
	"""What is on the Surprise page around its row and the words of the title."""
	why = next(c for c in BODY.iter('control') if 'why' in (c.findtext('label') or ''))
	return [*surprise_tabs(), label(40, int(why.findtext('top')), 1600, 40, 'L_Meta', 'E6FFFFFF', '$INFO[%s]' % kept('why')), surprise_buttons(), heading(PICKS_TOP - 50, '$INFO[%s]' % kept('title'))]


def rolls(where, look, place, back=False):
	"""The whole row, from the place(p) of the one with the focus to the first one; back: from there."""
	far = lambda p: '-%d,0' % (look.pitch * p)
	return [from_there('%s + %s' % (where, place(p)), slides(*((far(p), '0,0') if back else ('0,0', far(p))), ROLLING)) for p in range(1, look.stops)]


def hero_left(where, by, time=170, *more):
	"""The words of the one that was left: they go with the row."""
	return hero(*more, goes(where, time, slides('0,0', by, ROLLING)))


def hero(*moves_, of=''):
	"""The words of a title, as they are kept; of: before their names."""
	logo = kept(of + 'logo')
	return control('group', *box(40), *moves_,
		control('image', *box(0, 120, 560, 190), E('aspectratio', 'keep', align='left', aligny='bottom'), E('texture', '$INFO[%s]' % logo, background='true')),
		control('textbox', *box(0, 160, 1000, 150), E('aligny', 'bottom'), E('font', 'L_Title'), E('textcolor', 'FFFFFFFF'), E('label', '$INFO[%s]' % kept(of + 'name')), vis('String.IsEmpty(%s)' % logo)),
		label(0, 330, 1200, 36, 'L_Meta', 'CCFFFFFF', '$INFO[%s]' % kept(of + 'meta')),
		control('label', *box(0, 374, 900, 93), E('aligny', 'top'), E('font', 'L_Plot'), E('textcolor', 'B3FFFFFF'), E('label', '$INFO[%s]' % kept(of + 'plot'))))


def faster(where, time=80):
	"""What is in the way of a billboard or of fact cards, which move over it, is gone sooner."""
	return goes('%s + %s' % (where, BARE_OUT), time)


def list_holds():
	"""L_ListHolds: for how long the chosen card stands for the list's first one. Control.IsVisible of a control says so to the millisecond: it stays visible while it fades out, here from 100 to 100 (build_ring_way.py flags()).
	It holds until the card has come all the way and the list's cards are all there, and not any more once a key has moved the focus. Once it has let go it doesn't hold again: it asks itself.
	settles: the cursor, which Kodi can have put on another title, still has to go to the first one (Custom_1153): neither of those two moves is a key's, and the ring glides there meanwhile."""
	settles = 'String.IsEqual(%s,%d)' % (WAITS, LIST_ROW)
	lasts = lambda time: anim('Hidden', effect('fade', '100', '100', str(time)), reversible='false')
	flag = lambda id, when, *more: control('group', vis(when), *more, id=str(id))
	visible, row = 'Control.IsVisible(%d)'.__mod__, 'Container(%d)' % LIST_ROW
	awaited = lambda whose: '%s + %s + [%s | %s + Integer.IsGreater(%s.NumItems,0)]' % (TURNING, whose, LOADING, settles, row)
	back = WAY('unlike')
	return include('L_ListHolds', flag(QUICK, '%s + %s + !%s' % (UNROLLS, OF_ROW, LIKE), lasts(ROW_COMES)), flag(EARLY, '%s + %s' % (UNROLLS, OF_ROW), lasts(ROW_COMES - 110)), flag(SLOW, awaited(OF_ROW + ' + !' + LIKE), lasts(200)),
		# a card that stays beside its list has the light until it is in its place, whatever key is pressed, and the list is there; if nothing is like it, for good
		flag(QUICK_ONE, '%s + %s' % (UNROLLS, LIKE), lasts(ROLLING + 20)), flag(SLOW_ONE, awaited(LIKE), lasts(60)),
		flag(HOLDS, '%s + [%s | %s] | %s + [%s | %s] + [%s | ![%s.OnNext + !%s] + ![%s.OnPrevious + !%s.Position(0)]] + Control.HasFocus(%d)' % (UNROLLS, OF_ROW, LIKE, visible(HOLDS), ' | '.join(map(visible, (QUICK, SLOW, QUICK_ONE, SLOW_ONE))), NOTHING, visible(QUICK_ONE), row, settles, row, row, LIST_ROW)),
		flag(GOES_ON, '%s + %s' % (LIKE, visible(HOLDS)), lasts(STEP_TIME + 40)),
		# back from another one's: until what stands for the list's cards has come to rest, and the list's own are there with the cursor on the same title
		flag(COMES_HOME, UNLIKES, lasts(COMING)), flag(READS, '%s + [%s | %s]' % (back, LOADING, settles), lasts(40)), flag(READS_FAR, '%s + %s + !String.IsEmpty(Window(Home).Property(lumen.nav.first))' % (back, settles), lasts(340)),
		flag(STANDS, '%s | %s + [%s]' % (UNLIKES, visible(STANDS), ' | '.join(map(visible, (COMES_HOME, READS, READS_FAR))))),
		flag(SECOND, MOVED))


def list_card():
	"""L_ListCard: that card, over all others, until the list has one in its place, which is under it by then and isn't seen before (L_ListFirst). So there is one light and one card at any moment."""
	shapes = Shape.of_look(POSTERS), Shape.of_look(WIDE)
	return [one_poster('L_CardOne', from_kept('po', ''), 'kept_one'), include('L_ListFirst', anim('Conditional', effect('fade', '100', '0', '0'), condition='Control.IsVisible(%d) + !%s' % (HOLDS, LIKE))),
		include('L_ListCard', control('group', vis('!{0} + Control.IsVisible({1}) | {0} + {2}'.format(LIKE, HOLDS, UNROLLS)), anim('Hidden', effect('fade', '100', '0', str(TAKES_OVER)), reversible='false', condition='!' + LIKE), anim('Hidden', effect('fade', '100', '100', str(ROLLING + 20)), reversible='false', condition=LIKE),
			*[control('group', vis('[%s | %s | %s] + %s' % (stage(ROWS), stage(FULL), stage(SURPRISE), is_a(look))), from_surprise(UNROLLS) if look is WIDE else None, *shape.opens(from_kept(look.name[0] + 'o', ''), 'kept_o' + look.name)) for look, shape in zip(LOOKS, shapes)], E('include', 'L_StyledToCard', condition=HAS_STYLES)))]


# --- More like this of a card: it stays at the left, as what its list is about, and the list runs beside it ------------------------------------------------

BESIDE = 220 + 56  # so much further on is the list: the card, and a gap. Its row has six whole posters then, not seven
STEP_TIME = 220  # ms: the light from that card to the first of the list
BESIDE_IT = 'Window(Home).Property(lumen.list.ref.%s)'
NOTHING = '%s + !Container(%d).IsUpdating + Integer.IsEqual(Container(%d).NumItems,0) + !%s' % (LIKE, LIST_ROW, LIST_ROW, OPENING)  # is like it
PLATE, EDGE = (26, CARDS + 6, 248, 358), 16  # under that card; and how wide is the edge over which what passes under it fades


def plate(*moves_):
	return image(*PLATE, 'lumen/card_like.png', None, None, None, *moves_)


def switched(cond, on, off, when=None):
	"""While cond holds, on; as it stops, off. Each from its own start, and neither backwards."""
	return [anim('Conditional', *on, condition=cond, reversible='false'), anim('Conditional', *off, condition=when or '!' + cond, reversible='false')]


def hides():
	"""The list's own parts, while others stand for them."""
	return [anim('Conditional', effect('fade', '0', '0', '0'), condition=STOOD, reversible='false')]


def further(cond, moved):
	"""Where such a list's row is, at once: further on, or a card back from there."""
	return [anim('Conditional', effect('slide', '0,0', '%d,0' % by, '0'), condition=when) for by, when in ((BESIDE, cond), (-POSTERS.pitch, '%s + %s' % (cond, moved)))]


def beside_kept():
	"""The posters of the list that was left."""
	return further(LIKED, HAD_MOVED)


def beside_it_now():
	return further(LIKE, MOVED)


def over_it(c):
	"""The first is under the card that stays, once the row has moved."""
	return None if c else '![%s + %s]' % (LIKED, HAD_MOVED)


def from_beside(where):
	"""To the first place, for what started in such a row: how much further on than in another one that was."""
	return [from_there('%s + %s + %s' % (where, LIKED, when), slides('%d,0' % by, '0,0', ROLLING)) for by, when in ((BESIDE, '!' + HAD_MOVED), (BESIDE - POSTERS.pitch, HAD_MOVED))]


def the_one():
	"""The card that stays, on its plate."""
	return [plate(), control('group', *box(20, CARDS), E('include', 'L_CardBeside'))]


def list_goes(alone=False):
	"""On a wall of the Library tab, back from a list: its posters. alone: no card there takes the one that stayed, so that goes too."""
	return [control('group', goes('%s + !%s' % (ROLLS, LIKED), 200, slides('0,0', '110,0', 320), late=30), goes('%s + %s' % (ROLLS, LIKED), 140), *beside_kept(), *cards(OUT_OF[POSTERS], POSTERS, shown=over_it, ring='!' + LIKED)),
		control('group', vis(LIKED), goes(ROLLS, 120), plate()), *([control('group', vis(LIKED), goes(ROLLS, 140), *box(20, CARDS), E('include', 'L_CardOne'))] if alone else [])]


def lit_one(*inside):
	"""As large as a card with the focus, at 20, 20."""
	return control('group', anim('Conditional', effect('zoom', '100', str(POSTERS.zoom), '0', center='%d,%d' % POSTERS.centre), condition='!Skin.HasSetting(lumen_no_zoom)'), *inside)


def like_expressions():
	"""MOVED: a row with the focus in seven places has one too many now. In its last place it stands a card further back, which looks as if it had scrolled by one, and stays there until the focus is in its first
	place: so the light has six. It asks itself (SECOND), so it says the same in the picture in which the focus moves."""
	visible, place = 'Control.IsVisible(%d)'.__mod__, 'Container(%d).Position(%%s)' % LIST_ROW
	last = {}
	for w, h in fit_screens.SHAPES if WIDER else [(1920, 1080)]:
		last.setdefault((1900 + (w - 1920) // 2) // POSTERS.pitch - 1, []).append('String.IsEqual(Skin.AspectRatio,%d:%d)' % (w, h))
	at_last = ' | '.join('[%s] + %s' % (' | '.join(shapes), place % p) for p, shapes in last.items()) if WIDER else place % POSTERS.stops.__sub__(1)
	return [E('expression', what, name=name) for name, what in (('L_Like', '[%s + %s]' % (ASKS, ON_LIST)),
		('L_LikeMoved', '[%s + [%s | [%s | %s + !String.IsEmpty(%s)] + !%s]]' % (LIKE, at_last, visible(SECOND), STOOD, kept('a.moved'), place % 0)),
		('L_LikeLit', '[%s + [%s | %s]]' % (LIKE, UNROLLS, visible(HOLDS))), ('L_LikeSteps', '[%s + !%s + !%s + %s]' % (LIKE, UNROLLS, visible(HOLDS), visible(GOES_ON))),
		('L_LikeStood', '[%s | %s]' % (UNLIKES, visible(STANDS))))]


def like_art():
	"""Back from such a list: the picture of the title that was left comes over that of the one in the list."""
	first = lambda name, of: [E('include', '%s%d' % (name, h), condition=cond) for h, (cond, _) in enumerate(pictures('L_Backdrop'))]
	return [control('group', vis(STOOD), from_there('%s + !%s' % (UNLIKES, HAD_LIGHT), effect('fade', '0', '100', '300')), *first('L_LikeArt', 'a.')), standing(UNLIKES, 340, control('group', goes(UNLIKES, 300), *first('L_ArtStays', '')))]


def like_parts():
	"""L_LikeBeside: that card, over the row, and the edge in which the row fades before it. It comes as the card that was chosen has rolled there, whatever drew that until then (list_card(), Home's rows and walls), has
	the light until the list is there, and then its plate. L_GlideLike: the ring of its row. L_LikeRow: the row itself. L_LikeFirst: the first of the list is as the others until the light comes. L_LikeBack: Back to
	the list before, in the same window (Custom_1149): that one's cards are Lumen's until Kodi has read it again, as it was (nav.py _unlike), and the card that stayed goes to its place among them."""
	set_, pitch, n_of = 1172, POSTERS.pitch, range(1, POSTERS.stops - 1)
	visible, row = 'Control.IsVisible(%s)'.__mod__, 'Container(%d)' % LIST_ROW
	told = lambda what, asked: (asked_for.setdefault('ref', {}).setdefault(what, True), ('!String.IsEmpty(%s)' if asked else '%s') % BESIDE_IT % what)[1]
	one = one_poster('L_CardBeside', told, 'beside', bar=False)
	no_zoom = ' + !Skin.HasSetting(lumen_no_zoom)'
	big = dict(center='%d,%d' % POSTERS.centre)
	shrunk = '%.3f' % (10000 / POSTERS.zoom)
	over = lambda cond: '%s + [%s]' % (UNROLLS, cond)
	rolled = ' | '.join(stage(s) for s in (ROWS, STYLED, FULL, MORE_ROWS, WALLED, SURPRISE))
	ring = lambda *more: image(10, 10, *POSTERS.ring[1:], 'lumen/' + POSTERS.ring[0], None, None, *more)
	beside = include('L_LikeBeside', control('group', *box(0, -home.ROWS_TOP), vis(LIKE),
		control('group', from_there(UNROLLS, effect('fade', '0', '100', '1', delay=str(ROLLING - 40))), image(0, CARDS + 2, 20 + BESIDE, 366, 'lumen/white.png', 'FF000000'), image(20 + BESIDE, CARDS + 2, EDGE, 366, 'lumen/edge_like.png')),
		control('group', from_there(over(rolled), effect('fade', '0', '100', '1', delay=str(ROLLING))), from_there('%s + ![%s]' % (UNROLLS, rolled), effect('fade', '0', '100', '200', delay='60')),
			from_there(BACK, effect('fade', '0', '100', '1', delay=str(COMING - 1))), from_there(UNLIKES, effect('fade', '0', '100', '200', delay='80')), E('include', 'L_LikeHome'),
			plate(*switched(ON_IT, [effect('fade', '0', '0', '0')], [effect('fade', '0', '100', str(STEP_TIME))], STEPS)),
			control('group', *box(20, CARDS), control('group', *switched(ON_IT + no_zoom, [effect('zoom', str(POSTERS.zoom), str(POSTERS.zoom), '0', **big)], [effect('zoom', str(POSTERS.zoom), '100', str(STEP_TIME), **big, **OUT)], STEPS + no_zoom),
				E('include', 'L_CardBeside'), ring(ON_IT)))),
		control('group', vis('%s + !%s' % (NOTHING, visible(QUICK_ONE))), anim('Visible', effect('fade', '0', '100', '240', delay='100')),
			label(50 + BESIDE, 720, 1500, 44, 'L_Header', 'FFFFFFFF', '$LOCALIZE[31389]'), label(50 + BESIDE, 768, 1500, 40, 'L_Meta', '99FFFFFF', '$LOCALIZE[31390]'))))
	# the ring, as L_GlideRing's (Includes_Lumen.xml), but by where the focus is beside that card, and not before it has the light: so it goes from there to wherever a key has taken the focus meanwhile
	steps = lambda step: [use(step, at='!%s + [[$EXP[L_At%d]] | [$EXP[L_At%d]] + !%s]' % (ON_IT, n + 1, n, MOVED), by='%d,0' % pitch, time='180') for n in n_of]
	look = lambda: use('L_RingLook', w=POSTERS.ring[1], h=POSTERS.ring[2], texture=POSTERS.ring[0], zoom=POSTERS.zoom, center=big['center'], mid='130,185')
	around, here = '%s | %s' % (visible('76%d1' % set_), visible('76%d2' % set_)), '%s + Control.HasFocus(%d) + Integer.IsGreater(%s.NumItems,0)' % (LIKE, LIST_ROW, row)
	settled = '[%s | %s | %s]' % (visible('76%d4' % set_), ON_IT, STEPS)  # as it comes from that card it glides, however soon
	glides = include('L_GlideLike', use('L_ArriveFlags', set=set_, shown=here), control('group', *box(20 + BESIDE, 40), vis(here), anim('Visible', effect('fade', '0', '100', '100'), condition='![%s | %s]' % (ON_IT, STEPS), reversible='false'),  # from the card that stayed it comes as it was
		*switched(ON_IT, [effect('fade', '0', '0', '0')], [slides('-%d,0' % BESIDE, '0,0', STEP_TIME)], STEPS), use('L_WrapList', set=set_, next=row + '.OnNext', prev=row + '.OnPrevious', first=row + '.Position(0)'),
		control('group', vis('![%s]' % around), *steps('L_GlideStep'), control('group', vis(settled), look())),
		control('group', vis('![%s | %s]' % (settled, around)), *steps('L_SnapStep'), look()),
		control('group', use('L_WrapStart', set=set_, x='16'), look()), control('group', *steps('L_EndStep'), control('group', use('L_WrapEnd', set=set_, x='16'), look()))))
	scroll = lambda *ends: effect('slide', *ends, '300', **OUT)  # as the list's own
	moved = '-%d,0' % pitch
	runs = include('L_LikeRow', anim('Conditional', effect('slide', '0,0', '%d,0' % BESIDE, '0'), condition=LIKE), *switched(MOVED, [scroll('0,0', moved)], [scroll(moved, '0,0')]), *hides())
	first = [include('L_LikeFirst', *switched(ON_IT + no_zoom, [effect('zoom', shrunk, shrunk, '0', **big)], [effect('zoom', shrunk, '100', str(STEP_TIME), **big, **OUT)], STEPS + no_zoom)),
		include('L_LikeFirstDark', control('image', *box(20, 20, *POSTERS.picture), E('texture', 'lumen/white.png', diffuse='lumen/' + POSTERS.mask, colordiffuse='47000000'), vis('[%s | %s]' % (ON_IT, STEPS)), *switched(ON_IT, [effect('fade', '100', '100', '0')], [effect('fade', '100', '0', str(STEP_TIME))], STEPS)))]
	# back to the list before. a...: what it had on the screen
	at_a = lambda p: 'String.IsEqual(%s,%d)' % (kept('a.at'), p)
	a_moved = '!String.IsEmpty(%s)' % kept('a.moved')
	ways = [*[(pitch * p, at_a(p)) for p in range(1, POSTERS.stops)], (BESIDE, LIKE), (-pitch, a_moved)]  # how far from the first place its card is
	there = lambda: [anim('Conditional', effect('slide', '0,0', '%d,0' % by, '0'), condition=when) for by, when in ways]
	comes = include('L_LikeHome', *[from_there('%s + %s' % (UNLIKES, when), slides('%d,0' % -by, '0,0', ROLLING)) for by, when in ways])
	from_ring = include('L_RingFrom', *[from_there('$PARAM[where] + %s + !%s + [%s + !%s%s]' % (LIKED, HAD_LIGHT, at(v), HAD_MOVED, ' | %s + %s' % (at(v + 1), HAD_MOVED) if v < POSTERS.stops - 1 else ''), slides('%d,0' % (BESIDE + pitch * v), '0,0', ROLLING)) for v in range(POSTERS.stops)], params={'where': 'false'})
	back = include('L_LikeBack', control('group', vis(STOOD),
		standing(UNLIKES, 180, control('group', goes(UNLIKES, 130), titles(kept('count')), heading(home.ROWS_TOP - 10, '$INFO[%s]' % kept('title'))), control('group', vis('!' + HAD_LIGHT), hero(goes(UNLIKES, 120))),
			control('group', goes(UNLIKES, 140), *beside_kept(), *cards(OUT_OF[POSTERS], POSTERS, shown=over_it, ring='false')), control('group', vis('!' + HAD_LIGHT), goes(UNLIKES, 120), plate())),
		control('group', from_there(UNLIKES, effect('fade', '0', '100', '200', delay='80')), E('include', 'L_LikeHome'), *further(LIKE, a_moved),
			*cards('L_CardBefore', POSTERS, shown=lambda c: '!%s%s' % (at_a(c), '' if c else ' + ![%s]' % a_moved) if c < POSTERS.stops else None)),
		control('group', *there(), E('include', 'L_LikeHome'), control('group', *box(20, CARDS), lit_one(control('group', from_there('%s + !%s%s' % (UNLIKES, HAD_LIGHT, no_zoom), effect('zoom', shrunk, '100', str(ROLLING), **big, **OUT)), E('include', 'L_CardOne'))),
			control('group', use('L_RingFrom', where=UNLIKES), lit_one(ring()))))))
	# the one beside a list that gives way to another one's
	goes_too = include('L_LikeGone', standing('%s + %s' % (UNROLLS, LIKED), 200, control('group', *box(0, -home.ROWS_TOP), goes(UNROLLS, 160), *rolls(UNROLLS, POSTERS, at), *[from_there('%s + %s' % (UNROLLS, when), slides('0,0', '%d,0' % -by, ROLLING)) for by, when in ((BESIDE, '!' + HAD_MOVED), (BESIDE - pitch, HAD_MOVED))],
		plate(), blank(40, CARDS + 20, *POSTERS.picture), poster(40, CARDS + 20, *POSTERS.picture, '$INFO[%s]' % kept('old.poster'), none=NO_POSTER))))
	art = [include('L_LikeArt%d' % h, *still('$INFO[%s]' % kept('a.art'), of_home)) for h, (_, of_home) in enumerate(pictures('L_Backdrop'))]
	return [*like_expressions(), one, *art, beside, glides, runs, *first, comes, from_ring, card('L_CardBefore', POSTERS, from_kept('a'), 'false', False, 'before'), back, goes_too, include('L_LikeHides', *hides())]


def list_moves():
	"""The list's own parts, what it draws of Home as the row moves on, and grey cards until its own are there; and Home's as the row comes back."""
	art = lambda: [E('include', 'L_ArtStays%d' % h, condition=cond) for h, (cond, _) in enumerate(pictures('L_Backdrop'))]
	stays = [include('L_ArtStays%d' % h, *still('$INFO[%s]' % kept('art'), of_home)) for h, (_, of_home) in enumerate(pictures('L_Backdrop'))]
	away = []  # how each fades: those before the chosen one leave the screen, those after it make way. Home's chosen one is drawn by itself (list_card())
	for c in range(max(look.places for look in LOOKS)):
		stops = range(max(look.stops for look in LOOKS))
		one = lambda places, time, wait: from_there('%s + [%s]' % (UNROLLS, ' | '.join(at(p) for p in places)), effect('fade', '100', '0', time, delay=wait)) if places else None
		mine = c < len(stops)
		away.append(include('L_PartAway%d' % c, one([p for p in stops if p > c], '160', '120'), one([p for p in stops if p < c], '200', '40'),
			from_there('%s + %s + %s' % (UNROLLS, at(c), PRESSED), effect('zoom', DOWN_TO, '100', '240', center='$PARAM[centre]', **OUT)), vis('![%s + %s]' % (FROM_ROW, at(c))) if mine else None, params={'centre': '0,0'}))
		if c < WIDE.places:  # the others of a wide one
			for name, where, here, back in (('L_WideAway', UNROLLS, at, False), ('L_WideComes', ROLLS, lambda p: 'Container.Position(%s)' % p, True)):
				away.append(include('%s%d' % (name, c), *others_go(where, back), *follows(where, c, here, WIDE.stops, 1, Shape.of_look(WIDE).closes_by, back), vis('!' + here(c)) if c < WIDE.stops else None, params={'centre': '0,0'}))
	of_film, of_home = stage(MORE_ROWS), '!' + stage(MORE_ROWS)
	down = from_there('%s + %s' % (UNROLLS, of_film), slides('0,-%d' % DOWN, '0,0', ROLLING))  # a film's rows are higher up
	old = [control('group', vis(is_a(look)), down if look is POSTERS else from_surprise(UNROLLS), *rolls(UNROLLS, look, at), *(from_beside(UNROLLS) if look is POSTERS else []), *cards(OUT_OF[look], look, 'L_PartAway' if look is POSTERS else 'L_WideAway', shown=over_it if look is POSTERS else None)) for look in LOOKS]
	grey = [control('group', *box(20 + POSTERS.pitch * c, CARDS), from_there(UNROLLS, effect('fade', '0', '100', '200', delay=str(110 + 30 * c)), slides('130,0', '0,0', 340, 110 + 30 * c)), vis('!' + TURNING) if not c else None,  # a card of Home waits in the first place
		masked(POSTERS, 'lumen/white.png', '1FFFFFFF')) for c in range(POSTERS.places)]
	grey_beside = [control('group', *box(20 + BESIDE + POSTERS.pitch * c, CARDS), from_there(UNROLLS, effect('fade', '0', '100', '200', delay=str(60 + 30 * c))), masked(POSTERS, 'lumen/white.png', '1FFFFFFF')) for c in range(POSTERS.places - 1)]
	stays_while = '[%s | %s + [%s | %s + %s]]' % (UNROLLS, TURNING, LOADING, LIKE, EMPTY)
	lasting = lambda: [anim('Hidden', effect('fade', '100', '0', '200', delay='220'), condition='!' + LIKE), anim('Hidden', effect('fade', '100', '100', str(ROLLING + 20)), condition=LIKE)]
	here = lambda p: 'Container.Position(%s)' % p
	was = lambda q, by: from_there('%s + %s + !%s' % (ROLLS, at(q), LIKED), slides(*by, ROLLING))
	under = [include('L_ArtUnder%d' % i, *[p for place in [of_info] for p in still('$INFO[%s]' % kept('under'), place)]) for i, (_, of_info) in enumerate(pictures('L_InfoBackdrop'))]
	old_title = heading(home.ROWS_TOP - 10, '$INFO[Window(Home).Property(lumen.list.title)]')
	wide = Shape.of_look(WIDE)
	all_ = [*Shape.shared(), *stays, *under, *away, list_holds(), *list_card(), *like_parts(), one_poster('L_CardHere', told_by('Container.ListItem'), 'here_one'),
		# what was behind Home's title goes as the list has one to show
		include('L_ListArtLeft', control('group', vis('%s + %s' % (stays_while, of_home)), anim('Hidden', effect('fade', '100', '0', '300'), reversible='false'), *art()), *like_art(),
			standing('%s + %s' % (UNROLLS, of_film), 340, control('group', goes(UNROLLS, 300), *[E('include', 'L_ArtUnder%d' % i, condition=cond) for i, (cond, _) in enumerate(pictures('L_InfoBackdrop'))], dimmed()))),
		include('L_ListArtBack', standing('%s + !%s' % (ROLLS, SOON), 340, control('group', goes(ROLLS, 300), *art())), standing('%s + %s' % (ROLLS, SOON), 200, control('group', from_there(ROLLS, effect('fade', '30', '0', '200')), *art()))),
		include('L_ListOpens', anim('WindowOpen', effect('fade', '40', '100', '200'), condition='![%s | %s | %s]' % (UNROLLS, BACK, UNLIKES))),
		include('L_ListCountBack', from_there(BACK, *from_above()), from_there(UNROLLS, effect('fade', '0', '100', '200', delay='160'), slides('0,-40', '0,0', 300, 160), settled(460)), from_there(UNLIKES, effect('fade', '0', '100', '200', delay='130')), anim('Visible', effect('fade', '0', '100', '200'))),
		include('L_ListHero', anim('Conditional', effect('fade', '100', '0', '200'), effect('slide', '0,0', '60,0', '300', tween='cubic', easing='in'), condition='%s + %s + !%s' % (EMPTY, TURNING, LIKE)), from_there(UNROLLS, effect('fade', '0', '100', '200', delay='160')),
			# the words of the card that stays are there until its list has some
			*switched('[%s + %s + %s]' % (EMPTY, TURNING, LIKE), [effect('fade', '0', '0', '0')], [effect('fade', '0', '100', '200', delay='110')]), *hides()),
		include('L_LikeHero', control('group', vis('%s + %s + %s' % (stays_while, LIKE, FROM_ROW)), anim('Hidden', effect('fade', '100', '0', '120'), reversible='false'), hero(from_there('%s + %s' % (UNROLLS, BARE_OUT), effect('fade', '0', '100', '200', delay='160')), from_surprise(UNROLLS, LOWER))),
			control('group', vis(STOOD), from_there('%s + !%s' % (UNLIKES, HAD_LIGHT), effect('fade', '0', '100', '200', delay='110')), hero(of='a.'))),
		include('L_ListRow', anim('Conditional', effect('fade', '100', '0', '200'), condition=EMPTY), from_there(UNROLLS, effect('fade', '0', '100', '200', delay=str(ROW_COMES - 200))), down),
		include('L_ListTitle', from_there(UNLIKES, effect('fade', '0', '100', '200', delay='100')), from_there('%s + %s + %s' % (UNROLLS, of_film, SAME_ROW), slides('0,-%d' % (DOWN - 10), '0,0', ROLLING)), from_there('%s + %s + %s' % (UNROLLS, BARE_OUT, SAME_ROW), slides('0,-%d' % styles.LIFT, '0,0', ROLLING)),
			from_there('%s + !%s + !%s' % (UNROLLS, BARE_OUT, SAME_ROW), effect('fade', '0', '100', '200', delay='100')), from_there('%s + %s + !%s' % (UNROLLS, BARE_OUT, SAME_ROW), effect('fade', '0', '100', '160', delay='200'))),
		include('L_ListTurns', E('include', 'L_WallLeftToList', condition=A_WALL), control('group', vis(LOADING), anim('Hidden', effect('fade', '100', '0', '250')), control('group', down, control('group', vis('!' + LIKE), E('include', 'L_SkelPulse'), *grey), control('group', vis(LIKE), E('include', 'L_SkelPulse'), *grey_beside))),
			control('group', vis('%s | %s + %s' % (UNROLLS, TURNING, LOADING)), *lasting(), *old, E('include', 'L_StyledToList', condition=HAS_STYLES), E('include', 'L_WallToList', condition=A_WALL)),
			standing('%s + %s' % (UNROLLS, of_home), ROLLING, use('L_HomeTops', where=UNROLLS), control('group', faster(UNROLLS), use('L_HomeSinks', where=UNROLLS, by='0,60')), control('group', vis('!%s + !%s' % (BARE_OUT, LIKE)), hero_left(UNROLLS, '-90,0')),
				control('group', vis(stage(SURPRISE)), goes(UNROLLS, 130), *surprise_parts()),
				control('group', vis('!%s + !%s' % (SAME_ROW, stage(SURPRISE))), goes(UNROLLS, 130), faster(UNROLLS), lowered(-styles.LIFT, BARE_OUT), heading(home.ROWS_TOP - 10, '$INFO[%s]' % kept('title')))),
			standing('%s + %s' % (UNROLLS, of_film), 300, *more_goes(UNROLLS, control('group', goes(UNROLLS, 100), more_said())))),
		# back on Home. Before the list was there nothing of it goes, only the card that had been chosen
		include('L_RollBack', standing(ROLLS, COMING,
			control('group', vis('!' + SOON), control('group', goes(ROLLS, 130, slides('0,0', '0,-50', 300)), titles(kept('count'))), control('group', goes('%s + %s' % (ROLLS, ON_BARE), 90), hero_left(ROLLS, '90,0'))),
			control('group', vis('!%s + !%s + !%s' % (SAME_ROW, ON_BARE, SOON)), goes(ROLLS, 130), old_title), control('group', vis(ON_BARE), goes(ROLLS, 90), old_title),
			control('group', vis('!%s + [%s | $EXP[L_OnStyledRow]]' % (SOON, ' | '.join(focus_on(look) for look in LOOKS))), goes('%s + %s + !%s' % (ROLLS, focus_on(POSTERS), LIKED), 200, late=40), goes('%s + [%s | ![%s]]' % (ROLLS, LIKED, focus_on(POSTERS)), 140), E('include', 'L_StyledPostersGo', condition=HAS_STYLES),
				*beside_kept(), *[was(q, ('0,0', '-%d,0' % (POSTERS.pitch * q))) for q in range(1, POSTERS.stops)], *[from_there('%s + %s + %s + !%s' % (ROLLS, focus_on(look), here(p), LIKED), slides('0,0', '%d,0' % (look.pitch * p), ROLLING)) for look in LOOKS for p in range(1, look.stops)],
				*cards(OUT_OF[POSTERS], POSTERS, shown=lambda c: '[%s | %s | !%s]%s' % (focus_on(POSTERS), LIKED, at(c), '' if c else ' + ' + over_it(c)), ring='!' + LIKED)),
			control('group', vis(LIKED), goes(ROLLS, 120), plate()),
			control('group', vis(focus_on(POSTERS)),
				control('group', *rolls(ROLLS, POSTERS, here, back=True), E('include', 'L_FromListPlace'),
					control('group', from_there(ROLLS, effect('fade', '0', '100', '200', delay='20')), *cards(IN_OF[POSTERS], POSTERS)),
					control('group', *[anim('Conditional', effect('slide', '0,0', '%d,0' % (POSTERS.pitch * p), '1'), condition=here(p)) for p in range(1, POSTERS.stops)],
						control('group', *box(20, CARDS), control('group', anim('Conditional', effect('zoom', '100', str(POSTERS.zoom), '1', center='%d,%d' % POSTERS.centre), condition='!Skin.HasSetting(lumen_no_zoom)'),
							control('group', vis('[%s | %s]' % (ON_ITS_WAY, LIKED)), E('include', 'L_CardHere')), control('group', use('L_RingFrom', where=ROLLS), image(10, 10, POSTERS.ring[1], POSTERS.ring[2], 'lumen/' + POSTERS.ring[0]))))))),
			control('group', vis(ON_SURPRISE), from_there(ROLLS, effect('fade', '0', '100', '200', delay='120')), *[heading(PICKS_TOP - 50, '$VAR[L_Surprise%sRow]' % of, vis(home.ON_PICKS[media])) for media, of in (('movie', 'Movies'), ('tv', 'Shows'))]),
			control('group', vis(focus_on(WIDE)), *to_surprise(), control('group', *rolls(ROLLS, WIDE, here, back=True), E('include', 'L_FromListPlace'), *cards(IN_OF[WIDE], WIDE, 'L_WideComes')),
				*wide.comes_back(told_by('Container.ListItem'), 'here_o' + WIDE.name, here)),
			E('include', 'L_StyledFromList', condition=HAS_STYLES)))]
	return all_ + parts_made()


def pictures(name):
	"""A backdrop's pictures by its setting: [(condition, [what L_BackdropPicture gets])]. From Includes_Lumen.xml, L_Backdrop and L_InfoBackdrop."""
	out = {}
	found = lambda name: next(i for i in LUMEN if i.tag == 'include' and i.get('name') == name).find('definition').findall('include')
	for i in found(name):
		inner = i if i.get('content') == 'L_BackdropPicture' else found(i.get('content'))[0]
		out.setdefault(i.get('condition'), []).append({p.get('name'): p.get('value') for p in inner.findall('param') if p.get('name') != 'art'})
	return list(out.items())


def still(art, group):
	return [control('image', *box(*as_one([p])), E('aspectratio', 'scale', scalediffuse='false'), E('texture', art, background='true', flipy=p.get('flip'), diffuse='lumen/' + p['mask'])) for p in group]


def as_one(group):
	"""The place of a backdrop's picture (Small has a mirrored strip on top): x, y, w, h."""
	return tuple(int(group[0][k]) for k in ('left', 'top', 'width', 'height'))


def grows(a, b):
	"""From one place to another, both 16:9: the zoom of a picture that is in its own place at 100: about the point that stays."""
	s = b[2] / a[2]
	centre = tuple((b[k] - s * a[k]) / (1 - s) for k in (0, 1)) if abs(s - 1) > .001 else (0, 0)
	return s, '%.2f,%.2f' % centre


def whole_there(place, where, time, back=False, start=None, **ease):
	"""On a screen of another shape a page shows a part of its picture, of which a card has it all: so what comes out of the card grows a little more than the page's place says, about as much as
	Z_full... is there (fit_screens.py), and the page's part of it, over that, comes from as much less. For the one and for the other; back: into the card; start: turns(), for what is under a dialog."""
	if not WIDER or place[0] + place[2] != SCREEN_W:
		return None, None
	of = '_%d_%d_%d_%d' % place
	one = lambda a, z: (start or from_there)(where, effect('zoom', *((z, a) if back else (a, z)), str(time), center='Z_x%s,Z_y%s' % (of, of), **ease))
	return one('100', 'Z_full' + of), one('Z_part' + of, '100')


def backdrop():
	"""The picture, which goes from Home's place to the page's, by the settings of both. L_HomeArt, on the page: Home's under the page's. L_InfoArt: the page's
	own, and over it L_ArtEdge: a full page's picture is dark at its left and its bottom, not black, which shows on the way. On Home L_PageArt and
	L_HomePictureBack."""
	out, lists = [], {name: [] for name in ('L_HomeArt', 'L_InfoArt', 'L_EpArtGrows', 'L_ArtEdge', 'L_EpArtEdge', 'L_PageArt', 'L_HomePictureBack')}
	overs = []
	for h, (home_is, of_home) in enumerate(pictures('L_Backdrop')):
		for i, (info_is, of_info) in enumerate(pictures('L_InfoBackdrop')):
			a, b = as_one(of_home), as_one(of_info)
			(up, centre), (down, back) = grows(a, b), grows(b, a)
			full = b[2] == SCREEN_W
			zoom = lambda start, end, middle: effect('zoom', '%.3f' % (100 * start), '%.3f' % (100 * end), str(GROWS), center=middle, **OUT) if start != end else None
			waits = 380 if full else 160  # one that covers the other only has to be there; from a larger one to a smaller, its rim goes with it
			rims = edges(a[1] > 0) if full else []
			parts_ = {
				'L_HomeArt': [standing(FOLDS, 340, control('group', goes(FOLDS, 300), *still('$INFO[%s]' % kept('art'), of_home))), standing(FROM_HOME, waits + 200, control('group', from_there(FROM_HOME, effect('fade', '100', '0', '200', delay=str(waits)), zoom(1, up, centre)), *still('$INFO[%s]' % kept('art'), of_home)),
					image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', '99000000', None, home.PAGE % 'search' + ' + ' + stage(ROWS), goes(FROM_HOME, 200))), E('include', 'L_OverTileGoes%d' % i), E('include', 'L_FilesArt%d' % i)],
				'L_InfoArt': [from_there(FROM_HOME, effect('fade', '0', '100', '260'), zoom(down, 1, back)), E('include', 'L_OverGrows%d' % i), E('include', 'L_FilesGrows%d' % i), E('include', 'L_WallGrows%d' % i, condition=A_WALL), from_there('[%s | %s | %s | %s | %s]' % (FROM_PERSON, FROM_THEM, FROM_FILM, TO_ROW, FOLDS), effect('fade', '0', '100', '300'))],
				'L_EpArtGrows': [from_there('%s + !%s' % (EP_HOME, OWN_STILL), effect('fade', '0', '100', '260'), zoom(down, 1, back)), E('include', 'L_EpOverGrows%d' % i), E('include', 'L_FilesEpGrows%d' % i)],
				'L_EpArtEdge': [standing('%s + !%s' % (EP_HOME, OWN_STILL), GROWS, control('group', goes(EP_HOME, GROWS), *rims))] if full else [],
				'L_ArtEdge': [*([standing(FROM_HOME, GROWS, control('group', goes(FROM_HOME, GROWS), *rims)), E('include', 'L_FilesEdge')] if full else [])],
				'L_PageArt': [standing(there, 540, control('group', from_there(there, effect('fade', '100', '0', '200', delay='340' if not a[1] else '140'), zoom(1, down, back)), E('include', 'L_BareArt', condition=HAS_STYLES),
					*still('$INFO[Window(Home).Property(lumen.%s.fanart)]' % p.what, of_info), dimmed(vis(SCROLLED)) if p is FILM else None,
					control('group', from_there(there, effect('fade', '0', '100', '100')), *rims) if full else None)) for p in (FILM, SERIES) for there in ['%s + !%s' % (p.back, ON_WALL)]] + [E('include', 'L_OverPage%d' % i), E('include', 'L_OverPageEp%d' % i), control('group', vis('Window.IsActive(home) + !' + ON_LIBRARY), landing(540, hidden(), control('group', vis('[%s | !%s]' % (UNDER, ITS_CARD)), anim('Visible', effect('fade', '0', '100', '1', delay='600'), condition=UNCOVERED), control('group', from_there(UNCOVERED, effect('fade', '100', '0', '200', delay='340' if not a[1] else '140'), zoom(1, down, back)),
					E('include', 'L_BareArtUnder', condition=HAS_STYLES), E('include', 'L_EpLast%d' % i),
					control('group', from_there(UNCOVERED, effect('fade', '0', '100', '100')), *rims) if full else None))))],  # L_HomeShrinks in place of it when it goes into its card. The focus that goes on just then doesn't bring it back: it only comes once all of this is gone
				'L_HomePictureBack': [from_there(BACK, effect('fade', '0', '100', '200'), zoom(up, 1, centre)), *covered((effect('fade', '100', '0', '200', delay='100'), zoom(1, up, centre)), (effect('fade', '0', '100', '200'), zoom(up, 1, centre)))]}
			if not h:
				overs += tile_pictures(i, b, of_info, rims)
			for name, body in parts_.items():
				if not body:
					continue
				out.append(include('%s%d%d' % (name, h, i), *body))
				lists[name].append(E('include', '%s%d%d' % (name, h, i), condition='[%s] + [%s]' % (home_is, info_is)))
	out += [include('L_EpLast%d' % i, *[control('group', vis(has), *still('$INFO[Window(Home).Property(lumen.%s)]' % art, of_info)) for has, art in ((HAS_STILL, 'ep.still'), (HAS_STILL[1:], 'show.fanart'))]) for i, (_, of_info) in enumerate(pictures('L_InfoBackdrop'))]
	lists['L_HomePictureBack'].append(from_there('[%s + !%s | %s | %s]' % (ROLLS, WAITED, UNROLLS, ELSE), effect('fade', '0', '100', '300')))
	return [*overs, *out, *[include(name, *each) for name, each in lists.items()],
	        include('L_InfoOpens', anim('WindowOpen', effect('fade', '40', '100', '200'), condition='![%s | %s | %s | %s | %s]' % (OPENED, FROM_THEM, TO_ROW, FOLDS, TO_SHOW)))]


def edges(top):
	"""Black that softens a full picture's left and bottom edges, and its top one where Home's picture isn't at the top of the screen."""
	return [image(0, 0, 400, SCREEN_H, 'lumen/grad_left.png'), image(0, SCREEN_H - 300, SCREEN_W, 300, 'lumen/grad_bottom.png'),
	        control('image', *box(0, 0, SCREEN_W, 300), E('texture', 'lumen/grad_bottom.png', flipy='true')) if top else None]


# --- The Overview's tile Continue ----------------------------------------------------------------------------------------------------------------

OVER_T = 380  # as library_trip.py's T: the tiles go to their sections in this time
TILE = 40, library.FIRST_Y, library.CONTINUE_W, library.FIRST_H
AS_WIDE = TILE[0], TILE[1] + (TILE[3] - TILE[2] * 9 / 16) / 2, TILE[2], TILE[2] * 9 / 16  # its picture, whole: it shows the middle of it


def tile_art(*more):
	"""The tile's picture, with the dark that is over it, as build_library_tab.py has it."""
	of = lambda texture, **attrs: control('image', *box(*TILE), E('aspectratio', 'scale', scalediffuse='false') if 'background' in attrs else None, E('texture', texture, diffuse='lumen/mask_tile.png', **attrs))
	return [of('$VAR[L_OverPicture]', background='true'), of('lumen/bill_left.png'), of('lumen/grad_bottom.png')]


def tile_pictures(i, b, of_info, rims):
	"""The picture, from the tile to the page's place b, and back. L_OverTileGoes: the tile's, there from the first frame on, under the page's own (L_OverGrows), which only comes once the edges it has and the tile hasn't are near the screen's; L_OverPage, on
	Home: the page's under the tile's (over_back())."""
	(up, centre), (down, back) = grows(AS_WIDE, b), grows(b, AS_WIDE)
	size = lambda start, end, middle: effect('zoom', '%.3f' % (100 * start), '%.3f' % (100 * end), str(OVER_T), center=middle, **OUT)
	goes_too = lambda name, where: include(name % i, standing(where, OVER_T, control('group', goes(where, 100, size(1, up, centre), late=280), *tile_art())))
	grows_too = lambda name, where: include(name % i, from_there(where, effect('fade', '0', '100', '180', delay='170'), size(down, 1, back)))
	lands_too = lambda name, where: include(name % i, control('group', from_there(where, effect('fade', '0', '100', '80'), size(up, 1, centre)), *tile_art()))
	return [grows_too('L_OverGrows%d', FROM_OVER), goes_too('L_OverTileGoes%d', FROM_OVER), grows_too('L_EpOverGrows%d', EP_TILE), goes_too('L_EpTileGoes%d', EP_TILE),
		include('L_OverPage%d' % i, *[standing(there, OVER_T, control('group', from_there(there, effect('fade', '100', '0', '100'), size(1, down, back)), *still('$INFO[Window(Home).Property(lumen.%s.fanart)]' % p.what, of_info), dimmed(vis(SCROLLED)) if p is FILM else None,
			control('group', from_there(there, effect('fade', '0', '100', '100')), *rims) if rims else None)) for p in (FILM, SERIES) for there in ['%s + Window.Previous(%d)' % (TO_OVER, p.window)]]),
		include('L_OverPageEp%d' % i, control('group', vis('Window.IsActive(home) + ' + ON_LIBRARY), landing(OVER_T, hidden(), control('group', from_there(UNCOVERED, effect('fade', '100', '0', '100'), size(1, down, back)), E('include', 'L_EpLast%d' % i),
			control('group', from_there(UNCOVERED, effect('fade', '0', '100', '100')), *rims) if rims else None)))),
		lands_too('L_OverTileBack%d', TO_OVER), lands_too('L_OverTileBackEp%d', UNCOVERED)]


def tile_ring():
	"""The ring around the tile, as library_trip.py ring(): its corners, and lines between them."""
	c, thick, out = library.RING_CORNER, library.RING_LINE, library.RING_OUT
	x, y, w, h = TILE[0] - out, TILE[1] - out, TILE[2] + 2 * out, TILE[3] + 2 * out
	corner = lambda right, low: control('image', *box(x + right * (w - c), y + low * (h - c), c, c), E('texture', 'lumen/ring_tile_corner.png', **({'flipx': 'true'} if right else {}), **({'flipy': 'true'} if low else {})))
	return control('group', *[corner(right, low) for right in (0, 1) for low in (0, 1)], *[image(x + right * (w - thick), y + c, thick, h - 2 * c, 'lumen/white.png') for right in (0, 1)],
		*[image(x + c, y + low * (h - thick), w - 2 * c, thick, 'lumen/white.png') for low in (0, 1)])


def tile_words(line, step, *moves_):
	"""What the tile says, but for its title."""
	x, y = TILE[:2]
	return control('group', *moves_, label(x + 28, y + 22, 500, 40, 'L_Header', 'FFFFFFFF', library.CONTINUE), label(x + 28, y + 338, 840, 36, 'L_Meta', 'FFFFFFFF', line),
	               control('image', *box(x + 28, y + 390, 480, 8), E('texture', 'lumen/prog/%s.png' % step), vis('!String.IsEmpty(%s)' % step[6:-1])))


def over_to_page():
	"""From the tile to the page, and back. The other tiles go while the click waits for the tile to dip (build_library_tab.py GOES): the page, which would have to draw all of them, opens without."""
	info = lambda what: '$INFO[Container(%d).ListItem.%s]' % (library.TOP_ONE, what)
	x, y = TILE[0] + 28, TILE[1]
	comes = lambda *effects: from_there(TO_OVER, *effects)
	ring = lambda *moves_: control('group', *moves_, tile_ring())  # it doesn't fly: it goes with the tile, and comes again with it
	logo = lambda where, title, h: from_there(where, slides('%d,%d' % (40 - x, 310 - title - (y + 320)), '0,0', OVER_T), effect('zoom', '%.2f' % (100 * h / 150), '100', str(OVER_T), center='%d,%d' % (x, y + 320), **OUT))
	name = lambda where, title, h: from_there(where, slides('%d,%d' % (40 - x, 280 - title - (y + 290)), '0,0', OVER_T))
	art = lambda name: [E('include', '%s%d' % (name, i), condition=info_is) for i, (info_is, _) in enumerate(pictures('L_InfoBackdrop'))]
	goes_too = lambda where: [tile_words('$INFO[%s]' % kept('tileline'), '$INFO[%s]' % kept('tilestep'), goes(where, round(.3 * OVER_T))), ring(goes(where, 130))]

	def comes_too(where, *pages):
		"""What the tile says and its ring. pages: (when it is this one, how much further down its title is on Home, the room for its logo)."""
		return [tile_words(info('Property(line)'), info('Property(step)'), from_there(where, effect('fade', '0', '100', str(round(.45 * OVER_T)), delay=str(round(.4 * OVER_T))))),
			control('image', *box(x, y + 170, 440, 150), E('aspectratio', 'keep', align='left', aligny='bottom'), E('texture', info('Property(clearlogo)'), background='true'), *[logo(*p) for p in pages]),
			control('label', *box(x, y + 250, 840, 80), E('font', 'L_Title'), E('textcolor', 'FFFFFFFF'), E('aligny', 'center'), E('label', info('Property(name)')), *[name(*p) for p in pages]),
			ring(from_there(where, effect('fade', '0', '100', '160', delay=str(OVER_T - 160))))]
	return [var('L_OverPicture', [('Window.IsActive(%d)' % MOVIE, '$INFO[Window(Home).Property(lumen.movie.fanart)]'), ('Window.IsActive(%d) | Window.IsActive(%d)' % (SHOW, EPISODE), '$INFO[Window(Home).Property(lumen.show.fanart)]'), (None, info('Property(fanart)'))]),
		include('L_OverLeft', standing(FROM_OVER, GOING, use('L_HomeTops', where=FROM_OVER), *goes_too(FROM_OVER))),
		# an episode's page is a dialog over Home, which so moves its bar and the other tiles itself. Its tile is gone at once: the page draws it. Back, Home draws all of it
		include('L_EpTile', *art('L_EpTileGoes')), include('L_EpTileLeft', standing(EP_TILE, GOING, *goes_too(EP_TILE))),
		include('L_OverBack', standing(TO_OVER, COMING, *art('L_OverTileBack'), *comes_too(TO_OVER, *[('%s + Window.Previous(%d)' % (TO_OVER, p.window), p.title, p.logo_h) for p in (FILM, SERIES)])),
			control('group', vis(ON_LIBRARY), landing(COMING, hidden(), *art('L_OverTileBackEp'), *comes_too(UNCOVERED, (UNCOVERED, TITLE_HOME, EP_LOGO_H))))),
		include('L_OverGoBack', comes(effect('fade', '0', '100', '1', delay=str(COMING - 1))), from_there(ELSE, effect('fade', '0', '100', '200', delay='80')),
			*covered((effect('fade', '100', '0', '0'),), (effect('fade', '0', '100', '1', delay=str(COMING - 1)),))),
		include('L_OverBeside', comes(effect('fade', '0', '100', str(round(.55 * OVER_T)), delay=str(round(.2 * OVER_T))), slides('$PARAM[by]', '0,0', OVER_T)), from_there(ELSE, effect('fade', '0', '100', '200', delay='80')))]


# --- The rows of Movies and TV Shows with another look -------------------------------------------------------------------------------------------

STYLE_ANIMS = 'L_PosterAhead', 'L_CardSettle', 'L_LogoPicture', 'L_Lights', 'L_OpenWords', 'L_BillWords', 'L_CardPressed'  # nothing of a card standing still
NAMELESS = '!String.IsEmpty(%s)'


def told_by(of):
	"""from_kept(), from_list(): the card with the focus of a list, or one of its others."""
	told = lambda what, asked: '%s.%s' % (of, 'Label' if what == 'label' else 'Property(%s)' % what)
	told.of, told.label = of + '.Property(', of + '.Label'  # shared()
	return told


def as_told(elements, told, place):
	"""A card's markup with what told() says of it."""
	def said(e):
		if e.attrs.get('type') == 'progress':
			return progress(e, told)
		asks = [c for c in e.children if getattr(c, 'tag', '') == 'visible' and c.children == ['ListItem.Property(extra)']]
		if asks:  # whether it has any is kept of every card, or the next one without would have those of the last one
			told('extra', True)
		extra = bool(asks)
		was, of_extras[0] = of_extras[0], of_extras[0] or extra
		there = lambda text: in_text(text, told, place).replace('!!String.IsEmpty(', 'String.IsEmpty(')
		e.attrs = {k: there(v) if isinstance(v, str) else v for k, v in e.attrs.items()}
		e.children = [there(c) if isinstance(c, str) else said(c) if hasattr(c, 'children') else c for c in e.children]
		of_extras[0] = was
		return e
	return [said(e) for e in elements]


TRIP = ''  # Includes_LumenTrip.xml, which Kodi always has; the other files are the looks' (styled()), by their names
PARTS = {}  # {(the file, such a part's markup): the include it is in}
new_parts = []  # includes that no file has yet


def shared(xml, told, place, file, name):
	"""A part of a card (build_row_styles.py apart()) that is drawn on the way to the full list and on the way back: written once, with what says of which card it is as parameters, as Kodi keeps all of these files in
	its memory. place: a name for where it is, and name: for the part. file: TRIP or a look's name, for which one has it."""
	markup = lambda: [d for c in ET.fromstring('<r>%s</r>' % xml) for d in drawn(c)]
	written = as_told(markup(), told, '%s_%s' % (place, name))  # for what it asks for too, and its variables
	size = lambda e: 1 + len(e.attrs) + sum(size(c) if hasattr(c, 'attrs') else 1 for c in e.children)
	if sum(map(size, written)) < 40:
		return written
	mine = dict(made)
	body = as_told(markup(), lambda what, asked: ('!String.IsEmpty(%s)' if asked else '%s') % ('$PARAM[label]' if what == 'label' else '$PARAM[of]%s)' % what), '$PARAM[at]')
	made.clear()
	made.update(mine)
	text = '\n'.join(line for e in body for line in e.lines())
	given = {k: v for k, v in (('of', told.of), ('label', told.label), ('at', '%s_%s' % (place, name))) if '$PARAM[%s]' % k in text}
	has_it = next((at for at in (TRIP, file) if (at, text) in PARTS), None)
	if has_it is None:
		has_it = file
		PARTS[file, text] = 'L_TripPart%d' % len(PARTS)
		new_parts.append(include(PARTS[file, text], *body, params={k: '' for k in given}))
	return [use(PARTS[has_it, text], **given)]


def parts_made():
	"""The includes that shared() made since the last time."""
	out = list(new_parts)
	new_parts.clear()
	return out


def morphs(where, own, other, back=False):
	"""What is drawn in the place own (x, y, w, h) goes from there to the place other, each of its sides evenly with the others; back: from there. Kodi zooms across and down by themselves, about the point that stays."""
	effects, centre, size = [], [0, 0], [100, 100]
	for k in (0, 1):
		s = other[k + 2] / own[k + 2]
		if abs(s - 1) > 1e-4:
			centre[k], size[k] = (other[k] - s * own[k]) / (1 - s), 100 * s
		elif other[k] != own[k]:
			far = '%d,0' if not k else '0,%d'
			ways = '0,0', far % (other[k] - own[k])
			effects.append(slides(*(reversed(ways) if back else ways), ROLLING))
	if size != [100, 100]:
		ways = '100,100', '%.3f,%.3f' % tuple(size)
		effects.append(effect('zoom', *(reversed(ways) if back else ways), str(ROLLING), center='%.2f,%.2f' % tuple(centre), **OUT))
	return [from_there(where, *effects)] if effects else []


def others_go(where, back):
	"""The rest of a row with wide cards, as one of them closes, and as one opens."""
	return [from_there(where, effect('fade', '0', '100', '160', delay='80'))] if back else [goes(where, 160, late=40)]


def follows(where, c, here, stops, lines, by, back):
	"""The c-th card of a row, when it is right of the chosen one, goes with that one's right edge: by so much. here(p): that is in place p."""
	before = [p for p in range(stops) if p // lines < c // lines]
	ways = '0,0', '%d,0' % by
	return [from_there('%s + [%s]' % (where, ' | '.join(here(p) for p in before)), slides(*(reversed(ways) if back else ways), ROLLING))] if before and by else []


class Shape:
	"""The card that a full list is opened with, between its place in a row of Home and that of the list's first poster: it becomes one. Its right edge closes as it travels, with the picture squeezed to it, as in a row of
	Unfold (build_row_styles.py turn_includes()); its own poster comes over it from the left, its words go first; and its ring gets as small, its line as thick as it was. Back, the list's poster opens into the card, the
	same way round. It can't be seen through, and is over all other cards, until what it became is there (list_card()). The places here are on the page, with the card in the first place of its row; travels() adds the rest."""
	POSTER, RING = (40, CARDS + 20, 220, 330), (30, CARDS + 10, 240, 350)  # the list's first, but for how much larger the one with the focus is
	SHADOW = lambda x, y, w, h: (x - 40, y - 14, w + 80, h + 80)
	CORNER, LINE = 32, 4  # of the ring: build_ring_way.py

	def __init__(self, name, top, places, ring, zoom, centre, middle, side=0):
		"""places: where the card is in its row, for each of its places that can have the focus; ring: left, width and height, in the card; side: of the strip with a Top 10's number, in the ring too."""
		self.name, self.top, self.places, self.side = name, top, places, side
		self.file = TRIP if name in (look.name for look in LOOKS) else name
		x, w, h = ring
		self.ring, self.picture = (30 + x, top + 10, w, h), (40 + x + side, top + 20, w - 20 - side, h - 20)
		self.zoom, self.centre = zoom / 100, (20 + x + centre[0], top + centre[1])
		self.middle = '%d,%d' % (20 + middle[0], top + middle[1])
		self.closes_by = round(POSTERS.lit[2] - self.picture[2] * self.zoom)  # how far its right edge goes, for the cards after it

	@classmethod
	def of_look(cls, look):
		return cls(look.name, CARDS, [(look.pitch * p, 0) for p in range(look.stops)], (0, *look.ring[1:]), look.zoom, look.centre, (20 + look.picture[0] // 2, 20 + look.picture[1] // 2))

	@classmethod
	def of_style(cls, style):
		x, w, h, _, _, zoom, centre = style.rings[style.name]
		return cls(style.name, style.top, [style.off(p) for p in range(style.stops)], (x, w, h), zoom, tuple(map(int, centre.split(','))), tuple(map(int, style.middle.split(','))), style.strips.get(style.name, 0))

	def grown(self, where, back):
		"""The card with the focus is larger, by so much about one point in the row and by another about another one in the list."""
		ends = [(POSTERS.zoom / 100, (20 + POSTERS.centre[0], CARDS + POSTERS.centre[1])), (self.zoom, self.centre)]
		(z1, c1), (z0, c0) = reversed(ends) if back else ends  # as it ends, and as it starts: that is the first one of what is as large as at the end
		k, off = z0 / z1, [b + (a * (1 - z0) - b) / z1 for a, b in zip(c0, c1)]
		at_start = effect('zoom', '%.3f' % (100 * k), '100', str(ROLLING), center='%.2f,%.2f' % tuple(o / (1 - k) for o in off), **OUT) if abs(k - 1) > 1e-4 else slides('%.2f,%.2f' % tuple(off), '0,0', ROLLING) if any(abs(o) > .01 for o in off) else None
		grows_ = '!Skin.HasSetting(lumen_no_zoom)'
		return [anim('Conditional', effect('zoom', '100', '%g' % (100 * z1), '0', center='%d,%d' % c1), condition=grows_) if z1 != 1 else None, from_there('%s + %s' % (where, grows_), at_start) if at_start else None]

	def travels(self, where, was, back):
		"""From its place in the row, which was(p) says, to the list's; or back."""
		out = []
		for p, (x, y) in enumerate(self.places):
			if x or y:
				if back:
					out.append(anim('Conditional', effect('slide', '0,0', '%d,%d' % (x, y), '0'), condition=was(p)))
				out.append(from_there('%s + %s' % (where, was(p)), slides('%d,%d' % ((-x, -y) if back else (x, y)), '0,0', ROLLING)))
		return [*out, E('include', 'L_FromListPlace' if back else 'L_ToListPlace')]

	@staticmethod
	def shared():
		"""What all of them have. L_ToListPlace: the list can stand elsewhere than at its first poster, if it is the same one as last time; L_FromListPlace: from there back. L_ShapeRing...: its_ring()."""
		far = {q: '%d,0' % (POSTERS.pitch * q) for q in range(1, POSTERS.stops)}
		out = [include('L_ToListPlace', *[from_there('%s + Container(%d).Position(%d) + !%s + !%s' % (UNROLLS, LIST_ROW, q, OTHER, LIKE), slides('0,0', by, ROLLING)) for q, by in far.items()], *from_beside(UNROLLS)),
			include('L_FromListPlace', *[from_there('%s + %s + !%s' % (ROLLS, at(q), LIKED), slides(by, '0,0', ROLLING)) for q, by in far.items()])]
		given = lambda name: '$PARAM[%s]' % name
		flip = lambda right, low: {**({'flipx': 'true'} if right else {}), **({'flipy': 'true'} if low else {})}
		for name, where, back in (('L_ShapeRing', UNROLLS, False), ('L_ShapeRingBack', ROLLS, True)):
			way = lambda *ends: ends[::-1] if back else ends
			slide = lambda right, low: effect('slide', *way('0,0', '%s,%s' % (given('dx' if right is None else 'dx%d' % right), given('dy' if low is None else 'dy%d' % low))), str(ROLLING), **OUT)
			out.append(include(name, *[control('image', *box(given('x%d' % right), given('y%d' % low), Shape.CORNER, Shape.CORNER), E('texture', 'lumen/ring_tile_way.png', **flip(right, low)), from_there(where, slide(right, low))) for right in (0, 1) for low in (0, 1)],
				*[control('image', *box(given('left'), given('line_y%d' % low), given('w'), Shape.LINE), E('texture', 'lumen/white.png'), from_there(where, slide(None, low), effect('zoom', *way('100,100', given('across')), str(ROLLING), center=given('about_x'), **OUT))) for low in (0, 1)],
				*[control('image', *box(given('line_x%d' % right), given('top'), Shape.LINE, given('h')), E('texture', 'lumen/white.png'), from_there(where, slide(right, None), effect('zoom', *way('100,100', given('down')), str(ROLLING), center=given('about_y'), **OUT))) for right in (0, 1)],
				params={k: '0' for k in ('x0', 'x1', 'y0', 'y1', 'dx', 'dx0', 'dx1', 'dy', 'dy0', 'dy1', 'left', 'top', 'w', 'h', 'line_x0', 'line_x1', 'line_y0', 'line_y1', 'across', 'about_x', 'down', 'about_y')}))
		return out

	def its_ring(self, where, back):
		"""Corners that only slide, and lines that only get longer or shorter: so its corners stay round and its lines as thick."""
		own, other, c, line = self.ring, self.RING, self.CORNER, self.LINE
		if own == other:
			return [image(*own, 'lumen/' + POSTERS.ring[0])]
		(x, y, w, h), (ox, oy, ow, oh) = own, other
		more = c - 3  # where the lines start: a little under the corners
		def longer(at_, size, to, to_size):
			s = (to_size - 2 * more) / (size - 2 * more)
			return (100 * s, ((to + more) - s * (at_ + more)) / (1 - s), 0) if abs(s - 1) > 1e-4 else (100, 0, to - at_)  # a zoom about the point that stays, or as long as before, somewhere else
		(across, about_x, dx), (down, about_y, dy) = longer(x, w, ox, ow), longer(y, h, oy, oh)
		return [use('L_ShapeRingBack' if back else 'L_ShapeRing', x0=x, x1=x + w - c, y0=y, y1=y + h - c, dx=dx, dy=dy, dx0=ox - x, dx1=ox + ow - x - w, dy0=oy - y, dy1=oy + oh - y - h, left=x + more, top=y + more, w=w - 2 * more, h=h - 2 * more,
			line_x0=x, line_x1=x + w - line, line_y0=y, line_y1=y + h - line, across='%.3f,100' % across, about_x='%.2f,0' % about_x, down='100,%.3f' % down, about_y='0,%.2f' % about_y)]

	def pieces(self, where, back, told, place, *poster):
		"""poster: what comes over it, or what it was on the list; None: it is one already."""
		own, other = self.picture, self.POSTER
		x, y, w, h = own
		parts_ = {k: shared(xml, told, place, self.file, k) for k, xml in styles.apart(self.name).items()}
		at_ = lambda *es: control('group', *box(x - 20, y - 20), *es)
		slow = self.name in ('bill', 'bord')
		fades = lambda go, late, come, wait: from_there(where, effect('fade', '0', '100', str(come), **({'delay': str(wait)} if wait else {}))) if back else goes(where, go, late=late)
		under = lambda: from_there('%s + !%s' % (where, ON_ITS_WAY), effect('fade', '0', '100', '40')) if back else goes(where, 40, late=ROLLING - 40)  # its corners are less round by then, so they would show beside the poster's
		words_, number = (lambda: fades(90 if slow else 60, 0, 140, 200)), (lambda: fades(110, 0, 140, 200))
		tall = (x, y, 220, h) if w / h > 1.5 and h < 330 else (x, y, h * 2 / 3, h)  # as a poster of its height would be, but a low card's as wide as one
		moved = lambda own, other, *es: control('group', *morphs(where, own, other, back), *es)
		out, beside = [], []
		if 'beside' in parts_:
			beside = [control('group', *morphs(where, (x, y, 1, 1), (*other[:2], 1, 1), back), number(), at_(*parts_['beside']))]
		bare = self.name in ('bill', 'bord', 'facts', 'double')  # no shadow
		out.append(control('image', *box(*Shape.SHADOW(*other)), E('texture', 'lumen/' + POSTERS.shadow[0]), *morphs(where, Shape.SHADOW(*other), Shape.SHADOW(x - self.side, y, w + self.side, h), not back),
			None if not bare else goes(where, 160) if back else from_there(where, effect('fade', '0', '100', '160', delay='200'))))
		if 'panel' in parts_:
			out.append(moved((x + 220, y, 370, h), (other[0] + 208, other[1], 12, other[3]), under(), at_(*parts_['panel'])))
		if 'closes' in parts_:
			out.append(moved(own, other, under(), at_(*parts_['closes'])))
		if 'stays' in parts_:
			out.append(moved((x, y, h * 2 / 3, h), other, under() if poster else None, at_(*parts_['stays'])))
		lit_all = (x, y, w * other[3] / h, other[3])
		out.append(moved(own, (*other[:2], *lit_all[2:]) if slow else other, words_(), at_(*parts_['words'])))
		if poster:
			over = from_there(where, effect('fade', '0', '100', '160', delay='30')) if not back else goes(where, 180, late=40)
			out.append(control('group', *morphs(where, other, tall, not back), over, control('group', *box(other[0] - 20, other[1] - 20), *poster)))
			if 'panel' not in parts_:  # a genre's name stays in the middle, and becomes the poster's, which can have it in more lines
				mid = lambda r: (r[0] + r[2] / 2, r[1] + r[3] / 2, 1, 1)
				if 'tiled' in parts_:
					out.append(control('group', *morphs(where, mid(own), mid(other), back), from_there('%s + !%s' % (where, ON_ITS_WAY), effect('fade', '0', '100', '160', delay='80')) if back else goes(where, 140, late=60), at_(*parts_['tiled'])))
				if not back or 'tiled' not in parts_:
					named = shared(styles.POSTER_NAME, told, place, self.file, 'name')
					out.append(control('group', vis(ON_ITS_WAY) if back else None, *morphs(where, mid(other), mid(own), not back), goes(where, 140) if back else from_there(where, effect('fade', '0', '100', '160', delay='60')),
						control('group', *box(other[0] - 20, other[1] - 20), *named)))
		if 'mark' in parts_:  # the arrow and words of See all stay as they are, and go along in the middle
			out.append(control('group', *morphs(where, styles.arrow_at(*own), styles.arrow_at(*other), back), from_there('%s + !%s' % (where, ON_ITS_WAY), effect('fade', '0', '100', '160', delay='80')) if back else None, at_(*parts_['mark']), control('group', words_(), at_(*parts_['named'])) if 'named' in parts_ else None))
		if 'strip' in parts_:
			strip, shut = (x - self.side, y, self.side, h), (other[0], other[1], self.side / 1000, other[3])
			on_strip = lambda *es: control('group', *box(strip[0] - 20, y - 20), *es)
			out.append(moved(strip, shut, under(), on_strip(*parts_['strip']), on_strip(number(), *parts_['place'])))
		if 'corner' in parts_:
			out.append(control('group', *morphs(where, (x + w, y, 1, 1), (other[0] + other[2], other[1], 1, 1), back), number(), at_(*parts_['corner'])))
		ring = self.its_ring(where, back)
		return beside + [control('group', *self.grown(where, back), *out, *([control('group', use('L_RingFrom', where=where), *ring)] if back else ring))]

	def opens(self, told, place):
		"""On the list."""
		if self.name == POSTERS.name:
			return [control('group', *self.travels(UNROLLS, at, False), control('group', from_there('%s + %s' % (UNROLLS, PRESSED), effect('zoom', DOWN_TO, '100', '240', center=self.middle, **OUT)), *self.grown(UNROLLS, False),
				image(*Shape.SHADOW(*self.POSTER), 'lumen/' + POSTERS.shadow[0]), control('group', *box(20, CARDS), E('include', 'L_CardOne')), *self.its_ring(UNROLLS, False)))]
		own = shared(styles.as_poster(self.name), told, place, self.file, 'poster') if self.name not in ('double', 'num', 'tab') else []
		return [control('group', *self.travels(UNROLLS, at, False), control('group', from_there('%s + %s' % (UNROLLS, PRESSED), effect('zoom', DOWN_TO, '100', '240', center=self.middle, **OUT)), *self.pieces(UNROLLS, False, told, place, *own)))]

	def comes_back(self, told, place, here):
		"""On Home, from the list's poster; or from its own, when the list wasn't there yet."""
		own = shared(styles.as_poster(self.name), told, place, self.file, 'poster')
		return [control('group', *self.travels(ROLLS, here, True), *self.pieces(ROLLS, True, told, place, control('group', vis('!' + ON_ITS_WAY), E('include', 'L_CardOne')), control('group', vis(ON_ITS_WAY), *own)))]


class Style:
	"""A look of build_row_styles.py. off: a card's place in the row, by its number; wide: how wide the selected one is, which moves those after it."""
	rings = {  # its ring, as build_row_styles.py rings() has it: how far from the card's left, its size, texture, border, and how the card grows
		'unfold': (0, 607, 350, 'ring_landscape_open.png', None, 100, '0,0'), 'spine': (0, 607, 350, 'ring_landscape_open.png', None, 100, '0,0'), 'logo': (0, 320, 190, 'ring_landscape_logo.png', None, 105, '170,100'),
		'facts': (0, 610, 350, 'ring_landscape_facts.png', None, 100, '0,0'), 'num': (170, 240, 350, 'ring_poster.png', None, 105, '130,100'),
		'bill': (0, 1580, 660, 'ring_landscape_bill.png', '40', 100, '0,0'), 'double': (0, 160, 230, 'ring_poster_small.png', None, 106, '90,110'),
		'tab': (0, 240, 350, 'ring_poster.png', None, 105, '130,100'), 'slip': (0, 316, 350, 'ring_poster_strip.png', None, 105, '168,100'), 'scene': (0, 420, 245, 'ring_landscape.png', None, 104, '220,132'),
		'broad': (150, 420, 245, 'ring_landscape.png', None, 104, '220,132'), 'slat': (0, 496, 245, 'ring_landscape_strip.png', None, 104, '258,132'), 'opens': (170, 607, 350, 'ring_landscape_open.png', None, 100, '0,0'),
		'flap': (0, 683, 350, 'ring_landscape_open_strip.png', None, 100, '0,0'), 'bord': (0, 1580, 660, 'ring_landscape_bill.png', '40', 100, '0,0')}
	strips = {'slip': styles.STRIP, 'slat': styles.STRIP, 'flap': styles.STRIP, 'bord': styles.WIDE_STRIP}  # in the ring too, before the picture

	def __init__(self, name):
		self.name = name
		self.one, self.selected, self.pitch, self.wide = styles.CARDS[name]()
		if name in styles.STANDS:
			self.selected = styles.STANDS[name]()
		self.lines = 2 if name == 'double' else 1
		width = 2860 if WIDER else 1900
		self.stops = ((width - self.wide) // self.pitch + 1) * self.lines
		self.places = self.stops + self.lines
		self.top = CARDS - (styles.LIFT if name in styles.BARE else 0)
		self.room = styles.STYLES[name][0]
		x, y = map(int, styles.MIDDLE[name].split(','))
		self.middle = '%d,%d' % (x + styles.AWAY.get(name, 0), y)
		self.at = self.rings[name][0] + self.strips.get(name, 0)  # its picture's left, in the card

	def off(self, c):
		return self.pitch * (c // self.lines), 226 * (c % self.lines)

	def standing_still(self, xml, full):
		"""The card's markup without what moves in it. full: with its marks and what few cards have, and dimmed as beside the one with the focus: only in the row that has it."""
		def kept_ones(e):
			for c in list(e):
				name = c.get('content') or (c.text or '').strip() if c.tag == 'include' else ''
				of = {q.get('name'): q.get('value') for q in c.findall('param')}
				if name in STYLE_ANIMS or name == 'L_CardDim' and not full or c.tag == 'visible' and c.text == 'ListItem.Property(extra)' and not full:
					e.remove(c)
				elif name == 'L_CardDim':
					e[list(e).index(c)] = ET.fromstring(styles.image(20, 20, int(of['w']), int(of['h']), 'lumen/white.png', '47000000', mask=of['mask']))
				elif name == 'L_CardShadow':
					e[list(e).index(c)] = ET.fromstring(styles.image(-20, 6, int(of['w']), int(of['h']), 'lumen/' + of['texture']))
				elif name == 'L_CardGlide':
					e[list(e).index(c)] = ET.fromstring('<animation effect="zoom" start="100" end="%s" center="%s" time="1" condition="!Skin.HasSetting(lumen_no_zoom)">Conditional</animation>' % (of['zoom'], of['center']))
				elif not full and c.tag == 'control' and c.findtext('visible') == 'ListItem.Property(extra)':
					e.remove(c)
				else:
					kept_ones(c)
		root = ET.fromstring('<r>%s</r>' % xml)
		kept_ones(root)
		for e in root.iter():
			if e.text and styles.ON in e.text:
				e.text = e.text.replace(styles.ON, 'true' if full else 'false')  # in a row without the focus nothing is lit
		return [d for c in root for d in drawn(c)]

	def card(self, name, xml, told, place, full=True, params=None):
		"""An include: such a card with what told() says of it."""
		return include(name, control('group', vis(NAMELESS % told('label', False)), *as_told(self.standing_still(xml, full), told, place)), params=params)

	def over_its_own(self):
		"""The selected card on Home, without the dark under its picture while the same picture lands there (Shown): Kodi fades each part by itself, so the dark would be seen."""
		return re.sub(r'(<texture [^>]*colordiffuse="FF26262B"[^>]*>lumen/white\.png</texture>)(?=</control>)', r'\1<visible>!%s</visible>' % ITS_CARD, self.selected)

	def ring(self):
		x, w, h, texture, border, zoom, centre = self.rings[self.name]
		return control('group', E('left', x) if x else None, control('group', anim('Conditional', effect('zoom', '100', str(zoom), '1', center=centre), condition='!Skin.HasSetting(lumen_no_zoom)') if zoom != 100 else None,
			image(10, 10, w, h, 'lumen/' + texture, None, border)))

	def rolls(self, where, one, was, back):
		"""The rest of its row, between Home and the full list (the chosen one is a Shape): it goes as far as that card's picture has to, and what is right of it follows its closing edge. was(p): that one is in place p."""
		ways = lambda p: ('0,0', '%d,%d' % (-self.off(p)[0] - self.at, CARDS - self.top))
		moves_ = [from_there('%s + %s' % (where, was(p)), slides(*(reversed(ways(p)) if back else ways(p)), ROLLING)) for p in range(self.stops) if ways(p)[1] != '0,0']
		goes_ = others_go(where, back) if back or self.name not in styles.BARE else [goes(where, 120)]
		return control('group', *moves_, *goes_, *self.rest(one, was, lambda c: follows(where, c, was, self.stops, self.lines, Shape.of_style(self).closes_by, back)))

	def rest(self, one, here, more=lambda c: (), hides=True):
		"""The cards without the focus, in their places, from the list's left and top on."""
		return [control('group', *box(*self.off(c)), vis('!' + here(c)) if c < self.stops and hides else None,
			anim('Conditional', effect('slide', '0,0', '%d,0' % (self.wide - self.pitch), '0'), condition=' | '.join(here(p) for p in range(min(c, self.stops)))) if c and self.wide != self.pitch else None, *more(c), use(one, c=c)) for c in range(self.places)]

	def row(self, one, selected, here, others=(), chosen=(), ring=True):
		"""All of them. The one with the focus is over the others, as Kodi draws it."""
		return [control('group', *others, *self.rest(one, here, hides=ring or self.lines == 1)),
			control('group', *[anim('Conditional', effect('slide', '0,0', '%d,%d' % self.off(p), '0'), condition=here(p)) for p in range(1, self.stops)],
				control('group', *chosen, E('include', selected), self.ring() if ring else None))]


def styled():
	"""Includes_LumenTripStyles.xml: what a page draws of such a row as it opens, and Home as it comes back, each look only if a row has it. The parts of the other
	file name these includes (L_Styled...). The next row is drawn in its look too. What is of one look is in a file of its own, Includes_LumenTripStyle<Look>.xml, which Kodi only reads while a row has that look (Includes.xml):
	all of them are as large as the rest of the skin."""
	looks = [Style(name) for name in styles.STYLES]
	used = lambda look: 'String.Contains(%s,%s)' % (styles.SETTING, look.name)
	is_look = lambda look: 'String.IsEqual(%s,%s)' % (kept('look'), look.name)
	next_is = lambda name: '%s + String.IsEqual(%s,%s)' % ('String.IsEqual(%s,%s)' % (kept('nis'), STYLED), kept('nlook'), name)
	on = lambda look: '$EXP[L_On_%s]' % look.name
	below = CARDS - 40 + home.ROW_HEIGHT + 40
	here = lambda p: 'Container.Position(%s)' % p
	was_next = lambda p: 'String.IsEqual(%s,%s)' % (kept('nat'), p)
	big = lambda look: dict(center=look.middle, **OUT)
	list_of = 'Container($PARAM[id])'
	of_one = lambda of, what: '%s.%s' % (of, 'Label' if what == 'label' else 'Property(%s)' % what)
	# L_TripBelow... holds for each of the rows that could be the next one, and the first counts; here one at most does
	just = [E('expression', '[%s] + %s' % (' | '.join('[%s%s]' % (home.on_rows([rows[k]]), ''.join(' + !' + home.has_cards(between) for between in rows[k + 1:i])) for k in range(max(0, i - 1 - home.GAP), i)), home.has_cards(r)), name='L_TripJust%d' % r['id'])
		for rows in (p['rows'] for p in home.pages()) for i, r in enumerate(rows) if i and r['id'] in styles.IDS]
	# the title of the one after that, which shows below fact cards: from the focus on, one row with cards lies between
	third = []
	for rows in (p['rows'] for p in home.pages()):
		for i, r in enumerate(rows):
			if i > 1 and r['id'] in styles.IDS:
				ways = ['[%s + %s%s]' % (home.on_rows([rows[k]]), home.has_cards(rows[j]), ''.join(' + !' + home.has_cards(rows[m]) for m in range(k + 1, i) if m != j)) for k in range(max(0, i - 3), i - 1) for j in range(k + 1, i)]
				third.append(('[%s] + %s' % (' | '.join(ways), home.has_cards(r)), r['title']))
	common = [*just, var('L_TripThird', third)]
	out, names = common, {name: [] for name in ('Left', 'In', 'ToList', 'ToCard', 'FromList', 'PostersGo', 'Under', 'Room', 'Sinks', 'Leaves', 'LeavesAhead', 'EpCard', 'Shrinks')}

	def add(part, look, *body, when=None):
		out.append(include('L_Styled%s_%s' % (part, look.name), *body))
		names[part].append(E('include', 'L_Styled%s_%s' % (part, look.name), condition=when or used(look)))

	for look in looks:
		n = look.name
		out = []
		left, chosen, next_, next_one = n, n + 'o', 'm' + n, 'm' + n + 'o'
		one = lambda name, *more, **k: look.card('L_S%s_%s' % (name, n), look.one, *more, params={'c': '0'}, **k)
		sel = lambda name, *more, xml=look.selected, **k: look.card('L_S%s_%s' % (name, n), xml, *more, **k)
		out += [one('Out', from_kept(left), 'left_%s%s' % (n, NTH)), sel('OutOne', from_kept(chosen, ''), 'left_%s_one' % n), one('In', from_list, 'here_%s%s' % (n, NTH)), sel('InOne', told_by('Container.ListItem'), 'here_%s_one' % n, xml=look.over_its_own()),
			one('Next', from_kept(next_), 'next_%s%s' % (n, NTH), full=False), sel('NextOne', from_kept(next_one, ''), 'next_%s_one' % n, full=False)]
		place = lambda *body: control('group', *box(20, look.top), *body)
		add('Left', look, control('group', vis(is_look(look)), heading(look.top - 50, '$INFO[%s]' % kept('title'), leaves_up(FROM_HOME)), place(row_moves(OPENED),
			*look.row('L_SOut_' + n, 'L_SOutOne_' + n, at, [from_there(OPENED, OTHERS_GO)], chosen_leaves(OPENED, big(look))))))
		add('In', look, control('group', vis(on(look)), place(*look.row('L_SIn_' + n, 'L_SInOne_' + n, here, [from_there(CLOSING, OTHERS_COME)], [chosen_comes(CLOSING, big(look))]))))
		# to the full list, and back
		shape = Shape.of_style(look)
		add('ToList', look, control('group', vis(is_look(look)), place(look.rolls(UNROLLS, 'L_SOut_' + n, at, False))))
		add('ToCard', look, control('group', vis(is_look(look)), *shape.opens(from_kept(chosen, ''), 'left_o' + n)))
		add('FromList', look, control('group', vis(on(look)), place(E('include', 'L_FromListPlace'), look.rolls(ROLLS, 'L_SIn_' + n, here, True)),
			*shape.comes_back(told_by('Container.ListItem'), 'here_o' + n, here)))
		out += parts_made()
		off_to = [(p, (look.off(p)[0] + look.at, look.off(p)[1])) for p in range(look.stops)]  # where its picture is
		posters_go = [from_there('%s + %s + %s + !%s' % (ROLLS, on(look), here(p), LIKED), slides('0,0', '%d,%d' % (dx, dy), ROLLING)) for p, (dx, dy) in off_to if dx or dy]
		if posters_go:
			add('PostersGo', look, *posters_go)
		shown = Shown(look) if n in ('unfold', 'spine', 'logo', 'bill') else None
		covers = chosen_covered('', big(look), bool(shown), shown.late if shown else 0)
		for i, (info_is, _) in enumerate(pictures('L_InfoBackdrop') if shown else ()):
			out += shown.grows(i)
			for part, name in (('EpCard', 'L_EpCardGrows'), ('Shrinks', 'L_HomeShrinks')):
				names[part].append(E('include', '%s%d_%s' % (name, i, n), condition='[%s] + %s' % (info_is, styles.has(EPISODES, n))))
		add('Under', look, control('group', vis(on(look)), place(*look.row('L_SIn_' + n, 'L_SInOne_' + n, here, beside_it() if shown else covered((OTHERS_GO,), (OTHERS_COME,)), covers))))
		by = look.room - home.ROW_HEIGHT - (styles.LIFT if n in styles.BARE else 0)
		if by:
			add('Room', look, lowered(by, '%s + %s' % (stage(STYLED), is_look(look))))
		add('Sinks', look, control('group', *box(20, below), vis(next_is(n)), *look.row('L_SNext_' + n, 'L_SNextOne_' + n, was_next, ring=False)[:1 if look.lines > 1 else 2]))  # a panel (two lines) has no selected card while the focus is elsewhere
		for name, values in list(made.items()):
			for c in range(look.places) if NTH in name else (None,):
				nth = lambda text: text and (text if c is None else text.replace(NTH, str(c)))
				out.append(var(nth(name), [(nth(cond), nth(value)) for cond, value in values if cond is None or 'false' not in cond]))
		made.clear()
		there = leaves() + ' + ' + on(look)
		mine = [put('look', n, there), *[put('%s.%s' % (chosen, what), '$ESCINFO[%s]' % of_one('Container.ListItem', what), there + (' + ' + of_one('Container.ListItem', 'extra') if extras else '')) for what, extras in sorted(asked_for[chosen].items())],
			*keeps(left, look.places, 'Container', there)]
		if n == 'facts':
			mine.append(put('third', '$ESCVAR[L_TripThird]', there))
		# places further on than the other cards have
		mine += [put('at', p, '%s + Container.Position(%d)' % (there, p)) for p in range(max(other.stops for other in LOOKS), look.stops)]
		# the next row, by its number: few have such a look
		under = '%s + $EXP[L_OnRow] + $EXP[L_TripJust$PARAM[id]]' % leaves()
		said = lambda name, value: put(name, '$ESCINFO[%s]' % value, under)
		theirs = [put('nlook', n, under), *[said('%s.%s' % (next_one, what), of_one(list_of + '.ListItem', what)) for what in sorted(asked_for[next_one])],
			*[said('%s%d.%s' % (next_, c, what), of_one('%s.ListItemPosition(%d)' % (list_of, c), what)) for c in range(look.places) for what in sorted(asked_for[next_])]]
		out += [include('L_StyledNext_' + n, *theirs, params={'id': '0'}), include('L_StyledNextAhead_' + n, *ahead(theirs), params={'id': '0'})]
		for part, body in (('', mine), ('Ahead', ahead(mine))):
			add('Leaves' + part, look, *body, *[use_if(styles.has(id, n), 'L_StyledNext%s_%s' % (part, n), id=id) for id in styles.IDS if id not in styles.FIRST])
		name = 'Includes_LumenTripStyle%s' % n.capitalize()
		write('%s%s.xml' % (name, 'Wide' if WIDER else ''), as_clicks(E('includes', *out)), 'the same from a row with the look "%s" (tools/build_row_styles.py)' % n)
		if not re.search(r'"%s\.xml" condition="[^"]*\b%s\)"' % (name, n), FILES):
			raise SystemExit('Includes.xml has no line for %s.xml' % name)
	out = common
	# wide cards: L_PosterRow's neighbour, which the other file only knows on the search page
	look = lambda c, what: '%s.ListItemPosition(%d).Property(%s)' % (list_of, c, what)
	under = '%s + $EXP[L_OnRow] + $EXP[L_TripJust$PARAM[id]]' % leaves()
	theirs = [put('nlook', 'wide', under), *[put('mw%d' % c, '$ESCINFO[%s]$INFO[%s]' % (look(c, 'fanart'), look(c, 'nofanart')), under) for c in range(WIDE.places)]]
	out += [include('L_StyledNext_wide', *theirs, params={'id': '0'}), include('L_StyledNextAhead_wide', *ahead(theirs), params={'id': '0'})]
	for id in styles.IDS:
		if id not in styles.FIRST:
			names['Leaves'].append(use_if(styles.has(id, 'wide'), 'L_StyledNext_wide', id=id))
			names['LeavesAhead'].append(use_if(styles.has(id, 'wide'), 'L_StyledNextAhead_wide', id=id))
	names['Sinks'].append(control('group', vis('%s + String.IsEqual(%s,facts)' % (stage(STYLED), kept('look'))), *[lowered(look.room - home.ROW_HEIGHT, next_is(look.name)) for look in looks if look.room != home.ROW_HEIGHT],
		heading(below - 50 + home.ROW_HEIGHT, '$INFO[%s]' % kept('third'))))
	picture = lambda texture, colour=None, **more: control('image', *box(20, 20, *WIDE.picture), E('aspectratio', 'scale', scalediffuse='false') if more else None, E('texture', texture, diffuse='lumen/' + WIDE.mask, colordiffuse=colour, **more))
	names['Sinks'].append(control('group', vis(next_is('wide')), *[control('group', vis('!String.IsEmpty(%s)' % kept('mw%d' % c)), *box(20 + WIDE.pitch * c, below), picture('lumen/white.png', '1FFFFFFF'), picture('$INFO[%s]' % kept('mw%d' % c), background='true')) for c in range(WIDE.places)]))
	bare = '[%s]' % ' | '.join(is_look(look) for look in looks if look.name in styles.BARE)
	leaving = lambda page: standing('%s + $EXP[L_OnBare]' % page.back, 360, page.head(goes_down('%s + $EXP[L_OnBare]' % page.back)))
	names['Under'] = [landing(COMING, from_there(UNDER, effect('fade', '0', '100', '1')), row_moves(UNDER), row_moves(UNCOVERED, True), *names['Under'])]
	write('Includes_LumenTripStyles%s.xml' % ('Wide' if WIDER else ''), as_clicks(E('includes', E('expression', '[%s + %s]' % (stage(STYLED), bare), name='L_TripBareOut'), E('expression', '[$EXP[L_OnBare]]', name='L_TripOnBare'),
		*out, *[include('L_Styled' + name, *([control('group', vis(stage(STYLED)), *body)] if name in ('Left', 'ToList', 'ToCard') else body)) for name, body in names.items()],
		include('L_BareWords', from_there('%s + $EXP[L_OnBare]' % CLOSING, effect('fade', '100', '0', '80'), slides('0,0', '0,%d' % (UP - 20), MOVES))),
		include('L_BareArtUnder', from_there('%s + $EXP[L_OnBare]' % UNCOVERED, effect('fade', '100', '0', '260'))),
		include('L_BareArt', from_there('%s + $EXP[L_OnBare]' % CLOSING, effect('fade', '100', '0', '260'))),  # Home has no picture there
		include('L_FilmBare', leaving(FILM)), include('L_ShowBare', leaving(SERIES)))), 'the same from the rows with another look (tools/build_row_styles.py)')


# --- The walls of Home's Library tab ------------------------------------------------------------------------------------------------------------

def written(*controls):
	"""Controls of another generator, as this file writes them: for a page that doesn't have the focus on any of them, nor the setting Lite."""
	root = ET.fromstring('<r>%s</r>' % '\n'.join(line for c in controls for line in c.lines()))
	never, always = r'Control\.HasFocus\(\d+\)|ControlGroup\(\d+\)\.HasFocus\(\)', r'!Control\.HasFocus\(\d+\)|!ControlGroup\(\d+\)\.HasFocus\(\)'
	def kept_ones(e):
		for c in list(e):
			cond = re.sub(r'^\[(.*)\] \+ !%s$' % re.escape(LITE), r'\1', c.get('condition') or '')
			if c.tag == 'include' and c.get('content') == 'L_GlideStep' and cond == '!' + LITE:  # where it stands, at once
				given = {q.get('name'): q.get('value') for q in c.findall('param')}
				c.tag, c.attrib = 'animation', {'effect': 'slide', 'start': '0,0', 'end': given['by'], 'time': '1', 'condition': given['at']}
				c[:], c.text = [], 'Conditional'
			elif cond.endswith(LITE) or c.tag == 'animation' and re.fullmatch(never, cond) or comes_back(c, cond) or c.tag.startswith('on') or c.tag == 'control' and c.get('type') == 'button' and not c.findtext('label'):
				e.remove(c)
			elif c.tag == 'control' and any(a.get('effect') == 'fade' and a.get('end') == '0' and re.fullmatch(always, re.sub(r'^\[(.*)\] \+ !%s$' % re.escape(LITE), r'\1', a.get('condition') or '')) for a in c.findall('animation')):
				e.remove(c)
			else:
				c.attrib.pop('id', None)
				kept_ones(c)
	kept_ones(root)
	return [d for c in root for d in drawn(c)]


def ahead(actions):
	"""The conditions of a closing window's actions, each on a line that does nothing, for the startup window (build_dialogs.py startup_window):
	Kodi works a condition out the first time it meets it after the skin is loaded, and keeps it by its text, whichever window asks. Home's would be
	worked out as the first page opens, which is the longest wait of all; so it is done as Kodi starts. After a skin reload there is no startup window: there Home is closed once inside the reload (build_pages.py
	builds_home), or the first page pays for it. A list in one of the walls' files is named here as it is there, with Ahead after it."""
	conds = list(dict.fromkeys(e.attrs['condition'] for e in actions if e.tag in ('onload', 'onunload') and e.attrs.get('condition')))
	return [*[E('onload', 'Noop', condition=cond) for cond in conds], *[E('include', e.children[0] + 'Ahead', **e.attrs) for e in actions if e.tag == 'include']]


def around_wall(wall):
	"""What is around a wall, or lines, as a function: around(where), drawn as Home closes."""
	in_section = lambda text: text.replace('Container(1440).ListItem.Property(key)', kept('section'))
	def around(where):
		of_page = where == FROM_WALL
		off = lambda time, by: leaves_up(where) if of_page else goes(where, time, slides('0,0', by, 300))  # to a list, to the sides
		up = lambda *controls: control('group', off(130, '0,-50'), *controls)
		title = lambda x, y, w, h, name, facts, when=None, *more: control('grouplist', *box(x, y, w, h), *more, E('orientation', 'horizontal'), E('itemgap', 22), vis(when), *[control('label', E('width', 'auto', max=str(most)), E('height', h + down), E('font', font), E('textcolor', colour), E('aligny', 'center'), E('label', '$INFO[%s]' % kept(what)))
			for font, colour, what, most, down in (('L_Header', 'FFFFFFFF', 'chosen', name, 0), ('L_Meta', 'B3FFFFFF', 'facts', facts, 4))])
		lined = isinstance(wall, Lines)  # the title is beside the lines
		tabbed = wall.ids == WALLS[0].ids
		parts_ = library.library_wall() if tabbed else library.library_columns()
		ids = lambda *wanted: [c for c in all_controls(parts_) if c.attrs.get('id') in wanted]
		if tabbed:
			return [up(*written(*library.tabs(), control('group', vis('$EXP[L_LibraryButtons]'), *ids(1404))),
			           *([] if lined else [title(*where, *wide, when, E('align', 'right')) for where, wide, when in library.TITLE_LINES])), *edge(off(110, '40,0'))]
		order, side = ids(1404)[0], [control('label', *box(64, 150, 380, 48), E('font', 'L_Search'), E('textcolor', 'FFFFFFFF'), E('aligny', 'center'), E('label', library.LIBRARY))]
		return [up(*(sectioned(c) for c in written(order)), *([label(472, library.CAPTION, 1100, 40, 'L_Header', 'E6FFFFFF', name, None, None, vis('String.IsEqual(%s,%s)' % (kept('section'), key))) for key, name, *_ in library.SECTIONS] if lined else
			[title(472, library.CAPTION, name + 22 + facts, 40, name, facts, in_section(when)) for name, facts, when in library.LINE]), *side), control('group', off(130, '-60,0'), sections()), *edge(off(110, '40,0'))]

	def sectioned(e):
		"""What asks the list of sections, which isn't on the other page."""
		def said(text):
			for name in re.findall(r'\$VAR\[(L_LibraryList\w+)\]', text):
				values = next(v for v in library.column_vars() if v.attrs['name'] == name).children
				made['L_Trip' + name[2:]] = [(in_section(v.attrs['condition']) if v.attrs.get('condition') else None, v.children[0]) for v in values]
				text = text.replace(name, 'L_Trip' + name[2:])
			return in_section(text)
		e.attrs = {k: said(v) if isinstance(v, str) else v for k, v in e.attrs.items()}
		e.children = [said(c) if isinstance(c, str) else sectioned(c) if hasattr(c, 'children') else c for c in e.children]
		return e

	def sections():
		"""The list of sections, without the focus."""
		high = library.SIDE_ROW
		out = []
		for key, name, icon, needs, count, _ in library.SECTIONS:
			busy = '$INFO[%s]' % (library.PROP % 'lumen.dl.active_percent') if key == 'downloading' else None
			live = library.HAS % 'lumen.dl.active_percent'
			out.append(control('group', E('width', library.SIDE_W), E('height', high), vis(needs), image(0, 0, library.SIDE_W, library.SIDE_H, 'lumen/list_pill.png', 'FF4A4A52', '32', 'String.IsEqual(%s,%s)' % (kept('section'), key)),
				image(16, 16, 48, 48, 'lumen/circle/%s.png' % icon), label(78, 0, 210, library.SIDE_H, 'L_Menu', 'E6FFFFFF', name),
				label(224, 0, 120, library.SIDE_H, 'L_Meta', library.DIM, '$INFO[%s]' % (library.PROP % count), None, 'right', *([vis('!' + live)] if busy else [])),
				label(224, 0, 120, library.SIDE_H, 'L_Meta', 'FF93C5FD', busy, None, 'right') if busy else None))
		return control('grouplist', *box(40, 236, library.SIDE_W, high * len(out)), E('orientation', 'vertical'), E('itemgap', 0), *out)

	def edge(off):
		"""The letters, at the right."""
		x, y, tall = (1844, wall.y, 1080 - wall.y) if isinstance(wall, Wall) else (wall.panel.x + wall.panel.w + 6, wall.panel.y, wall.panel.row * ((1080 - wall.panel.y) // wall.panel.row))
		return [control('group', off, *[control('label', *box(x, y + 12, 44, tall - 24), E('font', 'L_Small'), E('textcolor', '80FFFFFF'), E('align', 'center'), E('aligny', 'center'), E('wrapmultiline', 'true'),
			E('label', '$INFO[%s]' % (library.PROP % ('lumen.jump.' + name))), vis(shown)) for name, shown in ((*library.WALLS, ('sets', library.AT % 'sets')) if wall.ids == WALLS[0].ids else [(n, in_section(w)) for n, w in (*library.SECTION_WALLS, ('sets', library.IN % 'sets'))])])]
	return around


def wall_pictures():
	"""There is no picture there that could carry over, as Home's does: the page's comes and goes in its place."""
	pictures_ = []
	for i, (info_is, of_info) in enumerate(pictures('L_InfoBackdrop')):
		pictures_ += [include('L_WallGrows%d' % i, from_there(FROM_WALL, effect('fade', '0', '100', '280'))),
			include('L_WallShrinks%d' % i, *[standing(there, GROWS, control('group', goes(there, 280), *still('$INFO[Window(Home).Property(lumen.%s.fanart)]' % page.what, of_info), dimmed(vis(SCROLLED)) if page is FILM else None))
				for page in (FILM, SERIES) for there in ['%s + %s' % (page.back, ON_WALL)]])]
	pictures_.append(include('L_WallPictureBack', *[E('include', 'L_WallShrinks%d' % i, condition=info_is) for i, (info_is, _) in enumerate(pictures('L_InfoBackdrop'))]))
	return pictures_


def walls(wall):
	"""One look's walls: Includes_LumenTrip<name>.xml, which Kodi only reads while that look is chosen (Includes.xml)."""
	n_of = range(len(wall.places))
	stops = range(len(wall.lit))
	was_at, was_in, was_down = at, lambda p: 'String.IsEqual(%s,%d)' % (kept('col'), p), lambda p: 'String.IsEqual(%s,%d)' % (kept('line'), p)
	is_at, is_in, is_down = (lambda p, what=what: 'Container.%s(%s)' % (what, p) for what in ('Position', 'Column', 'Row'))

	def aside(where, k, others, here, axis, back):
		"""What the k-th column, or line, does as the wall parts around the card that was chosen, or closes around it."""
		out = []
		for p in others:
			far, when = abs(k - p), '%s + %s' % (where, here(p))
			by = axis % ((40 + 26 * far) * (1 if k > p else -1))
			if far and back:
				after = str(20 + 24 * far)
				out.append(from_there(when, effect('fade', '0', '100', '160', delay=after), effect('slide', by, '0,0', '270', delay=after, **OUT)))
			elif far:
				out.append(from_there(when, effect('fade', '100', '0', '140', **late(12 * (far - 1))), effect('slide', '0,0', by, '300', **late(12 * (far - 1)), **OUT)))
		return out

	middle_ = '%d,%d' % (20 + POSTERS.picture[0] // 2, 20 + POSTERS.picture[1] // 2)
	def wall_card(name, told, here, place, *more):
		"""An include: the $PARAM[c]-th card, L_WallPoster's; more: over it."""
		first, second, extras = [d for part in library.poster() for c in ET.fromstring('\n'.join(part.lines())) for d in drawn(c)]
		own = lambda e: of_card(e, told, '%s_wall%s' % (place, NTH))
		body = [own(first), own(second)]
		of_extras[0] = True
		body.append(own(extras))
		of_extras[0] = False
		shadow, sw, sh = POSTERS.shadow
		return include(name, control('group', vis(there_is_one(told)),
			anim('Conditional', effect('zoom', '100', str(POSTERS.zoom), '1', center='%d,%d' % POSTERS.centre), condition='%s + !Skin.HasSetting(lumen_no_zoom)' % here(NTH)),
			image(-20, 6, sw, sh, 'lumen/' + shadow, None, None, here(NTH)), *body, *more), params={'c': '0', 'd': '1'})

	lit_ring = lambda: control('group', anim('Conditional', effect('zoom', '100', str(POSTERS.zoom), '1', center='%d,%d' % POSTERS.centre), condition='!Skin.HasSetting(lumen_no_zoom)'), image(10, 10, *POSTERS.ring[1:], 'lumen/' + POSTERS.ring[0]))

	def cards_of(name, where, column, line, own, back=False, shown=None, plain=None):
		"""All of them. own(n): what else the n-th does, one that can be the chosen one. where: the others part; plain: (when, which(n) is the chosen one, its moves(n)): they fade."""
		def alone(n):
			if not plain:
				return []
			when, which, chosen = plain
			return [*(chosen(n) if n in stops else []), from_there('%s + !%s' % (when, which(n)) if n in stops else when, OTHERS_COME if back else OTHERS_GO)]
		aside_ = lambda *given: aside(where, *given) if where else []
		return [control('group', *box(wall.x + wall.pitch * c, wall.y), *aside_(c, range(wall.across), column, '%d,0', back),
			*[control('group', *box(0, wall.high * r), *aside_(r, range(wall.stops), line, '0,%d', back),
				control('group', *((own(n)) if n in stops else []), *alone(n), vis(shown(n)) if shown and n in stops else None, use(name, c=n, d=n + 1))) for r in range(wall.rows) for n in [r * wall.across + c]]) for c in range(wall.across)]
	big = dict(center=middle_, **OUT)
	closer = lambda n: chosen_leaves('%s + %s' % (FROM_WALL, at(n)), big)
	first = lambda n: '%d,%d' % (20 - wall.places[n][0], CARDS - wall.places[n][1])  # to the first place of the full list, from its own
	home_again = lambda n: [chosen_comes('%s + %s' % (CLOSING, is_at(n)), big)]
	comes_back = lambda n: [from_there('%s + %s' % (ROLLS, is_at(n)), slides(first(n), '0,0', ROLLING))]

	around, pictures_ = around_wall(wall), wall_pictures()
	from_wall = lambda what, asked: 'Container.ListItemPosition(%s).%s' % (NTH, 'Label' if what == 'label' else 'Property(%s)' % what)
	body = [wall_card('L_WallOut', from_kept('g'), was_at, 'kept', image(10, 10, *POSTERS.ring[1:], 'lumen/' + POSTERS.ring[0], None, None, was_at(NTH))), wall_card('L_WallIn', from_wall, is_at, 'list'),
		include('L_WallLeft', standing(FROM_WALL, GOING, use('L_HomeTops', where=FROM_WALL), *around(FROM_WALL), control('group', row_moves(FROM_WALL), *cards_of('L_WallOut', None, was_in, was_down, lambda n: [], plain=(FROM_WALL, at, closer))))),
		# to a full list, a collection's: the card that was chosen flies to its first place and waits there for the first film
		include('L_WallLeftToList', standing('%s + %s' % (UNROLLS, stage(WALLED)), ROLLING, *around(UNROLLS), *cards_of('L_WallOut', UNROLLS, was_in, was_down, lambda n: [], shown=lambda n: '!' + at(n)))),
		include('L_WallToList', control('group', *box(20, CARDS), vis(stage(WALLED)), *[control('group', vis(at(n)), from_there('%s + %s' % (UNROLLS, at(n)), slides('%d,%d' % tuple(-int(v) for v in first(n).split(',')), '0,0', ROLLING)), use('L_WallOut', c=n)) for n in stops])),
		include('L_WallBack', *[control('group', vis('!' + SCROLLED) if page is FILM else None, standing(there, 360, page.head(goes_down(there)))) for page in (FILM, SERIES) for there in ['%s + %s' % (page.back, ON_WALL)]],
			standing('%s + %s' % (ROLLS, ON_WALL), COMING, *list_goes()),
			standing('%s + %s' % (COMES, ON_WALL), COMING, row_moves(CLOSING, True), *cards_of('L_WallIn', ROLLS, is_in, is_down, comes_back, back=True, plain=(CLOSING, is_at, home_again))),
			standing('%s + %s' % (CLOSING, ON_WALL), COMING, row_moves(CLOSING, True), *[control('group', *box(*wall.places[n]), vis(is_at(n)), control('group', *home_again(n), lit_ring())) for n in stops]),
			standing('%s + %s' % (ROLLS, ON_WALL), COMING, *[control('group', *box(*wall.places[n]), vis(is_at(n)), from_there('%s + %s' % (ROLLS, is_at(n)), slides(first(n), '0,0', ROLLING)), control('group', use('L_RingFrom', where=ROLLS), lit_ring())) for n in stops])),
		*pictures_]
	wall_file(wall, wall_leaves(wall), len(wall.places), body)


def wall_file(wall, leave, places, body):
	write('Includes_LumenTrip%s%s.xml' % (wall.name, 'Wide' if WIDER else ''), as_clicks(E('includes', *places_vars(places), *body, include('L_WallLeaves', *leave), include('L_WallLeavesAhead', *ahead(leave)))), "from Home's Library tab to a title's page or a collection, and back")


def lined(wall):
	"""The same for a view with lines. The one that was chosen lights up as a card does, the others and what is around them leave upwards with it."""
	p = wall.panel
	px, py, pw, ph = library.LINE_PIC
	lx, ly, lw, lh = (round(v) for v in (20 + POSTERS.lit[0], CARDS + POSTERS.lit[1], *POSTERS.lit[2:]))  # the first card of the full list, with the focus
	n_of = range(wall.count)
	is_at = lambda n: 'Container.Position(%s)' % n
	middle_ = lambda n: dict(center='%d,%d' % (p.x + p.w // 2, p.y + p.row * n + p.row // 2), **OUT)

	def line(name, told, here, place):
		"""An include: the $PARAM[c]-th line on the screen."""
		pic = lambda: [of_card(d, told, '%s_line%s' % (place, NTH)) for d in drawn(ET.fromstring('\n'.join(library.line_poster(still=True).lines())))]
		row = lambda lit: [*pic(), *[of_card(e, told, '%s_line%s' % (place, NTH)) for e in library.line_row(p, lit)]]
		return include(name, control('group', vis('!String.IsEmpty(%s)' % told('label', False)), control('group', vis('!' + here(NTH)), *row(False)), control('group', vis(here(NTH)), image(0, 0, p.w, p.row, 'lumen/list_pill.png', 'lumen_focus', '32'), *row(True))), params={'c': '0', 'd': '1'})

	def lines_of(name, here, own, others):
		"""All of them. own(n): what the n-th does when it is the chosen one; others: the rest."""
		return [control('group', *own(n), from_there('%s + !%s' % (others[0], here(n)), others[1]), control('group', *box(p.x, p.y + p.row * n), use(name, c=n, d=n + 1))) for n in n_of]

	def beside():
		"""The panel, by what is kept of the title."""
		def said(e):
			e.children = [re.sub(r'\$VAR\[%s(\w+)\]' % wall.var, lambda m: '$INFO[%s]' % kept('v.' + m.group(1).lower()), c) if isinstance(c, str) else said(c) if hasattr(c, 'children') else c for c in e.children]
			return e
		drawn_ = p.drawn(wall.var, [])
		drawn_.children = [c for c in drawn_.children if c.tag == 'control']
		for c in drawn_.children:
			c.children = [d for d in c.children if not (hasattr(d, 'tag') and d.tag == 'include')]
		return said(drawn_)

	from_line = lambda what, asked: 'Container.ListItemPosition(%s).%s' % (NTH, 'Label' if what == 'label' else 'Property(%s)' % what)
	# to a collection's list: the small poster grows into the first place there
	flies = lambda n: from_there('%s + %s' % (UNROLLS, at(n)), slides('%d,%d' % (p.x + px - lx, p.y + p.row * n + py - ly), '0,0', ROLLING), effect('zoom', '%.1f' % (100 * pw / lw), '100', str(ROLLING), center='%d,%d' % (lx, ly), **OUT))
	first = lambda *more: control('group', *more, *[control('image', *box(lx, ly, lw, lh), E('aspectratio', 'scale', scalediffuse='false') if picture else None, E('texture', texture, diffuse='lumen/' + POSTERS.mask, colordiffuse=colour, **({'background': 'true', 'fallback': NO_POSTER} if picture else {})))
		for picture, texture, colour in ((False, 'lumen/white.png', 'FF1F1F22'), (True, '$INFO[%s]' % kept('v.poster'), None))])
	body = [line('L_LineOut', from_kept('v'), at, 'kept'), line('L_LineIn', from_line, is_at, 'list'),
		include('L_WallLeft', standing(FROM_WALL, GOING, use('L_HomeTops', where=FROM_WALL), *around_wall(wall)(FROM_WALL), control('group', leaves_up(FROM_WALL), beside()),
			control('group', row_moves(FROM_WALL), *lines_of('L_LineOut', at, lambda n: chosen_leaves('%s + %s' % (FROM_WALL, at(n)), middle_(n)), (FROM_WALL, OTHERS_GO))))),
		include('L_WallLeftToList', standing('%s + %s' % (UNROLLS, stage(WALLED)), ROLLING, *around_wall(wall)(UNROLLS), control('group', goes(UNROLLS, 130), beside()), control('group', goes(UNROLLS, 130), *[control('group', *box(p.x, p.y + p.row * n), use('L_LineOut', c=n, d=n + 1)) for n in n_of]))),
		include('L_WallToList', control('group', vis(stage(WALLED)), first(*[flies(n) for n in n_of]))),
		include('L_WallBack', *[control('group', vis('!' + SCROLLED) if page is FILM else None, standing(there, 360, page.head(goes_down(there)))) for page in (FILM, SERIES) for there in ['%s + %s' % (page.back, ON_WALL)]],
			standing('%s + %s' % (ROLLS, ON_WALL), COMING, *list_goes(True)),
			standing('%s + %s' % (COMES, ON_WALL), COMING, from_there(ROLLS, effect('fade', '0', '100', '200', delay='120')), row_moves(CLOSING, True),
				*lines_of('L_LineIn', is_at, lambda n: [chosen_comes('%s + %s' % (CLOSING, is_at(n)), middle_(n))], (CLOSING, OTHERS_COME)))),
		*wall_pictures()]
	there = WALL_LEAVES
	kept_ = [('name', 'Label'), ('poster', 'Property(poster)'), *((name.lower(), what) for name, what in library.Panel.says)]
	wall_file(wall, [put('chosen', '$ESCINFO[Container.ListItem.Label]', there), *([put('section', '$INFO[Container(1440).ListItem.Property(key)]', there)] if wall is LINES[1] else []),
		*[put('v.' + name, '$ESCINFO[Container.ListItem.%s]' % what, there) for name, what in kept_], *keeps('v', wall.count, 'Container', there)], wall.count, body)


def wall_leaves(wall):
	"""What a wall keeps as Home closes, after Home's own (home_leaves(), which says for both walls that it was one, and where on it)."""
	there = WALL_LEAVES
	return [*[put(name, '$INFO[Container(%d).%s]' % (id, what), '%s + Control.HasFocus(%d)' % (there, id)) for id in wall.ids for name, what in (('col', 'Column'), ('line', 'Row'))],
		put('chosen', '$ESCINFO[Container.ListItem.Label]', there), put('facts', '$ESCINFO[Container.ListItem.Property(%s)]' % wall.facts, there), *([put('section', '$INFO[Container(1440).ListItem.Property(key)]', there)] if wall.name == 'Columns' else []),
		*keeps('g', len(wall.places), 'Container', there)]


def all_controls(e):
	"""A control, and those in it."""
	return [e] * hasattr(e, 'attrs') + [c for child in getattr(e, 'children', []) for c in all_controls(child)]


def home_leaves():
	"""Home's onunload actions: what the info page, or the list, needs of it."""
	there, picks = leaves(), leaves('Picks')
	to_list = 'Window.Next(%d)' % LIST
	out = [E('onunload', 'SetProperty(%spressed,$INFO[Window(Home).Property(lumen.press)],home)' % KEPT), E('onunload', 'ClearProperty(lumen.press,home)'),  # Includes_Lumen.xml L_Press
	       E('onunload', 'SetProperty(%s,1,home)' % OPENS, condition='%s + [%s + [%s | %s] | [%s] + [%s | %s]]' % (there, to_list, PAGES, ON_WALL, ' | '.join((home.PAGE % 'surprise', PAGES, ON_WALL)), same('movie', True), same('show', True))), E('onunload', 'SetProperty(%s,1,home)' % OPENS, condition='%s + %s' % (there, ON_OVER))]
	out += [put('stage', name, '%s + %s' % (there, on)) for name, on in ((ROWS, PAGES), (SURPRISE, home.PAGE % 'surprise'), (WALLED, ON_WALL), (TILED, ON_OVER))] + [put('stage', STYLED, there + ' + $EXP[L_OnStyledRow]'), E('onunload', 'ClearProperty(%srow,home)' % KEPT)]
	out += [put('row', look.name, leaves(look.name.title())) for look in LOOKS] + [put('row', WIDE.name, picks), put('row', WALLED, WALL_LEAVES)]
	out += [E('onunload', 'ClearProperty(%sat,home)' % KEPT)] + [put('at', p, '%s + Container.Position(%d)' % (there, p)) for p in range(max(look.stops for look in LOOKS))]
	out += [E('onunload', 'ClearProperty(%sto,home)' % KEPT), put('to', '$INFO[Window(Home).Property(lumen.show.focus_index)]', '%s + Window.Next(%d) + String.IsEqual(Container.ListItem.Property(dbtype),episode) + !%s' % (leaves(WIDE.name.title()), SHOW, WAY('toshow')))]
	# on a wall: its lists by their numbers, those of both looks, as Kodi gives a position as text without one only in its own windows of files (GUIControlsGUIInfo.cpp)
	out += [put('at', '$INFO[Container(%d).Position]' % id, '%s + Control.HasFocus(%d)' % (WALL_LEAVES, id)) for wall in WALLS for id in wall.ids]
	out += [put('kind', '$INFO[Container.ListItem.Property(dbtype)]', there), *[put(name, info % of, '%s + %s' % (picks, home.ON_PICKS[media])) for name, info in (('kind', '$INFO[%s.ListItem.Property(dbtype)]'), ('why', '$ESCINFO[%s.ListItem.Property(why)]')) for media, of in PICKS.items()]]
	out += [a for name, value in (('art', 'L_Hero_fanart'), ('bar', 'L_Hero_bar')) for a in (put(name, '$ESCVAR[%s]' % value, '%s + !%s' % (there, ON_BARE)), E('onunload', 'ClearProperty(%s%s,home)' % (KEPT, name), condition='%s + %s' % (there, ON_BARE)))]
	out += [put(name, '$ESCVAR[%s]' % value, there) for name, value in (('meta', 'L_Hero_meta'), ('title', 'L_TripTitle'), ('next', 'L_TripNext'), ('nat', 'L_TripNextAt'), *(('n%d' % c, 'L_TripNext%d' % c) for c in range(POSTERS.places)), ('nis', 'L_TripNextIs'), *(('s%d' % c, 'L_TripNextName%d' % c) for c in MUSIC_NAMES))]
	out += [put('title', '$ESCVAR[L_SurpriseRow]', picks), *[put(name, '$ESCVAR[L_Hero_%s]' % value, to_list) for name, value in (('logo', 'logo'), ('name', 'name'), ('plot', 'plot'))], put('turning', '1', '%s + [%s | %s]' % (to_list, PAGES, ON_WALL))]
	out += [put('tile' + name, '$ESCINFO[Container(%d).ListItem.Property(%s)]' % (library.TOP_ONE, name), '%s + %s' % (there, ON_OVER)) for name in ('line', 'step')] + [E('onunload', 'ClearProperty(%s,home)' % library.GOES)]
	chosen = [put('%so.%s' % (look.name[0], what), '$ESCINFO[%s]' % told_by('Container.ListItem')(what, False), '%s + %s' % (to_list, leaves(look.name.title()))) for look in LOOKS for what in sorted(asked_for.get(look.name[0] + 'o', ()))]
	# and of a card of the Surprise page, whose lists have their own numbers
	chosen += [put('wo.%s' % what, '$ESCINFO[%s]' % told_by(of + '.ListItem')(what, False), '%s + %s + %s' % (to_list, picks, home.ON_PICKS[media])) for media, of in PICKS.items() for what in sorted(asked_for.get('wo', ()))]
	return out + chosen + stays_beside('Container.ListItem', '%s + %s' % (to_list, ASKS)) + [k for look in LOOKS for k in keeps(look.name[0], look.places, 'Container', leaves(look.name.title()))] + [k for media, of in PICKS.items() for k in keeps('w', WIDE.places, of, '%s + %s' % (picks, home.ON_PICKS[media]))] + [E('include', 'L_WallLeaves', condition=A_WALL), E('include', 'L_StyledLeaves', condition=HAS_STYLES)]


def leaves_by(name):
	"""Custom_1189 and on (LEAVE): what a page keeps as it closes (L_HomeLeaves...), done by a button. Kodi sends each action of a window's own <onunload> to every control of the
	page, and Home has some 8,000: its 70 were half of the picture in which the page changes, the longest of all. A button's only go to its window. The page opens this one as it
	closes, and it isn't modal, as it has a <visible> (build_pages.py key_window()), so Container(..) and Control.HasFocus(..) are still the page's. It presses its button, whose
	conditions Kodi looks at before it does the first action, as with an <onunload>, and is closed before the next page opens. Asking a condition is as dear as doing the action by now:
	so none asks whether it would change anything. Not when Kodi takes the skin down, which closes the page
	too: 21.3 crashed when the file of this window wasn't there any more. Hence Skin.TimerIsRunning(lumen_home) where the pages open it: that runs from when Home was first there, and
	Kodi stops the skin's timers before it closes the windows."""
	return E('window', E('visible', 'false'), E('defaultcontrol', '1', always='true'), E('onload', 'Action(Select,%d)' % LEAVE[name], condition='String.IsEmpty(Window(Home).Property(%s))' % ONLY_BUILT),
		E('controls', E('control', E('width', '1'), E('height', '1'), E('texturefocus'), E('texturenofocus'), E('include', 'L_%sLeaves' % name, condition='!' + LITE), E('onclick', 'Dialog.Close(%d,true)' % LEAVE[name]), type='button', id='1')),
		type='dialog', id=str(LEAVE[name]))


def as_clicks(root):
	"""For leaves_by(): what these files write for an <onunload> is that button's <onclick>."""
	for e in root.children:
		if hasattr(e, 'tag'):
			e.tag = 'onclick' if e.tag == 'onunload' else e.tag
			as_clicks(e)
	return root


def list_leaves():
	"""The list's: what the info page needs, or Home, or the list that comes in its place: More like this of one of its cards (like), or back from that (unlike)."""
	row = 'Container(%d)' % LIST_ROW
	turn = 'Window.Next(%d)' % TURN
	like, unlike = ('%s + String.IsEqual(Window(Home).Property(lumen.next.way),%s)' % (turn, way) for way in ('like', 'unlike'))
	to_page, there = '[Window.Next(%d) | Window.Next(%d)]' % (MOVIE, SHOW), '[Window.Next(home) | Window.Next(%d) | Window.Next(%d) | %s]' % (MOVIE, SHOW, turn)
	of = lambda what: '$ESCINFO[%s.ListItem.%s]' % (row, what)
	to_rows = 'Window.Next(%d) + String.StartsWith(%s,119)' % (MOVIE, WAITS)
	rolls_up = '[Window.Next(home) | %s | %s]' % (to_rows, turn)
	out = [E('onunload', 'SetProperty(%s,1,home)' % OPENS, condition='%s | %s + [%s | %s]' % (rolls_up, to_page, same('movie', True), same('show', True))),
	       E('onunload', 'ClearProperty(%sway,home)' % KEPT), put('way', 'row', to_rows), put('way', 'like', like), put('way', 'unlike', unlike),
	       E('onunload', 'ClearProperty(%sturning,home)' % KEPT), put('turning', '1', like), put('stage', FULL, there), put('row', POSTERS.name, there), E('onunload', 'ClearProperty(%sat,home)' % KEPT)]
	out += [put('at', p, '%s + %s.Position(%d)' % (there, row, p)) for p in range(POSTERS.stops)]
	out += [*[E('onunload', 'ClearProperty(%s%s,home)' % (KEPT, name)) for name in ('ref', 'moved', 'lit')], put('ref', '1', LIKE), put('moved', '1', MOVED), put('lit', '1', ON_IT)]
	out += [put('kind', of('Property(dbtype)'), there), put('art', of('Property(fanart)'), there), put('meta', '$ESCVAR[L_ListMeta]', there), put('count', '$INFO[%s.NumItems]' % row, there)]
	out += [put('logo', of('Property(clearlogo)'), rolls_up), put('name', of('Label'), rolls_up), put('plot', of('Property(plot)'), rolls_up)]
	early = 'Window.Next(home) + %s + Control.IsVisible(%d)' % (OF_ROW, HOLDS)
	out += [E('onunload', 'ClearProperty(%ssoon,home)' % KEPT), put('soon', 'waited', 'Window.Next(home) + %s + %s' % (OF_ROW, EMPTY)),  # also when it has none at all: there is no poster to come from
		*[put('soon', how, '%s + %s' % (early, when)) for how, when in (('early', '!%s + Control.IsVisible(%d)' % (EMPTY, EARLY)), ('late', '!%s + !Control.IsVisible(%d)' % (EMPTY, EARLY)))]]
	# the card that goes on: the one with the focus; back from More like this, the one that stayed beside it
	goes_on, goes_back = '[[Window.Next(home) | %s] + !%s | %s]' % (to_rows, LIKE, like), '[Window.Next(home) | %s | %s] + %s' % (to_rows, unlike, LIKE)
	for what in sorted(asked_for['po']):
		out += [put('po.' + what, '$ESCINFO[%s]' % told_by(row + '.ListItem')(what, False), goes_on), put('po.' + what, '$ESCINFO[%s]' % BESIDE_IT % what, goes_back)]
	# for Back to this list (nav.py push): what it is called, asks for and has beside it
	out += [put('title', '$ESCINFO[Window(Home).Property(lumen.list.title)]', turn), put('query', '$ESCINFO[Window(Home).Property(lumen.list.query)]', turn)]
	out += [put('old.' + what, '$ESCINFO[%s]' % BESIDE_IT % what, like) for what in sorted(asked_for['ref'])]
	out += stays_beside(row + '.ListItem', like)
	return out + keeps('p', POSTERS.places, row, there) + [E('onunload', '$VAR[L_Run]action=nav_push&page=%d&focus=%d&pos=$INFO[%s.CurrentItem]&like=1)' % (LIST, LIST_ROW, row), condition=like)]


def stays_beside(of, cond):
	"""More like this of a card: what the list has beside it of that card. A Top 10's number only if it is on the poster in its row too: in the other looks it is the row's."""
	rank = [E('onunload', 'ClearProperty(lumen.list.ref.rank,home)', condition=cond)] if of == 'Container.ListItem' else []
	return [*rank, *[E('onunload', 'SetProperty(lumen.list.ref.%s,$ESCINFO[%s],home)' % (what, told_by(of)(what, False)), condition='[%s] + !$EXP[L_OnStyledRow]' % cond if rank and what == 'rank' else cond) for what in sorted(asked_for['ref'])]]


# --- Kodi's own list of videos: Info there -------------------------------------------------------------------------------------------------------
#
# MyVideoNav.xml (build_media.py), which also shows the lists of POV and of other add-ons, has no cards of Lumen's. It keeps what it showed (files_leaves()), and the page that opens draws it once more as it
# goes up; the picture beside the list, or behind a wall, grows into the page's: the same picture, as the add-on gives the page the list's own (lumen/about.py). Back is the same the other way round:
# there the list is the real one, and it draws what was on the page. An episode's page and the plain one are dialogs over that list, which stays under them and moves by itself (OVER_FILES). In a screen's first picture
# every control counts as visible, so which view it has is kept too, also before one of these dialogs opens.

of_files = lambda name: kept('vid.' + name)
IN_LIST, IN_POSTERS, IN_WIDE = ('String.IsEqual(%s,%s)' % (of_files('view'), view) for view in ('list', 'posters', 'wide'))
PICTURED = '!String.IsEmpty(%s)' % of_files('art')
PREVIEW = media.BESIDE_X, media.ROWS_Y + 4, media.BESIDE_W, 304  # the picture beside the list
PLAIN_PLACE = 1120, 80, 760, 428  # a picture of 16:9 on the plain page
PLAIN_FANART = '!String.IsEmpty(Window(Home).Property(lumen.about.fanart))'
FILE_PILLS = 2, 3, 4, 19, 9019, 10, 8, 20
MEDIA = [e for name in ('Media', 'Core', 'Dialogs') for e in ET.parse(os.path.join(XML, 'Includes_Lumen%s.xml' % name)).getroot() if e.tag == 'variable']


class Grid:
	"""One of that window's views: its list, how many are in a line, the lines, and the place of the first one and from one to the next."""

	def __init__(self, name, id, across, lines, x, y, pitch, high, picture=None, zoom_at=None):
		self.name, self.id, self.across, self.x, self.y, self.pitch, self.high, self.picture, self.zoom_at = name, id, across, x, y, pitch, high, picture, zoom_at
		more = (1536 - SCREEN_H) // high if WIDER else 0  # a taller screen shows more of them (fit_screens.py)
		self.when = [None] * lines + [' | '.join('String.IsEqual(Skin.AspectRatio,%d:%d)' % s for s in fit_screens.SHAPES if s[1] >= SCREEN_H + (n + 1) * high) for n in range(more)]
		self.places = [(n, x + pitch * (n % across), y + high * (n // across), self.when[n // across]) for n in range(across * (lines + more))]
		self.of = lambda n: 'Container(%d).ListItemPosition(%s)' % (id, n)


ROWS_OF = Grid('list', 50, 1, media.ROWS_SHOWN, 40, media.ROWS_Y, 0, media.ROW)
GRIDS = Grid('posters', 51, 8, 2, 20, media.WALL_Y, 232, 366, (196, 294), (118, 167)), Grid('wide', 52, 5, 3, 20, media.WALL_Y, 372, 250, (336, 189), (188, 114))


def turns(when, *effects):
	"""from_there() for what stays under a dialog: effects each time that when starts to hold."""
	return anim('Conditional', *effects, condition=when, reversible='false')


def files_expressions():
	back = [(name, '[Window.Previous(%d) + %s + %s]' % (window, OPENING, ON_FILES)) for name, window in (('FilesFilm', MOVIE), ('FilesShow', SHOW), ('FilesSomeone', PERSON))]
	return [('Files', '[Window.Previous(%s) + %s + %s]' % (VIDEOS, OPENING, stage(OF_FILES))), *back, ('FilesBack', '[%s]' % ' | '.join('$EXP[L_Trip%s]' % name for name, _ in back)),
		('Plain', '[Window.IsActive(1171) + String.IsEqual(Window(Home).Property(lumen.about.state),plain)]'), ('OverFiles', '[%s + [%s | %s]]' % (ON_FILES, UNDER, PLAIN))]


def said_at(name, of, as_):
	"""A variable of that window's rows, but for the item `of`, and those in it."""
	there = lambda text: text and re.sub(r'(?<![\w.)])ListItem\.', of + '.', re.sub(r'\$VAR\[(\w+)\]', lambda m: '$VAR[%s]' % said_at(m[1], of, as_ + m[1][2:]), text))
	if as_ not in files_vars:
		files_vars[as_] = [(there(v.get('condition')), there(v.text or '')) for v in next(v for v in MEDIA if v.get('name') == name)]
	return as_


files_vars = {}


def files_leaves():
	"""What it keeps for the page that opens over it or in its place. Asked for by the add-on before it opens anything (lumen/about.py): as the list closes, Lumen's sign can be in
	front of it still, and Kodi would ask that for its controls."""
	put_ = lambda name, value, cond=None: put('vid.' + name, value, cond)
	out = [*[E('onunload', 'ClearProperty(%svid.%s,home)' % (KEPT, name)) for name in ('view', 'at', 'art', 'bar')]]
	views = [(g, 'Control.IsVisible(%d)' % g.id) for g in (ROWS_OF, *GRIDS)]
	out += [put_('view', g.name, on) for g, on in views] + [put_('at', '$INFO[Container(%d).Position]' % g.id, on) for g, on in views]
	out += [put_(name, '$ESCVAR[%s]' % value) for name, value in (('crumbs', 'L_MediaCrumbs'), ('title', 'L_MediaTitle'), ('name', 'L_MediaName'), ('facts', 'L_MediaFacts'))] + [put_('plot', '$ESCINFO[Container.ListItem.Plot]')]
	out += [put_('art', '$ESCVAR[L_MediaWide]', views[0][1]), put_('art', '$ESCVAR[L_VideosBackdrop]', '!' + views[0][1]), put_('icon', '$ESCINFO[Container.ListItem.Icon]')]
	# where its scroll bar's handle is, for lumen/about.py _handle() to work out: the row, without the one up, rows without and with that one, the place on the screen, and how many it shows
	c = 'Container(%d).' % ROWS_OF.id
	out += [put_('bar', '/'.join('$INFO[%s%s]' % (c, what) for what in ('CurrentItem', 'NumItems', 'NumAllItems', 'Position')) + '/%d' % (media.ROWS_SHOWN + n), ' + '.join(('Control.IsVisible(60)', *(['[%s]' % when] if when else [])))) for n, when in enumerate([None, *ROWS_OF.when[media.ROWS_SHOWN:]])]
	for id in FILE_PILLS:
		out += [E('onunload', 'ClearProperty(%svid.b%d,home)' % (KEPT, id)), put_('b%d' % id, '$ESCINFO[Control.GetLabel(%d)]' % id, 'Control.IsVisible(%d)' % id)]
	for n, *_ in ROWS_OF.places:
		of, on = ROWS_OF.of(n), views[0][1]
		out += [put_('r%d.name' % n, '$ESCVAR[%s]' % said_at('L_FileName', of, 'L_FilesName%d' % n), on), put_('r%d.more' % n, '$ESCINFO[%s.Label2]' % of, on), put_('r%d.icon' % n, '$ESCVAR[%s]' % said_at('L_MediaIcon', of, 'L_FilesIcon%d' % n), on), put_('r%d.seen' % n, '$INFO[%s.PlayCount]' % of, on)]
	for (g, on), (letter, picture, icon) in zip(views[1:], (('p', None, 'L_IconNoPoster'), ('w', 'L_MediaWideItem', 'L_IconNoWide'))):
		for n, *_ in g.places:
			of = g.of(n)
			out += [put_('c%d.name' % n, '$ESCVAR[%s]' % said_at('L_FileName', of, 'L_Files%sName%d' % (letter, n)), on), put_('c%d.art' % n, '$ESCVAR[%s]' % said_at(picture, of, 'L_Files%sArt%d' % (letter, n)) if picture else '$ESCINFO[%s.Art(poster)]' % of, on),
				put_('c%d.icon' % n, '$ESCVAR[%s]' % said_at(icon, of, 'L_Files%sIcon%d' % (letter, n)), on), put_('c%d.seen' % n, '$INFO[%s.PlayCount]' % of, on), put_('c%d.percent' % n, '$INFO[%s.PercentPlayed]' % of, on)]
	return out


def files_row():
	"""L_FilesRow: the $PARAM[c]-th row of the list."""
	said, lit = (lambda what: of_files('r%s.%s' % (NTH, what))), 'String.IsEqual(%s,%s)' % (of_files('at'), NTH)
	def texts(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		return control('group', vis(lit if on else '!' + lit), label(88, 0, media.ROWS_W - 88 - 400, 76, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[%s]' % said('name'), None, None, media.STILL),
			label(media.ROWS_W - 390, 0, 310, 76, 'L_Meta', dim, '$INFO[%s]' % said('more'), None, 'right', media.STILL), image(media.ROWS_W - 64, 24, 28, 28, 'lumen/tick.png', text, None, 'Integer.IsGreater(%s,0)' % said('seen')))
	return include('L_FilesRow', control('group', vis('!String.IsEmpty(%s)' % said('name')), image(0, 0, media.ROWS_W, 76, 'lumen/list_pill.png', 'lumen_focus', '32', lit), image(12, 12, 52, 52, '$INFO[%s]' % said('icon'), None, None, None, E('aspectratio', 'keep')), texts(False), texts(True)), params={'c': '0'})


def files_card(g):
	"""L_FilesCard_...: the $PARAM[c]-th card of a wall: build_media.py wall()."""
	said, lit, (w, h) = (lambda what: of_files('c%s.%s' % (NTH, what))), 'String.IsEqual(%s,%s)' % (of_files('at'), NTH), g.picture
	shape = 'poster' if g.name == 'posters' else 'landscape'
	size, mask = min(w, h) // 2, 'lumen/mask_%s.png' % shape
	return include('L_FilesCard_' + g.name, control('group', vis('!String.IsEmpty(%s)' % said('name')), anim('Conditional', effect('zoom', '100', '105', '1', center='%d,%d' % g.zoom_at), condition='%s + !Skin.HasSetting(lumen_no_zoom)' % lit),
		image(-20, 6, w + 80, h + 80, 'lumen/shadow_%s.png' % shape, None, None, lit),
		control('image', *box(20, 20, w, h), E('texture', 'lumen/white.png', diffuse=mask, colordiffuse=media.CARD_BACK)),
		control('image', *box(20, 20, w, h), E('texture', '$INFO[%s]' % said('art'), background='true', diffuse=mask), E('aspectratio', 'scale', scalediffuse='false')),
		control('image', *box(20 + (w - size) // 2, 20 + (h - size) // 2, size, size), E('texture', '$INFO[%s]' % said('icon'), background='true'), E('aspectratio', 'keep')),
		image(w - 50, 22, 68, 68, 'lumen/badge_check.png', None, None, 'Integer.IsGreater(%s,0)' % said('seen')),
		image(32, h + 2, w - 24, 6, 'lumen/prog/w%d_$INFO[%s].png' % (188 if w < 230 else 360, said('percent')), None, None, 'Integer.IsGreater(%s,0)' % said('percent')),
		*[label(20, h + 28 if g.name == 'posters' else h + 24, w, 36, 'L_Meta', colour, '$INFO[%s]' % said('name'), None, None, vis(on), media.STILL) for colour, on in (('lumen_text', lit), ('lumen_text_dim', '!' + lit))],
		image(10, 10, w + 20, h + 20, 'lumen/ring_%s.png' % shape, None, None, lit)), params={'c': '0'})


BAR_H = media.ROWS_SHOWN * media.ROW - 12  # fit_screens.py makes it higher on a taller screen, as the list's own


def handle():
	"""The handle of the list's scroll bar. Kodi has no way to draw one at a height that is only known then, so it is a column of pieces of 1, 2, 4 .. px: first as many as it is from the top, unseen, then its own. lumen/about.py _handle() says which."""
	bits = [1 << n for n in range(11)]
	there = lambda what, n: 'String.Contains(%s,.%s%d.)' % (of_files('handle'), what, n)
	bar = lambda h, name, cond=None, **how: control('image', E('width', 8), E('height', h), E('texture', 'lumen/' + name, colordiffuse='lumen_disabled', **how), vis(cond))
	return control('grouplist', *box(0, 0, 8), E('height', BAR_H), E('orientation', 'vertical'), E('itemgap', 0), vis('!String.IsEmpty(%s)' % of_files('handle')),
		*[control('group', E('width', 8), E('height', n), vis(there('y', n))) for n in reversed(bits)], bar(4, 'scroll_end.png'), *[bar(n, 'white.png', there('h', n)) for n in reversed(bits)], bar(4, 'scroll_end.png', flipy='true'))


def files_left():
	"""L_FilesLeft: on the page that opens, what the list showed, on its way out. L_FilesPersonLeft: on a person's, with the picture too, as that says nothing of them."""
	lit = lambda n: 'String.IsEqual(%s,%d)' % (of_files('at'), n)
	says = lambda name: '$INFO[%s]' % of_files(name)
	# the buttons' texts are labels beside them: Kodi cuts a button's own in the first picture, before it has its width
	word_ = lambda id: control('label', E('width', 'auto', min='50'), E('height', 64), E('font', 'L_MenuFocus'), E('textcolor', 'lumen_text'), E('aligny', 'center'), E('label', says('b%d' % id)), vis('!String.IsEmpty(%s)' % of_files('b%d' % id)))
	pill_ = lambda id: control('button', E('width', 'auto', min='110'), E('height', 64), E('font', 'L_MenuFocus'), *[E(k, '00FFFFFF') for k in ('textcolor', 'focusedcolor')], E('align', 'center'), E('aligny', 'center'), E('textoffsetx', 30),
		*[E(k, 'lumen/pill.png', border='32', colordiffuse='lumen_button') for k in ('texturefocus', 'texturenofocus')], E('label', says('b%d' % id)), vis('!String.IsEmpty(%s)' % of_files('b%d' % id)))
	none = 'String.StartsWith({0},default) | String.IsEmpty({0})'.format(of_files('icon'))
	px, py, pw, ph = PREVIEW
	head = [label(40, 48, 1300, 40, 'L_Header', 'lumen_text_dim', says('crumbs')), label(1380, 48, 500, 40, 'L_Clock', 'lumen_text_dim', '$INFO[System.Time]', None, 'right', vis('!Skin.HasSetting(lumen_no_clock)')), label(40, 114, SCREEN_W - 80, 96, 'L_Title', 'lumen_text', says('title')),
		control('grouplist', *box(40, media.PILLS_Y, SCREEN_W - 80, 64), E('orientation', 'horizontal'), E('itemgap', 8), *[pill_(id) for id in FILE_PILLS]), control('grouplist', *box(70, media.PILLS_Y, SCREEN_W - 110, 64), E('orientation', 'horizontal'), E('itemgap', 68), *[word_(id) for id in FILE_PILLS])]
	beside_ = [control('group', vis('!%s + [%s]' % (PICTURED, none)), *media.beside('lumen/settings/videos_art.png')),
		control('image', *box(px, py, pw, ph), E('texture', says('icon'), background='true'), E('aspectratio', 'keep', align='left', aligny='top'), vis('!%s + ![%s]' % (PICTURED, none))),
		label(px, py + ph + 14, pw, 44, 'L_MenuFocus', 'lumen_text', says('name'), None, None, media.STILL), label(px, py + ph + 58, pw, 36, 'L_Meta', 'CCFFFFFF', says('facts')),
		control('textbox', *box(px, py + ph + 104, pw, media.text_h(9)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('label', says('plot')))]
	bar_ = control('group', *box(1300, media.ROWS_Y + 4), vis('!String.IsEmpty(%s)' % of_files('bar')), control('image', *box(0, 0, 8, BAR_H), E('texture', 'lumen/scrollbar.png', border='0,4,0,4', colordiffuse='lumen_soft')), handle())
	rows_ = [bar_, *[control('group', *box(x, y), vis(when), use('L_FilesRow', c=n)) for n, x, y, when in ROWS_OF.places]]
	def cards_(g):
		for n, x, y, when in g.places:
			mine = '%s + %s' % (FROM_FILES, lit(n))
			yield control('group', *box(x, y), vis(when), *chosen_leaves(mine, dict(center='%d,%d' % (x + g.zoom_at[0], y + g.zoom_at[1]), **OUT)), from_there('%s + !%s' % (FROM_FILES, lit(n)), OTHERS_GO), use('L_FilesCard_' + g.name, c=n))
	preview = control('group', vis('%s + %s' % (IN_LIST, PICTURED)), rounded_at(PREVIEW, says('art')))
	shrunk = lambda: [control('group', leaves_up(FROM_FILES), *head, control('group', vis(IN_LIST), *rows_, *beside_)), control('group', vis('!' + IN_LIST), row_moves(FROM_FILES), *[control('group', vis('String.IsEqual(%s,%s)' % (of_files('view'), g.name)), *cards_(g)) for g in GRIDS])]
	large = next(p for _, p in pictures('L_Backdrop') if as_one(p)[2] == 1440)
	return [files_row(), *[files_card(g) for g in GRIDS], include('L_FilesLeft', standing(FROM_FILES, GOING, *shrunk())),
		include('L_FilesPersonLeft', control('group', vis(stage(OF_FILES)), E('include', 'L_FilesLeft'), standing(FROM_FILES, GOING, control('group', leaves_up(FROM_FILES), preview)))),
		include('L_FilesPersonArt', control('group', vis(stage(OF_FILES)), standing('%s + !%s' % (FROM_FILES, IN_LIST), 340, control('group', goes(FROM_FILES, 300), *still(says('art'), large)))))]


def rounded_at(place, art, *moves_):
	"""A picture with the corners of a card, there."""
	return control('image', *box(*place), E('aspectratio', 'scale', scalediffuse='false'), E('texture', art, background='true', diffuse='lumen/' + WIDE.mask), *moves_)


def files_pictures():
	"""The picture, between its place beside the list (or behind a wall, which is Home's large one) and the page's. L_FilesArt: on the page, the list's under the page's own, which comes with L_FilesGrows; L_FilesEdge as L_ArtEdge.
	L_FilesEpGrows, L_AboutGrows, L_FilesEpArt: the same on the dialogs over that list, whose own picture stays under them: Kodi moves the two windows a picture or two apart. On the list: L_FilesPicture, the picture beside it, L_FilesBackdrop, the one behind a wall, and L_FilesUnder: the page's, back to there."""
	out, lists = [], {name: [] for name in ('L_FilesPicture', 'L_FilesBackdrop', 'L_FilesUnder', 'L_AboutGrows', 'L_FilesEpArt')}
	zoom = lambda start, end, middle, **how: effect('zoom', '%.3f' % (100 * start), '%.3f' % (100 * end), str(GROWS), center=middle, **(how or OUT)) if start != end else None
	comes = effect('fade', '0', '100', '260')
	large = next(p for _, p in pictures('L_Backdrop') if as_one(p)[2] == 1440)
	at_end = effect('fade', '0', '100', '1', delay=str(GROWS - 1))
	landing_ = lambda time, *c: control('group', vis(OVER_FILES), anim('Hidden', effect('fade', '100', '100', str(time))), turns(OVER_FILES, effect('fade', '0', '0', '1')), *c)
	box_up, box_centre = grows(PREVIEW, PLAIN_PLACE)
	box_down, box_back = grows(PLAIN_PLACE, PREVIEW)
	for i, (info_is, of_info) in enumerate(pictures('L_InfoBackdrop')):
		b = as_one(of_info)
		(up, centre), (down, back), (l_up, l_centre), (l_down, l_back) = grows(PREVIEW, b), grows(b, PREVIEW), grows(as_one(large), b), grows(b, as_one(large))
		rims = edges(False) if b[2] == SCREEN_W else []
		def own(where):
			"""The page's own, as it comes out of the list's."""
			_, part_list = whole_there(b, '%s + %s + %s' % (where, IN_LIST, PICTURED), GROWS, **OUT)
			return [from_there('%s + %s + %s' % (where, IN_LIST, PICTURED), comes, zoom(down, 1, back)), part_list, from_there('%s + !%s + %s' % (where, IN_LIST, PICTURED), comes, zoom(l_down, 1, l_back)), from_there('%s + !%s' % (where, PICTURED), effect('fade', '0', '100', '300'))]
		from_list, from_wall = '%s + %s + %s' % (FROM_FILES, IN_LIST, PICTURED), '%s + !%s + %s' % (FROM_FILES, IN_LIST, PICTURED)
		all_list, _ = whole_there(b, from_list, GROWS, **OUT)
		ep_list = '%s + %s + %s' % (EP_FILES, IN_LIST, PICTURED)
		ep_all, _ = whole_there(b, ep_list, GROWS, **OUT)
		theirs, last = '$INFO[%s]' % of_files('art'), effect('fade', '100', '0', '200', delay=str(GROWS - 20))
		part = effect('fade', '100', '0', '220', delay='60') if all_list else last  # the page shows a part of it: the rest, which stays bright without the page's dark edges, goes as the page's comes
		out += [include('L_FilesGrows%d' % i, *own(FROM_FILES)), include('L_FilesEpGrows%d' % i, *own(EP_FILES)),
			include('L_FilesEpArt%d' % i, standing(ep_list, GROWS + 200, control('group', from_there(ep_list, part, zoom(down, 1, back)), rounded_at(b, theirs, ep_all)))),
			include('L_FilesArt%d' % i, standing(from_list, GROWS + 200, control('group', from_there(from_list, part, zoom(down, 1, back)), rounded_at(b, theirs, all_list))),
				standing(from_wall, GROWS + 200, control('group', from_there(from_wall, last, zoom(1, l_up, l_centre)), *still(theirs, large))))]
		lists['L_AboutGrows'].append(E('include', 'L_FilesEpGrows%d' % i, condition=info_is))
		# back: on the list
		films = [(page, '$EXP[L_TripFiles%s]' % name) for page, name in ((FILM, 'Film'), (SERIES, 'Show'))]
		def shrinks(where, when, start, art, others=None):
			"""The page's picture, back into the one beside the list, or behind the wall. start(where, ..): from_there() or turns(). others: the page has another picture than the list.
			The moves are on groups that are always there: an episode's picture comes late, when the list is covered, and Kodi only starts again what it has seen without its condition."""
			mine, walls_ = '%s%s + %s + %s' % (where, when, IN_LIST, PICTURED), '%s%s + !%s + %s' % (where, when, IN_LIST, PICTURED)
			all_back, part_back = whole_there(b, mine, GROWS, True, start, **OUT)
			return [control('group', vis('%s + %s' % (IN_LIST, PICTURED)), start(mine, effect('zoom', '100', '%.3f' % (100 * down), str(GROWS), center=back, **OUT)),
					control('group', start(mine, effect('fade', '100', '0', '160', delay='60')), part_back, *art(still, of_info)), control('group', start(mine, effect('fade', '0', '100', '140')), all_back, *art(lambda a, place: [rounded_at(b, a)], of_info)),
					control('group', start(mine, effect('fade', '0', '100', '220', delay='140')), all_back, control('group', vis(others), rounded_at(b, theirs))) if others else None,  # it turns into the list's on the way
					control('group', start(mine, effect('fade', '100', '0', '160')), *rims) if rims else None),
				control('group', vis('!%s + %s' % (IN_LIST, PICTURED)), start(walls_, effect('fade', '100', '0', '200', delay='140'), zoom(1, l_down, l_back)), *art(still, of_info), control('group', start(walls_, effect('fade', '0', '100', '100')), *rims) if rims else None),
				control('group', vis('!' + PICTURED), start('%s%s + !%s' % (where, when, PICTURED), effect('fade', '100', '0', '300')), *art(still, of_info))]
		fanart = lambda page: lambda draw, place: [*draw('$INFO[Window(Home).Property(lumen.%s.fanart)]' % page.what, place), *([dimmed(vis(SCROLLED))] if page is FILM and draw is still else [])]
		of_dialog = lambda draw, place: [control('group', vis(has), *draw('$INFO[Window(Home).Property(lumen.%s)]' % art, place)) for has, art in (('!%s + %s' % (ABOUT_LAST, HAS_STILL), 'ep.still'), ('!%s + %s' % (ABOUT_LAST, HAS_STILL[1:]), 'show.fanart'), (ABOUT_LAST, 'about.fanart'))]
		out += [include('L_FilesUnder%d' % i, *[standing(where, 540, *shrinks(where, '', from_there, fanart(page), '!String.IsEqual(%s,Window(Home).Property(lumen.%s.fanart))' % (of_files('art'), page.what))) for page, where in films],
				standing('$EXP[L_TripFilesSomeone]', 340, control('group', goes('$EXP[L_TripFilesSomeone]', 300), *still('$INFO[Window(Home).Property(lumen.person.fanart)]', of_info))),
				landing_(540, control('group', vis('!%s | %s' % (ABOUT_LAST, PLAIN_FANART)), *shrinks('!' + OVER_FILES, '', turns, of_dialog, '!%s + %s' % (ABOUT_LAST, HAS_STILL))))),
			include('L_FilesBackdrop%d' % i, from_there('%s + !$EXP[L_TripFilesSomeone]' % FILES_BACK, effect('fade', '0', '100', '200'), zoom(l_up, 1, l_centre)),
				turns(OVER_FILES, effect('fade', '100', '0', '200', delay='100'), zoom(1, l_up, l_centre)), turns('!' + OVER_FILES, effect('fade', '0', '100', '200'), zoom(l_up, 1, l_centre)))]
		lists['L_FilesEpArt'].append(E('include', 'L_FilesEpArt%d' % i, condition=info_is))
		for name in ('L_FilesUnder', 'L_FilesBackdrop'):
			lists[name].append(E('include', '%s%d' % (name, i), condition=info_is))
	boxed = '%s + !%s' % (PLAIN, PLAIN_FANART)
	lists['L_FilesPicture'] += [turns(boxed, effect('fade', '100', '0', '120', delay='30'), effect('zoom', '100', '%.3f' % (100 * box_up), str(GROWS), center=box_centre, **OUT)), from_there('%s + !$EXP[L_TripFilesSomeone] + %s' % (FILES_BACK, PICTURED), at_end), from_there('%s + [$EXP[L_TripFilesSomeone] | !%s]' % (FILES_BACK, PICTURED), *from_above()),
		turns('!%s + [%s | %s]' % (OVER_FILES, PICTURED, ABOUT_LAST), at_end), turns('!%s + !%s + !%s' % (OVER_FILES, PICTURED, ABOUT_LAST), *from_above())]  # without a picture that comes back to it, with the words
	if WIDER:  # the dialog's, over it, doesn't stay whole there: it would show through
		lists['L_FilesPicture'].insert(1, turns('%s + ![%s]' % (OVER_FILES, boxed), effect('fade', '100', '0', '100', delay='40')))
	lists['L_FilesBackdrop'].append(from_there('$EXP[L_TripFilesSomeone]', effect('fade', '0', '100', '300')))
	lists['L_FilesUnder'].append(landing_(GROWS, control('group', vis('%s + !%s' % (ABOUT_LAST, PLAIN_FANART)), turns('!' + OVER_FILES, effect('zoom', '100', '%.3f' % (100 * box_down), str(GROWS), center=box_back, **OUT)),
		control('group', turns('!%s + !%s' % (OVER_FILES, IN_LIST), effect('fade', '100', '0', '160')), rounded_at(PLAIN_PLACE, '$INFO[Window(Home).Property(lumen.about.picture)]')))))
	return [*out, *[include(name, *each) for name, each in lists.items()], include('L_FilesEdge', standing('%s + %s' % (FROM_FILES, PICTURED), GROWS, control('group', goes(FROM_FILES, GROWS), *edges(False))))]


ABOUT_LAST = '!String.IsEmpty(%s)' % of_files('plain')  # of the two dialogs, the plain page was the last one over the list (lumen/about.py)


def files_back():
	"""On the list: L_FilesComes, what its parts do as it comes back, and as one of those dialogs opens over it and closes; L_FilesOver: what was on the page, on its way out. What was on the dialogs goes with them."""
	up = effect('fade', '100', '0', '120'), slides('0,0', '0,-%d' % UP, MOVES)
	film, show, someone = ('$EXP[L_TripFiles%s]' % name for name in ('Film', 'Show', 'Someone'))
	return [include('L_FilesComes', from_there(FILES_BACK, *from_above()), turns(OVER_FILES, *up), turns('!' + OVER_FILES, *from_above())),
		include('L_FilesOver', control('group', vis('!' + SCROLLED), use('L_FilmGoes', where=film), use('L_FilmPeople', where=film), standing(film, 360, FILM.head(goes_down(film)))), control('group', vis(SCROLLED), use('L_MoreLeft', where=film)),
			use('L_ShowGoes', where=show), standing(show, 360, SERIES.head(goes_down(show))), use('L_PersonLeft', where=someone, by='0,%d' % UP, low='0,%d' % UP))]


def about_moves():
	"""The plain page over that list (build_about.py), which is an episode's to it: EP_FILES, when it opens at once. L_AboutOpens: for its window; L_AboutBase: the dark under it, as L_EpBase; L_AboutPicture: a picture that isn't behind it but on it."""
	gives_back = anim('WindowClose', effect('fade', '100', '0', '1'), condition='%s + String.IsEqual(Window(Home).Property(lumen.about.state),plain)' % ON_FILES)
	down, back = grows(PLAIN_PLACE, PREVIEW)
	opens = lambda *effects: from_there(EP_FILES, *effects)
	return [include('L_AboutOpens', anim('WindowOpen', effect('fade', '0', '100', '200'), condition='!' + EP_FILES), anim('WindowClose', effect('fade', '100', '0', '100'))),
		include('L_AboutBase', opens(effect('fade', '0', '100', '1', delay='299')), gives_back), include('L_AboutArt', E('include', 'L_AboutGrows'), gives_back),
		include('L_AboutPicture', from_there('%s + %s' % (EP_FILES, IN_LIST), effect('zoom', '%.3f' % (100 * down), '100', str(GROWS), center=back, **OUT)), from_there('%s + !%s' % (EP_FILES, IN_LIST), *from_below()), gives_back),
		include('L_AboutWords', opens(*from_below()), anim('WindowClose', effect('slide', '0,0', '0,70', '100', **OUT), condition=ON_FILES))]


def files_parts():
	return [*about_moves(), *files_left(), *files_pictures(), *files_back(), *[var(name, values) for name, values in files_vars.items()]]


def var(name, values):
	return E('variable', *[E('value', value, condition=cond) for cond, value in values], name=name)


def places_vars(count=None):
	"""The variables made for each place, and none are left."""
	out = []
	for name, values in made.items():
		if NTH not in name:
			out.append(var(name, values))
			continue
		for c in range(count or (POSTERS if POSTERS.name in name else WIDE).places):
			nth = lambda text: text and text.replace(NTH, str(c))
			out.append(var(nth(name), [(nth(cond), nth(value)) for cond, value in values if cond is None or 'false' not in cond]))
	made.clear()
	return out


def row_vars():
	"""What a row's title is, and of the next one that shows its title, the place of its own last card, and its posters. L_TripBelow...: that row is it, or
	would be if none before it is."""
	titles, below, nexts = [], [], []
	for p in home.pages():
		rows = p['rows']
		music = home.find_rows(1320, '!' + home.MUSIC_FIRST) if p['page'] == 'search' else []  # below films and shows, from which one can come to an info page
		for i, r in enumerate(rows + music):
			if r not in music:
				titles.append((home.on_rows([r]), r['title']))
			if i:
				before = rows if r in music else rows[max(0, i - 1 - home.GAP):i]
				below.append(E('expression', '[%s]%s' % (home.on_rows(before), ' + ' + home.has_cards(r) if 'n' in r else ' + ' + r['shown'] if 'shown' in r else ''), name='L_TripBelow%d' % r['id']))
				nexts.append(r)
	each = lambda says, rows: [('$EXP[L_TripBelow%d]' % r['id'], says(r)) for r in rows]
	is_ = lambda r: {'L_PosterRow': POSTERS_BELOW, 'L_LandscapeRow': WIDE_BELOW, 'L_FindRow': r.get('style')}[r['include']]
	picture = lambda r: 'fanart' if r['include'] == 'L_LandscapeRow' else 'poster'
	found = [r for r in nexts if 'style' in r]
	others = [r for r in nexts if r not in found]
	place = lambda r, c: 'Container(%d).ListItemPosition(%d)' % (r['id'], c * 4 if r['style'] == 'songs' else c)
	covers = lambda c: [one for r in found for one in (('$EXP[L_TripBelow%d] + !String.IsEmpty(%s.Property(cover))' % (r['id'], place(r, c)), '$INFO[%s.Property(cover)]' % place(r, c)),
		('$EXP[L_TripBelow%d] + !String.IsEmpty(%s.Label)' % (r['id'], place(r, c)), NO_COVER), ('$EXP[L_TripBelow%d]' % r['id'], ''))]
	return [*below, var('L_TripTitle', titles), var('L_TripNext', each(lambda r: r['title'], nexts)), var('L_TripNextAt', each(lambda r: '$INFO[Container(%d).Position]' % r['id'], nexts)),
	        var('L_TripNextIs', [*each(is_, [r for r in nexts if 'n' not in r]), ('$EXP[L_NextStyled]', STYLED), (None, POSTERS_BELOW)]),  # Home's rows (n): the first is never below another
	        *[var('L_TripNext%d' % c, each(lambda r: '$INFO[Container({0}).ListItemPosition({1}).Property({2})]$INFO[Container({0}).ListItemPosition({1}).Property(no{2})]'.format(r['id'], c, picture(r)), others) + covers(c)) for c in range(POSTERS.places)],
	        *[var('L_TripNextName%d' % c, each(lambda r: '$INFO[%s.Label]' % place(r, c), [r for r in found if r['style'] == 'songs'])) for c in MUSIC_NAMES]]


# the parts of the pages with text in them, for what they do by themselves: includes of animations alone
TEXTED = re.compile(r'L_(Mv|Sh|Ep|ShEp)(Meta|Plot|PlotLower|Play|Button\d|Buttons|Lower|Lowest|Head|Cast)|L_Pn(Text|Button|Row)|L_Back(Meta|Plot|Hero)|L_HomeBarBack|L_ListHero')
SMOOTH = re.compile('L_(EpFlies|EpFliesBack|RollBack|FoldBack|ListTurns|ListCard)')  # a card or two that go far, each from any place to any other: many movements, few texts
UPPER = re.compile('Meta|Plot|Head|Hero|Text')


def in_steps(root):
	"""What has text moves by whole pixels (whole_pixels.py). The words at the top of a page, which are two texts that change over, take the steps of their fades together, and
	what is under them in the pictures between."""
	def phase(e):
		if e.tag == 'include':
			return 0 if TEXTED.fullmatch(e.attrs['name']) and UPPER.search(e.attrs['name']) else 1
		return 0 if e.attrs.get('type') == 'label' and any(getattr(c, 'tag', '') == 'font' and c.children[0] in ('L_Plot', 'L_Meta') for c in e.children) else None
	step_all(root.children, TEXTED, phase, SMOOTH)


def twice():
	"""The names that two files give: Kodi would take either. But of the two files for the looks of the Library tab it loads one, as of those with
	the Music tab and without, and of the rings of Home's rows for cards that grow and for those that don't."""
	of = {}
	for name in sorted(os.listdir(XML)):
		if name.startswith('Includes') and not name.startswith('Includes_LumenTripStyle') and not name.endswith('Wide.xml') and name not in ('Includes_LumenRingWayPlain.xml', 'Includes_LumenTripColumns.xml', 'Includes_LumenTripDetails.xml', 'Includes_LumenTripDetailsSide.xml', 'Includes_LumenOverTripColumns.xml', 'Includes_LumenOverTripDetails.xml', 'Includes_LumenOverTripDetailsSide.xml', 'Includes_LumenRowStyles.xml', 'Includes_LumenTopBarMusic.xml', 'Includes_LumenSlotsMusic.xml'):  # the latter is read before those it takes the place of
			for e in ET.parse(os.path.join(XML, name)).getroot():
				if e.tag in ('include', 'variable', 'expression') and e.get('name'):
					of.setdefault((e.tag, e.get('name')), []).append(name)
	return {name: files for (_, name), files in of.items() if len(files) > 1}


def twice_over():
	"""The files with tween="quadratic" easing="inout": in Kodi's Tween.h it has got there after half the time, and then starts again from the beginning."""
	return [name for name in sorted(os.listdir(XML)) if name.endswith('.xml') and any(
		e.get('tween') == 'quadratic' and e.get('easing') == 'inout' for e in ET.parse(os.path.join(XML, name)).iter())]


# --- Back from the source list ---------------------------------------------------------------------------------------------------------------------

FOLD_T, FOLD_LATE = 260, 100  # the list is gone in the first 100 ms (L_WinFade), and nothing moves before
FOLDING = dict(tween='sine', easing='inout')
PANEL_ART = 1240, 120, 640, 360  # the picture of List's panel, all of it (build_sources.py panel()): the panel shows it from 128 to 472
PANEL_SHOWS = 1240, 128, 640, 344
HEAD_MIDDLE, HEAD_LOGO_MIDDLE = 81, 67  # the list's first line (build_sources.py header()): its text, and a logo in its place, whose room is as high as few are: most stand lower in it
HEAD_LOGO = {True: 70, False: 54}  # how high the logo is there, in place of a film's title, and of a show's, which is smaller
FONTS = {'L_Title': 72, 'L_PageTitle': 44, 'L_Search': 34}
LINE_OF_TITLE = 87  # a line of L_Title
NAMED = '!String.IsEmpty(Window(Home).Property(lumen.curtain.name))'  # an episode: the line starts with the show's name, and is smaller
FOLDS_TO = {at: '$EXP[L_FoldTo_%s]' % at for at in ('movie', 'show', 'ep', 'card')}
FROM_PANEL = 'String.IsEqual(Window(Home).Property(lumen.fold),panel)'
FOLD_GOES = '$EXP[L_FoldGoes]'


def folds_from(where, *effects):
	"""What a part does from then on: a page is switched off under the list (L_Covered), and on again in the same picture as the curtain's parts start. An episode's page opens again."""
	return (from_there if where.startswith(FOLDS_TO['ep']) else turns)(where, *effects)


def folds_late(where, delay=130, time=180):
	"""What the list's page has and the list hadn't: there by the time that what travels is."""
	return folds_from(where, effect('fade', '0', '100', str(time), delay=str(delay)))


def unseen_till(where, ms=FOLD_LATE + FOLD_T - 20):
	"""Something else lands in its place."""
	return folds_from(where, effect('fade', '0', '100', '20', delay=str(ms)))


def folding(start, end, centre):
	return effect('zoom', start, end, str(FOLD_T), center=centre, delay=str(FOLD_LATE), **FOLDING)


def out_of_head(where, top, h, small, name=False, left=0, line=LINE_OF_TITLE):
	"""A title, from the list's first line to its own place: a logo in its room, top and h, or (name) the last line of a text that ends there. small: how high it is there, or its font. left: its own, from the page's left edge."""
	s = FONTS[small] / FONTS['L_Title'] if name else small / h
	own, there = (top + h - line / 2, HEAD_MIDDLE) if name else (top + h / 2, HEAD_LOGO_MIDDLE)
	return folds_from(where, folding('%.2f' % (100 * s), '100', '%.2f,%.2f' % (-left * s / (1 - s), (there - s * own) / (1 - s))))


def folded(where, goes_, *controls):
	"""Controls that are there only while the page's picture comes out of the panel. Gone with the condition, Kodi wouldn't undo what they did, and the next time they would have done it already: so it goes through them a little longer, unseen."""
	when = '%s + %s' % (where, FROM_PANEL)
	if where == FOLDS_TO['ep']:  # no longer than that holds; its page opens again
		return standing(when, FOLD_LATE + FOLD_T, control('group', goes_, *controls))
	return control('group', vis(when), anim('Hidden', effect('fade', '0', '0', '60')), control('group', goes_, *controls))


def fold_rims(b, where):
	"""Black that softens the picture's edges that are the screen's, until they are there: in front of it, in its group."""
	x, y, w, h = b
	rim = lambda place, texture, **flip: control('image', *box(*place), E('texture', texture, **flip))
	up = 300 * (y > 0)  # Small goes on above its place, mirrored
	rims = [rim((x, y, w, 120), 'lumen/grad_bottom.png', flipy='true')] * (y == 0) + [rim((x + w - 160, y - up, 160, h + up), 'lumen/grad_left.png', flipx='true')] * (x + w == SCREEN_W)
	rims += [rim((x, y, 320, h), 'lumen/grad_left.png')] * bool(rims)  # its mask isn't black at its end
	return [folded(where, fold_soft(where), *rims)] if rims else []


def fold_soft(where):
	ms = 80 if WIDER else 110  # the picture's edge has a longer way to the screen's
	return folds_from(where, effect('fade', '100', '0', str(ms), delay=str(FOLD_LATE + FOLD_T - ms), tween='quadratic', easing='in'))


def fold_dark(where):
	"""Black behind the picture on its way out of the panel: at its left and its bottom it is darker than the page."""
	return folded(where, fold_soft(where), image(-960, 0, 3840, 1600, 'lumen/white.png', 'FF000000', None, None))


def twice_titled(what):
	return '[Skin.HasSetting(lumen_original_titles) + Skin.HasSetting(lumen_translated_titles) + !String.IsEmpty(%s)]' % what


def fold_titles(where, twice, logo, name, logo2, name2, film):
	"""(what the logo does, what the name does). twice: with the translated title below; the places are (top, height), with it and without. film: when it is a film."""
	kinds = [(film, True), ('!' + film, False)] if film not in (True, False) else [(None, film)]
	logos, names = [], []
	for cond, is_film in kinds:
		for when, l, n in ((None, logo, name),) if twice is None else (('!' + twice, logo, name), (twice, logo2, name2)):
			on = ' + '.join(filter(None, (where, cond, when)))
			logos.append(out_of_head(on, *l, HEAD_LOGO[is_film]))
			names.append(out_of_head(on, *n, 'L_PageTitle' if is_film else 'L_Search', True))
	return logos, names


def fold_art(b, where, as_card):
	"""The page's picture, in its place b: out of the panel's once that has gone, or from all of the screen, where it was behind the list."""
	out = []
	for when, a in ((FROM_PANEL, PANEL_ART), ('!' + FROM_PANEL, (0, 0, SCREEN_W, SCREEN_H))):
		s, centre = grows(b, a)
		if abs(s - 1) > .001:
			dim = [effect('fade', '45', '100', str(FOLD_T), delay=str(FOLD_LATE))] if as_card and a[2] == SCREEN_W else []  # a card has nothing dark over it, and the list had
			out.append(folds_from('%s + %s' % (where, when), folding('%.3f' % (100 * s), '100', centre), *dim))
			if a is PANEL_ART:  # another shape of screen shows a part of it: after the one above, so before it for Kodi, about the page's own place
				out += filter(None, whole_there(b, '%s + %s' % (where, when), FOLD_T, start=folds_from, delay=str(FOLD_LATE), **FOLDING)[1:])
	return out


def fold_moves(body):
	"""Gives the parts of the pages that Play is on, and of Home, what they do as the source list over them closes on Back (plugin.video.lumen lumen/fold.py): the list's title goes to the page's,
	its picture to the page's, and the chosen source becomes the button, or the card's ring (build_sources.py fold_plate()). L_FoldPicture: on the curtain, the panel's picture, over the page's: it gives way to that as the panel goes, before anything moves."""
	by_name = {i.attrs['name']: i for i in body if getattr(i, 'attrs', {}).get('name') and i.tag == 'include'}
	def more(name, *moves_):
		i = by_name[name]
		defined = next((c for c in i.children if getattr(c, 'tag', '') == 'definition'), i)
		defined.children += list(moves_)
	film, show, ep, card = (FOLDS_TO[k] for k in ('movie', 'show', 'ep', 'card'))
	for where, prefix, twice, places, late_ in (
			(film, 'Mv', twice_titled('Window(Home).Property(lumen.movie.translated)'), ((70, 200), (110, 160), (70, 160), (110, 120), True), ('Meta', 'Plot', 'Late', 'Button1', 'Button2', 'Button3', 'Button4', 'Lower', 'Rows')),
			(show, 'Sh', twice_titled('Window(Home).Property(lumen.show.translated)'), ((90, 220), (140, 170), (90, 180), (140, 130), False), ('Meta', 'Plot', 'Late', 'Button1', 'Button2', 'Button3', 'Button4', 'Lower', 'Lowest')),
			(ep, 'Ep', None, ((70, 170), (100, 140), None, None, False), ('Meta', 'Plot', 'Late', 'Button1', 'Button2', 'Button3', 'Button4', 'Lower'))):
		logos, names = fold_titles(where, twice, *places)
		more('L_%sLogo' % prefix, *logos)
		more('L_%sName' % prefix, *names)
		more('L_%sPlay' % prefix, unseen_till(where))
		for name in late_:
			more('L_%s%s' % (prefix, name), folds_late(where, *((210, 150) if name.startswith(('Button', 'Late', 'Plot')) else ())))  # the source passes over these
	more('L_EpHead', unseen_till(ep))
	logos, names = fold_titles(card, twice_titled('Window(Home).Property(lumen.curtain.translated)'), (120, 190), (160, 150), (120, 150), (160, 110), '!' + NAMED[1:])
	logo = '!String.IsEmpty(Window(Home).Property(lumen.curtain.logo))'
	for anims, when in ((logos, logo), (names, logo[1:])):
		for a in anims:
			a.attrs['condition'] += ' + ' + when
	more('L_BackTitle', *logos, *names)
	for name in ('BackMeta', 'BackPlot', 'HomeBarBack', 'HomeClockBack', 'HomeGearBack'):
		more('L_' + name, folds_late(card, *((210, 150) if name == 'BackPlot' else ())))
	page = '[%s | %s]' % (film, show)
	lists = {name: [] for name in ('L_FoldArt', 'L_FoldEpArt', 'L_FoldHomeArt', 'L_FoldArtEdge', 'L_FoldEpArtEdge', 'L_FoldHomeArtEdge', 'L_FoldPicture')}
	out = []
	for kind, by, at in (('', 'L_InfoBackdrop', '!%s' % AT_CARD_), ('Home', 'L_Backdrop', AT_CARD_)):
		for i, (when, of) in enumerate(pictures(by)):
			b = as_one(of)
			for name, where in (('L_FoldHomeArt', card),) if kind else (('L_FoldArt', page), ('L_FoldEpArt', ep)):
				out.append(include('%s%d' % (name, i), *fold_art(b, where, ',card)' in when.replace('!String.IsEqual(Skin.String(lumen_info_backdrop),card)', '').replace('!String.IsEqual(Skin.String(lumen_backdrop),card)', ''))))
				lists[name].append(E('include', '%s%d' % (name, i), condition=when))
				rims = fold_rims(b, where)
				if rims:
					out.append(include('%sEdge%d' % (name, i), *rims))
					lists[name + 'Edge'].append(E('include', '%sEdge%d' % (name, i), condition=when))
			s, centre = grows(PANEL_ART, b)
			out.append(include('L_FoldPicture%s%d' % (kind, i), control('image', *box(*PANEL_SHOWS), vis(at), E('aspectratio', 'scale', scalediffuse='false'), E('texture', '$INFO[Window(Home).Property(lumen.curtain.art)]', background='true', diffuse='lumen/mask_still.png'),
				*filter(None, whole_there(b, FOLD_GOES, FOLD_T, start=turns, delay=str(FOLD_LATE), **FOLDING)[:1]),
				anim('Conditional', effect('fade', '100', '0', '90', delay='50'), folding('100', '%.3f' % (100 * s), centre), condition=FOLD_GOES, reversible='false'))))
			lists['L_FoldPicture'].append(E('include', 'L_FoldPicture%s%d' % (kind, i), condition=when))
	more('L_RingBack', unseen_till(card))
	more('L_InfoArt', E('include', 'L_FoldArt'))
	more('L_EpArt', E('include', 'L_FoldEpArt'))
	more('L_HomePictureBack', E('include', 'L_FoldHomeArt'))
	more('L_ArtEdge', E('include', 'L_FoldArtEdge'))
	out.append(include('L_FoldLike', *[control('group', vis(when), id=str(id)) for id, when in ((77230, LIKE), (77231, MOVED))]))
	out += [include('L_FoldDark' + name, fold_dark(where)) for name, where in (('', page), ('Ep', ep), ('Home', card))]
	return [*out, *[include(name, *each) for name, each in lists.items()]]


AT_CARD_ = 'String.IsEqual(Window(Home).Property(lumen.curtain.at),card)'


if __name__ == '__main__':
	left, (film, film_leaves), (show, show_leaves), (someone, person_leaves) = home_left(), film_left(), show_left(), person_left()
	to_list = list_moves()  # before home_leaves(), which keeps what it asks for
	home_leaves_ = home_leaves()
	files_leaves_ = files_leaves()
	body = [*expressions(), *lights_up(), *files_parts(), *over_to_page(), *backdrop(), *person_art(), *left, *film, *show, *someone, *person_moves(), *episode_moves(), *home_back(), *to_list, *folds(), *FILM.moves(), *SERIES.moves(),
	        include('L_HomeLeaves', *home_leaves_), include(AHEAD, *ahead(home_leaves_)),
	        include('L_ListLeaves', *list_leaves()),
	        include('L_FilmLeaves', *film_leaves), include('L_ShowLeaves', *show_leaves), include('L_PersonLeaves', *person_leaves), include('L_FilesLeaves', *files_leaves_)]
	body += fold_moves(body)
	with open(os.path.join(XML, '../../plugin.video.lumen/resources/lib/lumen/nav.py'), encoding='utf-8') as f:
		known = re.findall(r"'(\w+)'", re.search(r'^CARD = (.*)$', f.read(), re.M).group(1))
	if sorted(known) != sorted({*asked_for['p'], *asked_for['ref']}):
		raise SystemExit('nav.py CARD should be %s' % sorted({*asked_for['p'], *asked_for['ref']}))
	root = E('includes', *row_vars(), *places_vars(), *body)
	in_steps(root)
	write('Includes_LumenTrip%s.xml' % ('Wide' if WIDER else ''), as_clicks(root), 'from a card on Home to its page, and back')
	for name, id in LEAVE.items():
		write('Custom_%d_Lumen%sLeaves.xml' % (id, name), leaves_by(name), 'what %s keeps as it closes' % {'Home': 'Home', 'List': 'the full list', 'Files': "Kodi's list of videos"}.get(name, "the %s's page" % name.lower()))
	for wall in WALLS:
		walls(wall)
	for wall in LINES:
		lined(wall)
	styled()
	if twice():
		raise SystemExit('names that are there twice: %s' % twice())
	if twice_over():
		raise SystemExit('quadratic inout, which moves twice, in: %s' % twice_over())
	if not WIDER:
		subprocess.run([sys.executable, os.path.abspath(__file__), '--wide'], check=True)
	print('ok')
