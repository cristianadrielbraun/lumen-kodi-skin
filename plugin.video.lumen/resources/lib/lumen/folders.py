"""The folders Kodi's library is made from: new files are found without asking, and titles whose file is gone can be taken out.

  Watcher   the service: has Kodi go through the folders now and then, as Lumen settings > Home > Library > Look for new files says, and
            through those of a drive when it is connected. Never while something plays, and it waits for a quiet moment.
  gone()    the titles whose file isn't there any more, as the last look at the folders found them (identify.look()). Nothing goes by itself:
            the Manage button of Home's Library tab lists them (review()), and Play offers it for the one it was asked for (offer()).

A file is only gone when the place it was in is there: its folder has something in it, and no disk that was mounted there when it was last seen
is missing. A drive that isn't connected, or a server that is off, changes nothing.
"""
import os
import re
import sqlite3
import time

import xbmc
import xbmcgui
import xbmcvfs

from lumen.lang import t

MOUNTS = '/proc/self/mounts'  # Linux and Android
SETTING, USUAL = 'lumen_library_scan', '24'  # a skin setting: never, start (once, when Kodi starts), or every so many hours
SETTLED = 90  # seconds after Kodi starts, or the device wakes up: its network and its disks take a moment
QUIET = 60  # seconds without a key press before the folders are gone through
PATIENCE = 15 * 60  # but no longer than this after it is due
dialog = xbmcgui.Dialog()


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] folders: %s' % msg, level)


# --- What is connected --------------------------------------------------------------------------------------------------

def drives():
	"""Where disks and shares are mounted; the drives' letters on Windows, their folders on a Mac."""
	try:
		with open(MOUNTS, encoding='utf-8', errors='replace') as f:
			return frozenset(re.sub(r'\\([0-7]{3})', lambda m: chr(int(m.group(1), 8)), line.split(' ')[1]) for line in f if line.count(' ') > 1)
	except OSError:
		pass
	if os.name == 'nt':
		return frozenset(letter + ':\\' for letter in 'CDEFGHIJKLMNOPQRSTUVWXYZ' if os.path.exists(letter + ':\\'))
	try:
		return frozenset('/Volumes/' + name for name in os.listdir('/Volumes'))
	except OSError:
		return frozenset()


def _local(path):
	"""A path on this device, as identify._key() has them; '' for one on the network."""
	from lumen import identify
	path = xbmcvfs.translatePath(path) if path.startswith('special://') else path
	return '' if '://' in path else identify._key(path)


def _under(path, drive):
	from lumen import identify
	return path.startswith(identify._key(drive).rstrip('/') + '/')


def holding(paths, before):
	"""The drives that these files are on, of those mounted now and those that were before."""
	folders = {_local(path).rpartition('/')[0] + '/' for path in paths} - {'/'}
	return sorted(drive for drive in drives() | set(before) if drive != '/' and any(_under(folder, drive) for folder in folders))


def away(path, before):
	"""Whether a file was on a drive (before: holding()) that isn't connected now."""
	path, here = _local(path), drives()
	return bool(path) and any(_under(path, drive) for drive in before if drive not in here)


# --- Titles whose file is gone --------------------------------------------------------------------------------------------

def first(path):
	"""The file of a title; of a movie in parts, its first."""
	return path[8:].split(' , ')[0] if path.startswith('stack://') else path


def missing(titles, seen, roots, unread, before):
	"""[{kind, id, path}] of Kodi's titles ({key: (path, kind, Kodi's id, its other files)}) whose file is gone. seen: the files that are in the folders
	(roots); unread: folders that had nothing in them; before: holding() of the last time."""
	from lumen import identify, library
	inner = sorted(((identify._key(root), root) for root, _, _ in roots), key=lambda pair: -len(pair[0]))
	out = []
	for key, (path, kind, number, more) in titles.items():
		if key in seen or not library._file(path):
			continue
		root = next((root for start, root in inner if key.startswith(start)), None)
		if root and root not in unread and not away(path, before) and not any(library._reached(one) for one in (path, *more)):
			out.append({'kind': kind, 'id': number, 'path': path})
	return out


def _surely(path):
	"""Whether a file that isn't there is gone, and not only out of reach."""
	from lumen import identify
	try:
		roots = identify._kodi().roots
	except (LookupError, sqlite3.Error, OSError):
		return False
	path = first(path)
	root = max((root for root, _, _ in roots if identify._key(path).startswith(identify._key(root))), key=len, default=None)
	return bool(root) and any(identify._list(root)) and not away(path, identify._load(identify.LEFT, mounts=[])['mounts']) and not xbmcvfs.exists(path)


def gone():
	"""[({kind, id, path}, its name)] of the titles that are still in Kodi's library."""
	from lumen import identify, library
	out = []
	for one in identify._load(identify.LEFT, gone=[])['gone']:
		if one['kind'] == 'movie':
			name = ['%s (%d)' % (title, year) if year else title for title, year in library._read('SELECT title, year FROM movie WHERE id = ?', (one['id'],))]
		else:
			name = ['%s  ·  %s' % (title, t('S%d E%d') % (season, number)) for title, season, number in library._read(
				'SELECT title, season, number FROM episode JOIN show ON show.id = episode.show WHERE episode.id = ?', (one['id'],))]
		if name:
			out.append((one, name[0]))
	return sorted(out, key=lambda pair: (pair[0]['kind'] != 'movie', library.alphabetical(pair[1])))


def count():
	return len(gone())


