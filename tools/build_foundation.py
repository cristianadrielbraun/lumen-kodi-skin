"""Generates the skin's foundation files (rewrite phase 7): Defaults.xml (what a control looks like when its window
does not say), Font.xml (Lumen's fonts, in two font sets) and Timers.xml (closing the player controls after a few
idle seconds, and a card's long OK press). Run: python3 tools/build_foundation.py

Written from Kodi's interface: the control types and their tags (xbmc/guilib/GUIControlFactory.cpp), font sets
(GUIFontManager.cpp: a font set is picked in Settings > Interface > Skin > Fonts; font13 is the name Kodi falls back
to for a font a window names but the set does not have), and skin timers (xbmc/guilib/guiinfo/SkinTimer*.cpp, Kodi 20
and later: a timer starts when its start condition becomes true, restarts while its reset condition holds and runs
its onstop actions when its stop condition becomes true; Skin.TimerElapsedSecs reads it).
"""
import os
import re
import xml.etree.ElementTree as ET

from build_dialogs import E, OUT, Comment, write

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
		out += [tex('texture%s' % kind, name, 'FF7C7C84'), tex('texture%sfocus' % kind, name, 'lumen_focus_text'),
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
	('L_SrcBig', 'Bold', 250), ('L_SrcPick', 'Bold', 82),  # the quality of a source: One at a time's, a pick's (build_sources.py)
	('L_Initial', 'Bold', 100), ('L_InitialLarge', 'Bold', 144),  # a profile without a picture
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
	         *focus_timers(), *turn_timer(), *like_timers(), *peek_timer(), *searched_timer(), *from_music_timers(), *picks_timer(), *let_go_timers(), *warm_timer(), *curtain_timer(), *stopping_timer(), *splash_timer(), *who_timer(), *home_timer(), *film_timer(), *opens_timer(), *leaves_timer(), *press_timer(), *works_timer(), *playing_timer())


def focus_timers():
	"""The cursor on a card of a list that is still loading when its page opens: as soon as the list holds the page's own cards
	(it keeps the last title's until it has loaded). Kodi looks at its timers' conditions only twice a second, so lumen_cursor
	does the same when it is told to: by the service, as soon as Kodi has read a list that a card waits for (plugin.video.lumen
	lumen/nav.py settle). The other two are for when there is no service. A timer's actions run a turn after its conditions were
	looked at, so a move can come twice, the second time with nothing left to move to: that must do nothing (SetFocus(0))."""
	home = 'Window(Home).Property(lumen.%s)'
	first = lambda row, prop, value: 'String.IsEqual(Container(%d).ListItemAbsolute(0).Property(%s),%s)' % (row, prop, home % value)
	has = lambda row, prop: 'Integer.IsGreater(Container(%d).NumItems,%s)' % (row, home % prop)
	# Back to a page (lumen/nav.py): window, row, whose cards it must hold
	rows = [(1154, 1181, first(1181, 'tmdb_id', 'movie.id'))]
	rows += [(1154, row, first(row, 'owner', 'movie.id')) for row in (1191, 1193, 1195)]
	rows += [(1155, 1192, ' + '.join(first(1192, a, b) for a, b in (('tmdb_id', 'show.id'), ('season', 'ep.season'), ('episode', 'ep.number')))),
	         (1157, 1171, first(1171, 'owner', 'person.id')), (1153, 1170, first(1170, 'owner', 'list.query'))]
	at = ' | '.join('[String.IsEqual(%s,%d) + Window.IsActive(%d) + %s + %s]' % (home % 'nav.focus', row, window, mine, has(row, 'nav.pos'))
	                for window, row, mine in rows)
	waits = [  # name, what for, the property that says so, when the list is there, the move
		('lumen_focus_episode', 'Puts the cursor on the episode the show page was opened for', 'show.focus_index',
		 'Window.IsActive(1150) + !Window.IsActive(1155) + %s + %s + %s' % (
		 	first(1152, 'tmdb_id', 'show.id'), first(1152, 'season', 'show.season'), has(1152, 'show.focus_index')),
		 'SetFocus(0$INFO[%s,1152$COMMA,$COMMAabsolute])' % (home % 'show.focus_index')),
		('lumen_nav_focus', 'Puts the cursor on the card it was on when its page was left', 'nav.focus', '[%s]' % at,
		 'SetFocus(0$INFO[%s],$INFO[%s],absolute)' % (home % 'nav.focus', home % 'nav.pos'))]
	ready = lambda prop, there: '!String.IsEmpty(%s) + %s' % (home % prop, there)
	done = lambda prop: 'ClearProperty(lumen.%s,home)' % prop
	# a list that is as it was has its row there too: from its end back to the card that was the first on the screen, and on to the one with the focus (lumen/nav.py _unlike)
	moves = lambda prop, focus: [*(['SetFocus(0$INFO[%s],$INFO[%s],absolute)' % (home % 'nav.first', home % ('nav.' + to)) for to in ('end', 'from')] if prop == 'nav.focus' else []), focus, done(prop), *([done('nav.first')] if prop == 'nav.focus' else [])]
	timer = lambda name, says, prop, there, focus: E(
		'timer', E('name', name), E('description', says), E('start', ready(prop, there), reset='true'),
		E('stop', 'String.IsEmpty(%s)' % (home % prop)), *[E('onstart', action) for action in moves(prop, focus)])
	return [Comment("An episode of Continue Watching opens its show's page, on that episode (Includes_Lumen.xml L_RowClick). Not while "
	                "the episode's own page is open over it: once that closes"), timer(*waits[0]),
	        Comment('Back to a page of the page history: on the card that was clicked (plugin.video.lumen lumen/nav.py)'), timer(*waits[1]),
	        Comment("Both, at once: started by Lumen's service when the list is there (lumen/nav.py settle)"),
	        E('timer', E('name', 'lumen_cursor'), E('description', 'Puts the cursor on the card that waits for it, if its list is there'),
	          *(E('onstart', action, condition=ready(prop, there)) for _, _, prop, there, focus in waits for action in moves(prop, focus)))]


