"""Spanish subtitles for downloaded files, fetched once the file is on disk (action=subs&id=<job id>).

Uses the a4kSubtitles add-on's own provider code and the accounts already set up in it (OpenSubtitles, SubDL,
SubSource...), through its API entry point (a4kSubtitles/api.py). a4k normally describes the *playing* video; here
its two "what is playing" readers are swapped for the downloaded file, so it hashes the real file (OpenSubtitles'
exact-file match) and searches by its IMDb id, season and episode. Runs in its own plugin call: the swaps never
touch the service or a real playback.

a4k reports every Spanish variant as "Spanish", so each candidate is downloaded and classified by its text (Spain
Spanish uses vosotros / habéis / vuestro...). Kept, best first: Latin American (exact-file matches first), then
unknown, then Spain; up to WANT files, next to the video as Kodi 21 lists them separately:
    <video>.Latino 1.es.default.srt, <video>.Latino 2.es.srt, <video>.Spain 1.es.srt
(Kodi reads the tokens after the video's name from the right: flag, language, the rest is the shown name.)

OpenSubtitles' free accounts download 20 subtitles a day, so it is asked for at most OS_BUDGET per file.
A small marker (.<video>.lumen-subs.json) records the outcome so the service does not ask again too soon.
"""
import glob
import json
import os
import re
import shutil
import sys
import time

import xbmc
import xbmcvfs

from lumen import paths

A4K = 'service.subtitles.a4ksubtitles'
WANT = 4
TRIES = 8  # candidates downloaded at most per file
OS_BUDGET = {'opensubtitles': 2, 'opensubtitles_quick': 3}  # per file; the account's free plan: 20 a day
RETRY_AFTER = (6 * 3600, 24 * 3600, 3 * 24 * 3600)  # when nothing (or too little) was found: try again later

# words and forms only one of the two varieties uses in everyday dialogue (counted, then compared)
SPAIN = re.compile(r'\b(vosotr[oa]s|vuestr[oa]s?|os|sois|vais|\w+[áé]is|vale|coches?|m[oó]vil|conducir|gafas|zumo|piso|'
                   r'ordenador|gilipollas|joder|hostias?|cabread[oa]s?|t[ií][oa]s?|mola|guay)\b', re.I)
LATAM = re.compile(r'\b(ustedes|carros?|celular|manej(?:ar|a|o|as|é|ó)|ahorita|lentes|jugo|departamento|platicar|'
                   r'computadora|enojad[oa]s?|rentar|cuadras?|chamaco|plata|chévere)\b', re.I)
CLASSIFIER = 3  # bump when classify() changes: subtitles already fetched are re-sorted and renamed (no downloads)
SPAIN_HINT = re.compile(r'castellano|espa[nñ]a|\bspain\b|\bcast\b|\bspa\b', re.I)
LATAM_HINT = re.compile(r'latin|latam|\blat\b|latino|es[-_]?419|m[eé]xic|neutral', re.I)


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] subs: %s' % msg, level)


def marker_path(video):
	folder, name = os.path.split(video)
	return os.path.join(folder, '.%s.lumen-subs.json' % os.path.splitext(name)[0])


def read_marker(video):
	try:
		with open(marker_path(video)) as f:
			return json.load(f)
	except (OSError, ValueError):
		return None


def classify(text, name):
	"""'latam' | 'spain' | 'unknown' from the subtitle's words; the release name only breaks ties."""
	spain, latam = len(SPAIN.findall(text)), len(LATAM.findall(text))
	if spain >= 6 and spain >= 3 * max(latam, 1):
		return 'spain'
	if latam >= 2 and latam >= 2 * spain:
		return 'latam'
	if LATAM_HINT.search(name or '') and spain < 6:
		return 'latam'
	if SPAIN_HINT.search(name or '') and latam < 2:
		return 'spain'
	return 'unknown'


# --- subtitles already inside the file (MKV): its track list sits in the header ---------------------------------

def _vint(b, i, strip=True):
	first, n, mask = b[i], 1, 0x80
	while n <= 8 and not first & mask:
		n, mask = n + 1, mask >> 1
	v = first & (mask - 1) if strip else first
	for k in range(1, n):
		v = (v << 8) | b[i + k]
	return v, i + n


def _elements(b, i, end):
	while i < end:
		eid, j = _vint(b, i, strip=False)
		size, k = _vint(b, j)
		if size == (1 << (7 * (k - j))) - 1:  # unknown size
			size = end - k
		yield eid, k, min(k + size, end)
		i = k + size


