"""One episode or movie for the automatic downloads (follow.py): POV searches for it out of sight, Lumen picks the source and queues the download.

It runs in a plugin call of its own (action=pov_fetch), as all of POV's code does (povhost.py), and says how it went in follow.DONE:
  added    it is in the download queue
  none     there is no source yet
  limits   there are some, but none within Quality and Largest file (Lumen settings > Downloads > Automatic)
  failed   none of those tried gave a file
  space    there is no room for it (size: what it needs)
  later    the debrid service had no room for a check, or a source list was open
  nopov    POV isn't there, or has changed too much
  error    anything else

Of the sources within the limits the one is taken that the source list has first: the release that last had subtitles for this show, then the best
quality, what the debrid service has ready first. Each is looked inside before it is taken, at the pace of all checks (checkgate.py): one
without the original language, or one you look for (Sources > Show if files have audio in), only when there is no other.
"""
import json
import os
import threading
import time
from urllib.parse import urlparse

import xbmc
import xbmcgui

from lumen import config, downloads, povhost

QUALITY, SIZE = 'lumen_auto_quality', 'lumen_auto_size'  # skin settings: 4K, 1080p or 720p at most; GB an episode at most, 0: any
MOVIE_SIZE = 'lumen_auto_size_movie'  # the same for a movie
QUALITY_USUAL, SIZE_USUAL, MOVIE_SIZE_USUAL = '1080p', 4, 15
TRIES = 6
PATIENCE = 180  # seconds to wait for a check's turn
SMALLEST = {'episode': 30 << 20, 'movie': 200 << 20}  # bytes: less is none
POOR = ('SCR', 'CAM', 'TELE')
POOR_FOR = {'episode': 2 * 86400, 'movie': 120 * 86400}  # after an episode has aired or a movie came out, one in SD isn't taken: a better one will come


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] fetch: %s' % msg, level)


def fetch(params):
	"""action=pov_fetch&tmdb_id=&season=&episode=&aired=, or media=movie without the two in the middle."""
	from lumen import follow
	how, size, media = 'error', 0, params.get('media') or 'episode'
	title = {'mediatype': media, 'tmdb_id': params['tmdb_id']}
	if media == 'episode':
		title.update(season=int(params['season']), episode=int(params['episode']))
	try:
		how, size = _fetch(title, params.get('aired') or '')
	except Exception:
		from traceback import format_exc
		log(format_exc(), xbmc.LOGERROR)
	finally:
		xbmcgui.Window(10000).setProperty(follow.DONE, json.dumps({
			'id': downloads.job_id(media, title['tmdb_id'], title.get('season'), title.get('episode')), 'how': how, 'size': size, 'date': params.get('aired') or ''}))


def _fetch(title, aired):
	try:
		pov = povhost.load()
	except Exception as e:
		log('POV can\'t be used: %s' % e, xbmc.LOGWARNING)
		return 'nopov', 0
	results, meta = povhost.search(pov, **title)
	if not results:
		return 'none', 0
	from lumen import sourcelist
	out = ['error', 0]

	def work():
		out[:] = _choose(results, meta, aired, title['mediatype'])
	sourcelist._no_store_during_checks()
	worker = threading.Thread(target=work, name=sourcelist.CHECK_THREAD, daemon=True)  # by its name, what it looks at isn't kept in the debrid cloud
	worker.start()
	worker.join()
	return out


def limits(media='episode'):
	best = xbmc.getInfoLabel('Skin.String(%s)' % QUALITY)
	return best if best in ('4K', '1080p', '720p') else QUALITY_USUAL, config.skin_num(MOVIE_SIZE, MOVIE_SIZE_USUAL) if media == 'movie' else config.skin_num(SIZE, SIZE_USUAL)


def order(rows, best, biggest, want, fresh):
	"""(the rows to try, in this order; whether others are over the limits). fresh: it has only just aired."""
	from lumen import fallback, sourcelist
	rank = sourcelist.QUALITY_RANK
	ready = [r for r in rows if r['state'] in fallback.PLAYABLE and not r.get('dead') and r['quality'] not in POOR and not (fresh and r['bucket'] == 'SD')]
	good = [r for r in ready if rank.get(r['bucket'], 3) >= rank[best] and not (biggest and r['size_gb'] > biggest)]
	return sorted(good, key=lambda r: bool(want) and fallback.audio_rank(r, want, ()) == 3), len(good) < len(ready)


