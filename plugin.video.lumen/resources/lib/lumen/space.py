"""Room for downloads: what to delete, and never without your word for it.

  review()     Free up space: every download, those you watched first and ticked already; what stays ticked goes, after one question
               (Lumen settings > Downloads > Space, the Library tab's downloads, and where a download finds no room: offer()).
  make_room()  for the automatic downloads (follow.py): only with Delete watched downloads set to When space is needed, only what you
               watched, the longest ago first, and only as much as the new one needs.

Only Lumen's downloads: the files of your own library are never touched, nor what is on its way there (keep.py).
"""
import os
import shutil
import time

import xbmc
import xbmcgui

from lumen import downloads, keep
from lumen.lang import t

NEEDED = 'space'  # downloads.AUTODELETE: when space is needed
GONE_WAIT = 10  # seconds for the downloader to delete what it was told to


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] space: %s' % msg, level)


def _size(jobs):
	return sum(int(j.get('size') or 0) for j in jobs)


def lacking(size, media='episode', jobs=None):
	"""Bytes that are missing for a download of this size, with what is queued and what must stay free (0: it fits)."""
	jobs = downloads.index() if jobs is None else jobs
	return max(0, downloads.keep_free() - (downloads.free_space(media) - downloads._queued_remainder(jobs) - size))


# --- by itself ----------------------------------------------------------------------------------------------------

def by_itself():
	return xbmc.getInfoLabel('Skin.String(%s)' % downloads.AUTODELETE) == NEEDED


def _playing():
	player = xbmc.Player()
	try:
		return player.getPlayingFile() if player.isPlaying() else ''
	except RuntimeError:
		return ''


def spare(jobs=None):
	"""The downloads that may go when space is needed: watched ones, the longest ago first; none unless that is set."""
	if not by_itself():
		return []
	kept = keep.waiting()
	done = [j for j in (downloads.index() if jobs is None else jobs).values() if j['status'] == 'done' and j['id'] not in kept]
	seen, playing = downloads.watched(done), _playing()
	return sorted((j for j in done if seen.get(j['id']) and downloads.local_path(j) != playing), key=lambda j: seen[j['id']])


def make_room(size, media='episode'):
	"""Whether a download of this size fits, after deleting for it what may go; nothing goes when that wouldn't do."""
	need = lacking(size, media)
	if not need:
		return True
	some = []
	for job in spare():
		some.append(job)
		if _size(some) >= need:
			break
	if _size(some) < need:
		return False
	log('%s missing: %s deleted, watched' % (downloads.gb(need), ', '.join(j['id'] for j in some)))
	return delete(some) and not lacking(size, media)


# --- deleting -----------------------------------------------------------------------------------------------------

def delete(jobs):
	"""Has the downloader delete these, and waits until they are gone."""
	before = _free(jobs)
	for job in jobs:
		downloads.send('delete' if job['status'] == 'done' else 'cancel', id=job['id'])
	ids, monitor, until = {j['id'] for j in jobs}, xbmc.Monitor(), time.time() + GONE_WAIT
	while time.time() < until:
		if not ids & set(downloads.index()):
			_settle(before, jobs)
			return True
		if monitor.waitForAbort(0.3):
			break
	return False


def _free(jobs):
	out = {}
	for root in {j.get('root') for j in jobs} - {None, ''}:
		try:
			out[root] = shutil.disk_usage(root).free
		except OSError:
			pass
	return out


def _settle(before, jobs):
	"""Some disks (btrfs) count what was deleted as free only half a minute later, once they have written it down: have them do it now."""
	now = _free(jobs)
	if any(root in now and now[root] - free < _size(j for j in jobs if j.get('root') == root) * 0.9 for root, free in before.items()):
		getattr(os, 'sync', int)()


# --- the list -----------------------------------------------------------------------------------------------------

