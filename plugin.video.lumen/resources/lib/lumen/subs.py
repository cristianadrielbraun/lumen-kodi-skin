"""Subtitles for downloaded files, fetched once the file is on disk (action=subs&id=<job id>), in the subtitle language
(sublang.py: Settings > Subtitles > Preferred language).

Searches Lumen's subtitle sites (subsites.py: OpenSubtitles, SubDL, Subsource) by the file's IMDb id, season and
episode, and OpenSubtitles' hash of the file (exact-file matches). OpenSubtitles with your account goes through
a4kSubtitles' own code until Lumen has an app key for it (a4k_api(): a4k normally describes the *playing* video; its
two "what is playing" readers are swapped for our file). Runs in its own plugin call.

Spanish: most sites report every variant as "Spanish", so each candidate is downloaded and classified by its text
(Spain Spanish uses vosotros / habéis / vuestro...); what a site says (Subsource's Latin American Spanish, es-419 in
a SubDL file name) decides when the text doesn't. Kept, best first: the preferred variant (exact-file matches first), then
unknown, then the other; up to WANT files, next to the video as Kodi 21 lists them separately:
    <video>.Latino 1.es.default.srt, <video>.Latino 2.es.srt, <video>.Spain 1.es.srt
Any other language: one kind, best first as a4k sorted them: <video>.French 1.fr.default.srt...
(Kodi reads the tokens after the video's name from the right: flag, language, the rest is the shown name.)

OpenSubtitles' free accounts download 20 subtitles a day, so it is asked for at most OS_BUDGET per file.
A small marker per language (.<video>.lumen-subs.json for Spanish, .<video>.lumen-subs.<code>.json for the others)
records the outcome so the service does not ask again too soon; another language's subtitles stay where they are.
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

from lumen import paths, sublang
from lumen.sublang import LATAM_HINT, SPAIN_HINT  # noqa: F401 (other modules import them from here)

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
# Portuguese: Brazil's and Portugal's forms (the progressive "estou fazendo" / "estou a fazer"; ô/ê or ó/é before m or
# n: econômico / económico, gênero / género; words only one uses)
BRAZIL = re.compile(r'\b(?:estou|está|estava|estamos|estão|estavam|esteve|ficou|fica|fico|vou|vai|vamos|continua|continuo|'
                    r'anda|andava)\s+\w+[aeiô]ndo\b|\b\w*[êô][mn][aeiouí]\w*|\b(?:ônibus|trem|celular|geladeira|banheiro|'
                    r'xícara|sorvete|suco|cadê|garot[oa]s?|moleque|bebês?|vocês?|né)\b', re.I)
PORTUGAL = re.compile(r'\b(?:estou|está|estás|estava|estavas|estamos|estão|estavam|esteve|ficou|fica|fico|continua|'
                      r'continuo|anda|andava)\s+a\s+\w+[aei]r\b|\b\w*[éó][mn][aeiouí]\w*|\b(?:comboio|telemóvel|'
                      r'frigorífico|autocarro|chávena|sumo|miúd[oa]s?|raparigas?|fixe|facto|contacto|exacto|actor|acção|'
                      r'direcção|óptimo|objectivo|projecto|pequeno-almoço|bebés?|estás|tens|podes|queres|sabes|vens|fazes)\b', re.I)
# Chinese: common characters written differently in Simplified and Traditional (这 / 這, 们 / 們...)
HANS = re.compile('[这们个说时为会来对国没还么过发现开问让东车门见长头话爱无样种电动实应当听进点关经给记谁吗认识请谢钱买卖难边'
                  '远将从气马鸡乐欢亲鱼学写总带万与云爷妈觉战杀枪张闻际业体处务华报声变结极坏够层岁]')
HANT = re.compile('[這們個說時為會來對國沒還麼過發現開問讓東車門見長頭話愛無樣種電動實應當聽進點關經給記誰嗎認識請謝錢買賣難邊'
                  '遠將從氣馬雞樂歡親魚學寫總帶萬與雲爺媽覺戰殺槍張聞際業體處務華報聲變結極壞夠層歲]')
CJK = re.compile('[一-鿿]')
CLASSIFIER = 4  # bump when classify() changes: subtitles already fetched are re-sorted and renamed (no downloads)


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] subs: %s' % msg, level)


def _lang(lang=None):
	return lang or sublang.current() or sublang.make(sublang.DEFAULT)


def marker_path(video, lang=None):
	folder, name = os.path.split(video)
	code = _lang(lang)['file']
	return os.path.join(folder, '.%s.lumen-subs%s.json' % (os.path.splitext(name)[0], '' if code == 'es' else '.' + code))


def read_marker(video, lang=None):
	try:
		with open(marker_path(video, lang)) as f:
			return json.load(f)
	except (OSError, ValueError):
		return None


def classify(text, name, lang=None):
	"""Which variant a subtitle is from its text ('latam' | 'spain', 'br' | 'pt', 'hans' | 'hant'); the release name
	only breaks ties. 'unknown' when it can't tell, and for a language with one variant."""
	lang = _lang(lang)
	family = lang.get('family')
	if family == 'Spanish':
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
	if family == 'Portuguese':
		(a, b), least, ratio = (len(BRAZIL.findall(text)), len(PORTUGAL.findall(text))), 8, 3
	elif family == 'Chinese':
		(a, b), least, ratio = (len(HANS.findall(text)), len(HANT.findall(text))), 20, 4
	else:
		return 'unknown'
	first, second = sublang.FAMILIES[family]['kinds']
	if a >= least and a >= ratio * max(b, 1):
		return first
	if b >= least and b >= ratio * max(a, 1):
		return second
	hints = sublang.FAMILIES[family]['hint']
	if hints[first].search(name or '') and b < least:
		return first
	if hints[second].search(name or '') and a < least:
		return second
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


