"""Lumen's own subtitle search: the sites, asked at the same time, their results in one list, best first.

The engine of subs.py (downloads) and streamsubs.py (streams): Engine has the two calls they
use, search(lang) -> rows and download(row) -> a file. Rows: {service_name, name, lang, sync ('true' | 'false'),
impaired, variant, tagged, ...}. For Spanish, variant ('latam' | 'spain' | None) is what the site's own data says
(OpenSubtitles' and Subsource's language): a fact, the panel's ✓ pill; tagged is what a language code in the file name
says (es-419, es-ES: the uploader's naming), only a clue.

The sites (SITES), each searched by IMDb id (season and episode for an episode):
  opensubtitles_quick  OpenSubtitles without an account: a public read-only mirror (opensubtitles-v3.strem.io).
  subdl                SubDL, with your API key (subdl.com, account page). Its file names may say es-419.
  subsource            Subsource, with your API key. It tells Latin American Spanish from the rest.
  opensubtitles        OpenSubtitles with your account (api.opensubtitles.com), under Lumen's own app key (APP_KEY).
                       Downloads count against each user's account; your own app key in the settings replaces Lumen's.
Podnapisi (its site no longer answers) and BSPlayer (its API wants the client to say it is BSPlayer) are left out.

The keys and the account live in CONFIG (Lumen's profile folder), set from Settings > Subtitles > Subtitle sites
(action=subsites). A key or an account is checked with its site when you enter it; the ones a site refuses, there or in
a later search, are kept in REFUSED until the site takes them or you change them, and the settings say so.

A season pack (one zip, every episode) gives the episode's file. Code that follows a4kSubtitles' provider code (MIT
licence, (c) 2020 newt-sc): the sites' API calls and fields.
"""
import difflib
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import threading
import time
import zipfile
from urllib.error import HTTPError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

import xbmc
import xbmcvfs

from lumen import paths, store

CONFIG = os.path.join(paths.PROFILE, 'subsites.json')
TOKENS = os.path.join(paths.PROFILE, 'subsites-token.json')
REFUSED = os.path.join(paths.PROFILE, 'subsites-refused.json')  # {site: {what, of}}: see verdict()
# downloads left today, as the site said at its last download in this run: {site: {left, of, t}}. Only OpenSubtitles
# says it (its download answer: requests, remaining); SubDL says nothing, Subsource only its API's request limits.
QUOTA = {}
UA = 'Lumen v0.9'
# Lumen's app key at OpenSubtitles (its consumer there is named Lumen). Public on purpose: it only names the app
APP_KEY = 'q67EqjzmMYqQzZVO3WDgBbGaFua6UaHO'
TIMEOUT = 15
SUB_EXTS = ('.srt', '.ass', '.ssa', '.sub', '.vtt', '.smi')
NAMES = {'opensubtitles': 'OpenSubtitles', 'opensubtitles_quick': 'OpenSubtitles', 'subdl': 'SubDL',
         'subsource': 'Subsource'}
