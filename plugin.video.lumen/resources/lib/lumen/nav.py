"""Back through the info pages and the person page: Lumen's own page history.

The pages read their title from Home properties (lumen.movie.* on the movie page, lumen.show.* on the show page,
lumen.show.* + lumen.ep.* on the episode page, lumen.person.* on the person page), and Kodi keeps a window only once
in its history: going movie -> actor -> another movie, Kodi's Back would skip the actor (activating a window that is
already in the history cuts the history back to it) and leave the first movie's page showing the second movie.

So the pages keep their own history. Opening a person from a cast row, or a title from a person's page, first runs
action=nav_push: the page being left (which page, the window under it, its properties, the focused row and card) goes
on a stack in Window(Home).Property(lumen.nav), JSON. While the stack holds anything, Back on the movie, show and
person pages runs action=nav_back instead of Kodi's Back (include L_NavBack): the page on top comes back as it was,
on the card that was clicked. The episode page is a dialog: its Back still closes it, onto the show page under it.

Home and the full-list page clear the stack when they load: the pages were left some other way (the Home key).
"""
import json
import time

import xbmc
import xbmcgui

STACK = 'lumen.nav'
DEPTH = 40  # frames kept: a long walk forgets its oldest pages

# Every property a page shows, set by the card click (Includes_Lumen.xml L_RowClick), the page's lists
# (movie.py, show.py, person.py) and the publishers they call (downloads.publish_state / publish_season, mylist,
# scores). A property missing here would show the last title's value after Back.
FIELDS = {
	'movie': ('id', 'title', 'logo', 'translated', 'fanart', 'plot', 'year', 'genre', 'rating', 'runtime', 'path',
	          'percent', 'verb', 'tagline', 'scores', 'director', 'writer', 'cert', 'watched', 'inlist', 'loaded',
	          'dl_state', 'dl_label', 'dl_path', 'dl_id', 'dl_error', 'subs_state', 'subs_label',
	          'more_similar', 'more_director', 'more_genre'),
	'show': ('id', 'title', 'logo', 'translated', 'fanart', 'plot', 'year', 'genre', 'rating', 'season', 'season_btn',
	         'focus_index', 'inlist', 'scores', 'loaded', 'rev', 'seasons', 'next_label', 'next_path', 'air_head',
	         'air_text', 'eps_id', 'eps_season', 'dl_total', 'dl_state', 'dl_label'),
	'ep': ('key', 'path', 'code', 'title', 'plot', 'verb', 'season', 'number', 'from_show', 'still', 'spoiler', 'plot_full', 'still_full', 'aired', 'runtime',
	       'rating', 'director', 'writer', 'watched', 'loaded', 'dl_state', 'dl_label', 'dl_path', 'dl_id', 'dl_error',
	       'subs_state', 'subs_label'),
	'person': ('id', 'name', 'thumb', 'photo', 'meta', 'bio', 'fanart', 'loaded'),
}
MOVIE, SHOW, EPISODE, PERSON = 1154, 1150, 1155, 1157  # the windows (skin.lumen/xml/Custom_<id>_*.xml)
PAGES = {MOVIE: ('movie',), SHOW: ('show',), EPISODE: ('show', 'ep'), PERSON: ('person',)}

# A row has the page's own cards once its first item belongs to the page's title (the rows keep the last title's
# cards until they reload): only then is the card to focus the right one.
READY = {
	1181: 'String.IsEqual(Container(1181).ListItemAbsolute(0).Property(tmdb_id),Window(Home).Property(lumen.movie.id))',
	1192: 'String.IsEqual(Container(1192).ListItemAbsolute(0).Property(tmdb_id),Window(Home).Property(lumen.show.id)) + '
	      'String.IsEqual(Container(1192).ListItemAbsolute(0).Property(season),Window(Home).Property(lumen.ep.season)) + '
	      'String.IsEqual(Container(1192).ListItemAbsolute(0).Property(episode),Window(Home).Property(lumen.ep.number))',
	1171: 'String.IsEqual(Container(1171).ListItemAbsolute(0).Property(owner),Window(Home).Property(lumen.person.id))',
	# the movie page's rows under the cast (movie.py more)
	**{row: 'String.IsEqual(Container(%d).ListItemAbsolute(0).Property(owner),Window(Home).Property(lumen.movie.id))' % row
	   for row in (1191, 1193, 1195)},
	1152: 'String.IsEqual(Window(Home).Property(lumen.show.eps_id),Window(Home).Property(lumen.show.id)) + '
	      'String.IsEqual(Window(Home).Property(lumen.show.eps_season),Window(Home).Property(lumen.show.season))',
}


def _home():
	return xbmcgui.Window(10000)


def _load():
	try:
		stack = json.loads(_home().getProperty(STACK) or '[]')
		return stack if isinstance(stack, list) else []
	except ValueError:
		return []


def _save(stack):
	if stack:
		_home().setProperty(STACK, json.dumps(stack[-DEPTH:]))
	else:
		_home().clearProperty(STACK)


def _int(value):
	try:
		return int(value)
	except (TypeError, ValueError):
		return 0


def _props(page):
	home = _home()
	props = {}
	for ns in PAGES[page]:
		for field in FIELDS[ns]:
			value = home.getProperty('lumen.%s.%s' % (ns, field))
			if value:
				props['%s.%s' % (ns, field)] = value
	return props


