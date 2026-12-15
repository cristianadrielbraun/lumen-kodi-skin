#!/usr/bin/env python3
"""Lumen's downloader: the queue and the files. Standard library only, and it runs two ways:
- On the CoreELEC box, as a system service outside Kodi (tools/box/lumen-downloader.service, installed as
  /storage/.lumen/lumen-downloader.py by tools/box/install-downloader.sh): downloads go on while Kodi restarts.
- On any other Kodi, inside Lumen's service (servicemain), as a thread: run(stop, ...). Downloads go on while Kodi
  is open; a partial file resumes when it opens again.

Protocol (single writer per file):
- Kodi (plugin.video.lumen) drops requests into INBOX as <anything>.json and never touches the rest:
    {"cmd": "add", "job": {...}}   job: id, url, headers, size, dest (path relative to the root), title, media,
                                   tmdb_id, season, episode, poster
    {"cmd": "cancel", "id": ...}   stop and forget a queued / running / failed job (removes its partial file)
    {"cmd": "delete", "id": ...}   remove a finished download from disk
    {"cmd": "retry", "id": ...}    re-queue a failed job
    {"cmd": "add_many", "jobs": [...]}               several adds at once (a season)
    {"cmd": "relink", "id", "url", "headers"}        a fresh link for a job in status relink
    {"cmd": "relink_failed", "id"}                   no link could be had: the job fails
    {"cmd": "pause_all"} / {"cmd": "resume_all"}     hold every download (kept across restarts) / carry on
    {"cmd": "front", "id": ...}                      download this one next (moves it ahead of the queue)
  A job without url (season episodes) or whose link expired goes to status "relink" and keeps its queue slot;
  the Lumen service in Kodi asks POV for a new link (job["relink"] = {debrid, link}) and sends it back.
- This service owns JOBS (its state) and publishes STATUS for Kodi to read (atomic replace):
    {"updated": epoch, "free": bytes, "root": folder, "jobs": [{id, title, media, tmdb_id, season, episode, root,
     dest, size, done, status: queued|downloading|done|failed, error, speed}], "paused": bool}
- Lumen settings > Downloads, copied by Lumen into CONFIG (read every tick, so changes apply at once):
    {"root": folder, "root_tv": folder for episodes, "concurrent": 1-3, "limit": bytes/s for all downloads (0: none),
     "pause_playing": bool (default true), "hours": "01-07" (only download from 01:00 to 07:00)}
  A job keeps the folder it was added in (job root): changing it moves nothing.

Downloads go to <root>/<dest>.part with HTTP Range resume, then are renamed. While Kodi plays (Lumen heartbeat,
or the player itself inside Kodi), downloads pause and resume afterwards. Network errors retry with backoff;
a 403/404/410 means the (Real-Debrid) link expired: the job fails and has to be re-added from POV.
"""
import glob
import json
import os
import shutil
import threading
import time
import urllib.error
import urllib.request

# The CoreELEC box's paths; configure() sets another device's
ROOT = '/storage/downloads'  # the default download folder (and every job's from before job roots existed)
STATE = '/storage/.lumen/dl'
LOG = '/storage/.lumen/logs/downloads.log'
HEARTBEAT = '/storage/.lumen/heartbeat.json'  # written by the Lumen service: is Kodi playing?
PLAYING = None  # inside Kodi: a function saying whether Kodi plays (no heartbeat needed)
STOP = None  # inside Kodi: a threading.Event, set when the Lumen service stops


def configure(state, root, log_path, playing=None, stop=None):
	global STATE, ROOT, LOG, HEARTBEAT, PLAYING, STOP
	STATE, ROOT, LOG, HEARTBEAT, PLAYING, STOP = state, root, log_path, None, playing, stop
	_paths()


def _paths():
	global INBOX, JOBS, STATUS, PAUSED, CONFIG
	INBOX = os.path.join(STATE, 'inbox')
	JOBS = os.path.join(STATE, 'jobs.json')
	STATUS = os.path.join(STATE, 'status.json')
	PAUSED = os.path.join(STATE, 'paused')  # exists while the user paused all downloads
	CONFIG = os.path.join(STATE, 'config.json')  # written by Lumen: {"root": the download folder}


