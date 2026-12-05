"""Downloads: Kodi side of the box's lumen-downloader service (tools/box/lumen-downloader.py).

The service owns the queue and the files; Kodi only drops requests in its inbox and reads its status file.
How a download starts:
  1. Lumen's Download button sets Window(Home).Property(lumen.dl.mode) and opens POV's source list (patched,
     see povpatch.py): picking a source downloads instead of playing. POV's own "Download" option works too.
  2. POV resolves the link, then (patched Downloader) writes the job to PENDING and calls action=dl_add.
  3. dl_add shows size and free space, asks, and hands the job to the service.
"""
import json
import os
import re
import shutil
import time

import xbmc
import xbmcgui

STATE = '/storage/.lumen/dl'
INBOX = os.path.join(STATE, 'inbox')
STATUS = os.path.join(STATE, 'status.json')
PENDING = os.path.join(STATE, 'pending')
ROOT = '/storage/downloads'
KEEP_FREE = 10 << 30  # refuse downloads that would leave less than this
GB = float(1 << 30)


def gb(n):
	return '%.1f GB' % (n / GB) if n >= GB / 10 else '%d MB' % (n >> 20)


def free_space():
	try:
		return shutil.disk_usage(ROOT).free
	except OSError:
		return shutil.disk_usage('/storage').free


def status():
	try:
		with open(STATUS) as f:
			return json.load(f)
	except (OSError, ValueError):
		return {'jobs': []}


def job_id(media, tmdb_id, season=None, episode=None):
	if media == 'movie':
		return 'movie:%s' % tmdb_id
	return 'episode:%s:%s:%s' % (tmdb_id, int(season), int(episode))


def index():
	"""{job id: job} for every job the service knows (done, queued, downloading, failed)."""
	return {j['id']: j for j in status().get('jobs', [])}


def state_of(jobs, media, tmdb_id, season=None, episode=None):
	"""('done' | 'downloading' | 'queued' | 'failed' | '', job)"""
	job = jobs.get(job_id(media, tmdb_id, season, episode))
	return (job['status'], job) if job else ('', None)


def local_path(job):
	return os.path.join(ROOT, job['dest'])


def _clean(name):
	return re.sub(r'[\\/:*?"<>|]+', '', name or '').strip().rstrip('.') or 'Untitled'


def destination(meta, ext):
	"""Path relative to ROOT: Movies/Title (Year)/Title (Year).ext, TV/Show (Year)/Season 01/Show S01E02.ext"""
	title = _clean(meta.get('title'))  # meta: the job (title, year, media, season, episode)
	year = meta.get('year')
	if meta.get('media') == 'episode':
		show = '%s (%s)' % (title, year) if year else title
		code = 'S%02dE%02d' % (int(meta['season']), int(meta['episode']))
		return 'TV/%s/Season %02d/%s %s%s' % (show, int(meta['season']), title, code, ext)
	name = '%s (%s)' % (title, year) if year else title
	return 'Movies/%s/%s%s' % (name, name, ext)


def send(cmd, **fields):
	os.makedirs(INBOX, exist_ok=True)
	path = os.path.join(INBOX, '%d-%s.json' % (int(time.time() * 1000), cmd))
	with open(path + '.tmp', 'w') as f:
		json.dump(dict(fields, cmd=cmd), f)
	os.replace(path + '.tmp', path)