SITES = ('opensubtitles', 'opensubtitles_quick', 'subdl', 'subsource')
# Subsource names its languages; the ones a language may have (ISO 639-1 -> names)
SUBSOURCE_LANGS = {
	'es': ('spanish', 'spanish_latin_america', 'spanish_spain'), 'pt': ('portuguese', 'brazilian_portuguese'),
	'fr': ('french', 'french_canada', 'french_france'), 'zh': ('chinese', 'chinese_simplified', 'chinese_traditional',
	'chinese_cantonese', 'big_5_code', 'chinese_bg_code', 'chinese_bilingual'), 'fa': ('farsi_persian',),
	'gl': ('gaelician',), 'eo': ('espranto',), 'ps': ('pashto', 'pushto'), 'si': ('sinhala', 'sinhalese'),
}
# the languages with two variants (sublang.FAMILIES): the codes each site is asked for, and the variant each one means
# as the site's own data says (None: the language, the variant unsaid). Checked against the sites in 2026-12.
FAMILY_CODES = {
	'Spanish': {'subdl': {'ES': None}, 'opensubtitles': {'ea': 'latam', 'es': None, 'sp': 'spain'},
	            'subsource': {'spanish': None, 'spanish_latin_america': 'latam', 'spanish_spain': 'spain'}},
	'Portuguese': {'quick': {'pob': 'br', 'por': 'pt'}, 'subdl': {'BR_PT': 'br', 'PT': 'pt'},
	               'opensubtitles': {'pt-br': 'br', 'pt-pt': 'pt'},
	               'subsource': {'brazilian_portuguese': 'br', 'portuguese': 'pt'}},
	# SubDL's and Subsource's Chinese come from Subscene's "GB code" and "Big 5 code", encodings: Big5 holds only
	# Traditional characters, GB both (SubDL's ZH has .cht files): GB is unsaid, the text tells (subs.classify)
	'Chinese': {'quick': {'chi': 'hans', 'zht': 'hant', 'zhe': None}, 'subdl': {'ZH': None, 'ZH_BG': 'hant'},
	            'opensubtitles': {'zh-cn': 'hans', 'zh-tw': 'hant', 'ze': None, 'zh-ca': None},
	            'subsource': {'chinese': None, 'chinese_simplified': 'hans', 'chinese_bg_code': None,
	                          'chinese_traditional': 'hant', 'big_5_code': 'hant', 'chinese_bilingual': None,
	                          'chinese_cantonese': None}},
}
# a language code in a file name: the uploader's naming, a clue (es-419, pt-BR, zh-Hant...)
NAME_VARIANT = ((re.compile(r'(?i)(?<![a-z0-9])es[-_]?(419|la|mx|lat)(?![a-z0-9])'), 'latam'),
                (re.compile(r'(?i)(?<![a-z0-9])es[-_]es(?![a-z0-9])'), 'spain'),
                (re.compile(r'(?i)(?<![a-z0-9])(pt[-_]br|pob)(?![a-z0-9])'), 'br'),
                (re.compile(r'(?i)(?<![a-z0-9])pt[-_]pt(?![a-z0-9])'), 'pt'),
                (re.compile(r'(?i)(?<![a-z0-9])(zh[-_](cn|hans|sg)|chs)(?![a-z0-9])'), 'hans'),
                (re.compile(r'(?i)(?<![a-z0-9])(zh[-_](tw|hant|hk)|cht|big5)(?![a-z0-9])'), 'hant'))


def _codes_for(lang, site):
	"""{site's code: variant} for a family's language, or None (a language with one variant)."""
	return FAMILY_CODES.get(lang.get('family'), {}).get(site)


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] subtitle sites: %s' % msg, level)


# ---- the keys ------------------------------------------------------------------------------------------------------

def config():
	"""{subdl: {key}, subsource: {key}, opensubtitles: {app_key, username, password}, off: [site]}
	(app_key: only when you set your own)."""
	try:
		with open(CONFIG, encoding='utf-8') as f:
			return json.load(f)
	except (OSError, ValueError):
		pass
	return {'off': []}


def save(data):
	os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
	with open(CONFIG + '.tmp', 'w', encoding='utf-8') as f:
		json.dump(data, f, indent=1)
	os.replace(CONFIG + '.tmp', CONFIG)
	try:
		os.chmod(CONFIG, 0o600)
	except OSError:
		pass


def usable(cfg=None):
	"""The sites that can be searched now, in SITES order."""
	cfg = cfg or config()
	off = set(cfg.get('off') or [])
	out = []
	for site in SITES:
		if site in off:
			continue
		if site in ('subdl', 'subsource') and not (cfg.get(site) or {}).get('key'):
			continue
		if site == 'opensubtitles':
			account = cfg.get(site) or {}
			if not (account.get('username') and account.get('password')):
				continue
		out.append(site)
	return out


def available():
	"""Is there a site to search? (OpenSubtitles without an account needs nothing: on unless switched off.)"""
	try:
		return bool(usable())
	except Exception:
		return False


# ---- what the sites refused -----------------------------------------------------------------------------------------

_refused_lock = threading.Lock()


class Refused(RuntimeError):
	"""The site doesn't take what you entered: what is 'key', 'account' or 'app_key'."""

	def __init__(self, what, message):
		super().__init__(message)
		self.what = what


def _print_of(cfg, site):
	"""A fingerprint of the site's key or account: a refusal only counts for what was refused."""
	entry = cfg.get(site) or {}
	fields = ('username', 'password', 'app_key') if site == 'opensubtitles' else ('key',)
	return hashlib.sha256(json.dumps([entry.get(f) or '' for f in fields]).encode()).hexdigest()[:16]


def _refusals():
	try:
		with open(REFUSED, encoding='utf-8') as f:
			data = json.load(f)
		return data if isinstance(data, dict) else {}
	except (OSError, ValueError):
		return {}


