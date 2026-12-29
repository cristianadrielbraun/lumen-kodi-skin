"""What Kodi couldn't identify among your files, and what you say it is; and the folders it looks in.

Kodi's scan leaves a file out of its library when it finds no movie or episode for it, and says so only in its log. So the folders it scans
are compared with what its library has (look(): after each scan, when the disk is awake anyway). What is left over waits for you to say what
it is, and so does what the library has under no number that TMDb knows, as Lumen goes by those (library.py).

What you say about a file is kept here, in the profile: nothing is written in your folders, and Kodi's library doesn't change. library.py takes
these files into its index under numbers below 0 (adopt()), so Lumen has them as it has Kodi's: they play, and their cards say they are yours.
What you say about a title of Kodi's library goes into that library (correct.py: also when Kodi took it for another one). One you leave out stays there,
and Lumen doesn't show it.

  action=mine_manage   the Manage button of Home's Library tab: the files that wait, look for new files, add a folder... do=<one of choices()>: that
                       one straight away

Files, in the profile:
  unidentified.json   {t, files: [{path, media, root, folder}], shows: {folder: Kodi's id of the show in it}, gone: [{kind, id, path}] (folders.py),
                      mounts: [the drives that Kodi's titles are on]}: what the last look() found
  identified.json     {last, files: {path: {id, media, tmdb, title, year, season, episode, added, gone}}, out: [path, or movie:<id>, show:<id>,
                      episode:<id>]}
"""
import collections
import glob
import json
import os
import re
import sqlite3
import time
from urllib.parse import quote

import xbmc
import xbmcgui
import xbmcvfs

from lumen import folders, paths
from lumen.lang import t
from lumen.store import save

LEFT = os.path.join(paths.PROFILE, 'unidentified.json')
SAID = os.path.join(paths.PROFILE, 'identified.json')
ASKED = 'lumen.lib.asked'  # Home property: you asked for a scan; how many titles there were, to say what is new when it ends (finished())
VIDEO = tuple('.' + kind for kind in 'mkv mp4 m4v avi mov wmv mpg mpeg ts m2ts mts webm flv ogm ogv divx xvid asf rm rmvb iso'.split())
DISCS = {'video_ts': 'VIDEO_TS.IFO', 'bdmv': 'index.bdmv'}  # a disc's folder, and the file Kodi plays it by
EXTRAS = {'extras', 'extra', 'featurettes', 'featurette', 'behind the scenes', 'deleted scenes', 'interviews', 'scenes', 'shorts', 'trailers', 'trailer',
          'other', 'sample', 'samples', 'subs', 'subtitles', 'extrafanart', 'extrathumbs', '@eadir', 'lost+found', '$recycle.bin', 'system volume information'}
NOT_ONE = re.compile(r'(?:^|[\W_])(?:sample|trailer)\d*$|-(?:featurette|behindthescenes|deleted|interview|scene|short|other)\d*$', re.I)
CHOICES = 15  # titles of TMDb's to choose from
dialog = xbmcgui.Dialog()


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] identify: %s' % msg, level)


def _load(path, **empty):
	try:
		with open(path, encoding='utf-8') as f:
			return {**empty, **json.load(f)}
	except (OSError, ValueError, TypeError):
		return empty


def _said():
	return _load(SAID, last=0, files={}, out=[])


def _key(path):
	"""A path to compare: Kodi's database and its folders write the same one alike, but for the case of a disc's files."""
	return path.replace('\\', '/').lower()


# --- Your folders, and what Kodi's library has of them ------------------------------------------------------------------

# From Kodi's own database. roots: [(path, media, how many folders deep)] it scans; shut: the folders left out of that; has: the files in the library;
# shows: {file: Kodi's id of its show}; titles: {file: (its path, movie or episode, Kodi's id, a movie's other versions)}
Kodi = collections.namedtuple('Kodi', 'roots shut has shows titles')


