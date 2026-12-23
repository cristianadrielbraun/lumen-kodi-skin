"""Generates Kodi's settings and add-on windows (rewrite phase 3) from Lumen's components: the settings hub, the
settings pages and dialogs, profiles, system information, screen calibration, the event log, the add-on browser and
add-on information, and the player's settings menu (Custom_1101). Run: python3 tools/build_pages.py

Like build_dialogs.py (whose helpers it uses), every window is written from Kodi's interface: its XML file name and
the control ids Kodi's code fills and reads, noted in each function's docstring with the source file they come from
(github.com/xbmc/xbmc, branches Omega for Kodi 21 and master for Kodi 22; the ids are the same in both).

The settings' first page is built as Home is (rows of posters, the focused one's name and text above them) and a section as a
show's page (the name, a text, the categories in a line, the rows under them); each section has a drawing (setting_art.py).
"""
from build_dialogs import (E, Comment, write, control, box, card, item_icon, include, use, vis, label, image, pill, heading, nav,
                           dialog, button, pill_button, buttons_row, anim, effect, fitted, counts, rows, row_list, column,
                           column_opening, column_title, veil, veil_side, WIDE_X, WIDE_W, LITE, SCREEN_W, SCREEN_H)

ROW = 76  # a setting's row (SkinSettings: the same)
# An on/off row's label2: blank, as wide as the switch. Kodi draws a radiobutton's label across the whole row, over the
# switch; a label2 makes it shorten the label where the two would meet (CGUIButtonControl::ProcessText).
SWITCH_ROOM = '\u2003' * 3
# an edit whose text Kodi doesn't take, as a profile's empty name: its label in this red, which reads on the page and on the white pill.
# Without it Kodi keeps the text's own white, on the pill too
INVALID = E('invalidcolor', 'FFD93D42')
CAT_ROW = 72  # a category's pill, 8 px apart (SkinSettings: 80 per row)


# --- Settings controls: the templates Kodi copies for each setting ------------------------------------------------

def row_look(width, height=ROW):
	"""A settings row: the label on the left, its value (label2) on the right, a white pill when focused."""
	return [E('width', width), E('height', height), E('font', 'L_Menu'), E('textcolor', 'lumen_text'),
	        E('focusedcolor', 'lumen_focus_text'), E('disabledcolor', 'lumen_disabled'), E('aligny', 'center'),
	        E('textoffsetx', 36), E('texturefocus', 'lumen/list_pill.png', border='32', colordiffuse='lumen_focus'),
	        E('texturenofocus')]


