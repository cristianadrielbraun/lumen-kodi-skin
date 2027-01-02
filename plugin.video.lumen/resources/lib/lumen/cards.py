"""A card's facts as the skin reads them: ListItem.Label, and everything else as ListItem.Property(...).

Home's rows are playlist files (rowfiles.py) and the pages' lists playlists the service hands out (lane.py), because Kodi reads
one itself in a few milliseconds, where a plugin call has to start a Python interpreter first. A playlist's entry carries a
name, a path and properties: no art, no video details. So the skin reads every card's facts from properties, and whatever
makes cards sets the same ones. A stored title's (facts()):

  dbtype (movie, tvshow, episode), tmdb_id (an episode has its show's)
  label2, year, plot (broken into the lines it takes: wrap.py), genre, rating, mins, translated (the title in the metadata language, when the original one is shown)
  title, season, episode, ep_index (from 0): episodes
  brief: the plot in the lines of a fact card, only in a row that has that style (rowstyles.py); sheet: that card's text as one picture; spine: the name on a spine as one (sheets.py)
  percent (how far it was watched), watched
  rank, corner or big (its place in a Top 10, one of them), badge (New · S2 E4), mark (its download: done, downloading, queued, failed; else local, one you have in Kodi's library:
    the disc in the corner), subs_es, subs_code; tile (a genre): drawn over the picture; extra says that a card has one of them; ranked: and that it is its place alone, which
    the skin has as a picture
  download (as mark, without local), local (Play plays that file: library.py)
  continue (in Continue Watching), more (See all: opens the full list, which query asks for)
  still (in Continue Watching): the episode's own picture, which its card shows in place of fanart; blurred with Hide episode spoilers
  poster, fanart, clearlogo, bar (the slice of the backdrop behind Home's top bar, blurred): pictures
  bare: without a poster, the name, which the skin writes on the card it draws then; noposter, nofanart: that drawing, for where a card is drawn away from its row
The lists of the pages (movie.py, show.py, person.py, downloads.py) add their own: thumb (a person, an episode), owner...
"""
import json
import os
from urllib.parse import urlencode

from lumen import chosen, config, paths, sheets, wrap
from lumen.lang import t

PICTURES = ('poster', 'fanart', 'clearlogo', 'bar')  # of a title's art, what the cards and the page behind them show
NO_POSTER, NO_FANART = 'lumen/card_no_film.png', 'lumen/card_no_still.png'  # the skin's (tools/make_textures.py nothing())
BRIEF = 330, 'L_Small', 6  # a fact card's plot: how wide, its font, how many lines (tools/build_row_styles.py)
UNWATCHED = {0: 'movie', 1: 'episode'}  # the values of Kodi's setting videolibrary.showunwatchedplots
PLUGIN = 'plugin://plugin.video.lumen/?'


class Card:
	"""A card of a page's list: its name, what it opens, its properties. For Kodi's own menus and dialogs (plugin.listitem) also
	the stored title it was made from, if any, and its art."""
	__slots__ = ('label', 'path', 'props', 'title', 'art')

	def __init__(self, label, path, props, title=None, art=None):
		self.label, self.path, self.title = label, path, title
		self.props = {k: str(v) for k, v in props.items() if v not in (None, '')}
		self.art = art or {k: self.props[k] for k in ('poster', 'thumb', 'fanart') if k in self.props}


def of(it, look, mine=False, brief=False, number='rank', spine=False, **more):
	"""The card of a stored title, with more properties. mine, brief, number, spine: facts()."""
	label, props, art = facts(it, look, mine, brief, number=number, spine=spine)
	return Card(label, it['path'], dict(props, **more), it, art)


def downloads():
	"""{id: job} of every download (downloader.py's status file)."""
	try:
		with open(os.path.join(paths.DL, 'status.json')) as f:
			return {j['id']: j for j in json.load(f).get('jobs', [])}
	except (OSError, ValueError):
		return {}


