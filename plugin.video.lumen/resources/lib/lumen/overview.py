"""The Overview: what Home's Library tab opens with, unless Lumen settings > Home > Library > Show overview is off.

It lists no titles. It is a page of tiles, each of which leads to its section of the library, in the view that the settings have
(skin.lumen, tools/build_library_tab.py): what you can go on with, what came last, and then as many of the others as have something in
them. publish() says which those are:
  lumen.over.n             how many tiles there are below the two at the top; empty: there is no title, and no Overview
  lumen.over.<n>.kind      what the n-th is, from 1: movies, tv, unwatched, sets, downloads (downloading while there are some to come), missing, space, manage
  lumen.over.<n>.name, .big, .line    its name, its number, and what it says under that
  lumen.over.<n>.warn      that line is in amber
  lumen.over.<n>.step      a bar this full (the picture's name: downloads._step)
  lumen.over.<n>.p1 to p20 posters, the last one that came first: as many as lie over each other on the widest tile; three for the downloads
  lumen.over.<n>.more<k>   how many titles there are besides k that are seen; empty: none. For each k that a tile of the skin has room for (SEEN)
  lumen.over.new.p<n>, .more<k>    the same of what came last
  lumen.over.new.big       how many titles you have: the tile shows the last ones, whenever they came
  lumen.over.go            there is something to go on with, that you have; it changes when that does. The tile is a list of that one card
                           (action=mine_continue), so that it opens as any card does
  lumen.manage.<n>.do, .name, .line, .icon    the n-th of what Manage has, from 1, for its section (identify.py: choices())
go() is what the tiles do, and what leads back to them.
"""
import os
import time
import zlib

import xbmc
import xbmcgui

from lumen import cards, config, paths
from lumen.lang import t

SLOTS = 8  # tiles the skin has room for, below the first two
MANAGE = 8  # and what Manage's list has room for (tools/build_library_tab.py: CHOICES)
HERE, TILES = 'lumen.lib.in', 1500  # set while one of the sections shows; the skin's group of tiles
OFF = 'lumen_no_overview'
POSTERS, LOADED = 20, 3  # on a tile (tools/build_library_tab.py: CARDS), and on the downloads'
SEEN = (4, 5, 6, 8, 9, 14, 20)  # how many posters stay in sight with the focus, on tiles of the widths there are (tools/build_library_tab.py: in_line())
NEW_SEEN = (5, 12)  # and on Recently added
WAIT = 2.5  # seconds for a section to have its titles
_said = {'sig': None}

# where each section is: under the tabs (the tab, its list), and in the side menu (its list). tools/build_library_tab.py
TABS = {'all': (1409, 1414), 'movies': (1401, 1411), 'tv': (1402, 1412), 'sets': (1408, 1413), 'downloads': (1403, 1160)}
SIDE = {'all': 1457, 'movies': 1451, 'tv': 1452, 'unwatched': 1453, 'sets': 1456, 'downloading': 1454, 'downloaded': 1455, 'manage': 1490}
MENU = 1440  # that menu
# its lines from the top, and what each needs to be there
LINES = (('all', ('lumen.lib.all',)), ('movies', ('lumen.lib.movies',)), ('tv', ('lumen.lib.shows',)), ('unwatched', ('lumen.lib.unwatched',)), ('sets', ('lumen.lib.sets',)),
         ('downloading', ('lumen.dl.enabled', 'lumen.lib.running')), ('downloaded', ('lumen.dl.enabled',)), ('manage', ('lumen.lib.rev',)))
WALL = {'all': 'all', 'movies': 'movie', 'tv': 'tv'}  # a section's name as a wall's (browse.py)


def _stamp(path):
	try:
		return os.stat(path).st_mtime_ns
	except OSError:
		return None


def _row(media):
	return os.path.join(paths.PROFILE, 'widgets', config.CONTINUE[media] + '.json')


def going_on():
	"""The stored title you watched last and haven't finished, of those you have; None without any."""
	import json
	from lumen import mine
	some = []
	for media in config.PAGES:
		try:
			with open(_row(media), encoding='utf-8') as f:
				some += mine.owned(json.load(f).get('items') or [])[:1]
		except (OSError, ValueError):
			pass
	return max(some, key=lambda item: item.get('when') or '', default=None)


def continue_(params):
	"""action=mine_continue: [Card]."""
	from lumen import downloads
	item = going_on()
	if not item:
		return []
	card, resume = cards.of(dict(item, cw=True), cards.Look(), mine=True), item.get('resume')
	code = item.get('label2') if item['mediatype'] == 'episode' else ''
	left = downloads._duration(max(0, resume[1] - resume[0])) if resume and resume[1] > 100 else ''  # of 100: only the percent is known
	card.props.update(line='  ·  '.join(filter(None, (code, left))) or t('Next episode'), step=downloads._step(*resume) if resume else '', name='' if card.props.get('clearlogo') else card.label)
	return [card]