def embedded(path, lang=None):
	"""Kinds ('latam' | 'spain' | 'unknown') of the full (not forced) subtitle tracks in the subtitle language inside
	the file."""
	lang = _lang(lang)
	kinds = []
	for t in mkv_subtitle_tracks(path) or []:
		ietf, name = t['ietf'].lower(), t['name']
		if not (sublang.matches(ietf, name, lang) or sublang.matches(t['lang'], '', lang)):
			continue
		if t['forced'] or re.search(r'forced|forzad', name, re.I):
			continue
		kinds.append(sublang.kind(ietf, name, lang))
	return kinds


def _decode(raw, lang=None):
	"""(text, encoding) of a subtitle file: UTF-8; Chinese ones may be GB (Simplified) or Big5 (Traditional): the
	one that gives the most Chinese characters; else Western."""
	try:
		return raw.decode('utf-8-sig'), 'utf-8-sig'
	except UnicodeDecodeError:
		pass
	if (lang or {}).get('family') == 'Chinese':
		best = None
		for enc in ('gb18030', 'big5hkscs'):
			try:
				text = raw.decode(enc)
			except UnicodeDecodeError:
				continue
			score = len(HANS.findall(text)) + len(HANT.findall(text)) + len(CJK.findall(text)) // 10
			if best is None or score > best[0]:
				best = (score, text, enc)
		if best:
			return best[1], best[2]
	for enc in ('cp1252', 'latin-1'):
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


def a4k_api(video, meta_values, only=None):
	"""a4kSubtitles' API object for `video`, described by meta_values (year, season, episode, tvshow, title, imdb_id,
	tv_show_imdb_id, tvshow_year, filename, filename_without_ext) instead of what Kodi says is playing. only: the a4k
	services to search (the others are switched off for this call)."""
	api, core = _a4k(video, None)
	from a4kSubtitles.lib.utils import DictAsObject
	meta = DictAsObject(meta_values)
	setattr(sys.modules['a4kSubtitles.lib.video'], '__get_basic_info', lambda core: meta)
	if only:
		kodi = core.kodi
		real = getattr(kodi, '_lumen_real_bool', None) or kodi.get_bool_setting
		kodi._lumen_real_bool = real

		def get_bool_setting(*args):
			if len(args) == 2 and args[1] == 'enabled' and args[0] not in only:
				return False
			return real(*args)
		kodi.get_bool_setting = get_bool_setting
	api.lumen_meta = meta_values
	return api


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
	"""The search for `video`, described by meta_values (describe()): Lumen's subtitle sites (subsites.Engine)."""
	from lumen import subsites
	return subsites.Engine(video, meta_values)


EPISODE_CODE = re.compile(r'(?i)\bs(\d{1,2})[ ._-]?e(\d{1,3})\b|\b(\d{1,2})x(\d{2,3})\b')