_paths()


cfg = {}  # CONFIG, reread every tick (read_config)


def read_config():
	try:
		with open(CONFIG) as f:
			data = json.load(f)
	except (OSError, ValueError):
		data = {}
	cfg.clear()
	cfg.update(data if isinstance(data, dict) else {})


def current_root(media=None):
	"""The download folder new jobs go to: Lumen's setting (episodes: the TV folder when set), or the default."""
	if media == 'episode' and cfg.get('root_tv'):
		return cfg['root_tv']
	return cfg.get('root') or ROOT


def concurrent():
	try:
		return max(1, min(MAX_CONCURRENT, int(cfg.get('concurrent') or 1)))
	except (TypeError, ValueError):
		return 1


def hours():
	"""(from, to) hours of the download window, or None (any time)."""
	try:
		a, b = (int(x) for x in str(cfg.get('hours') or '').split('-'))
		return (a % 24, b % 24) if a != b else None
	except ValueError:
		return None


def in_hours(now=None):
	window = hours()
	if not window:
		return True
	h = time.localtime(now).tm_hour
	a, b = window
	return a <= h < b if a < b else (h >= a or h < b)


_rate = {'next': 0.0}
_rate_lock = threading.Lock()


def throttle(n, job):
	"""Speed limit (cfg limit, bytes/s, shared by every download): wait until n more bytes fit, allowing a 1 s burst."""
	try:
		limit = int(cfg.get('limit') or 0)
	except (TypeError, ValueError):
		limit = 0
	if limit <= 0:
		return
	with _rate_lock:
		now = time.time()
		_rate['next'] = max(_rate['next'], now - 1) + n / float(limit)
		wait = _rate['next'] - now - 1
	while wait > 0 and job['id'] not in cancelled and not stopping():
		time.sleep(min(wait, 0.5))
		wait -= 0.5


def read_size():
	"""Bytes per read: smaller under a low speed limit, so the speed stays even."""
	try:
		limit = int(cfg.get('limit') or 0)
	except (TypeError, ValueError):
		limit = 0
	return max(64 << 10, min(CHUNK, limit // 4)) if limit > 0 else CHUNK


def root_of(job):
	return job.get('root') or ROOT


def stopping():
	return STOP is not None and STOP.is_set()

TICK = 1  # also how often STATUS is rewritten (live progress on the info pages)
CHUNK = 1 << 20
TIMEOUT = 30
MAX_CONCURRENT = 3
RETRY_DELAYS = (10, 30, 60, 120, 300)
MAX_RELINKS = 5
UA = 'Mozilla/5.0 (Linux) Kodi Lumen downloader'

lock = threading.Lock()
jobs = []  # ordered; dicts as described above (+ private keys starting with _)
workers = {}  # id -> thread
cancelled = set()


def log(msg):
	os.makedirs(os.path.dirname(LOG), exist_ok=True)
	with open(LOG, 'a') as f:
		f.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg))


def write_json(path, data):
	tmp = path + '.tmp'
	with open(tmp, 'w') as f:
		json.dump(data, f)
	os.replace(tmp, path)


def save():
	with lock:
		snapshot = [dict(j) for j in jobs]  # workers update their job dicts without the lock: copy first
		write_json(JOBS, [{k: v for k, v in j.items() if not k.startswith('_')} for j in snapshot])
		root = current_root()
		try:
			free = shutil.disk_usage(root).free
		except OSError:  # the folder is gone (a drive unplugged)
			free = 0
		public = [{k: j.get(k) for k in ('id', 'title', 'media', 'tmdb_id', 'season', 'episode', 'root', 'dest', 'size',
		                                 'done', 'status', 'error', 'speed', 'added', 'finished', 'relink')} for j in snapshot]
		write_json(STATUS, {'updated': int(time.time()), 'free': free, 'root': root, 'jobs': public,
		                    'paused': user_paused(), 'hours': list(hours() or []), 'in_hours': in_hours()})