MOVIE_FIELDS = next(re.findall(r"'(\w+)'", m.group(1)) for m in re.finditer(r"'movie': \((.*?)\)", open(os.path.join(OUT, '../../plugin.video.lumen/resources/lib/lumen/nav.py')).read(), re.S))
CARD = re.findall(r"'(\w+)'", re.search(r'^CARD = (.*)$', open(os.path.join(OUT, '../../plugin.video.lumen/resources/lib/lumen/nav.py')).read(), re.M).group(1))  # what a card of a full list shows
WAS = 'title', 'logo', 'translated', 'plot', 'tagline', 'director', 'writer', 'fanart'  # what the way back draws of the page left (tools/build_info_moves.py was())


def turn_timer():
	"""Back from a film to the film whose rows it was opened from: the same page, Custom_1154. The service puts what the page had in lumen.next.*
	(plugin.video.lumen lumen/nav.py), and this takes it over and opens the page again (Custom_1149), all of it between two pictures."""
	home = 'Window(Home).Property(lumen.%s)'
	take = lambda to, of: E('onstart', 'SetProperty(lumen.%s,$ESCINFO[%s],home)' % (to, home % of))
	return [Comment("Back from a film to the film whose rows it was opened from: the page takes its texts and opens again, between two pictures (Custom_1149, lumen/nav.py)"),
	        E('timer', E('name', 'lumen_turn'), E('description', "The film's page becomes the one of the film before"),
	          E('onstart', 'SetProperty(lumen.was.facts,$ESCVAR[L_TripFacts],home)'), *[take('was.' + f, 'movie.' + f) for f in WAS],
	          *[take('movie.' + f, 'next.' + f) for f in MOVIE_FIELDS], *[take('nav.' + f, 'next.at.' + f) for f in ('pos', 'focus')],
	          E('onstart', 'ReplaceWindow(1149)'), E('onstart', 'ReplaceWindow(1154)'))]


