"""Generates skin.lumen/xml/Includes_LumenLibraryTab.xml: the body of Home's Library tab (the drive), which shows what you have, Kodi's
library and Lumen's downloads together. Run: python3 tools/build_library_tab.py

It has three looks, one of which Lumen settings > Home > Library > Library view chooses (skin string lumen_library_view). Home reads that when it
loads (build_home.py; changing it reloads the skin), so only the chosen one is there:
  wall      L_LibraryWall      tabs, and under them a wall of posters of the movies, one of the shows, or the downloads (L_DownloadsBody)
  shelves   L_LibraryShelves   rows as Home's other pages have, under the focused title's picture and plot
  columns   L_LibraryColumns   a list of sections on the left and the chosen one beside it
Each has a Manage button, or its choices as buttons: look for new files, add a folder, and what Kodi couldn't identify (lumen/identify.py). With
nothing in Kodi's library that is what the tab is for, so it is always there but when its setting says no.
Cards and counts come from the add-on: plugin.video.lumen lumen/mine.py says how; what the downloads say while they run, from
lumen/downloads.py publish_page.

Ids: 1400 the tabs (1401 movies, 1402 shows, 1403 downloads), 1404 the pills beside them (1405 the order, 1406 only what wasn't watched, 1407 Manage), 1411 and
1412 the walls, 1418 and 1419 their scroll bars; 1440 the list of sections, 1449 the disk, 1451 to 1455 what is beside it, 1461 to 1465 their scroll
bars; 1500 the page of rows, 1501 to 1507 the rows; 1490 to 1493 what Manage has, as buttons. The downloads' own: 1160 to 1169 (Includes_Lumen.xml).
"""
import os

from build_dialogs import E, LITE, Comment, box, control, image, include, label, nav, pill, pill_button, row_light, use, use_if, vis, write

VIEW = 'String.IsEqual(Skin.String(lumen_library_view),%s)'
SHELVES, COLUMNS = VIEW % 'shelves', VIEW % 'columns'
WALL = '!%s + !%s' % (SHELVES, COLUMNS)
VIEWS = ((WALL, 'L_LibraryWall'), (SHELVES, 'L_LibraryShelves'), (COLUMNS, 'L_LibraryColumns'))
AT = 'String.IsEqual(Window(Home).Property(lumen.lib.at),%s)'
# where Down goes from Home's top bar: (id, when)
INTO = (*[(id, '%s + %s' % (WALL, AT % at)) for id, at in ((1401, 'movies'), (1402, 'tv'), (1403, 'downloads'))], (1500, SHELVES), (1440, COLUMNS))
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
DOWNLOADING, DOWNLOADED = '$LOCALIZE[31804]', '$LOCALIZE[31803]'
DARK, DIM = 'FF141418', '99FFFFFF'
RUN = '$VAR[L_Run]action=%s)'
MOVIE_COUNT, SHOW_COUNT = 'lumen.lib.movies', 'lumen.lib.shows'
UNKNOWN = 'lumen.lib.unknown'
TO_IDENTIFY = '$INFO[%s] $LOCALIZE[31228]' % (PROP % UNKNOWN)


def variable(name, *values):
	"""values: (text, condition or None)."""
	return E('variable', *[E('value', text, condition=when) if text else E('value', condition=when) for text, when in values], name=name)


def fade_out(condition, time=220):
	"""As the top bar's labels: a control that is always there, seen or not. In Lite at once."""
	return [E('animation', 'Conditional', effect='fade', start='100', end='0', time=str(t), tween='cubic', easing='out', condition='[%s] + %s' % (condition, on))
	        for t, on in ((time, '!' + LITE), (1, LITE))]


def on(items):
	return ' | '.join(('ControlGroup(%d).HasFocus()' if i == MANAGE_ROW else 'Control.HasFocus(%d)') % i for i in items)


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


def wall_path(name, id, wall, wanted, only=None):
	media = {} if wall == 'both' else {'media': wall}
	return titles_path(name, id, '%s + %s' % (PAGE, wanted), call(
		'mine', **media, sort='$INFO[Skin.String(lumen_library_sort_%s)]' % wall, only=only or '$INFO[Window(Home).Property(lumen.lib.only.%s)]' % wall, v=REV), wall)