def setting_templates(width, caps=True, title_h=60, slider=None, value=150):
	"""The controls CGUIDialogSettingsBase (xbmc/settings/dialogs/GUIDialogSettingsBase.cpp) copies into grouplist 5,
	one per setting: 7 button, 8 radiobutton, 9 spincontrolex, 11 separator, 12 edit, 13 sliderex (settings slider),
	14 group title, 15 colorbutton. Kodi hides the templates and sets each copy's width to the grouplist's. slider, value: a
	slider's own width, and the room for its value beside it."""
	switch = []
	for state in ('on', 'off'):
		for when, colour in (('focus', 'lumen_focus_text'), ('nofocus', 'lumen_text'), ('disabled', 'lumen_disabled')):
			switch.append(E('textureradio%s%s' % (state, when), 'lumen/switch_%s.png' % state, colordiffuse=colour))
	arrows = []
	for kind, name in (('up', 'spin_right'), ('down', 'spin_left')):
		# the arrow last used is the focused one; the other keeps this grey, which reads on the light bar and on the page
		arrows += [E('texture%s' % kind, 'lumen/%s.png' % name, colordiffuse='FF7C7C84'),
		           E('texture%sfocus' % kind, 'lumen/%s.png' % name, colordiffuse='lumen_focus_text'),
		           E('texture%sdisabled' % kind, 'lumen/%s.png' % name, colordiffuse='lumen_disabled')]
	slider = slider or min(360, width // 3)
	return [
		control('button', *row_look(width), id=7),
		control('radiobutton', *row_look(width), *switch, E('radioposx', width - 36 - 72), E('radioposy', (ROW - 40) // 2),
		        E('radiowidth', 72), E('radioheight', 40), E('label2', SWITCH_ROOM), id=8),
		control('spincontrolex', *row_look(width), *arrows, E('spinwidth', 40), E('spinheight', 40), E('spinposx', 24), id=9),
		control('image', E('width', width), E('height', 24), E('texture', 'lumen/separator.png', colordiffuse='lumen_soft'), id=11),
		control('edit', *row_look(width), INVALID, id=12),
		# the slider takes up to a third of the row; the label stops short of the value Kodi draws left of the slider
		control('sliderex', *row_look(width), E('sliderwidth', slider), E('sliderheight', 40),
		        E('textwidth', width - 2 * 36 - slider - value),
		        E('texturesliderbar', 'lumen/slider_bar.png', border='8,0,8,0', colordiffuse='FF6E6E76'),
		        E('texturesliderbardisabled', 'lumen/slider_bar.png', border='8,0,8,0', colordiffuse='lumen_disabled'),
		        E('textureslidernib', 'lumen/osd_nib.png', colordiffuse='lumen_text'),
		        E('textureslidernibfocus', 'lumen/osd_nib.png', colordiffuse='lumen_focus_text'), id=13),
		# caps: small capitals, as a card's group titles (L_Caps)
		control('label', E('width', width), E('height', title_h), E('font', 'L_Caps' if caps else 'L_Meta'),
		        E('textcolor', '80FFFFFF' if caps else 'lumen_text_dim'), E('aligny', 'bottom'), E('textoffsetx', 36), id=14),
		control('colorbutton', *row_look(width), E('colorwidth', 40), E('colorheight', 40), E('colorposx', width - 36 - 40),
		        E('colorposy', (ROW - 40) // 2), E('texturecolormask', 'lumen/swatch.png'),
		        E('texturecolordisabledmask', 'lumen/swatch.png', colordiffuse='lumen_disabled'), id=15),
	]


def category_template(width):
	"""Button 10: Kodi copies it into grouplist 3, one per category (ids from -200). While the focus is on the rows,
	Kodi keeps the current category's copy drawn as focused, at half alpha (CGUIDialogSettingsBase::DoProcess): the
	colours below then make it a soft pill with light text, as on Lumen's settings page."""
	return control('button', E('width', width), E('height', CAT_ROW), E('font', 'L_Menu'), E('textcolor', 'lumen_text'),
	               E('focusedcolor', '$VAR[L_CategoryText]'), E('disabledcolor', 'lumen_disabled'), E('aligny', 'center'),
	               E('textoffsetx', 36),
	               E('texturefocus', 'lumen/list_pill.png', border='32', colordiffuse='$VAR[L_CategoryPill]'),
	               E('texturenofocus'), id=10)


SECTIONS = {'systemsettings': 'system', 'servicesettings': 'services', 'pvrsettings': 'tv', 'playersettings': 'player',
            'mediasettings': 'media', 'interfacesettings': 'interface', 'gamesettings': 'games'}  # Kodi's windows: their drawings


def category_vars():
	return [E('variable', *[E('value', 'lumen/settings/%s_art.png' % art, condition='Window.IsActive(%s)' % window)
	                        for window, art in SECTIONS.items()], name='L_SectionArt'),
	        # not ControlGroup(3).HasFocus(): Kodi gives the current category's button the focus too, so that is always true
	        E('variable', E('value', 'lumen_text', condition='ControlGroup(5).HasFocus() | Control.HasFocus(20)'), E('value', 'lumen_focus_text'),
	          name='L_CategoryNow'),
	        E('variable', E('value', 'lumen_focus', condition='ControlGroup(3).HasFocus()'), E('value', '3DFFFFFF'),
	          name='L_CategoryPill'),
	        E('variable', E('value', 'lumen_focus_text', condition='ControlGroup(3).HasFocus()'), E('value', 'lumen_text'),
	          name='L_CategoryText')]


def help_text(id, x, y, w, h):
	"""The focused setting's help: L_Meta lines 30 apart, the ink of each from 9 to 32 px below its top, so h is
	whole lines plus 6 (no part of a next line shows while it scrolls). Longer text scrolls up a line at a time."""
	return control('textbox', *box(x, y, w, h), E('font', 'L_Meta'), E('textcolor', 'lumen_text_dim'),
	               E('autoscroll', '!System.IdleTime(60)', delay='4000', time='1500', repeat='6000'), id=id)


def page(*controls, title=None, title_id=None, default=None, more=(), kind='window', title_x=80):
	"""A Lumen page: the background, the title at the top left (title_x: further right, after an icon), the clock at
	the top right; its columns in cards (card())."""
	t = label(title_x, 52, 1200, 64, 'L_PageTitle', 'lumen_text', title, title_id)
	return E('window', E('defaultcontrol', default, always='true') if default is not None else None,
	         E('include', 'L_PageOpen'), *more,
	         E('controls', E('include', 'L_PageBackground'), t, E('include', 'L_PageClock'), *controls), type=kind)


def side_button(id, text=None, *more, width=400):
	"""A pill row in a page's left column."""
	return control('button', *row_look(width, CAT_ROW), E('label', text) if text else None, *more, id=id)


def side_toggle(id, text=None, *more, width=400, back=None, height=CAT_ROW):
	switch = []
	for state in ('on', 'off'):
		for when, colour in (('focus', 'lumen_focus_text'), ('nofocus', 'lumen_text'), ('disabled', 'lumen_disabled')):
			switch.append(E('textureradio%s%s' % (state, when), 'lumen/switch_%s.png' % state, colordiffuse=colour))
	look = row_look(width, height)
	if back:  # a pill also when not focused (beside pill buttons)
		look = [E('texturenofocus', 'lumen/pill.png', border='32', colordiffuse=back) if x.tag == 'texturenofocus' else
		        E('texturefocus', 'lumen/pill.png', border='32', colordiffuse='lumen_focus') if x.tag == 'texturefocus' else x
		        for x in look]
	return control('radiobutton', *look, *switch, E('radioposx', width - 36 - 72),
	               E('radioposy', (height - 40) // 2), E('radiowidth', 72), E('radioheight', 40),
	               E('label', text) if text else None, E('label2', SWITCH_ROOM), *more, id=id)


# --- Settings.xml: the hub ----------------------------------------------------------------------------------------

# Its rows: (name, [(section, name, window, its place in Lumen's settings page or None, description, condition)]). A section's name is
# its drawing's too (setting_art.py). The descriptions are Lumen's own: Kodi has one for a few sections only
LUMEN_PILLS = 9010  # Lumen's settings page: its categories' buttons, in this order (build_settings.py)
OF_DOWNLOADS = '!String.IsEmpty(Window(Home).Property(lumen.dl.available))'  # that page's condition in build_settings.py: CATS
HUB = (
	('Lumen', (
		('general', 31900, 'skinsettings', 0, 31056, None),
		('metadata', 31749, 'skinsettings', 1, 31057, None),
		('appearance', 31750, 'skinsettings', 2, 31058, None),
		('rows', 31901, 'skinsettings', 3, 31059, None),
		('surprise', 31902, 'skinsettings', 4, 31060, None),
		('playback', 31903, 'skinsettings', 5, 31061, None),
		('sources', 31751, 'skinsettings', 6, 31062, None),
		('subtitles', 31950, 'skinsettings', 7, 31063, None),
		('downloads', 31904, 'skinsettings', 8, 31064, OF_DOWNLOADS),
		('advanced', 31894, 'skinsettings', 9, 31065, None))),
	('Kodi', (
		('player', 14200, 'playersettings', None, 31066, None),
		('media', 14211, 'mediasettings', None, 31067, None),
		('interface', 14206, 'interfacesettings', None, 31068, None),
		('system', 13000, 'systemsettings', None, 31069, None),
		('services', 14036, 'servicesettings', None, 31070, None),
		('tv', 19020, 'pvrsettings', None, 31071, None),
		('games', 15016, 'gamesettings', None, 31072, None))),
	('$LOCALIZE[31054]', (
		('addons', 24001, 'addonbrowser', None, 31073, None),
		('files', 744, 'filemanager', None, 31074, None),
		('profiles', 13200, 'profiles', None, 31075, None),
		('sysinfo', 31055, 'systeminfo', None, 31076, None),
		('eventlog', 14111, 'eventlog', None, 31077, 'System.GetBool(eventlog.enabled)'))),
)
DOT = '  •  '


def set_to(name, row):
	"""'Corners: Round': a row of Lumen's settings page (LumenSettingNNN: build_settings.py) and how it is set."""
	return '$LOCALIZE[%d]: $VAR[LumenSetting%d]' % (name, row)


def on_off(name, off):
	"""The same for a switch, which has no words of its own there: [(condition, text)]."""
	return [(off, '$LOCALIZE[%d]: $LOCALIZE[31079]' % name), (None, '$LOCALIZE[%d]: $LOCALIZE[31078]' % name)]


# What the first page says a section is set to now: {section: [(condition, text)]}, the first that holds. Kodi's own sections are
# written by Lumen's service (plugin.video.lumen lumen/kodivalues.py): a skin can't ask Kodi for most of those values
NO_PILLOW = 'String.IsEmpty(Window(Home).Property(lumen.pillow))'  # build_settings.py: the same
HUB_VALUES = {
	'general': [(None, '$LOCALIZE[31910]: $VAR[LumenLanguageName]' + DOT + set_to(31914, 802))],
	'metadata': [(None, set_to(31742, 863) + DOT + set_to(31961, 874))],
	'appearance': [(None, set_to(31726, 808) + DOT + set_to(31778, 809))],
	'rows': [(None, '$VAR[LumenSetting816,$LOCALIZE[31907]: ,%s]' % DOT + set_to(31932, 815))],
	'surprise': [('Skin.HasSetting(lumen_no_surprise)', '$LOCALIZE[31081]'), (None, set_to(31942, 822))],
	'playback': [('Skin.HasSetting(lumen_upnext_off)', '$LOCALIZE[31964]: $LOCALIZE[31079]'),
	             (None, set_to(31970, 836) + DOT + set_to(31966, 834))],
	'sources': [(c, text + DOT + set_to(31866, 828)) for c, text in on_off(31080, 'Skin.HasSetting(lumen_precheck_off) | ' + LITE)],
	'subtitles': [(None, '$VAR[LumenSetting843]$INFO[Skin.String(lumen_subsites_label),%s]' % DOT)],
	'downloads': [('String.IsEmpty(Window(Home).Property(lumen.dl.enabled))', '$LOCALIZE[31084]'),
	              (None, '$LOCALIZE[31752]: $INFO[Window(Home).Property(lumen.dl.root)]')],
	'advanced': on_off(31895, 'Skin.HasSetting(lumen_blur_builtin) | ' + NO_PILLOW),
	'addons': [('Integer.IsGreater(System.AddonUpdateCount,0)', '$LOCALIZE[31082]: $INFO[System.AddonUpdateCount]'), (None, '$LOCALIZE[31083]')],
	'files': [(None, '$INFO[System.FreeSpace]')],
	'profiles': [(None, '$INFO[System.ProfileName]')],
	'sysinfo': [(None, 'Kodi $INFO[System.BuildVersionShort]$INFO[System.Uptime,%s$LOCALIZE[12390]: ]' % DOT)],
	**{k: [(None, '$INFO[Window(Home).Property(lumen.kodi.%s)]' % k)] for k in ('player', 'media', 'interface', 'system', 'services', 'tv', 'games')},
}
CLOCK = label(1380, 48, 500, 40, 'L_Clock', 'lumen_text_dim', '$INFO[System.Time]', None, 'right', vis('!Skin.HasSetting(lumen_no_clock)'))
OTHERS = 'D0FFFFFF'  # the posters without the focus
HUB_ROW = 440  # as Home's: tools/build_home.py ROW_HEIGHT


def hub_vars():
	"""L_HubValues1..3: how the section focused in a row is set; L_HubPoster1..3: that section's poster, bright or not."""
	out = []
	for n, (_, items) in enumerate(HUB):
		values = []
		for key, *_ in items:
			here = 'String.IsEqual(Container(%d).ListItem.Property(key),%s)' % (9001 + n, key)
			values += [E('value', text, condition=here + (' + [%s]' % c if c else '')) for c, text in HUB_VALUES.get(key, ())]
		# the poster a row left off at: as bright as the others while the focus is in another row
		out.append(E('variable', E('value', 'FFFFFFFF', condition='Control.HasFocus(%d)' % (9001 + n)), E('value', OTHERS), name='L_HubPoster%d' % (n + 1)))
		out.append(E('variable', *values, name='L_HubValues%d' % (n + 1)))
	return out


def moves(kind, end, condition, start=None):
	"""A part of a page that moves or fades while a condition holds; at once in Lite (1 ms: Kodi never ends one of 0)."""
	step = lambda time, on: anim('Conditional', effect(kind, start or ('0,0' if kind == 'slide' else '100'), end, time, tween='cubic', easing='out'),
	                             condition='[%s] + %s' % (condition, on))
	return [step('280', '!' + LITE), step('1', LITE)]


def drawing(x, y, size, texture, page, *more):
	"""A section's drawing at a page's right, going into the page (its colour) above what is under it."""
	return [control('image', *box(x, y, size, size), E('texture', texture, background='true'), *more),
	        image(x, y, size, size, 'lumen/settings/fade.png', page)]


def settings_hub():
	"""Settings.xml (WINDOW_SETTINGS_MENU, 10004): Kodi drives no control in it (xbmc/settings/windows/
	GUIWindowSettings.cpp); the skin links to the settings sections and the windows next to them. Lumen: as Home, rows of posters,
	one drawn for each section (setting_art.py), under what the focused one is and how it is set now."""
	ids = [9001 + n for n in range(len(HUB))]
	focus_in = lambda some: ' | '.join('Control.HasFocus(%d)' % i for i in some)
	heroes, rows_ = [], []
	for n, (name, items) in enumerate(HUB):
		here, of = 'Control.HasFocus(%d)' % ids[n], 'Container(%d).ListItem' % ids[n]
		heroes.append(control('group', vis(here),
			*drawing(1130, 84, 640, '$INFO[%s.Property(art)]' % of, 'lumen_page', use('L_FadeTime', time='200')),
			label(40, 204, 1040, 96, 'L_Title', 'lumen_text', '$INFO[%s.Label]' % of),
			label(40, 314, 1080, 40, 'L_Meta', 'CCFFFFFF', '$VAR[L_HubValues%d]' % (n + 1)),
			control('label', *box(40, 362, 860, 76), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('wrapmultiline', 'true'),
			        E('label', '$INFO[%s.Property(about)]' % of))))
		content = []
		for key, title, window, at, about, cond in items:
			content.append(E('item', E('label', '$LOCALIZE[%d]' % title), E('icon', 'lumen/settings/%s.png' % key), E('property', key, name='key'),
			                 E('property', 'lumen/settings/%s_art.png' % key, name='art'), E('property', '$LOCALIZE[%d]' % about, name='about'),
			                 E('onclick', 'ActivateWindow(%s)' % window),
			                 None if at is None else E('onclick', 'SetFocus(%d)' % (LUMEN_PILLS + at)),  # Lumen's settings: that page of them
			                 vis(cond)))

		lit = '$VAR[L_HubPoster%d]' % (n + 1)

		def poster(on):  # placed as Home's posters: Includes_Lumen.xml L_PosterLayouts
			return [control('image', *box(20, 20, 220, 330), E('texture', '$INFO[ListItem.Icon]', diffuse='lumen/mask_poster.png', colordiffuse=lit if on else OTHERS)),
			        label(34, 280, 196, 40, 'L_SrcL1', lit if on else OTHERS, '$INFO[ListItem.Label]')]
		up, down = ids[max(0, n - 1)], ids[min(len(ids) - 1, n + 1)]
		rows_.append(control('group', *box(0, n * HUB_ROW, SCREEN_W, HUB_ROW),
			*(moves('fade', '0', focus_in(ids[n + 1:])) if ids[n + 1:] else ()),
			label(40, 0, 900, 40, 'L_Header', 'lumen_text', name),
			control('list', *box(20, 40, 1900, 370), E('orientation', 'horizontal'), use('L_Scroll', time='200'),
			        E('onup', up), E('ondown', down), E('itemlayout', *poster(False), width=248, height=370),
			        E('focusedlayout', control('group', use('L_CardFocus', id=str(ids[n]), zoom='105', center='130,100'), *poster(True),
			                                   use('L_FocusRing', id=str(ids[n]), w='240', h='350', texture='ring_poster.png')), width=248, height=370),
			        E('content', *content), id=ids[n])))
	return E('window', E('defaultcontrol', ids[0]), E('onload', 'NotifyAll(plugin.video.lumen,kodi_values)'), E('include', 'L_PageOpen'),
	         E('controls', image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'lumen_page'), *heroes,
	           label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[5]'), CLOCK,
	           control('group', *box(0, 520, SCREEN_W, len(HUB) * HUB_ROW),
	                   *[m for n in range(1, len(ids)) for m in moves('slide', '0,-%d' % HUB_ROW, focus_in(ids[n:]))], *rows_)))


# --- SettingsCategory.xml: a settings section ---------------------------------------------------------------------

PILL_H, PILLS_Y, ROWS_Y, ROWS_W, ROWS_H = 64, 232, 318, 1240, 716  # nine of Lumen's rows
BESIDE_X, BESIDE_W = 1340, 540  # beside the rows: the drawing, and under it what the focused setting does


def category_pill(id, *more, focused='lumen_focus_text'):
	"""A category as a pill as wide as its name, in a line of them (pill_line). A toggle button: its second look is the current
	category's while the focus is in the rows."""
	look = lambda name, colour: E(name, 'lumen/pill.png', border='32', colordiffuse=colour)
	return control('togglebutton', E('width', 'auto', min='110'), E('height', PILL_H), E('font', 'L_Menu'), E('textcolor', 'lumen_text_dim'),
	               E('focusedcolor', focused), E('disabledcolor', 'lumen_disabled'), E('align', 'center'), E('aligny', 'center'),
	               E('textoffsetx', 22), look('texturefocus', 'lumen_focus'), look('texturenofocus', 'FF1E1E23'),
	               look('alttexturefocus', 'FF55555C'), look('alttexturenofocus', 'FF55555C'), *more, id=id)


def pill_line(id, down, *pills):
	"""The categories in a line, over the rows; it scrolls when they don't all fit (Lumen's ten do, in Spanish too)."""
	return control('grouplist', *box(40, PILLS_Y, SCREEN_W - 80, PILL_H), E('orientation', 'horizontal'), E('itemgap', 8),
	               use('L_Scroll', time='200'), E('ondown', down), E('onup', id), *pills, id=id)


def beside(texture):
	"""A settings page's drawing, beside its rows. The shapes start about 70 px in: they line up with the words under them."""
	return drawing(BESIDE_X - 62, ROWS_Y - 14, 500, texture, 'lumen_page')


def help_beside(text=None, id=None, lines=12):
	"""What the focused setting does, beside the rows; a text longer than this scrolls up."""
	return control('textbox', *box(BESIDE_X, ROWS_Y + 312, BESIDE_W, 33 * lines), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'),
	               E('label', text) if text else None,
	               E('autoscroll', '!System.IdleTime(60)', delay='4000', time='1500', repeat='6000'), id=id)


def settings_category():
	"""SettingsCategory.xml (Kodi's settings sections: System, Services, PVR, Player, Media, Interface, Games;
	xbmc/settings/windows/GUIWindowSettingsCategory.cpp on CGUIDialogSettingsBase): 2 heading, grouplist 3 the
	categories (template button 10), grouplist 5 the settings (templates 7-15), 6 description, 20 the settings level
	button (Kodi sets its label). Lumen: a title page, as a show's: the name, the categories in a line as its
	seasons, and the settings under them; beside those, the section's drawing and the focused setting's help."""
	return E('window', E('include', 'L_PageOpen'),
	         E('controls', image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'lumen_page'),
	           *beside('$VAR[L_SectionArt]'),
	           label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[5]'), CLOCK,
	           label(40, 114, 1160, 96, 'L_Title', 'lumen_text', None, 2),
	           help_beside(id=6, lines=10),
	           pill_line(3, 5),
	           control('grouplist', *box(40, ROWS_Y, ROWS_W, ROWS_H), E('itemgap', 4), E('pagecontrol', 60), E('onup', 3), E('ondown', 5),
	                   E('onright', 9001), id=5),
	           use('L_ScrollBar', of='5', left='1300', top=str(ROWS_Y + 4), height=str(ROWS_H - 8)),
	           buttons_row(9001, 1340, 976, 540, [pill_button(20, None, None, E('onclick', 'SettingsLevelChange'))], E('onleft', 5), E('onup', 3)),
	           # Kodi copies button 10 for each category. While the focus is in the rows it would draw the current one's copy of a plain
	           # button at half alpha, but selects a toggle button's (CGUIDialogSettingsBase::DoProcess)
	           category_pill(10, focused='$VAR[L_CategoryNow]'), *setting_templates(ROWS_W, title_h=44)))


# --- DialogSettings.xml: the settings dialogs ------------------------------------------------------------------------

FULLSCREEN = 'VideoPlayer.IsFullscreen'  # a video, or a game
SETTINGS_ROW = ROW + 4  # with the gap to the next one


def dialog_settings():
	"""DialogSettings.xml: the settings dialogs Kodi builds on CGUIDialogSettingsBase (WindowIDs.dox: the player's
	video, audio, subtitle and colour settings, content, profile, lock, library export, network, peripherals, PVR
	timers and recordings, media filter, info providers). 2 heading, grouplist 5 (templates 7-15), 6 description, 28
	OK, 29 Cancel, 30 a third button: Kodi labels or hides those three per dialog. Lumen: a column at the right, as a list to
	choose from opens; over a video the picture stays in sight, as many of these change it. What the focused setting does is
	under the rows, above the buttons."""
	w, top = WIDE_W, 184
	h = 8 * SETTINGS_ROW + 28 - 4  # eight rows and a line between two of them, as most of these have
	return E('window', column_opening(),
	         E('controls', veil('!' + FULLSCREEN), veil_side(FULLSCREEN), column(
	           column_title(48, 2, width=w),
	           control('grouplist', *box(0, top, w, h), E('itemgap', 4), E('pagecontrol', 60),
	                   E('onright', 60), E('ondown', 9001), E('onup', 9001), id=5),
	           use('L_ScrollBar', of='5', left=str(w + 14), top=str(top + 4), height=str(h - 8)),
	           help_text(6, 36, top + h + 14, w - 72, 96),
	           buttons_row(9001, 0, 976, w, [28, 29, 30], E('onup', 5), E('ondown', 5), align='left'),
	           *setting_templates(w, title_h=44, slider=150, value=160), x=WIDE_X)),
	         type='dialog')


def dialog_addon_settings():
	"""DialogAddonSettings.xml: an add-on's settings, and a game's advanced settings (WINDOW_DIALOG_ADDON_SETTINGS,
	WINDOW_DIALOG_GAME_ADVANCED_SETTINGS; xbmc/addons/gui/GUIDialogAddonSettings.cpp): CGUIDialogSettingsBase's ids
	with categories (grouplist 3, template 10), 20 the settings level, 28 OK, 29 Cancel, 30 Defaults (Kodi labels
	them). Lumen: a large panel laid out as Lumen's settings page."""
	X, Y, W, H = 120, 70, 1680, 940
	return dialog(
		use('L_Panel', left=str(X), top=str(Y), width=str(W), height=str(H)),
		heading(X + 64, Y + 44, 620, 2),
		buttons_row(9001, X + 700, Y + 34, W - 764, [28, 29, 30], E('ondown', 5), E('onleft', 3)),
		control('grouplist', *box(X + 40, Y + 130, 400, 640), E('itemgap', 8), E('onright', 5), E('ondown', 20),
		        E('onup', 9001), E('pagecontrol', 61), id=3),
		use('L_ScrollBar', of='3', id='61', left=str(X + 454), top=str(Y + 134), height='632'),  # POV has more categories than fit
		button(20, X + 40, Y + H - 104, 400, 64, None, E('onclick', 'SettingsLevelChange'), E('onup', 3), E('onright', 5), align='left'),
		control('grouplist', *box(X + 480, Y + 130, W - 544, 640), E('itemgap', 4), E('pagecontrol', 60), E('onleft', 3),
		        E('onright', 60), E('onup', 9001), E('ondown', 9001), id=5),
		use('L_ScrollBar', of='5', left=str(X + W - 40), top=str(Y + 134), height='632'),
		help_text(6, X + 516, Y + H - 140, W - 600, 96),
		category_template(400), *setting_templates(W - 544),
		opening='L_DialogOpen')


# --- SettingsProfile.xml ---------------------------------------------------------------------------------------------

def settings_profile():
	"""SettingsProfile.xml (WINDOW_SETTINGS_PROFILES; xbmc/profiles/windows/GUIWindowSettingsProfile.cpp): list 2 the
	profiles (label, label2 the last login, the picture; the last item adds one), 4 the login screen (Kodi selects it),
	5 auto login (Kodi asks which). Lumen: the profiles as rows, the two options on the right."""
	return page(
		card(64, 144, 992, 872), card(1088, 144, 768, 184),  # 64 px from the bottom, as the sides
		row_list(2, 80, 160, 960, 120, 7, 'detailed', E('onright', 9000), E('pagecontrol', 60)),
		use('L_ScrollBar', of='2', left='1066', top='164', height=str(120 * 7 - 8)),
		control('grouplist', *box(1104, 160, 736, 400), E('itemgap', 8), E('onleft', 2),
		        side_toggle(4, '$LOCALIZE[20096]', width=736),
		        side_button(5, '$LOCALIZE[33084]', E('label2', '$INFO[System.ProfileAutoLogin]'), width=736), id=9000),
		title='$LOCALIZE[13200]', default=2)


# --- SettingsSystemInfo.xml --------------------------------------------------------------------------------------------

def settings_system_info():
	"""SettingsSystemInfo.xml (WINDOW_SYSTEM_INFORMATION; xbmc/windows/GUIWindowSystemInfo.cpp): buttons 94-101 the
	sections (Kodi switches on focus; 99 disabled without PVR), 40 the section's title, labels 2-13 its lines, 30 the
	privacy policy (textbox), group 102 the thank-you page (multiimage 103 left out), group 104 the usage bars (hidden
	on the thank-you page), 52 Kodi's version, 53 its build date."""
	sections = [(95, 20037), (94, 13277), (96, 13279), (97, 13280), (98, 13281), (99, 19191), (100, 12389), (101, 12396)]
	lines = [label(560, 232 + i * 54, 1280, 54, 'L_Menu', 'lumen_text', None, 2 + i) for i in range(12)]
	return page(
		card(64, 144, 432, 872), card(528, 144, 1328, 872),  # 64 px from the bottom, as the sides
		control('grouplist', *box(80, 160, 400, 720), E('itemgap', 8), E('onright', 60),
		        *[side_button(i, '$LOCALIZE[%d]' % s) for i, s in sections], id=9000),
		label(560, 160, 1280, 56, 'L_Header', 'lumen_text', None, 40),
		*lines,
		control('textbox', *box(560, 232, 1240, 620), E('font', 'L_Meta'), E('textcolor', 'lumen_text'),
		        E('pagecontrol', 60), id=30),
		control('group', label(560, 232, 1280, 56, 'L_Header', 'lumen_text', '$LOCALIZE[12398]'),
		        control('textbox', *box(560, 300, 1100, 200), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'),
		                E('label', '$LOCALIZE[12397]')), id=102),
		control('group', vis('Control.IsVisible(30)'), use('L_ScrollBar', of='30', left='1832', top='232', height='620')),
		control('group', *box(560, 884, 1280, 120),
		        label(0, 0, 1280, 40, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[158]: $INFO[System.FreeMemory]  ·  $INFO[System.Memory(used.percent)]'),
		        control('progress', *box(0, 48, 1280, 10), E('texturebg', 'lumen/bar.png', border='5', colordiffuse='lumen_soft'),
		                E('midtexture', 'lumen/bar.png', border='5', colordiffuse='lumen_focus'),
		                E('info', 'System.Memory(used.percent)')),
		        label(0, 70, 1280, 40, 'L_Meta', 'lumen_text_dim', '$LOCALIZE[13271] $INFO[System.CPUUsage]'), id=104),
		label(100, 928, 380, 36, 'L_Small', 'lumen_text_dim', None, 52),  # Kodi's version and build date, in the card
		label(100, 964, 380, 36, 'L_Small', 'lumen_text_dim', None, 53),
		title='$LOCALIZE[10007]', default=95)


# --- SettingsScreenCalibration.xml ---------------------------------------------------------------------------------------

def screen_calibration():
	"""SettingsScreenCalibration.xml (WINDOW_SCREEN_CALIBRATION; xbmc/settings/windows/
	GUIWindowSettingsScreenCalibration.cpp): movers 8 (top left corner), 9 (bottom right), 10 (subtitle line), resize 11
	(pixel ratio: a circle that should look round), mover 12 (reset; Kodi places it), video 20 (shown during
	playback), labels 2 (resolution), 3 (what is being set), 4 (its value). Kodi moves the focus between them."""
	def mover(id, x, y, w, h, tex, kind='mover'):
		return control(kind, *box(x, y, w, h), E('texturefocus', 'lumen/%s' % tex, colordiffuse='lumen_focus'),
		               E('texturenofocus', 'lumen/%s' % tex, colordiffuse='66FFFFFF'), id=id)
	return E('window', E('defaultcontrol', 8),
	         E('controls',
	           image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'FF000000'),
	           control('videowindow', *box(0, 0, SCREEN_W, SCREEN_H), id=20),
	           control('group', *box(460, 96, 1000, 160),
	                   label(0, 0, 1000, 56, 'L_Header', 'lumen_text', None, 3, 'center'),
	                   label(0, 60, 1000, 44, 'L_Menu', 'lumen_text_dim', None, 4, 'center'),
	                   label(0, 112, 1000, 40, 'L_Small', 'lumen_text_dim', None, 2, 'center')),
	           mover(11, 810, 390, 300, 300, 'calib_ratio.png', 'resize'),
	           mover(8, 0, 0, 120, 120, 'calib_tl.png'),
	           mover(9, SCREEN_W - 120, SCREEN_H - 120, 120, 120, 'calib_br.png'),
	           mover(10, 0, SCREEN_H - 120, SCREEN_W, 16, 'calib_sub.png'),
	           mover(12, 140, 140, 64, 64, 'menu_reload.png')),
	         type='window')


# --- EventLog.xml ------------------------------------------------------------------------------------------------------

def event_log():
	"""EventLog.xml (WINDOW_EVENT_LOG, a media window; xbmc/events/windows/GUIWindowEventLog.cpp): 20 clear, 21 the
	level (Kodi labels it), 22 show higher levels (Kodi labels and selects it), 3 sort by (CGUIMediaWindow), list 50;
	items carry Property(Event.Level) and Property(Event.Description), label2 the date. Lumen: the options on the left,
	the events as rows."""
	W = 1260
	R = 120  # seven rows fill the card
	has = 'Control.HasFocus(50)'

	def content(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		return [control('group', *box(0, (R - 112) // 2), vis('!ListItem.IsParentFolder'),
		                item_icon(20, 20, 72, 72, on),
		                label(116, 14, W - 460, 44, 'L_MenuFocus' if on else 'L_Menu', text, '$INFO[ListItem.Label]'),
		                label(W - 340, 14, 312, 44, 'L_Meta', dim, '$INFO[ListItem.Label2]', None, 'right'),
		                label(116, 56, W - 144, 40, 'L_Meta', dim, '$INFO[ListItem.Property(Event.Description)]'))]
	events = control('list', *box(580, 160, W, R * 7), E('orientation', 'vertical'), E('onleft', 9000), E('pagecontrol', 60),
	                 E('scrolltime', 200, tween='cubic', easing='out'),
	                 E('itemlayout', *content(False), height=R, width=W),
	                 E('focusedlayout', pill(0, 4, W, R - 8, 'lumen_focus', has + ' + !ListItem.IsParentFolder'),
	                   pill(0, 4, W, R - 8, 'lumen_soft', '!' + has + ' + !ListItem.IsParentFolder'),
	                   control('group', vis(has), *content(True)), control('group', vis('!' + has), *content(False)),
	                   label(0, 4, W, 80, 'L_Menu', 'lumen_text_dim', '$LOCALIZE[2080]', None, 'center', vis('ListItem.IsParentFolder')),
	                   height=R, width=W), id=50)
	# An empty log holds only Kodi's '..' item, which keeps the focus: it reads 'Empty list'
	return page(
		card(64, 144, 468, 872), card(564, 144, 1292, 872),  # 32 px apart, as the settings pages; 64 px from the bottom
		control('grouplist', *box(80, 160, 436, 720), E('itemgap', 8), E('onright', 50),
		        side_button(21, width=436), side_toggle(22, width=436), side_button(3, width=436), side_button(20, '$LOCALIZE[192]', width=436), id=9000),
		events, use('L_ScrollBar', of='50', left='1872', top='164', height=str(R * 7 - 8)),
		title='$LOCALIZE[10050]', default=50, more=(E('views', '50'),))


# --- AddonBrowser.xml ---------------------------------------------------------------------------------------------------

def addon_row_vars():
	"""An add-on's row: the name in the middle, or higher up over its summary; the version over Kodi's status, or one of
	them alone in the middle. Variables, not <visible> on the controls: a list works its rows' texts and pictures out
	when a row changes, their conditions in every frame."""
	summary = '!String.IsEmpty(ListItem.AddonSummary)'
	both = '!String.IsEmpty(ListItem.AddonVersion) + !String.IsEmpty(ListItem.Label2)'
	# POV's repository gives no icon (Kodi's box): the installed POV's own, when there is one
	pov = ('String.StartsWith(ListItem.Icon,default) + String.Contains(ListItem.FolderPath,plugin.video.pov) + '
	       'System.AddonIsEnabled(plugin.video.pov)')

	def var(name, *values):
		return E('variable', *[E('value', text, condition=when) for text, when in values], name=name)
	return [var('L_AddonIcon', ('$INFO[System.AddonIcon(plugin.video.pov)]', pov), ('$INFO[ListItem.Icon]', None)),
	        var('L_AddonIconColor', ('FFFFFFFF', pov), ('$VAR[L_RowIcon]', None)),
	        var('L_AddonNameAlone', ('$INFO[ListItem.Label]', 'String.IsEmpty(ListItem.AddonSummary)')),
	        var('L_AddonName', ('$INFO[ListItem.Label]', summary)),
	        var('L_AddonStateAlone', ('$INFO[ListItem.AddonVersion]$INFO[ListItem.Label2]', '![%s]' % both)),
	        var('L_AddonVersion', ('$INFO[ListItem.AddonVersion]', both)),
	        var('L_AddonState', ('$INFO[ListItem.Label2]', both))]


def addon_browser():
	"""AddonBrowser.xml (WINDOW_ADDON_BROWSER, a media window; xbmc/addons/gui/GUIWindowAddonBrowser.cpp): 5 settings,
	7 hide foreign, 8 hide incompatible (Kodi selects them), 9 check for updates, 3 sort by (CGUIMediaWindow), list 50
	the folders and add-ons. Lumen: options on the left, rows with the add-on's icon, name, summary, version
	and status."""
	W = 1260
	has = 'Control.HasFocus(50)'

	def content(on):
		text = 'lumen_focus_text' if on else 'lumen_text'
		dim = 'lumen_focus_text' if on else 'lumen_text_dim'
		return [image(20, 16, 72, 72, '$VAR[L_AddonIcon]', '$VAR[L_AddonIconColor]' if on else None, None, None, E('aspectratio', 'keep')),
		        label(116, 4, W - 420, 96, 'L_MenuFocus' if on else 'L_Menu', text, '$VAR[L_AddonNameAlone]'),
		        label(116, 12, W - 420, 44, 'L_MenuFocus' if on else 'L_Menu', text, '$VAR[L_AddonName]'),
		        label(116, 52, W - 420, 40, 'L_Meta', dim, '$INFO[ListItem.AddonSummary]'),
		        # right: the version, and under it Kodi's status (installed, disabled...); one alone sits in the middle
		        label(W - 300, 4, 272, 96, 'L_Meta', dim, '$VAR[L_AddonStateAlone]', None, 'right'),
		        label(W - 300, 12, 272, 44, 'L_Meta', dim, '$VAR[L_AddonVersion]', None, 'right'),
		        label(W - 300, 52, 272, 40, 'L_Meta', dim, '$VAR[L_AddonState]', None, 'right')]
	addons = control('list', *box(580, 164, W, 104 * 8), E('orientation', 'vertical'), E('onleft', 9000), E('pagecontrol', 60),
	                 E('scrolltime', 200, tween='cubic', easing='out'),
	                 E('itemlayout', *content(False), height=104, width=W),
	                 E('focusedlayout', pill(0, 4, W, 96, 'lumen_focus', has), pill(0, 4, W, 96, 'lumen_soft', '!' + has),
	                   control('group', vis(has), *content(True)), control('group', vis('!' + has), *content(False)),
	                   height=104, width=W), id=50)
	return page(
		card(64, 144, 468, 872), card(564, 144, 1292, 872),  # 32 px apart, as the settings pages; 64 px from the bottom
		label(80, 108, 1200, 40, 'L_Meta', 'lumen_text_dim', '$INFO[Container.FolderName]'),
		control('grouplist', *box(80, 160, 436, 720), E('itemgap', 8), E('onright', 50),
		        side_button(9, '$LOCALIZE[24034]', width=436), side_toggle(7, '$LOCALIZE[25001]', width=436), side_toggle(8, '$LOCALIZE[24999]', width=436),
		        side_button(3, width=436), side_button(5, '$LOCALIZE[5]', width=436), id=9000),
		addons, use('L_ScrollBar', of='50', left='1872', top='168', height=str(104 * 8 - 8)),
		label(580, 164, W, 80, 'L_Menu', 'lumen_text_dim', '$LOCALIZE[2080]', None, 'center',
		      vis('Integer.IsEqual(Container(50).NumItems,0) + !Container(50).IsUpdating')),
		title='$LOCALIZE[24001]', default=50, more=(E('views', '50'),))


# --- DialogAddonInfo.xml -------------------------------------------------------------------------------------------------

def dialog_addon_info():
	"""DialogAddonInfo.xml (WINDOW_DIALOG_ADDON_INFO; xbmc/addons/gui/GUIDialogAddonInfo.cpp): 6 install / update /
	uninstall, 7 enable / disable, 12 open / run / use (Kodi labels those three), 8 update and 14 versions (Kodi shows
	one), 9 configure, 10 dependencies, 13 auto-update (Kodi labels and selects it), list 50 the screenshots; the add-on
	is ListItem.*. Lumen: the icon, name and text on a panel, details on the right, buttons at the foot."""
	X, Y, W, H = 140, 80, 1640, 920
	key = lambda text, info: control('group', *box(0, 0, 360, 84), vis('!String.IsEmpty(%s)' % info),
	                                 label(0, 0, 360, 32, 'L_Small', 'lumen_text_dim', text),
	                                 label(0, 32, 360, 40, 'L_Meta', 'lumen_text', '$INFO[%s]' % info))
	details = control('grouplist', *box(X + W - 424, Y + 64, 360, 560), E('itemgap', 0), E('usecontrolcoords', 'true'),
	                  key('$LOCALIZE[467]', 'ListItem.AddonType'),
	                  key('$LOCALIZE[24011]', 'ListItem.AddonOrigin'),
	                  key('$LOCALIZE[553]', 'ListItem.AddonSize'),
	                  key('$LOCALIZE[35257]', 'ListItem.AddonInstallDate'),
	                  key('$LOCALIZE[12014]', 'ListItem.AddonLastUpdated'),
	                  key('$LOCALIZE[12012]', 'ListItem.AddonLastUsed'))
	shots = control('fixedlist', *box(X + 64, Y + 560, W - 560, 162), E('orientation', 'horizontal'),
	                E('focusposition', 0), E('movement', 3), E('onup', 9000), E('ondown', 9000),
	                E('visible', 'Integer.IsGreater(Container(50).NumItems,0)'),
	                E('itemlayout', image(0, 0, 288, 162, '$INFO[ListItem.Thumb]', None, None, None, E('aspectratio', 'scale')),
	                  width=304, height=162),
	                E('focusedlayout', image(0, 0, 288, 162, '$INFO[ListItem.Thumb]', None, None, None, E('aspectratio', 'scale')),
	                  image(-6, -6, 300, 174, 'lumen/card30.png', 'lumen_focus', '30', 'Control.HasFocus(50)'),
	                  width=304, height=162), id=50)
	text_w = W - 424 - 64 - 64
	buttons = control('grouplist', *box(X + 48, Y + H - 112, W - 96, 64), E('orientation', 'horizontal'),
	                  E('itemgap', 16), E('usecontrolcoords', 'true'),
	                  *nav('onup', (50, 'Control.IsVisible(50)'), 13),
	                  use('L_PillButton', id='12'), pill_button(9, '$LOCALIZE[24020]'), use('L_PillButton', id='6'),
	                  pill_button(8, '$LOCALIZE[24138]'), pill_button(14, '$LOCALIZE[24069]'), use('L_PillButton', id='7'),
	                  pill_button(10, '$LOCALIZE[39024]'), id=9000)
	auto_update = control('group', *box(X + W - 424, Y + H - 200, 360, 64),
	                      side_toggle(13, None, E('ondown', 9000), E('onleft', 50), E('onup', 50), width=360,
	                                  back='lumen_button', height=64))
	return dialog(
		use('L_Panel', left=str(X), top=str(Y), width=str(W), height=str(H)),
		image(X + 64, Y + 64, 200, 200, '$INFO[ListItem.Icon]', None, None, None, E('aspectratio', 'keep')),
		label(X + 300, Y + 64, text_w - 236, 64, 'L_PageTitle', 'lumen_text', '$INFO[ListItem.AddonName]'),
		label(X + 300, Y + 132, text_w - 236, 40, 'L_Meta', 'lumen_text_dim',
		      '$INFO[ListItem.AddonVersion]$INFO[ListItem.AddonCreator,  ·  ]'),
		control('textbox', *box(X + 300, Y + 184, text_w - 236, 80), E('font', 'L_Menu'), E('textcolor', 'lumen_text'),
		        E('label', '$INFO[ListItem.AddonSummary]')),
		control('textbox', *box(X + 64, Y + 296, text_w, 240), E('font', 'L_Meta'), E('textcolor', 'lumen_text_dim'),
		        E('autoscroll', '!System.IdleTime(60)', delay='8000', time='3000', repeat='8000'),
		        E('label', '$INFO[ListItem.AddonLifecycleDesc,[COLOR lumen_text],[/COLOR][CR][CR]]$INFO[ListItem.AddonDescription]')),
		shots, details, buttons, auto_update,
		default=9000)


# --- Custom_1101_SettingsList.xml: the player's settings menu -------------------------------------------------------

def settings_list():
	"""Custom_1101_SettingsList.xml: Lumen's own menu, opened by VideoOSD and GameOSD after setting
	Window(Home).Property(lumen.menu): osd, 3d or games. Each item closes the menu and opens Kodi's window or runs
	Kodi's action (names from WindowIDs.dox and ActionTranslator.cpp). A column at the right, as the panels it opens."""
	is_ = lambda c: 'String.IsEqual(Window(Home).Property(lumen.menu),%s)' % c
	stereo_on = 'Integer.IsGreater(System.StereoscopicMode,0)'
	entries = [
		('osd', 13396, 'ActivateWindow(osdaudiosettings)', None),
		('osd', 24133, 'ActivateWindow(osdsubtitlesettings)', None),
		('osd', 13395, 'ActivateWindow(osdvideosettings)', None),
		('osd', 36560, 'ActivateWindow(osdcmssettings)', 'System.HasCMS'),
		('osd', 298, 'ActivateWindow(videobookmarks)', None),
		('osd', 10116, 'ActivateWindow(playerprocessinfo)', None),
		('3d', 24022, 'Action(togglestereomode)', '!' + stereo_on),
		('3d', 24021, 'Action(togglestereomode)', stereo_on),
		('3d', 36528, 'Action(stereomode)', None),
		('3d', 36509, 'Action(stereomodetomono)', None),
		('games', 35225, 'ActivateWindow(gamevideofilter)', None),
		('games', 35233, 'ActivateWindow(gamestretchmode)', None),
		('games', 35227, 'ActivateWindow(gamevideorotation)', None),
		('games', 13376, 'ActivateWindow(gamevolume)', None),
		('games', 35234, 'ActivateWindow(gamecontrollers)', None),
		('games', 35110, 'ActivateWindow(gameports)', None),
		('games', 35226, 'ActivateWindow(gameadvancedsettings)', None)]
	items = [E('item', E('label', '$LOCALIZE[%d]' % s), E('onclick', 'Dialog.Close(1101,true)'), E('onclick', action),
	           vis(is_(c) + (' + ' + cond if cond else ''))) for c, s, action, cond in entries]
	W, R, top = WIDE_W, 80, 184  # where the panels it opens have theirs
	return E('window', E('defaultcontrol', 9000, always='true'), column_opening(),
	         E('onunload', 'ClearProperty(lumen.menu,home)'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         E('controls', veil('!' + FULLSCREEN), veil_side(FULLSCREEN), column(
	           column_title(48, None, '$VAR[L_MenuHeading]', W),
	           control('list', *box(0, top, W, 7 * R), E('orientation', 'vertical'), E('onup', 9000), E('ondown', 9000), E('scrolltime', 200),
	                   *rows(9000, W, R, 'plain'), E('content', *items), id=9000), x=WIDE_X)),
	         type='dialog', id='1101')


# --- Custom_1103_LumenMenu.xml: the gear menu ----------------------------------------------------------------------

def round_button(id, icon, cond, *more, size=76, drawn=44):
	"""A round button of the gear menu: its icon is a radiobutton's radio picture, which goes dark with the focus."""
	glyphs = [E('textureradio%s%s' % (state, when), 'lumen/menu_%s.png' % icon, colordiffuse=colour)
	          for state in ('on', 'off') for when, colour in (('focus', 'lumen_focus_text'), ('nofocus', 'lumen_text'))]
	return control('radiobutton', E('width', size), E('height', size), E('label', ''), E('texturefocus', 'lumen/disc.png', colordiffuse='lumen_focus'),
	               E('texturenofocus', 'lumen/disc.png', colordiffuse='lumen_button'), *glyphs, E('radioposx', (size - drawn) // 2),
	               E('radioposy', (size - drawn) // 2), E('radiowidth', drawn), E('radioheight', drawn), *more, vis(cond), id=id)


def gear_menu():
	"""Custom_1103_LumenMenu.xml: the gear menu, under the gear of Home's top bar, which stays lit while it is open. The skin's
	own, so it opens at once: run by the plugin it waited for a Python start, seconds on the box while Lumen's service refreshed
	rows. Lumen's own actions still run plugin.video.lumen, after the choice. List 3: the settings (Lumen's are the first row of posters there) and
	Lumen's actions, with how things are on the right (lumen.refreshed: the service, lumen/refresh.py publish_refreshed). Buttons
	in 9001: what stops or starts something. CoreELEC (it ships service.coreelec.settings) starts Kodi again when it quits, so
	there quitting is a restart, and the device's own follow (each only where Kodi can). Each closes the menu at once (force)
	before its action: ReloadSkin under an open custom dialog once crashed Kodi."""
	box_ = 'System.HasAddon(service.coreelec.settings)'
	plugin = '$VAR[L_Run]action=%s)'
	close = E('onclick', 'Dialog.Close(1103,true)')
	entries = [(5, 'sliders', 'ActivateWindow(Settings)', None),
	           (31690, 'refresh', plugin % 'refresh_now', '$INFO[Window(Home).Property(lumen.refreshed)]'),
	           (31691, 'upload', plugin % 'send_history', None),
	           (31914, 'gauge', plugin % 'display_mode', '$VAR[L_PerformanceNow]')]
	items = [E('item', E('label', '$LOCALIZE[%d]' % text), E('label2', now) if now else None,
	           E('property', 'lumen/menu_%s.png' % icon, name='lumen.icon'), close, E('onclick', action))
	         for text, icon, action, now in entries]
	stops = [(31693, 'reload', 'ReloadSkin()', None),
	         (31695, 'exit', 'Quit()', box_),
	         (31694, 'exit', 'Quit()', '!' + box_),
	         (31696, 'restart', 'Reboot()', box_ + ' + System.CanReboot'),
	         (31697, 'moon', 'Suspend()', box_ + ' + System.CanSuspend'),
	         (31698, 'power', 'Powerdown()', box_ + ' + System.CanPowerDown')]
	W, R, top = 640, 80, 140
	slot, size = W // 5, 76  # five on the box: a button in the middle of each fifth, its name under it in one or two lines
	below = top + len(items) * R + 36
	back = E('onup', 'SetFocus(3,%d,absolute)' % (len(items) - 1)), E('ondown', 'SetFocus(3,0,absolute)')  # to the nearest row
	return E('window', E('defaultcontrol', 3, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'), column_opening(),
	         E('onload', 'SetFocus(3,0,absolute)'),  # from the top each time, as a select dialog does
	         E('controls', veil(),
	           # Home's gear and clock, where they are there, above the dark: tools/build_home.py
	           image(1816, 40, 64, 64, 'lumen/disc.png', 'FFEADBC0'),
	           image(1822, 46, 52, 52, 'lumen/menu_gear.png', 'FF141418'),
	           label(1430, 40, 350, 64, 'L_Clock', 'B3FFFFFF', '$INFO[System.Time]', None, 'right', vis('!Skin.HasSetting(lumen_no_clock)')),
	           column(
	             control('list', *box(0, top, W, len(items) * R), E('orientation', 'vertical'), E('onup', 9001), E('ondown', 9001),
	                     E('scrolltime', 200, tween='cubic', easing='out'), *rows(3, W, R, 'entry'), E('content', *items), id=3),
	             control('grouplist', *box((slot - size) // 2, below, W, size), E('orientation', 'horizontal'), E('itemgap', slot - size),
	                     *back, *[round_button(9010 + i, icon, cond, close, E('onclick', action))
	                                          for i, (_, icon, action, cond) in enumerate(stops)], id=9001),
	             control('grouplist', *box(8, below + size + 8, W, 64), E('orientation', 'horizontal'), E('itemgap', 16),
	                     *[control('label', E('width', slot - 16), E('height', 64), E('font', 'L_Small'), E('textcolor', 'lumen_text_dim'),
	                               E('align', 'center'), E('wrapmultiline', 'true'), E('label', '$LOCALIZE[%d]' % text), vis(cond))
	                       for text, _, _, cond in stops]),
	             x=SCREEN_W - 40 - W, start='0,-24', time=180)),
	         type='dialog', id='1103')


def gear_menu_vars():
	return [E('variable', E('value', '$LOCALIZE[31916]', condition=LITE), E('value', '$LOCALIZE[31917]'), name='L_PerformanceNow')]


# --- Custom_1156_LumenCardMenu.xml: a card's menu ---------------------------------------------------------------

def card_menu():
	"""Custom_1156_LumenCardMenu.xml: a movie's, show's or episode's menu, opened by a card's click or long press when
	Lumen settings > General say Menu (Includes_Lumen.xml: L_RowClick). The card's click filled the info pages'
	Home properties (lumen.movie.* / lumen.show.* / lumen.ep.*) and lumen.card.* (key, media, cw, dl, percent); on
	load plugin.video.lumen (lumen/cardmenu.py, action=card_state) reads what the card doesn't carry (My List,
	watched, download, a show's next episode) and sets lumen.card.loaded to the key: the rows that need it show
	then. The actions are the info pages' own. Every item closes the menu first (force, as the gear menu does)."""
	home = 'Window(Home).Property(%s)'.__mod__
	prop = lambda name: '$INFO[Window(Home).Property(%s)]' % name
	is_ = lambda name, value: 'String.IsEqual(%s,%s)' % (home(name), value)
	empty = lambda name: 'String.IsEmpty(%s)' % home(name)
	mv, tv, ep = is_('lumen.card.media', 'movie'), is_('lumen.card.media', 'tvshow'), is_('lumen.card.media', 'episode')
	loaded = 'String.IsEqual(%s,%s)' % (home('lumen.card.loaded'), home('lumen.card.key'))
	plugin = '$VAR[L_Run]action=%s)'
	dl_on = '!' + empty('lumen.dl.enabled')
	done = is_('lumen.card.dl', 'done')  # the card's badge: known before the state is read
	ep_args = 'tmdb_id=%s&season=%s&episode=%s' % (prop('lumen.show.id'), prop('lumen.ep.season'), prop('lumen.ep.number'))
	ep_dl_id = 'episode:%s:%s:%s' % (prop('lumen.show.id'), prop('lumen.ep.season'), prop('lumen.ep.number'))
	per = {  # what differs between a movie and an episode: (prefix of its properties, media for the plugin, its args, card condition)
		'movie': ('lumen.movie', 'movie', 'tmdb_id=%s' % prop('lumen.movie.id'), mv),
		'episode': ('lumen.ep', 'episode', ep_args, ep)}
	entries = []  # (label, icon, [(condition or None, action)], visible)

	# Play / Resume, as the info pages' Play: a downloaded title plays its file
	entries.append(('$VAR[L_MovieVerb]%s' % '$INFO[Window(Home).Property(lumen.movie.percent),  ·  ,% $LOCALIZE[31808]]', 'play',
	                [(None, 'ClearProperty(lumen.dl.mode,home)'),
	                 (done, plugin % ('dl_play&id=movie:%s&percent=%s' % (prop('lumen.movie.id'), prop('lumen.movie.percent')))),
	                 ('!' + done, 'PlayMedia($ESCINFO[Window(Home).Property(lumen.movie.path)])')], mv))
	entries.append(('$VAR[L_EpVerb] %s' % prop('lumen.ep.code'), 'play',
	                [(None, 'ClearProperty(lumen.dl.mode,home)'),
	                 (done, plugin % ('dl_play&id=%s&percent=' % ep_dl_id)),
	                 ('!' + done, 'PlayMedia($ESCINFO[Window(Home).Property(lumen.ep.path)])')], ep))
	# a show: the episode its page's Play offers, once lumen/cardmenu.py knows it ("Play" until then, so the rows
	# don't move under the cursor; chosen before, the plugin finds the episode itself)
	entries.append(('$VAR[L_ShowPlayLabel]', 'play',
	                [(None, 'ClearProperty(lumen.dl.mode,home)'),
	                 ('!' + empty('lumen.show.next_path'), 'PlayMedia($ESCINFO[Window(Home).Property(lumen.show.next_path)])'),
	                 (empty('lumen.show.next_path'), plugin % ('play_show&tmdb_id=%s' % prop('lumen.show.id')))], tv))
	# Play from the beginning: past POV's "Resume from…?" question (lumen/cardmenu.py play_start)
	for kind, (pre, media, args, cond) in per.items():
		dl_id = 'movie:%s' % prop('lumen.movie.id') if kind == 'movie' else ep_dl_id
		entries.append(('$LOCALIZE[31880]', 'reload',
		                [(done, plugin % ('play_start&media=%s&%s&dl_id=%s' % (media, args, dl_id))),
		                 ('!' + done, plugin % ('play_start&media=%s&%s' % (media, args)))],
		                cond + ' + Integer.IsGreater(%s,0)' % home('lumen.card.percent')))
	# the info pages; an episode's own page, and its show's
	entries.append(('$LOCALIZE[31881]', 'info', [(None, 'ActivateWindow(1154)')], mv))
	entries.append(('$LOCALIZE[31881]', 'info', [(None, 'ActivateWindow(1150)')], tv))
	entries.append(('$LOCALIZE[31882]', 'info', [(None, 'ActivateWindow(1155)')], ep))
	entries.append(('$LOCALIZE[31830]', 'tv', [(None, 'ActivateWindow(1150)')], ep))
	# My List: the movie, or the show (an episode's too)
	for inlist, cond, media, tmdb in (('lumen.movie.inlist', mv, 'movie', prop('lumen.movie.id')),
	                                  ('lumen.show.inlist', '[%s | %s]' % (tv, ep), 'tv', prop('lumen.show.id'))):
		action = [(None, plugin % ('mylist&media=%s&tmdb_id=%s' % (media, tmdb)))]
		entries.append(('$LOCALIZE[31883]', 'plus', action, '%s + %s + %s' % (cond, loaded, empty(inlist))))
		entries.append(('$LOCALIZE[31884]', 'check', action, '%s + %s + !%s' % (cond, loaded, empty(inlist))))
	# watched
	entries.append(('$VAR[L_MovieWatchedLabel]', 'check',
	                [(None, plugin % ('mark&media=movie&tmdb_id=%s&year=%s' % (prop('lumen.movie.id'), prop('lumen.movie.year'))))],
	                '%s + %s' % (mv, loaded)))
	entries.append(('$VAR[L_EpisodeWatchedLabel]', 'check', [(None, plugin % ('mark&media=episode&' + ep_args))],
	                '%s + %s' % (ep, loaded)))
	# downloads, as the info pages offer them (lumen/downloads.py publish_state)
	for kind, (pre, media, args, cond) in per.items():
		state = pre + '.dl_state'
		dl_id = prop(pre + '.dl_id')
		at = '%s + %s' % (cond, loaded)
		entries.append(('$LOCALIZE[31826]', 'download', [(None, plugin % ('dl_start&media=%s&%s' % (media, args)))],
		                '%s + %s + [%s | %s]' % (at, dl_on, empty(state), is_(state, 'failed'))))
		entries.append(('$LOCALIZE[31885]', 'stop', [(None, plugin % ('dl_cancel&id=' + dl_id))],
		                '%s + [%s | %s]' % (at, is_(state, 'downloading'), is_(state, 'queued'))))
		entries.append(('$LOCALIZE[31825]', 'search', [(None, 'ClearProperty(lumen.dl.mode,home)'),
		                                                (None, 'PlayMedia($ESCINFO[Window(Home).Property(%s.path)])' % pre)],
		                '%s + %s' % (at, is_(state, 'done'))))
		entries.append(('$LOCALIZE[31828]', 'subs', [(None, plugin % ('subs_retry&id=' + dl_id))],
		                '%s + %s + [%s | %s]' % (at, is_(state, 'done'), is_(pre + '.subs_state', 'partial'), is_(pre + '.subs_state', 'none'))))
		entries.append(('$LOCALIZE[31827]', 'trash', [(None, plugin % ('dl_cancel&id=' + dl_id))],
		                '%s + %s' % (at, is_(state, 'done'))))
	# More like this: the full-list page (Custom_1153) on TMDb's recommendations
	for cond, media, tmdb in ((mv, 'movie', prop('lumen.movie.id')), ('[%s | %s]' % (tv, ep), 'tv', prop('lumen.show.id'))):
		entries.append(('$LOCALIZE[31886]', 'stack',
		                [(None, 'SetProperty(lumen.list.title,$ESCVAR[L_CardSimilarTitle],home)'),
		                 (None, 'SetProperty(lumen.list.query,action=similar&media=%s&tmdb_id=%s,home)' % (media, tmdb)),
		                 (None, 'ActivateWindow(1153)')], cond))
	# Remove from Continue Watching (a card of that row)
	for cond, media, tmdb in ((mv, 'movie', prop('lumen.movie.id')), ('[%s | %s]' % (tv, ep), 'tv', prop('lumen.show.id'))):
		entries.append(('$LOCALIZE[31887]', 'clock', [(None, plugin % ('cw_hide&media=%s&tmdb_id=%s' % (media, tmdb)))],
		                '%s + !%s' % (cond, empty('lumen.card.cw'))))

	items = [E('item', E('label', text), E('property', 'lumen/menu_%s.png' % icon, name='lumen.icon'),
	           E('onclick', 'Dialog.Close(1156,true)'),
	           *[E('onclick', action, condition=c) if c else E('onclick', action) for c, action in actions], vis(cond))
	         for text, icon, actions, cond in entries]
	W, top, R, N = 760, 116, 76, 10
	variants = [(cond, top + n * R + 40) for n, cond in counts(3, N, least=1)]
	lst = control('list', *box(28, top, W - 56, N * R), E('orientation', 'vertical'), E('onup', 3), E('ondown', 3),
	              E('scrolltime', 200, tween='cubic', easing='out'), *rows(3, W - 56, R, 'menu'), E('content', *items), id=3)
	load = plugin % ('card_state&media=%s&tmdb_id=%s&season=%s&episode=%s&key=%s' % (
		prop('lumen.card.media'), '$VAR[L_CardTmdb]', prop('lumen.ep.season'), prop('lumen.ep.number'), prop('lumen.card.key')))
	return E('window', E('defaultcontrol', 3, always='true'), E('include', 'L_DialogOpen'),
	         E('onload', 'SetFocus(3,0,absolute)'), E('onload', load),
	         E('controls', E('include', 'L_Dim'),
	           fitted((SCREEN_W - W) // 2, W, variants, [heading(48, 44, W - 96, None, '$VAR[L_CardMenuTitle]'), lst])),
	         type='dialog', id='1156')


CARD = ('ListItem.Property(tmdb_id) + [String.IsEqual(ListItem.Property(dbtype),movie) | '
        'String.IsEqual(ListItem.Property(dbtype),tvshow) | String.IsEqual(ListItem.Property(dbtype),episode)]')


def held_before(timer='lumen_let_go'):
	"""A long press that began before what is in front now was there: tools/build_foundation.py let_go_timers."""
	return 'Skin.TimerIsRunning(%s) + Integer.IsEqual(Skin.TimerElapsedSecs(%s),0)' % (timer, timer)


def key_window(id, *actions):
	"""Lumen's keymap (plugin.video.lumen lumen/longpress.py) opens this empty dialog for a key that a skin can't catch where it
	should do something of Lumen's, or that depends on something. Its load actions run at once, where a skin timer would see to it
	up to half a second later. It is not modal, as it has a <visible>, so the page keeps the keys; that is false, and so it closes
	with the next frame."""
	return E('window', E('visible', 'false'), *actions, type='dialog', id=id)


def card_key(id, means, action, unless=None):
	"""A key on a Lumen card: the menu key (1158), the Info key (1159), a long OK press (1160). It sends the card a Select, whose
	click (Includes_Lumen.xml L_RowClick) does what Window(Home).Property(lumen.longpress) says, 1 or info. On anything else, what
	the key does in Kodi."""
	when = lambda what: '%s + ![%s]' % (what, unless) if unless else what
	return key_window(id, E('onload', 'SetProperty(lumen.longpress,%s,home)' % means, condition=when(CARD)),
	                  E('onload', 'Action(Select)', condition=when(CARD)),
	                  E('onload', 'Action(%s)' % action, condition=when('![%s]' % CARD)),
	                  E('onload', 'ClearProperty(lumen.longpress,home)'))


def once_key(id, name, action):
	"""OK or Back where it works as it goes down, on the box: a remote can repeat a key before Kodi takes it for a held one, but the
	service says so (plugin.video.lumen lumen/heldkeys.py)."""
	return key_window(id, E('onload', 'Action(%s)' % action, condition='!String.IsEqual(Window(Home).Property(lumen.held),%s)' % name))


def card_menu_vars():
	card = lambda media: 'String.IsEqual(Window(Home).Property(lumen.card.media),%s)' % media
	show = '$INFO[Window(Home).Property(lumen.show.title)]'
	return [E('variable', E('value', '$INFO[Window(Home).Property(lumen.movie.title)]', condition=card('movie')),
	          E('value', show + '$INFO[Window(Home).Property(lumen.ep.code),  [COLOR lumen_text_dim],[/COLOR]]', condition=card('episode')),
	          E('value', show), name='L_CardMenuTitle'),
	        E('variable', E('value', '$INFO[Window(Home).Property(lumen.movie.id)]', condition=card('movie')),
	          E('value', '$INFO[Window(Home).Property(lumen.show.id)]'), name='L_CardTmdb'),
	        E('variable', E('value', '$LOCALIZE[31886]: $INFO[Window(Home).Property(lumen.movie.title)]', condition=card('movie')),
	          E('value', '$LOCALIZE[31886]: ' + show), name='L_CardSimilarTitle')]


def settings_list_vars():
	return [E('variable', E('value', '$LOCALIZE[5]', condition='String.IsEqual(Window(Home).Property(lumen.menu),osd)'),
	          E('value', '$LOCALIZE[36501]', condition='String.IsEqual(Window(Home).Property(lumen.menu),3d)'),
	          E('value', '$LOCALIZE[15016]', condition='String.IsEqual(Window(Home).Property(lumen.menu),games)'),
	          name='L_MenuHeading')]


if __name__ == '__main__':
	write('Includes_LumenPages.xml', E('includes', *category_vars(), *hub_vars(), *settings_list_vars(), *gear_menu_vars(), *addon_row_vars(), *card_menu_vars()), 'variables of the settings pages')
	for name, build, about in (
			('Settings.xml', settings_hub, 'the settings hub'),
			('SettingsCategory.xml', settings_category, "Kodi's settings sections"),
			('DialogSettings.xml', dialog_settings, 'the settings dialogs'),
			('DialogAddonSettings.xml', dialog_addon_settings, "an add-on's settings"),
			('SettingsProfile.xml', settings_profile, 'profiles'),
			('SettingsSystemInfo.xml', settings_system_info, 'system information'),
			('SettingsScreenCalibration.xml', screen_calibration, 'screen calibration'),
			('EventLog.xml', event_log, 'the event log'),
			('AddonBrowser.xml', addon_browser, 'the add-on browser'),
			('DialogAddonInfo.xml', dialog_addon_info, "an add-on's information"),
			('Custom_1101_SettingsList.xml', settings_list, "the player's settings menu"),
			('Custom_1103_LumenMenu.xml', gear_menu, 'the gear menu'),
			('Custom_1156_LumenCardMenu.xml', card_menu, "a card's menu"),
			('Custom_1158_LumenMenuKey.xml', lambda: card_key(1158, '1', 'ContextMenu'), 'the menu key on a card'),
			('Custom_1159_LumenInfoKey.xml', lambda: card_key(1159, 'info', 'Info'), 'the Info key on a card'),
			('Custom_1160_LumenHeldOK.xml', lambda: card_key(1160, '1', 'ContextMenu', held_before()), 'a long OK press on a card'),
			('Custom_1161_LumenBack.xml', lambda: once_key(1161, 'back', 'Back'), "Back, on the box: once, however long it is held"),
			('Custom_1162_LumenOK.xml', lambda: once_key(1162, 'ok', 'Select'), "OK, on the box: once, however long it is held"),
			('Custom_1163_LumenHeldStop.xml', lambda: key_window(1163, E('onload', 'Action(Stop)', condition='![%s]' % held_before('lumen_to_video'))),
			 'a long Back press on the video')):
		write(name, build(), about)
	print('ok')