def like_timers():
	"""More like this of a card of a full list, and Back from it: the same page with another list, Custom_1153, closes and opens again, as in turn_timer(). What the page needs of the list it leaves, it
	keeps as it closes (build_info_moves.py list_leaves), so the other's title and call wait in lumen.next.* until then: the card's menu puts them there (build_pages.py), or the service (lumen/nav.py _unlike)."""
	home = 'Window(Home).Property(lumen.%s)'
	take = lambda to, of: E('onstart', 'SetProperty(lumen.%s,$ESCINFO[%s],home)' % (to, home % of))
	timer = lambda name, says, way, *takes: E('timer', E('name', name), E('description', says), E('onstart', 'SetProperty(lumen.next.way,%s,home)' % way), E('onstart', 'ReplaceWindow(1149)'),
		*[take(to, of) for to, of in takes], E('onstart', 'ReplaceWindow(1153)'), E('onstart', 'ClearProperty(lumen.next.way,home)'))
	both = [('list.' + f, 'next.list.' + f) for f in ('title', 'query')]
	return [Comment('More like this of a card of a full list, and back: the same page with another list (Custom_1149, lumen/nav.py)'), timer('lumen_like', 'The full list becomes the one of titles like one of its own', 'like', *both),
	        timer('lumen_unlike', 'The full list becomes the one before', 'unlike', *both, *[('list.ref.' + f, 'next.list.ref.' + f) for f in CARD], *[('nav.' + f, 'next.at.' + f) for f in ('end', 'from', 'first', 'pos', 'focus')])]


def peek_timer():
	"""A page under a dialog that fills the screen is off (Includes_Lumen.xml L_Covered) and loads no lists. The add-on changed
	something on it (plugin.video.lumen lumen/nav.py peek): it works for 2 seconds."""
	changed = 'Window(Home).Property(lumen.peek)'
	return [Comment('A page under a dialog that fills the screen works for 2 seconds, unseen, after something on it changed (Includes_Lumen.xml L_Covered)'),
	        E('timer', E('name', 'lumen_peek'), E('description', 'Lets a covered page load what changed on it'),
	          E('start', '!String.IsEmpty(%s)' % changed, reset='true'),
	          E('stop', 'Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_peek),2)'),
	          E('onstart', 'ClearProperty(lumen.peek,home)'))]


def searched_timer():
	"""Home's search page is left with what it found, as it goes away in sight (build_home.py tab_moves). A second later the search is over."""
	asked, there = ('Window(Home).Property(lumen.%s)' % what for what in ('query', 'page'))
	there = 'String.IsEqual(%s,search)' % there
	return [Comment("The search page's results go once it has left the screen"),
	        E('timer', E('name', 'lumen_searched'), E('description', 'Forgets the last search a second after its page was left'),
	          E('start', '!String.IsEmpty(%s) + !%s' % (asked, there), reset='true'),
	          E('stop', 'Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_searched),1) | %s' % there),
	          *[E('onstop', 'ClearProperty(lumen.%s,home)' % what, condition='!' + there) for what in ('query', 'query_raw', 'found.movie', 'found.tv', *('find.' + row for row in ('artists', 'albums', 'songs', 'sets')))])]


def from_music_timers():
	"""The search field is at the other end of the top bar from the Music tab, and each tab on the way opens its page. So it is the page where you were for a while that
	counts (plugin.video.lumen lumen/findmusic.py): Music, two seconds; another one after it, eight."""
	page = 'String.IsEqual(Window(Home).Property(lumen.page),%s)'
	other = '[%s] + !Control.HasFocus(9001)' % ' | '.join(page % p for p in ('movies', 'tv', 'library', 'surprise'))
	past = lambda name, secs: 'Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(%s),%d)' % (name, secs)
	return [Comment('Which page a search begins from: Music, or another'),
	        E('timer', E('name', 'lumen_in_music'), E('description', 'The Music tab is the page you were on last'), E('start', '!String.IsEqual(Window(Home).Property(lumen.find.from),music) + ' + page % 'music', reset='true'), E('stop', '!%s | %s' % (page % 'music', past('lumen_in_music', 2))),
	          E('onstop', 'SetProperty(lumen.find.from,music,home)', condition=past('lumen_in_music', 2))),
	        E('timer', E('name', 'lumen_off_music'), E('description', 'Another page is'), E('start', '!String.IsEmpty(Window(Home).Property(lumen.find.from)) + ' + other, reset='true'), E('stop', '![%s] | %s' % (other, past('lumen_off_music', 8))),
	          E('onstop', 'ClearProperty(lumen.find.from,home)', condition=past('lumen_off_music', 8)))]


