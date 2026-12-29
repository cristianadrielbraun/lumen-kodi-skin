"""Convert to local library: a download becomes a file of your own library, in one of the folders that Kodi goes through.

A download is there for a while: Free up space offers to delete it, and Delete watched downloads does it unasked. What you convert is moved to the
folder you choose (ask()), Lumen's downloads forget it, and from then on it is as any other file of yours: nothing of Lumen deletes it.

The service moves them, one after the other (run()), as only Kodi can write to a folder on the network:
  1. the video: renamed where that can be done, which takes no time; else copied under another name (PART), compared, and only then given its own;
  2. its subtitles, and a small .nfo with TMDb's number, so that Kodi doesn't have to guess what it is;
  3. what it is is kept as if you had identified the file (identify.py), so Lumen has it at once, and also if Kodi never does;
  4. the downloader forgets it, and only then what was copied is deleted from the downloads;
  5. Kodi goes through that folder.
Until 4 the download stays as it was: when something fails, or you stop it, nothing is lost. Nothing is moved while a video plays. When Kodi closes
halfway, a copy starts again the next time. A file that has the name already is never replaced: the new one gets a number.

Download and convert to local library, when a download starts (downloads.add): the same, asked before there is a file (ask(later=...)). It waits here
until the download is done, however long that takes; when that fails it goes on waiting, as it can be tried again. And the automatic downloads of a
show: asked once, when they are turned on (always()), and put here as each is queued (fetch.py).

Files, in the downloads' state folder:
  keep/<number>.json    a download that waits: {id, root, finder, deep, to, show, placed, job}. placed: 1 is done, there is no way back.
                        One asked for before it was downloaded has asked too (when), and old: when the file it replaces was finished
  keep.json             {movie, tv: the folder you chose last, scan: [folders for Kodi to go through]}
"""
import collections
import errno
import glob
import json
import os
import re
import shutil
import sqlite3
import threading
import time
from urllib.parse import quote, unquote
from xml.sax.saxutils import escape

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, downloads, identify, library, paths
from lumen.lang import t
from lumen.store import save

WAITING = os.path.join(paths.DL, 'keep')
CHOSEN = os.path.join(paths.DL, 'keep.json')
PART = '.lumen-part'  # after the name of a copy that isn't whole yet: not a video to Kodi
CHUNK = 1 << 20
SPARE = 100 << 20  # bytes that stay free on the disk a file is copied to
RELEASE = 15  # seconds the downloader has to forget a download; else at the next round
GRACE = 30  # seconds until the downloader must have a download that was asked for
SUBTITLES_WAIT = 600  # seconds at most from the end of a download until its subtitles are there
WEB = 'dav://', 'davs://'
SUBTITLES = ('.srt', '.ass', '.ssa', '.sub', '.idx', '.vtt', '.smi', '.sup')
LOCAL = 'metadata.local'  # Kodi's title finder that only reads .nfo files
MOVING = 'keep'  # the notification that has the service begin

Root = collections.namedtuple('Root', 'path finder deep')  # a folder Kodi goes through, what it finds titles with, how many folders deep
_lock, _busy = threading.Lock(), {'thread': None}


class Stopped(Exception):
	"""Kodi closes: again the next time."""


class Cancelled(Exception):
	"""You changed your mind."""


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] keep: %s' % msg, level)


# --- What waits ---------------------------------------------------------------------------------------------------------

def _load(path):
	try:
		with open(path, encoding='utf-8') as f:
			data = json.load(f)
		return data if isinstance(data, dict) else {}
	except (OSError, ValueError):
		return {}


def _queue():
	"""[(file, what it asks)], the first one first."""
	return [(path, one) for path, one in ((path, _load(path)) for path in sorted(glob.glob(os.path.join(glob.escape(WAITING), '*.json')))) if one.get('id')]


def waiting():
	"""The ids of the downloads that are on their way to your library, those that aren't downloaded yet too."""
	return {one['id'] for _, one in _queue()}


