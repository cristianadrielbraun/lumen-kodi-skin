"""What you have: Kodi's library (library.py) and Lumen's finished downloads, together, as Home's Library tab shows it.

The tab has three looks, of which Lumen settings > Home > Library has the one to show (skin.lumen, tools/build_library_tab.py):
walls of posters under tabs, rows like Home's, or a list of sections with a wall beside it. All of them take their cards from here:
  action=mine        titles: media movie, tv or none (both); sort added (what came last first), title or year; only=unwatched;
                     row=1: as many as a row of Home has, and See all
  action=mine_jobs   downloads: which=active (running, waiting and failed) or done
  action=mine_order  a wall in another order (what=sort: the next one), or without what was watched, or with it again (what=only); its media as above
and the rest from Home properties, publish():
  lumen.lib.tab            the tab is there: Kodi's library has something, or downloads are on
  lumen.lib.movies, .shows, .unwatched, .running, .done    how many there are, as it is written; empty for none
  lumen.lib.at             the wall that is open under the tabs: movies, tv or downloads
  lumen.lib.rev            changes when the lists have to load again (v in their addresses, and each card's rev: a wall that has these stays)
  lumen.lib.only.<wall>    the wall is without what was watched, until Kodi closes; its order is a skin setting, lumen_library_sort_<wall>
  lumen.lib.empty          a wall lets go of its cards (order())
What the downloads page says while something downloads is downloads.publish_page()'s.
"""
import os
import threading
import time
from urllib.parse import urlencode

import xbmcgui

from lumen import bar, cards, config, library, paths
from lumen.lang import t

SORTS = ('added', 'title', 'year')  # added: also when the skin's setting is empty
WALLS = {'movie': (1411, 1451), 'tv': (1412, 1452), 'both': (1453,)}  # the skin's lists of each
SOME = 20  # titles without any picture that TMDb is asked about while the user waits
WHERE = (('movies', 'lumen.lib.movies'), ('tv', 'lumen.lib.shows'), ('downloads', 'lumen.dl.enabled'))  # lumen.lib.at, and what has to be there for it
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


def page(params):
	"""action=mine: [Card]."""
	from lumen import refresh
	media, sort = params.get('media'), params.get('sort')
	found = [title for kind in ((media,) if media else ('movie', 'tv')) for title in titles(kind)]
	if params.get('only') == 'unwatched':
		found = [title for title in found if not title.done]
	named = {'title': lambda title, item: library.alphabetical(item['label']), 'year': lambda title, item: (-int(item['meta'].get('year') or 0), item['label'])}.get(sort)
	found.sort(key=lambda title: title.added, reverse=True)
	limit = None
	if params.get('row'):
		from lumen.sources import LIST_LIMIT
		limit = config.row_limit() or LIST_LIMIT
	f = refresh.fetcher()
	there = found[:limit + 1] if limit and not named else found
	bare = {(title.media, title.tmdb) for title in there if not title.id}  # only downloaded: Kodi has no picture of them
	items = library.items(f, there, 0)
	missing = [title for title, item in zip(there, items) if (title.media, title.tmdb) in bare and not item['art'].get('poster')][:SOME]
	if missing:
		fetched = dict(zip(missing, library.items(f, missing, SOME)))
		items = [fetched.get(title, item) for title, item in zip(there, items)]
	if named:  # as they are called here, which Kodi may not know
		pairs = sorted(zip(there, items), key=lambda pair: named(*pair))
		there, items = [title for title, _ in pairs], [item for _, item in pairs]
	if library.keeper:
		library.keeper.look()
	more, look, out = bool(limit) and len(items) > limit, cards.Look(), []
	if limit and not look.lite:  # these have a page behind them, with the top bar's glass over it
		bar.attach(items[:limit], os.path.join(paths.PROFILE, 'bar'), refresh.log, wait=False)
	for title, item in list(zip(there, items))[:limit]:
		card = cards.of(item, look, mine=True)
		p = card.props
		brief = p.get('year'), p.get('rating') and 'TMDb ' + p['rating'], p.get('mins') and t('%d min') % int(p['mins'])
		p['facts'], p['brief'] = ('  •  '.join(filter(None, some)) for some in ((brief[0], p.get('genre'), *brief[1:]), brief))
		p['rev'] = params.get('v') or ''
		if title.done:
			p.update(watched='1', extra='1')
		out.append(card)
	if more:
		query = {k: v for k, v in params.items() if k in ('media', 'sort', 'only') and v}
		out.append(cards.of(cards.more(params.get('title') or 'Your library', cards.PLUGIN + urlencode(dict(query, action='mine'))), look))
	return out


