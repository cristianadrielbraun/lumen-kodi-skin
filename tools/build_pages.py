"""Generates Kodi's settings and add-on windows (rewrite phase 3) from Lumen's components: the settings hub, the
settings pages and dialogs, profiles and the login screen, the file manager, system information, screen calibration, the event log, the add-on browser and
add-on information, and the player's settings menu (Custom_1101). Run: python3 tools/build_pages.py

Like build_dialogs.py (whose helpers it uses), every window is written from Kodi's interface: its XML file name and
the control ids Kodi's code fills and reads, noted in each function's docstring with the source file they come from
(github.com/xbmc/xbmc, branches Omega for Kodi 21 and master for Kodi 22; the ids are the same in both).

The settings' first page is built as Home is (rows of posters, the focused one's name and text above them) and a section as a
show's page (the name, a text, the categories in a line, the rows under them); each section has a drawing (setting_art.py).
"""
import math

from build_dialogs import (BUILT, RELOAD, IS_BUILT, UPDATED, builds, E, write, control, child, box, include, item_icon, is_pov, POV_PICTURE, moving, tells_folder, folder_way, new_folder, AT_FIRST, ADDONS_AT, FOLDER_IN, FOLDER_BY, use, use_if, vis, label, image, beam, pill, heading, nav,
                           button, pill_button, buttons_row, anim, effect, fitted, counts, around, rows, column,
                           column_opening, column_title, veil, veil_side, goes_first, dusk_window, height as height_of, heading_height, copies, ink_clocks, far_clocks, in_place, shade, WIDE_X, WIDE_W, LITE, SCREEN_W, SCREEN_H)
from setting_art import DISC_BOX, LIT_AT, LIT_BOX, OFF_BOX, SHADES
from setting_ways import BEND, DISC_R, GO, LIGHTS as LIFT_FROM, PARTS, STEP, STEPS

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


SETTING_ROWS = (7, 8, 9, 12, 13, 15)  # the templates that are rows
# The first row that can have the focus is on it and there is a heading over it (Kodi numbers what it copies from -80 on). Kodi's own count of
# the rows in sight only says so once the page has scrolled back to its top, and the light would go up a row and down again
UNDER_TITLE = 'Integer.IsEqual(Container(5).CurrentItem,1) + Control.IsVisible(-80) + !Control.HasFocus(-80)'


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
		# the lines between groups in Lite only: the light that glides from row to row needs everything among them as high as they are, so a
		# group starts with the room over its title there
		control('image', E('width', width), E('height', 24), E('texture', 'lumen/separator.png', colordiffuse='lumen_soft'), vis(LITE), id=11),
		control('edit', *row_look(width), INVALID, id=12),
		# the slider takes up to a third of the row; the label stops short of the value Kodi draws left of the slider
		control('sliderex', *row_look(width), E('sliderwidth', slider), E('sliderheight', 40),
		        E('textwidth', width - 2 * 36 - slider - value),
		        E('texturesliderbar', 'lumen/slider_bar.png', border='8,0,8,0', colordiffuse='FF6E6E76'),
		        E('texturesliderbardisabled', 'lumen/slider_bar.png', border='8,0,8,0', colordiffuse='lumen_disabled'),
		        E('textureslidernib', 'lumen/osd_nib.png', colordiffuse='lumen_text'),
		        E('textureslidernibfocus', 'lumen/osd_nib.png', colordiffuse='lumen_focus_text'), id=13),
		# caps: small capitals, as a card's group titles (L_Caps)
		control('label', E('width', width), *heading_height(ROW, title_h), E('font', 'L_Caps' if caps else 'L_Meta'),
		        E('textcolor', '80FFFFFF' if caps else 'lumen_text_dim'), E('textoffsetx', 36), id=14),
		control('colorbutton', *row_look(width), E('colorwidth', 40), E('colorheight', 40), E('colorposx', width - 36 - 40),
		        E('colorposy', (ROW - 40) // 2), E('texturecolormask', 'lumen/swatch.png'),
		        E('texturecolordisabledmask', 'lumen/swatch.png', colordiffuse='lumen_disabled'), id=15),
	]


SECTIONS = {'systemsettings': 'system', 'servicesettings': 'services', 'pvrsettings': 'tv', 'playersettings': 'player',
            'mediasettings': 'media', 'interfacesettings': 'interface', 'gamesettings': 'games'}  # Kodi's windows: their drawings


IN_ROWS = 'ControlGroup(5).HasFocus() | ControlGroup(9001).HasFocus() | ControlGroup(9002).HasFocus()'
# not ControlGroup(3).HasFocus(): Kodi gives the current category's button the focus too, so that is always true
IN_TABS = '![%s]' % IN_ROWS
KODI_ROWS = ('ControlGroup(5).HasFocus()', lambda n: 'Integer.IsGreater(Container(5).Position,%d)' % (n - 1) + (' | [%s]' % UNDER_TITLE if n == 1 else ''))  # for tab_line


def category_vars():
	return [E('variable', *[E('value', 'lumen/settings/%s_art.png' % art, condition='Window.IsActive(%s)' % window)
	                        for window, art in SECTIONS.items()], name='L_SectionArt'),
	        # Kodi leaves the current category's button the focus: in the rows its name is white, once the light has left it
	        E('variable', E('value', 'lumen_text', condition='[%s] + [%s | Control.IsVisible(77002)]' % (IN_ROWS, LITE)),
	          E('value', shade(2, (255, 255, 255)), condition='[%s] + Control.IsVisible(77001)' % IN_ROWS),
	          E('value', 'lumen_focus_text', condition=IN_ROWS), E('value', '$VAR[L_InkTab]'), name='L_CategoryNow')]


def help_text(id, x, y, w, h):
	"""The focused setting's help: L_Meta lines 30 apart, the ink of each from 9 to 32 px below its top, so h is
	whole lines plus 6 (no part of a next line shows while it scrolls). Longer text scrolls up a line at a time."""
	return control('textbox', *box(x, y, w, h), E('font', 'L_Meta'), E('textcolor', 'lumen_text_dim'),
	               E('autoscroll', '!System.IdleTime(60)', delay='4000', time='1500', repeat='6000'), id=id)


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

# Its rows: (name, [(section, name, window, its first tab's place in Lumen's settings page or None, description, condition)]). A section's
# name is its drawing's too (setting_art.py). The descriptions are Lumen's own: Kodi has one for a few sections only.
# Lumen's sections are all one window (build_settings.py), which shows the tabs of the one POSTER names: this page writes it
LUMEN_PILLS = 9020  # the buttons of that window's tabs, every section's, in the order of its TABS
POSTER = 'lumen.settings'  # Home property: general, home...; empty while this page is open
OF_DOWNLOADS = '!String.IsEmpty(Window(Home).Property(lumen.dl.available))'
HUB = (
	('Lumen', (
		('general', 31900, 'skinsettings', 0, 31169, None),
		('home', 31168, 'skinsettings', 3, 31170, None),
		('appearance', 31750, 'skinsettings', 6, 31058, None),
		('playback', 31903, 'skinsettings', 8, 31061, None),
		('subtitles', 31950, 'skinsettings', 12, 31063, None),
		('downloads', 31904, 'skinsettings', 14, 31064, OF_DOWNLOADS))),
	('Kodi', (
		('player', 14200, 'playersettings', None, 31066, None),
		('media', 14211, 'mediasettings', None, 31067, None),
		('interface', 14206, 'interfacesettings', None, 31068, None),
		('system', 13000, 'systemsettings', None, 31069, None),
		('services', 14036, 'servicesettings', None, 31070, None),
		('tv', 19020, 'pvrsettings', None, 31071, None),
		('games', 15016, 'gamesettings', None, 31072, None))),
	('$LOCALIZE[31054]', (
		('addons', 24001, 'addonbrowser,$VAR[L_AddonsAt],return', None, 31073, None),  # its first page (AT_FIRST): Kodi would open the folder it was left in
		('files', 744, 'filemanager', None, 31074, None),
		('profiles', 13200, 'profiles', None, 31075, None),
		('sysinfo', 31055, 'systeminfo', None, 31076, None),
		('eventlog', 14111, 'eventlog', None, 31077, 'System.GetBool(eventlog.enabled)'))),
)
DOT = '  •  '


def loc(*ids):
	"""Lumen's or Kodi's words, one after another."""
	return ' '.join('$LOCALIZE[%d]' % i for i in ids)


# What the first page says a section is set to now: {section: [(condition, text)]}, the first that holds. Kodi's own sections are
# written by Lumen's service (plugin.video.lumen lumen/kodivalues.py): a skin can't ask Kodi for most of those values
is_set = lambda name, value: 'String.IsEqual(Skin.String(%s),%s)' % (name, value)
DL = 'Window(Home).Property(lumen.dl.enabled)'
# words that depend on one setting: {variable: [(condition, text)]}
HUB_WORDS = {
	'L_HubSpeed': [(LITE, loc(31188)), (None, loc(31187))],
	'L_HubMDBList': [('String.IsEqual(Window(Home).Property(lumen.mdblist),in)', loc(31189)), ('String.IsEqual(Window(Home).Property(lumen.mdblist),out)', loc(31190))],
	'L_HubRowSize': [(LITE + ' | ' + is_set('lumen_row_size', 20), '20'), (None, '40')],  # Automatic: 40 (lumen/config.py row_size)
	'L_HubSurprise': [('Skin.HasSetting(lumen_no_surprise)', loc(31193)), (None, loc(31192))],
	'L_HubCorners': [(is_set('lumen_corners', 'soft'), loc(31195)), (is_set('lumen_corners', 'square'), loc(31196)), (None, loc(31194))],
	'L_HubBackdrop': [(is_set('lumen_backdrop', 'card'), loc(31199)), (is_set('lumen_backdrop', 'small') + ' | ' + LITE, loc(31198)), (None, loc(31197))],
	'L_HubClock': [('Skin.HasSetting(lumen_no_clock)', loc(31201)), (None, loc(31200))],
	'L_HubAhead': [('Skin.HasSetting(lumen_precheck_off) | ' + LITE, loc(31081)), (None, loc(31080))],
	'L_HubSkip': [('Skin.HasSetting(lumen_skip_off)', loc(31203)), (None, loc(31202))],
	'L_HubUpNext': [('Skin.HasSetting(lumen_upnext_off)', loc(31205)), (None, loc(31204))],
	'L_HubTogether': [(is_set('lumen_dl_concurrent', 2), loc(31208)), (is_set('lumen_dl_concurrent', 3), loc(31209)), (None, loc(31207))],
	'L_HubPause': [('Skin.HasSetting(lumen_dl_keep_playing)', loc(31211)), (None, loc(31210))],
}
HUB_VALUES = {
	'general': [(None, '$VAR[LumenLanguageName]' + DOT + loc(31186) + ' $VAR[LumenSetting801]' + DOT + '$VAR[L_HubSpeed]')],
	'home': [(None, '$VAR[L_HubMDBList,,%s]' % DOT + '$VAR[L_HubRowSize] ' + loc(31191) + DOT + '$VAR[L_HubSurprise]')],
	'appearance': [(None, '$VAR[L_HubCorners]' + DOT + '$VAR[L_HubBackdrop]' + DOT + '$VAR[L_HubClock]')],
	'playback': [(None, '$VAR[L_HubAhead]' + DOT + '$VAR[L_HubSkip]' + DOT + '$VAR[L_HubUpNext]')],
	'subtitles': [(None, '$VAR[LumenSetting843]$INFO[Skin.String(lumen_subsites_label),%s]' % DOT)],
	'downloads': [('String.IsEmpty(%s)' % DL, loc(31084)), (None, loc(31206) + DOT + '$VAR[L_HubTogether]' + DOT + '$VAR[L_HubPause]')],
	'addons': [('Integer.IsGreater(System.AddonUpdateCount,0)', '$LOCALIZE[31082]: $INFO[System.AddonUpdateCount]'), (None, '$LOCALIZE[31083]')],
	'files': [(None, '$INFO[System.FreeSpace]')],
	'profiles': [(None, '$INFO[System.ProfileName]')],
	'sysinfo': [(None, 'Kodi $INFO[System.BuildVersionShort]$INFO[System.Uptime,%s$LOCALIZE[12390]: ]' % DOT)],
	**{k: [(None, '$INFO[Window(Home).Property(lumen.kodi.%s)]' % k)] for k in ('player', 'media', 'interface', 'system', 'services', 'tv', 'games')},
}
CLOCK = label(1380, 48, 500, 40, 'L_Clock', 'lumen_text_dim', '$INFO[System.Time]', None, 'right', vis('!Skin.HasSetting(lumen_no_clock)'))
ART = 1130, 84, 640  # a page's large drawing, at its top right: left, top, size
OTHERS, DARKER = 'D0FFFFFF', '2F000000'  # the posters without the focus, and the black over one that makes it as dark
HUB_TOP, HUB_ROW = 520, 440  # as Home's: tools/build_home.py ROWS_TOP, ROW_HEIGHT
HUB_PEEK = SCREEN_H - HUB_TOP - HUB_ROW  # the top of the next row, under the focused one: Home's PEEK


def hub_vars():
	"""L_HubValues1..3: how the section focused in a row is set; L_HubPoster1..3: that section's poster, bright or not."""
	out = [E('variable', *[E('value', text, condition=c) for c, text in words], name=name) for name, words in HUB_WORDS.items()]
	for n, (_, items) in enumerate(HUB):
		values = []
		for key, *_ in items:
			here = 'String.IsEqual(Container(%d).ListItem.Property(key),%s)' % (9001 + n, key)
			values += [E('value', text, condition=here + (' + [%s]' % c if c else '')) for c, text in HUB_VALUES.get(key, ())]
		# the poster a row left off at: as bright as the others while the focus is in another row
		out.append(E('variable', E('value', 'FFFFFFFF', condition='Control.HasFocus(%d)' % (9001 + n)), E('value', OTHERS), name='L_HubPoster%d' % (n + 1)))
		out.append(E('variable', *values, name='L_HubValues%d' % (n + 1)))
		out += [E('variable', *[E('value', text, condition=c) for c, text in HUB_VALUES.get(key, ())] or [E('value')], name='L_HubValue_' + key) for key, *_ in items]
	return out


def moves(kind, end, condition, start=None, time='280', tween='cubic'):
	"""A part of a page that moves or fades while a condition holds; at once in Lite (1 ms: Kodi never ends one of 0). When the condition
	ends Kodi plays it backwards, so one that eases out starts slowly on its way back: tween None (an even speed) is the same both ways."""
	step = lambda time, on: anim('Conditional', effect(kind, start or ('0,0' if kind == 'slide' else '100'), end, time, tween=tween, easing=tween and 'out'),
	                             condition='[%s] + %s' % (condition, on))
	return [step(time, '!' + LITE), step('1', LITE)]


def background():
	"""The page under the settings, the library and the TV: black, with Lumen's light at its right (make_textures.py glow_page)."""
	return image(0, 0, SCREEN_W, SCREEN_H, 'lumen/glow_page.png')


# How the settings move (not in Lite): what is new comes from the side the focus went to, and a section opens as if one went into its
# poster: its drawing, its name and the light behind them slide to their places there, and back again. All of it eases as the ring does.
# Both hold only while Kodi prepares the page (from_there). Kodi itself remembers the window before for as long as the page is open, except after
# Back: so each of these pages fills OPENS as it closes, and empties it as it opens.
OPENS = 'lumen.settings.opens'
OPENING = '!String.IsEmpty(Window(Home).Property(%s))' % OPENS
FROM_HUB = 'Window.Previous(settings) + ' + OPENING
FROM_SECTION = '[%s] + %s' % (' | '.join('Window.Previous(%s)' % window for window in (
	'skinsettings', *SECTIONS, 'addonbrowser', 'filemanager', 'profiles', 'systeminfo', 'eventlog')), OPENING)
CARRY = '320'  # how long that takes


def from_there(where, *effects):
	"""effects, as the page opens from the one where says (FROM_HUB, FROM_SECTION or a part of them). Not a WindowOpen animation: Kodi counts those from
	before it loads the page, so on a slow box, or with a page that takes long to load, most of it was over at the first picture. Instead the page
	is made as the effects start, by a Conditional animation that is already done when the page opens; where stops being true once it has been drawn, and
	Kodi plays it backwards, from then on. So each effect is written the other way round: its end first, its delay counted from the end of them all, and
	what eases out easing in. It also leaves the control free to have the focus meanwhile, whatever the delays."""
	effects = [e for e in effects if e is not None]
	ends = lambda e: int(e.attrs.get('delay', 0)) + int(e.attrs['time'])
	whole, back = max(map(ends, effects)), []
	if min(int(e.attrs.get('delay', 0)) for e in effects):  # Kodi would leave out what comes before the first one
		back.append(effect('fade', '100', '100', str(whole)))
	for e in effects:
		more = {k: v for k, v in e.attrs.items() if k not in ('type', 'start', 'end', 'time', 'delay', 'easing')}
		assert ('tween' in e.attrs) == ('easing' in e.attrs), e.attrs
		if 'easing' in e.attrs:
			more['easing'] = {'in': 'out', 'out': 'in', 'inout': 'inout'}[e.attrs['easing']]
		if whole > ends(e):
			more['delay'] = str(whole - ends(e))
		back.append(effect(e.attrs['type'], e.attrs['end'], e.attrs['start'], e.attrs['time'], **more))
	return anim('Conditional', *back, condition=where)


def settled(end):
	"""One more effect for a part with texts that has faded in before it is in its place: it is all but opaque until then. Kodi keeps a text as it first drew
	it in that colour and moves it by whole pixels from there, so one that had its full colour on the way would stay a pixel off."""
	return effect('fade', '99', '100', '1', delay=str(end + 20))


def carried(x, y, where):
	"""Slides here from x, y further when the page opens from the one where says."""
	return from_there('[%s] + !%s' % (where, LITE), effect('slide', '%d,%d' % (x, y), '0,0', CARRY, tween='cubic', easing='out'))


def arrives(where, *controls, spread=False, after=None):
	"""The rest of such a page: fades in as it rises a little; after: that late. spread: rows, the lower the longer their way, so that they open out."""
	def rise():
		wider = effect('zoom', '100,112', '100', FLIGHT, center='40,%d' % ROWS_Y, tween='cubic', easing='out') if spread else None
		wait = {'delay': str(after)} if after else {}
		return from_there('[%s] + !%s' % (where, LITE), effect('fade', '0', '100', '200', **wait), effect('slide', '0,28', '0,0', FLIGHT if spread else '280', tween='cubic', easing='out', **wait), wider)
	out = []
	for c in controls:
		if c is None:
			continue
		if getattr(c, 'flies', False):  # it has its own way there (tab_line)
			out.append(c)
			continue
		if c.tag == 'control':
			c.children.append(rise())
			out.append(c)
		else:  # an include can't be given one
			out.append(control('group', rise(), c))
	return out


def page_opens(where):
	"""L_PageOpen, but for the pages where says: there each part moves by itself, and the drawing stays lit."""
	return use('L_SettingsOpen', other='![%s] + %s' % (where, NOT_BUILDING))  # nor for one that comes back from building Home (builds_home)


def light(places, *more, x, y):
	"""The light behind a section's drawing (drawn at x, y), around the lit part of it: [(section, condition or None: always)]. It glides from
	one to the next, evenly at both ends, so that turning back on the way doesn't make it jump. In Lite the page has one that never moves."""
	w, h, (cx, cy) = 1320, 1160, LIT_AT['general']  # most are in the middle
	fixed = [key for key, when in places if when is None]
	if fixed:
		cx, cy = LIT_AT[fixed[0]]
	steps = {}
	for key, when in places:
		by = LIT_AT[key][0] - cx, LIT_AT[key][1] - cy
		if when and by != (0, 0):
			steps.setdefault(by, []).append(when)
	return image(x + cx - w // 2, y + cy - h // 2, w, h, 'lumen/glow_light.png', None, None, None, *more,
	             *[anim('Conditional', effect('slide', '0,0', '%d,%d' % by, '420', tween='sine', easing='inout'), condition=' | '.join('[%s]' % c for c in when)) for by, when in steps.items()])


def lit_page(name, places, *more, under=None):
	"""A settings page's background: its light (light()), carried over from the first page. name: of the include that holds it; more: what else the light
	does; under: what is under it."""
	LIGHTS[name] = include(name, under, light(places, *more, carried(ART[0] - ART_X, ART[1] - ART_Y, FROM_HUB), x=ART_X, y=ART_Y))
	return stays(E('include', 'L_PageGlow', condition=LITE), E('include', name, condition='!' + LITE))


def stays(*controls):
	"""These don't leave with the rest of a section as it closes for Home (goes_home), which has them too and goes on with them."""
	for c in controls:
		c.stays = True
	return list(controls)


LIGHTS = {}  # {name: include}: lit_page()'s
ART_X, ART_Y = 1250, 60  # a section's drawing on its own page (art_above)


# Into a section and back: the row parts around the section's poster, whose light flies up and becomes the first tab's, and the rows come in a wave;
# back, the light flies from the tab or the row it was on to the poster, and the row closes around it. Kodi has one page at a time, and waits for
# a page that closes with an animation before it even loads the next one: so nothing waits, and each page draws for a moment what was on the
# other one (visiting). Not in Lite.
FLIGHT = '320'  # the light's, as long as the drawing's (CARRY)
GOING, COMING = 340, 440  # how long a section draws the first page's posters, and that one its own before its lists take over
LIGHT_AT = 'lumen.settings.light'  # Home property: where the light was in the section that closes: tab5.0, tab4.2, row.3; empty: on neither
CARD_X, CARD_Y, CARD_W, CARD_H = 34.5, 576, 231, 346.5  # the first poster of a row with the focus: it is drawn at 105 %


def of_section(window_is, window, key, at):
	"""window_is: Window.IsActive or Window.Previous; Lumen's sections are all one window."""
	return '%s(%s)' % (window_is, window) + (' + String.IsEqual(Window(Home).Property(%s),%s)' % (POSTER, key) if at is not None else '')


def sections_of(n, window_is):
	"""[(place in the row, condition)] of a row's sections."""
	return [(c, of_section(window_is, window.split(',')[0], key, at)) for c, (key, _, window, at, _, _) in enumerate(HUB[n][1])]


def came(n):
	"""Back from one of a row's sections."""
	return '[%s] + %s' % (' | '.join('[%s]' % when for _, when in sections_of(n, 'Window.Previous')), OPENING)


def visiting(where, *controls, time=None):
	"""What a page draws of the one before: there while it opens from the one where says, until GOING or COMING (or time) ms later, and never else."""
	return control('group', vis(where), anim('Hidden', effect('fade', '100', '100', str(time or (GOING if FROM_HUB in where else COMING)))), *controls)


def poster_as(key, title, here, ring=False):
	"""A poster of the first page in another control than its list: here: when it is drawn as with the focus. ring: also its ring."""
	picture = lambda kind, colour=None: control('image', *box(20, 20, 220, 330), E('texture', 'lumen/settings/%s%s.png' % (key, kind), diffuse='lumen/mask_poster.png', colordiffuse=colour))
	name = lambda colour: label(34, 280, 196, 40, 'L_SrcL1', colour, '$LOCALIZE[%d]' % title)
	return [control('group', vis('![%s]' % here), picture('', OTHERS), name(OTHERS)),
	        control('group', vis(here), anim('Conditional', effect('zoom', '100', '105', '1', center='130,100'), condition='!Skin.HasSetting(lumen_no_zoom)'),
	                picture('', 'FFFFFFFF'), picture('_on'), name('FFFFFFFF'), *([] if not ring else [image(10, 10, 240, 350, 'lumen/ring_poster.png')]))]


def parting(n, window_is, where, lit, back=False):
	"""A row's posters as the row parts around the one of the section, or closes around it: the further from it, the longer the way and the later.
	lit(c, condition): when the c-th is drawn as with the focus."""
	at, out = sections_of(n, window_is), []
	how = dict(tween='cubic', easing='out')
	for c, (key, title, _, _, _, cond) in enumerate(HUB[n][1]):
		moves_ = []
		for p, when in at:
			far, when = abs(c - p), '[%s] + %s' % (where, when)
			by, late = '%d,0' % ((40 + 26 * far) * (1 if c > p else -1)), str(12 * (far - 1)) if not back else str(20 + 24 * far)
			if not far:
				big = dict(center='%d,%d' % (20 + 248 * c + 130, HUB_TOP + 40 + 185), **how)
				moves_.append(from_there(when, effect('zoom', '112', '100', '300', **big), effect('fade', '0', '100', '140')) if back else
				              from_there(when, effect('zoom', '96.4', '112', '300', **big), effect('fade', '100', '0', '180')))  # it was pressed (Includes_Lumen.xml L_Pressed)
			elif back:
				moves_.append(from_there(when, effect('fade', '0', '100', '160', delay=late), effect('slide', by, '0,0', '270', delay=late, **how)))
			else:
				moves_.append(from_there(when, effect('fade', '100', '0', '140', delay=late), effect('slide', '0,0', by, '300', delay=late, **how)))
		out.append(control('group', *box(20 + 248 * c, HUB_TOP + 40, 248, 370), vis(cond), *moves_, *poster_as(key, title, lit(c, at[c][1]), not back)))
	return out


def left_behind(n):
	"""A section's page: what was on the first page and isn't here, on its way out. L_Leaves1..3: the row the section is in."""
	how = dict(tween='cubic', easing='out')
	gone = lambda time, *more: from_there(FROM_HUB, effect('fade', '100', '0', time), *more)
	up = lambda: gone('90', effect('slide', '0,0', '0,%d' % (TITLE_Y - 204), CARRY, **how))
	name = lambda n: E('label', HUB[n][0])
	below = []
	if n + 1 < len(HUB):  # as much of the next row as was in sight
		below = [control('group', *box(0, HUB_TOP + HUB_ROW), gone('140', effect('slide', '0,0', '0,60', '300', **how)), label(40, 0, 900, 40, 'L_Header', 'lumen_text', HUB[n + 1][0]),
		                 *[control('image', *box(40 + 248 * c, 60, 220, 330), E('texture', 'lumen/settings/%s.png' % key, diffuse='lumen/mask_poster.png', colordiffuse=OTHERS), vis(cond)) for c, (key, *_, cond) in enumerate(HUB[n + 1][1])])]
	return include('L_Leaves%d' % (n + 1), visiting(FROM_HUB,
		label(40, 314, 1080, 40, 'L_Meta', 'CCFFFFFF', '$VAR[L_HereValue]', None, None, up()),
		control('label', *box(40, 362, 860, 76), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('wrapmultiline', 'true'), E('label', '$VAR[L_HereAbout]'), up()),
		label(40, HUB_TOP, 900, 40, 'L_Header', 'lumen_text', HUB[n][0], None, None, gone('110')), *below,
		*parting(n, 'Window.IsActive', FROM_HUB, lambda c, here: here)))


def slides_off(where, delay=0):
	"""The black of wave(): it covers the rows while where holds, and then slides off them."""
	top, soft = ROWS_Y + 90, 300  # it starts under the page's drawing
	return visiting(where, control('group', *box(0, top), from_there(where, effect('slide', '0,0', '0,%d' % (SCREEN_H - top), str(GOING), tween='sine', easing='in', **({'delay': str(delay)} if delay else {}))),
		image(0, 0, 1296, soft, 'lumen/grad_bottom.png'), image(0, soft, 1296, SCREEN_H - top - soft, 'lumen/white.png', 'FF000000')), time=GOING + delay)


def wave():
	"""Over a section's rows, down to the page's end: black that slides off them, so that they come one after another. Kodi makes the rows of its own
	settings from one template, so they can't each have their own time."""
	return [include('L_Wave', slides_off(FROM_HUB)), include('L_WallWave', slides_off(WALL_LATE, WALL_WAIT))]  # the second: addon_browser()


def light_goes():
	"""The light between a poster and a tab or a row. L_LightIn4/5: a section's page, to its first tab; at0..: when it comes from the poster in that
	place. L_LightOut: the first page, from where the section left it (LIGHT_AT), and there the poster's ring takes over. It is two pictures, as a
	rounded one that is stretched has its corners stretched too: the poster's shape near the poster, the other's near the other."""
	how = dict(tween='cubic', easing='out')
	poster = lambda c: '%g,%d' % (CARD_X + 248 * c - 40, CARD_Y - PILLS_Y)
	widest = max(len(items) for _, items in HUB)

	def shape(w, h, own_w, own_h, texture, border, cond, out, *fades_):
		"""A picture at the tabs' place that goes from w0, h0 to w1, h1 in all, own_w and own_h being its own."""
		(w0, h0), (w1, h1) = ((w, h), (CARD_W, CARD_H)) if out else ((CARD_W, CARD_H), (w, h))
		scale = lambda x, y: '%.2f,%.2f' % (100 * x / own_w, 100 * y / own_h)
		return image(40, PILLS_Y, own_w, own_h, 'lumen/' + texture, 'lumen_focus', border, cond,
		             from_there(FROM_SECTION if out else FROM_HUB, effect('zoom', scale(w0, h0), scale(w1, h1), FLIGHT, center='40,%d' % PILLS_Y, **how), *fades_))
	as_poster = lambda w, h, *more: shape(w, h, CARD_W, CARD_H, 'mask_poster.png', None, *more)
	out = [include('L_LightIn%d' % places, visiting(FROM_HUB, control('group',
			*[from_there('%s + [$PARAM[at%d]]' % (FROM_HUB, c), effect('slide', poster(c), '0,0', FLIGHT, **how)) for c in range(widest)],
			as_poster(w, PILL_H, None, False, effect('fade', '0', '100', '110'), effect('fade', '100', '0', '40', delay='120')),
			shape(w, PILL_H, w, PILL_H, 'pill.png', '32', None, False, effect('fade', '0', '100', '50', delay='75')))),
		params={'at%d' % c: 'false' for c in range(widest)}) for places, w in TAB_PLACES.items()]
	was = 'Window(Home).Property(%s)' % LIGHT_AT
	from_place = lambda c: '[%s] + %s' % (' | '.join('[%s]' % when for n in range(len(HUB)) for p, when in sections_of(n, 'Window.Previous') if p == c), OPENING)
	starts = [('tab%d.%d' % (places, k), k * w, 0) for places, w in TAB_PLACES.items() for k in range(1, places)] + [('row.%d' % n, 0, ROWS_Y - PILLS_Y + n * SETTINGS_ROW) for n in range(ROWS_SEEN)]
	looks = [('tab%d.' % places, w, PILL_H, 'pill.png') for places, w in TAB_PLACES.items()] + [('row.', ROWS_W, ROW, 'list_pill.png')]
	of = lambda name: 'String.StartsWith(%s,%s)' % (was, name)
	out.append(include('L_LightOut', control('group',
		*[from_there(from_place(c), effect('slide', '0,0', poster(c), FLIGHT, **how)) for c in range(widest)],
		control('group', *[from_there('[%s] + String.IsEqual(%s,%s)' % (FROM_SECTION, was, name), effect('slide', '%d,%d' % (x, y), '0,0', FLIGHT, **how)) for name, x, y in starts],
			# fainter as it grows, or it would be a white flash
			*[control('group', from_there(FROM_SECTION, effect('fade', '100', '0', '170' if name == 'row.' else '190')),
				as_poster(w, h, of(name), True, effect('fade', '0', '100', '40', delay='30')), shape(w, h, w, h, texture, '32', of(name), True, effect('fade', '100', '0', '40', delay='60'))) for name, w, h, texture in looks]))))
	return out


def light_left(of, lit, *keys, wide=False, rows=None, also=None):
	"""A section's page writes where its light is as it closes (LIGHT_AT). As tab_line: of, lit, wide, rows. keys: section_page()'s."""
	put_ = lambda name, when: E('onunload', 'SetProperty(%s,%s,home)' % (LIGHT_AT, name), condition=' + '.join('[%s]' % c for c in (when, also) if c))
	out, last = section_page(), section_page(*keys)[len(section_page()):]
	for places, on in ([(4, None)] if wide else [(5, ENGLISH), (4, '!' + ENGLISH)]):
		out += [put_('tab%d.%d' % (places, k), '[%s] + Container(%s).Position(%d)' % (lit, of, k) + (' + ' + on if on else '')) for k in range(places)]
	if rows:
		has, reached = rows
		out += [put_('row.%d' % n, '[%s]' % has + (' + [%s]' % reached(n) if n else '') + (' + ![%s]' % reached(n + 1) if n + 1 < ROWS_SEEN else '')) for n in range(ROWS_SEEN)]
	return out + last


BUILDING = 'lumen.building'  # while Home is built behind a settings page, the control that had the focus there
NOT_BUILDING = 'String.IsEmpty(Window(Home).Property(%s))' % BUILDING
UNDER = 'lumen.settings.under'  # whether the first page of the settings is under this one: Settings says 1, Home 0; unknown (just updated from before 0.48.2): it is


def builds_home(*windows, when=None):
	"""Kodi forgets every page when it loads the skin again (an update, Lite, the backdrops, colours, the language) and builds only the one in front. Home is
	by far the largest, so the first way back to it stood still for a while. The settings pages, from where all of that is done, build it at once, as
	part of the standstill there is anyway: to Home and back here, which Kodi does without a picture in between, and no page says that it was left (OPENS),
	so nothing moves. The timer lumen_home says that Home was
	built; it starts before the trip, so that there is only one whatever happens. After an update the pages that Home leads to are built too (build_dialogs.py builds). Last of the page's onloads: they keep their order, and those of the
	pages on the way come after all of these."""
	first = ' + '.join('[%s]' % c for c in ('!Skin.TimerIsRunning(lumen_home)', when) if c)
	does = lambda what, *more: E('onload', what, condition=' + '.join((first, *more)))
	return [does('SetProperty(%s,$INFO[System.CurrentControlID],home)' % BUILDING), does('Skin.TimerStart(lumen_home)'), does('ActivateWindow(home)'),
	        *[does(what, UPDATED) for what in (*builds(*BUILT), IS_BUILT)],
	        *([] if windows == ('settings',) else [does('ActivateWindow(settings)', '!String.IsEqual(Window(Home).Property(%s),0)' % UNDER)]),
	        *[does('ActivateWindow(%s)' % name, *(['Window.IsActive(%s)' % name] if len(windows) > 1 else [])) for name in windows],
	        does('SetFocus($INFO[Window(Home).Property(%s)])' % BUILDING), does('ClearProperty(%s,home)' % BUILDING)]