def _waits(one, jobs):
	"""Whether it isn't its turn yet: what was asked for with the download, until that is done. jobs: downloads.index()."""
	if one.get('placed') or not one.get('asked'):
		return False
	job = jobs.get(one['id'])
	if not job or job['status'] == 'done' and one.get('old') and job.get('finished') == one['old']:  # the downloader hasn't read about it yet
		return abs(time.time() - one['asked']) < GRACE or bool(glob.glob(os.path.join(glob.escape(downloads.INBOX), '*-add*.json')))
	return job['status'] != 'done' or _subtitles_come(job)


def _subtitles_come(job):
	"""Whether Lumen is still to look for the subtitles of what was just downloaded: it does for downloads (subs.py), and they move with it."""
	from lumen import subs
	if abs(time.time() - (job.get('finished') or 0)) > SUBTITLES_WAIT or not subs.enabled():
		return False
	return (subs.entry(job['id']) or {'state': 'waiting'})['state'] in ('waiting', 'searching')


def stop(job_id):
	"""It stays a download. False: it is in the library already."""
	for path, one in _queue():
		if one['id'] == job_id:
			if one.get('placed'):
				return False
			_forget(path)
	return True


def _forget(path):
	try:
		os.remove(path)
	except OSError:
		pass


def _remember(**some):
	save(CHOSEN, dict(_load(CHOSEN), **some))


# --- Your folders -------------------------------------------------------------------------------------------------------

def roots(media):
	"""[Root] of the folders with movies, or with shows, that Kodi goes through. Not a folder that is one movie or one show itself. LookupError,
	sqlite3.Error: there is no telling."""
	con = identify.database()
	try:
		return [Root(path, finder or '', deep or 0) for path, finder, deep, single in con.execute(
			'SELECT strPath, strScraper, scanRecursive, useFolderNames FROM path WHERE strContent = ? AND NOT COALESCE(noUpdate, 0) AND NOT COALESCE(exclude, 0) ORDER BY strPath',
			('movies' if media == 'movie' else 'tvshows',))
			if not (single and not deep) and (path.partition('://')[0].lower() if '://' in path else '') in library.REACHED]
	finally:
		con.close()


def _line(path):
	return '\\' if '\\' in path and '/' not in path else '/'


def _local(path):
	"""A path on this device, as Python has it; '' for one on the network."""
	path = xbmcvfs.translatePath(path)
	return '' if '://' in path else path


def _spelled(name, root):
	"""A name as it goes in a path there: in a web address (WebDAV) without spaces and the like."""
	return quote(name, safe="()!'*,;:@&=+$") if root.lower().startswith(WEB) else name


def _label(path):
	"""A folder as it is shown: without a password in it."""
	path = unquote(path) if path.lower().startswith(WEB) else path
	return downloads.folder_label(re.sub(r'(?<=://)[^/@]*@', '', path).rstrip('/\\') or path)


def _inside(job, some):
	"""(the folder of these that a download is in already, its path as Kodi has it), or None: downloads can go right into the library's folders."""
	file = downloads.local_path(job)
	for root in some:
		at = _local(root.path)
		if at and identify._key(file).startswith(identify._key(at)):
			rest = re.split(r'[\\/]', file[len(at):])
			if len(rest) - 1 <= root.deep if job['media'] == 'movie' else 2 <= len(rest) <= 3 and rest[0].lower() != 'tv':  # else Kodi doesn't look there, or takes TV for the show
				return root, root.path + _line(root.path).join(rest)
	return None


def _show(tmdb, some):
	"""(root, the show's folder, {season: its folder}) of a show that your library has in one of these folders, or None. A new episode goes with the others."""
	shows = {number for number, in library._read('SELECT id FROM show WHERE tmdb = ? AND id > 0', (str(tmdb),))}
	if not shows:
		return None
	seasons = dict(library._read('SELECT id, season FROM episode WHERE show IN (%s)' % ','.join('%d' % number for number in shows)))
	kodi, found, folders = identify._kodi(), None, collections.defaultdict(set)
	for key, show in kodi.shows.items():
		if show not in shows:
			continue
		path, _, number, _ = kodi.titles[key]
		root = max((root for root in some if path.startswith(root.path)), key=lambda root: len(root.path), default=None)
		if not root:
			continue
		line = _line(root.path)
		first, more, _ = path[len(root.path):].partition(line)
		if not more:  # right in the folder of all the shows
			continue
		folder = root.path + first + line
		found = found or (root, folder)
		if folder == found[1] and seasons.get(number) is not None:
			folders[seasons[number]].add(path.rpartition(line)[0] + line)
	# not where each episode has a folder of its own
	return found and (*found, {season: min(at) for season, at in folders.items()
	                           if len(at) == 1 and not any(code.search(identify._tail(min(at))) for code in identify.CODES)})


