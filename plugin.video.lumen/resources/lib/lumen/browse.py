"""Finding your way in Home's Library tab (mine.py) when there is much in it:

  jump        a wall that is sorted by title has letters at its side, one sorted by year its decades. page() of mine.py says here what the wall
              begins each of them with (marks()), and moving over them moves the wall (action=mine_jump)
  filter      the Filter button (action=mine_filter): only what wasn't watched, a genre, some years, a rating, a length, shows with
              missing episodes. What is chosen is kept until Kodi closes; it can be made a row of Home, which stays (manager.add_own)
  collections the movies you have that belong together (action=mine_sets, their cards; mine_set, the movies of one, yours and the others)
  missing     episodes that have aired and you don't have, of the shows in Kodi's library (action=mine_missing)

What TMDb says about a title that these go by is kept in the library's index (library.py: the tables fact and saga; learn()), so that
they cost little and work without internet.

Home properties (<wall>: movie, tv, all, sets, both, which has what wasn't watched, or list, the full-list page):
  lumen.jump.<wall>          the letters, one per line; empty when the wall has none
  lumen.jump.<wall>.<n>      the n-th letter, from 1
  lumen.jump.<wall>.at       where each begins, for jump()
  lumen.jump.to              which one the cursor is on: "<wall>:<n>" (the skin)
  lumen.lib.f.<wall>         what the wall is filtered by, as it goes in its address: &genre=Comedy&years=1990
  lumen.lib.said.<wall>      the same as the Filter button says it; empty: everything
  lumen.lib.sets, lumen.lib.gaps   how many collections, and how many shows with missing episodes, there are
"""
import collections
import json
import re
import threading
import time
from urllib.parse import parse_qsl, urlencode

import xbmc
import xbmcgui

from lumen import cards, config, library, net, wrap
from lumen.lang import t

SLOTS = 27  # letters the skin has room for (tools/build_library_tab.py)
SAGA_TTL = 7 * 86400  # seconds until a collection is asked about again: a new part of it
OVER = ('Ended', 'Canceled')  # shows of which no more episodes come
dialog = xbmcgui.Dialog()


def _home():
	return xbmcgui.Window(10000)


def _set(name, value):
	home = _home()
	if home.getProperty(name) != value:
		home.setProperty(name, value)


# --- What TMDb says about what you have -----------------------------------------------------------------------------

def _keys(titles):
	from lumen import lang
	return {title: lang.key('%s:%s' % (title.media, title.tmdb), titled=True) for title in titles}


def _yours():
	from lumen import mine
	return [title for media in ('movie', 'tv') for title in mine.titles(media)]


def _old(media, hit):
	"""Details that have to be fetched again, though they are kept: of a show that goes on, for its new episodes."""
	from lumen.sources import META_TTL
	return media == 'tv' and ('aired' not in hit['d'] or hit['d'].get('status') not in OVER and time.time() - hit['t'] > META_TTL)


def wanted(f):
	"""[(media, tmdb)] of the titles whose details aren't on disk, or are too old."""
	if not f.tmdb_token:
		return []
	keys = _keys(_yours())
	f._load(keys.values())
	return [(title.media, title.tmdb) for title, hit in ((title, f.meta.get(key)) for title, key in keys.items()) if not hit or _old(title.media, hit)]


def fetch(f, some):
	"""Ask TMDb about some titles. False when it can't be reached."""
	keys = [f._known(*pair)[0] for pair in some]
	for (media, _), key in zip(some, keys):
		hit = f.meta.get(key)
		if hit and _old(media, hit):
			hit['t'] = 0  # only here: should it not be had, what is on disk stays
	f.details_many(some)
	return any(f._known(*pair)[2] for pair in some)