def section_page(*keys):
	"""What every section's page does for these. keys: [(its section, condition or None)]: straight to Home it says which one it is, as the first page does, as it is that one's light which goes there."""
	return [E('onload', 'ClearProperty(%s,home)' % OPENS), E('onunload', 'SetProperty(%s,1,home)' % OPENS, condition=NOT_BUILDING), E('onunload', 'ClearProperty(%s,home)' % LIGHT_AT),
	        *[E('onunload', 'SetProperty(%s,%s,home)' % (LIGHT_AT, key), condition=' + '.join(filter(None, ('Window.Next(home)', NOT_BUILDING, when)))) for key, when in keys]]


def sinks_home(rows=True):
	"""A part of a section, as that closes straight for Home: the first page's push down (sunk()), as far as it gets in LEAVE. rows: what goes the whole way, else the words. Home
	can't draw what was in a section, so this is the other way where a page closes with an animation; from then on Home has the drawing and its light, and goes on with the push (home_moves)."""
	return anim('WindowClose', effect('fade', '100', '0', str(LEAVE), tween='quadratic', easing='in'),
	            effect('slide', '0,0', '0,%d' % round((PUSH if rows else WORDS) * pushed(LEAVE)), str(LEAVE), tween='sine', easing='in'), condition='Window.Next(home) + !%s + %s' % (LITE, NOT_BUILDING))


def goes_home(*controls):
	"""A section's page with that in all its parts but the drawing, its light and the clock."""
	def stay(e):
		return e is CLOCK or getattr(e, 'stays', False)

	def holds_(e):
		return stay(e) or any(holds_(c) for c in e.children if hasattr(c, 'children'))

	def words(e):
		if e.attrs.get('type') == 'group':
			inner = [c for c in e.children if getattr(c, 'tag', None) == 'control']
			return bool(inner) and words(inner[0])
		return e.attrs.get('type') == 'label' and float(child(e, 'top') or SCREEN_H) < PILLS_Y
	out = []
	for e in controls:
		if getattr(e, 'tag', None) not in ('control', 'include') or stay(e):
			out.append(e)
		elif e.tag == 'include':
			name = e.attrs.get('content') or e.children[0]
			out.append(e if name in ('L_Wave', 'L_WallWave') or name.startswith('L_Tab') else control('group', sinks_home(), e))  # those are black that is on its way out, and animations
		elif holds_(e):
			e.children = goes_home(*e.children)
			out.append(e)
		else:
			out.append(moving(e, sinks_home(not words(e))))  # the light of a list's row isn't in it
	return out


def over_rows(line):
	"""A tab_line in two: the part that is under the rows, and the one over them: the poster's light on its way, and the names."""
	n = next(n for n, e in enumerate(line) if getattr(e, 'flies', False))
	return line[:n], line[n:]


def left_vars():
	"""L_HereValue, L_HereAbout: what the first page says of the section that is open."""
	every = [(of_section('Window.IsActive', window.split(',')[0], key, at), key, about) for _, items in HUB for key, _, window, at, about, _ in items]
	return [E('variable', *[E('value', '$VAR[L_HubValue_%s]' % key, condition=when) for when, key, _ in every], name='L_HereValue'),
	        E('variable', *[E('value', '$LOCALIZE[%d]' % about, condition=when) for when, _, about in every], name='L_HereAbout')]


# Home and the settings: these are under Home. It is one push up, chosen by the user on 2026-12-31: Home's row goes up, whatever its cards are, and the posters follow right
# behind it, the words less far (PUSH, WORDS). Home's picture stays and gives way to the light, so there is never a black page between the two; the gear rolls off the edge and the
# clock takes its place; the light of the menu's row gathers into a disc and flies into the drawing, which it turns on. Going back all of it comes down, and the light returns to the
# gear (flies()). Not in Lite. A page can't draw Home's cards (they are its lists'), so this is the one page that closes with an animation, LEAVE long, and only
# on its way here: the menu closes meanwhile. The push goes on in the settings from where Home left it (GOES_ON). Back, nothing waits: Home draws what was on the first page (visiting).
LEAVE = 140
PUSH, WORDS, PUSHES = 120, 48, 400  # how far the rows go, and the words; how long that takes, soft at both ends
GOES_ON = LEAVE + 17  # when the settings' first picture comes
SOFT = dict(tween='sine', easing='inout')
pushed = lambda t: (1 - math.cos(math.pi * t / PUSHES)) / 2  # how much of the way is done after this long
STAYS = 440  # how long Home's picture takes to give way
ROLLS, ROLLED = 260, 110  # the gear: how long, and how far, to be past the edge
rolled = lambda t: ROLLED * (1 - math.cos(math.pi * t / ROLLS)) / 2
turned = lambda by: '%d' % round(math.degrees(by / 32))  # as a wheel of its size does
GONE = 420  # how long Home draws the first page
FLIES, SETTLES = 380, 140  # how long the light flies, and how long the disc takes to go from over the drawing's own light
LIFTS = 30  # going back it waits for this
LIFTED = 50  # and then the disc is there in place of a light that is a whole dot, but for General's, where it is at once
FROM_HOME = 'Window.Previous(home) + ' + OPENING  # Home fills OPENS only on its way to the settings
FROM_SETTINGS = '[Window.Previous(settings) | %s' % FROM_SECTION[1:]
TO_HOME = '$EXP[L_ToHome]'  # the same, for what stands often in Home
MENU_CHOSE = 'String.IsEqual(Window(Home).Property(%s),menu)' % LIGHT_AT  # from the gear menu: its light is on the way
FROM_MENU = '%s + %s' % (FROM_HOME, MENU_CHOSE)
GEAR_AT = 1848, 72  # the middle of Home's gear, and of the menu's
MENU_PILL = 1240, 144, 640, 72  # the light on the menu's first row
GATHERS = MENU_PILL[0] + MENU_PILL[3] // 2, MENU_PILL[1] + MENU_PILL[3] // 2  # where it becomes a disc: around the row's icon
GENERAL_AT = ART[0] + 320, ART[1] + 275.2  # the middle of General's light, which is this wide
GENERAL_W = 230
CREAM = 'FFEADBC0'  # the light in the drawings (setting_art.py L)
BACKDROPS = ('![Skin.HasSetting(lumen_lite) | String.IsEqual(Skin.String(lumen_backdrop),small)] + !String.IsEqual(Skin.String(lumen_backdrop),card)',  # L_ArtStays0..2 (build_info_moves.py)
	'[Skin.HasSetting(lumen_lite) | String.IsEqual(Skin.String(lumen_backdrop),small)] + !String.IsEqual(Skin.String(lumen_backdrop),card)', 'String.IsEqual(Skin.String(lumen_backdrop),card)')
HUB_AT = [(key, 'Control.HasFocus(%d) + Container(%d).Position(%d)' % (9001 + n, 9001 + n, c)) for n, (_, items) in enumerate(HUB) for c, (key, *_) in enumerate(items)]
OUT = dict(tween='cubic', easing='out')


def flies(where, wait, ways, white, *ends, bend=0, disc='general_disc', before=None, dims=None):
	"""The light between Home's gear or its menu and a section's drawing: General's own lit part, turning half way round, clockwise. It is drawn where that is, and only comes
	from elsewhere or goes there. ways: [(when, from x, y, how wide it is there, to x, y, how wide)]; white: when it is as white as the menu's light and the gear,
	(from 100 to 0 or from 0 to 100, how long, after how long); ends: more effects of the whole; bend: how far the way
	is from a straight line in its middle, as a part of its width and height: sideways first, then up;
	disc: its picture; before: what goes there before there is a disc; dims: [(when, after how long the shadow comes, in how long)]. In Round a shadow
	comes over it until only a crescent is lit, or its turning couldn't be seen. Kodi can't move an edge, so that is a stack of pictures, each with more shadow:
	they come one by one, the next over the last, and go in the opposite order. The user chose all of this on 2026-12-29."""
	x, y = GENERAL_AT
	how, late = dict(tween='sine', easing='inout'), {'delay': str(wait)} if wait else {}
	at, center = (ART[0] + DISC_BOX[0], ART[1] + DISC_BOX[1], *DISC_BOX[2:]), '%d,%.1f' % (x, y)
	picture = lambda name, colour, *more: image(*at, 'lumen/settings/%s.png' % name, colour, None, None, *more)
	fades = lambda *steps: from_there(where, *[effect('fade', str(start), str(end), str(time), **({'delay': str(delay)} if delay else {})) for start, end, time, delay in steps])
	when = lambda k: math.acos(1 - 2 * k) / math.pi  # when an ease of a sine at both ends is at k
	dims, goes = dims or [(where, wait, .39 * FLIES)], .435 * FLIES
	shadows = []
	for i in range(SHADES):
		t2, t3 = (round(goes * when(k / SHADES)) for k in (i, i + 1))
		dark = []
		for on, late_, time in dims:
			t0, t1 = (round(time * when(k / SHADES)) for k in (i, i + 1))
			dark.append(from_there(on, effect('fade', '0', '100', str(t1 - t0), **({'delay': str(late_ + t0)} if late_ + t0 else {})), effect('fade', '100', '0', str(t3 - t2), delay=str(wait + FLIES - t3))))
		shadows.append(picture('light_%d' % (i + 1), None, *dark))
	def bends(dx, dy):
		"""Out and back while it goes: with these eases the sum is a parabola, still at rest at both ends."""
		half, by = FLIES // 2, (bend * dx, -bend * dy)
		return [effect('slide', '0,0', '%g,%g' % (sign * by[0], sign * by[1]), str(half), delay=str(delay), **how) for sign, delay in ((1, wait), (-1, wait + half))] if bend else []
	return control('group', *[from_there(when, effect('slide', '%g,%g' % (x0 - x, y0 - y), '%g,%g' % (x1 - x, y1 - y), str(FLIES), **how, **late), *bends(x1 - x0, y1 - y0)) for when, x0, y0, _, x1, y1, _ in ways],
		control('group', *[from_there(when, effect('zoom', '%.2f' % (100 * w0 / GENERAL_W), '%.2f' % (100 * w1 / GENERAL_W), str(FLIES), center=center, **how, **late)) for when, _, _, w0, _, _, w1 in ways],
			before, control('group', from_there(where, effect('rotate', '180', '0', str(FLIES), center=center, **how, **late)), *ends,
				picture(disc, CREAM), picture(disc, 'lumen_focus', fades(white)), *shadows)))


