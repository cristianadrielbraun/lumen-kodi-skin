"""Lumen's own page for whatever Kodi or an add-on has information about, in place of theirs.

Kodi has one information window for films, shows, episodes, collections and videos (DialogVideoInfo.xml), and everything leads to it: the Info key,
Information in a menu, an add-on's Dialog().info(). In Lumen it is empty: as it loads, it notes what it was opened for (Home properties
lumen.about.*, tools/build_about.py), closes, and this opens the page that Lumen has for that:

  movie    its page (1154)
  show     its page (1150); a season: the show's page at that season
  episode  its page (1155)
  set      the collection's list (1153), when you have two of its movies or more, else Kodi's list of them
  others   the plain page (1171): a home video, a music video, one of YouTube's: what Kodi says of it, and Play. A folder: if there is a text about it

POV's Extras and people come here too: their windows are the skin's (extras.xml, people.xml), as empty as Kodi's.

  action=about          for what lumen.about.* say. of=pov: they are from POV's Extras; of=person: from its page of a person

Which title it is, is told by, in this order: the TMDb number it comes with (Lumen's cards, POV's addresses, Kodi's library), what you said about a file
(identify.py), IMDb's or TVDB's number, and at last the name. A name only counts when TMDb has the very same, and the year fits: a plain page is better
than another film's. What has to be asked for takes a moment: the plain page's window is there meanwhile, with Lumen's sign, and Back closes it.
"""
import os
import re
import time
from urllib.parse import parse_qs, urlsplit

import xbmc
import xbmcgui

from lumen import cards, identify, library, nav
from lumen.lang import t

ASKED = 'lumen.about.'  # + a name of FACTS
FACTS = ('type', 'dbid', 'tmdb', 'show_tmdb', 'imdb', 'tvdb', 'card', 'title', 'label', 'show', 'year', 'season', 'episode', 'plot', 'fanart', 'percent', 'path', 'folder', 'dir')
STATE = ASKED + 'state'  # of the plain page: looking (the sign), plain (what it shows), or empty: it isn't open
PLAIN, KEEPS = 1171, 1195
KINDS = {'movie': 'movie', 'tvshow': 'tv', 'season': 'tv', 'episode': 'tv'}  # Kodi's types, and whose number at TMDb they go by
WAIT = 3  # seconds for the windows that are in front to have gone


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] about: %s' % msg, level)


def _home():
	return xbmcgui.Window(10000)


def show(params):
	"""action=about."""
	home, of = _home(), params.get('of')
	facts = {name: home.getProperty(ASKED + name) for name in FACTS}
	home.clearProperty(STATE)
	if of == 'person':
		return _person(facts) if _clear(True) else None
	free = _clear(False)  # else something stands in front that isn't ours: a page can't open then, but the plain one can
	if of == 'pov':
		facts = _beneath(facts)
	if facts['type'] not in KINDS and facts['type'] != 'set' and facts['dir'] and not facts['plot'] and not _is_file(facts):
		return None  # a genre, a year, a folder of an add-on: nothing to say about it
	_keep()
	search = _Search(facts)
	found = free and search.known()
	if free and not found and search.can_ask() or found and not search.kept(*found[:2]):
		_look()
		search.looking = True
		found = found or search.asked()
		if search.left():
			return None
	if found:
		return _open(search, *found)
	if facts['type'] == 'set' and facts['folder']:  # one that TMDb doesn't have, or has with more films than you: what is in it
		return xbmc.executebuiltin('ActivateWindow(videos,"%s",return)' % facts['folder'])
	if facts['dir'] and facts['plot']:
		home.clearProperty(ASKED + 'path')  # there is nothing to play, but something to read
	elif facts['dir']:
		if home.getProperty(STATE):
			xbmc.executebuiltin('Dialog.Close(%d)' % PLAIN)
		return xbmcgui.Dialog().notification('Lumen', t('Nothing is known about this folder'), xbmcgui.NOTIFICATION_INFO, 3000, False)
	_plain(home.getProperty(STATE))


def _is_file(facts):
	"""Whether it is a file or a folder of files."""
	kind = facts['path'].partition('://')[0].lower() if '://' in facts['path'] else ''
	return bool(facts['path']) and kind in library.REACHED


# --- Windows --------------------------------------------------------------------------------------------------------