def picks_timer():
	"""Home's Surprise page: once the picks of the tab it opened on are there, those of its other tab load too, so that from tab to tab one goes as the other comes."""
	roll = 'Window(Home).Property(lumen.rnd.%s)'
	ready = {media: 'String.IsEqual(Window(Home).Property(lumen.page),surprise) + String.IsEmpty(%s) + Integer.IsGreater(Container(%d).NumItems,0) + Control.IsVisible(%d)' % (
		roll % media, other, built) for media, other, built in (('tv', 1710, 1714), ('movie', 1715, 1718))}  # tools/build_home.py SURPRISE, BUILT
	return [Comment("The picks of Surprise's other tab"),
	        E('timer', E('name', 'lumen_picks'), E('description', "Loads the picks of Surprise's other tab once the first ones are there"),
	          E('start', ' | '.join('[%s]' % r for r in ready.values()), reset='true'), E('stop', '![%s]' % ' | '.join('[%s]' % r for r in ready.values())),
	          *[E('onstart', 'SetProperty(lumen.rnd.%s,$INFO[System.Time(hh:mm:ss)],home)' % media, condition=r) for media, r in ready.items()])]


def let_go_timers():
	"""Where OK or Back works as it goes down (plugin.video.lumen lumen/longpress.py), it may still be held once its dialog has gone or
	its page has opened, and what is then in front would take it for a long press of its own. So for a second it is none: on a card
	after a dialog has gone or the full-list page has come (lumen_let_go: Custom_1160), and on the video that Back on Home returns to
	(lumen_to_video: Custom_1163; not after the player's controls, which Back often closes just before it stops the video)."""
	return [Comment('A key still held after what it was pressed on has gone is no long press on what comes to the front (Custom_1160, Custom_1163)'),
	        *[E('timer', E('name', name), E('description', about), E('start', 'false', reset='true'),
	            E('stop', 'Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(%s),1)' % name))
	          for name, about in (('lumen_let_go', 'Counts the first second after a dialog has gone'),
	                              ('lumen_to_video', 'Counts the first second after Home has gone while something plays'))]]


def playing_timer():
	"""The screen of the music that plays (build_now_playing.py): nobody pressed a key for a while, and its buttons go. The focus goes to one that is only woken up."""
	np = 'String.IsEmpty(Window(Home).Property(lumen.np.%s))'
	return [Comment("Left alone, the screen of the music that plays (MusicVisualisation) has only the music's own things"),
	        E('timer', E('name', 'lumen_np_rest'), E('description', 'Takes the buttons of the music player away after 10 seconds'),
	          E('start', 'Window.IsActive(visualisation) + !Window.IsActive(musicosd) + !System.HasActiveModalDialog + System.IdleTime(10) + %s' % ' + '.join(np % n for n in ('rest', 'panel', 'held')), reset='true'),
	          E('stop', '![%s] | !Window.IsActive(visualisation) | !System.IdleTime(9)' % np % 'rest'), E('onstart', 'SetFocus(3151)'))]


def film_timer():
	"""The first second of a film's page (Custom_1154): its rows are below the screen, and Kodi would draw all their posters in every picture of the page's opening,
	and load them on the way (Includes_Lumen.xml L_MvBelow)."""
	return [Comment("A film's page has just opened: what is below the screen waits (Includes_Lumen.xml L_MvBelow)"),
	        E('timer', E('name', 'lumen_film'), E('description', "Counts the first second of a film's page"), E('start', 'false', reset='true'),
	          E('stop', 'Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_film),1)'))]


def home_timer():
	"""Runs from Home's first opening on, until the skin is loaded again (build_pages.py builds_home): Kodi forgets the timers with its pages."""
	return [Comment('Home has been built since the skin was loaded'),
	        E('timer', E('name', 'lumen_home'), E('description', 'Runs once Home has been built'), E('start', 'false'), E('stop', 'false'))]


