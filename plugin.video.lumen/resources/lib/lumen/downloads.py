"""Downloads: Kodi's side of the downloader (lumen/downloader.py). On the CoreELEC box it is a system service outside
Kodi; on any other Kodi, Lumen's service runs it as a thread (servicemain).

The downloader owns the queue and the files; Kodi only drops requests in its inbox and reads its status file.
How a download starts:
  1. Lumen's Download button sets Window(Home).Property(lumen.dl.mode) and starts POV's search (povhost.py): picking a
     source downloads instead of playing. POV's own "Download" option works too (povpatch.py).
  2. The link is got as for playing, the job written to PENDING, and action=dl_add called.
  3. dl_add shows size and free space, asks, and hands the job to the service. It can be asked there to become a file of your own library once it
     is downloaded (keep.py).
"""
import json
import os
import re
import shutil
import time

import xbmc
import xbmcgui

from lumen import config, curtain, paths, povhost
from lumen.lang import t
from lumen.store import save

STATE = paths.DL
INBOX = os.path.join(STATE, 'inbox')
STATUS = os.path.join(STATE, 'status.json')
PENDING = os.path.join(STATE, 'pending')


def keep_free():
	"""Bytes that must stay free: downloads that would leave less are refused. Settings > Downloads (GB)."""
	return int(config.skin_num('lumen_keep_free', 10) * (1 << 30))


GB = float(1 << 30)


OFF_SETTING = 'lumen_dl_off'  # skin bool, the CoreELEC box: the user switched downloads off (on by default)
ON_SETTING = 'lumen_dl_on'  # skin bool, any other Kodi: the user switched downloads on (off by default)


def available():
	"""On the CoreELEC box, downloads need its download service, which writes STATUS. Any other Kodi runs the
	downloader itself (servicemain), once downloads are switched on."""
	return os.path.isfile(STATUS) if paths.COREELEC else True


def enabled():
	"""Available and switched on: the Downloads tab, buttons and source options show (Home property
	lumen.dl.enabled, kept by the service). Files already downloaded stay either way."""
	if paths.COREELEC:
		return available() and not config.skin_bool(OFF_SETTING)
	return config.skin_bool(ON_SETTING)


def set_enabled(on):
	if paths.COREELEC:
		xbmc.executebuiltin(('Skin.Reset(%s)' if on else 'Skin.SetBool(%s)') % OFF_SETTING)
	else:
		xbmc.executebuiltin(('Skin.SetBool(%s)' if on else 'Skin.Reset(%s)') % ON_SETTING)


def folder_label(root=None, tv=False):
	"""A download folder as the settings rows show it: Default (TV: Same as the download folder), or the path, short
	(~ for the home folder, and the last folders only when it is long)."""
	if tv:
		root = root or _config().get('root_tv')
		if not root:
			return t('Same as the download folder')
	root = root or paths.download_root()
	if root == paths.DOWNLOADS:
		return t('Default')
	home = os.path.expanduser('~')
	if home not in ('~', '/', '') and (root == home or root.startswith(os.path.join(home, ''))):
		root = '~' + root[len(home):]
	if len(root) > 40:
		parts = root.replace('\\', '/').rstrip('/').split('/')
		root = '…/' + '/'.join(parts[-2:])
	return root


def _config():
	try:
		with open(paths.DL_CONFIG) as f:
			data = json.load(f)
		return data if isinstance(data, dict) else {}
	except (OSError, ValueError):
		return {}


def _write_config(data):
	os.makedirs(paths.DL, exist_ok=True)
	save(paths.DL_CONFIG, json.dumps(data, sort_keys=True))


# Lumen settings > Downloads (skin settings) -> the downloader's config (it can't read Kodi's settings on the box)
CONCURRENT = 'lumen_dl_concurrent'  # 1 / 2 / 3
LIMIT = 'lumen_dl_limit'  # MB/s, 0: none
KEEP_PLAYING = 'lumen_dl_keep_playing'  # bool: don't pause while playing
HOURS = 'lumen_dl_hours'  # any / 22-07 / 00-08 / 01-07 / 02-06
NOTIFY_OFF = 'lumen_dl_notify_off'  # bool
AUTODELETE = 'lumen_dl_autodelete'  # days after watching, 0: never; space: when an automatic download needs the room (space.py)


def wanted_config():
	data = {k: v for k, v in _config().items() if k in ('root', 'root_tv')}
	data['concurrent'] = int(config.skin_num(CONCURRENT, 1))
	data['limit'] = int(config.skin_num(LIMIT, 0) * 1048576)
	data['pause_playing'] = not config.skin_bool(KEEP_PLAYING)
	value = xbmc.getInfoLabel('Skin.String(%s)' % HOURS)
	if re.match(r'^\d{1,2}-\d{1,2}$', value or ''):
		data['hours'] = value
	return data


def sync_config():
	"""Copy the settings to the downloader's config when they changed (the service, every tick)."""
	data = wanted_config()
	if data != _config():
		_write_config(data)
		xbmc.log('[lumen] download settings: %s' % json.dumps({k: v for k, v in data.items() if not k.startswith('root')}), xbmc.LOGINFO)


def hours():
	"""The download hours (from, to), or None (any time)."""
	try:
		a, b = (int(x) for x in (_config().get('hours') or '').split('-'))
		return (a % 24, b % 24) if a != b else None
	except ValueError:
		return None


def in_hours():
	window = hours()
	if not window:
		return True
	h, (a, b) = time.localtime().tm_hour, window
	return a <= h < b if a < b else (h >= a or h < b)


def pick_folder(tv=False):
	"""Lumen settings > Downloads > Download folder / TV folder: where new downloads go (downloader.current_root()).
	A folder on this device: the downloader writes files directly, so network folders (smb://, nfs://) can't be used."""
	dialog = xbmcgui.Dialog()
	key = 'root_tv' if tv else 'root'
	title = t('TV folder') if tv else t('Download folder')
	now = _config().get(key) or ('' if tv else paths.DOWNLOADS)
	options = [t('Choose a folder')]
	if tv and now:
		options.append(t('Same as the download folder'))
	elif not tv and now != paths.DOWNLOADS:
		options.append(t('Back to the default folder'))
	choice = dialog.select(title, options) if len(options) > 1 else 0
	if choice < 0:
		return
	if choice == 1:
		folder = '' if tv else paths.DOWNLOADS
	else:
		start = now or paths.download_root()
		folder = dialog.browse(3, title, 'files', defaultt=start)
		if not folder or folder == start:  # what Kodi gives back when it is cancelled
			return
		import xbmcvfs
		folder = xbmcvfs.translatePath(folder)
		if '://' in folder:
			dialog.ok(title, t("Downloads need a folder on this device: network folders can't be used."))
			return
	if folder:
		folder = folder.rstrip('/\\') or folder
		try:
			os.makedirs(folder, exist_ok=True)
			probe = os.path.join(folder, '.lumen-write-test')
			open(probe, 'w').close()
			os.remove(probe)
		except OSError as e:
			dialog.ok(title, t("Lumen can't write to this folder:[CR]%s") % e)
			return
	data = _config()
	if folder and folder != (paths.DOWNLOADS if not tv else None):
		data[key] = folder
	else:
		data.pop(key, None)
	_write_config(data)
	publish_folders()
	xbmc.log('[lumen] %s: %s' % ('TV folder' if tv else 'download folder', folder or 'same as the download folder'), xbmc.LOGINFO)