# --- Asking -------------------------------------------------------------------------------------------------------------

def _writable(root):
	"""Whether a file can be made in a folder."""
	probe = root + '.lumen-write-test'
	try:
		at = _local(probe)
		if at:
			open(at, 'w').close()
			os.remove(at)
			return True
		with xbmcvfs.File(probe, 'w') as f:
			done = f.write('1')
		return bool(xbmcvfs.delete(probe)) and bool(done)
	except Exception as e:
		log('%s: %s' % (_label(root), e), xbmc.LOGWARNING)
		return False


def _pick(some, now=None):
	rows = [_label(root.path) for root in some]
	at = xbmcgui.Dialog().select(t('Which folder of your local library?'), rows, preselect=some.index(now) if now in some else -1)
	return some[at] if at >= 0 else None


def ask(jobs, later='', name=''):
	"""Finished downloads, of one kind, are to be kept: ask where, and have the service move them. Whether any will be. later: they aren't downloaded
	yet, 'new' when they only will be after this, 'now' when they are on their way; name: what they are together."""
	jobs, root = _ask(jobs, later, name)
	if root:
		put(jobs, root._asdict(), later)
	return bool(root)


def always(tmdb_id, title, name, media='episode', year=None):
	"""What Lumen downloads by itself, a show's episodes (follow.py) or movies (wanted.py), is to be kept: ask where. {path, finder, deep}, for put(), or None."""
	one = {'media': media, 'tmdb_id': str(tmdb_id), 'title': title, 'year': year}  # as any of them would be
	if media == 'episode':
		one.update(season=1, episode=1)
	root = _ask([dict(one, dest=downloads.destination(one, '.mkv'))], 'always', name)[1]
	return root and root._asdict()


def has_folder(media):
	"""Whether Kodi's library has a folder for movies, or for shows, as far as can be told."""
	try:
		return bool(roots(media))
	except (LookupError, sqlite3.Error, OSError):
		return False


