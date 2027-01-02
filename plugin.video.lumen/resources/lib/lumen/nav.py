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

The full list behind See all is one of them too: the rows of a movie's page lead to such lists, and these to titles again. It
is remembered as a title's page opens from it.

More like this of a card of such a list is another list in the same window, with that card beside it: the list before is remembered as the
other one opens (push, like=1), with what it had on the screen, so that it can be drawn at once on the way back (_unlike).

Home clears the stack when it loads: the pages were left some other way (the Home key).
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
CARD = 'badge', 'bare', 'extra', 'label', 'mark', 'percent', 'poster', 'rank', 'subs_code', 'subs_es', 'tile'  # what a card of a full list shows (tools/build_info_moves.py checks it)
FIELDS = {
	'movie': ('id', 'title', 'logo', 'translated', 'fanart', 'plot', 'year', 'genre', 'rating', 'runtime', 'path',
	          'percent', 'verb', 'tagline', 'scores', 'director', 'writer', 'cert', 'watched', 'inlist', 'loaded', 'rev',
	          'dl_state', 'dl_label', 'dl_path', 'dl_id', 'dl_error', 'subs_state', 'subs_label', 'local', 'file', 'versions', 'instead', 'extras', 'trailer',
	          'more_similar', 'more_director', 'more_genre'),
	'show': ('id', 'title', 'logo', 'translated', 'fanart', 'plot', 'year', 'genre', 'rating', 'season', 'season_btn',
	         'focus_index', 'inlist', 'scores', 'loaded', 'rev', 'seasons', 'next_label', 'next_path', 'next_own', 'air_head',
	         'air_text', 'airs', 'eps_id', 'eps_season', 'dl_total', 'dl_state', 'dl_label', 'have', 'local', 'trailer'),
	'ep': ('key', 'path', 'code', 'title', 'plot', 'verb', 'season', 'number', 'from_show', 'still', 'spoiler', 'plot_full', 'still_full', 'aired', 'runtime',
	       'rating', 'director', 'writer', 'watched', 'loaded', 'rev', 'dl_state', 'dl_label', 'dl_path', 'dl_id', 'dl_error',
	       'subs_state', 'subs_label', 'local', 'file', 'versions', 'instead', 'at'),
	'person': ('id', 'name', 'thumb', 'photo', 'meta', 'bio', 'bio_full', 'fanart', 'loaded'),
	'list': ('title', 'query', *('ref.' + what for what in CARD)),  # ref: the card beside it
}
MOVIE, SHOW, EPISODE, PERSON, LIST = 1154, 1150, 1155, 1157, 1153  # the windows (skin.lumen/xml/Custom_<id>_*.xml)
PAGES = {MOVIE: ('movie',), SHOW: ('show',), EPISODE: ('show', 'ep'), PERSON: ('person',), LIST: ('list',)}

# The card to focus after Back: the row, the card's place. The skin's timers put the cursor there (Timers.xml, tools/build_foundation.py
# focus_timers: they know when each row holds the page's own cards; asking Kodi for that from here would stop the screen each time)
FOCUS, POS = 'lumen.nav.focus', 'lumen.nav.pos'
FOCUS_FOR = 4  # seconds the row has for that: the user went on by then
EPISODE_AT = 'lumen.show.focus_index'  # the same for the show page's episodes, when it opens for one of them: its place


def _home():
	return xbmcgui.Window(10000)


def waiting():
	"""Whether a card waits for its list and the cursor."""
	home = _home()
	return bool(home.getProperty(FOCUS) or home.getProperty(EPISODE_AT))


def settle(wait, secs):
	"""A list that a card waits for is about to be there: the cursor goes to the card as soon as it is. Kodi looks at its timers only
	twice a second, so one is started from here (it does nothing until the list is there), soon and then less and less often.
	wait(seconds): true to stop."""
	until, pause = time.monotonic() + secs, 0.01
	while waiting() and time.monotonic() < until and not wait(pause):
		xbmc.executebuiltin('Skin.TimerStart(lumen_cursor)')
		pause = min(pause * 1.2, 0.1)


def wanted(tmdb_id, season):
	"""The number of the episode the show page opened for, when it is in that season of that show; else ''."""
	home = _home()
	have = lambda name: home.getProperty('lumen.' + name)
	there = home.getProperty(EPISODE_AT) and have('show.id') == str(tmdb_id) and have('ep.season') == str(season)
	return have('ep.number') if there else ''


