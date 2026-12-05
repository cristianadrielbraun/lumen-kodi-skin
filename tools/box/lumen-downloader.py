#!/usr/bin/env python3
"""Lumen download service: runs outside Kodi (lumen-downloader.service), so downloads survive Kodi restarts.

Protocol (single writer per file):
- Kodi (plugin.video.lumen) drops requests into INBOX as <anything>.json and never touches the rest:
    {"cmd": "add", "job": {...}}   job: id, url, headers, size, dest (path relative to ROOT), title, media,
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
    {"updated": epoch, "free": bytes, "jobs": [{id, title, media, tmdb_id, season, episode, dest, size, done,
     status: queued|downloading|done|failed, error, speed}], "paused": bool}

Downloads go to ROOT/<dest>.part with HTTP Range resume, then are renamed. While Kodi plays (Lumen heartbeat),
downloads pause and resume afterwards. Network errors retry with backoff;
a 403/404/410 means the (Real-Debrid) link expired: the job fails and has to be re-added from POV.

Install / update: tools/box/install-downloader.sh (from the repo).
"""
import glob
import json
import os
import shutil
import threading
import time
import urllib.error
import urllib.request

ROOT = '/storage/downloads'
STATE = '/storage/.lumen/dl'
INBOX = os.path.join(STATE, 'inbox')
JOBS = os.path.join(STATE, 'jobs.json')
STATUS = os.path.join(STATE, 'status.json')
LOG = '/storage/.lumen/logs/downloads.log'
HEARTBEAT = '/storage/.lumen/heartbeat.json'  # written by the Lumen service: is Kodi playing?
PAUSED = os.path.join(STATE, 'paused')  # exists while the user paused all downloads

TICK = 1  # also how often STATUS is rewritten (live progress on the info pages)
CHUNK = 1 << 20
TIMEOUT = 30
CONCURRENT = 1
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
		free = shutil.disk_usage(ROOT).free
		public = [{k: j.get(k) for k in ('id', 'title', 'media', 'tmdb_id', 'season', 'episode', 'dest', 'size',
		                                 'done', 'status', 'error', 'speed', 'added', 'finished', 'relink')} for j in snapshot]
		write_json(STATUS, {'updated': int(time.time()), 'free': free, 'root': ROOT, 'jobs': public,
		                    'paused': user_paused()})


def find(job_id):
	return next((j for j in jobs if j['id'] == job_id), None)


def path_of(job):
	return os.path.join(ROOT, job['dest'])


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
	# remove now-empty folders up to ROOT (Season 01, then the show / movie folder)
	while folder.startswith(ROOT + '/') and os.path.isdir(folder):
		leftovers = [f for f in os.listdir(folder) if not f.startswith('.')]
		if any(not f.endswith('.srt') for f in leftovers):
			break
		shutil.rmtree(folder, ignore_errors=True)
		folder = os.path.dirname(folder)


def add_job(new):
	"""Under the lock."""
	job = dict(new, status='queued', done=0, error='', speed=0, added=int(time.time()), relinks=0)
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


def user_paused():
	return os.path.exists(PAUSED)


def playing():
	"""Kodi is playing something (fresh heartbeat says so): never compete with a stream for the Wi-Fi."""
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
					if user_paused():  # back in the queue; its partial file resumes later
						job.update(status='queued', speed=0, error='')
						log('held %s at %d MB' % (job['id'], have >> 20))
						return
					if playing():
						raise Paused()
					chunk = resp.read(CHUNK)
					if not chunk:
						break
					f.write(chunk)
					have += len(chunk)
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
			while playing() and job['id'] not in cancelled:
				time.sleep(5)
			job['error'] = ''
			continue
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
		if shutil.disk_usage(ROOT).free < 1 << 30:
			job.update(status='failed', error='Disk full', speed=0)
			log('failed %s: disk full' % job['id'])
			return
		delay = RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)]
		attempt += 1
		job.update(error='%s; retrying in %d s' % (err, delay), speed=0)
		log('error %s: %s (retry %d in %d s)' % (job['id'], err, attempt, delay))
		for _ in range(delay):
			if job['id'] in cancelled:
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
		if user_paused():
			for j in jobs:  # a link that arrived while paused: wait in the queue (it keeps its url)
				if j['status'] == 'downloading' and j['id'] not in workers:
					j['status'] = 'queued'
			return
		running = [j for j in jobs if j['status'] in ('downloading', 'relink')]  # relink keeps its slot
		for j in jobs:
			if len(running) >= CONCURRENT:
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
	os.makedirs(INBOX, exist_ok=True)
	os.makedirs(ROOT, exist_ok=True)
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
	log('started, %d jobs' % len(jobs))
	while True:
		handle_inbox()
		start_workers()
		save()
		time.sleep(TICK)


if __name__ == '__main__':
	main()