def learn(f):
	"""Take what these pages go by out of the details that are kept. Whether something changed."""
	from lumen import lang
	yours = _yours()
	keys = _keys(yours)
	f._load(keys.values())
	facts = {}
	for title, key in keys.items():
		hit = f.meta.get(key)
		if hit:
			aired = hit['d'].get('aired')
			facts[title.media, title.tmdb] = hit['d'].get('collection') or 0, json.dumps(aired) if aired else ''
	before = {(media, tmdb): (collection, aired) for media, tmdb, collection, aired in library._read('SELECT media, tmdb, collection, aired FROM fact')}
	new = [(*title, *fact) for title, fact in facts.items() if before.get(title) != fact]
	belongs = {tmdb: fact[0] for (media, tmdb), fact in {**before, **facts}.items() if media == 'movie' and fact[0]}
	groups = collections.Counter(belongs.get(title.tmdb) for title in yours if title.media == 'movie')
	kept = {number: (spoken, at) for number, spoken, at in library._read('SELECT id, lang, at FROM saga')}
	ask = [number for number, many in groups.items() if number and many > 1 and (
		kept.get(number, ('', 0))[0] != lang.code() or time.time() - kept[number][1] > SAGA_TTL)]
	sagas = []
	if ask and f.tmdb_token:
		with net.ThreadPoolExecutor(4) as pool:
			sagas = [saga for saga in pool.map(lambda number: _saga(f, number), ask) if saga]
	if new or sagas:
		def write(con):
			con.executemany('INSERT OR REPLACE INTO fact VALUES (?, ?, ?, ?)', new)
			con.executemany('INSERT OR REPLACE INTO saga VALUES (?, ?, ?, ?, ?, ?, ?, ?)', sagas)
		library._run(write)
	return bool(new or sagas)


# --- Collections ----------------------------------------------------------------------------------------------------

SUFFIX = re.compile(r'\s*[-–:]?\s*[(\[]?\b(?:collection|colecci[oó]n)\b[)\]]?\s*$', re.I)
PREFIX = re.compile(r'^colecci[oó]n(?:\s+de)?\s+', re.I)

# A collection of which you have movies. parts: [[TMDb id, release date, title, plot, poster, picture, rating, votes]], by date; yours: [library.Title]
Saga = collections.namedtuple('Saga', 'id name plot poster fanart parts yours')


def _saga(f, number):
	"""A collection as TMDb has it: a line of the table; None when it can't be had."""
	from lumen import lang
	try:
		d = f.tmdb('/collection/%s' % number, language=lang.code())
	except Exception as e:
		library.log('collection %s: %s' % (number, e))
		return None
	name = d.get('name') or ''
	parts = sorted(([p['id'], p.get('release_date') or '', p.get('title') or '', p.get('overview') or '', p.get('poster_path') or '', p.get('backdrop_path') or '',
	                 p.get('vote_average') or 0, p.get('vote_count') or 0] for p in d.get('parts') or []), key=lambda p: (p[1] or '9', p[2]))
	from lumen.sources import FANART, POSTER, _img
	return (number, lang.code(), PREFIX.sub('', SUFFIX.sub('', name)) or name, d.get('overview') or '', _img(POSTER, d.get('poster_path')), _img(FANART, d.get('backdrop_path')),
	        json.dumps(parts, ensure_ascii=False), int(time.time()))


def sagas(movies):
	"""[Saga] of which you have two movies or more, by name. movies: mine.titles('movie')."""
	yours, groups = {title.tmdb: title for title in movies}, {}
	for tmdb, number in library._read("SELECT tmdb, collection FROM fact WHERE media = 'movie' AND collection > 0"):
		if tmdb in yours:
			groups.setdefault(number, []).append(yours[tmdb])
	found = [Saga(number, name, plot, poster, fanart, json.loads(parts), groups[number]) for number, name, plot, poster, fanart, parts in library._read(
		'SELECT id, name, plot, poster, fanart, parts FROM saga') if len(groups.get(number, ())) > 1]
	return sorted(found, key=lambda saga: library.alphabetical(saga.name))


def _out(saga):
	"""The parts that have come out, or you have."""
	today, yours = time.strftime('%Y-%m-%d'), {title.tmdb for title in saga.yours}
	return [part for part in saga.parts if part[1] and part[1] <= today or str(part[0]) in yours]


