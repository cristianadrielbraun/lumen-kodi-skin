"""Generates the music, pictures, live TV and games windows (rewrite phase 6) from Lumen's components: the browsers
(the media window of build_media.py with the views that suit each), the TV guide, their information dialogs, the
live TV dialogs, and the music, picture and game players' screens. Run: python3 tools/build_library.py

As in build_dialogs.py and build_media.py, every window is written from Kodi's interface: its XML file name and the
control ids Kodi's code fills and reads, noted in each function's docstring with the source file they come from
(github.com/xbmc/xbmc, branches Omega for Kodi 21 and master for Kodi 22; where only one of them has an id it says so).
"""
from build_dialogs import (E, Comment, write, control, box, item_icon, use, vis, label, image, pill, heading, button, pill_button,
                           buttons_row, rows, row_list, dialog, column, column_opening, column_title, veil, veil_side, WIDE_X, WIDE_W, LITE,
                           SCREEN_W, SCREEN_H)
from build_media import media_page, opt, opt_toggle, sort_options, still, view_list, card_focus, watched_marks, TOP, ENABLED
from build_pages import row_look, ROW, SETTINGS_ROW, INVALID, side_toggle, page
from build_player import disc, osd_pill, play_pause_disc, scrub_bar

PVR_TOP = 180


# --- Views ---------------------------------------------------------------------------------------------------------

def view_square(id=53, icons=False):
	"""Icons (Kodi 536): square cards, seven to a row, the title under each (albums, artists, games, pictures,
	channel logos). Items without art show their icon. icons: nothing has art, only icons."""
	CW = 240
	IW, IH = 264, 314

	def card(on):
		return [control('image', *box(20, 20, CW, CW),
		                E('texture', 'lumen/white.png', diffuse='lumen/mask_square.png', colordiffuse='1FFFFFFF')),
		        None if icons else
		        control('image', *box(20, 20, CW, CW), E('texture', '$INFO[ListItem.Art(thumb)]', background='true',
		                                                diffuse='lumen/mask_square.png'),
		                E('aspectratio', 'scale', scalediffuse='false')),
		        control('image', *box(60, 60, CW - 80, CW - 80), E('aspectratio', 'keep'),
		                E('texture', '$INFO[ListItem.Icon]' if icons else '$VAR[L_IconNoThumb]', background='true')),
		        *watched_marks(20, 20, CW, CW),
		        label(20, 268, CW, 36, 'L_Meta', 'lumen_text' if on else 'lumen_text_dim', '$INFO[ListItem.Label]', None,
		              'center', E('scroll', 'true') if on else None)]
	focus, ring = card_focus(id, CW, CW, 'ring_square.png', 'shadow_square.png', CW + 80, CW + 80, '140,140')
	return [control('panel', *box(36, TOP - 16, IW * 7, IH * 3), E('orientation', 'vertical'), E('onup', 9000),
	                E('pagecontrol', 60), E('scrolltime', 240, tween='cubic', easing='out'), E('preloaditems', 2),
	                E('viewtype', 'icon', label='536'),
	                E('itemlayout', *card(False), height=IH, width=IW),
	                E('focusedlayout', control('group', *focus, *card(True), ring), height=IH, width=IW), id=id)]


def library_page(title, opts, views, views_ids, sub='$INFO[Control.GetLabel(12)]', more=(), default=50, backdrop=True):
	"""build_media.media_page with a line of our own under the title (the count, or what the window shows). Label 12
	(Kodi's count) is kept hidden and read into that line."""
	count = [control('label', *box(0, 0, 1, 1), vis('false'), id=12)] if '(12)' in sub else []
	return media_page(title, None, opts, views, *count, *more, views_ids=views_ids, backdrop=backdrop, sub_text=sub,
	                  default=default)


# --- Music, pictures, games ----------------------------------------------------------------------------------------

def my_music_nav():
	"""MyMusicNav.xml: Kodi's music browser, the library and add-ons (WINDOW_MUSIC_NAV; GUIWindowMusicNav.cpp on
	GUIWindowMusicBase.cpp and GUIMediaWindow.cpp): 2 view, 3 sort by, 4 sort order, 8 search (Kodi puts what was
	searched in its label2), 12 how many items, 16 party mode (Kodi marks it), 19 filter, 20 update the library
	(disabled in add-ons). Two views: the list with the focused item's cover and details, and square covers."""
	lib = 'String.StartsWith(Container.FolderPath,musicdb://)'
	return library_page('$VAR[L_MediaTitle]',
	                    [*sort_options(),
	                     opt(19, '$LOCALIZE[587]', 'Container.CanFilter | Container.Filtered'),
	                     opt(8, '$LOCALIZE[137]', lib),
	                     opt_toggle(16, '$LOCALIZE[589]', lib),
	                     opt(20, '$LOCALIZE[653]', '%s + %s' % (lib, ENABLED % 20))],
	                    view_list(50, 'square', '$VAR[L_MusicFacts]', '$VAR[L_MusicPlot]') + view_square(), '50,53')