def mkv_subtitle_tracks(path, limit=8 << 20):
	"""[{lang, ietf, name, forced}] for the subtitle tracks of an MKV (EBML: Segment > Tracks > TrackEntry);
	None when it is not an MKV or the track list is not in the first `limit` bytes."""
	try:
		with open(path, 'rb') as f:
			b = f.read(limit)
		if b[:4] != b'\x1a\x45\xdf\xa3':
			return None
		for eid, s, e in _elements(b, 0, len(b)):
			if eid != 0x18538067:  # Segment
				continue
			for eid2, s2, e2 in _elements(b, s, e):
				if eid2 == 0x1F43B675:  # a Cluster before any Tracks
					return None
				if eid2 != 0x1654AE6B:  # Tracks
					continue
				out = []
				for eid3, s3, e3 in _elements(b, s2, e2):
					if eid3 != 0xAE:  # TrackEntry
						continue
					t = {'type': 0, 'lang': 'eng', 'ietf': '', 'name': '', 'forced': 0}  # Matroska's default language
					for eid4, s4, e4 in _elements(b, s3, e3):
						v = b[s4:e4]
						if eid4 == 0x83:
							t['type'] = int.from_bytes(v, 'big')
						elif eid4 == 0x22B59C:
							t['lang'] = v.decode('ascii', 'replace').strip('\0').lower()
						elif eid4 == 0x22B59D:
							t['ietf'] = v.decode('ascii', 'replace').strip('\0')
						elif eid4 == 0x536E:
							t['name'] = v.decode('utf-8', 'replace')
						elif eid4 == 0x55AA:
							t['forced'] = int.from_bytes(v, 'big')
					if t['type'] == 17:
						out.append(t)
				return out
	except (OSError, IndexError):
		pass
	return None


def embedded_spanish(path):
	"""Kinds ('latam' | 'spain' | 'unknown') of the full (not forced) Spanish subtitle tracks inside the file."""
	kinds = []
	for t in mkv_subtitle_tracks(path) or []:
		ietf, name = t['ietf'].lower(), t['name']
		spanish = t['lang'] in ('spa', 'es', 'esp') or ietf.startswith('es') or re.search(r'espa[nñ]ol|spanish|latino|castellano', name, re.I)
		if not spanish or t['forced'] or re.search(r'forced|forzad', name, re.I):
			continue
		if ietf in ('es-419', 'es-mx', 'es-ar', 'es-co', 'es-us') or LATAM_HINT.search(name):
			kinds.append('latam')
		elif ietf == 'es-es' or SPAIN_HINT.search(name):
			kinds.append('spain')
		else:
			kinds.append('unknown')
	return kinds


def _decode(raw):
	for enc in ('utf-8-sig', 'cp1252', 'latin-1'):
		try:
			return raw.decode(enc), enc
		except UnicodeDecodeError:
			continue
	return raw.decode('utf-8', 'replace'), 'utf-8'


def _imdb_ids(profile, job):
	"""(movie or show IMDb id, episode name) from TMDb."""
	from lumen import show
	fetch = show._fetcher()
	if job['media'] == 'movie':
		data = show.cached(profile, 'movie_ids_%s' % job['tmdb_id'], 30 * 86400,
		                   lambda: fetch.tmdb('/movie/%s/external_ids' % job['tmdb_id']))
		return data.get('imdb_id') or '', ''
	data = show.cached(profile, 'show_ids_%s' % job['tmdb_id'], 30 * 86400,
	                   lambda: fetch.tmdb('/tv/%s/external_ids' % job['tmdb_id']))
	try:
		ep = show.cached(profile, 'episode_%s_%s_%s' % (job['tmdb_id'], job['season'], job['episode']), 7 * 86400,
		                 lambda: fetch.tmdb('/tv/%s/season/%s/episode/%s' % (job['tmdb_id'], job['season'], job['episode']),
		                                    language='en-US'))
		name = ep.get('name') or ''
	except Exception:
		name = ''
	return data.get('imdb_id') or '', name