def database():
	"""A connection to Kodi's own database, for what no call tells. LookupError when it isn't on this device (MySQL)."""
	try:
		with open(xbmcvfs.translatePath('special://profile/advancedsettings.xml'), encoding='utf-8', errors='replace') as f:
			if '<videodatabase>' in f.read():
				raise LookupError("Kodi's library is on a server")
	except OSError:
		pass
	found = glob.glob(os.path.join(glob.escape(xbmcvfs.translatePath('special://database/')), 'MyVideos*.db'))
	if not found:
		raise LookupError('no database')
	return sqlite3.connect('file:%s?mode=ro' % quote(max(found, key=os.path.getmtime)), uri=True, timeout=5)  # older ones are of older Kodis


def beside(path):
	"""The folder of the movie that a file is an extra of, by its own name (Heat (1995)-trailer.mkv) or its folder's (Interviews); '' for any other."""
	parts = re.split(r'(?<=[\\/])', path)
	at = len(parts) - 1
	while at > 1 and parts[at - 1][:-1].lower() in EXTRAS:
		at -= 1
	return ''.join(parts[:at]) if at < len(parts) - 1 or NOT_ONE.search(os.path.splitext(parts[-1])[0]) else ''


STANDARD = 40400  # Kodi's number for the kind of version that says nothing
A_VERSION = '(SELECT itemType FROM videoversiontype WHERE id = %d)' % STANDARD  # a movie's videoversion.itemType: 0 in Kodi 21, where 1 is an extra; 1 in Kodi 22


def whole(path, name):
	"""A file's path from Kodi's two columns."""
	return name if '://' in name else path + name


def _kodi():
	con = database()
	try:
		roots, shut = [], set()
		for path, content, deep, off, never in con.execute(
				"SELECT strPath, strContent, scanRecursive, noUpdate, exclude FROM path WHERE strContent IN ('movies', 'tvshows') OR exclude = 1"):
			if off or never:
				shut.add(_key(path))
			else:
				roots.append((path, 'movie' if content == 'movies' else 'tv', deep or 0))
		shows, titles, more = {}, {}, {}
		for path, name, show, number in con.execute('SELECT strPath, strFilename, idShow, idEpisode FROM episode JOIN files USING (idFile) JOIN path USING (idPath)'):
			shows[_key(whole(path, name))] = show
			titles[_key(whole(path, name))] = whole(path, name), 'episode', number, ()
		try:
			for path, name, number in con.execute("SELECT strPath, strFilename, idMedia FROM videoversion JOIN files USING (idFile) JOIN path USING (idPath) WHERE media_type = 'movie'"):
				more.setdefault(number, []).append(whole(path, name))
		except sqlite3.OperationalError:  # Kodi 20
			pass
		for path, name, number in con.execute('SELECT strPath, strFilename, idMovie FROM movie JOIN files USING (idFile) JOIN path USING (idPath)'):
			file = whole(path, name)
			titles[_key(folders.first(file))] = file, 'movie', number, tuple(one for one in more.get(number, ()) if one != file)
		has = set(shows)
		for table in ('movie', 'musicvideo', 'videoversion'):  # the last one since Kodi 21: a movie's other versions and its extras
			try:
				for path, name in con.execute('SELECT strPath, strFilename FROM files JOIN path USING (idPath) WHERE idFile IN (SELECT idFile FROM %s)' % table):
					has.update(map(_key, whole(path, name)[8:].split(' , ') if name.startswith('stack://') else [whole(path, name)]))
			except sqlite3.OperationalError:
				pass
		return Kodi(roots, shut, has, shows, titles)
	finally:
		con.close()


def _list(folder):
	inside, files = xbmcvfs.listdir(folder)
	return sorted(name.rstrip('/\\') for name in inside), sorted(files)


def _walk(root, deep, shut, stop):
	"""The video files under a folder, each with the folders between. None instead of one: told to stop."""
	line = '\\' if root.endswith('\\') else '/'
	to_do = [(root, ())]
	while to_do:
		if stop():
			yield None
			return
		folder, between = to_do.pop()
		if xbmcvfs.exists(folder + '.nomedia'):  # as Kodi's scan does: a list of the folder leaves out what is hidden
			continue
		inside, files = _list(folder)
		disc = next((name for name in inside if name.lower() in DISCS), None)
		if disc:
			yield folder + disc + line + DISCS[disc.lower()], between
			continue
		for name in files:
			stem, kind = os.path.splitext(name)
			if kind.lower() in VIDEO and not name.startswith('.') and not NOT_ONE.search(stem):
				yield folder + name, between
		if len(between) < deep:
			for name in reversed(inside):
				path = folder + name + line
				if name.lower() not in EXTRAS and not name.startswith('.') and _key(path) not in shut:
					to_do.append((path, between + (name,)))


