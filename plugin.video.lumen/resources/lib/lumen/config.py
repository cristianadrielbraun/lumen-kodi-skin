"""Row configuration: which lists appear on each page, in order.

User config lives in addon_data/plugin.video.lumen/rows.json; until the user edits it, the bundled
resources/widgets.json is the default. Each page's first row is always its Continue Watching row.

With Lumen settings > Home > Rows > Show on Home at Only what you have (local_only()) Home has rows of its own, in rows_local.json; the
others stay as they are in rows.json, and come back when it is switched back.

The skin has SLOTS fixed row slots per page. rowfiles.py tells it which row each one shows.
"""
import contextlib
import json
import os
import re
import zlib

from lumen import paths, store

service = False  # this is Lumen's service (servicemain.py), which lives on: its threads may finish after an answer is given
calm = 0  # time.monotonic() from which the service may look for sources unasked (ahead.rested)
PAGES = ('movie', 'tv')
SLOTS = 24  # keep in sync with tools/build_home.py
# Row sources refreshed hourly and after playback (they follow what you watch); the rest refresh every 6 hours.
PERSONAL = ('continue', 'watchlist', 'because', 'saga', 'airing', 'library')
CONTINUE = {'movie': 'movies_continue', 'tv': 'tv_continue'}


def _default(addon_path):
	"""Bundled widgets.json ({key: spec}) -> {page: [rows]}."""
	with open(os.path.join(addon_path, 'resources', 'widgets.json'), encoding='utf-8') as f:
		flat = json.load(f)
	rows = {page: [] for page in PAGES}
	for key, spec in flat.items():
		rows[spec['media']].append(dict(spec, key=key))
	return rows


def local_only():
	"""Home, Search and Surprise show only what you have: Kodi's library and Lumen's finished downloads (mine.py). manager.local_only() switches it."""
	return skin_bool(LOCAL_SETTING)


def _file(profile, local):
	return os.path.join(profile, 'rows_local.json' if local else 'rows.json')


def chosen(profile, local):
	"""Whether the rows of that kind were ever kept: else they are those Lumen comes with."""
	return os.path.exists(_file(profile, local))


def load(profile, addon_path, local=None):
	"""{page: [rows]}. local: those of what you have, or the others; None: whichever Home has now."""
	local = local_only() if local is None else local
	try:
		with open(_file(profile, local), encoding='utf-8') as f:
			rows = json.load(f)
	except (OSError, ValueError):
		rows = {page: [dict(row, media=page) for row in LOCAL[page]] for page in PAGES} if local else _default(addon_path)
	for page in PAGES:  # Continue Watching is always present and first
		page_rows = [r for r in rows.get(page, []) if r['source'] != 'continue']
		style = next((r['style'] for r in rows.get(page, []) if r['source'] == 'continue' and r.get('style')), None)
		first = {'key': CONTINUE[page], 'source': 'continue', 'media': page, 'title': 'Continue Watching'}
		rows[page] = [dict(first, style=style) if style else first] + page_rows
	return rows


def save(profile, rows):
	os.makedirs(profile, exist_ok=True)
	store.save(_file(profile, local_only()), json.dumps(rows, ensure_ascii=False, indent=1))


def flat(rows):
	"""{key: spec} for every configured row (what the service fetches, in this order: what Home shows first at the front)."""
	pages = [rows[page][:SLOTS] for page in PAGES]
	first = [r for page in pages for r in page[:3]]
	return {r['key']: r for r in first + [page[n] for n in range(3, SLOTS) for page in pages if n < len(page)]}


LOCAL_SETTING = 'lumen_local'  # skin bool: local_only()
LITE_SETTING = 'lumen_lite'  # skin bool; set from the gear menu
SETTINGS_WINDOW = 10035  # Lumen settings (Kodi: skinsettings)
LITE_ROW = 20  # titles per home row in lite mode (Standard: sources.LIST_LIMIT)
# TMDb sizes in lite mode: posters 500 -> 342 px wide, backdrops 1280 -> 780. Logos (.png) keep theirs.
LITE_SIZES = (('/w500/', '/w342/'), ('/w1280/', '/w780/'))


# Lumen's own settings page (Kodi: Settings > Interface > Skin > Configure skin) keeps them as skin settings, so
# the skin, the plugin and the service all read the same values.
def skin_bool(name):
	"""A skin setting that is on or off, read as a label: 'True' or nothing. As a condition (xbmc.getCondVisibility) it would
	wait for Kodi's next frame, up to 40 ms, and hold that frame up for 2 ms or more."""
	import xbmc
	return bool(xbmc.getInfoLabel('Skin.HasSetting(%s)' % name))