def _jobs():
	"""The downloads: ([those done, the last first], how many are to come, how many failed)."""
	from lumen import downloads
	every = downloads.status().get('jobs', [])
	return (sorted((job for job in every if job['status'] == 'done'), key=lambda job: job.get('finished') or 0, reverse=True),
	        sum(job['status'] in downloads.ACTIVE for job in every), sum(job['status'] == 'failed' for job in every))


def _downloads():
	"""The tile of the downloads, there as long as they are on."""
	from lumen import downloads, mine
	done, coming, failed = _jobs()
	if coming:  # how far they are is the downloads page's to say, once a second: the skin has it from there
		return dict(kind='downloading', name=t('Downloading'), big=mine._number(coming))
	titles = list(dict.fromkeys(('tv' if job['media'] == 'episode' else 'movie', job['tmdb_id']) for job in done))  # a show once, however many episodes
	known = downloads._titles(titles[:3 * LOADED])
	posters = [poster for poster in (known[title].get('poster') for title in titles[:3 * LOADED]) if poster][:LOADED]
	return dict(kind='downloads', name=t('Downloads'), big=mine._number(len(done)), line=t('%d failed') % failed if failed else '' if done else t('Nothing downloaded yet'),
	            warn='1' if failed else '', **{'p%d' % n: poster for n, poster in enumerate(posters, 1)})


