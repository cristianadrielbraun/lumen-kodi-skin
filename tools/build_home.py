"""Generates skin.lumen/xml/Home.xml.

Run: python3 tools/build_home.py

Each page is a grouplist exactly one row (+ peek) tall, and every row has the same height, so Kodi's native
scrolling always puts the focused row in the same place. Rows above the focused one fade out. Each row group is
PEEK taller than its slot and the grouplist overlaps them by that much (negative itemgap): the title and top of
the next row show below the focused one as a hint that there is more.
"""
import os
import re
from xml.sax.saxutils import escape, quoteattr

import build_library_tab as library
import build_row_styles as styles
from build_dialogs import BUILT as BUILT_PAGES, IS_BUILT, UPDATED, around, builds, reload_sign

ROOT = os.path.join(os.path.dirname(__file__), '..')
OUT = os.path.join(ROOT, 'skin.lumen', 'xml', 'Home.xml')

ROWS_TOP = 530
GLASS = (686, 30, 634, 84)  # x, y, w, h; keep in sync with make_textures.py and lumen/bar.py
GLASS_WIDE = (110, 30, 1210, 84)  # grown left while search is focused
BAR_BESIDE = 60  # px of the glass beside its left end that are stretched for each half of what opens; keep in sync with make_textures.py
MOVIES, TV_SHOWS = '$LOCALIZE[31800]', '$LOCALIZE[31801]'  # skin strings (language/*/strings.po)
# Tab pills as rendered (x, width) at L_Menu size; the sliding highlight is built from these.
# Tabs: (button id, x, width, label, page, row group below). Widths fit the labels at L_Menu size.
TABS = ((9004, 770, 64, 'icon_drive.png', 'library', 0),  # icon tabs (a .png label). Library (build_library_tab.py): hidden when there
        (9005, 846, 64, 'icon_dice.png', 'surprise', 1721),  # is nothing for it, the tabs after it shift left
        (9002, 922, 168, MOVIES, 'movies', 1100), (9003, 1102, 208, TV_SHOWS, 'tv', 1200))
# The Music tab (build_music.py), which most don't have: with it the bar is wider and starts further left, for what plays to have room beside it. Kodi reads
# one of two files as the skin loads (Includes.xml): each has the bar, and the variables that know which row and which page there are, its own way.
MUSIC = 'Skin.HasSetting(lumen_music)'  # lumen/music.py ON
MUSIC_ROWS, MUSIC_INDEX = 2600, 9901
MUSIC_NONE = 'Container(%d).ListItemAbsolute(0).Property(none)' % MUSIC_INDEX  # none of its rows has anything
MUSIC_EMPTY = 2681  # what is there then


class Bar:
	def __init__(self, tabs, glass, name=''):
		self.tabs, self.glass, self.name = tabs, glass, name
		self.search = tabs[0][1] - 74  # the search field's x while it is closed


PLAIN = Bar(TABS, GLASS)
WITH_MUSIC = Bar(tuple((id, x - 120, *more) for id, x, *more in TABS) + ((9007, 1202, 140, '$LOCALIZE[2]', 'music', MUSIC_ROWS),), (566, 30, 786, 84), '_music')  # keep in sync with make_textures.py and lumen/bar.py PILL_MUSIC
# Surprise page: a list of picks for each of its two tabs, the pick first (drawn by the hero below, opened by the page's Open button). Both are kept, so that
# from one tab to the other the one goes as the other comes: Timers.xml lumen_picks loads the second as soon as the first is there.
SURPRISE = {'movie': 1710, 'tv': 1715}
ON_TV = 'String.IsEqual(Window(Home).Property(lumen.rnd.media),tv)'  # its tab TV Shows
ON_PICKS = {'movie': '!' + ON_TV, 'tv': ON_TV}
BUILT = {'movie': (1712, 1713, 1714), 'tv': (1716, 1717, 1718)}  # nothing to be seen: each is there one frame after the one before it, the first when that tab's picks are loaded
RND_WAY = 'String.IsEqual(Window(Home).Property(lumen.rnd.way),%s)'  # where Surprise's next picks come from: left or right (from a tab at that side), up (Roll again)
PICKED = 'String.IsEqual(Window(Home).Property(lumen.page),surprise) + $EXP[L_SurprisePicked] + %s'
LOWER = 98  # how much further down its title, facts and plot are: under its Movies / TV Shows tabs, which a tall logo came to touch at 90
NOTES_ART = 'SetProperty(lumen.trip.art,$ESCVAR[L_Hero_fanart],home)'  # for L_ArtStays0..2
ROW_HEIGHT = 440  # every row is one slot this tall; the grouplist shows exactly one plus the peek
PEEK = 110  # row groups in Includes_Lumen.xml are ROW_HEIGHT + PEEK tall
MENU = 'ControlGroup(8999).HasFocus()'
ORDER = ('search', 'library', 'surprise', 'movies', 'tv', 'music')  # as their tabs are in the top bar, from the left
PAGE = 'String.IsEqual(Window(Home).Property(lumen.page),%s)'
# Set by the Lumen service when Kodi's library has something or downloads are on; else no Library tab.
LIB_ON = library.TAB_ON
# Home's default control. Kodi puts the cursor there when the control under it goes away (the last download removed); with a tab
# there it would throw you onto that tab's page. This one, off the screen, passes it on to the tab of the page that shows. Kodi
# runs onfocus in the middle of the change of focus, where a SetFocus is lost, but after a Focus animation it runs in the next frame.
LOST = 9006
SEARCH = 'Control.HasFocus(9001)'
# Row slots, filled from the user's row config (Manage rows). Slot 1 is Continue Watching (wide cards). A hidden list (id
# INDEX) loads the index Lumen writes (plugin.video.lumen lumen/rowfiles.py): an entry for each slot, its label the row's
# title and its property path the file with the row's cards; no path: the row has no cards, so it is hidden and loads nothing.
# The index is there from Kodi's start; lumen.rows names a new one when it changes.
SLOTS = 24  # keep in sync with lumen/config.py
BLOCK, BUILT_FOR = 4, 'lumen_slots_%s'  # rows are built by fours, for as many as the page has: the add-on's skin string for each page (rowstyles.py sync()). Without it all are
INDEX = 9900
INDEX_FILE = 'special://profile/addon_data/plugin.video.lumen/rows/index.m3u8'
# Lazy rows: a row is shown and gets its path (slot_var), so that Kodi loads it, once the focus is within PRELOAD rows
# above it; the first ALWAYS rows load with the page. So a 24-row page opens as cheaply as a 3-row one, and its other rows'
# pictures take no memory yet. Rows without cards don't count as long as there are at most GAP of them one after the other;
# the row after a longer gap is always loaded.
ALWAYS = 3
PRELOAD, PRELOAD_LITE = 2, 1
GAP = 2
# Rows more than KEEP above the focus: Kodi works on every visible row of a grouplist each frame, on screen or not, so
# without this Home got slower with every row you went down. Only their list is hidden (the row keeps its place, or the
# page would jump) and it keeps its titles; KEEP rows stay ready so that Up finds one drawn. The hidden ones can have the focus all the
# same (allowhiddenfocus in L_PosterRow and L_LandscapeRow): a grouplist scrolls to its top for the first row that can have it, so the
# topmost row that wasn't hidden left the page blank, its ring around nothing, when Up reached it: past a row without cards, or
# with two presses in one frame; and with no row left to go to, Up went to the top bar.
# A row without cards can't have it: when the last card goes from under the cursor, that goes to the page's tab (LOST, L_RowGoes).
KEEP = 2
LITE = 'Skin.HasSetting(lumen_lite)'
SLOT_VARS = os.path.join(ROOT, 'skin.lumen', 'xml', 'Includes_LumenSlots.xml')
TOP_BAR = os.path.join(ROOT, 'skin.lumen', 'xml', 'Includes_LumenTopBar.xml')
TAB_MOVES = os.path.join(ROOT, 'skin.lumen', 'xml', 'Includes_LumenHomeTabs.xml')
EMPTY_DIR = 'special://profile/addon_data/plugin.video.lumen/rows/none/'  # nothing in it (rowfiles.py): takes the cards off a list
SEARCH_PATH = '$VAR[L_Call]action=%s&query=$INFO[Window(Home).Property(lumen.query)]'
# v: the library changed, or was marked
SEARCHES = ('mine', 'mine_find$INFO[Window(Home).Property(lumen.lib.rev),&v=,]'), ('movie', 'search&media=movie'), ('tv', 'search&media=tv')
# The search page's row of what you have (lumen/find.py): there when the search field found some of it, and drawn once its cards are this search's
FOUND = '!String.IsEmpty(Window(Home).Property(lumen.query.mine))'
LOCAL = 'Skin.HasSetting(lumen_local)'  # Lumen settings > Home > Rows > Show on Home: only what you have. Then it is the only row, there also when nothing is found
FOUND_CARDS = 'String.IsEqual(Container(1303).ListItem.Property(asked),Window(Home).Property(lumen.query_raw))'


# What a search finds in Kodi's music library (lumen/findmusic.py), with the Music tab: rows of its cards, each from a file that a Home property names (none: nothing
# found). They are below films and shows, or above them when it was looked for from the Music tab. A grouplist can't change its order, so each row is there twice.
FINDS = ('artists', 'round', '$LOCALIZE[133]'), ('albums', 'cover', '$LOCALIZE[31317]'), ('songs', 'songs', '$LOCALIZE[134]'), ('sets', 'cover', '$LOCALIZE[31347]')
MUSIC_FIRST = 'String.IsEqual(Window(Home).Property(lumen.find.first),music)'


# lumen.found.movie, .tv: some or none, once TMDb has answered (lumen/pages.py)


# The search page before anything is looked for, and while the keyboard is there (lumen/actions.py prompt()): what it is for, and what was looked for lately. Coming from
# a tab it always begins like this. lumen.typing: 1 while the keyboard is there, done from when it has gone until the results are
HAS = '!String.IsEmpty(Window(Home).Property(%s))'
KEYBOARD = 'Window.IsVisible(virtualkeyboard)'
BAR_KEPT = 'lumen.query.bar'  # the bar's picture as it was before the search page
SEARCHED = '%s + %s' % (HAS % 'lumen.query', (HAS % 'lumen.typing')[1:])  # there are results
RECENT, RECENTS = 8, 1330  # how many (lumen/actions.py RECENT), and their row's id; in the keyboard's window 1000 less
HAS_RECENT = HAS % 'lumen.recent.1'
START_TOP = 196


def something(media):
	"""The row of films, or of shows, is there while it is asked for and when it has some, and to say that there is nothing when nothing else was found either: with an empty row
	above it the first with cards would be off the screen, as Kodi goes to the top of the page for that one."""
	other, said = {'movie': 'tv', 'tv': 'movie'}[media], 'String.IsEqual(Window(Home).Property(lumen.found.%s),%s)'
	return '!%s + ![%s + [%s]]' % (LOCAL, said % (media, 'none'), ' | '.join([said % (other, 'some'), FOUND] + ['!String.IsEmpty(Window(Home).Property(lumen.find.%s))' % f[0] for f in FINDS]))


def find_rows(base, when):
	"""1311... above films and shows, 1321... below them."""
	return [{'id': base + n, 'include': 'L_FindRow', 'style': style, 'title': title, 'path': '$VAR[L_Find_%d]' % (base + n), 'shown': '[!String.IsEmpty(Window(Home).Property(lumen.find.%s)) + %s]' % (what, when), 'what': what,
	         'settled': base > 1320} for n, (what, style, title) in enumerate(FINDS, 1)]


def has_items(i):
	return 'Integer.IsGreater(Container(%d).NumItems,0)' % i


def slot(conf_page, n, what):
	"""A slot's entry in the index: Movies 1, TV 1, Movies 2, TV 2..."""
	if conf_page == 'music':  # an index of its own
		return 'Container(%d).ListItemAbsolute(%d).%s' % (MUSIC_INDEX, n - 1, what)
	return 'Container(%d).ListItemAbsolute(%d).%s' % (INDEX, 2 * (n - 1) + ('movie', 'tv').index(conf_page), what)