def refused(cfg, site):
	"""What the site refused of the key or account set now ('key', 'account', 'app_key'), or None."""
	entry = _refusals().get(site) or {}
	return entry.get('what') if entry.get('of') == _print_of(cfg, site) else None


def verdict(cfg, site, error=None):
	"""Keep how the site answered: taken (no error) or refused. Any other error (no network, the site down) says nothing
	about the key. -> what was refused, or None."""
	what = error.what if isinstance(error, Refused) else None
	if site == 'opensubtitles_quick' or (error and not what):
		return None
	try:
		with _refused_lock:
			data = _refusals()
			new = {'what': what, 'of': _print_of(cfg, site)} if what else None
			if data.get(site) != new:
				data.pop(site, None)
				if new:
					data[site] = new
				store.save(REFUSED, data)
	except OSError as e:
		log('refusals not saved: %s' % e, xbmc.LOGWARNING)
	return what


def check(cfg, site):
	"""Ask the site whether it takes the key or account: 'ok', what it refused, or 'unknown' (it couldn't be asked)."""
	try:
		if site == 'opensubtitles':
			OpenSubtitles(cfg).token()
		elif site == 'subdl':
			_subdl(cfg, {'imdb_id': 'tt0133093', 'type': 'movie', 'languages': 'EN'})
		else:
			_subsource(cfg, '/movies/search', {'searchType': 'imdb', 'imdb': 'tt0133093'})
	except Exception as e:
		log('%s check: %s' % (site, str(e)[:160]), xbmc.LOGWARNING)
		return verdict(cfg, site, e) or 'unknown'
	verdict(cfg, site)
	return 'ok'


# ---- HTTP ----------------------------------------------------------------------------------------------------------

def _http(url, params=None, headers=None, data=None, method=None, raw=False, timeout=TIMEOUT):
	if params:
		url += ('&' if '?' in url else '?') + urlencode(params, doseq=True)
	body = json.dumps(data).encode() if data is not None else None
	h = {'User-Agent': UA, 'Accept': 'application/json'}
	if body is not None:
		h['Content-Type'] = 'application/json'
	h.update(headers or {})
	with urlopen(Request(url, data=body, headers=h, method=method), timeout=timeout) as r:
		payload = r.read()
	return payload if raw else json.loads(payload.decode('utf-8', 'replace') or '{}')


def _safe(url):
	"""A URL for the log, without keys in its query."""
	return url.split('?', 1)[0]


# ---- the sites -----------------------------------------------------------------------------------------------------

def _row(site, name, lang, sync=False, impaired=False, variant=None, **extra):
	return dict({'service_name': site, 'service': NAMES.get(site, site), 'name': name or '', 'lang': lang['name'],
	             'sync': 'true' if sync else 'false', 'impaired': 'true' if impaired else 'false',
	             'variant': variant, 'tagged': extra.pop('tagged', None) or _name_variant(name)}, **extra)


def _name_variant(name):
	for pattern, variant in NAME_VARIANT:
		if pattern.search(name or ''):
			return variant
	return None


def _iso1(lang):
	return 'pt' if lang['name'] == 'Portuguese (Brazil)' else lang['iso1']


def search_quick(meta, lang, cfg):
	"""OpenSubtitles without an account (the Stremio mirror): every language at once, ISO 639-2 codes."""
	imdb = meta['imdb_id']
	if meta['episode']:
		path = 'series/%s:%d:%d' % (imdb, int(meta['season']), int(meta['episode']))
	else:
		path = 'movie/%s' % imdb
	data = _http('https://opensubtitles-v3.strem.io/subtitles/%s.json' % path, timeout=8)
	codes = _codes_for(lang, 'quick')
	want = set(codes) if codes else set(c for c in lang['codes'] if len(c) == 3)
	rows = []
	for s in data.get('subtitles') or []:
		url = s.get('url') or ''
		host = urlparse(url).hostname or ''
		if (s.get('lang') or '') not in want or not url.startswith('https://') or not host.endswith('.strem.io'):
			continue
		name = s.get('movieReleaseName') or s.get('subtitleFileName') or 'OpenSubtitles %s' % s.get('id', '')
		rows.append(_row('opensubtitles_quick', name, lang, impaired=bool(re.search(r'(?i)[-.]HI\b', s.get('subtitleFileName') or '')),
		                 variant=(codes or {}).get(s.get('lang')),
		                 url=url, id='opensubtitles:%s' % s.get('id'), file=s.get('subtitleFileName') or ''))
	return rows


