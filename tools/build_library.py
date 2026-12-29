"""Generates the music, pictures, live TV and games windows (rewrite phase 6) from Lumen's components: the browsers
(the media window of build_media.py with the views that suit each), the TV guide, their information dialogs, the
live TV dialogs, and the music, picture and game players' screens. Run: python3 tools/build_library.py

As in build_dialogs.py and build_media.py, every window is written from Kodi's interface: its XML file name and the
control ids Kodi's code fills and reads, noted in each function's docstring with the source file they come from
(github.com/xbmc/xbmc, branches Omega for Kodi 21 and master for Kodi 22; where only one of them has an id it says so).
"""
from build_dialogs import (E, Comment, write, copies, moving, tells_folder, folder_way, new_folder, heading_height, control, box, item_icon, use, vis, fades, label, image, pill, pill_button,
                           buttons_row, column, column_opening, column_title, veil, veil_side, WIDE_X, WIDE_W, LITE,
                           SCREEN_W, SCREEN_H)
from build_media import (media_page, opt, opt_toggle, filters, sort_options, still, view_list, view_square, view_wide, list_of, scroll_bar, background, page_head, ENABLED)
from build_pages import (row_look, side_toggle, variable, pill_line, plot as text_h, ROW, SETTINGS_ROW, INVALID, ROWS_Y, CLOCK, DOT, STILL, long_name, comes, tv_leaves, tv_light_was, over_page)
from build_player import disc, osd_pill, play_pause_disc, scrub_bar

ROW_H = SETTINGS_ROW  # a list's row, with the gap to the next one


# --- Music, pictures, games ----------------------------------------------------------------------------------------

def my_music_nav():
	"""MyMusicNav.xml: Kodi's music browser, the library and add-ons (WINDOW_MUSIC_NAV; GUIWindowMusicNav.cpp on
	GUIWindowMusicBase.cpp and GUIMediaWindow.cpp): 2 view, 3 sort by, 4 sort order, 8 search (Kodi puts what was
	searched in its label2), 12 how many items, 16 party mode (Kodi marks it), 19 filter, 20 update the library
	(disabled in add-ons). Two views: the list with the focused item's cover and details, and square covers."""
	lib = 'String.StartsWith(Container.FolderPath,musicdb://)'
	return media_page('$VAR[L_MediaTitle]',
	                  [*sort_options(),
	                   *filters(),
	                   opt(8, '$LOCALIZE[137]', lib),
	                   opt_toggle(16, '$LOCALIZE[589]', lib),
	                   opt(20, '$LOCALIZE[653]', '%s + %s' % (lib, ENABLED % 20))],
	                  view_list(50, 'square', '$VAR[L_MusicFacts]', '$VAR[L_MusicPlot]') + view_square(), views_ids='50,53', walls=(53,), folders='music')