def jobs_path(name, wanted, which, **more):
	return variable(name, (call('mine_jobs', which=which, **more, p=JOBS_REV), '%s + %s + %s' % (PAGE, HAS % 'lumen.dl.page_rev', wanted)))


# --- A wall of posters ----------------------------------------------------------------------------------------------

def poster(id):
	"""A card of a wall: its poster, and in its corners where it comes from (L_DlIcon) and that it was watched."""
	picture = lambda texture, **attrs: control('image', *box(20, 20, 220, 330), E('texture', texture, diffuse='lumen/mask_poster.png', **attrs),
	                                           E('aspectratio', 'scale', scalediffuse='false') if attrs.get('background') else None)
	return [picture('lumen/white.png', colordiffuse='1FFFFFFF'), picture('$INFO[ListItem.Property(poster)]', background='true'),
	        control('group', vis('ListItem.Property(extra)'),
	                image(28, 28, 30, 30, '$VAR[L_DlIcon]', None, None, 'ListItem.Property(mark)'),
	                image(202, 28, 30, 30, 'lumen/badge_check.png', None, None, 'ListItem.Property(watched)'))]


def wall(id, bar, path, x, y, across, pitch, shown, *moves):
	"""Posters, `across` in a row, as high as the screen goes: two rows and the top of the third. The ring over them, the bar beside them."""
	height = 1080 - y
	return [control('panel', *box(x, y, pitch * across + 4, height), vis(shown), E('include', 'L_SwapIn'), E('orientation', 'vertical'), *moves, E('ondown', 'noop'),
	                E('pagecontrol', bar), use('L_RowClick', id=str(id)), use('L_Scroll', time='240'), E('preloaditems', 1),
	                E('itemlayout', *poster(id), width=pitch, height=372),
	                E('focusedlayout', control('group', use('L_CardGlide', zoom='105', center='130,100'),
	                                           use('L_CardShadow', id=str(id), w='300', h='410', texture='shadow_poster.png'), *poster(id)), width=pitch, height=372),
	                E('content', '$VAR[%s]' % path, target='videos', sortby='playlist'), id=id),
	        use('L_GlideRing', wall='true', of=str(id), left=str(x), top=str(y), pitch=str(pitch), drop='372', w='240', h='350', texture='ring_poster.png', zoom='105',
	            center='130,100', shown='Control.HasFocus(%d) + Integer.IsGreater(Container(%d).NumAllItems,0)' % (id, id)),
	        use('L_ScrollBar', id=str(bar), of=str(id), left='1890', top=str(y + 20), height=str(height - 50))]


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


def order_clicks(what, walls):
	return [E('onclick', RUN % ('mine_order&what=%s&media=%s' % (what, wall_)), condition=shown) for wall_, shown in walls]


# --- Folders and files ----------------------------------------------------------------------------------------------

MANAGE_ROW = 1507
MADE = HAS % 'lumen.lib.rev'  # the service has said what there is


def manage_pills(x, y, back, *more, id=1490):
	"""What Manage has, as buttons: in the middle of the page there is room for them."""
	return control('grouplist', *box(x, y, 1400, 64), E('orientation', 'horizontal'), E('itemgap', 16), E('usecontrolcoords', 'true'), *more,
	               *[pill_button(n, text, cond, E('onclick', RUN % ('mine_manage' + do)), E('onback', back)) for n, text, cond, do in (
	                   (1492, '$LOCALIZE[31229]', None, '&do=add'), (1491, '$LOCALIZE[31230]', None, '&do=scan'), (1493, TO_IDENTIFY, HAS % UNKNOWN, '&do=identify'))], id=id)


def about(x, y, title, text, *more, w=1100):
	"""A title, and what it is about under it."""
	return [label(x, y, w, 56, 'L_Search', 'FFFFFFFF', title, None, None, *more) if title else None,
	        control('textbox', *box(x, y + (68 if title else 0), w, 120), E('font', 'L_Plot'), E('textcolor', 'B3FFFFFF'), E('label', text), *more)]


