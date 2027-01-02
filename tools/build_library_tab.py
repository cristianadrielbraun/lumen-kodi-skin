"""Generates skin.lumen/xml/Includes_LumenLibraryTab.xml: the body of Home's Library tab (the drive), which shows what you have, Kodi's
library and Lumen's downloads together. Run: python3 tools/build_library_tab.py

It opens with the Overview (L_LibraryOverview; Lumen settings > Home > Library > Show overview): tiles with what is there, each of which leads to its
section. The sections show in one of four views, which Library view in the same place chooses (skin string lumen_library_view): Home reads that when it
loads (build_home.py; changing it reloads the skin), so only the chosen one is there. They have the sections as tabs, with
a line of buttons between them and the titles, or in a menu at the side, and the titles as posters or as lines with what is known of their files, beside which the title with the focus has its picture and its plot:
  wall          L_LibraryWall         tabs, posters
  columns       L_LibraryColumns      menu, posters
  details       L_LibraryDetails      tabs, lines
  details_side  L_LibraryDetailsSide  menu, lines
The downloads are the same list in all of them (L_DownloadsBody under a tab).
The walls have a Filter button, which opens a column of choices over them, and, sorted by title or by year, letters or decades at their right side:
moving over them moves the wall (lumen/browse.py). The full-list page has both under its row when it shows what you have (L_ListTools).
Each view has a section, Manage (a tab with only its drawing): look for new files, add a folder, and what Kodi couldn't identify (lumen/identify.py). With
nothing in Kodi's library that is what the tab is for, so it is always there but when its setting says no.
Cards and counts come from the add-on: plugin.video.lumen lumen/mine.py says how; what the downloads say while they run, from
lumen/downloads.py publish_page.

Ids: 1400 the tabs (1409 everything, 1401 movies, 1402 shows, 1408 collections, 1403 downloads, 1407 Manage), 1404 the buttons under them (1405 the order, 1406 the
filter), 1411 to 1414 the lists of titles, 1416 to 1419 their scroll bars; 1440 the menu, 1449 the disk, 1451 to 1457 what is beside it, 1461
to 1467 their scroll bars; 1490 what Manage has, 1491 the same under the tabs; 1500 the Overview, 1501 and 1502 its first tiles, 1511 to 1518 the others; 1600 the
letters of the movies' list and 1601 to 1627 each, 1800 the shows', 1900 the collections', 2100 what wasn't watched, 2200 everything. The downloads' own:
1160 to 1169 (Includes_Lumen.xml).
None of them may be another control's of Home: Kodi would send the cursor to either (clashes()).
"""
import itertools
import os
import re
import sys

import library_trip as trip
from build_dialogs import E, LITE, Comment, anim, box, child, control, effect, image, include, label, nav, pill, pill_button, row_light, row_list, use, use_if, vis, write

VIEW = 'String.IsEqual(Skin.String(lumen_library_view),%s)'
COLUMNS, DETAILS, DETAILS_SIDE = VIEW % 'columns', VIEW % 'details', VIEW % 'details_side'
WALL = '!%s + !%s + !%s' % (COLUMNS, DETAILS, DETAILS_SIDE)
VIEWS = ((WALL, 'L_LibraryWall'), (COLUMNS, 'L_LibraryColumns'), (DETAILS, 'L_LibraryDetails'), (DETAILS_SIDE, 'L_LibraryDetailsSide'))
TABBED, SIDE = '!%s + !%s' % (COLUMNS, DETAILS_SIDE), '[%s | %s]' % (COLUMNS, DETAILS_SIDE)  # where the sections are
POSTERS = '!%s + !%s' % (DETAILS, DETAILS_SIDE)
OVER, HAS_OVER = '$EXP[L_LibraryOver]', '$EXP[L_LibraryHasOver]'  # the Overview shows; there is one (over_vars())
AT = 'String.IsEqual(Window(Home).Property(lumen.lib.at),%s)'
# where Down goes from Home's top bar: (id, when)
INTO = ((1500, OVER), *[(id, '!%s + %s + %s' % (OVER, TABBED, AT % at)) for id, at in ((1409, 'all'), (1401, 'movies'), (1402, 'tv'), (1408, 'sets'), (1403, 'downloads'), (1407, 'manage'))],
        (1440, '!%s + %s' % (OVER, SIDE)))
TAB_OFF = 'Skin.HasSetting(lumen_no_library)'  # Lumen settings > Home > Library > Show the Library tab
PROP = 'Window(Home).Property(%s)'
HAS = '!String.IsEmpty(Window(Home).Property(%s))'
TAB = 9004  # Home's button of this page
TAB_ON = '!' + TAB_OFF
PAGE = 'String.IsEqual(Window(Home).Property(lumen.page),library)'
DL_ON = HAS % 'lumen.dl.enabled'
QUEUE = 'String.IsEqual(Window(Home).Property(lumen.dl.page.queue),true)'
EMPTY_DIR = 'special://profile/addon_data/plugin.video.lumen/rows/none/'  # nothing in it (build_home.py)
MOVIES, SHOWS, DOWNLOADS, LIBRARY, NOT_WATCHED, ALL, CONTINUE = (('$LOCALIZE[%d]' % n) for n in (31800, 31801, 31904, 31219, 31223, 31277, 31279))
DOWNLOADING, DOWNLOADED, FREE_UP = '$LOCALIZE[31804]', '$LOCALIZE[31803]', '$LOCALIZE[31264]'
DARK, DIM = 'FF141418', '99FFFFFF'
RUN = '$VAR[L_Run]action=%s)'
ALL_COUNT, MOVIE_COUNT, SHOW_COUNT, SET_COUNT = 'lumen.lib.all', 'lumen.lib.movies', 'lumen.lib.shows', 'lumen.lib.sets'
COLLECTIONS, FILTER, NOTHING_FITS = (('$LOCALIZE[%d]' % n) for n in range(31240, 31243))
UNKNOWN = 'lumen.lib.unknown'
TO_IDENTIFY = '$INFO[%s] $LOCALIZE[31228]' % (PROP % UNKNOWN)


def variable(name, *values):
	"""values: (text, condition or None)."""
	return E('variable', *[E('value', text, condition=when) if text else E('value', condition=when) for text, when in values], name=name)


def fade_out(condition, time=180):
	"""As the top bar's labels (build_home.py gives_way): a control that is always there, seen or not; both ways at the pace of the tabs' light. In Lite at once."""
	fade = lambda start, end, when, t, on: E('animation', 'Conditional', effect='fade', start=start, end=end, time=str(t), tween='cubic', easing='out', reversible='false',
	                                         condition='[%s] + %s' % (when, on))
	return [f for t, on in ((time, '!' + LITE), (1, LITE)) for f in (fade('100', '0', condition, t, on), fade('0', '100', '![%s]' % condition, t, on))]


def on(items):
	return ' | '.join('Control.HasFocus(%d)' % i for i in items)


def on_walls(ids, names):
	"""The cursor is on one of these walls, or on its letters."""
	return ' | '.join([on(ids)] + ['ControlGroup(%d).HasFocus()' % LETTERS[name] for name in names])


# --- What the lists load --------------------------------------------------------------------------------------------

def call(action, **query):
	return '$VAR[L_Call]action=%s' % action + ''.join('&%s=%s' % kv for kv in query.items())


REV = '$INFO[Window(Home).Property(lumen.lib.rev)]'
JOBS_REV = '$INFO[Window(Home).Property(lumen.dl.page_rev)]'


def titles_path(name, id, wanted, path, wall=None):
	"""The address of a list of titles while it is wanted, and also while what it holds is up to date: every card has the lumen.lib.rev it was made at
	(the list's card second in the comparison: build_home.py slot_var). Without that one Kodi would load it again each time you come back to it.
	wall: it can be put in another order, and is emptied first (lumen/mine.py order)."""
	there = '%s + ' % (HAS % 'lumen.lib.rev')
	return variable(name, *([(EMPTY_DIR, 'String.IsEqual(Window(Home).Property(lumen.lib.empty),%s)' % wall)] if wall else []),
	                (path, there + wanted), (path, there + 'String.IsEqual(Window(Home).Property(lumen.lib.rev),Container(%d).ListItem.Property(rev))' % id))


def wall_path(name, id, wall, wanted, **more):
	media = {} if wall == 'both' else {'wall': wall} if wall == 'all' else {'media': wall}
	return titles_path(name, id, '%s + %s' % (PAGE, wanted), call(
		'mine', **media, sort='$INFO[Skin.String(lumen_library_sort_%s)]' % wall, **more, v=REV) + '$INFO[%s]$INFO[%s]' % (PROP % ('lumen.lib.f.' + wall), PROP % ('lumen.lib.o.' + wall)), wall)  # what comes last counts


def sets_path(name, id, wanted, **more):
	return titles_path(name, id, '%s + %s' % (PAGE, wanted), call('mine_sets', **more, v=REV))


def jobs_path(name, wanted, which, **more):
	return variable(name, (call('mine_jobs', which=which, **more, p=JOBS_REV), '%s + %s + %s' % (PAGE, HAS % 'lumen.dl.page_rev', wanted)))


# --- A wall of posters ----------------------------------------------------------------------------------------------

def moves(name):
	"""What a part of the tab does as Home comes back from another page (build_info_moves.py), not in Lite."""
	return E('include', name, condition='!' + LITE)


TAB_IN, TAB_LAG = 60, 25  # from tab to tab on Home (build_home.py tab_moves): when the top of a page begins to show, and how much later each layer below it


def comes(layer, *controls):
	"""A layer of the page, which comes and goes with it: 0 is at the top of the screen."""
	return control('group', vis(PAGE), use_if('!' + LITE, 'L_Tab_library', delay=TAB_IN + TAB_LAG * layer), *controls)


GOES_FIRST = 130  # ms before a section begins to come: the one before has gone. All and Movies often start with the same titles: with both there at once, those only seemed to flicker where they are


def side_by_side(n, chosen, *controls):
	"""What one of the tabs within the page shows, the n-th of these that say which is chosen: they come and go as the page's tabs do, but one after the other."""
	some = lambda which: ' | '.join(which) or 'false'
	return control('group', vis(chosen[n]), use_if('!' + LITE, 'L_TabPasses', delay=GOES_FIRST, here=chosen[n], before=some(chosen[:n]), since=some(chosen[n + 1:])), *controls)


SECTION_LATE = dict(wait=100, late=80, rests=400)  # as GOES_FIRST: what goes is gone after 110 ms


def one_below_other(n, sections, *controls, **more):
	"""The same for a list of sections: they move up and down, as the list's light does."""
	some = lambda which: ' | '.join(which) or 'false'
	return control('group', vis(sections[n]), use_if('!' + LITE, 'L_TabDrifts', **{**SECTION_LATE, **more}, here=sections[n], above=some(sections[:n]), below=some(sections[n + 1:])), *controls)


def arrives(id, titles):
	"""A list of titles comes in once it has them: the first time that is after its section has come. Not on the way from the Overview, where its titles fly."""
	return control('group', use_if('!' + LITE, 'L_TitlesArrive', id=id), titles)


def arriving():
	empty = 'Integer.IsEqual(Container($PARAM[id]).NumItems,0) + ![%s]' % trip.HOLD
	return include('L_TitlesArrive', anim('Conditional', effect('fade', '100', '0', '0'), condition=empty, reversible='false'),
	               anim('Conditional', effect('fade', '0', '100', '226'), effect('slide', '0,36', '0,0', '340', tween='cubic', easing='out'), condition='![%s]' % empty, reversible='false'))


NO_POSTER, NO_STILL, NO_WIDE = 'lumen/card_no_film.png', 'lumen/card_no_still.png', 'lumen/card_no_wide.png'  # drawn where a title has no picture (make_textures.py nothing())


def arriving_picture(rect, what, mask, none=None, id=None, lit=False):
	"""A card's picture, which comes in over what is under it (Includes_Lumen.xml L_PicArrives). id: of its list, which has L_ReadAgain. lit: in the card with the focus, which Kodi makes
	anew (L_PicStays)."""
	x, y, w, h = rect
	return [control('image', *box(*rect), E('include', 'L_PicArrives'), E('texture', what, background='true', diffuse='lumen/' + mask, fallback=none)),
	        use('L_PicStays' if lit else 'L_PicAgain', id=str(id), left=x, top=y, w=w, h=h, mask=mask, none=none or '', picture=what) if id else None]