def _ago(when):
	days = int((time.time() - when) // 86400)
	if days < 1:
		return t('watched today')
	if days < 14:
		return t('watched yesterday') if days == 1 else t('watched %d days ago') % days
	return t('watched %d weeks ago') % (days // 7) if days < 60 else t('watched %d months ago') % (days // 30)


def _also(job):
	"""Whether your own library has another file of the same title, which is there now."""
	import xbmcvfs
	from lumen import files, identify
	mine = identify._key(downloads.local_path(job))
	return any(not v.job and identify._key(v.path) != mine and xbmcvfs.exists(v.path)
	           for v in files.versions(job['media'], job['tmdb_id'], job.get('season'), job.get('episode')))


def _groups(jobs):
	"""[(jobs, title, about them, whether they are watched)]: a season's episodes together, by what they are to you; in the order they would be missed least."""
	from lumen import library
	kept = keep.waiting()
	done = [j for j in jobs if j['status'] == 'done' and j['id'] not in kept]
	seen, own = downloads.watched(done), library.have()
	kinds = {}
	for j in done:
		kind = 0 if j['id'] in seen else 1 if j['id'] in own and _also(j) else 3
		kinds.setdefault((kind, downloads.group_key(j) if j['media'] == 'episode' else j['id']), []).append(j)
	failed = [j for j in jobs if j['status'] == 'failed' and int(j.get('done') or 0)]
	out = []
	for (kind, _), some in kinds.items():
		last, n = max(seen.get(j['id']) or 0 for j in some), len(some)
		first = some[0]
		if first['media'] == 'episode':
			title = t('%s  ·  Season %d') % (first['title'], int(first['season']))
			count = t('1 episode') if n == 1 else t('%d episodes') % n
			if n == 1:
				title = downloads.short_name(first)
		else:
			title, count = first['title'], ''
		said = (_ago(last) if last else t('watched')) if kind == 0 else t('also in your library') if kind == 1 else t('not watched yet')
		about = '  ·  '.join(p for p in (downloads.gb(_size(some)), said, count if n > 1 else '') if p)
		out.append(((kind, last if kind == 0 else 0, -_size(some)), some, title, about, kind == 0))
	if failed:
		left = sum(int(j.get('done') or 0) for j in failed)
		out.append(((2, 0, 0), failed, t('Downloads that failed'), '  ·  '.join((downloads.gb(left), t('1 unfinished file') if len(failed) == 1 else t('%d unfinished files') % len(failed))), False))
	return [group[1:] for group in sorted(out, key=lambda group: group[0])]


def review(params=None, need=0):
	"""action=space: which downloads go. need: only as many of the watched ones are ticked as give this much. Bytes freed."""
	from lumen.identify import _Busy, _row
	dialog = xbmcgui.Dialog()
	with _Busy():
		groups = _groups(downloads.index().values())
	if not groups:
		dialog.ok(t('Free up space'), t('There are no downloads on this device: Lumen deletes only what it downloaded.'))
		return 0
	free, ticked, sum_ = downloads.free_space(), [], 0
	for n, (some, _, _, seen) in enumerate(groups):
		if seen and (not need or sum_ < need):
			ticked.append(n)
			sum_ += _size(some)
	heading = t('Free up space  ·  %s more needed') % downloads.gb(need) if need else t('Free up space  ·  %s free') % downloads.gb(free)
	picked = dialog.multiselect(heading, [_row(title, about, 'DefaultTVShows.png' if some[0]['media'] == 'episode' else 'DefaultMovies.png')
	                                      for some, title, about, _ in groups], preselect=ticked, useDetails=True)
	if not picked:
		return 0
	jobs = [j for n in picked for j in groups[n][0]]
	size = sum(int(j.get('size' if j['status'] == 'done' else 'done') or 0) for j in jobs)
	ask = t('Delete this download (%s)?') % downloads.gb(size) if len(jobs) == 1 else t('Delete these %d downloads (%s)?') % (len(jobs), downloads.gb(size))
	new = sum(not groups[n][3] and groups[n][0][0]['status'] == 'done' for n in picked)
	if new:
		ask += '[CR]' + t('Some of them you haven\'t watched.')
	if not dialog.yesno(t('Free up space'), ask + '[CR]' + t('Free: %s  →  %s after') % (downloads.gb(free), downloads.gb(free + size)), nolabel=t('Keep'), yeslabel=t('Delete')):
		return 0
	with _Busy():
		delete(jobs)
	log('%d downloads deleted, %s' % (len(jobs), downloads.gb(size)))
	dialog.notification('Lumen', t('%s freed') % downloads.gb(size), xbmcgui.NOTIFICATION_INFO, 3000, False)
	downloads.bump()
	downloads.publish_page(force=True)
	return size


def offer(title, text, need):
	"""There is no room for a download: say so, and free some up when there is something to delete. Whether to look again."""
	dialog = xbmcgui.Dialog()
	if not any(j['status'] in ('done', 'failed') for j in downloads.index().values()):
		dialog.ok(title, text)
		return False
	return dialog.yesno(title, text, nolabel=t('Cancel'), yeslabel=t('Free up space')) and review(need=need) > 0