# --- 1. Tabs and walls ----------------------------------------------------------------------------------------------

PLACE, BAR = 274, (40, 140)  # a tab's width; where their bar is
NO_MOVIES = HAS[1:] % MOVIE_COUNT
# id, name of the page, name, needs, how many, where Down and OK go. Movies is there without any too, when there are no shows either: it says how they get here
TABS = ((1401, 'movies', MOVIES, '[%s | %s]' % (HAS % MOVIE_COUNT, HAS[1:] % SHOW_COUNT), MOVIE_COUNT, [(1411, HAS % MOVIE_COUNT), (1492, NO_MOVIES)]),
        (1402, 'tv', SHOWS, HAS % SHOW_COUNT, SHOW_COUNT, [(1412, None)]), (1403, 'downloads', DOWNLOADS, DL_ON, None, [(1160, None)]))
WALL_Y = 282


def wall_vars():
	walls = [('movie', AT % 'movies'), ('tv', AT % 'tv')]
	return [variable('L_LibraryManage', (TO_IDENTIFY, HAS % UNKNOWN), ('$LOCALIZE[31227]', None)),
	        wall_path('L_LibraryMovies', 1411, 'movie', AT % 'movies'), wall_path('L_LibraryShows', 1412, 'tv', AT % 'tv'), order_label('L_LibraryOrder', walls),
	        variable('L_LibraryOnly', *[('✓  ' + NOT_WATCHED, '%s + %s' % (at, HAS % ('lumen.lib.only.' + w))) for w, at in walls], (NOT_WATCHED, None)),
	        variable('L_LibraryDone', ('$INFO[Window(Home).Property(lumen.dl.active_percent)]', HAS % 'lumen.dl.active_percent'), ('$INFO[Window(Home).Property(lumen.lib.done)]', None)),
	        variable('L_LibraryDoneLight', ('FF93C5FD', HAS % 'lumen.dl.active_percent'), (DIM, None)),
	        variable('L_LibraryDoneDark', ('FF1D4ED8', HAS % 'lumen.dl.active_percent'), ('99141418', None)),
	        *[variable('L_Library' + name, ('$INFO[Container(1411).ListItem.%s]' % what, AT % 'movies'), ('$INFO[Container(1412).ListItem.%s]' % what, None))
	          for name, what in (('Name', 'Label'), ('Facts', 'Property(facts)'))]]