def _a4k(video, meta):
	"""a4k's API object, with its readers of the playing video pointed at our file."""
	path = xbmcvfs.translatePath('special://home/addons/%s' % A4K)
	if not os.path.isdir(path):
		raise RuntimeError('a4kSubtitles is not installed')
	if path not in sys.path:
		sys.path.insert(0, path)
	from a4kSubtitles.api import A4kSubtitlesApi
	api = A4kSubtitlesApi({})  # no mocks: the real Kodi modules and a4k's own settings (accounts)
	core = api.core

	video_module = sys.modules['a4kSubtitles.lib.video']

	class Player(object):
		def getPlayingFile(self):
			return video
	real_xbmc = video_module.xbmc

	class Xbmc(object):  # what a4k's video module sees as xbmc: the real one, but "playing" our file
		def __getattr__(self, name):
			return getattr(real_xbmc, name)
	fake = Xbmc()
	fake.Player = Player
	video_module.xbmc = fake
	# a4k copies a downloaded subtitle next to the *playing* file: never here
	setattr(sys.modules['a4kSubtitles.download'], '__copy_sub_local', lambda core, path: None)
	return api, core


def describe(profile, job, filename):
	"""What a4k searches by, for job {media, tmdb_id, season, episode, title, year} and the video's file name
	(release name): its IMDb id from TMDb, and the episode's English name."""
	imdb, episode_name = _imdb_ids(profile, job)
	if not imdb:
		raise RuntimeError('no IMDb id on TMDb')
	is_episode = job['media'] == 'episode'
	return {
		'year': str(job.get('year') or ''), 'season': str(job['season']) if is_episode else '',
		'episode': str(job['episode']) if is_episode else '', 'tvshow': job.get('title', '') if is_episode else '',
		'title': episode_name if is_episode else job.get('title', ''), 'imdb_id': imdb, 'tv_show_imdb_id': imdb,
		'tvshow_year': '', 'filename': filename, 'filename_without_ext': os.path.splitext(filename)[0]}

def search_api(video, meta_values):
	"""a4k's API object for `video`, described by meta_values (year, season, episode, tvshow, title, imdb_id,
	tv_show_imdb_id, tvshow_year, filename, filename_without_ext) instead of what Kodi says is playing."""
	api, core = _a4k(video, None)
	from a4kSubtitles.lib.utils import DictAsObject
	meta = DictAsObject(meta_values)
	setattr(sys.modules['a4kSubtitles.lib.video'], '__get_basic_info', lambda core: meta)
	api.lumen_meta = meta_values
	return api


EPISODE_CODE = re.compile(r'(?i)\bs(\d{1,2})[ ._-]?e(\d{1,3})\b|\b(\d{1,2})x(\d{2,3})\b')


def other_episode(name, season, episode):
	"""Does the result's name say another episode (S03E02 when S03E01 is wanted)? Season packs say none."""
	m = EPISODE_CODE.search(name or '')
	if not m or not season or not episode:
		return False
	s, e = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
	return (int(s), int(e)) != (int(season), int(episode))


def spanish_rows(api, tag):
	"""a4k's Spanish results for the right episode, best first as a4k sorted them (exact-file matches lead)."""
	rows = api.search({'languages': 'Spanish', 'preferredlanguage': 'Spanish'}) or []
	rows = [r for r in rows if (r.get('lang') or '').lower().startswith('spanish')]
	meta = getattr(api, 'lumen_meta', {}) or {}
	wrong = [r for r in rows if other_episode(r.get('name'), meta.get('season'), meta.get('episode'))]
	rows = [r for r in rows if r not in wrong]
	log('%s: %d Spanish results (%s)%s' % (tag, len(rows), ', '.join(sorted(set(r['service_name'] for r in rows))),
	                                       ', %d for other episodes left out' % len(wrong) if wrong else ''))
	return rows


def download(api, row, tag, seen=None):
	"""One a4k result downloaded and read: {kind, sync, text, ext, service, name}, or None (failed, not a subtitle,
	or a duplicate of one in `seen`)."""
	try:
		path = api.download(row)
	except Exception as e:
		log('%s: download from %s failed: %s' % (tag, row['service_name'], e), xbmc.LOGWARNING)
		return None
	if not path or not os.path.exists(path):
		log('%s: %s gave no file' % (tag, row['service_name']), xbmc.LOGWARNING)
		return None
	with open(path, 'rb') as f:
		raw = f.read()
	text, _ = _decode(raw)
	if len(text) < 2000 or text.strip()[:1] in ('<', '{'):  # an error page or an empty file
		log('%s: %s gave no subtitle (%d chars: %r)' % (tag, row['service_name'], len(text), text[:60]), xbmc.LOGWARNING)
		return None
	if seen is not None:
		digest = hash(re.sub(r'\s+', '', text)[:20000])
		if digest in seen:
			log('%s: %s gave a duplicate' % (tag, row['service_name']))
			return None
		seen.add(digest)
	ext = os.path.splitext(path)[1].lower() or '.srt'
	return {'kind': classify(text, row.get('name')), 'sync': row.get('sync') == 'true', 'text': text,
	        'ext': ext if ext in ('.srt', '.ass', '.ssa', '.sub', '.vtt') else '.srt',
	        'service': row['service_name'], 'name': row.get('name') or ''}