# Everything Lumen reads of POV's settings.
POV_SETTINGS = ('watched_indicators', 'tmdb_read_token', 'skip_intro.enable', 'autoplay_next_episode', 'autoscrape_next_episode')
_pov = (None, {})  # their values, and the time and size of POV's settings file then


def pov_setting(name):
	"""One of POV's settings. RuntimeError: POV isn't installed. Kodi reads all the settings of an add-on again for each Addon() that is
	asked for one (POV has hundreds: 2 ms on a PC, some 30 on the box), so only once POV's file changed."""
	global _pov
	import xbmcaddon
	try:
		st = os.stat(paths.POV_SETTINGS)
		at = st.st_mtime_ns, st.st_size
	except OSError:  # not saved yet: the defaults
		at = 0
	if _pov[0] != at:
		pov = xbmcaddon.Addon('plugin.video.pov')
		_pov = at, {n: pov.getSetting(n) for n in POV_SETTINGS}
	return _pov[1][name]


def in_front(window):
	"""This window is the open one: a number of Kodi's (10000: Home) or of the skin's files (1150). Not for dialogs. Like
	skin_bool, it doesn't wait for a frame, as Window.IsActive would."""
	import xbmcgui
	return xbmcgui.getCurrentWindowId() == (window if window >= 10000 else window + 10000)


def lumen_skin():
	"""The player features (track popovers, Up Next, Skip Intro, Back stops) need Lumen's windows: only under its skin."""
	import xbmc
	return xbmc.getSkinDir() == 'skin.lumen'


def skin_before(major, minor):
	"""The installed Lumen skin is from before that version: Kodi can update this add-on first."""
	import xbmcaddon
	try:
		version = xbmcaddon.Addon('skin.lumen').getAddonInfo('version')
	except RuntimeError:  # not installed
		return False
	return [int(n) for n in re.findall(r'\d+', version)[:2]] < [major, minor]


def old_skin():
	"""From before 0.6.0: such a skin finds Home's rows and a long press another way (rowfiles.py slots, longpress.py old_keymap)."""
	return skin_before(0, 6)


def skin_num(name, default):
	"""A numeric skin string (the settings page cycles through fixed values); `default` while unset."""
	import xbmc
	try:
		return float(xbmc.getInfoLabel('Skin.String(%s)' % name))
	except ValueError:
		return default


def lists_every():
	"""Seconds between refreshes of the (non-personal) list rows. Settings > Home."""
	return int(skin_num('lumen_refresh_hours', 6) * 3600)


def row_limit():
	"""Titles per home row (Settings > Home): 20 or 40 when chosen, otherwise all (up to sources.LIST_LIMIT, 40).
	Lite mode: 20 at most, whatever is chosen. None = no cut."""
	n = int(skin_num('lumen_row_size', 0))
	if lite():
		return min(n, LITE_ROW) if n else LITE_ROW
	return n or None


def place():
	"""The tab and the row of Lumen settings under the cursor, for come_back(); None when it isn't in front."""
	import xbmc
	if in_front(SETTINGS_WINDOW):
		row, pos = xbmc.getInfoLabel('System.CurrentControlId'), xbmc.getInfoLabel('Container(9000).CurrentItem')
		if row.isdigit():
			if pos.isdigit():  # skins before 0.8.0: the pages in a list
				return int(pos) - 1, int(row)
			# a line of buttons, 9020 on (tools/build_settings.py); in skins before 0.12.0 9010 to 9019, and those count from 0
			for n in range(10, 40):
				if xbmc.getCondVisibility('ControlGroup(9000).HasFocus(%d)' % (9000 + n)):
					return n if n >= 20 else n - 10, int(row)


def come_back(to):
	"""Before a change that reloads the skin: Lumen settings comes back on this tab and row (SkinSettings.xml onload reads
	lumen_return_cat / lumen_return_row and clears them: good for one reload)."""
	if to:
		import xbmc
		xbmc.executebuiltin('Skin.SetString(lumen_return_cat,%d)' % to[0])
		xbmc.executebuiltin('Skin.SetString(lumen_return_row,%d)' % to[1])