def find(job_id):
	return next((j for j in jobs if j['id'] == job_id), None)


def path_of(job):
	return os.path.join(root_of(job), job['dest'])


def remove_files(job):
	base = os.path.splitext(path_of(job))[0]
	folder, name = os.path.split(base)
	# the video, its partial download, the subtitles Lumen fetched for it and their marker
	extras = glob.glob(glob.escape(base) + '.*.srt') + glob.glob(glob.escape(base) + '.*.ass') + \
		[os.path.join(folder, '.%s.lumen-subs.json' % name)]
	for p in [path_of(job), path_of(job) + '.part'] + extras:
		try:
			os.remove(p)
		except OSError:
			pass
	folder = os.path.dirname(path_of(job))
	# remove now-empty folders up to the job's root (Season 01, then the show / movie folder)
	root = os.path.join(root_of(job), '')
	while folder.startswith(root) and os.path.isdir(folder):
		leftovers = [f for f in os.listdir(folder) if not f.startswith('.')]
		if any(not f.endswith('.srt') for f in leftovers):
			break
		shutil.rmtree(folder, ignore_errors=True)
		folder = os.path.dirname(folder)


def add_job(new):
	"""Under the lock."""
	job = dict(new, status='queued', done=0, error='', speed=0, added=int(time.time()), relinks=0)
	job.setdefault('root', current_root(job.get('media')))
	old = find(job['id'])
	if old and old['status'] in ('queued', 'downloading', 'relink'):
		return
	if old:
		jobs.remove(old)
	jobs.append(job)
	log('added %s -> %s (%d MB)' % (job['id'], job['dest'], (job.get('size') or 0) >> 20))


def handle_inbox():
	for path in sorted(glob.glob(os.path.join(INBOX, '*.json'))):
		try:
			with open(path) as f:
				req = json.load(f)
		except (OSError, ValueError):
			req = None
		try:
			os.remove(path)
		except OSError:
			pass
		if not req:
			continue
		cmd = req.get('cmd')
		with lock:
			if cmd in ('add', 'add_many'):
				for new in req.get('jobs') or [req.get('job')]:
					add_job(new)
			elif cmd == 'relink':
				job = find(req.get('id'))
				if job and job['status'] == 'relink' and req.get('url'):
					job.update(url=req['url'], headers=req.get('headers') or {}, status='downloading', error='')
					log('new link for %s' % job['id'])
			elif cmd == 'relink_failed':
				job = find(req.get('id'))
				if job and job['status'] == 'relink':
					job.update(status='failed', error='No new link from the debrid service: download it again', speed=0)
					log('failed %s: no new link' % job['id'])
			elif cmd in ('cancel', 'delete'):
				job = find(req.get('id'))
				if not job:
					continue
				cancelled.add(job['id'])
				jobs.remove(job)
				if cmd == 'delete' or job['status'] != 'done':
					remove_files(job)
				log('%s %s' % (cmd, job['id']))
			elif cmd == 'pause_all':
				open(PAUSED, 'w').close()
				log('paused all')
			elif cmd == 'resume_all':
				if os.path.exists(PAUSED):
					os.remove(PAUSED)
				log('resumed all')
			elif cmd == 'front':
				job = find(req.get('id'))
				if job and job['status'] in ('queued', 'failed'):
					jobs.remove(job)
					jobs.insert(0, job)
					if job['status'] == 'failed':
						job.update(status='queued', error='', _attempt=0)
					log('next: %s' % job['id'])
			elif cmd == 'retry':
				job = find(req.get('id'))
				if job and job['status'] == 'failed':
					job.update(status='queued', error='', _attempt=0)
					log('retry %s' % job['id'])
		save()


MAGIC = ((0, b'\x1a\x45\xdf\xa3', '.mkv'), (4, b'ftyp', '.mp4'), (0, b'RIFF', '.avi'), (0, b'\x47', '.ts'))