def look(stop=lambda: False):
	"""Find the files in Kodi's folders that its library doesn't have, and the titles whose file is gone. False: told to stop, nothing was changed."""
	began, before = time.time(), _load(LEFT, files=[], shows={}, mounts=[])
	try:
		roots, shut, has, of, titles = _kodi()
	except (LookupError, sqlite3.Error, OSError) as e:
		log('no way to tell which files the library lacks: %s' % e)
		save(LEFT, {'t': int(began), 'files': [], 'shows': {}})
		return True
	left, shows, seen, unread = [], {}, set(), set()
	inner = {_key(path) for path, _, _ in roots}
	for root, media, deep in roots:
		some = False
		for found in _walk(root, deep if media == 'movie' else 99, shut | inner - {_key(root)}, stop):
			if found is None:
				return False
			path, between = found
			some = True
			folder = root + between[0] if between else ''
			seen.add(_key(path))
			if _key(path) not in has:
				left.append({'path': path, 'media': media, 'root': root, 'folder': (folder if media == 'tv' else between[-1] if between else '')})
			elif media == 'tv' and folder and _key(path) in of:
				shows.setdefault(folder, of[_key(path)])
		if not some and not any(_list(root)):  # not connected, more likely than emptied
			unread.add(root)
	left += [f for f in before['files'] if f['root'] in unread]
	shows.update((folder, show) for folder, show in before['shows'].items() if any(folder.startswith(root) for root in unread))
	without = folders.missing(titles, seen, roots, unread, before['mounts'])
	save(LEFT, {'t': int(began), 'files': left, 'shows': shows, 'gone': without, 'mounts': folders.holding((path for path, *_ in titles.values()), before['mounts'])})
	said, changed = _said(), False
	for path, one in said['files'].items():  # Kodi has it by now, or it isn't there any more: what you said is kept, in case it comes back
		gone = _key(path) in has or _key(path) not in seen and not any(path.startswith(root) for root in unread)
		if bool(one.get('gone')) != gone:
			one['gone'], changed = gone, True
	if changed:
		save(SAID, said)
	log('%d folders, %d files, %d not in the library, %d titles without their file, in %.1fs' % (len(roots), len(seen), len(left), len(without), time.time() - began))
	return True


def looked():
	return os.path.exists(LEFT)


# --- What you said ------------------------------------------------------------------------------------------------------

def own():
	"""[(path, what you said about it)] of the files that are only here, for library.py's index."""
	return [(path, one) for path, one in _said()['files'].items() if not one.get('gone')]


def file(number):
	"""The path of the file with this number (library.py: below 0), or None."""
	return next((path for path, one in own() if one['id'] == -number), None)


def _say(some):
	"""Keep what files are: {path: {media, tmdb, title, year, season, episode}}."""
	said = _said()
	for path, one in some.items():
		said['last'] += 1
		try:
			came = xbmcvfs.Stat(path).st_mtime()
		except Exception:
			came = 0
		said['files'][path] = dict(one, id=said['last'], added=time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(came or time.time())))
	save(SAID, said)


def lost(path):
	"""A file you identified isn't there any more: as look() has it."""
	said = _said()
	if path in said['files']:
		said['files'][path]['gone'] = True
		save(SAID, said)


def renumber(path, season, episode):
	"""A file you identified is another episode of its show."""
	said = _said()
	said['files'][path].update(season=season, episode=episode)
	save(SAID, said)


def forget_gone(some):
	"""These titles, {(kind, Kodi's id)}, are out of Kodi's library: they don't wait any more."""
	data = _load(LEFT, gone=[])
	data['gone'] = [one for one in data['gone'] if (one['kind'], one['id']) not in some]
	save(LEFT, data)


def _leave_out(keys):
	from lumen import library
	said = _said()
	said['out'] = sorted({*said['out'], *keys})
	for key in keys:  # you had said what it is
		said['files'].pop(key, None)
	save(SAID, said)
	some = _titles(keys)
	if some:
		library.update(some)