@contextlib.contextmanager
def covered():
	"""Around a change after which Kodi loads the skin again: it stands still meanwhile, for seconds on a TV, with the last picture it drew. So the page in
	front, Lumen settings or Home (the gear menu), shows the loading sign first (tools/build_dialogs.py reload_sign), and no key does anything. What changes
	the page goes inside. The sign goes once the skin is there, or right away if nothing was changed after all: Kodi does what it is told here in turn, and
	the loading is before it in the line. It gives a function to call right before that change: the focus goes back, as Kodi gives it to the same control
	again afterwards. The function returns place(), for a second come_back()."""
	import xbmc
	say = xbmc.executebuiltin
	for _ in range(40):  # the dialog of the choice, as it goes: with one Kodi can crash, and it would take the focus
		if not xbmc.getCondVisibility('System.HasModalDialog'):
			break
		xbmc.sleep(50)
	back = place()
	focus = xbmc.getInfoLabel('System.CurrentControlId') if back or in_front(10000) else ''
	come_back(back)
	if not focus.isdigit() or skin_before(0, 92):  # such a skin has no sign that waits
		yield lambda: back
		return
	left = [focus]

	def ready():
		if left:
			say('SetFocus(%s)' % left.pop())
		return back
	try:
		say('SetProperty(lumen.reloads,wait,home)')
		say('SetFocus(9091)')
		for _ in range(60):  # 0.3 s; 3 at most
			if xbmc.getInfoLabel('Window(Home).Property(lumen.reloads)') == 'shown':
				break
			xbmc.sleep(50)
		yield ready
	finally:
		ready()
		say('ClearProperty(lumen.reloads,home)')


def lite():
	"""Lite mode, for weak devices: smaller artwork, no blurred glass, shorter rows, no animations, quicker scrolling;
	it also turns off Zoom on focus, Slide animations and On the info page, look inside (their rows show Off / Nothing)."""
	return skin_bool(LITE_SETTING)


SMALL_GUI = 1440  # Kodi's interface at most this tall (1080p; CoreELEC draws it at 1080 even on a 4K screen)
_gui = {}
CARD_ART = ('poster', 'thumb', 'landscape')  # the cards' pictures: posters up to 347 px tall, landscape 420 wide


def small_gui():
	"""Kodi draws its interface at most SMALL_GUI lines tall: the cards' pictures need no more than lite mode's
	sizes (a 4K interface keeps the larger ones)."""
	small = _gui.get('small')
	if small is None:  # once per plugin call or page (pages.fresh)
		try:
			import xbmcgui
			small = 0 < xbmcgui.getScreenHeight() <= SMALL_GUI
		except Exception:
			small = False
		_gui['small'] = small
	return small


FONTS = ('Default', 'Arial')  # the skin's font sets (xml/Font.xml)


def gui_font():
	"""The skin's font set in use (Kodi's Settings > Interface > Skin > Fonts), and how tall Kodi draws its interface. With any other
	name there, as a theme gives it (corners.py), Kodi uses the first set."""
	font = _gui.get('font')
	if not font:
		try:
			import xbmc
			import xbmcgui
			ask = {'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue', 'params': {'setting': 'lookandfeel.font'}}
			name = json.loads(xbmc.executeJSONRPC(json.dumps(ask)))['result']['value']
			font = name if name in FONTS else FONTS[0], xbmcgui.getScreenHeight() or 1080
		except Exception:
			font = FONTS[0], 1080
		_gui['font'] = font
	return font


def card_art(art, lite_on):
	"""A row item's art at the sizes it is shown at: lite mode shrinks every picture; otherwise, on an interface up
	to SMALL_GUI tall, only the cards' (the backdrop behind the page keeps its size)."""
	small = not lite_on and small_gui()
	return {k: shrink(v, True) if lite_on or (small and k in CARD_ART) else v for k, v in art.items()}


def shrink(url, on=None):
	"""The lite-mode size of a TMDb image URL (unchanged in regular mode)."""
	if not url or not (lite() if on is None else on) or 'image.tmdb.org' not in url or url.endswith('.png'):
		return url
	for big, small in LITE_SIZES:
		url = url.replace(big, small)
	return url


