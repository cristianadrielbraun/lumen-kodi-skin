"""Generates the video library and media windows (rewrite phase 5) from Lumen's components: Kodi's video browser with
three views, programs, playlists, the smart playlist editor and its rule, video information, the
versions / extras manager, and Lumen's full-plot and fanart windows. Run: python3 tools/build_media.py

Like build_dialogs.py (whose helpers it uses), every window is written from Kodi's interface: its XML file name and
the control ids Kodi's code fills and reads, noted in each function's docstring with the source file they come from
(github.com/xbmc/xbmc, branches Omega for Kodi 21 and master for Kodi 22; where Kodi 22 adds an id it says so).

A media window is a page as the settings' sections are (build_pages.py): where it is and how many items, the folder's name, the
options in a line, the items under them in one of three views: a list with the focused item's picture and details beside it, a wall of
posters and one of wide pictures, both over the focused item's fanart. The cards are Home's (masks, ring, shadow and zoom of
Includes_Lumen.xml).
"""
from build_dialogs import (E, Comment, write, moving, tells_folder, folder_way, new_folder, control, box, use, vis, label, image, pill, item_icon, is_pov, POV_PICTURE, POV_WIDE, POV_BACKDROP, pill_button, buttons_row, text_column, column,
                           column_opening, column_title, veil, WIDE_X, WIDE_W, LITE, SCREEN_W)
from build_pages import (beside, plot as text_h, pill_line, round_pill, row_look, side_toggle, dims, variable, ROWS_Y, ROWS_W, PILLS_Y, BESIDE_X, BESIDE_W,
                         CLOCK, DOT, STILL, INVALID, background, long_name, comes, tv_leaves, over_page)

ENABLED = 'Control.IsEnabled(%d)'
ROW, ROWS_SHOWN = 80, 9  # a list's rows: a pill 76 high and the gap to the next one
WALL_Y = ROWS_Y - 16  # where a wall of cards starts: a card's picture is 20 px in, for its shadow and its zoom
CARD_BACK = 'FF1E1E23'  # behind a card's picture, or its icon when it has none


# --- Pieces --------------------------------------------------------------------------------------------------------

def opt(id, text=None, cond=None, *more):
	"""An option of a media window: a pill in the line over its items."""
	return round_pill(id, text, vis(cond), *more, pad=30, min_=110)


def opt_toggle(id, text, cond=None, *more):
	"""An option that Kodi marks on or off (SET_CONTROL_SELECTED): with a check when on."""
	return round_pill(id, text, vis(cond), *more, on=True, pad=30, min_=110)


def sort_options():
	"""View, sort by, sort order (CGUIMediaWindow: 2, 3, 4; Kodi labels 2 and 3 'View: List', 'Sort by: Name', and
	disables 3 and 4 when there is nothing to choose)."""
	return [opt(2), opt(3, None, ENABLED % 3),
	        opt(4, '$VAR[L_SortOrder]', ENABLED % 4)]


def filters():
	"""Kodi's filter: 19 asks for a text (where Kodi can only look for one); in a library, its filter window (genre, year, rating...: 19
	never opens that one), with a check while it leaves something out."""
	return [opt(19, '$LOCALIZE[587]', '[Container.CanFilter | Container.Filtered] + !Container.CanFilterAdvanced'),
	        opt_toggle(9019, '$LOCALIZE[587]', 'Container.CanFilterAdvanced', E('onclick', 'Action(filter)'), E('usealttexture', 'Container.Filtered'))]


def page_head(crumbs, title, width=SCREEN_W - 80):
	"""The top of a page: where it is, what it is called, the time."""
	return [label(40, 48, 1300, 40, 'L_Header', 'lumen_text_dim', crumbs), CLOCK, label(40, 114, width, 96, 'L_Title', 'lumen_text', title)]


def media_page(title, opts, views, *more, views_ids='50,51,52', walls=(51, 52), crumbs='$VAR[L_MediaCrumbs]', default=50, hidden=(12,), folders=None, key=None, tv=False):
	"""A media window. walls: its views of cards, over the focused item's fanart (in a list the fanart is beside it). hidden: labels Kodi
	fills (12: how many items) and crumbs reads: Kodi's id, out of sight. folders: the window's name for Kodi, when it has folders: what is new in one moves
	(build_dialogs.py FOLDERS_OF). key: a name for one that has none. tv: it is one of live TV's (build_pages.py TV_PAGES)."""
	(crumb, clock, name), before, after = page_head(crumbs, title), [], []
	in_, fades_, light = comes(folders or key, folders if tv else None)
	rows, words = [], []
	if folders:
		before, after = folder_way(folders)
		rows, words = [new_folder(folders)], [new_folder(folders, 'L_FolderFades')]
	# Kodi asks each view for its own condition only: they stay beside the groups
	views = [moving(v, *rows, in_, light=[*rows, light]) if v.attrs.get('id') in [int(i) for i in views_ids.split(',')] else control('group', *(() if getattr(v, 'stays', False) else rows), in_, v) for v in views]
	head = [clock, control('group', *words, fades_, crumb), control('group', *words, in_, name)]
	fan = 'Container.ListItem.Art(fanart)'
	in_wall = ' | '.join('Control.IsVisible(%d)' % w for w in walls)
	return E('window',
	         E('defaultcontrol', default), E('menucontrol', 9000), *tells_folder(folders or key), *(tv_leaves() if tv else ()), E('views', views_ids),
	         E('controls', control('group', use('L_Covered', by='$EXP[L_OverPage]'),  # Kodi's info page over it
	           background(),
	           # as Home's backdrop (Includes_Lumen.xml), whatever its size there: a wall of cards lies over it
	           control('group', vis('[%s] + !%s' % (in_wall, LITE)), fades_, use('L_BackdropPicture', art='$VAR[L_VideosBackdrop]' if folders == 'videos' else '$INFO[%s]' % fan, left='480', top='0', width='1440', height='810', mask='bd_large.png')) if walls else None,
	           *[control('label', *box(0, 0, 1, 1), vis('false'), id=i) for i in hidden],
	           *before, *head, control('group', in_, pill_line(9000, default, *opts)) if opts else None, *views, *[control('group', in_, m) for m in more], *after)))