def _titles(keys):
	"""{(kind, Kodi's id)} of those of these that are titles of its library, not files."""
	return {(kind, int(number)) for kind, _, number in (key.partition(':') for key in keys) if kind in ('movie', 'show', 'episode') and number.isdigit()}


def left_out(there=None):
	"""{(kind, Kodi's id)} of the titles of its library that you left out. there: all it has; what you said about others is forgotten, as Kodi gives
	their numbers to new titles."""
	said = _said()
	out = _titles(said['out'])
	old = out - there if there is not None else ()
	if old:
		said['out'] = [key for key in said['out'] if not _titles([key]) & old]
		save(SAID, said)
	return out - set(old)


# --- What waits ---------------------------------------------------------------------------------------------------------

# Something to identify. name: as its file or folder is called; where: the line under it; files; show: TMDb's number of the show, when Kodi knows it;
# number: Kodi's, of a title that its library has
Group = collections.namedtuple('Group', 'media name year where files show number')
JUNK = re.compile(r'(?i)[\[({ ._-](?:480|576|720|1080|2160)[pi]\b.*|[\[({ ._-](?:4k|uhd|hdr(?:10)?|dv|x26[45]|h ?26[45]|hevc|xvid|divx|blu-?ray|b[dr]rip|web(?:-?dl|rip)?|'
                  r'hdtv|dvd(?:rip)?|remux|proper|repack|extended|unrated|remastered|multi|dual)(?=[\])} ._-]|$).*')
YEAR = re.compile(r'[\[({ ._-]((?:19|20)\d\d)(?=[\])} ._-]|$)')
CODES = (re.compile(r's(\d{1,2})[ ._-]*e(\d{1,3})', re.I), re.compile(r'(?<!\d)(\d{1,2})x(\d{2,3})(?!\d)', re.I),
         re.compile(r'(?:season|temporada|staffel|saison)[ ._-]*(\d{1,2}).*?(?:episode|episodio|folge|[ée]pisode|cap[ií]tulo)[ ._-]*(\d{1,3})', re.I))
SEASON = re.compile(r'(?:season|temporada|staffel|saison|series|s)[ ._-]*(\d{1,2})$', re.I)
NUMBER = re.compile(r'^(?:e|ep|episode|episodio|cap[ií]tulo)?[ ._-]*(\d{1,3})(?=[ ._-]|$)', re.I)


def guess(name):
	"""(title, year or '') as a file's or folder's name has it: "The.Matrix.1999.1080p.BluRay" -> ('The Matrix', '1999')."""
	years = [m for m in YEAR.finditer(name) if m.start()]  # not at the beginning: that is the title (2012, 1917)
	short = name[:years[-1].start()] if years else JUNK.sub('', name)
	short = re.sub(r'\[[^\]]*\]|\{[^}]*\}', ' ', short)
	short = re.sub(r'\s+', ' ', re.sub(r'[._]', ' ', short)).strip(' -([')
	return short or re.sub(r'[._]', ' ', name).strip(), years[-1].group(1) if years else ''


def episode_of(path):
	"""(season, episode) as a file's name and folder have it, or None."""
	parts = re.split(r'[\\/]', path)
	stem = os.path.splitext(parts[-1])[0]
	for code in CODES:
		found = code.search(stem)
		if found:
			return int(found.group(1)), int(found.group(2))
	season, number = SEASON.search(parts[-2]) if len(parts) > 1 else None, NUMBER.search(stem)
	return (int(season.group(1)), int(number.group(1))) if season and number else None


def _tail(path):
	return re.split(r'[\\/]', path.rstrip('/\\'))[-1]


def _short(name, most=48):
	"""A name that fits a dialog's heading, two lines."""
	return name if len(name) <= most else name[:most - 1].rstrip() + '…'


def _named(one):
	"""(title, year) of a movie's file: by the name that has a year, its own or its folder's; of both, one that isn't all in small letters."""
	disc = _tail(one['path']) in DISCS.values()
	names = [guess(name) for name in (*([] if disc else [os.path.splitext(_tail(one['path']))[0]]), one['folder']) if name]
	names = [name for name in names if name[1]] or names or [(_tail(one['root']), '')]
	return next((name for name in names if not name[0].islower()), names[0])