def gather(api, rows, want, tag, tries=TRIES):
	"""Download rows until `want` of the preferred Spanish are kept (or `tries` downloads); best first.
	OpenSubtitles' small daily quota goes to its synced rows and to rows whose name says the preferred variant."""
	hint = SPAIN_HINT if preferred() == 'spain' else LATAM_HINT
	rows = sorted(rows, key=lambda r: (r.get('sync') != 'true', not hint.search(r.get('name') or '')))
	kept, seen, os_used, tried = [], set(), {}, 0
	for row in rows:
		if tried >= tries or sum(1 for k in kept if k['kind'] == preferred()) >= want:
			break
		if row['service_name'].startswith('opensubtitles'):  # account and account-free modes: both have daily limits
			if os_used.get(row['service_name'], 0) >= OS_BUDGET.get(row['service_name'], 2):
				continue
			os_used[row['service_name']] = os_used.get(row['service_name'], 0) + 1
		tried += 1
		got = download(api, row, tag, seen)
		if got:
			kept.append(got)
	order = rank()
	kept.sort(key=lambda k: (order[k['kind']], not k['sync']))
	return kept


def fetch(profile, job, video):
	"""Search, download, classify, keep the best WANT minus the Spanish tracks already inside the file. Returns the
	number of Spanish subtitles available (inside + written)."""
	inside = embedded_spanish(video)
	want = WANT - len(inside)
	if inside:
		log('%s: %d Spanish track(s) inside the file (%s)' % (job['id'], len(inside), ', '.join(inside)))
	if want <= 0:
		return inside, write(video, [])
	api = search_api(video, describe(profile, job, os.path.basename(video)))
	rows = spanish_rows(api, job['id'])
	kept = gather(api, rows, want, job['id'])
	kept = kept[:want]
	details = write(video, kept, first_default=not any(k == preferred() for k in inside))
	log('%s: kept %s' % (job['id'], ', '.join('%s%s/%s' % (k['kind'], '*' if k['sync'] else '', k['service']) for k in kept) or 'none'))
	return inside, details


def write(video, kept, first_default=True):
	"""Replace the subtitles Lumen wrote earlier for this video with `kept` (UTF-8). Returns their details:
	[{file, kind, sync, service}]."""
	base = os.path.splitext(video)[0]
	for old in (read_marker(video) or {}).get('files', []):
		try:
			os.remove(os.path.join(os.path.dirname(video), old))
		except OSError:
			pass
	details, counts = [], {}
	label = {'latam': 'Latino', 'unknown': 'Spanish', 'spain': 'Spain'}
	for i, k in enumerate(kept):
		counts[k['kind']] = counts.get(k['kind'], 0) + 1
		name = '%s %d%s' % (label[k['kind']], counts[k['kind']], ' synced' if k['sync'] else '')
		path = '%s.%s.es%s%s' % (base, name, '.default' if i == 0 and first_default else '', k['ext'])
		with open(path + '.tmp', 'w', encoding='utf-8') as f:
			f.write(k['text'])
		os.replace(path + '.tmp', path)
		details.append({'file': os.path.basename(path), 'kind': k['kind'], 'sync': k['sync'], 'service': k.get('service', '')})
	return details


def save_marker(video, marker):
	with open(marker_path(video) + '.tmp', 'w') as f:
		json.dump(marker, f)
	os.replace(marker_path(video) + '.tmp', marker_path(video))


def run(params, profile):
	"""action=subs&id=<job id>: fetch subtitles for a finished download; records the outcome in its marker:
	{time, tries, count (Spanish subtitles available, built-in included), files, subs: [{file, kind, sync, service}],
	 inside: [kinds of the built-in Spanish tracks], error, classifier}."""
	from lumen import downloads
	job = downloads.index().get(params.get('id'))
	if not job or job.get('status') != 'done':
		return
	video = downloads.local_path(job)
	if not os.path.exists(video):
		return
	old = read_marker(video) or {}
	error = ''
	try:
		inside, details = fetch(profile, job, video)
	except Exception as e:
		import traceback
		log('%s failed: %s\n%s' % (job['id'], e, traceback.format_exc()), xbmc.LOGWARNING)
		error, inside, details = str(e), old.get('inside', []), old.get('subs', [])
	save_marker(video, {'time': int(time.time()), 'tries': old.get('tries', 0) + 1, 'count': len(inside) + len(details),
	                    'files': [d['file'] for d in details], 'subs': details, 'inside': inside, 'error': error,
	                    'classifier': CLASSIFIER})


