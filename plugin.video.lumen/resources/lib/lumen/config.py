"""Row configuration: which lists appear on each page, in order.

User config lives in addon_data/plugin.video.lumen/rows.json; until the user edits it, the bundled
resources/widgets.json is the default. Each page's first row is always its Continue Watching row.

The skin has SLOTS fixed row slots per page and reads them from Home window properties:
  lumen.<page>.<n>.title / lumen.<page>.<n>.path   (n = 1..SLOTS; empty path = slot hidden, nothing loaded)
"""
import json
import os
import re

PAGES = ('movie', 'tv')
SLOTS = 24  # keep in sync with tools/build_home.py
# Row sources refreshed hourly and after playback (they follow what you watch); the rest refresh every 6 hours.
PERSONAL = ('continue', 'watchlist', 'because', 'saga', 'airing')
CONTINUE = {'movie': 'movies_continue', 'tv': 'tv_continue'}


def _default(addon_path):
	"""Bundled widgets.json ({key: spec}) -> {page: [rows]}."""
	with open(os.path.join(addon_path, 'resources', 'widgets.json'), encoding='utf-8') as f:
		flat = json.load(f)
	rows = {page: [] for page in PAGES}
	for key, spec in flat.items():
		rows[spec['media']].append(dict(spec, key=key))
	return rows


def load(profile, addon_path):
	try:
		with open(os.path.join(profile, 'rows.json'), encoding='utf-8') as f:
			rows = json.load(f)
	except (OSError, ValueError):
		rows = _default(addon_path)
	for page in PAGES:  # Continue Watching is always present and first
		page_rows = [r for r in rows.get(page, []) if r['source'] != 'continue']
		rows[page] = [{'key': CONTINUE[page], 'source': 'continue', 'media': page, 'title': 'Continue Watching'}] + page_rows
	return rows


def save(profile, rows):
	os.makedirs(profile, exist_ok=True)
	path = os.path.join(profile, 'rows.json')
	with open(path + '.tmp', 'w', encoding='utf-8') as f:
		json.dump(rows, f, ensure_ascii=False, indent=1)
	os.replace(path + '.tmp', path)


def flat(rows):
	"""{key: spec} for every configured row (what the service builds)."""
	return {r['key']: r for page in PAGES for r in rows[page][:SLOTS]}


LITE_SETTING = 'lumen_lite'  # skin bool; set from the gear menu
LITE_ROW = 20  # titles per home row in lite mode (Standard: sources.LIST_LIMIT)
# TMDb sizes in lite mode: posters 500 -> 342 px wide, backdrops 1280 -> 780. Logos (.png) keep theirs.
LITE_SIZES = (('/w500/', '/w342/'), ('/w1280/', '/w780/'))


# Lumen's own settings page (Kodi: Settings > Interface > Skin > Configure skin) keeps them as skin settings, so
# the skin, the plugin and the service all read the same values.
def skin_bool(name):
	import xbmc
	return xbmc.getCondVisibility('Skin.HasSetting(%s)' % name)


def lumen_skin():
	"""The player features (track popovers, Up Next, Skip Intro, Back stops) need Lumen's windows: only under its skin."""
	import xbmc
	return xbmc.getSkinDir() == 'skin.lumen'


def skin_num(name, default):
	"""A numeric skin string (the settings page cycles through fixed values); `default` while unset."""
	import xbmc
	try:
		return float(xbmc.getInfoLabel('Skin.String(%s)' % name))
	except ValueError:
		return default


def lists_every():
	"""Seconds between refreshes of the (non-personal) list rows. Settings > Rows."""
	return int(skin_num('lumen_refresh_hours', 6) * 3600)


def row_limit():
	"""Titles per home row (Settings > Rows): 20 or 40 when chosen, otherwise all (up to sources.LIST_LIMIT, 40).
	Lite mode: 20 at most, whatever is chosen. None = no cut."""
	n = int(skin_num('lumen_row_size', 0))
	if lite():
		return min(n, LITE_ROW) if n else LITE_ROW
	return n or None