def real_extension(path):
	"""The container's actual extension from its first bytes (links often lack one; POV then guesses .mp4)."""
	try:
		with open(path, 'rb') as f:
			head = f.read(16)
	except OSError:
		return None
	for offset, magic, ext in MAGIC:
		if head[offset:offset + len(magic)] == magic:
			return ext
	return None


def fix_extension(job):
	"""Rename a finished file whose extension does not match its container; returns True if renamed."""
	dest = path_of(job)
	ext = real_extension(dest)
	base, current = os.path.splitext(dest)
	if not ext or ext == current.lower():
		return False
	os.replace(dest, base + ext)
	job['dest'] = os.path.splitext(job['dest'])[0] + ext
	log('renamed %s: %s -> %s' % (job['id'], current, ext))
	return True


class Paused(Exception):
	pass


class Stopped(Exception):
	"""Kodi closes (downloader inside Kodi): the partial file stays and resumes at the next start."""


def user_paused():
	return os.path.exists(PAUSED)


def playing():
	"""Kodi is playing something (fresh heartbeat says so): never compete with a stream for the Wi-Fi."""
	if cfg.get('pause_playing') is False:  # Lumen settings > Downloads > Pause while playing: off
		return False
	if PLAYING is not None:
		try:
			return bool(PLAYING())
		except Exception:
			return False
	try:
		with open(HEARTBEAT) as f:
			beat = json.load(f)
		return bool(beat.get('playing')) and time.time() - beat.get('service', 0) < 60
	except (OSError, ValueError):
		return False


def download(job):
	dest, part = path_of(job), path_of(job) + '.part'
	os.makedirs(os.path.dirname(dest), exist_ok=True)
	attempt = 0
	while job['id'] not in cancelled:
		have = os.path.getsize(part) if os.path.exists(part) else 0
		headers = dict(job.get('headers') or {}, **{'User-Agent': (job.get('headers') or {}).get('User-Agent', UA)})
		if have:
			headers['Range'] = 'bytes=%d-' % have
		try:
			resp = urllib.request.urlopen(urllib.request.Request(job['url'], headers=headers), timeout=TIMEOUT)
			if have and resp.status != 206:  # server ignored the range: start over
				have = 0
			length = int(resp.headers.get('Content-Length') or 0)
			if not job.get('size') and length:
				job['size'] = have + length
			mode = 'ab' if have else 'wb'
			started, base = time.time(), have
			with open(part, mode) as f:
				last = 0
				while job['id'] not in cancelled:
					if user_paused() or not in_hours():  # back in the queue; its partial file resumes later
						job.update(status='queued', speed=0, error='')
						log('held %s at %d MB%s' % (job['id'], have >> 20, '' if in_hours() else ' (outside the download hours)'))
						return
					if stopping():
						raise Stopped()
					if playing():
						raise Paused()
					chunk = resp.read(read_size())
					if not chunk:
						break
					f.write(chunk)
					have += len(chunk)
					throttle(len(chunk), job)
					job['done'] = have
					now = time.time()
					if now - last > 1:
						job['speed'] = int((have - base) / max(now - started, 0.001))
						last = now
			if job['id'] in cancelled:
				return
			if job.get('size') and have < job['size']:
				raise OSError('connection ended early at %d of %d' % (have, job['size']))
			os.replace(part, dest)
			fix_extension(job)
			job.update(status='done', done=have, size=have, speed=0, finished=int(time.time()))
			log('done %s (%d MB)' % (job['id'], have >> 20))
			return
		except Paused:
			job.update(error='Paused while playing', speed=0)
			log('paused %s at %d MB' % (job['id'], have >> 20))
			while playing() and job['id'] not in cancelled and not stopping():
				time.sleep(1)
			if stopping():
				return
			job['error'] = ''
			continue
		except Stopped:
			job.update(speed=0)
			log('stopped %s at %d MB (resumes at the next start)' % (job['id'], have >> 20))
			return
		except urllib.error.HTTPError as e:
			if e.code in (403, 404, 410):
				if job.get('relink') and job.get('relinks', 0) < MAX_RELINKS:
					job.update(status='relink', error='Link expired: getting a new one', speed=0, relinks=job.get('relinks', 0) + 1)
					log('expired %s: HTTP %d, asking for a new link' % (job['id'], e.code))
					return
				job.update(status='failed', error='Link expired (HTTP %d): download it again from POV' % e.code, speed=0)
				log('failed %s: HTTP %d' % (job['id'], e.code))
				return
			if e.code == 416 and job.get('size') and have >= job['size']:  # already complete
				os.replace(part, dest)
				job.update(status='done', done=have, speed=0, finished=int(time.time()))
				return
			err = 'HTTP %d' % e.code
		except Exception as e:  # network trouble: retry with backoff
			err = str(e) or e.__class__.__name__
		try:
			full = shutil.disk_usage(root_of(job)).free < 1 << 30
		except OSError:
			full = False
		if full:
			job.update(status='failed', error='Disk full', speed=0)
			log('failed %s: disk full' % job['id'])
			return
		delay = RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)]
		attempt += 1
		job.update(error='%s; retrying in %d s' % (err, delay), speed=0)
		log('error %s: %s (retry %d in %d s)' % (job['id'], err, attempt, delay))
		for _ in range(delay):
			if job['id'] in cancelled or stopping():
				return
			time.sleep(1)
		job['error'] = ''