def retry(params):
	"""action=subs_retry&id=<job id>: look for more subtitles now (the service picks it up within seconds)."""
	from lumen import downloads
	import xbmcgui
	job = downloads.index().get(params.get('id'))
	if not job or job.get('status') != 'done':
		return
	video = downloads.local_path(job)
	marker = read_marker(video) or {}
	marker['force'] = True
	save_marker(video, marker)
	from lumen.lang import t
	xbmcgui.Dialog().notification('Lumen', t('Looking for more subtitles'), xbmcgui.NOTIFICATION_INFO, 2500, False)


def _kind_of(name):
	return 'latam' if '.Latino ' in name else 'spain' if '.Spain ' in name else 'unknown'


def reclassify(video):
	"""Re-sort and rename the subtitles Lumen fetched earlier with the current classify(), and record their details
	and the built-in tracks in the marker (no downloads)."""
	marker = read_marker(video)
	folder = os.path.dirname(video)
	services = {d['file']: d.get('service', '') for d in marker.get('subs', [])}
	kept = []
	for name in marker.get('files', []):
		path = os.path.join(folder, name)
		try:
			with open(path, encoding='utf-8') as f:
				text = f.read()
		except OSError:
			continue
		kept.append({'kind': classify(text, ''), 'sync': ' synced.' in name, 'text': text,
		             'ext': os.path.splitext(name)[1] or '.srt', 'service': services.get(name, '')})
	order = rank()
	kept.sort(key=lambda k: (order[k['kind']], not k['sync']))
	inside = embedded_spanish(video)
	details = write(video, kept, first_default=not any(k == preferred() for k in inside))
	marker.update(files=[d['file'] for d in details], subs=details, inside=inside, count=len(inside) + len(details),
	              classifier=CLASSIFIER)
	save_marker(video, marker)
	log('%s: re-sorted: %s' % (os.path.basename(video), ', '.join(d['file'] for d in details)))


def due(video):
	"""Should the service fetch subtitles for this file now?"""
	marker = read_marker(video)
	if not marker or marker.get('force'):
		return True
	if marker.get('count', 0) >= WANT:
		return False
	tries = marker.get('tries', 1)
	if tries > len(RETRY_AFTER):
		return False
	return time.time() - marker.get('time', 0) >= RETRY_AFTER[tries - 1]


# --- registry: one list of every downloaded file's subtitle state, derived from the markers by the service --------

REGISTRY = os.path.join(paths.DL, 'subs.json')


def _entry(job, video, running):
	"""{state: waiting | searching | done | partial | none, subs, inside, count, next_try, error}"""
	marker = read_marker(video)
	if running:
		state = 'searching'
	elif not marker or marker.get('force'):
		state = 'waiting'
	elif marker.get('count', 0) >= WANT:
		state = 'done'
	else:
		state = 'partial' if marker.get('count', 0) else 'none'
	marker = marker or {}
	subs = marker.get('subs') or [{'file': f, 'kind': _kind_of(f), 'sync': ' synced.' in f, 'service': ''}
	                              for f in marker.get('files', [])]
	tries = marker.get('tries', 0)
	next_try = None
	if state in ('partial', 'none') and tries <= len(RETRY_AFTER):
		next_try = marker.get('time', 0) + RETRY_AFTER[tries - 1]
	return {'id': job['id'], 'state': state, 'subs': subs, 'inside': marker.get('inside', []),
	        'count': marker.get('count', 0), 'next_try': next_try, 'error': marker.get('error', ''),
	        'updated': marker.get('time')}


def build_registry(jobs):
	entries = []
	for job in jobs:
		if job.get('status') != 'done':
			continue
		video = os.path.join(paths.DOWNLOADS, job['dest'])
		if os.path.exists(video):
			entries.append(_entry(job, video, _running['id'] == job['id']))
	data = json.dumps({'entries': entries}, sort_keys=True)
	try:
		with open(REGISTRY) as f:
			if f.read() == data:
				return
	except OSError:
		pass
	with open(REGISTRY + '.tmp', 'w') as f:
		f.write(data)
	os.replace(REGISTRY + '.tmp', REGISTRY)