def waiting():
	"""[Group]: what you can say what it is."""
	from lumen import library
	data, said = _load(LEFT, files=[], shows={}), _said()
	done = {path for path, one in said['files'].items() if not one.get('gone')} | set(said['out'])
	out, shows = [], {}
	for one in data['files']:
		if one['path'] in done:
			continue
		if one['media'] == 'movie':
			name, year = _named(one)
			out.append(Group('movie', name, year, _tail(one['path']) if _tail(one['path']) not in DISCS.values() else one['folder'], [one['path']], '', 0))
		else:  # files right in the folder of the shows: by the name before their number
			name = one['folder'] or re.split(r'(?i)[ ._-]*(?:s\d{1,2}[ ._-]*e\d|\d{1,2}x\d\d)', os.path.splitext(_tail(one['path']))[0])[0]
			shows.setdefault(name, []).append(one['path'])
	of = library.numbers('show', set(data['shows'].values())) if shows and data['shows'] else {}
	for folder, files in shows.items():
		name, year = guess(_tail(folder))
		known = of.get(data['shows'].get(folder)) or ''
		out.append(Group('tv', name, year, t('1 episode') if len(files) == 1 else t('%d episodes') % len(files), files, known, 0))
	for kind, number, title, year in library.nameless():
		if '%s:%d' % (kind, number) not in done:
			out.append(Group('movie' if kind == 'movie' else 'tv', title, str(year or ''), t('In Kodi, without a TMDb number'), [], '', number))
	return sorted(out, key=lambda group: (group.media != 'movie', library.alphabetical(group.name)))


# --- Saying what they are -----------------------------------------------------------------------------------------------

class _Busy:
	def __enter__(self):
		xbmc.executebuiltin('ActivateWindow(busydialognocancel)')

	def __exit__(self, *_):
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')


def _row(label, label2='', icon=''):
	item = xbmcgui.ListItem(label, label2, offscreen=True)
	if icon:
		item.setArt({'icon': icon, 'thumb': icon})
	return item


def _search(f, media, name, year):
	from lumen import lang
	ask = lambda **more: f.tmdb('/search/%s' % media, query=name, language=lang.code(), include_adult='false', **more)['results']
	found = ask(**{'year' if media == 'movie' else 'first_air_date_year': year}) if year else []
	return (found or ask())[:CHOICES]


def _choose(f, group):
	"""What you pick among TMDb's titles: {tmdb, title, year}, 'out' to leave it out, or None."""
	from lumen.sources import IMG
	name, year = group.name, group.year
	while True:
		try:
			with _Busy():
				found = _search(f, group.media, name, year)
		except Exception as e:
			log('search failed: %s' % e, xbmc.LOGWARNING)
			dialog.notification('Lumen', t('No connection. Try again in a moment.'), xbmcgui.NOTIFICATION_WARNING, 3000)
			return None
		titles = []
		for one in found:
			came = (one.get('release_date') or one.get('first_air_date') or '')[:4]
			titles.append({'tmdb': str(one['id']), 'title': one.get('title') or one.get('name') or '', 'year': int(came or 0),
			               'about': one.get('overview') or '', 'poster': IMG + 'w185' + one['poster_path'] if one.get('poster_path') else ''})
		rows = [_row('%s (%d)' % (one['title'], one['year']) if one['year'] else one['title'], one['about'], one['poster'] or 'DefaultVideo.png') for one in titles]
		rows += [_row(t('Search by another name'), t('Nothing found for "%s"') % name if not titles else t('If it is none of these'), 'DefaultAddonsSearch.png'),
		         _row(t('Leave it out'), t("It isn't a movie or a show, or you don't want it here"), 'DefaultVideoDeleted.png')]
		pick = dialog.select(_short('%s (%s)' % (group.name, group.year) if group.year else group.name), rows, useDetails=True)
		if pick < 0:
			return None
		if pick < len(titles):
			return titles[pick]
		if pick == len(titles) + 1:
			return 'out'
		name, year = dialog.input(t('Its name'), name).strip() or name, ''


