#!/usr/bin/env python3
"""Generates the windows that stand in the place of Kodi's and POV's own about a title: whatever asks for one gets Lumen's page of it.
Run: python3 tools/build_about.py, then build_all_lights.py.

  DialogVideoInfo.xml        Kodi's information window. Everything that shows information about a video ends in it: the Info key, Information in a menu,
                             an add-on's Dialog().info(). It is empty: it notes what it was opened for (Home properties lumen.about.*) and closes, and the
                             add-on opens the page (plugin.video.lumen lumen/about.py)
  extras.xml, people.xml     POV's own pages of a title and of a person, as empty. Kodi takes the skin's file for an add-on's window of the same name
  Custom_1171_LumenAbout.xml the plain page, for what isn't a film or a show at TMDb: a home video, a music video, one of YouTube's
  episodes.xml ...           POV's other windows, in Lumen's look. POV fills them by their ids and properties (tikiskins.*)
  script-lumen-pictures.xml  a title's pictures at TMDb, to choose one (lumen/artwork.py)
"""
from build_dialogs import (E, Comment, SCREEN_H, SCREEN_W, WIDE_W, WIDE_X, LITE, anim, backlight, box, buttons_row, column, column_opening, column_title, control, dialog, effect,
                           heading, image, label, pill, pill_button, text_column, use, use_if, veil, vis, write)
from build_media import CARD_BACK, WALL_Y, card_name, card_picture, page_head, scroll_bar, wall
from build_pages import PILLS_Y, STILL, background, long_name

ABOUT = 'Window(Home).Property(lumen.about.%s)'
FACTS = {  # keep in sync with lumen/about.py
	'type': 'ListItem.DBType', 'dbid': 'ListItem.DBID', 'tmdb': 'ListItem.UniqueID(tmdb)', 'show_tmdb': 'ListItem.UniqueID(tvshow.tmdb)', 'imdb': 'ListItem.UniqueID(imdb)', 'tvdb': 'ListItem.UniqueID(tvdb)',
	'card': 'ListItem.Property(tmdb_id)', 'title': 'ListItem.Title', 'label': 'ListItem.Label', 'show': 'ListItem.TVShowTitle', 'year': 'ListItem.Year', 'season': 'ListItem.Season', 'episode': 'ListItem.Episode',
	'plot': 'ListItem.Plot', 'fanart': 'ListItem.Art(fanart)', 'percent': 'ListItem.PercentPlayed', 'path': 'ListItem.FileNameAndPath', 'folder': 'ListItem.FolderPath', 'dir': None}
SHOWN = {'logo': 'ListItem.Art(clearlogo)', 'picture': 'ListItem.Art(thumb)', 'genre': 'ListItem.Genre'}  # for the plain page only
DONE = 'ClearProperty(lumen.about.state,home)'


def run(params):
	return '$VAR[L_Run]%s)' % params


def noted(tag='onload', **over):
	"""The facts about the focused item, or for POV's windows those they have: over: {name: an info, or None}."""
	facts = over or dict(FACTS, **SHOWN)
	out = [E(tag, 'SetProperty(lumen.about.%s,$ESCINFO[%s],home)' % (name, info)) for name, info in facts.items() if info]
	out += [E(tag, 'ClearProperty(lumen.about.%s,home)' % name) for name in (*FACTS, *SHOWN, 'facts') if not facts.get(name) and not (name == 'facts' and not over)]
	if not over:
		out += [E(tag, 'SetProperty(lumen.about.dir,1,home)', condition='ListItem.IsFolder'), E(tag, 'SetProperty(lumen.about.facts,$ESCVAR[L_InfoFacts],home)')]
	return out


# --- The empty ones ------------------------------------------------------------------------------------------------

def dialog_video_info():
	"""DialogVideoInfo.xml (WINDOW_DIALOG_VIDEO_INFO; GUIDialogVideoInfo.cpp). ListItem is what it was opened for as its onload runs. None of the ids Kodi
	fills is here: it does without."""
	return E('window', *noted(), E('onload', 'Dialog.Close(movieinformation,true)'), E('onload', run('action=about')), E('controls', control('group')), type='dialog')