def music_page():
	return {'page': 'music', 'group': MUSIC_ROWS, 'tab': 9007, 'rows': [
		{'id': MUSIC_ROWS + n, 'n': n, 'page': 'music', 'conf_page': 'music', 'include': 'L_MusicRow', 'title': '$INFO[%s]$INFO[%s,$LBRACKETCOLOR 80FFFFFF$RBRACKET    ,$LBRACKET/COLOR$RBRACKET]' % (
			slot('music', n, 'Label'), slot('music', n, 'Property(by)')), 'path': '$VAR[L_Slot_music_%d]' % n} for n in range(1, SLOTS + 1)]}


def pages(music=False):
	out = [music_page()] if music else []
	for page, conf_page, base, tab in (('movies', 'movie', 1100, 9002), ('tv', 'tv', 1200, 9003)):
		rows = [{'id': base + n, 'n': n, 'page': page, 'conf_page': conf_page, 'include': 'L_LandscapeRow' if n == 1 else 'L_PosterRow',
		         'title': '$INFO[%s]' % slot(conf_page, n, 'Label'),
		         'path': '$VAR[L_Slot_%s_%d]' % (conf_page, n)} for n in range(1, SLOTS + 1)]
		out.append({'page': page, 'group': base, 'tab': tab, 'rows': rows})
	# Search rows stay visible: "No results" shows in an empty one. But not the first, which most searches don't have.
	first, last = (find_rows(1310, MUSIC_FIRST), find_rows(1320, '!' + MUSIC_FIRST)) if music else ([], [])
	out.append({'page': 'search', 'group': 1300, 'tab': 9001, 'rows': [*first,
		{'id': 1303, 'include': 'L_LandscapeRow', 'title': '$LOCALIZE[31244]', 'path': '$VAR[L_Search_mine]', 'shown': '[%s | %s]' % (FOUND, LOCAL), 'far': '!' + FOUND_CARDS, 'search': LOCAL},
		{'id': 1301, 'include': 'L_LandscapeRow', 'title': MOVIES, 'path': '$VAR[L_Search_movie]', 'search': 'true', 'shown': something('movie')},
		{'id': 1302, 'include': 'L_LandscapeRow', 'title': TV_SHOWS, 'path': '$VAR[L_Search_tv]', 'search': 'true', 'shown': something('tv')}, *last,
	]})
	return out


def has_cards(row):
	"""Its entry has a path. A property asked as a yes or no (it is: not empty, not 0, not false), as in the cards' own layouts:
	Kodi answers that from the entry itself, while a property's text goes through its twelve label providers, and conditions are
	asked on every frame, those in a layout for every card."""
	return slot(row['conf_page'], row['n'], 'Property(path)')


def featured(row):
	"""The row the hero shows while the focus is in the top bar: its first one with cards. A yes or no, too:
	each row asks it on every frame."""
	return slot(row['conf_page'], row['n'], 'Property(hero)')


# The hero: the backdrop, the slice of it behind the top bar, and the title, facts and plot of one card. One set of controls
# (a set for each row, 51 of them, was a third of Home's controls), showing what these variables say.
HERO = (  # variable, what it takes from the card (its properties: lumen/cards.py)
	('fanart', ('ListItem.Property(fanart)',)), ('bar', ('ListItem.Property(bar)',)), ('logo', ('ListItem.Property(clearlogo)',)),
	('title', ('ListItem.Label',)), ('translated', ('ListItem.Property(translated)',)), ('plot', ('ListItem.Property(plot)',)),
	('meta', ('ListItem.Property(label2),,  •  ', 'ListItem.Property(genre),,  •  ', 'ListItem.Property(rating),TMDb ,',
	          'ListItem.Property(mins),  •  , $LOCALIZE[31810]', 'ListItem.Property(size),  •  ,')))  # size: a download's


def hero_cards(ps):
	"""[(condition, list)]: the list whose card the hero shows, the first condition that holds. The focused row
	(Container.ListItem: the card of the list with the focus, so one entry does for all); on the Surprise page the pick; with
	the focus in the top bar the page's first row with cards, and on the search
	page the first of its rows with results."""
	out = [('$EXP[L_OnRow]', '')]
	out += [(PICKED % ON_PICKS[media], str(of)) for media, of in SURPRISE.items()]
	for page in ORDER:  # those that ps has
		out += [('%s + %s + %s' % (MENU, PAGE % page, cond), of) for cond, of in top_cards(ps, page) if page != 'surprise']
	return out


def top_cards(ps, page):
	"""[(condition, list)]: what a page's hero shows while the focus is in the top bar."""
	out = []
	for p in ps:
		if p['page'] != page:
			continue
		rows = p['rows']
		if 'n' in rows[0]:
			out += [(featured(r), str(r['id'])) for r in rows]
		else:
			# what is below films and shows waits until those have answered
			there = lambda r: [r['shown'], FOUND_CARDS] if 'far' in r else [r['shown'], *(['!Container(1301).IsUpdating', '!Container(1302).IsUpdating'] if r['settled'] else [])] if 'settled' in r else []
			out += [(' + '.join(there(r) + [has_items(r['id'])]), str(r['id'])) for r in rows if r['id'] != 1302 or rows[-1] is not r]
			out.append(('true', '1302'))
	return out


def expression(name, condition):
	return '\t<expression name="%s">%s</expression>' % (name, escape(condition))


def hero_vars(ps):
	"""The L_Hero_... variables, and the expressions they choose with."""
	there = [page for page in ORDER if page != 'music' or any(p['page'] == page for p in ps)]
	facts = lambda name, parts: (*parts, 'ListItem.Property(facts)') if name == 'meta' and 'music' in there else parts  # a music card's, all in one
	HERO = [(name, facts(name, parts)) for name, parts in globals()['HERO']]
	if 'music' in there:
		HERO.append(('crisp', ('ListItem.Property(crisp)',)))
	rows = [r for p in ps for r in p['rows']]
	out = [expression('L_OnRow', on_rows(rows + [{'id': of} for of in SURPRISE.values()]))]
	# Back from a row goes to the page's tab by way of its first row, in one frame: only for that one Kodi scrolls a page to its top (GUIControlGroupList.cpp). Else it stays
	# where the rows that go, once the focus is far from them, leave it. These lists are in other windows too
	out.append(expression('L_ToTop', 'Window.Is(home) + [%s]' % on_rows(rows)))
	out.append(variable('L_TopRow', [(PAGE % page + ('' if cond == 'true' else ' + ' + cond), of) for page in there for cond, of in top_cards(ps, page)]))
	cards = []
	for n, (cond, of) in enumerate(hero_cards(ps)):
		if n:  # a name for each: seven variables ask them
			out.append(expression('L_Hero%d' % n, cond))
			cond = '$EXP[L_Hero%d]' % n
		cards.append((cond, of))
	shows = lambda parts, cards: [(cond, ''.join('$INFO[Container%s.%s]' % ('(%s)' % of if of else '', part) for part in parts)) for cond, of in cards]
	for name, parts in HERO:
		# the bar keeps the picture it had while there is nothing found yet: it only opens, and what it opens with lies over each other, so a picture that fades there shows lines
		stays = [('%s + ![%s]' % (PAGE % 'search', SEARCHED), '$INFO[Window(Home).Property(%s)]' % BAR_KEPT)] if name == 'bar' else []
		out.append(variable('L_Hero_' + name, stays + shows(parts, cards)))
	# a long plot scrolls once nobody presses a key (Includes_Lumen.xml L_PlotText)
	out.append(variable('L_Hero_scrolled', [('$EXP[L_Rest]', '$VAR[L_Hero_plot]')]))
	no_logo = lambda page: 'String.IsEmpty(Control.GetLabel(%d1))' % HERO_IDS[page]
	out.append(variable('L_Hero_name', [('%s + %s | !%s + [%s]' % (LITE, no_logo('movies'), LITE, ' | '.join('%s + %s' % (at, no_logo(p)) for p, at in HERO_AT.items() if p != 'music' or p in there)), '$VAR[L_Hero_title]')]))  # L_HeroText says why
	# Each page's own, but in Lite: from tab to tab one goes as the other comes (tab_moves). So what it shows doesn't ask which page is on the screen, but for
	# the focus: that can already be on a card of the next one.
	for media, of in SURPRISE.items():  # one for each of its tabs, whose picks stay what they are as the other's come
		own = PICKS_HERO[media]
		out += [variable('L_Hero_%s_%s' % (own, name), shows(parts, [(None, str(of))])) for name, parts in HERO if name not in ('fanart', 'bar')]
		out.append(variable('L_Hero_%s_scrolled' % own, [('$EXP[L_Rest] + %s' % HERO_AT[own], '$VAR[L_Hero_%s_plot]' % own)]))
		out.append(variable('L_Hero_%s_name' % own, [(no_logo(own), '$VAR[L_Hero_%s_title]' % own)]))
	for page in [p for p in HERO_IDS if p in there and p != 'surprise']:
		out.append(expression('L_Top_' + page, '%s | !%s' % (MENU, PAGE % page)))
		cards = [('$EXP[L_OnRow] + %s' % PAGE % page, '')]
		for n, (cond, of) in enumerate(top_cards(ps, page), 1):
			out.append(expression('L_Hero_%s%d' % (page, n), '$EXP[L_Top_%s] + %s' % (page, cond)))
			cards.append(('$EXP[L_Hero_%s%d]' % (page, n), of))
		for name, parts in HERO:
			if name not in ('fanart', 'bar'):  # those dissolve into the next one's in their place
				out.append(variable('L_Hero_%s_%s' % (page, name), shows(parts, cards)))
		out.append(variable('L_Hero_%s_scrolled' % page, [('$EXP[L_Rest] + ' + PAGE % page, '$VAR[L_Hero_%s_plot]' % page)]))
		out.append(variable('L_Hero_%s_name' % page, [(no_logo(page), '$VAR[L_Hero_%s_title]' % page)]))
	return out


# --- From tab to tab --------------------------------------------------------------------------------------------------
# Home's pages lie in the order of their tabs. The one that is left goes a little towards where it lies from the next one, against the light of the tabs, and
# fades away on the way; the next one fades in as it does the last bit of the same way, what is at the top of it first, what is lower a little later. No page
# crosses the screen: that was too much movement (skin 0.33.0 and 0.34.0). The picture behind them stays and turns into the next one's. Not in Lite, where a
# page is simply there.
# A page's layers (its parts of one height) have this each, and hide by themselves: Kodi doesn't go through what is in a hidden group, so there a part would
# still be where the page was when it hid, and come from the wrong side.
TAB_IN, TAB_LAG = library.TAB_IN, library.TAB_LAG  # when the top of a page begins to show, and how much later each layer below it
TAB_TIME, TAB_BY = 340, 60  # how long a layer is on its way in, and from how far
TAB_AWAY, TAB_AWAY_BY = 140, 44  # the same for the page that is left: at one speed, as it is gone before it could slow down
HERO_IDS = {'movies': 890, 'tv': 891, 'surprise': 892, 'surprisetv': 895, 'search': 894, 'music': 896}  # the logo's id begins like this; the Library tab says no title there; movies: also where there is one hero
PICKS_HERO = {'movie': 'surprise', 'tv': 'surprisetv'}
HERO_AT = {**{page: PAGE % page + (' + ' + SEARCHED if page == 'search' else '') for page in ORDER if page in HERO_IDS}, **{name: '%s + %s' % (PAGE % 'surprise', ON_PICKS[media]) for media, name in PICKS_HERO.items()}}  # when each is on the screen


def tab_step(at, by, time, effect='slide', more='', at_rest='0,0', back=''):
	"""Two animations: there as the condition begins to hold, back as it ends. One that Kodi plays backwards would begin the way back slowly."""
	anim = '<animation effect="%s" start="%s" end="%s" time="%s" tween="cubic" easing="out" reversible="false"%s condition="%s">Conditional</animation>'
	return anim % (effect, at_rest, by, time, more, escape(at)) + anim % (effect, by, at_rest, time, more + back, escape('![%s]' % at))