def _choose_episode(f, show, path):
	"""(season, episode) you pick for a file, 'out', or None."""
	from lumen import lang
	name = _short(_tail(path))
	try:
		with _Busy():
			seasons = [s for s in f.tmdb('/tv/%s' % show, language=lang.code()).get('seasons') or [] if s.get('episode_count')]
		pick = dialog.select(name, [s.get('name') or t('Season %d') % s['season_number'] for s in seasons] + [t('Leave it out')])
		if pick < 0:
			return None
		if pick == len(seasons):
			return 'out'
		season = seasons[pick]['season_number']
		with _Busy():
			episodes = f.tmdb('/tv/%s/season/%d' % (show, season), language=lang.code()).get('episodes') or []
	except Exception as e:
		log('episodes not fetched: %s' % e, xbmc.LOGWARNING)
		dialog.notification('Lumen', t('No connection. Try again in a moment.'), xbmcgui.NOTIFICATION_WARNING, 3000)
		return None
	pick = dialog.select(name, ['%d. %s' % (e['episode_number'], e.get('name') or '') for e in episodes])
	return (season, episodes[pick]['episode_number']) if pick >= 0 else None


def _identify(f, group):
	"""Ask what it is and keep it. Whether something was said."""
	from lumen import library
	keys = group.files or ['%s:%d' % ('movie' if group.media == 'movie' else 'show', group.number)]
	title = {'tmdb': group.show, 'title': group.name, 'year': int(group.year or 0)} if group.show else _choose(f, group)
	if title in (None, 'out'):
		if title:
			_leave_out(keys)
		return bool(title)
	if group.number:
		return library.number_it('movie' if group.media == 'movie' else 'show', group.number, title['tmdb'])
	about = {k: title[k] for k in ('tmdb', 'title', 'year')}
	if group.media == 'movie':
		_say({path: dict(about, media='movie') for path in group.files})
		return True
	some, out = {}, []
	for path in group.files:
		code = episode_of(path) if not group.show else None  # of a show Kodi knows, it is the number that told it nothing
		code = code or _choose_episode(f, title['tmdb'], path)
		if code is None:
			break
		if code == 'out':
			out.append(path)
		else:
			some[path] = dict(about, media='episode', season=code[0], episode=code[1])
	if out:
		_leave_out(out)
	if some:
		_say(some)
	return bool(some or out)


def _called(key):
	"""The name of a title of Kodi's library: movie:<id>..."""
	from lumen import library
	for kind, number in _titles([key]):
		name = 'tvshow' if kind == 'show' else kind
		got = library._rpc('VideoLibrary.Get%sDetails' % {'show': 'TVShow'}.get(kind, kind.capitalize()), **{name + 'id': number}).get(name + 'details')
		if got:
			return got['label']
	return t("A title of Kodi's library")


def _again():
	"""What you said before: choosing one makes it wait again; a title of Kodi's library that you left out is back."""
	from lumen import library
	changed = False
	while True:
		said = _said()
		rows = [(path, '%s (%s)' % (one['title'], one['year']) if one['media'] == 'movie' else '%s S%02dE%02d' % (one['title'], one['season'], one['episode']), _tail(path))
		        for path, one in said['files'].items() if not one.get('gone')]
		rows += [(key, _tail(key) if '/' in key or '\\' in key else _called(key), t('Left out')) for key in said['out']]
		if not rows:
			return changed
		pick = dialog.select(t('Choose one to say it again'), [_row(label, label2, 'DefaultVideo.png') for _, label, label2 in rows], useDetails=True)
		if pick < 0:
			return changed
		said['files'].pop(rows[pick][0], None)
		said['out'] = [key for key in said['out'] if key != rows[pick][0]]
		save(SAID, said)
		back = _titles([rows[pick][0]])
		if back:
			library.update(back)
		changed = True


# --- Folders ------------------------------------------------------------------------------------------------------------

def _wait(test, most):
	monitor, until = xbmc.Monitor(), time.monotonic() + most
	while time.monotonic() < until:
		if test():
			return True
		if monitor.waitForAbort(0.1):
			return False
	return False


