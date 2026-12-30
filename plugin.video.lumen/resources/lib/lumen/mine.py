"""What you have: Kodi's library (library.py) and Lumen's finished downloads, together, as Home's Library tab shows it.

The tab begins with the Overview (overview.py), and has four views, of which Lumen settings > Home > Library has the one to show
(skin.lumen, tools/build_library_tab.py): its sections are tabs or a menu at the side, and its titles posters or lines with what is known of
their files. All of them take their cards from here:
  action=mine        titles: media movie, tv or none (both); sort added (what came last first), title or year; only=unwatched, and the
                     other filters (browse.py); wall: whose they are, when media doesn't tell: all. files: with what the lines say
                     (_details()), and the plot this wide, in as many lines as most
  action=mine_sets, mine_set   the collections, and the movies of one (browse.py)
  action=mine_jobs   downloads: which=active (running, waiting and failed) or done
  action=mine_order  a wall in another order; its media as above (what=only: without what was watched, or with it again: skins up to 0.27.0)
and the rest from Home properties, publish():
  lumen.lib.tab            there is something in the tab: in Kodi's library, or downloads are on
  lumen.lib.all            how many movies and shows, when there are both
  lumen.lib.movies, .shows, .unwatched, .running, .done, .sets, .gaps    how many there are, as it is written; empty for none
  lumen.lib.unknown        how many files Kodi couldn't identify, for the Manage button (identify.py, whose action is mine_manage)
  lumen.lib.at             the wall that is open under the tabs: all, movies, tv, sets, downloads or manage
  lumen.lib.beside         the one that Manage was opened from: its tab and its buttons stay (the skin sets it)
  lumen.lib.tiled          Manage was opened from its tile (overview.py), not from its button
  lumen.lib.rev            changes when the lists have to load again (v in their addresses, and each card's rev: a wall that has these stays)
  lumen.lib.only.<wall>    as mine_order's only; a wall's order is a skin setting, lumen_library_sort_<wall>
  lumen.lib.o.<wall>       another one for now, as it goes in its address: what the Overview's Recently added leads to
  lumen.lib.in             a section shows, not the Overview
  lumen.lib.empty          a wall lets go of its cards (order())
What the downloads page says while something downloads is downloads.publish_page()'s.
"""
import os
import threading
import time
from urllib.parse import urlencode

import xbmcgui

from lumen import browse, cards, chosen, config, identify, library, wrap
from lumen.lang import t

SORTS = ('added', 'title', 'year')  # added: also when the skin's setting is empty
# by what is known of them, (title, item); rating: only in rows of Home, and one that few have voted for comes after the others
ORDERS = {'title': lambda title, item: library.alphabetical(item['label']), 'year': lambda title, item: (-int(item['meta'].get('year') or 0), item['label']),
          'rating': lambda title, item: (int(item['meta'].get('votes') or 0) < 100, -float(item['meta'].get('rating') or 0), item['label'])}
WALLS = {'movie': (1411, 1451), 'tv': (1412, 1452), 'both': (1453,), 'all': (1414, 1457)}  # the skin's lists of each
LIST = 11153, 1170  # the full-list page, and its list
SOME = 20  # titles without any picture that TMDb is asked about while the user waits
WHERE = (('all', 'lumen.lib.all'), ('movies', 'lumen.lib.movies'), ('tv', 'lumen.lib.shows'), ('sets', 'lumen.lib.sets'), ('downloads', 'lumen.dl.enabled'))  # lumen.lib.at, and what has to be there for it
_lock, _said = threading.Lock(), {'sig': None}


def _done(media):
	"""{tmdb: [its finished downloads]} of one kind."""
	from lumen import downloads
	out = {}
	for job in downloads.status().get('jobs', []):
		if job['status'] == 'done' and job.get('tmdb_id') and (job['media'] == 'movie') == (media == 'movie'):
			out.setdefault(str(job['tmdb_id']), []).append(job)
	return out