def run_job(job):
	try:
		download(job)
	except Exception as e:
		job.update(status='failed', error=str(e), speed=0)
		log('crashed %s: %s' % (job['id'], e))
	finally:
		with lock:
			workers.pop(job['id'], None)
			cancelled.discard(job['id'])


def start_workers():
	with lock:
		if user_paused() or not in_hours():
			for j in jobs:  # a link that arrived while paused: wait in the queue (it keeps its url)
				if j['status'] == 'downloading' and j['id'] not in workers:
					j['status'] = 'queued'
			return
		running = [j for j in jobs if j['status'] in ('downloading', 'relink')]  # relink keeps its slot
		for j in jobs:
			if len(running) >= concurrent():
				break
			if j['status'] == 'queued':
				if j.get('url'):
					j['status'] = 'downloading'
				elif j.get('relink'):
					j.update(status='relink', error='Getting a link')
				else:
					j.update(status='failed', error='No link')
					continue
				running.append(j)
		for j in running:
			if j['status'] == 'downloading' and j['id'] not in workers:
				t = threading.Thread(target=run_job, args=(j,), daemon=True)
				workers[j['id']] = t
				t.start()


def main():
	global jobs
	read_config()
	os.makedirs(INBOX, exist_ok=True)
	os.makedirs(os.path.dirname(LOG), exist_ok=True)
	try:
		os.makedirs(current_root(), exist_ok=True)
	except OSError as e:
		log('download folder %s: %s' % (current_root(), e))
	workers.clear()
	cancelled.clear()
	try:
		with open(JOBS) as f:
			jobs = json.load(f)
	except (OSError, ValueError):
		jobs = []
	for j in jobs:  # interrupted by a restart: resume
		if j['status'] == 'downloading':
			j['status'] = 'queued'
		elif j['status'] == 'done' and os.path.exists(path_of(j)):
			fix_extension(j)  # files finished before this check existed
	log('started, %d jobs, folder %s' % (len(jobs), current_root()))
	while not stopping():
		read_config()
		handle_inbox()
		start_workers()
		save()
		if STOP is not None:
			STOP.wait(TICK)
		else:
			time.sleep(TICK)
	for t in list(workers.values()):  # Kodi closes: let the downloads write their last chunk
		t.join(5)
	with lock:
		for j in jobs:
			if j['status'] == 'downloading':
				j['status'] = 'queued'
	save()
	log('stopped')


def run(stop, state, root, log_path, playing):
	"""Inside Kodi (Lumen's service, on a device without the box's service): until stop is set."""
	configure(state, root, log_path, playing, stop)
	main()


if __name__ == '__main__':
	main()
