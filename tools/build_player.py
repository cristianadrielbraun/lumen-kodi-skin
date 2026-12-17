"""Generates the player's windows (rewrite phase 4) from Lumen's components: the controls (VideoOSD), the full-screen
video window, the Info key's window, the mini player, process information, Kodi's subtitle search and bookmarks.
Run: python3 tools/build_player.py

Like build_dialogs.py (whose helpers it uses), every window is written from Kodi's interface: its XML file name and
the control ids Kodi's code fills and reads, noted in each function's docstring with the source file they come from
(github.com/xbmc/xbmc, branches Omega for Kodi 21 and master for Kodi 22; the ids are the same in both). Process
information also shows the three Amlogic fields of CoreELEC's Kodi (github.com/CoreELEC/xbmc, GUIInfoManager.cpp:
Player.Process(amlogic.*)); they are empty, and their rows hidden, on any other Kodi.

The bottom of the player (title, bar, times: DialogSeekBar.xml), the clock (Custom_1109_TopBarOverlay.xml) and what
they share (Includes_LumenPlayer.xml) are written by hand; the track popovers come from build_osd_tracks.py.
"""
from build_dialogs import (E, Comment, write, control, box, include, use, vis, label, image, pill, heading, nav,
                           button, pill_button, buttons_row, rows, LITE, SCREEN_W, SCREEN_H)

LIVE = 'VideoPlayer.Content(livetv)'


def disc(id, icon, *more):
	"""A round icon button of the player (L_OSDDisc: Includes_LumenPlayer.xml)."""
	return control('radiobutton', use('L_OSDDisc', icon='lumen/%s.png' % icon), *more, id=id)


def osd_pill(id, text, *more):
	return control('button', E('include', 'L_OSDPill'), E('label', text), *more, id=id)


def chain(buttons):
	"""For a row of buttons that may each be hidden: (id, shown) pairs, shown None for always there. Returns, for
	each place in the row, the navigation fallbacks to the first button that is there from that place on."""
	out = []
	for i in range(len(buttons)):
		targets, before = [], []
		for bid, shown in buttons[i:]:
			conds = ([shown] if shown else []) + ['![%s]' % b for b in before]
			targets.append((bid, ' + '.join(conds)) if conds else bid)
			if not shown:
				break
			before.append(shown)
		out.append(targets)
	return out


def play_pause_disc(id=613):
	"""The round play / pause button: the play icon while paused (or winding), pause while playing."""
	return control('radiobutton', *box(None, None, 64, 64), E('label', ''), E('font', ''),
	               E('texturefocus', 'lumen/disc.png', colordiffuse='FFFFFFFF'),
	               E('texturenofocus', 'lumen/disc.png', colordiffuse='40FFFFFF'),
	               *[E('textureradio%s%s' % (state, f), 'lumen/osd_%s.png' % icon,
	                   colordiffuse='FF141418' if f == 'focus' else None)
	                 for state, icon in (('on', 'play'), ('off', 'pause')) for f in ('focus', 'nofocus')],
	               E('radioposx', 1), E('radioposy', 1), E('radiowidth', 62), E('radioheight', 62),
	               E('selected', 'Player.Paused | Player.Forwarding | Player.Rewinding'),
	               E('onclick', 'PlayerControl(Play)'), vis('Player.PauseEnabled'), id=id)