def pov_window(of, *kinds, **over):
	"""One of POV's: closed by its own code, as it is that which runs it, so by the key it waits for."""
	return E('window', *noted(**over), *kinds, E('onload', 'Action(Back)'), E('onload', run('action=about&of=' + of)), E('controls', control('group')))


def pov_extras():
	"""extras.xml: POV's page of a film or a show (windows/extras.py)."""
	of = 'Window.Property(tikiskins.extras.%s)'
	is_film = 'String.StartsWith(%s,movie)' % of % 'media_type'
	return pov_window('pov', E('onload', 'SetProperty(lumen.about.type,movie,home)', condition=is_film), E('onload', 'SetProperty(lumen.about.type,tvshow,home)', condition='!' + is_film),
	                  title=of % 'title', year=of % 'year', plot=of % 'plot', fanart=of % 'fanart', logo=of % 'clearlogo')


def pov_people():
	"""people.xml: POV's page of a person (windows/people.py)."""
	return pov_window('person', tmdb='Window.Property(tikiskins.person.id)', title='Window.Property(tikiskins.person.name)')


# --- The plain page ------------------------------------------------------------------------------------------------

def plain_page():
	"""Custom_1171: what lumen.about.* say of a video, and Play. While it isn't known yet what it is (lumen.about.state: looking), Lumen's sign instead: Back
	closes either. Laid out as a film's page. The buttons are there from the start, unseen, as they are to have the focus by then."""
	of = lambda name: '$INFO[%s]' % ABOUT % name
	has = lambda name: '!String.IsEmpty(%s)' % ABOUT % name
	looking, plain = ('String.IsEqual(%s,%s)' % (ABOUT % 'state', name) for name in ('looking', 'plain'))
	# over Kodi's list of videos, at once: its picture comes out of the list's (build_info_moves.py about_moves(), whose properties these are), and the rest from below
	opens = {'WindowOpen': '!%s + ![!String.IsEmpty(Window(Home).Property(lumen.trip.ep)) + String.IsEqual(Window(Home).Property(lumen.trip.way),files)]' % LITE, 'Visible': '!' + LITE}
	out_of = lambda name: use_if('!' + LITE, name)
	at_first = lambda time, delay=0: [E('animation', kind, effect='fade', start='0', end='100', time=str(time), delay=str(delay), condition=when, reversible='false') for kind, when in opens.items()]
	appears = lambda delay, by: [anim(kind, effect('fade', '0', '100', '200', delay=str(delay)), effect('slide', '0,%d' % by, '0,0', '280', delay=str(delay), tween='cubic', easing='out'), condition=when, reversible='false')
	                             for kind, when in opens.items()]
	hidden = E('animation', 'Conditional', effect='fade', start='100', end='0', time='0', condition='!' + plain)
	plays = lambda how: [E('onclick', does, condition=plain) for does in ('Dialog.Close(1171)', 'PlayMedia($ESCINFO[%s],%s)' % (ABOUT % 'path', how))]
	begun = 'Integer.IsGreater(%s,0)' % ABOUT % 'percent'
	head = control('group', vis(plain), *appears(40, 30), out_of('L_AboutWords'),
	               control('image', *box(40, 80, 640, 200), E('texture', of('logo'), background='true'), E('aspectratio', 'keep', align='left', aligny='bottom'), vis(has('logo'))),
	               control('textbox', *box(40, 80, 1000, 200), E('font', 'L_PageTitle'), E('textcolor', 'lumen_text'), E('aligny', 'bottom'), E('label', '$VAR[L_AboutTitle]'), vis('!' + has('logo'))),
	               label(40, 296, 1100, 40, 'L_Meta', 'lumen_text', of('facts')), label(40, 336, 1100, 40, 'L_Meta', 'lumen_text_dim', of('genre')),
	               control('textbox', *box(40, 392, 1000, 370), E('font', 'L_Plot'), E('textcolor', 'lumen_text'), E('label', of('plot')),
	                       E('autoscroll', '!System.IdleTime(60)', delay='10000', time='3000', repeat='10000')))
	buttons = control('group', hidden, *appears(80, 40), out_of('L_AboutWords'),
	                  buttons_row(9000, 40, 800, 1840, [
	                    pill_button(1191, '$LOCALIZE[31848]', '%s + %s' % (begun, has('path')), *plays('resume')),
	                    pill_button(1192, '$VAR[L_AboutPlay]', has('path'), *plays('noresume')),
	                    pill_button(1193, '$LOCALIZE[15067]', '!' + has('path'), E('onclick', 'Dialog.Close(1171)'))], align='left'))
	picture = control('group', vis('%s + !%s + %s' % (plain, has('fanart'), has('picture'))), *at_first(200), out_of('L_AboutPicture'),
	                  control('image', *box(1120, 80, 760, 640), E('texture', of('picture'), background='true'), E('aspectratio', 'keep', align='right', aligny='top')))
	return E('window', E('defaultcontrol', 9000, always='true'), out_of('L_AboutOpens'), E('onload', 'ClearProperty(lumen.trip.ep,home)'), E('onunload', DONE), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         E('controls',
	           control('group', vis(looking), *at_first(200, 400), image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'B3000000'), backlight(SCREEN_W // 2, SCREEN_H // 2, 120)),
	           control('group', vis(plain), *at_first(200), control('group', out_of('L_AboutBase'), E('include', 'L_ShadedPage'), background()), out_of('L_FilesEpArt'), control('group', out_of('L_AboutArt'), use('L_InfoBackdrop', art=of('fanart')))),
	           picture, head, buttons), type='dialog', id='1171')


# --- POV's others --------------------------------------------------------------------------------------------------

POV = 'Window.Property(tikiskins.%s)'
pov = lambda name: '$INFO[%s]' % POV % name
item = lambda name: '$INFO[ListItem.Property(tikiskins.%s)]' % name


def pov_asks():
	"""episodes.xml (windows/episodes.py): the next episode, still watching?, skip the intro. Lumen has its own of each and switches POV's off (lumen/upnext.py), so
	this only comes when they are on all the same. 5000 how long it stays, 11 yes, 10 no or let it end, 12 stop after this one. Laid out as script-lumen-upnext.xml."""
	next_ = 'String.IsEqual(%s,next_ep)' % POV % 'nextep_function'
	small = lambda y, text, colour='99FFFFFF': label(364, y, 396, 32, 'L_Small', colour, text)
	button = lambda id, text, cond=None: control('button', E('include', 'L_OSDPill'), E('label', text), vis(cond), id=id)
	card = control('group', *[E('right', 40), E('top', 40), E('width', 780), E('height', 308)],
	               image(-40, -36, 860, 388, 'lumen/shadow_landscape.png', 'CCFFFFFF', '56'), image(0, 0, 780, 308, 'lumen/card22.png', 'F21C1C21', '22'),
	               control('image', *box(20, 20, 320, 180), E('texture', 'lumen/white.png', diffuse='lumen/mask_landscape.png', colordiffuse='FF2A2A30')),
	               control('image', *box(20, 20, 320, 180), E('aspectratio', 'scale', scalediffuse='false'), E('texture', pov('fanart'), diffuse='lumen/mask_landscape.png', background='true')),
	               control('progress', *box(32, 186, 296, 6), E('texturebg', 'lumen/osd_track.png', border='3', colordiffuse='59FFFFFF'), E('midtexture', 'lumen/osd_track.png', border='3', colordiffuse='FFFFFFFF'), id=5000),
	               small(22, '$VAR[L_PovAsks]', 'B3FFFFFF'),
	               control('textbox', *box(364, 58, 396, 144), E('font', 'L_SrcL1'), E('textcolor', 'FFFFFFFF'), E('label', pov('title'))),
	               control('grouplist', *box(20, 224, 740, 64), E('orientation', 'horizontal'), E('itemgap', 16), E('onup', 'noop'), E('ondown', 'noop'),
	                       button(11, '$VAR[L_PovYes]'), button(10, '$LOCALIZE[106]', '!' + next_), button(12, '$LOCALIZE[222]', next_), id=9000))
	return E('window', E('defaultcontrol', 11, always='true'), E('include', 'L_WinSlideRight'), E('controls', card))


def pov_video():
	"""videoplayer.xml (windows/videoplayer.py): a trailer from its pages. Its 5000 is a bar that nothing moves."""
	return E('window', E('include', 'L_WinFade'), E('controls', image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'FF000000'), backlight(SCREEN_W // 2, SCREEN_H // 2, 120, '!Player.HasVideo'),
	                                                  control('videowindow', *box(0, 0, SCREEN_W, SCREEN_H)), control('progress', *box(0, 0, 1, 1), vis('false'), id=5000)))


def pov_slides():
	"""slideshow.xml (windows/imageviewer.py SlideShow): 5000 the pictures, one at a time."""
	one = lambda: control('image', *box(0, 0, SCREEN_W, SCREEN_H), E('aspectratio', 'keep'), use('L_FadeTime', time='200'), E('texture', item('slideshow.image'), background='true'))
	return E('window', E('defaultcontrol', 5000, always='true'), E('include', 'L_WinFade'),
	         E('controls', image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', 'FF000000'), backlight(SCREEN_W // 2, SCREEN_H // 2, 120, '!Container(5000).Scrolling'),
	           control('list', *box(0, 0, SCREEN_W, SCREEN_H), E('orientation', 'horizontal'), E('scrolltime', 260, tween='cubic', easing='out'), E('preloaditems', 1),
	                   E('itemlayout', one(), width=SCREEN_W, height=SCREEN_H), E('focusedlayout', one(), width=SCREEN_W, height=SCREEN_H), id=5000),
	           control('group', vis('!String.IsEmpty(Container(5000).ListItem.Property(tikiskins.slideshow.title)) + !System.IdleTime(5)'), E('animation', 'VisibleChange', effect='fade', start='0', end='100', time='200', condition='!' + LITE),
	                   image(0, 760, SCREEN_W, 320, 'lumen/grad_bottom.png'), label(40, 1000, SCREEN_W - 400, 44, 'L_Meta', 'lumen_text', '$INFO[Container(5000).ListItem.Property(tikiskins.slideshow.title)]'),
	                   label(SCREEN_W - 340, 1000, 300, 44, 'L_Meta', 'lumen_text_dim', '$INFO[Container(5000).CurrentItem]/$INFO[Container(5000).NumItems]', None, 'right'))))


def grid(id, across, down, w, h, card, ring, shadow, pitch, drop, *more):
	"""A wall of cards as the media windows have, in a window of an add-on's."""
	panel, light = wall(id, across, down, w, h, card, ring, shadow, '%d,%d' % (20 + w // 2, 20 + h // 2), ('panel', 0), pitch, drop)
	panel.children = [k for k in panel.children if getattr(k, 'tag', None) not in ('viewtype', 'onup')] + list(more)
	return [panel, light]


def pov_pictures():
	"""thumbviewer.xml (windows/imageviewer.py ThumbImageViewer): people, and the pictures you downloaded. 2000 the wall; Back goes a page back."""
	W, H = 196, 294
	card = lambda on: [*card_picture(W, H, item('thumb'), 'mask_poster', ''), *card_name(322, W, on, item('name'))]
	return E('window', E('defaultcontrol', 2000, always='true'), E('include', 'L_WinFade'),
	         E('controls', background(), *page_head('POV', '$LOCALIZE[1]'), label(1380, 130, 500, 60, 'L_Meta', 'lumen_text_dim', pov('page_no'), None, 'right', vis('Integer.IsGreater(%s,1)' % POV % 'page_no')),
	           *grid(2000, 8, 2, W, H, card, 'ring_poster.png', 'shadow_poster.png', 232, 366, E('onup', 'noop'), E('ondown', 'noop')),
	           scroll_bar(2000, x=1896, y=WALL_Y + 20, n=9, id=60)))


def pov_text():
	"""textviewer_media.xml (windows/extras.py TextviewerMedia): a long text of its pages. The bar has the focus, and goes through it."""
	return E('window', E('defaultcontrol', 2060, always='true'), column_opening(), E('controls', veil(), *text_column('$LOCALIZE[207]', None, pov('text_media.text'), 600, 2060)))


def pov_menu():
	"""contextmenu.xml: a menu of its lists (ThumbContextMenu, ResultsContextMenu). 2020 the entries."""
	W, top, row = 680, 200, 76
	name = lambda on: label(28, 4, W - 56, row - 8, 'L_MenuFocus' if on else 'L_Menu', 'lumen_focus_text' if on else 'lumen_text', item('context.label'))
	entries = control('list', *box(0, top, W, 9 * row), E('orientation', 'vertical'), E('scrolltime', 200, tween='cubic', easing='out'), E('onup', 2020), E('ondown', 2020),
	                  E('itemlayout', name(False), height=row, width=W), E('focusedlayout', pill(0, 4, W, row - 8, 'lumen_focus', 'Control.HasFocus(2020)'), name(True), height=row, width=W), id=2020)
	return E('window', E('defaultcontrol', 2020, always='true'), column_opening(), E('controls', veil(), column(column_title(64, None, 'POV', W), entries)))


def pov_source():
	"""sources_info.xml (windows/sources.py ResultsInfo): everything about a source. Any key closes it."""
	of = lambda name: pov('results.info.' + name)
	lines = [('$LOCALIZE[31751]', 'provider'), (None, 'source_site'), (None, 'source_type'), ('$LOCALIZE[22031]', 'size_label'), ('$LOCALIZE[31273]', 'extra_info')]
	rows, y = [], 420
	for name, key in lines:
		rows += [label(28, y, 240, 44, 'L_Meta', 'lumen_text_dim', name) if name else None, control('textbox', *box(268, y, WIDE_W - 296, 44 if key != 'extra_info' else 260), E('font', 'L_Meta'), E('textcolor', 'lumen_text'), E('aligny', 'top'), E('label', of(key)))]
		y += 52
	return E('window', column_opening(), E('controls', veil(), column(column_title(48, None, '[UPPERCASE]%s[/UPPERCASE]' % of('quality'), WIDE_W),
	         control('textbox', *box(28, 184, WIDE_W - 56, 210), E('font', 'L_Plot'), E('textcolor', 'lumen_text'), E('label', of('name'))), *[r for r in rows if r is not None], x=WIDE_X)))


def pov_sources():
	"""sources_results.xml (windows/sources.py SourceResults): POV's list of sources, when Lumen's couldn't take its place (lumen/povpatch.py). It is filled by
	2000, 2002 or 2004, as POV's setting for its look says: the same here. The last row of a quick search is Search all."""
	W, row, n = 1840, 104, 8
	small = lambda name: item(name)

	def content(on):
		text, dim = ('lumen_focus_text',) * 2 if on else ('lumen_text', 'lumen_text_dim')
		return [label(28, 4, 150, row - 12, 'L_MenuFocus', text, small('quality')), *long_name(on, 190, 10, W - 460, 44, 'L_MenuFocus' if on else 'L_Menu', text, small('name') + small('start_full_scrape')),
		        label(190, 54, W - 460, 34, 'L_Meta', dim, '$INFO[ListItem.Property(tikiskins.provider)]$INFO[ListItem.Property(tikiskins.source_site),  ·  ]$INFO[ListItem.Property(tikiskins.source_type),  ·  ]$INFO[ListItem.Property(tikiskins.extra_info),  ·  ]', None, None, STILL),
		        label(W - 248, 4, 220, row - 12, 'L_Meta', text, small('size_label'), None, 'right')]
	lists = []
	for id, style in ((2000, 'list'), (2002, 'widelist'), (2004, 'infolist')):
		has = 'Control.HasFocus(%d)' % id
		lists.append(control('group', vis('String.StartsWith(%s,%s)' % (POV % 'window_style', style)),
			control('list', *box(40, PILLS_Y, W, n * row), E('orientation', 'vertical'), E('scrolltime', 200, tween='cubic', easing='out'), E('onup', id), E('ondown', id), E('onright', id + 1), E('pagecontrol', id + 1),
			        E('itemlayout', *content(False), height=row, width=W), E('focusedlayout', pill(0, 0, W, row - 4, 'lumen_focus', has), *content(True), height=row, width=W), id=id),
			use('L_ScrollBar', of=str(id), id=str(id + 1), left='1890', top=str(PILLS_Y + 4), height=str(n * row - 12))))
	return E('window', E('include', 'L_WinFade'), E('controls', background(), use('L_DimBackdrop', art=pov('fanart')), *page_head('POV  /  $LOCALIZE[31751]', pov('title'), 1500),
	                                                  label(1380, 130, 500, 60, 'L_Meta', 'lumen_text_dim', pov('total_results'), None, 'right'), *lists))


# --- A title's pictures --------------------------------------------------------------------------------------------

def pictures():
	"""script-lumen-pictures.xml (lumen/artwork.py): 51 posters, 52 backgrounds, 53 logos; pictures.grid says which. A tick is on the one it has now."""
	is_ = lambda id: 'String.IsEqual(Window.Property(pictures.grid),%d)' % id
	now = lambda x, y: control('group', *box(x, y, 40, 40), vis('!String.IsEmpty(ListItem.Property(now))'), image(0, 0, 40, 40, 'lumen/disc.png', 'lumen_text'), image(0, 0, 40, 40, 'lumen/tick.png', 'lumen_focus_text'))
	thumb = '$INFO[ListItem.Art(thumb)]'
	posters = lambda on: [*card_picture(196, 294, thumb, 'mask_poster', ''), now(168, 28), *card_name(322, 196, on, '$INFO[ListItem.Label]')]
	wide = lambda on: [*card_picture(336, 189, thumb, 'mask_landscape', ''), now(308, 28), *card_name(213, 336, on, '$INFO[ListItem.Label]')]
	logos = lambda on: [control('image', *box(20, 20, 336, 189), E('texture', 'lumen/white.png', diffuse='lumen/mask_landscape.png', colordiffuse=CARD_BACK)),
	                    control('image', *box(56, 50, 264, 129), E('texture', thumb, background='true'), E('aspectratio', 'keep')), now(308, 28), *card_name(213, 336, on, '$INFO[ListItem.Label]')]
	grids = []
	for id, across, down, w, h, card, look, pitch, drop in ((51, 8, 2, 196, 294, posters, 'poster', 232, 366), (52, 5, 3, 336, 189, wide, 'landscape', 372, 250), (53, 5, 3, 336, 189, logos, 'landscape', 372, 250)):
		grids.append(control('group', vis(is_(id)), *grid(id, across, down, w, h, card, 'ring_%s.png' % look, 'shadow_%s.png' % look, pitch, drop, E('onup', 'noop'), E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 'noop'))))
	return E('window', E('include', 'L_WinFade'), E('onunload', 'Skin.TimerStart(lumen_let_go)'),
	         E('controls', background(), *page_head('$INFO[Window.Property(pictures.of)]', '$INFO[Window.Property(pictures.title)]', 1300),
	           label(1380, 130, 500, 60, 'L_Meta', 'lumen_text_dim', '$INFO[Window.Property(pictures.many)]', None, 'right'), *grids))


if __name__ == '__main__':
	for name, build, about in (
			('DialogVideoInfo.xml', dialog_video_info, "Kodi's information window: it leads to Lumen's page"),
			('extras.xml', pov_extras, "POV's page of a title: it leads to Lumen's"),
			('people.xml', pov_people, "POV's page of a person: it leads to Lumen's"),
			('Custom_1171_LumenAbout.xml', plain_page, 'the page of a video that is no film or show'),
			('episodes.xml', pov_asks, "POV's questions over a video"),
			('videoplayer.xml', pov_video, "POV's trailers"),
			('slideshow.xml', pov_slides, "POV's pictures, one at a time"),
			('thumbviewer.xml', pov_pictures, "POV's pictures"),
			('textviewer_media.xml', pov_text, "POV's texts"),
			('contextmenu.xml', pov_menu, "POV's menu"),
			('sources_info.xml', pov_source, "POV's details of a source"),
			('sources_results.xml', pov_sources, "POV's list of sources"),
			('script-lumen-pictures.xml', pictures, "a title's pictures, to choose one")):
		write(name, build(), about)
	print('ok')