def my_music_playlist_editor():
	"""MyMusicPlaylistEditor.xml (WINDOW_MUSIC_PLAYLIST_EDITOR; GUIWindowMusicPlaylistEditor.cpp): 50 the music to
	add from and 12 its count, 100 the playlist and 101 its count, 6 open a playlist, 7 save, 8 clear. Two columns,
	like the file manager: the one without the focus fades back."""
	W, N, top = 888, 8, 376
	cols = []
	for side, (x, lst, count, other, head) in enumerate(((40, 50, 12, 100, '$VAR[L_AddMusicFrom]'), (980, 100, 101, 50, '$LOCALIZE[559]'))):
		has, away = 'Control.HasFocus(%d)' % lst, 'Control.HasFocus(%d)' % other

		def row(on):
			text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
			return [item_icon(14, 14, 48, 48), *long_name(on, 84, 0, W - 84 - 230, 76, 'L_MenuFocus' if on else 'L_Menu', text, '$VAR[L_FileName]'),
			        label(W - 220, 0, 184, 76, 'L_Meta', dim, '$INFO[ListItem.Label2]', None, 'right', STILL)]
		cols += [label(x, 322, W - 310, 40, 'L_Header', 'lumen_text', head, None, None, vis(has)), label(x, 322, W - 310, 40, 'L_Header', 'lumen_text_dim', head, None, None, vis('!' + has)),
		         label(x + W - 300, 322, 300, 40, 'L_Meta', 'lumen_text_dim', '', count, 'right'),
		         control('group', *[E('animation', 'Conditional', effect='fade', start='100', end='40', time=time, condition='%s + %s%s' % (away, no, LITE)) for time, no in (('160', '!'), ('1', ''))],
		                 list_of(lst, row, E('onleft' if side else 'onright', other), E('onright' if side else 'onleft', 'noop'), x=x, y=top, w=W, n=N, page=60 + side),
		                 scroll_bar(lst, x + W + 12, top, N, id=60 + side))]
	in_, fades_, _ = comes('playlisteditor')
	crumb, clock, name = page_head('$LOCALIZE[2]', '$LOCALIZE[10503]')
	return E('window', E('defaultcontrol', 50), E('menucontrol', 9000), *tells_folder('playlisteditor'), E('views', 50),
	         E('controls', background(), clock, control('group', fades_, crumb), control('group', in_, name,
	           pill_line(9000, 50, opt(6, '$LOCALIZE[502]'), opt(7, '$LOCALIZE[190]', ENABLED % 7), opt(8, '$LOCALIZE[192]', ENABLED % 8)),
	           label(980 + 28, top, W - 56, 76, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[31159]', None, None, vis('Integer.IsEqual(Container(100).NumItems,0)')), *cols)))


def my_pics():
	"""MyPics.xml: pictures (WINDOW_PICTURES; GUIWindowPictures.cpp): 2, 3, 4 as in every media window, 6 slideshow
	and 7 recursive slideshow (Kodi disables them when there is nothing to show), 9 shuffle (Kodi marks it), 12."""
	return media_page('$VAR[L_MediaTitle]',
	                  [*sort_options(), opt(6, '$LOCALIZE[108]', ENABLED % 6), opt(7, '$LOCALIZE[361]', ENABLED % 7),
	                   opt_toggle(9, '$LOCALIZE[191]')],
	                  view_list(50, facts='$INFO[Container(50).ListItem.Label2]', plot=' ') + view_square(), views_ids='50,53', walls=(53,), folders='pictures')


def my_games():
	"""MyGames.xml: games and game add-ons (WINDOW_GAMES; GUIWindowGames.cpp): 2, 3, 4, 12."""
	return media_page('$VAR[L_MediaTitle]', sort_options(),
	                  view_list(50, facts='$INFO[Container(50).ListItem.Label2]') + view_square(), views_ids='50,53', walls=(53,), folders='games')


# --- Live TV browsers ----------------------------------------------------------------------------------------------

def pvr_page(name, opts, views, views_ids, *more, default=50, title='$VAR[L_PVRTitle]', walls=()):
	"""A live TV window (name: of build_pages.py TV_PAGES): over its name, TV or radio and what it shows (Kodi's labels 29 and 30: the group or the provider)."""
	return media_page(title, opts, views, *more, views_ids=views_ids, walls=walls, crumbs='$VAR[L_PVRCrumbs]', default=default, hidden=(29, 30), folders=name, tv=True)


def progress_line(x, y, w, h, on, cond):
	"""How far what is on now is."""
	return control('progress', *box(x, y, w, h), E('info', 'ListItem.Progress'), E('texturebg', 'lumen/bar.png', border='3' if h > 5 else '2', colordiffuse='400B0B0F' if on else '33FFFFFF'),
	               E('midtexture', 'lumen/bar.png', border='3' if h > 5 else '2', colordiffuse='lumen_focus_text' if on else 'lumen_text'), vis(cond))


def channel_row(on, w):
	"""A channel: number, logo, name, what is on now with how far it is, and what follows."""
	text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
	return [label(12, 0, 60, 76, 'L_Meta', dim, '$INFO[ListItem.ChannelNumberLabel]', None, 'right'),
	        item_icon(92, 12, 52, 52),
	        label(168, 0, 340, 76, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.ChannelName]'),
	        label(532, 8, 340, 40, 'L_Meta', text, '$INFO[ListItem.Title]', None, None, STILL), progress_line(532, 54, 340, 6, on, '!String.IsEmpty(ListItem.Title)'),
	        label(908, 0, w - 908 - 36, 76, 'L_Meta', dim, '$INFO[ListItem.NextTitle]', None, None, STILL)]


def view_channels(id=50):
	return view_list(id, 'programme', '$VAR[L_ChannelNow]', '$INFO[Container(%d).ListItem.Plot]' % id, row_extra=channel_row, name='$VAR[L_ChannelTitle]')


def my_pvr_channels():
	"""MyPVRChannels.xml: TV and radio channels (WINDOW_TV_CHANNELS, WINDOW_RADIO_CHANNELS; GUIWindowPVRChannels.cpp on
	GUIWindowPVRBase.cpp): 28 the group (Kodi labels it 'Group: ...' and opens a picker), 2, 3, 4, 6 hidden channels
	(Kodi marks it), 31 filter, 29 / 30 what is shown. Views: the channels with now and next, and their logos."""
	return pvr_page('channels', [opt(28), *sort_options(), opt_toggle(6, '$LOCALIZE[19022]'), opt(31, '$LOCALIZE[587]')],
	                view_channels() + view_square(kept=True), '50,53')


def my_pvr_recordings():
	"""MyPVRRecordings.xml (WINDOW_TV_RECORDINGS, WINDOW_RADIO_RECORDINGS; GUIWindowPVRRecordings.cpp): 2, 3, 4,
	5 grouped in folders and 7 deleted ones (Kodi marks both), 10 which are shown (Kodi labels it), 29 / 30."""
	return pvr_page('recordings', [*sort_options(), opt_toggle(5, '$LOCALIZE[19145]'), opt_toggle(7, '$LOCALIZE[19179]'), opt(10)],
	                view_list(50, drawn='lumen/settings/tv_art.png') + view_wide(), '50,52')


def my_pvr_timers():
	"""MyPVRTimers.xml: timers and timer rules (WINDOW_TV_TIMERS, _TIMER_RULES and the radio ones;
	GUIWindowPVRTimersBase.cpp): 2, 3, 4, 8 hide disabled ones (Kodi marks it), 29."""
	def timer_row(on, w):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		return [item_icon(12, 12, 52, 52), *long_name(on, 88, 0, 576, 76, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'),
		        label(684, 0, w - 684 - 36, 76, 'L_Meta', dim, '$VAR[L_TimerRow]', None, 'right')]
	return pvr_page('timers', [*sort_options(), opt_toggle(8, '$LOCALIZE[19077]')],
	                view_list(50, facts='$INFO[Container(50).ListItem.TimerType]', plot='$VAR[L_TimerSays]', row_extra=timer_row, drawn='lumen/settings/tv_art.png', name='$VAR[L_TimerName]'), '50')


def my_pvr_search():
	"""MyPVRSearch.xml (WINDOW_TV_SEARCH, WINDOW_RADIO_SEARCH; GUIWindowPVRSearch.cpp): 2, 3, 4, 29 / 30 (the search,
	saved or not). The results are guide entries."""
	return pvr_page('search', sort_options(), view_list(50, facts='$VAR[L_GuideWhen]', drawn='lumen/settings/tv_art.png'), '50')


def my_pvr_providers():
	"""MyPVRProviders.xml: TV and radio providers (Kodi 22 only: WINDOW_TV_PROVIDERS, WINDOW_RADIO_PROVIDERS;
	GUIWindowPVRProviders.cpp): 2, 3, 4."""
	return pvr_page('providers', sort_options(), view_list(50, facts='$INFO[Container(50).ListItem.Label2]', plot=' ', drawn='lumen/settings/tv_art.png') +
	                view_square(kept=True), '50,53')


# --- The guide -----------------------------------------------------------------------------------------------------

def epg_grid(id=10, x=40, y=412, w=1840, rows_=8, row=76, channel_w=380, hours=3, ruler_every=6):
	"""Kodi's guide grid (epggrid, xbmc/pvr/guilib/GUIEPGGridContainer.cpp; read by GUIControlFactory.cpp): a column
	of channels, a ruler of times, and the programmes, each as wide as it lasts. Kodi sizes a programme by growing
	every control of its layout by the same amount, so each control here spans the whole box (less its margins).
	timeblocks: five-minute blocks across the page; rulerunit: blocks between two times. Without a rulerdatelayout
	the date sits in the corner over the channels. progresstexture: from the grid's left edge to now."""
	ruler_h = 48
	ph = row - 8
	has = 'Control.HasFocus(%d)' % id

	def channel(on):
		return [pill(0, 4, channel_w - 16, ph, 'lumen_soft', None) if on else None,
		        label(12, 4, 52, ph, 'L_Meta', 'lumen_text_dim', '$INFO[ListItem.ChannelNumberLabel]', None, 'right'),
		        image(76, 4 + (ph - 48) // 2, 48, 48, '$INFO[ListItem.Icon]', None, None, None, E('aspectratio', 'keep')),
		        label(140, 4, channel_w - 172, ph, 'L_MenuFocus' if on else 'L_Menu', 'lumen_text',
		              '$INFO[ListItem.ChannelName]')]

	def programme(on):
		colour = 'lumen_focus' if on else 'lumen_button'
		text = 'lumen_focus_text' if on else 'lumen_text'
		# ids 1-14: the controls Kodi widens with the programme (CGUIListGroup::EnlargeWidth; it hides 1 when 10 px
		# or narrower)
		return [image(2, 4, 36, ph, 'lumen/card14.png', colour, '14', id=2),
		        label(18, 4, 4, ph, 'L_Meta', text, '$INFO[ListItem.Label]', 1),
		        image(10, ph - 4, 20, 4, 'lumen/bar.png', 'FFE5484D', '2', 'ListItem.HasTimer | ListItem.IsRecording', id=3)]

	return control('epggrid', *box(x, y, w, ruler_h + rows_ * row), E('timeblocks', hours * 12),
	               E('rulerunit', ruler_every), E('progresstexture', 'lumen/epg_now.png', border='0,0,4,0',
	                                                colordiffuse='B3FFFFFF'),
	               E('orientation', 'vertical'), E('onup', 9000), E('onleft', 'noop'), E('onright', 'noop'),
	               E('scrolltime', 200, tween='cubic', easing='out'), E('pagecontrol', 60),
	               E('viewtype', 'list', label='19069'),
	               # the first of them is the date, over the channels
	               E('rulerlayout', label(12, 0, channel_w - 24, ruler_h, 'L_Meta', 'lumen_text_dim', '$VAR[L_GuideTime]'), label(4, 0, channel_w - 12, ruler_h, 'L_Small', 'lumen_text_dim', '$VAR[L_GuideDate]'),
	                 image(0, 14, 2, ruler_h - 28, 'lumen/white.png', '33FFFFFF', None, 'String.IsEmpty(ListItem.Property(DateLabel))'), height=ruler_h, width=channel_w),
	               E('channellayout', *channel(False), height=row, width=channel_w),
	               E('focusedchannellayout', *[c for c in channel(True) if c is not None], height=row, width=channel_w),
	               E('itemlayout', *programme(False), height=row, width=40),
	               E('focusedlayout', *programme(True), height=row, width=40), id=id)


def my_pvr_guide():
	"""MyPVRGuide.xml: the TV and radio guide (WINDOW_TV_GUIDE, WINDOW_RADIO_GUIDE; GUIWindowPVRGuide.cpp): the grid
	(10, the window's only view), 28 the group, 29 / 30. Lumen: over the grid the focused programme, as Home has the focused title."""
	li = 'Container(10).ListItem'
	details = control('group', vis('!String.IsEmpty(%s.Title)' % li),
	                  control('image', *box(1500, 104, 380, 214), E('texture', '$INFO[%s.EpgEventIcon]' % li, background='true', diffuse='lumen/mask_landscape.png'),
	                          E('aspectratio', 'scale', scalediffuse='false'), use('L_FadeTime', time='200')),
	                  label(40, 204, 1420, 40, 'L_Meta', 'CCFFFFFF', '$VAR[L_GuideFocused]'),
	                  still(10, control('textbox', *box(40, 250, 1420, text_h(2)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('label', '$INFO[%s.Plot]' % li))))
	group = control('grouplist', *box(40, 336, 900, 64), E('orientation', 'horizontal'), E('ondown', 10), E('onup', 9000), opt(28), id=9000)
	in_, fades_, _ = comes('guide', 'guide')
	before, after = folder_way('guide')
	crumb, clock, name = page_head('$VAR[L_GuideCrumbs]', '$VAR[L_GuideTitle]', 1420)
	return E('window', E('defaultcontrol', 10), E('menucontrol', 9000), *tells_folder('guide'), *tv_leaves(False), E('views', 10),
	         E('controls', control('group', use('L_Covered', by='$EXP[L_OverPage]'), background(), *[control('label', *box(0, 0, 1, 1), vis('false'), id=i) for i in (29, 30)],
	           *before, tv_light_was(), clock, control('group', fades_, crumb), control('group', in_, name, details, group), moving(epg_grid(), new_folder('guide'), in_), *after)))


# --- Information dialogs -------------------------------------------------------------------------------------------

def info_backdrop(art='$INFO[ListItem.Art(fanart)]'):
	"""The background of Lumen's information pages (as DialogVideoInfo): the page and the fanart, both darkened to the left,
	the bottom and the top."""
	return [E('include', 'L_ShadedPage'), use('L_InfoBackdrop', art=art)]


def focus_rows(list_id, W, RH, content):
	"""itemlayout and focusedlayout of rows drawn by content(on): a white pill under the focused row while the list
	has the focus."""
	has = 'Control.HasFocus(%d)' % list_id
	return (E('itemlayout', *content(False), height=RH, width=W),
	        E('focusedlayout', pill(0, 4, W, RH - 8, 'lumen_focus', has),
	          control('group', vis(has), *content(True)), control('group', vis('!' + has), *content(False)),
	          height=RH, width=W))


def dialog_music_info():
	"""DialogMusicInfo.xml: an album's or an artist's page (WINDOW_DIALOG_MUSIC_INFO; GUIDialogMusicInfo.cpp), and a
	song's (WINDOW_DIALOG_SONG_INFO; GUIDialogSongInfo.cpp, the same ids): 50 the album's songs or the artist's
	albums; buttons 8 play, 12 the artist (a song: its album), 7 my rating, 6 refresh, 10 the art. Kodi labels all five,
	hides 12, 7 and 8 for an artist and 6 for a song, and disables what does not apply (hidden here). Laid out as Lumen's film page: the cover on the left,
	the name, facts and text beside it, the buttons, then the songs in two columns."""
	C = 400
	X = 40 + C + 56
	cover = [control('image', *box(40, 140, C, C),
	                 E('texture', 'lumen/white.png', diffuse='lumen/mask_square.png', colordiffuse='1FFFFFFF')),
	         control('image', *box(40, 140, C, C), E('texture', '$INFO[ListItem.Art(thumb)]', background='true',
	                                                   diffuse='lumen/mask_square.png'),
	                 E('aspectratio', 'scale', scalediffuse='false'))]
	head = [label(X, 140, 1880 - X, 40, 'L_Meta', 'lumen_text_dim', '$VAR[L_MusicInfoKind]'),
	        label(X, 180, 1880 - X, 84, 'L_PageTitle', 'lumen_text', '$INFO[ListItem.Label]'),
	        label(X, 268, 1880 - X, 40, 'L_Meta', 'lumen_text', '$VAR[L_MusicInfoFacts]'),
	        control('textbox', *box(X, 324, 1880 - X, 216), E('font', 'L_Plot'), E('textcolor', 'lumen_text'),
	                E('autoscroll', '!System.IdleTime(60)', delay='10000', time='3000', repeat='10000'), E('label', '$VAR[L_MusicInfoPlot]'))]

	def b(id, cond=None):
		return pill_button(id, None, cond, E('ondown', 50))
	buttons = control('grouplist', *box(40, 596, 1840, 64), E('orientation', 'horizontal'), E('itemgap', 16),
	                  E('usecontrolcoords', 'true'), E('ondown', 50),
	                  b(8), b(12, ENABLED % 12), b(7, ENABLED % 7), b(6, ENABLED % 6), b(10, ENABLED % 10), id=9000)
	RW, RH = 920, 76

	def row(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		return [label(24, 4, 52, RH - 8, 'L_Meta', dim, '$INFO[ListItem.TrackNumber]', None, 'right'),
		        label(96, 4, RW - 96 - 220, RH - 8, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'),
		        label(RW - 236, 4, 196, RH - 8, 'L_Meta', dim, '$VAR[L_MusicInfoRowEnd]', None, 'right')]
	songs = control('panel', *box(40, 700, 1840, RH * 4), E('orientation', 'horizontal'), E('onup', 9000),
	                E('scrolltime', 200, tween='cubic', easing='out'), *focus_rows(50, RW - 16, RH, row), id=50)
	return E('window', E('defaultcontrol', 9000, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         *over_page('music', info_backdrop(), *cover, *head, buttons, songs,
	           CLOCK),
	         type='dialog')


def dialog_picture_info():
	"""DialogPictureInfo.xml: a picture's details during the slideshow (WINDOW_DIALOG_PICTURE_INFO;
	GUIDialogPictureInfo.cpp): 5 the list, one row per detail, the value in label2. A column at the right, over the
	picture: the detail's name dim, its value beside it."""
	W, RH, top, n = WIDE_W, 72, 184, 11
	NAME = 250  # the names' width

	def row(on):
		return [label(28, 4, NAME - 28, RH - 8, 'L_Meta', 'lumen_focus_text' if on else 'lumen_text_dim', '$INFO[ListItem.Label]'),
		        label(NAME + 16, 4, W - NAME - 44, RH - 8, 'L_MenuFocus' if on else 'L_Menu', 'lumen_focus_text' if on else 'lumen_text',
		              '$INFO[ListItem.Label2]', None, None, E('scroll', 'true') if on else None)]
	details = control('list', *box(0, top, W, RH * n), E('orientation', 'vertical'), E('pagecontrol', 60), E('onright', 60),
	                  E('scrolltime', 200, tween='cubic', easing='out'), E('itemlayout', *row(False), height=RH, width=W),
	                  E('focusedlayout', pill(0, 4, W, RH - 8, 'lumen_focus', 'Control.HasFocus(5)'),
	                    pill(0, 4, W, RH - 8, 'lumen_soft', '!Control.HasFocus(5)'),
	                    control('group', vis('Control.HasFocus(5)'), *row(True)), control('group', vis('!Control.HasFocus(5)'), *row(False)),
	                    height=RH, width=W), id=5)
	return E('window', E('defaultcontrol', 5, always='true'), column_opening(),
	         E('controls', veil_side(), column(
	           label(28, 44, W - 56, 40, 'L_Meta', 'lumen_text_dim', '$INFO[Slideshow.Filename]'),
	           column_title(68, None, '$LOCALIZE[13406]', W), details,
	           use('L_ScrollBar', of='5', left=str(W + 14), top=str(top + 4), height=str(RH * n - 8)), x=WIDE_X)),
	         type='dialog')


def dialog_pvr_info():
	"""DialogPVRInfo.xml: a guide programme's or a recording's details (WINDOW_DIALOG_PVR_GUIDE_INFO,
	GUIDialogPVRGuideInfo.cpp, and WINDOW_DIALOG_PVR_RECORDING_INFO, GUIDialogPVRRecordingInfo.cpp, share it).
	Programme: 4 find similar, 5 switch to the channel, 6 record (Kodi labels it Record, Stop recording or Delete
	timer), 7 OK, 8 play the recording, 9 add a timer, 10 play the programme, 11 set a reminder; Kodi hides those
	that do not apply. Recording: 4 find similar, 7 OK, 8 play."""
	inner, pad = WIDE_W, 28
	guide = 'Window.IsActive(pvrguideinfo)'
	pictured = '!String.IsEmpty(ListItem.EpgEventIcon)'
	TW = inner - 2 * pad
	text = lambda y, lines, cond: control('textbox', *box(pad, y, TW, text_h(lines)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), vis(cond), E('label', '$INFO[ListItem.Plot]'),
	                                      E('autoscroll', '!System.IdleTime(60)', delay='10000', time='3000', repeat='10000'))
	about = [label(pad, 76, TW, 48, 'L_Meta', 'lumen_text_dim', '$INFO[ListItem.ChannelNumberLabel,,  ]$INFO[ListItem.ChannelName]'),
	         control('label', *box(pad, 140, TW, 112), E('font', 'L_PageTitle'), E('textcolor', 'lumen_text'), E('aligny', 'center'), E('wrapmultiline', 'true'), E('label', '$INFO[ListItem.Title]')),
	         label(pad, 264, TW, 36, 'L_Meta', 'CCFFFFFF', '$VAR[L_PVRInfoWhen]'),
	         label(pad, 300, TW, 36, 'L_Meta', 'lumen_text_dim', '$VAR[L_PVRInfoFacts]'),
	         label(pad, 336, TW, 36, 'L_Meta', 'FFE5484D', '$LOCALIZE[19158]', None, None, vis('ListItem.IsRecording')),
	         control('image', *box(pad, 384, 448, 252), E('texture', '$INFO[ListItem.EpgEventIcon]', background='true', diffuse='lumen/mask_landscape.png'),
	                 E('aspectratio', 'scale', scalediffuse='false'), vis(pictured)),
	         text(652, 6, pictured), text(384, 14, '!' + pictured)]
	# in two rows: a programme has up to six of them
	first = buttons_row(9000, 0, 896, inner, [pill_button(10, '$LOCALIZE[19190]', guide), pill_button(5, '$LOCALIZE[19000]', guide), pill_button(8, '$VAR[L_PVRInfoPlay]'), pill_button(6, None, guide)],
	                    E('onup', 9001), E('ondown', 9001), align='left')
	second = buttons_row(9001, 0, 976, inner, [pill_button(9, '$LOCALIZE[19061]', guide), pill_button(11, '$LOCALIZE[826]', guide), pill_button(4, '$LOCALIZE[19003]'), pill_button(7, '$LOCALIZE[186]')],
	                     E('onup', 9000), E('ondown', 9000), align='left')
	return E('window', E('defaultcontrol', 9000), E('onunload', 'Skin.TimerStart(lumen_let_go)'), column_opening(),
	         E('controls', veil('!VideoPlayer.IsFullscreen'), veil_side('VideoPlayer.IsFullscreen'), column(*about, first, second, x=WIDE_X)),
	         type='dialog')


def spin_look(focus='lumen_focus_text'):
	"""A spin's arrows (focus: their colour while focused; dark on a settings row's white pill)."""
	arrows = []
	for kind, name in (('up', 'spin_right'), ('down', 'spin_left')):
		arrows += [E('texture%s' % kind, 'lumen/%s.png' % name, colordiffuse='lumen_text_dim'),
		           E('texture%sfocus' % kind, 'lumen/%s.png' % name, colordiffuse=focus),
		           E('texture%sdisabled' % kind, 'lumen/%s.png' % name, colordiffuse='lumen_disabled')]
	return arrows


def dialog_pvr_radio_rds_info():
	"""DialogPVRRadioRDSInfo.xml: what a radio station sends along (RDS; WINDOW_DIALOG_PVR_RADIO_RDS_INFO,
	GUIDialogPVRRadioRDSInfo.cpp): 10 OK, group 70 (Kodi shows it when there is something to read), 21 a spin of
	what there is (news, sport, weather...; Kodi fills it), 22 the text of the one chosen."""
	inner, pad = WIDE_W, 28
	spin = control('spincontrolex', *row_look(inner), *spin_look(), E('spinwidth', 40), E('spinheight', 40), E('spinposx', 24), E('label', '$LOCALIZE[19033]'), E('onup', 10), E('ondown', 10), id=21)
	info = control('group', *box(0, 252), spin,
	               control('textbox', *box(pad, 100, inner - 2 * pad, text_h(18)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('autoscroll', '!System.IdleTime(60)', delay='8000', time='3000', repeat='8000'), id=22), id=70)
	return E('window', E('defaultcontrol', 10), E('onunload', 'Skin.TimerStart(lumen_let_go)'), column_opening(),
	         E('controls', veil(), column(
	           column_title(48, None, '$INFO[MusicPlayer.ChannelName]', inner),
	           label(pad, 172, inner - 2 * pad, 44, 'L_Meta', 'CCFFFFFF', '$INFO[RDS.Artist]$INFO[RDS.Title,  •  ]'), info,
	           label(pad, 252, inner - 2 * pad, 76, 'L_Menu', 'lumen_text_dim', '$LOCALIZE[19055]', None, None, vis('!Control.IsVisible(70)')),
	           buttons_row(9001, 0, 976, inner, [pill_button(10, '$LOCALIZE[186]', None, E('onup', 21), E('ondown', 21))], align='left'), x=WIDE_X)),
	         type='dialog')


# --- Live TV during playback: the channels and the channel's guide -------------------------------------------------

def side_sheet(title, *controls, default=11):
	"""A column at the right over the video, as the player's settings (Live TV's channel list and channel guide). A programme's
	details open in the same place: meanwhile it is away."""
	away = [vis('!Window.IsVisible(pvrguideinfo)'), *fades(120)]
	return E('window', E('defaultcontrol', default, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'), column_opening(),
	         E('depth', 'L_Depth'),
	         E('controls', veil_side(), control('group', *away, column(column_title(48, None, title, WIDE_W), *controls, x=WIDE_X))),
	         type='dialog')


def dialog_pvr_channels_osd():
	"""DialogPVRChannelsOSD.xml: the channels, over Live TV (WINDOW_DIALOG_PVR_OSD_CHANNELS;
	GUIDialogPVRChannelsOSD.cpp on GUIDialogPVRItemsViewBase.cpp): 11 the channels (OK switches, Info opens the
	programme). Each row: number, logo, name, what is on and how far it is; a dot on the one playing."""
	w, h, n, top = WIDE_W, 104, 8, 184

	def row(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		return [label(8, 0, 60, h - 4, 'L_Meta', dim, '$INFO[ListItem.ChannelNumberLabel]', None, 'right'),
		        item_icon(88, 18, 64, 64, picture='$INFO[ListItem.Icon]'),
		        label(176, 10, w - 176 - 72, 44, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.ChannelName]'),
		        label(176, 48, w - 176 - 72, 32, 'L_Meta', dim, '$INFO[ListItem.Title]'),
		        progress_line(176, 84, w - 176 - 72, 4, on, '!String.IsEmpty(ListItem.Title)'),
		        image(w - 48, 42, 16, 16, 'lumen/disc.png', 'FFE5484D', None, 'ListItem.IsPlaying')]
	return side_sheet('$LOCALIZE[19019]', list_of(11, row, x=0, y=top, w=w, n=n, row=h, up=None), scroll_bar(11, w + 14, top, n, h))


def dialog_pvr_channel_guide():
	"""DialogPVRChannelGuide.xml: the playing channel's guide, over Live TV (WINDOW_DIALOG_PVR_CHANNEL_GUIDE;
	GUIDialogPVRChannelGuide.cpp on GUIDialogPVRItemsViewBase.cpp): 11 the programmes (OK and Info open one).
	Each row: the start time and the title, a red dot when it will be recorded; the focused one's text below."""
	w, n, top = WIDE_W, 7, 184
	li = 'Container(11).ListItem'

	def row(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		return [label(28, 0, 120, 76, 'L_Meta', dim, '$INFO[ListItem.StartTime]'),
		        label(156, 0, w - 156 - 72, 76, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Title]'),
		        image(w - 48, 30, 16, 16, 'lumen/disc.png', 'FFE5484D', None, 'ListItem.HasTimer | ListItem.IsRecording')]
	under = top + n * ROW_H + 16
	about = control('group', *box(28, under),
	                label(0, 0, w - 56, 40, 'L_Meta', 'CCFFFFFF', '$INFO[%s.StartTime]$INFO[%s.EndTime, - ]$INFO[%s.Genre,%s]' % (li, li, li, DOT)),
	                still(11, control('textbox', *box(0, 44, w - 56, text_h(7)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('label', '$INFO[%s.Plot]' % li))))
	return side_sheet('$VAR[L_PlayingChannel]', list_of(11, row, x=0, y=top, w=w, n=n, up=None), about, scroll_bar(11, w + 14, top, n))


# --- The guide's controls and its search ---------------------------------------------------------------------------

def dialog_pvr_guide_controls():
	"""DialogPVRGuideControls.xml: ways around the guide, opened by Navigate in its context menu
	(WINDOW_DIALOG_PVR_GUIDE_CONTROLS; GUIDialogPVRGuideControls.cpp drives no control: each button calls
	PVR.EpgGridControl, xbmc/interfaces/builtins/PVRBuiltins.cpp). A panel along the bottom, over the guide."""
	H = 400
	def go(id, text, arg):
		return pill_button(id, text, None, E('onclick', 'PVR.EpgGridControl(%s)' % arg))
	groups = [(100, '$LOCALIZE[19325]', [go(101, '$LOCALIZE[19063]', 'firstprogramme'), go(102, '$LOCALIZE[19070]', 'currentprogramme'),
	                                     go(103, '$LOCALIZE[19064]', 'lastprogramme'), go(104, '-12 h', '-12'),
	                                     go(105, '+12 h', '+12'), go(106, '$LOCALIZE[19288]', 'selectdate')]),
	          (200, '$LOCALIZE[19029]', [go(201, '$LOCALIZE[19322]', 'firstchannel'), go(202, '$LOCALIZE[19323]', 'playingchannel'),
	                                     go(203, '$LOCALIZE[19324]', 'lastchannel')]),
	          (300, '$LOCALIZE[19141]', [go(301, '$LOCALIZE[19319]', 'previousgroup'), go(302, '$LOCALIZE[19320]', 'nextgroup'),
	                                     go(303, '$LOCALIZE[19042]', 'selectgroup')])]
	rows_ = []
	for i, (gid, title, buttons) in enumerate(groups):
		y = 120 + i * 88
		rows_.append(label(40, y, 200, 64, 'L_Meta', 'lumen_text_dim', title))
		rows_.append(control('grouplist', *box(256, y, SCREEN_W - 256 - 40, 64), E('orientation', 'horizontal'),
		                     E('itemgap', 12), E('usecontrolcoords', 'true'),
		                     E('onup', groups[i - 1][0] if i else groups[-1][0]),
		                     E('ondown', groups[(i + 1) % len(groups)][0]), *buttons, id=gid))
	return E('window', E('defaultcontrol', 100, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         E('controls', control('group', E('include', 'L_WinFade'), image(0, 440, SCREEN_W, 640, 'lumen/grad_bottom.png'), image(0, 780, SCREEN_W, 300, 'lumen/grad_bottom.png')),
	           control('group', *box(0, SCREEN_H - H), E('include', 'L_SheetIn'), label(40, 24, 1760, 72, 'L_PageTitle', 'lumen_text', '$LOCALIZE[19326]'), *rows_)),
	         type='dialog')


def toggle_row(id, text, width, cond=None):
	return side_toggle(id, text, vis(cond), width=width, height=ROW)


def spin_row(id, text, width, cond=None):
	return control('spincontrolex', *row_look(width), *spin_look(), E('spinwidth', 40), E('spinheight', 40),
	               E('spinposx', 24), E('label', text), vis(cond), id=id)


def edit_row(id, text, width, cond=None):
	return control('edit', *row_look(width), INVALID, E('label', text), vis(cond), id=id)


KODI22 = 'String.StartsWith(System.BuildVersion,22)'


def dialog_pvr_guide_search():
	"""DialogPVRGuideSearch.xml: what to look for in the guide (WINDOW_DIALOG_PVR_GUIDE_SEARCH;
	GUIDialogPVRGuideSearch.cpp): 9 the words (an edit); toggles 10 in the description too, 11 match case,
	20 unknown genres too, 22 free to air only, 24 not those with a timer, 27 not those recorded, 19 no repeats,
	30 not finished ones, 31 not future ones, and in Kodi 22 only 32 start and 33 end at any time; spins 18 genre,
	12 / 13 shortest and longest, 21 group, 23 channel (Kodi fills them); edits 14 / 15 first and last day,
	16 / 17 from and until what time; buttons 26 search, 29 save, 28 defaults, 25 cancel. A column at the right, as
	Kodi's settings dialogs."""
	inner = WIDE_W
	rows_ = [edit_row(9, '$LOCALIZE[804]', inner),
	         toggle_row(10, '$LOCALIZE[19134]', inner), toggle_row(11, '$LOCALIZE[19135]', inner),
	         spin_row(18, '$LOCALIZE[515]', inner), toggle_row(20, '$LOCALIZE[19132]', inner),
	         spin_row(12, '$LOCALIZE[19130]', inner), spin_row(13, '$LOCALIZE[19131]', inner),
	         toggle_row(32, '$LOCALIZE[810]', inner, KODI22),
	         edit_row(14, '$LOCALIZE[19128]', inner), edit_row(16, '$LOCALIZE[19126]', inner),
	         toggle_row(33, '$LOCALIZE[817]', inner, KODI22),
	         edit_row(15, '$LOCALIZE[19129]', inner), edit_row(17, '$LOCALIZE[19127]', inner),
	         toggle_row(30, '$LOCALIZE[19339]', inner), toggle_row(31, '$LOCALIZE[19340]', inner),
	         spin_row(21, '$LOCALIZE[19141]', inner), spin_row(23, '$LOCALIZE[19148]', inner),
	         toggle_row(22, '$LOCALIZE[19123]', inner), toggle_row(24, '$LOCALIZE[19124]', inner),
	         toggle_row(27, '$LOCALIZE[19125]', inner), toggle_row(19, '$LOCALIZE[19121]', inner)]
	top, h = 184, 8 * SETTINGS_ROW - 4
	return E('window', E('defaultcontrol', 9, always='true'), column_opening(),
	         E('controls', veil(), column(
	           column_title(48, None, '$LOCALIZE[19142]', inner),
	           control('grouplist', *box(0, top, inner, h), E('itemgap', 4), E('pagecontrol', 60),
	                   E('onright', 60), E('ondown', 9001), E('onup', 9002), *rows_, id=5),
	           use('L_ScrollBar', of='5', left=str(inner + 14), top=str(top + 4), height=str(h - 8)),
	           # in two rows: in some languages three of them fill one
	           buttons_row(9001, 0, 896, inner, [pill_button(26, '$LOCALIZE[137]'), pill_button(29, '$LOCALIZE[190]')],
	                       E('onup', 5), E('ondown', 9002), align='left'),
	           buttons_row(9002, 0, 976, inner, [pill_button(28, '$LOCALIZE[409]'), pill_button(25, '$LOCALIZE[222]')],
	                       E('onup', 9001), E('ondown', 5), align='left'), x=WIDE_X)),
	         type='dialog')


# --- The channel and group managers --------------------------------------------------------------------------------

def dialog_pvr_channel_manager():
	"""DialogPVRChannelManager.xml (WINDOW_DIALOG_PVR_CHANNEL_MANAGER; GUIDialogPVRChannelManager.cpp): 20 the
	channels (Kodi sets each one's properties: Number, Name, Icon, ActiveChannel, ParentalLocked, ClientName,
	Changed); for the focused one 7 active, 8 its name (an edit), 9 choose its logo, 10 the logo (the skin draws it),
	12 use the guide,
	13 where the guide comes from, 14 parental lock (Kodi enables these for a channel); 30 group manager, 31 new
	channel (Kodi enables it when the backend can), 34 switch between TV and radio, 35 refresh the logos; 4 OK,
	5 apply (Kodi enables it after a change), 6 cancel. A page: the channels on the left, the focused one's settings
	on the right."""
	w, n = 1080, 9
	inactive = '!ListItem.Property(ActiveChannel)'

	def row(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		out = [label(12, 0, 60, 76, 'L_Meta', dim, '$INFO[ListItem.Property(Number)]', None, 'right'),
		       image(92, 12, 52, 52, '$INFO[ListItem.Property(Icon)]', None, None, None, E('aspectratio', 'keep'))]
		for active, colour in ((True, text), (False, 'lumen_focus_disabled' if on else 'lumen_disabled')):
			out.append(label(168, 0, 440, 76, 'L_MenuFocus' if on else 'L_Menu', colour, '$INFO[ListItem.Property(Name)]', None, None, vis(('!' + inactive) if active else inactive)))
		return [*out, label(632, 0, w - 632 - 92, 76, 'L_Meta', dim, '$INFO[ListItem.Property(ClientName)]', None, 'right', STILL),
		        image(w - 72, 22, 32, 32, 'lumen/osd_lock.png', text, None, 'ListItem.Property(ParentalLocked)')]
	x, inner = 1200, 680
	li = 'Container(20).ListItem.Property(%s)'
	logo = control('group', *box(x, ROWS_Y + 4),
	               image(0, 0, 140, 140, 'lumen/card14.png', 'FF1E1E23', '14'),
	               Comment("Kodi only enables or disables 10: the picture is the focused channel's Icon property"),
	               control('image', *box(18, 18, 104, 104), E('texture', '$INFO[%s]' % li % 'Icon'), E('aspectratio', 'keep'), id=10),
	               label(168, 26, inner - 168, 48, 'L_Header', 'lumen_text', '$INFO[%s]' % li % 'Name', None, None, STILL),
	               label(168, 74, inner - 168, 36, 'L_Meta', 'lumen_text_dim', '$INFO[%s]' % li % 'ClientName', None, None, STILL))
	settings = control('grouplist', *box(x, ROWS_Y + 160, inner, 6 * ROW_H), E('itemgap', 4), E('onleft', 20), E('ondown', 9002), E('onup', 9001),
	                   toggle_row(7, '$LOCALIZE[19074]', inner), edit_row(8, '$LOCALIZE[19201]', inner),
	                   control('button', *row_look(inner), E('label', '$LOCALIZE[19202]'), id=9),
	                   toggle_row(12, '$LOCALIZE[19206]', inner), spin_row(13, '$LOCALIZE[19200]', inner),
	                   toggle_row(14, '$LOCALIZE[19267]', inner), id=9000)
	return E('window', E('defaultcontrol', 20, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         *over_page('channels', [background()], *page_head('$VAR[L_PVRKind]', '$LOCALIZE[19199]'),
	           pill_line(9001, 20, opt(34, '$VAR[L_PVROtherKind]'), opt(30, '$LOCALIZE[19205]'), opt(35, '$LOCALIZE[19041]'), opt(31, '$LOCALIZE[19204]', ENABLED % 31)),
	           list_of(20, row, E('onright', 7), w=w, n=n, up=9001), scroll_bar(20, 40 + w + 16, n=n), logo, settings,
	           buttons_row(9002, x, 976, inner, [pill_button(4, '$LOCALIZE[186]'), pill_button(5, '$LOCALIZE[14070]', ENABLED % 5), pill_button(6, '$LOCALIZE[222]')],
	                       E('onup', 9000), E('ondown', 9000), E('onleft', 20), align='left')),
	         type='dialog')


def dialog_pvr_group_manager():
	"""DialogPVRGroupManager.xml (WINDOW_DIALOG_PVR_GROUP_MANAGER; GUIDialogPVRGroupManager.cpp): 13 the groups,
	12 the group's channels, 11 the channels not in it (OK moves a channel across); 20 the group's name, 21 / 22 the
	two lists' titles (Kodi labels all three); 25 hide the group (Kodi marks it), 26 new group, 27 rename,
	28 delete (Kodi enables it when the group can go), 34 switch between TV and radio, 35 recreate its picture,
	29 OK. A page in three columns."""
	w, n, top = 584, 8, 400
	cols = [40 + i * (w + 44) for i in range(3)]

	def row(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		return [label(8, 0, 56, 76, 'L_Meta', dim, '$INFO[ListItem.ChannelNumberLabel]', None, 'right'), item_icon(84, 14, 48, 48),
		        label(148, 0, w - 172, 76, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]')]

	def group_row(on):
		return [label(28, 0, w - 56, 76, 'L_MenuFocus' if on else 'L_Menu', 'lumen_focus_text' if on else 'lumen_text', '$INFO[ListItem.Label]')]
	out = []
	for x, lst, content, left, right, title, title_id, says in ((cols[0], 13, group_row, 11, 12, '$VAR[L_PVRGroupsTitle]', None, 31155), (cols[1], 12, row, 13, 11, None, 22, 31156), (cols[2], 11, row, 12, 13, None, 21, 31157)):
		out += [label(x, 316, w, 40, 'L_Header', 'lumen_text', title, title_id), label(x, 356, w, 36, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[%d]' % says),
		        list_of(lst, content, E('onleft', left), E('onright', right), x=x, y=top, w=w, n=n, page=47 + lst), scroll_bar(lst, x + w + 14, top, n, id=47 + lst)]
	return E('window', E('defaultcontrol', 13, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         *over_page('groups', [background()], *page_head('$VAR[L_PVRKind]', '$LOCALIZE[19048]'), control('label', *box(0, 0, 1, 1), vis('false'), id=20),
	           pill_line(9000, 13, opt(29, '$LOCALIZE[186]'), opt(26, '$LOCALIZE[15019]'), opt(27, '$LOCALIZE[118]'), opt(28, '$LOCALIZE[117]', ENABLED % 28), opt(35, '$LOCALIZE[20019]'),
	                     opt_toggle(25, '$LOCALIZE[19289]'), opt(34, '$VAR[L_PVROtherKind]')), *out),
	         type='dialog')


# --- Music, pictures and games while they play ---------------------------------------------------------------------

def music_osd():
	"""MusicOSD.xml: the controls while music plays (WINDOW_DIALOG_MUSIC_OSD; GUIDialogMusicOSD.cpp): 500 choose the
	visualisation (Kodi opens the picker), 501 lock its preset. As VideoOSD, under the bar DialogSeekBar draws: on the
	left the round previous, play / pause, next, stop, shuffle and repeat buttons; on the right the pills of the
	playlist, the visualisation's presets and the visualisation, and its lock. Up gives the bar the focus (691)."""
	def lit(id, icon, on, action, *more):
		"""A round button lit when on (shuffle): the icon white when on, dim when off; dark on the focused disc."""
		return control('radiobutton', *box(None, None, 64, 64), E('label', ''), E('font', ''),
		               E('texturefocus', 'lumen/disc.png', colordiffuse='FFFFFFFF'),
		               E('texturenofocus', 'lumen/disc.png', colordiffuse='40FFFFFF'),
		               E('textureradioonfocus', 'lumen/%s.png' % icon, colordiffuse='FF141418'),
		               E('textureradioonnofocus', 'lumen/%s.png' % icon),
		               E('textureradioofffocus', 'lumen/%s.png' % icon, colordiffuse='80141418'),
		               E('textureradiooffnofocus', 'lumen/%s.png' % icon, colordiffuse='66FFFFFF'),
		               E('radioposx', 1), E('radioposy', 1), E('radiowidth', 62), E('radioheight', 62),
		               E('selected', on), E('onclick', action), *more, id=id)
	# repeat has three states (off, all, one): a plain disc, its icon drawn over it (the row's places are fixed)
	repeat = control('button', *box(None, None, 64, 64), E('label', ''), E('font', ''),
	                 E('texturefocus', 'lumen/disc.png', colordiffuse='FFFFFFFF'),
	                 E('texturenofocus', 'lumen/disc.png', colordiffuse='40FFFFFF'),
	                 E('onclick', 'PlayerControl(Repeat)'), id=618)
	transport = control('grouplist', *box(80, 960, 900, 64), E('orientation', 'horizontal'), E('itemgap', 18),
	                    E('onup', 691), E('ondown', 'noop'), E('onleft', 640), E('onright', 640),
	                    disc(611, 'osd_prev', E('onclick', 'PlayerControl(Previous)')),
	                    play_pause_disc(),
	                    disc(615, 'osd_next', E('onclick', 'PlayerControl(Next)')),
	                    disc(616, 'osd_stop', E('onclick', 'PlayerControl(Stop)')),
	                    lit(617, 'osd_shuffle', 'Playlist.IsRandom', 'PlayerControl(Random)'),
	                    repeat, id=610)
	rx = 80 + 5 * (64 + 18)
	focused = 'Control.HasFocus(618)'
	repeat_icon = control('group', *box(rx, 960, 64, 64),
	                      # what can't be paused has no play / pause button: the row is one place shorter
	                      E('animation', 'Conditional', effect='slide', end='%d,0' % -(64 + 18), time=0, condition='!Player.PauseEnabled'),
	                      image(1, 1, 62, 62, 'lumen/osd_repeat.png', 'FF141418', None, focused + ' + !Playlist.IsRepeatOne'),
	                      image(1, 1, 62, 62, 'lumen/osd_repeat.png', None, None, '!%s + Playlist.IsRepeat' % focused),
	                      image(1, 1, 62, 62, 'lumen/osd_repeat.png', '66FFFFFF', None,
	                            '!%s + !Playlist.IsRepeat + !Playlist.IsRepeatOne' % focused),
	                      image(1, 1, 62, 62, 'lumen/osd_repeat1.png', 'FF141418', None, focused + ' + Playlist.IsRepeatOne'),
	                      image(1, 1, 62, 62, 'lumen/osd_repeat1.png', None, None, '!%s + Playlist.IsRepeatOne' % focused))
	extras = control('grouplist', *box(None, 960, 1000, 64, right=80), E('orientation', 'horizontal'), E('align', 'right'),
	                 E('itemgap', 18), E('onup', 691), E('ondown', 'noop'), E('onleft', 610), E('onright', 610),
	                 osd_pill(641, '$LOCALIZE[559]', E('onclick', 'Dialog.Close(all,true)'),
	                          E('onclick', 'ActivateWindow(musicplaylist)'), vis('Integer.IsGreater(Playlist.Length(music),1)')),
	                 osd_pill(642, '$LOCALIZE[13388]',
	                          E('onclick', 'ActivateWindow(visualisationpresetlist)'), vis('Visualisation.HasPresets')),
	                 osd_pill(500, '$LOCALIZE[250]'),
	                 lit(501, 'osd_lock', 'Visualisation.Locked', 'noop', vis('Visualisation.HasPresets')), id=640)
	return E('window',
	         E('defaultcontrol', 613, always='true'),
	         E('onunload', 'ClearProperty(lumen.osd.scrub,home)'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         E('depth', 'L_Depth'),
	         E('controls',
	           control('group', vis('!$EXP[L_OSDCovered]'), E('include', 'L_OSDControlsIn'),
	                   control('group', transport, repeat_icon, extras, id=600),
	                   scrub_bar())))


def music_visualisation():
	"""MusicVisualisation.xml: the full-screen music player (WINDOW_VISUALISATION; GUIWindowVisualisation.cpp):
	2 the visualisation. Without one, the artist's fanart, dimmed. The song, its artist and album and what comes next
	at the bottom left, while DialogSeekBar (which then shows the same) is away."""
	mp = 'MusicPlayer'
	shown = '!$EXP[L_SeekBarShown]'
	info = control('group', vis(shown), use('L_FadeTime', time='300'),
	               image(0, 560, 1920, 520, 'lumen/grad_bottom.png'),
	               control('image', *box(80, 760, 240, 240),
	                       E('texture', 'lumen/white.png', diffuse='lumen/mask_square.png', colordiffuse='1FFFFFFF')),
	               image(152, 832, 96, 96, 'DefaultAudio.png', None, None, 'String.IsEmpty(Player.Art(thumb))'),
	               control('image', *box(80, 760, 240, 240), E('texture', '$INFO[Player.Art(thumb)]', background='true',
	                                                         diffuse='lumen/mask_square.png'),
	                       E('aspectratio', 'scale', scalediffuse='false')),
	               label(360, 780, 1480, 80, 'L_PageTitle', 'lumen_text', '$INFO[%s.Title]' % mp),
	               label(360, 868, 1480, 44, 'L_Menu', 'lumen_text', '$INFO[%s.Artist]' % mp),
	               label(360, 912, 1480, 40, 'L_Meta', 'lumen_text_dim', '$INFO[%s.Album]$INFO[%s.Year,  •  ]' % (mp, mp)),
	               label(360, 960, 1480, 40, 'L_Meta', 'lumen_text_dim',
	                     '$LOCALIZE[19031]: $INFO[%s.offset(1).Title]$INFO[%s.offset(1).Artist,  •  ]' % (mp, mp), None, None,
	                     vis('!String.IsEmpty(%s.offset(1).Title)' % mp)))
	return E('window',
	         E('controls',
	           background(),
	           control('group', vis('!Visualisation.Enabled'),
	                   control('image', *box(0, 0, 1920, 1080), E('texture', '$INFO[Player.Art(fanart)]', background='true'),
	                           E('aspectratio', 'scale'), use('L_FadeTime', time='400')),
	                   image(0, 0, 1920, 1080, 'lumen/white.png', '99000000')),
	           control('visualisation', *box(0, 0, 1920, 1080), id=2),
	           info))


def slideshow():
	"""SlideShow.xml: the pictures (WINDOW_SLIDESHOW; GUIWindowSlideShow.cpp draws them): 13 shown while paused
	(Kodi shows and hides it), 10 a label whose font Kodi borrows for its error message. While paused, the picture's
	name and details at the bottom."""
	return E('window',
	         E('controls',
	           control('label', *box(0, 0, 1, 1), E('font', 'L_Header'), E('label', ''), id=10),
	           control('group', *box(0, 0, 1920, 1080),
	                   control('group', vis('Slideshow.IsPaused + !Window.IsVisible(pictureinfo)'), use('L_FadeTime', time='200'),
	                           image(0, 720, 1920, 360, 'lumen/grad_bottom.png'),
	                           label(80, 920, 1600, 56, 'L_Header', 'lumen_text', '$INFO[Slideshow.Filename]'),
	                           label(80, 976, 1600, 40, 'L_Meta', 'lumen_text_dim',
	                                 '$INFO[Slideshow.SlideIndex]$INFO[Slideshow.Resolution,  •  ]$INFO[Slideshow.EXIFDate,  •  ]'))),
	           control('group', *box(1920 - 80 - 72, 64, 72, 72),
	                   image(0, 0, 72, 72, 'lumen/disc.png', '99000000'),
	                   image(4, 4, 64, 64, 'lumen/osd_pause.png'), id=13)))


def game_osd():
	"""GameOSD.xml: the menu over a game (WINDOW_DIALOG_GAME_OSD; DialogGameOSD.cpp, DialogGameOSDHelp.cpp): 1101 the
	hint (Kodi sets 'Press ... to open the in-game menu' and, once it has been seen, turns off Kodi's setting
	gamesgeneral.showosdhelp, which shows it); in Kodi 22 also 1200 the players (Kodi fills it). The game's name at
	the top; at the bottom resume, saves, reset, the game settings (Lumen's menu, Custom_1101) and stop
	(build_pages.py stop_window)."""
	menu = [E('onclick', 'SetProperty(lumen.menu,games,home)'), E('onclick', 'ActivateWindow(1101)')]
	row = control('grouplist', *box(80, 960, 1760, 64), E('orientation', 'horizontal'), E('itemgap', 18),
	              E('onup', 'noop'), E('ondown', 'noop'),
	              osd_pill(611, '$LOCALIZE[13404]', E('onclick', 'Dialog.Close(gameosd)')),
	              osd_pill(612, '$LOCALIZE[35249]', E('onclick', 'ActivateWindow(ingamesaves)')),
	              osd_pill(613, '$LOCALIZE[13007]', E('onclick', 'PlayerControl(Reset)')),
	              disc(614, 'osd_settings', *menu),
	              disc(615, 'osd_stop', E('onclick', 'ActivateWindow(1164)')), id=610)
	players = control('list', *box(1920 - 80 - 600, 64, 600, 72), E('orientation', 'horizontal'),
	                  E('itemlayout', image(0, 4, 64, 64, '$INFO[ListItem.Icon]', None, None, None, E('aspectratio', 'keep')),
	                    label(76, 4, 104, 64, 'L_Meta', 'lumen_text_dim', '$INFO[ListItem.Label]'), height=72, width=200),
	                  E('focusedlayout', image(0, 4, 64, 64, '$INFO[ListItem.Icon]', None, None, None, E('aspectratio', 'keep')),
	                    label(76, 4, 104, 64, 'L_Meta', 'lumen_text', '$INFO[ListItem.Label]'), height=72, width=200),
	                  id=1200)
	return E('window', E('defaultcontrol', 611, always='true'), E('depth', 'L_Depth'),
	         E('controls',
	           # away while a game's picture or save is being chosen: the choices are drawn where these are
	           control('group', E('include', 'L_OSDControlsIn'), vis('![Window.IsVisible(gamevideofilter) | Window.IsVisible(gamestretchmode) | Window.IsVisible(gamevideorotation) | Window.IsVisible(ingamesaves)]'),
	                   image(0, 0, 1920, 300, 'lumen/grad_top.png'),
	                   image(0, 700, 1920, 380, 'lumen/grad_bottom.png'),
	                   label(80, 64, 1100, 64, 'L_PageTitle', 'lumen_text', '$INFO[Player.Title]'),
	                   control('textbox', *box(80, 860, 1760, 56), E('font', 'L_Meta'), E('textcolor', 'lumen_text_dim'),
	                           vis('System.GetBool(gamesgeneral.showosdhelp)'), id=1101),
	                   players, row)),
	         type='dialog')


def dialog_game_controllers():
	"""DialogGameControllers.xml: a game controller's buttons (WINDOW_DIALOG_GAME_CONTROLLERS;
	GUIControllerWindow.cpp, ids in GUIControllerDefines.h): grouplist 3 takes a copy of button 10 per controller,
	grouplist 5 a copy of button 7 per input, label 8 per group of inputs, image 9 between them; 31 the controller's
	picture (a gamecontroller control), 32 its description; 17 help, 18 close, 19 reset, 20 get more, 21 ignore input
	(Kodi opens its capture dialog), 22 get all (Kodi hides 20 and 22 when there is nothing to get). A page: the
	controllers on the left, the picture in the middle, the inputs on the right."""
	w, x, inner, h = 420, 1200, 640, 716
	middle = 40 + w + 40
	return E('window', E('defaultcontrol', 3, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         *over_page('controllers', [background()], *page_head('$LOCALIZE[15016]', '$LOCALIZE[35234]'),
	           pill_line(9001, 3, opt(17, '$LOCALIZE[10043]'), opt(19, '$LOCALIZE[13007]'), opt(21, '$LOCALIZE[35019]'), opt(20, '$LOCALIZE[21452]', ENABLED % 20),
	                     opt(22, '$LOCALIZE[35021]', ENABLED % 22), opt(18, '$LOCALIZE[15067]')),
	           copies(control('grouplist', *box(40, ROWS_Y, w, h), E('itemgap', 4), E('onright', 5), E('onup', 9001), id=3), 10),
	           control('gamecontroller', *box(middle, ROWS_Y + 20, x - 40 - middle, 480), E('texture', ''), id=31),
	           control('textbox', *box(middle, ROWS_Y + 520, x - 40 - middle, text_h(5)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('align', 'center'), id=32),
	           copies(control('grouplist', *box(x, ROWS_Y, inner, h), E('itemgap', 4), E('onleft', 3), E('onup', 9001), E('pagecontrol', 60), id=5), 7),
	           use('L_ScrollBar', of='5', left=str(x + inner + 20), top=str(ROWS_Y + 4), height=str(h - 8)),
	           control('button', *row_look(w), id=10), control('button', *row_look(inner), id=7),
	           control('label', E('width', inner), *heading_height(ROW, 44), E('font', 'L_Caps'), E('textcolor', '80FFFFFF'), E('textoffsetx', 36), id=8),
	           control('image', E('width', inner), E('height', 24), E('texture', 'lumen/separator.png', colordiffuse='lumen_soft'), vis(LITE), id=9)),
	         type='dialog')


# --- Variables -----------------------------------------------------------------------------------------------------

def variables():
	v = []
	li = 'Container.ListItem'
	v.append(Comment('Music: under the title in the list view, and its text'))
	v.append(E('variable',
	           E('value', '$INFO[%s.Artist]$INFO[%s.Album,  •  ]$INFO[%s.Duration,  •  ]' % (li, li, li),
	             condition='String.IsEqual(%s.DBType,song)' % li),
	           E('value', '$INFO[%s.Artist]$INFO[%s.Year,  •  ]$INFO[%s.Genre,  •  ]' % (li, li, li),
	             condition='String.IsEqual(%s.DBType,album)' % li),
	           E('value', '$INFO[%s.Genre]$INFO[%s.Property(Artist_Born),  •  ]' % (li, li),
	             condition='String.IsEqual(%s.DBType,artist)' % li),
	           E('value', '$INFO[%s.Label2]' % li), name='L_MusicFacts'))
	v.append(E('variable',
	           E('value', '$INFO[%s.Property(Album_Description)]' % li,
	             condition='!String.IsEmpty(%s.Property(Album_Description))' % li),
	           E('value', '$INFO[%s.Property(Artist_Description)]' % li,
	             condition='!String.IsEmpty(%s.Property(Artist_Description))' % li),
	           E('value', '$INFO[%s.Plot]' % li), name='L_MusicPlot'))
	v.append(Comment('Live TV'))
	pvr = (('channels', 19019), ('guide', 19069), ('recordings', 19017), ('timerrules', 19138), ('timers', 19040),
	       ('search', 137), ('providers', 19334))
	v.append(E('variable', *[E('value', '$LOCALIZE[%d]' % s, condition='Window.IsActive(tv%s) | Window.IsActive(radio%s)'
	                           % (w, w)) for w, s in pvr], name='L_PVRTitle'))
	radio = 'String.IsEqual(Window.Property(IsRadio),true)'
	v.append(variable('L_PVRKind', ('$LOCALIZE[19021]', radio), ('$LOCALIZE[19020]', None)))
	shows = '$INFO[Control.GetLabel(29),%s]$INFO[Control.GetLabel(30),%s]' % (DOT, DOT)
	v.append(variable('L_PVRCrumbs', ('$LOCALIZE[19021]' + shows, radio), ('$LOCALIZE[19020]' + shows, None)))
	name = '%s$LOCALIZE[19069]$INFO[Control.GetLabel(30),%s]' % (DOT, DOT)
	v.append(variable('L_GuideCrumbs', ('$LOCALIZE[19021]' + name, radio), ('$LOCALIZE[19020]' + name, None)))
	v.append(variable('L_GuideTime', ('$INFO[ListItem.Label]', 'String.IsEmpty(ListItem.Property(DateLabel))')))
	v.append(variable('L_GuideDate', ('$INFO[ListItem.Label]', '!String.IsEmpty(ListItem.Property(DateLabel))')))
	v.append(variable('L_GuideTitle', ('$INFO[Container(10).ListItem.Title]', '!String.IsEmpty(Container(10).ListItem.Title)'), ('$LOCALIZE[19069]', None)))
	v.append(Comment('Live TV: a channel (what is on), a timer (Kodi calls the first one of the list, which adds one, a timer too)'))
	v.append(variable('L_ChannelTitle', ('$INFO[%s.Title]' % li, '!String.IsEmpty(%s.Title)' % li), ('$INFO[%s.ChannelName]' % li, None)))
	v.append(variable('L_TimerRow', ('$INFO[ListItem.ChannelName]$INFO[ListItem.Date,%s]$INFO[ListItem.TimerStatus,%s]' % (DOT, DOT), '!String.IsEmpty(ListItem.ChannelName)')))
	v.append(variable('L_TimerName', ('$INFO[%s.Label]' % li, '!String.IsEmpty(%s.ChannelName)' % li)))
	v.append(variable('L_TimerSays', ('$INFO[%s.Date]$INFO[%s.ChannelName,[CR]]$INFO[%s.TimerStatus,[CR]]$INFO[%s.Plot,[CR][CR]]' % ((li,) * 4), '!String.IsEmpty(%s.ChannelName)' % li)))
	v.append(variable('L_AddMusicFrom', ('$INFO[Container(50).FolderName]', '!String.IsEmpty(Container(50).FolderName)'), ('$LOCALIZE[31158]', None)))
	v.append(variable('L_PVRInfoFacts', ('$INFO[ListItem.EpisodeName]$INFO[ListItem.Genre,%s]' % DOT, '!String.IsEmpty(ListItem.EpisodeName)'), ('$INFO[ListItem.Genre]', None)))
	v.append(E('variable', E('value', '$INFO[%s.StartTime]$INFO[%s.EndTime, - ]$INFO[%s.ChannelName,%s]' % (li, li, li, DOT)),
	           name='L_ChannelNow'))
	v.append(E('variable', E('value', '$INFO[%s.Date]$INFO[%s.ChannelName,  •  ]' % (li, li)), name='L_GuideWhen'))
	g = 'Container(10).ListItem'
	v.append(E('variable', E('value', '$INFO[%s.StartDate]  $INFO[%s.StartTime]$INFO[%s.EndTime, - ]'
	                                  '$INFO[%s.ChannelName,  •  ]$INFO[%s.Genre,  •  ]' % (g, g, g, g, g)),
	           name='L_GuideFocused'))
	l = 'ListItem'
	v.append(Comment('The information dialogs'))
	v.append(E('variable', E('value', '$LOCALIZE[557]', condition='String.IsEqual(ListItem.DBType,artist)'),
	           E('value', '$LOCALIZE[179]', condition='String.IsEqual(ListItem.DBType,song)'),
	           E('value', '$LOCALIZE[558]'), name='L_MusicInfoKind'))
	v.append(E('variable', E('value', '$INFO[%s.Genre]$INFO[%s.Property(Artist_Born),  •  ]' % (l, l),
	                         condition='String.IsEqual(%s.DBType,artist)' % l),
	           E('value', '$INFO[%s.Artist]$INFO[%s.Album,  •  ]$INFO[%s.Duration,  •  ]' % (l, l, l),
	             condition='String.IsEqual(%s.DBType,song)' % l),
	           E('value', '$INFO[%s.Artist]$INFO[%s.Year,  •  ]$INFO[%s.Genre,  •  ]' % (l, l, l)), name='L_MusicInfoFacts'))
	v.append(E('variable', E('value', '$INFO[%s.Property(Artist_Description)]' % l,
	                         condition='String.IsEqual(%s.DBType,artist)' % l),
	           E('value', '$INFO[%s.Comment]' % l, condition='String.IsEqual(%s.DBType,song)' % l),
	           E('value', '$INFO[%s.Property(Album_Description)]' % l), name='L_MusicInfoPlot'))
	v.append(E('variable', E('value', '$INFO[%s.Duration]' % l, condition='!String.IsEmpty(%s.Duration)' % l),
	           E('value', '$INFO[%s.Year]' % l), name='L_MusicInfoRowEnd'))
	v.append(E('variable', E('value', '$INFO[%s.StartDate]  $INFO[%s.StartTime]$INFO[%s.EndTime, - ]'
	                                  % (l, l, l), condition='!String.IsEmpty(%s.StartDate)' % l),
	           E('value', '$INFO[%s.Date]$INFO[%s.Duration,  •  ]' % (l, l)), name='L_PVRInfoWhen'))
	v.append(E('variable', E('value', '$LOCALIZE[208]', condition='Window.IsActive(pvrrecordinginfo)'),
	           E('value', '$LOCALIZE[19687]'), name='L_PVRInfoPlay'))
	v.append(E('variable', E('value', '$INFO[VideoPlayer.ChannelName]', condition='Player.HasVideo'),
	           E('value', '$INFO[MusicPlayer.ChannelName]'), name='L_PlayingChannel'))
	v.append(Comment('The channel and group managers: the other kind (TV or radio), and the groups column'))
	v.append(E('variable', E('value', '$LOCALIZE[19023]', condition=radio), E('value', '$LOCALIZE[19024]'),
	           name='L_PVROtherKind'))
	v.append(E('variable', E('value', '$LOCALIZE[19174]', condition=radio), E('value', '$LOCALIZE[19173]'),
	           name='L_PVRGroupsTitle'))
	return E('includes', *v)


if __name__ == '__main__':
	write('Includes_LumenLibrary.xml', variables(), 'variables of the music, pictures, live TV and games windows')
	for name, build, about in (
			('MyMusicNav.xml', my_music_nav, "Kodi's music browser"),
			('MyMusicPlaylistEditor.xml', my_music_playlist_editor, 'the music playlist editor'),
			('MyPics.xml', my_pics, 'pictures'),
			('MyGames.xml', my_games, 'games'),
			('MyPVRChannels.xml', my_pvr_channels, 'TV and radio channels'),
			('MyPVRGuide.xml', my_pvr_guide, 'the TV and radio guide'),
			('MyPVRRecordings.xml', my_pvr_recordings, 'TV and radio recordings'),
			('MyPVRTimers.xml', my_pvr_timers, 'timers and timer rules'),
			('MyPVRSearch.xml', my_pvr_search, 'guide search'),
			('MyPVRProviders.xml', my_pvr_providers, 'TV and radio providers'),
			('DialogMusicInfo.xml', dialog_music_info, "an album's or an artist's page"),
			('DialogPictureInfo.xml', dialog_picture_info, "a picture's details"),
			('DialogPVRInfo.xml', dialog_pvr_info, "a programme's or a recording's details"),
			('DialogPVRRadioRDSInfo.xml', dialog_pvr_radio_rds_info, "what a radio station sends along"),
			('DialogPVRChannelsOSD.xml', dialog_pvr_channels_osd, 'the channels over Live TV'),
			('DialogPVRChannelGuide.xml', dialog_pvr_channel_guide, "the playing channel's guide"),
			('DialogPVRGuideControls.xml', dialog_pvr_guide_controls, 'ways around the guide'),
			('DialogPVRGuideSearch.xml', dialog_pvr_guide_search, 'guide search'),
			('DialogPVRChannelManager.xml', dialog_pvr_channel_manager, 'the channel manager'),
			('DialogPVRGroupManager.xml', dialog_pvr_group_manager, 'the group manager'),
			('MusicOSD.xml', music_osd, 'the controls while music plays'),
			('MusicVisualisation.xml', music_visualisation, 'the full-screen music player'),
			('SlideShow.xml', slideshow, 'the slideshow'),
			('GameOSD.xml', game_osd, 'the menu over a game'),
			('DialogGameControllers.xml', dialog_game_controllers, "a game controller's buttons")):
		write(name, build(), about)
	print('ok')