def _clear(leave):
	"""Wait for the windows in front to go, as Kodi opens no page behind one. leave: POV's pictures of people are one of them, and go by Back. Whether they went."""
	until = time.monotonic() + (3 * WAIT if leave else WAIT)
	pressed = time.monotonic()
	while xbmc.getCondVisibility('System.HasActiveModalDialog | Window.IsVisible(movieinformation)'):
		if time.monotonic() > until:
			return False
		if leave and time.monotonic() - pressed > .4 and xbmc.getInfoLabel('Window.Property(tikiskins.page_no)'):
			xbmc.executebuiltin('Action(PreviousMenu)')
			pressed = time.monotonic()
		xbmc.sleep(20)
	return True


def _look():
	"""The plain page's window, with the sign in it."""
	_home().setProperty(STATE, 'looking')
	xbmc.executebuiltin('ActivateWindow(%d)' % PLAIN)
	for _ in range(50):  # Back can't be told from that until it is there
		if xbmc.getCondVisibility('Window.IsVisible(%d)' % PLAIN):
			break
		xbmc.sleep(20)


KEPT, GOES = 'lumen.trip.vid.kept', 'lumen.trip.vid.goes'  # the list has been, and is to go for a page


def _keep():
	"""On Kodi's list of videos: what it shows is kept, for the page to come out of it: the picture beside it grows into the page's, and goes back there
	(tools/build_info_moves.py files_leaves(); in Lite there is none of it). Before anything stands in front of it, which Kodi would ask in its place."""
	if xbmc.getCondVisibility('!Skin.HasSetting(lumen_lite) + Window.IsActive(videos)'):
		_home().setProperty(KEPT, '1')
		xbmc.executebuiltin('ActivateWindow(%d)' % KEEPS, True)
		_home().setProperty('lumen.trip.vid.handle', _handle(_home().getProperty('lumen.trip.vid.bar')))
	else:
		_home().clearProperty(KEPT)


def _handle(said):
	"""Where the handle of that list's scroll bar is and how high, as Kodi works it out (GUIScrollBarControl.cpp), in the pieces that build_info_moves.py handle()
	draws it with: .y128.y4.h64. ... said: the row, rows without and with the one that leads up, the place on the screen, and how many it shows."""
	try:
		row, rows, every, place, shown = (int(n.replace(',', '').replace('.', '')) for n in said.split('/'))
	except ValueError:  # there is no bar
		return ''
	if every <= shown:
		return ''
	bar = shown * 80 - 12
	high = max(round(bar * shown / every), 24 + 2 * 4)  # its texture's, and a little
	first = min(max(row - (rows == every) - place, 0), every - shown)
	top = round((bar - high) * first / (every - shown))
	return ''.join('.%s%d.' % (what, 1 << n) for what, px in (('y', top), ('h', high - 8)) for n in range(11) if px >> n & 1)


def _over_list(plain=False):
	"""A page that is a dialog opens over that list."""
	home = _home()
	if not home.getProperty(KEPT):
		return
	home.setProperty('lumen.trip.vid.plain', '1' if plain else '')
	if not home.getProperty(STATE):  # else the plain page is there already, with the sign
		home.setProperty('lumen.trip.way', 'files')
		home.setProperty('lumen.trip.ep', '1')


def _plain(there):
	home = _home()
	_over_list(True)
	home.setProperty(STATE, 'plain')
	if not there:
		xbmc.executebuiltin('ActivateWindow(%d)' % PLAIN)


def _go(window):
	if _home().getProperty(STATE):
		xbmc.executebuiltin('Dialog.Close(%d)' % PLAIN)
	if window in (nav.MOVIE, nav.SHOW, nav.PERSON) and _home().getProperty(KEPT):
		_home().setProperty(GOES, '1')
	xbmc.executebuiltin('ActivateWindow(%d)' % window)


def _leave():
	"""The page in front, if it is one of Lumen's, is remembered as any page left is; else what Lumen remembers leads to pages left some other way."""
	page = nav._window()
	if page in nav.PAGES:
		nav.push({'page': page, 'base': page})
	elif _home().getProperty(nav.STACK):
		nav._save([])


# --- Which title it is ----------------------------------------------------------------------------------------------

def _digits(text):
	return text if text and text.isdigit() and int(text) else ''


def _name(text):
	from lumen import find
	return ''.join(find.words(text or ''))