def _turn(row):
	"""The token for a check of this source, when it is its turn; None when it doesn't come."""
	from lumen import checkgate, sourcelist
	monitor, until, service = xbmc.Monitor(), time.time() + PATIENCE, checkgate.service(row['item'])
	while time.time() < until:
		token = None if sourcelist.list_is_open() else checkgate.acquire(service)  # someone chooses a source: theirs come first
		if token:
			return service, token
		if monitor.waitForAbort(1):
			break
	return None


def _heard(res, want):
	"""Whether a file has the original language, or one you look for; also when that can't be told."""
	from lumen import probe, sublang, tracks
	langs = set(res.get('alangs') or ())
	if not want or not langs or langs & set(tracks._codes(want)):
		return True
	return any(probe.audio_look(probe._audio_tracks(res) or [], language)['state'] == 'yes' for language in sublang.audio_langs())


def _queue(job):
	"""Into the download queue, and among what is to become part of your library, when that was chosen for the show, or the movie."""
	from lumen import follow, keep, wanted
	root = wanted.kept(job['tmdb_id']) if job['media'] == 'movie' else follow.kept(job['tmdb_id'])
	if root:
		keep.put([dict(job, id=downloads.job_id(job['media'], job['tmdb_id'], job.get('season'), job.get('episode')))], root, 'new')
	downloads.queue(job)


def _choose(results, meta, aired, media):
	from lumen import checkgate, sourcelist, space, sublang, tracks
	sublang.use(meta)
	best, biggest = limits(media)
	try:
		want = tracks.original_language(media, meta.get('tmdb_id'))
		fresh = time.time() - time.mktime(time.strptime(aired, '%Y-%m-%d')) < POOR_FOR[media]
	except (OSError, ValueError):
		want, fresh = '', False
	cache = sourcelist._load_cache()
	rows, over = order(sourcelist.ordered_rows(results, meta, cache), best, biggest, want, fresh)
	log('%d sources, %d of them %s at most and up to %s' % (len(results), len(rows), best, '%g GB' % biggest if biggest else 'any size'))
	if not rows:
		return ('limits' if over else 'none'), 0
	found, spare = {}, None
	try:
		for row in rows[:TRIES]:
			turn = _turn(row)
			if not turn:
				return 'later', 0
			try:
				res = sourcelist.check_row(row, meta)
			finally:
				checkgate.release(*turn)
			if res['state'] in ('error', 'uncached'):
				continue
			found[sourcelist.check_key(row, meta)] = res
			address, headers = povhost._split(row.get('link'))
			if not address.startswith(('http://', 'https://')):
				continue
			size, error = povhost._probe(address, headers)
			if error or size < SMALLEST[media]:
				log('%s: %s' % (row['item'].get('name'), error or '%d bytes' % size), xbmc.LOGWARNING)
				continue
			if biggest and size > biggest * 1.05 * downloads.GB:  # more than its listing said
				over = True
				continue
			picked = row, address, headers, size
			if _heard(res, want):
				spare = picked
				break
			spare = spare or picked
	finally:
		if found:
			sourcelist._save_cache(found)
	if not spare:
		return ('limits' if over else 'failed'), 0
	row, address, headers, size = spare
	if not space.make_room(size, media):
		log('no room for %s' % downloads.gb(size))
		return 'space', size
	ext = os.path.splitext(urlparse(address).path)[1].lower()
	job = dict(povhost._about(meta), url=address, headers=headers, size=size, ext=ext if povhost._video(ext) else '.mkv',
	           media=media, **({} if media == 'movie' else {'season': meta.get('season'), 'episode': meta.get('episode')}))
	_queue(job)
	sourcelist.store_to_cloud(row['item'])
	log('downloading %s (%s)' % (row['item'].get('name'), downloads.gb(size)))
	return 'added', size