def my_music_playlist_editor():
	"""MyMusicPlaylistEditor.xml (WINDOW_MUSIC_PLAYLIST_EDITOR; GUIWindowMusicPlaylistEditor.cpp): 50 the music to
	add from and 12 its count, 100 the playlist and 101 its count, 6 open a playlist, 7 save, 8 clear. Two columns,
	like the file manager."""
	W, R, N = 860, 76, 10
	cols = []
	for side, (x, lst, count, other, head) in enumerate(((80, 50, 12, 100, '$INFO[Container(50).FolderName]'),
	                                                     (980, 100, 101, 50, '$LOCALIZE[559]'))):
		cols += [label(x, TOP - 52, W, 40, 'L_Meta', 'lumen_text_dim', head),
		         row_list(lst, x, TOP, W, R, N, 'file', E('onleft' if side else 'onright', other),
		                  E('onright' if side else 'onleft', 'noop'), E('onup', 9000)),
		         label(x, TOP + R * N + 8, W, 36, 'L_Meta', 'lumen_text_dim', '', count, 'right')]
	return E('window', E('defaultcontrol', 50), E('menucontrol', 9000), E('views', 50), E('include', 'L_PageOpen'),
	         E('controls', E('include', 'L_PageBackground'), use('L_PageTitle', label='$LOCALIZE[10503]'),
	           E('include', 'L_PageClock'),
	           control('grouplist', *box(460, 56, 1220, 56), E('orientation', 'horizontal'), E('align', 'right'),
	                   E('itemgap', 12), E('usecontrolcoords', 'true'), E('ondown', 50),
	                   opt(6, '$LOCALIZE[502]'), opt(7, '$LOCALIZE[190]', ENABLED % 7), opt(8, '$LOCALIZE[192]', ENABLED % 8),
	                   id=9000),
	           *cols))


def my_pics():
	"""MyPics.xml: pictures (WINDOW_PICTURES; GUIWindowPictures.cpp): 2, 3, 4 as in every media window, 6 slideshow
	and 7 recursive slideshow (Kodi disables them when there is nothing to show), 9 shuffle (Kodi marks it), 12."""
	thumb = '!String.IsEmpty(ListItem.Art(thumb))'
	return library_page('$VAR[L_MediaTitle]',
	                    [*sort_options(), opt(6, '$LOCALIZE[108]', ENABLED % 6), opt(7, '$LOCALIZE[361]', ENABLED % 7),
	                     opt_toggle(9, '$LOCALIZE[191]')],
	                    view_list(50, 'square', '$INFO[Container(50).ListItem.Label2]', ' ') + view_square(), '50,53')


def my_games():
	"""MyGames.xml: games and game add-ons (WINDOW_GAMES; GUIWindowGames.cpp): 2, 3, 4, 12."""
	return library_page('$VAR[L_MediaTitle]', sort_options(),
	                    view_list(50, 'square', '$INFO[Container(50).ListItem.Label2]') + view_square(), '50,53')


# --- Live TV browsers ----------------------------------------------------------------------------------------------

PVR_SUB = '$VAR[L_PVRKind]$INFO[Control.GetLabel(29),  ·  ]$INFO[Control.GetLabel(30),  ·  ]'


def pvr_headers():
	"""Kodi labels 29 and 30 (what the window shows, the group or provider): read into the line under the title."""
	return [control('label', *box(0, 0, 1, 1), vis('false'), id=29), control('label', *box(0, 0, 1, 1), vis('false'), id=30)]