def other_episode(name, season, episode):
	"""Does the result's name say another episode (S03E02 when S03E01 is wanted)? Season packs say none."""
	m = EPISODE_CODE.search(name or '')
	if not m or not season or not episode:
		return False
	s, e = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
	return (int(s), int(e)) != (int(season), int(episode))


def a4k_name(lang):
	"""The language as a4k names it: its iso639 library's name, found by code ('lv' -> 'Latvian'; by Kodi's name
	'Latvian, Lettish' or even 'Greek' it finds nothing, and a4k splits its language list at commas). Call after
	search_api() (a4k's modules on the path)."""
	if lang['name'] in ('Spanish', 'Portuguese (Brazil)'):  # a4k's own special case for the Brazilian one
		return lang['name']
	try:
		from a4kSubtitles.lib.utils import get_lang_id
		for code in [lang['iso1']] + sorted(c for c in lang['codes'] if len(c) == 3):
			found = code and get_lang_id(code, xbmc.ENGLISH_NAME)
			if found:
				return found
	except Exception as e:
		log('a4k has no name for %s: %s' % (lang['name'], e), xbmc.LOGWARNING)
	return re.split(r'[,;]', lang['name'])[0].strip()


def language_rows(api, tag, lang=None):
	"""a4k's results in the subtitle language for the right episode, best first as a4k sorted them (exact-file
	matches lead)."""
	lang = _lang(lang)
	from lumen import subsites
	if isinstance(api, subsites.Engine):
		name = lang['name']
		rows = api.search(lang)
	else:  # a4k's API
		name = a4k_name(lang)
		rows = api.search({'languages': name, 'preferredlanguage': name}) or []
		same = (lambda l: l.startswith('spanish')) if name == 'Spanish' else (lambda l: l == name.lower())
		rows = [r for r in rows if same((r.get('lang') or '').lower())]
	meta = getattr(api, 'lumen_meta', {}) or {}
	wrong = [r for r in rows if other_episode(r.get('name'), meta.get('season'), meta.get('episode'))]
	rows = [r for r in rows if r not in wrong]
	log('%s: %d %s results (%s)%s' % (tag, len(rows), name, ', '.join(sorted(set(r['service_name'] for r in rows))),
	                                       ', %d for other episodes left out' % len(wrong) if wrong else ''))
	return rows


def download(api, row, tag, seen=None, lang=None):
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
	text, _ = _decode(raw, lang)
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
	kind = classify(text, row.get('name'), lang)
	said = row.get('variant') or row.get('tagged')  # the site's data, else a language code in the file name
	if kind == 'unknown' and said and said != 'unknown':  # (subsites.py)
		kind = said
	return {'kind': kind, 'sync': row.get('sync') == 'true', 'text': text,
	        'ext': ext if ext in ('.srt', '.ass', '.ssa', '.sub', '.vtt') else '.srt',
	        'service': row['service_name'], 'name': row.get('name') or ''}


def gather(api, rows, want, tag, tries=TRIES, lang=None):
	"""Download rows until `want` of the preferred kind are kept (or `tries` downloads); best first.
	OpenSubtitles' small daily quota goes to its synced rows and to rows whose name says the preferred Spanish."""
	lang = _lang(lang)
	hint = sublang.hint(lang)
	first = preferred(lang)
	rows = sorted(rows, key=lambda r: (r.get('sync') != 'true', not (r.get('variant') == first or
	                                                                 (hint and hint.search(r.get('name') or '')))))
	kept, seen, os_used, tried = [], set(), {}, 0
	for row in rows:
		if tried >= tries or sum(1 for k in kept if k['kind'] == preferred(lang)) >= want:
			break
		if row['service_name'].startswith('opensubtitles'):  # account and account-free modes: both have daily limits
			if os_used.get(row['service_name'], 0) >= OS_BUDGET.get(row['service_name'], 2):
				continue
			os_used[row['service_name']] = os_used.get(row['service_name'], 0) + 1
		tried += 1
		got = download(api, row, tag, seen, lang)
		if got:
			kept.append(got)
	order = rank(lang)
	kept.sort(key=lambda k: (order[k['kind']], not k['sync']))
	return kept


