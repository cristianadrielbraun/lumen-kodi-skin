"""Generates the video library and media windows (rewrite phase 5) from Lumen's components: Kodi's video browser with
three views, programs, playlists, the file manager, the smart playlist editor and its rule, video information, the
versions / extras manager, and Lumen's full-plot and fanart windows. Run: python3 tools/build_media.py

Like build_dialogs.py (whose helpers it uses), every window is written from Kodi's interface: its XML file name and
the control ids Kodi's code fills and reads, noted in each function's docstring with the source file they come from
(github.com/xbmc/xbmc, branches Omega for Kodi 21 and master for Kodi 22; where Kodi 22 adds an id it says so).

A media window: the folder's name as the page title, how many items under it, the options as pills at the top right
(Up from the items), the items below in one of three views: a list with the focused item's details beside it,
a poster wall and a wall of wide pictures. The cards are Home's (masks, ring, shadow and zoom of Includes_Lumen.xml).
"""
from build_dialogs import (E, Comment, write, control, box, card, fades, item_icon, include, use, vis, label, image, pill, heading, nav,
                           button, pill_button, buttons_row, rows, row_list, LITE, SCREEN_W, SCREEN_H)

TOP = 180  # where the items start
ENABLED = 'Control.IsEnabled(%d)'


# --- Pieces --------------------------------------------------------------------------------------------------------

def opt(id, text=None, cond=None, *more):
	"""An option at the top of a media window: a small pill, white when focused."""
	return control('button', E('width', 'auto', min='96'), E('height', 52), E('font', 'L_Meta'),
	               E('textcolor', 'lumen_text'), E('focusedcolor', 'lumen_focus_text'), E('disabledcolor', 'lumen_disabled'),
	               E('align', 'center'), E('aligny', 'center'), E('textoffsetx', 26),
	               E('texturefocus', 'lumen/pill52.png', border='26', colordiffuse='lumen_focus'),
	               E('texturenofocus', 'lumen/pill52.png', border='26', colordiffuse='lumen_button'),
	               E('label', text) if text is not None else None, vis(cond), *more, id=id)


def opt_toggle(id, text, cond=None, *more):
	"""An option that Kodi marks on or off (SET_CONTROL_SELECTED): a pill as wide as its text, with a tick after the
	text when on. A togglebutton, not a radiobutton: Kodi sizes only buttons and togglebuttons to their text."""
	pill = lambda tag, colour: E(tag, 'lumen/pill52.png', border='26', colordiffuse=colour)
	return control('togglebutton', E('width', 'auto', min='96'), E('height', 52), E('font', 'L_Meta'),
	               E('textcolor', 'lumen_text'), E('focusedcolor', 'lumen_focus_text'), E('disabledcolor', 'lumen_disabled'),
	               E('align', 'center'), E('aligny', 'center'), E('textoffsetx', 26),
	               pill('texturefocus', 'lumen_focus'), pill('texturenofocus', 'lumen_button'),
	               pill('alttexturefocus', 'lumen_focus'), pill('alttexturenofocus', 'lumen_button'),
	               E('label', text), E('altlabel', text + '  ✓'), vis(cond), *more, id=id)


def options(ids_and_buttons, *more, down=50):
	"""The options row: right-aligned in the title row, left of the clock."""
	return control('grouplist', *box(460, 56, 1220, 56), E('orientation', 'horizontal'), E('align', 'right'),
	               E('itemgap', 12), E('usecontrolcoords', 'true'), E('ondown', down), *more, *ids_and_buttons, id=9000)


def sort_options():
	"""View, sort by, sort order (CGUIMediaWindow: 2, 3, 4; Kodi labels 2 and 3 'View: List', 'Sort by: Name', and
	disables 3 and 4 when there is nothing to choose)."""
	return [opt(2), opt(3, None, ENABLED % 3),
	        opt(4, '$VAR[L_SortOrder]', ENABLED % 4)]


def media_page(title, sub_id, opts, views, *more, views_ids='50,51,52', backdrop=True, sub_text=None, default=50):
	"""A media window: background, the focused item's fanart faint behind, title, count (sub_id: the label Kodi
	fills, or sub_text: a line of the window's own), options, views."""
	fan = 'Container.ListItem.Art(fanart)'
	return E('window',
	         E('defaultcontrol', default), E('menucontrol', 9000), E('views', views_ids), E('include', 'L_PageOpen'),
	         E('controls', control('group', use('L_Covered', by='$EXP[L_OverPage]'),  # Kodi's info page over it
	           E('include', 'L_PageBackground'),
	           control('image', *box(0, 0, 1920, 1080), E('texture', '$INFO[%s]' % fan, background='true'),
	                   E('colordiffuse', '26FFFFFF'), E('aspectratio', 'scale'), use('L_FadeTime', time='400'),
	                   vis('!String.IsEmpty(%s) + !%s' % (fan, LITE))) if backdrop else None,
	           use('L_PageTitle', label=title),
	           label(80, 112, 900, 36, 'L_Meta', 'lumen_text_dim', '', sub_id) if sub_id else None,
	           label(80, 112, 1000, 36, 'L_Meta', 'lumen_text_dim', sub_text) if sub_text else None,
	           E('include', 'L_PageClock'),
	           options(opts, down=default), *views, *more)))


# --- Views ---------------------------------------------------------------------------------------------------------

def card_focus(id, w, h, ring, shadow, sw, sh, center):
	"""Home's focused card: grows a little (not in Lite, nor with Lumen's 'no zoom'), a shadow under it, a ring."""
	return [use('L_CardFocus', id=str(id), zoom='105', center=center),
	        use('L_CardShadow', id=str(id), w=str(sw), h=str(sh), texture=shadow)], \
	       use('L_FocusRing', id=str(id), w=str(w + 20), h=str(h + 20), texture=ring)