def remember_place():
	"""Before a change that reloads the skin from Lumen settings: the settings page comes back on this page and row
	(SkinSettings.xml onload reads lumen_return_cat / lumen_return_row and clears them)."""
	import xbmc
	if not xbmc.getCondVisibility('Window.IsActive(skinsettings)'):
		return
	pos, row = xbmc.getInfoLabel('Container(9000).CurrentItem'), xbmc.getInfoLabel('System.CurrentControlId')
	if pos.isdigit() and row.isdigit():
		xbmc.executebuiltin('Skin.SetString(lumen_return_cat,%d)' % (int(pos) - 1))
		xbmc.executebuiltin('Skin.SetString(lumen_return_row,%s)' % row)


def lite():
	"""Lite mode, for weak devices: smaller artwork, no blurred glass, shorter rows, no animations, quicker scrolling;
	it also turns off Zoom on focus, Slide animations and On the info page, look inside (their rows show Off / Nothing)."""
	import xbmc
	return xbmc.getCondVisibility('Skin.HasSetting(%s)' % LITE_SETTING)


SMALL_GUI = 1440  # Kodi's interface at most this tall (1080p; CoreELEC draws it at 1080 even on a 4K screen)
_gui = {}
CARD_ART = ('poster', 'thumb', 'landscape')  # the cards' pictures: posters up to 347 px tall, landscape 420 wide


def small_gui():
	"""Kodi draws its interface at most SMALL_GUI lines tall: the cards' pictures need no more than lite mode's
	sizes (a 4K interface keeps the larger ones)."""
	if 'small' not in _gui:  # once per plugin call (default.py starts Lumen's modules afresh on each)
		try:
			import xbmcgui
			_gui['small'] = 0 < xbmcgui.getScreenHeight() <= SMALL_GUI
		except Exception:
			_gui['small'] = False
	return _gui['small']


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


# Rows Lumen builds itself (Manage rows > Add a list > Lumen rows). The rest come from MDBList lists.
BUILTIN = {
	'movie': (
		{'key': 'movie_top10', 'source': 'top10', 'title': 'Top 10 Movies Today'},
		{'key': 'movie_watchlist', 'source': 'watchlist', 'title': 'My List'},
		{'key': 'movie_because_1', 'source': 'because', 'n': 1, 'title': 'Because you watched...'},
		{'key': 'movie_because_2', 'source': 'because', 'n': 2, 'title': 'Because you watched...'},
		{'key': 'movie_saga', 'source': 'saga', 'title': 'Continue the Saga'},
		{'key': 'movie_short', 'source': 'discover', 'params': {'with_runtime.lte': 100, 'with_runtime.gte': 60}, 'title': 'Under 100 Minutes'},
		{'key': 'movie_genres', 'source': 'genres', 'title': 'Browse by Genre'},
	),
	'tv': (
		{'key': 'tv_top10', 'source': 'top10', 'title': 'Top 10 Shows Today'},
		{'key': 'tv_new', 'source': 'airing', 'mode': 'new', 'title': 'New Episodes'},
		{'key': 'tv_soon', 'source': 'airing', 'mode': 'soon', 'title': 'Coming Soon'},
		{'key': 'tv_watchlist', 'source': 'watchlist', 'title': 'My List'},
		{'key': 'tv_because_1', 'source': 'because', 'n': 1, 'title': 'Because you watched...'},
		{'key': 'tv_because_2', 'source': 'because', 'n': 2, 'title': 'Because you watched...'},
		{'key': 'tv_genres', 'source': 'genres', 'title': 'Browse by Genre'},
	),
}


def builtin_row(page, key):
	return dict(next(r for r in BUILTIN[page] if r['key'] == key), media=page)


def list_row(page, mdb_list):
	"""Row spec for an MDBList list chosen in the manager."""
	return {
		'key': '%s_mdbl_%s' % (page, mdb_list['id']),
		'source': 'mdblist',
		'list_id': mdb_list['id'],
		'media': page,
		'title': re.sub(r'\s*/\s*>\d+$', '', mdb_list['name']).strip(),  # drop suffixes like " / >60"
	}