def sets(params):
	"""action=mine_sets: [Card] of the collections."""
	from lumen import mine
	look, out = cards.Look(), []
	found = sagas(mine.titles('movie'))
	sizes = mine._files('movie') if params.get('files') else {}
	if library.keeper:
		library.keeper.look()
		if params.get('files'):
			library.keeper.measure()
	at = publish_marks('sets', [(saga.name, 0) for saga in found], 'title')
	for n, saga in enumerate(found):
		parts, art = _out(saga), {'poster': saga.poster or saga.yours[0].poster, 'fanart': saga.fanart or saga.yours[0].fanart}
		have, every = len(saga.yours), max(len(parts), len(saga.yours))
		years, rated = [part[1][:4] for part in parts if part[1]], [part[6] for part in parts if part[7]]
		tally = t('You have %d of %d') % (have, every) if have < every else t('All %d movies') % every
		span = '' if not years else years[0] if years[0] == years[-1] else '%s–%s' % (years[0], years[-1])
		rating = '%.1f' % (sum(rated) / len(rated)) if rated else ''
		facts = '  •  '.join(filter(None, (tally, span, rating and 'TMDb ' + rating)))
		seen = all(title.done for title in saga.yours)
		shown = cards.art({'art': {k: v for k, v in art.items() if v}}, look.lite)
		out.append(cards.Card(saga.name, cards.PLUGIN + urlencode({'action': 'mine_set', 'id': saga.id}), dict(
			shown, more='true', query=urlencode({'action': 'mine_set', 'id': saga.id}), plot=wrap.lines(saga.plot), label2=tally if rating else '', genre=span if rating else '', rating=rating,
			facts=facts, brief=facts, what=t('%d of %d') % (have, every), **_lines_of(saga, sizes, params), badge=t('%d of %d') % (have, every) if have < every else '', watched='1' if seen else '',
			rev=params.get('v') or '', jump=at.get(n, ''), **{'extra': '1' if seen or have < every else '', **cards.missing(saga.name, shown)}), art=shown))
	return out


def _lines_of(saga, sizes, params):
	"""What a line of the views with details says of a collection (mine.py _details)."""
	from lumen import files
	if not params.get('files'):
		return {}
	size = files.size(sum(sizes.get(title.tmdb, (0, 0))[0] for title in saga.yours))
	return {'size': size, 'file': size,
	        'lines': wrap.lines(' '.join(saga.plot.split()), int(params['files']), most=int(params.get('most') or 6))}


def set_(params):
	"""action=mine_set: [Card] of the movies of a collection that have come out, in that order. Yours are marked as in every list."""
	from lumen import mine, refresh, sources
	movies = mine.titles('movie')
	yours = {title.tmdb: title for title in movies}
	saga = next((saga for saga in sagas(movies) if str(saga.id) == params.get('id')), None)
	if not saga:
		return []
	parts, f = _out(saga), refresh.fetcher()
	looked_for = _publish_set(saga)
	metas = f.details_many([('movie', part[0]) for part in parts])
	f.meta.save()
	out, look = [], cards.Look()
	for part, meta in zip(parts, metas):
		title = yours.get(str(part[0]))
		if not meta:  # without internet
			number, date, name, plot, poster, picture, rating, votes = part
			meta = library._own(title) if title else sources._meta('movie', dict(
				id=number, release_date=date, title=name, overview=plot, poster_path=poster, backdrop_path=picture, vote_average=rating, vote_count=votes))
		card = cards.of(library._item(meta, title) if title else sources._item(meta), look)
		if title and title.done:
			card.props.update(watched='1', extra='1')
		if str(part[0]) in looked_for and not card.props.get('mark'):
			card.props.update(mark='queued', extra='1')
		out.append(card)
	return out


def _lacking(saga):
	"""(the parts that are neither yours nor on their way, the TMDb ids of those that are looked for)."""
	from lumen import downloads, wanted
	jobs, yours = downloads.index(), {title.tmdb for title in saga.yours}
	looked_for = [tmdb for tmdb in wanted.ids(jobs) if any(str(part[0]) == tmdb for part in saga.parts)]
	return [part for part in _out(saga) if str(part[0]) not in yours and str(part[0]) not in looked_for and
	        (jobs.get(downloads.job_id('movie', part[0])) or {}).get('status') not in (*downloads.ACTIVE, 'done')], looked_for


def _publish_set(saga):
	"""The button of a collection's page: lumen.set.does, what it says (empty: nothing to do), and lumen.set.of, whose. The ids of those that are looked for."""
	from lumen import downloads
	home, (lacking, looked_for) = xbmcgui.Window(10000), _lacking(saga)
	many, soon = len(lacking), len(looked_for)
	says = ('' if not downloads.enabled() else (t('Download 1 missing movie') if many == 1 else t('Download %d missing movies') % many) if many else
	                 (t('Looking for 1 movie') if soon == 1 else t('Looking for %d movies') % soon) if soon else '')
	if not says and xbmc.getCondVisibility('Window.IsActive(1153) + Control.HasFocus(1421)'):
		xbmc.executebuiltin('SetFocus(1170)')  # the button goes
	home.setProperty('lumen.set.does', says)
	home.setProperty('lumen.set.id', str(saga.id))
	home.setProperty('lumen.set.of', 'action=mine_set&id=%s' % saga.id)
	return looked_for