def poster():
	"""A card of a wall. L_WallPoster: its poster; L_WallMarks: in its corners where it comes from (L_DlIcon) and that it was watched, under it how much of it you have, and the name
	of a title without a poster."""
	return include('L_WallPoster', control('image', *box(20, 20, 220, 330), E('texture', 'lumen/white.png', diffuse='lumen/mask_poster.png', colordiffuse='1FFFFFFF')),
	        *arriving_picture((20, 20, 220, 330), '$INFO[ListItem.Property(poster)]', 'mask_poster.png', NO_POSTER)), \
	       include('L_WallMarks', control('group', vis('ListItem.Property(extra)'),
	                image(22, 22, 68, 68, '$VAR[L_DlIcon]', None, None, 'ListItem.Property(mark)'),
	                image(170, 22, 68, 68, 'lumen/badge_check.png', None, None, 'ListItem.Property(watched)'),
	                image(25, 300, 210, 40, 'lumen/chip9.png', 'E60B0B0F', '9', 'ListItem.Property(badge)'),
	                label(22, 300, 216, 40, 'L_SrcL2', 'FFFFFFFF', '$INFO[ListItem.Property(badge)]', None, 'center', vis('ListItem.Property(badge)')), E('include', 'L_PosterBare')))


def wall(id, bar, path, x, y, across, pitch, name, *more):
	"""For a group that shows it or not (side_by_side, one_below_other). Posters, `across` in a row, as high as the screen goes: two rows and the top of the third. The ring over them, the bar beside them, and the
	letters of a wall that has them between both. name: the wall's (lumen/browse.py)."""
	height, base = 1080 - y, LETTERS[name]
	on_it = '[Control.HasFocus(%d) | ControlGroup(%d).HasFocus()]' % (id, base)
	stays = lambda name: use(name, id=str(id), w=220, h=330, mask='mask_poster.png', none=NO_POSTER, picture='$INFO[ListItem.Property(poster)]')
	return [use('L_ReadAgain', id=str(id)),
	        arrives(id, control('panel', *box(x, y, pitch * across + 4, height), moves('L_WallsBack'), E('orientation', 'vertical'), *more, E('ondown', 'noop'),
	                E('onright', TO_LETTER % (base // 100, id), condition=letter_of(id)), E('onright', 'noop', condition='!' + letter_of(id)),
	                E('pagecontrol', bar), use('L_RowClick', id=str(id), place='Column'), use('L_Scroll', time='240'), E('preloaditems', 1),
	                E('itemlayout', E('include', 'L_WallPoster'), stays('L_PicAgain'), E('include', 'L_WallMarks'), width=pitch, height=372),
	                E('focusedlayout', control('group', use('L_CardGlide', zoom='105', center='130,100', mid='130,185', id=str(id)),
	                                           use('L_CardShadow', id=str(id), w='300', h='410', texture='shadow_poster.png'), E('include', 'L_WallPoster'),
	                                           stays('L_PicStays'), E('include', 'L_WallMarks')), width=pitch, height=372),
	                E('content', '$VAR[%s]' % path, target='videos', sortby='playlist'), id=id)),
	        control('group', moves('L_RingBack'), moves('L_OverRingHeld'), use('L_GlideRing', wall='true', of=str(id), left=str(x), top=str(y), pitch=str(pitch), drop='372', w='240', h='350', texture='ring_poster.png', zoom='105',
	            center='130,100', mid='130,185', shown='%s + Integer.IsGreater(Container(%d).NumAllItems,0)' % (on_it, id))),
	        held('L_OverHeldSoft', control('group', moves('L_WallEdgeBack'), use('L_ScrollBar', id=str(bar), of=str(id), left='1890', top=str(y + 20), height=str(height - 50)),
	                *letters(id, name, 1844, y, 44, height, across, 'true', x + pitch * across // 2)))]


# --- Letters ----------------------------------------------------------------------------------------------------------

LETTERS = {'movie': 1600, 'tv': 1800, 'sets': 1900, 'both': 2100, 'all': 2200, 'list': 1600}  # by wall; the full list's are on its own page
SLOTS = 27  # as lumen/browse.py
LETTER_HIGH = 25  # as a line of L_Small is: the letters as one text and as buttons are in the same place
letter_of = lambda id: '!String.IsEmpty(Container(%d).ListItem.Property(jump))' % id
TO_LETTER = 'SetFocus(%d$INFO[Container(%d).ListItem.Property(jump)])'  # the one that the title under the cursor is under


def letter_button(name, *look):
	"""An include, as there are so many of them. $PARAM[wall], [n]: its letter; [two]: n in two digits; [of]: the wall's list; [how]: what jump() has to know.
	While the cursor is on the wall they are hidden, and Kodi doesn't look whether a hidden one has a letter: so all can have the focus, and the first
	without one passes it on to [past]. That has to end somewhere that never gives it back: round and round, Kodi would hang."""
	slot = PROP % 'lumen.jump.$PARAM[wall].$PARAM[n]'
	there = '!String.IsEmpty(%s)' % slot
	return include(name, control('button', *look, E('align', 'center'), E('aligny', 'center'), E('textoffsetx', 0), E('focusedcolor', DARK), E('texturenofocus'), E('label', '$INFO[%s]' % slot),
	                             E('visible', there, allowhiddenfocus='true'), E('onfocus', 'SetFocus($PARAM[past])', condition='String.IsEmpty(%s)' % slot),
	                             E('onfocus', 'SetProperty(lumen.jump.big,$INFO[%s],home)' % slot, condition=there), E('onfocus', 'SetProperty(lumen.jump.to,$PARAM[wall]:$PARAM[n],home)', condition=there),
	                             E('onfocus', RUN % 'mine_jump&id=$PARAM[of]&$PARAM[how]', condition='%s + !String.IsEqual(Container($PARAM[of]).ListItem.Property(jump),$PARAM[two])' % there),
	                             E('onclick', 'SetFocus($PARAM[of])'), E('onback', '$PARAM[of]'), id='$PARAM[id]'))  # a number: Kodi's own Back would follow a command


def letter_buttons(name, button, past=None):
	"""All of a wall's, each a letter_button() include. $PARAM[base]: the hundred of their ids. past: where the focus goes from the last one that has a letter; None: it stays."""
	pass_on = {k: '$PARAM[%s]' % k for k in ('wall', 'of', 'how')}
	return include(name, *[use(button, id='$PARAM[base]%02d' % n, n=str(n), two='%02d' % n, past=str(past or ('$PARAM[base]%02d' % (n - 1) if n > 1 else '$PARAM[of]')), **pass_on) for n in range(1, SLOTS + 1)])


def letters_of(include_, id, name, **how):
	"""They move the wall as the cursor comes to them, but not to the letter it is at: coming from a title, you are there."""
	return use(include_, base=str(LETTERS[name] // 100), wall=name, of=str(id), how='&'.join('%s=%s' % kv for kv in how.items()))


def letters(id, name, x, y, w, h, across, shown, middle, lines=2):
	"""A column of them, small, beside the wall. While the cursor isn't there they are one text, which costs next to nothing to draw; they are buttons once it
	is, and the letter shows large over the wall."""
	base, there = LETTERS[name], 'ControlGroup(%d).HasFocus()' % LETTERS[name]
	at = box(x, y + 12, w, h - 24)
	return [control('group', vis('%s + %s' % (shown, HAS % ('lumen.jump.' + name))), E('include', 'L_SwapIn'),
	                control('label', *at, E('font', 'L_Small'), E('textcolor', '80FFFFFF'), E('align', 'center'), E('aligny', 'center'), E('wrapmultiline', 'true'),
	                        E('label', '$INFO[%s]' % (PROP % ('lumen.jump.' + name))), vis('!' + there)),
	                control('grouplist', *at, E('visible', there, allowhiddenfocus='true'), E('orientation', 'vertical'), E('align', 'center'), E('itemgap', 0), E('onleft', id),
	                        E('onright', 'noop'), E('onup', 'noop'), E('ondown', 'noop'), letters_of('L_LettersSmall', id, name, across=across, lines=lines), id=base),
	                control('group', *box(middle - 120, y + h // 2 - 150, 240, 240), vis(there), E('include', 'L_SwapIn'), image(0, 0, 240, 240, 'lumen/panel.png', 'E61C1C22', '32'),
	                        image(0, 0, 240, 240, 'lumen/card_edge.png', 'lumen_edge', '32'), label(0, 0, 240, 240, 'L_Title', 'FFFFFFFF', '$INFO[%s]' % (PROP % 'lumen.jump.big'), None, 'center')))]


def list_tools():
	"""Under the row of the full-list page, when it is a list of what you have: the letters in a line, and the filter."""
	query = PROP % 'lumen.list.query'
	its, mine = 'String.IsEqual(%s,%s) + %s' % (PROP % 'lumen.jump.list.of', query, HAS % 'lumen.jump.list'), 'String.StartsWith(%s,action=mine&)' % query
	return [letter_button('L_LetterSmall', E('width', 44), E('height', LETTER_HIGH), E('font', 'L_Small'), E('textcolor', 'E6FFFFFF'), E('texturefocus', 'lumen/card14.png', border='14', colordiffuse='lumen_focus')),
	        letter_button('L_LetterLarge', E('width', 46), E('height', 46), E('font', 'L_Menu'), E('textcolor', '99FFFFFF'), E('texturefocus', 'lumen/card14.png', border='14', colordiffuse='lumen_focus')),
	        letter_buttons('L_LettersSmall', 'L_LetterSmall'), letter_buttons('L_LettersLarge', 'L_LetterLarge', LIST_FILTER),
	        variable('L_ListDown', (str(SET_DOES), '%s + %s' % (SET_OF, HAS % 'lumen.set.does')), ('16$INFO[Container(1170).ListItem.Property(jump)]', its + ' + ' + letter_of(1170)), (str(LIST_FILTER), mine), ('1170', None)),
	        filter_label('L_ListFilter', [('list', 'true')]),
	        include('L_ListTools', control('group', E('include', 'L_ListOwn'),
	                control('grouplist', *box(30, 977, 46 * SLOTS, 46), vis(its), E('include', 'L_SwapIn'), E('orientation', 'horizontal'), E('itemgap', 0), E('onup', 1170), E('ondown', 'noop'),
	                        E('onleft', 'noop'), E('onright', LIST_FILTER, condition=mine), E('onright', 'noop', condition='!' + mine), letters_of('L_LettersLarge', 1170, 'list', across=1, lines=7, window=11153), id=1600),
	                control('grouplist', *box(1300, 968, 564, 64), vis(mine), E('orientation', 'horizontal'), E('align', 'right'), E('onup', 1170), E('ondown', 'noop'), E('onright', 'noop'),
	                        E('onleft', TO_LETTER % (16, 1170), condition=its), E('onleft', 'noop', condition='![%s]' % its),
	                        pill_button(LIST_FILTER, '$VAR[L_ListFilter]', None, E('onclick', RUN % 'mine_filter&wall=list'), E('onback', 1170))),
	                control('grouplist', *box(1100, 968, 764, 64), vis('%s + %s' % (SET_OF, HAS % 'lumen.set.does')), E('include', 'L_SwapIn'), E('orientation', 'horizontal'), E('align', 'right'), E('onup', 1170),
	                        *[E(way, 'noop') for way in ('ondown', 'onright', 'onleft')],
	                        pill_button(SET_DOES, '$INFO[%s]' % (PROP % 'lumen.set.does'), None, E('onclick', RUN % ('set_complete&id=$INFO[%s]' % (PROP % 'lumen.set.id'))), E('onback', 1170)))))]


LIST_FILTER = 1406
SET_DOES = 1421  # on the full-list page: download what is missing of the collection that shows
SET_OF = 'String.IsEqual(%s,%s)' % (PROP % 'lumen.set.of', PROP % 'lumen.list.query')


def filter_label(name, walls):
	"""What the Filter button says: what the wall that shows is filtered by. walls: as order_label's."""
	return variable(name, *[('✓ $INFO[%s]' % (PROP % ('lumen.lib.said.' + wall_)), '%s + %s' % (shown, HAS % ('lumen.lib.said.' + wall_))) for wall_, shown in walls], (FILTER, None))


def filter_clicks(walls):
	return [E('onclick', RUN % ('mine_filter&wall=' + wall_), condition=shown) for wall_, shown in walls]


def pill_wide(button, most, beside=None):
	"""A button of a text that can be long: no wider than this. beside: how much is left free at its text's sides."""
	if beside:
		at = next(n for n, c in enumerate(button.children) if getattr(c, 'tag', '') == 'textoffsetx')
		button.children[at] = E('textoffsetx', beside)
	next(c for c in button.children if getattr(c, 'tag', '') == 'width').attrs['max'] = str(most)
	return button


ONLY_UNWATCHED = 'String.IsEqual(Window(Home).Property(lumen.lib.f.%s),&only=unwatched)'


def nothings(id, y, x, wall_, when):
	"""A wall that the filter leaves nothing of."""
	filtered, unseen = HAS % ('lumen.lib.f.' + wall_), ONLY_UNWATCHED % wall_
	if wall_ == 'both':
		return [nothing(id, y, x, '$LOCALIZE[31225]', '%s + !%s' % (when, filtered)), nothing(id, y, x, NOTHING_FITS, '%s + %s' % (when, filtered))]
	return [nothing(id, y, x, '$LOCALIZE[31225]', '%s + %s' % (when, unseen)), nothing(id, y, x, NOTHING_FITS, '%s + %s + !%s' % (when, filtered, unseen))]


def nothing(id, y, x, text, when):
	"""Said where a wall has no cards; not in the moment before it loads."""
	return label(x, y, 1864 - x, 80, 'L_Meta', DIM, text, None, None, E('wrapmultiline', 'true'),
	             vis('%s + Integer.IsEqual(Container(%d).NumItems,0) + !Container(%d).IsUpdating + String.IsEmpty(%s)' % (when, id, id, PROP % 'lumen.lib.empty')),
	             E('animation', 'Visible', effect='fade', start='0', end='100', delay='300', time='1'))


def order_label(name, walls):
	"""How the wall that shows is sorted. walls: (its name in the settings, the condition that it shows)."""
	is_ = 'String.IsEqual(Skin.String(lumen_library_sort_%s),%s)'
	return variable(name, *[('$LOCALIZE[31220]', '%s + %s' % (shown, HAS % ('lumen.lib.o.' + wall_))) for wall_, shown in walls if wall_ != 'both'],
	                *[('$LOCALIZE[%d]' % text, '%s + %s' % (shown, is_ % (wall_, sort))) for wall_, shown in walls for sort, text in (('title', 31221), ('year', 31222))],
	                ('$LOCALIZE[31220]', None))


def order_clicks(walls):
	return [E('onclick', RUN % ('mine_order&what=sort&media=' + wall_), condition=shown) for wall_, shown in walls]


# --- Folders and files ----------------------------------------------------------------------------------------------

MADE = HAS % 'lumen.lib.rev'  # the service has said what there is


CHOICES, CHOICE_H = 8, 104  # as many as Manage can have (lumen/overview.py: MANAGE), and how high each is, as in a list that opens at the side


def manage_list(x, y, w, *more, rows=CHOICES, id=1490):
	"""What Manage has, one below the other. While the Overview's tile opens, or closes, their drawings are what flies (library_trip.py managed())."""
	of = lambda n, what: '$INFO[Window(Home).Property(lumen.manage.%d.%s)]' % (n, what)
	made = row_list(id, x, y, w, CHOICE_H, rows, 'detailed', *more,
	                E('content', *[E('item', E('label', of(n, 'name')), E('label2', of(n, 'line')), E('icon', of(n, 'icon')), E('onclick', RUN % ('mine_manage&do=' + of(n, 'do'))),
	                                 vis(HAS % ('lumen.manage.%d.do' % n)), id=n) for n in range(1, CHOICES + 1)]), soft=False)
	def hide(e):
		for c in e.children:
			if getattr(c, 'tag', '') == 'control' and c.attrs.get('type') == 'image' and child(c, 'texture') == '$INFO[ListItem.Icon]':
				at = next(n for n, one in enumerate(c.children) if getattr(one, 'tag', '') == 'visible')
				c.children[at] = vis('%s + ![%s]' % (c.children[at].children[0], trip.HOLD))
			elif hasattr(c, 'children'):
				hide(c)
	hide(made)
	return made


def about(x, y, title, text, *more, w=1100):
	"""A title, and what it is about under it."""
	return [label(x, y, w, 56, 'L_Search', 'FFFFFFFF', title, None, None, *more) if title else None,
	        control('textbox', *box(x, y + (68 if title else 0), w, 120), E('font', 'L_Plot'), E('textcolor', 'B3FFFFFF'), E('label', text), *more)]


# --- 1. Tabs ----------------------------------------------------------------------------------------------

PLACE, ICON, BAR = 216, 88, (372, 140)  # a tab's width, and that of the last one, Manage, which has only its drawing; where their bar is with all of them: in the middle, as Home's own above it
BUTTONS_Y = 226  # the line of buttons under it, and at the right of that what is known of the title with the focus
NO_MOVIES = HAS[1:] % MOVIE_COUNT
# id, name of the page, name, needs, how many, where OK goes; Down goes to the buttons. Movies is there without any too, when there are no shows either: it says how they get here
TABS = ((1409, 'all', ALL, HAS % ALL_COUNT, ALL_COUNT, [(1414, None)]),
        (1401, 'movies', MOVIES, '[%s | %s]' % (HAS % MOVIE_COUNT, HAS[1:] % SHOW_COUNT), MOVIE_COUNT, [(1411, HAS % MOVIE_COUNT), (1490, NO_MOVIES)]),
        (1402, 'tv', SHOWS, HAS % SHOW_COUNT, SHOW_COUNT, [(1412, None)]), (1408, 'sets', COLLECTIONS, HAS % SET_COUNT, SET_COUNT, [(1413, None)]),
        (1403, 'downloads', DOWNLOADS, DL_ON, None, [(1160, None)]))
WALL_Y = 306
MANAGED = 28, 240, 1000  # where Manage's list is under the tabs: there are no buttons over it
MANAGED_SIDE = 456, 232, 1000  # and beside the menu
WALLS = (('all', AT % 'all'), ('movie', AT % 'movies'), ('tv', AT % 'tv'))  # the walls of titles, and when each shows
BUTTONS = '%s | %s + %s | %s' % (AT % 'all', AT % 'movies', HAS % MOVIE_COUNT, AT % 'tv')  # a wall of titles, to put in order and to filter; L_LibraryButtons


def so_many(of, n):
	"""That there are n of the first `of` tabs."""
	has = [needs for _, _, _, needs, _, _ in TABS]
	none = ['!' + h if h[0] != '!' else h[1:] for h in has]
	return ' | '.join('[%s]' % ' + '.join(h if k in there else no for k, (h, no) in enumerate(zip(has[:of], none[:of]))) for there in itertools.combinations(range(of), n))


FEWER = [(so_many(len(TABS), n), (len(TABS) - n) * PLACE // 2) for n in range(1, len(TABS))]  # the first tab is so much further to the right then


def wall_vars():
	return [*[path for more, how in (('', {}), ('Lines', PANEL.how())) for path in (
	            wall_path('L_LibraryAll' + more, 1414, 'all', AT % 'all', **how), wall_path('L_LibraryMovies' + more, 1411, 'movie', AT % 'movies', **how),
	            wall_path('L_LibraryShows' + more, 1412, 'tv', AT % 'tv', **how), sets_path('L_LibrarySets' + more, 1413, AT % 'sets', **how))], order_label('L_LibraryOrder', WALLS), filter_label('L_LibraryFilter', WALLS),
	        E('expression', BUTTONS, name='L_LibraryButtons'),
	        variable('L_LibraryDone', ('$INFO[Window(Home).Property(lumen.dl.active_percent)]', HAS % 'lumen.dl.active_percent'), ('$INFO[Window(Home).Property(lumen.lib.done)]', None)),
	        variable('L_LibraryDoneLight', ('FF93C5FD', HAS % 'lumen.dl.active_percent'), (DIM, None)),
	        variable('L_LibraryDoneDark', ('FF1D4ED8', HAS % 'lumen.dl.active_percent'), ('99141418', None)),
	        *[variable('L_Library' + name, *[('$INFO[Container(%d).ListItem.%s]' % (id, what), AT % at) for id, at in ((1414, 'all'), (1411, 'movies'), (1413, 'sets'))],
	                   ('$INFO[Container(1412).ListItem.%s]' % what, None)) for name, what in (('Name', 'Label'), *PANEL.says)]]


FOLDER = 20, 8, 48, 48  # Manage's drawing, in its tab


def tabs():
	has = [needs for _, _, _, needs, _, _ in TABS]
	bar = lambda n, when: control('image', *box(960 - (8 + PLACE * n + ICON) // 2, BAR[1], 8 + PLACE * n + ICON, 72), E('texture', 'lumen/pill.png', border='32', colordiffuse='14FFFFFF'), vis(when))
	in_tabs = '[ControlGroup(1400).HasFocus() + ![%s]]' % trip.HOLD  # on the way from the Overview the tab isn't lit: the title will be
	# how many tabs there are before the one that is open: at least so many
	before = [' | '.join('[%s + [%s]]' % (AT % at, ' | '.join('[%s]' % ' + '.join(has[k] for k in there) for there in itertools.combinations(range(n), least)))
	                     for n, at in enumerate([at for _, at, *_ in TABS] + ['manage']) if n >= least)
	          for least in range(1, len(TABS) + 1)]
	steps = [use_if(lite, 'L_GlideStep', at=at, by='%d,0' % PLACE, time=time) for lite, time in (('!' + LITE, 180), (LITE, 1)) for at in before] + [use('L_GlideStep', at=when, by='%d,0' % by, time=1) for when, by in FEWER]
	def light(colour, away):
		"""Two round ends and what is between them, for it to get narrower on its way to Manage."""
		less = lambda kind, start, end, **more: [E('animation', 'Conditional', effect=kind, start=a, end=b, time=str(t), tween='cubic', easing='out', reversible='false', condition='%s%s + %s' % (no, AT % 'manage', on), **more)
		                                         for t, on in ((180, '!' + LITE), (1, LITE)) for a, b, no in ((start, end, ''), (end, start, '!'))]
		return control('group', *box(0, 0, PLACE, 64), *fade_out(away), image(0, 0, 32, 64, 'lumen/pill_l.png', colour),
		               image(32, 0, PLACE - 64, 64, 'lumen/white.png', colour, None, None, *less('zoom', '100,100', '%.4f,100' % (100 * (ICON - 64) / (PLACE - 64)), center='32,0')),
		               image(PLACE - 32, 0, 32, 64, 'lumen/pill_r.png', colour, None, None, *less('slide', '0,0', '%d,0' % (ICON - PLACE))))
	out = [*[bar(n, so_many(len(TABS), n)) for n in range(len(TABS), 0, -1)],
	       control('group', *box(BAR[0] + 4, BAR[1] + 4, PLACE, 64), vis(TAB_ON), *steps, light('lumen_focus', '!' + in_tabs), light('FF4A4A52', in_tabs))]
	buttons = []
	for n, (id, at, name, _, count_of, down) in enumerate(TABS):
		def words(name_colour, count_colour, away):
			count = '$VAR[L_LibraryDone]' if at == 'downloads' else '$INFO[%s]' % (PROP % count_of)
			return control('grouplist', *box(0, 0, PLACE, 64), E('orientation', 'horizontal'), E('align', 'center'), E('itemgap', 10), *fade_out(away),
			               *[control('label', E('width', 'auto', max=str(most)), E('height', h), E('font', font), E('textcolor', colour), E('aligny', 'center'), E('label', text))
			                 for font, colour, text, most, h in (('L_Menu', name_colour, name, 160, 64), ('L_Meta', count_colour, count, 80, 66))])
		colours = ('$VAR[L_LibraryDoneLight]', '$VAR[L_LibraryDoneDark]') if at == 'downloads' else (DIM, '99141418')
		here = '[Control.HasFocus(%d) + ![%s]]' % (id, trip.HOLD)
		left = nav('onleft', *[(TABS[m][0], has[m]) for m in range(n - 1, -1, -1)], 'noop')
		right = nav('onright', *[(TABS[m][0], has[m]) for m in range(n + 1, len(TABS))], 1407)
		below = [(1165, '%s | %s' % (QUEUE, HAS % 'lumen.lib.done')), 1160] if at == 'downloads' else [(1405, '$EXP[L_LibraryButtons]'), *down]  # its buttons, or its titles
		buttons.append(control('group', E('width', PLACE), E('height', 64), vis(has[n]),
		                       control('button', *box(0, 0, PLACE, 64), E('label'), E('texturefocus'), E('texturenofocus'), vis(has[n]),
		                               E('onfocus', 'SetProperty(lumen.lib.at,%s,home)' % at), E('onup', TAB), *nav('ondown', *below), *left, *right,
		                               *OUT, *[E('onclick', 'SetFocus(%d)' % to, condition=when) for to, when in down], id=id),
		                       words('E6FFFFFF', colours[0], here), words(DARK, colours[1], '!' + here)))
	here = '[Control.HasFocus(1407) + ![%s]]' % trip.HOLD
	buttons.append(control('group', E('width', ICON), E('height', 64),
	                       control('button', *box(0, 0, ICON, 64), E('label'), E('texturefocus'), E('texturenofocus'), E('onfocus', 'SetProperty(lumen.lib.at,manage,home)'), E('onup', TAB), E('ondown', 1491),
	                               *nav('onleft', *[(id, needs) for id, _, _, needs, *_ in TABS[::-1]], 'noop'), E('onright', 'noop'), *OUT, E('onclick', 'SetFocus(1491)'), id=1407),
	                       *[image(*FOLDER, 'lumen/lib_folder.png', colour, None, None, *fade_out(away)) for colour, away in (('E6FFFFFF', here), (DARK, '!' + here))],
	                       image(60, 12, 12, 12, 'lumen/disc34.png', 'FFF59E0B', None, HAS % UNKNOWN)))  # there are files to identify
	return out + [control('grouplist', *box(BAR[0] + 4, BAR[1] + 4, len(TABS) * PLACE + ICON, 64), E('orientation', 'horizontal'), E('align', 'center'), E('itemgap', 0), *buttons, id=1400)]


OUT = E('onback', RUN % 'mine_go&to=over', condition=HAS_OVER), E('onback', 'SetFocus(%d)' % TAB, condition='!' + HAS_OVER)  # from the sections


def section(*controls):
	"""A view. How it comes from the Overview, and goes back to it: library_trip.py; it is there as long as that lasts."""
	return control('group', vis('!' + OVER), use_if('!' + LITE, 'L_OverKeeps'), *controls)


def frame(*controls, by='0,-20'):
	"""What is above or beside the titles, as the section opens and closes."""
	return control('group', vis('!' + OVER), use_if('!' + LITE, 'L_OverBar', by=by), *controls)


def held(how, *controls):
	"""What isn't seen while the titles fly from the Overview, or back to it: L_OverHeld the titles, L_OverHeldLines those in lines, L_OverHeldSoft what goes with them."""
	return control('group', moves(how), *controls)


class Panel:
	"""The lines of titles, and beside them what is known of the one with the focus."""
	says = tuple((name, 'Property(%s)' % what) for name, what in (('Art', 'fanart'), ('Brief', 'brief'), ('File', 'file'), ('Plot', 'lines')))
	row = 72

	def __init__(self, x, y, w, year, what, at, wide, most):
		"""x, y, w: the lines; year, what: where those columns are in one; at, wide: the panel; most: lines of the plot."""
		self.x, self.y, self.w, self.year, self.what, self.at, self.wide, self.most = x, y, w, year, what, at, wide, most

	def how(self):
		"""What the add-on has to know (lumen/mine.py _details)."""
		return {'files': self.wide, 'most': self.most}

	def drawn(self, var, shown):
		"""var: how the variables begin that say it of the list that shows; shown: [(that list, when it does)]."""
		shown = '[%s]' % ' | '.join('%s + Integer.IsGreater(Container(%d).NumItems,0)' % (when, id) for id, when in shown)  # a condition can't ask a variable
		x, y, w, high = self.at, self.y, self.wide, self.wide * 9 // 16
		of = lambda name: '$VAR[%s%s]' % (var, name)
		picture = lambda texture, *more, **attrs: control('image', *box(x, y, w, high), *more, E('texture', texture, diffuse='lumen/mask_landscape.png', **attrs))
		return control('group', vis(shown), E('include', 'L_SwapIn'), moves('L_WallTitleBack'), picture('lumen/white.png', colordiffuse='1FFFFFFF'),
		               picture(of('Art'), use('L_FadeTime', time='200'), E('aspectratio', 'scale', scalediffuse='false'), background='true', fallback=NO_STILL),
		               label(x, y + high + 22, w, 48, 'L_Search', 'FFFFFFFF', of('Name')), label(x, y + high + 74, w, 36, 'L_Meta', 'B3FFFFFF', of('Brief')),
		               label(x, y + high + 112, w, 36, 'L_Meta', 'FFFFFFFF', of('File')),
		               control('label', *box(x, y + high + 164, w, 36 * self.most), E('font', 'L_Plot'), E('textcolor', 'B3FFFFFF'), E('label', of('Plot'))))  # in lines already (lumen/wrap.py). With wrapmultiline Kodi measured it anew at each step: a stop of 60 ms on a weak TV


PANEL, PANEL_SIDE = Panel(36, 306, 1080, 530, 650, 1180, 700, 5), Panel(456, 236, 880, 380, 480, 1396, 480, 9)


LINE_PIC, LINE_X = (30, 6, 40, 60), 88  # the poster at the start of a line; where its name begins


def line_poster(id=None, lit=False, still=False):
	"""The poster of a line, drawn once in the one with the focus too (build_dialogs.py blend()): so what is under it is a grey that shows on the light as well. id: of the list, lit: in
	the line with the focus. That grey only where there is no poster: under one it isn't seen, and a dozen of them were a tenth of what Kodi draws. still: on another page, where nothing of the Overview asks for its place (build_info_moves.py lined())."""
	made = control('group', None if still else vis('![%s]' % trip.HOLD), control('image', *box(*LINE_PIC), E('texture', 'lumen/white.png', diffuse='lumen/mask_poster_small.png', colordiffuse='40808085'), vis('String.IsEmpty(ListItem.Property(poster))')),
	               *arriving_picture(LINE_PIC, '$INFO[ListItem.Property(poster)]', 'mask_poster_small.png', NO_POSTER, id, lit))
	made.once = True
	return made


def line_row(p, lit):
	"""What a line says."""
	text, dim, amber = (DARK, 'B3141418', 'FF8A4B00') if lit else ('FFE6E6E8', DIM, 'FFF59E0B')
	at = lambda x, w, what, colour, *more: label(x, 0, w, p.row, 'L_Meta', colour, '$INFO[ListItem.%s]' % what, None, *more)
	return [label(LINE_X, 0, p.year - LINE_X - 20, p.row, 'L_MenuFocus' if lit else 'L_Menu', text, '$INFO[ListItem.Label]'), at(p.year, p.what - p.year - 10, 'Property(year)', dim),
	        at(p.what, p.w - 250 - p.what, 'Property(what)', dim, None, vis('!ListItem.Property(lacks)')), at(p.what, p.w - 250 - p.what, 'Property(what)', amber, None, vis('ListItem.Property(lacks)')),
	        at(p.w - 240, 160, 'Property(size)', dim, 'right'), image(p.w - 62, 21, 30, 30, 'lumen/tick.png', text, None, 'ListItem.Property(watched)')]


def lines(id, bar, path, name, p, *more):
	"""The titles of a section one under the other: the name, the year, the picture's quality or how many episodes there are, how big its files are, and whether it was watched."""
	of, count = 'Control.HasFocus(%d)' % id, (1080 - p.y) // p.row
	row = lambda lit: line_row(p, lit)
	return [use('L_ReadAgain', id=str(id)), control('group', moves('L_WallsBack'), arrives(id, control('list', *box(p.x, p.y, p.w, p.row * count), E('orientation', 'vertical'), *more, E('ondown', 'noop'), E('onright', TO_LETTER % (LETTERS[name] // 100, id), condition=letter_of(id)),
	                E('onright', 'noop', condition='!' + letter_of(id)), E('pagecontrol', bar), use('L_RowClick', id=str(id)), use('L_Scroll', time='200'), E('preloaditems', 1),
	                E('itemlayout', line_poster(id), *row(False), width=p.w, height=p.row),
	                E('focusedlayout', pill(0, 0, p.w, p.row, 'lumen_focus', of), pill(0, 0, p.w, p.row, '26FFFFFF', '!' + of), line_poster(id, True), control('group', vis(of), *row(True)),
	                  control('group', vis('!' + of), *row(False)), width=p.w, height=p.row),
	                E('content', '$VAR[%s]' % path, target='videos', sortby='playlist'), id=id))),  # that group: the light (build_all_lights.py) waits with them
	        control('group', moves('L_WallEdgeBack'), use('L_ScrollBar', id=str(bar), of=str(id), left='1890', top=str(p.y), height=str(p.row * count)),
	                *letters(id, name, p.x + p.w + 6, p.y, 44, p.row * count, 1, 'true', p.x + p.w // 2, count))]


BUTTONS_BOX = 44, BUTTONS_Y, 960, 64
SAID = '[%s]' % ' | '.join('[%s + %s]' % (when, HAS % ('lumen.lib.said.' + wall_)) for wall_, when in WALLS)  # the filter says what is chosen: it is wide then
# what is known of a title, at the right of the buttons: (its box, how wide its name and its facts can be, when), beside the widest that they can be then, in Spanish
TITLE_LINES = ((470, 236, 1394, 44), (680, 690), '!' + SAID), ((600, 236, 1264, 44), (560, 680), SAID)


def titles_lines(name, facts):
	return [control('grouplist', *box(*where), vis(when), E('orientation', 'horizontal'), E('align', 'right'), E('itemgap', 22),
	                *[control('label', E('width', 'auto', max=str(most)), E('height', h), E('font', font), E('textcolor', colour), E('aligny', 'center'), E('label', text))
	                  for font, colour, text, most, h in (('L_Header', 'FFFFFFFF', name, wide[0], 44), ('L_Meta', 'B3FFFFFF', facts, wide[1], 48))]) for where, wide, when in TITLE_LINES]


def library_wall(lined=False):
	at_all = [AT % at for _, at, *_ in TABS] + [AT % 'manage']
	titled = [side_by_side(n, at_all, *titles_lines('$INFO[Container(%d).ListItem.Label]' % id, '$INFO[Container(%d).ListItem.Property(facts)]' % id)) for n, id in ((0, 1414), (1, 1411), (2, 1412), (3, 1413))]
	walls = [(tab, AT % at) for tab, at, *_ in TABS if at in ('all', 'movies', 'tv')]
	row = control('grouplist', *box(*BUTTONS_BOX), E('orientation', 'horizontal'), E('itemgap', 8), *nav('onup', *walls), *nav('ondown', (1414, AT % 'all'), (1412, AT % 'tv'), 1411), E('onleft', 'noop'), E('onright', 'noop'),
	              *[pill_wide(pill_button(id, '$VAR[%s]' % text, None, *clicks, *[E('onback', 'SetFocus(%d)' % tab, condition=when) for tab, when in walls]), most, 21)
	                for id, text, clicks, most in ((1405, 'L_LibraryOrder', order_clicks(WALLS), 240), (1406, 'L_LibraryFilter', filter_clicks(WALLS), 278))], id=1404)
	pills = side_by_side(0, ['$EXP[L_LibraryButtons]', '!$EXP[L_LibraryButtons]'], row)
	def of_tab(id, bar, path, tab, name):
		more = E('onup', 1404 if name != 'sets' else tab), E('onleft', 'noop'), E('onback', 'SetFocus(%d)' % tab)
		return lines(id, bar, path + 'Lines', name, PANEL, *more) if lined else wall(id, bar, path, 20, WALL_Y, 7, 262, name, *more)
	y = PANEL.y if lined else WALL_Y + 20
	return include('L_LibraryDetails' if lined else 'L_LibraryWall', section(comes(0, frame(control('group', moves('L_HomeBarBack'), *tabs(), control('group', E('include', 'L_OverButtonsHeld'), pills)))),  # that group: the buttons don't fade out as a section without them opens
	              
	               None if lined else comes(1, held('L_OverHeldSoft', control('group', moves('L_WallTitleBack'), *titled))), comes(2, held('L_OverHeldLines' if lined else 'L_OverHeld',
	               *[side_by_side(n, at_all, *inside) for n, inside in enumerate((
	                 [*of_tab(1414, 1416, 'L_LibraryAll', 1409, 'all'), *nothings(1414, y, 40, 'all', 'true')],
	                 [control('group', moves('L_WallsBack'), vis('%s + %s' % (NO_MOVIES, MADE)), E('include', 'L_SwapIn'), *about(40, 314, '$LOCALIZE[31231]', '$LOCALIZE[31232]'),
	                          manage_list(24, 514, 1000, E('onup', 1401), E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 'noop'), E('onback', 'SetFocus(1401)'), rows=5)),
	                  *of_tab(1411, 1418, 'L_LibraryMovies', 1401, 'movie'), *nothings(1411, y, 40, 'movie', 'true')],
	                 [*of_tab(1412, 1419, 'L_LibraryShows', 1402, 'tv'), *nothings(1412, y, 40, 'tv', 'true')],
	                 of_tab(1413, 1417, 'L_LibrarySets', 1408, 'sets'),
	                 [control('group', moves('L_WallsBack'), E('include', 'L_DownloadsBody'))],
	                 [control('group', moves('L_WallsBack'), manage_list(*MANAGED, E('onup', 1407), E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 'noop'), E('onback', 'SetFocus(1407)'), id=1491))]))],
	               PANEL.drawn('L_Library', [(id, AT % at) for id, at in ((1414, 'all'), (1411, 'movies'), (1412, 'tv'), (1413, 'sets'))]) if lined else None))))


# --- 2. A menu of the sections ------------------------------------------------------------------------------------------

IN = 'String.IsEqual(Container(1440).ListItem.Property(key),%s)'
ANY = '[%s | %s]' % (HAS % MOVIE_COUNT, HAS % SHOW_COUNT)
SECTIONS = (  # key, name, icon, needs, how many (a property), what is beside it
	('all', ALL, 'drive', HAS % ALL_COUNT, ALL_COUNT, 1457),
	('movies', MOVIES, 'film', HAS % MOVIE_COUNT, MOVIE_COUNT, 1451), ('tv', SHOWS, 'tv', HAS % SHOW_COUNT, SHOW_COUNT, 1452),
	('unwatched', NOT_WATCHED, 'clock', ANY, 'lumen.lib.unwatched', 1453), ('sets', COLLECTIONS, 'collection', HAS % SET_COUNT, SET_COUNT, 1456),
	('downloading', DOWNLOADING, 'downloading', '%s + %s' % (DL_ON, HAS % 'lumen.lib.running'), 'lumen.lib.running', 1454), ('downloaded', DOWNLOADED, 'download', DL_ON, 'lumen.lib.done', 1455),
	('manage', '$LOCALIZE[31227]', 'folder', MADE, UNKNOWN, 1490))
SIDE_W, SIDE_H, SIDE_ROW = 372, 80, 88
CAPTION = 156  # the line over what is beside the list


SECTION_WALLS = (('all', IN % 'all'), ('movie', IN % 'movies'), ('tv', IN % 'tv'), ('both', IN % 'unwatched'))
FILTERED = '[%s]' % ' | '.join('[%s + %s]' % (when, HAS % ('lumen.lib.said.' + wall_)) for wall_, when in SECTION_WALLS)  # that button is wider then
LINE = (500, 440, '!' + FILTERED), (380, 368, FILTERED)  # how wide the title's name and its facts can be, over the wall


def column_vars():
	lists = [(id, key) for key, *_, id in SECTIONS[:5]]
	return [*[path for more, how in (('', {}), ('Lines', PANEL_SIDE.how())) for path in (
	            wall_path('L_LibraryListAll' + more, 1457, 'all', IN % 'all', **how), wall_path('L_LibraryListMovies' + more, 1451, 'movie', IN % 'movies', **how),
	            wall_path('L_LibraryListShows' + more, 1452, 'tv', IN % 'tv', **how), wall_path('L_LibraryListUnwatched' + more, 1453, 'both', IN % 'unwatched', only='unwatched', **how),
	            sets_path('L_LibraryListSets' + more, 1456, IN % 'sets', **how))],
	        jobs_path('L_LibraryListRunning', IN % 'downloading', 'active'), jobs_path('L_LibraryListDone', IN % 'downloaded', 'done'),
	        order_label('L_LibraryListOrder', SECTION_WALLS), filter_label('L_LibraryListFilter', SECTION_WALLS),
	        *[variable('L_LibraryList' + name, *[('$INFO[Container(%d).ListItem.%s]' % (id, what), IN % key) for id, key in lists])
	          for name, what in (('Name', 'Label'), ('Facts', 'Property(brief)'), *PANEL.says)]]


def library_columns(lined=False):
	of = 'Control.HasFocus(1440)'

	def row(lit):
		text, dim, live = (DARK, 'B3141418', 'FF1D4ED8') if lit else ('E6FFFFFF', DIM, 'FF93C5FD')
		return [image(16, 16, 48, 48, '$INFO[ListItem.Property(icon)]'),
		        label(78, 0, 210, SIDE_H, 'L_MenuFocus' if lit else 'L_Menu', text, '$INFO[ListItem.Label]'),
		        label(224, 0, 120, SIDE_H, 'L_Meta', dim, '$INFO[ListItem.Property(count)]', None, 'right', vis('!ListItem.Property(live)')),
		        label(224, 0, 120, SIDE_H, 'L_Meta', live, '$INFO[ListItem.Property(live)]', None, 'right')]
	items = [E('item', E('label', name), E('onclick', 'SetFocus(%d)' % beside), E('property', key, name='key'), E('property', 'lumen/circle/%s.png' % icon, name='icon'),
	           E('property', '$INFO[%s]' % (PROP % count), name='count'), E('property', '$INFO[Window(Home).Property(lumen.dl.active_percent)]', name='live') if key == 'downloading' else None,
	           vis(needs), id=n) for n, (key, name, icon, needs, count, beside) in enumerate(SECTIONS, 1)]
	side = control('list', *box(40, 236, SIDE_W, SIDE_ROW * len(SECTIONS)), E('orientation', 'vertical'), E('onup', TAB), E('ondown', 'noop'), E('onleft', 'noop'),
	               *[E('onright', beside, condition=IN % key) for key, *_, beside in SECTIONS], *OUT, use('L_Scroll', time='200'),
	               E('itemlayout', *row(False), width=SIDE_W, height=SIDE_ROW),
	               E('focusedlayout', pill(0, 0, SIDE_W, SIDE_H, 'lumen_focus', of), pill(0, 0, SIDE_W, SIDE_H, 'FF4A4A52', '!' + of), control('group', vis(of), *row(True)),
	                 control('group', vis('!' + of), *row(False)), width=SIDE_W, height=SIDE_ROW),
	               E('content', *items), id=1440)
	# how full the disk is: in a list, as a bar can only read a card's property
	bar = lambda kind, colour: E(kind, 'lumen/bar.png', border='4', colordiffuse=colour)
	disk = control('list', *box(68, 970, 320, 70), vis(DL_ON + ' + ' + HAS % 'lumen.dl.page.free'), E('orientation', 'vertical'), E('itemlayout', width=320, height=70),
	               E('focusedlayout', control('progress', *box(0, 8, 316, 8), bar('texturebg', '33FFFFFF'), bar('midtexture', 'FFFFFFFF'), E('info', 'ListItem.Property(full)'),
	                                          vis('ListItem.Property(full)')), label(0, 26, 316, 32, 'L_Small', DIM, '$INFO[ListItem.Label]'), width=320, height=70),
	               E('content', E('item', E('label', '$INFO[Window(Home).Property(lumen.dl.page.free)]'), E('onclick', 'noop'), E('property', '$INFO[Window(Home).Property(lumen.dl.page.full)]', name='full'), id=1)), id=1449)
	walls = [(1457, 1467, 'L_LibraryListAll', 'all', 'all'), (1451, 1461, 'L_LibraryListMovies', 'movies', 'movie'), (1452, 1462, 'L_LibraryListShows', 'tv', 'tv'), (1453, 1463, 'L_LibraryListUnwatched', 'unwatched', 'both'),
	         (1456, 1466, 'L_LibraryListSets', 'sets', 'sets')]
	keys = [IN % key for key, *_ in SECTIONS]
	in_wall, a_wall = on_walls([w[0] for w in walls], [w[4] for w in walls]), '[%s]' % ' | '.join(IN % w[3] for w in walls[:4])
	if lined:  # the title is beside the lines
		in_wall = 'false'
	titled = [*[control('grouplist', *box(472, CAPTION, name + 22 + facts, 40), E('orientation', 'horizontal'), E('itemgap', 22), vis('[%s] + %s' % (in_wall, when)),
	                    *[control('label', E('width', 'auto', max=str(most)), E('height', h), E('font', font), E('textcolor', colour), E('aligny', 'center'), E('label', text))
	                      for font, colour, text, most, h in (('L_Header', 'FFFFFFFF', '$VAR[L_LibraryListName]', name, 40), ('L_Meta', 'B3FFFFFF', '$VAR[L_LibraryListFacts]', facts, 44))])
	            for name, facts, when in LINE if not lined],
	          control('group', vis('![%s]' % in_wall), *[one_below_other(n, keys, label(472, CAPTION, 1100, 40, 'L_Header', 'E6FFFFFF', name)) for n, (_, name, *_) in enumerate(SECTIONS)])]
	order = control('grouplist', *box(1032, 144, 832, 64), E('orientation', 'horizontal'), E('align', 'right'), E('itemgap', 16), vis(a_wall), moves('L_TabFades'), E('onup', TAB),
	                *[E('ondown', id, condition=IN % key) for id, _, _, key, _ in walls[:4]], E('onleft', 1440), E('onright', 'noop'),
	                pill_button(1405, '$VAR[L_LibraryListOrder]', a_wall, *order_clicks(SECTION_WALLS), E('onback', 1440)),
	                pill_wide(pill_button(1406, '$VAR[L_LibraryListFilter]', a_wall, *filter_clicks(SECTION_WALLS), E('onback', 1440)), 340), id=1404)
	jobs = [(1454, 1464, 'L_LibraryListRunning', 'downloading'), (1455, 1465, 'L_LibraryListDone', 'downloaded')]
	paused = '%s + %s' % (IN % 'downloading', QUEUE)
	pause = control('grouplist', *box(1032, 144, 800, 64), E('orientation', 'horizontal'), E('align', 'right'), vis(IN % 'downloading'), moves('L_TabFades'), E('onup', TAB), E('ondown', 1454), E('onleft', 1440),
	                E('onright', 'noop'), pill_button(1163, '$VAR[L_DlPauseLabel]', paused, E('onclick', RUN % 'dl_pause'), E('onback', 1440)), id=1165)
	space = control('grouplist', *box(1032, 144, 800, 64), E('orientation', 'horizontal'), E('align', 'right'), vis(IN % 'downloaded'), moves('L_TabFades'), E('onup', TAB), E('ondown', 1455), E('onleft', 1440),
	                E('onright', 'noop'), pill_button(1164, FREE_UP, '%s + %s' % (IN % 'downloaded', HAS % 'lumen.lib.done'), E('onclick', RUN % 'space'), E('onback', 1440)), id=1166)
	top = comes(0, frame(control('group', moves('L_HomeBarBack'), label(64, 150, 380, 48, 'L_Search', 'FFFFFFFF', LIBRARY), order, pause, space)), held('L_OverHeldSoft', control('group', moves('L_WallTitleBack'), *titled)))
	side = comes(1, frame(control('group', moves('L_WallSideBack'), side, disk), by='-30,0'))
	beside = {}
	for id, bar_id, path, key, name in walls:
		ways = E('onup', 1405 if name != 'sets' else TAB), E('onleft', 1440), E('onback', 1440)
		beside[key] = (lines(id, bar_id, path + 'Lines', name, PANEL_SIDE, *ways) if lined else wall(id, bar_id, path, 452, 216, 5, 278, name, *ways)) + (
			nothings(id, 236, 472, name, 'true') if name != 'sets' else [])
	for id, bar_id, path, key in jobs:
		item = lambda on='false': use('L_DlPageItem', text='status', wide='1130', id=str(id), focused=on)
		light = dict(w=1376, h=120, texture='lumen/panel.png', colour='26FFFFFF', border='32')
		beside[key] = [use('L_ReadAgain', id=str(id)), use('L_ScrollBar', id=str(bar_id), of=str(id), left='1890', top='236', height='794'),
		        row_light(id, 456, 230, 1376, 120, ('Position', '0,128'), shown='Control.HasFocus(%d) + Integer.IsGreater(Container(%d).NumAllItems,0)' % (id, id), look=('lumen/panel.png', '26FFFFFF', '32')),
		        control('list', *box(452, 226, 1400, 854), E('orientation', 'vertical'), *nav('onup', (1165, QUEUE) if key == 'downloading' else (1166, HAS % 'lumen.lib.done'), TAB),
		                E('ondown', 'noop'), E('onleft', 1440), E('onright', 'noop'), E('onback', 1440), E('pagecontrol', bar_id),
		                E('onclick', RUN % ('dl_menu&whole=1&id=$INFO[Container(%d).ListItem.Property(id)]' % id)), use('L_Scroll', time='250'),
		                E('itemlayout', item(), width=1400, height=128), E('focusedlayout', use_if(LITE, 'L_RowLit', left=4, top=4, on='Control.HasFocus(%d)' % id, **light), item('true'), width=1400, height=128),
		                E('content', '$VAR[%s]' % path, sortby='playlist'), id=id)]
	beside['downloaded'].append(nothing(1455, 236, 472, '$LOCALIZE[31822]', 'true'))
	manage = manage_list(*MANAGED_SIDE, E('onup', TAB), E('ondown', 'noop'), E('onleft', 1440), E('onright', 'noop'), E('onback', 1440))
	beside['manage'] = [*about(472, 236, None, '$LOCALIZE[31232]', vis('!' + ANY)),
	                    control('group', anim('Conditional', effect('slide', '0,0', '0,148', 1), condition='!' + ANY), manage)]  # under those words, while they are there
	out = [one_below_other(n, keys, *beside[key]) for n, (key, *_) in enumerate(SECTIONS)]
	return include('L_LibraryDetailsSide' if lined else 'L_LibraryColumns', section(top, side, comes(2, held('L_OverHeldLines' if lined else 'L_OverHeld', *out, *([PANEL_SIDE.drawn('L_LibraryList', [(w[0], IN % w[3]) for w in walls])] if lined else [])))))


# --- 3. The Overview ------------------------------------------------------------------------------------------------

GAP, FIRST_Y, FIRST_H, SLOTS_ = 24, 150, 430, 8
CONTINUE_W = 900
SLOT, TOP_ONE, NEW_ONE = 1511, 1501, 1502  # the first of the tiles below; Continue, Your library
GOES = 'lumen.over.goes'  # Continue was chosen and its page opens (build_info_moves.py over_to_page()): the other tiles go already. An episode's page (1155), a dialog over this one, clears it: they stay away for as long as it is there
GO, TILE_N = HAS % 'lumen.over.go', PROP % 'lumen.over.n'
# what OK does on each kind of tile
DOES = {**{kind: 'mine_go&to=' + kind for kind in ('movies', 'tv', 'unwatched', 'sets', 'downloading', 'downloads', 'missing', 'manage')}, 'space': 'space'}
KIND = lambda n, kind: 'String.IsEqual(%s,%s)' % (PROP % ('lumen.over.%s.kind' % n), kind)


def in_first(n):
	"""How many of n tiles are in the first row: four, but none is left alone below them."""
	return 3 if n == 5 else 4


def tile_places(n):
	"""[(x, y, w, h)] of n tiles, in one or two rows, each as wide as the page."""
	top, bottom = FIRST_Y + FIRST_H + GAP, 1038
	down = 1 if n <= 4 else 2
	high = 260 if down == 1 else (bottom - top - GAP) // 2
	out = []
	for r in range(down):
		some = n - in_first(n) if r else min(in_first(n), n)
		wide = (1840 - GAP * (some - 1)) / some
		out += [(round(40 + k * (wide + GAP)), top + r * (high + GAP), round(wide), high) for k in range(some)]
	return out


def over_vars():
	return [E('expression', '!Skin.HasSetting(lumen_no_overview) + ' + HAS % 'lumen.over.n', name='L_LibraryHasOver'),
	        E('expression', '%s + %s' % (HAS_OVER, 'String.IsEmpty(%s)' % (PROP % 'lumen.lib.in')), name='L_LibraryOver'),
	        titles_path('L_OverGo', TOP_ONE, PAGE, call('mine_continue', v='$INFO[%s]' % (PROP % 'lumen.over.go')))]


RING, RING_LINE, RING_CORNER, RING_OUT, RING_TIME = 1500, 6, 48, 10, 180  # whose tiles; how thick (make_textures.py: ring_tile_corner.png), its corners, how far around a tile, ms
ON_TILE = lambda *ids: '[%s]' % ' | '.join('ControlGroup(%d).HasFocus(%d)' % (RING, id) for id in ids)  # also said of the last one that had the focus


def ring_ways():
	"""Where the ring goes from the first tile, by its edges: ([(when, left edge, right edge)], [(when, top, bottom)]), which add up. A step for each column and line, that holds
	from there on, as the other rings' (L_GlideSteps): keys that come fast go on in the same direction."""
	across, down = {}, {}
	def way(where, ids, n, by):
		if any(by):
			where.setdefault((tuple(ids), by), []).append(n)
	buttons = [SLOT + k for k in range(SLOTS_)]
	for n in range(1, SLOTS_ + 1):
		places = tile_places(n)
		first = in_first(n)
		rows = [row for row in (places[:first], places[first:]) if row]
		way(down, buttons, n, (rows[0][0][1] - FIRST_Y, rows[0][0][1] + rows[0][0][3] - FIRST_Y - FIRST_H))
		way(across, buttons, n, (0, rows[0][0][2] - CONTINUE_W))
		if len(rows) > 1:
			way(down, buttons[first:], n, (rows[1][0][1] - rows[0][0][1],) * 2)
			way(across, buttons[first:], n, (0, rows[1][0][2] - rows[0][0][2]))
		steps = [[(b[0] - a[0], b[0] + b[2] - a[0] - a[2]) for a, b in zip(row, row[1:])] for row in rows]
		for r, row in enumerate(steps):
			for c, by in enumerate(row):
				both = len(rows) > 1 and steps[0] == steps[1]
				if not (both and r):
					way(across, (buttons[first + c + 1:] if r else buttons[c + 1:first]) + (buttons[first + c + 1:] if both else []), n, by)
	when = lambda some: '[%s]' % ' | '.join('String.IsEqual(%s,%d)' % (TILE_N, n) for n in some)
	said = lambda where: [('%s + %s' % (ON_TILE(*ids), when(some)), *by) for (ids, by), some in where.items()]
	return ([('%s + %s' % (ON_TILE(NEW_ONE), GO), 964 - 40, 940), ('!%s + !%s' % (GO, ON_TILE(*buttons)), 0, 940), *said(across)], said(down))


def ring_vars():
	across, down = ring_ways()
	return [E('expression', way[0], name='L_OverRing%s%d' % (name, k)) for name, ways in (('X', across), ('Y', down)) for k, way in enumerate(ways)]


def tiles_ring():
	"""The ring of the Overview: one for all tiles, that glides from one to the next and gets its size on the way. Each piece only slides, for its corners to stay round and its
	lines as thick: a line is so many that they reach from corner to corner of the widest tile, and lie over each other in a narrow one. In Lite each tile has its own (tile_look)."""
	across, down = ring_ways()
	x, y, w, h = 40 - RING_OUT, FIRST_Y - RING_OUT, CONTINUE_W + 2 * RING_OUT, FIRST_H + 2 * RING_OUT
	def moved(name, ways, at):
		"""The steps of a piece that is so far between the first edge and the second one, 0 to 1."""
		out = []
		for k, (_, first, second) in enumerate(ways):
			by = round(first + at * (second - first))
			if by:
				out.append(use('L_GlideStep', at='$EXP[L_OverRing%s%d]' % (name, k), by='%d,0' % by if name == 'X' else '0,%d' % by, time=str(RING_TIME)))
		return out
	tiles = [(SLOT + k, n, place) for n in range(1, SLOTS_ + 1) for k, place in enumerate(tile_places(n))]
	every = [place for *_, place in tiles] + [(0, 0, CONTINUE_W, FIRST_H), (0, 0, 1840, FIRST_H)]
	inner = lambda size: size + 2 * RING_OUT - 2 * RING_CORNER
	def parts(sizes):
		"""(how long a piece of a line is, how many there are)."""
		long = inner(min(sizes))
		return long, max(2, -(-inner(max(sizes)) // (long - 2)))
	(wide, many), (high, several) = parts([p[2] for p in every]), parts([p[3] for p in every])
	line = lambda *place, needed: image(*place, 'lumen/white.png', None, None, None, *needed)
	def needed(k, many, long, side):
		"""Whether the k-th piece of a line is drawn: on a small tile they would all lie over each other. Said of the piece itself, not of what moves it: that goes on knowing where it is."""
		if not k:
			return ()
		few = lambda place: inner(place[side]) <= (long if k == many - 1 else 2 * long - 2)  # the first one reaches, or the first and the last
		some = {}
		for id, n, place in tiles:
			if not few(place):
				some.setdefault(id, []).append(n)
		when = ['%s + [%s]' % (ON_TILE(id), ' | '.join('String.IsEqual(%s,%d)' % (TILE_N, n) for n in ns)) for id, ns in some.items()]
		top = [ON_TILE(id) for id, wide_ in ((TOP_ONE, CONTINUE_W), (NEW_ONE, CONTINUE_W)) if not few((0, 0, wide_, FIRST_H))]
		return vis(' | '.join('[%s]' % one for one in when + top)), anim('Hidden', effect('fade', '100', '100', str(RING_TIME)))  # until the ring has got there
	def corner(right, low):
		return control('image', *box(0, 0, RING_CORNER, RING_CORNER), E('texture', 'lumen/ring_tile_corner.png', **({'flipx': 'true'} if right else {}), **({'flipy': 'true'} if low else {})))
	def upright(right, *pieces):
		"""What moves with the left or right side: pieces of (y in the ring, 0 to 1 between its top and bottom, control)."""
		return control('group', E('left', w - RING_CORNER if right else 0), *moved('X', across, int(right)), *[control('group', E('top', top), *moved('Y', down, at), piece) for top, at, piece in pieces])
	sides = [upright(right, (0, 0, corner(right, False)), (h - RING_CORNER, 1, corner(right, True)),
	                 *[(RING_CORNER + round(k / (several - 1) * (inner(FIRST_H) - high)), k / (several - 1), line(RING_CORNER - RING_LINE if right else 0, 0, RING_LINE, high, needed=needed(k, several, high, 3))) for k in range(several)])
	         for right in (False, True)]
	lines_ = [control('group', E('top', top), *moved('Y', down, at), *[control('group', E('left', RING_CORNER + round(k / (many - 1) * (inner(CONTINUE_W) - wide))), *moved('X', across, k / (many - 1)),
	                                                                           line(0, 0, wide, RING_LINE, needed=needed(k, many, wide, 2))) for k in range(many)]) for top, at in ((0, 0), (h - RING_LINE, 1))]
	return include('L_OverRing', control('group', *box(x, y, w, h), *fade_out('!ControlGroup(%d).HasFocus' % RING, 120), use('L_OverRingHeld'), moves('L_OverGoBack'), *sides, *lines_))


def tile_look(id, w, h):
	"""What is under a tile, and in Lite the ring around it while it has the focus (tiles_ring())."""
	on = 'Control.HasFocus(%s)' % id
	more = lambda size: size.replace('PARAM[', 'PARAM[r') if isinstance(size, str) else size + 20  # tile()'s: another parameter
	quick = lambda: [E('animation', kind, effect='fade', start=a, end=b, time='120', condition='!' + LITE) for kind, a, b in (('Visible', '0', '100'), ('Hidden', '100', '0'))]
	return ([image(0, 0, w, h, 'lumen/over_tile.png', '14FFFFFF', '32'), image(0, 0, w, h, 'lumen/over_tile.png', '14FFFFFF', '32', on, *quick())],
	        [use_if(LITE, 'L_OverRingStill', id=str(id), w=str(more(w)), h=str(more(h)))])


# The posters on a tile lie over each other, the newest on top, and are drawn apart while the tile has the focus. In px: how much of each one below shows
STACK, GROWN, NAME_ENDS, OPEN_MS = 30, 106, 228, 240  # of the downloads' at rest, which are at the right; their size then, in %; where their name and a gap after it end; ms
TITLED, TITLED_Y = ('movies', 'tv', 'unwatched', 'sets'), 70  # the tiles of titles: their number is beside their name, and their posters are below it, from the left


def opens(id, by, *what):
	"""what, moved by so many px while the tile has the focus. One animation both ways, which Kodi plays back from where it is: tiles are passed quickly. The same pace at both ends for that."""
	return control('group', *opening(id, by), *what)


def opening(id, by):
	"""The same movement for a control that has it itself."""
	return [use_if(lite, 'L_OverOpens', id=str(id), by=str(by), time=str(ms)) for lite, ms in (('!' + LITE, OPEN_MS), (LITE, 1))] if by else []


def opened(w):
	"""How far the 1st, 2nd and 3rd poster of a small tile go: apart, if there is room beside its name."""
	wide = GROWN  # a poster is 100
	pitch = min(wide + 8, (w - 12 - wide - NAME_ENDS) // 2)
	return [5 - k * (pitch - STACK) for k in range(3)]


CARDS = 20  # at most on a tile (overview.py: POSTERS)
SHOWS, OPENS = {'big': .66, 'small': .58}, {'big': .64, 'small': .78}  # how much of a card shows beside the one on it, at rest and with the focus, on Your library and on the others
DARKER, MORE = .35, '%02X000000' % 170  # the last card at rest; what is over the last one that is seen with the focus


def in_line(w, wide, size):
	"""[(how far a card is from the first one at rest, and with the focus: None when it has gone)]. Both ways they lie over each other, and go from side to side of w. With the focus
	they are further apart, so there is room for fewer."""
	cards = max(2, min(CARDS, round((w - wide) / (SHOWS[size] * wide)) + 1))
	many = int((w - wide) / (OPENS[size] * wide) + 1e-6) + 1
	assert 2 <= many <= cards, (w, wide, cards, many)
	return [(round(k * (w - wide) / (cards - 1)), round(k * (w - wide) / (many - 1)) if k < many else None) for k in range(cards)]


def posters(id, of, x, y, w, wide, high, small):
	"""The cards of a tile, over a width w: poster 1 on top, of(what) being what overview.py says of the tile. Where there is no poster lies an empty card, as the picture for when there is none.
	At rest each is darker than the one before; with the focus none is, and those that there is no room for fade out where the last one is. That one says how many more titles there are.
	With a full library there are some 50 of them on the screen, and Kodi draws each picture on its own: so a card is one. What the card on it throws on it is in its mask, and the dark is one picture over them all."""
	size, name, line = 'small' if small else 'big', '_small' if small else '', in_line(w, wide, 'small' if small else 'big')
	many, mask = sum(place is not None for _, place in line), 'lumen/mask_poster%s.png' % name
	fades = lambda what='L_OverFades': [use_if(lite, what, id=str(id), time=str(ms)) for lite, ms in (('!' + LITE, OPEN_MS), (LITE, 1))]
	apart = line[1][1]  # and so much of the last one is seen
	out = []
	for k, (rest, place) in enumerate(line):
		at, goes = box(x + rest, y, wide, high), opening(id, (line[many - 1][1] if place is None else place) - rest)
		out.append(control('image', *at, E('include', 'L_PicArrives'), E('texture', '$INFO[%s]' % of('p%d' % (k + 1)), background='true', diffuse='lumen/over_card%s.png' % name if k else mask, fallback='lumen/slot_poster%s.png' % name),
		                   *goes, *(fades() if place is None else [])))
		if k == many - 1:
			more = of('more%d' % many)
			out[-1:] = [control('group', *at, vis('!String.IsEmpty(%s)' % more), *goes, *fades('L_OverComes'), image(0, 0, wide, high, mask, MORE),
			                    label(wide - apart, 0, apart, high, 'L_SrcQ' if small else 'L_SrcTitle', 'FFFFFFFF', '$INFO[%s,+]' % more, None, 'center')), out[-1]]  # it lies on that one: the order is turned round below
	step = line[1][0]
	first = wide - step // 2  # the middle of what is seen of the 2nd is a step further on, that of the last one half a step from the end: there it is as dark as DARKER
	return [*out[::-1], control('image', *box(x + first, y, w - first, high), E('texture', 'lumen/over_dark.png', colordiffuse='%02X0B0B0D' % round(255 * DARKER)), *fades())]


def upon(n, id, w, h):
	"""What is on the n-th tile, of a size: a name and a number with the posters of its titles below, or what the others have. The tiles of titles come first."""
	titles, high = '[%s]' % ' | '.join(KIND(n, kind) for kind in TITLED), (h - TITLED_Y - 20) // 3 * 3
	other = lambda *when: control('group', *when, use('L_OverTileOther', n=n, id=id, w=w, bw=w - 56, py=(h - 150) // 2, big=h // 2 - 42, **{'o%d' % (k + 1): by for k, by in enumerate(opened(w))}))
	if n > len(TITLED):
		return [other()]
	return [control('group', vis(titles), use('L_OverTileTitled', n=n, bw=w - 56),
	                *posters(id, lambda what: PROP % ('lumen.over.%s.%s' % (n, what)), 28, TITLED_Y, w - 56, high * 2 // 3, high, True)), other(vis('!' + titles))]


def counter(w, what):
	"""A number on the line of a tile's name, at the right of so much width."""
	return label(28, 14, w, 56, 'L_PageTitle', 'FFFFFFFF', what, None, 'right')


def tile():
	"""L_OverTile: the n-th of the tiles below, $PARAM[w] by [h]. What is on it: L_OverTileTitled (a name and a number, over posters()), or L_OverTileOther (a line, a bar, and posters or its
	sign at the right). Apart, for Kodi not to ask each tile for what only the others have."""
	of = lambda what: PROP % ('lumen.over.$PARAM[n].' + what)
	says = lambda what: '$INFO[%s]' % of(what)
	under, ring_ = tile_look('$PARAM[id]', '$PARAM[w]', '$PARAM[h]')
	low = lambda up, h, *what: control('group', E('bottom', up), E('height', h), *what)  # from the tile's lower side
	poster_ = lambda k: opens('$PARAM[id]', '$PARAM[o%d]' % k, control('image', E('right', 20 + STACK * (k - 1)), *box(None, 0, 100, 150), E('include', 'L_PicArrives'),
	                            E('texture', says('p%d' % k), background='true', diffuse='lumen/mask_poster_small.png', fallback=NO_POSTER), use_if('!' + LITE, 'L_OverGrows', id='$PARAM[id]'),
	                            vis('!String.IsEmpty(%s)' % of('p%d' % k))))
	sign = lambda icon, *when: control('image', *box(None, 28, 64, 60), E('right', 28), E('texture', 'lumen/lib_%s.png' % icon, colordiffuse='59FFFFFF'), *when)
	bar = lambda step: low(26, 8, image(28, 0, '$PARAM[bw]', 8, 'lumen/prog/$INFO[%s].png' % (PROP % step)))
	text = lambda colour, what, when=None, align=None: label(28, 0, '$PARAM[bw]', 36, 'L_Meta', colour, what, None, align, *([vis(when)] if when else []))
	name = lambda: label(28, 22, 300, 40, 'L_Header', 'E6FFFFFF', says('name'))
	one = lambda kind, *what, more='': control('group', vis(KIND('$PARAM[n]', kind) + more), *what)  # what only that kind has: one question for it all
	moving = lambda effect_: anim('Conditional', effect_, condition='Control.HasFocus($PARAM[id])')
	return include('L_OverOpens', moving(effect('slide', '0,0', '$PARAM[by],0', '$PARAM[time]', tween='sine', easing='inout'))), \
	       include('L_OverFades', moving(effect('fade', '100', '0', '$PARAM[time]', tween='sine', easing='inout'))), \
	       include('L_OverComes', anim('Conditional', effect('fade', '100', '0', '$PARAM[time]', tween='sine', easing='inout'), condition='!Control.HasFocus($PARAM[id])')), \
	       include('L_OverGrows', moving(effect('zoom', '100', str(GROWN), str(OPEN_MS), center='auto', tween='sine', easing='inout'))), include('L_OverRingStill', image(-10, -10, '$PARAM[w]', '$PARAM[h]', 'lumen/ring_landscape_tile.png', None, '48', 'Control.HasFocus($PARAM[id])')), include('L_OverTile', *under,
*ring_), \
	       include('L_OverTileTitled', name(), counter('$PARAM[bw]', says('big'))), \
	       include('L_OverTileOther',
	               one('downloads', control('group', *box(0, '$PARAM[py]', '$PARAM[w]', 150), *[poster_(k) for k in (3, 2, 1)]), more=' + ![%s + %s]' % (trip.is_('left', '$PARAM[n]'), trip.HOLD)),
	               one('downloads', sign('arrow_down', vis('String.IsEmpty(%s)' % of('p1')))), one('missing', sign('tv')), one('manage', sign('folder')),
	               name(), control('label', *box(28, '$PARAM[big]', 360, 84), E('font', 'L_Title'), E('textcolor', 'FFFFFFFF'), E('aligny', 'center'), E('label', says('big'))),
	               low(20, 36, text('B3FFFFFF', says('line'), 'String.IsEmpty(%s)' % of('warn')), text('FFF59E0B', says('line'), '!String.IsEmpty(%s)' % of('warn'))),
	               one('downloading', sign('arrow_down'), low(42, 36, text('FF93C5FD', '$INFO[%s]' % (PROP % 'lumen.dl.active_short'), None, 'right')), bar('lumen.dl.active_step')),  # beside the number, which comes down to there
	               one('space', sign('download'), low(42, 36, text('B3FFFFFF', '$INFO[%s]' % (PROP % 'lumen.dl.page.free'))), bar('lumen.dl.page.step')))


def beside_which(places, x, y):
	"""The number of the place that is nearest below or above a point."""
	return min(range(len(places)), key=lambda k: abs(places[k][0] + places[k][2] / 2 - x))


def overview():
	"""Two tiles at the top, and below them one to eight, as the add-on says (lumen/overview.py). How wide they are goes by how many there are: so what is drawn is there for each case,
	and the focus is on buttons that nobody sees. Kodi lets one that is hidden keep it: a section shows before it has it (overview.py go)."""
	is_ = lambda n: 'String.IsEqual(%s,%d)' % (TILE_N, n)
	any_ = lambda some: '[%s]' % ' | '.join(is_(n) for n in some)
	places = {n: tile_places(n) for n in range(1, SLOTS_ + 1)}
	def ways(kind, target, otherwise='noop'):
		"""target(n): where a key leads with n tiles; None: nowhere."""
		to = {}
		for n in places:
			id = target(n)
			if id:
				to.setdefault(id, []).append(n)
		return nav(kind, *[(id, any_(some)) for id, some in to.items()], otherwise)
	middle = lambda place: place[0] + place[2] / 2
	below_top = lambda x: ways('ondown', lambda n: SLOT + beside_which(places[n][:in_first(n)], x, 0))
	def hidden(id, *more, when=None):
		return control('button', *box(0, 0, 1, 1), E('label'), E('texturefocus'), E('texturenofocus'), E('visible', when, allowhiddenfocus='true') if when else None, *more, E('onback', 'SetFocus(%d)' % TAB), id=id)

	places_of = trip.places(sys.modules[__name__])
	def opens_out(tile, place, some=None):
		"""What a tile does as one of them opens: tile: 1 to 8, new, or None for Continue; some: how many tiles there are where it is in this place."""
		others = [(trip.from_which(other, ns if other == 'new' or some is None else [n for n in ns if n in some], sys.modules[__name__]), there) for there, who in places_of.items() for other, ns in who
		          if other != tile and (other == 'new' or some is None or set(ns) & set(some))]
		by = tile and '%d,%d' % trip.aside(place, (40, FIRST_Y, CONTINUE_W, FIRST_H))
		return [*trip.away(place, others), *([use_if('!' + LITE, 'L_OverItself', tile=tile), use_if('!' + LITE, 'L_OverAside', by=by, gone='[!String.IsEmpty(%s) | Window.IsActive(1155)]' % (PROP % GOES), ms=240), use_if('!' + LITE, 'L_OverBeside', by=by)] if tile and not (tile == 'new' and place[0] == 40) else
		        [use_if('!' + LITE, 'L_OverItself', tile=tile)] if tile else [])]

	# Continue: a list of one card, which opens as any other does
	art = lambda texture, **attrs: control('image', *box(0, 0, CONTINUE_W, FIRST_H), E('texture', texture, diffuse='lumen/mask_tile.png', **attrs), E('include', 'L_PicArrives') if attrs.get('background') else None)
	card = [art('lumen/white.png', colordiffuse='1FFFFFFF'), art('$INFO[ListItem.Property(fanart)]', background='true', fallback=NO_WIDE),
	        use('L_PicAgain', id=str(TOP_ONE), left=0, top=0, w=CONTINUE_W, h=FIRST_H, mask='mask_tile.png', none=NO_WIDE, picture='$INFO[ListItem.Property(fanart)]'), art('lumen/bill_left.png'), art('lumen/grad_bottom.png'),
	        label(28, 22, 500, 40, 'L_Header', 'FFFFFFFF', CONTINUE),
	        control('image', *box(28, 170, 440, 150), E('aspectratio', 'keep', align='left', aligny='bottom'), E('texture', '$INFO[ListItem.Property(clearlogo)]', background='true')),
	        label(28, 250, 840, 80, 'L_Title', 'FFFFFFFF', '$INFO[ListItem.Property(name)]'), label(28, 338, 840, 36, 'L_Meta', 'FFFFFFFF', '$INFO[ListItem.Property(line)]'),
	        control('image', *box(28, 390, 480, 8), E('texture', 'lumen/prog/$INFO[ListItem.Property(step)].png'), vis('ListItem.Property(step)'))]
	on_go = 'Control.HasFocus(%d)' % TOP_ONE
	go = control('list', *box(40, FIRST_Y, CONTINUE_W, FIRST_H), E('visible', GO, allowhiddenfocus='true'), E('onfocus', 'SetFocus(%d)' % NEW_ONE, condition='!' + GO), E('orientation', 'horizontal'), E('onup', TAB), E('onleft', 'noop'), E('onright', NEW_ONE),
	             *below_top(40 + CONTINUE_W / 2 - 60), E('onback', 'SetFocus(%d)' % TAB), moves('L_OverGoBack'), E('onclick', 'SetProperty(%s,1,home)' % GOES, condition='String.IsEmpty(Window(Home).Property(lumen.curtain)) + $EXP[L_DoInfo] + !' + LITE), use('L_RowClick', id=str(TOP_ONE)), E('itemlayout', *card, width=CONTINUE_W, height=FIRST_H),
	             E('focusedlayout', *card, width=CONTINUE_W, height=FIRST_H), E('content', '$VAR[L_OverGo]', target='videos', sortby='playlist'), id=TOP_ONE)
	go_ring = control('group', *box(40, FIRST_Y, CONTINUE_W, FIRST_H), vis(GO), *opens_out(None, (40, FIRST_Y, CONTINUE_W, FIRST_H)), *tile_look(TOP_ONE, CONTINUE_W, FIRST_H)[1])

	def recent(x, w, when):
		under, ring_ = tile_look(NEW_ONE, w, FIRST_H)
		return control('group', *box(x, FIRST_Y, w, FIRST_H), vis(when), *opens_out('new', (x, FIRST_Y, w, FIRST_H)), *under, label(28, 22, 400, 40, 'L_Header', 'E6FFFFFF', LIBRARY),
		               counter(w - 56, '$INFO[%s]' % (PROP % 'lumen.over.new.big')),
		               *posters(NEW_ONE, lambda what: PROP % ('lumen.over.new.' + what), 28, 84, w - 56, 206, 309, False), *ring_)
	new = hidden(NEW_ONE, E('onup', TAB), *nav('onleft', (TOP_ONE, GO), 'noop'), E('onright', 'noop'),
	             *[E('ondown', id.children[0], condition='%s + %s' % (when, id.attrs['condition'])) for when, x in ((GO, 1422), ('!' + GO, 960)) for id in below_top(x) if id.attrs.get('condition')],
	             E('onclick', RUN % 'mine_go&to=recent'))

	def slot(k):
		"""The k-th button, from 0."""
		there = [n for n in places if n > k]
		at, below = (lambda n: middle(places[n][k])), (lambda n: n in there and k >= in_first(n))
		up = [*ways('onup', lambda n: below(n) and SLOT + beside_which(places[n][:in_first(n)], at(n), 0))[:-1],
		      *[E('onup', TOP_ONE, condition='%s + %s' % (GO, is_(n))) for n in there if not below(n) and at(n) < 40 + CONTINUE_W + GAP / 2 + 10], E('onup', NEW_ONE)]
		down = ways('ondown', lambda n: n in there and not below(n) and n > in_first(n) and SLOT + in_first(n) + beside_which(places[n][in_first(n):], at(n), 0))
		return hidden(SLOT + k, *up, *down, *ways('onleft', lambda n: n in there and k not in (0, in_first(n)) and SLOT + k - 1),
		              *ways('onright', lambda n: n > k + 1 != in_first(n) and SLOT + k + 1),
		              *[E('onclick', RUN % does, condition=KIND(k + 1, kind)) for kind, does in DOES.items()], when='Integer.IsGreater(%s,%d)' % (TILE_N, k))
	drawn, seen = [], {}
	for n in places:
		for k, place in enumerate(places[n]):
			seen.setdefault((k, place), []).append(n)
	for (k, (x, y, w, h)), some in seen.items():
		drawn.append(control('group', *box(x, y, w, h), vis(any_(some)), *opens_out(k + 1, (x, y, w, h), some), use('L_OverTile', id=SLOT + k, w=w, h=h, rw=w + 20, rh=h + 20), *upon(k + 1, SLOT + k, w, h)))
	body = control('group', vis(OVER), use_if('!' + LITE, 'L_OverKeeps'), control('group', new, *[slot(k) for k in range(SLOTS_)]), use('L_ReadAgain', id=str(TOP_ONE)), go, go_ring, recent(964, 916, GO), recent(40, 1840, '!' + GO), *drawn, use_if('!' + LITE, 'L_OverRing'), use_if('!' + LITE, 'L_OverReady'))
	go.children[4:4] = [c for c in opens_out(None, (40, FIRST_Y, CONTINUE_W, FIRST_H)) if c]
	body.attrs['id'] = 1500
	body.children.append(E('defaultcontrol', TOP_ONE))
	return include('L_LibraryOverview', comes(1, body))


def numbers(text):
	"""The ids that a piece of XML gives its controls."""
	return {int(n) for n in re.findall(r'<control [^>]*id="(\d+)"|<param name="id" value="(\d+)"', text) for n in n if n}


def clashes():
	"""Ids that Home has already, among those of the four views and their letters. Not the downloads' own: the views that have L_DownloadsBody have no others."""
	folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skin.lumen', 'xml')
	mine = ('Includes_LumenLibraryTab.xml', *VIEW_FILES.values())
	files = {name: open(os.path.join(folder, name)).read() for name in ('Home.xml', 'Includes_Lumen.xml', 'Includes_LumenSlots.xml', *mine)}
	own = {id for name in mine for id in numbers(files.pop(name))} | {base + n for wall, base in LETTERS.items() for n in range(SLOTS + 1)}
	return sorted((id, name) for name, text in files.items() for id in own & numbers(text) if not 1160 <= id < 1170)


# Each view in a file of its own, which Kodi reads only while that view is chosen (Includes.xml; changing the view loads the skin again): the other
# three were 550 KB that it read and kept for nothing.
VIEW_FILES = {name: 'Includes_Lumen%s.xml' % name[2:] for _, name in VIEWS}
TRIP_FILES = {name: 'Includes_LumenOverTrip%s.xml' % name[len('L_Library'):] for _, name in VIEWS}  # the same, and not in Lite


def trips():
	"""What flies between the Overview and its sections, in each view (library_trip.py): the lists, where their posters are, and the ring over the first of them."""
	me = sys.modules[__name__]
	def wall_of(x, y, across, pitch):
		grown = lambda a, b, w, h: (x + 130 + (a - 130) * 1.05, y + 100 + (b - 100) * 1.05, w * 1.05, h * 1.05)
		return dict(cells=[((x + 20 + c * pitch, y + 20 + r * 372, 220, 330), c, r) for r in range(4) for c in range(across)], first=grown(20, 20, 220, 330),
		            ring=tuple(round(v) for v in grown(10, 10, 240, 350)), fades=False)
	def lines_of(p):
		px, py, pw, ph = LINE_PIC
		cells = [((p.x + px, p.y + py + r * p.row, pw, ph), 0, r) for r in range((1536 - p.y) // p.row)]
		return dict(cells=cells, first=cells[0][0], ring=(p.x - 12, p.y - 12, p.w + 24, p.row + 24), fades=True)
	tabbed = dict(lists=[(id, AT % at) for id, at in ((1414, 'all'), (1411, 'movies'), (1412, 'tv'), (1413, 'sets'))], page=(20, 294, 1880, 786),
	              to=((BAR[0] + 40, BAR[1] + 16), (BAR[0] + PLACE - 24, BAR[1] + 8), (PLACE, 0), len(TABS) + 1), filter_=(224, BUTTONS_Y + 16), manage=MANAGED, sign=(BAR[0] + 4 + FOLDER[0], BAR[1] + 4 + FOLDER[1], *FOLDER[2:]), thumbs=(84, 368, 72, 108, 140), light=(56, 350, 668, 144))
	menu = dict(lists=[(id, IN % key) for key, *_, id in SECTIONS[:5]], page=(452, 216, 1420, 864), to=((40 + 78, 236 + 20), (40 + 344, 236 + 12), (0, SIDE_ROW), len(SECTIONS)), filter_=None, manage=MANAGED_SIDE, sign=(40 + 16, 236 + 16, 48, 48),
	            thumbs=(470, 240, 178, 100, 128), light=(448, 222, 1392, 136))
	for name, how in (('L_LibraryWall', dict(tabbed, **wall_of(20, WALL_Y, 7, 262))), ('L_LibraryColumns', dict(menu, **wall_of(452, 216, 5, 278))),
	                  ('L_LibraryDetails', dict(tabbed, **lines_of(PANEL))), ('L_LibraryDetailsSide', dict(menu, **lines_of(PANEL_SIDE)))):
		yield name, trip.flying(trip.Trip(me, name, **how))


def main():
	both = [Comment('The full-list page'), *list_tools(), Comment('The Overview'), *over_vars(), *ring_vars(), *trip.expressions(sys.modules[__name__]), *trip.shared(), *tile(), tiles_ring(), overview(), Comment('The sections as tabs'), *poster(), arriving(), *wall_vars()]
	views = [library_wall(), library_wall(True)]
	both += [Comment('The sections in a menu'), *column_vars()]
	views += [library_columns(), library_columns(True)]
	write('Includes_LumenLibraryTab.xml', E('includes', *both), "Home's Library tab: the Overview, and what the four views of its sections share")
	for view in views:
		write(VIEW_FILES[view.attrs['name']], E('includes', view), "Home's Library tab: one of the four views of its sections (tools/build_library_tab.py)", was='Includes_LumenLibraryTab.xml')
	for name, parts in trips():
		write(TRIP_FILES[name], E('includes', *parts), 'From the Overview of the Library tab to a section in this view, and back (tools/library_trip.py)')


if __name__ == '__main__':
	main()
	if clashes():
		raise SystemExit('ids that Home has twice: %s' % clashes())
	print('ok')