def fetch(profile, job, video, lang=None):
	"""Search, download, classify, keep the best WANT minus the tracks in the subtitle language already inside the
	file. Returns (kinds inside, details of the files written)."""
	lang = _lang(lang)
	inside = embedded(video, lang)
	want = WANT - len(inside)
	if inside:
		log('%s: %d %s track(s) inside the file (%s)' % (job['id'], len(inside), lang['name'], ', '.join(inside)))
	if want <= 0:
		return inside, write(video, [], lang=lang)
	api = search_api(video, describe(profile, job, os.path.basename(video)))
	rows = language_rows(api, job['id'], lang)
	kept = gather(api, rows, want, job['id'], lang=lang)
	kept = kept[:want]
	details = write(video, kept, first_default=not any(k == preferred(lang) for k in inside), lang=lang)
	log('%s: kept %s' % (job['id'], ', '.join('%s%s/%s' % (k['kind'], '*' if k['sync'] else '', k['service']) for k in kept) or 'none'))
	return inside, details


def write(video, kept, first_default=True, lang=None):
	"""Replace the subtitles Lumen wrote earlier for this video, in this language, with `kept` (UTF-8). Returns their
	details: [{file, kind, sync, service}]."""
	lang = _lang(lang)
	base = os.path.splitext(video)[0]
	for old in (read_marker(video, lang) or {}).get('files', []):
		try:
			os.remove(os.path.join(os.path.dirname(video), old))
		except OSError:
			pass
	details, counts = [], {}
	for i, k in enumerate(kept):
		counts[k['kind']] = counts.get(k['kind'], 0) + 1  # "Latino 1", "Brasil 1", "Simplified 1" (sublang.FAMILIES)
		name = '%s %d%s' % (sublang.kind_word(k['kind'], lang), counts[k['kind']], ' synced' if k['sync'] else '')
		name = re.sub(r'[\\/:*?"<>|.]', ' ', name)
		path = '%s.%s.%s%s%s' % (base, name, sublang.kind_file(k['kind'], lang), '.default' if i == 0 and first_default else '',
		                          k['ext'])
		with open(path + '.tmp', 'w', encoding='utf-8') as f:
			f.write(k['text'])
		os.replace(path + '.tmp', path)
		details.append({'file': os.path.basename(path), 'kind': k['kind'], 'sync': k['sync'], 'service': k.get('service', '')})
	return details


def save_marker(video, marker, lang=None):
	path = marker_path(video, lang)
	with open(path + '.tmp', 'w') as f:
		json.dump(marker, f)
	os.replace(path + '.tmp', path)


def run(params, profile):
	"""action=subs&id=<job id>: fetch subtitles for a finished download; records the outcome in its marker:
	{time, tries, count (subtitles in the language available, built-in included), files, subs: [{file, kind, sync,
	 service}], inside: [kinds of the built-in tracks in the language], error, classifier, lang}."""
	from lumen import downloads
	job = downloads.index().get(params.get('id'))
	if not job or job.get('status') != 'done':
		return
	video = downloads.local_path(job)
	if not os.path.exists(video):
		return
	sublang.use(job)  # Kodi's Original language: this title's
	if not sublang.current():
		return
	lang = _lang()
	old = read_marker(video, lang) or {}
	error = ''
	try:
		inside, details = fetch(profile, job, video, lang)
	except Exception as e:
		import traceback
		log('%s failed: %s\n%s' % (job['id'], e, traceback.format_exc()), xbmc.LOGWARNING)
		error, inside, details = str(e), old.get('inside', []), old.get('subs', [])
	save_marker(video, {'time': int(time.time()), 'tries': old.get('tries', 0) + 1, 'count': len(inside) + len(details),
	                    'files': [d['file'] for d in details], 'subs': details, 'inside': inside, 'error': error,
	                    'classifier': CLASSIFIER, 'lang': lang['key']}, lang)


def retry(params):
	"""action=subs_retry&id=<job id>: look for more subtitles now (the service picks it up within seconds)."""
	from lumen import downloads
	import xbmcgui
	job = downloads.index().get(params.get('id'))
	if not job or job.get('status') != 'done':
		return
	video = downloads.local_path(job)
	with sublang.title(job):
		marker = read_marker(video) or {}
		marker['force'] = True
		save_marker(video, marker)
	from lumen.lang import t
	xbmcgui.Dialog().notification('Lumen', t('Looking for more subtitles'), xbmcgui.NOTIFICATION_INFO, 2500, False)