def complete(params):
	"""action=set_complete&id=: download what is missing of a collection; when all of that is looked for already, how it is doing."""
	from lumen import follow, mine, sources, wanted
	saga = next((saga for saga in sagas(mine.titles('movie')) if str(saga.id) == params.get('id')), None)
	if not saga:
		return
	lacking, looked_for = _lacking(saga)
	if lacking:
		if not wanted.choose(saga.name, [(part[0], part[1], part[2], sources._img(sources.POSTER, part[4])) for part in lacking]):
			return
	elif looked_for:
		follow.shows({})
	_publish_set(saga)


# --- Missing episodes -----------------------------------------------------------------------------------------------

Gap = collections.namedtuple('Gap', 'missing whole')  # [(season, episode)] missing of the seasons you have some of; {season: how many aired} of the others
Own = collections.namedtuple('Own', 'have aired gap')  # of a show: how many episodes you have, how many have aired (0: unknown), and the Gap


def owned(of=None, record=None):
	"""{tmdb: Own} of the shows you have episodes of; of: only that one, going by TMDb's record of it when there is one at hand: its details may not have been
	looked up yet."""
	from lumen import downloads, sources
	yours, which, one = {}, 'tmdb = ?' if of else "tmdb GLOB '[0-9]*'", (str(of),) if of else ()
	for tmdb, season, number in library._read('SELECT tmdb, season, number FROM episode JOIN show ON show.id = episode.show WHERE ' + which, one):
		yours.setdefault(tmdb, set()).add((season, number))
	kodis = set(yours)
	for job in downloads.status().get('jobs', []):
		if job['status'] == 'done' and job['media'] == 'episode' and job.get('tmdb_id') and (not of or str(job['tmdb_id']) == str(of)):
			yours.setdefault(str(job['tmdb_id']), set()).add((int(job['season']), int(job['episode'])))
	yours = {tmdb: {episode for episode in some if episode[0]} for tmdb, some in yours.items()}  # without the specials
	today, out = time.strftime('%Y-%m-%d'), {tmdb: Own(len(have), 0, Gap([], {})) for tmdb, have in yours.items() if have}
	known = {tmdb: json.loads(about) for tmdb, about in library._read("SELECT tmdb, aired FROM fact WHERE media = 'tv' AND aired != '' AND " + which, one)}
	if record:
		known[str(of)] = sources._aired(record) or known.get(str(of))
	for tmdb, about in known.items():
		have = yours.get(tmdb)
		if not have or not about:
			continue
		seasons = {int(number): counts for number, counts in about['seasons'].items()}
		if about['next'] and about['next'][2] <= today and about['next'][0] in seasons:  # it has come out since
			counts = seasons[about['next'][0]]
			counts[1] = max(counts[1], about['next'][1])
		if any(season not in seasons or number > seasons[season][0] for season, number in have):
			continue  # these files are numbered in another way than TMDb does: there is no telling
		some = {season for season, _ in have}
		gap = Gap([(season, number) for season in sorted(some) for number in range(1, seasons[season][1] + 1) if (season, number) not in have],
		          {season: counts[1] for season, counts in sorted(seasons.items()) if season not in some and counts[1]})
		out[tmdb] = Own(len(have), max(sum(aired for _, aired in seasons.values()), len(have)), gap if tmdb in kodis else Gap([], {}))
	return out


def gaps(of=None):
	"""{tmdb: Gap} of the shows in Kodi's library that something is missing of; of: only that one. Not of those you only downloaded something of: that comes
	and goes."""
	return {tmdb: own.gap for tmdb, own in owned(of).items() if own.gap.missing or own.gap.whole}


def much(own):
	"""How much of a show you have, for a card: 7 of 62 episodes; '' for nothing."""
	if not own:
		return ''
	return t('%d of %d episodes') % (own.have, own.aired) if own.have < own.aired else t('1 episode') if own.have == 1 else t('%d episodes') % own.have


def yours_of(tmdb, record):
	"""The same for its page: You have 7 of 62 episodes."""
	own = owned(tmdb, record).get(str(tmdb))
	if not own:
		return ''
	if own.have < own.aired:
		return t('You have %d of %d episodes') % (own.have, own.aired)
	return t('You have all %d episodes') % own.have if own.aired > 1 else t('You have 1 episode') if own.have == 1 else t('You have %d episodes') % own.have