_finished = {'ids': None, 'pending': []}


def notify_finished(playing):
	"""Lumen settings > Downloads > Notify when a download finishes (the service, every tick): 'Downloaded: Fight
	Club'. Not over a video: they wait until playback stops."""
	done = {j['id']: j for j in status().get('jobs', []) if j.get('status') == 'done'}
	if _finished['ids'] is None:  # the service just started: only what finishes from now on
		_finished['ids'] = set(done)
		return
	from lumen import keep
	new = [done[i] for i in done if i not in _finished['ids']]
	if new:
		kept = keep.waiting()  # keep.py says it, once they are in your library
		new = [j for j in new if j['id'] not in kept]
	_finished['ids'] = set(done)
	if config.skin_bool(NOTIFY_OFF):
		_finished['pending'] = []
		return
	_finished['pending'] += new
	if playing or not _finished['pending']:
		return
	jobs, _finished['pending'] = _finished['pending'], []
	text = t('Downloaded: %s') % short_name(jobs[0]) if len(jobs) == 1 else t('%d downloads finished') % len(jobs)
	xbmcgui.Dialog().notification('Lumen', text, xbmcgui.NOTIFICATION_INFO, 4000, False)
	xbmc.log('[lumen] download notification: %s' % text, xbmc.LOGINFO)