class _Search:
	def __init__(self, facts):
		from lumen import refresh
		self.facts, self.f = facts, refresh.fetcher()
		self.media = KINDS.get(facts['type'])
		self.season, self.number = facts['season'], facts['episode']
		self.queries = [parse_qs(urlsplit(facts[place]).query) for place in ('path', 'folder') if facts[place].startswith('plugin://')]
		self.numbers = {kind: facts[kind] for kind in ('imdb', 'tvdb') if facts[kind]}
		self.guessed = None  # (media, name, year) by a file's name
		self.looking = False  # the plain page's window is there meanwhile

	def left(self):
		"""Whether Back was pressed meanwhile."""
		return self.looking and _home().getProperty(STATE) != 'looking'

	def _asked_for(self, *names):
		return next((_digits(q[name][0]) for q in self.queries for name in names if q.get(name)), '')

	def known(self):
		"""(media, TMDb's number, season or '', episode or '') by what is on this device, or None."""
		facts, number = self.facts, int(_digits(self.facts['dbid']) or 0)
		found = self._in_library(facts['type'], number) if number and not self.queries else None
		if found:
			return found
		if facts['type'] == 'set':
			return None
		if not self.media:
			return self._said()
		tmdb = _digits(facts['card']) or self._asked_for('tmdb_id', 'tmdb') or (
			_digits(facts['tmdb']) if facts['type'] in ('movie', 'tvshow') else _digits(facts['show_tmdb']))
		return self._as(tmdb) if tmdb else self._said()

	def _as(self, tmdb, media=None):
		"""It as known() says it."""
		kind = self.facts['type']
		if (media or self.media) == 'movie':
			return 'movie', tmdb, '', ''
		season = self.season if kind != 'tvshow' else ''
		if kind == 'episode' and not (season.isdigit() and self.number.isdigit()):
			return 'tv', tmdb, '', ''
		return 'tv', tmdb, season, self.number if kind == 'episode' else ''

	def _in_library(self, kind, number):
		if kind == 'set':
			return self._set(number)
		if kind == 'episode':
			at = library._read('SELECT show.tmdb, season, number FROM episode JOIN show ON show.id = episode.show WHERE episode.id = ?', (number,))
		elif kind == 'season':
			of = library._rpc('VideoLibrary.GetSeasonDetails', seasonid=number, properties=['tvshowid', 'season']).get('seasondetails') or {}
			at = [(tmdb, of.get('season', ''), '') for tmdb, in library._read('SELECT tmdb FROM show WHERE id = ?', (of.get('tvshowid') or 0,))]
		elif kind in KINDS:
			at = [(tmdb, '', '') for tmdb, in library._read('SELECT tmdb FROM %s WHERE id = ?' % ('movie' if kind == 'movie' else 'show'), (number,))]
		else:
			return None
		if not at:
			return None
		tmdb, season, episode = at[0]
		if not _digits(str(tmdb)):  # by IMDb's or TVDB's only (library.py)
			self.numbers.update(part.split('=', 1) for part in str(tmdb).split() if '=' in part)
			return None
		return self.media, str(tmdb), str(season), str(episode)

	def _set(self, number):
		"""A collection of Kodi's: by one of its movies."""
		from lumen import browse, mine
		some = library._rpc('VideoLibrary.GetMovieSetDetails', setid=number, movies={'properties': ['title']}).get('setdetails') or {}
		ids = set(library.numbers('movie', {movie['movieid'] for movie in some.get('movies') or []}).values())
		saga = next((saga for saga in browse.sagas(mine.titles('movie')) if ids & {title.tmdb for title in saga.yours}), None) if ids else None
		return ('set', str(saga.id), saga.name, '') if saga else None

	def _said(self):
		"""A file: what you said it is (identify.py), or what its name says, to ask for."""
		facts = self.facts
		if not _is_file(facts):
			return None
		one = next((one for path, one in identify.own() if path == facts['path']), None)
		if one:
			return ('movie', str(one['tmdb']), '', '') if one['media'] == 'movie' else ('tv', str(one['tmdb']), str(one.get('season', '')), str(one.get('episode', '')))
		if facts['type'] not in ('', 'video'):
			return None
		folder = re.split(r'[\\/]', facts['path'].rstrip('/\\'))
		at = None if facts['dir'] else identify.episode_of(facts['path'])
		if at:  # by the name before its number, else its folder's, above the season's
			stem = os.path.splitext(folder[-1])[0]
			before = re.split(r'(?i)[ ._-]*(?:s\d{1,2}[ ._-]*e\d|\d{1,2}x\d\d)', stem)[0] if re.search(r'(?i)s\d{1,2}[ ._-]*e\d|\d{1,2}x\d\d', stem) else ''
			above = [name for name in folder[:-1] if name and not identify.SEASON.search(name)]
			name, year = identify.guess(before or (above[-1] if above else ''))
			if name:
				self.season, self.number = str(at[0]), str(at[1])
				self.guessed = 'tv', name, year
			return None
		names = [identify.guess(os.path.splitext(folder[-1])[0] if not facts['dir'] else folder[-1])] + ([identify.guess(folder[-2])] if len(folder) > 1 and not facts['dir'] else [])
		self.guessed = next((('movie', name, year) for name, year in names if year), None)  # without a year it can be anything
		return None

	def can_ask(self):
		"""Whether TMDb could tell."""
		facts = self.facts
		return bool(self.guessed or self.media and (self.numbers or facts['title'] or facts['show'] or facts['label']))

	def asked(self):
		"""As known(), by asking TMDb."""
		facts = self.facts
		try:
			if self.guessed:
				media, name, year = self.guessed
				tmdb = self._named(media, name, year)
				return None if not tmdb else ('movie', tmdb, '', '') if media == 'movie' else ('tv', tmdb, self.season, self.number)
			own = facts['type'] in ('movie', 'tvshow')  # else the numbers can be the episode's or its show's
			tmdb = self.f.find_tmdb(self.media, self.numbers) if self.numbers else None
			name = facts['title'] or facts['label'] if own else facts['show']
			if not tmdb and not own and _digits(facts['tmdb']) and name:  # TMDb's number of the show, or of the episode: by its name
				meta = self.f.details('tv', facts['tmdb'])
				if meta and _name(name) in (_name(meta['title']), _name(meta.get('translated'))):
					tmdb = facts['tmdb']
			return self._as(str(tmdb)) if tmdb else self._as(found) if name and (found := self._named(self.media, name, facts['year'] if own else '')) else None
		except Exception as e:  # no connection: the plain page has what Kodi knows
			log('not found: %s' % e, xbmc.LOGWARNING)
			return None

	def _named(self, media, name, year):
		"""TMDb's number of the title that has this very name, or None."""
		wanted, plot = _name(name), _name(self.facts['plot'])
		same = [one for one in identify._search(self.f, media, name, year) if wanted in {_name(one.get(key)) for key in ('title', 'name', 'original_title', 'original_name')}]
		told = [one for one in same if plot and _name(one.get('overview')) == plot]
		if told:
			return str(told[0]['id'])
		if year:
			came = lambda one: int((one.get('release_date') or one.get('first_air_date') or '0')[:4] or 0)
			same = [one for one in same if came(one) == int(year)] or [one for one in same if abs(came(one) - int(year)) == 1]  # elsewhere it came out later
		elif media == 'movie' and len(same) > 1:
			return None
		return str(same[0]['id']) if same else None

	def kept(self, media, tmdb):
		"""Whether what its page begins with is on this device."""
		return media == 'set' or bool(library._kept(self.f, [self._title(media, tmdb)]))

	def _title(self, media, tmdb):
		facts = self.facts
		name = facts['title'] if facts['type'] in ('movie', 'tvshow', '') else facts['show']
		year = facts['year'] if facts['type'] in ('movie', 'tvshow') else ''
		return library.known(media).get(tmdb) or library.Title(media, tmdb, name or facts['label'], int(_digits(year) or 0), 0, 0, '', '', '', False)

	def card(self, media, tmdb):
		card = cards.of(library.items(self.f, [self._title(media, tmdb)], 1)[0], cards.Look())
		if not card.props.get('plot') and not card.props.get('fanart'):  # no connection: what it came with
			about = {'fanart': self.facts['fanart']} if self.facts['type'] not in ('movie', 'tvshow') else {'fanart': self.facts['fanart'], 'plot': self.facts['plot']}
			card.props.update({k: v for k, v in about.items() if v})
		return card


