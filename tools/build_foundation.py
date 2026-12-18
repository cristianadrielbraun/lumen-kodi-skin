"""Generates the skin's foundation files (rewrite phase 7): Defaults.xml (what a control looks like when its window
does not say), Font.xml (Lumen's fonts, in two font sets) and Timers.xml (closing the player controls after a few
idle seconds, and a card's long OK press). Run: python3 tools/build_foundation.py

Written from Kodi's interface: the control types and their tags (xbmc/guilib/GUIControlFactory.cpp), font sets
(GUIFontManager.cpp: a font set is picked in Settings > Interface > Skin > Fonts; font13 is the name Kodi falls back
to for a font a window names but the set does not have), and skin timers (xbmc/guilib/guiinfo/SkinTimer*.cpp, Kodi 20
and later: a timer starts when its start condition becomes true, restarts while its reset condition holds and runs
its onstop actions when its stop condition becomes true; Skin.TimerElapsedSecs reads it).
"""
from build_dialogs import E, Comment, write

# --- Defaults.xml ----------------------------------------------------------------------------------------------------


def tex(tag, name, colour=None, border=None):
	return E(tag, 'lumen/%s.png' % name, border=border, colordiffuse=colour)


def text_look(font='L_Menu'):
	"""Text colours, and no pulse: Kodi fades a focused control's focus texture in and out unless told not to."""
	return [E('font', font), E('textcolor', 'lumen_text'), E('focusedcolor', 'lumen_focus_text'),
	        E('disabledcolor', 'lumen_disabled'), E('pulseonselect', 'false')]


def pill_look():
	"""A pill button: soft grey, white when focused (as Lumen's pill buttons)."""
	return [*text_look(), E('aligny', 'center'), E('textoffsetx', 28),
	        tex('texturefocus', 'pill', 'lumen_focus', '32'), tex('texturenofocus', 'pill', 'lumen_button', '32')]


def row_look():
	"""A settings row: nothing drawn until focused, then a white pill (as Lumen's setting rows)."""
	return [*text_look(), E('aligny', 'center'), E('textoffsetx', 36),
	        tex('texturefocus', 'list_pill', 'lumen_focus', '32'), E('texturenofocus')]


def switch():
	out = []
	for state in ('on', 'off'):
		for when, colour in (('focus', 'lumen_focus_text'), ('nofocus', 'lumen_text'), ('disabled', 'lumen_disabled')):
			out.append(tex('textureradio%s%s' % (state, when), 'switch_%s' % state, colour))
	return out + [E('radiowidth', 72), E('radioheight', 40)]


def arrows():
	out = []
	for kind, name in (('up', 'spin_right'), ('down', 'spin_left')):
		out += [tex('texture%s' % kind, name, 'lumen_text_dim'), tex('texture%sfocus' % kind, name, 'lumen_focus_text'),
		        tex('texture%sdisabled' % kind, name, 'lumen_disabled')]
	return out + [E('spinwidth', 40), E('spinheight', 40)]


def slider():
	"""A slider is laid out vertically unless it says otherwise (its knob then scales to the width: a giant knob)."""
	return [E('orientation', 'horizontal'), tex('texturesliderbar', 'slider_bar', 'FF6E6E76', '8,0,8,0'),
	        tex('texturesliderbardisabled', 'slider_bar', 'lumen_disabled', '8,0,8,0'),
	        tex('textureslidernib', 'osd_nib', 'lumen_text'), tex('textureslidernibfocus', 'osd_nib', 'lumen_focus')]


def scrolling():
	return [E('scrolltime', 200, tween='cubic', easing='out')]