def tab_moves():
	"""Includes_LumenHomeTabs.xml: L_Tab_<page>: for a layer of that page; it needs the page's condition as its <visible>."""
	out = ['<?xml version="1.0" encoding="UTF-8"?>', '<!-- GENERATED by tools/build_home.py: from tab to tab on Home -->', '<includes>']
	# Kodi keeps a text as it first drew it in that colour and moves it by whole pixels: one in full colour on its way could stay a pixel off (build_pages.py settled)
	settles = '<animation effect="fade" start="99" end="100" delay="%s" time="1" reversible="false" condition="$PARAM[here]">Conditional</animation>'
	# here: it shows; before, since: what shows is before it, or after it. A key that comes while a page is still fading turns the fade around, from where it is
	side = lambda where, to: (
		'<animation effect="slide" start="0,0" end="%d,0" time="%d" reversible="false" condition="$PARAM[%s]">Conditional</animation>' % (to * TAB_AWAY_BY, TAB_AWAY, where) +
		'<animation effect="slide" start="%d,0" end="0,0" delay="$PARAM[delay]" time="%d" tween="cubic" easing="out" reversible="false" condition="![$PARAM[%s]]">Conditional</animation>' % (
			to * TAB_BY, TAB_TIME, where))
	out.append('\t<include name="L_TabPasses"><param name="delay">%d</param><definition>%s%s%s%s%s</definition></include>' % (
		TAB_IN, side('before', 1), side('since', -1), '<animation effect="fade" start="0" end="100" delay="$PARAM[delay]" time="%d">Visible</animation>' % (TAB_TIME * 2 // 3),
		'<animation effect="fade" start="100" end="0" time="%d">Hidden</animation>' % TAB_AWAY, settles % (TAB_IN + 4 * TAB_LAG + TAB_TIME + 20)))
	some = lambda which: ' | '.join(PAGE % p for p in which) or 'false'
	for n, page in enumerate(ORDER):
		out.append('\t<include name="L_Tab_%s"><definition><include content="L_TabPasses">%s</include></definition></include>' % (page, ''.join(
			param(k, v) for k, v in (('here', PAGE % page), ('before', some(ORDER[:n])), ('since', some(ORDER[n + 1:])), ('delay', '$PARAM[delay]')))))
	# a section beside a list: up from below as the list's light goes down, or down from above
	out.append('\t<include name="L_TabDrifts"><param name="wait">40</param><param name="fade">200</param><param name="tween">linear</param><param name="late">0</param><param name="rests">320</param><definition>%s%s%s%s%s</definition></include>' % (
		tab_step('$PARAM[above]', '0,60', '300', back=' delay="$PARAM[late]"'), tab_step('$PARAM[below]', '0,-60', '300', back=' delay="$PARAM[late]"'), '<animation effect="fade" start="0" end="100" time="$PARAM[fade]" delay="$PARAM[wait]" tween="$PARAM[tween]" easing="in" reversible="false">Visible</animation>',
		'<animation effect="fade" start="100" end="0" time="110">Hidden</animation>', settles % '$PARAM[rests]'))
	out.append('\t<include name="L_TabFades"><animation effect="fade" start="0" end="100" time="250">Visible</animation><animation effect="fade" start="100" end="0" time="250">Hidden</animation></include>')
	# From Movies to TV Shows on Surprise: as from page to page. What only shows with its tab has L_TabPicks_..., its row L_TabTurns_...: a hidden group's list
	# would neither load nor have its cards built before it is needed, so that one goes on being there, faded out (L_TabLasts in Includes_Lumen.xml; in Lite, which doesn't read this file, L_TabGone)
	for media, before, since in (('movie', 'false', ON_TV), ('tv', '!' + ON_TV, 'false')):
		out.append('\t<include name="L_TabPicks_%s"><definition><include content="L_TabPasses">%s</include></definition></include>' % (media, ''.join(
			param(k, v) for k, v in (('here', ON_PICKS[media]), ('before', before), ('since', since), ('delay', '$PARAM[delay]')))))
		way = [side_ for where, to in ((before, 1), (since, -1)) if where != 'false' for side_ in [side('x', to).replace('$PARAM[x]', escape(where))]]
		out.append('\t<include name="L_TabTurns_%s"><definition>%s%s%s</definition></include>' % (media, ''.join(way),
			'<animation effect="fade" start="100" end="0" time="%d" reversible="false" condition="![%s]">Conditional</animation>' % (TAB_AWAY, ON_PICKS[media]),
			'<animation effect="fade" start="0" end="100" delay="$PARAM[delay]" time="%d" reversible="false" condition="%s">Conditional</animation>' % (TAB_TIME * 2 // 3, ON_PICKS[media])))
	# Surprise's picks load on the first visit and on Roll again. lumen.rnd.way says which (RND_WAY): on a visit they pass like
	# the pages do, once they are there; on Roll again the last ones are dim until then, and the next come up from below, one part after the other.
	# What comes in starts with ![rolling + way], not with !rolling + way: that would be true too as the way changes and nothing loads
	# They start when their cards have been drawn (BUILT): building them holds the
	# picture up on a slow device, while the clock of a movement that started with IsUpdating's end ran on, and the cards were in their place at once
	way = lambda which: RND_WAY % which
	sides = '%s | %s' % (way('left'), way('right'))
	moves = lambda cond, *effects: '<animation type="Conditional" reversible="false" condition="%s">%s</animation>' % (cond, ''.join(effects))
	fade = lambda start, end, time, more='': '<effect type="fade" start="%d" end="%d" time="%d"%s />' % (start, end, time, more)
	slide = lambda start, end, time, more='': '<effect type="slide" start="%s" end="%s" time="%d"%s />' % (start, end, time, more)
	comes = ' delay="$PARAM[delay]" tween="cubic" easing="out"'
	for media, built in BUILT.items():
		rolling = '[%s]' % ' | '.join('!Control.IsVisible(%d)' % b for b in built)
		out.append('\t<include name="L_TabRolls_%s"><definition>%s</definition></include>' % (media, ''.join((
			moves('%s + ![%s]' % (rolling, sides), fade(100, 25, 200)), moves('%s + [%s]' % (rolling, sides), fade(100, 0, TAB_AWAY)),
			moves('!' + rolling, fade(0, 100, TAB_TIME * 2 // 3, ' delay="$PARAM[delay]"')), moves('![%s + %s]' % (rolling, way('up')), slide('0,36', '0,0', 400, comes)),
			*[moves('%s + %s' % (rolling, way(name)), slide('0,0', '%d,0' % (-to * TAB_AWAY_BY), TAB_AWAY)) + moves('![%s + %s]' % (rolling, way(name)), slide('%d,0' % (to * TAB_BY), '0,0', TAB_TIME, comes))
			  for name, to in (('left', -1), ('right', 1))]))))
	out.append('\t<include name="L_TabAppears"><animation effect="fade" start="0" end="100" time="250">Visible</animation></include>')  # in a row that closes up: what goes can't fade there
	out.append('</includes>')
	return '\n'.join(out) + '\n'


def layer(page, n):
	"""What a layer of a page has: 0 is at the top of the screen."""
	return '<visible>%s</visible><include content="L_Tab_%s" condition="!%s">%s</include>' % (escape(PAGE % page), page, LITE, param('delay', str(TAB_IN + TAB_LAG * n)))


def on_rows(rows):
	"""The focus is on one of these rows. Flat lists of these are the cheapest condition there is: Kodi works each
	Control.HasFocus out once a frame."""
	return ' | '.join('Control.HasFocus(%d)' % r['id'] for r in rows) or 'false'


def start_picture():
	"""The picture Kodi started with (Startup.xml, tools/make_splash.py) lies over Home until a first row has its cards, then fades. lumen.splash is only
	there as Kodi starts, not in Lite, and for three seconds at most (Timers.xml lumen_splash). The keys go to Home all the while."""
	cards = ' | '.join('Integer.IsGreater(Container(%d).NumItems,0)' % row for row in (1101, 1102, 1103, 1201, 1202, 1203, 2601, 2602))
	return ['\t\t<control type="image">  <!-- the start picture, until there are cards -->',
	        '\t\t\t<width>1920</width><height>1080</height><texture>lumen/splash.jpg</texture>',
	        '\t\t\t<visible>!String.IsEmpty(Window(Home).Property(lumen.splash)) + ![%s]</visible>' % cards,
	        '\t\t\t<animation effect="fade" start="100" end="0" time="400" tween="sine" easing="inout">Hidden</animation>',
	        '\t\t</control>',
	        '\t\t<include condition="Skin.HasSetting(lumen_music)">L_RecordsVeil</include>  <!-- between a page of music and the player: tools/build_records.py -->',
	        '\t\t<include condition="!%s + Skin.HasSetting(lumen_music)">L_RecHomeLands</include>' % LITE,
	        '\t\t<include condition="!%s">L_WhoIsHere</include>  <!-- from the login: tools/build_pages.py -->' % LITE,
	        *[line for e in reload_sign(GEAR) for line in e.lines(2)]]  # before the gear menu loads the skin again


def gap_condition(rows, i, left=GAP):
	"""The row above row i has no cards, so row i takes its place: that one is near the focus (or one of the first ALWAYS)."""
	above = '!' + has_cards(rows[i - 1])
	if i <= ALWAYS or not left:
		return above
	return '[%s + [%s | %s]]' % (above, on_rows(rows[i - 1 - PRELOAD:i - 1]), gap_condition(rows, i - 1, left - 1))


def near_condition(rows, i, last):
	"""The focus is on a row at most PRELOAD above row i (not counting those without cards, which can't have it), or on one from
	there down to row number last; or row i is what the hero shows."""
	return '[%s | [!%s + [%s]] | %s | [%s + %s]]' % (
		on_rows(rows[i - PRELOAD_LITE:last + 1]), LITE, on_rows(rows[i - PRELOAD:i - PRELOAD_LITE]), gap_condition(rows, i),
		PAGE % rows[i]['page'], featured(rows[i]))


def shown_condition(rows, i):
	"""Row i is shown, if it has cards, once the focus is near, or anywhere below: a row above the focus keeps its place on
	the page. (A hidden list doesn't load, so this must not depend on what the list holds.)"""
	if 'n' not in rows[i]:
		return rows[i].get('shown', 'true')
	return has_cards(rows[i]) + ('' if i < ALWAYS else ' + ' + near_condition(rows, i, len(rows)))


def after_condition(rows, i):
	"""The gap after row i (L_Gap) comes in the same frame as the row below it, not before: going down to the last row there is, Kodi scrolls to the page's
	end, and with the gap already there that is further than the row."""
	near = [near_condition(rows, i + 1, len(rows))] if ALWAYS <= i + 1 < len(rows) else []
	return ' + '.join([slot(rows[i]['conf_page'], rows[i]['n'], 'Property(after)')] + near)


def is_built(n, page):
	"""For the include of the n-th row of a page (config.PAGES): the page has that many, or it is not known. None: always."""
	before = (n - 1) // BLOCK * BLOCK
	return 'String.IsEmpty(Skin.String({0})) | Integer.IsGreater(Skin.String({0}),{1})'.format(BUILT_FOR % page, before) if before else None


LOOKS_OF_ROWS = {'L_LandscapeRow': 'L_HomeFirst', 'L_PosterRow': 'L_HomeRow'}  # what each is unless its user chose another look


def home_rows():
	"""L_HomeFirst (Continue Watching) and L_HomeRow: a row of Movies or TV Shows, as posters, wide cards or in one of the other looks (build_row_styles.py). And
	what tells which cards the focus is on, for when all rows are as they come: with other looks Kodi reads that file first, and has these from there."""
	takes = 'id', 'title', 'path', 'shown', 'up', 'down', 'back', 'passed', 'far', 'home', 'cards'
	id = '$PARAM[id]'
	out = []
	for name, usual, other, style in (('L_HomeFirst', 'L_LandscapeRow', 'L_PosterRow', 'poster'), ('L_HomeRow', 'L_PosterRow', 'L_LandscapeRow', 'wide')):
		as_ = lambda look, when, *more: '<include content="%s" condition="%s">%s</include>' % (look, escape(when), ''.join([param(k, '$PARAM[%s]' % k) for k in takes] + list(more)))
		first = [param('watched', 'true')] if name == 'L_HomeFirst' else []
		out.append('\t<include name="%s"><definition>%s%s%s</definition></include>' % (name,
			as_(usual, '!' + styles.has(id), param('tall', styles.IS_TALL)), as_(other, styles.has(id, style), param('tall', styles.IS_TALL), *first),
			as_('L_StyledRow', '%s + !%s' % (styles.has(id), styles.has(id, style)), param('after', '$PARAM[after]'))))
	out.append(styles.dims(sorted({r['id'] for p in pages() for r in p['rows'] if r['include'] == 'L_PosterRow'} | set(styles.IDS))))
	rows = [r for p in pages() for r in p['rows'] if 'n' in r]
	of = lambda look: [r for r in rows if r['include'] == look]
	moved = lambda way: ' | '.join('Container(%d).%s' % (r['id'], way) for r in rows)
	return out + [expression('L_OnPosterRow', on_rows(of('L_PosterRow'))), expression('L_OnWideRow', on_rows(of('L_LandscapeRow'))), expression('L_OnStyledRow', 'false'), expression('L_NextStyled', 'false'),
	              expression('L_Rows_next', moved('OnNext')), expression('L_Rows_prev', moved('OnPrevious')),
	              '\t<include name="L_TallRow"><height>%d</height></include>' % styles.TALL, '\t<include name="L_TallPage"><height>%d</height><itemgap>-%d</itemgap></include>' % (styles.TALL, styles.TALL_PEEK)]


def far_condition(rows, i):
	"""The focus is more than KEEP rows below."""
	return on_rows(rows[i + 1 + KEEP:])


def slot_var(p, i):
	"""A slot's path as its list sees it. The published path while the row is wanted: near the focus, or among the first
	ALWAYS of the page shown. Elsewhere what the list holds decides, because Kodi goes through every list each time Home
	opens, hidden ones too, and loads those whose path is not the one they were last loaded with: a loaded row keeps its
	path; one whose content changed meanwhile, or that was never loaded, gets none, so it keeps the cards it has, if any,
	and loads when you reach it. (Without this, coming back from the first info page of a session loaded all of the page's
	rows, and the other page's: 39 at once.) Every card says which row it is from, as the index does (lumen/rowfiles.py,
	plugin.py). The list's card comes second in the comparison: there Kodi takes the selected card, whatever number is asked
	for (GUIInfoManager.cpp STRING_IS_EQUAL)."""
	row = p['rows'][i]
	path = '$INFO[%s]' % slot(row['conf_page'], row['n'], 'Property(path)')
	same = 'String.IsEqual(%s,Container(%d).ListItem.Property(row))' % (slot(row['conf_page'], row['n'], 'Property(row)'), row['id'])
	if i < ALWAYS:
		wanted = '%s + ![%s]' % (PAGE % p['page'], far_condition(p['rows'], i))
	else:
		wanted = near_condition(p['rows'], i, i + KEEP)
	return variable('L_Slot_%s_%d' % (row['conf_page'], row['n']), (
		('%s + %s' % (has_cards(row), wanted), path), ('%s + %s' % (has_cards(row), same), path)))


def variable(name, values):
	"""A <variable>: ((condition or None, value), ...)."""
	return '\t<variable name="%s">%s</variable>' % (name, ''.join(
		'<value%s>%s</value>' % (' condition=%s' % quoteattr(cond) if cond else '', escape(value)) for cond, value in values))


def param(name, value):
	return '<param name="%s" value=%s />' % (name, quoteattr(value))


# a page that is to show only what you have, when you have none of its kind (lumen/refresh.py publish_none)
NONE = {media: '%s + !String.IsEmpty(Window(Home).Property(lumen.none.%s))' % (PAGE % page, media) for page, media in (('movies', 'movie'), ('tv', 'tv'))}


def setup_panel():
	"""What the user has to set up first (refresh.py's lumen.setup: no MDBList account yet), over the backdrop. Its texts take
	three lines, in Spanish too; as high as the panel and centred, so there is as much room above them as below."""
	setup = '[!String.IsEmpty(Window(Home).Property(lumen.setup)) + [%s]] | %s' % (' | '.join(PAGE % p['page'] for p in pages()), ' | '.join('[%s]' % at for at in NONE.values()))
	return ['\t\t<control type="group"><left>1160</left><top>130</top><visible>%s</visible><include condition="!%s">L_TabFades</include>' % (escape(setup), LITE),
	        '\t\t\t<control type="image"><width>720</width><height>152</height><texture border="32" colordiffuse="E61C1C22">lumen/panel.png</texture></control>',
	        '\t\t\t<control type="textbox"><left>36</left><width>648</width><height>152</height><aligny>center</aligny><font>L_Plot</font><textcolor>E6FFFFFF</textcolor><label>$VAR[L_HomeSetup]</label></control>',
	        '\t\t</control>']


def build():
	ps = pages()
	x = []
	w = x.append
	w('<?xml version="1.0" encoding="UTF-8"?>')
	w('<!-- GENERATED by tools/build_home.py from widgets.json. Edit the generator, not this file. -->')
	w('<window>')
	# Only pick the starting tab once per Kodi session; afterwards Kodi restores the last focused control,
	# so coming back from the show page (or any other window) lands on the card you left.
	first = 'String.IsEmpty(Window(Home).Property(lumen.started))'
	w('\t<defaultcontrol always="false">%d</defaultcontrol>' % LOST)
	start = 'String.IsEqual(Skin.String(lumen_start),tv)'  # Lumen settings > General > Start on
	music = 'String.IsEqual(Skin.String(lumen_start),music) + ' + MUSIC
	starts = ((9002, 'movies', '!%s + ![%s]' % (start, music)), (9003, 'tv', start), (9007, 'music', music))
	for _, page, on in starts:
		w('\t<onload condition="%s">SetProperty(lumen.page,%s,home)</onload>' % (escape('String.IsEmpty(Window(Home).Property(lumen.page)) + ' + on), page))
	# the Surprise tab was hidden (Lumen settings), or there is no Library tab any more, while it was the current page
	gone = '[%s + %s] | [%s + %s] | [%s + !%s] | %s' % (PAGE % 'surprise', SP_ON[1:], PAGE % 'library', LIB_ON[1:], PAGE % 'music', MUSIC, PAGE % 'downloads')  # downloads: its name before 0.25.0
	w('\t<onload condition="%s">SetFocus(9002)</onload>' % escape(gone))  # Movies' onfocus sets the page
	for tab, _, on in reversed(starts):
		w('\t<onload condition="%s">SetFocus(%d)</onload>' % (escape(first + ' + ' + on), tab))  # not by page: Kodi looks at all the conditions first
	w('\t<onload condition="%s">NotifyAll(plugin.video.lumen,dl_watch)</onload>' % escape(PAGE % 'library'))
	# Each of these that runs is sent to every control of Home (about 0.45 M instructions), at every return to it: so only when it changes something
	isnt = lambda name, value: escape('!String.IsEqual(Window(Home).Property(%s),%s)' % (name, value))
	has = lambda name: escape('!String.IsEmpty(Window(Home).Property(%s))' % name)
	w('\t<onload condition="%s">SetProperty(lumen.started,1,home)</onload>' % escape(first))
	w('\t<onload condition="!Skin.TimerIsRunning(lumen_home)">Skin.TimerStart(lumen_home)</onload>')  # it is built (build_pages.py builds_home)
	first_ = '!Skin.TimerIsRunning(lumen_home)'
	w('\t<onload condition="%s">%s</onload>' % (first_, IS_BUILT))
	for does in builds(*BUILT_PAGES):  # not while Home itself is built behind another page, which does it then (build_pages.py builds_home)
		w('\t<onload condition="%s">%s</onload>' % (escape('%s + %s + String.IsEmpty(Window(Home).Property(lumen.building))' % (first_, UPDATED)), does))
	w('\t<onload condition="%s">SetProperty(lumen.settings.under,0,home)</onload>' % isnt('lumen.settings.under', 0))
	for lite, when in ((1, LITE), (0, '!' + LITE)):  # for the login (build_pages.py login_screen)
		w('\t<onload condition="%s + %s">SetProperty(lumen.lite,%d,home)</onload>' % (escape(when), isnt('lumen.lite', lite), lite))
	# back on Home: the info pages were left, so Lumen's page history behind them goes (plugin.video.lumen lumen/nav.py)
	w('\t<onload condition="%s">ClearProperty(lumen.nav,home)</onload>' % has('lumen.nav'))
	# nor does a card there wait for its row any more; but the episode page's cast may, when that page opened over Home
	w('\t<onload condition="%s + !String.IsEqual(Window(Home).Property(lumen.nav.focus),1192)">ClearProperty(lumen.nav.focus,home)</onload>' % has('lumen.nav.focus'))
	w('\t<onload condition="%s">AlarmClock(lumen_veil,ClearProperty(lumen.mus.veil,home),00:04,silent)</onload>' % has('lumen.mus.veil'))  # should that page not come
	for action in ('SetProperty(lumen.lit,$INFO[System.CurrentControlID],home)', 'SetFocus(9016)', 'SetFocus($INFO[Window(Home).Property(lumen.lit)])', 'ClearProperty(lumen.unlit,home)'):  # Kodi's library changed meanwhile: build_pages.py lights_again()
		w('\t<onload condition="%s">%s</onload>' % (has('lumen.unlit'), action))
	w('\t<onload condition="%s">$VAR[L_Run]action=music&amp;do=page_again)</onload>' % has('lumen.mus.again'))  # from the player, opened on an album's page
	for name in ('opens', 'landed'):  # from the player (L_HomePlayed, build_records.py kept()); a page that follows has the cover that landed on it itself
		w('\t<onload condition="%s%s">ClearProperty(lumen.np.%s,home)</onload>' % (has('lumen.np.' + name), '' if name == 'opens' else ' + String.IsEmpty(Window(Home).Property(lumen.mus.veil))', name))
	w('\t<onunload condition="!String.IsEmpty(Window(Home).Property(lumen.splash))">ClearProperty(lumen.splash,home)</onunload>')
	# the picture behind the page stays while the screen of the music that plays comes over it, and goes again (build_now_playing.py at_home())
	w('\t<onunload condition="Window.Next(visualisation)">SetProperty(lumen.np.home,$VAR[L_Hero_fanart],home)</onunload>')
	w('\t<onunload condition="!Window.Next(visualisation) + %s">ClearProperty(lumen.np.home,home)</onunload>' % has('lumen.np.home'))
	w('\t<onunload condition="Player.HasMedia">Skin.TimerStart(lumen_to_video)</onunload>')  # Back returns to the video: held on, it must not stop it (Custom_1163)
	w('\t<onunload condition="%s">ClearProperty(lumen.press,home)</onunload>' % LITE)  # Includes_Lumen.xml L_Press; else L_HomeLeaves
	# to the settings and back (tools/build_pages.py: FROM_HOME)
	w('\t<onload condition="%s">ClearProperty(lumen.settings.opens,home)</onload>' % has('lumen.settings.opens'))
	w('\t<onunload condition="Window.Next(settings) + String.IsEmpty(Window(Home).Property(lumen.building))">SetProperty(lumen.settings.opens,1,home)</onunload>')
	# its picture stays there for a moment (build_pages.py dealt()). From the gear's menu the gear has noted it: Kodi looks for Container(..) in the menu for as long as that is there
	w('\t<onunload condition="!%s + Window.Next(settings) + !String.IsEqual(Window(Home).Property(lumen.settings.light),menu)">%s</onunload>' % (LITE, NOTES_ART))
	# to a film's or a show's page and back (tools/build_info_moves.py)
	w('\t<onload condition="%s">ClearProperty(lumen.info.opens,home)</onload>' % has('lumen.info.opens'))
	inc = lambda name: '<include condition="!%s">%s</include>' % (LITE, name)
	wall_inc = lambda name: '<include condition="%s">%s</include>' % (escape('!' + LITE), name)  # each view of the Library tab has its own
	w('\t<onunload condition="!Skin.HasSetting(lumen_lite) + Skin.TimerIsRunning(lumen_home)">ActivateWindow(1189)</onunload>  <!-- L_HomeLeaves: tools/build_info_moves.py leaves_by() -->')
	bare = lambda name: '<include condition="%s">%s</include>' % (escape(styles.IS_TALL), name)  # a row that takes the hero's place (build_row_styles.py)
	moves = lambda name: inc(name) + (inc(name + 'Back') if name in ('L_HomeBar', 'L_HomeClock', 'L_HomeGear') else '')  # to and from the settings, and from an info page
	w('\t' + inc('L_HomeOpens'))
	with_music = lambda name: '<include condition="%s">%s</include>' % (MUSIC, name)  # what build_music.py has of the page
	w('\t<controls>')
	w('\t\t<control type="group">  <!-- the whole page -->')
	w('\t\t%s' % inc('L_HomeOpensElse'))
	w('\t\t<include content="L_Covered">%s</include>' % (param('by', '$EXP[L_OverPage]') + param('time', '400')))
	w('\t\t<control type="group">' + moves('L_HomePicture'))
	w('\t\t<include>L_ShadedPage</include>')
	w('\t\t<!-- The hero: the title in focus (hero_vars, in Includes_LumenSlots.xml): its backdrop -->')
	w('\t\t' + inc('L_ElseArt') + inc('L_FoldDarkHome') + inc('L_PageArt') + inc('L_ListArtBack') + wall_inc('L_WallPictureBack'))
	w('\t\t<control type="group">%s%s<include content="L_Backdrop">%s</include>%s</control>' % (inc('L_HomePictureBack'), bare('L_BareFades') + with_music('L_MusicBareFades'), param('art', '$VAR[L_Hero_fanart]'), inc('L_FoldHomeArtEdge')) + inc('L_HomeShrinks'))
	w('\t\t<control type="image"><width>1920</width><height>1080</height><texture colordiffuse="99000000">lumen/white.png</texture><visible>%s</visible>%s</control>' % (escape(PAGE % 'search'), inc('L_TabFades')))
	w('\t\t</control>')
	w('\t\t' + inc('L_SunkUnder'))

	w('\t\t<!-- which file each row shows, and the rows\' titles (lumen/rowfiles.py); off the screen -->')
	w('\t\t<control type="list" id="%d"><left>-20</left><top>-20</top><width>10</width><height>10</height><orientation>horizontal</orientation>'
	  '<itemlayout width="10" height="10" /><focusedlayout width="10" height="10" />'
	  '<content sortby="playlist">$VAR[L_Rows_index]</content></control>' % INDEX)
	w('\t\t' + with_music('L_MusicIndex'))

	w('\t\t<control type="button" id="9016"><left>-20</left><top>-20</top><width>10</width><height>10</height><label /><texturefocus /><texturenofocus /></control>  <!-- build_pages.py lights_again() -->')
	w('\t\t<control type="group" id="9018"><width>1</width><height>1</height><visible>Container(%d).IsUpdating | %s| !String.IsEmpty(Window(Home).Property(lumen.unlit))</visible><animation effect="fade" start="100" end="100" time="600">Hidden</animation></control>  <!-- Kodi makes the page anew: Includes_Lumen.xml L_HeldNow -->' % (INDEX, 'Container(%d).IsUpdating ' % MUSIC_INDEX))
	w('\t\t<!-- the cursor lost its control: to the tab of this page (LOST, tools/build_home.py) -->')
	w('\t\t<control type="button" id="%d"><left>-20</left><top>-20</top><width>10</width><height>10</height><label /><texturefocus /><texturenofocus />'
	  '<animation effect="fade" start="100" end="100" time="0">Focus</animation>' % LOST)
	tabs = [(9001, PAGE % 'search'), (9003, PAGE % 'tv'), (9004, PAGE % 'library' + ' + ' + LIB_ON), (9005, PAGE % 'surprise' + ' + ' + SP_ON), (9007, PAGE % 'music' + ' + ' + MUSIC)]
	tabs.append((9002, ' + '.join('![%s]' % on for _, on in tabs)))
	for tab, on in tabs:
		w('\t\t\t<onfocus condition="%s">SetFocus(%d)</onfocus>' % (escape(on), tab))
	w('\t\t</control>')

	goes = lambda name: '<include condition="%s">%s</include>' % (escape('!' + LITE + ' + ' + MUSIC), name)  # as a page of music opens over it, and closes (build_records.py at_home())
	w('\t\t' + goes('L_RecHomeReady'))
	w('\t\t<control type="group">' + moves('L_HomeBar') + goes('L_RecHomeFades') + inc('L_HomePlayedBar'))
	w('\t\t<include>L_HomeBarGlass</include>')
	w('\t\t</control>')

	w('\t\t<control type="group">' + goes('L_RecHomeGoes') + inc('L_HomePlayed'))
	w('\t\t<control type="group">' + moves('L_HomeWords') + bare('L_BareFades'))
	# the last one first: each looks at how the next was on the frame before
	for media, built in BUILT.items():
		for n, when in reversed(list(zip(built, ['!Container(%d).IsUpdating' % SURPRISE[media]] + ['Control.IsVisible(%d)' % b for b in built]))):
			w('\t\t<control type="group" id="%d"><visible>%s</visible></control>' % (n, when))
	w('\t\t<!-- its logo, facts and plot; on the Surprise page lower (LOWER), below its Movies / TV Shows tabs. In Lite one for all the pages, else one for each (tab_moves) -->')
	w('\t\t<control type="group">')
	w('\t\t\t<animation effect="slide" end="0,%d" time="%d" condition="%s">Conditional</animation>' % (LOWER, INSTANT, escape(PAGE % 'surprise')))
	w('\t\t\t' + inc('L_BackHero') + '<include condition="%s">L_MusicBareFades</include>' % escape('%s + Skin.HasSetting(lumen_music)' % LITE))  # else the music has its own, which does that itself
	hero_text = lambda of, more, on: '<include content="L_HeroText"%s>%s</include>' % (on, ''.join(
		[param(n, '$VAR[L_Hero_%s%s]' % (of, n)) for n in ('logo', 'name', 'translated', 'meta', 'plot', 'scrolled')] + [param('rest', '$EXP[L_Rest]'), param('home', 'true')] + more))
	w('\t\t\t' + hero_text('', [], ' condition="%s"' % LITE))
	w('\t\t</control>')
	for page in [p for p in ORDER if p in HERO_IDS and p != 'music']:
		on = '!' + LITE
		w('\t\t<control type="group">' + layer(page, 0))
		if page == 'surprise':
			w('\t\t\t<top>%d</top>' % LOWER)
		tabs_ = lambda name, media, delay: '<include content="L_Tab%s_%s" condition="!%s">%s</include>' % (name, media, LITE, param('delay', str(delay)))
		for media, name in PICKS_HERO.items() if page == 'surprise' else ((None, page),):
			if media:
				w('\t\t\t<control type="group"><visible>%s</visible>%s' % (ON_PICKS[media], tabs_('Picks', media, TAB_IN)))
			only = '<visible>%s</visible>%s' % (escape(SEARCHED), inc('L_TabFades')) if page == 'search' else ''
			w('\t\t\t<control type="group">%s%s%s</control>' % (tabs_('Rolls', media, 0) if media else only, inc('L_BackHero'), hero_text(name + '_', [param('ids', str(HERO_IDS[name]))], ' condition="%s"' % escape(on))))
			if media:
				w('\t\t\t</control>')
		w('\t\t</control>')
	w('\t\t' + with_music('L_MusicHero') + with_music('L_FindHero'))
	w('\t\t<control type="group">' + inc('L_HomeBarBack'))
	x.extend(setup_panel())
	w('\t\t</control>')
	w('\t\t</control>')

	w('\t\t<control type="group">' + moves('L_HomeRows'))
	for p in ps:
		rows = p['rows']
		w('\t\t<!-- Page: %s -->' % p['page'])
		w('\t\t<control type="group">')
		w('\t\t\t' + layer(p['page'], 2))
		w('\t\t\t<control type="group">' + ('<visible>%s</visible>%s' % (escape(SEARCHED), inc('L_TabFades')) if p['page'] == 'search' else ''))
		w('\t\t\t\t<top>%d</top>' % ROWS_TOP)
		tall = bare('L_TallPage') if 'n' in rows[0] else ''
		if tall:
			w('\t\t\t\t' + bare('L_BareLift'))
		w('\t\t\t\t<control type="grouplist" id="%d">' % p['group'])
		w('\t\t\t\t\t<width>1920</width>' + tall)  # of two heights Kodi takes the first
		w('\t\t\t\t\t<height>%d</height>' % (ROW_HEIGHT + PEEK))
		w('\t\t\t\t\t<itemgap>%d</itemgap>' % -PEEK)
		w('\t\t\t\t\t<include content="L_Scroll"><param name="time" value="250" /></include>')  # Lite: quicker
		w('\t\t\t\t\t<orientation>vertical</orientation>')
		if p['page'] == 'search':
			w('\t\t\t\t\t<include>L_SearchRows</include>')
		for i, r in enumerate(rows) if p['page'] != 'search' else ():
			up = str(p['tab']) if i == 0 else str(rows[i - 1]['id'])
			down = str(rows[i + 1]['id']) if i + 1 < len(rows) else 'noop'
			when = is_built(r['n'], r['conf_page']) if 'n' in r else None
			w('\t\t\t\t\t<include content="%s"%s>' % (LOOKS_OF_ROWS[r['include']] if 'n' in r else r['include'], ' condition="%s"' % escape(when) if when else ''))
			for k, v in (('id', str(r['id'])), ('title', r['title']), ('path', r['path']), ('shown', shown_condition(rows, i)), ('up', up), ('down', down), ('back', 'SetFocus(%d)' % p['tab']), ('passed', on_rows(rows[i + 1:])), ('far', r.get('far') or far_condition(rows, i)), ('search', r.get('search', 'false')), ('home', 'true'), ('cards', has_cards(r) if 'n' in r else 'true'), *([('after', after_condition(rows, i))] if 'n' in r else [])):
				w('\t\t\t\t\t\t%s' % param(k, v))
			w('\t\t\t\t\t</include>')
		w('\t\t\t\t</control>')
		w('\t\t\t</control>')
		w('\t\t</control>')

	w('\t\t' + search_start())
	w('\t\t' + with_music('L_MusicPage'))
	w('\t\t<!-- Page: surprise -->')
	w('\t\t<control type="group">')
	w('\t\t\t<include>L_SurpriseBody</include>')
	w('\t\t</control>')

	w('\t\t<!-- Page: library (build_library_tab.py): the Overview, and its sections in the view that the settings say -->')
	w('\t\t<control type="group">')
	w('\t\t\t<include>L_LibraryOverview</include>')
	for on, name in library.VIEWS:
		w('\t\t\t<include condition="%s">%s</include>' % (escape(on), name))
	w('\t\t\t<include condition="!Skin.HasSetting(lumen_lite)">L_OverTrip</include>')
	w('\t\t</control>')

	# one ring for all the rows, over them (L_GlideRing): the focused row is always at the same place
	w('\t\t<!-- the ring -->')
	w('\t\t<control type="group">' + inc('L_RingBack') + inc('L_RingWay'))  # from a row to one of another look: build_ring_way.py
	w('\t\t<control type="group">' + inc('L_WayHides'))
	wide = ' | '.join(['$EXP[L_OnWideRow]'] + ['[%s + Integer.IsGreater(Container(%d).NumItems,0)]' % (on_rows([r]), r['id'])  # a search still running: no cards yet
	                  for p in ps for r in p['rows'] if 'n' not in r])
	posters = '$EXP[L_OnPosterRow]'
	every = [r for p in ps for r in p['rows'] if 'n' not in r]
	for name, shown, sort in (('L_GlidePosters', posters, ('L_PosterRow',)), ('L_GlideWide', wide, ('L_LandscapeRow',))):
		others = [r['id'] for r in every if r['include'] in sort]  # posters: only in the rows of Movies and TV Shows
		turned = around(*others) if others else {}
		turned = dict(set={'L_GlidePosters': '1102', 'L_GlideWide': '1101'}[name], **{k: ' | '.join(filter(None, ('$EXP[L_Rows_%s]' % k, turned.get(k)))) for k in ('next', 'prev')})
		w('\t\t<include content="%s">%s%s%s</include>' % (name, param('top', str(ROWS_TOP + 40)), param('shown', shown), ''.join(
			param(k, v) for k, v in turned.items())))
	w('\t\t<include condition="%s">L_StyledRings</include>' % escape(styles.STYLED))
	w('\t\t' + with_music('L_MusicRings'))
	w('\t\t</control>' + inc('L_RingWayWas'))
	w('\t\t</control>')
	w('\t\t</control>')
	w('\t\t' + inc('L_CardsBack') + inc('L_HomeUnder') + inc('L_RollBack') + inc('L_OverBack') + wall_inc('L_WallBack'))
	w('\t\t</control>')

	w('\t\t<control type="group">' + goes('L_RecHomeFades') + inc('L_HomePlayedBar') + '<include>L_HomeTopBar</include></control>')
	w('\t\t' + goes('L_RecHomeKept'))
	w('\t\t' + inc('L_Sunk'))
	w('\t\t' + inc('L_FilmLeft') + inc('L_ShowLeft') + inc('L_SomeoneLeft'))
	w('\t\t</control>')
	x.extend(start_picture())
	w('\t</controls>')
	w('</window>')
	return '\n'.join(x) + '\n'




# ---- top bar ----------------------------------------------------------------------------------------
# Everything that animates here stays "visible" and fades/slides with Conditional animations instead:
# Kodi frees a hidden control's textures and reloads them when it reappears, so pieces sharing one shape
# would pop in at different times.

SEARCH = 'Control.HasFocus(9001)'
NOT_SEARCH = '!Control.HasFocus(9001)'
DARK = 'FF141418'


# Instant animations take 1 ms, never 0: a 0 ms Conditional animation whose condition is false keeps Kodi redrawing the
# whole window every frame (Home at rest: about 180 redraws a second, 1 with 1 ms; the box drew it at 30 fps nonstop)
INSTANT = 1


def fade_out(condition, time=150):
	return '<animation effect="fade" start="100" end="0" time="%d" condition="%s">Conditional</animation>' % (time, escape(condition))


def gives_way(condition, time=220):
	"""A fade out while the condition holds, and in again, both at the pace of the light that comes or goes meanwhile (tab_step). As one animation
	Kodi would play the way back backwards, slow at first: a tab's text stayed dark after its light had left."""
	return tab_step(condition, '0', time, 'fade', at_rest='100')


PLAYS = 'Player.HasAudio'
GEAR, GEAR_X = 9010, 1816
PLAYING, PLAYING_X, PLAYING_W = 9011, 1368, 276  # what plays, beside the tabs with Music (build_music.py pill)
ON = 'Control.HasFocus(%d)'
GLIDE = 220  # ms from tab to tab
DOWN = 'lumen.light.down.%d'  # Home's property: the focus left that one of the two downwards, so its light goes out where it is


def went_down(id):
	return '!String.IsEmpty(Window(Home).Property(%s))' % (DOWN % id)


def leaves_down(id):
	"""For the button: Down says so, before the focus goes; the next visit, or Left and Right, take it back."""
	clear = 'ClearProperty(%s,home)' % (DOWN % id)
	return '<onfocus>%s</onfocus><onleft>%s</onleft><onright>%s</onright><ondown>SetProperty(%s,1,home)</ondown>' % (clear, clear, clear, DOWN % id)


def fade_step(condition, start, end, time, delay=0):
	return '<animation effect="fade" start="%d" end="%d"%s time="%d" tween="cubic" easing="out" reversible="false" condition="%s">Conditional</animation>' % (
		start, end, ' delay="%d"' % delay if delay else '', time, escape(condition))


def hands_over(id):
	"""The light that glides, at the settings icon or at what plays: from when it has arrived these have one of their own (rests), as they move
	with other things than the tabs. If the focus goes down it doesn't come back into sight on its way to the tabs."""
	on = ON % id
	return fade_step(on, 100, 0, 1, GLIDE) + fade_step('!%s + %s' % (on, went_down(id)), 0, 100, 1, GLIDE)


def rests(id):
	"""That light of their own: there as the other has arrived, gone as it sets off again. Down: it fades where it is."""
	on = ON % id
	return fade_step(on, 0, 100, 1, GLIDE) + fade_step('!%s + !%s' % (on, went_down(id)), 100, 0, 1) + fade_step('!%s + %s' % (on, went_down(id)), 100, 0, GLIDE)


def image(left, top, width, height, texture, color='FFFFFFFF', extra='', border=None):
	b = ' border="%d"' % border if border else ''
	return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
	        '<texture%s colordiffuse="%s">lumen/%s</texture>%s</control>' % (left, top, width, height, b, color, texture, extra))


def into(page, rows):
	"""Click / Down on a top tab: into its page (Surprise: the selected Movies / TV Shows tab; Library: where what it shows begins; OK there leads from a
	section back to the Overview first)."""
	if page == 'library':
		back = '%s + !%s' % (library.HAS_OVER, library.OVER)
		return '<onclick condition="%s">SetProperty(lumen.over.soft,1,home)</onclick><onclick condition="%s">ClearProperty(lumen.lib.in,home)</onclick>' % (escape(back), escape(back)) + ''.join(
			'<onclick condition="%s">SetFocus(%d)</onclick>' % (escape('%s + ![%s]' % (on, back)), id) for id, on in library.INTO) + ''.join(
			'<ondown condition="%s">%d</ondown>' % (escape(on), id) for id, on in library.INTO)
	if page == 'music':
		return ''.join('<onclick condition="%s">SetFocus(%d)</onclick><ondown condition="%s">%d</ondown>' % (on, id, on, id) for id, on in ((MUSIC_EMPTY, MUSIC_NONE), (rows, '!' + MUSIC_NONE)))
	if page != 'surprise':
		return '<onclick>SetFocus(%d)</onclick><ondown>%d</ondown>' % (rows, rows)
	tv = escape('String.IsEqual(Window(Home).Property(lumen.rnd.media),tv)')
	return ('<onclick condition="%s">SetFocus(1722)</onclick><onclick condition="!%s">SetFocus(1721)</onclick>'
	        '<ondown condition="%s">1722</ondown><ondown condition="!%s">1721</ondown>' % (tv, tv, tv, tv))


def lite_snap(lines):
	"""Lite mode: the top bar's moves happen at once (the tab highlight jumps to the new tab, the search field opens
	and closes, pieces fade): each timed Conditional animation is written twice, as it is for Standard and instant
	(INSTANT) for Lite. Not to save work: it makes Lite feel quicker. (Conditional animations follow their condition
	live; only window-level ones need an include condition.)"""
	anim = re.compile(r'<animation ([^>]*?)time="(\d+)"([^>]*?)condition="([^"]*)">Conditional</animation>')

	def both(m):
		before, time, after, cond = m.groups()
		late = re.compile(r' ?delay="\d+"')
		if int(time) <= INSTANT and not late.search(before + after):  # already instant
			return m.group(0)
		regular = '<animation %stime="%s"%scondition="[%s] + !%s">Conditional</animation>' % (before, time, after, cond, LITE)
		lite = '<animation %stime="%d"%scondition="[%s] + %s">Conditional</animation>' % (late.sub('', before), INSTANT, late.sub('', after), cond, LITE)
		return regular + lite
	return [anim.sub(both, line) for line in lines]


def top_bar_background(bar=PLAIN):
	"""Pill behind search + tabs: a slice of the backdrop, blurred beforehand (lumen/bar.py), with a thin edge. While search is focused its left end is further
	left, and that is all that changes: from its round left end on the pill stays as it is, nothing of it fades. What opens between the two is the slice
	again, from beside the end: one half begins there at the end that has moved, the other, mirrored, where the end was, so they go on in the same colours at
	both places and in the middle. Each half is drawn together to nothing while search is closed. It is few px of the slice, stretched: more of them would
	be a line in other colours as it is nearly closed. With search closed the pill is one piece: where parts lie over each other there
	would be a line as it fades with the page. What lies over something else is opaque, but the edge,
	whose pieces only touch."""
	gx, gy, gw, gh = bar.glass
	r = gh // 2
	travel = gx - GLASS_WIDE[0]
	grey, line = 'FF2B2B30', '2EFFFFFF'
	goes = tab_step(SEARCH, '%d,0' % -travel, 280)
	grows = lambda x, full='100': tab_step(NOT_SEARCH, '0,100', 280, 'zoom', ' center="%d,72"' % x, full + ',100')
	wide = '%g' % (travel * 50 / BAR_BESIDE)  # %: each half, of what it is drawn from
	# one piece or in parts, changed in one frame, as they look the same (1 ms: Kodi leaves out the delay of what takes none)
	whole = fade_step(SEARCH, 100, 0, 0) + fade_step(NOT_SEARCH, 0, 100, 1, 280)
	parts = fade_step(SEARCH, 0, 100, 0) + fade_step(NOT_SEARCH, 100, 0, 1, 280)
	out = []
	for k, shown in hidden_count():
		# k hidden tabs: the bar starts k tab widths further right (the masks are cut from the left, so the blurred slice
		# keeps its place over the backdrop); only one of the three groups is ever visible
		left, at = gx + DL_GAP * k, gx + DL_GAP * k + r  # the pill's left side, and where its round end is over
		def glass(x, part, more='', flip=''):
			one = lambda how: (('\t\t\t<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>' + how +
			        '<texture background="true"%s diffuse="lumen/bar_%s%s%s.png">$VAR[L_Hero_bar]</texture><include condition="%s">L_BareFades</include>%s%s</control>') % (
			        x, gy, gw, gh, flip, part, bar.name, k or '', escape(styles.IS_TALL), '<include>L_MusicBareFades</include>' if bar is WITH_MUSIC else '', more))
			return one('<include content="L_FadeTime"><param name="time" value="300" /></include>') + (one('<include>L_HeldNow</include>') if part in ('mask', 'body', 'end') else '')
		first, last = left - travel + r, gx + gw - r  # where the opened part begins, and the pill's right end
		out += ['\t\t<!-- Top bar pill (%d hidden tabs) -->' % k, '\t\t<control type="group"><visible>%s</visible>%s' % (escape(shown), whole),
			'\t\t\t' + image(left, gy, gx + gw - left, gh, 'bar_pill.png', grey, border=r), glass(gx, 'mask'), '\t\t\t' + image(left, gy, gx + gw - left, gh, 'bar_edge.png', line, border=r),
			'\t\t</control>', '\t\t<control type="group"><visible>%s</visible>%s' % (escape(shown), parts),
			'\t\t\t' + image(first - 4, gy, travel + 8, gh, 'white.png', grey, grows(at)),
			glass(gx - travel, 'beside', tab_step(NOT_SEARCH, '%d,0' % travel, 280) + grows(first, wide)), glass(2 * at - gx - gw, 'beside', grows(at, wide), ' flipx="true"'),
			'\t\t\t' + image(left, gy, r, gh, 'bar_cap_l.png', grey, goes), glass(gx, 'end', goes),
			'\t\t\t' + image(at, gy, last - at, gh, 'white.png', grey), '\t\t\t' + image(last, gy, r, gh, 'bar_cap_r.png', grey), glass(gx, 'body'),
			'\t\t\t' + image(left, gy, r, gh, 'bar_edge_l.png', line, goes), '\t\t\t' + image(last, gy, r, gh, 'bar_edge_r.png', line)]
		for y in (gy, gy + gh - 2):
			out += ['\t\t\t' + image(at, y, last - at, 2, 'white.png', line), '\t\t\t' + image(first, y, travel, 2, 'white.png', line, grows(at))]
		out.append('\t\t</control>')
	return out


DL_GAP = 76  # an icon tab's width + gap
SP_ON = '!Skin.HasSetting(lumen_no_surprise)'  # Lumen settings > Home > Surprise > Show the Surprise tab
HIDEABLE = (('library', LIB_ON), ('surprise', SP_ON))  # icon tabs that can be hidden; the tabs after them slide over


def tab_on(page):
	return dict(HIDEABLE).get(page)


def hidden_count():
	"""[(k, condition)]: exactly k of the hideable tabs are hidden."""
	(_, a), (_, b) = HIDEABLE
	return [(0, '%s + %s' % (a, b)), (1, '[%s + %s] | [%s + %s]' % (a, b[1:], a[1:], b)), (2, '%s + %s' % (a[1:], b[1:]))]


def hidden_after(page):
	"""Conditions (shown) of the hideable tabs right of `page` ('search' is left of every tab)."""
	names = ['search'] + [t[4] for t in WITH_MUSIC.tabs]
	return [on for name, on in HIDEABLE if names.index(page) < names.index(name)]


def shift_right(page, time=INSTANT):
	"""The bar shrinks from the left when tabs are hidden: whatever is left of a hidden tab moves right one tab
	width (one animation per hidden tab; Kodi adds them up). Tabs right of it keep their place."""
	return ''.join('<animation effect="slide" end="%d,0" time="%d" tween="cubic" easing="out" condition="%s">Conditional</animation>' % (
		DL_GAP, time, escape(on[1:])) for on in hidden_after(page))


def tab_highlight(bar=PLAIN):
	"""One highlight sliding between the tabs, made of three pieces that never overlap (overlapping
	translucent pieces look darker/brighter than the rest while fading): left cap and right cap slide with
	the tabs' edges; the middle bar slides with the left cap and stretches between them.
	Drawn at the first tab, then chained: step i moves it from tab i-1 to tab i and stays applied for every tab
	from i on, so going to a neighbouring tab runs exactly one step (two zooms running at once, one reversing,
	multiply and throw the middle bar off). Kodi applies the last listed animation first, so the steps are
	listed last-to-first.
	The white one also goes on to the settings icon, past the clock, and back, and with Music to what plays on its way there. Those have the
	focus only with the last tab's page, so it goes from that tab, whatever the page."""
	return marks(bar, False) + marks(bar, True)


def stands(page):
	"""The highlight is at this page's tab: on the search page it stays, faded out, at the one that you came from."""
	return '%s | [%s + String.IsEqual(Window(Home).Property(lumen.query.from),%s)]' % (PAGE % page, PAGE % 'search', page)


def marks(bar, white):
	r, TABS = 32, bar.tabs
	aside = [PLAYING, GEAR] if bar is WITH_MUSIC else [GEAR]
	off_tabs = ''.join(' | ' + ON % id for id in aside) if white else ''
	on_tabs = ''.join(' + !' + ON % id for id in aside) if white else ''
	anim = lambda effect, to, cond, more='', rest='0,0': tab_step(cond, to, GLIDE, effect, more, rest)
	ways = []  # (x, width, x, width, when): one after the other, or in place of each other
	for i in range(1, len(TABS)):
		(_, xa, wa, _, _, _), (_, xb, wb, _, _, _) = TABS[i - 1], TABS[i]
		ways.append((xa, wa, xb, wb, ' | '.join(stands(t[4]) for t in TABS[i:]) + off_tabs))
	if white:
		last, gear, on = TABS[-1][1:3], (GEAR_X, 2 * r), ON % GEAR
		if bar is WITH_MUSIC:
			playing = PLAYING_X, PLAYING_W
			ways += [(*last, *playing, '%s | [%s + %s]' % (ON % PLAYING, on, PLAYS)), (*playing, *gear, '%s + %s' % (on, PLAYS)), (*last, *gear, '%s + !%s' % (on, PLAYS))]
		else:
			ways.append((*last, *gear, on))
	left = ''.join(anim('slide', '%d,0' % (xb - xa), cond) for xa, wa, xb, wb, cond in reversed(ways))
	right = ''.join(anim('slide', '%d,0' % ((xb + wb) - (xa + wa)), cond) for xa, wa, xb, wb, cond in reversed(ways))
	(_, x1, w1, _, _, _) = TABS[0]
	# Middle bar: a 1 px sliver at the left cap's inner edge while on an icon tab (2r wide: the caps alone make the
	# circle), that slides with the left cap and stretches horizontally to fill the text tabs: zoomed about its own
	# left edge, then slid (slides listed before zooms), so it moves as one piece with the caps. The sliver lies over the right cap, which
	# shows as a line while the light fades: at rest on an icon tab it isn't there. On the way it is, or a gap opens for a frame as Kodi rounds
	zooms = []
	for _, wa, _, wb, cond in ways:
		wa, wb = (max(1, w - 2 * r) for w in (wa, wb))
		if wa != wb:
			end = ('%.3f' % (wb * 100.0 / wa)).rstrip('0').rstrip('.')
			zooms.append(anim('zoom', end + ',100', cond, ' center="%d,72"' % (x1 + r), '100,100'))
	wide = ' | '.join(stands(t[4]) for t in TABS if t[2] > 2 * r) + off_tabs
	middle = left + ''.join(zooms) + fade_step('![%s]' % wide, 100, 0, 1, GLIDE)
	# position follows the page (set when a tab gets focus), not the focus itself, so leaving the
	# tabs (down into the rows, or to search) fades the pill out in place instead of sliding it back
	name, hidden, color = ('focused', ' + '.join(['!ControlGroup(9000).HasFocus()', *('!' + ON % id for id in aside)]), 'lumen_focus') if white else (
		# on the settings icon the bar has none: the light has gone there
		'current page', 'ControlGroup(9000).HasFocus() | %s | Control.HasFocus(9010) | String.IsEqual(Window(Home).Property(lumen.page),search)' % SEARCH, 'FF4A4A52')
	names = [t[4] for t in TABS]
	shifts = ''
	for page, on in HIDEABLE:  # on a tab left of a hidden one: that tab moved right
		earlier = ' | '.join(stands(n) for n in names[:names.index(page)])
		if earlier:
			shifts += tab_step('%s + [%s]%s' % (on[1:], earlier, on_tabs), '%d,0' % DL_GAP, GLIDE)
	return ['\t\t\t<!-- Tab highlight: %s -->' % name,
		'\t\t\t<control type="group">%s' % gives_way(hidden),
		'\t\t\t<control type="group">' + (''.join(hands_over(id) for id in aside) if white else '') + shifts,
		'\t\t\t\t' + image(x1, 40, r, 64, 'pill_l.png', color, left),
		'\t\t\t\t' + image(x1 + r, 40, 1, 64, 'white.png', color, middle),
		'\t\t\t\t' + image(x1 + w1 - r, 40, r, 64, 'pill_r.png', color, right),
		'\t\t\t</control>',
		'\t\t\t</control>']


def top_bar(moves, bar=PLAIN):
	TABS, sx = bar.tabs, bar.search
	out = ['\t\t<!-- Top bar: search field that expands left, tabs, clock + settings -->',
	       '\t\t<control type="group" id="8999">']
	w = lambda line: out.append('\t\t\t' + line)
	if bar is WITH_MUSIC:
		w('<include>L_MusicPillUnder</include>')  # the light goes over it
	w('<control type="group">' + moves('L_HomeBar'))
	w('<control type="group">%s<!-- search: moves right with the bar while tabs are hidden -->' % shift_right('search'))
	# collapsed search icon (+ faint pill while results are shown)
	w(image(sx, 40, 64, 64, 'tab_pill.png', '2EFFFFFF', '<visible>%s + !Control.HasFocus(9010) + String.IsEqual(Window(Home).Property(lumen.page),search)</visible>' % NOT_SEARCH, border=32))
	w(image(sx + 14, 54, 36, 36, 'icon_search.png', 'D9FFFFFF', fade_out(SEARCH, 120)))
	# expanded field: right cap stays, middle stretches left, left cap (with icon) slides out
	end = sx + 32  # of its middle, which is 152 to there
	travel = end - 152
	# all three pieces fade with identical timing, otherwise one of them shows up before the others
	collapse = lambda: fade_out(NOT_SEARCH, 200)
	w(image(end, 40, 32, 64, 'pill_r.png', 'FFFFFFFF', collapse()))
	w(image(152, 40, travel, 64, 'white.png', 'FFFFFFFF',
	        tab_step(NOT_SEARCH, '0,100', 280, 'zoom', ' center="%d,72"' % end, '100,100') + collapse()))
	w('<control type="group">')
	w('\t' + tab_step(NOT_SEARCH, '%d,0' % travel, 280) + collapse())
	w('\t' + image(120, 40, 32, 64, 'pill_l.png'))
	w('\t' + image(140, 54, 36, 36, 'icon_search.png', DARK))
	w('</control>')
	w('<control type="label"><left>190</left><top>40</top><width>%d</width><height>64</height><aligny>center</aligny>'
	  '<font>L_Menu</font><textcolor>%s</textcolor><label>$VAR[L_SearchLabel]</label><visible>!String.IsEqual(Window(Home).Property(lumen.typing),1)</visible>%s</control>' % (sx - 176, DARK, fade_out(NOT_SEARCH, 120)))
	w('<control type="button" id="9001"><left>%d</left><top>40</top><width>64</width><height>64</height><label /><texturefocus /><texturenofocus />' % sx)
	# from a tab: a new search, on a page of its own, and the keyboard opens. From below, or back to Home, the page is there already
	keeps = 'SetProperty(%s,$ESCVAR[L_Hero_bar],home)' % BAR_KEPT
	new = [keeps, 'SetProperty(lumen.query.from,$INFO[Window(Home).Property(lumen.page)],home)', *('ClearProperty(lumen.%s,home)' % name for name in ('query', 'query_raw', 'query.mine', *('find.' + f[0] for f in FINDS))),
		'SetProperty(lumen.page,search,home)', '$VAR[L_Run]action=prompt&auto=1)']
	for action in new:
		w('\t<onfocus condition="!%s">%s</onfocus>' % (PAGE % 'search', escape(action)))
	w('\t<onclick condition="%s">%s</onclick><onclick>$VAR[L_Run]action=prompt)</onclick>' % (escape(SEARCHED), escape(keeps)))
	w('\t<onright condition="%s">9004</onright><onright condition="%s">9005</onright><onright condition="%s">9002</onright>'
	  '<onback>9002</onback>%s' % (escape(LIB_ON), escape('%s + %s' % (LIB_ON[1:], SP_ON)),
	  escape('%s + %s' % (LIB_ON[1:], SP_ON[1:])), into_search(bar)))  # right: first visible tab; back: to Movies
	w('</control>')
	w('</control>')  # search group
	out.extend(tab_highlight(bar))
	# tabs: invisible buttons for focus; labels drawn separately so white/dark text can crossfade
	(_, x1, w1, _, _, _), (_, x2, _, _, _, _) = TABS[:2]
	w('<control type="grouplist" id="9000"><left>%d</left><top>40</top><width>%d</width><height>64</height>'
	  '<orientation>horizontal</orientation><itemgap>%d</itemgap><onleft>9001</onleft>%s' % (x1, TABS[-1][1] + TABS[-1][2] - x1 + 260, x2 - x1 - w1, '<onright condition="%s">9011</onright><onright condition="!%s">9010</onright>' % (PLAYS, PLAYS) if bar is WITH_MUSIC else '<onright>9010</onright>'))
	for tid, _, width, label, page, rows in TABS:
		live = ('<visible>%s</visible>' % tab_on(page)) if tab_on(page) else ''
		if page == 'library':
			live += '<onfocus>NotifyAll(plugin.video.lumen,dl_watch)</onfocus>'
		if page == 'surprise':  # a fresh roll per Kodi session (nothing is picked before you come here), kept until Roll again
			for media, on in ON_PICKS.items():  # those of its other tab: Timers.xml lumen_picks
				live += ('<onfocus condition="%s + [String.IsEmpty(Window(Home).Property(lumen.rnd.%s)) | $EXP[L_SurpriseNone]]">'
				         'SetProperty(lumen.rnd.%s,$INFO[System.Time(hh:mm:ss)],home)</onfocus>' % (on, media, media))
		n, first = ORDER.index(page), ''
		if page == 'library':  # from another page: to the Overview
			first = '<onfocus condition="!%s">ClearProperty(lumen.lib.in,home)</onfocus>' % (PAGE % page)
		if page == 'surprise':  # before lumen.page is this one
			first = ''.join('<onfocus condition="%s">SetProperty(lumen.rnd.way,%s,home)</onfocus>' % (' | '.join(PAGE % p for p in there), way)
			                for way, there in (('right', ORDER[:n]), ('left', ORDER[n + 1:])))
		w(('\t<control type="button" id="%d"><width>%d</width><height>64</height><label /><texturefocus /><texturenofocus />%s'
		   '<onfocus>SetProperty(lumen.page,%s,home)</onfocus>' % (tid, width, first, page)) + live +
		  into(page, rows) + '</control>')
	w('</control>')
	for tid, left, width, label, page, _ in TABS:
		for color, hidden in (('E6FFFFFF', 'Control.HasFocus(%d)' % tid), (DARK, '!Control.HasFocus(%d)' % tid)):
			if label.endswith('.png'):  # icon tab, drawn like the search icon
				only = ('<visible>%s</visible>' % tab_on(page) if tab_on(page) else '') + shift_right(page)
				w(image(left + (width - 36) // 2, 54, 36, 36, label, color,
				        gives_way(hidden) + only))
				continue
			w('<control type="label"><left>%d</left><top>40</top><width>%d</width><height>64</height><align>center</align><aligny>center</aligny>'
			  '<font>L_Menu</font><textcolor>%s</textcolor><label>%s</label>%s%s</control>' % (left, width, color, label,
			  gives_way(hidden), shift_right(page)))
	w('</control>')
	w('<control type="label">' + moves('L_HomeClock') + '<left>1430</left><top>40</top><width>350</width><height>64</height><align>right</align><aligny>center</aligny>'
	  '<font>L_Clock</font><textcolor>B3FFFFFF</textcolor><label>$INFO[System.Time]</label>'
	  '<visible>!Skin.HasSetting(lumen_no_clock)</visible></control>')  # Lumen settings > Appearance > Show clock
	# the gear: white, dark as the light comes, then with a light of its own. Its pictures are one line (build_info_moves.py leaves it out)
	at = GEAR_X, 40, 64, 64
	on = ON % GEAR
	w('<control type="group">' + moves('L_HomeGear') + image(*at, 'gear_nf.png', extra=gives_way(on)) + image(*at, 'gear_ink.png', extra=gives_way('!' + on)) + image(*at, 'gear_fo.png', extra=rests(GEAR)) + '</control>')
	w('<control type="button" id="9010"><left>1816</left><top>40</top><width>64</width><height>64</height><label /><texturefocus /><texturenofocus />'
	  '<onclick condition="!' + LITE + '">' + NOTES_ART + '</onclick><onclick>ActivateWindow(1103)</onclick>%s%s<onleft>%d</onleft>' % (leaves_down(GEAR), '<onleft condition="%s">9011</onleft>' % PLAYS if bar is WITH_MUSIC else '', TABS[-1][0]))
	for page, rows in (('movies', 1100), ('tv', 1200), ('surprise', 1721), ('search', 1300), *([('music', MUSIC_ROWS)] if bar is WITH_MUSIC else [])):
		on = 'String.IsEqual(Window(Home).Property(lumen.page),%s)' % page
		if page == 'surprise':  # land on the selected Movies / TV Shows tab
			tv = 'String.IsEqual(Window(Home).Property(lumen.rnd.media),tv)'
			w('\t<ondown condition="%s + %s">1722</ondown>' % (on, tv))
			on += ' + !' + tv
		if page == 'search':
			w('\t<ondown condition="%s + %s">%d</ondown>' % (on, escape('![%s] + %s' % (SEARCHED, HAS_RECENT)), RECENTS))
			on += ' + ' + escape(SEARCHED)
		w('\t<ondown condition="%s">%d</ondown>' % (on, rows))
	for id, on in library.INTO:
		w('\t<ondown condition="%s">%d</ondown>' % (escape('%s + %s' % (PAGE % 'library', on)), id))
	w('</control>')
	if bar is WITH_MUSIC:
		w('<include>L_MusicPill</include>')
	out.append('\t\t</control>')
	return out


def bars(bar):
	"""Includes_LumenTopBar.xml, or ...Music.xml: the bar at the top of Home."""
	inc = lambda name: '<include condition="!%s">%s</include>' % (LITE, name)
	moves = lambda name: inc(name) + inc(name + 'Back')  # to and from the settings, and from an info page
	return '\n'.join(['<?xml version="1.0" encoding="UTF-8"?>', '<!-- GENERATED by tools/build_home.py: the bar at the top of Home -->', '<includes>', '\t<include name="L_HomeBarGlass">',
		*lite_snap(top_bar_background(bar)), '\t</include>', '\t<include name="L_HomeTopBar">', *lite_snap(top_bar(moves, bar)), '\t</include>', *typed(bar), '</includes>']) + '\n'




# without its rows for a moment, the page is at its top again: a new search isn't seen from the row that you were on in the last one (actions.prompt())
TURNED = 'String.IsEmpty(Window(Home).Property(lumen.query.turns))'


def recents(id, *more, does):
	"""What was looked for lately, as buttons in a row, and one to forget it all. does: what a press on number n does."""
	from build_dialogs import pill_button, E
	buttons = [pill_button(id + n, '$INFO[Window(Home).Property(lumen.recent.%d)]' % n, HAS % ('lumen.recent.%d' % n), *[E('onclick', c) for c in does(n)]) for n in range(1, RECENT + 1)]
	buttons.append(pill_button(id + RECENT + 1, '$LOCALIZE[31374]', HAS_RECENT, *[E('onclick', c) for c in does('clear')]))
	return ('<control type="group"><top>%d</top><visible>%s</visible><control type="label"><width>1920</width><height>40</height><align>center</align><aligny>center</aligny><font>L_Meta</font><textcolor>99FFFFFF</textcolor><label>$LOCALIZE[31373]</label></control>'
	        '<control type="grouplist" id="%d"><left>40</left><top>56</top><width>1840</width><height>64</height><orientation>horizontal</orientation><align>center</align><itemgap>16</itemgap><usecontrolcoords>true</usecontrolcoords>'
	        '<include content="L_Scroll"><param name="time" value="200" /></include><defaultcontrol always="true">%d</defaultcontrol>%s%s</control></control>' % (START_TOP + 156, HAS_RECENT, id, id + 1, ''.join(more), '\n'.join('\n'.join(b.lines()) for b in buttons)))


def search_start():
	"""The search page while it has no results to show."""
	run = lambda n: ('SetFocus(9001)',) * (n != 'clear') + ('$VAR[L_Run]action=prompt&n=%s)' % n,)
	line = lambda top, height, font, colour, text: '<control type="label"><top>%d</top><width>1920</width><height>%d</height><align>center</align><aligny>center</aligny><font>%s</font><textcolor>%s</textcolor><label>%s</label></control>' % (START_TOP + top, height, font, colour, text)
	return ('<control type="group">%s<control type="group"><visible>![%s]</visible><include condition="!%s">L_TabFades</include>' % (layer('search', 1), escape(SEARCHED), LITE) +
	        line(0, 60, 'L_PageTitle', 'FFFFFFFF', '$LOCALIZE[31371]') + line(66, 40, 'L_Meta', 'B3FFFFFF', '$LOCALIZE[31372]') +
	        '<control type="group"><visible>!%s</visible>%s</control></control></control>' % (KEYBOARD, recents(RECENTS, '<onup>9001</onup><onback>9001</onback><ondown>noop</ondown>', does=run)))


def typed(bar):
	"""L_SearchTyped, for the keyboard's window (build_dialogs.py): what is typed, in the search field of the top bar, and the recent searches where the page has them. The text's
	place is where it stands with the tabs that are hidden: Kodi cuts an edit control's text off at where it is without its animations."""
	out = ['\t<include name="L_SearchTyped">']
	for k, shown in hidden_count():
		out.append('\t\t<include condition="%s">L_SearchTyped%d</include>' % (escape(shown), k))
	pick = lambda n: ('SetProperty(lumen.recent.pick,%s,home)' % n, 'Dialog.Close(virtualkeyboard)')
	out += ['\t\t' + recents(RECENTS - 1000, '<onup>noop</onup><ondown>105</ondown>', does=pick), '\t</include>']
	for k, _ in hidden_count():
		x, w = 190 + DL_GAP * k, bar.search - 176
		out.append(('\t<include name="L_SearchTyped%d"><control type="edit" id="312"><left>%d</left><top>40</top><width>%d</width><height>64</height><aligny>center</aligny><font>L_Menu</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor>'
			'<textoffsetx>0</textoffsetx><texturefocus /><texturenofocus /></control><control type="label"><left>%d</left><top>40</top><width>%d</width><height>64</height><aligny>center</aligny><font>L_Menu</font><textcolor>80141418</textcolor><label>$LOCALIZE[%d]</label>'
			'<visible>String.IsEmpty(Control.GetLabel(312).index(1))</visible></control></include>') % (k, x, w, DARK, DARK, x, w, 31346 if bar is WITH_MUSIC else 31802))
	return out


INTO_START = '<ondown condition="%s">%d</ondown>' % (escape('![%s] + %s' % (SEARCHED, HAS_RECENT)), RECENTS)


def into_search(bar):
	"""Down from the search field: after a new search (actions.prompt()) to the first row, else to the row you were on."""
	new, out, before = '!String.IsEmpty(Window(Home).Property(lumen.query.new))', [], []
	rows = next(p for p in pages(bar is WITH_MUSIC) if p['page'] == 'search')['rows']
	for i, r in enumerate(rows):  # not Control.IsVisible(): a list is visible in a hidden group too
		there = '[%s]' % shown_condition(rows, i)
		out.append('<ondown condition="%s">SetFocus(%d)</ondown>' % (escape(' + '.join([new, SEARCHED] + ['!' + b for b in before] + [there])), r['id']))
		before.append(there)
	some = ' | '.join(before)
	return ''.join(out) + '<ondown condition="%s">ClearProperty(lumen.query.new,home)</ondown><ondown condition="%s">1300</ondown>%s' % (escape('%s + [%s]' % (new, some)), escape('%s + %s' % (new[1:], SEARCHED)), INTO_START)


def search_rows(p):
	"""The rows of the search page: with the Music tab there are more (FINDS), so they are in the file that Kodi reads for that."""
	rows, out = p['rows'], []
	for i, r in enumerate(rows):
		takes = [('id', str(r['id'])), ('title', r['title']), ('path', r['path']), ('shown', '[%s] + %s' % (shown_condition(rows, i), TURNED)), ('up', str(rows[i - 1]['id'] if i else p['tab'])), ('down', str(rows[i + 1]['id']) if i + 1 < len(rows) else 'noop'),
			('back', 'SetFocus(%d)' % p['tab']), ('passed', on_rows(rows[i + 1:])), ('far', r.get('far') or 'false'), ('cards', 'true')]
		takes += [('style', r['style'])] if 'style' in r else [('search', r.get('search', 'false')), ('home', 'true')]
		out.append('<include content="%s">%s</include>' % (r['include'], ''.join(param(k, v) for k, v in takes)))
	return ''.join(out)


def slot_vars(music=False):
	ps = pages(music)
	"""Includes_LumenSlots.xml: what the rows' lists load, and what the hero shows (a window can't define variables)."""
	out = ['<?xml version="1.0" encoding="UTF-8"?>', '<!-- GENERATED by tools/build_home.py -->', '<includes>']
	out.append(variable('L_Rows_index', (
		('!String.IsEmpty(Window(Home).Property(lumen.rows))', '$INFO[Window(Home).Property(lumen.rows)]'), (None, INDEX_FILE))))
	if music:
		out.append(variable('L_Rows_index_music', (('!String.IsEmpty(Window(Home).Property(lumen.rows.music))', '$INFO[Window(Home).Property(lumen.rows.music)]'), (None, INDEX_FILE.replace('/rows/', '/rows_music/')))))
	for p in ps:
		if p['page'] in ('movies', 'tv', 'music'):
			out.extend(slot_var(p, i) for i in range(len(p['rows'])))
	for name, action in SEARCHES:  # nothing to look for: no call, and the last search's cards go (without a path they'd stay)
		out.append(variable('L_Search_' + name, (*(((LOCAL, EMPTY_DIR),) if name != 'mine' else ()),
			('!String.IsEmpty(Window(Home).Property(lumen.query))', SEARCH_PATH % action), (None, EMPTY_DIR))))
	out.append('\t<include name="L_SearchRows">%s</include>' % search_rows(next(p for p in ps if p['page'] == 'search')))
	if music:
		for r in find_rows(1310, MUSIC_FIRST) + find_rows(1320, '!' + MUSIC_FIRST):
			out.append(variable(r['path'][5:-1], ((r['shown'], '$INFO[Window(Home).Property(lumen.find.%s)]' % r['what']), (None, EMPTY_DIR))))
	out.append(variable('L_HomeSetup', [(at, '$INFO[Window(Home).Property(lumen.none.%s)]' % media) for media, at in NONE.items()] + [(None, '$INFO[Window(Home).Property(lumen.setup)]')]))
	out.extend(home_rows())
	out.extend(hero_vars(ps))
	out.append('</includes>')
	return '\n'.join(out) + '\n'


if __name__ == '__main__':
	with open(OUT, 'w') as f:
		f.write(build())
	for bar, name in ((PLAIN, ''), (WITH_MUSIC, 'Music')):
		with open(SLOT_VARS.replace('.xml', name + '.xml'), 'w') as f:
			f.write(slot_vars(bar is WITH_MUSIC))
		with open(TOP_BAR.replace('.xml', name + '.xml'), 'w') as f:
			f.write(bars(bar))
	with open(TAB_MOVES, 'w') as f:
		f.write(tab_moves())
	print('wrote', os.path.abspath(OUT))