def add_folder():
	"""Kodi has no call to add a folder, only its own dialogs: this opens them, and goes back when they are done."""
	from lumen import library
	see = xbmc.getCondVisibility
	kinds = [xbmc.getLocalizedString(n).strip().rstrip(':') for n in (20344, 20342, 20343)]  # This directory contains; Movies; TV shows
	if not dialog.yesno(t('Add a folder'), t('Choose the folder first, on this device or on the network. Then Kodi asks what is in it: under "%s", choose %s or %s.') % tuple(kinds),
	                    yeslabel=t('Continue'), nolabel=t('Cancel'), defaultbutton=xbmcgui.DLG_YESNO_YES_BTN):
		return
	before = _folders()
	_expect()
	xbmc.executebuiltin('ActivateWindow(Videos,sources://video/,return)')
	path = lambda n: xbmc.getInfoLabel('Container.ListItemAbsolute(%d).FolderPath' % n)
	if not _wait(lambda: see('Window.IsActive(videos) + !Container.IsUpdating + Integer.IsGreater(Container.NumAllItems,0)') and
	             xbmc.getInfoLabel('Container.FolderPath').startswith('sources://video'), 10):
		return
	at = next((n for n in range(int(xbmc.getInfoLabel('Container.NumAllItems') or 0)) if path(n) == 'add'), None)
	if at is None:  # Kodi hides it (a setting for children's profiles): its own page of folders says why
		return
	xbmc.executebuiltin('SetFocus(%s,%d,absolute)' % (xbmc.getInfoLabel('System.CurrentControlID'), at))
	if not _wait(lambda: xbmc.getInfoLabel('ListItem.FolderPath') == 'add', 3):
		return
	xbmc.executebuiltin('Action(Select)')
	if _wait(lambda: see('Window.IsActive(mediasource)'), 5):
		xbmc.executebuiltin('SetFocus(11)')  # Browse
		_wait(lambda: see('Control.HasFocus(11)'), 2)
		xbmc.executebuiltin('Action(Select)')
		if _wait(lambda: see('Window.IsActive(filebrowser)'), 5):
			_wait(lambda: not see('Window.IsActive(filebrowser)'), 1800)
			if _wait(lambda: see('Window.IsActive(mediasource) + Control.IsEnabled(18)'), 2):
				xbmc.executebuiltin('SetFocus(18)')  # OK: Kodi has named it already
	quiet = [time.monotonic()]

	def over():
		if see('System.HasActiveModalDialog'):
			quiet[0] = time.monotonic()
		return time.monotonic() - quiet[0] > 1.5
	_wait(over, 3600)
	if not see('Library.IsScanningVideo'):
		new = _folders() - before
		for folder in new:  # Kodi asked whether to go through it now, with No chosen
			library._rpc('VideoLibrary.Scan', directory=folder, showdialogs=True)
		if not new:
			xbmcgui.Window(10000).clearProperty(ASKED)
	if see('Window.IsActive(videos)') and xbmc.getInfoLabel('Container.FolderPath').startswith('sources://video'):
		xbmc.executebuiltin('Action(PreviousMenu)')


def _folders():
	"""The folders Kodi goes through; none when there is no telling."""
	try:
		return {root[0] for root in _kodi().roots}
	except (LookupError, sqlite3.Error, OSError):
		return set()


def _expect():
	"""You asked for the scan: finished() says what came of it."""
	from lumen import library
	xbmcgui.Window(10000).setProperty(ASKED, str(len(library.have())))


def scan():
	try:
		some = bool(_kodi().roots)
	except (LookupError, sqlite3.Error, OSError):
		some = True
	if not some:
		if dialog.yesno(t('Look for new files'), t('Kodi has no folder to look in yet.'), yeslabel=t('Add a folder'), nolabel=t('Cancel'), defaultbutton=xbmcgui.DLG_YESNO_YES_BTN):
			add_folder()
		return
	from lumen import library
	if not xbmc.getCondVisibility('Library.IsScanningVideo'):
		library._rpc('VideoLibrary.Scan', showdialogs=True)
	_expect()
	dialog.notification('Lumen', t('Looking for new files'), xbmcgui.NOTIFICATION_INFO, 2500, False)