# A title opened from the rows under a movie's cast opens on the same page: the click replaces lumen.movie.* before
# nav_push (a separate plugin call) can read them. So the page is saved as the focus enters those rows (action=nav_snap,
# the skin sets SNAP_ID at once and SNAPPING until the save is done), and nav_push&snap=1 takes that copy.
SNAP, SNAP_ID, SNAPPING = 'lumen.nav.snap', 'lumen.nav.snap_id', 'lumen.nav.snapping'


def snap(params):
	"""action=nav_snap&page=<window>: save the page as it is now, for the next nav_push&snap=1."""
	page = _int(params.get('page'))
	home = _home()
	if page in PAGES:
		home.setProperty(SNAP, json.dumps({'page': page, 'props': _props(page)}))
	home.clearProperty(SNAPPING)


def _snapped(page):
	home = _home()
	_wait('String.IsEmpty(Window(Home).Property(%s))' % SNAPPING, 3)
	try:
		saved = json.loads(home.getProperty(SNAP) or '{}')
	except ValueError:
		saved = {}
	home.clearProperty(SNAP)
	home.clearProperty(SNAP_ID)
	return saved.get('props') if saved.get('page') == page else None


def push(params):
	"""action=nav_push&page=<window being left>&base=<the window under it>&focus=<row>&pos=<card, from 1>[&snap=1]:
	remember the page. Runs beside the click that opens the next page; it only reads properties that click leaves
	alone (a cast card sets lumen.person.*, a person's card lumen.movie.* / lumen.show.*), or, with snap=1, the copy
	nav_snap saved."""
	page = _int(params.get('page'))
	if page not in PAGES:
		return
	props = _snapped(page) if params.get('snap') else None
	if props is None:
		props = _props(page)
	stack = _load()
	stack.append({'page': page, 'base': _int(params.get('base')) or page, 'focus': _int(params.get('focus')),
	              'pos': max(_int(params.get('pos')) - 1, 0), 'props': props})
	_save(stack)


def _wait(condition, timeout):
	end = time.time() + timeout
	while time.time() < end:
		if xbmc.getCondVisibility(condition):
			return True
		xbmc.sleep(40)
	return False


def _focus(window, control, pos, timeout=4):
	"""Focus card pos of row control on window once the row holds that page's cards."""
	ready = READY.get(control)
	if not control or not _wait('Window.IsActive(%d)' % window, 3):
		return
	if ready and not _wait('%s + Integer.IsGreater(Container(%d).NumItems,%d)' % (ready, control, pos), timeout):
		return
	if xbmc.getCondVisibility('Window.IsActive(%d)' % window):  # unless the user went on meanwhile
		xbmc.executebuiltin('SetFocus(%d,%d,absolute)' % (control, pos))


def _window():
	"""The active window as the skin numbers it: Kodi adds 10000 to a skin's custom window ids (1154 is 11154)."""
	current = xbmcgui.getCurrentWindowId()
	return current - 10000 if 11000 <= current < 12000 else current


IDENTITY = {MOVIE: 'movie.id', SHOW: 'show.id', EPISODE: 'ep.key', PERSON: 'person.id'}


def _same(frame):
	"""Whether a frame is the page now showing: its title's id is the one the page shows."""
	field = IDENTITY.get(frame.get('page'))
	if not field or frame.get('page') != frame.get('base'):  # the episode dialog over the show page: as before
		return True
	return (frame.get('props') or {}).get(field, '') == _home().getProperty('lumen.' + field)


def back():
	"""action=nav_back (Back on a page while the stack holds something): the page on top of the stack, as it was."""
	stack = _load()
	current = _window()
	# A frame for the very page showing (same window, same title): its push landed after a quick Back had already
	# returned there. Kodi's own Back is the right one then. The same window with another title is a real frame: a
	# movie opened from the rows under another movie's cast.
	while stack and stack[-1].get('base') == current and _same(stack[-1]):
		stack.pop()
	if not stack:
		_save(stack)
		xbmc.executebuiltin('Action(PreviousMenu)')
		return
	frame = stack.pop()
	_save(stack)
	home = _home()
	page = frame.get('page')
	props = frame.get('props') or {}
	for ns in PAGES.get(page, ()):
		for field in FIELDS[ns]:
			key = '%s.%s' % (ns, field)
			if props.get(key):
				home.setProperty('lumen.' + key, props[key])
			else:
				home.clearProperty('lumen.' + key)
	base = frame.get('base') or page
	# The window is in Kodi's history, or goes on top of it: Kodi's own Back from the last page left on the stack
	# then leads where it did before (to Home, or the full list)
	xbmc.executebuiltin('ActivateWindow(%d)' % base)
	if page == EPISODE:
		if not _wait('Window.IsActive(%d)' % base, 3):
			return
		if base == SHOW:  # the show page under the episode: on that episode, for the episode page's own Back
			number = _int(props.get('ep.number'))
			if number and _wait('%s + Integer.IsGreater(Container(1152).NumItems,%d)' % (READY[1152], number - 1), 1.5):
				xbmc.executebuiltin('SetFocus(1152,%d,absolute)' % (number - 1))
		xbmc.executebuiltin('ActivateWindow(%d)' % EPISODE)
	_focus(page, frame.get('focus'), frame.get('pos') or 0)