def _kind_of(name):
	return next((k for w, k in sublang.WORD_KIND.items() if '.%s ' % w in name), 'unknown')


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
	inside = embedded(video)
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
	from lumen import downloads
	entries = []
	for job in jobs:
		if job.get('status') != 'done':
			continue
		video = downloads.local_path(job)
		if os.path.exists(video):
			with sublang.title(job):
				if sublang.current():
					entries.append(dict(_entry(job, video, _running['id'] == job['id']), lang=_lang()['key']))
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


def with_subtitles():
	"""{job id: chip text} for the files with at least one subtitle in the subtitle language (fetched or built in):
	the cards' chip, LATAM / ESP / ES for Spanish (the best kind it has), else the language's code."""
	try:
		with open(REGISTRY) as f:
			entries = json.load(f).get('entries', [])
	except (OSError, ValueError):
		return {}
	return {e['id']: sublang.chip([d.get('kind') for d in e.get('subs') or []] + list(e.get('inside') or []), _entry_lang(e))
	        for e in entries if e.get('subs') or e.get('inside')}


def _entry_lang(e):
	"""The language a registry entry is about (each title's own with Kodi's Original language)."""
	return sublang.make(e['lang']) if e.get('lang') else _lang()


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
	"""One line for the info pages, e.g. 'Subtitles: 2 Latino · 1 Spain · 1 built-in'."""
	from lumen.lang import t
	if not e:
		return ''
	if e['state'] == 'waiting':
		return t('Subtitles: queued')
	if e['state'] == 'searching':
		return t('Subtitles: searching…')
	lang = _entry_lang(e)
	if lang['name'] == 'Spanish':
		names = {k: t('%d Spanish') for k in sublang.KINDS}
		names.update(latam=t('%d Latino'), spain=t('%d Spain'))
	elif lang.get('family'):  # "2 Brasil · 1 Portuguese", "1 Simplified"
		names = {k: '%d ' + t(sublang.kind_word(k, lang)).replace('%', '%%') for k in sublang.KINDS}
	else:
		names = {k: '%d ' + sublang.shown(lang).replace('%', '%%') for k in sublang.KINDS}
	parts = []
	order = sublang.rank(lang)
	for kind in sorted(sublang.KINDS, key=lambda k: order[k]):
		n = sum(1 for d in e['subs'] if d['kind'] == kind)
		if n:
			parts.append(names[kind] % n)
	if e['inside']:
		parts.append(t('1 built-in') if len(e['inside']) == 1 else t('%d built-in') % len(e['inside']))
	if not parts:
		text = t('No subtitles found in %s') % sublang.in_sentence(lang)
		return text + ('  ·  ' + t('trying again %s') % _when(e['next_try']) if e['next_try'] else '')
	text = t('Subtitles: %s') % '  ·  '.join(parts)
	if e['state'] == 'partial' and e['next_try']:
		text += '  ·  ' + t('more %s') % _when(e['next_try'])
	return text


_running = {'id': None, 'video': None, 'since': 0}
_hard_failures = {}


def preferred(lang=None):
	"""The kind to pick first (sublang.preferred): the chosen Spanish, or 'unknown' for any other language."""
	return sublang.preferred(_lang(lang))


def rank(lang=None):
	return sublang.rank(_lang(lang))


def enabled():
	"""Settings > Downloads: fetch subtitles for finished downloads (on unless switched off, with a language set and
	a4kSubtitles)."""
	from lumen import config
	from lumen import subsites
	return sublang.active() and not config.skin_bool('lumen_subs_off') and subsites.available()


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
	from lumen import downloads
	if playing:
		return
	if _running['id']:
		marker = read_marker(_running['video'], sublang.make(_running['lang']) if _running.get('lang') else None) or {}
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
		video = downloads.local_path(job)
		if not os.path.exists(video):
			continue
		with sublang.title(job):
			if _tick_job(job, video):
				return


def _tick_job(job, video):
	"""True: started the fetch for this job (one at a time)."""
	if not sublang.current():  # Kodi's Original language, not known for this title
		return False
	marker = read_marker(video)
	if marker and not marker.get('force') and marker.get('classifier', 1) < CLASSIFIER and _lang().get('family'):
		try:
			reclassify(video)
		except Exception as e:
			log('%s: re-sort failed: %s' % (job['id'], e), xbmc.LOGWARNING)
		return False
	if due(video):
		_running.update(id=job['id'], video=video, since=time.time(), lang=_lang()['key'])
		xbmc.executebuiltin('RunPlugin(plugin://plugin.video.lumen/?action=subs&id=%s)' % job['id'])
		return True
	return False