def delete_watched_after(playing):
	"""Lumen settings > Downloads > Delete watched downloads: downloads watched more than N days ago go (the service,
	every few minutes). Only by the date POV recorded; one without a date stays."""
	days = config.skin_num(AUTODELETE, 0)
	if days <= 0 or playing:
		return 0
	from lumen import keep
	seen, now, kept = watched(), time.time(), keep.waiting()
	old = [j for j in status().get('jobs', []) if j.get('status') == 'done' and j['id'] not in kept and seen.get(j['id']) and now - seen[j['id']] > days * 86400]
	for j in old:
		send('delete', id=j['id'])
		xbmc.log('[lumen] download deleted, watched %d days ago: %s' % ((now - seen[j['id']]) // 86400, j['id']), xbmc.LOGINFO)
	return len(old)


def publish_folders():
	"""The folder rows' values, and Free up space's (Lumen settings > Downloads)."""
	home, free = xbmcgui.Window(10000), status().get('free')
	for prop, label in (('lumen.dl.root', folder_label()), ('lumen.dl.root_tv', folder_label(tv=True)), ('lumen.dl.free', t('%s free') % gb(free) if free else '')):
		if home.getProperty(prop) != label:
			home.setProperty(prop, label)


def gb(n):
	return '%.1f GB' % (n / GB) if n >= GB / 10 else '%d MB' % (n >> 20)


def root_for(media):
	"""Where a new download of this kind goes (episodes: the TV folder when set)."""
	return (_config().get('root_tv') if media == 'episode' else None) or paths.download_root()


def free_space(media=None):
	"""Free space where a new download of this kind goes."""
	root = root_for(media)
	try:
		return shutil.disk_usage(root).free
	except OSError:
		try:
			return shutil.disk_usage(os.path.dirname(root.rstrip('/\\'))).free
		except OSError:
			return 0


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
	if not job:
		return '', None
	return ('downloading' if job['status'] == 'relink' else job['status']), job


def local_path(job):
	"""A job's file: in the folder it was downloaded to (jobs from before the folder setting: the default)."""
	return os.path.join(job.get('root') or paths.DOWNLOADS, job['dest'])


def is_download(path):
	"""Whether a file is one Lumen downloaded."""
	return any(job.get('dest') and local_path(job) == path for job in status().get('jobs', []))


def _clean(name):
	return re.sub(r'[\\/:*?"<>|]+', '', name or '').strip().rstrip('.') or 'Untitled'


def destination(meta, ext):
	"""Path relative to the download folder: Movies/Title (Year)/Title (Year).ext, TV/Show (Year)/Season 01/Show S01E02.ext"""
	title = _clean(meta.get('title'))  # meta: the job (title, year, media, season, episode)
	year = meta.get('year')
	if meta.get('media') == 'episode':
		show = '%s (%s)' % (title, year) if year else title
		code = 'S%02dE%02d' % (int(meta['season']), int(meta['episode']))
		return 'TV/%s/Season %02d/%s %s%s' % (show, int(meta['season']), title, code, ext)
	name = '%s (%s)' % (title, year) if year else title
	return 'Movies/%s/%s%s' % (name, name, ext)


_sent = [0]  # the last request's name: two in the same millisecond must not have the same one


def send(cmd, **fields):
	os.makedirs(INBOX, exist_ok=True)
	_sent[0] = max(int(time.time() * 1000), _sent[0] + 1)
	save(os.path.join(INBOX, '%d-%s.json' % (_sent[0], cmd)), dict(fields, cmd=cmd))


def queue(job):
	"""Hand a job to the downloader: its id and the place its file goes to are made here."""
	job['id'] = job_id(job['media'], job['tmdb_id'], job.get('season'), job.get('episode'))
	job['dest'] = destination(job, job.get('ext') or '.mkv')
	send('add', job={k: v for k, v in job.items() if k not in ('source_name', 'probe_error')})


def _fits(size, media, text):
	"""(free now, free afterwards) for a download of this size; None when there is no room and none was made (space.py asks).
	text(free, queued) says what is missing."""
	from lumen import space
	while True:
		free, queued = free_space(media), _queued_remainder(index())
		after = free - queued - size
		if after >= keep_free():
			return free, after
		if not space.offer(t('Not enough space'), text(free, queued), keep_free() - after):
			return None


def _agreed(title, text, jobs, name):
	"""Asks whether to download these, and whether they are to become files of your own library then. There is no Cancel, that is Back: with it the
	buttons don't fit."""
	from lumen import keep
	while True:
		answer = xbmcgui.Dialog().yesnocustom(title, text, customlabel='', nolabel=t('Download'), yeslabel=t('Download and convert to local library'))
		if answer == 0:
			for job in jobs:
				keep.stop(job['id'])  # asked for with a download that failed
			return True
		if answer != 1:
			return False
		if keep.ask(jobs, 'new', name):
			return True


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
	if job.get('batch'):
		return add_batch(job)
	job['id'] = job_id(job['media'], job['tmdb_id'], job.get('season'), job.get('episode'))
	dialog = xbmcgui.Dialog()
	size = int(job.get('size') or 0)
	label = job['title'] if job['media'] == 'movie' else '%s S%02dE%02d' % (job['title'], int(job['season']), int(job['episode']))
	if job.get('probe_error'):
		xbmc.log('[lumen] dl_add: link check failed: %s' % job['probe_error'], xbmc.LOGWARNING)
		dialog.ok(t('Can\'t download this source'), t('%s[CR]The link did not answer (%s).[CR]Try another source.') % (label, job['probe_error']))
		return
	room = _fits(size, job.get('media'), lambda free, queued: (
		t('%s needs %s.[CR]Free: %s (%s already queued). At least %s must stay free.') % (label, gb(size), gb(free), gb(queued), gb(keep_free())) if queued else
		t('%s needs %s.[CR]Free: %s. At least %s must stay free.') % (label, gb(size), gb(free), gb(keep_free()))))
	if not room:
		return
	free, after = room
	existing = index().get(job['id'])
	note = ''
	if existing and existing.get('status') == 'done':
		note = '[CR]' + t('Already downloaded: this replaces it.')
	elif existing and existing.get('status') in ('queued', 'downloading'):
		dialog.notification('Lumen', t('Already downloading'), xbmcgui.NOTIFICATION_INFO, 2500, False)
		return
	from lumen import keep
	if existing and existing['status'] == 'done' and job['id'] in keep.waiting():  # its file is being moved
		dialog.notification('Lumen', t('Converting to local library'), xbmcgui.NOTIFICATION_INFO, 2500, False)
		return
	job['dest'] = destination(job, job.get('ext') or '.mkv')
	text = t('%s[CR]Size: %s[CR]Free: %s  →  %s after') % (label, gb(size), gb(free), gb(after)) + note
	if job.get('source_name'):
		text += '[CR][COLOR 80FFFFFF]%s[/COLOR]' % job['source_name']
	xbmc.log('[lumen] download confirm shown: %s (%s)' % (label, gb(size)), xbmc.LOGINFO)
	answer = _agreed(t('Download'), text, [job], label)
	xbmc.log('[lumen] download confirm answer: %s' % answer, xbmc.LOGINFO)
	if not answer:
		return
	if existing and existing.get('status') == 'done':
		send('delete', id=job['id'])
	queue(job)
	dialog.notification('Lumen', t('Downloading %s') % label, xbmcgui.NOTIFICATION_INFO, 2500, False)
	bump()


ACTIVE = ('queued', 'downloading', 'relink')


def _queued_remainder(jobs):
	return sum(int(j.get('size') or 0) - int(j.get('done') or 0) for j in jobs.values() if j.get('status') in ACTIVE)


def add_batch(data):
	"""A season from a pack (see povpatch.py lumen_season): one confirmation for all of it."""
	dialog = xbmcgui.Dialog()
	label = t('%s  ·  Season %d') % (data['title'], int(data['season']))
	if data.get('probe_error'):
		xbmc.log('[lumen] dl_add: season link check failed: %s' % data['probe_error'], xbmc.LOGWARNING)
		dialog.ok(t('Can\'t download this source'), t('%s[CR]The link did not answer (%s).[CR]Try another source.') % (label, data['probe_error']))
		return
	from lumen import library
	jobs, own = index(), library.have()  # what Kodi's library has isn't downloaded again
	new, here = [], 0
	for job in data['jobs']:
		job['id'] = job_id('episode', job['tmdb_id'], job['season'], job['episode'])
		job['dest'] = destination(job, job.get('ext') or '.mkv')
		old = jobs.get(job['id'])
		if old and (old['status'] in ACTIVE or old['status'] == 'done') or job['id'] in own:
			here += 1
			continue
		new.append(job)
	if not new:
		dialog.ok(t('Download season'), t('%s[CR]All %d episodes are already downloaded or queued.') % (label, here))
		return
	size = sum(int(j.get('size') or 0) for j in new)
	count = t('1 episode') if len(new) == 1 else t('%d episodes') % len(new)
	if here:
		count = t('%s  (%d already here)') % (count, here)
	room = _fits(size, 'episode', lambda free, queued: (
		t('%s[CR]%s need %s.[CR]Free: %s (%s already queued). At least %s must stay free.') % (label, count, gb(size), gb(free), gb(queued), gb(keep_free())) if queued else
		t('%s[CR]%s need %s.[CR]Free: %s. At least %s must stay free.') % (label, count, gb(size), gb(free), gb(keep_free()))))
	if not room:
		return
	free, after = room
	text = t('%s[CR]%s  ·  %s[CR]Free: %s  →  %s after') % (label, count, gb(size), gb(free), gb(after))
	if data.get('source_name'):
		text += '[CR][COLOR 80FFFFFF]%s[/COLOR]' % data['source_name']
	xbmc.log('[lumen] season confirm shown: %s, %s' % (label, count), xbmc.LOGINFO)
	if not _agreed(t('Download season'), text, new, '%s  ·  %s' % (label, count)):
		return
	send('add_many', jobs=new)
	dialog.notification('Lumen', t('Downloading %s') % label, xbmcgui.NOTIFICATION_INFO, 2500, False)
	time.sleep(TICK_WAIT)
	bump()


def bump():
	"""Download state changed: info pages and the show's episode badges reload."""
	now = '%d' % (time.time() * 10)
	xbmc.executebuiltin('SetProperty(lumen.dl.rev,%s,home)' % now)
	xbmc.executebuiltin('SetProperty(lumen.dl.eps_rev,%s,home)' % now)
	xbmc.executebuiltin('SetProperty(lumen.peek,1,home)')  # nav.peek


def season_jobs(tmdb_id, season):
	prefix = 'episode:%s:%d:' % (tmdb_id, int(season))
	return [j for i, j in index().items() if i.startswith(prefix)]


def season_label(tmdb_id, season, total):
	"""('active' | 'done' | 'here' (some or all of it in Kodi's library) | 'partial' | '', label) for the show page's season download button."""
	jobs = season_jobs(tmdb_id, season)
	done = sum(1 for j in jobs if j['status'] == 'done')
	active = [j for j in jobs if j['status'] in ACTIVE]
	failed = sum(1 for j in jobs if j['status'] == 'failed')
	season = int(season)
	if active:
		# share of the whole selection by size: finished episodes count in full, running ones by what they have
		batch = [j for j in jobs if j['status'] == 'done' or j['status'] in ACTIVE]
		size = sum(int(j.get('size') or 0) for j in batch)
		have = sum(int(j.get('size') or 0) if j['status'] == 'done' else int(j.get('done') or 0) for j in batch)
		label = (t('Paused season %d  ·  %d%%  ·  %d of %d') if paused() else t('Downloading season %d  ·  %d%%  ·  %d of %d')) % (
			season, 100 * have // size if size else 0, done, done + len(active))
		running = next((j for j in active if j['status'] == 'downloading' and int(j.get('speed') or 0) > 0), None)
		if running:
			label += '  ·  %.0f MB/s' % (int(running['speed']) / 1048576.0)
		return 'active', label
	if total and done >= total:
		return 'done', t('Season %d downloaded') % season
	from lumen import library
	prefix, had = 'episode:%s:%d:' % (tmdb_id, season), {j['id'] for j in jobs if j['status'] == 'done'}
	done += sum(1 for i in library.have() if i.startswith(prefix) and i not in had)
	if total and done >= total:
		return 'here', t('You have all of season %d') % season
	failed = ('  ·  ' + t('%d failed') % failed) if failed else ''
	if done:
		return 'partial', t('Download season %d  ·  %d of %d here') % (season, done, total) + failed
	return '', t('Download season %d') % season + failed


def publish_season(tmdb_id, season, total=None, notify=True):
	home = xbmcgui.Window(10000)
	if total is None:
		total = int(home.getProperty('lumen.show.dl_total') or 0)
	for name, value in season_state(tmdb_id, season, total, notify).items():
		home.setProperty('lumen.show.' + name, value)


def season_state(tmdb_id, season, total, notify=True):
	"""{name: value} of the show page's lumen.show.dl_* properties; total: the season's aired episodes."""
	state, label = season_label(tmdb_id, season, total)
	if state == 'active' and notify:
		_watch()
	return {'dl_total': str(total), 'dl_state': state, 'dl_label': label}


def _watch():
	"""Wake the service's live updater: it sleeps unless a page shows a download in progress."""
	xbmc.executebuiltin('NotifyAll(plugin.video.lumen,dl_watch)')


def season(params):
	"""action=dl_season: the show page's season button: download / stop / delete the selected season."""
	tmdb_id, number = params.get('tmdb_id'), int(params.get('season') or 1)
	total = int(xbmcgui.Window(10000).getProperty('lumen.show.dl_total') or 0)
	state, _ = season_label(tmdb_id, number, total)
	jobs = season_jobs(tmdb_id, number)
	dialog = xbmcgui.Dialog()
	if state == 'active':
		active = [j for j in jobs if j['status'] in ACTIVE]
		if not dialog.yesno(t('Stop season %d') % number, t('Stop and discard the %d episodes still downloading or queued?[CR]Finished episodes stay.') % len(active),
		                    nolabel=t('Keep'), yeslabel=t('Stop')):
			return
		for j in active:
			send('cancel', id=j['id'])
	elif state == 'done':
		done = [j for j in jobs if j['status'] == 'done']
		size = sum(int(j.get('size') or 0) for j in done)
		if not dialog.yesno(t('Delete season %d') % number, t('Delete all %d episodes (%s) from the disk?') % (len(done), gb(size)),
		                    nolabel=t('Keep'), yeslabel=t('Delete')):
			return
		for j in done:
			send('delete', id=j['id'])
	elif state == 'here':
		dialog.ok(t('You have all of season %d') % number, t("Its episodes are in Kodi's library."))
		return
	else:
		return start({'media': 'season', 'tmdb_id': tmdb_id, 'season': number})
	time.sleep(TICK_WAIT)
	publish_season(tmdb_id, number, total)
	bump()


_relink_asked = {}


def request_relinks():
	"""Called by the service every loop: jobs waiting for a link get one from POV (just before they start, or after
	theirs expired). Asks again after 2 minutes if POV did not answer."""
	from urllib.parse import urlencode
	now = time.time()
	for job in status().get('jobs', []):
		if job.get('status') != 'relink' or not job.get('relink') or now - _relink_asked.get(job['id'], 0) < 120:
			continue
		_relink_asked[job['id']] = now
		xbmc.executebuiltin('RunPlugin(plugin://plugin.video.lumen/?%s)' % urlencode({
			'action': 'pov_relink', 'id': job['id'], 'debrid': job['relink'].get('debrid') or '', 'link': job['relink'].get('link') or ''}))


def cancel(params):
	jobs = index()
	job = jobs.get(params.get('id'))
	if not job:
		return
	dialog = xbmcgui.Dialog()
	if job['status'] == 'done':
		from lumen import keep
		if not dialog.yesno(t('Delete download'), t('%s[CR]Delete it from the disk (%s)?') % (job['title'], gb(int(job.get('size') or 0))),
		                    nolabel=t('Keep'), yeslabel=t('Delete')):
			return
		if not keep.stop(job['id']):  # it was on its way to your library, and is there by now
			return
		send('delete', id=job['id'])
		dialog.notification('Lumen', t('Deleted'), xbmcgui.NOTIFICATION_INFO, 2000, False)
	else:
		if not dialog.yesno(t('Cancel download'), t('%s[CR]Stop and discard this download?') % job['title'], nolabel=t('Keep'), yeslabel=t('Discard')):
			return
		from lumen import keep
		if not keep.stop(job['id']):  # it finished meanwhile, and is in your library
			return
		send('cancel', id=job['id'])
	time.sleep(TICK_WAIT)
	bump()


TICK_WAIT = 1.5  # the service reads its inbox every second


def retry(params):
	send('retry', id=params.get('id'))
	xbmcgui.Dialog().notification('Lumen', t('Retrying'), xbmcgui.NOTIFICATION_INFO, 2000, False)


def _clock(seconds):
	seconds = int(seconds)
	return '%d:%02d:%02d' % (seconds // 3600, seconds % 3600 // 60, seconds % 60) if seconds >= 3600 else \
		'%d:%02d' % (seconds // 60, seconds % 60)


def _duration(seconds):
	if seconds < 60:
		return t('under a min left')
	if seconds < 3600:
		return t('%d min left') % round(seconds / 60.0)
	return t('%d h %d min left') % (seconds // 3600, seconds % 3600 // 60)


def progress_label(job):
	"""'Downloading 63% · 24 MB/s · 1 min left' / 'Paused while playing' / 'Queued'."""
	if job.get('status') == 'queued':
		if paused():
			size, done = int(job.get('size') or 0), int(job.get('done') or 0)
			return t('Paused at %d%%') % (100 * done // size) if size and done else t('Paused')
		if not in_hours():
			return t('Waits for %02d:00') % hours()[0]
		return t('Queued')
	if job.get('status') == 'relink':
		return (t('Downloading %d%%') % (100 * int(job.get('done') or 0) // int(job['size']))
		        if job.get('size') else t('Downloading')) + '  ·  ' + t('getting a link')
	size, done, speed = int(job.get('size') or 0), int(job.get('done') or 0), int(job.get('speed') or 0)
	label = t('Downloading %d%%') % (100 * done // size) if size else t('Downloading')
	error = job.get('error') or ''
	if error.startswith('Paused'):  # the service's own (English) error text
		return label + '  ·  ' + t('paused while playing')
	if error:
		return label + '  ·  ' + t('reconnecting')
	if speed > 0:
		label += '  ·  %.0f MB/s' % (speed / 1048576.0)
		if size:
			label += '  ·  ' + _duration((size - done) / float(speed))
	return label


def publish_state(prefix, media, tmdb_id, season=None, episode=None, notify=True):
	"""Set page_state()'s properties on the Home window for an info page: <prefix>.dl_state..."""
	home = xbmcgui.Window(10000)
	for name, value in page_state(media, tmdb_id, season, episode, notify).items():
		home.setProperty('%s.%s' % (prefix, name), value)


def page_state(media, tmdb_id, season=None, episode=None, notify=True):
	"""{name: value} of what an info page says about its title's download: dl_id, dl_state, dl_path, dl_label, dl_error, and
	its subtitles: subs_state, subs_label."""
	state, job = state_of(index(), media, tmdb_id, season, episode)
	label = ''
	if state in ('downloading', 'queued'):
		label = progress_label(job)
	elif state == 'failed':
		label = t('Download failed')
	# subtitles of a finished download (registry kept by the service, see subs.py)
	sub_state, sub_label = '', ''
	if state == 'done':
		from lumen import subs
		e = subs.entry(job['id'])
		if e:
			sub_state, sub_label = e['state'], subs.label(e)
		elif subs.enabled():
			sub_state, sub_label = 'waiting', t('Subtitles: queued')
	if notify and (state in ('downloading', 'queued') or sub_state in ('waiting', 'searching')):
		_watch()
	return {'dl_id': job_id(media, tmdb_id, season, episode), 'dl_state': state, 'dl_path': local_path(job) if state == 'done' else '',
	        'dl_label': label, 'dl_error': (job or {}).get('error') or '', 'subs_state': sub_state, 'subs_label': sub_label}


def start(params):
	"""action=dl_start: open POV's source list in download mode (picking a source downloads it, see povhost.py)."""
	if not enabled():
		xbmcgui.Dialog().notification('Lumen', t('Downloads need the Lumen download service') if not available() else
		                              t('Downloads are off (Lumen settings > Downloads)'), xbmcgui.NOTIFICATION_WARNING, 4000)
		return curtain.end()
	media = params.get('media')
	pov = {'mode': 'play_media', 'mediatype': 'episode' if media == 'season' else media, 'tmdb_id': params.get('tmdb_id'),
	       'autoplay': 'false'}
	if media == 'episode':
		pov.update(season=params.get('season'), episode=params.get('episode'))
	elif media == 'season':  # the source list of its first episode: packs (season / complete series) show up there
		pov.update(season=params.get('season'), episode=1)
	xbmcgui.Window(10000).setProperty('lumen.dl.mode', 'season' if media == 'season' else '1')
	povhost.start(**pov)


def search_online(job):
	"""POV's search and source list for a downloaded title, as if it were not downloaded."""
	pov = {'mode': 'play_media', 'mediatype': job['media'], 'tmdb_id': job['tmdb_id']}
	if job['media'] == 'episode':
		pov.update(season=job['season'], episode=job['episode'])
	xbmcgui.Window(10000).clearProperty('lumen.dl.mode')
	povhost.start(**pov)


RESUME_FILE = os.path.join(STATE, 'resume.json')


def remember(play):
	"""Called by the service's player monitor when playback stops (any source): keep where a title with a
	download stopped, so playing it from disk can resume straight away. Watched (80 %+) or barely started (under
	1 %) clears it."""
	key = job_id(play['media'], play['tmdb'], play.get('season'), play.get('episode'))
	if key not in index():
		return
	try:
		with open(RESUME_FILE) as f:
			data = json.load(f)
	except (OSError, ValueError):
		data = {}
	if 1 <= play.get('percent', 0) < 80:
		data[key] = {'percent': round(play['percent'], 2), 'total': int(play.get('total') or 0), 'time': int(time.time())}
	else:
		data.pop(key, None)
	save(RESUME_FILE, data)


def resume_point(job):
	"""(percent, seconds or 0) where the last play of this title stopped; (0, 0) if not started or watched.
	What the last stop on this device left first (to the second), then resume_percent."""
	try:
		with open(RESUME_FILE) as f:
			mine = json.load(f).get(job['id'])
	except (OSError, ValueError):
		mine = None
	if mine:
		return mine['percent'], mine['percent'] * mine['total'] / 100.0
	return resume_percent(job), 0


def resume_percent(job):
	"""How far into this title the last play got (0 if not started or already watched): Lumen's history; without it POV's progress
	records, then the Continue Watching entry."""
	from lumen import history, show
	if history.leads():
		return history.stopped_at(history.key(job['media'], job['tmdb_id'], job.get('season'), job.get('episode')))
	if job['media'] == 'episode':
		watched, progress = show._history(job['tmdb_id'], kodi=False)
		key = (int(job['season']), int(job['episode']))
		if key in watched:
			return 0
		if progress.get(key):
			return progress[key]
		entry = show._continue_entry(PROFILE, job['tmdb_id']) or {}
		if entry.get('resume') and entry.get('season') == key[0] and entry.get('episode') == key[1] and entry['resume'][1]:
			return 100.0 * entry['resume'][0] / entry['resume'][1]
		return 0
	try:
		with open(os.path.join(PROFILE, 'widgets', 'movies_continue.json'), encoding='utf-8') as f:
			items = json.load(f)['items']
	except (OSError, ValueError, KeyError):
		return 0
	item = next((i for i in items if str(i['meta']['tmdb_id']) == str(job['tmdb_id'])), {})
	resume = item.get('resume') or [0, 0]
	return 100.0 * resume[0] / resume[1] if resume[1] else 0


def play(params):
	"""action=dl_play: play a downloaded file, tagged with its TMDb id so watched / resume sync like a POV play."""
	job = index().get(params.get('id'))
	if not job or job.get('status') != 'done':
		xbmcgui.Dialog().notification('Lumen', t('Download not found'), xbmcgui.NOTIFICATION_WARNING, 2500)
		return curtain.end()
	from lumen import files
	if files.instead(job):
		from lumen import library
		return library.play({'media': job['media'], 'tmdb_id': job['tmdb_id'], 'season': job.get('season'), 'episode': job.get('episode'), 'start': params.get('start')})
	try:
		percent = float(params.get('percent') or 0)
	except ValueError:
		percent = 0
	seconds = 0
	if params.get('start') == '1':  # the card menu's Play from the beginning: no question
		percent = 0
	elif not percent:
		percent, seconds = resume_point(job)
	if 0 < percent < 95:  # ask, like Kodi does
		where = _clock(seconds) if seconds else '%d%%' % percent
		choice = xbmcgui.Dialog().contextmenu([t('Resume from %s') % where, t('Play from the beginning')])
		if choice < 0:
			return curtain.end()
		if choice == 1:
			percent = 0
	play_file(job, local_path(job), percent)


def play_file(title, path, percent=0):
	"""Play a file that Kodi's library doesn't have, with the TMDb id of what it is. title: {media, tmdb_id, season, episode, title: the movie's or show's}."""
	name = title['title']
	if title['media'] == 'episode':  # the player shows the episode's name, the show's under it
		name = _episodes(title['tmdb_id'], title['season']).get(int(title['episode']), ('', ''))[0] or t('Episode %d') % int(title['episode'])
	li = xbmcgui.ListItem(name, offscreen=True)
	tag = li.getVideoInfoTag()
	tag.setMediaType(title['media'])
	tag.setTitle(name)
	tag.setUniqueIDs({'tmdb': str(title['tmdb_id'])}, 'tmdb')
	if title['media'] == 'episode':
		tag.setTvShowTitle(title['title'])
		tag.setSeason(int(title['season']))
		tag.setEpisode(int(title['episode']))
	if 0 < percent < 95:
		li.setProperty('StartPercent', str(percent))
	curtain.way_clear()
	xbmc.Player().play(path, li)


PAGES = (('lumen.movie', 'Window.IsActive(1154)'), ('lumen.ep', 'Window.IsActive(1155)'))
_show = {'sig': None}  # what the show page's episode badges were last made from


def refresh_open_pages():
	"""One round of the service's live updater: refresh the download button of an open info page whose title is
	downloading (progress, then Play from disk / Delete once done). Returns False when no open page needs it any
	more, so the updater can go back to sleep."""
	home = xbmcgui.Window(10000)
	active = False
	if config.in_front(10000) and home.getProperty('lumen.page') in ('library', 'downloads'):  # downloads: a skin from before 0.25.0
		# the Library tab: live while it is shown
		from lumen import mine
		mine.publish()
		active = enabled()
		if active:
			publish_page()
	if home.getProperty('lumen.show.dl_state') == 'active' and config.in_front(1150):
		publish_season(home.getProperty('lumen.show.id'), home.getProperty('lumen.show.season') or 1, notify=False)
		active = home.getProperty('lumen.show.dl_state') == 'active'
		from lumen import refresh
		before, _show['sig'] = _show['sig'], refresh.downloads_signature()
		if before not in (None, _show['sig']):  # one began or finished: its badge (the list keeps its cursor)
			xbmc.executebuiltin('SetProperty(lumen.dl.eps_rev,%d,home)' % (time.time() * 10))
	for prefix, visible in PAGES:
		pending = home.getProperty(prefix + '.dl_state') in ('downloading', 'queued') or \
			home.getProperty(prefix + '.subs_state') in ('waiting', 'searching')
		if not pending or not xbmc.getCondVisibility(visible):
			continue
		parts = home.getProperty(prefix + '.dl_id').split(':')
		if parts[0] == 'movie' and len(parts) == 2:
			publish_state(prefix, 'movie', parts[1], notify=False)
		elif parts[0] == 'episode' and len(parts) == 4:
			publish_state(prefix, 'episode', parts[1], parts[2], parts[3], notify=False)
		active = active or home.getProperty(prefix + '.dl_state') in ('downloading', 'queued') or \
			home.getProperty(prefix + '.subs_state') in ('waiting', 'searching')
	return active


# --- The downloads in Home's Library tab (skin.lumen, tools/build_library_tab.py) ----------------------------------------------

PROFILE = paths.PROFILE
RUNNING = ('downloading', 'relink')


def paused():
	"""The user paused all downloads (the service holds them until resumed)."""
	return bool(status().get('paused'))


def group_key(job):
	return 'tv:%s:%s' % (job['tmdb_id'], int(job['season'])) if job['media'] == 'episode' else 'movies'


def _order(jobs):
	"""Running first, then the queue in its order, failed, then finished (newest first)."""
	pos = {j['id']: i for i, j in enumerate(jobs)}
	rank = {'downloading': 0, 'relink': 0, 'queued': 1, 'failed': 2, 'done': 3}
	return sorted(jobs, key=lambda j: (rank.get(j['status'], 4), -(j.get('finished') or 0) if j['status'] == 'done' else pos[j['id']]))


def groups(jobs):
	"""[{key, media, tmdb_id, season, jobs}]: one per show season and one for all movies; groups with something
	running or queued first, then the most recently finished."""
	out = {}
	for j in jobs:
		key = group_key(j)
		g = out.setdefault(key, {'key': key, 'media': 'tv' if j['media'] == 'episode' else 'movie',
		                         'tmdb_id': j['tmdb_id'], 'season': j.get('season'), 'jobs': []})
		g['jobs'].append(j)
	for g in out.values():
		g['jobs'] = sorted(g['jobs'], key=lambda j: int(j['episode'])) if g['media'] == 'tv' else _order(g['jobs'])
	def rank(g):
		busy = any(j['status'] in ACTIVE for j in g['jobs'])
		return (not busy, -max(j.get('finished') or j.get('added') or 0 for j in g['jobs']))
	return sorted(out.values(), key=rank)


def group_state(jobs):
	"""The badge of a group: downloading > queued > failed > done."""
	states = {j['status'] for j in jobs}
	if states & set(RUNNING):
		return 'downloading'
	for state in ('queued', 'failed'):
		if state in states:
			return state
	return 'done'


def short_name(job):
	return t('%s S%d E%d') % (job['title'], int(job['season']), int(job['episode'])) if job['media'] == 'episode' else job['title']


def _season_summary(jobs):
	done = [j for j in jobs if j['status'] == 'done']
	failed = sum(1 for j in jobs if j['status'] == 'failed')
	text = t('%d of %d downloaded') % (len(done), len(jobs))
	if failed:
		text += '  ·  ' + t('%d failed') % failed
	return text


def watched(jobs=None):
	"""{job id: watched epoch} for the downloads (jobs; all of them unless given) you watched."""
	from lumen import show
	ids = {str(j['tmdb_id']) for j in (status().get('jobs', []) if jobs is None else jobs) if j.get('tmdb_id')}
	marks = show.watched_all(ids) if ids else {}
	return {('movie:%s' % k[1]) if k[0] == 'movie' else ('episode:%s:%d:%d' % k[1:]): ts for k, ts in marks.items()}


def _titles(pairs):
	"""{(media, tmdb_id): details} as Lumen keeps them on disk, {} for a title it hasn't (no network: the lists must load
	fast)."""
	from lumen import lang, refresh
	meta = refresh.store().meta()
	keys = {p: (lang.key('%s:%s' % p, titled=True), '%s:%s' % p) for p in pairs}
	meta.load(k for names in keys.values() for k in names)
	return {p: next((meta.get(k)['d'] for k in names if meta.get(k)), {}) for p, names in keys.items()}


def _episodes(tmdb_id, season):
	"""{episode number: (name, TMDb still_path)} from the show page's season cache (fetched if missing)."""
	from lumen import show
	try:
		data = show.season_data(PROFILE, tmdb_id, season)
	except Exception:
		return {}
	return {e['episode_number']: (e.get('name') or '', e.get('still_path') or '') for e in data.get('episodes', [])}


def item_label(job, hold=None, seen=False):
	"""The Downloads page's status line for one download (the running one is replaced live by the skin); seen: a
	finished download you watched ('Watched  ·  3.4 GB  ·  Subtitles: …')."""
	status_ = job['status']
	size = int(job.get('size') or 0)
	if status_ == 'done':
		from lumen import subs
		e = subs.entry(job['id'])
		from lumen import keep
		if job['id'] in keep.waiting():
			return t('Converting to local library') + '  ·  ' + gb(size)
		text = (t('Watched  ·  %s') if seen else t('Downloaded  ·  %s')) % gb(size)
		return text + ('  ·  ' + subs.label(e) if e else '')
	if status_ == 'failed':
		return '[COLOR FFF87171]%s[/COLOR]  ·  %s' % (t('Failed'), job.get('error') or t('unknown error'))
	if status_ == 'queued':
		held = paused() if hold is None else hold
		label = progress_label(job) if held else t('Queued') if in_hours() else t('Waits for %02d:00') % hours()[0]
		done = int(job.get('done') or 0)
		if not held and done and size:
			label += '  ·  ' + t('%d%% done') % (100 * done // size)
		return label + ('  ·  %s' % gb(size) if size else '')
	return progress_label(job)


def page_groups():
	"""action=dl_groups: the Downloads tab's left column."""
	from urllib.parse import urlencode
	from lumen import cards
	items = []
	every = status().get('jobs', [])
	seen, found = watched(every), groups(every)
	titles = _titles([('tv', g['tmdb_id']) if g['media'] == 'tv' else ('movie', _order(g['jobs'])[0]['tmdb_id']) for g in found])
	for g in found:
		jobs = g['jobs']
		size = sum(int(j.get('size') or 0) for j in jobs if j['status'] == 'done')
		n_watched = sum(1 for j in jobs if j['status'] == 'done' and j['id'] in seen)
		if g['media'] == 'tv':
			m = titles['tv', g['tmdb_id']]
			title = m.get('title') or jobs[0]['title']
			label2 = t('Season %d  ·  %s') % (int(g['season']), _season_summary(jobs))
		else:
			m = titles['movie', _order(jobs)[0]['tmdb_id']]
			title = t('Movies')
			done = sum(1 for j in jobs if j['status'] == 'done')
			label2 = t('%d of %d downloaded') % (done, len(jobs))
		if size:
			label2 += '  ·  %s' % gb(size)
		if n_watched:
			label2 += '  ·  ' + t('%d watched') % n_watched
		items.append(cards.Card(title, cards.PLUGIN + urlencode({'action': 'dl_group_menu', 'group': g['key']}), {
			'label2': label2, 'group': g['key'], 'download': group_state(jobs), 'mark': group_state(jobs), 'poster': m.get('poster'), 'fanart': m.get('fanart')}))
	return items


def page_items(key):
	"""action=dl_items&group=: the Downloads tab's right column (one group's downloads)."""
	jobs = [j for j in status().get('jobs', []) if group_key(j) == key]
	items = job_cards(sorted(jobs, key=lambda j: int(j['episode'])) if key.startswith('tv:') else _order(jobs))
	for card in items[:1]:
		card.props['group'] = key  # the list tells by it whether it is the same one's downloads that are read again (Includes_Lumen.xml L_ReadAgain)
	return items


def _step(done, size):
	"""The picture of a bar this full, of those the skin has for every 2%."""
	return 'p%d' % (max(0, min(100, 100 * done // size)) // 2 * 2) if size else 'p0'


def job_cards(jobs, whole=False):
	"""The cards of these downloads. whole: of every group together, for the Library tab (mine.py): an episode says which show it is of, a card
	has what the page behind it shows (label2 is the year there, and status the download's line), and its menu does the whole group too."""
	from urllib.parse import urlencode
	from lumen import cards, sources, spoilers, subs
	es, hold, seen = subs.with_subtitles(), paused(), watched(jobs)
	titles = _titles({('tv' if j['media'] == 'episode' else 'movie', j['tmdb_id']) for j in jobs})
	episodes = {season: _episodes(*season) for season in {(j['tmdb_id'], j['season']) for j in jobs if j['media'] == 'episode'}}
	names = {j['id']: episodes[j['tmdb_id'], j['season']].get(int(j['episode']), ('', '')) for j in jobs if j['media'] == 'episode'}
	guard = bool(names) and spoilers.on()  # Hide episode spoilers: the episodes not watched yet get a blurred still
	blurred = spoilers.blurred([still for i, (_, still) in names.items() if still and i not in seen]) if guard else {}
	if whole:
		from lumen import bar, refresh, wrap
		look, stored = cards.Look(), {title: sources._item(m) for title, m in titles.items() if m}
		if not look.lite:
			bar.attach(stored.values(), os.path.join(PROFILE, 'bar'), refresh.log, wait=False)
	items = []
	for j in jobs:
		title = 'tv' if j['media'] == 'episode' else 'movie', j['tmdb_id']
		m = titles[title]
		size, done, over = int(j.get('size') or 0), int(j.get('done') or 0), j['status'] == 'done'
		state = 'downloading' if j['status'] == 'relink' else j['status']
		line = item_label(j, hold, j['id'] in seen)
		if j['media'] == 'episode':
			name, still_path = names[j['id']]
			if whole:
				label = t('%s S%d E%d') % (m.get('title') or j['title'], int(j['season']), int(j['episode']))
			else:
				label = 'E%d  ·  %s' % (int(j['episode']), name) if name else t('Episode %d') % int(j['episode'])
			# a blurred one can be missing, when it couldn't be made: the show's fanart
			thumb = (blurred.get(still_path, '') if guard and j['id'] not in seen else sources._img(sources.STILL, still_path)) or m.get('fanart')
		else:
			label = m.get('title') or j['title'] if whole else j['title'] + ('  (%s)' % m['year'] if m.get('year') else '')
			thumb = m.get('fanart') or m.get('poster')
		query, props = {'action': 'dl_menu', 'id': j['id']}, {
			'label2': line, 'thumb': thumb, 'id': j['id'], 'download': state, 'mark': state,
			'subs_es': '1' if over and j['id'] in es else '', 'subs_code': es.get(j['id'], '') if over else '',
			'watched': '1' if over and j['id'] in seen else '', 'step': _step(done, size)}
		if whole:
			query['whole'] = '1'
			props.update(cards.art(stored[title], look.lite) if m else {})
			props.update(
				label2=m.get('year'), status=line, short=_short(j, hold), thumb=thumb,
				genre=' / '.join(m.get('genres') or []), mins=round((m.get('duration') or 0) / 60) or '',
				plot=wrap.lines(look.plot(m.get('plot'), 'movie') if j['media'] == 'movie' else m.get('plot')),
				rating='%.1f' % m['rating'] if m.get('rating') else '', size=gb(size) if size else '')
		items.append(cards.Card(label, cards.PLUGIN + urlencode(query), props))
	return items


def _short(job, hold):
	"""A download in a word or two, for under its card (the running one is replaced live by the skin)."""
	if job['status'] == 'done':
		return gb(int(job.get('size') or 0))
	if job['status'] == 'failed':
		return t('Failed')
	size, done = int(job.get('size') or 0), int(job.get('done') or 0)
	if job['status'] in RUNNING:
		return '%d%%' % (100 * done // size) if size else t('Downloading')
	return t('Paused') if hold else t('Waiting')


def _after(message=None):
	if message:
		xbmcgui.Dialog().notification('Lumen', message, xbmcgui.NOTIFICATION_INFO, 2000, False)
	time.sleep(TICK_WAIT)
	bump()
	publish_page(force=True)


def item_menu(params):
	"""action=dl_menu&id=: what can be done with one download. whole=1: from a list that doesn't show the groups, so theirs is offered too, and
	pausing the downloads."""
	job = index().get(params.get('id'))
	if not job:
		return
	from lumen import keep, subs
	options = []  # (label, action, reload the page afterwards)
	if job['status'] == 'done':
		options.append((t('Play'), lambda: play({'id': job['id']}), False))
		options.append((t('Search online'), lambda: search_online(job), False))
		e = subs.entry(job['id'])
		if e and e['state'] in ('partial', 'none'):
			options.append((t('Find more subtitles'), lambda: (subs.retry({'id': job['id']}), _after()), False))
		if job['id'] in keep.waiting():
			options.append((t('Leave it as a download'), lambda: (keep.stop(job['id']), _after()), False))
		elif enabled():
			options.append((t('Convert to local library'), lambda: keep.ask([job]) and _after(), False))
		options.append((t('Delete download'), lambda: cancel({'id': job['id']}), True))
	elif job['status'] in RUNNING:
		options.append((t('Stop and discard'), lambda: cancel({'id': job['id']}), True))
	elif job['status'] == 'queued':
		options.append((t('Download next'), lambda: (send('front', id=job['id']), _after(t('Downloading it next'))), False))
		options.append((t('Remove from the queue'), lambda: cancel({'id': job['id']}), True))
	elif job['status'] == 'failed':
		options.append((t('Try again'), lambda: (send('retry', id=job['id']), _after(t('Retrying'))), False))
		options.append((t('Try again next'), lambda: (send('front', id=job['id']), _after(t('Retrying it next'))), False))
		options.append((t('Remove'), lambda: cancel({'id': job['id']}), True))
	if job['status'] != 'done':  # what becomes of it once it is downloaded
		if job['id'] in keep.waiting():
			options.append((t('Leave it as a download'), lambda: (keep.stop(job['id']), _after()), False))
		elif job['status'] in ACTIVE and enabled():
			options.append((t('Convert to local library'), lambda: keep.ask([job], 'now') and _after(), False))
	if params.get('whole'):
		key = group_key(job)
		if sum(group_key(j) == key for j in status().get('jobs', [])) > 1:
			options.append((t('The whole season…') if job['media'] == 'episode' else t('All the movies…'), lambda: group_menu({'group': key}), False))
		if job['status'] != 'done':
			options.append((t('Resume downloads') if paused() else t('Pause downloads'), pause_toggle, False))
	choice = xbmcgui.Dialog().select(short_name(job), [o[0] for o in options])
	if choice >= 0:
		options[choice][1]()
		if options[choice][2]:
			publish_page(force=True)


def group_menu(params):
	"""action=dl_group_menu&group=: actions on a whole season (or on all movies)."""
	key = params.get('group') or ''
	jobs = [j for j in status().get('jobs', []) if group_key(j) == key]
	if not jobs:
		return
	tv = key.startswith('tv:')
	title = t('%s  ·  Season %d') % (jobs[0]['title'], int(jobs[0]['season'])) if tv else t('Movies')
	waiting = [j for j in jobs if j['status'] in ('queued', 'failed')]
	active = [j for j in jobs if j['status'] in ACTIVE]
	from lumen import keep
	kept = keep.waiting()  # on their way to your library: they aren't to be deleted
	done = [j for j in jobs if j['status'] == 'done' and j['id'] not in kept]
	dialog = xbmcgui.Dialog()
	options = []
	if waiting:
		def first():
			for j in sorted(waiting, key=lambda j: int(j.get('episode') or 0), reverse=True):  # last first: ends in order
				send('front', id=j['id'])
			_after(t('Downloading these next'))
		options.append((t('Download these next'), first))
	if active:
		def stop():
			if dialog.yesno(t('Stop downloads'), t('Stop and discard the %d downloads still running or queued?[CR]Finished ones stay.') % len(active),
			                nolabel=t('Keep'), yeslabel=t('Stop')):
				for j in active:
					send('cancel', id=j['id'])
				_after()
		options.append((t('Stop the remaining %d') % len(active), stop))
	failed = [j for j in jobs if j['status'] == 'failed']
	if failed:
		def clear():
			for j in failed:
				send('cancel', id=j['id'])
			_after()
		options.append((t('Remove the %d failed') % len(failed), clear))
	if done and enabled():
		options.append((t('Convert %d to local library') % len(done), lambda: keep.ask(done) and _after()))
	seen = watched(done)
	old = [j for j in done if j['id'] in seen]
	if old:
		old_size = sum(int(j.get('size') or 0) for j in old)
		def delete_watched():
			text = t('Delete the %d watched episodes (%s) from the disk?[CR]Their subtitles go too.') if tv else \
				t('Delete the %d watched movies (%s) from the disk?[CR]Their subtitles go too.')
			if dialog.yesno(t('Delete watched'), text % (len(old), gb(old_size)), nolabel=t('Keep'), yeslabel=t('Delete')):
				for j in old:
					send('delete', id=j['id'])
				_after(t('Deleted'))
		options.append((t('Delete the %d watched (%s)') % (len(old), gb(old_size)), delete_watched))
	if done:
		size = sum(int(j.get('size') or 0) for j in done)
		def delete():
			text = t('Delete all %d downloaded episodes (%s) from the disk?') if tv else \
				t('Delete all %d downloaded movies (%s) from the disk?')
			if dialog.yesno(t('Delete downloads'), text % (len(done), gb(size)), nolabel=t('Keep'), yeslabel=t('Delete')):
				for j in done:
					send('delete', id=j['id'])
				_after(t('Deleted'))
		options.append((t('Delete the %d downloaded (%s)') % (len(done), gb(size)), delete))
	choice = dialog.select(title, [o[0] for o in options])
	if choice >= 0:
		options[choice][1]()


def pause_toggle(params=None):
	"""action=dl_pause: pause or resume every download."""
	was = paused()
	send('resume_all' if was else 'pause_all')
	_after(t('Downloads resumed') if was else t('Downloads paused'))


_page = {'sig': None}
_disk = {}  # {folder: the size of its disk}


def _full(root, free):
	"""How full the downloads' disk is, in percent; '' when its size isn't known."""
	if root not in _disk:
		try:
			_disk[root] = shutil.disk_usage(root).total
		except OSError:
			return ''
	return str(max(1, min(100, 100 * (_disk[root] - free) // _disk[root]))) if _disk[root] else ''


def publish_page(force=False):
	"""The Downloads tab's live lines and the running download's progress (Home properties); reloads its lists
	when a download changes state (Kodi keeps the cursor on the same item: item paths never change)."""
	from lumen import refresh
	home = xbmcgui.Window(10000)
	st = status()
	jobs = st.get('jobs', [])
	active = [j for j in jobs if j['status'] in RUNNING]
	running = active[0] if active else None
	waiting = sum(1 for j in jobs if j['status'] == 'queued')
	failed = sum(1 for j in jobs if j['status'] == 'failed')
	more = ('  ·  ' + t('%d more queued') % waiting) if waiting else ''
	if st.get('paused'):
		now = t('Downloads paused') + ('  ·  ' + t('%d waiting') % (waiting + (1 if running else 0)) if waiting or running else '')
	elif running:
		now = '%s  ·  %s%s' % (short_name(running), progress_label(running), more)
		if len(active) > 1:
			now = '%s  ·  %s%s' % (short_name(running), progress_label(running),
			                       '  ·  ' + t('%d more downloading') % (len(active) - 1)) + more
	elif waiting and not in_hours():
		now = t('Downloads wait for the download hours (%02d:00 to %02d:00)') % hours() + '  ·  ' + t('%d waiting') % waiting
	elif waiting:
		now = t('Starting the next download…')
	else:
		now = t('Nothing downloading') + ('  ·  ' + t('%d failed') % failed if failed else '')
	on_disk = sum(int(j.get('size') or 0) if j['status'] == 'done' else int(j.get('done') or 0) for j in jobs)
	free = int(st.get('free') or free_space())
	disk = t('Downloads use %s  ·  %s free') % (gb(on_disk), gb(free))
	if free < keep_free() + (5 << 30):
		disk += '  ·  [COLOR FFF59E0B]%s[/COLOR]' % (t('low on space: new downloads need %s free') % gb(keep_free()))
	home.setProperty('lumen.dl.page.now', now)
	home.setProperty('lumen.dl.page.disk', disk)
	home.setProperty('lumen.dl.page.free', t('%s free') % gb(free))
	full = _full(st.get('root') or paths.download_root(), free)
	home.setProperty('lumen.dl.page.full', full)
	home.setProperty('lumen.dl.page.step', _step(int(full), 100) if full else 'p0')
	home.setProperty('lumen.dl.page.paused', 'true' if st.get('paused') else '')
	home.setProperty('lumen.dl.page.queue', 'true' if st.get('paused') or waiting or running else '')
	size, done = int((running or {}).get('size') or 0), int((running or {}).get('done') or 0)
	home.setProperty('lumen.dl.active_id', running['id'] if running else '')
	home.setProperty('lumen.dl.active_label', progress_label(running) if running else '')
	home.setProperty('lumen.dl.active_step', _step(done, size))
	percent, speed = '%d%%' % (100 * done // size) if running and size else '', int((running or {}).get('speed') or 0)
	home.setProperty('lumen.dl.active_percent', percent)
	home.setProperty('lumen.dl.active_short', percent + ('  ·  %.0f MB/s' % (speed / 1048576.0) if speed and not running.get('error') else ''))
	from lumen import show
	sig = (refresh.downloads_signature(), show.watched_count())  # watched marks change after a play too
	if force or sig != _page['sig']:
		_page['sig'] = sig
		home.setProperty('lumen.dl.page_rev', '%d' % (time.time() * 10))