def scrub_bar(down=610):
	"""The seek bar as a control of the OSD: a button over DialogSeekBar's bar (691, nothing drawn) and a bigger dot
	over its dot while it has the focus. Left and right skip, OK plays or pauses; down goes to control `down`."""
	def scrub_dot(info, action, live):
		# the same span as DialogSeekBar's dot (slider 401: x 80, 1760 wide, its top 872 - 16) so the two sit on one
		# spot: Kodi centres a nib at left + share played x width (GUISliderControl.cpp), both nibs 40 x 40
		return control('slider', *box(80, 856, 1760, 40),
		               E('texturesliderbar', 'lumen/osd_nib_big.png', colordiffuse='00FFFFFF'),
		               E('textureslidernib', 'lumen/osd_nib_big.png'), E('textureslidernibfocus', 'lumen/osd_nib_big.png'),
		               E('info', info), E('action', action), E('onup', 'noop'), E('ondown', down),
		               vis('Control.HasFocus(691) + %s%s' % ('' if live else '!', LIVE)))
	scrub = control('group', vis('Player.SeekEnabled'),
	                Comment('the bar as a button: nothing drawn, the dot above shows it has the focus'),
	                control('button', *box(80, 856, 1760, 40), E('texturenofocus'), E('texturefocus'), E('label', ''),
	                        E('onfocus', 'SetProperty(lumen.osd.scrub,1,home)'), E('onunfocus', 'ClearProperty(lumen.osd.scrub,home)'),
	                        E('onclick', 'PlayerControl(Play)'),
	                        E('onleft', 'StepBack'), E('ondown', down), E('onup', 'noop'),
	                        Comment('paused, right steps one frame'),
	                        *nav('onright', ('PlayerControl(FrameAdvance(1))', 'Player.Paused'), ('StepForward', '!Player.Paused')),
	                        id=691),
	                scrub_dot('Player.Seekbar', 'seek', False), scrub_dot('PVR.TimeShiftSeekbar', 'pvr.seek', True), id=690)
	return scrub


# --- VideoOSD.xml --------------------------------------------------------------------------------------------------

