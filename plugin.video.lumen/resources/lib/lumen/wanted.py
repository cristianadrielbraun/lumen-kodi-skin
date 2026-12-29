"""Movies that Lumen finds and downloads by itself, one by one: what is missing of a collection (its page's button, browse.py).

You say which ones, and whether they are to become part of your local library (choose()). Each is then looked for as a show's episodes are
(follow.py asks first() what is next, and tells noted() how it went): out of sight, within the limits of Lumen settings > Downloads > Automatic
(fetch.py), and again later, less and less often, while there is no source. A movie is forgotten here once you have it, or when its download was
stopped or deleted. The list of Lumen settings > Downloads > Automatic has them too, with what each waits for (line(), menu()).
"""
import json
import os
import threading
import time

import xbmc
import xbmcgui

from lumen import downloads, paths
from lumen.lang import t
from lumen.store import save

FILE = os.path.join(paths.STATE, 'wanted.json')  # {tmdb: {title, year, date, keep, since, tried: {n, how, next, size}, got}}; keep: the library's folder it goes to
SETTLES = 5 * 60  # seconds for a download that was queued to be among the downloads
TOLD = ('none', 'limits', 'failed', 'space', 'nopov')
_lock = threading.Lock()


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] wanted: %s' % msg, level)


def load():
	try:
		with open(FILE, encoding='utf-8') as f:
			data = json.load(f)
		return data if isinstance(data, dict) else {}
	except (OSError, ValueError):
		return {}


def _change(change):
	"""change(what is kept) under the lock."""
	with _lock:
		data = load()
		change(data)
		os.makedirs(paths.STATE, exist_ok=True)
		save(FILE, data)
	xbmcgui.Window(10000).setProperty('lumen.set.rev', '%d' % (time.time() * 10))  # a collection's page that shows asks again: its cards and its button say how it is


def key(tmdb_id):
	return downloads.job_id('movie', tmdb_id)


def kept(tmdb_id):
	"""The folder of your library that it goes to, {path, finder, deep}; None: it stays a download."""
	return (load().get(str(tmdb_id)) or {}).get('keep')


def _over(tmdb_id, one, jobs, own):
	"""Whether there is nothing left to do for it: you have it, or its download was stopped or deleted."""
	state = (jobs.get(key(tmdb_id)) or {}).get('status')
	return state == 'done' or key(tmdb_id) in own or not state and one.get('got', 0) and time.time() - one['got'] > SETTLES


def _open(one, tmdb_id, jobs):
	return (jobs.get(key(tmdb_id)) or {}).get('status') not in downloads.ACTIVE and not (one.get('got') and key(tmdb_id) not in jobs)


def ids(jobs=None, own=None):
	"""The movies that are still to be found, by TMDb id."""
	from lumen import library
	jobs, own = downloads.index() if jobs is None else jobs, library.have() if own is None else own
	return [tmdb for tmdb, one in load().items() if not _over(tmdb, one, jobs, own) and _open(one, tmdb, jobs)]


def first(jobs, own):
	"""[(key, date, how it went so far)] of those to look for, in the order they were asked for. Those that are over are forgotten."""
	data = load()
	over = [tmdb for tmdb, one in data.items() if _over(tmdb, one, jobs, own)]
	if over:
		_change(lambda some: [some.pop(tmdb, None) for tmdb in over])
	return [(key(tmdb), one.get('date') or '', one.get('tried') or {}) for tmdb, one in data.items() if tmdb not in over and _open(one, tmdb, jobs)]


def noted(tmdb_id, how, now, waits, size=0):
	"""How a search for it went; waits: hours until the next ones."""
	said = {}

	def change(data):
		one = data.get(str(tmdb_id))
		if not one:  # taken out meanwhile
			return
		n = (one.get('tried') or {}).get('n', 0) + 1
		if how == 'added':
			one['got'] = int(now)
		wait = 0.25 if how in ('later', 'space') else waits[min(n, len(waits)) - 1]
		if how in TOLD and not one.get('told'):
			one['told'] = 1
			said.update(one)
		one['tried'] = {'n': n if how not in ('later', 'space') else n - 1, 'how': how, 'next': int(now + wait * 3600), 'size': size}
	_change(change)
	if said:  # once, as it was asked for by hand
		xbmcgui.Dialog().notification(said.get('title') or 'Lumen', t('%s: Lumen looks again later') % (_why(how)[:1].upper() + _why(how)[1:]), xbmcgui.NOTIFICATION_INFO, 5000, False)