def hidden_plots():
	"""The kinds of titles whose plot Kodi's setting hides until they are watched (Settings > Media > Videos): Kodi applies
	it to video details, not to properties."""
	import xbmc
	ask = {'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue', 'params': {'setting': 'videolibrary.showunwatchedplots'}}
	try:
		shown = json.loads(xbmc.executeJSONRPC(json.dumps(ask)))['result']['value']
		return {kind for value, kind in UNWATCHED.items() if value not in shown}
	except (KeyError, TypeError, ValueError):
		return set()


class Look:
	"""What cards depend on besides their titles, read once for all of them: Lite's smaller pictures, the downloads'
	badges, what Kodi's library has, Kodi's hidden plots."""

	def __init__(self):
		from lumen import library
		self.lite = config.lite()
		self.jobs = downloads()
		self.chips = {}  # downloads with subtitles in the subtitle language: {id: chip text}
		if any(j.get('status') == 'done' for j in self.jobs.values()):  # the chips are for downloaded titles only
			from lumen import subs
			self.chips = subs.with_subtitles()
		self.own = library.have()
		self.hidden = hidden_plots()
		from lumen import spoilers
		self.guard = spoilers.on()

	def plot(self, text, kind):
		"""An unwatched title's plot, or Kodi's line saying that it is hidden."""
		if text and kind in self.hidden:
			import xbmc
			return xbmc.getLocalizedString(20370)
		return text

	def still(self, name, large=False):
		"""The address of an episode's picture, the very one the show's page has (show.py episodes), so that Kodi has it already as that opens.
		Hide episode spoilers: its blurred copy, if that has been made (rowfiles.py), else none."""
		if not name:
			return ''
		if self.guard:
			from lumen import spoilers
			return spoilers.made(name)
		from lumen import sources
		return sources._img(sources.FANART if large and not self.lite else sources.STILL, name)

	def badge(self, job_id):
		"""A title's download as its card shows it: (state, subtitle chip), or None."""
		job = self.jobs.get(job_id)
		if not job:
			return None
		done = job['status'] == 'done'
		# relink: waiting for a fresh link, still downloading
		return 'downloading' if job['status'] == 'relink' else job['status'], self.chips.get(job_id, '') if done else ''


def job_id(it):
	"""The id a stored title's download has ('' for shows and tiles)."""
	kind = it.get('mediatype')
	if kind == 'movie':
		return 'movie:%s' % it['meta']['tmdb_id']
	if kind == 'episode':
		return 'episode:%s:%s:%s' % (it['meta']['tmdb_id'], it.get('season'), it.get('episode'))
	return ''


def percent(resume):
	"""[seconds, total seconds] as the percent Kodi shows."""
	return round(100 * resume[0] / resume[1]) if resume and resume[1] else 0


def more(title, path):
	"""The 'See all' card at the end of a long row: the skin opens the full-list page for it."""
	return {'kind': 'more', 'label': t(title), 'path': path}  # row titles are stored in English; user-written ones pass through


def row(data, key, limit):
	"""The cards of a stored row (refresh.py): its titles, as many as a row shows, then See all when there are more."""
	items = data.get('items') or []
	if key in config.CONTINUE.values() and config.local_only():
		from lumen import mine
		items = mine.owned(items)
	cut = bool(limit) and len(items) > limit
	out = items[:limit] if limit else list(items)
	if key in config.CONTINUE.values():  # the card menu offers Remove from Continue Watching
		out = [dict(i, cw=True) for i in out]
	path = data.get('more_path') or (data.get('list_id') and 'plugin://plugin.video.lumen/?' + urlencode(
		{'action': 'list', 'list_id': data['list_id'], 'media': data.get('media')}))
	if (data.get('more') or cut) and path:
		out.append(more(data.get('title') or t('More'), path))
	return out