def _keyed(name, *args):
	"""_http() with an API key: a 401 is the site refusing the key."""
	try:
		return _http(*args)
	except HTTPError as e:
		if e.code == 401:
			raise Refused('key', '%s refused the API key' % name)
		raise


def _subdl(cfg, params):
	data = _keyed('SubDL', 'https://api.subdl.com/api/v2/subtitles/search', params,
	              {'Authorization': 'Bearer %s' % (cfg.get('subdl') or {}).get('key')})
	if data.get('error') or data.get('status') is False:
		raise RuntimeError(str(data.get('error') or data.get('message') or 'error')[:120])
	return data


SUBSOURCE_API = 'https://api.subsource.net/api/v1'


def _subsource(cfg, path, params):
	return _keyed('Subsource', SUBSOURCE_API + path, params, {'X-API-Key': (cfg.get('subsource') or {}).get('key')})


def search_subdl(meta, lang, cfg):
	codes = _codes_for(lang, 'subdl')
	params = {'languages': ','.join(codes) if codes else _iso1(lang).upper(),
	          'imdb_id': meta['imdb_id'], 'type': 'tv' if meta['episode'] else 'movie'}
	if meta['episode']:
		params.update(season=meta['season'], episode=meta['episode'])
	elif meta['year']:
		params['year'] = meta['year']
	data = _subdl(cfg, params)
	rows = []
	for s in data.get('subtitles') or []:
		if meta['episode'] and s.get('episode') not in (None, '', 0) and str(s.get('episode')) != str(meta['episode']):
			continue
		name = s.get('release_name') or s.get('name') or ''
		rows.append(_row('subdl', name, lang, impaired=bool(s.get('hi')), variant=(codes or {}).get(s.get('language')),
		                 tagged=_name_variant(s.get('name')) or _name_variant(name),
		                 url='https://dl.subdl.com' + s['url'], pack=not s.get('episode')))
	return rows


def search_subsource(meta, lang, cfg):
	found = _subsource(cfg, '/movies/search', {'searchType': 'imdb', 'imdb': meta['imdb_id']}).get('data') or []
	movie = None
	for m in found:
		if meta['episode'] and str(m.get('season')) != str(meta['season']):
			continue
		movie = m.get('movieId')
		break
	if not movie:
		return []
	codes = _codes_for(lang, 'subsource') or {}
	names = tuple(codes) or SUBSOURCE_LANGS.get(_iso1(lang), (re.split(r'[,;(]', lang['name'])[0].strip().lower().replace(' ', '_'),))
	data = _subsource(cfg, '/subtitles', {'movieId': movie, 'language': ','.join(names)}).get('data') or []
	rows = []
	for s in data:
		if s.get('language') not in names:
			continue
		release = (s.get('releaseInfo') or [''])[0]
		rows.append(_row('subsource', release, lang, impaired=bool(s.get('hearingImpaired')),
		                 variant=codes.get(s.get('language')),
		                 url='%s/subtitles/%s/download' % (SUBSOURCE_API, s['subtitleId']),
		                 headers={'X-API-Key': cfg['subsource']['key']},
		                 pack=(s.get('files') or 1) > 1, rating=(s.get('rating') or {}).get('total') or 0))
	return rows


def forget_token():
	try:
		os.remove(TOKENS)
	except OSError:
		pass