def defaults():
	"""Every control type a window or an add-on's Python control may leave unstyled. Kodi also takes the button,
	radiobutton, slider, edit... textures of xbmcgui's controls from here when an add-on gives none."""
	d = lambda kind, *body: E('default', *body, type=kind)
	return E('includes',
	         Comment('Stereoscopic 3D depth of the player windows (L_DepthFront: what sits on top of them)'),
	         E('constant', '0.40', name='L_Depth'), E('constant', '0.44', name='L_DepthFront'),
	         Comment('Controls'),
	         d('label', E('font', 'font13'), E('textcolor', 'lumen_text'), E('disabledcolor', 'lumen_disabled')),
	         d('fadelabel', E('font', 'font13'), E('textcolor', 'lumen_text'), E('scrollspeed', 40), E('pauseatend', 2000)),
	         d('textbox', E('font', 'L_Plot'), E('textcolor', 'lumen_text')),
	         d('button', *pill_look()),
	         d('togglebutton', *pill_look(), tex('alttexturefocus', 'pill', 'lumen_focus', '32'),
	           tex('alttexturenofocus', 'pill', 'lumen_button', '32')),
	         d('radiobutton', *row_look(), *switch()),
	         d('edit', *row_look()),
	         d('spincontrolex', *row_look(), *arrows()),
	         d('spincontrol', *text_look(), E('aligny', 'center'), *arrows()),
	         d('colorbutton', *row_look(), E('colorwidth', 40), E('colorheight', 40), tex('texturecolormask', 'swatch'),
	           tex('texturecolordisabledmask', 'swatch', 'lumen_disabled')),
	         d('slider', *slider(), E('pulseonselect', 'false')),
	         d('sliderex', *row_look(), E('sliderwidth', 360), E('sliderheight', 40), *slider()),
	         d('progress', tex('texturebg', 'bar', '33FFFFFF', '3'), tex('midtexture', 'bar', 'lumen_text', '3')),
	         d('scrollbar', E('width', 8), tex('texturesliderbackground', 'bar', 'lumen_soft', '4'),
	           tex('texturesliderbar', 'bar', 'lumen_disabled', '4'), tex('texturesliderbarfocus', 'bar', 'lumen_focus', '4'),
	           E('orientation', 'vertical'), E('showonepage', 'false')),
	         d('list', *scrolling()), d('fixedlist', *scrolling()), d('wraplist', *scrolling()), d('panel', *scrolling()))


# --- Font.xml --------------------------------------------------------------------------------------------------------

# name: (Inter weight, size). The 'Arial' set draws the same sizes with Kodi's own arial.ttf (bold for the heavier
# weights), for languages Inter does not cover.
FONTS = [
	('font13', 'Regular', 30),  # Kodi's fallback name
	('L_Menu', 'Medium', 29), ('L_MenuFocus', 'SemiBold', 29), ('L_Skip', 'SemiBold', 33), ('L_Header', 'SemiBold', 30),
	('L_Meta', 'Medium', 25), ('L_Plot', 'Regular', 27), ('L_Title', 'Bold', 72), ('L_Card', 'Medium', 24),
	('L_Small', 'Medium', 21), ('L_Clock', 'Medium', 28), ('L_Search', 'Medium', 34),
	('L_SrcQ', 'Bold', 25), ('L_SrcTag', 'SemiBold', 16), ('L_SrcL1', 'SemiBold', 26), ('L_SrcL2', 'Medium', 20),
	('L_SrcChip', 'Bold', 18), ('L_SrcHead', 'SemiBold', 27), ('L_SrcTitle', 'Bold', 64), ('L_Rank', 'Bold', 110),
	('L_SrcNum', 'Bold', 52), ('L_OSDTitle', 'Bold', 56), ('L_OSDTime', 'SemiBold', 25), ('L_PageTitle', 'Bold', 44),
	('L_Caps', 'SemiBold', 20, 'uppercase'),  # a card's group titles
]
MONO = ('L_Mono', 'NotoMono-Regular.ttf', 26)


def fonts():
	def font(name, filename, size, style=None):
		return E('font', E('name', name), E('filename', filename), E('size', size), E('style', style) if style else None)
	inter = [font(n, 'Inter-%s.ttf' % w, s, *more) for n, w, s, *more in FONTS]
	arial = [font(n, 'arial.ttf', s, ' '.join(['bold'] * (w in ('SemiBold', 'Bold')) + more) or None) for n, w, s, *more in FONTS]
	mono = font(*MONO)
	return E('fonts',
	         Comment('Inter (fonts/, OFL: inter_license.txt) and Noto Mono (noto_license.txt)'),
	         E('fontset', *inter, mono, id='Default', idloc='15109'),
	         Comment("Kodi's arial.ttf, for scripts Inter lacks (Settings > Interface > Skin > Fonts)"),
	         E('fontset', *arial, mono, id='Arial', idloc='31053'))