def titles(media):
	"""[library.Title] of the movies or shows you have, whichever way they came."""
	from lumen import downloads, history
	have, done = library.known(media), _done(media)
	if done:
		seen = downloads.watched([job for jobs in done.values() for job in jobs])
		halfway = {str(p[1]): p[5] for p in history.paused('movie')} if media == 'movie' and history.leads() else {}
	for tmdb, jobs in done.items():
		came = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(max(job.get('finished') or 0 for job in jobs))), 0
		watched, old = all(job['id'] in seen for job in jobs), have.get(tmdb)
		if old:
			have[tmdb] = old._replace(added=max(old.added, came), done=old.done or watched if media == 'movie' else old.done and watched)
		else:
			have[tmdb] = library.Title(media, tmdb, jobs[0]['title'], 0, 0, halfway.get(tmdb) or 0, '', '', came, watched)
	return list(have.values())


def files():
	"""{'movie:<tmdb>', 'episode:<show's tmdb>:<season>:<episode>'} of all you have (cards.job_id)."""
	return library.have() | {i for i, job in cards.downloads().items() if job.get('status') == 'done'}


def owned(items):
	"""Of stored movies and episodes, those you have: Continue Watching, when Home shows nothing else."""
	have = files()
	return [item for item in items if cards.job_id(item) in have]


def shown(titles):
	"""Titles as they are stored in a row, with what is known of them; TMDb is only asked about some that have no picture otherwise."""
	from lumen import refresh
	f = refresh.fetcher()
	items = library.items(f, titles, 0)
	missing = [title for title, item in zip(titles, items) if title.id <= 0 and not item['art'].get('poster')][:SOME]  # Kodi has none of those
	if missing:
		fetched = dict(zip(missing, library.items(f, missing, SOME)))
		items = [fetched.get(title, item) for title, item in zip(titles, items)]
	return items


def row(f, spec):
	"""The titles of a row of Home that shows what you have, filtered (config.own_row): the same as that filter leaves of the Library tab's wall."""
	from lumen.sources import LIST_LIMIT
	media, by, sort = spec['media'], browse.now_called(spec.get('by') or {}), spec.get('sort')
	if not library.there():  # just added, or the service hasn't come to it yet
		library.build()
		library._resolve(f)
	short_of = browse.gaps() if 'gaps' in by else {}
	found = sorted((title for title in titles(media) if 'only' not in by or not title.done), key=lambda title: title.added, reverse=True)
	some = [(title, item) for title, item in zip(found, library.items(f, found, library.FULL)) if browse.fits(browse.facts(title, item['meta'], short_of.get(title.tmdb)), by)]
	if sort in ORDERS:
		some.sort(key=lambda pair: ORDERS[sort](*pair))
	f.more[spec['key']] = len(some) > LIST_LIMIT
	some = some[:LIST_LIMIT]
	metas = f.details_many([(media, title.tmdb) for title, _ in some])
	if library.keeper:
		library.keeper.look()
	return [library._item(meta, title) if meta else item for meta, (title, item) in zip(metas, some)]


def path(spec):
	"""Its See all: the full list with the same filter, which can be changed there."""
	return cards.PLUGIN + urlencode({'action': 'mine', 'media': spec['media'], 'sort': spec.get('sort') or 'added', 'title': spec['title'], **browse.now_called(spec.get('by') or {})})


def _files(media):
	"""{tmdb: (size, lines)} of the movies or shows you have, whichever way they came; 0 for what isn't known (yet)."""
	from lumen import downloads, files
	out, done = library.sizes(media), _done(media)
	known = files._known([downloads.local_path(job) for jobs in done.values() for job in jobs if job.get('dest')]) if media == 'movie' and done else {}
	for tmdb, jobs in done.items():
		size, lines = out.get(tmdb, (0, 0))
		out[tmdb] = size + sum(int(job.get('size') or 0) for job in jobs), max([lines] + [files._lines(known.get(downloads.local_path(job)) or {}) for job in jobs if job.get('dest')])
	return out


def _details(p, title, size, lines, own, lacks, params):
	"""What a line of the views with details says of a title: what (a movie's quality, how many episodes), lacks (what says so is in amber), size;
	and beside the lines: file (the first, but how many episodes there are, which the brief facts say, and the size) and lines (the plot)."""
	from lumen import files
	quality = files._picture({'lines': lines}) if title.media == 'movie' and lines else ''
	episodes = '' if not own else t('%d of %d') % (own.have, own.aired) if own.have < own.aired else t('1 episode') if own.have == 1 else t('%d episodes') % own.have
	size = files.size(size)
	p.update(what=lacks or quality or episodes, lacks='1' if lacks else '', size=size, file='  •  '.join(filter(None, (quality or lacks, size))),
	         lines=wrap.lines(' '.join(p.get('plot', '').replace('[CR]', ' ').split()), int(params['files']), most=int(params.get('most') or 6)))