# --- Opening its page -----------------------------------------------------------------------------------------------

LOOKS = ('translated', 'fanart', 'plot', 'year', 'genre', 'rating')


def _put(kind, values):
	"""A page's properties, those of the title before wiped, as a card's click does (Includes_Lumen.xml L_RowClick). rev: its lists' path, or Kodi would show
	what they had."""
	home = _home()
	values = dict(values, rev=str(int(time.time() * 10)))
	for name in nav.FIELDS[kind]:
		value = values.get(name)
		if value in (None, ''):
			home.clearProperty('lumen.%s.%s' % (kind, name))
		else:
			home.setProperty('lumen.%s.%s' % (kind, name), str(value))


def _airs(tmdb):
	"""The line about a show's next episode, so its plot has its place from the start: as the record on this device says. Without one the place is kept for it, as
	nearly every show has such a line (airs: for which show; Includes_Lumen.xml L_ShowAired)."""
	from lumen import paths, show as page
	data = page.kept_data(paths.PROFILE, tmdb)
	head, text = page.airing(data) if data else ('', '')
	return {'air_head': head, 'air_text': text, 'airs': '' if data else tmdb}


WIDTH = re.compile(r'/t/p/w(\d+)/')  # of a picture at TMDb


def _same_picture(facts):
	"""The background of Kodi's list, which is on the screen already and grows into the page's (tools/build_info_moves.py files_pictures()), unless it is a small one."""
	small = WIDTH.search(facts['fanart'])
	return facts['fanart'] if xbmc.getCondVisibility('Window.IsActive(videos)') and not (small and int(small.group(1)) < 1280) else ''