def short(gap, on_card=False):
	"""How many episodes are missing; '' for none. on_card: in the few words a card has room for."""
	many = len(gap.missing) if gap else 0
	if on_card:
		return '' if not many else t('1 missing') if many == 1 else t('%d missing') % many
	return '' if not many else t('1 episode missing') if many == 1 else t('%d episodes missing') % many


def lacks(tmdb):
	"""The same of one show, for its menu; of one of which only whole seasons are missing, how many of those."""
	gap = gaps(tmdb).get(str(tmdb))
	many = len(gap.whole) if gap else 0
	return short(gap) or ('' if not many else t('1 season missing') if many == 1 else t('%d seasons missing') % many)


def _row(label, more='', icon='DefaultTVShows.png'):
	from lumen import identify
	row = identify._row(label, more, icon)
	row.setProperty('lumen.menu', '1')  # no tick on the row the cursor starts at (tools/build_dialogs.py)
	return row


def _named_shows():
	"""{tmdb: (its title, its name as the wall has it)}: Kodi may know a show by another one."""
	from lumen import mine, refresh
	shows = mine.titles('tv')
	return {title.tmdb: (title, item['label'] or title.title) for title, item in zip(shows, library.items(refresh.fetcher(), shows, 0))}


def missing(params):
	"""action=mine_missing: the shows with missing episodes, or, with tmdb_id, the episodes of that one. An episode opens its show's page there.
	Whether something was chosen."""
	if params.get('tmdb_id'):
		return _episodes(params['tmdb_id'], None)
	at = 0
	while True:
		every, shows = gaps(), _named_shows()
		some = sorted((shows[tmdb] for tmdb, gap in every.items() if gap.missing and tmdb in shows), key=lambda show: library.alphabetical(show[1]))
		if not some:
			dialog.ok(t('Missing episodes'), t('No episodes are missing.'))
			return False
		at = dialog.select(t('Missing episodes'), [_row(name, short(every[title.tmdb])) for title, name in some], useDetails=True, preselect=min(at, len(some) - 1))
		if at < 0 or _episodes(some[at][0].tmdb, every.get(some[at][0].tmdb)):
			return at >= 0


def _episodes(tmdb, gap):
	"""What is missing of a show, to choose from. Whether one was chosen."""
	from lumen import downloads, identify, lang, pages, show
	gap = gap or gaps(tmdb).get(str(tmdb))
	title, name = _named_shows().get(str(tmdb)) or (None, '')
	if not gap or not title:
		dialog.ok(t('Missing episodes'), t('No episodes are missing.'))
		return False
	seasons = sorted({season for season, _ in gap.missing})

	def about(season):
		try:
			return season, {e.get('episode_number'): e for e in show.season_data(pages.PROFILE, tmdb, season, show.OLD).get('episodes') or []}
		except Exception as e:  # no connection: their numbers will do
			library.log('season %s of %s: %s' % (season, tmdb, e))
			return season, {}
	with identify._Busy(), net.ThreadPoolExecutor(4) as pool:
		names = dict(pool.map(about, seasons))
	rows, does = [], []
	for season in seasons:
		numbers = [number for of, number in gap.missing if of == season]
		if len(numbers) > 1 and downloads.enabled():
			rows.append(_row(t('Download season %d') % season, t('%d episodes missing') % len(numbers), 'lumen/tile/download.png'))
			does.append(('get', season, 0))
		for number in numbers:
			e = names[season].get(number) or {}
			rows.append(_row(t('S%d E%d') % (season, number) + ('  ·  ' + e['name'] if e.get('name') else ''), lang.date(e.get('air_date') or '')))
			does.append(('open', season, number))
	for season, many in gap.whole.items():
		rows.append(_row(t('Season %d') % season, t('1 episode') if many == 1 else t('All %d episodes') % many, 'lumen/tile/season.png'))
		does.append(('open', season, 0))
	at = dialog.select(identify._short(name, 30), rows, useDetails=True)
	if at < 0:
		return False
	what, season, number = does[at]
	if what == 'get':
		downloads.start({'media': 'season', 'tmdb_id': tmdb, 'season': season})
	else:
		_open(title, season, number)
	return True