def _more(tile, many, seen):
	from lumen import mine
	for k in seen:
		left = many - k
		mine._set('%smore%d' % (tile, k), '' if left < 1 else '%d' % left if left < 1000 else '%dk' % (left // 1000))  # there is room for three figures


def _tiles(movies, shows):
	"""[{kind, name...}] of what there is."""
	from lumen import browse, downloads, identify, mine
	last = lambda some: sorted(some, key=lambda title: title.added, reverse=True)[:POSTERS]
	pictures = lambda some: {'p%d' % n: item['art'].get('poster') or '' for n, item in enumerate(mine.shown(some), 1)}
	out = []
	unseen = [title for title in movies + shows if not title.done]
	for kind, name, some in (('movies', t('Movies'), movies), ('tv', t('TV Shows'), shows), ('unwatched', t('Not watched'), unseen)):
		if some:
			out.append(dict(kind=kind, name=name, big=mine._number(len(some)), many=len(some), **pictures(last(some))))
	sagas = browse.sagas(movies)
	if sagas:
		out.append(dict(kind='sets', name=t('Collections'), big=mine._number(len(sagas)), many=len(sagas), **{'p%d' % n: saga.poster or saga.yours[0].poster for n, saga in enumerate(sagas[:POSTERS], 1)}))
	on, jobs = downloads.enabled(), downloads.index().values()
	if on:
		out.append(_downloads())
	missing = [len(gap.missing) for gap in browse.gaps().values() if gap.missing]
	if missing:
		out.append(dict(kind='missing', name=t('Missing episodes'), big=mine._number(sum(missing)), line=t('In 1 show') if len(missing) == 1 else t('In %d shows') % len(missing)))
	if on and any(job['status'] == 'done' for job in jobs):
		out.append(dict(kind='space', name=t('Space')))
	left = len(identify.waiting())
	out.append(dict(kind='manage', name=t('Manage'), big='', line=(t('1 file to identify') if left == 1 else t('%d files to identify') % left) if left else t('Folders and new files'), warn='1' if left else ''))
	return out[:SLOTS]


def publish(sig, movies, shows, force=False):
	"""Say what there is, when it has changed. sig: what the library's lists are made from (mine.py). force: also if not, as there are more details."""
	from lumen import downloads
	sig = sig, downloads.enabled(), _jobs()[1:], time.strftime('%j'), [_stamp(_row(media)) for media in config.PAGES]
	if sig == _said['sig'] and not force:
		return
	from lumen import identify, mine
	offers = identify.choices()
	for n in range(MANAGE):
		what, name, line = offers[n] if n < len(offers) else ('', '', '')
		for of, text in (('name', name), ('line', line), ('icon', identify.icon(what) if what else ''), ('do', what)):
			mine._set('lumen.manage.%d.%s' % (n + 1, of), text)
	movies, shows = movies or mine.titles('movie'), shows or mine.titles('tv')
	some = _tiles(movies, shows) if movies or shows else []
	for n in range(SLOTS):
		tile = some[n] if n < len(some) else {}
		for what in ('kind', 'name', 'big', 'line', 'warn', *('p%d' % k for k in range(1, POSTERS + 1))):
			mine._set('lumen.over.%d.%s' % (n + 1, what), str(tile.get(what) or ''))
		_more('lumen.over.%d.' % (n + 1), tile.get('many') or 0, SEEN)
	came = [item['art'].get('poster') or '' for item in mine.shown(sorted(movies + shows, key=lambda title: title.added, reverse=True)[:POSTERS])]
	for n in range(POSTERS):
		mine._set('lumen.over.new.p%d' % (n + 1), came[n] if n < len(came) else '')
	every = len(movies) + len(shows)
	mine._set('lumen.over.new.big', mine._number(every) if every else '')
	_more('lumen.over.new.', every, NEW_SEEN)
	item = going_on() if some else None
	mine._set('lumen.over.go', '%x' % zlib.crc32(str((item['path'], item.get('resume'), item.get('label2'), item['art'])).encode()) if item else '')
	if not item and _is('Control.HasFocus(1501)'):
		_focus(1502)  # that tile is gone
	mine._set('lumen.over.n', str(len(some)) if some else '')
	_said['sig'] = sig


# --- To a section, and back ------------------------------------------------------------------------------------------------

def _is(condition):
	return xbmc.getCondVisibility(condition)


def _until(condition, seconds=1.0):
	"""Whether it holds, once it does or that long after."""
	until = time.monotonic() + seconds
	while not _is(condition):
		if time.monotonic() > until:
			return False
		time.sleep(0.02)
	return True


def _focus(control, *more):
	xbmc.executebuiltin('SetFocus(%s)' % ','.join(str(one) for one in (control, *more)), True)


def go(params):
	"""action=mine_go: to a section of the library (to: a tile's kind, or recent), or back to the tiles (over)."""
	to, home = params.get('to'), xbmcgui.Window(10000)
	if to == 'over':
		if config.skin_bool(OFF) or not home.getProperty('lumen.over.n'):
			_focus(9004)
			return
		home.clearProperty(HERE)
		if _until('Control.IsVisible(%d)' % TILES):
			_focus(TILES)
		return
	from urllib.parse import urlencode
	from lumen import browse
	side = xbmc.getInfoLabel('Skin.String(lumen_library_view)') in ('columns', 'details_side')
	there = lambda name: all(home.getProperty(needs) for needs in dict(LINES)[name])
	everything = next((name for name in ('all', 'movies', 'tv') if there(name)), 'movies')
	section, by = {'recent': (everything, {}), 'missing': ('tv', {'gaps': '1'}), 'unwatched': ('unwatched', {}) if side else (everything, {'only': 'unwatched'}),
	               'downloading': ('downloading' if side else 'downloads', {}),
	               'downloads': (('downloading' if there('downloading') else 'downloaded') if side else 'downloads', {})}.get(to, (to, {}))
	wall = WALL.get(section)
	if wall:
		was = browse._chosen(wall), home.getProperty('lumen.lib.o.' + wall)
		now = by, '&sort=added' if to == 'recent' else ''
		other = was != now
		if other:  # its cards go before it is seen, for the others to start at the first one
			home.setProperty('lumen.lib.empty', wall)
			home.setProperty('lumen.lib.f.' + wall, '&' + urlencode(by) if by else '')
			home.setProperty('lumen.lib.said.' + wall, browse.said(by))
			home.setProperty('lumen.lib.o.' + wall, now[1])
	else:
		other = False
	try:
		if side:
			home.setProperty(HERE, '1')
			if not _until('Control.IsVisible(%d)' % MENU):
				return
			_focus(MENU, [name for name, _ in LINES if there(name)].index(section), 'absolute')
			target, at = SIDE[section], MENU
		else:
			home.setProperty('lumen.lib.at', section)
			home.setProperty(HERE, '1')
			at, target = TABS[section]
			if not _until('Control.IsVisible(%d)' % at):
				return
			_focus(at)
		shown = _until('Control.IsVisible(%d)' % target)
		if other:
			_until('Integer.IsEqual(Container(%d).NumItems,0)' % target)
	finally:
		if wall:
			home.clearProperty('lumen.lib.empty')
	if shown and _until('Integer.IsGreater(Container(%d).NumItems,0) + Control.HasFocus(%d) | !Control.HasFocus(%d)' % (target, at, at), WAIT) and _is('Control.HasFocus(%d)' % at):
		_focus(target, *((0, 'absolute') if other else ()))  # unless you went on meanwhile. Kodi keeps the line that the cursor was in, of what was there before