def _ask(jobs, later, name):
	"""(those of them that are to be moved, the Root), or ([], None)."""
	from lumen import space
	dialog, title = xbmcgui.Dialog(), t('Download and convert to local library') if later in ('new', 'always') else t('Convert to local library')
	yes = t('Download') if later == 'new' else t('Convert')
	if later:
		jobs = [dict(job, root=job.get('root') or downloads.root_for(job['media'])) for job in jobs]
	else:
		busy = waiting()
		jobs = [job for job in jobs if job['status'] == 'done' and job['id'] not in busy]
	if not jobs:
		return [], None
	kind = 'movie' if jobs[0]['media'] == 'movie' else 'tv'
	try:
		with identify._Busy():
			some = roots(kind)
			theirs = _show(jobs[0]['tmdb_id'], some) if some and kind == 'tv' else None
			have = [job for job in jobs if not _inside(job, some) and space._also(job)] if some and not (later == 'always' or later and len(jobs) > 1) else []  # of a season only the episodes you haven't are downloaded
	except (LookupError, sqlite3.Error, OSError) as e:
		log("no telling which folders there are: %s" % e, xbmc.LOGWARNING)
		dialog.ok(title, t("Lumen can't tell which folders Kodi's library has. This doesn't work with a library on a MySQL server."))
		return [], None
	if not some:
		if dialog.yesno(title, t("Kodi's library has no folder for movies yet. Add one first.") if kind == 'movie' else t("Kodi's library has no folder for shows yet. Add one first."),
		                yeslabel=t('Add a folder'), nolabel=t('Cancel')):
			identify.add_folder()
		return [], None
	if have:
		if len(jobs) == 1:
			if not dialog.yesno(title, t('%s[CR]Your library has another file of it. Keep both?') % downloads.short_name(jobs[0]), yeslabel=t('Keep both'), nolabel=t('Cancel')):
				return [], None
		else:
			answer = dialog.yesnocustom(title, t('Your library has another file of %d of these. Keep both?') % len(have), customlabel=t('Leave those out'),
			                            yeslabel=t('Keep both'), nolabel=t('Cancel'))
			if answer not in (1, 2):
				return [], None
			if answer == 2:
				jobs = [job for job in jobs if job not in have]
				if not jobs:
					return [], None
	many = later == 'always' or len(jobs) > 1
	name = name or (downloads.short_name(jobs[0]) if len(jobs) == 1 else t('%d downloads') % len(jobs))
	after = t("Part of your local library from then on, no longer a download: Lumen doesn't delete it.") if not many else \
		t("Part of your local library from then on, no longer downloads: Lumen doesn't delete them.")
	if all(_inside(job, some) for job in jobs):  # nothing to move
		root = _inside(jobs[0], some)[0]
		if not dialog.yesno(title, '%s[CR]%s[CR]%s' % (name, (t("Downloads go right into your library's folder %s.") if later else t("Already in your library's folder %s.")) % _label(root.path), after), yeslabel=yes, nolabel=t('Cancel')):
			return [], None
	else:
		root = theirs[0] if theirs else next((root for root in some if root.path == _load(CHOSEN).get(kind)), some[0] if len(some) == 1 else None) or _pick(some)
		moves = (t('Once downloaded, the file moves to %s.') if not many else t('Once downloaded, the files move to %s.')) if later else \
			t('The file moves to %s.') if not many else t('The files move to %s.')
		while root:
			text = '%s[CR]%s[CR]%s' % (name, moves % _label(theirs[1] if theirs else root.path), after)
			if len(some) > 1 and not theirs:
				answer = dialog.yesnocustom(title, text, customlabel=t('Another folder'), yeslabel=yes, nolabel=t('Cancel'))
			else:
				answer = int(dialog.yesno(title, text, yeslabel=yes, nolabel=t('Cancel')))
			if answer == 2:
				root = _pick(some, root) or root
				continue
			if answer != 1:
				return [], None
			break
		if not root:
			return [], None
		with identify._Busy():
			fine = _writable(root.path)
		if not fine:
			dialog.ok(title, t("Lumen can't write to this folder:[CR]%s") % _label(root.path))
			return [], None
		if not theirs:
			_remember(**{kind: root.path})
	return jobs, root


def put(jobs, root, later=''):
	"""Have the service move these, once they are downloaded. root: {path, finder, deep}; later: as in ask()."""
	os.makedirs(WAITING, exist_ok=True)
	first, now = int(time.time() * 1000), downloads.index() if later else {}
	for n, job in enumerate(jobs):
		one = {'id': job['id'], 'root': root['path'], 'finder': root['finder'], 'deep': root['deep']}
		if later:
			stop(job['id'])  # what was asked for with a download that failed
			old = now.get(job['id']) or {}
			one.update(asked=int(time.time()), old=old.get('finished') if old.get('status') == 'done' and later == 'new' else None)
		save(os.path.join(WAITING, '%d-%04d.json' % (first, n)), one)
	xbmc.executebuiltin('NotifyAll(plugin.video.lumen,%s)' % MOVING)


# --- Files, here and on the network -------------------------------------------------------------------------------------
# On this device all of it is Python's: Kodi keeps a folder's list for a while, and what isn't in it isn't there to Kodi (_tell).

def _exists(path):
	at = _local(path)
	return os.path.exists(at) if at else bool(xbmcvfs.exists(path))


def _names(folder):
	"""What is in a folder; nothing when it isn't there."""
	at = _local(folder)
	if at:
		return os.listdir(at) if os.path.isdir(at) else []
	return [name for some in identify._list(folder) for name in some] if xbmcvfs.exists(folder) else []