def _open(title, season, number):
	"""A show's page at a season, and on one of its episodes: what a click on an episode's card does (skin.lumen, L_RowClick)."""
	import xbmc
	from lumen import nav, refresh
	home, has = _home(), '1' if number else ''
	name, props, _ = cards.facts(library.items(refresh.fetcher(), [title], 1)[0], cards.Look())
	of = lambda field: 'lumen.show.' + field
	if home.getProperty(of('id')) != title.tmdb:
		for field in nav.FIELDS['show']:
			home.clearProperty(of(field))
	# the lists' path: Kodi keeps those of a page that is closed, and wouldn't ask for the same one again
	home.setProperty(of('rev'), str(int(time.time())))
	for field, value in dict(id=title.tmdb, title=name, logo=props.get('clearlogo'), season=season, focus_index=number - 1 if has else '',
	                         **{k: props.get(k) for k in ('translated', 'fanart', 'plot', 'year', 'genre', 'rating')}).items():
		home.setProperty(of(field), str(value if value is not None else ''))
	if has:
		home.setProperty('lumen.ep.season', str(season))
		home.setProperty('lumen.ep.number', str(number))
	xbmc.executebuiltin('ActivateWindow(1150)')


# --- Letters --------------------------------------------------------------------------------------------------------

def _letter(name):
	"""What a title is under: its first letter, # for a number or a sign."""
	first = library.alphabetical(name)[:1].upper()
	return first if first.isalpha() else '#'