def video_osd():
	"""VideoOSD.xml: the controls during video (WINDOW_DIALOG_VIDEO_OSD; CGUIDialogVideoOSD drives no control ids).
	Under the bar that DialogSeekBar draws: round transport buttons on the left (previous, back 10 s, play / pause,
	forward 10 s, next, stop, record on Live TV) and on the right the pills of discs, Live TV and playlists, then the
	round Subtitles, Audio, Download subtitles, Info and Settings buttons.
	Subtitles and Audio: OK cycles the tracks through Lumen's service, Up opens the list of them above the button
	(build_osd_tracks.py; the service fills it: plugin.video.lumen lumen/osdtracks.py). Settings opens Lumen's menu
	(Custom_1101). Up from the buttons gives the bar the focus (button 691, out of sight): left and right skip, OK
	plays or pauses, the dot grows and DialogSeekBar shows the hint (Window(Home).Property(lumen.osd.scrub)).
	Left and right run on past either end into the other row, to the next button that is there."""
	prev_shown = 'Player.HasSceneMarkers | Player.ChapterCount | Integer.IsGreater(Playlist.Length(video),1) | [Player.SeekEnabled + %s]' % LIVE
	next_shown = 'Player.HasSceneMarkers | Player.ChapterCount | Integer.IsGreater(Playlist.Length(video),1) | PVR.IsTimeShift'
	skip_shown = 'Player.SeekEnabled + !%s' % LIVE
	record_shown = 'PVR.CanRecordPlayingChannel + %s' % LIVE
	subs_shown = '!%s | VideoPlayer.HasSubtitles' % LIVE.replace('livetv', 'LiveTV')
	left = [(611, prev_shown), (612, skip_shown), (613, 'Player.PauseEnabled'), (614, skip_shown), (615, next_shown),
	        (616, None), (617, record_shown)]
	right = [(621, 'VideoPlayer.HasMenu'), (622, LIVE), (623, LIVE + ' + VideoPlayer.HasEPG'),
	         (624, 'Integer.IsGreater(Playlist.Length(video),1)'), (625, 'VideoPlayer.HasTeletext'),
	         (626, 'VideoPlayer.IsStereoscopic'), (630, subs_shown), (631, None)]
	# past the right end of the left row: the first button of the right row; past its right end: back to the start
	into_right, into_left = chain(right)[0], chain(left)[0]
	# past the left end of the left row: Settings (always there); of the right row: record, else stop
	play_pause = play_pause_disc()
	record = control('radiobutton', *box(None, None, 64, 64), E('label', ''), E('font', ''),
	                 E('texturefocus', 'lumen/disc.png', colordiffuse='FFFFFFFF'),
	                 E('texturenofocus', 'lumen/disc.png', colordiffuse='40FFFFFF'),
	                 E('textureradioonfocus', 'lumen/osd_record.png', colordiffuse='FF141418'),
	                 E('textureradioonnofocus', 'lumen/osd_record.png'),
	                 E('textureradioofffocus', 'lumen/osd_record.png', colordiffuse='FFE5484D'),
	                 E('textureradiooffnofocus', 'lumen/osd_record.png', colordiffuse='FFE5484D'),
	                 E('radioposx', 1), E('radioposy', 1), E('radiowidth', 62), E('radioheight', 62),
	                 E('selected', '!PVR.IsRecordingPlayingChannel'), E('onclick', 'PVR.ToggleRecordPlayingChannel'),
	                 vis(record_shown), id=617)
	transport = control('grouplist', *box(80, 960, 900, 64), E('orientation', 'horizontal'), E('itemgap', 18),
	                    E('onup', 691), E('ondown', 'noop'), E('onleft', 634), *nav('onright', *into_right),
	                    disc(611, 'osd_prev', E('onclick', 'PlayerControl(Previous)'), vis(prev_shown)),
	                    disc(612, 'osd_back10', E('onclick', 'Seek(-10)'), vis(skip_shown)),
	                    play_pause,
	                    disc(614, 'osd_fwd10', E('onclick', 'Seek(10)'), vis(skip_shown)),
	                    disc(615, 'osd_next', E('onclick', 'PlayerControl(Next)'), vis(next_shown)),
	                    disc(616, 'osd_stop', E('onclick', 'PlayerControl(Stop)')),
	                    record, id=610)
	menu = lambda kind: [E('onclick', 'SetProperty(lumen.menu,%s,home)' % kind), E('onclick', 'ActivateWindow(1101)')]
	extras = control('grouplist', *box(None, 960, 1100, 64, right=80), E('orientation', 'horizontal'), E('align', 'right'),
	                 E('itemgap', 18), E('onup', 691), E('ondown', 'noop'),
	                 *nav('onleft', (617, record_shown), 616), *nav('onright', *into_left),
	                 osd_pill(621, '$LOCALIZE[33061]', E('onclick', 'PlayerControl(ShowVideoMenu)'), vis('VideoPlayer.HasMenu')),
	                 osd_pill(622, '$LOCALIZE[19019]', E('onclick', 'Dialog.Close(videoosd)'),
	                          E('onclick', 'ActivateWindow(pvrosdchannels)'), vis(LIVE)),
	                 osd_pill(623, '$LOCALIZE[19069]', E('onclick', 'Dialog.Close(videoosd)'),
	                          E('onclick', 'ActivateWindow(pvrchannelguide)'), vis(LIVE + ' + VideoPlayer.HasEPG')),
	                 osd_pill(624, '$LOCALIZE[559]', E('onclick', 'Dialog.Close(all,true)'),
	                          E('onclick', 'ActivateWindow(videoplaylist)'), vis('Integer.IsGreater(Playlist.Length(video),1)')),
	                 osd_pill(625, '$LOCALIZE[10550]', E('onclick', 'Dialog.Close(videoosd)'),
	                          E('onclick', 'ActivateWindow(teletext)'), vis('VideoPlayer.HasTeletext')),
	                 osd_pill(626, '$LOCALIZE[36501]', *menu('3d'), vis('VideoPlayer.IsStereoscopic')),
	                 Comment('subtitles and audio: OK cycles the tracks; Up goes into the list above (Includes_LumenTracks.xml)'),
	                 disc(630, 'osd_subs', E('include', 'L_TrackIcon_subs_onup'),
	                      E('onclick', 'SetProperty(lumen.osd.pick,subs:next,home)'), vis(subs_shown)),
	                 disc(631, 'osd_audio', E('include', 'L_TrackIcon_audio_onup'),
	                      E('onclick', 'SetProperty(lumen.osd.pick,audio:next,home)')),
	                 Comment("download subtitles: Lumen's subtitles panel, searching at once"),
	                 disc(632, 'osd_subsdl', E('onclick', 'RunPlugin(plugin://plugin.video.lumen/?action=subtitles&search=1)'),
	                      vis('!%s + System.AddonIsEnabled(plugin.video.lumen) + !String.IsEmpty(Window(Home).Property(lumen.subs.code))'
	                          % LIVE)),
	                 disc(633, 'osd_info', E('onclick', 'Dialog.Close(videoosd)'), E('onclick', 'ActivateWindow(fullscreeninfo)')),
	                 disc(634, 'osd_settings', *menu('osd')),
	                 id=620)

	scrub = scrub_bar()
	return E('window',
	         E('defaultcontrol', 613, always='true'),
	         E('onload', 'SetFocus(616)', condition='!Player.PauseEnabled'),
	         E('onunload', 'ClearProperty(lumen.osd.scrub,home)'),
	         E('depth', 'L_Depth'),
	         E('controls',
	           control('group', vis('!$EXP[L_OSDCovered]'), E('include', 'L_OSDControlsIn'),
	                   E('animation', 'VisibleChange', effect='fade', time='200', condition='!' + LITE),
	                   control('group', transport, extras, id=600),
	                   E('include', 'L_TrackPopover_subs'), E('include', 'L_TrackPopover_audio'),
	                   scrub)))