def art(it, lite):
	"""The addresses of a stored title's (or genre tile's) pictures, at the sizes its card shows them at."""
	if it.get('kind') == 'tile':
		pictures = {k: it[k] for k in ('poster', 'fanart')}
	else:  # no blurred glass behind the top bar in Lite
		pictures = {k: v for k, v in chosen.over(it, it['art']).items() if not (lite and k == 'bar')}
	return {k: v for k, v in config.card_art(pictures, lite).items() if v}


def missing(name, shown):
	"""What a card says of a title that has no poster, or no fanart."""
	out = {} if 'poster' in shown else dict(extra='1', bare=name, noposter=NO_POSTER)
	return out if 'fanart' in shown else dict(out, nofanart=NO_FANART)


def sheet(name, label2='', rating='', genre='', brief=''):
	"""A fact card's text as a picture. Without one it has live text, and lies under the dark of the cards that have more on them (extra), as a text can't take its colour."""
	path = sheets.drawn(name, label2, rating, genre, brief)
	return {'sheet': path} if path else {'extra': '1'}


def facts(it, look, mine=False, brief=False, large=False, number='rank', spine=False):
	"""(label, properties, art) of a stored title (sources.py _item), a genre tile or a See all card. Only what it has:
	an empty property is left out. mine: a list of what you have, which needn't mark it so. brief: with the plot as a fact card has it. large: its card is as wide as the screen. number: what its place in a Top 10 is called,
	by which the skin knows where it goes, '': it isn't shown (rowstyles.told_as()). spine: its name as a spine has it."""
	kind = it.get('kind')
	if kind == 'more':
		shown = {'poster': 'special://skin/media/lumen/more_poster.png'}
		return it['label'], dict(shown, plot=t('See the full list'), more='true', query=it['path'].partition('?')[2], **(sheet(it['label']) if brief else {})), shown
	shown = art(it, look.lite)
	if kind == 'tile':  # the genre's name over a dimmed poster; opens the full-list page
		return it['label'], dict(shown, plot=t('Browse %s') % it['label'], more='true', query=it['path'].partition('?')[2], tile='1',
		                         extra='1'), shown
	m, kind = it['meta'], it['mediatype']
	state, chip = look.badge(job_id(it)) or ('', '')
	local = job_id(it) in look.own
	mark = state or ('local' if local and not mine else '')
	plot = wrap.lines(look.plot(m['plot'], kind))
	props = {
		'dbtype': kind, 'tmdb_id': m['tmdb_id'], 'label2': it.get('label2'),
		'year': m['year'] or (m['premiered'] or '')[:4], 'plot': plot, 'genre': ' / '.join(m['genres']),
		'rating': '%.1f' % m['rating'] if m['rating'] > 0 else '', 'mins': round((m['duration'] or 0) / 60),
		'percent': percent(it.get('resume')), 'translated': m.get('translated'), 'badge': it.get('badge'),
		'download': state, 'mark': mark, 'subs_es': '1' if chip else '', 'subs_code': chip,
		'local': '1' if local else '', 'extra': '1' if mark or it.get('rank') and number or it.get('badge') else '', 'continue': '1' if it.get('cw') else ''}
	if number:
		props[number] = it.get('rank')
	if brief:
		props['brief'] = wrap.lines(' '.join(look.plot(m['plot'], kind).split()), *BRIEF)
		props.update(sheet(it['label'], *(props[k] or '' for k in ('label2', 'rating', 'genre', 'brief'))))
	if kind == 'episode':
		props.update(title=it.get('episode_title'), season=str(it['season']), episode=it['episode'],
		             ep_index=str(int(it['episode']) - 1) if it.get('episode') else '', still=look.still(it.get('still'), large))
	props.update((k, shown[k]) for k in PICTURES if k in shown)
	props.update(missing(it['label'], shown))
	if spine:
		props['spine'] = sheets.spine(it['label'])
	if props['extra'] and not any(props.get(k) for k in ('mark', 'badge', 'bare')) and (not brief or 'sheet' in props):
		props['ranked'] = '1'
	return it['label'], {k: str(v) for k, v in props.items() if v}, shown
