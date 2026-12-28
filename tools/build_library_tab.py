"""Generates skin.lumen/xml/Includes_LumenLibraryTab.xml: the body of Home's Library tab (the drive), which shows what you have, Kodi's
library and Lumen's downloads together. Run: python3 tools/build_library_tab.py

It has three looks, one of which Lumen settings > Home > Library > Library view chooses (skin string lumen_library_view). Home reads that when it
loads (build_home.py; changing it reloads the skin), so only the chosen one is there:
  wall      L_LibraryWall      tabs, and under them a wall of posters of the movies, one of the shows, one of the collections, or the downloads
                               (L_DownloadsBody)
  shelves   L_LibraryShelves   rows as Home's other pages have, under the focused title's picture and plot
  columns   L_LibraryColumns   a list of sections on the left and the chosen one beside it
The walls have a Filter button, which opens a column of choices over them, and, sorted by title or by year, letters or decades at their right side:
moving over them moves the wall (lumen/browse.py). The full-list page has both under its row when it shows what you have (L_ListTools).
Each look has a Manage button, or its choices as buttons: look for new files, add a folder, and what Kodi couldn't identify (lumen/identify.py). With
nothing in Kodi's library that is what the tab is for, so it is always there but when its setting says no.
Cards and counts come from the add-on: plugin.video.lumen lumen/mine.py says how; what the downloads say while they run, from
lumen/downloads.py publish_page.

Ids: 1400 the tabs (1401 movies, 1402 shows, 1408 collections, 1403 downloads), 1404 the pills beside them (1405 the order, 1406 the filter, 1407
Manage), 1411 to 1413 the walls, 1417 to 1419 their scroll bars; 1440 the list of sections, 1449 the disk, 1451 to 1456 what is beside it, 1461 to
1466 their scroll bars; 1500 the page of rows, 1501 to 1508 the rows; 1490 to 1494 what Manage has, as buttons; 1600 the letters of the movies'
wall and 1601 to 1627 each, 1800 the shows', 1900 the collections', 2100 what wasn't watched. The downloads' own: 1160 to 1169 (Includes_Lumen.xml).
None of them may be another control's of Home: Kodi would send the cursor to either (clashes()).
"""
import itertools
import os
import re

from build_dialogs import E, LITE, Comment, box, control, image, include, label, nav, pill, pill_button, row_light, use, use_if, vis, write

VIEW = 'String.IsEqual(Skin.String(lumen_library_view),%s)'
SHELVES, COLUMNS = VIEW % 'shelves', VIEW % 'columns'
WALL = '!%s + !%s' % (SHELVES, COLUMNS)
VIEWS = ((WALL, 'L_LibraryWall'), (SHELVES, 'L_LibraryShelves'), (COLUMNS, 'L_LibraryColumns'))
AT = 'String.IsEqual(Window(Home).Property(lumen.lib.at),%s)'
# where Down goes from Home's top bar: (id, when)
INTO = (*[(id, '%s + %s' % (WALL, AT % at)) for id, at in ((1401, 'movies'), (1402, 'tv'), (1408, 'sets'), (1403, 'downloads'))], (1500, SHELVES), (1440, COLUMNS))
TAB_OFF = 'Skin.HasSetting(lumen_no_library)'  # Lumen settings > Home > Library > Show the Library tab
PROP = 'Window(Home).Property(%s)'
HAS = '!String.IsEmpty(Window(Home).Property(%s))'
TAB = 9004  # Home's button of this page
TAB_ON = '!' + TAB_OFF
PAGE = 'String.IsEqual(Window(Home).Property(lumen.page),library)'
DL_ON = HAS % 'lumen.dl.enabled'
QUEUE = 'String.IsEqual(Window(Home).Property(lumen.dl.page.queue),true)'
EMPTY_DIR = 'special://profile/addon_data/plugin.video.lumen/rows/none/'  # nothing in it (build_home.py)
MOVIES, SHOWS, DOWNLOADS, LIBRARY, NOT_WATCHED, NEW = (('$LOCALIZE[%d]' % n) for n in (31800, 31801, 31904, 31219, 31223, 31224))
DOWNLOADING, DOWNLOADED, FREE_UP = '$LOCALIZE[31804]', '$LOCALIZE[31803]', '$LOCALIZE[31264]'
DARK, DIM = 'FF141418', '99FFFFFF'
RUN = '$VAR[L_Run]action=%s)'
MOVIE_COUNT, SHOW_COUNT, SET_COUNT, GAP_COUNT = 'lumen.lib.movies', 'lumen.lib.shows', 'lumen.lib.sets', 'lumen.lib.gaps'
COLLECTIONS, FILTER, NOTHING_FITS, MISSING = (('$LOCALIZE[%d]' % n) for n in range(31240, 31244))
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
	return ' | '.join(('ControlGroup(%d).HasFocus()' if i == MANAGE_ROW else 'Control.HasFocus(%d)') % i for i in items)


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
	media = {} if wall == 'both' else {'media': wall}
	return titles_path(name, id, '%s + %s' % (PAGE, wanted), call(
		'mine', **media, sort='$INFO[Skin.String(lumen_library_sort_%s)]' % wall, **more, v=REV) + '$INFO[%s]' % (PROP % ('lumen.lib.f.' + wall)), wall)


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


def side_by_side(n, chosen, *controls):
	"""What one of the tabs within the page shows, the n-th of these that say which is chosen: they come and go as the page's tabs do."""
	some = lambda which: ' | '.join(which) or 'false'
	return control('group', vis(chosen[n]), use_if('!' + LITE, 'L_TabPasses', here=chosen[n], before=some(chosen[:n]), since=some(chosen[n + 1:])), *controls)