def stopping_timer():
	"""Custom_1164 leaves the video paused behind the page. Stopping it holds up the screen and the keys, so it waits until the page is there (the curtain is
	gone) and no key has come for three seconds: who comes back looks for a second, and then goes on. After HDR it is one second, as the TV leaves that mode
	with the stop and shows nothing for a moment. A new title asked for meanwhile doesn't wait, its curtain hides the stop; nor does it get stopped: it is
	neither paused nor the same file."""
	of = 'Window(Home).Property(lumen.stopping)'
	curtain = 'Window(Home).Property(lumen.curtain)'
	return [Comment('A video that was left is stopped once the page is there (Custom_1164)'),
	        E('timer', E('name', 'lumen_stopping'), E('description', 'Stops the video behind the page'),
	          E('start', '!String.IsEmpty(%s) + [String.IsEmpty(%s) + [System.IdleTime(3) | !String.IsEmpty(VideoPlayer.HdrType) + System.IdleTime(1)] | !String.IsEmpty(%s) + !String.IsEqual(%s,back)]' % (of, curtain, curtain, curtain), reset='true'),
	          E('stop', 'String.IsEmpty(%s)' % of),
	          E('onstart', 'PlayerControl(Stop)', condition='!Window.IsActive(fullscreenvideo) + Player.HasVideo + [Player.Paused | String.IsEqual(Player.FilenameAndPath,%s)]' % of),
	          E('onstart', 'ClearProperty(lumen.stopping,home)'))]


def splash_timer():
	"""The start picture over Home (build_home.py start_picture) goes after three seconds, whether or not there are cards: without the internet, or lists, there may be none."""
	of = 'Window(Home).Property(lumen.splash)'
	return [Comment("The start picture doesn't wait for Home's cards for ever"),
	        E('timer', E('name', 'lumen_start'), E('description', 'Goes on from the startup window should it ever stay (Startup.xml)'),
	          E('start', 'Window.IsActive(startup)', reset='true'), E('stop', '!Window.IsActive(startup) | Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_start),6)'),
	          E('onstop', 'ReplaceWindow($INFO[System.StartupWindow])', condition='Window.IsActive(startup)')),
	        E('timer', E('name', 'lumen_splash'), E('description', 'Counts the seconds the start picture has been over Home'),
	          E('start', '!String.IsEmpty(%s) + !Window.IsActive(startup)' % of, reset='true'),
	          E('stop', 'String.IsEmpty(%s) | Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_splash),3)' % of),
	          E('onstop', 'ClearProperty(lumen.splash,home)'))]


def who_timer():
	"""The same for who was chosen at the login (build_pages.py who_is_here), once Home is there."""
	of = 'Window(Home).Property(lumen.who)'
	return [E('timer', E('name', 'lumen_who'), E('description', 'Counts the seconds the face from the login has been over Home'),
	          E('start', '!String.IsEmpty(%s) + Window.IsActive(home)' % of, reset='true'),
	          E('stop', 'String.IsEmpty(%s) | Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_who),3)' % of),
	          E('onstop', 'ClearProperty(lumen.who,home)'))]


def opens_timer():
	"""How long the page has been dark for a video that is there but not on the screen (build_pages.py opens_window)."""
	waits = 'Window.IsVisible(1168) + Player.HasVideo'
	return [E('timer', E('name', 'lumen_opens'), E('description', 'Counts the seconds a page waits in the dark for a video'),
	          E('start', waits, reset='true'), E('stop', '![%s]' % waits))]


def press_timer():
	"""A card that was pressed and is still there, as OK opened a menu or nothing: it comes up again (Includes_Lumen.xml L_Press)."""
	of = 'Window(Home).Property(lumen.press)'
	return [E('timer', E('name', 'lumen_press'), E('description', 'Counts the second a card stays pressed'),
	          E('start', '!String.IsEmpty(%s)' % of, reset='true'), E('stop', 'String.IsEmpty(%s) | Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_press),1)' % of),
	          E('onstop', 'ClearProperty(lumen.press,home)'))]


def works_timer():
	"""A script that a button waits for, and that never said it is done (Includes_Lumen.xml L_Works)."""
	of = 'Window(Home).Property(lumen.working)'
	return [E('timer', E('name', 'lumen_works'), E('description', 'Counts the seconds a button has been waiting for what it does'),
	          E('start', '!String.IsEmpty(%s)' % of, reset='true'), E('stop', 'String.IsEmpty(%s) | Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_works),15)' % of),
	          E('onstop', 'ClearProperty(lumen.working,home)'))]