def watched_marks(x, y, w, h):
	"""On a card: a tick when watched, a thin bar of how far it was played."""
	return [control('group', *box(x + w - 48, y + 10, 38, 38), vis('Integer.IsGreater(ListItem.PlayCount,0)'),
	                image(0, 0, 38, 38, 'lumen/disc.png', 'CC0B0B0F'), image(5, 5, 28, 28, 'lumen/tick.png')),
	        control('progress', *box(x + 12, y + h - 18, w - 24, 6), E('info', 'ListItem.PercentPlayed'),
	                E('texturebg', 'lumen/bar.png', border='3', colordiffuse='80000000'),
	                E('midtexture', 'lumen/bar.png', border='3', colordiffuse='FFFFFFFF'),
	                vis('Integer.IsGreater(ListItem.PercentPlayed,0)'))]


def still(id, *controls):
	"""controls, away while list `id` keeps scrolling (a held key). For long texts of the focused item: Kodi breaks them
	into lines again for every item passed, which takes longer than a frame on a slow box, and nobody can read them."""
	return control('group', vis('!Container(%d).Scrolling' % id),
	               E('animation', 'Visible', effect='fade', start='0', end='100', time='160', condition='!' + LITE), *controls)


def view_list(id=50, art='wide', facts='$VAR[L_MediaFacts]', plot=None, top=None, rows_shown=11, row_extra=None):
	"""List (Kodi 535): rows on the left, the focused item's picture, title, details and plot on the right.
	art: 'wide' (fanart, landscape, an episode's still) or 'square' (album covers, game art, channel logos; the item's
	thumb, else its icon). facts and plot: the lines under the title. row_extra(on): more controls in a row."""
	T = top if top is not None else TOP
	W, R, N = 1000, 76, rows_shown
	has = 'Control.HasFocus(%d)' % id
	ph = R - 8

	def content(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		if row_extra:
			return row_extra(on, W, ph)
		return [item_icon(20, 4 + (ph - 44) // 2, 44, 44, on),
		        label(84, 4, W - 360, ph, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'),
		        label(W - 276, 4, 200, ph, 'L_Meta', dim, '$INFO[ListItem.Label2]', None, 'right'),
		        image(W - 64, 4 + (ph - 28) // 2, 28, 28, 'lumen/tick.png', text, None,
		              'Integer.IsGreater(ListItem.PlayCount,0)')]
	lst = control('list', *box(80, T, W, R * N), E('orientation', 'vertical'), E('onup', 9000), E('onright', 'noop'),
	              E('pagecontrol', 60), E('scrolltime', 200, tween='cubic', easing='out'),
	              E('viewtype', 'list', label='535'),
	              E('itemlayout', *content(False), height=R, width=W),
	              E('focusedlayout', pill(0, 4, W, ph, 'lumen_focus', has), pill(0, 4, W, ph, 'lumen_soft', '!' + has),
	                control('group', vis(has), *content(True)), control('group', vis('!' + has), *content(False)),
	                height=R, width=W), id=id)
	X, PW = 1160, 680
	li = 'Container(%d).ListItem' % id
	wide = '[!String.IsEmpty({0}.Art(fanart)) | !String.IsEmpty({0}.Art(landscape)) | [!String.IsEmpty({0}.Art(thumb)) + [String.IsEqual({0}.DBType,episode) | String.IsEqual({0}.DBType,musicvideo)]]]'.format(li)
	if art == 'square':
		thumb = '!String.IsEmpty(%s.Art(thumb))' % li
		pictures = [control('image', *box(0, 0, 383, 383), E('texture', '$INFO[%s.Art(thumb)]' % li, background='true',
		                                                     diffuse='lumen/mask_square.png'),
		                    E('aspectratio', 'scale', scalediffuse='false'), use('L_FadeTime', time='200'), vis(thumb)),
		            control('image', *box(0, 0, 383, 383), E('texture', '$INFO[%s.Icon]' % li, background='true'),
		                    E('aspectratio', 'keep'), use('L_FadeTime', time='200'), vis('!' + thumb))]
	elif art == 'programme':
		# a channel: what is on now, its picture, the channel's logo in the corner
		event = '!String.IsEmpty(%s.EpgEventIcon)' % li
		pictures = [control('image', *box(0, 0, PW, 383), E('texture', '$INFO[%s.EpgEventIcon]' % li, background='true',
		                                                   diffuse='lumen/mask_landscape.png'),
		                    E('aspectratio', 'scale', scalediffuse='false'), use('L_FadeTime', time='200'), vis(event)),
		            control('image', *box(0, 0, PW, 383),
		                    E('texture', 'lumen/white.png', diffuse='lumen/mask_landscape.png', colordiffuse='14FFFFFF'),
		                    vis('!' + event)),
		            control('image', *box(24, 24, 96, 96), E('texture', '$INFO[%s.Icon]' % li, background='true'),
		                    E('aspectratio', 'keep'), vis(event)),
		            control('image', *box((PW - 200) // 2, 92, 200, 200), E('texture', '$INFO[%s.Icon]' % li, background='true'),
		                    E('aspectratio', 'keep'), vis('!' + event))]
	else:
		pictures = [control('image', *box(0, 0, PW, 383), E('texture', '$VAR[L_MediaWide]', background='true',
		                                                   diffuse='lumen/mask_landscape.png'),
		                    E('aspectratio', 'scale', scalediffuse='false'), use('L_FadeTime', time='200'), vis(wide)),
		            control('image', *box(0, 0, PW, 383), E('texture', '$INFO[%s.Icon]' % li, background='true'),
		                    E('aspectratio', 'keep'), use('L_FadeTime', time='200'), vis('!' + wide))]
	spot = 'Control.IsVisible(%d) + !%s.IsParentFolder' % (id, li)
	details = control('group', *box(X, T), vis(spot), *fades(),
	                  *pictures,
	                  label(12, 404, PW - 24, 52, 'L_Header', 'lumen_text', '$INFO[%s.Label]' % li),
	                  label(12, 456, PW - 24, 36, 'L_Meta', 'lumen_text_dim', facts),
	                  still(id, control('textbox', *box(12, 504, PW - 24, 1080 - 60 - T - 504),
	                                    E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'),
	                                    E('label', plot or '$INFO[%s.Plot]' % li),
	                                    E('autoscroll', '!System.IdleTime(60)', delay='8000', time='3000', repeat='8000'))))
	# the rows in a card, and the focused item's spotlight (picture, title, details, plot) in another (none on '..')
	bottom = max(T + R * N + 16, 1032)
	return [card(64, T - 16, W + 32, bottom - T + 16, 'Control.IsVisible(%d)' % id),
	        card(X - 16, T - 16, PW + 32, bottom - T + 16, spot, fade=True),
	        lst, use('L_ScrollBar', of=str(id), id='60', left=str(80 + W + 24), top=str(T + 4), height=str(R * N - 8)),
	        details]


def view_posters(id=51):
	"""Poster (Kodi 20021): seven to a row, the title under each; folders and add-ons show their icon instead: of the two
	pictures one has no name and draws nothing (a condition on them would be asked for every card in every frame)."""
	CW, CH = 220, 330
	IW, IH = 248, 418

	def card(on):
		return [control('image', *box(20, 20, CW, CH),
		                E('texture', 'lumen/white.png', diffuse='lumen/mask_poster.png', colordiffuse='1FFFFFFF')),
		        control('image', *box(20, 20, CW, CH), E('texture', '$INFO[ListItem.Art(poster)]', background='true',
		                                                diffuse='lumen/mask_poster.png'),
		                E('aspectratio', 'scale', scalediffuse='false')),
		        control('image', *box(50, 95, CW - 60, CH - 150), E('texture', '$VAR[L_IconNoPoster]', background='true'),
		                E('aspectratio', 'keep')),
		        *watched_marks(20, 20, CW, CH),
		        label(20, 360, CW, 40, 'L_Meta', 'lumen_text' if on else 'lumen_text_dim', '$INFO[ListItem.Label]', None,
		              'center', E('scroll', 'true') if on else None)]
	focus, ring = card_focus(id, CW, CH, 'ring_poster.png', 'shadow_poster.png', 300, 410, '130,185')
	return [control('panel', *box(60, TOP - 16, IW * 7, IH * 2), E('orientation', 'vertical'), E('onup', 9000),
	                E('pagecontrol', 60), E('scrolltime', 240, tween='cubic', easing='out'), E('preloaditems', 2),
	                E('viewtype', 'panel', label='20021'),
	                E('itemlayout', *card(False), height=IH, width=IW),
	                E('focusedlayout', control('group', *focus, *card(True), ring), height=IH, width=IW), id=id)]


def view_wide(id=52):
	"""Wide (Kodi 539): four to a row, wide pictures (episodes' stills, films' fanart), the title under each."""
	CW, CH = 400, 225
	IW, IH = 440, 290

	def card(on):
		return [control('image', *box(20, 20, CW, CH),
		                E('texture', 'lumen/white.png', diffuse='lumen/mask_landscape.png', colordiffuse='1FFFFFFF')),
		        control('image', *box(20, 20, CW, CH), E('texture', '$VAR[L_MediaWideItem]', background='true',
		                                                diffuse='lumen/mask_landscape.png'),
		                E('aspectratio', 'scale', scalediffuse='false')),
		        control('image', *box(150, 52, CW - 260, CH - 64), E('texture', '$VAR[L_IconNoWide]', background='true'),
		                E('aspectratio', 'keep')),
		        *watched_marks(20, 20, CW, CH),
		        label(20, 250, CW, 36, 'L_Meta', 'lumen_text' if on else 'lumen_text_dim', '$INFO[ListItem.Label]', None,
		              'center', E('scroll', 'true') if on else None)]
	focus, ring = card_focus(id, CW, CH, 'ring_landscape.png', 'shadow_landscape.png', 480, 305, '220,130')
	return [control('panel', *box(60, TOP - 16, IW * 4, IH * 3), E('orientation', 'vertical'), E('onup', 9000),
	                E('pagecontrol', 60), E('scrolltime', 240, tween='cubic', easing='out'), E('preloaditems', 2),
	                E('viewtype', 'panel', label='539'),
	                E('itemlayout', *card(False), height=IH, width=IW),
	                E('focusedlayout', control('group', *focus, *card(True), ring), height=IH, width=IW), id=id)]


def three_views():
	return view_list() + view_posters() + view_wide()


# --- Windows -------------------------------------------------------------------------------------------------------

def my_video_nav():
	"""MyVideoNav.xml: Kodi's video browser, the library and add-ons (WINDOW_VIDEO_NAV; GUIWindowVideoNav.cpp on
	GUIMediaWindow.cpp): 2 view, 3 sort by, 4 sort order, 8 search, 10 which items show (Kodi labels it: all,
	watched, unwatched), 12 how many items, 19 filter (Kodi puts the filter text in its label2), 20 update the
	library (disabled in add-ons)."""
	lib = 'String.StartsWith(Container.FolderPath,videodb://)'
	return media_page('$VAR[L_MediaTitle]', 12,
	                  [*sort_options(),
	                   opt(19, '$LOCALIZE[587]', 'Container.CanFilter | Container.Filtered'),
	                   opt(10, None, lib),
	                   opt(8, '$LOCALIZE[137]', lib),
	                   opt(20, '$LOCALIZE[653]', '%s + %s' % (lib, ENABLED % 20))],
	                  three_views())


def my_programs():
	"""MyPrograms.xml: programs and program add-ons (WINDOW_PROGRAMS; GUIWindowPrograms.cpp): 2, 3, 4, 12 as in every
	media window."""
	return media_page('$VAR[L_MediaTitle]', 12, sort_options(), three_views())


def my_playlist():
	"""MyPlaylist.xml: the video and the music playlist (WINDOW_VIDEO_PLAYLIST, WINDOW_MUSIC_PLAYLIST;
	GUIWindowVideoPlaylist.cpp, GUIWindowMusicPlaylist.cpp): 12 how many, 20 shuffle (Kodi marks it), 21 save,
	22 clear, 23 play, 24 next and 25 previous (enabled while it plays), 26 repeat (Kodi labels it). One view: a list,
	the item playing now marked."""
	W, R, N = 1240, 76, 11
	has = 'Control.HasFocus(50)'
	ph = R - 8

	def content(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		return [label(20, 4, 60, ph, 'L_Meta', dim, '$INFO[ListItem.CurrentItem]', None, 'right',
		              vis('!ListItem.IsParentFolder')),
		        image(100, 4 + (ph - 32) // 2, 32, 32, 'lumen/osd_play.png', text, None, 'ListItem.IsPlaying'),
		        label(152, 4, W - 420, ph, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'),
		        label(W - 260, 4, 232, ph, 'L_Meta', dim, '$INFO[ListItem.Label2]', None, 'right')]
	lst = control('list', *box(80, TOP, W, R * N), E('orientation', 'vertical'), E('onup', 9000), E('pagecontrol', 60),
	              E('scrolltime', 200, tween='cubic', easing='out'), E('viewtype', 'list', label='535'),
	              E('itemlayout', *content(False), height=R, width=W),
	              E('focusedlayout', pill(0, 4, W, ph, 'lumen_focus', has), pill(0, 4, W, ph, 'lumen_soft', '!' + has),
	                control('group', vis(has), *content(True)), control('group', vis('!' + has), *content(False)),
	                height=R, width=W), id=50)
	art = 'Player.Art(poster)'
	now = control('group', *box(1400, TOP), vis('Player.HasMedia'),
	              use('L_Card', left='-16', top='-16', width='472', height=str(R * N + 32)),
	              label(0, 0, 440, 36, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[13350]'),
	              image(0, 48, 300, 450, '$INFO[Player.Art(thumb)]', None, None, None, E('aspectratio', 'keep', align='left'),
	                    id=None),
	              label(0, 516, 440, 44, 'L_MenuFocus', 'lumen_text', '$INFO[Player.Title]'),
	              label(0, 556, 440, 36, 'L_Meta', 'lumen_text_dim', '$INFO[Player.Time]$INFO[Player.Duration, / ]'))
	title = '$VAR[L_PlaylistTitle]'
	return media_page(title, 12,
	                  [opt(23, '$LOCALIZE[208]', ENABLED % 23), opt_toggle(20, '$LOCALIZE[191]', ENABLED % 20),
	                   opt(26, None, ENABLED % 26), opt(25, '$LOCALIZE[210]', 'Player.HasMedia + ' + ENABLED % 25),
	                   opt(24, '$LOCALIZE[209]', 'Player.HasMedia + ' + ENABLED % 24),
	                   opt(21, '$LOCALIZE[190]', ENABLED % 21), opt(22, '$LOCALIZE[192]', ENABLED % 22)],
	                  [card(64, TOP - 16, W + 32, R * N + 32), lst,
	                   use('L_ScrollBar', of='50', id='60', left=str(80 + W + 24), top=str(TOP + 4), height=str(R * N - 8)), now],
	                  views_ids='50', backdrop=False)


def file_manager():
	"""FileManager.xml: two folders side by side (WINDOW_FILES; GUIWindowFileManager.cpp): 20 and 21 the lists,
	101 and 102 their paths, 12 and 13 their counts. Copying, moving and the rest come from the context menu; Kodi
	marks the chosen items (ListItem.IsSelected: a tick). Kodi copies and moves into the folder open in the other
	list, and not while that one shows the sources (its path label then reads 'Root', string 20108). Lumen: the list
	without the focus fades back, and under the focused one a line names where a copy or move goes."""
	W, R, N = 844, 76, 10  # rows of 76: the pill picture's ends need 64 px
	T = 200
	cols = []
	panes = ((80, 20, 101, 12, 21, 102), (996, 21, 102, 13, 20, 101))
	for side, (x, lst, path, count, other, other_path) in enumerate(panes):
		root = 'String.IsEqual(Control.GetLabel(%d),$LOCALIZE[20108])' % other_path
		dim = 'Control.HasFocus(%d)' % other
		cols += [card(x - 16, T - 56, W + 32, R * N + 112),  # each folder in a card: its path, rows and count
		         control('group',
		                 E('animation', 'Conditional', effect='fade', start='100', end='40', time='160', condition=dim + ' + !' + LITE),
		                 E('animation', 'Conditional', effect='fade', start='100', end='40', time='1', condition=dim + ' + ' + LITE),
		                 label(x + 20, T - 44, W - 40, 40, 'L_Meta', 'lumen_text_dim', '', path),
		                 row_list(lst, x, T, W, R, N, 'file', E('onleft' if side else 'onright', other),
		                          E('onright' if side else 'onleft', 'noop'), E('pagecontrol', 60 + side)),
		                 use('L_ScrollBar', id=str(60 + side), of=str(lst), left=str(x + W + 4), top=str(T + 4), height=str(R * N - 8)),
		                 label(x, T + R * N + 4, W - 20, 36, 'L_Meta', 'lumen_text_dim', '', count, 'right')),
		         # where a copy or move from this list goes: the other list's folder
		         label(x + 20, T + R * N + 4, W - 180, 36, 'L_Meta', 'lumen_text',
		               '$LOCALIZE[31699]  $INFO[Control.GetLabel(%d)]' % other_path, None, None,
		               vis('Control.HasFocus(%d) + !%s' % (lst, root))),
		         label(x + 20, T + R * N + 4, W - 180, 36, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[31700]', None, None,
		               vis('Control.HasFocus(%d) + %s' % (lst, root)))]
	return E('window', E('defaultcontrol', 20), E('include', 'L_PageOpen'),
	         E('controls', E('include', 'L_PageBackground'), use('L_PageTitle', label='$LOCALIZE[7]'),
	           E('include', 'L_PageClock'), *cols))


def smart_playlist_editor():
	"""SmartPlaylistEditor.xml (WINDOW_DIALOG_SMART_PLAYLIST_EDITOR; GUIDialogSmartPlaylistEditor.cpp): 2 heading,
	10 the rules (its first row 'New rule...' adds one), 12 name, 13 add, 14 remove, 15 edit a rule, 16 how rules
	combine, 17 limit, 18 order by, 19 order direction, 22 type, 23 group by, 24 mixed (Kodi marks it), 25 which items
	(Kodi 22 only: on Kodi 21 it never gets a value and stays hidden), 20 OK, 21 Cancel. Kodi puts each value in the
	button's label2."""
	W, H = 1480, 860
	X, Y = (SCREEN_W - W) // 2, (SCREEN_H - H) // 2
	LW = 660
	row = lambda id, text, *more: control('button', use('L_SettingRow', width=str(LW)), E('label', text), *more, id=id)
	settings = control('grouplist', *box(40, 110, LW, 620), E('itemgap', 4), E('onright', 10), E('ondown', 9001),
	                   row(22, '$LOCALIZE[467]'), row(12, '$LOCALIZE[21433]'), row(16, '$LOCALIZE[21424]'),
	                   row(17, '$LOCALIZE[21427]'), row(18, '$LOCALIZE[21429]'), row(19, '$LOCALIZE[580]'),
	                   row(23, '$LOCALIZE[21458]'),
	                   control('radiobutton', use('L_SettingToggle', width=str(LW), switchx=str(LW - 108)),
	                           E('label', '[CAPITALIZE]$LOCALIZE[21459][/CAPITALIZE]'), id=24),
	                   row(25, '$LOCALIZE[16102]', vis('!String.IsEmpty(Control.GetLabel(25).index(1))')), id=9000)
	RX, RW = 40 + LW + 40, W - LW - 120
	rules = control('list', *box(RX, 110, RW, 76 * 7), E('orientation', 'vertical'), E('onleft', 9000),
	                E('ondown', 9002), E('scrolltime', 200), E('pagecontrol', 60), *rows(10, RW, 76, 'plain'), id=10)
	rule_buttons = buttons_row(9002, RX, 110 + 76 * 7 + 16, RW, [pill_button(15, '$LOCALIZE[21435]', ENABLED % 15),
	                                                              pill_button(14, '$LOCALIZE[1210]', ENABLED % 14)],
	                           E('onup', 10), E('onleft', 9000), E('ondown', 9001), align='left')
	return E('window', E('defaultcontrol', 22), E('include', 'L_DialogOpen'),
	         E('controls', E('include', 'L_Dim'),
	           control('group', *box(X, Y, W, H), use('L_Panel', width=str(W), height=str(H)),
	                   heading(48, 40, W - 96, 2),
	                   label(RX, 72, RW, 36, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[21422]'),
	                   settings, rules, rule_buttons, use('L_ScrollBar', of='10', id='60', left=str(RX + RW + 12), top='114', height=str(76 * 7 - 8)),
	                   buttons_row(9001, 40, H - 104, W - 80, [pill_button(20, '$LOCALIZE[186]'), pill_button(21, '$LOCALIZE[222]')],
	                               E('onup', 9000)))),
	         type='dialog')


def smart_playlist_rule():
	"""SmartPlaylistRule.xml (WINDOW_DIALOG_SMART_PLAYLIST_RULE; GUIDialogSmartPlaylistRule.cpp): 15 the field and
	16 the operator (Kodi labels both), 17 the value (an edit; Kodi sets its kind and disables it for yes / no fields),
	20 browse for a value, 18 OK, 19 Cancel."""
	W, H = 1000, 520
	X, Y = (SCREEN_W - W) // 2, (SCREEN_H - H) // 2
	RW = W - 80
	row = lambda id, *more: control('button', use('L_SettingRow', width=str(RW)), *more, id=id)
	value = control('edit', *box(None, None, RW, 76), E('font', 'L_Menu'), E('textcolor', 'lumen_text'),
	                E('focusedcolor', 'lumen_focus_text'), E('disabledcolor', 'lumen_disabled'), E('aligny', 'center'),
	                E('textoffsetx', 36), E('texturefocus', 'lumen/list_pill.png', border='32', colordiffuse='lumen_focus'),
	                E('texturenofocus', 'lumen/list_pill.png', border='32', colordiffuse='lumen_soft'),
	                E('hinttext', '$LOCALIZE[21420]'), id=17)
	fields = control('grouplist', *box(40, 150, RW, 250), E('itemgap', 4), E('ondown', 9001),
	                 row(15), row(16), value, id=9000)
	return E('window', E('defaultcontrol', 15), E('include', 'L_DialogOpen'),
	         E('controls', E('include', 'L_Dim'),
	           control('group', *box(X, Y, W, H), use('L_Panel', width=str(W), height=str(H)),
	                   heading(48, 40, W - 96, None, '$LOCALIZE[21421]'),
	                   label(48, 92, W - 96, 36, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[21422]'),
	                   fields,
	                   buttons_row(9001, 40, H - 104, W - 80, [pill_button(20, '$LOCALIZE[1024]', ENABLED % 20),
	                                                                pill_button(18, '$LOCALIZE[186]'), pill_button(19, '$LOCALIZE[222]')],
	                               E('onup', 9000)))),
	         type='dialog')


def dialog_video_info():
	"""DialogVideoInfo.xml: a film's, show's or episode's page (WINDOW_DIALOG_VIDEO_INFO; GUIDialogVideoInfo.cpp):
	3 the thumbnail (Kodi sets it), 4 the plot (Kodi fills it), 50 the cast, or a set's films, or a show's
	episodes; buttons 8 play, 9 resume (Kodi disables it unless part-watched), 11 trailer, 14 versions, 15 extras,
	7 my rating, 13 director, 6 refresh, 10 choose art, 12 fanart. Without button 5 (cast / plot) Kodi leaves the
	plot and the list both shown, as here. Laid out like Lumen's film page: the picture across the top right, title
	and facts on the left, the plot, the buttons, then the people."""
	li = 'ListItem'
	logo = '!String.IsEmpty(ListItem.Art(clearlogo))'
	# Lumen's film page background and backdrop (Custom_1154)
	back = [E('include', 'L_ShadedPage'), use('L_InfoBackdrop', art='$INFO[ListItem.Art(fanart)]')]
	head = [control('image', *box(80, 80, 640, 200), E('texture', '$INFO[ListItem.Art(clearlogo)]', background='true'),
	                E('aspectratio', 'keep', align='left', aligny='bottom'), vis(logo)),
	        control('textbox', *box(80, 120, 1000, 160), E('font', 'L_PageTitle'), E('textcolor', 'lumen_text'),
	                E('aligny', 'bottom'), E('label', '$INFO[ListItem.Title]'), vis('!' + logo)),
	        label(80, 296, 1100, 40, 'L_Meta', 'lumen_text', '$VAR[L_InfoFacts]'),
	        label(80, 336, 1100, 40, 'L_Meta', 'lumen_text_dim', '$INFO[ListItem.Genre]$INFO[ListItem.Director,  •  ]'),
	        control('textbox', *box(80, 392, 1000, 172), E('font', 'L_Plot'), E('textcolor', 'lumen_text'),
	                E('autoscroll', '!System.IdleTime(60)', delay='10000', time='3000', repeat='10000'), id=4)]
	# hidden from sight: Kodi sets the thumbnail here (3) and reads it back when the art changes
	thumb = control('image', *box(0, 0, 1, 1), E('texture', ''), vis('false'), id=3)

	def b(id, text, cond=None):
		return pill_button(id, text, cond, E('ondown', 50))
	buttons = control('grouplist', *box(80, 596, 1760, 64), E('orientation', 'horizontal'), E('itemgap', 16),
	                  E('usecontrolcoords', 'true'), E('ondown', 50),
	                  b(9, '$LOCALIZE[13404]', ENABLED % 9), b(8, '$LOCALIZE[208]'),
	                  b(11, '$LOCALIZE[20410]', '!String.IsEmpty(ListItem.Trailer)'),
	                  b(14, '$LOCALIZE[40000]', 'String.IsEqual(ListItem.DBType,movie)'),
	                  b(15, '$LOCALIZE[40211]', 'String.IsEqual(ListItem.DBType,movie)'),
	                  b(7, '$LOCALIZE[38023]', ENABLED % 7),
	                  b(13, '$LOCALIZE[20339]', '!String.IsEmpty(ListItem.Director)'),
	                  b(6, '$LOCALIZE[184]', ENABLED % 6),
	                  b(10, '$LOCALIZE[13511]', ENABLED % 10),
	                  b(12, '$LOCALIZE[20413]', ENABLED % 12), id=9000)
	CW, CH = 168, 252
	has = 'Control.HasFocus(50)'

	def person(on):
		return [control('image', *box(16, 16, CW, CH),
		                E('texture', 'lumen/white.png', diffuse='lumen/mask_poster.png', colordiffuse='1FFFFFFF')),
		        control('image', *box(16, 16, CW, CH), E('texture', '$INFO[ListItem.Art(thumb)]', background='true',
		                                                diffuse='lumen/mask_poster.png'),
		                E('aspectratio', 'scale', scalediffuse='false')),
		        label(16, CH + 22, CW, 32, 'L_Meta', 'lumen_text' if on else 'lumen_text', '$INFO[ListItem.Label]',
		              None, 'center', E('scroll', 'true') if on else None),
		        label(16, CH + 52, CW, 30, 'L_SrcTag', 'lumen_text_dim', '$INFO[ListItem.Label2]', None, 'center')]
	people = control('list', *box(64, 700, 1856, CH + 100), E('orientation', 'horizontal'), E('onup', 9000),
	                 E('scrolltime', 200, tween='cubic', easing='out'), E('preloaditems', 2),
	                 E('itemlayout', *person(False), height=CH + 100, width=CW + 24),
	                 E('focusedlayout', *person(True),
	                   control('image', *box(6, 6, CW + 20, CH + 20), E('texture', 'lumen/ring_poster.png'), vis(has)),
	                   height=CH + 100, width=CW + 24), id=50)
	return E('window', E('defaultcontrol', 8, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'), E('include', 'L_PageOpen'),
	         E('controls', *back, *head, thumb, buttons, people,
	           E('include', 'L_PageClock')),
	         type='dialog')


def dialog_video_manager():
	"""DialogVideoManager.xml: a film's versions or extras (WINDOW_DIALOG_MANAGE_VIDEO_VERSIONS and _EXTRAS;
	GUIDialogVideoManager*.cpp): 2 the title (Kodi sets it), 50 the versions or extras, 21 play, 26 remove, 27 choose
	art; versions: 22 add, 24 rename, 25 set as default, 29 ungroup (Kodi 22 only); extras: 23 add, 28 rename. Kodi
	disables what does not apply."""
	W, H = 1500, 820
	X, Y = (SCREEN_W - W) // 2, (SCREEN_H - H) // 2
	LW = 980
	versions = 'Window.IsActive(managevideoversions)'
	side = lambda id, text, cond=None: button(id, None, None, 380, 64, text, vis(cond), E('onleft', 50), align='left')
	col = control('grouplist', *box(40 + LW + 40, 110, 380, 640), E('itemgap', 12), E('onleft', 50),
	              side(21, '$LOCALIZE[208]'),
	              side(22, '$LOCALIZE[40014]', versions), side(23, '$LOCALIZE[40015]', '!' + versions),
	              side(24, '$LOCALIZE[118]', versions), side(28, '$LOCALIZE[118]', '!' + versions),
	              side(25, '$LOCALIZE[40023]', versions),
	              side(29, '$LOCALIZE[40043]', versions + ' + !String.IsEmpty(Control.GetLabel(29))'),
	              side(27, '$LOCALIZE[13511]'), side(26, '$LOCALIZE[1210]'), id=9000)
	return E('window', E('defaultcontrol', 50), E('include', 'L_DialogOpen'),
	         E('controls', E('include', 'L_Dim'),
	           control('group', *box(X, Y, W, H), use('L_Panel', width=str(W), height=str(H)),
	                   heading(48, 40, W - 96, 2),
	                   row_list(50, 40, 110, LW, 112, 6, 'detailed', E('onright', 9000), E('pagecontrol', 60)), col,
	                   use('L_ScrollBar', of='50', id='60', left=str(40 + LW + 16), top='114', height=str(6 * 112 - 8)))),
	         type='dialog')


def text_window():
	"""Custom_1102_TextViewer.xml: Lumen's full-text window (the whole plot). Opened with ActivateWindow(1102) after
	setting Window(Home).Property(lumen.text) and lumen.text.title; without them it shows the current item's title and
	plot (what the old music and live TV information windows rely on until phase 6)."""
	W, H = 1400, 860
	X, Y = (SCREEN_W - W) // 2, (SCREEN_H - H) // 2
	return E('window', E('defaultcontrol', 61, always='true'), E('include', 'L_DialogOpen'),
	         E('onunload', 'ClearProperty(lumen.text,home)'), E('onunload', 'ClearProperty(lumen.text.title,home)'),
	         E('controls', E('include', 'L_Dim'),
	           control('group', *box(X, Y, W, H), use('L_Panel', width=str(W), height=str(H)),
	                   heading(56, 44, W - 112, None, '$VAR[L_TextTitle]'),
	                   control('textbox', *box(56, 120, W - 136, H - 176), E('font', 'L_Plot'), E('textcolor', 'lumen_text'),
	                           E('pagecontrol', 61), E('label', '$VAR[L_TextBody]'), id=600),
	                   use('L_ScrollBar', of='600', id='61', left=str(W - 56), top='124', height=str(H - 184)))),
	         type='dialog', id='1102')


def fanart_window():
	"""Custom_1104_Fanart.xml: the picture alone, full screen (Window(Home).Property(lumen.fanart), else the current
	item's fanart). OK or Back closes it."""
	return E('window', E('defaultcontrol', 1105, always='true'), E('include', 'L_WinFade'),
	         E('onunload', 'ClearProperty(lumen.fanart,home)'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         E('controls',
	           control('image', *box(0, 0, 1920, 1080), E('texture', 'lumen/white.png', colordiffuse='FF000000')),
	           control('image', *box(0, 0, 1920, 1080), E('texture', '$VAR[L_FanartPicture]', background='true'),
	                   E('aspectratio', 'keep')),
	           control('button', *box(0, 0, 1920, 1080), E('texturefocus'), E('texturenofocus'),
	                   E('onclick', 'Dialog.Close(1104)'), id=1105)),
	         type='dialog', id='1104')


# --- Variables -----------------------------------------------------------------------------------------------------

def variables():
	v = []
	li = 'Container.ListItem'
	v.append(Comment('Media windows'))
	v.append(E('variable', E('value', '$INFO[Container.FolderName]', condition='!String.IsEmpty(Container.FolderName)'),
	           E('value', '$INFO[System.CurrentWindow]'), name='L_MediaTitle'))
	# '45 min' under an hour, '1 h 40 min' from one
	for name, item in (('L_RunTime', 'ListItem'), ('L_RunTimeFocused', 'Container.ListItem')):
		v.append(E('variable', E('value', '$INFO[%s.Duration(mm)]' % item, condition='String.IsEqual(%s.Duration(h),0)' % item),
		           E('value', '$INFO[%s.Duration(h),, h]$INFO[%s.Duration(mm), ]' % (item, item)), name=name))
	v.append(E('variable', E('value', '$LOCALIZE[585]', condition='Container.SortDirection(descending)'),
	           E('value', '$LOCALIZE[584]'), name='L_SortOrder'))
	# the focused item's wide picture (list view's details)
	v.append(E('variable', *[E('value', '$INFO[%s.Art(%s)]' % (li, a), condition='!String.IsEmpty(%s.Art(%s))' % (li, a))
	                         for a in ('fanart', 'landscape')],
	           E('value', '$INFO[%s.Art(thumb)]' % li,
	             condition='String.IsEqual(%s.DBType,episode) | String.IsEqual(%s.DBType,musicvideo)' % (li, li)),
	           name='L_MediaWide'))
	# a card's wide picture (wide view): episodes their still, the rest their landscape or fanart
	v.append(E('variable',
	           E('value', '$INFO[ListItem.Art(thumb)]', condition='String.IsEqual(ListItem.DBType,episode) + !String.IsEmpty(ListItem.Art(thumb))'),
	           *[E('value', '$INFO[ListItem.Art(%s)]' % a, condition='!String.IsEmpty(ListItem.Art(%s))' % a)
	             for a in ('landscape', 'fanart')],
	           name='L_MediaWideItem'))
	# the icon of a card without the view's picture (posters, wide, square)
	for name, art in (('L_IconNoPoster', '!String.IsEmpty(ListItem.Art(poster))'),
	                  ('L_IconNoThumb', '!String.IsEmpty(ListItem.Art(thumb))'),
	                  ('L_IconNoWide', '!String.IsEmpty(ListItem.Art(landscape)) | !String.IsEmpty(ListItem.Art(fanart)) | '
	                                   '[String.IsEqual(ListItem.DBType,episode) + !String.IsEmpty(ListItem.Art(thumb))]')):
		v.append(E('variable', E('value', '$INFO[ListItem.Icon]', condition='![%s]' % art), name=name))
	# the details line under the focused item: 2021  •  1 h 40 min  •  PG-13  •  7.4
	v.append(E('variable', E('value', '$INFO[%s.Year]  •  $VAR[L_RunTimeFocused] min'
	                                  '$INFO[%s.Mpaa,  •  ]$INFO[%s.Rating,  •  ★ ]' % ((li,) * 3),
	                         condition='!String.IsEmpty(%s.Year)' % li),
	           E('value', '$INFO[%s.Label2]' % li), name='L_MediaFacts'))
	v.append(E('variable', E('value', '$LOCALIZE[10500]', condition='Window.IsActive(musicplaylist)'),
	           E('value', '$LOCALIZE[559]'), name='L_PlaylistTitle'))
	v.append(Comment('Video information: S2 · E5  •  2021  •  1 h 40 min  •  PG-13  •  ★ 7.4'))
	v.append(E('variable', E('value', '$INFO[ListItem.Season,S, · ]$INFO[ListItem.Episode,E,  •  ]$INFO[ListItem.Premiered]'
	                                  '  •  $VAR[L_RunTime] min$INFO[ListItem.Rating,  •  ★ ]',
	                         condition='String.IsEqual(ListItem.DBType,episode)'),
	           E('value', '$INFO[ListItem.Year]  •  $VAR[L_RunTime] min'
	                      '$INFO[ListItem.Mpaa,  •  ]$INFO[ListItem.Rating,  •  ★ ]'), name='L_InfoFacts'))
	v.append(Comment('Full text (1102) and picture (1104)'))
	v.append(E('variable', E('value', '$INFO[Window(Home).Property(lumen.text.title)]',
	                         condition='!String.IsEmpty(Window(Home).Property(lumen.text.title))'),
	           E('value', '$INFO[ListItem.Label]'), name='L_TextTitle'))
	v.append(E('variable', E('value', '$INFO[Window(Home).Property(lumen.text)]',
	                         condition='!String.IsEmpty(Window(Home).Property(lumen.text))'),
	           E('value', '$INFO[ListItem.Plot]'), name='L_TextBody'))
	v.append(E('variable', E('value', '$INFO[Window(Home).Property(lumen.fanart)]',
	                         condition='!String.IsEmpty(Window(Home).Property(lumen.fanart))'),
	           E('value', '$INFO[ListItem.Art(fanart)]'), name='L_FanartPicture'))
	return E('includes', *v)


if __name__ == '__main__':
	write('Includes_LumenMedia.xml', variables(), 'variables of the media windows')
	for name, build, about in (
			('MyVideoNav.xml', my_video_nav, "Kodi's video browser"),
			('MyPrograms.xml', my_programs, 'programs'),
			('MyPlaylist.xml', my_playlist, 'the video and music playlists'),
			('FileManager.xml', file_manager, 'the file manager'),
			('SmartPlaylistEditor.xml', smart_playlist_editor, 'the smart playlist editor'),
			('SmartPlaylistRule.xml', smart_playlist_rule, "a smart playlist's rule"),
			('DialogVideoInfo.xml', dialog_video_info, 'video information'),
			('DialogVideoManager.xml', dialog_video_manager, 'video versions and extras'),
			('Custom_1102_TextViewer.xml', text_window, 'the full text of a plot'),
			('Custom_1104_Fanart.xml', fanart_window, 'a picture full screen')):
		write(name, build(), about)
	print('ok')