# Rows Lumen builds itself (Manage rows > Add a list > Lumen rows; those of what you have under Your library). The rest come from
# MDBList lists. mode filter: what you have, by some of the Library tab's filters (by) and in an order (sort), see mine.row(); more of
# them are made by own_row().
BUILTIN = {
	'movie': (
		{'key': 'movie_top10', 'source': 'top10', 'title': 'Top 10 Movies Today'},
		{'key': 'movie_watchlist', 'source': 'watchlist', 'title': 'My List'},
		{'key': 'movie_because_1', 'source': 'because', 'n': 1, 'title': 'Because you watched...'},
		{'key': 'movie_because_2', 'source': 'because', 'n': 2, 'title': 'Because you watched...'},
		{'key': 'movie_saga', 'source': 'saga', 'title': 'Continue the Saga'},
		{'key': 'movie_short', 'source': 'discover', 'params': {'with_runtime.lte': 100, 'with_runtime.gte': 60}, 'title': 'Under 100 Minutes'},
		{'key': 'movie_genres', 'source': 'genres', 'title': 'Browse by Genre'},
		{'key': 'movie_library_recent', 'source': 'library', 'mode': 'recent', 'title': 'New in Your Library'},
		{'key': 'movie_library_unwatched', 'source': 'library', 'mode': 'unwatched', 'title': 'Not Watched in Your Library'},
		{'key': 'movie_library_all', 'source': 'library', 'mode': 'all', 'title': 'Your Library'},
		{'key': 'movie_library_best', 'source': 'library', 'mode': 'filter', 'by': {}, 'sort': 'rating', 'title': 'Best Rated in Your Library'},
		{'key': 'movie_library_short', 'source': 'library', 'mode': 'filter', 'by': {'length': 'short'}, 'sort': 'added', 'title': 'Under 90 Minutes in Your Library'},
	),
	'tv': (
		{'key': 'tv_top10', 'source': 'top10', 'title': 'Top 10 Shows Today'},
		{'key': 'tv_new', 'source': 'airing', 'mode': 'new', 'title': 'New Episodes'},
		{'key': 'tv_soon', 'source': 'airing', 'mode': 'soon', 'title': 'Coming Soon'},
		{'key': 'tv_watchlist', 'source': 'watchlist', 'title': 'My List'},
		{'key': 'tv_because_1', 'source': 'because', 'n': 1, 'title': 'Because you watched...'},
		{'key': 'tv_because_2', 'source': 'because', 'n': 2, 'title': 'Because you watched...'},
		{'key': 'tv_genres', 'source': 'genres', 'title': 'Browse by Genre'},
		{'key': 'tv_library_recent', 'source': 'library', 'mode': 'recent', 'title': 'New in Your Library'},
		{'key': 'tv_library_unwatched', 'source': 'library', 'mode': 'unwatched', 'title': 'Not Watched in Your Library'},
		{'key': 'tv_library_all', 'source': 'library', 'mode': 'all', 'title': 'Your Library'},
		{'key': 'tv_library_best', 'source': 'library', 'mode': 'filter', 'by': {}, 'sort': 'rating', 'title': 'Best Rated in Your Library'},
	),
}


# The rows Home begins with when it shows only what you have (manager.local_only() adds some genres), and that Manage rows offers then. Lumen's downloads
# are in all of them.
LOCAL = {page: tuple(dict(row, source='library', mode='filter') for row in (
	{'key': page + '_library_own_new', 'by': {}, 'sort': 'added', 'title': 'Recently Added'},
	{'key': page + '_library_own_unwatched', 'by': {'only': 'unwatched'}, 'sort': 'added', 'title': 'Not Watched'},
	{'key': page + '_library_own_best', 'by': {}, 'sort': 'rating', 'title': 'Best Rated'},
	*([{'key': page + '_library_own_short', 'by': {'length': 'short'}, 'sort': 'added', 'title': 'Under 90 Minutes'}] if page == 'movie' else []),
	{'key': page + '_library_own_all', 'by': {}, 'sort': 'title', 'title': 'All Movies' if page == 'movie' else 'All TV Shows'})) for page in PAGES}


def ready(page):
	"""The rows of what you have that are ready to add."""
	return LOCAL[page] if local_only() else [row for row in BUILTIN[page] if row['source'] == 'library']


def builtin_row(page, key):
	return dict(next(r for r in (*BUILTIN[page], *LOCAL[page]) if r['key'] == key), media=page)


def own_row(page, by, sort, title):
	"""Row spec for what you have, filtered: by as browse.asked() has it."""
	key = zlib.crc32(json.dumps([sorted(by.items()), sort]).encode())
	return {'key': '%s_library_%08x' % (page, key), 'source': 'library', 'mode': 'filter', 'by': by, 'sort': sort, 'media': page, 'title': title}


def list_row(page, mdb_list):
	"""Row spec for an MDBList list chosen in the manager."""
	return {
		'key': '%s_mdbl_%s' % (page, str(mdb_list['id']).replace('/', '-')),  # MDBList's own are official/popular and the like; it names files
		'source': 'mdblist',
		'list_id': mdb_list['id'],
		'media': page,
		'title': re.sub(r'\s*/\s*>\d+$', '', mdb_list['name']).strip(),  # drop suffixes like " / >60"
	}