def _tell(folder):
	"""Have Kodi forget the list it has of a folder: it does when it deletes a file there."""
	at = _local(folder)
	if at:
		probe = os.path.join(at, '.lumen-write-test')
		open(probe, 'w').close()
		if not xbmcvfs.delete(folder + '.lumen-write-test') and os.path.exists(probe):
			os.remove(probe)


def _size(path):
	"""Not by xbmcvfs.Stat, whose number is too small for 2 GB on a 32-bit system."""
	at = _local(path)
	if at:
		return os.path.getsize(at) if os.path.exists(at) else -1
	if not xbmcvfs.exists(path):
		return -1
	with xbmcvfs.File(path) as f:
		return f.size()


def _piece(path, at, size):
	here = _local(path)
	if here:
		with open(here, 'rb') as f:
			f.seek(at)
			return f.read(size)
	with xbmcvfs.File(path) as f:
		f.seek(at, 0)
		return bytes(f.readBytes(size))


def _folder(path, root):
	"""Make a folder inside root, and those between, one by one: Kodi's own call for several knows only some kinds of networks."""
	line, at = _line(root), root
	for name in path[len(root):].split(line)[:-1]:
		at += name + line
		if not _exists(at):
			here = _local(at)
			os.mkdir(here) if here else xbmcvfs.mkdir(at)
			if not _exists(at):
				raise OSError(t("the folder can't be made"))


def _drop(folder):
	"""Remove a folder if there is nothing in it."""
	try:
		if not _names(folder):
			at = _local(folder)
			os.rmdir(at) if at else xbmcvfs.rmdir(folder)
	except Exception:  # out of reach
		pass


def _write(path, text):
	at = _local(path)
	if at:
		save(at, text)
		return
	with xbmcvfs.File(path, 'w') as f:
		if not f.write(text):
			raise OSError(t("the folder can't be written to"))


def _delete(path):
	if _exists(path):
		at = _local(path)
		os.remove(at) if at else xbmcvfs.delete(path)