def add(params):
	"""action=dl_add&pending=<file>: confirm (size, free space) and queue a job POV resolved."""
	path = os.path.join(PENDING, os.path.basename(params.get('pending', '')))
	try:
		with open(path) as f:
			job = json.load(f)
	except (OSError, ValueError) as e:
		xbmc.log('[lumen] dl_add: cannot read pending job %s: %s' % (path, e), xbmc.LOGWARNING)
		return
	finally:
		try:
			os.remove(path)
		except OSError:
			pass
	job['id'] = job_id(job['media'], job['tmdb_id'], job.get('season'), job.get('episode'))
	job['dest'] = destination(job, job.get('ext') or '.mkv')
	dialog = xbmcgui.Dialog()
	size, free = int(job.get('size') or 0), free_space()
	label = job['title'] if job['media'] == 'movie' else '%s S%02dE%02d' % (job['title'], int(job['season']), int(job['episode']))
	if job.get('probe_error'):
		xbmc.log('[lumen] dl_add: link check failed: %s' % job['probe_error'], xbmc.LOGWARNING)
		dialog.ok('Can\'t download this source', '%s[CR]The link did not answer (%s).[CR]Try another source.' % (label, job['probe_error']))
		return
	jobs = index()
	queued = sum(int(j.get('size') or 0) - int(j.get('done') or 0) for j in jobs.values() if j.get('status') in ('queued', 'downloading'))
	after = free - queued - size
	if after < KEEP_FREE:
		dialog.ok('Not enough space', '%s needs %s.[CR]Free: %s%s. At least %s must stay free.' % (
			label, gb(size), gb(free), (' (%s already queued)' % gb(queued)) if queued else '', gb(KEEP_FREE)))
		return
	existing = jobs.get(job['id'])
	note = ''
	if existing and existing.get('status') == 'done':
		note = '[CR]Already downloaded: this replaces it.'
	elif existing and existing.get('status') in ('queued', 'downloading'):
		dialog.notification('Lumen', 'Already downloading', xbmcgui.NOTIFICATION_INFO, 2500, False)
		return
	text = '%s[CR]Size: %s[CR]Free: %s  →  %s after%s' % (label, gb(size), gb(free), gb(after), note)
	if job.get('source_name'):
		text += '[CR][COLOR 80FFFFFF]%s[/COLOR]' % job['source_name']
	xbmc.log('[lumen] download confirm shown: %s (%s)' % (label, gb(size)), xbmc.LOGINFO)
	answer = dialog.yesno('Download', text, nolabel='Cancel', yeslabel='Download')
	xbmc.log('[lumen] download confirm answer: %s' % answer, xbmc.LOGINFO)
	if not answer:
		return
	if existing and existing.get('status') == 'done':
		send('delete', id=job['id'])
	send('add', job={k: v for k, v in job.items() if k not in ('source_name', 'probe_error')})
	dialog.notification('Lumen', 'Downloading %s' % label, xbmcgui.NOTIFICATION_INFO, 2500, False)
	xbmc.executebuiltin('SetProperty(lumen.dl.rev,%d,home)' % time.time())


def cancel(params):
	jobs = index()
	job = jobs.get(params.get('id'))
	if not job:
		return
	dialog = xbmcgui.Dialog()
	if job['status'] == 'done':
		if not dialog.yesno('Delete download', '%s[CR]Delete it from the disk (%s)?' % (job['title'], gb(int(job.get('size') or 0))),
		                    nolabel='Keep', yeslabel='Delete'):
			return
		send('delete', id=job['id'])
		dialog.notification('Lumen', 'Deleted', xbmcgui.NOTIFICATION_INFO, 2000, False)
	else:
		if not dialog.yesno('Cancel download', '%s[CR]Stop and discard this download?' % job['title'], nolabel='Keep', yeslabel='Discard'):
			return
		send('cancel', id=job['id'])
	time.sleep(TICK_WAIT)
	xbmc.executebuiltin('SetProperty(lumen.dl.rev,%d,home)' % time.time())


TICK_WAIT = 1.5  # the service reads its inbox every second


def retry(params):
	send('retry', id=params.get('id'))
	xbmcgui.Dialog().notification('Lumen', 'Retrying', xbmcgui.NOTIFICATION_INFO, 2000, False)