def leaves_timer():
	"""A video that went dark to be stopped or left, and is still there: that didn't happen (build_pages.py leaves_window)."""
	of = 'Window(Home).Property(lumen.over.stop)'
	return [E('timer', E('name', 'lumen_leaves'), E('description', 'Counts the seconds a video has been dark, to be left'),
	          E('start', '!String.IsEmpty(%s)' % of, reset='true'), E('stop', 'String.IsEmpty(%s) | Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_leaves),3)' % of),
	          E('onstop', 'ClearProperty(lumen.over.stop,home)'))]


def curtain_timer():
	"""The curtain between a page and the video (Includes_LumenCurtain.xml) is taken away by who raised it. Should that ever not happen: after ten seconds
	in which nothing else was open, neither Kodi's busy sign, which is there while it opens something, nor a search or a list."""
	up, alone = '!String.IsEmpty(Window(Home).Property(lumen.curtain))', '!System.HasActiveModalDialog'
	late = 'Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_curtain),10)'
	back = next(e.text for e in ET.parse(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'skin.lumen', 'xml', 'Includes_LumenCurtain.xml')).iter('expression') if e.get('name') == 'L_ComesBack')  # timers can't use expressions
	off = 'String.IsEqual(Window(Home).Property(lumen.curtain.over),cancel)'
	return [Comment('The picture between a page and the video goes if nothing comes of it (Includes_LumenCurtain.xml)'),
	        E('timer', E('name', 'lumen_curtain'), E('description', 'Counts the seconds the curtain has been up with nothing over it'),
	          E('start', '%s + %s' % (up, alone), reset='true'), E('reset', alone[1:]), E('stop', '%s | %s' % (late, up[1:])),
	          E('onstop', 'SetProperty(lumen.curtain.over,1,home)', condition=late), E('onstop', 'ClearProperty(lumen.curtain,home)', condition=late)),
	        Comment("The way back to an episode's page (Custom_1166) waits for the episodes of the page under it, but not for long"),
	        E('timer', E('name', 'lumen_return'), E('description', "Counts the seconds the page under an episode's page has been loading"),
	          E('start', back, reset='true'), E('stop', 'Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_return),2) | ![%s]' % back),
	          E('onstop', 'ClearProperty(lumen.curtain.from,home)', condition='Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_return),2)')),
	        Comment('Back before a play has begun stops that one (plugin.video.lumen lumen/curtain.py cancelled), not one that comes later'),
	        E('timer', E('name', 'lumen_cancelled'), E('description', 'Counts the seconds since Back was pressed on the curtain'),
	          E('start', off, reset='true'), E('stop', 'Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(lumen_cancelled),6) | !' + off),
	          E('onstop', 'SetProperty(lumen.curtain.over,1,home)', condition=off))]


def warm_timer():
	"""The focus rests on a card: the service fetches what its page needs (plugin.video.lumen lumen/warm.py), so that it opens
	complete. Lumen's cards alone have these properties; one of a person also has those of the title it belongs to."""
	card = lambda *names: ''.join('&%s=$INFO[ListItem.Property(%s)]' % (n, {'media': 'dbtype', 'logo': 'clearlogo'}.get(n, n)) for n in names)
	tell = lambda what: 'NotifyAll(plugin.video.lumen,do.action=warm%s)' % what
	person, show = 'ListItem.Property(person)', 'Window.IsActive(1150)'
	title = '&page=%s' + card('media', 'tmdb_id', 'season', 'episode', 'fanart', 'logo')
	return [Comment('What the page behind a card needs is fetched once the focus has rested on it for a second (plugin.video.lumen lumen/warm.py)'),
	        E('timer', E('name', 'lumen_warm'), E('description', 'Tells the service which card the focus rests on'),
	          E('start', 'System.IdleTime(1) + [ListItem.Property(dbtype) | %s] + !String.IsEmpty(Window(Home).Property(lumen.do)) + !Player.HasVideo' % person,
	            reset='true'),
	          E('stop', '!System.IdleTime(1)'),
	          E('onstart', tell(card('person')), condition=person),
	          E('onstart', tell(title % '1150'), condition='!%s + %s' % (person, show)),
	          E('onstart', tell(title % '' + card('continue')), condition='!%s + !%s' % (person, show)))]


if __name__ == '__main__':
	write('Defaults.xml', defaults(), "what each kind of control looks like when its window does not say")
	write('Font.xml', fonts(), "Lumen's fonts")
	write('Timers.xml', timers(), 'skin timers')
	print('ok')