# --- VideoFullScreen.xml -------------------------------------------------------------------------------------------

def video_full_screen():
	"""VideoFullScreen.xml: the video itself (WINDOW_FULLSCREEN_VIDEO). Kodi writes three lines into labels 10, 11
	and 12 for a few seconds after the view mode or zoom changes, and shows or hides them with control 0
	(LABEL_ROW1..3 and BLUE_BAR in GUIWindowFullScreenDefines.h, filled in GUIWindowFullScreen.cpp): here a card at
	the top left. Also Lumen's busy disc, with how much is buffered, while the player fills its cache."""
	rowl = lambda id, y: label(28, y, 1040, 40, 'L_Meta', 'lumen_text', '', id)
	view = control('group', *box(80, 64),
	               image(0, 0, 1100, 160, 'lumen/panel.png', 'E61C1C21', '32', 'Control.IsVisible(10)'),
	               control('group', rowl(10, 20), rowl(11, 60), rowl(12, 100), id=0))
	busy = control('group', E('depth', 'L_DepthFront'), *box(894, 474, 132, 132),
	               vis('Player.Caching + Integer.IsGreater(Player.CacheLevel,0)'),
	               Comment('only when it lasts: in after 0.4 s, out at once'),
	               E('animation', 'Hidden', effect='fade', start='100', end='0', time='120'),
	               E('animation', 'Visible', effect='fade', start='0', end='100', delay='400', time='240'),
	               image(0, 0, 132, 132, 'lumen/disc132.png', 'B31C1C21'),
	               image(30, 30, 72, 72, 'lumen/spinner.png', None, None, None,
	                     E('animation', 'Conditional', effect='rotate', start='0', end='360', center='auto', time='1000',
	                       loop='true', condition='true')),
	               label(-84, 150, 300, 36, 'L_Meta', 'CCFFFFFF', '$INFO[Player.CacheLevel,,%]', None, 'center',
	                     E('shadowcolor', '80000000')))
	return E('window', E('defaultcontrol', ''), E('controls', view, busy))


# --- DialogFullScreenInfo.xml --------------------------------------------------------------------------------------

def full_screen_info():
	"""DialogFullScreenInfo.xml: the Info key during playback (WINDOW_DIALOG_FULLSCREEN_INFO; CGUIDialogFullScreenInfo
	only closes on Info again). It draws nothing itself: while it is open DialogSeekBar shows the plot over the bar
	(L_OSDInfo in Includes_LumenPlayer.xml)."""
	return E('window', E('depth', 'L_Depth'), E('controls'), type='dialog')


# --- PlayerControls.xml --------------------------------------------------------------------------------------------