def _why(how):
	return {'none': t('no source yet'), 'limits': t('all above your limits'), 'space': t('not enough space'), 'nopov': t('POV can\'t be used'),
	        'added': t('the download failed')}.get(how, t('no source worked'))


def line(tmdb_id, one, jobs):
	"""How it is doing: 'no source yet · next try 18:40'."""
	from lumen import follow
	now, job = time.time(), jobs.get(key(tmdb_id))
	if job and job['status'] in downloads.ACTIVE:
		return downloads.progress_label(job)
	if xbmcgui.Window(10000).getProperty(follow.NOW) == key(tmdb_id):
		return t('Looking for a source…')
	tried = one.get('tried')
	if not tried or tried['next'] <= now:
		return follow.hindered(xbmc.Player().isPlayingVideo()) or t('Is looked for soon')
	return '%s  ·  %s' % (_why(tried['how']), t('next try %s') % follow._clock(tried['next'], now))


def menu(tmdb_id):
	"""What can be done with one of them, in the list."""
	from lumen import follow
	from lumen.identify import _row, _short
	one = load().get(tmdb_id)
	if not one:
		return
	at = xbmcgui.Dialog().select(_short(one['title']), [
		_row(t('Look for it now'), line(tmdb_id, one, downloads.index()), 'lumen/tile/search.png'),
		_row(t('Stop looking for it'), t('What is downloaded stays'), 'lumen/tile/search_off.png')], useDetails=True)
	if at == 0:
		_change(lambda data: data[tmdb_id].pop('tried', None) if tmdb_id in data else None)
		xbmcgui.Dialog().notification(one['title'], follow.hindered(xbmc.Player().isPlayingVideo()) or t('Looking for it…'), xbmcgui.NOTIFICATION_INFO, 3000, False)
	elif at == 1:
		_change(lambda data: data.pop(tmdb_id, None))
		follow.publish()
		downloads.bump()


# --- What to look for ----------------------------------------------------------------------------------------------

def _limits():
	from lumen import fetch
	best, biggest = fetch.limits('movie')
	return t('%s at most, up to %s each') % (best, '%g GB' % biggest) if biggest else t('%s at most') % best


def choose(name, parts):
	"""Ask which of these movies are wanted, and how; name: the collection's. parts: [(TMDb id, date, title, poster)], by date. Whether any are."""
	from lumen import follow, keep, lang, povhost
	from lumen.identify import _row, _short
	dialog, heading = xbmcgui.Dialog(), _short(t('Download what\'s missing'))
	if not povhost.there():
		dialog.ok(heading, t('POV isn\'t installed'))
		return False
	if len(parts) > 1:
		picked = dialog.multiselect(_short(name), [_row(title, lang.date(date), poster or 'DefaultMovies.png') for _, date, title, poster in parts],
		                            preselect=list(range(len(parts))), useDetails=True)
		if not picked:
			return False
		parts = [parts[n] for n in picked]
	what = parts[0][2] if len(parts) == 1 else '%s  ·  %s' % (name, t('%d movies') % len(parts))
	text = '[CR]'.join((what, t('Lumen finds a source for each one by itself (%s). What has none yet is looked for again later.') % _limits(),
	                    t('Free: %s') % downloads.gb(downloads.free_space('movie'))))
	root = None
	while True:
		if not keep.has_folder('movie'):
			if not dialog.yesno(heading, text, nolabel=t('Cancel'), yeslabel=t('Download')):
				return False
			break
		answer = dialog.yesnocustom(heading, text, customlabel='', nolabel=t('Download'), yeslabel=t('Download and convert to local library'))
		if answer not in (0, 1):
			return False
		root = keep.always(parts[0][0], parts[0][2], what, 'movie', parts[0][1][:4]) if answer else None
		if root or not answer:
			break

	def change(data):
		for tmdb, date, title, _ in parts:
			data[str(tmdb)] = {'title': title, 'year': date[:4], 'date': date, 'keep': root, 'since': int(time.time())}
	_change(change)
	log('%s: %s%s' % (name, ', '.join(str(part[0]) for part in parts), ', converted to local library' if root else ''))
	follow.publish()
	dialog.notification(what if len(parts) == 1 else name, follow.hindered(xbmc.Player().isPlayingVideo()) or
	                    (t('Looking for it…') if len(parts) == 1 else t('Looking for %d movies…') % len(parts)), xbmcgui.NOTIFICATION_INFO, 3500, False)
	return True