def _decade(year):
	return '?' if not year else '%d' % (year // 10 * 10) if year < 1930 else "%02ds" % (year // 10 * 10 % 100)


def marks(names, sort):
	"""[(letter or decade, where it begins)] of a wall in its order. names: [(title, year)]."""
	out, had = [], set()
	for n, (name, year) in enumerate(names):
		mark = _letter(name) if sort == 'title' else _decade(year)
		if mark not in had:
			had.add(mark)
			out.append((mark, n))
	return out[::-(-len(out) // SLOTS)] if out else out  # two alphabets: every second one


FEW = 12  # titles that every view shows without moving, or nearly: they need no letters


def publish_marks(wall, names, sort):
	"""Give the wall its letters. {place in the wall: number of its letter, from 01}, of every title."""
	found = marks(names, sort) if sort in ('title', 'year') else []
	if len(found) < 2 or len(names) < FEW:
		found = []
	for n, (mark, _) in enumerate(found, 1):
		_set('lumen.jump.%s.%d' % (wall, n), mark)
	home = _home()
	for n in range(len(found) + 1, SLOTS + 1):
		if home.getProperty('lumen.jump.%s.%d' % (wall, n)):
			home.clearProperty('lumen.jump.%s.%d' % (wall, n))
	_set('lumen.jump.%s.at' % wall, json.dumps([len(names)] + [at for _, at in found]) if found else '')
	_set('lumen.jump.' + wall, '[CR]'.join(mark for mark, _ in found))
	out, which = {}, 0
	for n in range(len(names) if found else 0):
		if which < len(found) and found[which][1] == n:
			which += 1
		out[n] = '%02d' % max(which, 1)
	return out


_jumping = threading.Lock()


def jump(params):
	"""action=mine_jump: the cursor is on another letter. id: the wall's list, in window: how many titles it has in a line, and lines on the page."""
	home, window, control = _home(), None, None
	across, lines = int(params.get('across') or 1), int(params.get('lines') or 1)
	done = None
	while home.getProperty('lumen.jump.to') != done and _jumping.acquire(False):  # held down, they come faster than the wall moves: the last one counts
		try:
			while True:
				to = home.getProperty('lumen.jump.to')
				if to == done:
					break
				done = to
				wall, _, number = to.rpartition(':')
				total, *at = json.loads(home.getProperty('lumen.jump.%s.at' % wall) or '[0]')
				if not number.isdigit() or not 0 < int(number) <= len(at):
					continue
				if not control:
					window = xbmcgui.Window(int(params.get('window') or 10000))  # kept: Kodi crashes when a control outlives its window's object
					control = window.getControl(int(params['id']))
				place = at[int(number) - 1]
				control.selectItem(min((place // across + lines) * across, total - 1))  # past it first: so its line comes to be the upper one
				control.selectItem(place)
		finally:
			_jumping.release()


# --- The filter -----------------------------------------------------------------------------------------------------

LENGTHS = {'short': (1, 90), 'mid': (90, 121), 'long': (121, 100000)}  # minutes: from, up to
RATINGS = ('9', '8', '7', '6', '5')
Facts = collections.namedtuple('Facts', 'media tmdb done year genres rating minutes gap')
TESTS = {
	'only': lambda one, value: not one.done,
	'genre': lambda one, value: value in one.genres,
	'years': lambda one, value: str(one.year // 10 * 10) == value,
	'rating': lambda one, value: one.rating >= float(value),
	'length': lambda one, value: LENGTHS[value][0] <= one.minutes < LENGTHS[value][1],
	'gaps': lambda one, value: one.gap,
}
ON_HOME = {'movie': 'Show it as a row in Movies', 'tv': 'Show it as a row in TV Shows'}
_seen = {}  # {wall: [Facts] of all that is in it}: what page() made last


def asked(params):
	"""What of an address, or of what was chosen, is a filter."""
	return {k: v for k, v in params.items() if k in TESTS and v and (k != 'length' or v in LENGTHS) and (k != 'rating' or v in RATINGS) and (k != 'only' or v == 'unwatched')}


def facts(title, meta, short_of):
	return Facts(title.media, title.tmdb, title.done, int(meta.get('year') or title.year or 0), tuple(meta.get('genres') or ()), meta.get('rating') or 0,
	             round((meta.get('duration') or 0) / 60), bool(short_of and short_of.missing))


def fits(one, by, but=None):
	return all(TESTS[k](one, v) for k, v in by.items() if k != but)


def now_called(by):
	"""A filter that was kept, in the language of now: a genre goes by its name."""
	if 'genre' not in by:
		return by
	from lumen import lang, sources
	names = {number: name for some in sources.GENRES.values() for number, name in some}
	number = next((n for n in names if by['genre'] in (names[n], lang.GENRES_ES.get(n))), None)
	return by if number is None else dict(by, genre=lang.genre(number, names[number]))


def titled(by):
	"""The name of a row of Home that shows what you have, filtered so."""
	named = [t('Rated %s or more') % value if what == 'rating' else _named(what, value) for what, value in by.items()]
	return t('%s in Your Library') % ', '.join(named)


def choices_for(media):
	"""[Facts] of everything of one kind that you have, for choosing what a row shows. Their genres and years are TMDb's: asked for now, where the Library tab wasn't opened yet."""
	from lumen import mine, refresh
	some = mine.titles(media)
	return [facts(title, item['meta'], None) for title, item in zip(some, library.items(refresh.fetcher(), some, library.FULL))]


def remember(wall, every):
	_seen[wall] = every


def _every(wall):
	"""[Facts] of all that is in a wall. It was made in another process when the service has started again since."""
	if wall not in _seen:
		import xbmc
		from lumen import mine
		mine.page(dict(parse_qsl(_home().getProperty('lumen.list.query'))) if wall == 'list' else dict(
			_chosen(wall), sort=xbmc.getInfoLabel('Skin.String(lumen_library_sort_%s)' % wall), v='', **({} if wall == 'both' else {'wall': wall} if wall == 'all' else {'media': wall})))
	return _seen.get(wall) or []


def _chosen(wall):
	home = _home()
	return asked(dict(parse_qsl(home.getProperty('lumen.list.query') if wall == 'list' else home.getProperty('lumen.lib.f.' + wall))))


def _decade_named(value):
	return t('%ss') % value


def _named(what, value):
	"""A choice as it is written."""
	if what == 'only':
		return t('Not watched')
	if what == 'gaps':
		return t('With missing episodes')
	if what == 'years':
		return _decade_named(value) if value != '0' else t('No year')
	if what == 'rating':
		return t('%s or more') % value
	if what == 'length':
		return {'short': t('Under an hour and a half'), 'mid': t('An hour and a half to two hours'), 'long': t('Over two hours')}[value]
	return value


def _count(many, media):
	if media == 'movie':
		return t('1 movie') if many == 1 else t('%d movies') % many
	if media == 'tv':
		return t('1 show') if many == 1 else t('%d shows') % many
	return t('1 title') if many == 1 else t('%d titles') % many


def filter_(params):
	"""action=mine_filter: wall (movie, tv, all, both, list). The wall changes behind the choices, which stay until you go back."""
	wall, at = params.get('wall') or 'both', 0
	params_now = dict(parse_qsl(_home().getProperty('lumen.list.query')))
	media = params_now.get('media') if wall == 'list' else wall
	while True:
		by, every = _chosen(wall), _every(wall)
		kinds = [] if wall == 'both' else [('only', t('Watched'), 'lumen/tile/watched.png')]
		kinds += [('genre', t('Genre'), 'DefaultGenre.png'), ('years', t('Years'), 'DefaultYear.png'), ('rating', t('Rating on TMDb'), 'lumen/tile/star.png')]
		if media == 'movie':
			kinds.append(('length', t('Length'), 'lumen/tile/length.png'))
		if media == 'tv' and (by.get('gaps') or any(one.gap for one in every)):
			kinds.append(('gaps', t('Episodes'), 'lumen/tile/episodes.png'))
		rows = [_row(name, _named(what, by[what]) if what in by else t('Everything' if what in ('only', 'gaps') else 'Any'), icon) for what, name, icon in kinds]
		if by:
			rows.append(_row(t('Clear the filter'), '', 'lumen/tile/filter_off.png'))
			if media in config.PAGES:
				rows.append(_row(t(ON_HOME[media]), t('It follows what you have'), 'lumen/tile/rows.png'))
		many = sum(fits(one, by) for one in every)
		head = t('Filter') if not by else _count(many, media)
		at = dialog.select(head, rows, useDetails=True, preselect=min(at, len(rows) - 1))
		if at < 0:
			return
		if at == len(kinds):
			by, at = {}, 0
		elif at > len(kinds):
			from lumen import manager
			import xbmc
			sort = params_now.get('sort') if wall == 'list' else xbmc.getInfoLabel('Skin.String(lumen_library_sort_%s)' % wall)
			if manager.add_own(media, by, sort or 'added'):
				return
			continue
		else:
			what, name, _ = kinds[at]
			if what in ('only', 'gaps'):
				by = {k: v for k, v in by.items() if k != what} if what in by else dict(by, **{what: 'unwatched' if what == 'only' else '1'})
			else:
				value = _value(what, name, by, every)
				if value is None:
					continue
				by = {k: v for k, v in dict(by, **{what: value}).items() if v}
		_apply(wall, by)


def _value(what, name, by, every, whole=True):
	"""Choose a genre, a decade... Only those that something is in, with how many. '' for all of them, when that is a choice (whole); None: went back."""
	left = [one for one in every if fits(one, by, but=what)]
	if what == 'genre':
		found = collections.Counter(genre for one in left for genre in one.genres)
		choices = [(genre, found[genre]) for genre in sorted(found, key=library.alphabetical)]
	elif what == 'years':
		found = collections.Counter(str(one.year // 10 * 10) for one in left)
		choices = [(decade, found[decade]) for decade in sorted(found, key=int, reverse=True)]
	else:
		choices = [(value, sum(TESTS[what](one, value) for one in left)) for value in (RATINGS if what == 'rating' else LENGTHS)]
	choices = [choice for choice in choices if choice[1]]
	if by.get(what) and by[what] not in [value for value, _ in choices]:
		choices.insert(0, (by[what], 0))
	values = [''] * whole + [value for value, _ in choices]
	at = dialog.select(name, [t('Any')] * whole + ['%s  ·  %d' % (_named(what, value), many) for value, many in choices], preselect=values.index(by.get(what, '')) if whole else -1)
	return None if at < 0 else values[at]


def said(by):
	"""For the button, which is narrow."""
	if len(by) != 1:
		return t('%d filters') % len(by) if by else ''
	what, value = next(iter(by.items()))
	return {'gaps': t('Incomplete'), 'length': {'short': t('Up to 90 min'), 'mid': t('90 to 120 min'), 'long': t('Over 120 min')}.get(value)}.get(what) or _named(what, value)


def _apply(wall, by):
	"""Filter a wall by something else."""
	from lumen import mine
	home = _home()
	if wall == 'list':
		query = home.getProperty('lumen.list.query')
		new = urlencode({**{k: v for k, v in parse_qsl(query) if k not in TESTS}, **by})
		if new != query:
			mine.to_top('list')
			home.setProperty('lumen.list.shown', new)  # tools/build_foundation.py: L_ListOther
			home.setProperty('lumen.lib.said.list', said(by))
			home.setProperty('lumen.list.query', new)
		return

	def change():
		home.setProperty('lumen.lib.f.' + wall, '&' + urlencode(by) if by else '')
		home.setProperty('lumen.lib.said.' + wall, said(by))
	mine.afresh(wall, change)