def one_below_other(n, sections, *controls):
	"""The same for a list of sections: they move up and down, as the list's light does."""
	some = lambda which: ' | '.join(which) or 'false'
	return control('group', vis(sections[n]), use_if('!' + LITE, 'L_TabDrifts', here=sections[n], above=some(sections[:n]), below=some(sections[n + 1:])), *controls)


def poster():
	"""A card of a wall, L_WallPoster: its poster, in its corners where it comes from (L_DlIcon) and that it was watched, and under it how much of it you have."""
	picture = lambda texture, **attrs: control('image', *box(20, 20, 220, 330), E('texture', texture, diffuse='lumen/mask_poster.png', **attrs),
	                                           E('aspectratio', 'scale', scalediffuse='false') if attrs.get('background') else None)
	return include('L_WallPoster', picture('lumen/white.png', colordiffuse='1FFFFFFF'), picture('$INFO[ListItem.Property(poster)]', background='true'),
	        control('group', vis('ListItem.Property(extra)'),
	                image(22, 22, 68, 68, '$VAR[L_DlIcon]', None, None, 'ListItem.Property(mark)'),
	                image(170, 22, 68, 68, 'lumen/badge_check.png', None, None, 'ListItem.Property(watched)'),
	                image(25, 300, 210, 40, 'lumen/chip9.png', 'E60B0B0F', '9', 'ListItem.Property(badge)'),
	                label(22, 300, 216, 40, 'L_SrcL2', 'FFFFFFFF', '$INFO[ListItem.Property(badge)]', None, 'center', vis('ListItem.Property(badge)'))))