def page(params):
	"""action=mine: [Card]."""
	media, sort = params.get('media'), params.get('sort')
	by = browse.asked(params)
	wall = (params.get('wall') or media or 'both') if 'v' in params else 'list'  # v: the tab's own walls have it
	found = [title for kind in ((media,) if media else ('movie', 'tv')) for title in titles(kind)]
	owned = browse.owned() if media != 'movie' else {}
	short_of = {tmdb: own.gap for tmdb, own in owned.items() if own.gap.missing or own.gap.whole}
	named = ORDERS.get(sort)
	found.sort(key=lambda title: title.added, reverse=True)
	there, items = found, shown(found)
	every = [browse.facts(title, item['meta'], title.media == 'tv' and short_of.get(title.tmdb)) for title, item in zip(there, items)]
	browse.remember(wall, every)
	if wall == 'list':
		_set('lumen.lib.said.list', browse.said(by))
	if by:
		some = [n for n, one in enumerate(every) if browse.fits(one, by)]
		there, items = [there[n] for n in some], [items[n] for n in some]
	if named:  # as they are called here, which Kodi may not know
		pairs = sorted(zip(there, items), key=lambda pair: named(*pair))
		there, items = [title for title, _ in pairs], [item for _, item in pairs]
	letters = browse.publish_marks(wall, [(item['label'], int(item['meta'].get('year') or 0)) for item in items], sort)
	if library.keeper:
		library.keeper.look()
	sizes = {kind: _files(kind) for kind in ((media,) if media else ('movie', 'tv'))} if params.get('files') else None
	if sizes and library.keeper:
		library.keeper.measure()
	look, out = cards.Look(), []
	for n, (title, item) in enumerate(zip(there, items)):
		card = cards.of(item, look, mine=True)
		p = card.props
		brief = p.get('year'), p.get('rating') and 'TMDb ' + p['rating'], p.get('mins') and t('%d min') % int(p['mins'])
		much, lacks = (browse.much(owned.get(title.tmdb)), browse.short(short_of.get(title.tmdb), on_card=True)) if title.media == 'tv' else ('', '')
		p['facts'], p['brief'] = ('  •  '.join(filter(None, some)) for some in ((brief[0], p.get('genre'), *brief[1:], much), (brief[0], much) if much else brief))
		p['rev'] = params.get('v') or ''
		if n in letters:
			p['jump'] = letters[n]
		if sizes:
			_details(p, title, *sizes[title.media].get(title.tmdb, (0, 0)), owned.get(title.tmdb) if title.media == 'tv' else None, lacks if 'gaps' in by else '', params)
		if lacks and 'gaps' in by:
			p.update(badge=lacks, extra='1')
		if title.done:
			p.update(watched='1', extra='1')
		out.append(card)
	return out


def jobs(params):
	"""action=mine_jobs: [Card] of the downloads that are running, waiting or failed, or of those done, the last first."""
	from lumen import downloads
	done = params.get('which') == 'done'
	some = [job for job in downloads.status().get('jobs', []) if (job['status'] == 'done') == done]
	return downloads.job_cards(downloads._order(some), whole=True)


def to_top(wall):
	"""The cursor of a wall's list goes to its first card."""
	import xbmc
	window = xbmcgui.Window(LIST[0] if wall == 'list' else 10000)  # a name for it: Kodi crashes when a control outlives its window's object
	for i in LIST[1:] if wall == 'list' else WALLS[wall]:
		if wall == 'list' or xbmc.getCondVisibility('Control.IsVisible(%d)' % i):  # the look that shows has one of them
			window.getControl(i).selectItem(0)