def tabs():
	has = [needs for _, _, _, needs, _, _ in TABS]
	none = ['!' + h if h[0] != '!' else h[1:] for h in has]
	bar = lambda n, when: control('image', *box(*BAR, 8 + PLACE * n, 72), E('texture', 'lumen/pill.png', border='32', colordiffuse='14FFFFFF'), vis(when))
	in_tabs = 'ControlGroup(1400).HasFocus()'
	# how many tabs there are before the one that is open
	first = '[%s + %s] | [%s + [%s | %s]]' % (AT % 'tv', has[0], AT % 'downloads', has[0], has[1])
	second = '%s + %s + %s' % (AT % 'downloads', has[0], has[1])
	steps = [use_if(lite, 'L_GlideStep', at=at, by='%d,0' % PLACE, time=time) for lite, time in (('!' + LITE, 180), (LITE, 1)) for at in (first, second)]
	light = lambda colour, away: image(0, 0, PLACE, 64, 'lumen/pill.png', colour, '32', None, *fade_out(away))
	out = [bar(3, ' + '.join(has)), bar(2, ' | '.join('[%s + %s + %s]' % (has[i], has[j], none[k]) for i, j, k in ((0, 1, 2), (0, 2, 1), (1, 2, 0)))),
	       bar(1, ' | '.join('[%s + %s + %s]' % (has[i], none[j], none[k]) for i, j, k in ((0, 1, 2), (1, 0, 2), (2, 0, 1)))),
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
		right = nav('onright', *[(TABS[m][0], has[m]) for m in range(n + 1, 3)], 1404 if at != 'downloads' else 1165)
		buttons.append(control('group', E('width', PLACE), E('height', 64), vis(has[n]),
		                       control('button', *box(0, 0, PLACE, 64), E('label'), E('texturefocus'), E('texturenofocus'), vis(has[n]),
		                               E('onfocus', 'SetProperty(lumen.lib.at,%s,home)' % at), E('onup', TAB), *nav('ondown', *down), *left, *right,
		                               E('onback', 'SetFocus(%d)' % TAB), *[E('onclick', 'SetFocus(%d)' % to, condition=when) for to, when in down], id=id),
		                       words('E6FFFFFF', colours[0], here), words(DARK, colours[1], '!' + here)))
	return out + [control('grouplist', *box(BAR[0] + 4, BAR[1] + 4, 3 * PLACE, 64), E('orientation', 'horizontal'), E('itemgap', 0), *buttons, id=1400)]


def library_wall():
	walls = [('movie', AT % 'movies'), ('tv', AT % 'tv')]
	in_wall = on((1411, 1412))
	titled = control('grouplist', *box(40, 236, 1824, 44), E('orientation', 'horizontal'), E('itemgap', 22), vis('[%s]' % in_wall), E('include', 'L_SwapIn'),
	                 *[control('label', E('width', 'auto', max=str(most)), E('height', h), E('font', font), E('textcolor', colour), E('aligny', 'center'), E('label', text))
	                   for font, colour, text, most, h in (('L_Header', 'FFFFFFFF', '$VAR[L_LibraryName]', 1000, 44), ('L_Meta', 'B3FFFFFF', '$VAR[L_LibraryFacts]', 800, 48))])
	some = '[%s + %s] | %s' % (AT % 'movies', HAS % MOVIE_COUNT, AT % 'tv')
	pills = control('grouplist', *box(944, 144, 920, 64), E('orientation', 'horizontal'), E('align', 'right'), E('itemgap', 16), vis('!' + AT % 'downloads'),
	                E('onup', TAB), *nav('ondown', (1412, AT % 'tv'), (1411, HAS % MOVIE_COUNT), 1492), *nav('onleft', (1402, AT % 'tv'), 1401), E('onright', 'noop'),
	                *[pill_button(id, '$VAR[%s]' % text, cond, *clicks, *[E('onback', 'SetFocus(%d)' % tab, condition=at) for tab, at in ((1401, AT % 'movies'), (1402, AT % 'tv'))])
	                  for id, text, cond, clicks in ((1405, 'L_LibraryOrder', some, order_clicks('sort', walls)), (1406, 'L_LibraryOnly', some, order_clicks('only', walls)),
	                                                 (1407, 'L_LibraryManage', '!' + AT % 'downloads', [E('onclick', RUN % 'mine_manage')]))], id=1404)
	return include('L_LibraryWall', *tabs(), pills, titled,
	               control('group', vis('%s + %s + %s' % (AT % 'movies', NO_MOVIES, MADE)), E('include', 'L_SwapIn'), *about(40, 290, '$LOCALIZE[31231]', '$LOCALIZE[31232]'),
	                       manage_pills(40, 510, 'SetFocus(1401)', E('onup', 1401), E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 'noop'))),
	               *[e for id, bar, path, tab, at in ((1411, 1418, 'L_LibraryMovies', 1401, 'movies'), (1412, 1419, 'L_LibraryShows', 1402, 'tv'))
	                 for e in wall(id, bar, path, 20, WALL_Y, 7, 262, AT % at, E('onup', tab), E('onleft', 'noop'), E('onright', 'noop'), E('onback', 'SetFocus(%d)' % tab))],
	               *[nothing(id, WALL_Y + 20, 40, '$LOCALIZE[31225]', '%s + %s' % (at, HAS % ('lumen.lib.only.' + w))) for id, (w, at) in zip((1411, 1412), walls)],
	               control('group', vis(AT % 'downloads'), E('include', 'L_SwapIn'), E('include', 'L_DownloadsBody')))


# --- 2. Rows --------------------------------------------------------------------------------------------------------