def remove(some):
	"""Take titles out of Kodi's library, whose file isn't there: [{kind, id, path}]. How many of them went."""
	from lumen import identify, library
	went, shows = set(), set()
	for one in some:
		if xbmcvfs.exists(first(one['path'])):  # it has come back
			continue
		if one['id'] < 0:  # one you identified: only Lumen has it
			identify.lost(one['path'])
		else:
			shows |= {show for show, in library._read('SELECT show FROM episode WHERE id = ?', (one['id'],))} if one['kind'] == 'episode' else set()
			if library._rpc('VideoLibrary.Remove' + one['kind'].capitalize(), **{one['kind'] + 'id': one['id']}) != 'OK':
				continue
		went.add((one['kind'], one['id']))
	for show in shows:  # one without episodes is of no use
		if (library._rpc('VideoLibrary.GetEpisodes', tvshowid=show, limits={'start': 0, 'end': 1}).get('limits') or {}).get('total') == 0:
			library._rpc('VideoLibrary.RemoveTVShow', tvshowid=show)
			went.add(('show', show))
	if went:
		library.update({title for title in went if title[1] > 0})
		library.adopt()
		identify.forget_gone(went)
		log('%d titles without a file taken out of the library' % len(went))
	return sum(kind != 'show' for kind, _ in went)


def review():
	"""The Manage button's list of them: those that stay ticked go. Whether any went."""
	from lumen import identify
	some = gone()
	picked = dialog.multiselect(t('Their file is gone. Take them out?'), [identify._row(name, identify._tail(one['path']), 'DefaultMovies.png' if one['kind'] == 'movie' else 'DefaultTVShows.png')
	                            for one, name in some], preselect=list(range(len(some))), useDetails=True)
	if not picked:
		return False
	with identify._Busy():
		went = remove([some[n][0] for n in picked])
	told(went)
	return bool(went)


def told(went):
	dialog.notification(t('Your library'), t('1 title taken out') if went == 1 else t('%d titles taken out') % went, xbmcgui.NOTIFICATION_INFO, 3000, False)


def offer(media, numbers, about):
	"""Play was asked for a title whose file isn't there (numbers: library.copies(); about: what Kodi has of the first). It can be looked for online;
	and when the file is gone for good, the title can go. True: look online."""
	from lumen import library
	files = [{'kind': media, 'id': number, 'path': library._about(media, number).get('file') or ''} for number in numbers]
	name = about.get('title') or (library._name(media, numbers[0]) if numbers else '') or 'Lumen'
	if not files or not all(one['path'] and _surely(one['path']) for one in files):
		return dialog.yesno(name, t("Your file isn't there now. If it is on another disk or computer, check that it is connected."),
		                    yeslabel=t('Search online'), nolabel=t('Cancel'))
	choice = dialog.yesnocustom(name, t('Your file is gone: it was moved, renamed or deleted. You can look for the title online, or take it out of your library.'),
	                            customlabel=t('Take it out'), nolabel=t('Cancel'), yeslabel=t('Search online'))
	if choice == 2:
		went = remove(files)
		library.spread()
		told(went)
	return choice == 1


# --- New files by themselves ----------------------------------------------------------------------------------------------

def how_often():
	"""never, start, or a number of hours. The skin has the setting: with another one Lumen leaves the folders alone."""
	from lumen import config
	if not config.lumen_skin():
		return 'never'
	value = xbmc.getInfoLabel('Skin.String(%s)' % SETTING)
	return value if value in ('never', 'start') or value.isdigit() else USUAL


class Watcher:
	"""The service calls tick() every few seconds."""

	def __init__(self):
		self.drives = drives()
		self.began = self.last = time.time()
		self.new = set()  # folders of a drive that has just been connected
		self.started, self.due, self.note = False, 0, False

	def told(self, method):
		"""A notification of Kodi's library: whoever asked for that scan, it was one."""
		if method == 'VideoLibrary.OnScanFinished':
			self.note = True

	def tick(self, now, playing):
		from lumen import library
		if now - self.last > 2 * SETTLED:  # the device slept
			self.began = now
		self.last, here = now, drives()
		came, self.drives = here - self.drives, here
		if self.note:
			self.note = False
			library.note('scanned', int(now))
		often = how_often()
		if often == 'never':
			return
		if came:
			self.new |= {root for root in self._roots() or () if any(_under(_local(root), drive) for drive in came)}
		if playing or xbmc.getCondVisibility('Library.IsScanningVideo'):
			return
		if self.new:
			for root in sorted(self.new):
				log('connected: going through %s' % root)
				library._rpc('VideoLibrary.Scan', directory=root, showdialogs=False)
			self.new = set()
			return
		if now - self.began < SETTLED or (self.started if often == 'start' else now - library._state('scanned', 0) < float(often) * 3600):
			self.due = 0
			return
		self.due = self.due or now
		if xbmc.getGlobalIdleTime() < QUIET and now - self.due < PATIENCE:
			return
		self.started, self.due = True, 0
		library.note('scanned', int(now))
		roots = self._roots()
		if roots or roots is None and library.have():
			log('going through your folders')
			library._rpc('VideoLibrary.Scan', showdialogs=False)

	@staticmethod
	def _roots():
		"""The folders Kodi goes through; None when there is no telling (a library on a server)."""
		from lumen import identify
		try:
			return {root for root, _, _ in identify._kodi().roots}
		except (LookupError, sqlite3.Error, OSError):
			return None