def aim(cards, tmdb_id, season):
	"""The show page opened for an episode (Continue Watching, Back): its place in the list as it is, as a season's numbers can start
	late or have gaps. None if it isn't in there, or another season was chosen meanwhile."""
	home = _home()
	have = lambda name: home.getProperty('lumen.' + name)
	if home.getProperty(EPISODE_AT) and have('show.id') == tmdb_id:
		numbers = [str(card.props.get('episode')) for card in cards] if season == have('ep.season') else []
		if have('ep.number') in numbers:
			home.setProperty(EPISODE_AT, str(numbers.index(have('ep.number'))))
		else:
			home.clearProperty(EPISODE_AT)


def peek():
	"""The lists of a page changed that a dialog may cover now (the episode page, the source list): the skin doesn't work on such a
	page, and does for a moment after this (Includes_Lumen.xml L_Covered), so they are up to date when it shows again."""
	_home().setProperty('lumen.peek', '1')


# A movie opened from the rows of a movie's page has the same page: Back to it is that page again. The skin opens it anew then, and
# says that it can (TURNS): what the page had goes in lumen.next.*, and the skin's timer lumen_turn takes it over with the page
# closed, so that nothing of it shows on the page being left.
TURNS, NEXT = 'lumen.trip.turns', 'lumen.next.'


def _turn(frame):
	home = _home()
	props = frame.get('props') or {}
	for field in FIELDS['movie']:
		home.setProperty(NEXT + field, props.get('movie.' + field, ''))
	home.setProperty(NEXT + 'at.pos', str(frame.get('pos') or 0))
	home.setProperty(NEXT + 'at.focus', str(frame['focus']))
	xbmc.executebuiltin('Skin.TimerStart(lumen_turn)')


# The same for a full list that More like this was opened from. What was on the screen of it, which its page keeps as it closes
# (lumen.trip.*, tools/build_info_moves.py list_leaves): the title with the focus, its place, and the cards.
KEPT, SHOWN = 'lumen.trip.', ('at', 'moved', 'art', 'meta', 'logo', 'name', 'plot')
PLACES = 12  # cards of a row, on the widest screen


def _screen():
	home = _home()
	names = [*SHOWN, *('p%d.%s' % (n, what) for n in range(PLACES) for what in CARD)]
	return {name: value for name in names for value in [home.getProperty(KEPT + name)] if value}


def _unlike(frame):
	"""Back to it: its title and call wait in lumen.next.* until the other list's page has closed (the skin's timer lumen_unlike), its cards
	are lumen.trip.a... And its row goes back to where it was: to its end first, which leaves Kodi no choice where to put the others."""
	home = _home()
	props, had, pos = frame.get('props') or {}, frame['like'], frame.get('pos') or 0
	for field in FIELDS['list']:
		home.setProperty(NEXT + 'list.' + field, props.get('list.' + field, ''))
	for name in SHOWN:
		home.setProperty(KEPT + 'a.' + name, had.get(name, ''))
	for n in range(PLACES):
		for what in CARD:
			name = '%d.%s' % (n, what)
			value = had.get('p' + name)
			if value:
				home.setProperty(KEPT + 'a' + name, value)
			else:
				home.clearProperty(KEPT + 'a' + name)
	first = pos - _int(had.get('at'))
	for name, value in (('end', frame.get('end') or 0), ('from', first), ('first', frame['focus'] if first > 0 else ''), ('pos', pos), ('focus', frame['focus'])):
		home.setProperty(NEXT + 'at.' + name, str(value))
	xbmc.executebuiltin('Skin.TimerStart(lumen_unlike)')


def _turned(frame):
	home = _home()
	for _ in range(100):
		if home.getProperty(FOCUS) == str(frame['focus']):
			break
		time.sleep(0.01)
	_forget(frame)


# What the full list asks for when it is all that the stack holds: while it still does, the list is the page under this one in
# Kodi's own history as well, whose Back is quicker (Includes_Lumen.xml L_NavOwn)
OWN = 'lumen.nav.own'


def _load():
	try:
		stack = json.loads(_home().getProperty(STACK) or '[]')
		return stack if isinstance(stack, list) else []
	except ValueError:
		return []


def _save(stack):
	home = _home()
	home.setProperty(OWN, stack[0]['props'].get('list.query', '') if len(stack) == 1 and stack[0]['page'] == LIST else '')
	if stack:
		home.setProperty(STACK, json.dumps(stack[-DEPTH:]))
	else:
		home.clearProperty(STACK)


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
	for _ in range(60):  # a plugin call's save may still be at it; the service does one after the other
		if not home.getProperty(SNAPPING):
			break
		time.sleep(0.05)
	try:
		saved = json.loads(home.getProperty(SNAP) or '{}')
	except ValueError:
		saved = {}
	home.clearProperty(SNAP)
	home.clearProperty(SNAP_ID)
	return saved.get('props') if saved.get('page') == page else None