ANY = '[%s | %s]' % (HAS % MOVIE_COUNT, HAS % SHOW_COUNT)
ROWS = (  # id, what draws it, title, what it needs, its path
	(1501, 'L_LibraryJobRow', DOWNLOADING, '%s + %s' % (DL_ON, HAS % 'lumen.lib.running'), 'L_LibraryRowRunning'),
	(1502, 'L_PosterRow', NEW, ANY, 'L_LibraryRowNew'),
	(1503, 'L_PosterRow', NOT_WATCHED, HAS % 'lumen.lib.unwatched', 'L_LibraryRowUnwatched'),
	(1504, 'L_PosterRow', MOVIES, HAS % MOVIE_COUNT, 'L_LibraryRowMovies'),
	(1505, 'L_PosterRow', SHOWS, HAS % SHOW_COUNT, 'L_LibraryRowShows'),
	(1506, 'L_LibraryJobRow', DOWNLOADED, '%s + %s' % (DL_ON, HAS % 'lumen.lib.done'), 'L_LibraryRowDone'),
	(MANAGE_ROW, 'L_LibraryManageRow', '$LOCALIZE[31235]', MADE, None))
AT_ONCE = 3  # the rows that load with the page; the others once the focus is on it


def shelf_vars():
	out = [titles_path(path, id, PAGE, call('mine', **query, row='1', v=REV, title=title)) for id, path, query, title in (
		(1502, 'L_LibraryRowNew', {'sort': 'added'}, 'New%20in%20Your%20Library'),
		(1503, 'L_LibraryRowUnwatched', {'sort': 'added', 'only': 'unwatched'}, 'Not%20Watched%20in%20Your%20Library'),
		(1504, 'L_LibraryRowMovies', {'media': 'movie', 'sort': 'title'}, 'Movies'), (1505, 'L_LibraryRowShows', {'media': 'tv', 'sort': 'title'}, 'TV%20Shows'))]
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
		        image(382, 28, 30, 30, 'lumen/badge_check.png', None, None, 'ListItem.Property(watched)'),
		        progress('$INFO[Window(Home).Property(lumen.dl.active_step)]', ACTIVE),
		        progress('$INFO[ListItem.Property(step)]', '!%s + !String.IsEqual(ListItem.Property(mark),done) + !String.IsEqual(ListItem.Property(step),p0)' % ACTIVE),
		        control('label', *box(22, 258, 396, 34), E('font', 'L_Card'), E('textcolor', 'FFFFFFFF'), E('label', '$VAR[L_LibraryJobCaption]'))]
	badge = lambda: use('L_DlBadge', left='28', top='28', es_left='62')
	of = '$PARAM[id]'
	size = dict(id=of, w='400', h='225', mask='mask_landscape.png')
	return include('L_LibraryJobRow', control('group', E('height', 550),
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
	return include('L_LibraryManageRow', control('group', E('height', 550), vis('$PARAM[shown]'), label(40, -10, 1200, 40, 'L_Header', 'E6FFFFFF', '$PARAM[title]'),
		manage_pills(40, 60, '$PARAM[back]', E('onup', '$PARAM[up]'), E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 'noop'), id='$PARAM[id]')),
		params={'id': '0', 'title': '', 'path': '', 'shown': 'true', 'up': 'noop', 'down': 'noop', 'back': 'noop', 'passed': 'false'})


def library_shelves(top, row_height, peek):
	"""As a page of build_home.py, whose hero and rings know these rows too."""
	rows = []
	for n, (id, name, title, needs, path) in enumerate(ROWS):
		shown = needs + ('' if n < AT_ONCE else ' + [ControlGroup(1500).HasFocus() | !%s]' % ANY)
		rows.append(use(name, id=str(id), title=title, path='$VAR[%s]' % path if path else '', shown=shown, up=str(ROWS[n - 1][0] if n else TAB),
		                down=str(ROWS[n + 1][0]) if n + 1 < len(ROWS) else 'noop', back='SetFocus(%d)' % TAB, passed=on([r[0] for r in ROWS[n + 1:]]) or 'false'))
	return include('L_LibraryShelves', control('grouplist', *box(0, top, 1920, row_height + peek), E('itemgap', -peek), use('L_Scroll', time='250'), E('orientation', 'vertical'), *rows, id=1500),
	               control('group', vis('%s + !%s + String.IsEmpty(%s) + String.IsEmpty(%s)' % (MADE, ANY, PROP % 'lumen.lib.running', PROP % 'lumen.lib.done')), *about(40, 230, '$LOCALIZE[31231]', '$LOCALIZE[31232]')),
	               control('group', vis('%s + ControlGroup(%d).HasFocus()' % (ANY, MANAGE_ROW)), E('include', 'L_SwapIn'), *about(40, 230, LIBRARY, '$LOCALIZE[31236]')))


# --- 3. A list of sections ------------------------------------------------------------------------------------------

IN = 'String.IsEqual(Container(1440).ListItem.Property(key),%s)'
SECTIONS = (  # key, name, icon, needs, how many (a property), what is beside it
	('movies', MOVIES, 'film', HAS % MOVIE_COUNT, MOVIE_COUNT, 1451), ('tv', SHOWS, 'tv', HAS % SHOW_COUNT, SHOW_COUNT, 1452),
	('unwatched', NOT_WATCHED, 'clock', ANY, 'lumen.lib.unwatched', 1453),
	('downloading', DOWNLOADING, 'arrow_down', '%s + %s' % (DL_ON, HAS % 'lumen.lib.running'), 'lumen.lib.running', 1454), ('downloaded', DOWNLOADED, 'download', DL_ON, 'lumen.lib.done', 1455),
	('manage', '$LOCALIZE[31227]', 'folder', MADE, UNKNOWN, 1490))
SIDE_W, SIDE_H, SIDE_ROW = 372, 80, 88
OVER = 156  # the line over what is beside the list


def column_vars():
	walls = [('movie', IN % 'movies'), ('tv', IN % 'tv'), ('both', IN % 'unwatched')]
	return [wall_path('L_LibraryListMovies', 1451, 'movie', IN % 'movies', 'all'), wall_path('L_LibraryListShows', 1452, 'tv', IN % 'tv', 'all'),
	        wall_path('L_LibraryListUnwatched', 1453, 'both', IN % 'unwatched', 'unwatched'),
	        jobs_path('L_LibraryListRunning', IN % 'downloading', 'active'), jobs_path('L_LibraryListDone', IN % 'downloaded', 'done'),
	        order_label('L_LibraryListOrder', walls),
	        *[variable('L_LibraryList' + name, *[('$INFO[Container(%d).ListItem.%s]' % (id, what), IN % key) for key, *_, id in SECTIONS[:3]]) for name, what in (('Name', 'Label'), ('Facts', 'Property(brief)'))]]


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
	walls = [(1451, 1461, 'L_LibraryListMovies', 'movies'), (1452, 1462, 'L_LibraryListShows', 'tv'), (1453, 1463, 'L_LibraryListUnwatched', 'unwatched')]
	in_wall, a_wall = on([w[0] for w in walls]), '[%s]' % ' | '.join(IN % w[3] for w in walls)
	titled = [control('grouplist', *box(472, OVER, 1100, 40), E('orientation', 'horizontal'), E('itemgap', 22), vis('[%s]' % in_wall),
	                  *[control('label', E('width', 'auto', max=str(most)), E('height', h), E('font', font), E('textcolor', colour), E('aligny', 'center'), E('label', text))
	                    for font, colour, text, most, h in (('L_Header', 'FFFFFFFF', '$VAR[L_LibraryListName]', 720, 40), ('L_Meta', 'B3FFFFFF', '$VAR[L_LibraryListFacts]', 358, 44))]),
	          label(472, OVER, 1100, 40, 'L_Header', 'E6FFFFFF', '$INFO[Container(1440).ListItem.Label]', None, None, vis('![%s]' % in_wall))]
	order = control('grouplist', *box(1032, 144, 800, 64), E('orientation', 'horizontal'), E('align', 'right'), vis(a_wall), E('onup', TAB),
	                *[E('ondown', id, condition=IN % key) for id, _, _, key in walls], E('onleft', 1440), E('onright', 'noop'),
	                pill_button(1405, '$VAR[L_LibraryListOrder]', a_wall, *order_clicks('sort', [('movie', IN % 'movies'), ('tv', IN % 'tv'), ('both', IN % 'unwatched')]), E('onback', 1440)), id=1404)
	jobs = [(1454, 1464, 'L_LibraryListRunning', 'downloading'), (1455, 1465, 'L_LibraryListDone', 'downloaded')]
	paused = '%s + %s' % (IN % 'downloading', QUEUE)
	pause = control('grouplist', *box(1032, 144, 800, 64), E('orientation', 'horizontal'), E('align', 'right'), vis(IN % 'downloading'), E('onup', TAB), E('ondown', 1454), E('onleft', 1440),
	                E('onright', 'noop'), pill_button(1163, '$VAR[L_DlPauseLabel]', paused, E('onclick', RUN % 'dl_pause'), E('onback', 1440)), id=1165)
	out = [label(64, 150, 380, 48, 'L_Search', 'FFFFFFFF', LIBRARY), side, disk, *titled, order, pause]
	for id, bar_id, path, key in walls:
		out += wall(id, bar_id, path, 452, 216, 5, 285, IN % key, E('onup', 1405), E('onleft', 1440), E('onright', 'noop'), E('onback', 1440))
	out.append(nothing(1453, 236, 472, '$LOCALIZE[31225]', IN % 'unwatched'))
	for id, bar_id, path, key in jobs:
		item = lambda: use('L_DlPageItem', text='status', wide='1130')
		light = dict(w=1376, h=120, texture='lumen/panel.png', colour='26FFFFFF', border='32')
		out += [use('L_ScrollBar', id=str(bar_id), of=str(id), left='1890', top='236', height='794'),
		        row_light(id, 456, 230, 1376, 120, ('Position', '0,128'), shown='Control.HasFocus(%d) + Integer.IsGreater(Container(%d).NumAllItems,0)' % (id, id), look=('lumen/panel.png', '26FFFFFF', '32')),
		        control('list', *box(452, 226, 1400, 854), vis(IN % key), E('include', 'L_SwapIn'), E('orientation', 'vertical'), *(nav('onup', (1165, QUEUE), TAB) if key == 'downloading' else [E('onup', TAB)]),
		                E('ondown', 'noop'), E('onleft', 1440), E('onright', 'noop'), E('onback', 1440), E('pagecontrol', bar_id),
		                E('onclick', RUN % ('dl_menu&whole=1&id=$INFO[Container(%d).ListItem.Property(id)]' % id)), use('L_Scroll', time='250'),
		                E('itemlayout', item(), width=1400, height=128), E('focusedlayout', use_if(LITE, 'L_RowLit', left=4, top=4, of=id, **light), item(), width=1400, height=128),
		                E('content', '$VAR[%s]' % path, sortby='playlist'), id=id)]
	out.append(nothing(1455, 236, 472, '$LOCALIZE[31822]', IN % 'downloaded'))
	manage = IN % 'manage'
	out.append(control('group', vis(manage), E('include', 'L_SwapIn'), *[e for text, when in (('$LOCALIZE[31236]', ANY), ('$LOCALIZE[31232]', '!' + ANY)) for e in about(472, 236, None, text, vis(when))],
	                   manage_pills(472, 370, 1440, E('onup', TAB), E('ondown', 'noop'), E('onleft', 1440), E('onright', 'noop'))))
	return include('L_LibraryColumns', *out)


def main():
	from build_home import PEEK, ROW_HEIGHT, ROWS_TOP
	write('Includes_LumenLibraryTab.xml', E('includes', Comment('1. Tabs and walls'), *wall_vars(), library_wall(), Comment('2. Rows'), *shelf_vars(), job_row(), manage_row(),
	                                        library_shelves(ROWS_TOP, ROW_HEIGHT, PEEK), Comment('3. A list of sections'), *column_vars(), library_columns()),
	      "Home's Library tab, in its three looks")


if __name__ == '__main__':
	main()
	print('ok')