def _open(search, media, tmdb, season, number):
	home = _home()
	if media == 'set':
		_leave()
		home.setProperty('lumen.list.title', season)
		home.setProperty('lumen.list.query', 'action=mine_set&id=' + tmdb)
		return _go(nav.LIST)
	card = search.card(media, tmdb)
	if search.left():
		return None
	_leave()
	looks = dict({name: card.props.get(name) for name in LOOKS}, id=tmdb, title=card.label, logo=card.props.get('clearlogo'))
	looks['fanart'] = _same_picture(search.facts) or looks['fanart']
	if media == 'movie':
		percent = card.props.get('percent') or _digits(search.facts['percent'])
		_put('movie', dict(looks, runtime=card.props.get('mins'), path=card.path, local=card.props.get('local'), percent=percent, verb='Resume' if percent else 'Play'))
		return _go(nav.MOVIE)
	if number:
		_put('show', dict(looks, season=season, focus_index=int(number) - 1))
		facts, percent = search.facts, _digits(search.facts['percent'])
		from lumen import povhost
		_put('ep', dict(
			key='%s_%s_%s' % (tmdb, season, number), season=season, number=number, code='S%s · E%s' % (season, number), title=facts['title'] if facts['type'] == 'episode' else '',
			path=povhost.url(mode='play_media', mediatype='episode', tmdb_id=tmdb, season=season, episode=number), verb='Resume' if percent else 'Play',
			local='1' if library.find('episode', tmdb, season, number) else ''))
		_over_list()
		return _go(nav.EPISODE)
	_put('show', dict(looks, season=season, **_airs(tmdb)))
	return _go(nav.SHOW)


# --- POV's windows --------------------------------------------------------------------------------------------------

def _beneath(facts):
	"""POV's Extras don't say TMDb's number. They are about the item under them, mostly: that has it."""
	label = lambda name: xbmc.getInfoLabel('ListItem.' + name)
	show = facts['type'] == 'tvshow'
	names = {_name(label(name)) for name in (('TVShowTitle', 'Title') if show else ('Title',))}
	if _name(facts['title']) in names:
		for query in (parse_qs(urlsplit(label(place)).query) for place in ('FileNameAndPath', 'FolderPath')):
			if query.get('tmdb_id'):
				return dict(facts, card=query['tmdb_id'][0])
		if not show or label('DBType') == 'tvshow':
			return dict(facts, card=label('UniqueID(tmdb)'))
	return facts


def _person(facts):
	"""The page of a person that POV was to show."""
	if not _digits(facts['tmdb']):
		return None
	home = _home()
	_keep()
	_leave()
	if home.getProperty('lumen.person.id') != facts['tmdb']:  # else its list is as it was, and Kodi wouldn't load it again
		for name in nav.FIELDS['person']:
			home.clearProperty('lumen.person.' + name)
	for name, value in (('id', facts['tmdb']), ('name', facts['title'])):
		home.setProperty('lumen.person.' + name, value)
	_go(nav.PERSON)