def player_controls():
	"""PlayerControls.xml: the small player over Kodi's menus (WINDOW_DIALOG_PLAYER_CONTROLS; CGUIDialogPlayerControls
	drives no control ids). A card at the bottom: artwork, what plays, the progress and the transport buttons."""
	W, H = 960, 252
	x, y = (SCREEN_W - W) // 2, SCREEN_H - H - 48
	art = 'Player.Art(poster)'
	transport = control('grouplist', *box(212, 164, 460, 64), E('orientation', 'horizontal'), E('itemgap', 16),
	                    disc(601, 'osd_prev', E('onclick', 'PlayerControl(Previous)')),
	                    disc(602, 'osd_back10', E('onclick', 'Seek(-10)'), vis('Player.SeekEnabled')),
	                    control('radiobutton', *box(None, None, 64, 64), E('label', ''), E('font', ''),
	                            E('texturefocus', 'lumen/disc.png', colordiffuse='FFFFFFFF'),
	                            E('texturenofocus', 'lumen/disc.png', colordiffuse='40FFFFFF'),
	                            *[E('textureradio%s%s' % (state, f), 'lumen/osd_%s.png' % icon,
	                                colordiffuse='FF141418' if f == 'focus' else None)
	                              for state, icon in (('on', 'play'), ('off', 'pause')) for f in ('focus', 'nofocus')],
	                            E('radioposx', 1), E('radioposy', 1), E('radiowidth', 62), E('radioheight', 62),
	                            E('selected', 'Player.Paused | Player.Forwarding | Player.Rewinding'),
	                            E('onclick', 'PlayerControl(Play)'), id=603),
	                    disc(604, 'osd_fwd10', E('onclick', 'Seek(10)'), vis('Player.SeekEnabled')),
	                    disc(605, 'osd_next', E('onclick', 'PlayerControl(Next)')),
	                    disc(606, 'osd_stop', E('onclick', 'PlayerControl(Stop)'), E('onclick', 'Dialog.Close(playercontrols)')),
	                    id=600)
	full = button(610, W - 268, 164, 240, 64, '$LOCALIZE[244]', E('onclick', 'Dialog.Close(playercontrols)'),
	              E('onclick', 'Action(fullscreen)'), E('onleft', 600))
	card = control('group', *box(x, y, W, H),
	               use('L_Panel', width=str(W), height=str(H)),
	               image(28, 28, 156, 196, '$INFO[%s]' % art, None, None, '!String.IsEmpty(%s)' % art,
	                     E('aspectratio', 'scale', align='center'), E('fadetime', 150)),
	               image(28, 28, 156, 196, '$INFO[Player.Art(thumb)]', None, None, 'String.IsEmpty(%s)' % art,
	                     E('aspectratio', 'keep'), E('fadetime', 150)),
	               label(212, 24, W - 240, 44, 'L_MenuFocus', 'lumen_text', '$INFO[Player.Title]'),
	               label(212, 64, W - 240, 36, 'L_Meta', 'lumen_text_dim', '$VAR[L_MiniPlayerSub]'),
	               control('progress', *box(212, 114, W - 240, 10), E('info', 'Player.Progress'),
	                       E('texturebg', 'lumen/bar.png', border='5', colordiffuse='lumen_soft'),
	                       E('midtexture', 'lumen/bar.png', border='5', colordiffuse='lumen_focus')),
	               label(212, 128, 300, 32, 'L_Meta', 'lumen_text_dim', '$INFO[Player.Time]'),
	               label(W - 328, 128, 300, 32, 'L_Meta', 'lumen_text_dim', '$INFO[Player.Duration]', None, 'right'),
	               transport, full)
	return E('window', E('defaultcontrol', 603, always='true'), E('include', 'L_DialogOpen'),
	         E('controls', card), type='dialog')


# --- DialogPlayerProcessInfo.xml -----------------------------------------------------------------------------------

