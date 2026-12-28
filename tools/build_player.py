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
from build_dialogs import (E, Comment, write, control, box, use, vis, label, image, backlight, beam, pill, nav, button, pill_button, buttons_row,
                           column, column_opening, column_title, veil_side, anim, effect, WIDE_X, WIDE_W, LITE, SCREEN_W, SCREEN_H)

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
		               *fades, vis('Control.HasFocus(691) + %s%s' % ('' if live else '!', LIVE)))
	fades = [anim('Visible', effect('fade', '0', '100', '140'), condition='!' + LITE, reversible='false'), anim('Hidden', effect('fade', '100', '0', '120'), condition='!' + LITE, reversible='false')]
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
	                    disc(616, 'osd_stop', E('onclick', 'Dialog.Close(videoosd)'), E('onclick', 'ActivateWindow(1164)')),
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
	                 disc(632, 'osd_subsdl', E('onclick', '$VAR[L_Run]action=subtitles&search=1)'),
	                      vis('!%s + System.AddonIsEnabled(plugin.video.lumen) + !String.IsEmpty(Window(Home).Property(lumen.subs.code))'
	                          % LIVE)),
	                 disc(633, 'osd_info', E('onclick', 'Dialog.Close(videoosd)'), E('onclick', 'ActivateWindow(fullscreeninfo)')),
	                 disc(634, 'osd_settings', *menu('osd')),
	                 id=620)

	scrub = scrub_bar()
	return E('window',
	         E('defaultcontrol', 613, always='true'),
	         E('onload', 'SetFocus(616)', condition='!Player.PauseEnabled'),
	         E('onload', 'ClearProperty(lumen.dusk.then,home)'),
	         E('onunload', 'ClearProperty(lumen.osd.scrub,home)'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         E('depth', 'L_Depth'),
	         E('controls',
	           Comment('the dark under the settings menu and what is chosen in it: one for all of them, so it stays in between'),
	           veil_side('$EXP[L_OSDPanel]', moves=[anim('Visible', effect('fade', '0', '100', '200'), reversible='false'),
	                                                anim('Hidden', effect('fade', '100', '0', '240', tween='sine', easing='inout'), reversible='false')]),
	           control('group', vis('!$EXP[L_OSDCovered]'), E('include', 'L_OSDControlsIn'),
	                   control('group', transport, extras, id=600),
	                   E('include', 'L_TrackPopovers'),
	                   scrub)))


# --- VideoFullScreen.xml -------------------------------------------------------------------------------------------

def numbered(root, first=1700):
	"""root with an id on each control that has none."""
	def go(e):
		nonlocal first
		if getattr(e, 'tag', None) == 'control' and e.attrs.get('id') is None:
			e.attrs['id'], first = first, first + 1
		for c in getattr(e, 'children', ()):
			go(c)
	go(root)
	return root


def video_full_screen():
	"""VideoFullScreen.xml: the video itself (WINDOW_FULLSCREEN_VIDEO). Kodi writes three lines into labels 10, 11
	and 12 for a few seconds after the view mode or zoom changes, and shows or hides them with control 0
	(LABEL_ROW1..3 and BLUE_BAR in GUIWindowFullScreenDefines.h, filled in GUIWindowFullScreen.cpp): here a card at
	the top left. What has no id is control 0 as well, so everything has one here (numbered). Also Lumen's loading sign, with how much is buffered, while the player fills its cache. Back on Home goes to a video that is still open;
	one that is about to be stopped (Custom_1164) is stopped then.
	What isn't Lumen's, which has its curtain, comes out of black here, and goes into it again (build_pages.py opens_window). Kodi draws the video under this
	window, not in it, so black goes over it: as it opens, until the first frame has been drawn; as it closes, from beside the screen, as Kodi doesn't move
	what isn't there yet. That is where Back leaves it playing; where it stops it, the dark comes before (build_pages.py leaves_window)."""
	left = '!String.IsEmpty(Window(Home).Property(lumen.stopping)) + Player.Paused'
	rowl = lambda id, y: label(28, y, 1040, 40, 'L_Meta', 'lumen_text', '', id)
	view = control('group', *box(80, 64),
	               image(0, 0, 1100, 160, 'lumen/panel.png', 'E61C1C21', '32', 'Control.IsVisible(10)'),
	               control('group', rowl(10, 20), rowl(11, 60), rowl(12, 100), id=0))
	busy = control('group', E('depth', 'L_DepthFront'), *box(848, 428, 224, 224),
	               vis('Player.Caching'),
	               Comment('only when it lasts: in after 0.4 s, out at once'),
	               E('animation', 'Hidden', effect='fade', start='100', end='0', time='120'),
	               E('animation', 'Visible', effect='fade', start='0', end='100', delay='400', time='240'),
	               backlight(112, 112, 160),
	               label(-38, 232, 300, 36, 'L_Meta', 'CCFFFFFF', '$INFO[Player.CacheLevel,,%]', None, 'center',
	                     E('shadowcolor', '80000000'), vis('Integer.IsGreater(Player.CacheLevel,0)')))
	plain = '!%s + !$EXP[L_Curtain] + !$EXP[L_ComesBack]' % LITE
	black = lambda x, *more: image(x, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'FF000000', None, None, *more)
	comes = control('group', vis('String.IsEmpty(Window(Home).Property(lumen.over.video)) + ' + plain), anim('Hidden', effect('fade', '100', '0', '360', tween='sine', easing='inout')), black(0))
	goes = black(SCREEN_W, anim('WindowClose', effect('slide', '-%d,0' % SCREEN_W, '-%d,0' % SCREEN_W, '140'), effect('fade', '0', '100', '140'), condition=plain + ' + Player.HasVideo + String.IsEmpty(Window(Home).Property(lumen.over.stop)) + !Window.IsVisible(1164)'))
	return E('window', E('defaultcontrol', ''), E('onload', 'PlayerControl(Stop)', condition=left), E('onload', 'ClearProperty(lumen.stopping,home)', condition=left),
	         E('onload', 'SetProperty(lumen.over.video,1,home)'), E('onload', 'ClearProperty(lumen.over.stop,home)'), E('onunload', 'ClearProperty(lumen.over.video,home)'),
	         numbered(E('controls', view, comes, goes, busy)))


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
	card = control('group', *box(x, y, W, H), E('include', 'L_SheetIn'),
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
	A column at the right, as the player's settings: video, sound, the system. Each row is a label and its value; a row without a value is left out (Player.Process(...),
	VideoPlayer.*, System.* in GUIInfoManager.cpp; the amlogic.* ones only on CoreELEC)."""
	proc = lambda k: 'Player.Process(%s)' % k

	def row(text, value, shown=None, w=WIDE_W - 56):
		return control('group', *box(None, None, w, 38), vis(shown),
		               label(0, 0, 308, 38, 'L_Meta', 'lumen_text_dim', text),
		               label(320, 0, w - 320, 38, 'L_Meta', 'lumen_text', value))

	def section(title, *rows_):
		return [label(None, None, WIDE_W - 56, 62, 'L_MenuFocus', 'lumen_text', title, None, None, E('aligny', 'bottom'))] + list(rows_)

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
	return E('window', E('depth', 'L_Depth'), column_opening(),
	         E('controls', veil_side(player=True), column(column_title(24, None, '$LOCALIZE[31161]', WIDE_W),
	           control('grouplist', *box(28, 128, WIDE_W - 56, 920), E('orientation', 'vertical'), E('itemgap', 0), E('usecontrolcoords', 'true'), *video, *sound, *system), x=WIDE_X)),
	         type='dialog')


# --- DialogSubtitles.xml -------------------------------------------------------------------------------------------

def dialog_subtitles():
	"""DialogSubtitles.xml: Kodi's own subtitle search (WINDOW_DIALOG_SUBTITLES; CGUIDialogSubtitles,
	xbmc/video/dialogs/GUIDialogSubtitles.cpp): 100 the service's name, 110 its logo, 120 the subtitles found,
	130 shown when the video already has subtitles, 140 what the search is doing, 150 the subtitle services,
	160 search for text of one's own. The add-ons give each subtitle the language as its label, the file as label2,
	and the properties sync and hearing_imp ('true')."""
	w, h, n, top = WIDE_W, 104, 6, 336
	has = 'Control.HasFocus(120)'

	def sub(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		chip = lambda x, wide, txt, cond: control('group', *box(x, 12, wide, 36), vis(cond), image(0, 0, wide, 36, 'lumen/pill.png', '33000000' if on else '1FFFFFFF', '18'),
		                                          label(0, 0, wide, 36, 'L_Small', text, txt, None, 'center'))
		return [label(28, 8, w - 300, 44, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'), label(28, 50, w - 56, 36, 'L_Meta', dim, '$INFO[ListItem.Label2]'),
		        chip(w - 28 - 80 - 12 - 120, 120, '$LOCALIZE[31996]', 'ListItem.Property(sync)'), chip(w - 28 - 80, 80, 'CC', 'ListItem.Property(hearing_imp)')]
	subs = control('list', *box(0, top, w, n * h), E('orientation', 'vertical'), E('onup', 150), E('ondown', 160), E('pagecontrol', 60), E('scrolltime', 200, tween='cubic', easing='out'),
	               E('itemlayout', *sub(False), height=h, width=w),
	               E('focusedlayout', pill(0, 0, w, h - 4, 'lumen_focus', has), pill(0, 0, w, h - 4, 'lumen_soft', '!' + has),
	                 control('group', vis(has), *sub(True)), control('group', vis('!' + has), *sub(False)), height=h, width=w), id=120)
	# the services in a line; the one being asked keeps a grey pill
	wide, asked = 300, 'Control.HasFocus(150)'
	service = lambda colour, cond=None: label(20, 0, wide - 52, 64, 'L_MenuFocus', colour, '$INFO[ListItem.Label]', None, 'center', vis(cond))
	services = control('list', *box(0, 184, w, 64), E('orientation', 'horizontal'), E('onup', 160), E('ondown', 120, condition='Integer.IsGreater(Container(120).NumItems,0)'), E('ondown', 160), E('scrolltime', 200),
	                   E('itemlayout', image(0, 0, wide - 12, 64, 'lumen/pill.png', 'FF1E1E23', '32'), service('lumen_text_dim'), height=64, width=wide),
	                   E('focusedlayout', image(0, 0, wide - 12, 64, 'lumen/pill.png', 'lumen_focus', '32', asked), image(0, 0, wide - 12, 64, 'lumen/pill.png', 'FF55555C', '32', '!' + asked),
	                     service('lumen_focus_text', asked), service('lumen_text', '!' + asked), height=64, width=wide), id=150)
	# 9000: with no service installed the list takes no focus, and the search for one's own text does
	return E('window', E('defaultcontrol', 9000), E('onunload', 'Skin.TimerStart(lumen_let_go)'), column_opening(),
	         E('controls', veil_side(), column(
	           column_title(48, None, '$LOCALIZE[24012]', w),
	           control('group', E('defaultcontrol', 150), services,
	                   pill_button(160, '$LOCALIZE[24120]', None, *box(0, 976), E('onup', 120, condition='Integer.IsGreater(Container(120).NumItems,0)'), E('onup', 150), E('ondown', 150)), id=9000),
	           Comment('100 and 110, the name and the logo of the service being asked: its pill says it already'),
	           control('label', *box(0, 0, 1, 1), vis('false'), id=100), control('image', *box(0, 0, 1, 1), E('texture', ''), id=110),
	           label(28, 256, w - 56, 36, 'L_Meta', 'CCFFFFFF', '', 140), subs,
	           Comment('while it searches or fetches one: Kodi says so in 140, with these words; under the line about the subtitles the video has'),
	           beam(28, 308, w - 56, vis(' | '.join('String.IsEqual(Control.GetLabel(140),$LOCALIZE[%d])' % n for n in (24107, 24110))),
	                anim('Conditional', effect('slide', '0,0', '0,20', 0), condition='Control.IsVisible(130)')),
	           use('L_ScrollBar', of='120', id='60', left=str(w + 14), top=str(top + 4), height=str(n * h - 12)),
	           control('group', *box(28, 290, w - 56, 36), label(0, 0, w - 56, 36, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[31997]'), id=130), x=WIDE_X)),
	         type='dialog')


# --- VideoOSDBookmarks.xml -----------------------------------------------------------------------------------------

EPISODE_MARK = 'Control.IsEnabled(4)'  # Kodi: only an episode has one


def video_bookmarks():
	"""VideoOSDBookmarks.xml: bookmarks and chapters (WINDOW_DIALOG_VIDEO_BOOKMARKS; CGUIDialogVideoBookmarks,
	xbmc/video/dialogs/GUIDialogVideoBookmarks.cpp): 2 create a bookmark, 3 clear them, 4 set the episode bookmark
	(Kodi disables it outside episodes), 11 the bookmarks and chapters: label, the time as label2, a still as the
	thumb, property ischapter or isbookmark. A column at the right, as the player's settings: the stills one under the other."""
	w, h, n, top = WIDE_W, 136, 5, 184
	has = 'Control.HasFocus(11)'

	def mark(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		return [control('image', *box(12, 12, 192, 108), E('texture', '$INFO[ListItem.Art(thumb)]', background='true', diffuse='lumen/mask_landscape.png'), E('aspectratio', 'scale', scalediffuse='false')),
		        label(232, 24, w - 260, 44, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'), label(232, 68, w - 260, 36, 'L_Meta', dim, '$INFO[ListItem.Label2]')]
	marks = control('list', *box(0, top, w, n * h), E('orientation', 'vertical'), E('onup', 9001), E('ondown', 9000), E('pagecontrol', 60), E('scrolltime', 200, tween='cubic', easing='out'),
	                E('itemlayout', *mark(False), height=h, width=w),
	                E('focusedlayout', image(0, 0, w, h - 4, 'lumen/card14.png', 'lumen_focus', '14', has), image(0, 0, w, h - 4, 'lumen/card14.png', 'lumen_soft', '14', '!' + has),
	                  control('group', vis(has), *mark(True)), control('group', vis('!' + has), *mark(False)), height=h, width=w), id=11)
	# at first on Create: the list is filled after the window opens, and an empty one takes no focus
	return E('window', E('defaultcontrol', 9000), E('onunload', 'Skin.TimerStart(lumen_let_go)'), column_opening(),
	         E('controls', veil_side(player=True), column(
	           column_title(48, None, '$LOCALIZE[298]', w), marks, use('L_ScrollBar', of='11', id='60', left=str(w + 14), top=str(top + 4), height=str(n * h - 12)),
	           label(28, top, w - 56, 76, 'L_Menu', 'lumen_text_dim', '$LOCALIZE[31998]', None, None, vis('Integer.IsEqual(Container(11).NumItems,0)')),
	           buttons_row(9000, 0, 896, w, [pill_button(2, '$LOCALIZE[294]'), pill_button(3, '$LOCALIZE[296]')], E('onup', 11), E('ondown', 9001, condition=EPISODE_MARK), E('ondown', 11), align='left'),
	           buttons_row(9001, 0, 976, w, [pill_button(4, '$LOCALIZE[20406]', EPISODE_MARK)], E('onup', 9000), E('ondown', 11), align='left'), x=WIDE_X)),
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