class OpenSubtitles:
	"""OpenSubtitles with your account and Lumen's app key, or yours (api.opensubtitles.com). Searches are free; downloads
	count against the account's daily allowance."""
	API = 'https://api.opensubtitles.com/api/v1'

	def __init__(self, cfg):
		self.account = cfg.get('opensubtitles') or {}

	def _headers(self, token=None):
		h = {'Api-Key': self.account.get('app_key') or APP_KEY, 'User-Agent': UA}
		if token:
			h['Authorization'] = 'Bearer %s' % token
		return h

	def token(self):
		try:
			with open(TOKENS, encoding='utf-8') as f:
				saved = json.load(f)
			if saved.get('user') == self.account['username'] and saved.get('until', 0) > time.time():
				if saved.get('refused'):  # don't ask again with the same password: the site blocks who insists
					raise Refused('account', 'OpenSubtitles refused the username or password')
				return saved['token'], saved.get('base') or 'api.opensubtitles.com'
		except (OSError, ValueError):
			pass
		try:
			res = _http(self.API + '/login', headers=self._headers(),
			            data={'username': self.account['username'], 'password': self.account['password']}, method='POST')
		except HTTPError as e:
			if e.code == 401:
				self._remember(refused=True, until=time.time() + 6 * 3600)
				raise Refused('account', 'OpenSubtitles refused the username or password')
			if e.code == 403 and self.account.get('app_key') and b'cannot consume' in e.read():
				raise Refused('app_key', 'OpenSubtitles refused your app key')
			raise
		token, base = res.get('token'), res.get('base_url') or 'api.opensubtitles.com'
		if not token:
			raise RuntimeError('OpenSubtitles login refused')
		self._remember(token=token, base=base, until=time.time() + 20 * 3600)
		return token, base

	def _remember(self, **values):
		"""The sign-in's outcome, kept until `until` (or until the account changes in the settings)."""
		with open(TOKENS + '.tmp', 'w', encoding='utf-8') as f:
			json.dump(dict(values, user=self.account['username']), f)
		os.replace(TOKENS + '.tmp', TOKENS)
		try:
			os.chmod(TOKENS, 0o600)
		except OSError:
			pass

	def _call(self, path, params=None, **kw):
		"""A call signed in with your account; signs in again once if the site no longer takes the token."""
		for again in (True, False):
			token, base = self.token()
			try:
				return _http('https://%s/api/v1%s' % (base, path), params, self._headers(token), **kw)
			except HTTPError as e:
				if e.code != 401 or not again:
					raise
				forget_token()

	def search(self, meta, lang):
		# its own codes (infos/languages): Spanish is es (unsaid), sp (Spain) and ea (Latin America)...
		codes = _codes_for(lang, 'opensubtitles') or {}
		params = {'languages': ','.join(codes) or _iso1(lang)}
		imdb = int(meta['imdb_id'][2:])
		if meta['episode']:
			params.update(parent_imdb_id=imdb, season_number=meta['season'], episode_number=meta['episode'])
		else:
			params['imdb_id'] = imdb
		if meta.get('filehash'):
			params['moviehash'] = meta['filehash']
		data = self._call('/subtitles', params).get('data') or []
		rows = []
		for item in data:
			a = item.get('attributes') or {}
			files = a.get('files') or []
			if not files:
				continue
			name = a.get('release') or files[0].get('file_name') or ''
			rows.append(_row('opensubtitles', name, lang, sync=bool(a.get('moviehash_match')),
			                 variant=codes.get((a.get('language') or '').lower()),
			                 impaired=bool(a.get('hearing_impaired')), file_id=files[0]['file_id'],
			                 id='opensubtitles:%s' % a.get('legacy_subtitle_id'), rating=a.get('ratings') or 0))
		return rows

	def link(self, row):
		res = self._call('/download', data={'file_id': row['file_id']}, method='POST')
		if isinstance(res.get('remaining'), int) and isinstance(res.get('requests'), int):
			QUOTA['opensubtitles'] = {'left': max(res['remaining'], 0), 'of': res['requests'] + max(res['remaining'], 0),
			                          't': time.time()}
		if not res.get('link'):
			raise RuntimeError('OpenSubtitles: no downloads left today' if res.get('remaining') == 0 else 'no link')
		return res['link']


def search_opensubtitles(meta, lang, cfg):
	return OpenSubtitles(cfg).search(meta, lang)


SEARCH = {'opensubtitles_quick': search_quick, 'subdl': search_subdl, 'subsource': search_subsource,
          'opensubtitles': search_opensubtitles}


# ---- results -------------------------------------------------------------------------------------------------------

NOISE = re.compile(r'(?i)^(mkv|mp4|avi|srt|ass|zip|subs?|subtitles?|multi|\d{3,4}p|x26[45]|h26[45]|hevc|avc|aac|ac3|'
                   r'ddp?\d?|dts|atmos|truehd|hdr\d*|dv|10bit|\d)$')


def _tokens(name):
	return [t.lower() for t in re.split(r'[\s.\-_\[\]()+]+', name or '') if t and not NOISE.match(t)]


EXTRAS = re.compile(r'(?i)(?<![a-z])(making[ ._-]?of|featurettes?|behind[ ._-]the[ ._-]scenes|trailer|extras|bonus|'
                    r'deleted[ ._-]scenes|commentary|sample)(?![a-z])')