def player_process_info():
	"""DialogPlayerProcessInfo.xml: what the player is doing (WINDOW_DIALOG_PLAYER_PROCESS_INFO; no control ids).
	A card over the top of the picture, the bar staying at the bottom: video on the left, sound and the system on the
	right. Each row is a label and its value; a row without a value is left out (Player.Process(...),
	VideoPlayer.*, System.* in GUIInfoManager.cpp; the amlogic.* ones only on CoreELEC)."""
	proc = lambda k: 'Player.Process(%s)' % k

	def row(text, value, shown=None, w=800):
		return control('group', *box(None, None, w, 40), vis(shown),
		               label(0, 0, 280, 40, 'L_Meta', 'lumen_text_dim', text),
		               label(300, 0, w - 300, 40, 'L_Meta', 'lumen_text', value))

	def section(title, *rows_):
		return [label(None, None, 800, 56, 'L_MenuFocus', 'lumen_text', title, None, None, E('aligny', 'bottom'))] + list(rows_)

	filled = lambda info: '!String.IsEmpty(%s)' % info
	video = section('$LOCALIZE[291]',
	                row('$LOCALIZE[31991]', '$INFO[%s]$VAR[L_ProcHardware]' % proc('videodecoder'), filled(proc('videodecoder'))),
	                row('$LOCALIZE[169]', '$INFO[%s]$INFO[%s, × ]$INFO[%s]' % (proc('videowidth'), proc('videoheight'),
	                                                                            proc('videoscantype')),
	                    filled(proc('videowidth'))),
	                row('$LOCALIZE[31992]', '$INFO[%s,, fps]' % proc('videofps'), filled(proc('videofps'))),
	                row('$LOCALIZE[21374]', '$INFO[%s]' % proc('videodar'), filled(proc('videodar'))),
	                row('$LOCALIZE[31993]', '$VAR[L_ProcPixels]', filled(proc('pixformat')) + ' | ' + filled(proc('amlogic.pixformat'))),
	                row('$LOCALIZE[16038]', '$INFO[%s]' % proc('deintmethod'), filled(proc('deintmethod'))),
	                row('$LOCALIZE[20474]', '$INFO[VideoPlayer.HdrType]', filled('VideoPlayer.HdrType')),
	                row('$LOCALIZE[240]', '$INFO[%s]' % proc('amlogic.displaymode'), filled(proc('amlogic.displaymode'))),
	                row('$LOCALIZE[737]', '$INFO[%s]' % proc('amlogic.eoft_gamut'), filled(proc('amlogic.eoft_gamut'))),
	                row('$LOCALIZE[623]', '$INFO[VideoPlayer.VideoBitrate,, kb/s]', filled('VideoPlayer.VideoBitrate')))
	sound = section('$LOCALIZE[292]',
	                row('$LOCALIZE[31991]', '$INFO[%s]' % proc('audiodecoder'), filled(proc('audiodecoder'))),
	                row('$LOCALIZE[14301]', '$INFO[VideoPlayer.AudioChannels]$INFO[%s,  •  ]' % proc('audiochannels'),
	                    filled(proc('audiochannels'))),
	                row('$LOCALIZE[613]', '$INFO[%s,, Hz]$INFO[%s,  •  , bit]' % (proc('audiosamplerate'), proc('audiobitspersample')),
	                    filled(proc('audiosamplerate'))),
	                row('$LOCALIZE[248]', '$INFO[VideoPlayer.AudioLanguage]', filled('VideoPlayer.AudioLanguage')),
	                row('$LOCALIZE[623]', '$INFO[VideoPlayer.AudioBitrate,, kb/s]', filled('VideoPlayer.AudioBitrate')))
	system = section('$LOCALIZE[13000]',
	                 row('$LOCALIZE[31994]', '$INFO[System.CpuFrequency]$INFO[System.CPUTemperature,  •  ]'),
	                 row('$LOCALIZE[31995]', '$INFO[System.CpuUsage]'),
	                 row('$LOCALIZE[158]', '$INFO[System.FreeMemory]$INFO[System.Memory(used.percent),  •  $LOCALIZE[20162] ]'),
	                 row('$LOCALIZE[439]', '$INFO[Player.CacheLevel,,%]', '!' + LIVE + ' | Player.SeekEnabled'))
	col = lambda x, items: control('grouplist', *box(x, 12, 800, 520), E('orientation', 'vertical'), E('itemgap', 0),
	                               E('usecontrolcoords', 'true'), *items)
	W, H = 1760, 10 * 40 + 56 + 48  # the video column at its longest
	return E('window', E('depth', 'L_Depth'), E('include', 'L_NoticeOpen'),
	         E('controls',
	           control('group', *box(80, 48, W, H),
	                   image(0, 0, W, H, 'lumen/panel.png', 'E61C1C21', '32'),
	                   control('group', *box(40, 0), col(0, video), col(880, sound + system)))),
	         type='dialog')


# --- DialogSubtitles.xml -------------------------------------------------------------------------------------------