# --- Views ---------------------------------------------------------------------------------------------------------

def watched_marks(x, y, w, h):
	"""On a card: a tick when watched, a thin bar of how far it was played."""
	return [image(x + w - 70, y + 2, 68, 68, 'lumen/badge_check.png', None, None, 'Integer.IsGreater(ListItem.PlayCount,0)'),
	        control('progress', *box(x + 12, y + h - 18, w - 24, 6), E('info', 'ListItem.PercentPlayed'),
	                E('texturebg', 'lumen/bar.png', border='3', colordiffuse='80000000'),
	                E('midtexture', 'lumen/bar.png', border='3', colordiffuse='FFFFFFFF'),
	                vis('Integer.IsGreater(ListItem.PercentPlayed,0)'))]


def still(id, *controls):
	"""controls, away while list `id` keeps scrolling (a held key). For long texts of the focused item: Kodi breaks them
	into lines again for every item passed, which takes longer than a frame on a slow box, and nobody can read them."""
	return control('group', vis('!Container(%d).Scrolling' % id),
	               E('animation', 'Visible', effect='fade', start='0', end='100', time='160', condition='!' + LITE), *controls)


def list_of(id, content, *more, x=40, y=ROWS_Y, w=ROWS_W, n=ROWS_SHOWN, row=ROW, page=60, up=9000):
	"""A page's rows, drawn by content(on): the focused one a white pill, a grey one while the focus is elsewhere."""
	has = 'Control.HasFocus(%d)' % id
	return control('list', *box(x, y, w, n * row), E('orientation', 'vertical'), E('onup', up) if up else None, E('pagecontrol', page), use('L_Scroll', time='200'), *more,
	               E('itemlayout', *content(False), height=row, width=w),
	               E('focusedlayout', pill(0, 0, w, row - 4, 'lumen_focus', has), pill(0, 0, w, row - 4, 'lumen_soft', '!' + has),
	                 control('group', vis(has), *content(True)), control('group', vis('!' + has), *content(False)), height=row, width=w), id=id)


def scroll_bar(of, x=1300, y=ROWS_Y, n=ROWS_SHOWN, row=ROW, id=60):
	return use('L_ScrollBar', of=str(of), id=str(id), left=str(x), top=str(y + 4), height=str(n * row - 12))