def afresh(wall, change):
	"""change(): the wall has other cards from now on, or in another order. Kodi keeps the cursor on its title when a list loads again, wherever that
	one is now, and at its number when that one is gone; a wall in another order starts at its top. So the cursor goes to the first card, and the
	wall loses its cards before it gets the others."""
	import xbmc
	home = xbmcgui.Window(10000)
	to_top(wall)
	home.setProperty('lumen.lib.empty', wall)
	try:
		until = time.monotonic() + 1
		while time.monotonic() < until and any(xbmc.getCondVisibility('Integer.IsGreater(Container(%d).NumItems,0)' % i) for i in WALLS[wall]):
			time.sleep(0.02)
		change()
	finally:
		home.clearProperty('lumen.lib.empty')


def order(params):
	"""action=mine_order."""
	import xbmc
	wall = params.get('media') or 'both'
	home, name = xbmcgui.Window(10000), 'lumen_library_sort_' + wall

	def change():
		if params.get('what') == 'only':
			home.setProperty('lumen.lib.only.' + wall, '' if home.getProperty('lumen.lib.only.' + wall) else 'unwatched')
		else:
			now = 'added' if home.getProperty('lumen.lib.o.' + wall) else xbmc.getInfoLabel('Skin.String(%s)' % name)
			home.clearProperty('lumen.lib.o.' + wall)
			xbmc.executebuiltin('Skin.SetString(%s,%s)' % (name, SORTS[(SORTS.index(now) + 1) % len(SORTS) if now in SORTS else 1]), True)
	afresh(wall, change)


def there():
	"""The tab has something to show, or downloads are on."""
	from lumen import downloads
	return downloads.enabled() or bool(library.have())


def _number(n):
	from lumen import lang
	return '{:,}'.format(n).replace(',', '.' if lang.ui_chain() else ',') if n else ''


def _signature():
	"""What the lists are made from: the library, the finished downloads, the watched marks, and how cards look."""
	from lumen import lang, show
	index = []
	for path in (library.FILE, identify.LEFT, identify.SAID, chosen.FILE):
		try:
			st = os.stat(path)
			index.append((st.st_mtime_ns, st.st_size))
		except OSError:
			index.append(None)
	from lumen import downloads
	every = downloads.status().get('jobs', [])
	return (index, sorted(job['id'] for job in every if job['status'] == 'done'), show.watched_count(), lang.signature(), config.lite(),
	        config.small_gui(), config.gui_font()), sum(job['status'] != 'done' for job in every)


def flag():
	"""Whether there is something in the tab: cheap, for the service to say it first thing."""
	_set('lumen.lib.tab', '1' if there() else '')


def _set(name, value):
	home = xbmcgui.Window(10000)
	if home.getProperty(name) != value:
		home.setProperty(name, value)


def publish(force=False):
	"""Tell the skin what there is, when it has changed. The service: often, as asking costs little."""
	with _lock:
		sig, running = _signature()
		movies = shows = None
		if force or sig != _said['sig']:
			movies, shows = titles('movie'), titles('tv')
			_set('lumen.lib.all', _number(len(movies) + len(shows)) if movies and shows else '')
			_set('lumen.lib.movies', _number(len(movies)))
			_set('lumen.lib.shows', _number(len(shows)))
			_set('lumen.lib.unwatched', _number(sum(not title.done for title in movies + shows)))
			_set('lumen.lib.sets', _number(len(browse.sagas(movies))))
			_set('lumen.lib.gaps', _number(sum(bool(gap.missing) for gap in browse.gaps().values())))
			_set('lumen.lib.done', _number(len(sig[1])))
			_set('lumen.lib.unknown', _number(len(identify.waiting())))
			_set('lumen.lib.rev', '%d' % (time.time() * 10))
			if library.keeper and _said['sig'] and sig[1] != _said['sig'][1]:  # a download is there, or gone: those rows have them too
				library.keeper.change(rows=True)
			_said['sig'] = sig
		_set('lumen.lib.running', _number(running))
		flag()
		from lumen import overview
		overview.publish(sig, movies, shows, force)
		home = xbmcgui.Window(10000)
		if home.getProperty('lumen.lib.at') != 'manage' and not home.getProperty(dict(WHERE).get(home.getProperty('lumen.lib.at'), 'lumen.lib.none')):  # that wall isn't there (any more): the first that is
			_set('lumen.lib.at', next((at for at, needs in WHERE if home.getProperty(needs)), 'movies'))  # none: it says how to add a folder