# --- Timers.xml ------------------------------------------------------------------------------------------------------

# Lumen settings > Playback: 'Hide player controls automatically' (OSDAutoClose) after OSDAutoCloseTime seconds
# (4 when not set; build_settings.py)
TIMES = (4, 6, 10, 15)
OSD = '[Window.IsActive(videoosd) | Window.IsActive(musicosd)]'
# what keeps the controls up: something opened over them, the seek bar being moved, the settings menu
BUSY = ' | '.join(['Window.IsVisible(%s)' % w for w in
                   ('1101', 'videobookmarks', 'playerprocessinfo', 'sliderdialog', 'osdvideosettings', 'osdaudiosettings',
                    'osdsubtitlesettings', 'osdcmssettings', 'pvrosdchannels', 'pvrchannelguide', 'visualisationpresetlist')]
                  + ['!String.IsEmpty(Window(Home).Property(lumen.osd.scrub))', 'Player.Seeking'])


def timers():
	name = 'lumen_osd_close'
	elapsed = 'Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(%s),%%d)' % name
	chosen = lambda t: ('[String.IsEmpty(Skin.String(OSDAutoCloseTime)) | String.IsEqual(Skin.String(OSDAutoCloseTime),4)]'
	                    if t == 4 else 'String.IsEqual(Skin.String(OSDAutoCloseTime),%d)' % t)
	stop = ' | '.join('[%s + %s]' % (chosen(t), elapsed % t) for t in TIMES)
	return E('timers',
	         Comment('Close the player controls after the chosen idle seconds; it counts only while they are up, playing, '
	                 'the setting is on and nothing is open over them, and starts again at every key press'),
	         E('timer',
	           E('name', name),
	           E('description', 'Closes VideoOSD and MusicOSD after a few idle seconds (Lumen settings > Playback)'),
	           E('start', '%s + Skin.HasSetting(OSDAutoClose)' % OSD, reset='true'),
	           E('reset', '!System.IdleTime(1) | !%s | !Skin.HasSetting(OSDAutoClose) | Player.Paused | %s' % (OSD, BUSY)),
	           E('stop', stop),
	           E('onstop', 'Dialog.Close(videoosd)'),
	           E('onstop', 'Dialog.Close(musicosd)')),
	         *longpress_timer())


def longpress_timer():
	"""A long OK press on a card (Lumen settings > General > Long press a title). Lumen's keymap (plugin.video.lumen
	lumen/longpress.py) turns it into Window(Home).Property(lumen.longpress) on Home and the full-list page; the next
	frame this sends Select to a Lumen card, whose click (Includes_Lumen.xml: L_RowClick) runs the long-press choice
	since the property is set, or opens Kodi's menu anywhere else, as a long press did before. Kodi runs an action's
	Select before the next one, so the property is still set while the card's click reads it."""
	on = 'Window(Home).Property(lumen.longpress)'
	card = ('!String.IsEmpty(ListItem.Property(tmdb_id)) + [String.IsEqual(ListItem.DBType,movie) | '
	        'String.IsEqual(ListItem.DBType,tvshow) | String.IsEqual(ListItem.DBType,episode)]')
	return [Comment('A long OK press: a Lumen card does what Lumen settings > General > Long press a title says; '
	                "anything else opens Kodi's menu"),
	        E('timer',
	          E('name', 'lumen_longpress'),
	          E('description', "Runs a card's long press (keymap from plugin.video.lumen lumen/longpress.py)"),
	          E('start', '!String.IsEmpty(%s)' % on, reset='true'),
	          E('stop', 'String.IsEmpty(%s)' % on),
	          E('onstart', 'Action(Select)', condition=card),
	          E('onstart', 'Action(ContextMenu)', condition='![%s]' % card),
	          E('onstart', 'ClearProperty(lumen.longpress,home)'))]


if __name__ == '__main__':
	write('Defaults.xml', defaults(), "what each kind of control looks like when its window does not say")
	write('Font.xml', fonts(), "Lumen's fonts")
	write('Timers.xml', timers(), 'skin timers')
	print('ok')