def with_spanish():
	"""Job ids whose file has at least one Spanish subtitle (fetched or built in): the cards' ES chip."""
	try:
		with open(REGISTRY) as f:
			return {e['id'] for e in json.load(f).get('entries', []) if e.get('subs') or e.get('inside')}
	except (OSError, ValueError):
		return set()


def entry(job_id):
	try:
		with open(REGISTRY) as f:
			return next((e for e in json.load(f).get('entries', []) if e['id'] == job_id), None)
	except (OSError, ValueError):
		return None


def _when(ts):
	from lumen.lang import t
	left = ts - time.time()
	if left < 3600:
		return t('within the hour')
	if left < 20 * 3600:
		return t('in %d h') % round(left / 3600.0)
	if left < 36 * 3600:
		return t('tomorrow')
	return t('in %d days') % round(left / 86400.0)


def label(e):
	"""One line for the info pages, e.g. 'Spanish subtitles: 2 Latino · 1 Spain · 1 built-in'."""
	from lumen.lang import t
	if not e:
		return ''
	if e['state'] == 'waiting':
		return t('Spanish subtitles: queued')
	if e['state'] == 'searching':
		return t('Spanish subtitles: searching…')
	names = {'latam': t('%d Latino'), 'spain': t('%d Spain'), 'unknown': t('%d Spanish')}
	parts = []
	for kind in ('latam', 'unknown', 'spain'):
		n = sum(1 for d in e['subs'] if d['kind'] == kind)
		if n:
			parts.append(names[kind] % n)
	if e['inside']:
		parts.append(t('1 built-in') if len(e['inside']) == 1 else t('%d built-in') % len(e['inside']))
	if not parts:
		text = t('No Spanish subtitles found')
		return text + ('  ·  ' + t('trying again %s') % _when(e['next_try']) if e['next_try'] else '')
	text = t('Spanish subtitles: %s') % '  ·  '.join(parts)
	if e['state'] == 'partial' and e['next_try']:
		text += '  ·  ' + t('more %s') % _when(e['next_try'])
	return text


_running = {'id': None, 'video': None, 'since': 0}
_hard_failures = {}


def preferred():
	"""Settings > Playback > Preferred Spanish (streams and downloads): 'latam' (default) or 'spain'."""
	from lumen import config
	return 'spain' if config.skin_bool('lumen_subs_spain') else 'latam'


def rank():
	return {'spain': 0, 'unknown': 1, 'latam': 2} if preferred() == 'spain' else {'latam': 0, 'unknown': 1, 'spain': 2}


def enabled():
	"""Settings > Downloads: fetch Spanish subtitles for finished downloads (on unless switched off; only with
	Kodi in Spanish)."""
	from lumen import config, lang
	return lang.spanish() and not config.skin_bool('lumen_subs_off')


def service_tick(playing):
	"""Called by the service every loop: subtitles for one finished download at a time, never while playing (the
	next starts as soon as the running one wrote its marker, or after 5 minutes without one); then the registry."""
	from lumen import downloads
	jobs = downloads.status().get('jobs', [])
	try:
		if enabled():
			_tick(jobs, playing)
	finally:
		build_registry(jobs)


def _tick(jobs, playing):
	if playing:
		return
	if _running['id']:
		marker = read_marker(_running['video']) or {}
		if marker.get('time', 0) >= _running['since'] - 1:
			_running['id'] = None
		elif time.time() - _running['since'] < 300:
			return
		else:  # the plugin call died before writing its marker
			_hard_failures[_running['id']] = _hard_failures.get(_running['id'], 0) + 1
			log('%s: no result after 5 minutes' % _running['id'], xbmc.LOGWARNING)
			_running['id'] = None
	for job in jobs:
		if job.get('status') != 'done' or _hard_failures.get(job['id'], 0) >= 2:
			continue
		video = os.path.join(paths.DOWNLOADS, job['dest'])
		if not os.path.exists(video):
			continue
		marker = read_marker(video)
		if marker and not marker.get('force') and marker.get('classifier', 1) < CLASSIFIER:
			try:
				reclassify(video)
			except Exception as e:
				log('%s: re-sort failed: %s' % (job['id'], e), xbmc.LOGWARNING)
			continue
		if due(video):
			_running.update(id=job['id'], video=video, since=time.time())
			xbmc.executebuiltin('RunPlugin(plugin://plugin.video.lumen/?action=subs&id=%s)' % job['id'])
			return