def finished():
	"""A scan ended, and Lumen has what it found: say so if you asked for it."""
	from lumen import library
	home = xbmcgui.Window(10000)
	before = home.getProperty(ASKED)
	if not before:
		return
	home.clearProperty(ASKED)
	new, wait, gone = len(library.have()) - int(before), len(waiting()), folders.count()
	line = (t('1 new title') if new == 1 else t('%d new titles') % new) if new > 0 else t('Nothing new')
	if wait:
		line += ' · ' + t('%d to identify') % wait
	if gone:
		line += ' · ' + t('%d gone') % gone
	dialog.notification(t('Your library'), line, xbmcgui.NOTIFICATION_INFO, 5000, False)


# --- The Manage button --------------------------------------------------------------------------------------------------

def _go_through(f):
	"""The files that wait, one after the other until none is left or you go back. Whether something was said."""
	from lumen import library
	changed = False
	while True:
		groups = waiting()
		if not groups:
			return changed
		rows = [_row('%s (%s)' % (g.name, g.year) if g.year else g.name, g.where, 'DefaultMovies.png' if g.media == 'movie' else 'DefaultTVShows.png') for g in groups]
		at = dialog.select(t('%d to identify') % len(groups), rows, useDetails=True)
		if at < 0:
			return changed
		if _identify(f, groups[at]):
			library.adopt()
			changed = True


def choices():
	"""What Manage has now, from the top: [(its name, which is its icon's and what do= takes; what it says; what it says under that)]. The list that opens and
	the section of the Library tab (overview.py says it to the skin) are both made from it."""
	from lumen import browse, downloads
	wait, gone, said = len(waiting()), folders.count(), _said()
	gaps = sum(bool(gap.missing) for gap in browse.gaps().values())
	before = len(said['out']) + sum(not one.get('gone') for one in said['files'].values())
	some = [('identify', t('%d to identify') % wait, t("What Kodi couldn't tell by itself"))] if wait else []
	if gone:
		some.append(('gone', t('1 title without its file') if gone == 1 else t('%d titles without their file') % gone, t('Moved, renamed or deleted')))
	some += [('scan', t('Look for new files'), t('Kodi goes through your folders')), ('add', t('Add a folder'), t('On this device or on the network')),
	         ('rows', t('Rows for the home page'), t('Your library in Movies and TV Shows'))]
	if gaps:
		some.append(('missing', t('Missing episodes'), t('In 1 show') if gaps == 1 else t('In %d shows') % gaps))
	if before:
		some.append(('again', t('What you identified or left out'), t('1 file. OK to change it') if before == 1 else t('%d files. Choose one to change it') % before))
	if downloads.enabled() and any(job['status'] == 'done' for job in downloads.index().values()):
		some.append(('space', t('Free up space'), t('%s free. Which downloads to delete') % downloads.gb(downloads.free_space())))
	return some


def icon(what):
	"""Lumen's drawing of one of them (the skin's, tools/setting_art.py)."""
	return 'lumen/manage/%s.png' % what


def _do(what, f):
	"""Do one of the choices. (Manage is over with that, something was said about a file)."""
	if what in ('scan', 'add'):
		(scan if what == 'scan' else add_folder)()
		return True, False
	if what == 'missing':
		from lumen import browse
		return browse.missing({}), False
	if what == 'rows':
		from lumen import config, manager
		page = dialog.select(t('Rows for the home page'), [t('Movies'), t('TV Shows')])
		return page >= 0 and bool(manager.add_library(config.PAGES[page])), False
	if what == 'space':
		from lumen import space
		space.review()
		return False, False
	return False, bool(_go_through(f) if what == 'identify' else folders.review() if what == 'gone' else _again())


def manage(params):
	"""action=mine_manage."""
	from lumen import library, refresh
	do = params.get('do')
	if do not in ('scan', 'add') and not looked():
		with _Busy():
			look()
	f, changed, over = None if do in ('scan', 'add') else refresh.fetcher(), False, False
	while not over:
		what = do
		if not do:
			some = choices()
			at = dialog.select(t('Your library'), [_row(name, line, icon(what)) for what, name, line in some], useDetails=True)
			if at < 0:
				break
			what = some[at][0]
		over, said = _do(what, f)
		if said:
			library.adopt()
			changed = True
		over = over or bool(do)
	return library.spread if changed else None