def dealt():
	"""The first page, from Home: what isn't its own. L_FromHome: the light and the gear on their way; L_HomeArtGoes: Home's picture, over this page's light."""
	rolls = effect('slide', '%d,0' % rolled(GOES_ON), '%d,0' % ROLLED, str(ROLLS - GOES_ON), tween='sine', easing='out')
	late = ROLLS - GOES_ON - 30
	gives = from_there(FROM_HOME, effect('fade', '100', '0', str(STAYS), **SOFT), effect('zoom', '100', '107', str(STAYS), center='%d,%.1f' % GENERAL_AT, **SOFT))
	return [include('L_HomeArtGoes', visiting(FROM_HOME, control('group', gives, *[E('include', 'L_ArtStays%d' % i, condition=when) for i, when in enumerate(BACKDROPS)],
	               image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', '99000000', None, 'String.IsEqual(Window(Home).Property(lumen.page),search)')), time=STAYS + 20)),
	        include('L_FromHome',
	               visiting(FROM_MENU, control('group', from_there(FROM_MENU, rolls, effect('fade', '100', '0', '30', delay=str(late))),  # on a wider screen the edge is further away
	                   image(1816, 40, 64, 64, 'lumen/disc.png', CREAM),
	                   image(1822, 46, 52, 52, 'lumen/menu_gear.png', 'FF141418', None, None, from_there(FROM_MENU, effect('rotate', '-' + turned(rolled(GOES_ON)), '-' + turned(ROLLED), str(ROLLS - GOES_ON), center='%d,%d' % GEAR_AT, tween='sine', easing='out')))), time=ROLLS - GOES_ON + 10),
	               # Home always opens this page on General. Its light goes should the focus leave meanwhile
	               visiting(FROM_MENU, control('group', vis(HUB_AT[0][1]), anim('Hidden', effect('fade', '100', '0', '120')),
	                   flies(FROM_MENU, 0, [(FROM_MENU, *GATHERS, MENU_PILL[3], *GENERAL_AT, GENERAL_W)], (100, 0, round(.8 * FLIES), 0),
	                         from_there(FROM_MENU, effect('fade', '100', '0', str(SETTLES), delay=str(FLIES))))), time=FLIES + SETTLES + 20))]


def follows(rows=False):
	"""A part of the first page, from Home: the rest of the push. rows: the posters and what goes with them, else the words."""
	by, starts, time = (PUSH, 120, 240) if rows else (WORDS, 170, 190)  # it fades in from then on, that long
	left, done = PUSHES - GOES_ON, max(0, GOES_ON - starts)
	fades = effect('fade', str(round(100 * done / time)), '100', str(time - done), **({'delay': str(starts - GOES_ON)} if starts > GOES_ON else {}))
	return from_there('[%s] + !%s' % (FROM_HOME, LITE), fades, effect('slide', '0,%d' % round(by * (1 - pushed(GOES_ON))), '0,0', str(left), tween='sine', easing='out'), settled(left))


def sunk():
	"""Home, back from the first page. L_SunkUnder: over its backdrop, that page's black and its light; L_Sunk: over all of it, what was on that page (its
	onunload says which section had the focus) on its way down, and the light on its way to the gear. Straight from a section that has gone down by itself (sinks_home), but for its drawing
	and the light of that: these are here too then, from where they were there."""
	had = lambda key: 'String.IsEqual(Window(Home).Property(%s),%s)' % (LIGHT_AT, key)
	sinks = lambda rows=False: from_there(FROM_HUB, effect('fade', '100', '0', '220' if rows else '170'), effect('slide', '0,0', '0,%d' % (PUSH if rows else WORDS), str(PUSHES), **SOFT))
	rows_, looks, said = [], [], []
	for n, (heading, items) in enumerate(HUB):
		below = [control('group', *box(0, HUB_TOP + HUB_ROW), sinks(True), label(40, 0, 900, 40, 'L_Header', 'lumen_text', HUB[n + 1][0]),
		         *[control('image', *box(40 + 248 * c, 60, 220, 330), E('texture', 'lumen/settings/%s.png' % key, diffuse='lumen/mask_poster.png', colordiffuse=OTHERS), vis(cond)) for c, (key, *_, cond) in enumerate(HUB[n + 1][1])])] if n + 1 < len(HUB) else []
		rows_.append(control('group', vis(' | '.join(had(key) for key, *_ in items)), *below, label(40, HUB_TOP, 900, 40, 'L_Header', 'lumen_text', heading, None, None, sinks()),
			*[control('group', *box(20 + 248 * c, HUB_TOP + 40, 248, 370), vis(cond), sinks(True), *poster_as(key, title, had(key), True)) for c, (key, title, *_, cond) in enumerate(items)]))
		for key, title, _, _, about, _ in items:
			x, y = ART[0], ART[1]
			picture = lambda kind, at: image(x + at[0], y + at[1], at[2], at[3], 'lumen/settings/%s_%s.png' % (key, kind))
			# what isn't lit goes into the light, which leaves as a disc (flies()): General's is there at once, the others' as soon as they are one, or as the first
			# of the pictures on the way to it is. Without the focus on the gear there is no disc
			lx, ly, _ = LIFT_FROM[key]
			lights_up = None if key == 'general' else from_there('%s + Control.HasFocus(9010)' % TO_HOME, effect('fade', '100', '0', '1', delay=str(STEP - 1 if key in PARTS else LIFTED)))
			drawn = [*([] if key == 'player' else [control('group', from_there(TO_HOME, effect('zoom', '100', '50', '150', center='%.1f,%.1f' % (x + 3.2 * lx, y + 3.2 * (ly - 26)), tween='cubic', easing='in'), effect('fade', '100', '0', '100', delay='60')), picture('off' if key == 'general' else 'rest', OFF_BOX))]),
			         control('group', key == 'general' and vis('!Control.HasFocus(9010)'), from_there('%s + !Control.HasFocus(9010)' % TO_HOME, effect('fade', '100', '0', '70')), lights_up, picture('lit', LIT_BOX[key]))]
			looks.append(control('group', vis(had(key)), *drawn))
			said.append(control('group', vis(had(key)),
				control('group', sinks(),
					control('label', *box(40, 204, 1040, 96), E('font', 'L_Title'), E('textcolor', 'lumen_text'), E('aligny', 'center'), E('label', '$LOCALIZE[%d]' % title)),
					label(40, 314, 1080, 40, 'L_Meta', 'CCFFFFFF', '$VAR[L_HubValue_%s]' % key),
					control('label', *box(40, 362, 860, 76), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('wrapmultiline', 'true'), E('label', '$LOCALIZE[%d]' % about)))))
	black = lambda *at: image(*at, 'lumen/white.png', 'FF000000')
	fades_ = lambda where: from_there(where, effect('fade', '100', '0', '280'))
	lights = []
	for key, _ in HUB_AT:
		picture = light([(key, None)], x=ART[0], y=ART[1])
		x, y, w, h = (int(child(picture, side)) for side in ('left', 'top', 'width', 'height'))
		(left, right), (top, bottom) = (x, x + w), (max(0, y), min(SCREEN_H, y + h))
		# the light's picture is black around the light: with this one under it too, its edges would show as both fade
		# past the right edge of this one: what a wider screen shows there (fit_screens.py: 3840 at most, this page in its middle)
		past = SCREEN_W if right < SCREEN_W else SCREEN_W + 960
		around = (0, 0, left, SCREEN_H), (right, 0, past - right, SCREEN_H), (left, 0, min(right, SCREEN_W) - left, top), (left, bottom, min(right, SCREEN_W) - left, SCREEN_H - bottom)
		lights.append(control('group', vis(had(key)), *[black(*at) for at in around if at[2] > 0 and at[3] > 0], picture))
	whole = 0, 0, SCREEN_W, SCREEN_H
	place = lambda key: GENERAL_AT if key == 'general' else (ART[0] + 3.2 * LIFT_FROM[key][0], ART[1] + 3.2 * (LIFT_FROM[key][1] - 26))
	ways = [('%s + %s' % (TO_HOME, had(key)), *place(key), GENERAL_W if key == 'general' else GENERAL_W * 3.2 * LIFT_FROM[key][2] / DISC_R, *GEAR_AT, 64) for key, _ in HUB_AT]
	# one goes in the very millisecond the next comes: Kodi's clock goes in whole steps of 1000 / the screen's rate, 16 ms, so what overlaps by 1 ms does in every frame
	part, steps = '$EXP[L_LightIsPart]', []
	for i in range(STEPS):
		start, end = STEP * (i + 1), STEP * (i + 2) if i + 1 < STEPS else BEND
		steps.append((start, end, i + 1))
	def step(key):
		side = round(GO * DISC_R / (3.2 * LIFT_FROM[key][2]))  # it is drawn as large as General's disc is, and zoomed (ways)
		return control('group', vis(had(key)), *[image(round(GENERAL_AT[0] - side / 2), round(GENERAL_AT[1] - side / 2), side, side, 'lumen/settings/%s_go%d.png' % (key, i), None, None, None,
			from_there(TO_HOME, effect('fade', '0', '100', '1', delay=str(start - 1)), effect('fade', '100', '0', '1', delay=str(end - 1)))) for start, end, i in steps])
	back = control('group', vis('Control.HasFocus(9010) + !String.IsEmpty(Window(Home).Property(%s))' % LIGHT_AT),
		flies(TO_HOME, LIFTS, ways, (0, 100, round(.35 * FLIES), LIFTS + round(.65 * FLIES)),
		      from_there('%s + !%s + !%s' % (TO_HOME, had('general'), part), effect('fade', '0', '100', str(LIFTED))), from_there('%s + %s' % (FROM_SECTION, had('general')), effect('fade', '0', '100', str(LIFTED))), from_there('%s + %s' % (TO_HOME, part), effect('fade', '0', '100', '1', delay=str(BEND - 1))),
		      from_there(TO_HOME, effect('fade', '100', '0', '60', delay=str(LIFTS + FLIES - 30))),
		      bend=.2,  # below the clock
		      disc='$INFO[Window(Home).Property(%s)]_disc' % LIGHT_AT, before=control('group', *[step(key) for key in PARTS]),
		      dims=[('%s + !%s' % (TO_HOME, part), LIFTS, .39 * FLIES), ('%s + %s' % (TO_HOME, part), BEND - 20, 100)]))
	# from a section: its drawing is a little further right there, and higher. The light's way is the one from the first page, and that far is made up on it
	by = '%d,%d' % (ART_X - ART[0], ART_Y - ART[1])
	beside_ = lambda *when: from_there(' + '.join((FROM_SECTION, *when)), effect('slide', by, '0,0', '1', delay=str(GONE + 60)))  # as long as any of it is there
	lifted = [from_there('%s + Control.HasFocus(9010)' % FROM_SECTION, effect('slide', by, '0,0', str(FLIES), delay=str(LIFTS), **SOFT)), beside_('!Control.HasFocus(9010)')]
	# General's lit part, which the first page gives away at once: there all is moving, here the light stands still, and its lower edge would jump
	sun = visiting(FROM_SECTION, control('group', *lifted, control('group', vis('Control.HasFocus(9010) + ' + had('general')), from_there(FROM_SECTION, effect('fade', '100', '0', '1', delay=str(LIFTED))),
		image(ART[0] + LIT_BOX['general'][0], ART[1] + LIT_BOX['general'][1], *LIT_BOX['general'][2:4], 'lumen/settings/general_lit.png'))), time=LIFTED + 20)
	nothing = vis('String.IsEmpty(Window(Home).Property(%s))' % LIGHT_AT)
	left_open = black(0, 0, ART_X - ART[0], SCREEN_H), black(0, SCREEN_H + ART_Y - ART[1], SCREEN_W, ART[1] - ART_Y)  # what the lights leave of the page then
	return [E('expression', ' | '.join(had(key) for key in PARTS), name='L_LightIsPart'), E('expression', FROM_SETTINGS, name='L_ToHome'),
	        include('L_SunkUnder', visiting(FROM_SECTION, control('group', fades_(FROM_SECTION), control('group', vis('!String.IsEmpty(Window(Home).Property(%s))' % LIGHT_AT), *left_open)), time=300),
	                visiting(TO_HOME, control('group', fades_(TO_HOME), control('group', beside_(), *lights), control('group', nothing, black(*whole))), time=300)),
	        include('L_Sunk', visiting(FROM_HUB, label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[5]', None, None, sinks()), *rows_, *said, time=GONE),
	                visiting(TO_HOME, control('group', *lifted, *looks), time=GONE), sun,
	                visiting(TO_HOME, control('group', *lifted, back), time=LIFTS + FLIES + 50))]


def home_moves():
	"""What Home's parts do (tools/build_home.py), each an include of animations for a group that is always there: up and away to the settings, and down
	again from them."""
	there = 'Window.Next(settings) + ' + NOT_BUILDING
	lit = TO_HOME + ' + Control.HasFocus(9010) + !String.IsEmpty(Window(Home).Property(%s))' % LIGHT_AT
	away = lambda by, tween='cubic', when=None: anim('WindowClose', effect('fade', '100', '0', str(LEAVE)), effect('slide', '0,0', '0,%d' % by, str(LEAVE), tween=tween, easing='in'), condition=there + (' + ' + when if when else ''))
	pushes = lambda by, when=None: away(round(-by * pushed(LEAVE)), 'sine', when)  # as far as it gets until the settings are there
	# straight from a section the push is on its way already (sinks_home), and what comes is there as what left goes
	left = PUSHES - GOES_ON
	back = lambda by, delay, time, when=None: [
		from_there(FROM_HUB + (' + ' + when if when else ''), effect('fade', '0', '100', time, delay=str(delay)), effect('slide', '0,%d' % -by, '0,0', str(PUSHES), **SOFT), settled(PUSHES)),
		from_there(FROM_SECTION + (' + ' + when if when else ''), effect('fade', '0', '100', '220', **OUT), effect('slide', '0,%d' % -round(by * (1 - pushed(GOES_ON))), '0,0', str(left), tween='sine', easing='out'), settled(left))]
	# the Library and Surprise have what is at the top of the page in with their rows: it would run into the bar and the words
	short = '[%s]' % ' | '.join('String.IsEqual(Window(Home).Property(lumen.page),%s)' % page for page in ('library', 'surprise'))
	# from the login: under the face of who was chosen, until that goes
	up = lambda by, time: from_there('$EXP[L_WhoCovers] + !' + LITE, effect('slide', '0,%d' % by, '0,0', time, **OUT))
	down = lambda by, delay, time='360', *more: from_there(TO_HOME, effect('fade', '0', '100', '200', delay=str(delay)), effect('slide', '0,%d' % by, '0,0', time, delay=str(delay), **OUT), settled(delay + int(time)), *more)
	# from the player: its picture is there already (build_now_playing.py at_home()), and the rest comes over it
	from_player = '!String.IsEmpty(Window(Home).Property(lumen.np.opens)) + String.IsEmpty(Window(Home).Property(lumen.mus.veil))'
	to_player = lambda *effects: anim('Conditional', *effects, condition='!String.IsEmpty(Window(Home).Property(lumen.np.leaves))')  # lumen/records.py to_player()
	comes, goes = effect('fade', '0', '100', '260'), effect('fade', '100', '0', '120')
	return [include('L_HomeOpens', anim('WindowOpen', effect('fade', '40', '100', '200'), condition='![%s] + String.IsEmpty(Window(Home).Property(lumen.info.opens)) + String.IsEmpty(Window(Home).Property(lumen.splash)) + String.IsEmpty(Window(Home).Property(lumen.who)) + String.IsEmpty(Window(Home).Property(lumen.mus.veil)) + String.IsEmpty(Window(Home).Property(lumen.np.home))' % FROM_SETTINGS)),  # as L_PageFade_Anim; nor under what covers it from the player to a page of music (build_records.py veil()); not under the start picture (build_home.py), it would dim that too
	        include('L_HomePicture', *[from_there(where, effect('fade', '0', '100', str(STAYS), **late, **SOFT), effect('zoom', '107', '100', str(STAYS), center='%d,%.1f' % GENERAL_AT, **late, **SOFT)) for where, late in ((FROM_HUB, {'delay': '60'}), (FROM_SECTION, {}))]),
	        include('L_HomePlayed', to_player(goes, effect('slide', '0,0', '0,-36', '320', **OUT)), from_there(from_player, comes, effect('slide', '0,-36', '0,0', '320', **OUT), settled(320))),
	        include('L_HomePlayedBar', to_player(goes), from_there(from_player, comes)),
	        include('L_HomeBar', away(-60), down(-80, 20), up(-28, '460')),
	        include('L_HomeWords', pushes(WORDS), *back(WORDS, 170, '190'), up(28, '460')),
	        include('L_HomeRows', pushes(PUSH, '!' + short), pushes(WORDS, short), *back(PUSH, 120, '240', '!' + short), *back(WORDS, 170, '190', short), up(56, '520')),
	        # the clock goes over to its place on the other page
	        include('L_HomeClock', from_there(TO_HOME, effect('slide', '100,-4', '0,0', FLIGHT, **OUT))),
	        include('L_HomePill', from_there(TO_HOME, effect('fade', '0', '100', '200', delay='20'))),  # what plays (build_music.py pill()): with the bar
	        include('L_HomeGear', anim('WindowClose', effect('fade', '100', '0', str(LEAVE)), effect('rotate', '0', '-60', str(LEAVE), center='%d,%d' % GEAR_AT, tween='cubic', easing='in'), condition='%s + !%s' % (there, MENU_CHOSE)),
	                anim('WindowClose', effect('fade', '100', '0', '1'), condition='%s + %s' % (there, MENU_CHOSE)),  # the menu's lies over it, and rolls away (gear_menu())
	                # there as the light arrives (sunk()); from elsewhere, or without the focus, by itself
	                from_there(lit, effect('fade', '0', '100', '90', delay=str(LIFTS + FLIES - 50))),
	                from_there('%s + ![%s]' % (TO_HOME, lit), effect('fade', '0', '100', '90', delay='270'), effect('rotate', '-120', '0', '440', delay='180', center='%d,%d' % GEAR_AT, **OUT)))]


def leaves(n):
	return use_if('!' + LITE, 'L_Leaves%d' % (n + 1))


def aside(before, after, x=0, y=0, delay=60):
	"""Where a part of a section waits while the focus is in one before it, or after it: x, y further, or the opposite. So it always comes from the
	side the focus goes to, however fast. Pairs of animations as in L_GlideStep (Includes_Lumen.xml), as the way back would start slowly;
	coming in, they wait for what they are part of (delay)."""
	out = []
	for when, sign in ((before, 1), (after, -1)):
		if when:
			there, how = '%d,%d' % (sign * x, sign * y), dict(tween='cubic', easing='out')
			out += [anim('Conditional', effect('slide', '0,0', there, CARRY, **how), condition=when, reversible='false'),
			        anim('Conditional', effect('slide', there, '0,0', CARRY, delay=str(delay), **how), condition='![%s]' % when, reversible='false')]
	return out


def shows(when, delay, time, gone, *effects, hold=None):
	"""Visible while when holds: fades in after a delay, and out in gone ms (a group with pictures in it: there hold ms in all, see held())."""
	return [vis(when), anim('Visible', effect('fade', '0', '100', str(time), delay=str(delay)), *effects),
	        anim('Hidden', effect('fade', '100', '0', str(gone)), hold and effect('fade', '100', '100', str(hold)))]


def held(when, time):
	"""Visible while when holds and time ms longer: what is in it fades by itself, and must be done well before, also with slow frames. Kodi
	stops at a hidden group, and a Hidden animation it left half way is played back the next time: that drawing would come already lit. One Hidden animation, always: of several with
	conditions, Kodi would undo only the first when it shows again, and another could keep it hidden for ever."""
	return [vis(when), anim('Hidden', effect('fade', '100', '100', str(time)))]


def hub_heroes(ids):
	"""What the focused section is, over the rows. Each section has its own, so that one can go while the next one comes: a group per row
	and in it one per section (Kodi looks inside only while it shows). The drawing fades with its light off, and the light turns on last."""
	rows_ = []
	x, y, size = ART
	for n, (_, items) in enumerate(HUB):
		at = lambda c: 'Container(%d).Position(%d)' % (ids[n], c)
		focus = lambda some: ' | '.join('Control.HasFocus(%d)' % i for i in some)
		above, below = focus(ids[:n]), focus(ids[n + 1:])
		heroes = []
		for c, (key, title, window, _, about, cond) in enumerate(items):
			here = '%s + %s' % (focus([ids[n]]), at(c))
			before, after = (' | '.join(at(m) for m in some) for some in (range(c), range(c + 1, len(items))))
			picture = lambda kind, at: [*box(x + at[0], y + at[1], *at[2:]), E('texture', 'lumen/settings/%s_%s.png' % (key, kind), background='true')]  # as they are drawn (size)
			text = lambda delay, gone, *e: control('label', *e, *shows(here, delay, 160, gone))
			from_poster = lambda: [from_there('[%s] + !%s' % (FROM_SECTION, LITE), effect('fade', '0', '100', '200')), follows()]
			value = HUB_VALUES.get(key, ())
			heroes.append(control('group', *held(here, 330), *aside(before, after, x=16),
				control('group', *shows(here, 60, 180, 150, hold=240, *[effect('zoom', '96', '100', CARRY, delay='60', center='%d,%d' % (x + size // 2, y + size // 2), tween='cubic', easing='out')]),
				        *aside(before, after, x=24), *aside(above, below, y=24), carried(ART_X - x, ART_Y - y, FROM_SECTION),
				        from_there(FROM_HOME + (' + !' + MENU_CHOSE if key == 'general' else ''), effect('fade', '0', '100', '220', delay='40'), effect('slide', '0,70', '0,0', '380', **OUT), effect('zoom', '92', '100', '380', center='%d,%d' % (x + size // 2, y + size // 2), **OUT)),
				        # visible by themselves too: Kodi lets go of a picture once it is hidden, not when only its group is
				        control('image', *picture('off', OFF_BOX), *held(here, 150), *([] if key != 'general' else [
				            # from the menu its rays grow out as the light arrives, and it is drawn without its light until then
				            from_there(FROM_MENU, effect('zoom', '50', '100', '300', delay=str(FLIES - 40), center='%d,%.1f' % GENERAL_AT, tween='back', easing='out'), effect('fade', '0', '100', '110', delay=str(FLIES - 40)))])),
				        *([] if key != 'general' else [control('image', *picture('lit', LIT_BOX[key]), E('colordiffuse', 'FF3A3A3C'), *held(here, 150), from_there(FROM_MENU, effect('fade', '0', '100', '200', delay=str(FLIES + SETTLES))))]),  # its light, off: as setting_art.py OUT
				        control('image', *picture('lit', LIT_BOX[key]), *held(here, 150), anim('Visible', effect('fade', '0', '100', '220', delay='180')),
				                *([] if key != 'general' else [from_there(FROM_MENU, effect('fade', '0', '100', '1', delay=str(FLIES - 1)))]),
				                from_there(FROM_HOME + (' + !' + MENU_CHOSE if key == 'general' else ''), effect('fade', '0', '100', '120', delay='210')))),
				text(60, 80, *box(40, 204, 1040, 96), E('font', 'L_Title'), E('textcolor', 'lumen_text'), E('aligny', 'center'), E('label', '$LOCALIZE[%d]' % title), carried(0, TITLE_Y - 204, FROM_SECTION), follows()),
				text(100, 80, *box(40, 314, 1080, 40), E('font', 'L_Meta'), E('textcolor', 'CCFFFFFF'), E('aligny', 'center'), E('label', '$VAR[L_HubValue_%s]' % key), *from_poster()),
				text(140, 80, *box(40, 362, 860, 76), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('wrapmultiline', 'true'), E('label', '$LOCALIZE[%d]' % about), *from_poster())))
		rows_.append(control('group', *held(focus([ids[n]]), 420), *aside(above, below, y=16), *heroes))
	return rows_


def hub_heroes_lite(ids):
	"""The same in Lite: one for each row, which says at once what the focused section is."""
	out = []
	for n, id in enumerate(ids):
		of = 'Container(%d).ListItem' % id
		out.append(control('group', vis('Control.HasFocus(%d)' % id),
			*drawing(*ART, '$INFO[%s.Property(art)]' % of),
			label(40, 204, 1040, 96, 'L_Title', 'lumen_text', '$INFO[%s.Label]' % of),
			label(40, 314, 1080, 40, 'L_Meta', 'CCFFFFFF', '$VAR[L_HubValues%d]' % (n + 1)),
			control('label', *box(40, 362, 860, 76), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('wrapmultiline', 'true'),
			        E('label', '$INFO[%s.Property(about)]' % of))))
	return out


def hub_includes():
	"""The parts of the settings' first page that Lite has its own of, and what the settings pages share."""
	ids = [9001 + n for n in range(len(HUB))]
	places = HUB_AT
	return [include('L_PageGlow', background()),
	        include('L_SettingsOpen', E('include', E('param', name='other', value='$PARAM[other]'), content='L_SettingsOpen_Slide', condition='!%s + Skin.HasSetting(slide_animations)' % LITE),
	                E('include', E('param', name='other', value='$PARAM[other]'), content='L_SettingsOpen_Fade', condition='!%s + !Skin.HasSetting(slide_animations)' % LITE), params={'other': 'true'}),
	        # as L_PageOpen_Slide and L_PageFade_Anim (Includes_LumenCore.xml)
	        include('L_SettingsOpen_Slide', anim('WindowOpen', effect('fade', '40', '100', '200'), effect('slide', '0,40', '0,0', '300', tween='cubic', easing='out'), condition='$PARAM[other]', reversible='false')),
	        include('L_SettingsOpen_Fade', anim('WindowOpen', effect('fade', '40', '100', '200'), condition='$PARAM[other]')),
	        include('L_HubLight', light(places, carried(ART_X - ART[0], ART_Y - ART[1], FROM_SECTION), from_there(FROM_MENU, effect('fade', '0', '100', '300', delay=str(FLIES - 60))), from_there('%s + !%s' % (FROM_HOME, MENU_CHOSE), effect('fade', '0', '100', '260', delay='200')), x=ART[0], y=ART[1])),
	        include('L_HubHeroes', *hub_heroes(ids)), include('L_HubHeroesLite', *hub_heroes_lite(ids)),
	        # the poster with the focus: its light turns on (setting_art.py posters_on). Reversible, unlike a ring: a poster that the focus only
	        # passes goes dark from as bright as it got, instead of lighting up as it is left
	        include('L_HubPosterOn', control('image', *box(20, 20, 220, 330), E('texture', '$INFO[ListItem.Property(on)]', diffuse='lumen/mask_poster.png'), *shows('Control.HasFocus($PARAM[id])', 0, 240, 150),
	                                         anim('Focus', effect('fade', '0', '100', '240', delay='60')), anim('Unfocus', effect('fade', '100', '0', '180')))),
	        *left_vars(), *[left_behind(n) for n in range(len(HUB))], *wave(), *light_goes(),
	        # the first page, back from a section: its row closes around the poster that was opened. Not from Kodi's 'Configure skin', which leads there
	        # through Lumen's own settings without any of them opened
	        include('L_Closes', *[visiting(came(n), control('group', vis('Control.HasFocus(%d)' % id), *parting(n, 'Window.Previous', FROM_SECTION, lambda c, _: 'Container(%d).Position(%d)' % (id, c), back=True)))
		        for n, id in enumerate(ids)], visiting(' | '.join('[%s]' % came(n) for n in range(len(ids))), use('L_LightOut'))),
	        *dealt(), *sunk(), *home_moves(), *LIGHTS.values()]


def drawing(x, y, size, texture, *more, fade=True):
	"""A section's drawing at a page's right. fade: gone before what is under it starts, which is at two thirds of its height."""
	return [control('image', *box(x, y, size, size), E('texture', texture, background='true', diffuse='lumen/settings/fade.png' if fade else None), *more)]


def settings_hub():
	"""Settings.xml (WINDOW_SETTINGS_MENU, 10004): Kodi drives no control in it (xbmc/settings/windows/
	GUIWindowSettings.cpp); the skin links to the settings sections and the windows next to them. Lumen: as Home, rows of posters,
	one drawn for each section (setting_art.py), under what the focused one is and how it is set now."""
	ids = [9001 + n for n in range(len(HUB))]
	focus_in = lambda some: ' | '.join('Control.HasFocus(%d)' % i for i in some)
	rows_ = []
	for n, (name, items) in enumerate(HUB):
		content = []
		for key, title, window, at, about, cond in items:
			content.append(E('item', E('label', '$LOCALIZE[%d]' % title), E('icon', 'lumen/settings/%s.png' % key), E('property', key, name='key'),
			                 E('property', 'lumen/settings/%s_art.png' % key, name='art'), E('property', 'lumen/settings/%s_on.png' % key, name='on'), E('property', '$LOCALIZE[%d]' % about, name='about'),
			                 use('L_Press', what=str(ids[n])), None if at is None else E('onclick', 'SetProperty(%s,%s,home)' % (POSTER, key)),
			                 E('onclick', 'ActivateWindow(%s)' % window),
			                 # Lumen's, and the add-ons: always on the first tab. Kodi's own sections do that by themselves
			                 E('onclick', 'SetFocus(%d)' % ADDON_TABS) if key == 'addons' else None if at is None else E('onclick', 'SetFocus(%d)' % (LUMEN_PILLS + at)),
			                 vis(cond)))

		lit = '$VAR[L_HubPoster%d]' % (n + 1)
		# back from a section: its row is drawn by L_Closes until the posters are in place; the next one rises
		from_here = came(n)
		back = [from_there('[%s] + !%s' % (from_here, LITE), effect('fade', '0', '100', '1', delay=str(COMING - 1))),
		        from_there('[%s] + !%s' % (FROM_SECTION, LITE), effect('fade', '0', '100', '200', delay='80'), effect('slide', '0,60', '0,0', '320', delay='80', tween='cubic', easing='out')),
		        follows(True)]

		def poster(on):  # placed as Home's posters: Includes_Lumen.xml L_PosterLayouts
			return [control('image', *box(20, 20, 220, 330), E('texture', '$INFO[ListItem.Icon]', diffuse='lumen/mask_poster.png', colordiffuse=lit if on else OTHERS)),
			        E('include', E('param', name='id', value=str(ids[n])), content='L_HubPosterOn', condition='!' + LITE) if on else None,
			        label(34, 280, 196, 40, 'L_SrcL1', lit if on else OTHERS, '$INFO[ListItem.Label]')]
		up, down = ids[max(0, n - 1)], ids[min(len(ids) - 1, n + 1)]
		rows_.append(control('group', E('height', HUB_ROW + HUB_PEEK),
			*(moves('fade', '0', focus_in(ids[n + 1:]), time='150', tween=None) if ids[n + 1:] else ()),
			label(40, 0, 900, 40, 'L_Header', 'lumen_text', name, None, None, from_there('[%s] + !%s' % (FROM_SECTION, LITE), effect('fade', '0', '100', '200')), follows(n > 0)),
			control('list', *box(20, 40, 1900, 370), *back, E('orientation', 'horizontal'), use('L_Scroll', time='200'),
			        E('onup', up), E('ondown', down), E('itemlayout', *poster(False), width=248, height=370),
			        E('focusedlayout', control('group', use('L_CardGlide', zoom='105', center='130,100', mid='130,185', id=str(ids[n])), *poster(True),
			                                   use('L_CardSettle', id=str(ids[n]), w='220', h='330', mask='mask_poster.png', dark=DARKER)), width=248, height=370),
			        E('content', *content), id=ids[n])))
	scroll = lambda time, on: E('include', E('param', name='time', value=time), content='L_ScrollTime', condition=on)  # at once in Lite, as the fades
	return E('window', E('defaultcontrol', ids[0]), E('onload', 'NotifyAll(plugin.video.lumen,kodi_values)'), E('onunload', 'ClearProperty(lumen.press,home)'),
	         E('onload', 'ClearProperty(%s,home)' % POSTER, condition=NOT_BUILDING), E('onload', 'SetProperty(%s,1,home)' % UNDER), E('onload', 'ClearProperty(%s,home)' % OPENS), E('onunload', 'SetProperty(%s,1,home)' % OPENS, condition=NOT_BUILDING), page_opens('[%s] | [%s]' % (FROM_SECTION, FROM_HOME)),
	         E('onunload', 'ClearProperty(%s,home)' % LIGHT_AT), *[E('onunload', 'SetProperty(%s,%s,home)' % (LIGHT_AT, key), condition=on) for key, on in HUB_AT], 
	         # to Home: next time it is on the first poster again, and every row at its start. Now, as on opening the page would draw the old section for a
	         # frame, and fade it; on opening too, for Home straight from a section. Back from a section it is on the one it was opened from
	         *[E(when, 'SetFocus(%d,0,absolute)' % id, condition=where + ' + ' + NOT_BUILDING) for when, where in (('onunload', 'Window.Next(home)'), ('onload', 'Window.Previous(home)')) for id in reversed(ids)],
	         *builds_home('settings'),  # HUB_AT: for L_Sunk
	         E('controls', *[E('include', name + lite, condition=no + LITE) for name, lite, no in (('L_PageGlow', '', ''), ('L_HubLight', '', '!'), ('L_HomeArtGoes', '', '!'), ('L_HubHeroes', 'Lite', ''), ('L_HubHeroes', '', '!'))],
	           label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[5]', None, None, follows()),
	           control('group', from_there('%s + !%s' % (FROM_HOME, LITE), effect('slide', '-100,4', '0,0', FLIGHT, **OUT)), CLOCK),
	           # as Home's pages (tools/build_home.py): exactly one row and the peek high, and each row the peek higher than its place, so
	           # Kodi's own scrolling puts the focused row in the same place, as fast up as down (a Conditional slide starts slowly on its way back)
	           control('grouplist', *box(0, HUB_TOP, SCREEN_W, HUB_ROW + HUB_PEEK), E('itemgap', -HUB_PEEK), E('orientation', 'vertical'),
	                   scroll('250', '!' + LITE), scroll('1', LITE), *rows_, id=9000),
	           use_if('!' + LITE, 'L_Closes'), use_if('!' + LITE, 'L_FromHome'),
	           control('group', from_there('[%s] + !%s' % (FROM_SECTION, LITE), effect('fade', '0', '100', '120', delay='140')),
	                   follows(True),
	                   use('L_GlidePosters', **around(*ids), top=str(HUB_TOP + 40), shown=focus_in(ids)))))


# --- SettingsCategory.xml: a settings section ---------------------------------------------------------------------

TITLE_Y = 114
PILL_H, PILLS_Y, ROWS_Y, ROWS_W, ROWS_H = 64, 232, 318, 1240, 716  # nine of Lumen's rows
BESIDE_X, BESIDE_W = 1340, 540  # beside the rows: what the focused setting does
HELP_Y = 512  # where that starts: under the section's drawing, which is gone by 480
BESIDE_ICON = 88  # there, the focused item's icon (beside_one)


ROWS_SEEN = 9
TAB_PLACES = {5: ROWS_W // 5, 4: ROWS_W // 4}  # the tabs' bar: how many places, and how wide each is
ENGLISH = 'String.StartsWith(System.Language,English)'


def folder_includes():
	"""What is new as a folder opens, or the one it is in (build_dialogs.py folder_way, new_folder)."""
	there = lambda what: 'Control.IsVisible(760$PARAM[n]%d)' % what
	was = 'Control.GetLabel(760$PARAM[n]0)'
	new = 'String.IsEqual(%s,$PARAM[window]) + !String.IsEqual($PARAM[path],%s)' % (FOLDER_IN, was)
	changed = '[%s + !%s]' % (new, there(3))  # for one picture
	held = lambda what, then: control('group', vis('[%s + [%s]] | [!%s + %s]' % (changed, then, changed, there(what))), id='760$PARAM[n]%d' % what)
	fades = effect('fade', '0', '100', '180')
	# in that picture the lists don't know yet which way it was: the new rows aren't drawn
	waits = anim('Conditional', effect('fade', '0', '100', '180', delay='150'), condition=changed, reversible='false')
	each = lambda *effects, out='': [anim('Conditional', *effects, condition=' + '.join(c for c in (odd + there(1), out) if c), reversible='false') for odd in ('', '!')]
	rows_ = lambda by: [fades, effect('slide', '%d,0' % by, '0,0', str(COMES_IN), **OUT), settled(COMES_IN)]
	of = dict(n='0', window=None, path=None)
	return [include('L_FolderWay', held(1, '!' + there(1)), held(2, '$PARAM[out]'), control('group', vis(new), id='760$PARAM[n]3'), params={**of, 'out': None}),
	        include('L_FolderWas', control('textbox', *box(-900, -100, 800, 40), E('font', 'L_Small'), E('label', '$INFO[$PARAM[path]]'), id='760$PARAM[n]0'), params=dict(n='0', path=None)),
	        include('L_FolderRows', waits, *each(*rows_(FOLDER_BY), out='!' + there(2)), *each(*rows_(-FOLDER_BY), out=there(2)), params=of),
	        include('L_FolderFades', waits, *each(fades), params=of)]


# Kodi's own pages (build_media.py media_page, the guide, the login), and those that are dialogs to Kodi (the channel and group managers, a game's
# controls...): what is in them comes in as they open. The page itself, black with its light and the time, is there at once: so is the one before, mostly.
# Between two of live TV's it comes from the side of the one that opens, in the order of TV_PAGES, and the light on the rows glides from where it was.
OVER = 'Window(Home).Property(lumen.over.%s)'  # a dialog that is a page is open
TV_ROW = 'Window(Home).Property(lumen.tv.row)'  # the row the light was on in the page of live TV that closed; empty: on none
TV_PAGES = (('channels', ('channels',)), ('guide', ('guide',)), ('recordings', ('recordings',)), ('timers', ('timers', 'timerrules')), ('search', ('search',)), ('providers', ('providers',)))
RISE, SIDE = '0,28', 20  # from how far


def tv_windows(name):
	"""Kodi's windows that show this page: TV's before the radio's. The providers', which are new in Kodi 22, by their numbers, as Kodi 21 logs an error for a name it
	doesn't know."""
	if name == 'providers':
		return ['10712', '10713']
	return [kind + w for kind in ('tv', 'radio') for w in dict(TV_PAGES)[name]]


def tv_ways():
	"""Expressions: this page of live TV opens from one that comes before it, or after it."""
	names, out = [name for name, _ in TV_PAGES], []
	for i, name in enumerate(names):
		mine = tv_windows(name)
		others = lambda some: ['Window.Previous(%s)' % w for n in some for w in tv_windows(n)]
		among = lambda way: ['Window.Previous(%s) + [%s]' % (w, ' | '.join('Window.IsActive(%s)' % v for v in rest)) for n, w in enumerate(mine) for rest in (mine[n + 1:] if way > 0 else mine[:n],) if rest]
		out += [E('expression', ' | '.join('[%s]' % c for c in others(names[:i]) + among(1)), name='L_TVLater_' + name),
		        E('expression', ' | '.join('[%s]' % c for c in others(names[i + 1:]) + among(-1)), name='L_TVEarlier_' + name)]
	return out


def comes(window, tv=None, but=None):
	"""(what most of a page does as it opens, what the line over its title does, what the light on its rows does). window: its name for tells_folder();
	tv: of TV_PAGES. but: a condition for when it has another movement."""
	opens = '!String.IsEqual(%s,%s)' % (FOLDER_IN, window) + (' + !' + but if but else '')
	only = lambda name, **more: use_if('!' + LITE, name, opens=opens, **more)
	if not tv:
		return only('L_Comes'), only('L_ComesFade'), only('L_Comes')
	ways = dict(later='$EXP[L_TVLater_%s]' % tv, earlier='$EXP[L_TVEarlier_%s]' % tv)
	return only('L_ComesTV', **ways), only('L_ComesFade'), only('L_ComesTVLight', **ways)


def tv_leaves(rows=True):
	"""What a page of live TV does as it closes, for the next one's light."""
	has = 'Control.HasFocus(50)'
	return ([E('onunload', 'SetProperty(lumen.tv.row,$INFO[Container(50).Position],home)', condition=has)] if rows else []) + [E('onunload', 'ClearProperty(lumen.tv.row,home)', condition='![%s]' % has if rows else None)]


def tv_light_was():
	"""For the guide, whose light is in its grid: the one on a row of the page before goes out where it was."""
	opens = '!String.IsEqual(%s,guide) + [$EXP[L_TVLater_guide] | $EXP[L_TVEarlier_guide]]' % FOLDER_IN
	return control('group', vis('!%s + %s' % (LITE, opens)), anim('Hidden', effect('fade', '100', '0', '160')),
	               *[image(40, ROWS_Y + n * (ROW + 4), ROWS_W, ROW, 'lumen/list_pill.png', 'lumen_focus', '32', 'String.IsEqual(%s,%d)' % (TV_ROW, n)) for n in range(ROWS_SEEN)])


def over_page(name, back, *controls):
	"""A page that is a dialog to Kodi, over the one it was opened from: its background fades in, what is in it comes from the right as into a folder, and
	both go again. For the window."""
	only = lambda include_: use_if('!' + LITE, include_, opens='String.IsEmpty(%s)' % OVER % name)
	return [E('onload', 'SetProperty(lumen.over.%s,1,home)' % name), E('onunload', 'ClearProperty(lumen.over.%s,home)' % name),
	        E('controls', control('group', only('L_OverGround'), *back), control('group', only('L_OverIn'), *controls))]


def come_includes():
	opens = '[$PARAM[opens]]'
	later, earlier = '[$PARAM[later]]', '[$PARAM[earlier]]'
	way = lambda when, by, first='0': from_there(when, effect('fade', first, '100', '200'), effect('slide', by, '0,0', str(COMES_IN), **OUT), settled(COMES_IN))
	rise = lambda when: way(when, RISE, '40')  # not from nothing: the page before is gone at once
	pitch, rows_ = ROW + 4, range(1, ROWS_SEEN)
	known = '%s + [%s | %s] + !String.IsEmpty(%s)' % (opens, later, earlier, TV_ROW)
	glide = lambda when, by: from_there('%s + %s' % (known, when), effect('slide', '0,%d' % by, '0,0', str(COMES_IN), **OUT))
	tv = {'opens': None, 'later': None, 'earlier': None}
	goes = lambda *effects: anim('WindowClose', *effects, reversible='false')
	out, in_ = 90, 90  # the page under it is out of sight before what is on this one comes, and this one before that is back: else their titles are over each other
	return [*tv_ways(),
	        include('L_Comes', rise(opens), params={'opens': None}),
	        include('L_ComesFade', from_there(opens, effect('fade', '0', '100', '200')), params={'opens': None}),
	        include('L_ComesTV', rise('%s + !%s + !%s' % (opens, later, earlier)), way('%s + %s' % (opens, later), '%d,0' % SIDE), way('%s + %s' % (opens, earlier), '-%d,0' % SIDE), params=tv),
	        # it was on row n and will be on row m: n rows further down at first, and m less
	        include('L_ComesTVLight', use('L_ComesTV', opens='%s + ![%s]' % (opens, known), later='$PARAM[later]', earlier='$PARAM[earlier]'),
	                *[glide('String.IsEqual(%s,%d)' % (TV_ROW, n), n * pitch) for n in rows_], *[glide('Container(50).Position(%d)' % n, -n * pitch) for n in rows_], params=tv),
	        include('L_OverGround', from_there(opens, effect('fade', '0', '100', str(out))), goes(effect('fade', '100', '0', '140', delay=str(out - 20))), params={'opens': None}),
	        include('L_OverIn', from_there(opens, effect('fade', '0', '100', '200', delay=str(in_ - 20)), effect('slide', '28,0', '0,0', str(COMES_IN), delay=str(in_ - 20), **OUT), settled(COMES_IN + in_)),
	                goes(effect('fade', '100', '0', str(out)), effect('slide', '0,0', '14,0', str(out), tween='sine', easing='in')), params={'opens': None})]


def tab_includes():
	"""The tabs over a page's rows (tab_line): one bar as wide as the rows, and one light pill in it that slides to the tab that gets the focus, as
	the posters' ring does (Includes_Lumen.xml L_GlideStep: the same time and easing). More tabs than places: at the bar's ends the names slide under
	the pill instead, and an arrow beside the bar says that there are more.
	Every place is as wide: a skin can't know how wide Kodi makes an 'auto' button, nor the pill where the next one starts. English has five; the
	names of other languages are longer, so four; wide: four in English too. Read when a window loads: changing the language reloads the skin.
	Container(of).Position(n), also of a grouplist: the focused one's place among those in sight; it stays when the focus goes to the rows, and
	while the names slide (GUIControlGroupList.cpp Process). But Kodi only notes it as it draws: where a tab and then a row get the focus before the first
	picture, as after the skin was loaded again, it stays 0. So a page that does that also says which tab it is (kept1...: tab_line)."""
	at = lambda n: 'Container($PARAM[of]).Position(%d)' % n
	kept = lambda places: {'kept%d' % n: '$PARAM[kept%d]' % n for n in range(1, places)}
	unsaid = {k: 'false' for k in kept(max(TAB_PLACES))}
	count = 'Container($PARAM[of]).NumItems'
	lands = from_there('[$PARAM[lands]] + !' + LITE, effect('fade', '0', '100', '1', delay=FLIGHT))  # after the poster's light has come (L_LightIn)
	pill_ = lambda w, colour, *more: control('image', E('width', w), E('height', PILL_H), E('texture', 'lumen/pill.png', border='32', colordiffuse=colour), *more)

	def glide(places, time):
		return include('L_TabGlide%d%s' % (places, '' if time > 1 else 'Lite'), *[
			E('include', *[E('param', name=k, value=v) for k, v in (('at', '[%s | [$PARAM[kept%d]] | [$PARAM[soon] + Integer.IsGreater(%s,%d)]] + $PARAM[held]' % (' | '.join(at(m) for m in range(n, places)), n, count, n)), ('by', '%d,0' % TAB_PLACES[places]), ('time', str(time)))], content='$PARAM[step]') for n in range(1, places)],
			params={'of': None, 'held': None, 'step': 'L_GlideStep', 'soon': 'false', **unsaid})  # soon: at the last place already

	def bar(places):
		w = TAB_PLACES[places]
		return include('L_TabBar%d' % places,
			*[pill_(n * w, 'FF1E1E23', vis('Integer.IsEqual(%s,%d)' % (count, n))) for n in range(1, places)],
			pill_(places * w, 'FF1E1E23', vis('Integer.IsGreater(%s,%d)' % (count, places - 1))),
			control('group', E('include', E('param', name='set', value='$PARAM[of]'), content='L_WrapHides', condition='!' + LITE), *[E('include', *[E('param', name=k, value='$PARAM[%s]' % k) for k in ('of', 'held', *kept(places))], content='L_TabGlide%d%s' % (places, lite), condition=on)
			                   for lite, on in (('', '!' + LITE), ('Lite', LITE))],
			        # the grey one under the light, until that has come back from the rows
			        pill_(w, 'FF55555C', vis('![$PARAM[lit]]'), E('include', 'L_TabStays', condition='$PARAM[travels] + !' + LITE)),
			        pill_(w, 'lumen_focus', vis('$PARAM[lit]'), E('include', E('param', name='when', value='$PARAM[lit]'), content='L_AfterTravel', condition='$PARAM[travels] + !' + LITE), lands)),
			# around the end (Includes_Lumen.xml L_WrapFlags)
			use_if('!' + LITE, 'L_TabAround%d' % places, of='$PARAM[of]', lit='$PARAM[lit]', held='$PARAM[held]', **kept(places)))

	def around_(places):
		light = lambda name, at: control('group', use(name, set='$PARAM[of]', shown='$PARAM[lit]', x='12', left='!Integer.IsEqual(Container($PARAM[of]).CurrentItem,%s)' % at), pill_(TAB_PLACES[places], 'lumen_focus'))
		return include('L_TabAround%d' % places, use('L_WrapTabs', of='$PARAM[of]', has='$PARAM[lit]'), light('L_WrapStart', '1'),
			control('group', use('L_TabGlide%d' % places, of='$PARAM[of]', held='$PARAM[held]', step='L_EndStep', soon='Control.IsVisible(76$PARAM[of]2)', **kept(places)), light('L_WrapEnd', count)))
	arrow = lambda x, way, more: image(x, (PILL_H - 40) // 2, 40, 40, 'lumen/spin_%s.png' % way, 'lumen_text_dim', None, None, vis('Container($PARAM[of]).' + more))
	of = [E('param', name=k, value='$PARAM[%s]' % k) for k in ('of', 'lit', 'held', 'travels', 'lands', *unsaid)]

	def travel_(places):
		"""The light on its way between a tab and a row, as wide as either: its corners, which only slide, and what is between them, which
		stretches. It is where the tab's or the row's own light is all the time, and seen for as long as the way takes, and a little more."""
		w, corner = TAB_PLACES[places], lambda x, y, *more: control('image', *box(x, y, 64, 64), E('texture', 'lumen/list_pill.png', border='32', colordiffuse='lumen_focus'), *more)
		rows = '![$PARAM[lit]]'
		step = lambda by, at=rows: use('L_GlideStep', at=at, by=by, time='180')
		wider, higher = step('%d,0' % (ROWS_W - w)), step('0,%d' % (ROW - PILL_H))

		def between(x, y, w_, h, to_w, to_h):
			end = '%.4f,%.4f' % (100 * to_w / w_, 100 * to_h / h)
			return control('group', *box(x, y, w_, h), control('image', *box(0, 0, w_, h), E('texture', 'lumen/white.png', colordiffuse='lumen_focus'), *[
				anim('Conditional', effect('zoom', a, b, '180', center='0,0', tween='cubic', easing='out'), reversible='false', condition=when) for a, b, when in (('100', end, rows), (end, '100', '$PARAM[lit]'))]))
		return include('L_TabTravel%d' % places, control('group', *box(40, PILLS_Y, ROWS_W, PILL_H), vis('$PARAM[shown]'),
			*[anim('Conditional', effect('fade', '100', '0', '1', delay='220'), reversible='false', condition=when) for when in ('$PARAM[lit]', rows)],
			control('group', step('0,%d' % (ROWS_Y - PILLS_Y)), *[step('0,%d' % SETTINGS_ROW, '%s + Control.IsVisible(76$PARAM[of]4) + [$PARAM[at%d]]' % (rows, n)) for n in range(1, ROWS_SEEN)],
			        control('group', use('L_TabGlide%d' % places, of='$PARAM[of]', held='[$PARAM[lit]]', **kept(places)),
			                between(31, 0, w - 62, PILL_H, ROWS_W - 62, ROW), between(0, 31, w, PILL_H - 62, ROWS_W, ROW - 62),
			                corner(0, 0), corner(0, 0, higher), corner(w - 64, 0, wider), corner(w - 64, 0, wider, higher)))),
			# the rows had the focus a frame ago: before that Kodi still says which one it was the last time, maybe on another page
			control('group', vis(rows), id='76$PARAM[of]4'),
			params={**{k: None for k in ('of', 'lit', 'shown')}, **{'at%d' % n: 'false' for n in range(1, ROWS_SEEN)}, **unsaid})

	def to_wall(places, plain):
		"""The same to a wall of cards (addon_browser): the light grows to the size of a card, and on the way what fills it goes, so what arrives is the ring around that card.
		Each piece slides or gets longer, for the corners to stay round and the lines as thick; none lies over another of its kind, which would show as they fade.
		What fills it goes at once, and comes back last: most of the way is in the first 60 ms, and it would be a large white block. plain: the cards don't grow."""
		w, r, line = TAB_PLACES[places], PILL_H // 2, 4
		zoom, side = (100 if plain else 105) / 100, CARD_ICON + 20
		first = lambda k: round(WALL_AT[k] + 128 + (10 - 128) * zoom)  # as L_GlideRing's there: 10 px in the cell, around its card's middle
		wide = high = round(side * zoom)
		lit, wall = '$PARAM[lit]', '![$PARAM[lit]]'
		step = lambda x, y, at=wall: use('L_GlideStep', at=at, by='%d,%d' % (x, y), time=str(TRAVELS)) if x or y else None
		both = lambda kind, start, end, **more: [anim('Conditional', effect(kind, a, b, str(TRAVELS), tween='cubic', easing='out', **more), reversible='false', condition=when) for a, b, when in ((start, end, wall), (end, start, lit))]
		fades = lambda *ways: [anim('Conditional', effect('fade', a, b, str(time), delay=str(delay)), reversible='false', condition=when) for a, b, time, delay, when in ways]
		grown = lambda x, y, across, down: both('zoom', '%.4f,%.4f' % (across[0], down[0]), '%.4f,%.4f' % (across[1], down[1]), center='%d,%d' % (x, y))
		same = 100, 100
		# only the upper corners of the pill, or the lower ones: Kodi draws no more of a picture cut in nine than has room
		cap = lambda y, border, *more: control('image', *box(0, y, w, r), E('texture', 'lumen/pill.png', border=border, colordiffuse='lumen_focus'), *more)
		fill = control('group', *fades(('100', '0', 50, 0, wall), ('0', '100', 100, 70, lit)), *(grown(0, 0, (100, 100 * wide / w), same) if wide != w else []),
			cap(0, '%d,%d,%d,0' % (r, r, r)), control('image', *box(0, r, w, high - 2 * r), E('texture', 'lumen/white.png', colordiffuse='lumen_focus'), *grown(0, r, same, (0, 100))), cap(r, '%d,0,%d,%d' % (r, r, r), step(0, high - PILL_H)))
		corner = lambda right, low: control('image', *box(w - r if right else 0, r if low else 0, r, r), E('texture', 'lumen/ring_tile_way.png', **({'flipx': 'true'} if right else {}), **({'flipy': 'true'} if low else {})), step(wide - w if right else 0, high - PILL_H if low else 0))
		across = lambda low: control('group', step(0, high - PILL_H) if low else None, image(r, PILL_H - line if low else 0, w - 2 * r, line, 'lumen/white.png', None, None, None, *(grown(r, 0, (100, 100 * (wide - 2 * r) / (w - 2 * r)), same) if wide != w else [])))
		upright = lambda right: control('group', step(wide - w, 0) if right else None, image(w - line if right else 0, r, line, high - 2 * r, 'lumen/white.png', None, None, None, *grown(0, r, same, (0, 100))))
		outline = control('group', *fades(('0', '100', 30, 0, wall), ('100', '0', 60, TRAVELS - 60, lit)), *[corner(right, low) for right in (0, 1) for low in (0, 1)], across(0), across(1), upright(0), upright(1))
		further = lambda what, n, most: '%s + [%s]' % (wall, ' | '.join('Container($PARAM[wall]).%s(%d)' % (what, k) for k in range(n, most)))
		return include('L_TabToWall%d%s' % (places, 'Plain' if plain else ''), control('group', *box(40, PILLS_Y, ROWS_W, PILL_H), *fades(('100', '0', 1, TRAVELS + 40, lit), ('100', '0', 1, TRAVELS, wall)),
			step(first(0) - 40, first(1) - PILLS_Y), *[step(CARD_WIDE, 0, further('Column', n, WALL_ACROSS)) for n in range(1, WALL_ACROSS)], *[step(0, CARD_HIGH, further('Row', n, WALL_DOWN)) for n in range(1, WALL_DOWN)],
			control('group', use('L_TabGlide%d' % places, of='$PARAM[of]', held='$PARAM[held]'), fill, outline)), params={'of': None, 'lit': None, 'held': None, 'wall': None})
	return [include('L_TabStays', anim('Hidden', effect('fade', '100', '100', '200'))), *[travel_(places) for places in TAB_PLACES], *[to_wall(places, plain) for places in TAB_PLACES for plain in (False, True)], *[glide(places, time) for places in TAB_PLACES for time in (180, 1)], *[bar(places) for places in TAB_PLACES], *[around_(places) for places in TAB_PLACES],
	        include('L_TabBar', control('group', *box(40, PILLS_Y, ROWS_W, PILL_H),
	                                    E('include', *of, content='L_TabBar5', condition='!$PARAM[wide] + ' + ENGLISH),
	                                    E('include', *of, content='L_TabBar4', condition='$PARAM[wide] | !' + ENGLISH),
	                                    arrow(-40, 'left', 'HasPrevious'), arrow(ROWS_W + 2, 'right', 'HasNext')),
	                params={'of': None, 'lit': 'true', 'held': 'true', 'wide': 'false', 'travels': 'false', 'lands': 'false', **unsaid}),
	        *[include('L_TabPlace%d' % places, E('width', w)) for places, w in TAB_PLACES.items()]]


TRAVELS = 180  # ms: the light from a tab to a row, or to a card
AWAY, NEAR, LEAVES_IN, COMES_IN = 10, 16, 100, 240  # px and ms: a hint of what Home's tabs do (build_home.py tab_moves), as these are gone through quickly


def turn_includes():
	"""What is under the tabs, from one to the next: what is left fades as it goes a little way against the light, and the next one fades in with the end of
	that way. Around the end too: from the last tab on to the first one the rows go as to any later tab, the way that was pressed.
	L_TabWay, before all of it, and L_TabWas, after it, say which way that was. L_TabTurns: for a control of one tab; before, since: while the focus is on
	an earlier tab, on a later one; set: for the ids of L_TabWay and L_TabWas (WAYS). L_TabTurnsIn: the same without
	the way out, for what Kodi changes itself. L_TabCrossfades: only the fade, for what is beside the rows.
	Kodi has only one list for all categories of its own sections, and fills it again as the focus comes to a tab: what was in it is gone at once, and
	only the new rows can move (L_TabRows)."""
	slide = lambda start, end, when, time, delay=None: anim('Conditional', effect('slide', '%d,0' % start, '%d,0' % end, str(time), **({'delay': str(delay)} if delay else {}), tween='cubic', easing='out'), reversible='false', condition=when)
	later, gone = 'Control.IsVisible(75$PARAM[set]91)', '[$PARAM[before]] | [$PARAM[since]]'
	way = [e for which, side in ((later, 1), ('!' + later, -1)) for e in (slide(0, -side * AWAY, '[%s] + %s' % (gone, which), LEAVES_IN), slide(side * NEAR, 0, '![%s] + %s' % (gone, which), COMES_IN, 40))]
	fade_in = anim('Visible', effect('fade', '0', '100', '180', delay='40'), settled(COMES_IN + 40))
	fade_out = anim('Hidden', effect('fade', '100', '0', str(LEAVES_IN)))
	was = lambda n: 'Control.IsVisible(75$PARAM[set]%02d)' % n
	now = 'Container($PARAM[of]).CurrentItem'
	# while the focus is in the rows Kodi says -1 for the tab: that is no earlier one (Kodi's own sections keep the number)
	on_tabs = 'Integer.IsGreater(%s,0)' % now
	went = lambda how: ' | '.join('[%s + Integer.Is%s(%s,%d)]' % (was(n), how, now, n) for n in range(1, CATEGORIES + 1))
	count, last = 'Container($PARAM[of]).NumItems', 'Integer.IsEqual(%s,Container($PARAM[of]).NumItems)' % now
	# around the end; two tabs have none
	on, back = '%s + Integer.IsEqual(%s,1)' % (was(0), now), '%s + %s + Integer.IsGreater(%s,2)' % (was(1), last, count)
	on_later, earlier = '[%s] | [[%s] + ![%s]]' % (on, went('Greater'), back), '[%s] | [[%s] + ![%s]]' % (back, went('Less'), on)
	earlier = '%s + [%s]' % (on_tabs, earlier)
	# from one tab to any that a key goes to, one of the three begins; two wouldn't do: the first and the last can both be odd
	thirds = [last, '!%s + Integer.IsOdd(%s)' % (last, now), '!%s + Integer.IsEven(%s)' % (last, now)]
	return [include('L_TabTurns', *way, fade_in, fade_out, params={'set': None, 'before': 'false', 'since': 'false'}),
	        include('L_TabTurnsIn', *way, fade_in, params={'set': None, 'before': 'false', 'since': 'false'}),
	        include('L_TabCrossfades', anim('Visible', effect('fade', '0', '100', '180')), fade_out),
	        # there since the light went on to a later tab, and until it goes back
	        include('L_TabWay', control('group', vis('%s | [Control.IsVisible(75$PARAM[set]91) + ![%s]]' % (on_later, earlier)), id='75$PARAM[set]91'), params={'of': None, 'set': None}),
	        include('L_TabWas', *[control('group', vis('Integer.IsEqual(%s,%d)' % (now, n)), id='75$PARAM[set]%02d' % n) for n in range(1, CATEGORIES + 1)],
	                control('group', vis('%s + Integer.IsGreater(%s,2)' % (last, count)), id='75$PARAM[set]00'), params={'of': None, 'set': None}),
	        include('L_TabRows', *[anim('Conditional', effect('fade', '0', '100', '180'), effect('slide', '%d,0' % by, '0,0', str(COMES_IN), tween='cubic', easing='out'), settled(COMES_IN), reversible='false',
	                                    condition='%s + %sControl.IsVisible(75$PARAM[set]91)' % (which, no)) for which in thirds for no, by in (('', NEAR), ('!', -NEAR))], params={'of': None, 'set': None}),
	        include('L_TabHelp', *[anim('Conditional', effect('fade', '0', '100', '180'), reversible='false', condition=when) for when in thirds], params={'of': None})]


WAYS = {3: '3', 9000: '90'}  # of a page's tabs, by their id: Kodi keeps 24 bits of the id in Control.IsVisible, and 75900091 is more
CATEGORIES = 14  # the most that a section of Kodi's or an add-on's settings has here; past them the rows just change


def turns(e, before='', since='', name='L_TabTurns'):
	"""e, the content of one tab (turn_includes)."""
	e.children.append(use_if('!' + LITE, name, **({'set': WAYS[9000]} if name != 'L_TabCrossfades' else {}), **{k: v for k, v in (('before', before), ('since', since)) if v}))
	return e


def category_turns(rows, help_):
	"""Kodi's rows and the help beside them, with what tells them where the tabs' light went: (before the rows, after them)."""
	rows.children.append(use_if('!' + LITE, 'L_TabRows', of='3', set=WAYS[3]))
	help_.children.append(use_if('!' + LITE, 'L_TabHelp', of='3'))
	return which_way(3)


def which_way(of):
	return use_if('!' + LITE, 'L_TabWay', of=str(of), set=WAYS[of]), use_if('!' + LITE, 'L_TabWas', of=str(of), set=WAYS[of])


def tab(id, *more, focused='$VAR[L_InkTabNear]', wide=False):
	"""A tab's name, over the bar (tab_includes). A toggle button: its second look is the current tab's while the focus is in the rows; the pill
	under it is the bar's."""
	width = [E('width', TAB_PLACES[4])] if wide else [E('include', 'L_TabPlace5', condition=ENGLISH), E('include', 'L_TabPlace4', condition='!' + ENGLISH)]
	return control('togglebutton', *width, E('height', PILL_H), E('font', 'L_Menu'), E('textcolor', 'lumen_text_dim'),
	               E('focusedcolor', focused), E('disabledcolor', 'lumen_disabled'), E('align', 'center'), E('aligny', 'center'),
	               E('textoffsetx', 5), E('include', 'L_InkLeft', condition='!' + LITE), *[E(name) for name in ('texturefocus', 'texturenofocus', 'alttexturefocus', 'alttexturenofocus')], *more, id=id)


def tab_line(id, down, lit, *tabs, held=None, wide=False, left=(), rows=None, wall=None, row=None, kept=()):
	"""The tabs and their bar. row: the first page's row that this page's posters are in: the light comes from there (light_goes). lit: a condition, while the focus is in them, not in the rows. held: one for the pill to leave the first tab at all.
	kept: for a page that goes to a tab and on to a row as it opens: (a condition for 'the tab in place 1 or a later one had the focus last', 2...).
	left: what down does, when it isn't just going to a control (down). rows: when what is under them is rows that light up, (a condition,
	while they have the focus; a function that gives one for 'the n-th in sight, from 0, or a later one, has the light'): the light then goes from the tab
	to the row and back, as if it were one. wall: the number of a wall of cards that is under them instead: the light goes to the card and becomes its ring."""
	place = lambda which: in_place(id, '[%s]' % lit, which)
	kept = {'kept%d' % n: when for n, when in enumerate(kept, 1)}
	travel = [ink_clocks('8', lit, place('Odd'), place('Even'))]
	if rows:
		has, reached = rows
		params = dict(of=str(id), lit=lit, shown='[%s] | [%s]' % (lit, has), **{'at%d' % n: reached(n) for n in range(1, ROWS_SEEN)}, **kept)
		travel += [far_clocks('8', lit), far_clocks('0', '![%s]' % lit)] + [use_if('!%s + %s' % (LITE, on), 'L_TabTravel%d' % places, **params) for places, on in ([(4, 'true')] if wide else [(5, ENGLISH), (4, '!' + ENGLISH)])]
	if wall:
		travel += [far_clocks('8', lit)] + [use_if('!%s + %s + %sSkin.HasSetting(lumen_no_zoom)' % (LITE, on, no), 'L_TabToWall%d%s' % (places, plain), of=str(id), lit=lit, held=held or 'true', wall=str(wall))
		                                    for places, on in ((5, ENGLISH), (4, '!' + ENGLISH)) for no, plain in (('!', ''), ('', 'Plain'))]
	if row is not None:
		come = [use_if('!%s + %s' % (LITE, on), 'L_LightIn%d' % places, **{'at%d' % c: when for c, when in sections_of(row, 'Window.IsActive')}) for places, on in ([(4, 'true')] if wide else [(5, ENGLISH), (4, '!' + ENGLISH)])]
		for e in come:
			e.flies = True
		travel += come
	return [use('L_TabBar', of=str(id), lit=lit, **({'lands': FROM_HUB} if row is not None else {}), **({'held': held} if held else {}), **({'wide': 'true'} if wide else {}), **({'travels': 'true'} if rows or wall else {}), **kept), *travel,
	        control('grouplist', *box(40, PILLS_Y, ROWS_W, PILL_H), E('orientation', 'horizontal'), E('itemgap', 0),
	                use('L_Scroll', time='180'), *(left or [E('ondown', down)]), E('onup', id), *tabs, id=id)]


def to_tabs(id):
	"""Back in what is under a page's tabs (or beside it) goes up to them, and only from there does it leave. Said on a grouplist it is for all in it: Kodi
	gives it to each control, those it makes itself too (CGUIControlGroupList::AddControl)."""
	return E('onback', id)


def pill_line(id, down, *pills):
	"""A page's options in a line, over the rows; it scrolls when they don't all fit."""
	return control('grouplist', *box(40, PILLS_Y, SCREEN_W - 80, PILL_H), E('orientation', 'horizontal'), E('itemgap', 8),
	               use('L_Scroll', time='200'), E('ondown', down), E('onup', id), *pills, id=id)


def beside(texture):
	"""A list page's drawing, beside its rows, where the focused item's picture would be. The shapes start about 70 px in: they line up with
	the words under them."""
	return drawing(BESIDE_X - 62, ROWS_Y - 14, 500, texture)


def art_above(texture):
	"""A section's drawing on its own page: as large and nearly where it was on the first page (ART), behind the tabs. A little more to the
	right, so that it doesn't touch the rows; its shapes start about 90 px in, over the words under them."""
	return stays(*drawing(ART_X, ART_Y, ART[2], texture, carried(ART[0] - ART_X, ART[1] - ART_Y, FROM_HUB)))


def page_title(text=None, id=None):
	"""A settings page's name, which was a little lower on the first page."""
	return label(40, TITLE_Y, 1160, 96, 'L_Title', 'lumen_text', text, id, None, carried(0, 204 - TITLE_Y, FROM_HUB))


def beside_one(icon, first, second, text, lines=12):
	"""What the focused item of a list or a wall is, under the page's drawing: its icon (icon(x, y, size)), two short lines at the icon's
	right (first, second: label()'s arguments from the font on) and its text under them; one longer than this scrolls up."""
	x, w = BESIDE_X + BESIDE_ICON + 20, BESIDE_W - BESIDE_ICON - 20
	return [icon(BESIDE_X, HELP_Y, BESIDE_ICON), *[label(x, y, w, 40, *line) for y, line in ((HELP_Y + 4, first), (HELP_Y + 44, second))],
	        control('textbox', *box(BESIDE_X, HELP_Y + BESIDE_ICON + 20, BESIDE_W, plot(lines)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('label', text),
	                E('autoscroll', '!System.IdleTime(60)', delay='4000', time='1500', repeat='6000'))]


def plot(n):
	"""How high a box of n lines of L_Plot is: 33 px each, and the last one's tails."""
	return 33 * n + 7


def help_beside(text=None, id=None, lines=15):
	"""What the focused setting does, beside the rows; a text longer than this scrolls up."""
	return control('textbox', *box(BESIDE_X, HELP_Y, BESIDE_W, plot(lines)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'),
	               E('label', text) if text else None,
	               E('autoscroll', '!System.IdleTime(60)', delay='4000', time='1500', repeat='6000'), id=id)


def settings_category():
	"""SettingsCategory.xml (Kodi's settings sections: System, Services, PVR, Player, Media, Interface, Games;
	xbmc/settings/windows/GUIWindowSettingsCategory.cpp on CGUIDialogSettingsBase): 2 heading, grouplist 3 the
	categories (template button 10), grouplist 5 the settings (templates 7-15), 6 description, 20 the settings level
	button (Kodi sets its label). Lumen: a title page, as a show's: the name, the categories in a line as its
	seasons, and the settings under them; beside those, the section's drawing and the focused setting's help."""
	bar, names = over_rows(tab_line(3, 5, IN_TABS, rows=KODI_ROWS, row=1))
	rows = control('grouplist', *box(40, ROWS_Y, ROWS_W, ROWS_H), E('itemgap', 4), E('pagecontrol', 60), E('onup', 3), E('ondown', 5), E('onright', 9001), to_tabs(3), id=5)
	help_ = help_beside(id=6, lines=13)
	way, was = category_turns(rows, help_)
	return E('window', *light_left(3, IN_TABS, *[(key, 'Window.IsActive(%s)' % window) for window, key in SECTIONS.items()], rows=KODI_ROWS), *builds_home(*SECTIONS), page_opens(FROM_HUB),
	         E('controls', *goes_home(*lit_page('L_LightCategory', [(art, 'Window.IsActive(%s)' % window) for window, art in SECTIONS.items()]),
	           *art_above('$VAR[L_SectionArt]'),
	           label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[5]'), CLOCK, page_title(id=2), *arrives(FROM_HUB,
	           help_, *bar), way, *arrives(FROM_HUB, copies(rows, *SETTING_ROWS, first=UNDER_TITLE, comes=IN_ROWS), spread=True), was, use_if('!' + LITE, 'L_Wave'), *arrives(FROM_HUB, *names,
	           use('L_ScrollBar', of='5', left='1300', top=str(ROWS_Y + 4), height=str(ROWS_H - 8)),
	           buttons_row(9001, 1340, 976, 540, [pill_button(20, None, None, E('onclick', 'SettingsLevelChange'))], E('onleft', 5), E('onup', 3), to_tabs(3))), leaves(1)),
	           # Kodi copies button 10 for each category. While the focus is in the rows it would draw the current one's copy of a plain
	           # button at half alpha, but selects a toggle button's (CGUIDialogSettingsBase::DoProcess)
	           tab(10, focused='$VAR[L_CategoryNow]'), *setting_templates(ROWS_W, title_h=44)))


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
	h = 8 * SETTINGS_ROW + 28 - 4  # eight rows and, in Lite, a line between two of them, as most of these have
	return E('window', column_opening(),
	         E('controls', veil('!' + FULLSCREEN), veil_side(FULLSCREEN, player=True), column(
	           column_title(48, 2, width=w),
	           copies(control('grouplist', *box(0, top, w), *height_of(8 * SETTINGS_ROW - 4, lite=h), E('itemgap', 4), E('pagecontrol', 60),
	                          E('onright', 60), E('ondown', 9001), E('onup', 9001), id=5), *SETTING_ROWS, first=UNDER_TITLE),
	           use('L_ScrollBar', of='5', left=str(w + 14), top=str(top + 4), height=str(h - 8)),
	           help_text(6, 36, top + h + 14, w - 72, 96),
	           buttons_row(9001, 0, 976, w, [28, 29, 30], E('onup', 5), E('ondown', 5), align='left'),
	           *setting_templates(w, title_h=44, slider=150, value=160), x=WIDE_X)),
	         type='dialog')


# --- SettingsProfile.xml, LoginScreen.xml: the profiles ----------------------------------------------------------------

NEW_ONE = 'String.IsEqual(%s.Label,$LOCALIZE[20058])'  # the profiles' last item: 'Add profile...'
NO_FACE = 'String.IsEmpty(%s.Icon) | String.StartsWith(%s.Icon,default)'  # Kodi: none in one window, its own drawing in the other
IN_USE = 'String.IsEqual(%s.Label,System.ProfileName)'


WHO_GLIDES = 320  # ms: how long the face of who was chosen takes to the middle of the login
LIT, UNLIT, INK = 'FFEADBC0', 'FF2C2C33', 'FF141418'  # the light in Lumen's mark; a disc it doesn't reach; what is written on the light


def face(x, y, size, on, font):
	"""A profile's picture, in the shape of the user's Corners (a circle, a rounded square, a square: make_textures.py face_r); without
	one, its initial, on the light when it has the focus (on); for a new profile, an outline and a plus. Which of them it is comes from
	variables (profile_vars), not <visible>: a list works those out when a row changes, conditions in every frame."""
	plus = round(size * .3)
	return control('group', *box(x, y, size, size), image(0, 0, size, size, 'lumen/mask_face.png', '$VAR[L_FaceDisc%s]' % ('On' if on else '')),
		control('image', *box(0, 0, size, size), E('texture', '$VAR[L_FacePicture]', background='true', diffuse='lumen/mask_face.png', colordiffuse=None if on else OTHERS),
		        E('aspectratio', 'scale', scalediffuse='false')),
		label(0, 0, size, size, font, INK if on else 'CCFFFFFF', '$VAR[L_FaceInitial]', None, 'center'),
		image(0, 0, size, size, '$VAR[L_FaceNew]', 'FFFFFFFF' if on else '38FFFFFF'),
		image((size - plus) // 2, (size - plus) // 2, plus, plus, '$VAR[L_FacePlus]', 'FFFFFFFF' if on else 'CCFFFFFF'))


def profile_vars():
	"""What is said of a profile: under its name, and of the one with the focus."""
	one = 'Container(2).ListItem'
	since = '   $INFO[%s.Label2,$LOCALIZE[31162] ]' % one
	none, new = NO_FACE.replace('%s', 'ListItem'), NEW_ONE % 'ListItem'
	disc = lambda colour: [('00FFFFFF', '%s | ![%s]' % (new, none)), (colour, None)]
	return [variable('L_FaceDisc', *disc(UNLIT)), variable('L_FaceDiscOn', *disc(LIT)), variable('L_FacePicture', ('$INFO[ListItem.Icon]', '!%s + ![%s]' % (new, none))),
	        variable('L_FaceInitial', ('$INFO[ListItem.SortLetter]', '!%s + [%s]' % (new, none))),
	        variable('L_FaceNew', ('lumen/ring_face_new.png', new)), variable('L_FacePlus', ('lumen/menu_plus.png', new)),
	        variable('L_ProfileName', ('$LOCALIZE[31119]', NEW_ONE % 'ListItem'), ('$INFO[ListItem.Label]', None)),
	        variable('L_ProfileUnder', ('$LOCALIZE[31120]', IN_USE % 'ListItem'), (' ', NEW_ONE % 'ListItem'), ('$LOCALIZE[31122]', 'String.IsEmpty(ListItem.Label2)'), ('$INFO[ListItem.Label2]', None)),
	        variable('L_ProfileNow', ('[COLOR lumen_text_dim]$LOCALIZE[31120][/COLOR]' + since, IN_USE % one),
	                 ('[COLOR lumen_text_dim]$LOCALIZE[31121][/COLOR]   $INFO[%s.Label2]' % one, '!String.IsEmpty(%s.Label2)' % one), ('[COLOR lumen_text_dim]$LOCALIZE[31122][/COLOR]', None)),
	        variable('L_ProfileLock', (DOT + '$LOCALIZE[31123]', 'String.Contains(%s.Overlay,lock)' % one), (' ', None)),
	        variable('L_ProfileAbout', ('$LOCALIZE[31125]', 'String.IsEqual(%s.CurrentItem,1) + %s' % (one, IN_USE % one)),
	                 ('$LOCALIZE[31125] $LOCALIZE[31135]', 'String.IsEqual(%s.CurrentItem,1)' % one), ('$LOCALIZE[31124]', None))]


def settings_profile():
	"""SettingsProfile.xml (WINDOW_SETTINGS_PROFILES; xbmc/profiles/windows/GUIWindowSettingsProfile.cpp): list 2 the
	profiles (label, label2 the last login, the picture; the last item adds one), 4 the login screen (Kodi selects it),
	5 auto login (Kodi asks which). Lumen: as the first page of the add-ons: everyone in a row, under who the focused one is, and
	how Lumen starts under them. Who opens by itself matters when nobody is asked and there is more than one."""
	on, new = 'Control.HasFocus(%d)', NEW_ONE % 'Container(2).ListItem'
	size, cell = 240, 304

	def hero(cond, title, line, text):
		return control('group', vis(cond), label(40, 114, 1160, 96, 'L_Title', 'lumen_text', title), label(40, 218, 1160, 40, 'L_Menu', 'lumen_text', line) if line else None,
		               control('label', *box(40, 266 if line else 218, 900, 76), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('wrapmultiline', 'true'), E('label', text)))

	def card_(lit):
		picture = [face(20, 20, size, lit, 'L_Initial')]
		if lit:
			# over it, as it is left: the one without the light
			unlit = control('group', vis('!' + LITE), anim('Focus', effect('fade', '0', '0', '1'), reversible='false'), anim('Unfocus', effect('fade', '0', '100', '180'), reversible='false'), face(20, 20, size, False, 'L_Initial'))
			picture = [control('group', use('L_CardGlide', zoom='103', center='140,140', mid='140,140'), *picture, unlit)]
		name = label(0, 286, size + 40, 40, 'L_MenuFocus', 'lumen_text' if lit else 'C8FFFFFF', '$VAR[L_ProfileName]', None, 'center', STILL)
		return [*picture, dims(78, name) if lit else name,
		        label(0, 326, size + 40, 32, 'L_Small', 'lumen_text_dim', '$VAR[L_ProfileUnder]', None, 'center')]
	people = control('list', *box(30, 472, SCREEN_W - 30, 372), E('orientation', 'horizontal'), use('L_Scroll', time='200'), E('onup', 2), E('ondown', 9000),
	                 E('itemlayout', *card_(False), width=cell, height=372),
	                 E('focusedlayout', control('group', vis(on % 2), *card_(True)), control('group', vis('!' + on % 2), *card_(False)), width=cell, height=372), id=2)
	ring = use('L_GlideRing', **around(2), left='30', top='472', pitch=str(cell), w='260', h='260', texture='ring_face.png', zoom='103', center='140,140', mid='140,140', shown=on % 2 + ' + Integer.IsGreater(Container(2).NumItems,0)')
	starts = control('grouplist', *box(40, 866, ROWS_W, 2 * SETTINGS_ROW), E('itemgap', 4), E('usecontrolcoords', 'true'), E('onup', 2), E('ondown', 9000),
	                 control('radiobutton', use('L_SettingToggle', width=str(ROWS_W), switchx=str(ROWS_W - 36 - 72)), E('label', '$LOCALIZE[31117]'), id=4),
	                 control('button', use('L_SettingRow', width=str(ROWS_W)), E('label', '$LOCALIZE[31118]'), E('label2', '$INFO[System.ProfileAutoLogin]'),
	                         vis('!System.HasLoginScreen + Integer.IsGreater(System.ProfileCount,1)'), id=5), id=9000)
	return E('window', E('defaultcontrol', 2, always='true'), *section_page(('profiles', None)), page_opens(FROM_HUB),
	         E('controls', *goes_home(*lit_page('L_LightProfiles', [('profiles', None)]), *art_above('lumen/settings/profiles_art.png'),
	           label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[5]  /  $LOCALIZE[13200]'), CLOCK, *arrives(FROM_HUB,
	           hero('%s + !%s' % (on % 2, new), '$INFO[Container(2).ListItem.Label]', '$VAR[L_ProfileNow]$VAR[L_ProfileLock]', '$VAR[L_ProfileAbout]'),
	           hero('%s + %s' % (on % 2, new), '$LOCALIZE[31119]', None, '$LOCALIZE[31126]'),
	           hero(on % 4, '$LOCALIZE[31117]', '$VAR[L_AsksWho]', '$LOCALIZE[31127]'),
	           hero(on % 5, '$LOCALIZE[31118]', '$INFO[System.ProfileAutoLogin]', '$LOCALIZE[31128]'),
	           label(40, 420, 900, 40, 'L_Header', 'lumen_text', '$LOCALIZE[31115]'), people, ring, starts), leaves(2))),
	         type='window')


def login_screen():
	"""LoginScreen.xml (WINDOW_LOGIN_SCREEN: choose a profile; xbmc/profiles/windows/GUIWindowLoginScreen.cpp): 52 the profiles
	(label: the name, label2: the last login, the picture); Kodi's heading (2) and 'Profile n / m' (3) are left out. Lumen: a
	question and everyone's face in the middle of the screen, the one with the focus larger and lit, with its light on the page behind
	it; up to five stay where they are and the focus moves among them, more than that scroll. The power menu is under them. Lumen's
	service isn't running yet.
	It opens with the light, the question and the faces, one after the other. Once Kodi has loaded who was chosen (the picture stands still until then) the
	rest goes and their face glides to the middle of the screen, where Home has it over itself until it is ready (build_home.py start_picture).
	For Kodi the first picture after the standstill is still in the time before it: what starts there is over in the next one. All of this starts one
	picture later (LoginScreen's last control, 9110, is seen by the controls before it only then), and so does what keeps the page open for it: its group is
	hidden for that one picture, and Kodi leaves alone what is in a hidden group. (One that was hidden all the time would not close with the page at all.)
	The faces are new to Kodi then, and what is so from the start doesn't move: the fades and the glide wait for one more picture (9111).
	After a change of profile Kodi mistakes one setting of the skin for another until it has loaded the skin again: whether Lite is on is what Home said last
	(lumen.lite), and only where Home hasn't been there yet, as Kodi starts, the setting."""
	lite = '[String.IsEqual(Window(Home).Property(lumen.lite),1) | String.IsEmpty(Window(Home).Property(lumen.lite)) + %s]' % LITE
	small, large, gap, most = 260, 360, 88, 5
	cell, wide, middle = small + gap, large + gap, 20 + large // 2
	x, width = (SCREEN_W - (most - 1) * cell - wide) // 2, (most - 1) * cell + wide
	grows = anim('Focus', effect('zoom', '80', '100', '220', tween='cubic', easing='out', center='%d,%d' % (wide // 2, middle)), condition='!%s + !Skin.HasSetting(lumen_no_zoom)' % lite,
	             reversible='false')  # see L_CardGlide
	opens, chosen_ = '!String.IsEqual(%s,login) + !%s' % (FOLDER_IN, lite), '[Window.Next(startup) | Window.Next(home)] + !%s' % lite  # Startup.xml, and from there Home
	comes_ = lambda delay, by, *more: from_there(opens, effect('fade', '0', '100', '260', delay=str(delay)), effect('slide', '0,%d' % by, '0,0', '420', delay=str(delay), **OUT), settled(delay + 420), *more)
	begins, moves_on = 'Control.IsVisible(9110)', 'Control.IsVisible(9111) + ' + chosen_  # in a page's first picture every control counts as visible
	goes = lambda: anim('Conditional', effect('fade', '100', '0', '160'), condition=moves_on)
	# from where the face is to the middle: the row of n people is centred, and it is the one at `place` in it
	to_middle = lambda: [anim('Conditional', effect('slide', '0,0', '%d,0' % by, str(WHO_GLIDES), tween='cubic', easing='inout'), condition='%s + %s' % (moves_on, when))
	                     for by, when in [*[((n - 1) * cell // 2, 'Integer.Is%s(Container(52).NumItems,%d)' % (('Equal', n) if n < most else ('Greater', most - 1))) for n in range(2, most + 1)],
	                                      *[(-cell, 'Integer.IsGreater(Container(52).Position,%d)' % n) for n in range(most - 1)]]]
	others = [control('group', goes(), face(gap // 2, middle - small // 2, small, False, 'L_Initial'),
	          label(0, middle + small // 2 + 22, cell, 44, 'L_MenuFocus', 'C8FFFFFF', '$INFO[ListItem.Label]', None, 'center', STILL))]
	chosen = [control('group', grows, face(gap // 2, middle - large // 2, large, True, 'L_InitialLarge')),
	          control('group', goes(), label(0, middle + large // 2 + 22, wide, 44, 'L_MenuFocus', 'lumen_text', '$INFO[ListItem.Label]', None, 'center', STILL),
	          # two lines, which a label can't have in a list: Kodi's 'Last login: ...' is long in Spanish
	          control('textbox', *box(0, middle + large // 2 + 68, wide, 54), E('font', 'L_Small'), E('textcolor', 'lumen_text_dim'), E('align', 'center'), E('label', '$INFO[ListItem.Label2]')))]
	# fewer than five: to the middle
	aside = lambda: [anim('Conditional', effect('slide', '0,0', '%d,0' % ((most - n) * cell // 2), '1'), condition='Integer.IsEqual(Container(52).NumItems,%d)' % n) for n in range(1, most)]
	people = control('list', *box(x, 540 - middle, width, 520), *aside(), *to_middle(), comes_(130, 36), E('orientation', 'horizontal'), use('L_Scroll', time='200'), E('ondown', 9100), E('onup', 52),
	                 E('itemlayout', *others, height=520, width=cell),
	                 E('focusedlayout', control('group', *chosen), height=520, width=wide), id=52)
	light = control('group', *box(x, 0, width, SCREEN_H), *aside(), *to_middle(), from_there(opens, effect('fade', '0', '100', '520'), effect('zoom', '70', '100', '620', center='%d,540' % (width // 2), **OUT)),
	                control('image', *box(wide // 2 - 896, 540 - 704, 2 * 896, 2 * 704), *[m for n in range(1, most) for m in moves('slide', '%d,0' % cell, 'Integer.IsGreater(Container(52).Position,%d)' % (n - 1))],
	                        E('texture', 'lumen/glow_face.png')))
	one, none = 'Container(52).ListItem', NO_FACE.replace('%s', 'Container(52).ListItem')
	who = [E('onunload', 'SetProperty(lumen.who.face,$ESCINFO[%s.Icon],home)' % one, condition='%s + ![%s]' % (chosen_, none)), E('onunload', 'ClearProperty(lumen.who.face,home)', condition=none),
	       E('onunload', 'SetProperty(lumen.who.letter,$ESCINFO[%s.SortLetter],home)' % one, condition=chosen_), E('onunload', 'SetProperty(lumen.who,1,home)', condition=chosen_)]
	return E('window', E('defaultcontrol', 52, always='true'), *tells_folder('login'), *who, anim('WindowClose', effect('fade', '100', '100', '60'), condition=chosen_),
	         E('controls', image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'FF000000'), light, control('group', goes(), from_there(opens, effect('fade', '0', '100', '400')), image(40, 32, 76, 76, 'lumen/mark.png'), CLOCK),
	           control('group', goes(), comes_(60, 24), label(0, 172, SCREEN_W, 96, 'L_Title', 'lumen_text', '$LOCALIZE[31114]', None, 'center')), people,
	           control('group', goes(), comes_(220, 24), control('grouplist', *box(0, 930, SCREEN_W, 64), E('orientation', 'horizontal'), E('align', 'center'), E('usecontrolcoords', 'true'), E('onup', 52),
	                   pill_button(9100, '$LOCALIZE[31990]', None, E('onclick', 'ActivateWindow(shutdownmenu)')), id=9101)),
	           control('group', E('visible', '%s | ![%s]' % (begins, chosen_)), control('group', anim('WindowClose', effect('fade', '100', '100', str(WHO_GLIDES + 40)), condition=chosen_))),
	           control('group', E('visible', begins), id=9111), control('group', E('visible', chosen_), id=9110)),
	         type='window')


READY = ' | '.join(['Integer.IsGreater(Container(%d).NumItems,0)' % row for row in (1101, 1102, 1103, 1201, 1202, 1203)])  # Home has cards


def who_covers():
	"""The expression: Home was opened from the login, and has no cards yet; its other pages have none to wait for, and come once the timer runs, within half a second.
	After three seconds in any case (Timers.xml lumen_who)."""
	elsewhere = ' | '.join('String.IsEqual(Window(Home).Property(lumen.page),%s)' % page for page in ('search', 'library', 'surprise'))
	return E('expression', '!String.IsEmpty(Window(Home).Property(lumen.who)) + ![%s | [%s] + Skin.TimerIsRunning(lumen_who)]' % (READY, elsewhere), name='L_WhoCovers')


def who_is_here():
	"""Over Home, from the login until it is ready: the light and the face of who was chosen, where the login left them. They go as Home comes up."""
	size, picture = 360, '$INFO[Window(Home).Property(lumen.who.face)]'
	none = 'String.IsEmpty(Window(Home).Property(lumen.who.face))'
	at = lambda *c: control('group', *box((SCREEN_W - size) // 2, (SCREEN_H - size) // 2, size, size), *c)
	return include('L_WhoIsHere', control('group', vis('$EXP[L_WhoCovers]'), anim('Hidden', effect('fade', '100', '0', '360', tween='sine', easing='inout')), image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'FF000000'),
	               image(960 - 896, 540 - 704, 2 * 896, 2 * 704, 'lumen/glow_face.png'),
	               control('group', anim('Hidden', effect('zoom', '100', '112', '360', center='960,540', **OUT)), at(
	                 image(0, 0, size, size, 'lumen/mask_face.png', LIT, None, none),
	                 control('image', *box(0, 0, size, size), E('texture', picture, diffuse='lumen/mask_face.png'), E('aspectratio', 'scale', scalediffuse='false'), vis('!' + none)),
	                 label(0, 0, size, size, 'L_InitialLarge', INK, '$INFO[Window(Home).Property(lumen.who.letter)]', None, 'center', vis(none))))))


# --- FileManager.xml ---------------------------------------------------------------------------------------------------

FOLDERS = ((40, 20, 101, 12, 21), (1024, 21, 102, 13, 20))  # x, Kodi's list, its path, its count, the other list
AT_ROOT = 'String.IsEqual(Control.GetLabel(%d),$LOCALIZE[20108])'  # Kodi's name for the list of the sources


def file_manager():
	"""FileManager.xml: two folders side by side (WINDOW_FILES; GUIWindowFileManager.cpp): 20 and 21 the lists,
	101 and 102 their paths, 12 and 13 their counts. Copying, moving and the rest come from the context menu; Kodi
	marks the chosen items (ListItem.IsSelected: a tick). Kodi copies and moves into the folder open in the other
	list, and not while that one shows the sources. Lumen: what the focused item is, under the title; each folder says over its rows
	where it is and, the one with the focus, what can be done there, the other, how much room it has (plugin.video.lumen
	lumen/openpages.py). Between the two, an arrow: where copies go, lit when they can. The one without the focus fades back."""
	W, R, N, HEAD, TOP = 848, 72, 8, 388, 466
	middle, disc = (FOLDERS[0][0] + W + FOLDERS[1][0]) // 2 + 3, 84  # 3: the left list's scroll bar
	cols = []
	for side, (x, lst, path, count, other) in enumerate(FOLDERS):
		new = lambda *controls: control('group', new_folder('filemanager', 'L_FolderFades', side), *controls)
		has, away = 'Control.HasFocus(%d)' % lst, 'Control.HasFocus(%d)' % other
		where = '$VAR[L_FilesIn%d]' % lst
		still = 'System.IdleTime(30)'

		def row(on):
			text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
			return [item_icon(10, 10, 48, 48), label(80, 0, W - 80 - 260, 68, 'L_MenuFocus' if on else 'L_Menu', text, '$VAR[L_FileName]'),
			        label(W - 260, 0, 200, 68, 'L_Meta', dim, '$INFO[ListItem.Label2]', None, 'right'),
			        control('group', *box(W - 52, 14, 40, 40), vis('ListItem.IsSelected'), image(0, 0, 40, 40, 'lumen/disc.png', 'lumen_focus_text' if on else 'lumen_text'),
			                image(0, 0, 40, 40, 'lumen/tick.png', 'lumen_text' if on else 'lumen_focus_text'))]
		files = moving(control('list', *box(x, TOP, W, N * R), E('orientation', 'vertical'), use('L_Scroll', time='200'),
		                E('onleft' if side else 'onright', other), E('onright' if side else 'onleft', 'noop'), E('pagecontrol', 60 + side),
		                E('itemlayout', *row(False), height=R, width=W),
		                E('focusedlayout', pill(0, 0, W, 68, 'lumen_focus', has), pill(0, 0, W, 68, 'lumen_soft', '!' + has),
		                  control('group', vis(has), *row(True)), control('group', vis('!' + has), *row(False)), height=R, width=W), id=lst), new_folder('filemanager', nth=side))
		fades = lambda: [anim('Conditional', effect('fade', '100', '40', time), condition='%s + %s%s' % (away, no, LITE)) for time, no in ((160, '!'), (1, ''))]
		one = 'Container(%d).ListItem' % lst
		name = lambda *more: label(40, 220, 1160, 40, 'L_Menu', 'lumen_text', '$VAR[L_FilesOn%d]' % lst, None, None, *more)
		cols += [label(-900, -100, 800, 40, 'L_Small', None, '', path), label(-900, -100, 800, 40, 'L_Small', None, '', count),  # Kodi writes them here; L_FilesIn and L_FilesCount read them
		         control('group', vis(has), new_folder('filemanager', 'L_FolderFades', side), name(vis('!System.IdleTime(15)'), E('scroll', 'true')), name(vis('System.IdleTime(15)'), STILL),
		                 label(40, 264, 1160, 36, 'L_Meta', 'lumen_text_dim', '$INFO[%s.Size,,%s]$INFO[%s.Date]' % (one, DOT, one), None, None, vis('!%s.IsParentFolder' % one))),
		         # a path too long for its line moves along it, for as long as someone is looking
		         new(control('label', *box(x + 26, HEAD, W - 420, 36), E('font', 'L_SrcL1'), E('textcolor', 'lumen_text'), E('aligny', 'center'), E('scroll', 'true'), E('label', where), vis('%s + !%s' % (has, still))),
		         label(x + 26, HEAD, W - 420, 36, 'L_SrcL1', 'lumen_text', where, None, None, vis('%s + %s' % (has, still))),
		         label(x + 26, HEAD, W - 420, 36, 'L_SrcL1', 'lumen_text_dim', where, None, None, vis('!' + has)),
		         label(x + W - 392, HEAD, 360, 36, 'L_Meta', 'lumen_text_dim', '$VAR[L_FilesCount%d]' % lst, None, 'right'),
		         label(x + 26, HEAD + 38, W - 52, 34, 'L_Meta', '80FFFFFF', '$VAR[L_FilesDo%d]' % lst)),
		         control('group', *fades(), files, new(use('L_ScrollBar', id=str(60 + side), of=str(lst), left=str(x + W + 6), top=str(TOP + 4), height=str(N * R - 12))))]
	centre = TOP + N * R // 2
	arrow = []
	for (_, lst, _, _, _), (_, _, to, _, _), way in ((FOLDERS[0], FOLDERS[1], 'right'), (FOLDERS[1], FOLDERS[0], 'left')):
		for lit, cond in ((True, '!'), (False, '')):
			arrow.append(control('group', *box(middle - disc // 2, centre - disc // 2, disc, disc), vis('Control.HasFocus(%d) + %s%s' % (lst, cond, AT_ROOT % to)),
			                     image(0, 0, disc, disc, 'lumen/disc.png', LIT if lit else UNLIT), image(20, 20, 44, 44, 'lumen/spin_%s.png' % way, INK if lit else '80FFFFFF')))
	ways = folder_way('filemanager')
	line = lambda y, h: image(middle - 1, y, 2, h, 'lumen/white.png', '24FFFFFF')
	return E('window', E('defaultcontrol', 20), E('onload', 'NotifyAll(plugin.video.lumen,page_files)'), *tells_folder('filemanager'), *section_page(('files', None)), page_opens(FROM_HUB),
	         E('controls', *goes_home(*lit_page('L_LightFiles', [('files', None)]), *art_above('lumen/settings/files_art.png'),
	           label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[5]'), CLOCK, page_title('$LOCALIZE[744]'), *ways[0], *arrives(FROM_HUB, *cols,
	           line(HEAD, centre - disc // 2 - 10 - HEAD), line(centre + disc // 2 + 10, TOP + N * R - 4 - (centre + disc // 2 + 10)), *arrow), *ways[1], leaves(2))))


def file_manager_vars():
	out = [variable('L_AsksWho', ('$LOCALIZE[31112]', 'System.HasLoginScreen'), ('$LOCALIZE[31113]', None))]
	for side, (_, lst, path, count, _) in enumerate(FOLDERS):
		root, has, one = AT_ROOT % path, 'Control.HasFocus(%d)' % lst, 'Container(%d).ListItem' % lst
		items = '$INFO[Control.GetLabel(%d)]' % count
		out += [variable('L_FilesIn%d' % lst, ('$LOCALIZE[31129]', root), ('$INFO[Control.GetLabel(%d)]' % path, None)),
		        variable('L_FilesOn%d' % lst, ('$LOCALIZE[31167]', one + '.IsParentFolder'), ('$INFO[%s.Label]' % one, None)),
		        variable('L_FilesCount%d' % lst, (items, has), (items + '$INFO[Window(Home).Property(lumen.files.%d),%s]' % (side + 1, DOT), None)),
		        variable('L_FilesDo%d' % lst, ('$LOCALIZE[31131]', '%s + %s' % (has, root)), ('$LOCALIZE[31130]', has), ('$LOCALIZE[31133]', root), ('$LOCALIZE[31132]', None))]
	return out


# --- SettingsSystemInfo.xml --------------------------------------------------------------------------------------------

SYS = 'Window(Home).Property(lumen.sys.%s)'  # Lumen's service: plugin.video.lumen lumen/thisdevice.py
SYS_READY = '!String.IsEmpty(%s)' % SYS % 'ready'
FACT, NAMES = 72, 330  # a fact's row, and the width of the names
MOON = 164  # a row of moons, and of disks


def settings_system_info():
	"""SettingsSystemInfo.xml (WINDOW_SYSTEM_INFORMATION; xbmc/windows/GUIWindowSystemInfo.cpp): buttons 94-101 the
	sections (Kodi switches on focus; 99 disabled without PVR), labels 2-13 a section's lines, 30 the privacy policy (textbox), group
	102 the thank-you page (multiimage 103 left out), group 104 the usage bars (hidden on the thank-you page). Left out: 40 the
	section's title, 52 Kodi's version (in the first section's rows) and 53 its build date (the version has it). Lumen: a page as a settings
	section: the device is the title, the sections in a line under it, and under them what they say, the name dim and the fact after it; how the
	device is doing is beside them, under the drawing. Kodi's lines are one text each, so the facts are its infolabels and what Lumen's service
	reads (SYS), over and over while the page is open. The first section has how much of the processor, the memory and the storage is in use, and
	how warm it is, each a moon."""
	on = 'Control.HasFocus(%d)'
	sections = [(95, 20037), (94, 13277), (96, 13279), (97, 13280), (98, 13281), (99, 19191), (100, 12389), (101, 12396)]
	tabs = [tab(id, E('label', '$LOCALIZE[%d]' % text), vis('Control.IsEnabled(99)') if id == 99 else None,
	                       E('selected', on % 60) if id == 100 else None) for id, text in sections]
	known = lambda prop: '!String.IsEmpty(%s)' % SYS % prop

	def columns(cond, *cols, y=ROWS_Y, w=ROWS_W, name_w=NAMES, lines=9, row=FACT):
		"""Facts side by side: a name, dim, and what it is. One that isn't known leaves no gap. w, name_w: a column's width and its names', or
		each column's."""
		each = lambda width: width if isinstance(width, tuple) else (width,) * len(cols)

		def fact(w, name_w, name, value, when=None):
			return control('group', E('height', row), vis(when), label(0, 0, name_w - 10, row, 'L_Menu', 'lumen_text_dim', name) if name else None,
			               label(name_w, 0, w - name_w, row, 'L_Menu', 'lumen_text', value, None, None, STILL))
		return control('group', vis(cond), *[control('grouplist', *box(40 + sum(each(w)[:i]) + i * 40, y, each(w)[i], lines * row), *[fact(each(w)[i], each(name_w)[i], *one) for one in col])
		                                     for i, col in enumerate(cols)])
	own = lambda name, prop: (name, '$INFO[%s]' % SYS % prop, known(prop))
	line = lambda n, name=None, cond=None: (name, '$INFO[Control.GetLabel(%d)]' % n, '!String.IsEmpty(Control.GetLabel(%d))' % n + (' + ' + cond if cond else ''))
	info = lambda text, what: ('$LOCALIZE[%d]' % text, '$INFO[%s]' % what)
	degrees = lambda of: 'String.Contains(System.%sTemperature,°)' % of  # or 'Not available'
	summary = columns(on % 95,
		[('Kodi', '$INFO[System.BuildVersionShort]'), ('$LOCALIZE[31139]', '$VAR[L_SysLink]'), ('Lumen', '$INFO[System.AddonVersion(skin.lumen)] • $LOCALIZE[31146] $INFO[System.AddonVersion(plugin.video.lumen)]')],
		[('$LOCALIZE[31137]', '$VAR[L_SysScreen]'), info(150, 'Network.IPAddress'), info(31164, 'System.BuildVersionGit'), ('$LOCALIZE[12395]', '$INFO[System.BatteryLevel]', 'Integer.IsGreater(System.BatteryLevel,0)')],
		[own('Kernel', 'kernel'), ('$LOCALIZE[31147]', '$VAR[L_SysUp]'), ('$LOCALIZE[31148]', '$VAR[L_SysTotal]')], y=ROWS_Y + 2 * MOON + 34, w=(610, 550, 600), name_w=(196, 190, 250), lines=4)
	network = columns(on % 96, [('Internet', '$INFO[System.InternetState]'), ('$LOCALIZE[31139]', '$VAR[L_SysLink]'), info(150, 'Network.IPAddress'), info(149, 'Network.MacAddress'),
		*[info(*one) for one in ((13160, 'Network.GatewayAddress'), (13159, 'Network.SubnetMask'), (13161, 'Network.DNS1Address'), (20307, 'Network.DNS2Address'))]])
	# Kodi's lines 4 to 6 say what draws the picture, and only it knows; the sixth can be the temperature already
	video = columns(on % 97, [info(31137, 'System.ScreenResolution'), ('HDR', '$VAR[L_SysHDR]'), ('$LOCALIZE[31140]', '$VAR[L_SysGraphics]'), ('$LOCALIZE[31141]', '$INFO[System.GPUTemperature]', degrees('GPU')),
		line(4, '$LOCALIZE[31142]'), line(5), line(6, cond='!String.StartsWith(Control.GetLabel(6),$LOCALIZE[22010])')])
	hardware = columns(on % 98 + ' + ' + SYS_READY, [own('Hardware', 'hardware'), own('$LOCALIZE[31994]', 'cpu'), own('SoC', 'soc'), own('$LOCALIZE[31152]', 'revision'),
		 ('$LOCALIZE[31143]', '$INFO[System.CPUFrequency]', '!String.StartsWith(System.CPUFrequency,0) + !String.IsEmpty(System.CPUFrequency)'),
		 ('$LOCALIZE[31141]', '$INFO[System.CPUTemperature]', degrees('CPU')), ('$LOCALIZE[31145]', '$VAR[L_SysMemory]'), own('$LOCALIZE[31144]', 'serial'), ('$LOCALIZE[31136]', '$VAR[L_SysSystem]')])
	# Kodi's lines 8 and 9, the providers and the groups, have no infolabel of their own: they come whole, under the channels
	backend = lambda *rows: [info(text, 'PVR.Backend' + what) for text, what in rows]
	tv = columns(on % 99, backend((19012, 'Name'), (19114, 'Version'), (19115, 'Host'), (19116, 'DiskSpace'), (19120, 'Number'), (19019, 'Channels')) + [line(9), line(8)] +
		backend((19163, 'Recordings'), (31151, 'DeletedRecordings'), (19025, 'Timers')), lines=11, row=64)
	as_kodi = control('grouplist', *box(40, ROWS_Y, ROWS_W, ROWS_H), vis('[%s | %s] + %s' % (on % 94, on % 98, SYS_READY[1:])), *[
		control('label', E('width', ROWS_W), E('height', 60), vis('!String.IsEmpty(Control.GetLabel(%d))' % n), E('font', 'L_Menu'), E('textcolor', 'lumen_text'), E('aligny', 'center'),
		        E('label', '$INFO[Control.GetLabel(%d)]' % n)) for n in range(2, 14)])

	# how much of each thing is in use, as the lit part of a moon, a square in Soft and Square (setting_art.moons)
	def gauge(prop, name):
		return control('group', E('width', 400), E('height', 132), vis(known(prop)), image(0, 0, 132, 132, '$INFO[%s,lumen/moon/,.png]' % SYS % (prop + '.moon')),
			label(160, 1, 240, 32, 'L_Meta', 'lumen_text_dim', name),
			control('grouplist', *box(160, 34, 240, 64), E('orientation', 'horizontal'), E('itemgap', 8),
				control('label', E('width', 'auto'), E('height', 64), E('font', 'L_SrcNum'), E('textcolor', 'lumen_text'), E('aligny', 'center'), E('label', '$INFO[%s]' % SYS % prop)),
				control('label', E('width', 90), E('height', 76), E('font', 'L_Header'), E('textcolor', 'lumen_text'), E('aligny', 'center'), E('label', '$INFO[%s]' % SYS % (prop + '.unit')))),
			label(160, 99, 260, 30, 'L_Small', 'lumen_text_dim', '$INFO[%s]' % SYS % (prop + '.about')))
	in_use = lambda x, name, value, what: [label(x, 0, 250, 40, 'L_Meta', 'lumen_text', name), label(x + 250, 0, 340, 40, 'L_Meta', 'lumen_text_dim', value, None, 'right'), usage(x, 48, 590, what)]
	pair = lambda y, *two: control('grouplist', *box(0, y, ROWS_W, 140), E('orientation', 'horizontal'), E('itemgap', 250), vis(known('use')), *two)  # the second over the facts' second column
	moons = control('group', *box(40, ROWS_Y + 16, ROWS_W, 2 * MOON), vis(on % 95),
		pair(0, gauge('use', '$LOCALIZE[31994]'), gauge('memory', '$LOCALIZE[31145]')), pair(MOON, gauge('storage', '$LOCALIZE[154]'), gauge('heat', '$LOCALIZE[31141]')),
		# without Lumen's service: Kodi's own two. It gives a bar the memory in use as a number under this name only
		control('group', vis('!' + known('use')), *in_use(0, '$LOCALIZE[31994]', '$VAR[L_SysHeat]', 'System.CPUUsage'),
			*in_use(650, '$LOCALIZE[31145]', '$INFO[System.Memory(used.percent)] / $INFO[System.Memory(total)]', 'System.Memory(used)')), id=104)

	# the disks, each a moon as well. Disabled: the mouse can't take the focus from the section's name
	W, R = ROWS_W // 2, MOON
	disk = [image(0, 0, 132, 132, '$INFO[ListItem.Property(moon),lumen/moon/,.png]'), label(160, 8, W - 190, 44, 'L_MenuFocus', 'lumen_text', '$INFO[ListItem.Label]', None, None, STILL),
	        label(160, 50, W - 190, 36, 'L_Meta', 'lumen_text', '$INFO[ListItem.Label2]'), label(160, 86, W - 190, 34, 'L_Meta', 'lumen_text_dim', '$INFO[ListItem.Property(path)]', None, None, STILL)]
	of = lambda n, what: '$INFO[%s]' % SYS % ('disk.%d.%s' % (n, what))
	storage = control('panel', *box(40, ROWS_Y + 16, 2 * W, 3 * R), E('orientation', 'vertical'), E('enable', 'false'), vis(on % 94 + ' + ' + SYS_READY),
		E('itemlayout', *disk, height=R, width=W), E('focusedlayout', *disk, height=R, width=W),
		E('content', *[E('item', E('label', of(n, 'name')), E('label2', of(n, 'room')), E('onclick', 'noop'), E('property', of(n, 'path'), name='path'),
		                 E('property', of(n, 'moon'), name='moon'), vis('!String.IsEmpty(%s)' % SYS % ('disk.%d.name' % n))) for n in range(1, 7)]))

	policy = [control('textbox', *box(40, ROWS_Y, ROWS_W, ROWS_H), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('pagecontrol', 60), id=30),
	          control('group', vis('Control.IsVisible(30)'), control('scrollbar', *box(1300, ROWS_Y + 4, 8, ROWS_H - 8),
	                  *[E(name, 'lumen/scrollbar.png', border='0,4,0,4', colordiffuse=colour) for name, colour in (
	                    ('texturesliderbackground', 'lumen_soft'), ('texturesliderbar', 'lumen_disabled'), ('texturesliderbarfocus', 'lumen_focus'))],
	                  E('orientation', 'vertical'), E('showonepage', 'false'), E('onup', 9000), E('onleft', 9000), to_tabs(9000), id=60))]
	thanks = control('group', *box(40, ROWS_Y + 16, ROWS_W, 400), label(0, 0, ROWS_W, 64, 'L_PageTitle', 'lumen_text', '$LOCALIZE[12398]'),
	                 control('textbox', *box(0, 84, 1000, plot(5)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('label', '$LOCALIZE[12397]')), id=102)
	at = lambda some: ' | '.join(on % id for id in some)
	way, was = which_way(9000)
	order = [id for id, _ in sections]
	# in what Kodi writes itself the old lines are gone as it is left
	for id, whole, *parts in ((95, True, moons, summary), (94, True, storage), (96, True, network), (97, False, video), (98, True, hardware), (99, False, tv), (100, False, policy[0]), (101, False, thanks)):
		for e in parts:
			turns(e, at(order[:order.index(id)]), at(order[order.index(id) + 1:]), 'L_TabTurns' if whole else 'L_TabTurnsIn')
	return E('window', E('defaultcontrol', 95, always='true'), E('onload', 'NotifyAll(plugin.video.lumen,system_values)'), *light_left(9000, '!' + on % 60, ('sysinfo', None)), page_opens(FROM_HUB),
	         E('controls', *goes_home(*lit_page('L_LightSysinfo', [('sysinfo', None)]), *art_above('lumen/settings/sysinfo_art.png'),
	           label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$VAR[L_SysCrumbs]'), CLOCK, *arrives(FROM_HUB,
	           label(40, 114, 1160, 96, 'L_Title', 'lumen_text', '$VAR[L_SysTitle]'),
	           control('textbox', *box(BESIDE_X, HELP_Y, BESIDE_W, plot(4)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'),
	                   E('label', '[COLOR CCFFFFFF]$VAR[L_SysLine][/COLOR]$INFO[%s,[CR]]' % SYS % 'says')),
	           *tab_line(9000, 60, '!' + on % 60, *tabs, row=2),
	           # Kodi's lines, for line(). Not shown, instead of off the screen: the memory left changes in every frame, and each would be drawn
	           control('group', vis('false'), *[label(0, 0, 100, 40, 'L_Small', 'lumen_text', None, n) for n in range(2, 14)])),
	           way, *arrives(FROM_HUB, moons, after=50), *arrives(FROM_HUB, summary, after=120), *arrives(FROM_HUB, storage, network, video, hardware, tv, as_kodi, *policy, thanks), was, leaves(2))))


def usage(x, y, w, info):
	"""A bar of how much of something is in use."""
	return control('progress', *box(x, y, w, 10), E('texturebg', 'lumen/bar.png', border='5', colordiffuse='lumen_soft'),
	               E('midtexture', 'lumen/bar.png', border='5', colordiffuse='lumen_focus'), E('info', info))


def system_info_vars():
	"""What a row says when there are two ways to know it, or none."""
	known = lambda prop: '!String.IsEmpty(%s)' % SYS % prop
	own = lambda prop: '$INFO[%s]' % SYS % prop
	return [variable('L_SysSystem', (own('os'), known('os')), ('$INFO[System.OSVersionInfo]', None)),
	        variable('L_SysTitle', (own('name'), known('name')), ('$LOCALIZE[31055]', None)),
	        variable('L_SysCrumbs', ('$LOCALIZE[5]  /  $LOCALIZE[31055]', known('name')), ('$LOCALIZE[5]', None)),
	        variable('L_SysLine', ('Kodi $INFO[System.BuildVersionShort]' + '$INFO[%s,%s]' % (SYS % 'screen.short', DOT) + '$INFO[%s,[CR]]' % SYS % 'up', known('name')), ('Kodi $INFO[System.BuildVersionShort]', None)),
	        variable('L_SysUp', (own('uptime'), known('uptime')), ('$INFO[System.Uptime]', None)), variable('L_SysTotal', (own('total'), known('total')), ('$INFO[System.TotalUptime]', None)),
	        variable('L_SysScreen', (own('screen'), known('screen')), ('$INFO[System.ScreenResolution]', None)),
	        variable('L_SysLink', *[(before + '$LOCALIZE[%d]' % text, when) for before, by in (('$INFO[%s,,: ]' % SYS % 'link', known('link') + ' + '), ('', '')) for text, when in (
	                 (15207, by + 'String.IsEqual(Network.LinkState,$LOCALIZE[151] $LOCALIZE[15207])'), (15208, by.removesuffix(' + ') or None))]),
	        variable('L_SysHDR', ('$LOCALIZE[231]', 'String.IsEmpty(System.SupportedHDRTypes)'), ('$INFO[System.SupportedHDRTypes]', None)),
	        variable('L_SysGraphics', (own('gpu'), known('gpu')), ('$INFO[System.VideoEncoderInfo]', None)),
	        variable('L_SysMemory', (own('ram'), known('ram')), ('$INFO[System.Memory(total)]', None)),
	        variable('L_SysHeat', ('$INFO[System.CPUTemperature]', 'String.Contains(System.CPUTemperature,°)'))]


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

EVENT_LEVELS = (('error', 14118, 'FFD93D42'), ('warning', 14117, 'FFE0A030'), ('information', 14116, None), ('basic', 14115, None))


def event_log():
	"""EventLog.xml (WINDOW_EVENT_LOG, a media window; xbmc/events/windows/GUIWindowEventLog.cpp): 20 clear, 21 the
	level (Kodi labels it), 22 show higher levels (Kodi labels and selects it), list 50; items carry Property(Event.ID), Property(Event.Level)
	and Property(Event.Description), label2 the date and the time. Left out: 3 sort by, as there is only one way (9603 turns it
	around). Lumen: the options in a
	line, and the events along a line of time, broken where a day ends and with the day's name where it starts (a list's rows are all as high,
	so it has no row of its own: it is over the time); beside them, under the page's drawing, the focused one's icon and all it says. Which events start and end a
	day comes from Lumen's service (plugin.video.lumen lumen/openpages.py): a row knows nothing of the one before it."""
	has, one = 'Control.HasFocus(50)', 'Container(50).ListItem'
	some = '!Integer.IsEqual(Container(50).NumItems,0)'
	W, R, N, AXIS, X = ROWS_W, 88, 8, 158, 194  # AXIS: the line's place in a row, X: its pill's
	edge = lambda which: 'String.Contains(Window(Home).Property(lumen.events.%s),ListItem.Property(Event.ID))' % which
	day = lambda text, *when: label(0, -7, 156, 34, 'L_OSDTime', 'lumen_text', text, None, None, STILL, *([vis(' + '.join(when)) if when else None]))
	of = lambda which: 'String.IsEqual(ListItem.Date,Window(Home).Property(lumen.events.%s))' % which

	def row(focused):
		text, dim = ('lumen_focus_text',) * 2 if focused else ('lumen_text', 'lumen_text_dim')
		dot, gap = (32, 26) if focused else (16, 18)
		mid = (R - 4) // 2
		stroke = lambda y, h, cond: image(AXIS - 1, y, 2, h, 'lumen/white.png', '24FFFFFF', None, cond)
		return [control('group', vis('!ListItem.IsParentFolder'),
		                stroke(-4, mid - gap + 4, '!' + edge('first')), stroke(mid + gap, R - 4 - mid - gap, '!' + edge('last')),
		                image(AXIS - dot // 2, mid - dot // 2, dot, dot, 'lumen/disc34.png', LIT if focused else '$VAR[L_EventDot]'),
		                control('group', vis(edge('first')), day('$LOCALIZE[33006]', of('today')), day('$LOCALIZE[31163]', of('yesterday')), day('$INFO[ListItem.Date]', '!' + of('today'), '!' + of('yesterday'))),
		                label(0, mid - 16, 136, 34, 'L_Meta', 'E6FFFFFF' if focused else 'lumen_text_dim', '$VAR[L_EventTime]')),
		        label(X + 32, 6, W - X - 64, 40, 'L_MenuFocus', text, '$VAR[L_EventRow]', None, None, STILL),
		        label(X + 32, 44, W - X - 64, 32, 'L_Card', dim, '$VAR[L_EventText%s]' % ('On' if focused else ''), None, None, STILL)]
	events = control('list', *box(40, ROWS_Y, W, N * R), E('orientation', 'vertical'), E('onup', 9000), E('ondown', 50), E('pagecontrol', 60), use('L_Scroll', time='200'),
	                 E('itemlayout', *row(False), height=R, width=W),
	                 E('focusedlayout', pill(X, 0, W - X, R - 4, 'lumen_focus', has), pill(X, 0, W - X, R - 4, 'lumen_soft', '!' + has),
	                   control('group', vis(has), *row(True)), control('group', vis('!' + has), *row(False)), height=R, width=W), id=50)
	return E('window', E('defaultcontrol', 50, always='true'), E('views', '50'), E('onload', 'NotifyAll(plugin.video.lumen,page_events)'), *section_page(('eventlog', None)), page_opens(FROM_HUB),
	         E('controls', *goes_home(*lit_page('L_LightEvents', [('eventlog', None)]),
	           control('group', under_page('addoninformation'), *art_above('lumen/settings/eventlog_art.png'),
	             *arrives(FROM_HUB, control('group', vis(some), *beside_one(lambda *at: addon_icon(*at, '50'), ('L_Meta', 'CCFFFFFF', '$VAR[L_EventLevel]'), ('L_Meta', 'lumen_text_dim', '$INFO[%s.Label2]' % one),
	                                                     '[COLOR lumen_text]$INFO[%s.Label][/COLOR][CR][CR]$INFO[%s.Property(Event.Description)]' % (one, one), 10),
	                     control('textbox', *box(BESIDE_X, ROWS_Y + ROWS_H - 60, BESIDE_W, 60), E('font', 'L_Small'), E('textcolor', 'lumen_text_dim'), E('label', '$LOCALIZE[31150]')))),
	             label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[5]'), CLOCK,
	             page_title('$LOCALIZE[14111]'),
	             # Kodi writes 22's text itself, on its two looks: no room for the check. 9602 stands for it; its text ends in (*) when it is on
	             *arrives(FROM_HUB, pill_line(9000, 50, round_pill(21), round_pill(9602, '$LOCALIZE[14120]', vis('Control.IsEnabled(22)'), E('selected', 'String.Contains(Control.GetLabel(22),*)'),
	                                                            E('onclick', 'SendClick(22)'), on=True), round_pill(9603, '$VAR[L_EventOrder]', E('onclick', 'Container.SetSortDirection')), round_pill(20, '$LOCALIZE[192]'))),
	             control('group', E('left', SCREEN_W), control('radiobutton', *box(0, 0, 100, 64), E('font', 'L_Menu'), id=22)),
	             # in a group: the light on the rows is put next to the list, and comes with it
	             *arrives(FROM_HUB, control('group', events), use('L_ScrollBar', of='50', left='1300', top=str(ROWS_Y + 4), height=str(N * R - 12))), use_if('!' + LITE, 'L_Wave')), leaves(2))))


def event_vars():
	"""A row's texts, and the level's name. An empty log holds only Kodi's '..', which has the focus and goes nowhere: it says that
	there is nothing. The time: Kodi gives only the date and the time in one ('23/12/2026 7:02:15 PM'), so it is found in there, the
	hour as the region writes it and without the seconds. Not by the blank before the hour: Kodi drops one that a condition's text
	starts with."""
	level = lambda item, name: 'String.IsEqual(%s.Property(Event.Level),%s)' % (item, name)
	when = lambda text: 'String.Contains(ListItem.Label2,%s)' % text
	any_ = lambda texts: ' | '.join(when(text) for text in texts)
	# 'H:' is the hour's unless it comes from the minutes (':0H:'), or from both
	hour = lambda h, minutes: '%s + [![%s] | %s]' % (when(h + ':'), any_(':%s:' % m for m in minutes), any_('%s:%s:' % (h, m) for m in minutes))
	says = '$INFO[ListItem.Property(Event.Description)]'
	loud = lambda colour: [(('[COLOR %s]$LOCALIZE[%d][/COLOR]' % (c, text) if colour else '$LOCALIZE[%d]' % text) + DOT + says, level('ListItem', name)) for name, text, c in EVENT_LEVELS if c]
	return [variable('L_EventOrder', ('$LOCALIZE[31166]', 'Container(50).SortDirection(ascending)'), ('$LOCALIZE[31165]', None)),
	        variable('L_EventRow', ('$LOCALIZE[31149]', 'ListItem.IsParentFolder'), ('$INFO[ListItem.Label]', None)),
	        variable('L_EventText', (' ', 'ListItem.IsParentFolder'), *loud(True), (says, None)),
	        variable('L_EventTextOn', (' ', 'ListItem.IsParentFolder'), *loud(False), (says, None)),
	        variable('L_EventDot', *[(c, level('ListItem', name)) for name, _, c in EVENT_LEVELS if c], ('FF4A4A54', None)),
	        variable('L_EventTime', ('$VAR[L_EventHour]$VAR[L_EventMinute]$VAR[L_EventHalf]', when(':')), (' ', None)),
	        variable('L_EventHour', *[('%02d' % n, hour('%02d' % n, ['%02d' % n])) for n in [*range(10, 24), *range(10)]], *[(str(n), hour(str(n), ['%d%d' % (tens, n) for tens in range(6)])) for n in range(10)]),
	        variable('L_EventMinute', *[(':%02d' % n, when(':%02d:' % n)) for n in range(60)]),
	        variable('L_EventHalf', (' AM', 'String.EndsWith(ListItem.Label2,am)'), (' PM', 'String.EndsWith(ListItem.Label2,pm)')),
	        variable('L_EventLevel', *[('[COLOR %s]$LOCALIZE[%d][/COLOR]' % (colour, text) if colour else '$LOCALIZE[%d]' % text, level('Container(50).ListItem', name))
	                                   for name, text, colour in EVENT_LEVELS])]


# --- what the add-on windows share ---------------------------------------------------------------------------------------

UNKNOWN_ICON = 'String.StartsWith(%s.Icon,default)'  # Kodi's own drawing, for an add-on that brings no icon
SHOWS_NEWS = '!String.IsEmpty(ListItem.AddonNews)'
MORE_TO_SAY = '!String.IsEmpty(ListItem.AddonSummary) + !String.IsEmpty(ListItem.AddonDescription) + !String.IsEqual(ListItem.AddonSummary,ListItem.AddonDescription)'
CRUMBS = '$LOCALIZE[5]  /  $LOCALIZE[24001]'


def variable(name, *values):
	"""<variable>: values are (text, condition), the first that holds."""
	return E('variable', *[E('value', text, condition=when) for text, when in values], name=name)


def about_texts(item):
	"""What an add-on is: its summary and its description, or one of them when they say the same; before that, why it is broken or
	no longer looked after."""
	ill = '$INFO[%s.AddonLifecycleDesc,[COLOR lumen_text],[/COLOR][CR][CR]]' % item
	summary, text = '%s.AddonSummary' % item, '%s.AddonDescription' % item
	return [(ill + '$INFO[%s]' % text, 'String.IsEmpty(%s) | String.IsEqual(%s,%s)' % (summary, summary, text)),
	        (ill + '$INFO[%s]$INFO[%s,[CR][CR]]' % (summary, text), None)]


WALL_ACROSS, WALL_DOWN = 5, 2  # the installed add-ons in sight
ADDON_ITEMS = {'': 'ListItem', '1': 'Container(9501).ListItem', '50': 'Container(50).ListItem', **{'P%d' % n: 'Container(9501).ListItemPosition(%d)' % n for n in range(WALL_ACROSS * WALL_DOWN)}}


def addons_at_vars():
	"""L_AddonsAt: where the page opens. L_AddonsThere: what ADDONS_THERE lists; nothing as the page opens and in a folder, so that Kodi asks again each time."""
	return [E('variable', E('value', ADDONS_AT[1], condition='!String.IsEmpty(Window(Home).Property(%s))' % ADDONS_NEXT), E('value', ADDONS_AT[0]), name='L_AddonsAt'),
	        E('variable', E('value', 'addons://', condition='String.IsEqual(%s,addonbrowser) + %s' % (FOLDER_IN, AT_FIRST)), name='L_AddonsThere')]


def addon_vars():
	"""The add-on windows' texts and pictures. Variables, not <visible> on the controls: a list works its rows' texts and pictures out
	when a row changes, their conditions in every frame. L_AddonPicture, L_AddonGlyph: an add-on's own icon (POV's: Lumen's drawing), or else Kodi's line
	drawing; for the item itself, (…1, …50) for the one focused in those lists, and (…P0 on) for each place of the wall (addons_part)."""
	out = []
	for n, item in ADDON_ITEMS.items():
		pov, unknown = is_pov(item), UNKNOWN_ICON % item
		out += [variable('L_AddonPicture' + n, (POV_PICTURE, pov), ('$INFO[%s.Icon]' % item, '!' + unknown)),
		        variable('L_AddonGlyph' + n, ('$INFO[%s.Icon]' % item, '%s + ![%s]' % (unknown, pov)))]
	out += [variable('L_AddonIcon', (POV_PICTURE, is_pov('ListItem')), ('$VAR[L_RowPicture]', None)),
	        # over an add-on's settings, which only know what they are told (lumen.addon.*)
	        variable('L_AddonSettingsIcon', (POV_PICTURE, 'String.IsEqual(Window(Home).Property(lumen.addon.id),plugin.video.pov)'), ('$INFO[Window(Home).Property(lumen.addon.icon)]', None))]
	# the first page: a card's second line; what is said of the focused one
	of = lambda name, value, item='Container(9501).ListItem': 'String.IsEqual(%s.Property(Addon.%s),%s)' % (item, name, value)
	by_itself = 'Container(9501).ListItem.IsAutoUpdateable + String.IsEqual(Window(Home).Property(lumen.kodi.addons),auto)'
	out += [*[variable('L_AddonUnder' + n, ('$LOCALIZE[31113]', of('IsEnabled', 'false', item)), ('$LOCALIZE[24068]', of('HasUpdate', 'true', item)),
	                   ('$INFO[%s.AddonVersion]' % item, None)) for n, item in ADDON_ITEMS.items() if n not in ('1', '50')],
	        variable('L_AddonNow', *[('$INFO[Container(9501).ListItem.AddonVersion]' + ''.join(DOT + '$LOCALIZE[%d]' % s for s in said), when) for said, when in (
	                 ((31113,), of('IsEnabled', 'false')), ((31112, 24068), of('HasUpdate', 'true')), ((31112, 31102), by_itself), ((31112,), None))])]
	says = lambda what: '$INFO[Container(9501).ListItem.AddonLifecycleDesc,[COLOR lumen_text],[/COLOR] ]$INFO[Container(9501).ListItem.%s]' % what
	out += [variable('L_AddonSays', (says('AddonDescription'), 'String.IsEmpty(Container(9501).ListItem.AddonSummary)'), (says('AddonSummary'), None))]
	# its tabs: what the focused one is for
	out += [variable('L_AddonTabAbout', *[('$LOCALIZE[%d]' % about, 'Control.HasFocus(%d)' % (ADDON_TABS + n)) for n, (_, _, about, _) in enumerate(ADDON_FOLDERS, 1)],
	                 ('$LOCALIZE[31100][CR][CR]$LOCALIZE[31101]: $INFO[Window.Property(Updated)]', 'Control.HasFocus(9)'), ('$LOCALIZE[31213]', None))]
	# a list's rows: at the right the version, and how Kodi says it is ('Enabled' in a repository: that it is installed)
	enabled, version = 'String.IsEqual(ListItem.Label2,$LOCALIZE[305])', '$INFO[ListItem.AddonVersion]'
	out += [variable('L_AddonState', (version, 'String.IsEmpty(ListItem.Label2)'), ('$INFO[ListItem.Label2]', 'String.IsEmpty(ListItem.AddonVersion)'),
	                 (version, enabled + ' + String.StartsWith(Container.FolderPath,addons://user)'), ('$LOCALIZE[35257]' + DOT + version, enabled),
	                 ('$INFO[ListItem.Label2]' + DOT + version, None)),
	        variable('L_AddonRow', ('$LOCALIZE[31111]', 'ListItem.IsParentFolder'), ('$INFO[ListItem.Label]', None)),  # Kodi's '..'
	        variable('L_AddonAbout', *about_texts('Container(50).ListItem'))]
	# an add-on's page: how it is now, from what Kodi's buttons offer (6: install, update or uninstall; 7: enable or disable)
	offers = lambda button, text: 'String.IsEqual(Control.GetLabel(%d),$LOCALIZE[%d])' % (button, text)
	ill = '$INFO[ListItem.AddonLifecycleDesc,[COLOR lumen_text],[/COLOR][CR][CR]]'
	out += [variable('L_AddonIs', ('$LOCALIZE[31103]', offers(6, 24038)), ('$LOCALIZE[24068]', offers(6, 24138)), ('$LOCALIZE[31113]', offers(7, 24022)),
	                 ('$LOCALIZE[31112]', None)),
	        # over the buttons what it does; under them what is new, or without news the longer text of the two
	        variable('L_AddonFirst', (ill + '$INFO[ListItem.AddonSummary]', '[!%s + !String.IsEmpty(ListItem.AddonSummary)] | String.IsEmpty(ListItem.AddonDescription)' % SHOWS_NEWS),
	                 (ill + '$INFO[ListItem.AddonDescription]', None)),
	        variable('L_AddonUpdateOr', ('$LOCALIZE[24138]', 'Control.IsVisible(8)'), ('$LOCALIZE[24069]', None)),
	        variable('L_AddonThenTitle', ('$LOCALIZE[31105] $INFO[ListItem.AddonVersion]', SHOWS_NEWS), ('$LOCALIZE[31106]', MORE_TO_SAY)),
	        variable('L_AddonThen', ('$INFO[ListItem.AddonNews]', SHOWS_NEWS), ('$INFO[ListItem.AddonDescription]', MORE_TO_SAY))]
	return out


def addon_icon(x, y, size, n='', colour=None, *more, cond=None):
	"""An add-on's icon, its corners rounded; Kodi's line drawing sits in the middle of a card."""
	glyph, inset = '$VAR[L_AddonGlyph%s]' % n, size // 4
	return control('group', *box(x, y, size, size), vis(cond),
	               control('image', *box(0, 0, size, size), E('texture', 'lumen/white.png', diffuse='lumen/mask_square.png', colordiffuse='FF1E1E23'),
	                       vis('String.StartsWith(%s.Icon,default)' % ADDON_ITEMS[n])),
	               control('image', *box(0, 0, size, size), E('texture', '$VAR[L_AddonPicture%s]' % n, background='true', diffuse='lumen/mask_square.png', colordiffuse=colour), *more),
	               image(inset, inset, size - 2 * inset, size - 2 * inset, glyph, None, None, None, E('aspectratio', 'keep')))


# A focused card's name that doesn't fit would move for as long as the focus stays, and Kodi draw all that time. Where the name is
# written in full above the row, or a page can be left on for hours, it is cut instead
STILL = E('scroll', 'false')


def long_name(on, *place):
	"""A row's or a card's name, which may not fit (label()'s arguments up to its text): on the focused one (on) it moves, but only for the
	first 15 s after a key."""
	if not on:
		return [label(*place)]
	return [label(*place, None, None, vis('!System.IdleTime(15)'), E('scroll', 'true')), label(*place, None, None, vis('System.IdleTime(15)'), STILL)]


def dims(to, *controls):
	"""Of a card that shrinks as the focus leaves it (L_CardGlide): what is dimmer without the focus gets there meanwhile (to: how much is left
	of it, in %), not all at once at the end."""
	return control('group', anim('Unfocus', effect('fade', '100', to, '180'), condition='!' + LITE), *controls)


def left_at(id, *controls):
	"""A row's focused card, as bright as the others (OTHERS) while the focus is elsewhere. Not a colour that changes: a list works those
	out when a row changes, and one that changes while a dialog is open over the page would stay dim."""
	return control('group', anim('Conditional', effect('fade', '100', '82', '1'), condition='!Control.HasFocus(%d)' % id, reversible='false'), *controls)


def under_page(*windows, only=None):
	"""A page is not drawn while one of these is open over it: they fill the screen too, and two texts one over the other can't be
	read while the new one fades in. It is back at once as they close (not reversible). only: a further condition."""
	on = ' | '.join('Window.IsVisible(%s)' % w for w in windows)
	return anim('Conditional', effect('fade', '100', '0', '1'), condition='[%s] + %s' % (on, only) if only else on, reversible='false')


def round_pill(id, text=None, *more, on=False, pad=36, min_=140):
	"""A button as L_PillButton. on: one that stays on, which then has a check at its right end (a toggle button)."""
	kind, look = 'button', [E('texturefocus', 'lumen/pill.png', border='32', colordiffuse='lumen_focus'), E('texturenofocus', 'lumen/pill.png', border='32', colordiffuse='lumen_button')]
	if on:
		kind = 'togglebutton'
		look += [E('alttexturefocus', 'lumen/pill_check_fo.png', border='32,0,64,0', colordiffuse='lumen_focus'), E('alttexturenofocus', 'lumen/pill_check_sel.png', border='32,0,64,0'),
		         # room for the check
		         E('altlabel', text + '[COLOR 00FFFFFF]___[/COLOR]') if text else None]
	return control(kind, E('width', 'auto', min=str(min_)), E('height', 64), E('font', 'L_MenuFocus'), E('textcolor', 'lumen_text'), E('focusedcolor', 'lumen_focus_text'),
	               E('disabledcolor', 'lumen_disabled'), E('align', 'center'), E('aligny', 'center'), E('textoffsetx', pad), *look,
	               E('label', text) if text else None, *more, id=id)


# --- AddonBrowser.xml ---------------------------------------------------------------------------------------------------

# Kodi's folders on its first page: (path, Lumen's name for it, what it is for, its places among Kodi's when it can be missing)
ADDON_FOLDERS = (('user', 31087, 31093, ()), ('outdated', 31088, 31094, (1,)), ('downloading', 31089, 31095, (1, 2)), ('recently_updated', 31090, 31096, (1, 2, 3)),
                 ('repos', 31091, 31097, ()), ('install', 31092, 31098, ()), ('search', 137, 31099, ()))
ADDON_TABS = 9510  # the first page's tabs: what is installed, and then those folders
ADDON_LINE = 9509  # the line they are in
ADDONS_NEXT = 'lumen.addons.next'  # Home property: the page opens on the second of ADDONS_AT; Kodi ignores a start folder that is the last one's, and shows the folder it was left in
ADDONS_THERE = 9505  # Kodi's first page as a list of the skin's own, which is filled while the page is there already: which folders there are
WALL_EMPTY = 'Integer.IsEqual(Container(9501).NumItems,0)'  # only until it is filled: Lumen itself is in it
WALL_LATE = '%s + !%s' % (WALL_EMPTY, LITE)
WALL_WAIT = 100  # ms from there to its movement


# From an add-on to its page and back. That page (DialogAddonInfo.xml) is a dialog, so the browser stays under it, on the screen until the page's own
# background is there, and moves its parts itself, as over_show() in build_info_moves.py: the add-on's icon goes from the wall, or from beside a folder's
# rows, to its place on the page, and the wall parts around it; back, it all closes in again. The page's texts come and go by themselves. Not in Lite.
ADDON_OPENS = 'lumen.addon.opens'  # as OPENS: for the page, which fills it as it closes; the browser does as it opens
SETTINGS_OPENS = 'lumen.addon.settings'  # the same for the add-on's settings, over its page
# Not while the page over it closes; nor before that is loaded, which Kodi does the first time it opens. The page's own part starts in the second picture after
# that, and what goes by IsActive alone in the first, whose time is still from before the loading: it was ahead by that long, and gone before the page
# was there, so the icon went out for a moment. The page empties its property as it opens, and a text box after everything else has that one picture later (told()).
TOLD = 76020
ON_ADDON, ON_SETTINGS = ('[Window.IsActive(%s) + String.IsEmpty(Control.GetLabel(%d))]' % (page, TOLD) for page in ('addoninformation', 'addonsettings'))
OVER_ADDON = 'Window.IsActive(addoninformation)'
FROM_ADDON = '%s + !String.IsEmpty(Window(Home).Property(%s)) + !%s' % (OVER_ADDON, SETTINGS_OPENS, LITE)
SETTINGS_ICON = BESIDE_X, ROWS_Y + 4, 224  # the icon there
FROM_ADDONS = 'Window.IsActive(addonbrowser) + !String.IsEmpty(Window(Home).Property(%s)) + !%s' % (ADDON_OPENS, LITE)
ICON_AT = 1580, 108, 300  # on the page
ICON_FLIES, WALL_CLOSES = 380, 440  # how long; the wall itself is back once it has closed in
CARD_ICON, CARD_WIDE, CARD_HIGH, WALL_AT = 216, 256, 352, (20, ROWS_Y - 8)  # the wall: an icon, a card's cell: five to a row, as wide as the rows of the other pages


def told(opens):
	"""For ON_ADDON and ON_SETTINGS: the last control of the page under the other one. opens: that one's property."""
	return control('textbox', *box(-900, -100, 800, 40), E('font', 'L_Small'), E('label', '$INFO[Window(Home).Property(%s)]' % opens), id=TOLD)


def gives_way(goes_, comes, when=None, stays=True, under=ON_ADDON):
	"""What a part of the browser does as an add-on's page opens over it, and as that closes. The way back of what stays on the screen isn't '!ON_ADDON + when',
	which would start each time that when does (build_info_moves.py covered()); of what doesn't, it is: it may end elsewhere than it is at rest. under: what is over the page."""
	on = ' + '.join(c for c in (under, '!' + LITE, when and '[%s]' % when) if c)
	return [anim('Conditional', *goes_, condition=on, reversible='false'), anim('Conditional', *comes, condition='![%s]' % on if stays else '!' + on, reversible='false')]


def drifts(x, y, **more):
	"""Out of the way of an add-on's page, by so much, and back."""
	return gives_way((effect('fade', '100', '0', '140'), effect('slide', '0,0', '%d,%d' % (x, y), '300', **OUT)),
	                 (effect('fade', '0', '100', '200', delay='80'), effect('slide', '%d,%d' % (x, y), '0,0', '300', delay='80', **OUT), settled(380)), **more)


def handed_over(back=WALL_CLOSES - 1):
	"""Something that another draws meanwhile. It goes in the second frame, when that one is there."""
	return gives_way((effect('fade', '100', '0', '1'),), (effect('fade', '0', '100', '1', delay=str(back)),))


def then_gone(**more):
	"""Not drawn any more once the page over it has its own background."""
	return gives_way((effect('fade', '100', '0', '1', delay=str(ICON_FLIES + 200)),), (effect('fade', '100', '100', '1'),), **more)


def comes_over(where, over):
	"""For the page over another one: (taken, rises_). taken(*controls): what the one under it draws until its icon is in its place, and again as soon as this one
	closes. rises_(n, *controls, by): the n-th of the parts that come one after another, and go. where: a condition for from_there(); over: one for the way back."""
	def taken(*controls):
		return control('group', from_there(where, effect('fade', '0', '100', '1', delay=str(ICON_FLIES))), anim('WindowClose', effect('fade', '100', '0', '1'), condition=over), *controls)

	def rises_(n, *controls, by=28):
		after = 80 + 30 * n
		return control('group', from_there(where, effect('fade', '0', '100', '200', delay=str(after)), effect('slide', '0,%d' % by, '0,0', '300', delay=str(after), **OUT) if by else None, settled(after + 300) if by else None),
		               anim('WindowClose', effect('fade', '100', '0', '110'), effect('slide', '0,0', '0,%d' % (by // 2), '110', tween='sine', easing='in') if by else None, condition=over), *controls)
	return taken, rises_


def while_away(*controls):
	"""What the browser draws only then."""
	return control('group', vis(ON_ADDON), anim('Hidden', effect('fade', '100', '100', str(WALL_CLOSES))), *controls)


def icon_flies(n, when, froms):
	"""The icon on its way; froms: [(its middle's x and y or None, its size or None, a further condition)]."""
	x, y, size = ICON_AT
	cx, cy, how = x + size // 2, y + size // 2, dict(tween='sine', easing='inout')
	slides_, zooms = [], []
	for fx, fy, wide, cond in froms:
		if wide:
			ends = '%.2f' % (100 * wide / size)
			zooms += gives_way((effect('zoom', ends, '100', str(ICON_FLIES), center='%d,%d' % (cx, cy), **how),), (effect('zoom', '100', ends, str(ICON_FLIES), center='%d,%d' % (cx, cy), **how),), cond, stays=False)
		if fx is not None or fy is not None:
			by = '%d,%d' % (0 if fx is None else fx - cx, 0 if fy is None else fy - cy)
			slides_ += gives_way((effect('slide', by, '0,0', str(ICON_FLIES), **how),), (effect('slide', '0,0', by, str(ICON_FLIES), **how),), cond, stays=False)
	return control('group', vis(when), *slides_, control('group', *zooms, addon_icon(x, y, size, n)))


def addons_part():
	"""L_AddonsPart: the wall as cards of their own, which part and close in again, as a list can't; and the icon that flies, over them."""
	at = lambda what, n: 'Container(9501).%s(%d)' % (what, n)

	def aside_(k, others, what, axis):
		out = []
		for p in others:
			far, by = abs(k - p), axis % ((40 + 26 * abs(k - p)) * (1 if k > p else -1))
			if far:
				late, after = {'delay': str(12 * (far - 1))} if far > 1 else {}, {'delay': str(20 + 24 * far)}
				out += gives_way((effect('fade', '100', '0', '140', **late), effect('slide', '0,0', by, '300', **late, **OUT)),
				                 (effect('fade', '0', '100', '160', **after), effect('slide', by, '0,0', '270', **after, **OUT)), at(what, p))
		return out

	def card_(n):
		item, chosen = 'Container(9501).ListItemPosition(%d)' % n, at('Position', n)
		texts = lambda colour, cond: control('group', vis(cond), label(20, 252, CARD_ICON, 36, 'L_Meta', colour, '$INFO[%s.Label]' % item, None, None, STILL),
		                                     label(20, 284, CARD_ICON, 32, 'L_Small', 'lumen_text_dim', '$VAR[L_AddonUnderP%d]' % n))
		names = control('group', *gives_way((effect('fade', '100', '0', '120'),), (effect('fade', '0', '100', '160', delay='200'),), chosen), texts('FFFFFFFF', chosen), texts(OTHERS, '!' + chosen))
		return control('group', *box(0, CARD_HIGH * (n // WALL_ACROSS)), vis('!String.IsEmpty(%s.Label)' % item), *aside_(n // WALL_ACROSS, range(WALL_DOWN), 'Row', '0,%d'),
		               addon_icon(20, 20, CARD_ICON, 'P%d' % n, OTHERS, cond='!' + chosen), names)
	middle = lambda k: WALL_AT[k] + 20 + CARD_ICON // 2
	return include('L_AddonsPart', while_away(
		control('group', vis('%s + Control.HasFocus(9501)' % AT_FIRST), anim('Conditional', effect('fade', '0', '100', '1'), condition=ON_ADDON, reversible='false'),
			*[control('group', *box(WALL_AT[0] + CARD_WIDE * c, WALL_AT[1]), *aside_(c, range(WALL_ACROSS), 'Column', '%d,0'), *[card_(r * WALL_ACROSS + c) for r in range(WALL_DOWN)]) for c in range(WALL_ACROSS)]),
		icon_flies('1', '%s + Control.HasFocus(9501)' % AT_FIRST, [*[(middle(0) + CARD_WIDE * c, None, None, at('Column', c)) for c in range(WALL_ACROSS)], *[(None, middle(1) + CARD_HIGH * r, None, at('Row', r)) for r in range(WALL_DOWN)],
			(None, None, CARD_ICON * 1.05, '!Skin.HasSetting(lumen_no_zoom)'), (None, None, CARD_ICON, 'Skin.HasSetting(lumen_no_zoom)')]),
		icon_flies('50', '!' + AT_FIRST, [(BESIDE_X + BESIDE_ICON // 2, HELP_Y + BESIDE_ICON // 2, BESIDE_ICON, None)])))


def addon_browser():
	"""AddonBrowser.xml (WINDOW_ADDON_BROWSER, a media window; xbmc/addons/gui/GUIWindowAddonBrowser.cpp): 5 settings,
	7 hide foreign, 8 hide incompatible (Kodi selects them), 9 check for updates, 3 sort by (CGUIMediaWindow), and Kodi's list, in
	one of the two views: 51 on its first page, 50 in its folders. Lumen: both are pages as a settings section. The first: Kodi's folders are
	the tabs, after one for what is installed, a wall under them (9501, the skin's own list); beside it what the focused tab or add-on is. Kodi's
	own list of the folders isn't seen, as a list's items are all as wide: it says which there are, and when Kodi gives it the focus (back from
	one) it passes it on to the tab that was left. What it has there is nothing (ADDONS_AT): the page is there at once, and the add-ons and the folders that
	can be missing come when Kodi has them, with a word about it if that takes a second. A folder: its name, the options in a line, the rows, and beside them what the focused add-on
	is."""
	on = 'Control.HasFocus(%d)'
	one = 'Container(9501).ListItem'
	about = lambda n, item, text, lines=12, own=(): beside_one(lambda *at: control('group', *own, addon_icon(*at, n)) if own else addon_icon(*at, n), ('L_MenuFocus', 'lumen_text', '$INFO[%s.Label]' % item, None, None, STILL),
	                                                   ('L_Meta', 'lumen_text_dim', '$INFO[%s.AddonCreator,$LOCALIZE[31104] ]' % item), text, lines)

	# the first page
	size, wide, high = CARD_ICON, CARD_WIDE, CARD_HIGH

	def card_(focused):
		colour = 'FFFFFFFF' if focused else OTHERS
		icon = addon_icon(20, 20, size, '', colour)
		if focused:
			icon = control('group', use('L_CardGlide', zoom='105', center='128,128', mid='128,128'), icon, use('L_CardSettle', id='9501', w=str(size), h=str(size), mask='mask_square.png', dark=DARKER))
		name = label(20, 252, size, 36, 'L_Meta', colour, '$INFO[ListItem.Label]', None, None, STILL)
		texts = [dims(82, name) if focused else name, label(20, 284, size, 32, 'L_Small', 'lumen_text_dim', '$VAR[L_AddonUnder]')]
		if not focused:
			return [icon, *texts]
		return [left_at(9501, icon, *texts)]
	def leaves_page(at):
		"""Back leaves the first page. Kodi does that by itself only in the folder the page was opened with, and it forgets which that was when the skin is loaded
		again (its own update): it then went to its own first folder, which looks the same and takes a while, and left with the next Back. at: the group
		that the control is in, where the focus goes, that is nowhere: with a command alone Kodi's own Back would follow."""
		return E('onback', 'Action(PreviousMenu)'), E('onback', at)
	installed = control('panel', *box(20, ROWS_Y - 8, 5 * wide, 2 * high), E('orientation', 'vertical'), E('onup', ADDON_TABS), E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 'noop'),
	                    E('pagecontrol', 61), use('L_Scroll', time='240'), E('onclick', 'Action(Info)'),
	                    E('itemlayout', *card_(False), width=wide, height=high), E('focusedlayout', *card_(True), width=wide, height=high),
	                    E('content', 'addons://user/all/', sortby='label', sortorder='ascending'), *handed_over(), to_tabs(ADDON_TABS), id=9501)
	ring = use('L_GlideRing', wall='true', of='9501', left='20', top=str(ROWS_Y - 8), pitch=str(wide), drop=str(high), w=str(size + 20), h=str(size + 20), texture='ring_square.png',
	           zoom='105', center='128,128', mid='128,128', shown=on % 9501 + ' + Integer.IsGreater(Container(9501).NumItems,0)')

	def folder(id, name, *more, there=(), lit='false'):
		"""A tab. Each has the page's condition itself, and their line is in no group that hides: when a folder opens Kodi then sees that
		the tab can't have the focus any more, and gives it to the rows (GUIWindow.cpp DoProcess; it doesn't look at what is in a hidden
		group, and the keys would be dead). When none opens (no search text, no connection) the tab still has it. there: conditions, one of
		which holds while Kodi has that folder. lit: when it is the current one; without a condition a pressed one would stay so."""
		# Kodi has those late, and one that comes in before the focused tab would push that out of the line, with another one in its place under the pill:
		# it waits until the focus is no longer on a tab after it. Once there it stays
		after = [on % n for n in (*range(id + 1, ADDON_TABS + len(ADDON_FOLDERS) + 1), 9)]
		waits = ' + [%s] + [Control.IsVisible(%d) | ![%s]]' % (' | '.join(there), id, ' | '.join(after)) if there else ''
		return tab(id, E('label', '$LOCALIZE[%d]' % name), vis(AT_FIRST + waits), E('usealttexture', lit), *leaves_page(ADDON_LINE), *more, focused='$VAR[L_InkTab]')

	def opens(path):
		return E('onclick', 'InstallFromZip' if path == 'install' else 'Container.Update(addons://%s/)' % path)
	# down from any of them: to the first, as what is under them is its, and from there to the wall. All in one frame, in which Kodi doesn't count the
	# first one's place (Container.Position keeps the one that was left): so the pill is held while the first is the one the line would go back to
	bar, (*light_, names) = over_rows(tab_line(ADDON_LINE, 9501, '!' + on % 9501, folder(ADDON_TABS, 31109, E('altlabel', '[COLOR lumen_text]$LOCALIZE[31109][/COLOR]'), E('onclick', 'SetFocus(9501)', condition='!' + WALL_EMPTY), lit=on % 9501),
	                 # one that comes and goes is looked for where it can be in Kodi's list
	                 *[folder(ADDON_TABS + n, name, opens(path), there=['String.StartsWith(Container(%d).ListItemAbsolute(%d).FolderPath,addons://%s)' % (ADDONS_THERE, at, path) for at in places])
	                   for n, (path, name, _, places) in enumerate(ADDON_FOLDERS, 1)], folder(9, 31110),
	                 held='!ControlGroup(%d).HasFocus(%d)' % (ADDON_LINE, ADDON_TABS), left=[E('ondown', 'SetFocus(%d)' % ADDON_TABS), E('ondown', 'SetFocus(9501)', condition='!' + WALL_EMPTY)], wall=9501, row=2))
	# the animation does nothing, but without one Kodi doesn't run an <onfocus>
	folders = control('list', *box(-200, -200, 100, 100), E('orientation', 'vertical'), vis(AT_FIRST), E('onfocus', 'SetFocus(%d)' % ADDON_LINE), anim('Focus', effect('fade', '100', '100', '1')),
	                  E('itemlayout', width=100, height=10), E('focusedlayout', width=100, height=10), id=51)
	# never enabled: in a folder Kodi would give it the focus, as the first that can have it
	there = control('list', *box(-200, -200, 100, 100), E('orientation', 'vertical'), E('enable', 'false'), E('itemlayout', width=100, height=10), E('focusedlayout', width=100, height=10), E('content', '$VAR[L_AddonsThere]'), id=ADDONS_THERE)
	# filled when the page has come in already (the first time after Kodi starts), it comes as it does with the page: one row after the other, a moment
	# later, for its icons to be there. The light on its first card is only there once it has the focus
	wait = str(WALL_WAIT)
	fills = lambda *more: from_there(WALL_LATE, effect('fade', '0', '100', '200', delay=wait), *more)
	wall = [control('group', fills(effect('slide', '0,%d' % FOLDER_BY, '0,0', '300', delay=wait, **OUT)), installed), use_if('!' + LITE, 'L_WallWave')]
	loads = label(40, ROWS_Y + 250, ROWS_W, 80, 'L_Menu', 'lumen_text_dim', '$LOCALIZE[31268]', None, 'center', vis('%s + String.IsEqual(%s,addonbrowser)' % (WALL_EMPTY, FOLDER_IN)), anim('Visible', effect('fade', '0', '100', '200', delay='1000')))  # the second: Kodi skips the animation of what is there as a page opens
	loads_light = beam(40 + ROWS_W // 2 - 176, ROWS_Y + 340, 352, vis('%s + String.IsEqual(%s,addonbrowser)' % (WALL_EMPTY, FOLDER_IN)), anim('Visible', effect('fade', '0', '100', '200', delay='1000')))
	head = control('group', vis(AT_FIRST), new_folder('addonbrowser', 'L_FolderFades'), *drifts(0, -24), label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[5]'), page_title('$LOCALIZE[24001]'))
	first = control('group', vis(AT_FIRST), new_folder('addonbrowser'),
		control('group', vis('!' + on % 9501), *drifts(0, 20), help_beside('$VAR[L_AddonTabAbout]')),
		control('group', vis(on % 9501), *drifts(0, 20), *about('1', one, '[COLOR CCFFFFFF]$VAR[L_AddonNow][/COLOR][CR][CR]$VAR[L_AddonSays]')),
		*wall, loads, loads_light, control('group', *gives_way((effect('fade', '100', '0', '100'),), (effect('fade', '0', '100', '120', delay='320'),)), control('group', use_if('!' + LITE, 'L_AfterTravel', when=on % 9501), ring)), control('group', *drifts(0, 0), fills(), use('L_ScrollBar', id='61', of='9501', left='1300', top=str(ROWS_Y + 4), height=str(ROWS_H - 8))), id=9500)

	# a folder
	W, R = ROWS_W, 80
	has = on % 50

	def row(focused):
		text, dim = ('lumen_focus_text',) * 2 if focused else ('lumen_text', 'lumen_text_dim')
		return [image(12, 12, 52, 52, '$VAR[L_AddonIcon]', None, None, None, E('aspectratio', 'keep')),
		        label(88, 0, W - 88 - 460, 76, 'L_MenuFocus' if focused else 'L_Menu', text, '$VAR[L_AddonRow]'),
		        label(W - 450, 0, 414, 76, 'L_Meta', dim, '$VAR[L_AddonState]', None, 'right')]
	addons = moving(control('list', *box(40, ROWS_Y, W, 9 * R), E('orientation', 'vertical'), vis('!' + AT_FIRST), E('onup', 9000), E('ondown', 50), E('pagecontrol', 60), use('L_Scroll', time='200'),
	                 E('itemlayout', *row(False), height=R, width=W),
	                 E('focusedlayout', pill(0, 0, W, 76, 'lumen_focus', has), pill(0, 0, W, 76, 'lumen_soft', '!' + has),
	                   control('group', vis(has), *row(True)), control('group', vis('!' + has), *row(False)), height=R, width=W), id=50), *drifts(0, 28), new_folder('addonbrowser'))
	of_one = '!String.IsEmpty(Container(50).ListItem.AddonName)'
	new_ = [vis('!' + AT_FIRST), anim('Visible', effect('fade', '0', '100', '180'), condition='!' + LITE)]  # what all the folders have
	inside = control('group', vis('!' + AT_FIRST),
		control('group', *new_, label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', CRUMBS)),
		label(40, 114, 1160, 96, 'L_Title', 'lumen_text', '$INFO[Container.FolderName]', None, None, new_folder('addonbrowser', 'L_FolderFades'), *drifts(0, -24)),
		control('group', vis(of_one), new_folder('addonbrowser'), *drifts(0, 20), *about('50', 'Container(50).ListItem', '$VAR[L_AddonAbout]', own=handed_over())),
		control('group', *new_, *drifts(0, -24), pill_line(9000, 50, round_pill(3, None, vis('Control.IsEnabled(3)')), round_pill(7, '$LOCALIZE[25001]', vis('Control.IsEnabled(7)'), on=True), round_pill(8, '$LOCALIZE[24999]', vis('Control.IsEnabled(8)'), on=True),
		          round_pill(9601, '$LOCALIZE[31110]', vis('!Control.IsEnabled(7)'), E('onclick', 'SendClick(9)')), round_pill(5, '$LOCALIZE[5]'))),
		control('group', new_folder('addonbrowser'), *drifts(0, 0), use('L_ScrollBar', of='50', left='1300', top=str(ROWS_Y + 4), height=str(ROWS_H - 8))),
		label(40, ROWS_Y, W, 80, 'L_Menu', 'lumen_text_dim', '$LOCALIZE[2080]', None, 'center', vis('Integer.IsEqual(Container(50).NumItems,0) + !Container(50).IsUpdating')), id=9502)
	ways = folder_way('addonbrowser')
	# Kodi's two views are beside the groups, not in them: it asks each for its own condition only, to tell which is on (GUIViewControl.cpp)
	return E('window', E('defaultcontrol', 9599, always='true'), E('onload', 'NotifyAll(plugin.video.lumen,kodi_values)'), E('onload', 'SetProperty(%s,1,home)' % ADDON_OPENS),
	         *[E('onload', does % ADDONS_NEXT, condition='String.StartsWith(Container.FolderPath,%s)' % at) for does, at in zip(('SetProperty(%s,1,home)', 'ClearProperty(%s,home)'), ADDONS_AT)], *tells_folder('addonbrowser'), E('views', '50,51'), *light_left(ADDON_LINE, '!' + on % 9501, ('addons', None), also=AT_FIRST), *builds_home('addonbrowser'), page_opens(FROM_HUB),
	         E('controls', *goes_home(*lit_page('L_LightAddons', [('addons', None)], *gives_way((effect('fade', '100', '0', '300'),), (effect('fade', '0', '100', '300'),)),
	                                 under=while_away(control('group', *then_gone(), control('group', *gives_way((effect('fade', '0', '100', '120'),), (effect('fade', '100', '0', '300'),)), background())))),
	           *ways[0], control('group', E('defaultcontrol', ADDON_LINE), under_page('addonsettings'), under_page('addoninformation', only=LITE), *then_gone(), control('group', *drifts(0, 0), *art_above('lumen/settings/addons_art.png')), head,
	             *arrives(FROM_HUB, first, control('group', vis(AT_FIRST), new_folder('addonbrowser', 'L_FolderFades'), *drifts(0, -24), *bar), folders, there, addons, inside), use_if('!' + LITE, 'L_Wave'), *arrives(FROM_HUB, *light_, control('group', new_folder('addonbrowser', 'L_FolderFades'), *drifts(0, -24), names)),
	             use_if('!' + LITE, 'L_AddonsPart'), CLOCK, id=9599), *ways[1], leaves(2), told(ADDON_OPENS))))


# --- DialogAddonInfo.xml -------------------------------------------------------------------------------------------------

def dialog_addon_info():
	"""DialogAddonInfo.xml (WINDOW_DIALOG_ADDON_INFO; xbmc/addons/gui/GUIDialogAddonInfo.cpp): 6 install / update /
	uninstall, 7 enable / disable, 12 open / run / use (Kodi labels those three), 8 update and 14 versions (Kodi shows
	one), 9 configure, 10 dependencies, 13 auto-update (Kodi labels and selects it), list 50 the screenshots; the add-on
	is ListItem.*. Lumen: a page, as a title's: the name, what it does, what can be done with it in a line, and under
	that what is new, the screenshots, and its details at the right. What can't be done now isn't there."""
	# allowhiddenfocus: Kodi keeps this window from one add-on to the next, and gives a button the focus before it is drawn again
	can = lambda id: E('visible', 'Control.IsEnabled(%d)' % id, allowhiddenfocus='true')
	key_ = lambda text, info: control('group', *box(0, 0, 360, 88), vis('!String.IsEmpty(%s) + !String.Contains(%s,1601)' % (info, info)),  # 1601: Kodi's 'never'
	                                  label(0, 0, 360, 32, 'L_Small', 'lumen_text_dim', text), label(0, 32, 360, 40, 'L_Meta', 'lumen_text', '$INFO[%s]' % info))
	details = [control('grouplist', *box(x, 568, 360, 5 * 88), E('itemgap', 0), E('usecontrolcoords', 'true'), *[key_('$LOCALIZE[%d]' % text, 'ListItem.' + info) for text, info in keys])
	           for x, keys in ((1120, ((467, 'AddonType'), (553, 'AddonSize'), (12014, 'AddonLastUpdated'))),
	                           (1520, ((31107, 'AddonOrigin'), (35257, 'AddonInstallDate'), (12012, 'AddonLastUsed'))))]
	update = 'Control.IsVisible(8)'
	buttons = control('grouplist', *box(40, 446, SCREEN_W - 80, 64), E('orientation', 'horizontal'), E('itemgap', 16), E('usecontrolcoords', 'true'), use('L_Scroll', time='200'),
	                  # Kodi gives Configure or Install the focus; when there is neither, the one that is always there
	                  E('defaultcontrol', 9008, always='true'), E('onup', 9000), *nav('ondown', (50, 'Control.IsVisible(50)'), 9000),
	                  round_pill(12, None, can(12)), round_pill(9, '$LOCALIZE[24020]', can(9)),
	                  # Kodi's 8 and 14 in one
	                  round_pill(9008, '$VAR[L_AddonUpdateOr]', E('onclick', 'SendClick(8)', condition=update), E('onclick', 'SendClick(14)', condition='!' + update)),
	                  # Kodi writes 13's text itself, on both its looks: no room for the check, and nothing that tells its light that it is on. 9013 stands for
	                  # it; as a radio button 13's text ends in (*) when it is on, and Kodi reads from it what was chosen, so it has to be pressed itself
	                  round_pill(9013, '$LOCALIZE[21340]', can(13), E('selected', 'String.Contains(Control.GetLabel(13),*)'), *[E('onclick', do) for do in ('SetFocus(13)', 'Action(Select)', 'SetFocus(9013)')], on=True), round_pill(10, '$LOCALIZE[39024]', can(10)), round_pill(7, None, can(7)), round_pill(6, None, can(6)), id=9000)
	unseen = [control('button', *box(-200, -200, 10, 10), E('label', ''), id=id) for id in (8, 14)] + [control('radiobutton', *box(-200, -200, 10, 10), E('label', ''), id=13)]
	shots = 'Integer.IsGreater(Container(50).NumItems,0)'
	text = lambda h, cond: control('textbox', *box(40, 616, 960, h), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('label', '$VAR[L_AddonThen]'), vis(cond),
	                               E('autoscroll', '!System.IdleTime(60)', delay='8000', time='3000', repeat='8000'))
	shot = lambda: [control('image', *box(20, 20, 320, 180), E('texture', '$INFO[ListItem.Thumb]', background='true', diffuse='lumen/mask_landscape.png'), E('aspectratio', 'scale', scalediffuse='false'))]
	shots_ = control('list', *box(20, 820, 1032, 220), E('orientation', 'horizontal'), use('L_Scroll', time='200'), E('onup', 9000), E('ondown', 50), vis(shots),
	                 E('itemlayout', *shot(), width=340, height=220), E('focusedlayout', *shot(), width=340, height=220), id=50)
	ring = use('L_GlideRing', **around(50), left='20', top='820', pitch='340', w='340', h='200', texture='ring_landscape.png', zoom='100', center='0,0', mid='180,110', shown='Control.HasFocus(50) + ' + shots)
	taken, rises_ = comes_over(FROM_ADDONS, 'Window.IsActive(addonbrowser) + !' + LITE)
	# under its settings: the icon goes to its place there; the name is the same in both
	x, y, size = ICON_AT
	to = [size_ + SETTINGS_ICON[2] // 2 - (at + size // 2) for size_, at in zip(SETTINGS_ICON, (x, y))]
	middle, smaller, how = '%d,%d' % (x + size // 2, y + size // 2), '%.2f' % (100 * SETTINGS_ICON[2] / size), dict(tween='sine', easing='inout')
	way = lambda start, end: effect('slide', start, end, str(ICON_FLIES), **how)
	icon = control('group', *gives_way((way('0,0', '%d,%d' % tuple(to)),), (way('%d,%d' % tuple(to), '0,0'),), under=ON_SETTINGS), control('group',
		*gives_way((effect('zoom', '100', smaller, str(ICON_FLIES), center=middle, **how),), (effect('zoom', smaller, '100', str(ICON_FLIES), center=middle, **how),), under=ON_SETTINGS), addon_icon(*ICON_AT)))
	off = lambda y: drifts(0, y, under=ON_SETTINGS)
	# what its settings say it is, from the start (plugin.video.lumen lumen/kodivalues.py addon())
	tells = [E('onload', 'SetProperty(lumen.addon.%s,%s,home)' % (name, value), condition='![%s]' % UNKNOWN_ICON % 'ListItem') for name, value in (('id', '$INFO[ListItem.Property(Addon.ID)]'), ('name', '$ESCINFO[ListItem.AddonName]'), ('icon', '$ESCINFO[ListItem.Icon]'))]
	return E('window', E('defaultcontrol', 9000, always='true'), *tells, E('onload', 'SetProperty(%s,1,home)' % SETTINGS_OPENS), E('onload', 'ClearProperty(%s,home)' % ADDON_OPENS), E('onunload', 'SetProperty(%s,1,home)' % ADDON_OPENS), E('onunload', 'Skin.TimerStart(lumen_let_go)'), page_opens(FROM_ADDONS),
	         E('controls', taken(background()), control('group', under_page('addonsettings', only=LITE), *then_gone(under=ON_SETTINGS),
	           taken(icon, CLOCK),
	           rises_(0, label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', CRUMBS), by=0),
	           rises_(0, label(40, 114, 1500, 96, 'L_Title', 'lumen_text', '$INFO[ListItem.AddonName]')),
	           rises_(1, *off(-16), label(40, 216, 1500, 40, 'L_Meta', 'CCFFFFFF', '$INFO[ListItem.AddonVersion]' + DOT + '$VAR[L_AddonIs]$INFO[ListItem.AddonCreator,%s$LOCALIZE[31104] ]' % DOT)),
	           rises_(2, *off(-8), control('textbox', *box(40, 268, 1240, plot(4)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('label', '$VAR[L_AddonFirst]'),
	                   E('autoscroll', '!System.IdleTime(60)', delay='8000', time='3000', repeat='8000'))),
	           rises_(3, *off(20), buttons), rises_(4, *off(28), label(40, 568, 960, 40, 'L_Header', 'lumen_text', '$VAR[L_AddonThenTitle]'), text(plot(5), shots), text(plot(12), '![%s]' % shots), *details),
	           rises_(5, *off(28), shots_, ring), *unseen), told(SETTINGS_OPENS)),
	         type='dialog')


def dialog_addon_settings():
	"""DialogAddonSettings.xml: an add-on's settings, and a game's advanced settings (WINDOW_DIALOG_ADDON_SETTINGS,
	WINDOW_DIALOG_GAME_ADVANCED_SETTINGS; xbmc/addons/gui/GUIDialogAddonSettings.cpp): CGUIDialogSettingsBase's ids
	with categories (grouplist 3, template 10), 20 the settings level, 28 OK, 29 Cancel, 30 Defaults (Kodi labels
	them). Lumen: a page as Kodi's settings sections; beside the rows the add-on's icon, what the focused setting does, and
	the buttons. Kodi gives the window the add-on's id only: its name and its icon come from Lumen's service (lumen/kodivalues.py
	addon()); until they do, or without it, the title is Kodi's, 'Settings - Name'."""
	of = 'Window(Home).Property(lumen.addon.%s)'
	known = 'String.IsEqual(%s,Window(addonsettings).Property(Addon.ID))' % (of % 'id')
	small = lambda id: round_pill(id, pad=26, min_=110)
	row = lambda id, y, ids, *more: control('grouplist', *box(BESIDE_X, y, BESIDE_W, 64), E('orientation', 'horizontal'), E('align', 'right'), E('itemgap', 12), E('usecontrolcoords', 'true'),
	                                        E('onleft', 5), to_tabs(3), *more, *[small(i) if i != 20 else round_pill(20, None, E('onclick', 'SettingsLevelChange'), pad=26, min_=110) for i in ids], id=id)
	rows = control('grouplist', *box(40, ROWS_Y, ROWS_W, ROWS_H), E('itemgap', 4), E('pagecontrol', 60), E('onup', 3), E('ondown', 9001), E('onright', 9001), to_tabs(3), id=5)
	help_ = control('textbox', *box(BESIDE_X, ROWS_Y + 252, BESIDE_W, plot(8)), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'),
	                E('autoscroll', '!System.IdleTime(60)', delay='4000', time='1500', repeat='6000'), id=6)
	way, was = category_turns(rows, help_)
	taken, rises_ = comes_over(FROM_ADDON, '%s + !%s' % (OVER_ADDON, LITE))
	return E('window', E('onload', 'NotifyAll(plugin.video.lumen,addon_settings)'), E('onload', 'ClearProperty(%s,home)' % SETTINGS_OPENS), E('onunload', 'SetProperty(%s,1,home)' % SETTINGS_OPENS), E('onunload', 'Skin.TimerStart(lumen_let_go)'), page_opens(FROM_ADDON),
	         E('controls', taken(background(),
	           label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', CRUMBS), CLOCK,
	           label(40, 114, 1500, 96, 'L_Title', 'lumen_text', '$INFO[%s]' % (of % 'name'), None, None, vis(known)),
	           label(40, 114, 1500, 96, 'L_Title', 'lumen_text', None, 2, None, E('animation', 'WindowOpen', effect='fade', start='0', end='100', delay='500', time='1', condition=LITE), E('animation', 'WindowOpen', effect='fade', start='0', end='100', delay='320', time='180', condition='!' + LITE), vis('!' + known)),
	           control('image', *box(SETTINGS_ICON[0], SETTINGS_ICON[1], SETTINGS_ICON[2], SETTINGS_ICON[2]), E('texture', '$VAR[L_AddonSettingsIcon]', background='true', diffuse='lumen/mask_square.png'), vis(known))),
	           rises_(1, help_,
	           control('label', *box(BESIDE_X, ROWS_Y + 252, BESIDE_W, 76), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('wrapmultiline', 'true'),
	                   E('label', '$LOCALIZE[31108]'), vis('String.IsEmpty(Control.GetLabel(6))')),
	           *tab_line(3, 5, IN_TABS, rows=KODI_ROWS),
	           way, copies(rows, *SETTING_ROWS, first=UNDER_TITLE, comes=IN_ROWS), was,
	           use('L_ScrollBar', of='5', left='1300', top=str(ROWS_Y + 4), height=str(ROWS_H - 8)),
	           row(9002, 900, (20, 30), E('onup', 3), E('ondown', 9001)), row(9001, 976, (28, 29), E('onup', 9002), E('ondown', 3)),
	           tab(10, focused='$VAR[L_CategoryNow]'), *setting_templates(ROWS_W, title_h=44))),
	         type='dialog')


# --- Custom_1101_SettingsList.xml: the player's settings menu -------------------------------------------------------

def settings_list():
	"""Custom_1101_SettingsList.xml: Lumen's own menu, opened by VideoOSD and GameOSD after setting
	Window(Home).Property(lumen.menu): osd, 3d or games. Each item closes the menu and opens Kodi's window or runs
	Kodi's action (names from WindowIDs.dox and ActionTranslator.cpp). A column at the right, as the panels it opens: over a video it goes first and the dark
	stays (goes_first; the controls draw it: build_player.py)."""
	over_controls = 'Window.IsVisible(videoosd) + !' + LITE
	going = over_controls + ' + !String.IsEmpty(Window(Home).Property(lumen.dusk.then))'
	is_ = lambda c: 'String.IsEqual(Window(Home).Property(lumen.menu),%s)' % c
	stereo_on = 'Integer.IsGreater(System.StereoscopicMode,0)'
	entries = [
		('osd', 13396, 'ActivateWindow(osdaudiosettings)', None),
		('osd', 24133, 'ActivateWindow(osdsubtitlesettings)', None),
		('osd', 13395, 'ActivateWindow(osdvideosettings)', None),
		('osd', 36560, 'ActivateWindow(osdcmssettings)', 'System.HasCMS'),
		('osd', 298, 'ActivateWindow(videobookmarks)', None),
		('osd', 31161, 'ActivateWindow(playerprocessinfo)', None),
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
	items = [E('item', E('label', '$LOCALIZE[%d]' % s), *(goes_first(1101, action, over_controls) if c == 'osd' else [E('onclick', 'Dialog.Close(1101,true)'), E('onclick', action)]),
	           vis(is_(c) + (' + ' + cond if cond else ''))) for c, s, action, cond in entries]
	W, R, top = WIDE_W, 80, 184  # where the panels it opens have theirs
	return E('window', E('defaultcontrol', 9000, always='true'), column_opening(),
	         E('onload', 'ClearProperty(lumen.dusk.then,home)'),
	         E('onunload', 'ClearProperty(lumen.menu,home)'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         E('onunload', 'SetProperty(lumen.dusk.of,none,home)', condition=going), E('onunload', 'SetProperty(lumen.dusk,1,home)', condition=going),
	         E('controls', veil('!' + FULLSCREEN), veil_side(FULLSCREEN, player=True), column(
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
	there quitting is a restart, and the device's own follow (each only where Kodi can). Each of these closes the menu at once (force)
	before its action: ReloadSkin under an open custom dialog once crashed Kodi. That one goes by Home's loading sign (build_dialogs.py reload_sign)."""
	box_ = 'System.HasAddon(service.coreelec.settings)'
	close = E('onclick', 'Dialog.Close(1103,true)')
	entries = [(5, 'settings', None, None),
	           (31690, 'refresh', 'refresh_now', '$INFO[Window(Home).Property(lumen.refreshed)]'),
	           (31691, 'upload', 'send_history', None),
	           (31914, 'gauge', 'display_mode', '$VAR[L_PerformanceNow]')]
	to_settings = E('onclick', 'SetProperty(%s,menu,home)' % LIGHT_AT), E('onclick', 'Dialog.Close(1103)'), E('onclick', 'ActivateWindow(Settings)')
	items = [E('item', E('label', '$LOCALIZE[%d]' % text), E('label2', now) if now else None,
	           E('property', 'lumen/circle/%s.png' % icon, name='lumen.icon'), *(goes_first(1103, '$VAR[L_Run]action=%s)' % then) if then else to_settings))
	         for text, icon, then, now in entries]
	stops = [(31693, 'reload', RELOAD, None),
	         (31695, 'restart_kodi', 'Quit()', box_),
	         (31694, 'exit', 'Quit()', '!' + box_),
	         (31696, 'restart', 'Reboot()', box_ + ' + System.CanReboot'),
	         (31697, 'moon', 'Suspend()', box_ + ' + System.CanSuspend'),
	         (31698, 'power', 'Powerdown()', box_ + ' + System.CanPowerDown')]
	W, R, top = 640, 80, 140
	slot, size = W // 5, 76  # five on the box: a button in the middle of each fifth, its name under it in one or two lines
	below = top + len(items) * R + 36
	back = E('onup', 'SetFocus(3,%d,absolute)' % (len(items) - 1)), E('ondown', 'SetFocus(3,0,absolute)')  # to the nearest row
	# to the settings it goes with Home (LEAVE), and only its light and the clock stay in sight, for that page to take over
	stays = MENU_CHOSE
	goes = lambda *more: anim('Conditional', effect('fade', '100', '0', '90'), *more, condition='%s + !%s' % (stays, LITE))
	list_ = control('list', *box(0, top, W, len(items) * R), E('orientation', 'vertical'), E('onup', 9001), E('ondown', 9001),
	                E('scrolltime', 200, tween='cubic', easing='out'), *rows(3, W, R, 'entry'), E('content', *items), id=3)
	list_.taken = stays
	# it unfolds from the gear, which turns: the rows first, what is under them from further up; and it folds back into it
	gear = '%d,%d' % GEAR_AT
	opens = lambda *more: anim('WindowOpen', *more, condition='!' + LITE, reversible='false')
	closes = lambda *more: anim('WindowClose', *more, condition='![%s] + !%s' % (stays, LITE), reversible='false')
	fade_in, fade_out = effect('fade', '0', '100', '160'), effect('fade', '100', '0', '100')
	unfolds = lambda by, time, *what: control('group', opens(effect('fade', '0', '100', str(time - 40)), effect('slide', '0,-%d' % by, '0,0', str(time), tween='cubic', easing='out')), *what)
	window = E('window', E('defaultcontrol', 3, always='true'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         anim('WindowClose', effect('fade', '100', '100', str(LEAVE)), condition='[%s] + !%s' % (stays, LITE)),
	         E('onload', 'SetFocus(3,0,absolute)'),  # from the top each time, as a select dialog does
	         E('onload', 'ClearProperty(%s,home)' % LIGHT_AT), E('onload', 'ClearProperty(lumen.dusk.then,home)'),
	         E('controls', control('group', anim('Conditional', effect('fade', '100', '0', str(LEAVE)), condition='%s + !%s' % (stays, LITE)), veil()),  # it lifts, as Home's picture goes on
	           # Home's gear and clock, where they are there, above the dark: tools/build_home.py
	           control('group', anim('Conditional', effect('slide', '0,0', '%d,0' % rolled(LEAVE), str(LEAVE), tween='sine', easing='in'), condition='%s + !%s' % (stays, LITE)), opens(effect('fade', '0', '100', '100')), closes(fade_out),
	             image(1816, 40, 64, 64, 'lumen/disc.png', 'FFEADBC0'),
	             image(1822, 46, 52, 52, 'lumen/menu_gear.png', 'FF141418', None, None, anim('Conditional', effect('rotate', '0', '-' + turned(rolled(LEAVE)), str(LEAVE), center=gear, tween='sine', easing='in'), condition='%s + !%s' % (stays, LITE)),
	                   opens(effect('rotate', '60', '0', '300', center=gear, tween='cubic', easing='out')), closes(effect('rotate', '0', '40', '100', center=gear)))),
	           label(1430, 40, 350, 64, 'L_Clock', 'B3FFFFFF', '$INFO[System.Time]', None, 'right', vis('!Skin.HasSetting(lumen_no_clock)'), opens(fade_in), closes(fade_out)),
	           use_if('!' + LITE, 'L_MenuLight'), control('group', *box(SCREEN_W - 40 - W, 0),
	             goes(), opens(effect('zoom', '96', '100', '240', center=gear, tween='cubic', easing='out')),
	             closes(fade_out, effect('slide', '0,0', '0,-16', '100', tween='sine', easing='in'), effect('zoom', '100', '97', '100', center=gear, tween='sine', easing='in')),
	             unfolds(28, 200, list_),
	             unfolds(46, 220, control('grouplist', *box((slot - size) // 2, below, W, size), E('orientation', 'horizontal'), E('itemgap', slot - size),
	                     *back, *[round_button(9010 + i, icon, cond, close, *[E('onclick', a) for a in ([action] if isinstance(action, str) else action)])
	                                          for i, (_, icon, action, cond) in enumerate(stops)], id=9001)),
	             unfolds(62, 240, control('grouplist', *box(8, below + size + 8, W, 64), E('orientation', 'horizontal'), E('itemgap', 16),
	                     *[control('label', E('width', slot - 16), E('height', 64), E('font', 'L_Small'), E('textcolor', 'lumen_text_dim'),
	                               E('align', 'center'), E('wrapmultiline', 'true'), E('label', '$LOCALIZE[%d]' % text), vis(cond))
	                       for text, _, _, cond in stops])))),
	         type='dialog', id='1103')
	# the dark stays with it to the settings; and none is left behind as the skin is loaded again or Kodi stops
	window.leaves_when = '![%s] + !ControlGroup(9001).HasFocus()' % stays
	return window


def menu_light():
	"""The light of the gear menu's row for the settings, as the menu closes: it draws in to a disc around the row's icon, and flies on from there (dealt()). It is its
	corners, which only slide, and what is between them, which shrinks."""
	(x, y, w, h), to, own = MENU_PILL, GATHERS[0] - 36, 64
	when, how = MENU_CHOSE, dict(tween='cubic', easing='inout')
	go = lambda kind, end, **more: anim('Conditional', effect(kind, '0,0' if kind == 'slide' else '100', end, str(LEAVE - 20), **more, **how), condition=when)
	def between(x0, y0, w0, h0, x1, w1):
		sx = w1 / w0
		return image(x0, y0, w0, h0, 'lumen/white.png', 'lumen_focus', None, None, go('zoom', '%.3f,100' % (100 * sx), center='%.1f,%d' % ((x1 - sx * x0) / (1 - sx), y0)))
	corner = lambda right, below: image(x + (w - own if right else 0), y + (h - own if below else 0), own, own, 'lumen/list_pill.png', 'lumen_focus', '32', None, go('slide', '%d,0' % (to + (h - own if right else 0) - x - (w - own if right else 0))))
	return include('L_MenuLight', control('group', vis(when), *[
		control('group', anim('Conditional', effect('fade', '100', '0', '1', delay=str(LEAVE - 20)), condition=when), between(x + 31, y, w - 62, h, to + 31, h - 62), between(x, y + 31, w, h - 62, to, h),
		        *[corner(right, below) for right in (False, True) for below in (False, True)]),
		# the disc as it flies (flies()): there it is GENERAL_W wide
		image(*(round(m - n * h / GENERAL_W / 2) for m, n in zip(GATHERS, DISC_BOX[2:])), *(round(n * h / GENERAL_W) for n in DISC_BOX[2:]), 'lumen/settings/general_disc.png', 'lumen_focus', None, None, anim('Conditional', effect('fade', '0', '100', '30', delay=str(LEAVE - 50)), condition=when))]))


def gear_menu_vars():
	return [menu_light(), E('variable', E('value', '$LOCALIZE[31916]', condition=LITE), E('value', '$LOCALIZE[31917]'), name='L_PerformanceNow')]


# --- Custom_1156_LumenCardMenu.xml: a card's menu ---------------------------------------------------------------

def card_menu():
	"""Custom_1156_LumenCardMenu.xml: a movie's, show's or episode's menu, opened by a card's click or long press when
	Lumen settings > General say Menu (Includes_Lumen.xml: L_RowClick). The card's click filled the info pages'
	Home properties (lumen.movie.* / lumen.show.* / lumen.ep.*) and lumen.card.* (key, media, cw, dl, local, percent); on
	load plugin.video.lumen (lumen/cardmenu.py, action=card_state) reads what the card doesn't carry (My List,
	watched, download, a show's next episode) and sets lumen.card.loaded to the key. The rows are there from the start, going by the card
	until then, as the menu would jump to another height a moment after it opened; only what is rare and the card can't tell comes later. The actions are the info pages' own. Every item closes the menu first. It comes from the side of
	the screen the card is on (lumen.card.place: its column) and goes back there."""
	home = 'Window(Home).Property(%s)'.__mod__
	prop = lambda name: '$INFO[Window(Home).Property(%s)]' % name
	is_ = lambda name, value: 'String.IsEqual(%s,%s)' % (home(name), value)
	empty = lambda name: 'String.IsEmpty(%s)' % home(name)
	mv, tv, ep = is_('lumen.card.media', 'movie'), is_('lumen.card.media', 'tvshow'), is_('lumen.card.media', 'episode')
	loaded = 'String.IsEqual(%s,%s)' % (home('lumen.card.loaded'), home('lumen.card.key'))
	plugin = '$VAR[L_Run]action=%s)'
	dl_on = '!' + empty('lumen.dl.enabled')
	done = is_('lumen.card.dl', 'done')  # the card's badge: known before the state is read
	local = '!%s + !%s' % (done, empty('lumen.card.local'))  # in Kodi's library, and not downloaded, which goes first
	online = '!%s + %s' % (done, empty('lumen.card.local'))
	ep_args = 'tmdb_id=%s&season=%s&episode=%s' % (prop('lumen.show.id'), prop('lumen.ep.season'), prop('lumen.ep.number'))
	ep_dl_id = 'episode:%s:%s:%s' % (prop('lumen.show.id'), prop('lumen.ep.season'), prop('lumen.ep.number'))
	per = {  # what differs between a movie and an episode: (prefix of its properties, media for the plugin, its args, card condition)
		'movie': ('lumen.movie', 'movie', 'tmdb_id=%s' % prop('lumen.movie.id'), mv),
		'episode': ('lumen.ep', 'episode', ep_args, ep)}
	entries = []  # (label, icon, [(condition or None, action) or an include with such], visible)

	# Play / Resume, as the info pages' Play: a title you have as a file plays that
	def play_path(name, *when):
		"""Plays the title at this property's address."""
		return E('include', *[E('param', name='when', value=w) for w in when], E('param', name='path', value=home(name)), content='L_PlayPath')

	def curtain(of, *when, step='search'):
		"""The picture between the menu and the video (Includes_LumenCurtain.xml): what raises it, of these properties, under this condition."""
		return E('include', E('param', name='of', value=of), E('param', name='at', value='card'), *[E('param', name='when', value=w) for w in when],
		         E('param', name='step', value=step), content='L_CurtainUp')
	entries.append(('$VAR[L_MovieVerb]%s' % '$INFO[Window(Home).Property(lumen.movie.percent),  ·  ,% $LOCALIZE[31808]]', 'play',
	                [(None, 'ClearProperty(lumen.dl.mode,home)'), curtain('movie', '[%s | %s]' % (done, local), step='file'), curtain('movie', online),
	                 (done, plugin % ('dl_play&id=movie:%s&percent=%s' % (prop('lumen.movie.id'), prop('lumen.movie.percent')))),
	                 (local, plugin % ('lib_play&media=movie&tmdb_id=%s' % prop('lumen.movie.id'))),
	                 play_path('lumen.movie.path', online)], mv))
	entries.append(('$VAR[L_EpVerb] %s' % prop('lumen.ep.code'), 'play',
	                [(None, 'ClearProperty(lumen.dl.mode,home)'), curtain('episode', '[%s | %s]' % (done, local), step='file'), curtain('episode', online),
	                 (done, plugin % ('dl_play&id=%s&percent=' % ep_dl_id)),
	                 (local, plugin % ('lib_play&media=episode&%s' % ep_args)),
	                 play_path('lumen.ep.path', online)], ep))
	# a show: the episode its page's Play offers, once lumen/cardmenu.py knows it ("Play" until then, so the rows
	# don't move under the cursor; chosen before, the plugin finds the episode itself)
	entries.append(('$VAR[L_ShowPlayLabel]', 'play',
	                [(None, 'ClearProperty(lumen.dl.mode,home)'), curtain('show'),
	                 play_path('lumen.show.next_path', '!%s + %s' % (empty('lumen.show.next_path'), empty('lumen.show.next_own'))),
	                 ('%s | !%s' % (empty('lumen.show.next_path'), empty('lumen.show.next_own')), plugin % ('play_show&tmdb_id=%s' % prop('lumen.show.id')))], tv))
	# Play from the beginning: past POV's "Resume from…?" question (lumen/cardmenu.py play_start)
	for _, media, args, cond in per.values():
		entries.append(('$LOCALIZE[31880]', 'restart', [curtain(media), (None, plugin % ('play_start&media=%s&%s' % (media, args)))],
		                cond + ' + Integer.IsGreater(%s,0)' % home('lumen.card.percent')))
	# the info pages; an episode's own page, and its show's
	entries.append(('$LOCALIZE[31881]', 'info', [(None, 'ActivateWindow(1154)')], mv))
	entries.append(('$LOCALIZE[31881]', 'info', [(None, 'ActivateWindow(1150)')], tv))
	tile = is_('lumen.page', 'library')  # the Overview's tile Continue: no other card there is an episode's
	from_home = '!%s + Window.IsActive(home)' % LITE  # as one movement from the card, whose place the click noted (tools/build_info_moves.py over_home)
	entries.append(('$LOCALIZE[31882]', 'info', [*[(from_home + more, 'SetProperty(lumen.trip%s,home)' % what) for what, more in (('.at,' + prop('lumen.card.place'), ''), ('.pressed,' + prop('lumen.press'), ''), ('.way,menu', ' + !' + tile), ('.way,tile', ' + ' + tile), ('.ep,1', ''))], (None, 'ActivateWindow(1155)')], ep))
	entries.append(('$LOCALIZE[31830]', 'tv', [(None, 'ActivateWindow(1150)')], ep))
	# a show in Kodi's library with episodes missing (lumen/browse.py)
	entries.append((prop('lumen.show.missing'), 'episodes', [(None, plugin % ('mine_missing&tmdb_id=' + prop('lumen.show.id')))],
	                '%s + %s + !%s' % (tv, loaded, empty('lumen.show.missing'))))
	# My List: the movie, or the show (an episode's too); Add until it is known that it is there
	for cond, media, tmdb in ((mv, 'movie', prop('lumen.movie.id')), ('[%s | %s]' % (tv, ep), 'tv', prop('lumen.show.id'))):
		entries.append(('$VAR[L_CardListLabel]', '$VAR[L_CardListIcon]', [(None, plugin % ('mylist&media=%s&tmdb_id=%s' % (media, tmdb)))], cond))
	# its next episodes download by themselves (lumen/follow.py)
	entries.append(('$VAR[L_CardAutoLabel]', 'auto', [(None, plugin % ('follow&tmdb_id=%s' % prop('lumen.show.id')))], '[%s | %s] + %s' % (tv, ep, dl_on)))
	# which of your files of it plays, when there are several (lumen/files.py)
	for pre, media, args, cond in per.values():
		entries.append((prop(pre + '.versions'), 'collection', [(None, plugin % ('versions&media=%s&%s' % (media, args)))],
		                '%s + %s + !%s' % (cond, loaded, empty(pre + '.versions'))))
	# watched
	entries.append(('$VAR[L_MovieWatchedLabel]', 'watched',
	                [(None, plugin % ('mark&media=movie&tmdb_id=%s&year=%s' % (prop('lumen.movie.id'), prop('lumen.movie.year'))))], mv))
	entries.append(('$VAR[L_EpisodeWatchedLabel]', 'watched', [(None, plugin % ('mark&media=episode&' + ep_args))], ep))
	# downloads, as the info pages offer them (lumen/downloads.py publish_state); the card's badge says it before that is read
	for kind, (pre, media, args, cond) in per.items():
		dl_id = ep_dl_id if kind == 'episode' else 'movie:' + prop('lumen.movie.id')
		at = '%s + %s' % (cond, loaded)
		is_now = lambda *values: '[%s]' % ' | '.join('%s + [%s]' % (when, ' | '.join(is_(name, v) if v else empty(name) for v in values))
		                                             for when, name in ((loaded, pre + '.dl_state'), ('!' + loaded, 'lumen.card.dl')))
		entries.append(('$LOCALIZE[31826]', 'download', [curtain(media), (None, plugin % ('dl_start&media=%s&%s' % (media, args)))],
		                '%s + %s + %s' % (cond, dl_on, is_now('', 'failed'))))
		entries.append(('$LOCALIZE[31885]', 'stop', [(None, plugin % ('dl_cancel&id=' + dl_id))],
		                '%s + %s' % (cond, is_now('downloading', 'queued'))))
		entries.append(('$LOCALIZE[31825]', 'sources', [(None, 'ClearProperty(lumen.dl.mode,home)'), curtain(media),
		                                                play_path(pre + '.path')],
		                '%s + [%s | !%s]' % (cond, is_now('done'), empty(pre + '.local'))))
		entries.append(('$LOCALIZE[31828]', 'subs_get', [(None, plugin % ('subs_retry&id=' + dl_id))],
		                '%s + %s + [%s | %s]' % (at, is_now('done'), is_(pre + '.subs_state', 'partial'), is_(pre + '.subs_state', 'none'))))
		entries.append(('$LOCALIZE[31827]', 'trash', [(None, plugin % ('dl_cancel&id=' + dl_id))],
		                '%s + %s' % (cond, is_now('done'))))
	# More like this: the full-list page (Custom_1153) on TMDb's recommendations. The card stays beside that list (of=card: build_info_moves.py like_parts()), not in Lite, nor for an
	# episode on its show's page, which is no poster. From such a page itself it opens again with the other list: Timers.xml lumen_like
	on_list, no_card = 'Window.IsVisible(1153)', '[%s | Window.IsVisible(1150)]' % LITE
	for cond, media, tmdb in ((mv, 'movie', prop('lumen.movie.id')), ('[%s | %s]' % (tv, ep), 'tv', prop('lumen.show.id'))):
		for when, to, more, opens in ((no_card, 'list', '', 'ActivateWindow(1153)'), ('!%s + !%s' % (no_card, on_list), 'list', '&of=card', 'ActivateWindow(1153)'), ('!%s + %s' % (no_card, on_list), 'next.list', '&of=card', 'Skin.TimerStart(lumen_like)')):
			entries.append(('$LOCALIZE[31886]', 'similar',
			                [(None, 'SetProperty(lumen.%s.title,$ESCVAR[L_CardSimilarTitle],home)' % to),
			                 (None, 'SetProperty(lumen.%s.query,action=similar&media=%s&tmdb_id=%s%s,home)' % (to, media, tmdb, more)),
			                 (None, opens)], '%s + %s' % (cond, when)))
	# a title of yours that is another one (lumen/correct.py)
	for cond, own, media, args in ((mv, 'lumen.movie.local', 'movie', per['movie'][2]), (ep, 'lumen.ep.local', 'episode', ep_args),
	                               ('%s + %s' % (tv, loaded), 'lumen.show.local', 'tv', 'tmdb_id=' + prop('lumen.show.id'))):
		entries.append(('$LOCALIZE[31247]', 'pencil', [(None, plugin % ('mine_fix&media=%s&%s' % (media, args)))],
		                '%s + !%s' % (cond, empty(own))))
	# Remove from Continue Watching (a card of that row)
	for cond, media, tmdb in ((mv, 'movie', prop('lumen.movie.id')), ('[%s | %s]' % (tv, ep), 'tv', prop('lumen.show.id'))):
		entries.append(('$LOCALIZE[31887]', 'unwatch', [(None, plugin % ('cw_hide&media=%s&tmdb_id=%s' % (media, tmdb)))],
		                '%s + !%s' % (cond, empty('lumen.card.cw'))))

	def does(actions):
		"""The menu goes first; at once with what plays, as the curtain comes over it."""
		one = lambda a: a if not isinstance(a, tuple) else E('onclick', a[1], condition=a[0]) if a[0] else E('onclick', a[1])
		if not all(isinstance(a, tuple) for a in actions):
			return [E('onclick', 'Dialog.Close(1156)'), *map(one, actions)]
		return [*map(one, actions[:-1]), *goes_first(1156, actions[-1][1])]
	items = [E('item', E('label', text), E('property', icon if icon[0] == '$' else 'lumen/circle/%s.png' % icon, name='lumen.icon'),
	           *does(actions), vis(cond))
	         for text, icon, actions, cond in entries]
	W, top, R, N = 760, 116, 76, 10
	variants = [(cond, top + n * R + 40) for n, cond in counts(3, N, least=1)]
	lst = control('list', *box(28, top, W - 56, N * R), E('orientation', 'vertical'), E('onup', 3), E('ondown', 3),
	              E('scrolltime', 200, tween='cubic', easing='out'), *rows(3, W - 56, R, 'menu'), E('content', *items), id=3)
	load = plugin % ('card_state&media=%s&tmdb_id=%s&season=%s&episode=%s&key=%s' % (
		prop('lumen.card.media'), '$VAR[L_CardTmdb]', prop('lumen.ep.season'), prop('lumen.ep.number'), prop('lumen.card.key')))
	column = 'Window(Home).Property(lumen.card.place)'
	left, right = 'Integer.IsLess(%s,2)' % column, 'Integer.IsGreater(%s,3)' % column
	from_card = [anim(way, *[effect('fade', '0' if comes else '100', '100' if comes else '0', '160' if comes else '100'),
	                         effect('slide', *((by, '0,0') if comes else ('0,0', by)), '260' if comes else '100', tween='cubic' if comes else 'sine', easing='out' if comes else 'in')],
	                  *([effect('zoom', '97', '100', '260', center='960,540', tween='cubic', easing='out')] if comes else []), condition='!%s%s' % (LITE, cond), reversible='false')
	             for way, comes, places in (('WindowOpen', True, ('-56,18', '56,18', '0,28')), ('WindowClose', False, ('-24,8', '24,8', '0,14')))
	             for by, cond in zip(places, (' + ' + left, ' + ' + right, ''))]
	return E('window', E('defaultcontrol', 3, always='true'), E('include', 'L_DialogOpen'),
	         E('onload', 'SetFocus(3,0,absolute)'), E('onload', 'ClearProperty(lumen.dusk.then,home)'), E('onload', load),
	         E('controls', E('include', 'L_Dim'),
	           control('group', *from_card, fitted((SCREEN_W - W) // 2, W, variants, [heading(48, 44, W - 96, None, '$VAR[L_CardMenuTitle]'), control('group', E('include', 'L_PanelIn1'), lst)]))),
	         type='dialog', id='1156')


CARD = ('[ListItem.Property(tmdb_id) + [String.IsEqual(ListItem.Property(dbtype),movie) | '
        'String.IsEqual(ListItem.Property(dbtype),tvshow) | String.IsEqual(ListItem.Property(dbtype),episode)] | String.IsEqual(ListItem.Property(dbtype),music)]')


# what plays, in Home's top bar (tools/build_music.py pill()): the menu key and a long OK press have its controls for it (1186)
PILL = '[Window.IsActive(home) + Control.HasFocus(9011) | Control.HasFocus(2694)]'  # 2694: on the pages of the music (build_records.py)
PILL_MENU = 'ActivateWindow(1186)'  # tools/build_now_playing.py mini()


# an item of Kodi's video lists that Lumen has a page for: not an add-on, nor a music video (Kodi shows its album), an actor...
VIDEO_ITEM = ('Window.IsActive(videos) + !ListItem.IsParentFolder + !String.StartsWith(Container.FolderPath,addons://) + !String.IsEmpty(ListItem.Label) + '
              '[String.IsEmpty(ListItem.DBType) | %s]' % ' | '.join('String.IsEqual(ListItem.DBType,%s)' % kind for kind in ('movie', 'tvshow', 'season', 'episode', 'set', 'video')))


def held_before(timer='lumen_let_go'):
	"""A long press that began before what is in front now was there: tools/build_foundation.py let_go_timers."""
	return 'Skin.TimerIsRunning(%s) + Integer.IsEqual(Skin.TimerElapsedSecs(%s),0)' % (timer, timer)


def key_window(id, *actions, visible='false'):
	"""Lumen's keymap (plugin.video.lumen lumen/longpress.py) opens this empty dialog for a key that a skin can't catch where it
	should do something of Lumen's, or that depends on something. Its load actions run at once, where a skin timer would see to it
	up to half a second later. It is not modal, as it has a <visible>, so the page keeps the keys; that is false, and so it closes
	with the next frame."""
	return E('window', E('visible', visible), *actions, type='dialog', id=id)


def stop_window():
	"""Custom_1164: Stop on the full-screen video, from Lumen's keymap (plugin.video.lumen lumen/backstop.py), a long Back press (1163) and the player's
	controls. Kodi stops a video on the thread that draws and takes the keys, which stands still until the decoder and the connection are closed:
	seconds, on the box. So the video is only paused here, and Kodi goes back to the page with it still open behind; it is stopped once the page is there
	and no key is being pressed (the timer lumen_stopping, Timers.xml). The way back is sent to the video's window itself, as a dialog over it, the player's
	controls, would swallow it; they close with it. The service is told (servicemain.py Player.left), so that where it stopped is on the page as that opens. What can't be paused, as live TV, is stopped here. If the video came from Lumen, the
	picture it came out of (Includes_LumenCurtain.xml) comes over it first, and the page opens under that. Pressed again, it stops at once.
	The closing animation is the wait. Kodi leaves it out of a dialog that it hasn't drawn yet, so the picture is called for by the focus of a button:
	what an <onfocus> does comes a frame later, what an <onload> does at once. The animation can't ask for the picture, as that was asked in the same
	frame, and Kodi keeps the answer. What isn't Lumen's goes dark first in the same way (lumen.over.stop: leaves_window). The
	video's window has no closing animation then: it is closed from in here, as this one closes, and Kodi crashes if it has to draw in the middle of that."""
	later = 'Window.IsActive(fullscreenvideo) + Player.HasVideo + Player.PauseEnabled + !VideoPlayer.Content(LiveTV)'
	fast = '[Player.Forwarding | Player.Rewinding]'  # PlayerControl reaches the player past the controls that are still closing, but only turns these to normal speed
	pause = lambda tag, when: [E(tag, does, condition='%s + %s + !Player.Paused + %s' % (when, later, speed)) for does, speed in (('PlayerControl(Play)', '!' + fast), ('Action(Pause)', fast))]
	back, ours = '$EXP[L_CurtainBack]', '!String.IsEmpty(Window(Home).Property(lumen.curtain.art)) + Window.IsActive(fullscreenvideo) + !Skin.HasSetting(lumen_lite)'
	dark = 'String.IsEmpty(Window(Home).Property(lumen.curtain.art)) + [Window.IsActive(fullscreenvideo) | Window.IsActive(fullscreengame)] + Player.HasMedia + !%s' % LITE
	still, either = 'String.IsEmpty(%s)' % (OVER % 'stop'), '[%s | %s]' % (ours, dark)
	button = E('control', E('width', 1), E('height', 1), E('texturefocus', ''), E('texturenofocus', ''), E('label', ''),
	           E('onfocus', 'SetProperty(lumen.curtain,back,home)', condition=ours), E('onfocus', 'SetProperty(lumen.over.stop,1,home)', condition=dark), *pause('onfocus', either), type='button', id=1640)
	return key_window(1164, E('defaultcontrol', '1640', always='true'), E('onload', 'SetProperty(lumen.curtain.over,1,home)'), E('onload', 'SetProperty(lumen.show.focus_index,$INFO[Window(Home).Property(lumen.ep.at)],home)', condition='!String.IsEmpty(Window(Home).Property(lumen.curtain.from))'),
	                  E('onload', 'Action(Stop)', condition=back), *pause('onload', '![%s]' % either),
	                  anim('WindowClose', effect('fade', '100', '100', '250'), condition=ours), anim('WindowClose', effect('fade', '100', '100', '170'), condition=dark),
	                  E('onunload', 'SetProperty(lumen.stopping,$ESCINFO[Player.FilenameAndPath],home)', condition=later), E('onunload', 'NotifyAll(plugin.video.lumen,left)', condition=later), E('onunload', 'Action(FullScreen,fullscreenvideo)', condition=later),
	                  E('onunload', 'Action(Stop)', condition='Player.HasMedia + ![%s]' % later),
	                  E('controls', button), visible='Window.IsActive(1164) + [%s + !%s | %s + %s]' % (ours, back, dark, still))


def opens_window():
	"""Custom_1168_LumenOpens.xml: what Kodi plays by itself (a channel, a file of its library, a trailer, a game) comes out of the dark. The page darkens
	while it is opened, which can take seconds, with the name of a channel on it, and VideoFullScreen.xml comes in from black. If nothing comes of it the
	page is back. What Lumen plays has its curtain (Includes_LumenCurtain.xml).
	Kodi has the video before its first picture (Player.HasVideo), and only then goes to the full screen: so the dark that is there stays that long: as
	long as Kodi shows its busy disc, or else as the timer lumen_opens says, as an add-on can play a video in the background. It darkens a frame after it opened: Kodi stands still before it
	gets there, and for it the first picture is still in the time before that (login_screen)."""
	shows = '[%s]' % ' | '.join('Window.IsActive(%s)' % w for w in ('fullscreenvideo', 'fullscreengame', 'visualisation', 'slideshow'))
	sounds = '[%s]' % ' | '.join('Window.IsActive(%s)' % w for w in ('music', 'musicplaylist', 'radiochannels', 'radioguide', 'radiorecordings', 'radiotimers', 'radiosearch', *tv_windows('providers')[1:]))
	plain = '!%s + !$EXP[L_Curtain] + !$EXP[L_ComesBack] + String.IsEmpty(Window(Home).Property(lumen.stopping))' % LITE
	starts = 'Player.HasMedia + !Player.HasAudio + [!Player.HasVideo | Window.IsVisible(1168) + [Window.IsActive(busydialog) | !Integer.IsGreater(Skin.TimerElapsedSecs(lumen_opens),2)]]'
	return E('window', E('visible', '%s + !%s + !%s + %s' % (starts, shows, sounds, plain)), anim('WindowClose', effect('fade', '100', '0', '240', tween='sine', easing='inout'), condition='!' + shows, reversible='false'),
	         E('onload', 'SetProperty(lumen.over.opens,1,home)'), E('onunload', 'ClearProperty(lumen.over.opens,home)'),
	         E('controls', control('group', from_there('String.IsEmpty(%s) | !Control.IsVisible(1680)' % (OVER % 'opens'), effect('fade', '0', '100', '200', tween='sine', easing='inout')), image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'FF000000'),
	                               label(260, 640, 1400, 64, 'L_Header', 'lumen_text', '$INFO[VideoPlayer.ChannelName]', None, 'center')),
	           control('group', vis('!String.IsEmpty(%s)' % (OVER % 'opens')), id=1680)), type='dialog', id=1168)


def leaves_window():
	"""Custom_1169_LumenLeaves.xml: the way back from what isn't Lumen's: over the video and all that is on it as it goes dark, before it is stopped or left
	(stop_window), and still there when the page comes, any page, which it then uncovers. Kodi stands still while it stops a video and loads the page, so
	that starts one picture later, as in login_screen(): 1690 is seen by the controls before it only then. If the video stays after all, the timer
	lumen_leaves (Timers.xml) gives it back."""
	video, begins = '[Window.IsActive(fullscreenvideo) | Window.IsActive(fullscreengame)]', 'Control.IsVisible(1690)'
	hold = lambda time: anim('WindowClose', effect('fade', '100', '100', str(time)))
	return E('window', E('visible', '!String.IsEmpty(%s) + %s' % (OVER % 'stop', video)), E('onunload', 'ClearProperty(lumen.over.stop,home)'), anim('WindowOpen', effect('fade', '0', '100', '150')), hold(60),
	         E('controls', control('group', anim('Conditional', effect('fade', '100', '0', '260', tween='sine', easing='inout'), condition=begins), image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'FF000000')),
	           control('group', E('visible', '%s | %s' % (begins, video)), control('group', hold(280))),
	           control('group', E('visible', '!' + video), id=1690)), type='dialog', id=1169)


def card_key(id, means, action, unless=None):
	"""A key on a Lumen card: the menu key (1158), the Info key (1159), a long OK press (1160). It sends the card a Select, whose
	click (Includes_Lumen.xml L_RowClick) does what Window(Home).Property(lumen.longpress) says, 1 or info. On anything else, what
	the key does in Kodi."""
	when = lambda what: '%s + ![%s]' % (what, unless) if unless else what
	if id == 1159:  # in Kodi's lists of videos too, Lumen's page (build_about.py), and not after Kodi has looked it up itself
		from build_about import noted, run
		about = '![%s] + %s' % (CARD, VIDEO_ITEM)
		facts = noted()
		for fact in facts:
			fact.attrs['condition'] = '%s + %s' % (about, fact.attrs['condition']) if fact.attrs.get('condition') else about
		return key_window(id, *card_key_loads(means, action, when, '![%s] + ![%s]' % (CARD, VIDEO_ITEM)), *facts, E('onload', run('action=about'), condition=about))
	return key_window(id, *card_key_loads(means, action, when, '![%s] + ![%s]' % (CARD, PILL)), E('onload', PILL_MENU, condition=when(PILL)))


def card_key_loads(means, action, when, others):
	return (E('onload', 'SetProperty(lumen.longpress,%s,home)' % means, condition=when(CARD)),
	        E('onload', 'Action(Select)', condition=when(CARD)),
	        E('onload', 'Action(%s)' % action, condition=when(others)),
	        E('onload', 'ClearProperty(lumen.longpress,home)'))


def holds(id, ms, lite, *drawn):
	"""An empty dialog that closes by itself: how long that takes is how long the click that opened it waits. One for each wait: a condition on a property that the same click
	has just set would still get the answer from before it. With no time it closes as it opens, and is gone after a single picture: Kodi leaves the closing animation out for a
	window it hasn't drawn yet. So the others only close once they have been: button 1 gets the focus and hides because of it, and Kodi, which looks for that right after it has
	gone through the window, puts the focus on the default control, 2, which closes the window. On opening 2 has the focus for a moment too, but 1 can be seen then.
	drawn: what is done after the first picture."""
	wait = lambda ms, when=None: E('animation', 'WindowClose', effect='fade', start='100', end='100', time=str(ms), condition=when)
	button = lambda n, *more: E('control', E('width', '1'), E('height', '1'), E('texturefocus'), E('texturenofocus'), *more, type='button', id=str(n))
	return E('window', E('defaultcontrol', '1742', always='true'), E('onload', 'SetFocus(1741)'), wait(ms, '!' + LITE), wait(lite, LITE), E('controls',
		button(1741, E('visible', '!Control.HasFocus(1741)')), button(1742, *(E('onfocus', do, condition='!Control.IsVisible(1743)') for do in (*drawn, 'Dialog.Close(%d)' % id))),
		button(1743, E('visible', '!Control.HasFocus(1741)'))), type='dialog', id=str(id))


DOWN = 'Window(Home).Property(lumen.down)'  # of OK, on the box (plugin.video.lumen lumen/heldkeys.py): down, then long, and nothing once it is let go


def card_down():
	"""Custom_1173: OK goes down on Home or the full list, on the box. Kodi would only say so once it is let go, as it may become a long press. So the card dips at once, and what
	the press was is asked when it is up again: each of these windows is opened when the one before has closed, as Kodi works out the conditions of a list of actions
	before the first of them. Anything but a card gets its OK."""
	once = '!String.IsEqual(Window(Home).Property(lumen.held),ok)'  # as once_key
	card = '%s + String.IsEmpty(Window(Home).Property(lumen.curtain)) + %s' % (once, CARD)
	from build_music import plays
	song = plays('ListItem.Property(%s)')
	pill = '%s + %s' % (once, PILL)  # it dips as it does what it does, no sooner
	return key_window(1173, E('onload', 'SetProperty(lumen.whole,1,home)', condition='%s + %s' % (card, song)), E('onload', 'ClearProperty(lumen.whole,home)', condition='%s + !%s' % (card, song)),
	                  E('onload', 'SetProperty(lumen.dip,1,home)', condition=card), E('onload', 'SetProperty(lumen.press,$INFO[System.CurrentControlID],home)', condition=card), E('onload', 'ActivateWindow(1174)', condition=card),
	                  E('onload', 'ActivateWindow(1176)', condition='%s | %s' % (card, pill)), E('onload', 'Action(Select)', condition='%s + ![%s] + ![%s]' % (once, card, PILL)))


def card_asked():
	"""Custom_1176: the card is up again. While OK is still down and not yet long, it waits (1177: an infrared remote says after 0.3 s that it was let go, whatever it was)."""
	return key_window(1176, E('onload', 'ActivateWindow(1177)', condition='String.IsEqual(%s,down)' % DOWN), E('onload', 'ActivateWindow(1178)'))


def card_waits():
	"""Custom_1177: open until OK is let go or long. As holds(), but its button stays as long as that takes."""
	button = lambda n, *more: E('control', E('width', '1'), E('height', '1'), E('texturefocus'), E('texturenofocus'), *more, type='button', id=str(n))
	return E('window', E('defaultcontrol', '1772', always='true'), E('onload', 'SetFocus(1771)'), E('controls',
		button(1771, E('visible', '!Control.HasFocus(1771) | String.IsEqual(%s,down)' % DOWN)), button(1772, E('onfocus', 'Dialog.Close(1177)', condition='!Control.IsVisible(1771)'))), type='dialog', id='1177')


def card_does():
	"""Custom_1178: the card's click, which has dipped already (L_Press), or what a long press does (1160)."""
	long = 'String.IsEqual(%s,long)' % DOWN
	return key_window(1178, E('onload', 'SetProperty(lumen.dipped,1,home)'), E('onload', 'SetProperty(lumen.longpress,1,home)', condition=long), E('onload', 'Action(Select)', condition='![%s + %s]' % (long, PILL)), E('onload', PILL_MENU, condition='%s + %s' % (long, PILL)),
	                  E('onload', 'ClearProperty(lumen.longpress,home)'), E('onload', 'ClearProperty(lumen.dipped,home)'))


def once_key(id, name, action):
	"""OK or Back where it works as it goes down, on the box: a remote can repeat a key before Kodi takes it for a held one, but the
	service says so (plugin.video.lumen lumen/heldkeys.py)."""
	return key_window(id, E('onload', 'Action(%s)' % action, condition='!String.IsEqual(Window(Home).Property(lumen.held),%s)' % name))


def home_back():
	"""Custom_1184: Back on Home. While something plays Kodi goes to the player with it (GUIWindowHome.cpp), before the page hears of the key.
	With music that isn't wanted, as the way to the player is in the top bar: from the rows it goes to the page's tab, as their onback says. In the Library tab, where that depends on much more, the
	service presses the key again as if held for a second, which Kodi leaves to the page (longpress.py press_back()); only there, as it may be busy.
	A video that goes on behind Home has nothing there: to it, as ever."""
	on = lambda *ids: '[%s]' % ' | '.join('Control.HasFocus(%d)' % id for id in ids)
	page = lambda name: 'String.IsEqual(Window(Home).Property(lumen.page),%s)' % name
	once, music = '!String.IsEqual(Window(Home).Property(lumen.held),back)', 'Player.HasAudio + !Player.HasVideo'
	# the player went, and the page it was opened from isn't there yet: that goes back too, once it is (plugin.video.lumen lumen/records.py again())
	away = '!String.IsEmpty(Window(Home).Property(lumen.mus.veil))'
	once += ' + String.IsEmpty(Window(Home).Property(lumen.mus.veil))'
	does = lambda action, *when: E('onload', action, condition=' + '.join((once, music) + when))
	bar = on(9001, 9002, 9003, 9004, 9005, 9007, 9010, 9011)
	rows = ['!' + bar, '!$EXP[L_CurtainHolds]']
	tabs = {'search': 9001, 'tv': 9003, 'surprise': 9005, 'music': 9007}
	return key_window(1184, does('SetFocus(9002)', on(9001)), does('SetFocus(9007)', on(9011)), *(does('SetFocus(%d)' % tab, *rows, page(name)) for name, tab in tabs.items()),
	                  does('SetFocus(9002)', *rows, *('!' + page(name) for name in (*tabs, 'library'))), does('SetProperty(lumen.back,1,home)', '!' + bar, page('library')), does('NotifyAll(plugin.video.lumen,home.back)', '!' + bar, page('library')),
	                  E('onload', 'Action(Back)', condition='%s + ![%s]' % (once, music)), E('onload', 'SetProperty(lumen.mus.twice,1,home)', condition=away))


HOME_ROWS = [*range(1101, 1125), *range(1201, 1225), *range(2601, 2625), 2681, 2682, *range(1405, 1408), *range(1411, 1420), 1421, 1440, 1449, *range(1451, 1458), *range(1461, 1468), 1490, 1491, 1501, 1502, *range(1511, 1519)]
NOWHERE = 9016  # a button of Home's off the screen, which does nothing (tools/build_home.py)


def lights_again():
	"""Custom_1187: the card in focus on Home gets its Focus animations again. When Kodi's library changes, as with every song that ends, its Home makes
	all rows' cards anew (GUIWindowHome.cpp, GUI_MSG_REFRESH_THUMBS), but the row still takes the one in focus for the card it lit before: it stays small and dark. The focus goes
	from the row and back in one frame, so nothing else is seen of it. From the service (lumen/relight.py); Home does it itself as it opens."""
	return key_window(1187, *(E('onload', 'SetProperty(lumen.lit,%d,home)' % id, condition='Control.HasFocus(%d)' % id) for id in HOME_ROWS),
	                  E('onload', 'ClearProperty(lumen.unlit,home)'),
	                  *(E('onload', action, condition='[%s]' % ' | '.join('Control.HasFocus(%d)' % id for id in HOME_ROWS)) for action in
	                    ('SetFocus(%d)' % NOWHERE, 'SetFocus($INFO[Window(Home).Property(lumen.lit)])')))


def card_menu_vars():
	card = lambda media: 'String.IsEqual(Window(Home).Property(lumen.card.media),%s)' % media
	show = '$INFO[Window(Home).Property(lumen.show.title)]'
	listed = '!String.IsEmpty(Window(Home).Property(lumen.%s.inlist))'
	loaded = 'String.IsEqual(Window(Home).Property(lumen.card.loaded),Window(Home).Property(lumen.card.key))'
	in_list = loaded + ' + [[%s + %s] | [!%s + %s]]' % (
		card('movie'), listed % 'movie', card('movie'), listed % 'show')
	auto = '%s + !String.IsEmpty(Window(Home).Property(lumen.show.auto))' % loaded
	return [E('variable', E('value', '$INFO[Window(Home).Property(lumen.movie.title)]', condition=card('movie')),
	          E('value', show + '$INFO[Window(Home).Property(lumen.ep.code),  [COLOR lumen_text_dim],[/COLOR]]', condition=card('episode')),
	          E('value', show), name='L_CardMenuTitle'),
	        E('variable', E('value', '$INFO[Window(Home).Property(lumen.movie.id)]', condition=card('movie')),
	          E('value', '$INFO[Window(Home).Property(lumen.show.id)]'), name='L_CardTmdb'),
	        E('variable', E('value', '$LOCALIZE[31886]: $INFO[Window(Home).Property(lumen.movie.title)]', condition=card('movie')),
	          E('value', '$LOCALIZE[31886]: ' + show), name='L_CardSimilarTitle'),
	        *[E('variable', E('value', there, condition=when), E('value', out), name=name) for name, when, there, out in (
	            ('L_CardListLabel', in_list, '$LOCALIZE[31884]', '$LOCALIZE[31883]'), ('L_CardListIcon', in_list, 'lumen/circle/list_in.png', 'lumen/circle/list_add.png'),
	            ('L_CardAutoLabel', auto, '$LOCALIZE[31251]', '$LOCALIZE[31250]'))]]


def settings_list_vars():
	return [E('variable', E('value', '$LOCALIZE[5]', condition='String.IsEqual(Window(Home).Property(lumen.menu),osd)'),
	          E('value', '$LOCALIZE[36501]', condition='String.IsEqual(Window(Home).Property(lumen.menu),3d)'),
	          E('value', '$LOCALIZE[15016]', condition='String.IsEqual(Window(Home).Property(lumen.menu),games)'),
	          name='L_MenuHeading')]


if __name__ == '__main__':
	for name, build, about in (
			('Settings.xml', settings_hub, 'the settings hub'),
			('SettingsCategory.xml', settings_category, "Kodi's settings sections"),
			('DialogSettings.xml', dialog_settings, 'the settings dialogs'),
			('DialogAddonSettings.xml', dialog_addon_settings, "an add-on's settings"),
			('SettingsProfile.xml', settings_profile, 'profiles'),
			('LoginScreen.xml', login_screen, 'the login screen'),
			('FileManager.xml', file_manager, 'the file manager'),
			('SettingsSystemInfo.xml', settings_system_info, 'system information'),
			('SettingsScreenCalibration.xml', screen_calibration, 'screen calibration'),
			('EventLog.xml', event_log, 'the event log'),
			('AddonBrowser.xml', addon_browser, 'the add-on browser'),
			('DialogAddonInfo.xml', dialog_addon_info, "an add-on's information"),
			('Custom_1101_SettingsList.xml', settings_list, "the player's settings menu"),
			('Custom_1103_LumenMenu.xml', gear_menu, 'the gear menu'),
			('Custom_1156_LumenCardMenu.xml', card_menu, "a card's menu"),
			('Custom_1167_LumenDusk.xml', dusk_window, 'the dark that dialogs leave behind'),  # after the menus: it does what they ask for
			('Custom_1168_LumenOpens.xml', opens_window, 'the dark that what Kodi plays by itself comes out of'),
			('Custom_1169_LumenLeaves.xml', leaves_window, 'the dark that it goes back into'),
			('Custom_1158_LumenMenuKey.xml', lambda: card_key(1158, '1', 'ContextMenu'), 'the menu key on a card'),
			('Custom_1159_LumenInfoKey.xml', lambda: card_key(1159, 'info', 'Info'), 'the Info key on a card'),
			('Custom_1160_LumenHeldOK.xml', lambda: card_key(1160, '1', 'ContextMenu', held_before()), 'a long OK press on a card'),
			('Custom_1161_LumenBack.xml', lambda: once_key(1161, 'back', 'Back'), "Back, on the box: once, however long it is held"),
			('Custom_1184_LumenHomeBack.xml', home_back, 'Back on Home, which music that plays has no part in'),
			('Custom_1187_LumenLitAgain.xml', lights_again, "the card in focus is lit again after Kodi's library changed"),
			('Custom_1173_LumenOKCard.xml', card_down, 'OK goes down on a card, on the box'),
			('Custom_1176_LumenOKAsked.xml', card_asked, 'the card is up again: what was the press'),
			('Custom_1177_LumenOKWaits.xml', card_waits, 'until OK is let go or long'),
			('Custom_1178_LumenOKDoes.xml', card_does, "the card's click, or its long press"),
			*(('Custom_%d_LumenHold%s.xml' % (id, name), lambda id=id, ms=ms, lite=lite: holds(id, ms, lite, *(['ClearProperty(lumen.dip,home)'] if id == 1174 else [])), '%s: a click waits for it to close (Includes_Lumen.xml L_Press)' % what) for id, name, ms, lite, what in (
				(1174, 'Card', 225, 200, 'while a card dips and comes up'), (1175, 'Button', 235, 160, 'while a button dips and comes up'))),
			('Custom_1162_LumenOK.xml', lambda: once_key(1162, 'ok', 'Select'), "OK, on the box: once, however long it is held"),
			('Custom_1163_LumenHeldStop.xml', lambda: key_window(1163, E('onload', 'ActivateWindow(1164)', condition='![%s]' % held_before('lumen_to_video'))),
			 'a long Back press on the video'),
			('Custom_1164_LumenStop.xml', stop_window, 'stopping the video')):
		write(name, build(), about)
	# after the pages: their lights are in it (LIGHTS)
	write('Includes_LumenPages.xml', E('includes', *category_vars(), *tab_includes(), *turn_includes(), *folder_includes(), *come_includes(), *hub_vars(), *hub_includes(), *settings_list_vars(), *gear_menu_vars(), *addons_at_vars(), *addon_vars(), addons_part(), *profile_vars(), who_covers(), who_is_here(), *file_manager_vars(), *system_info_vars(), *event_vars(), *card_menu_vars()), 'variables and the tabs of the settings pages')
	print('ok')