def _duration(seconds):
	if seconds < 60:
		return 'under a min left'
	if seconds < 3600:
		return '%d min left' % round(seconds / 60.0)
	return '%d h %d min left' % (seconds // 3600, seconds % 3600 // 60)


def progress_label(job):
	"""'Downloading 63% · 24 MB/s · 1 min left' / 'Paused while playing' / 'Queued'."""
	if job.get('status') == 'queued':
		return 'Queued'
	size, done, speed = int(job.get('size') or 0), int(job.get('done') or 0), int(job.get('speed') or 0)
	label = 'Downloading %d%%' % (100 * done // size) if size else 'Downloading'
	error = job.get('error') or ''
	if error.startswith('Paused'):
		return label + '  ·  paused while playing'
	if error:
		return label + '  ·  reconnecting'
	if speed > 0:
		label += '  ·  %.0f MB/s' % (speed / 1048576.0)
		if size:
			label += '  ·  ' + _duration((size - done) / float(speed))
	return label


def publish_state(prefix, media, tmdb_id, season=None, episode=None, notify=True):
	"""Set <prefix>.dl_state / dl_path / dl_label / dl_id on the Home window for the info pages."""
	home = xbmcgui.Window(10000)
	state, job = state_of(index(), media, tmdb_id, season, episode)
	home.setProperty(prefix + '.dl_id', job_id(media, tmdb_id, season, episode))
	home.setProperty(prefix + '.dl_state', state)
	home.setProperty(prefix + '.dl_path', local_path(job) if state == 'done' else '')
	label = ''
	if state in ('downloading', 'queued'):
		label = progress_label(job)
		if notify:  # wake the service's live updater (it sleeps unless a page shows a download in progress)
			xbmc.executebuiltin('NotifyAll(plugin.video.lumen,dl_watch)')
	elif state == 'failed':
		label = 'Download failed'
	home.setProperty(prefix + '.dl_label', label)
	home.setProperty(prefix + '.dl_error', (job or {}).get('error') or '')


def start(params):
	"""action=dl_start: open POV's source list in download mode (picking a source downloads it, see povpatch.py)."""
	from urllib.parse import urlencode
	pov = {'mode': 'play_media', 'mediatype': params.get('media'), 'tmdb_id': params.get('tmdb_id'), 'autoplay': 'false'}
	if params.get('media') == 'episode':
		pov.update(season=params.get('season'), episode=params.get('episode'))
	xbmcgui.Window(10000).setProperty('lumen.dl.mode', '1')
	xbmc.executebuiltin('PlayMedia(plugin://plugin.video.pov/?%s)' % urlencode(pov))


def play(params):
	"""action=dl_play: play a downloaded file, tagged with its TMDb id so watched / resume sync like a POV play."""
	job = index().get(params.get('id'))
	if not job or job.get('status') != 'done':
		xbmcgui.Dialog().notification('Lumen', 'Download not found', xbmcgui.NOTIFICATION_WARNING, 2500)
		return
	li = xbmcgui.ListItem(job['title'], offscreen=True)
	tag = li.getVideoInfoTag()
	tag.setMediaType(job['media'])
	tag.setTitle(job['title'])
	tag.setUniqueIDs({'tmdb': str(job['tmdb_id'])}, 'tmdb')
	if job['media'] == 'episode':
		tag.setTvShowTitle(job['title'])
		tag.setSeason(int(job['season']))
		tag.setEpisode(int(job['episode']))
	try:
		percent = float(params.get('percent') or 0)
	except ValueError:
		percent = 0
	if 0 < percent < 95:
		li.setProperty('StartPercent', str(percent))
	xbmc.Player().play(local_path(job), li)


PAGES = (('lumen.movie', 'Window.IsActive(1154)'), ('lumen.ep', 'Window.IsActive(1155)'))


def refresh_open_pages():
	"""One round of the service's live updater: refresh the download button of an open info page whose title is
	downloading (progress, then Play from disk / Delete once done). Returns False when no open page needs it any
	more, so the updater can go back to sleep."""
	home = xbmcgui.Window(10000)
	active = False
	for prefix, visible in PAGES:
		if home.getProperty(prefix + '.dl_state') not in ('downloading', 'queued') or not xbmc.getCondVisibility(visible):
			continue
		parts = home.getProperty(prefix + '.dl_id').split(':')
		if parts[0] == 'movie' and len(parts) == 2:
			publish_state(prefix, 'movie', parts[1], notify=False)
		elif parts[0] == 'episode' and len(parts) == 4:
			publish_state(prefix, 'episode', parts[1], parts[2], parts[3], notify=False)
		active = active or home.getProperty(prefix + '.dl_state') in ('downloading', 'queued')
	return active