def _score(row, filename):
	"""How alike the result's release is to the video's (0..2): the words, the release group, the source."""
	a, b = _tokens(filename), _tokens(row['name'])
	if not a or not b:
		return 0.0
	score = difflib.SequenceMatcher(None, a, b).ratio()
	if EXTRAS.search(row['name']) and not EXTRAS.search(filename):
		score -= 1.0
	if a[-1] == b[-1]:  # the release group, last
		score += 0.5
	for source in (('web', 'webdl', 'webrip', 'web-dl'), ('bluray', 'bdrip', 'brrip', 'remux'), ('hdtv',)):
		if any(t in source for t in a) and any(t in source for t in b):
			score += 0.3
	return score


def rank(rows, meta):
	filename = meta.get('filename_without_ext') or ''
	plain = re.sub(r'[\s._-]+', '.', filename.lower())
	for r in rows:
		if plain and re.sub(r'[\s._-]+', '.', re.sub(r'(?i)\.(srt|ass|zip)$', '', r['name']).lower()) == plain:
			r['sync'] = 'true'  # the very same release
		r['score'] = _score(r, filename)
	return sorted(rows, key=lambda r: (r['sync'] != 'true', -r['score'], r.get('pack', False), r['impaired'] == 'true',
	                                   -(r.get('rating') or 0)))


# ---- the engine ----------------------------------------------------------------------------------------------------

class Engine:
	"""What subs.py and streamsubs.py search with: search(lang) -> rows, download(row) -> a file path."""

	def __init__(self, video, meta):
		self.video, self.meta = video, meta
		self.lumen_meta = meta  # what subs.language_rows reads the episode from
		self.cfg = config()

	def sites(self):
		return usable(self.cfg)

	def search(self, lang):
		meta = dict(self.meta)
		if not meta.get('filehash') and self.video and not self.video.startswith(('http://', 'https://')):
			try:
				meta['filehash'] = file_hash(self.video)
			except (OSError, ValueError):
				pass
		results, failed = {}, []

		def ask(site):
			started = time.time()
			try:
				rows = SEARCH[site](meta, lang, self.cfg)
				results[site] = rows
				verdict(self.cfg, site)
				log('%s: %d (%.1f s)' % (site, len(rows), time.time() - started))
			except Exception as e:
				failed.append(site)
				verdict(self.cfg, site, e)
				log('%s failed: %s' % (site, str(e)[:160]), xbmc.LOGWARNING)
		threads = [threading.Thread(target=ask, args=(s,), daemon=True) for s in self.sites()]
		for th in threads:
			th.start()
		end = time.time() + TIMEOUT + 3
		for th in threads:
			th.join(max(0.1, end - time.time()))
		rows, seen, named = [], set(), {}
		for site in SITES:
			for r in results.get(site) or []:
				key = r.get('id') or (site, r.get('url') or r.get('file_id') or r['name'])
				# SubDL and Subsource often carry the same upload: one copy of a release per site that has it first
				same = (re.sub(r'\W+', '.', r['name'].lower()), r.get('variant'), r['impaired'])
				if key in seen or named.get(same, site) != site:
					continue
				seen.add(key)
				named.setdefault(same, site)
				rows.append(r)
		self.failed = failed
		return rank(rows, meta)

	def download(self, row):
		"""The subtitle file (extracted from its zip: the episode's file from a season pack), in a temporary folder."""
		work = _workdir()
		if row['service_name'] == 'opensubtitles':
			url, headers = OpenSubtitles(self.cfg).link(row), {}
		else:
			url, headers = row['url'], row.get('headers') or {}
		data = _http(url, headers=dict(headers, Accept='*/*'), raw=True, timeout=30)
		name, data = _subtitle_from(data, self.meta)
		if not data:
			raise RuntimeError('no subtitle in what %s sent' % row['service_name'])
		path = os.path.join(work, re.sub(r'[^\w.-]+', '_', name)[-120:] or 'subtitle.srt')
		with open(path, 'wb') as f:
			f.write(data)
		return path


def _workdir():
	base = xbmcvfs.translatePath('special://temp/lumen-subsites')
	os.makedirs(base, exist_ok=True)
	cutoff = time.time() - 600
	for old in os.listdir(base):
		p = os.path.join(base, old)
		try:
			if os.path.getmtime(p) < cutoff:
				shutil.rmtree(p, ignore_errors=True)
		except OSError:
			pass
	return tempfile.mkdtemp(dir=base)