def _alike(a, b, size):
	"""Whether two files are the same at their beginning, middle and end. Their sizes are compared before."""
	return all(_piece(a, at, min(CHUNK, size - at)) == _piece(b, at, min(CHUNK, size - at)) for at in {0, size // 2, max(0, size - CHUNK)})


def _copy(source, to, hold, said=lambda done: None):
	"""Copy a file of this device; it has its name only once it is all there. hold(): waits, or ends it."""
	part, size, here = to + PART, os.path.getsize(source), _local(to)
	if here and shutil.disk_usage(os.path.dirname(here)).free < size + SPARE:
		raise OSError(t('not enough space'))
	_delete(part)
	try:
		with open(source, 'rb') as f:
			out, done = open(here + PART, 'wb') if here else xbmcvfs.File(part, 'w'), 0
			try:
				while True:
					hold()
					some = f.read(CHUNK)
					if not some:
						break
					if not out.write(some if here else bytearray(some)):
						raise OSError(t("the folder can't be written to"))
					done += len(some)
					said(done)
				if here:
					out.flush()
					os.fsync(out.fileno())
			finally:
				out.close()
		if _size(part) != size or not _alike(source, part, size):
			raise OSError(t('the copy is not whole'))
		if _size(to) >= 0:
			raise OSError(t('there is a file with that name'))
		if here:
			os.rename(here + PART, here)
		elif not xbmcvfs.rename(part, to) or _size(to) != size:
			raise OSError(t("the folder can't be written to"))
	except BaseException:
		_delete(part)
		raise


def _place(source, to, hold, said=lambda done: None):
	"""Move a file, or copy it where it can't be moved; a copy's original stays. Not over another one."""
	here = _local(to)
	if here and not os.path.exists(here):
		try:
			return os.rename(source, here)
		except OSError as e:  # another disk, most of the time
			if e.errno != errno.EXDEV:
				log('not renamed, copied: %s' % e)
	_copy(source, to, hold, said)


# --- Where one goes -----------------------------------------------------------------------------------------------------

def _free_name(folder, stem):
	"""The name, or the same with a number when the folder has a video of that name already."""
	files = _names(folder)
	taken = {unquote(os.path.splitext(name)[0]).lower() if folder.lower().startswith(WEB) else os.path.splitext(name)[0].lower() for name in files if name.lower().endswith(identify.VIDEO)}
	name, n = stem, 2
	while name.lower() in taken:
		name, n = '%s - %d' % (stem, n), n + 1
	return name


def _where(job, one):
	"""(the path a download gets, the folder of its show or '')."""
	root, some = Root(one['root'], one['finder'], one['deep']), roots('movie' if job['media'] == 'movie' else 'tv')
	inside = _inside(job, some)
	line = _line(root.path)
	if inside:
		show = inside[0].path + re.split(r'[\\/]', inside[1][len(inside[0].path):])[0] + _line(inside[0].path)
		return inside[1], show if job['media'] == 'episode' else ''
	if not any(other.path == root.path for other in some):
		raise OSError(t("the folder isn't in Kodi's library any more"))
	parts = job['dest'].replace('\\', '/').split('/')  # Movies/Title (Year)/file, TV/Show (Year)/Season 01/file (downloads.destination)
	stem, kind = os.path.splitext(parts[-1])
	if job['media'] == 'movie':
		folder, show = root.path + (_spelled(stem, root.path) + line if root.deep else ''), ''
	else:
		theirs = _show(job['tmdb_id'], [other for other in some if other.path == root.path])
		show = theirs[1] if theirs else root.path + _spelled(parts[1], root.path) + line
		folder = (theirs[2] if theirs else {}).get(int(job['season'])) or show + _spelled('Season %02d' % int(job['season']), root.path) + line
	return folder + _spelled(_free_name(folder, stem), root.path) + kind, show


# --- What Kodi reads about it -------------------------------------------------------------------------------------------

def _nfo(kind, job, details, finder):
	"""The text of a .nfo: TMDb's address of the title, by which Kodi's finders look it up; for the one that looks nothing up, what Lumen knows."""
	page = 'https://www.themoviedb.org/%s/%s\n' % ('movie' if kind == 'movie' else 'tv', job['tmdb_id'])
	if finder != LOCAL:
		return page if kind != 'episodedetails' else ''
	tag = lambda name, value, more='': '\t<%s%s>%s</%s>\n' % (name, more, escape(str(value)), name) if value else ''
	if kind == 'episodedetails':
		number = int(job['episode'])
		name = downloads._episodes(job['tmdb_id'], job['season']).get(number, ('', ''))[0] or t('Episode %d') % number
		inside = tag('title', name) + '\t<season>%d</season>\n\t<episode>%d</episode>\n' % (int(job['season']), number)
	else:
		inside = tag('title', details.get('title') or job['title']) + tag('year', _year(job)) + tag('plot', details.get('plot')) + \
			tag('uniqueid', job['tmdb_id'], ' type="tmdb" default="true"') + ''.join(tag('genre', genre) for genre in details.get('genres') or ()) + \
			tag('thumb', details.get('poster'), ' aspect="poster"')
		if details.get('fanart'):
			inside += '\t<fanart><thumb>%s</thumb></fanart>\n' % escape(details['fanart'])
	return '<?xml version="1.0" encoding="UTF-8"?>\n<%s>\n%s</%s>\n' % (kind, inside, kind)


def _year(job):
	"""Of a movie, or of an episode's show, as its folder has it."""
	parts = job['dest'].replace('\\', '/').split('/')
	found = re.search(r'\((\d{4})\)$', parts[1] if len(parts) > 2 else '')
	return int(found.group(1)) if found else 0


def _describe(job, to, show, finder):
	of = 'movie' if job['media'] == 'movie' else 'tv'
	details = downloads._titles([(of, job['tmdb_id'])])[of, job['tmdb_id']]
	notes = [(os.path.splitext(to)[0] + '.nfo', 'movie' if of == 'movie' else 'episodedetails')]
	if show and not library._read('SELECT 1 FROM show WHERE tmdb = ? AND id > 0', (str(job['tmdb_id']),)):
		notes.insert(0, (show + 'tvshow.nfo', 'tvshow'))
	for path, kind in notes:
		text = _nfo(kind, job, details, finder)
		if text and not _exists(path):
			_write(path, text)


# --- Moving -------------------------------------------------------------------------------------------------------------

def _move(path, one, job, pause):
	"""Everything about one download. True: it is in the library; False: the downloader hasn't forgotten it yet."""
	source, asked = downloads.local_path(job), [-1.0]

	def hold(now=False):
		if not now and time.monotonic() - asked[0] < 0.5:  # asked for every bit of a copy, and Kodi answers between two pictures
			return
		while True:
			asked[0] = time.monotonic()
			if not one.get('placed') and not os.path.exists(path):
				raise Cancelled()
			if pause(0.01):  # 0 would be for ever
				raise Stopped()
			if not xbmc.getCondVisibility('Player.HasVideo'):
				return
			pause(1)

	bar, drawn = [], [0.0]
	size = os.path.getsize(source) if os.path.exists(source) else 0

	def said(done):
		if time.monotonic() - drawn[0] < 1:
			return
		drawn[0] = time.monotonic()
		if not bar:
			bar.append(xbmcgui.DialogProgressBG())
			bar[0].create(t('Converting to local library'), downloads.short_name(job))
		bar[0].update(min(100, 100 * done // max(1, size)))

	hold(now=True)
	if not one.get('placed'):
		if not one.get('to') or not os.path.exists(source) and _size(one['to']) < 0 or os.path.exists(source) and _size(one['to']) not in (-1, size):
			if not os.path.exists(source):
				raise OSError(t('its file is gone'))
			one['to'], one['show'] = _where(job, one)
			save(path, one)
		to = one['to']
		if identify._key(_local(to)) != identify._key(source) and _size(to) < 0:
			folder = to.rpartition(_line(one['root']))[0] + _line(one['root'])
			try:
				_folder(folder, one['root'])
				_place(source, to, hold, said)
			except BaseException:
				for made in (folder, one['show']):
					if made and made != one['root']:
						_drop(made)
				raise
			finally:
				if bar:
					bar[0].close()
		one.update(placed=True, job=job)
		save(path, one)
		log('%s: %s' % (job['id'], _label(to)))
	to, here = one['to'], identify._key(_local(one['to'])) == identify._key(source)
	base, new = os.path.splitext(source)[0], os.path.splitext(to)[0]
	for file in () if here else _beside(source):
		try:
			if _size(new + _spelled(file[len(base):], new)) < 0:
				_place(file, new + _spelled(file[len(base):], new), hold)
		except (OSError, shutil.Error) as e:  # the video is there: that is what counts
			log('subtitles left behind: %s' % e, xbmc.LOGWARNING)
	try:
		_describe(job, to, one['show'], one['finder'])
	except Exception as e:
		log('no .nfo: %s' % e, xbmc.LOGWARNING)
	for folder in {to.rpartition(_line(one['root']))[0] + _line(one['root']), one['show'], one['root']} - {''}:
		try:
			_tell(folder)
		except OSError as e:
			log('%s: %s' % (_label(folder), e), xbmc.LOGWARNING)
	if to not in dict(identify.own()):
		about = {'media': job['media'], 'tmdb': str(job['tmdb_id']), 'title': job['title'], 'year': _year(job)}
		if job['media'] == 'episode':
			about.update(season=int(job['season']), episode=int(job['episode']))
		identify._say({to: about})
		library.adopt()
	hold(now=True)
	downloads.send('cancel', id=job['id'])  # of a finished one: forget it, its files stay (downloader.handle_inbox)
	until = time.monotonic() + RELEASE
	while job['id'] in downloads.index():
		if time.monotonic() > until or pause(0.5):
			return False
	_clear(job, to)
	return True


def _beside(source):
	"""A download's subtitles."""
	return [file for file in glob.glob(glob.escape(os.path.splitext(source)[0]) + '.*') if file.lower().endswith(SUBTITLES)]


def _clear(job, to):
	"""Take what was copied out of the downloads, and the folders that are empty then. Only what is in the library now."""
	source, root = downloads.local_path(job), downloads.local_path(dict(job, dest=''))
	if identify._key(_local(to)) == identify._key(source):  # it was in the library's folder all along
		return
	base, new = os.path.splitext(source)[0], os.path.splitext(to)[0]
	folder, name = os.path.split(base)
	there = [(source, to)] + [(file, new + _spelled(file[len(base):], new)) for file in _beside(source)]
	gone = [old for old, now in there if os.path.exists(old) and _size(now) == os.path.getsize(old)]
	gone += glob.glob(os.path.join(glob.escape(folder), '.%s.lumen-subs*.json' % glob.escape(name)))  # what Lumen noted about its subtitles (subs.py)
	for file in gone:
		try:
			os.remove(file)
		except OSError as e:
			log('not deleted from the downloads: %s' % e, xbmc.LOGWARNING)
	top = os.path.join(root, '')
	while folder.startswith(top) and folder != top.rstrip('/\\'):
		try:
			os.rmdir(folder)
		except OSError:
			break
		folder = os.path.dirname(folder)


# --- The service --------------------------------------------------------------------------------------------------------

def tick(pause):
	"""Begin when something waits, in a thread of its own. pause: Service.pause."""
	with _lock:
		if _busy['thread'] and _busy['thread'].is_alive():
			return
		some = _queue()
		jobs = downloads.index() if some else {}
		if all(_waits(one, jobs) for _, one in some) and not _load(CHOSEN).get('scan'):
			return
		_busy['thread'] = threading.Thread(target=run, args=(pause,), name='lumen-keep', daemon=True)
		_busy['thread'].start()


def run(pause):
	kept, said, shown = [], [], time.monotonic()
	try:
		while not pause(0.01) and downloads.enabled():
			jobs = downloads.index()
			path, one = next(((path, one) for path, one in _queue() if not _waits(one, jobs)), (None, None))
			if not path:
				break
			job = jobs.get(one['id'])
			if not job or job['status'] != 'done':  # deleted meanwhile; or it was forgotten and Kodi closed before this was
				if one.get('placed') and not job:
					_clear(one['job'], one['to'])
					_scan_later(one['root'])
				_forget(path)
				continue
			try:
				if not _move(path, one, job, pause):
					break
			except Cancelled:
				log('%s: stopped' % job['id'])
				continue
			except Exception as e:
				if isinstance(e, Stopped):
					return
				log('%s not moved: %s' % (job['id'], e), xbmc.LOGWARNING)
				if one.get('placed'):  # it is in the library: the rest at the next round
					break
				_forget(path)
				xbmcgui.Dialog().notification(t("Couldn't convert %s") % downloads.short_name(job), getattr(e, 'strerror', None) or str(e), xbmcgui.NOTIFICATION_WARNING, 6000)
				continue
			if not (one.get('asked') and config.skin_bool(downloads.NOTIFY_OFF)):  # it is the notification of a finished download then
				said.append(job)
			kept.append(job)
			_scan_later(one['root'])
			_forget(path)
			if time.monotonic() - shown > 10:  # one that took a while: the cards say so without waiting for the others
				library.spread()
				shown = time.monotonic()
		if kept:
			library.spread()
			downloads.publish_page(force=True)
		if said:
			text = t('Now in your local library: %s') % downloads.short_name(said[0]) if len(said) == 1 else t('%d more in your local library') % len(said)
			xbmcgui.Dialog().notification('Lumen', text, xbmcgui.NOTIFICATION_INFO, 4000, False)
		_scan(pause)
	except Exception:
		import traceback
		log(traceback.format_exc(), xbmc.LOGERROR)


def _scan_later(root):
	_remember(scan=sorted({*(_load(CHOSEN).get('scan') or ()), root}))


def _scan(pause):
	"""Have Kodi go through the folders that got something, one at a time: asked for a second one, it would stop the first."""
	while True:
		some = _load(CHOSEN).get('scan') or []
		if not some:
			return
		while xbmc.getCondVisibility('Library.IsScanningVideo | Player.HasVideo'):
			if pause(1):
				return
		library._rpc('VideoLibrary.Scan', directory=some[0], showdialogs=False)
		_remember(scan=[root for root in _load(CHOSEN).get('scan') or [] if root != some[0]])
		if pause(2):  # until it says that it does
			return