def push(params):
	"""action=nav_push&page=<window being left>&base=<the window under it>&focus=<row>&pos=<card, from 1>[&snap=1 | &like=1]:
	remember the page. Runs beside the click that opens the next page; it only reads properties that click leaves
	alone (a cast card sets lumen.person.*, a person's card lumen.movie.* / lumen.show.*), or, with snap=1, the copy
	nav_snap saved."""
	page = _int(params.get('page'))
	if page not in PAGES:
		return
	props = _snapped(page) if params.get('snap') else None
	frame = {'page': page, 'base': _int(params.get('base')) or page, 'focus': _int(params.get('focus')),
	         'pos': max(_int(params.get('pos')) - 1, 0)}
	if params.get('like'):  # the page has the other list by now
		kept = {'list.title': 'title', 'list.query': 'query', **{'list.ref.' + what: 'old.' + what for what in CARD}}
		props = {name: value for name, of in kept.items() for value in [_home().getProperty(KEPT + of)] if value}
		frame.update(like=_screen(), end=max(_int(_home().getProperty(KEPT + 'count')) - 1, 0))
	frame['props'] = _props(page) if props is None else props
	stack = _load()
	stack.append(frame)
	_save(stack)


def _window():
	"""The active window as the skin numbers it: Kodi adds 10000 to a skin's custom window ids (1154 is 11154)."""
	current = xbmcgui.getCurrentWindowId()
	return current - 10000 if 11000 <= current < 12000 else current


IDENTITY = {MOVIE: 'movie.id', SHOW: 'show.id', EPISODE: 'ep.key', PERSON: 'person.id', LIST: 'list.query'}


def _same(frame):
	"""Whether a frame is the page now showing: its title's id is the one the page shows."""
	field = IDENTITY.get(frame.get('page'))
	if not field or frame.get('page') != frame.get('base'):  # the episode dialog over the show page: as before
		return True
	return (frame.get('props') or {}).get(field, '') == _home().getProperty('lumen.' + field)


def back():
	"""action=nav_back (Back on a page while the stack holds something): the page on top of the stack, as it was. Returns what is
	left to do later (actions.py)."""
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
		return None
	frame = stack.pop()
	_save(stack)
	home = _home()
	page = frame.get('page')
	props = frame.get('props') or {}
	if page == current == MOVIE and frame.get('focus') and home.getProperty(TURNS):
		_turn(frame)
		return lambda: _turned(frame)
	if page == current == LIST and frame.get('like') and not xbmc.getCondVisibility('Skin.HasSetting(lumen_lite)'):
		_unlike(frame)
		return lambda: _turned(frame)
	for ns in PAGES.get(page, ()):
		for field in FIELDS[ns]:
			key = '%s.%s' % (ns, field)
			if props.get(key):
				home.setProperty('lumen.' + key, props[key])
			else:
				home.clearProperty('lumen.' + key)
	base = frame.get('base') or page
	number = _int(props.get('ep.number'))
	if page == EPISODE and base == SHOW and number:  # the show page under the episode: on that episode, for the episode page's own Back
		home.setProperty(EPISODE_AT, str(number - 1))
	if frame.get('focus'):
		home.setProperty(POS, str(frame.get('pos') or 0))
		home.setProperty(FOCUS, str(frame['focus']))
	if page == EPISODE:
		peek()  # the page under the episode page loads behind it
	# The window is in Kodi's history, or goes on top of it: Kodi's own Back from the last page left on the stack
	# then leads where it did before (to Home, or the full list)
	xbmc.executebuiltin('ActivateWindow(%d)' % base)
	if page == EPISODE:
		xbmc.executebuiltin('ActivateWindow(%d)' % EPISODE)
	return lambda: _forget(frame)


def _forget(frame):
	"""The cursor goes to its card once the row is there. A row that never got that far: don't move the focus there later."""
	settle(lambda secs: xbmc.sleep(int(secs * 1000)), FOCUS_FOR)
	home = _home()
	if (home.getProperty(FOCUS), home.getProperty(POS)) == (str(frame.get('focus')), str(frame.get('pos') or 0)):
		home.clearProperty(FOCUS)
	if frame.get('page') == MOVIE and str(frame.get('focus')).startswith('119') and xbmc.getCondVisibility('Window.IsActive(1154) + Control.HasFocus(1178)'):
		xbmc.executebuiltin('SetFocus(1180)')  # until then a button without looks has the focus there