EPISODE = re.compile(r'(?i)(?:s(\d{1,2})[ ._-]?e(\d{1,3})|(?<!\d)(\d{1,2})x(\d{2,3})(?!\d)|(?:ep?|episode)[ ._-]?(\d{1,3})(?!\d))')


def _episode_of(name):
	m = EPISODE.search(name or '')
	if not m:
		return None, None
	if m.group(1):
		return int(m.group(1)), int(m.group(2))
	if m.group(3):
		return int(m.group(3)), int(m.group(4))
	return None, int(m.group(5))


def _subtitle_from(data, meta):
	"""(file name, bytes) of the subtitle in what a site sent: a zip (the episode's file if it holds several), a
	gzip, or the subtitle itself."""
	if data[:4] in (b'PK\x03\x04', b'PK\x05\x06'):
		with zipfile.ZipFile(io.BytesIO(data)) as z:
			names = [n for n in z.namelist() if n.lower().endswith(SUB_EXTS) and not n.endswith('/')]
			if not names:
				return '', b''
			pick = names[0]
			if len(names) > 1 and meta.get('episode'):
				want = (int(meta['season']), int(meta['episode']))
				exact = [n for n in names if _episode_of(os.path.basename(n)) == want]
				by_number = [n for n in names if _episode_of(os.path.basename(n))[1] == want[1]
				             and _episode_of(os.path.basename(n))[0] in (None, want[0])]
				if exact or by_number:
					pick = (exact or by_number)[0]
				elif any(_episode_of(os.path.basename(n))[1] for n in names):
					return '', b''  # a pack without this episode
			return os.path.basename(pick), z.read(pick)
	if data[:2] == b'\x1f\x8b':
		return 'subtitle.srt', gzip.decompress(data)
	if data[:4] in (b'Rar!', b'7z\xbc\xaf'):
		return '', b''  # not readable here
	return 'subtitle.srt', data


def file_hash(path):
	"""OpenSubtitles' hash of a file, here or on the network (smb://, nfs://...): its size plus the 64-bit sums of its first and last 64 KB."""
	import struct
	f = xbmcvfs.File(path)
	try:
		size = f.size()
		if size < 131072:
			raise OSError('too small, or not there')
		h = size
		for offset in (0, size - 65536):
			f.seek(offset, 0)
			chunk = bytes(f.readBytes(65536))
			if len(chunk) != 65536:
				raise OSError('not read whole')
			for (v,) in struct.iter_unpack('<Q', chunk):
				h = (h + v) & 0xFFFFFFFFFFFFFFFF
	finally:
		f.close()
	return '%016x' % h


# ---- the settings row ----------------------------------------------------------------------------------------------

LABEL = 'lumen_subsites_label'


def summary():
	names = []
	for site in usable():
		name = NAMES[site] if site != 'opensubtitles_quick' else None
		if name and name not in names:
			names.append(name)
	if 'opensubtitles_quick' in usable() and 'OpenSubtitles' not in names:
		names.insert(0, 'OpenSubtitles')
	from lumen.lang import t
	return ', '.join(names) if names else t('None')


def publish():
	text = summary()
	if xbmc.getInfoLabel('Skin.String(%s)' % LABEL) != text:
		xbmc.executebuiltin('Skin.SetString(%s,"%s")' % (LABEL, text.replace('"', "'")))


def settings():
	"""action=subsites: Settings > Subtitles > Subtitle sites."""
	import xbmcgui
	from lumen.lang import t
	dialog = xbmcgui.Dialog()
	while True:
		cfg = config()
		off = set(cfg.get('off') or [])
		os_acc = cfg.get('opensubtitles') or {}

		def state(site, needs=None):
			if site in off:
				return t('Switched off')
			if needs and not needs():
				return t('Needs a key')
			return t(REFUSED_SAYS[refused(cfg, site)][0]) if refused(cfg, site) else t('Ready')

		def os_state():
			if 'opensubtitles' in off:
				return t('Switched off')
			if not (os_acc.get('username') and os_acc.get('password')):
				return t('No account')
			what = refused(cfg, 'opensubtitles')
			return t(REFUSED_SAYS[what][0]) if what else t('Ready')
		lines = [('opensubtitles', 'OpenSubtitles', os_state()),
		         ('opensubtitles_quick', t('OpenSubtitles (no account)'), state('opensubtitles_quick')),
		         ('subdl', 'SubDL', state('subdl', lambda: (cfg.get('subdl') or {}).get('key'))),
		         ('subsource', 'Subsource', state('subsource', lambda: (cfg.get('subsource') or {}).get('key')))]
		items = [xbmcgui.ListItem(label, label2, offscreen=True) for _, label, label2 in lines]
		choice = dialog.select(t('Subtitle sites'), items)
		if choice < 0:
			break
		site = lines[choice][0]
		_site_menu(dialog, cfg, site)
		save(cfg)
	publish()