def channel_row(on, W, ph):
	"""A channel: number, logo, name, what is on now with how far it is, and what follows."""
	text = 'lumen_focus_text' if on else 'lumen_text'
	dim = 'lumen_focus_text' if on else 'lumen_text_dim'
	return [label(16, 4, 56, ph, 'L_Meta', dim, '$INFO[ListItem.ChannelNumberLabel]', None, 'right'),
	        item_icon(88, 4 + (ph - 52) // 2, 52, 52, on),
	        label(160, 4, 300, ph, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.ChannelName]'),
	        label(480, 4, 220, ph // 2 + 6, 'L_Meta', text, '$INFO[ListItem.Title]', None, None),
	        control('progress', *box(480, 4 + ph // 2 + 8, 220, 6), E('info', 'ListItem.Progress'),
	                E('texturebg', 'lumen/bar.png', border='3', colordiffuse='33FFFFFF' if not on else '400B0B0F'),
	                E('midtexture', 'lumen/bar.png', border='3', colordiffuse=text),
	                vis('!String.IsEmpty(ListItem.Title)')),
	        label(732, 4, W - 772, ph, 'L_Meta', dim, '$INFO[ListItem.NextTitle]')]


def view_channels(id=50):
	return view_list(id, 'programme', '$VAR[L_ChannelNow]', '$INFO[Container(%d).ListItem.Plot]' % id,
	                 row_extra=channel_row)


def pvr_page(opts, views, views_ids, default=50):
	return library_page('$VAR[L_PVRTitle]', opts, views, views_ids, sub=PVR_SUB, more=pvr_headers(), default=default)


def my_pvr_channels():
	"""MyPVRChannels.xml: TV and radio channels (WINDOW_TV_CHANNELS, WINDOW_RADIO_CHANNELS; GUIWindowPVRChannels.cpp on
	GUIWindowPVRBase.cpp): 28 the group (Kodi labels it 'Group: ...' and opens a picker), 2, 3, 4, 6 hidden channels
	(Kodi marks it), 31 filter, 29 / 30 what is shown. Views: the channels with now and next, and their logos."""
	return pvr_page([opt(28), *sort_options(), opt_toggle(6, '$LOCALIZE[19022]'), opt(31, '$LOCALIZE[587]')],
	                view_channels() + view_square(icons=True), '50,53')


def my_pvr_recordings():
	"""MyPVRRecordings.xml (WINDOW_TV_RECORDINGS, WINDOW_RADIO_RECORDINGS; GUIWindowPVRRecordings.cpp): 2, 3, 4,
	5 grouped in folders and 7 deleted ones (Kodi marks both), 10 which are shown (Kodi labels it), 29 / 30."""
	from build_media import view_wide
	return pvr_page([*sort_options(), opt_toggle(5, '$LOCALIZE[19145]'), opt_toggle(7, '$LOCALIZE[19179]'), opt(10)],
	                view_list(50) + view_wide(), '50,52')


def my_pvr_timers():
	"""MyPVRTimers.xml: timers and timer rules (WINDOW_TV_TIMERS, _TIMER_RULES and the radio ones;
	GUIWindowPVRTimersBase.cpp): 2, 3, 4, 8 hide disabled ones (Kodi marks it), 29."""
	def timer_row(on, W, ph):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		return [item_icon(24, 4 + (ph - 40) // 2, 40, 40, on),
		        label(84, 4, W - 480, ph, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'),
		        label(W - 400, 4, 372, ph // 2 + 4, 'L_Meta', text, '$INFO[ListItem.ChannelName]', None, 'right'),
		        label(W - 400, 4 + ph // 2 - 4, 372, ph // 2, 'L_Meta', dim,
		              '$INFO[ListItem.Date]$INFO[ListItem.TimerStatus,  ·  ]', None, 'right')]
	return pvr_page([*sort_options(), opt_toggle(8, '$LOCALIZE[19077]')],
	                view_list(50, 'square', '$INFO[Container(50).ListItem.TimerType]',
	                          '$INFO[Container(50).ListItem.Date][CR]$INFO[Container(50).ListItem.ChannelName]',
	                          row_extra=timer_row), '50')


def my_pvr_search():
	"""MyPVRSearch.xml (WINDOW_TV_SEARCH, WINDOW_RADIO_SEARCH; GUIWindowPVRSearch.cpp): 2, 3, 4, 29 / 30 (the search,
	saved or not). The results are guide entries."""
	return pvr_page(sort_options(), view_list(50, 'square', '$VAR[L_GuideWhen]'), '50')


def my_pvr_providers():
	"""MyPVRProviders.xml: TV and radio providers (Kodi 22 only: WINDOW_TV_PROVIDERS, WINDOW_RADIO_PROVIDERS;
	GUIWindowPVRProviders.cpp): 2, 3, 4."""
	return pvr_page(sort_options(), view_list(50, 'square', '$INFO[Container(50).ListItem.Label2]', ' ') +
	                view_square(icons=True), '50,53')


# --- The guide -----------------------------------------------------------------------------------------------------

def epg_grid(id=10, x=80, y=392, w=1760, rows_=8, row=76, channel_w=360, hours=3, ruler_every=6):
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
	               E('rulerlayout', label(12, 0, channel_w - 24, ruler_h, 'L_Meta', 'lumen_text_dim', '$INFO[ListItem.Label]'),
	                 image(0, 14, 2, ruler_h - 28, 'lumen/white.png', '33FFFFFF'), height=ruler_h, width=channel_w),
	               E('channellayout', *channel(False), height=row, width=channel_w),
	               E('focusedchannellayout', *[c for c in channel(True) if c is not None], height=row, width=channel_w),
	               E('itemlayout', *programme(False), height=row, width=40),
	               E('focusedlayout', *programme(True), height=row, width=40), id=id)


def my_pvr_guide():
	"""MyPVRGuide.xml: the TV and radio guide (WINDOW_TV_GUIDE, WINDOW_RADIO_GUIDE; GUIWindowPVRGuide.cpp): the grid
	(10, the window's only view), 28 the group, 29 / 30. Above the grid, the focused programme: title, when, channel,
	plot."""
	li = 'Container(10).ListItem'
	details = control('group', *box(80, 168, 1760, 200), vis('!String.IsEmpty(%s.Title)' % li),
	                  label(0, 0, 1300, 52, 'L_Header', 'lumen_text', '$INFO[%s.Title]$INFO[%s.EpisodeName, · ]' % (li, li)),
	                  label(0, 52, 1300, 36, 'L_Meta', 'lumen_text', '$VAR[L_GuideFocused]'),
	                  control('textbox', *box(0, 96, 1300, 100), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'),
	                          E('label', '$INFO[%s.Plot]' % li)),
	                  control('image', *box(1400, 0, 360, 203), E('texture', '$INFO[%s.EpgEventIcon]' % li, background='true',
	                                                             diffuse='lumen/mask_landscape.png'),
	                          E('aspectratio', 'scale', scalediffuse='false'), use('L_FadeTime', time='200')))
	return library_page('$VAR[L_PVRTitle]', [opt(28)], [details, epg_grid()], '10', sub=PVR_SUB, more=pvr_headers(),
	                    default=10, backdrop=False)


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
	X = 80 + C + 56
	cover = [control('image', *box(80, 140, C, C),
	                 E('texture', 'lumen/white.png', diffuse='lumen/mask_square.png', colordiffuse='1FFFFFFF')),
	         control('image', *box(80, 140, C, C), E('texture', '$INFO[ListItem.Art(thumb)]', background='true',
	                                                   diffuse='lumen/mask_square.png'),
	                 E('aspectratio', 'scale', scalediffuse='false'))]
	head = [label(X, 140, 1840 - X, 40, 'L_Meta', 'lumen_text_dim', '$VAR[L_MusicInfoKind]'),
	        label(X, 180, 1840 - X, 84, 'L_PageTitle', 'lumen_text', '$INFO[ListItem.Label]'),
	        label(X, 268, 1840 - X, 40, 'L_Meta', 'lumen_text', '$VAR[L_MusicInfoFacts]'),
	        control('textbox', *box(X, 324, 1840 - X, 216), E('font', 'L_Plot'), E('textcolor', 'lumen_text'),
	                E('autoscroll', '!System.IdleTime(60)', delay='10000', time='3000', repeat='10000'), E('label', '$VAR[L_MusicInfoPlot]'))]

	def b(id, cond=None):
		return pill_button(id, None, cond, E('ondown', 50))
	buttons = control('grouplist', *box(80, 596, 1760, 64), E('orientation', 'horizontal'), E('itemgap', 16),
	                  E('usecontrolcoords', 'true'), E('ondown', 50),
	                  b(8), b(12, ENABLED % 12), b(7, ENABLED % 7), b(6, ENABLED % 6), b(10, ENABLED % 10), id=9000)
	RW, RH = 880, 76

	def row(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		return [label(24, 4, 52, RH - 8, 'L_Meta', dim, '$INFO[ListItem.TrackNumber]', None, 'right'),
		        label(96, 4, RW - 96 - 220, RH - 8, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'),
		        label(RW - 236, 4, 196, RH - 8, 'L_Meta', dim, '$VAR[L_MusicInfoRowEnd]', None, 'right')]
	songs = control('panel', *box(80, 700, 1760, RH * 4), E('orientation', 'horizontal'), E('onup', 9000),
	                E('scrolltime', 200, tween='cubic', easing='out'), *focus_rows(50, RW - 16, RH, row), id=50)
	return E('window', E('defaultcontrol', 9000, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'), E('include', 'L_PageOpen'),
	         E('controls', *info_backdrop(), *cover, *head, buttons, songs,
	           E('include', 'L_PageClock')),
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
	W, H, pad = 1600, 800, 56
	X, Y = (SCREEN_W - W) // 2, (SCREEN_H - H) // 2
	guide = 'Window.IsActive(pvrguideinfo)'
	AW, AH = 480, 270
	wide = '!String.IsEmpty(ListItem.EpgEventIcon)'
	art = control('group', *box(W - pad - AW, 56, AW, AH),
	              image(0, 0, AW, AH, 'lumen/card14.png', '14FFFFFF', '14'),
	              control('image', *box(0, 0, AW, AH), E('texture', '$INFO[ListItem.EpgEventIcon]', background='true',
	                                                     diffuse='lumen/mask_landscape.png'),
	                      E('aspectratio', 'scale', scalediffuse='false'), vis(wide)),
	              control('image', *box((AW - 200) // 2, (AH - 200) // 2, 200, 200),
	                      E('texture', '$INFO[ListItem.Icon]', background='true'), E('aspectratio', 'keep'), vis('!' + wide)))
	TW = W - 2 * pad - AW - 40
	text = [label(pad, 56, TW, 40, 'L_Meta', 'lumen_text_dim',
	              '$INFO[ListItem.ChannelNumberLabel,,  ]$INFO[ListItem.ChannelName]'),
	        control('textbox', *box(pad, 100, TW, 112), E('font', 'L_Header'), E('textcolor', 'lumen_text'),
	                E('label', '$INFO[ListItem.Title]')),
	        label(pad, 216, TW, 40, 'L_Meta', 'lumen_text', '$VAR[L_PVRInfoWhen]'),
	        label(pad, 256, TW, 40, 'L_Meta', 'lumen_text_dim', '$INFO[ListItem.EpisodeName]$INFO[ListItem.Genre,  ·  ]'),
	        label(pad, 296, TW, 36, 'L_Meta', 'FFE5484D', '$LOCALIZE[19158]', None, None, vis('ListItem.IsRecording')),
	        control('textbox', *box(pad, 356, W - 2 * pad, H - 356 - 136), E('font', 'L_Plot'), E('textcolor', 'lumen_text'),
	                E('autoscroll', '!System.IdleTime(60)', delay='10000', time='3000', repeat='10000'), E('label', '$INFO[ListItem.Plot]'))]

	def b(id, text, cond=None):
		return pill_button(id, text, cond)
	buttons = control('grouplist', *box(pad, H - 112, W - 2 * pad, 64), E('orientation', 'horizontal'), E('itemgap', 16),
	                  E('usecontrolcoords', 'true'),
	                  b(10, '$LOCALIZE[19190]', guide), b(5, '$LOCALIZE[19000]', guide),
	                  b(8, '$VAR[L_PVRInfoPlay]'), b(6, None, guide), b(9, '$LOCALIZE[19061]', guide),
	                  b(11, '$LOCALIZE[826]', guide), b(4, '$LOCALIZE[19003]'), b(7, '$LOCALIZE[186]'), id=9000)
	return dialog(control('group', *box(X, Y, W, H), use('L_Panel', width=str(W), height=str(H)), art, *text, buttons),
	              default=9000)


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
	W, H, pad = 1300, 800, 56
	X, Y = (SCREEN_W - W) // 2, (SCREEN_H - H) // 2
	spin = control('spincontrol', *box(W - pad - 80, 196, 40, 40), *spin_look('lumen_text'), E('font', 'L_MenuFocus'),
	               E('textcolor', 'lumen_text'), E('align', 'right'), E('aligny', 'center'), E('textoffsetx', 20),
	               E('onup', 10), E('ondown', 10), id=21)
	info = control('group',
	               label(pad, 188, 400, 56, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[19033]'),
	               spin,
	               control('textbox', *box(pad, 264, W - 2 * pad, H - 264 - 136), E('font', 'L_Plot'),
	                       E('textcolor', 'lumen_text'), E('autoscroll', '!System.IdleTime(60)', delay='8000', time='3000', repeat='8000'),
	                       id=22), id=70)
	return dialog(control('group', *box(X, Y, W, H), use('L_Panel', width=str(W), height=str(H)),
	                      heading(pad, 44, W - 2 * pad, None, '$INFO[MusicPlayer.ChannelName]'),
	                      label(pad, 100, W - 2 * pad, 44, 'L_Meta', 'lumen_text', '$INFO[RDS.Artist]$INFO[RDS.Title,  ·  ]'),
	                      info,
	                      label(pad, 264, W - 2 * pad, 56, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[19055]', None, None,
	                            vis('!Control.IsVisible(70)')),
	                      buttons_row(9001, pad, H - 112, W - 2 * pad, [pill_button(10, '$LOCALIZE[186]', None, E('onup', 21))])),
	              default=10)


# --- Live TV during playback: the channels and the channel's guide -------------------------------------------------

def side_sheet(title, *controls, default=11, W=760):
	"""A sheet on the left over the video (Live TV's channel list and channel guide; the top bar shows the clock)."""
	return E('window', E('defaultcontrol', default, always='true'), E('include', 'L_WinSlideLeft'),
	         E('depth', 'L_Depth'),
	         E('controls', use('L_Panel', left='24', top='24', width=str(W), height='1032'),
	           heading(72, 64, W - 96, None, title), *controls),
	         type='dialog')


def dialog_pvr_channels_osd():
	"""DialogPVRChannelsOSD.xml: the channels, over Live TV (WINDOW_DIALOG_PVR_OSD_CHANNELS;
	GUIDialogPVRChannelsOSD.cpp on GUIDialogPVRItemsViewBase.cpp): 11 the channels (OK switches, Info opens the
	programme). Each row: number, logo, name, what is on and how far it is; a dot on the one playing."""
	W, RH = 712, 104

	def row(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		return [label(12, 4, 56, RH - 8, 'L_Meta', dim, '$INFO[ListItem.ChannelNumberLabel]', None, 'right'),
		        item_icon(84, (RH - 64) // 2, 64, 64, on),
		        label(168, 14, W - 168 - 64, 40, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.ChannelName]'),
		        label(168, 52, W - 168 - 64, 30, 'L_Meta', dim, '$INFO[ListItem.Title]'),
		        control('progress', *box(168, RH - 18, W - 168 - 64, 4), E('info', 'ListItem.Progress'),
		                E('texturebg', 'lumen/bar.png', border='2', colordiffuse='400B0B0F' if on else '33FFFFFF'),
		                E('midtexture', 'lumen/bar.png', border='2', colordiffuse=text),
		                vis('!String.IsEmpty(ListItem.Title)')),
		        image(W - 44, (RH - 16) // 2, 16, 16, 'lumen/disc.png', 'FFE5484D', None, 'ListItem.IsPlaying')]
	channels = control('list', *box(48, 140, W, RH * 8), E('orientation', 'vertical'), E('pagecontrol', 60),
	                   E('onright', 60), E('scrolltime', 200, tween='cubic', easing='out'),
	                   *focus_rows(11, W, RH, row), id=11)
	return side_sheet('$LOCALIZE[19019]', channels, use('L_ScrollBar', of='11', left=str(24 + 760 - 20), top='144', height=str(RH * 8 - 8)))


def dialog_pvr_channel_guide():
	"""DialogPVRChannelGuide.xml: the playing channel's guide, over Live TV (WINDOW_DIALOG_PVR_CHANNEL_GUIDE;
	GUIDialogPVRChannelGuide.cpp on GUIDialogPVRItemsViewBase.cpp): 11 the programmes (OK and Info open one).
	Each row: the start time and the title, a red dot when it will be recorded; the focused one's text below."""
	W, RH = 712, 76
	li = 'Container(11).ListItem'

	def row(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		return [label(24, 4, 100, RH - 8, 'L_Meta', dim, '$INFO[ListItem.StartTime]'),
		        label(132, 4, W - 132 - 64, RH - 8, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Title]'),
		        image(W - 44, (RH - 16) // 2, 16, 16, 'lumen/disc.png', 'FFE5484D', None, 'ListItem.HasTimer | ListItem.IsRecording')]
	guide = control('list', *box(48, 140, W, RH * 8), E('orientation', 'vertical'), E('pagecontrol', 60),
	                E('onright', 60), E('scrolltime', 200, tween='cubic', easing='out'), *focus_rows(11, W, RH, row), id=11)
	about = control('group', *box(72, 140 + RH * 8 + 24, 664, 1056 - 140 - RH * 8 - 64),
	                label(0, 0, 664, 36, 'L_Meta', 'lumen_text', '$INFO[%s.StartTime]$INFO[%s.EndTime, - ]$INFO[%s.Genre,  ·  ]' % (li, li, li)),
	                still(11, control('textbox', *box(0, 44, 664, 1056 - 140 - RH * 8 - 64 - 44), E('font', 'L_Meta'),
	                                  E('textcolor', 'lumen_text_dim'), E('label', '$INFO[%s.Plot]' % li))))
	return side_sheet('$VAR[L_PlayingChannel]', guide, about,
	                  use('L_ScrollBar', of='11', left=str(24 + 760 - 20), top='144', height=str(RH * 8 - 8)))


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
		rows_.append(label(56, y, 200, 64, 'L_Meta', 'lumen_text_dim', title))
		rows_.append(control('grouplist', *box(256, y, 1872 - 256 - 40, 64), E('orientation', 'horizontal'),
		                     E('itemgap', 12), E('usecontrolcoords', 'true'),
		                     E('onup', groups[i - 1][0] if i else groups[-1][0]),
		                     E('ondown', groups[(i + 1) % len(groups)][0]), *buttons, id=gid))
	return E('window', E('defaultcontrol', 100, always='true'), E('include', 'L_DialogOpen'),
	         E('controls', control('group', *box(24, SCREEN_H - 24 - H, 1872, H), use('L_Panel', width='1872', height=str(H)),
	                               heading(56, 40, 1760, None, '$LOCALIZE[19326]'), *rows_)),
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
	LW, RH = 960, 88
	inactive = '!ListItem.Property(ActiveChannel)'

	def row(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		out = [label(12, 4, 64, RH - 8, 'L_Meta', dim, '$INFO[ListItem.Property(Number)]', None, 'right'),
		       image(96, (RH - 56) // 2, 56, 56, '$INFO[ListItem.Property(Icon)]', None, None, None, E('aspectratio', 'keep'))]
		for active, colour in ((True, text), (False, 'lumen_disabled')):
			out.append(label(172, 12, LW - 172 - 120, 40, 'L_MenuFocus' if on else 'L_Menu', colour,
			                 '$INFO[ListItem.Property(Name)]', None, None, vis(('!' + inactive) if active else inactive)))
		out.append(label(172, 50, LW - 172 - 120, 30, 'L_Meta', dim, '$INFO[ListItem.Property(ClientName)]'))
		out.append(image(LW - 64, (RH - 32) // 2, 32, 32, 'lumen/osd_lock.png', text, None,
		                 'ListItem.Property(ParentalLocked)'))
		return out
	channels = control('list', *box(80, 180, LW, RH * 9), E('orientation', 'vertical'), E('onright', 7),
	                   E('ondown', 9001), E('scrolltime', 200, tween='cubic', easing='out'), E('pagecontrol', 60),
	                   *focus_rows(20, LW, RH, row), id=20)
	RX, RWD = 80 + LW + 64, 1840 - (80 + LW + 64)
	logo = control('group', *box(RX, 180, RWD, 200),
	               image(0, 0, 200, 200, 'lumen/card14.png', '14FFFFFF', '14'),
	               Comment("Kodi only enables or disables 10: the picture is the focused channel's Icon property"),
	               control('image', *box(24, 24, 152, 152), E('texture', '$INFO[Container(20).ListItem.Property(Icon)]'),
	                       E('aspectratio', 'keep'), id=10))
	settings = control('grouplist', *box(RX, 404, RWD, 520), E('itemgap', 4), E('onleft', 20), E('ondown', 9001),
	                   E('onup', 'noop'),
	                   toggle_row(7, '$LOCALIZE[19074]', RWD), edit_row(8, '$LOCALIZE[19201]', RWD),
	                   control('button', *row_look(RWD), E('label', '$LOCALIZE[19202]'), id=9),
	                   toggle_row(12, '$LOCALIZE[19206]', RWD), spin_row(13, '$LOCALIZE[19200]', RWD),
	                   toggle_row(14, '$LOCALIZE[19267]', RWD), id=9000)
	foot = buttons_row(9001, 80, 976, 1760, [pill_button(31, '$LOCALIZE[19204]', ENABLED % 31),
	                                        pill_button(30, '$LOCALIZE[19205]'), pill_button(35, '$LOCALIZE[19041]'),
	                                        pill_button(34, '$VAR[L_PVROtherKind]'),
	                                        pill_button(4, '$LOCALIZE[186]'), pill_button(5, '$LOCALIZE[14070]', ENABLED % 5),
	                                        pill_button(6, '$LOCALIZE[222]')], E('onup', 20), align='left')
	return page(channels, use('L_ScrollBar', of='20', id='60', left=str(80 + LW + 20), top='184', height=str(RH * 9 - 8)), logo, settings, foot, title='$LOCALIZE[19199]  ·  $VAR[L_PVRKind]', default=20, kind='dialog')


def dialog_pvr_group_manager():
	"""DialogPVRGroupManager.xml (WINDOW_DIALOG_PVR_GROUP_MANAGER; GUIDialogPVRGroupManager.cpp): 13 the groups,
	12 the group's channels, 11 the channels not in it (OK moves a channel across); 20 the group's name, 21 / 22 the
	two lists' titles (Kodi labels all three); 25 hide the group (Kodi marks it), 26 new group, 27 rename,
	28 delete (Kodi enables it when the group can go), 34 switch between TV and radio, 35 recreate its picture,
	29 OK. A page in three columns."""
	CW, RH, gap = 552, 76, 52
	cols = [80 + i * (CW + gap) for i in range(3)]

	def row(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		return [label(12, 4, 56, RH - 8, 'L_Meta', dim, '$INFO[ListItem.ChannelNumberLabel]', None, 'right'),
		        item_icon(84, (RH - 44) // 2, 44, 44, on),
		        label(144, 4, CW - 168, RH - 8, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]')]

	def group_row(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		return [label(28, 4, CW - 56, RH - 8, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]')]

	def column(list_id, x, content, left, right):
		return control('list', *box(x, 252, CW, RH * 9), E('orientation', 'vertical'), E('onleft', left), E('onright', right),
		               E('ondown', 9001), E('scrolltime', 200, tween='cubic', easing='out'), E('pagecontrol', 47 + list_id),
		               *focus_rows(list_id, CW, RH, content), id=list_id)
	titles = [label(cols[0] + 28, 188, CW - 28, 48, 'L_Meta', 'lumen_text_dim', '$VAR[L_PVRGroupsTitle]'),
	          label(cols[1] + 28, 188, CW - 28, 48, 'L_Meta', 'lumen_text_dim', None, 22),
	          label(cols[2] + 28, 188, CW - 28, 48, 'L_Meta', 'lumen_text_dim', None, 21),
	          control('label', *box(0, 0, 1, 1), vis('false'), id=20)]
	foot = buttons_row(9001, 80, 976, 1760, [toggle_row_pill(25, '$LOCALIZE[19289]'), pill_button(26, '$LOCALIZE[15019]'),
	                                        pill_button(27, '$LOCALIZE[118]'), pill_button(28, '$LOCALIZE[117]', ENABLED % 28),
	                                        pill_button(35, '$LOCALIZE[20019]'), pill_button(34, '$VAR[L_PVROtherKind]'),
	                                        pill_button(29, '$LOCALIZE[186]')], E('onup', 13), align='left')
	bars = [use('L_ScrollBar', of=str(lid), id=str(47 + lid), left=str(x + CW + 22), top='256', height=str(RH * 9 - 8))
	        for lid, x in ((13, cols[0]), (12, cols[1]), (11, cols[2]))]
	return page(column(13, cols[0], group_row, 11, 12), column(12, cols[1], row, 13, 11), column(11, cols[2], row, 12, 13),
	            *bars, *titles, foot, title='$LOCALIZE[19048]  ·  $VAR[L_PVRKind]', default=13, kind='dialog')


def toggle_row_pill(id, text):
	"""A switch beside pill buttons: a pill with the switch at its right end."""
	return side_toggle(id, text, width=320, back='lumen_button', height=64)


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
	               control('image', *box(80, 760, 240, 240), E('texture', '$INFO[Player.Art(thumb)]', background='true',
	                                                         diffuse='lumen/mask_square.png'),
	                       E('aspectratio', 'scale', scalediffuse='false')),
	               label(360, 780, 1480, 80, 'L_PageTitle', 'lumen_text', '$INFO[%s.Title]' % mp),
	               label(360, 868, 1480, 44, 'L_Menu', 'lumen_text', '$INFO[%s.Artist]' % mp),
	               label(360, 912, 1480, 40, 'L_Meta', 'lumen_text_dim', '$INFO[%s.Album]$INFO[%s.Year,  ·  ]' % (mp, mp)),
	               label(360, 960, 1480, 40, 'L_Meta', 'lumen_text_dim',
	                     '$LOCALIZE[19031]: $INFO[%s.offset(1).Title]$INFO[%s.offset(1).Artist,  ·  ]' % (mp, mp), None, None,
	                     vis('!String.IsEmpty(%s.offset(1).Title)' % mp)))
	return E('window',
	         E('controls',
	           E('include', 'L_PageBackground'),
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
	                                 '$INFO[Slideshow.SlideIndex]$INFO[Slideshow.Resolution,  ·  ]$INFO[Slideshow.EXIFDate,  ·  ]'))),
	           control('group', *box(1920 - 80 - 72, 64, 72, 72),
	                   image(0, 0, 72, 72, 'lumen/disc.png', '99000000'),
	                   image(4, 4, 64, 64, 'lumen/osd_pause.png'), id=13)))


def game_osd():
	"""GameOSD.xml: the menu over a game (WINDOW_DIALOG_GAME_OSD; DialogGameOSD.cpp, DialogGameOSDHelp.cpp): 1101 the
	hint (Kodi sets 'Press ... to open the in-game menu' and, once it has been seen, turns off Kodi's setting
	gamesgeneral.showosdhelp, which shows it); in Kodi 22 also 1200 the players (Kodi fills it). The game's name at
	the top; at the bottom resume, saves, reset, the game settings (Lumen's menu, Custom_1101) and stop."""
	menu = [E('onclick', 'SetProperty(lumen.menu,games,home)'), E('onclick', 'ActivateWindow(1101)')]
	row = control('grouplist', *box(80, 960, 1760, 64), E('orientation', 'horizontal'), E('itemgap', 18),
	              E('onup', 'noop'), E('ondown', 'noop'),
	              osd_pill(611, '$LOCALIZE[35277]', E('onclick', 'Dialog.Close(gameosd)')),
	              osd_pill(612, '$LOCALIZE[35249]', E('onclick', 'ActivateWindow(ingamesaves)')),
	              osd_pill(613, '$LOCALIZE[13007]', E('onclick', 'PlayerControl(Reset)')),
	              disc(614, 'osd_settings', *menu),
	              disc(615, 'osd_stop', E('onclick', 'PlayerControl(Stop)')), id=610)
	players = control('list', *box(1920 - 80 - 600, 64, 600, 72), E('orientation', 'horizontal'),
	                  E('itemlayout', image(0, 4, 64, 64, '$INFO[ListItem.Icon]', None, None, None, E('aspectratio', 'keep')),
	                    label(76, 4, 104, 64, 'L_Meta', 'lumen_text_dim', '$INFO[ListItem.Label]'), height=72, width=200),
	                  E('focusedlayout', image(0, 4, 64, 64, '$INFO[ListItem.Icon]', None, None, None, E('aspectratio', 'keep')),
	                    label(76, 4, 104, 64, 'L_Meta', 'lumen_text', '$INFO[ListItem.Label]'), height=72, width=200),
	                  id=1200)
	return E('window', E('defaultcontrol', 611, always='true'), E('depth', 'L_Depth'),
	         E('controls',
	           control('group', E('include', 'L_OSDControlsIn'),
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
	CW, FW = 420, 640
	FX = 1840 - FW
	return page(control('grouplist', *box(80, 180, CW, 760), E('itemgap', 4), E('onright', 5), E('ondown', 9001), id=3),
	            control('gamecontroller', *box(80 + CW + 60, 200, FX - 80 - CW - 120, 560), E('texture', ''), id=31),
	            control('textbox', *box(80 + CW + 60, 780, FX - 80 - CW - 120, 140), E('font', 'L_Meta'),
	                    E('textcolor', 'lumen_text_dim'), E('align', 'center'), id=32),
	            control('grouplist', *box(FX, 180, FW, 760), E('itemgap', 4), E('onleft', 3), E('ondown', 9001),
	                    E('pagecontrol', 60), id=5),
	            use('L_ScrollBar', of='5', left=str(1840 + 16), top='184', height='752'),
	            control('button', *row_look(CW, 72), id=10),
	            control('button', *row_look(FW), id=7),
	            control('label', E('width', FW), E('height', 60), E('font', 'L_Meta'), E('textcolor', 'lumen_text_dim'),
	                    E('aligny', 'bottom'), E('textoffsetx', 36), id=8),
	            control('image', E('width', FW), E('height', 24), E('texture', 'lumen/separator.png', colordiffuse='lumen_soft'), id=9),
	            buttons_row(9001, 80, 976, 1760, [pill_button(17, '$LOCALIZE[10043]'), pill_button(19, '$LOCALIZE[13007]'),
	                                             pill_button(21, '$LOCALIZE[35019]'), pill_button(20, '$LOCALIZE[21452]'),
	                                             pill_button(22, '$LOCALIZE[35021]'), pill_button(18, '$LOCALIZE[15067]')],
	                        E('onup', 3), align='left'),
	            title='$LOCALIZE[35234]', default=3, kind='dialog')


# --- Variables -----------------------------------------------------------------------------------------------------

def variables():
	v = []
	li = 'Container.ListItem'
	v.append(Comment('Music: under the title in the list view, and its text'))
	v.append(E('variable',
	           E('value', '$INFO[%s.Artist]$INFO[%s.Album,  ·  ]$INFO[%s.Duration,  ·  ]' % (li, li, li),
	             condition='String.IsEqual(%s.DBType,song)' % li),
	           E('value', '$INFO[%s.Artist]$INFO[%s.Year,  ·  ]$INFO[%s.Genre,  ·  ]' % (li, li, li),
	             condition='String.IsEqual(%s.DBType,album)' % li),
	           E('value', '$INFO[%s.Genre]$INFO[%s.Property(Artist_Born),  ·  ]' % (li, li),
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
	v.append(E('variable', E('value', '$LOCALIZE[19021]', condition='String.IsEqual(Window.Property(IsRadio),true)'),
	           E('value', '$LOCALIZE[19020]'), name='L_PVRKind'))
	v.append(E('variable', E('value', '$INFO[%s.StartTime]$INFO[%s.EndTime, - ]$INFO[%s.Title,  ·  ]' % (li, li, li)),
	           name='L_ChannelNow'))
	v.append(E('variable', E('value', '$INFO[%s.Date]$INFO[%s.ChannelName,  ·  ]' % (li, li)), name='L_GuideWhen'))
	g = 'Container(10).ListItem'
	v.append(E('variable', E('value', '$INFO[%s.StartDate]  $INFO[%s.StartTime]$INFO[%s.EndTime, - ]'
	                                  '$INFO[%s.ChannelName,  ·  ]$INFO[%s.Genre,  ·  ]' % (g, g, g, g, g)),
	           name='L_GuideFocused'))
	l = 'ListItem'
	v.append(Comment('The information dialogs'))
	v.append(E('variable', E('value', '$LOCALIZE[557]', condition='String.IsEqual(ListItem.DBType,artist)'),
	           E('value', '$LOCALIZE[179]', condition='String.IsEqual(ListItem.DBType,song)'),
	           E('value', '$LOCALIZE[558]'), name='L_MusicInfoKind'))
	v.append(E('variable', E('value', '$INFO[%s.Genre]$INFO[%s.Property(Artist_Born),  ·  ]' % (l, l),
	                         condition='String.IsEqual(%s.DBType,artist)' % l),
	           E('value', '$INFO[%s.Artist]$INFO[%s.Album,  ·  ]$INFO[%s.Duration,  ·  ]' % (l, l, l),
	             condition='String.IsEqual(%s.DBType,song)' % l),
	           E('value', '$INFO[%s.Artist]$INFO[%s.Year,  ·  ]$INFO[%s.Genre,  ·  ]' % (l, l, l)), name='L_MusicInfoFacts'))
	v.append(E('variable', E('value', '$INFO[%s.Property(Artist_Description)]' % l,
	                         condition='String.IsEqual(%s.DBType,artist)' % l),
	           E('value', '$INFO[%s.Comment]' % l, condition='String.IsEqual(%s.DBType,song)' % l),
	           E('value', '$INFO[%s.Property(Album_Description)]' % l), name='L_MusicInfoPlot'))
	v.append(E('variable', E('value', '$INFO[%s.Duration]' % l, condition='!String.IsEmpty(%s.Duration)' % l),
	           E('value', '$INFO[%s.Year]' % l), name='L_MusicInfoRowEnd'))
	v.append(E('variable', E('value', '$INFO[%s.StartDate]  $INFO[%s.StartTime]$INFO[%s.EndTime, - ]'
	                                  % (l, l, l), condition='!String.IsEmpty(%s.StartDate)' % l),
	           E('value', '$INFO[%s.Date]$INFO[%s.Duration,  ·  ]' % (l, l)), name='L_PVRInfoWhen'))
	v.append(E('variable', E('value', '$LOCALIZE[208]', condition='Window.IsActive(pvrrecordinginfo)'),
	           E('value', '$LOCALIZE[19687]'), name='L_PVRInfoPlay'))
	v.append(E('variable', E('value', '$INFO[VideoPlayer.ChannelName]', condition='Player.HasVideo'),
	           E('value', '$INFO[MusicPlayer.ChannelName]'), name='L_PlayingChannel'))
	v.append(Comment('The channel and group managers: the other kind (TV or radio), and the groups column'))
	radio = 'String.IsEqual(Window.Property(IsRadio),true)'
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