def view_list(id=50, art='wide', facts='$VAR[L_MediaFacts]', plot=None, row_extra=None, drawn='$VAR[L_MediaDrawing]', name=None):
	"""List (Kodi 535): rows, and beside them the focused item's picture, name, details and plot; for a folder that has no picture, the
	window's drawing. art: 'wide' (fanart, landscape, an episode's still), 'square' (covers, games, pictures: the item's thumb) or
	'programme' (what is on a channel now). facts and plot: the lines under the name. row_extra(on, w): what is in a row."""
	li = 'Container(%d).ListItem' % id

	def content(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		if row_extra:
			return row_extra(on, ROWS_W)
		return [item_icon(28, 12, 52, 52, on, picture='$VAR[L_MediaIcon]'), *long_name(on, 104, 0, ROWS_W - 104 - 400, 76, 'L_MenuFocus' if on else 'L_Menu', text, '$VAR[L_FileName]'),
		        label(ROWS_W - 390, 0, 310, 76, 'L_Meta', dim, '$INFO[ListItem.Label2]', None, 'right', STILL),
		        image(ROWS_W - 64, 24, 28, 28, 'lumen/tick.png', text, None, 'Integer.IsGreater(ListItem.PlayCount,0)')]
	lst = list_of(id, content, E('onright', 'noop'), E('viewtype', 'list', label='535'))
	wide = '[!String.IsEmpty({0}.Art(fanart)) | !String.IsEmpty({0}.Art(landscape)) | [!String.IsEmpty({0}.Art(thumb)) + [String.IsEqual({0}.DBType,episode) | String.IsEqual({0}.DBType,musicvideo)]]]'.format(li)
	W, H = BESIDE_W, 304 if art != 'square' else 400
	fade = use('L_FadeTime', time='200')
	picture = lambda texture, w, mask, cond: control('image', *box(0, 0, w, H), E('texture', texture, background='true', diffuse='lumen/%s.png' % mask), E('aspectratio', 'scale', scalediffuse='false'), fade, vis(cond))
	kept = lambda texture, cond: control('image', *box(0, 0, W, H), E('texture', texture, background='true'), E('aspectratio', 'keep', align='left', aligny='top'), fade, vis(cond))
	default = '[String.StartsWith(%s.Icon,default) | String.IsEmpty(%s.Icon)]' % (li, li)  # Kodi's own line drawing: it has none
	if art == 'square':
		pictured = '![%s]' % default
		pictures = [picture('$INFO[%s.Icon]' % li, H, 'mask_square', pictured)]
	elif art == 'programme':
		event, pictured = '!String.IsEmpty(%s.EpgEventIcon)' % li, 'true'
		logo = lambda x, y, size, cond: control('image', *box(x, y, size, size), E('texture', '$INFO[%s.Icon]' % li, background='true'), E('aspectratio', 'keep'), vis(cond))
		pictures = [picture('$INFO[%s.EpgEventIcon]' % li, W, 'mask_landscape', event),
		            control('image', *box(0, 0, W, H), E('texture', 'lumen/white.png', diffuse='lumen/mask_landscape.png', colordiffuse=CARD_BACK), vis('!' + event)),
		            logo(20, 20, 80, event), logo((W - 160) // 2, (H - 160) // 2, 160, '!' + event)]
	else:
		pictured = '![%s + !%s]' % (default, wide)
		pictures = [picture('$VAR[L_MediaWide]', W, 'mask_landscape', wide), kept('$INFO[%s.Icon]' % li, '!%s + !%s' % (wide, default))]
	# without a picture the drawing is there, and the texts move up to where it ends
	up = [] if pictured == 'true' or H == 304 else [E('animation', 'Conditional', effect='slide', end='0,%d' % (304 - H), time='1', condition=default)]
	shown = 'Control.IsVisible(%d)' % id
	lines = 9 if H == 304 else 6
	drawing_ = control('group', vis('%s + !%s' % (shown, pictured)), E('animation', 'Visible', effect='fade', start='0', end='100', time='180', condition='!' + LITE), *beside(drawn))
	drawing_.stays = True  # the same for most folders
	details = [drawing_ if pictured != 'true' else None,
	           control('group', *box(BESIDE_X, ROWS_Y + 4), vis('%s + !%s.IsParentFolder' % (shown, li)),
	                   control('group', vis(pictured), *pictures) if pictured != 'true' else control('group', *pictures),
	                   control('group', *box(0, H + 14), *up,
	                           label(0, 0, W, 44, 'L_MenuFocus', 'lumen_text', name or '$VAR[L_MediaName]', None, None, STILL),
	                           label(0, 44, W, 36, 'L_Meta', 'CCFFFFFF', facts),
	                           still(id, control('textbox', *box(0, 90, W, text_h(lines)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('label', plot or '$INFO[%s.Plot]' % li),
	                                             E('autoscroll', '!System.IdleTime(60)', delay='8000', time='3000', repeat='8000')))))]
	return [lst, scroll_bar(id), *[d for d in details if d is not None]]


def wall(id, across, down, w, h, card, ring_, shadow, zoom_at, view, iw, ih, *more, shown='Integer.IsGreater(Container(%d).NumAllItems,0)'):
	"""A wall of cards of w x h, `across` in a row and `down` rows: card(on) draws one. The focused one as Home's: it grows a little, a
	shadow under it, and the wall's ring slides to it (Includes_Lumen.xml L_GlideRing). shown: the wall has cards."""
	return [control('panel', *box(20, WALL_Y, iw * across + 24, ih * down), E('orientation', 'vertical'), E('onup', 9000),
	                E('pagecontrol', 60), E('scrolltime', 240, tween='cubic', easing='out'), E('preloaditems', 2),
	                E('viewtype', view[0], label=str(view[1])), *more,
	                E('itemlayout', *card(False), height=ih, width=iw),
	                E('focusedlayout', control('group', use('L_CardGlide', zoom='105', center=zoom_at), use('L_CardShadow', id=str(id), w=str(w + 80), h=str(h + 80), texture=shadow), *card(True)), height=ih, width=iw), id=id),
	        use('L_GlideRing', wall='true', of=str(id), left='20', top=str(WALL_Y), pitch=str(iw), drop=str(ih), w=str(w + 20), h=str(h + 20), texture=ring_, zoom='105', center=zoom_at,
	            shown='Control.HasFocus(%d) + %s' % (id, shown % id))]


def card_picture(w, h, texture, mask, icon):
	"""A card's picture, 20 px in; without one, its icon in the middle. Of the two pictures one has no name and draws nothing (a condition
	on them would be asked for every card in every frame)."""
	size = min(w, h) // 2
	return [control('image', *box(20, 20, w, h), E('texture', 'lumen/white.png', diffuse='lumen/%s.png' % mask, colordiffuse=CARD_BACK)),
	        control('image', *box(20, 20, w, h), E('texture', texture, background='true', diffuse='lumen/%s.png' % mask), E('aspectratio', 'scale', scalediffuse='false')) if texture else None,
	        control('image', *box(20 + (w - size) // 2, 20 + (h - size) // 2, size, size), E('texture', icon, background='true'), E('aspectratio', 'keep'))]


def card_name(y, w, on, text='$VAR[L_FileName]'):
	name = long_name(on, 20, y, w, 36, 'L_Meta', 'lumen_text' if on else 'lumen_text_dim', text)
	return [dims(70, *name)] if on else name


def view_posters(id=51):
	"""Poster (Kodi 20021): eight to a row, two rows, the name under each; folders and add-ons show their icon instead."""
	W, H = 196, 294
	card = lambda on: [*card_picture(W, H, '$INFO[ListItem.Art(poster)]', 'mask_poster', '$VAR[L_IconNoPoster]'), *watched_marks(20, 20, W, H), *card_name(322, W, on)]
	return wall(id, 8, 2, W, H, card, 'ring_poster.png', 'shadow_poster.png', '118,167', ('panel', 20021), 232, 366)


def view_wide(id=52):
	"""Wide (Kodi 539): five to a row, wide pictures (episodes' stills, films' fanart), the name under each."""
	W, H = 336, 189
	card = lambda on: [*card_picture(W, H, '$VAR[L_MediaWideItem]', 'mask_landscape', '$VAR[L_IconNoWide]'), *watched_marks(20, 20, W, H), *card_name(213, W, on)]
	return wall(id, 5, 3, W, H, card, 'ring_landscape.png', 'shadow_landscape.png', '188,114', ('panel', 539), 372, 250)


def view_square(id=53, kept=False, under='$VAR[L_CardUnder]', *more, **how):
	"""Icons (Kodi 536): square cards, seven to a row, two rows, under each its name and a line more (`under`): albums, artists, games,
	pictures, channels. Items without a picture show their icon. kept: pictures of any shape, whole, not cut to a square."""
	W = 240

	def card(on):
		back, picture, icon = card_picture(W, W, None if kept else '$INFO[ListItem.Art(thumb)]', 'mask_square', '$VAR[L_CardIcon]' if kept else '$VAR[L_IconNoThumb]')
		if kept:
			picture = control('image', *box(20, 20, W, W), E('texture', '$VAR[L_CardPicture]', background='true', diffuse='lumen/mask_square.png'), E('aspectratio', 'keep'))
		return [back, picture, icon, *watched_marks(20, 20, W, W), *card_name(276, W, on), label(20, 310, W, 34, 'L_Small', 'lumen_text_dim', under)]
	return wall(id, 7, 2, W, W, card, 'ring_square.png', 'shadow_square.png', '140,140', ('icon', 536), 266, 366, *more, **how)


def three_views():
	return view_list() + view_posters() + view_wide()


# --- Windows -------------------------------------------------------------------------------------------------------

def my_video_nav():
	"""MyVideoNav.xml: Kodi's video browser, the library and add-ons (WINDOW_VIDEO_NAV; GUIWindowVideoNav.cpp on
	GUIMediaWindow.cpp): 2 view, 3 sort by, 4 sort order, 8 search, 10 which items show (Kodi labels it: all,
	watched, unwatched), 12 how many items, 19 filter (Kodi puts the filter text in its label2), 20 update the
	library (disabled in add-ons)."""
	lib = 'String.StartsWith(Container.FolderPath,videodb://)'
	return media_page('$VAR[L_MediaTitle]',
	                  [*sort_options(),
	                   *filters(),
	                   opt(10, None, lib),
	                   opt(8, '$LOCALIZE[137]', lib),
	                   opt(20, '$LOCALIZE[653]', '%s + %s' % (lib, ENABLED % 20))],
	                  three_views(), folders='videos')


def my_programs():
	"""MyPrograms.xml: programs and program add-ons (WINDOW_PROGRAMS; GUIWindowPrograms.cpp): 2, 3, 4, 12 as in every
	media window."""
	return media_page('$VAR[L_MediaTitle]', sort_options(), three_views(), folders='programs')


def my_playlist():
	"""MyPlaylist.xml: the video and the music playlist (WINDOW_VIDEO_PLAYLIST, WINDOW_MUSIC_PLAYLIST;
	GUIWindowVideoPlaylist.cpp, GUIWindowMusicPlaylist.cpp): 12 how many, 20 shuffle (Kodi marks it), 21 save,
	22 clear, 23 play, 24 next and 25 previous (enabled while it plays), 26 repeat (Kodi labels it). One view: a list,
	the item playing now marked."""
	def content(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		return [label(16, 0, 60, 76, 'L_Meta', dim, '$INFO[ListItem.CurrentItem]', None, 'right', vis('!ListItem.IsParentFolder')),
		        image(92, 22, 32, 32, 'lumen/osd_play.png', text, None, 'ListItem.IsPlaying'),
		        *long_name(on, 140, 0, ROWS_W - 140 - 310, 76, 'L_MenuFocus' if on else 'L_Menu', text, '$VAR[L_PlaylistRow]'),
		        label(ROWS_W - 300, 0, 264, 76, 'L_Meta', dim, '$INFO[ListItem.Label2]', None, 'right', STILL)]
	poster = '!String.IsEmpty(Player.Art(poster))'
	art = lambda name, w, h, mask, cond: control('image', *box(0, 0, w, h), E('texture', '$INFO[Player.Art(%s)]' % name, background='true', diffuse='lumen/%s.png' % mask),
	                                             E('aspectratio', 'scale', scalediffuse='false'), vis(cond))
	now = control('group', *box(BESIDE_X, ROWS_Y + 4), vis('Player.HasMedia'),
	              art('poster', 267, 400, 'mask_poster', poster), art('thumb', 400, 400, 'mask_square', '!' + poster),
	              # without a picture, a card with what it is
	              control('group', vis('String.IsEmpty(Player.Art(thumb)) + !%s' % poster), control('image', *box(0, 0, 400, 400), E('texture', 'lumen/white.png', diffuse='lumen/mask_square.png', colordiffuse=CARD_BACK)),
	                      *[image(120, 120, 160, 160, 'Default%s.png' % name, 'B0FFFFFF', None, cond) for name, cond in (('Audio', 'Window.IsActive(musicplaylist)'), ('Video', '!Window.IsActive(musicplaylist)'))]),
	              label(0, 414, BESIDE_W, 36, 'L_Meta', 'CCFFFFFF', '$LOCALIZE[13350]'),
	              control('label', *box(0, 450, BESIDE_W, 76), E('font', 'L_MenuFocus'), E('textcolor', 'lumen_text'), E('wrapmultiline', 'true'), E('label', '$INFO[Player.Title]')),
	              label(0, 530, BESIDE_W, 36, 'L_Meta', 'lumen_text_dim', '$INFO[MusicPlayer.Artist]'),
	              control('progress', *box(0, 580, BESIDE_W, 8), E('info', 'Player.Progress'), E('texturebg', 'lumen/bar.png', border='3', colordiffuse='33FFFFFF'), E('midtexture', 'lumen/bar.png', border='3', colordiffuse='lumen_text')),
	              label(0, 600, BESIDE_W, 36, 'L_Meta', 'lumen_text_dim', '$INFO[Player.Time]$INFO[Player.Duration, / ]'))
	return media_page('$VAR[L_PlaylistTitle]',
	                  [opt(23, '$LOCALIZE[208]', ENABLED % 23), opt_toggle(20, '$LOCALIZE[191]', ENABLED % 20),
	                   opt(26, None, ENABLED % 26), opt(25, '$LOCALIZE[210]', 'Player.HasMedia + ' + ENABLED % 25),
	                   opt(24, '$LOCALIZE[209]', 'Player.HasMedia + ' + ENABLED % 24),
	                   opt(21, '$LOCALIZE[190]', ENABLED % 21), opt(22, '$LOCALIZE[192]', ENABLED % 22)],
	                  [list_of(50, content, E('viewtype', 'list', label='535')), scroll_bar(50), control('group', vis('!Player.HasMedia'), *beside('lumen/settings/playlist_art.png')), now],
	                  views_ids='50', walls=(), crumbs='$VAR[L_PlaylistOf]$INFO[Control.GetLabel(12),%s]' % DOT, key='playlist')


def my_favourites():
	"""MyFavourites.xml: the favourites window (WINDOW_FAVOURITES, a media window: xbmc/favourites/GUIWindowFavourites.cpp,
	xbmc/windows/GUIMediaWindow.cpp). Kodi needs only its view, a container listed in <views>; 12 how many. Lumen: a wall of cards."""
	some = 'Integer.IsGreater(Container(50).NumItems,0)'
	# with none, Kodi puts a '..' in it: out of sight, as a view that is not visible never gets its items
	away = E('animation', 'Conditional', effect='fade', start='100', end='0', time='0', condition='!' + some)
	return media_page('$LOCALIZE[1036]', [], view_square(50, True, '$INFO[ListItem.Label2]', away, shown='Integer.IsGreater(Container(%d).NumItems,0)'),
	                  label(40, 232, 900, 40, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[31153]', None, None, vis(some)),
	                  control('group', vis('!' + some), *beside('lumen/settings/favourites_art.png'), control('label', *box(40, ROWS_Y + 16, 1100, 90), E('font', 'L_Menu'), E('textcolor', 'lumen_text_dim'), E('wrapmultiline', 'true'), E('label', '$LOCALIZE[31154]'))),
	                  views_ids='50', walls=(), crumbs='$INFO[Control.GetLabel(12)]', key='favourites')


def smart_playlist_editor():
	"""SmartPlaylistEditor.xml (WINDOW_DIALOG_SMART_PLAYLIST_EDITOR; GUIDialogSmartPlaylistEditor.cpp): 2 heading,
	10 the rules (its first row 'New rule...' adds one), 12 name, 13 add, 14 remove, 15 edit a rule, 16 how rules
	combine, 17 limit, 18 order by, 19 order direction, 22 type, 23 group by, 24 mixed (Kodi marks it), 25 which items
	(Kodi 22 only: on Kodi 21 it never gets a value and stays hidden), 20 OK, 21 Cancel. Kodi puts each value in the
	button's label2."""
	(x, w), (rx, rw), top, n = (40, 888), (980, 888), 292, 8  # two columns, as the file manager's
	row = lambda id, text, *more: control('button', *row_look(w), E('label', text), *more, id=id)
	settings = control('grouplist', *box(x, top, w, n * ROW - 4), E('itemgap', 4), E('pagecontrol', 61), E('onright', 10), E('onup', 9001), E('ondown', 9001),
	                   row(22, '$LOCALIZE[467]'), row(12, '$LOCALIZE[21433]'), row(16, '$LOCALIZE[21424]'),
	                   row(17, '$LOCALIZE[21427]'), row(18, '$LOCALIZE[21429]'), row(19, '$LOCALIZE[580]'),
	                   row(23, '$LOCALIZE[21458]'), side_toggle(24, '[CAPITALIZE]$LOCALIZE[21459][/CAPITALIZE]', width=w, height=76),
	                   row(25, '$LOCALIZE[16102]', vis('!String.IsEmpty(Control.GetLabel(25).index(1))')), id=9000)

	def rule(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		return [label(36, 0, rw - 72, 76, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'), label(rw - 300, 0, 264, 76, 'L_Meta', dim, '$INFO[ListItem.Label2]', None, 'right', STILL)]
	head = lambda x, text: label(x, 232, 860, 44, 'L_Header', 'lumen_text', text)
	return E('window', E('defaultcontrol', 22), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         *over_page('smartplaylist', [background()], label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[559]'), CLOCK,
	           control('label', *box(40, 114, 1500, 96), E('font', 'L_Title'), E('textcolor', 'lumen_text'), E('aligny', 'center'), id=2),
	           head(x, '$LOCALIZE[128]'), settings, scroll_bar(9000, x + w + 12, top, n, id=61),
	           head(rx, '$LOCALIZE[21422]'), list_of(10, rule, E('onleft', 9000), E('ondown', 9002), x=rx, y=top, w=rw, n=n, up=9002), scroll_bar(10, rx + rw + 12, top, n),
	           buttons_row(9001, x, 976, w, [pill_button(20, '$LOCALIZE[186]'), pill_button(21, '$LOCALIZE[222]')], E('onup', 9000), E('ondown', 9000), E('onright', 9002), align='left'),
	           buttons_row(9002, rx, 976, rw, [pill_button(15, '$LOCALIZE[21435]', ENABLED % 15), pill_button(14, '$LOCALIZE[1210]', ENABLED % 14)],
	                       E('onup', 10), E('ondown', 10), E('onleft', 9001), align='left')),
	         type='dialog')


def smart_playlist_rule():
	"""SmartPlaylistRule.xml (WINDOW_DIALOG_SMART_PLAYLIST_RULE; GUIDialogSmartPlaylistRule.cpp): 15 the field and
	16 the operator (Kodi labels both), 17 the value (an edit; Kodi sets its kind and disables it for yes / no fields),
	20 browse for a value, 18 OK, 19 Cancel."""
	w = WIDE_W
	row = lambda id: control('button', *row_look(w), id=id)
	fields = control('grouplist', *box(0, 252, w, 3 * ROW), E('itemgap', 4), E('onup', 9001), E('ondown', 9001),
	                 row(15), row(16), control('edit', *row_look(w), INVALID, E('hinttext', '$LOCALIZE[21420]'), id=17), id=9000)
	return E('window', E('defaultcontrol', 15), E('onunload', 'Skin.TimerStart(lumen_let_go)'), column_opening(),
	         E('controls', veil(), column(
	           column_title(48, None, '$LOCALIZE[21421]', w), label(28, 180, w - 56, 40, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[21422]'), fields,
	           buttons_row(9001, 0, 252 + 3 * ROW + 20, w, [pill_button(18, '$LOCALIZE[186]'), pill_button(20, '$LOCALIZE[1024]', ENABLED % 20), pill_button(19, '$LOCALIZE[222]')],
	                       E('onup', 9000), E('ondown', 9000), align='left'), x=WIDE_X)),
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
	head = [control('image', *box(40, 80, 640, 200), E('texture', '$INFO[ListItem.Art(clearlogo)]', background='true'),
	                E('aspectratio', 'keep', align='left', aligny='bottom'), vis(logo)),
	        control('textbox', *box(40, 120, 1000, 160), E('font', 'L_PageTitle'), E('textcolor', 'lumen_text'),
	                E('aligny', 'bottom'), E('label', '$INFO[ListItem.Title]'), vis('!' + logo)),
	        label(40, 296, 1100, 40, 'L_Meta', 'lumen_text', '$VAR[L_InfoFacts]'),
	        label(40, 336, 1100, 40, 'L_Meta', 'lumen_text_dim', '$INFO[ListItem.Genre]$INFO[ListItem.Director,  •  ]'),
	        control('textbox', *box(40, 392, 1000, 172), E('font', 'L_Plot'), E('textcolor', 'lumen_text'),
	                E('autoscroll', '!System.IdleTime(60)', delay='10000', time='3000', repeat='10000'), id=4)]
	# hidden from sight: Kodi sets the thumbnail here (3) and reads it back when the art changes
	thumb = control('image', *box(0, 0, 1, 1), E('texture', ''), vis('false'), id=3)

	def b(id, text, cond=None):
		return pill_button(id, text, cond, E('ondown', 50))
	buttons = control('grouplist', *box(40, 596, 1840, 64), E('orientation', 'horizontal'), E('itemgap', 16),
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
	people = control('list', *box(24, 700, 1896, CH + 100), E('orientation', 'horizontal'), E('onup', 9000),
	                 E('scrolltime', 200, tween='cubic', easing='out'), E('preloaditems', 2),
	                 E('itemlayout', *person(False), height=CH + 100, width=CW + 24),
	                 E('focusedlayout', *person(True),
	                   control('image', *box(6, 6, CW + 20, CH + 20), E('texture', 'lumen/ring_poster.png'), vis(has)),
	                   height=CH + 100, width=CW + 24), id=50)
	return E('window', E('defaultcontrol', 8, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         *over_page('info', back, *head, thumb, buttons, people,
	           CLOCK),
	         type='dialog')


def dialog_video_manager():
	"""DialogVideoManager.xml: a film's versions or extras (WINDOW_DIALOG_MANAGE_VIDEO_VERSIONS and _EXTRAS;
	GUIDialogVideoManager*.cpp): 2 the title (Kodi sets it), 50 the versions or extras, 21 play, 26 remove, 27 choose
	art; versions: 22 add, 24 rename, 25 set as default, 29 ungroup (Kodi 22 only); extras: 23 add, 28 rename. Kodi
	disables what does not apply."""
	versions, extras = 'Window.IsActive(managevideoversions)', 'Window.IsActive(managevideoextras)'
	do = lambda id, text, cond=None: control('button', *row_look(BESIDE_W), E('label', text), vis(cond), id=id)

	def content(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		return [item_icon(28, 12, 84, 84, on), *[label(136, 10, ROWS_W - 172, h, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]', None, None, vis(cond))
		                                         for h, cond in ((48, '!String.IsEmpty(ListItem.Label2)'), (88, 'String.IsEmpty(ListItem.Label2)'))],
		        label(136, 56, ROWS_W - 172, 36, 'L_Meta', dim, '$INFO[ListItem.Label2]', None, None, STILL)]
	row, n = 112, 6
	# from the list Kodi takes the focus back at once after Up and Down (OnAction): what to do with a version is beside it, not over it
	return E('window', E('defaultcontrol', 50), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         *over_page('versions', [background()], label(40, 48, 1300, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[3]'), CLOCK,
	           control('label', *box(40, 114, 1840, 96), E('font', 'L_Title'), E('textcolor', 'lumen_text'), E('aligny', 'center'), id=2),
	           list_of(50, content, E('onright', 9000), E('onleft', 9000), y=PILLS_Y + 20, n=n, row=row, up=None), scroll_bar(50, y=PILLS_Y + 20, n=n, row=row),
	           control('grouplist', *box(BESIDE_X, PILLS_Y + 20, BESIDE_W, 8 * ROW - 4), E('itemgap', 4), E('onleft', 50), E('onright', 50),
	                   do(21, '$LOCALIZE[208]'), do(22, '$LOCALIZE[40014]', versions), do(23, '$LOCALIZE[40015]', extras),
	                   do(24, '$LOCALIZE[118]', versions), do(28, '$LOCALIZE[118]', extras), do(25, '$LOCALIZE[40023]', versions),
	                   do(29, '$LOCALIZE[40043]', versions + ' + !String.IsEmpty(Control.GetLabel(29))'), do(27, '$LOCALIZE[13511]'), do(26, '$LOCALIZE[1210]'), id=9000)),
	         type='dialog')


def text_window():
	"""Custom_1102_TextViewer.xml: Lumen's full-text window (the whole plot). Opened with ActivateWindow(1102) after
	setting Window(Home).Property(lumen.text) and lumen.text.title; without them it shows the current item's title and
	plot (what the old music and live TV information windows rely on until phase 6)."""
	return E('window', E('defaultcontrol', 61, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'), column_opening(),
	         E('onunload', 'ClearProperty(lumen.text,home)'), E('onunload', 'ClearProperty(lumen.text.title,home)'),
	         E('controls', veil(), *text_column('$VAR[L_TextTitle]', None, '$VAR[L_TextBody]', 600, 61)),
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
	# the window's own name, by which it is open: System.CurrentWindow becomes a dialog's when one opens over it
	names = (('music', 10502), ('pictures', 10002), ('games', 10821), ('programs', 10001), ('videos', 10025))
	v.append(variable('L_MediaWindow', *[('$LOCALIZE[%d]' % n, 'Window.IsActive(%s)' % w) for w, n in names[:-1]], ('$LOCALIZE[%d]' % names[-1][1], None)))
	root = ' | '.join(['String.IsEmpty(Container.FolderName)', *['[Window.IsActive(%s) + String.IsEqual(Container.FolderName,$LOCALIZE[%d])]' % x for x in names]])
	v.append(variable('L_MediaTitle', ('$INFO[Container.FolderName]', '!String.IsEmpty(Container.FolderName)'), ('$VAR[L_MediaWindow]', None)))
	v.append(variable('L_MediaCrumbs', ('$INFO[Control.GetLabel(12)]', root), ('$VAR[L_MediaWindow]$INFO[Control.GetLabel(12),%s]' % DOT, None)))
	# a folder without a picture: its window's drawing (setting_art.py), and its name only when there is more to say of it
	v.append(variable('L_MediaDrawing', *[('lumen/settings/%s_art.png' % art, 'Window.IsActive(%s)' % w) for w, art in (('music', 'music'), ('pictures', 'pictures'), ('games', 'games'), ('programs', 'addons'))],
	                  ('lumen/settings/videos_art.png', None)))
	v.append(variable('L_MediaName', (' ', 'String.StartsWith(%s.Icon,default) + String.IsEmpty(%s.Plot)' % (li, li)), ('$INFO[%s.Label]' % li, None)))
	# '45 min' under an hour, '1 h 40 min' from one
	for name, item in (('L_RunTime', 'ListItem'), ('L_RunTimeFocused', 'Container.ListItem')):
		v.append(E('variable', E('value', '$INFO[%s.Duration(m)]' % item, condition='String.IsEqual(%s.Duration(h),0)' % item),
		           E('value', '$INFO[%s.Duration(h),, h]$INFO[%s.Duration(m), ]' % (item, item)), name=name))
	v.append(E('variable', E('value', '$LOCALIZE[585]', condition='Container.SortDirection(descending)'),
	           E('value', '$LOCALIZE[584]'), name='L_SortOrder'))
	# the focused item's wide picture (list view's details)
	pov = 'String.IsEqual(%s.Property(Addon.ID),plugin.video.pov)'  # not by its icon: a film in POV's folders may have that
	v.append(E('variable', E('value', POV_WIDE, condition=pov % li), *[E('value', '$INFO[%s.Art(%s)]' % (li, a), condition='!String.IsEmpty(%s.Art(%s))' % (li, a))
	                         for a in ('fanart', 'landscape')],
	           E('value', '$INFO[%s.Art(thumb)]' % li,
	             condition='String.IsEqual(%s.DBType,episode) | String.IsEqual(%s.DBType,musicvideo)' % (li, li)),
	           name='L_MediaWide'))
	v.append(variable('L_VideosBackdrop', (POV_BACKDROP, pov % 'Container.ListItem'), ('$INFO[Container.ListItem.Art(fanart)]', None)))  # behind the walls of cards
	# a card's wide picture (wide view): episodes their still, the rest their landscape or fanart
	v.append(E('variable', E('value', POV_WIDE, condition='%s + !String.IsEmpty(ListItem.Art(fanart))' % pov % 'ListItem'),
	           E('value', '$INFO[ListItem.Art(thumb)]', condition='String.IsEqual(ListItem.DBType,episode) + !String.IsEmpty(ListItem.Art(thumb))'),
	           *[E('value', '$INFO[ListItem.Art(%s)]' % a, condition='!String.IsEmpty(ListItem.Art(%s))' % a)
	             for a in ('landscape', 'fanart')],
	           name='L_MediaWideItem'))
	# the icon of a card without the view's picture (posters, wide, square)
	for name, art in (('L_IconNoPoster', '!String.IsEmpty(ListItem.Art(poster))'),
	                  ('L_IconNoThumb', '!String.IsEmpty(ListItem.Art(thumb))'),
	                  ('L_IconNoWide', '!String.IsEmpty(ListItem.Art(landscape)) | !String.IsEmpty(ListItem.Art(fanart)) | '
	                                   '[String.IsEqual(ListItem.DBType,episode) + !String.IsEmpty(ListItem.Art(thumb))]')):
		v.append(variable(name, (POV_PICTURE, '![%s] + %s' % (art, is_pov('ListItem'))), ('$INFO[ListItem.Icon]', '![%s]' % art)))
	v.append(variable('L_MediaIcon', (POV_PICTURE, is_pov('ListItem')), ('$INFO[ListItem.Icon]', None)))  # a row's
	# the details line under the focused item: 2021  •  1 h 40 min  •  PG-13  •  7.4
	v.append(E('variable', E('value', '$INFO[%s.Year]$VAR[L_RunTimeFocused,  •  , min]'
	                                  '$INFO[%s.Mpaa,  •  ]$INFO[%s.Rating,  •  ★ ]' % ((li,) * 3),
	                         condition='!String.IsEmpty(%s.Year)' % li),
	           E('value', '$INFO[%s.Label2]' % li), name='L_MediaFacts'))
	v.append(E('variable', E('value', '$LOCALIZE[10500]', condition='Window.IsActive(musicplaylist)'),
	           E('value', '$LOCALIZE[559]'), name='L_PlaylistTitle'))
	v.append(variable('L_PlaylistOf', ('$LOCALIZE[2]', 'Window.IsActive(musicplaylist)'), ('$LOCALIZE[3]', None)))
	v.append(variable('L_PlaylistRow', ('$LOCALIZE[31149]', 'ListItem.IsParentFolder'), ('$INFO[ListItem.Label]', None)))  # Kodi's '..', the only row of an empty one
	v.append(Comment('Video information: S2 · E5  •  2021  •  1 h 40 min  •  PG-13  •  ★ 7.4'))
	v.append(E('variable', E('value', '$INFO[ListItem.Season,S, · ]$INFO[ListItem.Episode,E,  •  ]$INFO[ListItem.Premiered]'
	                                  '$VAR[L_RunTime,  •  , min]$INFO[ListItem.Rating,  •  ★ ]',
	                         condition='String.IsEqual(ListItem.DBType,episode)'),
	           E('value', '$INFO[ListItem.Year]$VAR[L_RunTime,  •  , min]'
	                      '$INFO[ListItem.Mpaa,  •  ]$INFO[ListItem.Rating,  •  ★ ]'), name='L_InfoFacts'))
	# a square card: its picture, or Kodi's own drawing in the middle; the line under its name
	v.append(variable('L_CardPicture', ('$INFO[ListItem.Icon]', '!String.StartsWith(ListItem.Icon,default)')))
	v.append(variable('L_CardIcon', ('$INFO[ListItem.Icon]', 'String.StartsWith(ListItem.Icon,default)')))
	v.append(variable('L_CardUnder', ('$INFO[ListItem.Artist]', '!String.IsEmpty(ListItem.Artist)'), ('$INFO[ListItem.Title]', '!String.IsEmpty(ListItem.ChannelName)'), ('$INFO[ListItem.Label2]', None)))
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
			('MyFavourites.xml', my_favourites, 'the favourites'),
			('SmartPlaylistEditor.xml', smart_playlist_editor, 'the smart playlist editor'),
			('SmartPlaylistRule.xml', smart_playlist_rule, "a smart playlist's rule"),
			('DialogVideoInfo.xml', dialog_video_info, 'video information'),
			('DialogVideoManager.xml', dialog_video_manager, 'video versions and extras'),
			('Custom_1102_TextViewer.xml', text_window, 'the full text of a plot'),
			('Custom_1104_Fanart.xml', fanart_window, 'a picture full screen')):
		write(name, build(), about)
	print('ok')