def wall(id, bar, path, x, y, across, pitch, name, *more):
	"""For a group that shows it or not (side_by_side, one_below_other). Posters, `across` in a row, as high as the screen goes: two rows and the top of the third. The ring over them, the bar beside them, and the
	letters of a wall that has them between both. name: the wall's (lumen/browse.py)."""
	height, base = 1080 - y, LETTERS[name]
	on_it = '[Control.HasFocus(%d) | ControlGroup(%d).HasFocus()]' % (id, base)
	return [control('panel', *box(x, y, pitch * across + 4, height), moves('L_WallsBack'), E('orientation', 'vertical'), *more, E('ondown', 'noop'),
	                E('onright', TO_LETTER % (base // 100, id), condition=letter_of(id)), E('onright', 'noop', condition='!' + letter_of(id)),
	                E('pagecontrol', bar), use('L_RowClick', id=str(id), place='Column'), use('L_Scroll', time='240'), E('preloaditems', 1),
	                E('itemlayout', E('include', 'L_WallPoster'), width=pitch, height=372),
	                E('focusedlayout', control('group', use('L_CardGlide', zoom='105', center='130,100'),
	                                           use('L_CardShadow', id=str(id), w='300', h='410', texture='shadow_poster.png'), E('include', 'L_WallPoster')), width=pitch, height=372),
	                E('content', '$VAR[%s]' % path, target='videos', sortby='playlist'), id=id),
	        control('group', moves('L_RingBack'), use('L_GlideRing', wall='true', of=str(id), left=str(x), top=str(y), pitch=str(pitch), drop='372', w='240', h='350', texture='ring_poster.png', zoom='105',
	            center='130,100', shown='%s + Integer.IsGreater(Container(%d).NumAllItems,0)' % (on_it, id))),
	        control('group', moves('L_WallEdgeBack'), use('L_ScrollBar', id=str(bar), of=str(id), left='1890', top=str(y + 20), height=str(height - 50)),
	                *letters(id, name, 1844, y, 44, height, across, 'true', x + pitch * across // 2))]


# --- Letters ----------------------------------------------------------------------------------------------------------

LETTERS = {'movie': 1600, 'tv': 1800, 'sets': 1900, 'both': 2100, 'list': 1600}  # by wall; the full list's are on its own page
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


def letters(id, name, x, y, w, h, across, shown, middle):
	"""A column of them, small, beside the wall. While the cursor isn't there they are one text, which costs next to nothing to draw; they are buttons once it
	is, and the letter shows large over the wall."""
	base, there = LETTERS[name], 'ControlGroup(%d).HasFocus()' % LETTERS[name]
	at = box(x, y + 12, w, h - 24)
	return [control('group', vis('%s + %s' % (shown, HAS % ('lumen.jump.' + name))), E('include', 'L_SwapIn'),
	                control('label', *at, E('font', 'L_Small'), E('textcolor', '80FFFFFF'), E('align', 'center'), E('aligny', 'center'), E('wrapmultiline', 'true'),
	                        E('label', '$INFO[%s]' % (PROP % ('lumen.jump.' + name))), vis('!' + there)),
	                control('grouplist', *at, E('visible', there, allowhiddenfocus='true'), E('orientation', 'vertical'), E('align', 'center'), E('itemgap', 0), E('onleft', id),
	                        E('onright', 'noop'), E('onup', 'noop'), E('ondown', 'noop'), letters_of('L_LettersSmall', id, name, across=across, lines=2), id=base),
	                control('group', *box(middle - 120, y + h // 2 - 150, 240, 240), vis(there), E('include', 'L_SwapIn'), image(0, 0, 240, 240, 'lumen/panel.png', 'E61C1C22', '32'),
	                        image(0, 0, 240, 240, 'lumen/card_edge.png', 'lumen_edge', '32'), label(0, 0, 240, 240, 'L_Title', 'FFFFFFFF', '$INFO[%s]' % (PROP % 'lumen.jump.big'), None, 'center')))]


def list_tools():
	"""Under the row of the full-list page, when it is a list of what you have: the letters in a line, and the filter."""
	query = PROP % 'lumen.list.query'
	its, mine = 'String.IsEqual(%s,%s) + %s' % (PROP % 'lumen.jump.list.of', query, HAS % 'lumen.jump.list'), 'String.StartsWith(%s,action=mine&)' % query
	return [letter_button('L_LetterSmall', E('width', 44), E('height', LETTER_HIGH), E('font', 'L_Small'), E('textcolor', 'E6FFFFFF'), E('texturefocus', 'lumen/card14.png', border='14', colordiffuse='lumen_focus')),
	        letter_button('L_LetterLarge', E('width', 46), E('height', 46), E('font', 'L_Menu'), E('textcolor', '99FFFFFF'), E('texturefocus', 'lumen/card14.png', border='14', colordiffuse='lumen_focus')),
	        letter_buttons('L_LettersSmall', 'L_LetterSmall'), letter_buttons('L_LettersLarge', 'L_LetterLarge', LIST_FILTER),
	        variable('L_ListDown', ('16$INFO[Container(1170).ListItem.Property(jump)]', its + ' + ' + letter_of(1170)), (str(LIST_FILTER), mine), ('1170', None)),
	        filter_label('L_ListFilter', [('list', 'true')]),
	        include('L_ListTools', control('group', E('include', 'L_ListOwn'),
	                control('grouplist', *box(30, 977, 46 * SLOTS, 46), vis(its), E('include', 'L_SwapIn'), E('orientation', 'horizontal'), E('itemgap', 0), E('onup', 1170), E('ondown', 'noop'),
	                        E('onleft', 'noop'), E('onright', LIST_FILTER, condition=mine), E('onright', 'noop', condition='!' + mine), letters_of('L_LettersLarge', 1170, 'list', across=1, lines=7, window=11153), id=1600),
	                control('grouplist', *box(1300, 968, 564, 64), vis(mine), E('orientation', 'horizontal'), E('align', 'right'), E('onup', 1170), E('ondown', 'noop'), E('onright', 'noop'),
	                        E('onleft', TO_LETTER % (16, 1170), condition=its), E('onleft', 'noop', condition='![%s]' % its),
	                        pill_button(LIST_FILTER, '$VAR[L_ListFilter]', None, E('onclick', RUN % 'mine_filter&wall=list'), E('onback', 1170)))))]


LIST_FILTER = 1406


def filter_label(name, walls):
	"""What the Filter button says: what the wall that shows is filtered by. walls: as order_label's."""
	return variable(name, *[('✓  $INFO[%s]' % (PROP % ('lumen.lib.said.' + wall_)), '%s + %s' % (shown, HAS % ('lumen.lib.said.' + wall_))) for wall_, shown in walls], (FILTER, None))


def filter_clicks(walls):
	return [E('onclick', RUN % ('mine_filter&wall=' + wall_), condition=shown) for wall_, shown in walls]


def pill_wide(button, most):
	"""A button of a text that can be long: no wider than this."""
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
	return variable(name, *[('$LOCALIZE[%d]' % text, '%s + %s' % (shown, is_ % (wall_, sort))) for wall_, shown in walls for sort, text in (('title', 31221), ('year', 31222))],
	                ('$LOCALIZE[31220]', None))


def order_clicks(walls):
	return [E('onclick', RUN % ('mine_order&what=sort&media=' + wall_), condition=shown) for wall_, shown in walls]


# --- Folders and files ----------------------------------------------------------------------------------------------

MANAGE_ROW = 1507
MADE = HAS % 'lumen.lib.rev'  # the service has said what there is


def manage_pills(x, y, back, *more, id=1490, w=1840, free=True):
	"""What Manage has, as buttons: in the middle of the page there is room for them."""
	return control('grouplist', *box(x, y, w, 64), E('orientation', 'horizontal'), E('itemgap', 16), E('usecontrolcoords', 'true'), *more,
	               *[pill_button(n, text, cond, E('onclick', RUN % do), E('onback', back)) for n, text, cond, do in (
	                   (1492, '$LOCALIZE[31229]', None, 'mine_manage&do=add'), (1491, '$LOCALIZE[31230]', None, 'mine_manage&do=scan'),
	                   (1493, TO_IDENTIFY, HAS % UNKNOWN, 'mine_manage&do=identify'), (1494, MISSING, HAS % GAP_COUNT, 'mine_missing'),
	                   *([(1495, FREE_UP, '%s + %s' % (DL_ON, HAS % 'lumen.lib.done'), 'space')] if free else []))], id=id)


def about(x, y, title, text, *more, w=1100):
	"""A title, and what it is about under it."""
	return [label(x, y, w, 56, 'L_Search', 'FFFFFFFF', title, None, None, *more) if title else None,
	        control('textbox', *box(x, y + (68 if title else 0), w, 120), E('font', 'L_Plot'), E('textcolor', 'B3FFFFFF'), E('label', text), *more)]


# --- 1. Tabs and walls ----------------------------------------------------------------------------------------------

PLACE, BAR = 244, (40, 140)  # a tab's width; where their bar is
NO_MOVIES = HAS[1:] % MOVIE_COUNT
# id, name of the page, name, needs, how many, where Down and OK go. Movies is there without any too, when there are no shows either: it says how they get here
TABS = ((1401, 'movies', MOVIES, '[%s | %s]' % (HAS % MOVIE_COUNT, HAS[1:] % SHOW_COUNT), MOVIE_COUNT, [(1411, HAS % MOVIE_COUNT), (1492, NO_MOVIES)]),
        (1402, 'tv', SHOWS, HAS % SHOW_COUNT, SHOW_COUNT, [(1412, None)]), (1408, 'sets', COLLECTIONS, HAS % SET_COUNT, SET_COUNT, [(1413, None)]),
        (1403, 'downloads', DOWNLOADS, DL_ON, None, [(1160, None)]))
WALL_Y = 282
WALLS = (('movie', AT % 'movies'), ('tv', AT % 'tv'))  # the walls of titles, and when each shows


def wall_vars():
	return [variable('L_LibraryManage', (TO_IDENTIFY, HAS % UNKNOWN), ('$LOCALIZE[31227]', None)),
	        wall_path('L_LibraryMovies', 1411, 'movie', AT % 'movies'), wall_path('L_LibraryShows', 1412, 'tv', AT % 'tv'),
	        sets_path('L_LibrarySets', 1413, AT % 'sets'), order_label('L_LibraryOrder', WALLS), filter_label('L_LibraryFilter', WALLS),
	        variable('L_LibraryDone', ('$INFO[Window(Home).Property(lumen.dl.active_percent)]', HAS % 'lumen.dl.active_percent'), ('$INFO[Window(Home).Property(lumen.lib.done)]', None)),
	        variable('L_LibraryDoneLight', ('FF93C5FD', HAS % 'lumen.dl.active_percent'), (DIM, None)),
	        variable('L_LibraryDoneDark', ('FF1D4ED8', HAS % 'lumen.dl.active_percent'), ('99141418', None)),
	        *[variable('L_Library' + name, ('$INFO[Container(1411).ListItem.%s]' % what, AT % 'movies'), ('$INFO[Container(1413).ListItem.%s]' % what, AT % 'sets'),
	                   ('$INFO[Container(1412).ListItem.%s]' % what, None))
	          for name, what in (('Name', 'Label'), ('Facts', 'Property(facts)'))]]


def tabs():
	has = [needs for _, _, _, needs, _, _ in TABS]
	none = ['!' + h if h[0] != '!' else h[1:] for h in has]
	bar = lambda n, when: control('image', *box(*BAR, 8 + PLACE * n, 72), E('texture', 'lumen/pill.png', border='32', colordiffuse='14FFFFFF'), vis(when))
	in_tabs = 'ControlGroup(1400).HasFocus()'
	some = lambda of, n: ' | '.join('[%s]' % ' + '.join(h if k in there else no for k, (h, no) in enumerate(zip(has[:of], none[:of]))) for there in itertools.combinations(range(of), n))  # n of the first ones
	# how many tabs there are before the one that is open: at least so many
	before = [' | '.join('[%s + [%s]]' % (AT % at, ' | '.join('[%s]' % ' + '.join(has[k] for k in there) for there in itertools.combinations(range(n), least)))
	                     for n, (_, at, *_) in enumerate(TABS) if n >= least) for least in range(1, len(TABS))]
	steps = [use_if(lite, 'L_GlideStep', at=at, by='%d,0' % PLACE, time=time) for lite, time in (('!' + LITE, 180), (LITE, 1)) for at in before]
	light = lambda colour, away: image(0, 0, PLACE, 64, 'lumen/pill.png', colour, '32', None, *fade_out(away))
	out = [*[bar(n, some(len(TABS), n)) for n in range(len(TABS), 0, -1)],
	       control('group', *box(BAR[0] + 4, BAR[1] + 4, PLACE, 64), vis(TAB_ON), *steps, light('lumen_focus', '!' + in_tabs), light('FF4A4A52', in_tabs))]
	buttons = []
	for n, (id, at, name, _, count_of, down) in enumerate(TABS):
		def words(name_colour, count_colour, away):
			count = '$VAR[L_LibraryDone]' if at == 'downloads' else '$INFO[%s]' % (PROP % count_of)
			return control('grouplist', *box(0, 0, PLACE, 64), E('orientation', 'horizontal'), E('align', 'center'), E('itemgap', 12), *fade_out(away),
			               *[control('label', E('width', 'auto', max=str(most)), E('height', h), E('font', font), E('textcolor', colour), E('aligny', 'center'), E('label', text))
			                 for font, colour, text, most, h in (('L_Menu', name_colour, name, 170, 64), ('L_Meta', count_colour, count, 90, 66))])
		colours = ('$VAR[L_LibraryDoneLight]', '$VAR[L_LibraryDoneDark]') if at == 'downloads' else (DIM, '99141418')
		here = 'Control.HasFocus(%d)' % id
		left = nav('onleft', *[(TABS[m][0], has[m]) for m in range(n - 1, -1, -1)], 'noop')
		right = nav('onright', *[(TABS[m][0], has[m]) for m in range(n + 1, len(TABS))], 1404 if at != 'downloads' else 1165)
		buttons.append(control('group', E('width', PLACE), E('height', 64), vis(has[n]),
		                       control('button', *box(0, 0, PLACE, 64), E('label'), E('texturefocus'), E('texturenofocus'), vis(has[n]),
		                               E('onfocus', 'SetProperty(lumen.lib.at,%s,home)' % at), E('onup', TAB), *nav('ondown', *down), *left, *right,
		                               E('onback', 'SetFocus(%d)' % TAB), *[E('onclick', 'SetFocus(%d)' % to, condition=when) for to, when in down], id=id),
		                       words('E6FFFFFF', colours[0], here), words(DARK, colours[1], '!' + here)))
	return out + [control('grouplist', *box(BAR[0] + 4, BAR[1] + 4, len(TABS) * PLACE, 64), E('orientation', 'horizontal'), E('itemgap', 0), *buttons, id=1400)]


def library_wall():
	titled = control('grouplist', *box(40, 236, 1824, 44), E('orientation', 'horizontal'), E('itemgap', 22), vis('[%s]' % on_walls((1411, 1412, 1413), ('movie', 'tv', 'sets'))),
	                 E('include', 'L_SwapIn'),
	                 *[control('label', E('width', 'auto', max=str(most)), E('height', h), E('font', font), E('textcolor', colour), E('aligny', 'center'), E('label', text))
	                   for font, colour, text, most, h in (('L_Header', 'FFFFFFFF', '$VAR[L_LibraryName]', 800, 44), ('L_Meta', 'B3FFFFFF', '$VAR[L_LibraryFacts]', 1000, 48))])
	some = '[%s + %s] | %s' % (AT % 'movies', HAS % MOVIE_COUNT, AT % 'tv')
	left = BAR[0] + 8 + PLACE * len(TABS) + 8  # all of it is needed in Spanish: Recientes, a genre, 12 por identificar
	pills = control('grouplist', *box(left, 144, 1864 - left, 64), E('orientation', 'horizontal'), E('align', 'right'), E('itemgap', 12), vis('!' + AT % 'downloads'), moves('L_TabFades'),
	                E('onup', TAB), *nav('ondown', (1412, AT % 'tv'), (1413, AT % 'sets'), (1411, HAS % MOVIE_COUNT), 1492), *nav('onleft', (1402, AT % 'tv'), (1408, AT % 'sets'), 1401),
	                E('onright', 'noop'),
	                *[pill_wide(pill_button(id, '$VAR[%s]' % text, cond, *([moves('L_TabAppears')] if cond == some else []), *clicks, *[E('onback', 'SetFocus(%d)' % tab, condition=AT % at) for tab, at, *_ in TABS[:3]]), 300)
	                  for id, text, cond, clicks in ((1405, 'L_LibraryOrder', some, order_clicks(WALLS)), (1406, 'L_LibraryFilter', some, filter_clicks(WALLS)),
	                                                 (1407, 'L_LibraryManage', None, [E('onclick', RUN % 'mine_manage')]))], id=1404)
	of_tab = lambda id, bar, path, tab, name: wall(id, bar, path, 20, WALL_Y, 7, 262, name, E('onup', tab), E('onleft', 'noop'), E('onback', 'SetFocus(%d)' % tab))
	return include('L_LibraryWall', comes(0, control('group', moves('L_HomeBarBack'), *tabs(), pills)), comes(1, control('group', moves('L_WallTitleBack'), titled)), comes(2,
	               *[side_by_side(n, [AT % at for _, at, *_ in TABS], *inside) for n, inside in enumerate((
	                 [control('group', moves('L_WallsBack'), vis('%s + %s' % (NO_MOVIES, MADE)), E('include', 'L_SwapIn'), *about(40, 290, '$LOCALIZE[31231]', '$LOCALIZE[31232]'),
	                          manage_pills(40, 510, 'SetFocus(1401)', E('onup', 1401), E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 'noop'))),
	                  *of_tab(1411, 1418, 'L_LibraryMovies', 1401, 'movie'), *nothings(1411, WALL_Y + 20, 40, 'movie', 'true')],
	                 [*of_tab(1412, 1419, 'L_LibraryShows', 1402, 'tv'), *nothings(1412, WALL_Y + 20, 40, 'tv', 'true')],
	                 of_tab(1413, 1417, 'L_LibrarySets', 1408, 'sets'),
	                 [control('group', moves('L_WallsBack'), E('include', 'L_DownloadsBody'))]))]))


# --- 2. Rows --------------------------------------------------------------------------------------------------------

ANY = '[%s | %s]' % (HAS % MOVIE_COUNT, HAS % SHOW_COUNT)
ROWS = (  # id, what draws it, title, what it needs, its path
	(1501, 'L_LibraryJobRow', DOWNLOADING, '%s + %s' % (DL_ON, HAS % 'lumen.lib.running'), 'L_LibraryRowRunning'),
	(1502, 'L_PosterRow', NEW, ANY, 'L_LibraryRowNew'),
	(1503, 'L_PosterRow', NOT_WATCHED, HAS % 'lumen.lib.unwatched', 'L_LibraryRowUnwatched'),
	(1504, 'L_PosterRow', MOVIES, HAS % MOVIE_COUNT, 'L_LibraryRowMovies'),
	(1505, 'L_PosterRow', SHOWS, HAS % SHOW_COUNT, 'L_LibraryRowShows'),
	(1508, 'L_PosterRow', COLLECTIONS, HAS % SET_COUNT, 'L_LibraryRowSets'),
	(1506, 'L_LibraryJobRow', DOWNLOADED, '%s + %s' % (DL_ON, HAS % 'lumen.lib.done'), 'L_LibraryRowDone'),
	(MANAGE_ROW, 'L_LibraryManageRow', '$LOCALIZE[31235]', MADE, None))
AT_ONCE = 3  # the rows that load with the page; the others once the focus is on it


def shelf_vars():
	out = [titles_path(path, id, PAGE, call('mine', **query, row='1', v=REV, title=title)) for id, path, query, title in (
		(1502, 'L_LibraryRowNew', {'sort': 'added'}, 'New%20in%20Your%20Library'),
		(1503, 'L_LibraryRowUnwatched', {'sort': 'added', 'only': 'unwatched'}, 'Not%20Watched%20in%20Your%20Library'),
		(1504, 'L_LibraryRowMovies', {'media': 'movie', 'sort': 'title'}, 'Movies'), (1505, 'L_LibraryRowShows', {'media': 'tv', 'sort': 'title'}, 'TV%20Shows'))]
	out.append(sets_path('L_LibraryRowSets', 1508, 'true', row='1'))
	out += [jobs_path('L_LibraryRowRunning', 'true', 'active', row='1'), jobs_path('L_LibraryRowDone', 'true', 'done', row='1')]
	name = '$INFO[ListItem.Label]  '
	return out + [variable('L_LibraryJobCaption',
	                       (name + '[COLOR FF93C5FD]$INFO[Window(Home).Property(lumen.dl.active_short)][/COLOR]', ACTIVE + ' + ' + HAS % 'lumen.dl.active_short'),
	                       (name + '[COLOR FFF87171]$INFO[ListItem.Property(short)][/COLOR]', 'String.IsEqual(ListItem.Property(mark),failed)'),
	                       (name + '[COLOR %s]$INFO[ListItem.Property(short)][/COLOR]' % DIM, None))]


ACTIVE = 'String.IsEqual(ListItem.Property(id),Window(Home).Property(lumen.dl.active_id))'


def job_row():
	"""A row of downloads: wide cards, as an episode's; under a picture its name and how far it is. OK opens its menu."""
	def card():
		picture = lambda texture, **attrs: control('image', *box(20, 20, 400, 225), E('texture', texture, diffuse='lumen/mask_landscape.png', **attrs),
		                                           E('aspectratio', 'scale', scalediffuse='false') if attrs.get('background') else None)
		progress = lambda step, when: control('image', *box(40, 220, 360, 8), E('texture', 'lumen/prog/%s.png' % step), vis(when))
		return [picture('lumen/white.png', colordiffuse='1FFFFFFF'), picture('$INFO[ListItem.Property(thumb)]', background='true'),
		        image(350, 22, 68, 68, 'lumen/badge_check.png', None, None, 'ListItem.Property(watched)'),
		        progress('$INFO[Window(Home).Property(lumen.dl.active_step)]', ACTIVE),
		        progress('$INFO[ListItem.Property(step)]', '!%s + !String.IsEqual(ListItem.Property(mark),done) + !String.IsEqual(ListItem.Property(step),p0)' % ACTIVE),
		        control('label', *box(22, 258, 396, 34), E('font', 'L_Card'), E('textcolor', 'FFFFFFFF'), E('label', '$VAR[L_LibraryJobCaption]'))]
	badge = lambda: use('L_DlBadge')
	of = '$PARAM[id]'
	size = dict(id=of, w='400', h='225', mask='mask_landscape.png')
	return include('L_LibraryJobRow', control('group', E('height', 550), moves('L_JobsBack'),
		E('animation', 'Conditional', effect='fade', start='100', end='0', time='150', condition='$PARAM[passed]'), vis('$PARAM[shown]'),
		control('label', *box(40, -10, 1200, 40), E('font', 'L_Header'), E('textcolor', 'E6FFFFFF'), E('label', '$PARAM[title]')),
		control('list', *box(20, 40, 1900, 310), E('orientation', 'horizontal'), E('onback', '$PARAM[back]'), E('onup', '$PARAM[up]'), E('ondown', '$PARAM[down]'),
		        E('onclick', RUN % 'dl_menu&whole=1&id=$INFO[Container($PARAM[id]).ListItem.Property(id)]'), use('L_Scroll', time='300'), E('preloaditems', 2),
		        E('itemlayout', *card(), use('L_CardDim', **size), badge(), width=428, height=310),
		        E('focusedlayout', control('group', use('L_CardGlide', zoom='104', center='220,132'), use('L_CardShadow', id=of, w='480', h='305', texture='shadow_landscape.png'),
		                                   *card(), badge(), use('L_CardSettle', **size, dark='47000000')), width=428, height=310),
		        E('content', '$PARAM[path]', target='videos', sortby='playlist'), id=of)),
		params={'id': '0', 'title': '', 'path': '', 'shown': 'true', 'up': 'noop', 'down': 'noop', 'back': 'noop', 'passed': 'false'})


def manage_row():
	"""The last row: the folders, and the files to identify."""
	return include('L_LibraryManageRow', control('group', E('height', 550), moves('L_JobsBack'), vis('$PARAM[shown]'), label(40, -10, 1200, 40, 'L_Header', 'E6FFFFFF', '$PARAM[title]'),
		manage_pills(40, 60, '$PARAM[back]', E('onup', '$PARAM[up]'), E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 'noop'), id='$PARAM[id]')),
		params={'id': '0', 'title': '', 'path': '', 'shown': 'true', 'up': 'noop', 'down': 'noop', 'back': 'noop', 'passed': 'false'})


def library_shelves(top, row_height, peek):
	"""As a page of build_home.py, whose hero and rings know these rows too."""
	rows = []
	for n, (id, name, title, needs, path) in enumerate(ROWS):
		shown = needs + ('' if n < AT_ONCE else ' + [ControlGroup(1500).HasFocus() | !%s]' % ANY)
		rows.append(use(name, id=str(id), title=title, path='$VAR[%s]' % path if path else '', shown=shown, up=str(ROWS[n - 1][0] if n else TAB),
		                down=str(ROWS[n + 1][0]) if n + 1 < len(ROWS) else 'noop', back='SetFocus(%d)' % TAB, passed=on([r[0] for r in ROWS[n + 1:]]) or 'false', **({'home': 'true'} if name == 'L_PosterRow' else {})))
	return include('L_LibraryShelves', comes(2, control('grouplist', *box(0, top, 1920, row_height + peek), E('itemgap', -peek), use('L_Scroll', time='250'), E('orientation', 'vertical'), *rows, id=1500)),
	               comes(1, control('group', vis('%s + !%s + String.IsEmpty(%s) + String.IsEmpty(%s)' % (MADE, ANY, PROP % 'lumen.lib.running', PROP % 'lumen.lib.done')), *about(40, 230, '$LOCALIZE[31231]', '$LOCALIZE[31232]'))),
	               comes(1, control('group', vis('%s + ControlGroup(%d).HasFocus()' % (ANY, MANAGE_ROW)), E('include', 'L_SwapIn'), *about(40, 230, LIBRARY, '$LOCALIZE[31236]'))))


# --- 3. A list of sections ------------------------------------------------------------------------------------------

IN = 'String.IsEqual(Container(1440).ListItem.Property(key),%s)'
SECTIONS = (  # key, name, icon, needs, how many (a property), what is beside it
	('movies', MOVIES, 'film', HAS % MOVIE_COUNT, MOVIE_COUNT, 1451), ('tv', SHOWS, 'tv', HAS % SHOW_COUNT, SHOW_COUNT, 1452),
	('unwatched', NOT_WATCHED, 'clock', ANY, 'lumen.lib.unwatched', 1453), ('sets', COLLECTIONS, 'stack', HAS % SET_COUNT, SET_COUNT, 1456),
	('downloading', DOWNLOADING, 'arrow_down', '%s + %s' % (DL_ON, HAS % 'lumen.lib.running'), 'lumen.lib.running', 1454), ('downloaded', DOWNLOADED, 'download', DL_ON, 'lumen.lib.done', 1455),
	('manage', '$LOCALIZE[31227]', 'folder', MADE, UNKNOWN, 1490))
SIDE_W, SIDE_H, SIDE_ROW = 372, 80, 88
OVER = 156  # the line over what is beside the list


SECTION_WALLS = (('movie', IN % 'movies'), ('tv', IN % 'tv'), ('both', IN % 'unwatched'))
FILTERED = '[%s]' % ' | '.join('[%s + %s]' % (when, HAS % ('lumen.lib.said.' + wall_)) for wall_, when in SECTION_WALLS)  # that button is wider then
LINE = (500, 440, '!' + FILTERED), (380, 368, FILTERED)  # how wide the title's name and its facts can be, over the wall


def column_vars():
	return [wall_path('L_LibraryListMovies', 1451, 'movie', IN % 'movies'), wall_path('L_LibraryListShows', 1452, 'tv', IN % 'tv'),
	        wall_path('L_LibraryListUnwatched', 1453, 'both', IN % 'unwatched', only='unwatched'), sets_path('L_LibraryListSets', 1456, IN % 'sets'),
	        jobs_path('L_LibraryListRunning', IN % 'downloading', 'active'), jobs_path('L_LibraryListDone', IN % 'downloaded', 'done'),
	        order_label('L_LibraryListOrder', SECTION_WALLS), filter_label('L_LibraryListFilter', SECTION_WALLS),
	        *[variable('L_LibraryList' + name, *[('$INFO[Container(%d).ListItem.%s]' % (id, what), IN % key) for key, *_, id in SECTIONS[:4]]) for name, what in (('Name', 'Label'), ('Facts', 'Property(brief)'))]]


def library_columns():
	of = 'Control.HasFocus(1440)'

	def row(lit):
		text, dim, live = (DARK, 'B3141418', 'FF1D4ED8') if lit else ('E6FFFFFF', DIM, 'FF93C5FD')
		return [image(28, 24, 32, 32, '$INFO[ListItem.Property(icon)]', text),
		        label(78, 0, 210, SIDE_H, 'L_MenuFocus' if lit else 'L_Menu', text, '$INFO[ListItem.Label]'),
		        label(224, 0, 120, SIDE_H, 'L_Meta', dim, '$INFO[ListItem.Property(count)]', None, 'right', vis('!ListItem.Property(live)')),
		        label(224, 0, 120, SIDE_H, 'L_Meta', live, '$INFO[ListItem.Property(live)]', None, 'right')]
	items = [E('item', E('label', name), E('onclick', 'SetFocus(%d)' % beside), E('property', key, name='key'), E('property', 'lumen/lib_%s.png' % icon, name='icon'),
	           E('property', '$INFO[%s]' % (PROP % count), name='count'), E('property', '$INFO[Window(Home).Property(lumen.dl.active_percent)]', name='live') if key == 'downloading' else None,
	           vis(needs), id=n) for n, (key, name, icon, needs, count, beside) in enumerate(SECTIONS, 1)]
	side = control('list', *box(40, 236, SIDE_W, SIDE_ROW * len(SECTIONS)), E('orientation', 'vertical'), E('onup', TAB), E('ondown', 'noop'), E('onleft', 'noop'),
	               *[E('onright', beside, condition=IN % key) for key, *_, beside in SECTIONS], E('onback', 'SetFocus(%d)' % TAB), use('L_Scroll', time='200'),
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
	walls = [(1451, 1461, 'L_LibraryListMovies', 'movies', 'movie'), (1452, 1462, 'L_LibraryListShows', 'tv', 'tv'), (1453, 1463, 'L_LibraryListUnwatched', 'unwatched', 'both'),
	         (1456, 1466, 'L_LibraryListSets', 'sets', 'sets')]
	keys = [IN % key for key, *_ in SECTIONS]
	in_wall, a_wall = on_walls([w[0] for w in walls], [w[4] for w in walls]), '[%s]' % ' | '.join(IN % w[3] for w in walls[:3])
	titled = [*[control('grouplist', *box(472, OVER, name + 22 + facts, 40), E('orientation', 'horizontal'), E('itemgap', 22), vis('[%s] + %s' % (in_wall, when)),
	                    *[control('label', E('width', 'auto', max=str(most)), E('height', h), E('font', font), E('textcolor', colour), E('aligny', 'center'), E('label', text))
	                      for font, colour, text, most, h in (('L_Header', 'FFFFFFFF', '$VAR[L_LibraryListName]', name, 40), ('L_Meta', 'B3FFFFFF', '$VAR[L_LibraryListFacts]', facts, 44))])
	            for name, facts, when in LINE],
	          control('group', vis('![%s]' % in_wall), *[one_below_other(n, keys, label(472, OVER, 1100, 40, 'L_Header', 'E6FFFFFF', name)) for n, (_, name, *_) in enumerate(SECTIONS)])]
	order = control('grouplist', *box(1032, 144, 832, 64), E('orientation', 'horizontal'), E('align', 'right'), E('itemgap', 16), vis(a_wall), moves('L_TabFades'), E('onup', TAB),
	                *[E('ondown', id, condition=IN % key) for id, _, _, key, _ in walls[:3]], E('onleft', 1440), E('onright', 'noop'),
	                pill_button(1405, '$VAR[L_LibraryListOrder]', a_wall, *order_clicks(SECTION_WALLS), E('onback', 1440)),
	                pill_wide(pill_button(1406, '$VAR[L_LibraryListFilter]', a_wall, *filter_clicks(SECTION_WALLS), E('onback', 1440)), 340), id=1404)
	jobs = [(1454, 1464, 'L_LibraryListRunning', 'downloading'), (1455, 1465, 'L_LibraryListDone', 'downloaded')]
	paused = '%s + %s' % (IN % 'downloading', QUEUE)
	pause = control('grouplist', *box(1032, 144, 800, 64), E('orientation', 'horizontal'), E('align', 'right'), vis(IN % 'downloading'), moves('L_TabFades'), E('onup', TAB), E('ondown', 1454), E('onleft', 1440),
	                E('onright', 'noop'), pill_button(1163, '$VAR[L_DlPauseLabel]', paused, E('onclick', RUN % 'dl_pause'), E('onback', 1440)), id=1165)
	space = control('grouplist', *box(1032, 144, 800, 64), E('orientation', 'horizontal'), E('align', 'right'), vis(IN % 'downloaded'), moves('L_TabFades'), E('onup', TAB), E('ondown', 1455), E('onleft', 1440),
	                E('onright', 'noop'), pill_button(1164, FREE_UP, '%s + %s' % (IN % 'downloaded', HAS % 'lumen.lib.done'), E('onclick', RUN % 'space'), E('onback', 1440)), id=1166)
	top = comes(0, control('group', moves('L_HomeBarBack'), label(64, 150, 380, 48, 'L_Search', 'FFFFFFFF', LIBRARY), order, pause, space), control('group', moves('L_WallTitleBack'), *titled))
	side = comes(1, control('group', moves('L_WallSideBack'), side, disk))
	beside = {}
	for id, bar_id, path, key, name in walls:
		beside[key] = wall(id, bar_id, path, 452, 216, 5, 278, name, E('onup', 1405 if name != 'sets' else TAB), E('onleft', 1440), E('onback', 1440)) + (
			nothings(id, 236, 472, name, 'true') if name != 'sets' else [])
	for id, bar_id, path, key in jobs:
		item = lambda: use('L_DlPageItem', text='status', wide='1130')
		light = dict(w=1376, h=120, texture='lumen/panel.png', colour='26FFFFFF', border='32')
		beside[key] = [use('L_ScrollBar', id=str(bar_id), of=str(id), left='1890', top='236', height='794'),
		        row_light(id, 456, 230, 1376, 120, ('Position', '0,128'), shown='Control.HasFocus(%d) + Integer.IsGreater(Container(%d).NumAllItems,0)' % (id, id), look=('lumen/panel.png', '26FFFFFF', '32')),
		        control('list', *box(452, 226, 1400, 854), E('orientation', 'vertical'), *nav('onup', (1165, QUEUE) if key == 'downloading' else (1166, HAS % 'lumen.lib.done'), TAB),
		                E('ondown', 'noop'), E('onleft', 1440), E('onright', 'noop'), E('onback', 1440), E('pagecontrol', bar_id),
		                E('onclick', RUN % ('dl_menu&whole=1&id=$INFO[Container(%d).ListItem.Property(id)]' % id)), use('L_Scroll', time='250'),
		                E('itemlayout', item(), width=1400, height=128), E('focusedlayout', use_if(LITE, 'L_RowLit', left=4, top=4, on='Control.HasFocus(%d)' % id, **light), item(), width=1400, height=128),
		                E('content', '$VAR[%s]' % path, sortby='playlist'), id=id)]
	beside['downloaded'].append(nothing(1455, 236, 472, '$LOCALIZE[31822]', 'true'))
	beside['manage'] = [*[e for text, when in (('$LOCALIZE[31236]', ANY), ('$LOCALIZE[31232]', '!' + ANY)) for e in about(472, 236, None, text, vis(when))],
	                    manage_pills(472, 370, 1440, E('onup', TAB), E('ondown', 'noop'), E('onleft', 1440), E('onright', 'noop'), w=1400, free=False)]  # Free up space is over Downloaded there
	out = [one_below_other(n, keys, *beside[key]) for n, (key, *_) in enumerate(SECTIONS)]
	return include('L_LibraryColumns', top, side, comes(2, *out))


def numbers(text):
	"""The ids that a piece of XML gives its controls."""
	return {int(n) for n in re.findall(r'<control [^>]*id="(\d+)"|<param name="id" value="(\d+)"', text) for n in n if n}


def clashes():
	"""Ids that Home has already, among those of the three looks and their letters. Not the downloads' own: the look that has L_DownloadsBody has no others."""
	folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skin.lumen', 'xml')
	files = {name: open(os.path.join(folder, name)).read() for name in ('Home.xml', 'Includes_Lumen.xml', 'Includes_LumenSlots.xml', 'Includes_LumenLibraryTab.xml')}
	own = numbers(files.pop('Includes_LumenLibraryTab.xml')) | {base + n for wall, base in LETTERS.items() for n in range(SLOTS + 1)}
	return sorted((id, name) for name, text in files.items() for id in own & numbers(text) if not 1160 <= id < 1170)


def main():
	from build_home import PEEK, ROW_HEIGHT, ROWS_TOP
	write('Includes_LumenLibraryTab.xml', E('includes', Comment('The full-list page'), *list_tools(), Comment('1. Tabs and walls'), poster(), *wall_vars(), library_wall(), Comment('2. Rows'), *shelf_vars(), job_row(), manage_row(),
	                                        library_shelves(ROWS_TOP, ROW_HEIGHT, PEEK), Comment('3. A list of sections'), *column_vars(), library_columns()),
	      "Home's Library tab, in its three looks")


if __name__ == '__main__':
	main()
	if clashes():
		raise SystemExit('ids that Home has twice: %s' % clashes())
	print('ok')