def dialog_subtitles():
	"""DialogSubtitles.xml: Kodi's own subtitle search (WINDOW_DIALOG_SUBTITLES; CGUIDialogSubtitles,
	xbmc/video/dialogs/GUIDialogSubtitles.cpp): 100 the service's name, 110 its logo, 120 the subtitles found,
	130 shown when the video already has subtitles, 140 what the search is doing, 150 the subtitle services,
	160 search for text of one's own. The add-ons give each subtitle the language as its label, the file as label2,
	and the properties sync and hearing_imp ('true')."""
	W, H = 1520, 840
	X, Y = (SCREEN_W - W) // 2, (SCREEN_H - H) // 2
	LW = 400  # the services column
	SX, SW = 40 + LW + 40, W - LW - 120  # the subtitles

	def sub_rows():
		has = 'Control.HasFocus(120)'

		def content(on):
			text = 'lumen_focus_text' if on else 'lumen_text'
			dim = 'lumen_focus_text' if on else 'lumen_text_dim'
			chip = lambda x, w, txt, cond: control('group', *box(x, 22, w, 40), vis(cond),
			                                       image(0, 0, w, 40, 'lumen/pill.png', '33000000' if on else '1FFFFFFF', '20'),
			                                       label(0, 0, w, 40, 'L_Meta', text, txt, None, 'center'))
			return [label(28, 16, SW - 320, 44, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'),
			        label(28, 56, SW - 56, 36, 'L_Meta', dim, '$INFO[ListItem.Label2]'),
			        chip(SW - 260, 120, '$LOCALIZE[31996]', 'String.IsEqual(ListItem.Property(sync),true)'),
			        chip(SW - 124, 96, 'CC', 'String.IsEqual(ListItem.Property(hearing_imp),true)')]
		return (E('itemlayout', *content(False), height=112, width=SW),
		        E('focusedlayout', pill(0, 4, SW, 104, 'lumen_focus', has), pill(0, 4, SW, 104, 'lumen_soft', '!' + has),
		          control('group', vis(has), *content(True)), control('group', vis('!' + has), *content(False)),
		          height=112, width=SW))

	services = control('list', *box(40, 130, LW, 76 * 7), E('orientation', 'vertical'), E('onright', 120), E('ondown', 160),
	                   E('scrolltime', 200), *rows(150, LW, 76, 'plain'), id=150)
	subs = control('list', *box(SX, 130, SW, 112 * 6), E('orientation', 'vertical'), E('onleft', 150),
	               E('scrolltime', 200, tween='cubic', easing='out'), E('pagecontrol', 60), *sub_rows(), id=120)
	return E('window', E('defaultcontrol', 150), E('include', 'L_DialogOpen'),
	         E('controls', E('include', 'L_Dim'),
	           control('group', *box(X, Y, W, H),
	                   use('L_Panel', width=str(W), height=str(H)),
	                   heading(48, 36, 600, None, '$LOCALIZE[24012]'),
	                   label(48, 80, LW, 36, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[24018]'),
	                   image(SX, 34, 48, 48, '', None, None, None, E('aspectratio', 'keep'), id=110),
	                   label(SX + 64, 36, SW - 64, 44, 'L_MenuFocus', 'lumen_text', '', 100),
	                   label(SX, 80, SW, 36, 'L_Meta', 'lumen_text_dim', '', 140),
	                   Comment('with nothing found, what the search did also stands where the subtitles would be'),
	                   label(SX, 130, SW, 112 * 6, 'L_Menu', 'lumen_text_dim', '$INFO[Control.GetLabel(140)]', None, 'center',
	                         vis('Integer.IsEqual(Container(120).NumItems,0)')),
	                   services, subs,
	                   use('L_ScrollBar', of='120', left=str(SX + SW + 16), top='134', height=str(112 * 6 - 8)),
	                   button(160, 40, H - 104, LW, 64, '$LOCALIZE[24120]', E('onup', 150), E('onright', 120)),
	                   control('group', *box(SX, H - 104, SW, 64), id=130,
	                           *[image(0, 12, 40, 40, 'lumen/set_info.png', 'lumen_text_dim'),
	                             label(56, 0, SW - 56, 64, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[31997]')]))),
	         type='dialog')


# --- VideoOSDBookmarks.xml -----------------------------------------------------------------------------------------

def video_bookmarks():
	"""VideoOSDBookmarks.xml: bookmarks and chapters (WINDOW_DIALOG_VIDEO_BOOKMARKS; CGUIDialogVideoBookmarks,
	xbmc/video/dialogs/GUIDialogVideoBookmarks.cpp): 2 create a bookmark, 3 clear them, 4 set the episode bookmark
	(Kodi disables it outside episodes), 11 the bookmarks and chapters: label, the time as label2, a still as the
	thumb, property ischapter or isbookmark. A sheet over the lower part of the picture, the stills in a row."""
	W, H = 1800, 470
	X, Y = 60, SCREEN_H - H - 36
	CW, CH = 336, 272  # a card: the still (16:9) with the label and time under it
	has = 'Control.HasFocus(11)'

	def card(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		return [image(12, 12, CW - 24, 168, '$INFO[ListItem.Art(thumb)]', None, None, None, E('aspectratio', 'scale'),
		              E('fadetime', 150)),
		        label(24, 188, CW - 48, 40, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'),
		        label(24, 224, CW - 48, 32, 'L_Meta', dim, '$INFO[ListItem.Label2]')]
	marks = control('list', *box(40, 140, W - 80, CH + 20), E('orientation', 'horizontal'), E('onup', 9000),
	                E('scrolltime', 200, tween='cubic', easing='out'),
	                E('itemlayout', *card(False), height=CH, width=CW + 16),
	                E('focusedlayout', image(0, 0, CW, CH, 'lumen/card14.png', 'lumen_focus', '14', has),
	                  image(0, 0, CW, CH, 'lumen/card14.png', 'lumen_soft', '14', '!' + has),
	                  control('group', vis(has), *card(True)), control('group', vis('!' + has), *card(False)),
	                  height=CH, width=CW + 16), id=11)
	return E('window', E('defaultcontrol', 11), E('include', 'L_DialogOpen'),
	         E('controls',
	           control('group', *box(X, Y, W, H),
	                   use('L_Panel', width=str(W), height=str(H)),
	                   heading(48, 40, 700, None, '$LOCALIZE[298]'),
	                   buttons_row(9000, 480, 30, W - 520, [pill_button(2, '$LOCALIZE[294]'), pill_button(4, '$LOCALIZE[20406]'),
	                                                       pill_button(3, '$LOCALIZE[296]')], E('ondown', 11)),
	                   marks,
	                   label(40, 140, W - 80, CH, 'L_Menu', 'lumen_text_dim', '$LOCALIZE[31998]', None, 'center',
	                         vis('Integer.IsEqual(Container(11).NumItems,0)')))),
	         type='dialog')


# --- Variables -----------------------------------------------------------------------------------------------------

def variables():
	v = [Comment('Process information: pixel format (on CoreELEC the Amlogic one) and a hardware decoder'),
	     E('variable', E('value', '$INFO[Player.Process(amlogic.pixformat)]',
	                     condition='!String.IsEmpty(Player.Process(amlogic.pixformat))'),
	       E('value', '$INFO[Player.Process(pixformat)]'), name='L_ProcPixels'),
	     E('variable', E('value', '  •  $LOCALIZE[13281]', condition='Player.Process(videohwdecoder)'), name='L_ProcHardware'),
	     Comment('The small player (PlayerControls): the show, the artist, the album'),
	     E('variable', E('value', '$INFO[VideoPlayer.TVShowTitle]$INFO[VideoPlayer.Season,  •  S]$INFO[VideoPlayer.Episode, · E]',
	                     condition='!String.IsEmpty(VideoPlayer.TVShowTitle)'),
	       E('value', '$INFO[MusicPlayer.Artist]$INFO[MusicPlayer.Album,  •  ]', condition='Player.HasAudio'),
	       E('value', '$INFO[VideoPlayer.Year]$INFO[VideoPlayer.Genre,  •  ]'), name='L_MiniPlayerSub')]
	return E('includes', *v)


if __name__ == '__main__':
	write('Includes_LumenPlayerParts.xml', variables(), 'variables of the player windows')
	for name, build, about in (
			('VideoOSD.xml', video_osd, "the player's controls"),
			('VideoFullScreen.xml', video_full_screen, 'the full-screen video'),
			('DialogFullScreenInfo.xml', full_screen_info, 'the Info key during playback'),
			('PlayerControls.xml', player_controls, 'the small player'),
			('DialogPlayerProcessInfo.xml', player_process_info, 'process information'),
			('DialogSubtitles.xml', dialog_subtitles, "Kodi's subtitle search"),
			('VideoOSDBookmarks.xml', video_bookmarks, 'bookmarks and chapters')):
		write(name, build(), about)
	print('ok')