def _site_menu(dialog, cfg, site):
	import xbmcgui
	from lumen.lang import t
	off = cfg.setdefault('off', [])
	entry = cfg.setdefault(site, {}) if site != 'opensubtitles_quick' else {}
	toggle = ('toggle', t('Switch on') if site in off else t('Switch off'), '')

	def is_set(field):
		return t('Set') if entry.get(field) else t('Not set')
	if site == 'opensubtitles_quick':
		rows = [toggle]
	elif site == 'opensubtitles':
		rows = [('username', t('Username'), entry.get('username') or t('Not set')),
		        ('password', t('Password'), is_set('password')),
		        ('app_key', t('App key'), t('Your own') if entry.get('app_key') else t("Lumen's")), toggle]
	else:
		rows = [('key', t('API key'), is_set('key')), toggle]
	title = NAMES.get(site, site) if site != 'opensubtitles_quick' else t('OpenSubtitles (no account)')
	choice = dialog.select(title, [xbmcgui.ListItem(label, label2, offscreen=True) for _, label, label2 in rows])
	if choice < 0:
		return
	field, label, _ = rows[choice]
	if field == 'toggle':
		if site in off:
			off.remove(site)
		else:
			off.append(site)
		return
	if field == 'app_key' and not entry.get('app_key'):
		dialog.ok(t('App key'), t(APP_KEY_HELP))
	elif field == 'key' and not entry.get('key') and site in KEY_HELP:
		dialog.ok(label, t(KEY_HELP[site]))
	hidden = xbmcgui.ALPHANUM_HIDE_INPUT if field == 'password' else 0
	value = dialog.input(label, '' if field == 'password' else entry.get(field, ''), type=xbmcgui.INPUT_ALPHANUM,
	                     option=hidden)
	if not value and not dialog.yesno(label, t('Leave it empty?')):
		return
	entry[field] = value.strip()
	if field == 'username' and entry['username']:  # the two go together: nothing entered keeps the password there was
		value = dialog.input(t('Password'), type=xbmcgui.INPUT_ALPHANUM, option=xbmcgui.ALPHANUM_HIDE_INPUT)
		entry['password'] = value.strip() or entry.get('password', '')
	if site == 'opensubtitles':
		forget_token()
	save(cfg)
	if entry.get('key') or (entry.get('username') and entry.get('password')):
		_say_check(dialog, cfg, site)


def _say_check(dialog, cfg, site):
	"""Check what was just entered with the site, and say how it went."""
	import xbmcgui
	from lumen.lang import t
	name = NAMES[site]
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
	try:
		result = check(cfg, site)
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	if result == 'ok':
		dialog.notification(name, t('Connected'), xbmcgui.NOTIFICATION_INFO, 3000, False)
	elif result == 'unknown':
		dialog.ok(name, t("Couldn't check it with %s now. It is saved, and the next subtitle search will use it.") % name)
	else:
		dialog.ok(t(REFUSED_SAYS[result][0]), t(REFUSED_SAYS[result][1]) % name)


REFUSED_SAYS = {  # what was refused: the site's state in the list, and what the check says
	'key': ('Key refused', '%s does not accept this API key. Check that it is complete and still active in your account.'),
	'account': ('Sign-in refused', '%s does not accept this username and password. Check both and enter them again.'),
	'app_key': ('App key refused', "%s does not accept your app key. Check it, or leave it empty to use Lumen's."),
}


KEY_HELP = {  # where each site gives your API key, shown before asking for it the first time
	'subdl': "SubDL gives each account its own API key. Sign up at subdl.com and copy the key from your account "
	         "panel, then enter it here.",
	'subsource': "Subsource gives each account its own API key. Sign in at subsource.net, create a key in the API tab "
	             "of your account dashboard (free keys are available) and enter it here.",
}
APP_KEY_HELP = ("Lumen has its own app key for OpenSubtitles, so you can leave this empty. To use yours instead, add a "
                "consumer at opensubtitles.com/consumers and enter its key here. Your downloads per day stay those of your account.")