def jobs(params):
	"""action=mine_jobs: [Card] of the downloads that are running, waiting or failed, or of those done, the last first."""
	from lumen import downloads
	done = params.get('which') == 'done'
	some = [job for job in downloads.status().get('jobs', []) if (job['status'] == 'done') == done]
	return downloads.job_cards(downloads._order(some)[:config.row_limit() if params.get('row') else None], whole=True)


def order(params):
	"""action=mine_order. Kodi keeps the cursor on its title when a list loads again, wherever that one is now, and at its number when that one is gone;
	a wall in another order starts at its top. So the cursor goes to the first card, and the wall loses its cards before it gets the others."""
	import xbmc
	wall = params.get('media') or 'both'
	home, name = xbmcgui.Window(10000), 'lumen_library_sort_' + wall
	for i in WALLS[wall]:
		if xbmc.getCondVisibility('Control.IsVisible(%d)' % i):  # the look that shows has one of them
			home.getControl(i).selectItem(0)
	home.setProperty('lumen.lib.empty', wall)
	try:
		until = time.monotonic() + 1
		while time.monotonic() < until and any(xbmc.getCondVisibility('Integer.IsGreater(Container(%d).NumItems,0)' % i) for i in WALLS[wall]):
			time.sleep(0.02)
		if params.get('what') == 'only':
			home.setProperty('lumen.lib.only.' + wall, '' if home.getProperty('lumen.lib.only.' + wall) else 'unwatched')
		else:
			now = xbmc.getInfoLabel('Skin.String(%s)' % name)
			xbmc.executebuiltin('Skin.SetString(%s,%s)' % (name, SORTS[(SORTS.index(now) + 1) % len(SORTS) if now in SORTS else 1]), True)
	finally:
		home.clearProperty('lumen.lib.empty')


def there():
	"""The tab has something to show, or a place for it."""
	from lumen import downloads
	return downloads.enabled() or bool(library.have())


def _number(n):
	from lumen import lang
	return '{:,}'.format(n).replace(',', '.' if lang.ui_chain() else ',') if n else ''


def _signature():
	"""What the lists are made from: the library, the finished downloads, the watched marks, and how cards look."""
	from lumen import lang, show
	try:
		st = os.stat(library.FILE)
		index = st.st_mtime_ns, st.st_size
	except OSError:
		index = None
	from lumen import downloads
	every = downloads.status().get('jobs', [])
	return (index, sorted(job['id'] for job in every if job['status'] == 'done'), show.watched_count(), lang.signature(), config.lite(),
	        config.small_gui(), config.gui_font()), sum(job['status'] != 'done' for job in every)


def flag():
	"""Whether the tab is there: cheap, for the service to say it first thing. When it goes while it is open, the cursor goes to Movies first."""
	from lumen import downloads
	is_there, page = there(), xbmcgui.Window(10000).getProperty('lumen.page')
	if (page == 'library' and not is_there or page == 'downloads' and not downloads.enabled()) and config.in_front(10000):  # downloads: a skin from before 0.25.0
		import xbmc
		xbmc.executebuiltin('SetFocus(9002)', True)
	_set('lumen.lib.tab', '1' if is_there else '')


def _set(name, value):
	home = xbmcgui.Window(10000)
	if home.getProperty(name) != value:
		home.setProperty(name, value)


def publish(force=False):
	"""Tell the skin what there is, when it has changed. The service: often, as asking costs little."""
	with _lock:
		sig, running = _signature()
		if force or sig != _said['sig']:
			movies, shows = titles('movie'), titles('tv')
			_set('lumen.lib.movies', _number(len(movies)))
			_set('lumen.lib.shows', _number(len(shows)))
			_set('lumen.lib.unwatched', _number(sum(not title.done for title in movies + shows)))
			_set('lumen.lib.done', _number(len(sig[1])))
			_set('lumen.lib.rev', '%d' % (time.time() * 10))
			_said['sig'] = sig
		_set('lumen.lib.running', _number(running))
		flag()
		home = xbmcgui.Window(10000)
		if not home.getProperty(dict(WHERE).get(home.getProperty('lumen.lib.at'), 'lumen.lib.none')):  # that wall isn't there (any more): the first that is
			_set('lumen.lib.at', next((at for at, needs in WHERE if home.getProperty(needs)), ''))
