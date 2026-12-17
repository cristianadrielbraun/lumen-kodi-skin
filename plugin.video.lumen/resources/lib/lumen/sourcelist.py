"""Lumen's source list: replaces POV's results window (see povpatch.py, modules/sources.py display_results).

POV still scrapes, sorts and filters; it hands its results to run() and gets back what its own window would
return: ('play', source) | ('perform_full_search', '') | (None, ''). Then POV resolves and plays, or Lumen's
download patches take over (Window(Home).Property(lumen.dl.mode)). Runs inside POV's Python, so POV's modules
(modules.debrid ...) are importable here. If anything here fails, POV opens its own window instead.

The window (skin.lumen/xml/script-lumen-sources.xml):
  - the same file from several providers (same info hash) is one row, "Torrentio +2";
  - each row is described from POV's tags and the release name: quality tile with where it comes from,
    "WEB-DL · H.264 · Dolby Digital+ 5.1", release group and short name, size;
  - chips filter by quality, a toggle hides uncached torrents;
  - the top sources may already be checked: precheck(), while Up Next gets the next episode ready or a title's
    page is open (ahead.py);
  - resting on a cached source for CHECK_AFTER seconds resolves it (as Play would) and reads its track list (MKV or MP4)
    (with Lumen settings > Sources > Check sources: Automatically, the cached sources are also checked by themselves,
    from the top; checkgate.py paces every check, here and ahead, within each debrid service's limits)
    (probe.py): the row's second line becomes pills, one per language looked for among the subtitles inside (up to
    three, sublang.look_langs(): Lumen settings > Sources > Show if files have subtitles in; by default the subtitle
    language), then one per audio language (sublang.audio_langs(): Show if files have audio in; by default the title's original
    language), and the panel has a section for each. A check keeps the file's tracks, so changing those languages
    needs no new checks. The resolved link is kept,
    so Play starts at once. Checks never store the torrent in the debrid cloud (POV's "store torrent" setting is
    honoured when the source is actually played). Results are kept in CACHE, so badges stay next time.
"""
import json
import os
import re
import threading
import time

import xbmc
import xbmcgui

from lumen import checkgate, paths
from lumen.lang import t

CHECK_AFTER = 1.0
SUBS_OFF = 'lumen_srcsubs_off'  # Lumen settings > Sources > Check built-in subtitles off: no chips
AUDIO_OFF = 'lumen_srcaudio_off'  # Lumen settings > Sources > Check audio tracks off: no "Audio:" line. Both off: no checks
CACHE = os.path.join(paths.STATE, 'srccheck.json')
CACHE_MAX = 3000
XML = 'script-lumen-sources.xml'
LIST, PRIMARY, DOWNLOAD, MORE, TOGGLE = 3100, 3201, 3202, 3203, 3006
CHIPS = {3001: None, 3002: '4K', 3003: '1080p', 3004: '720p', 3005: 'SD'}
QUALITY_RANK = {'4K': 0, '1080p': 1, '720p': 2, 'SD': 3}
CHECK_THREAD = 'lumen-check'
DEBRIDS = {'realdebrid': 'Real-Debrid', 'alldebrid': 'AllDebrid', 'premiumize': 'Premiumize', 'torbox': 'TorBox',
           'offcloud': 'Offcloud'}
CHECKABLE = ('cached', 'cloud', 'unchecked')
BLANK = dict({'%s%d' % (k, i): '' for k in ('lc', 'ls', 'ac', 'as') for i in (1, 2, 3)},
             in_mode='', in_head='', in_text='', s_state='', s_head='', s_text='', a_state='', a_head='', a_text='')

PROVIDERS = {'torrentio': 'Torrentio', 'comet': 'Comet', 'bitmagnet': 'Bitmagnet', 'dmm': 'DMM', 'piratebay': 'Pirate Bay',
             'bitsearch': 'BitSearch', 'torz': 'Torz', 'mediafusion': 'MediaFusion', 'zilean': 'Zilean', 'knaben': 'Knaben',
             'rd_cloud': 'Your cloud', 'easynews': 'Easynews', 'aiostreams': 'AIOStreams', 'meteor': 'Meteor',
             'torrentsdb': 'TorrentsDB', 'nyaa': 'Nyaa', 'animetosho': 'AnimeTosho', 'therarbg': 'TheRARBG'}
SERVICES = [(r'amzn|amazon', 'Amazon'), (r'nf|netflix', 'Netflix'), (r'dsnp|dsny|disney', 'Disney+'),
            (r'hmax|max', 'Max'), (r'atvp|aptv', 'Apple TV+'), (r'hulu', 'Hulu'), (r'pcok|peacock', 'Peacock'),
            (r'pmtp|paramount', 'Paramount+'), (r'stan', 'Stan'), (r'crav', 'Crave'), (r'sky(?:show)?', 'Sky'),
            (r'cr|crunchyroll', 'Crunchyroll'), (r'itunes', 'iTunes'), (r'mubi', 'MUBI')]
NOT_GROUPS = {'dl', 'rip', 'hd', 'web', 'x264', 'x265', 'h264', 'h265', 'hevc', 'avc', 'aac', 'ddp', 'mkv', 'mp4',
              'remux', 'bluray', 'hdr', 'dv', 'atmos', 'eng', 'ita', 'spa', 'multi', '1080p', '720p', '2160p'}


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] sources: %s' % msg, level)


# --- describing a source -------------------------------------------------------------------------------------------

def _has(pattern, text):
	return re.search(r'(?<![a-z0-9])(?:%s)(?![a-z0-9])' % pattern, text) is not None


def describe(item, meta):
	"""Row and panel texts for one POV result."""
	name = item.get('name') or item.get('display_name') or ''
	low = re.sub(r'[._\s]+', '.', name.lower())
	tags = {tag.strip() for tag in re.sub(r'\[/?[a-z]+\]', '', (item.get('extraInfo') or '').upper()).split('|')}
	both = low + '.' + '.'.join(tag.lower().replace(' ', '.') for tag in tags)

	service = next((label for pat, label in SERVICES if _has(pat, low)), '')
	if 'REMUX' in tags or _has('remux', low):
		kind = 'Remux'
	elif 'BLURAY' in tags or _has(r'blu-?ray|bdrip|brrip|bd25|bd50|bdmux', low):
		kind = 'Blu-ray'
	elif _has(r'web-?dl|webdl', low):
		kind = 'WEB-DL'
	elif _has('webrip|web-rip', low):
		kind = 'WEBRip'
	elif 'WEB' in tags or _has('web', low):
		kind = 'WEB'
	elif 'HDTV' in tags or _has('hdtv|pdtv|tvrip', low):
		kind = 'HDTV'
	elif 'DVD' in tags or _has(r'dvd(?:rip|scr)?', low):
		kind = 'DVD'
	elif _has(r'cam|hdcam|ts|telesync|hdts|tc|telecine', low):
		kind = 'CAM'
	else:
		kind = ''

	hdr = ''
	if '[B]D/VISION[/B]' in (item.get('extraInfo') or '').upper() or 'D/VISION' in tags or _has(r'dv|dovi|dolby\.?vision', low):
		hdr = 'Dolby Vision'
	if _has(r'hdr10\+|hdr10plus|hdr10p', low):
		hdr = (hdr + ' · HDR10+') if hdr else 'HDR10+'
	elif 'HDR' in tags or _has(r'hdr|hdr10', low):
		hdr = (hdr + ' · HDR') if hdr else 'HDR'

	if 'AV1' in tags or _has('av1', low):
		codec = 'AV1'
	elif 'HEVC' in tags or _has(r'x265|h\.?265|hevc', low):
		codec = 'HEVC'
	elif 'AVC' in tags or _has(r'x264|h\.?264|avc', low):
		codec = 'H.264'
	elif 'XVID' in tags or _has('xvid|divx', low):
		codec = 'XviD'
	else:
		codec = ''

	if 'ATMOS' in tags or _has('atmos', low):
		audio = 'TrueHD Atmos' if ('TRUEHD' in tags or _has('truehd', low)) else 'Dolby Atmos'
	elif 'TRUEHD' in tags or _has('truehd', low):
		audio = 'Dolby TrueHD'
	elif 'DTS-HD MA' in tags or _has(r'dts-?hd\.?ma|dts-?ma', low):
		audio = 'DTS-HD MA'
	elif 'DTS-X' in tags or _has(r'dts-?x', low):
		audio = 'DTS:X'
	elif 'DTS-HD' in tags or _has(r'dts-?hd', low):
		audio = 'DTS-HD'
	elif 'DTS' in tags or _has('dts', low):
		audio = 'DTS'
	elif 'DD+' in tags or _has(r'ddp\d?|dd\+|eac3|e-ac-3', low) or 'ddp5' in low or 'ddp2' in low:
		audio = 'Dolby Digital+'
	elif 'DD' in tags or _has(r'dd\d?|ac3|dd5|dolby\.?digital', low) or 'dd5' in low:
		audio = 'Dolby Digital'
	elif 'AAC' in tags or _has(r'aac\d?', low) or 'aac2' in low or 'aac5' in low:
		audio = 'AAC'
	elif 'OPUS' in tags or _has('opus', low):
		audio = 'Opus'
	elif 'FLAC' in tags or _has('flac', low):
		audio = 'FLAC'
	else:
		audio = ''
	ch = re.search(r'(?:ddp|dd\+|dd|aac|dts|truehd|atmos|opus|flac|ac3|eac3|ma|hd)\.?([1-9])[.\s]?([01])(?![0-9])', low)
	channels = '%s.%s' % ch.groups() if ch else ''
	if not channels:
		for tag, value in (('8CH', '7.1'), ('7CH', '6.1'), ('6CH', '5.1'), ('2CH', '2.0')):
			if tag in tags:
				channels = value
				break
	audio_full = ('%s %s' % (audio, channels)).strip() if audio else (channels and t('Audio %s') % channels)
	multi = 'MULTI-LANG' in tags or _has(r'multi|dual', low)

	group = ''
	g = re.search(r'-([A-Za-z0-9]{2,15})(?:\.?\[[^\]]*\])?(?:\.(?:mkv|mp4|avi|m4v|ts))?(?:\.?\[[^\]]*\])?\s*\.?$', name)
	if g and g.group(1).lower() not in NOT_GROUPS:
		group = g.group(1)

	# the release name without the title and episode code
	short = re.sub(r'\.(mkv|mp4|avi|m4v|ts)$', '', name, flags=re.I)
	cut = re.search(r'(?i)s\d{1,2}[ ._-]?e\d{1,3}(?:-e?\d{1,3})?|s\d{1,2}(?=[ ._-])|season[ ._]?\d+|(?<![0-9])(?:19|20)\d{2}(?![0-9])', short)
	if cut and cut.end() < len(short) - 3:
		short = short[cut.end():].lstrip(' ._-')
	short = re.sub(r'\s*\[(?:eztv[^\]]*|tgx|rarbg|ettv|vtv|tvrx)\]\s*', '', short, flags=re.I).strip(' .')

	quality = item.get('quality') or 'SD'
	bucket = quality if quality in ('4K', '1080p', '720p') else 'SD'
	pack = item.get('package') in ('true', 'show', 'season')
	tile_sub = (service or {'Remux': 'REMUX', 'Blu-ray': 'BLU-RAY', 'WEB-DL': 'WEB', 'WEBRip': 'WEB', 'WEB': 'WEB',
	                        'HDTV': 'TV', 'DVD': 'DVD', 'CAM': 'CAM'}.get(kind, '')).upper()
	l1 = [p for p in (t('Season pack') if pack and item.get('package') == 'season' else t('Pack') if pack else '', kind, hdr,
	                  codec, audio_full, t('Multi-language') if multi else '') if p]
	size = item.get('size') or 0
	try:
		size = float(size)
	except (TypeError, ValueError):
		size = 0
	size_label = ('%.1f GB' % size if size >= 1 else '%d MB' % round(size * 1024)) if size else (item.get('size_label') or '')
	where = ' '.join(p for p in (service, kind) if p) or t('Unknown source')
	return {
		'quality': quality, 'bucket': bucket, 'tile_q': {'4K': '4K'}.get(quality, quality if quality in ('1080p', '720p') else quality.upper()),
		'tile_sub': tile_sub, 'l1': ' · '.join(l1) or (codec or t('Video')), 'l2': ' · '.join(p for p in (group, short) if p),
		'group': group, 'short': short,
		'size': size_label, 'size_gb': size, 'from': t('%s, by %s') % (where, group) if group else where,
		'video': ' · '.join(p for p in (quality, codec, hdr) if p), 'audio': t('%s, multi-language') % (audio_full or '—') if multi else (audio_full or '—'),
		'pack': pack}


def cache_state(item):
	"""'cached' | 'uncached' | 'unchecked' | 'cloud' | 'direct', and the status line."""
	sp = item.get('scrape_provider')
	debrid = DEBRIDS.get(item.get('debrid'), item.get('debrid') or 'debrid')
	cp = item.get('cache_provider') or ''
	if sp == 'external':
		if 'Uncached' in cp:
			seeds = item.get('seeders')
			if isinstance(seeds, int):
				return 'uncached', t('Not cached on %s (%d seeders)') % (debrid, seeds)
			return 'uncached', t('Not cached on %s') % debrid
		if 'Unchecked' in cp:
			return 'unchecked', t('Not checked on %s yet') % debrid
		if cp:
			return 'cached', t('Cached on %s') % debrid
		return 'direct', t('Direct link')
	if sp == 'aiostreams':
		return ('cached', t('Cached on %s') % debrid) if item.get('cached') else ('direct', (item.get('source') or 'Stream').title())
	if sp in ('rd_cloud', 'ad_cloud', 'pm_cloud', 'tb_cloud', 'oc_cloud'):
		return 'cloud', t('In your cloud')
	return 'direct', t('Local') if sp == 'folders' else ((item.get('source') or '').title() or t('Direct'))


def provider_name(item):
	p = item.get('provider') or item.get('scrape_provider') or ''
	name = PROVIDERS.get(p.lower())
	if name == 'Your cloud':
		return t('Your cloud')
	return name or p.replace('_', ' ').title()


def _file_key(item):
	"""The same release file found in different torrents (e.g. single episode and inside a pack): its name without
	extension and site tags, and its size to the 10 MB."""
	name = re.sub(r'\.(mkv|mp4|avi|m4v|ts)$', '', (item.get('name') or '').lower())
	name = re.sub(r'[\s._-]*\[[^\]]*\][\s._-]*', '', name).strip(' .')
	try:
		return 'f:%s|%d' % (name, round(float(item.get('size') or 0) * 100))
	except (TypeError, ValueError):
		return 'f:%s' % name


def merge(results):
	"""One row per file and debrid service: results with the same hash, or the same release name and size, fold
	together, keeping POV's first (its preferred) as the row's source. The same file on Real-Debrid and on TorBox
	stays two rows: each service has its own cache and link."""
	rows, index = [], {}
	for item in results:
		h = (item.get('hash') or '').lower()
		service = item.get('debrid') or ''
		keys = ['%s|%s' % (service, k) for k in (h if h and h != 'n/a' else '', _file_key(item)) if k]
		key = next((k for k in keys if k in index), None)
		if key is None:
			key = keys[0]
		else:
			for k in keys:
				index.setdefault(k, index[key])
		if key in index:
			row = rows[index[key]]
			name = provider_name(item)
			if name not in row['providers']:
				row['providers'].append(name)
			if row['state'] != 'cached' and cache_state(item)[0] == 'cached':
				row['item'], (row['state'], row['status']) = item, cache_state(item)
			continue
		state, status = cache_state(item)
		for k in keys:
			index[k] = len(rows)
		rows.append({'key': key, 'item': item, 'providers': [provider_name(item)], 'state': state, 'status': status})
	return rows


# --- remembered checks ---------------------------------------------------------------------------------------------

def _load_cache():
	try:
		with open(CACHE) as f:
			cache = json.load(f)
	except (OSError, ValueError):
		return {}
	# MP4s were unreadable before probe.py learnt them (2026-12): check those again. A check keeps the file's subtitle
	# tracks ('subs'): what they hold in the subtitle language (for the automatic pick and the swaps, fallback.py) is
	# read again here. Older checks kept only the answer for one language: valid while that is the only one asked.
	from lumen import probe, sublang
	lang = sublang.current()
	now = (lang or {}).get('name')
	only_subs = [l['name'] for l in sublang.look_langs()] == ([now] if now else [])
	out = {}
	for k, v in cache.items():
		if v.get('state') == 'na' and 'MP4' in (v.get('detail') or ''):
			continue
		if v.get('state') in ('yes', 'no', 'forced'):
			if v.get('subs') is not None:
				if lang and v.get('lang') != now:
					v = dict(v, lang=now, **probe.look(v['subs'], lang))
			elif v.get('lang', 'Spanish') != now or not only_subs:
				continue
		out[k] = v
	return out


def _save_cache(new):
	"""Add these checks to the saved ones (others may have been saved meanwhile: a check ahead, the list)."""
	try:
		with open(CACHE) as f:
			cache = json.load(f)
	except (OSError, ValueError):
		cache = {}
	cache.update(new)
	if len(cache) > CACHE_MAX:
		for k in sorted(cache, key=lambda k: cache[k].get('t', 0))[:len(cache) - CACHE_MAX]:
			del cache[k]
	try:
		os.makedirs(paths.STATE, exist_ok=True)
		tmp = CACHE + '.tmp'
		with open(tmp, 'w') as f:
			json.dump(cache, f)
		os.replace(tmp, CACHE)
	except OSError as e:
		log('could not save checks: %s' % e, xbmc.LOGWARNING)


def check_key(row, meta):
	h = (row['item'].get('hash') or row['key'] or '').lower()
	if meta.get('mediatype') == 'episode':
		return '%s:%s:%s' % (h, meta.get('season'), meta.get('episode'))
	return h


# --- the window ----------------------------------------------------------------------------------------------------

class SourceList(xbmcgui.WindowXMLDialog):
	def __init__(self, *args, **kwargs):
		super().__init__(*args)
		self.meta = kwargs['meta']
		self.prescrape = kwargs.get('prescrape')
		self.dl_mode = xbmcgui.Window(10000).getProperty('lumen.dl.mode')
		from lumen import sublang
		self.subs_on, self.audio_on = not config_off(SUBS_OFF), not config_off(AUDIO_OFF)
		self.inside = self.subs_on or self.audio_on  # look inside files at all
		self.look = sublang.look_langs() if self.subs_on else []
		self.alook = sublang.audio_langs() if self.audio_on else []
		self.cache = _load_cache()
		self.rows = ordered_rows(kwargs['results'], self.meta, self.cache)
		self.selected = (None, '')
		self.filter = None
		self.cached_only = any(r['state'] == 'uncached' for r in self.rows)  # hides only what is known uncached
		self.view = []
		self.closing = False
		self.busy_key = None
		self.lock = threading.Lock()
		self.starting = self.cancelled = False
		self.auto = checkgate.automatic()  # Check sources: Automatically

	# building
	def onInit(self):
		self.list = self.getControl(LIST)
		self._look_props()
		self._header()
		self._fill(focus_list=True)
		threading.Thread(target=self._watch, name=CHECK_THREAD, daemon=True).start()

	def _look_props(self):
		"""The pills' places and codes (Includes_LumenSrcPills.xml): one per language looked for, subtitles then audio.
		lumen.src.layout / alayout: n<count>w<the wide one, 0: none> (Spanish: LATAM is wider); lumen.src.aclass:
		s<subtitle pills>, where the audio pills start in a row."""
		from lumen import sublang
		home = xbmcgui.Window(10000)
		for prefix, langs, layout in (('lc', self.look, 'layout'), ('ac', self.alook, 'alayout')):
			wide = next((i + 1 for i, lg in enumerate(langs) if sublang.wide(lg)), 0)
			home.setProperty('lumen.src.' + layout, 'n%dw%d' % (len(langs), wide) if langs else '')
			for i in range(sublang.LOOK_MAX):
				home.setProperty('lumen.src.%s%d' % (prefix, i + 1), sublang.chip(lang=langs[i]) if i < len(langs) else '')
		home.setProperty('lumen.src.aclass', 's%d' % len(self.look))

	def _header(self):
		m = self.meta
		episode = m.get('mediatype') == 'episode'
		self.setProperty('src.fanart', m.get('fanart') or '')
		# one line: the show (dim), the episode, "Season 4, Episode 3" (dim); a movie: its title and year
		self.setProperty('src.show', (m.get('title') or '') if episode and m.get('ep_name') else '')
		self.setProperty('src.title', (m.get('ep_name') or m.get('title') or '') if episode else (m.get('title') or ''))
		self.setProperty('src.se', (t('Season %s, Episode %s') % (m.get('season'), m.get('episode'))) if episode else str(m.get('year') or ''))
		parts = [t('1 source') if len(self.rows) == 1 else t('%d sources') % len(self.rows)]
		per = {}  # cached rows per debrid service, in POV's priority order (its first rows come first)
		for r in self.rows:
			if r['state'] in ('cached', 'cloud'):
				name = DEBRIDS.get(r['item'].get('debrid'), '') if r['state'] == 'cached' else t('your cloud')
				per[name] = per.get(name, 0) + 1
		for i, (name, n) in enumerate(per.items()):
			if i == 0:
				parts.append(t('%d cached on %s') % (n, name) if name else t('%d cached') % n)
			else:
				parts.append(t('%d on %s') % (n, name or 'debrid'))
		try:
			parts.append(t('found in %.1f s') % float(m.get('scrape_time')))
		except (TypeError, ValueError):
			pass
		self.setProperty('src.meta', '   ·   '.join(parts))
		self.setProperty('src.mode', t('Choose a source to download') if self.dl_mode else '')
		label = {'season': t('Download season'), '': '▶  ' + t('Play')}.get(self.dl_mode, t('Download'))
		self.getControl(PRIMARY).setLabel(label)
		self.setProperty('src.dl_mode', '1' if self.dl_mode else '')

	def _visible(self, row):
		if self.cached_only and row['state'] == 'uncached' and not row.get('found_uncached'):
			return False
		return self.filter is None or row['bucket'] == self.filter

	def _fill(self, focus_list=False):
		base = [r for r in self.rows if not (self.cached_only and r['state'] == 'uncached' and not r.get('found_uncached'))]
		for cid, bucket in CHIPS.items():
			n = len(base) if bucket is None else sum(1 for r in base if r['bucket'] == bucket)
			name = t('All') if bucket is None else bucket
			self.setProperty('src.chip.%d' % cid, ('%s  [COLOR 80A0A0A8]%d[/COLOR]' % (name, n)) if n or bucket is None else '')
		if self.filter and not any(r['bucket'] == self.filter for r in base):
			self.filter = None
		self.setProperty('src.filter', str(next(c for c, b in CHIPS.items() if b == self.filter)))
		self.setProperty('src.cached_only', '1' if self.cached_only else '')
		self.setProperty('src.has_uncached', '1' if any(r['state'] == 'uncached' and not r.get('found_uncached') for r in self.rows) else '')
		self.view = [r for r in self.rows if self._visible(r)]
		if self.prescrape:
			self.view.append({'key': 'full', 'full': True})
		items = [self._listitem(r) for r in self.view]
		self.list.reset()
		self.list.addItems(items)
		self.setProperty('src.empty', '' if self.view else '1')
		if focus_list and self.view:
			self.setFocusId(LIST)

	def _listitem(self, row):
		li = xbmcgui.ListItem(row.get('l1') or t('Search all providers'))
		row['li'] = li
		if row.get('full'):
			li.setProperties({'full': '1', 'l1': t('Search all providers'), 'l2': t('These are only your cloud and quick results'),
			                  'tile_q': '…', 'section': t('More')})
			return li
		li.setProperties(self._row_props(row))
		self._show_check(row)
		return li

	def _row_props(self, row):
		n = len(row['providers'])
		cached = row['state'] in ('cached', 'cloud')
		section = {'cached': t('cached'), 'cloud': t('in your cloud'), 'unchecked': t('not checked yet'), 'uncached': t('not cached')}
		# second line: the release name, or the pills once the file is checked (L_SrcRow); under the size, the release
		# group (the provider when there is none), after a word when it didn't work or is last episode's release
		where = row['group'] or DEBRIDS.get(row['item'].get('debrid'), '') or row['providers'][0] + (' +%d' % (n - 1) if n > 1 else '')
		note = t('Didn\'t work') if row.get('dead') else t('Same release') if row.get('same') else ''
		return {
			'tile_q': row['tile_q'], 'tile_sub': row['tile_sub'], 'l1': row['l1'], 'size': row['size'],
			'l2': row['short'] or row['l2'], 'prov': ' · '.join(p for p in (note, where) if p),
			'cached': '1' if cached else '', 'section': '%s · %s' % (row['bucket'], section.get(row['state'], t('direct'))),
			'fname': row['item'].get('name') or '', 'f_size': row['size'] or '—', 'f_from': row['from'],
			'f_video': row['video'], 'f_audio': row['audio'],
			'f_found': ', '.join(row['providers'][:2]) + (' +%d' % (n - 2) if n > 2 else ''),
			'f_status': t('Didn\'t work a moment ago') if row.get('dead') else t('Same release as last episode') if row.get('same') and row['state'] in ('cached', 'cloud') else row['status']}

	def _show_check(self, row):
		"""The row's pills and the panel's lower part (script-lumen-sources.xml): one block (in_mode one: in_head,
		in_text) when there is nothing to look inside, or a section each for the subtitles and the audio (in_mode two:
		s_state / a_state off | reading | done, s_head, s_text, a_head, a_text)."""
		li = row.get('li')
		if li is None or row.get('full'):
			return
		props = dict(BLANK)
		res = row.get('check') or self.cache.get(check_key(row, self.meta))
		if not self.inside:
			props.update(in_mode='one', in_head=t('Not checked'),
			             in_text=t('Check built-in subtitles and Check audio tracks are off: Lumen settings > Sources.'))
		elif row.get('waiting') and not res and not row.get('checking'):
			name = DEBRIDS.get(checkgate.service(row['item']), t('your debrid service'))
			props.update(in_mode='one', in_head=t('Waiting to check'), in_text={
				'budget': t('Lumen has made as many checks on %s in the last 5 minutes as Lumen settings > Sources allows. '
				            'It checks this one as soon as it can.') % name,
				'pause': t('%s gave no link several times in a row, so Lumen waits a few minutes before checking '
				           'there again.') % name}.get(row['waiting'], t('It starts when the checks running now end.')))
		elif row['state'] not in CHECKABLE:
			uncached = row['state'] == 'uncached'
			props.update(in_mode='one', in_head=t('Not cached') if uncached else t('Nothing to check'),
			             in_text=t('There is no file to look inside until it is.') if uncached else '')
		elif res and not row.get('checking') and res['state'] not in ('yes', 'no', 'forced'):
			props.update(in_mode='one', in_head=res['heading'], in_text=res.get('detail', ''))
		else:
			props['in_mode'] = 'two'
			reading = row.get('checking') or not res
			for on, p, pill, langs in ((self.subs_on, 's', 'ls', self.look), (self.audio_on, 'a', 'as', self.alook)):
				if not on:
					props.update({p + '_state': 'off', p + '_head': t('Off: Lumen settings > Sources > %s') % (
						t('Check built-in subtitles') if p == 's' else t('Check audio tracks'))})
				elif reading:
					props.update({p + '_state': 'reading', p + '_head': t('Reading the file…')})
					if row.get('checking'):
						props.update({'%s%d' % (pill, i + 1): 'checking' for i in range(len(langs))})
			if not reading:
				if self.subs_on:
					props.update(self._subs_props(res), s_state='done')
				if self.audio_on:
					from lumen import probe
					props.update(probe.audio_panel(res, self.alook), a_state='done')
		li.setProperties(props)

	def _subs_props(self, res):
		"""The subtitle pills and the panel's subtitle section for a check."""
		from lumen import probe, sublang
		if res.get('subs') is not None:
			got = probe.panel(res, self.look)
			return dict({k: v for k, v in got.items() if k[:2] in ('lc', 'ls')}, s_head=got['chk_head'], s_text=got['chk_l1'])
		state = res['state']  # an older check: the subtitle language's answer only
		code = (res.get('code') or sublang.chip(res.get('kinds'))) if state == 'yes' else ''
		other = res.get('other', '')
		return {'lc1': code, 'ls1': 'yes' if state == 'yes' else 'no', 's_head': res['heading'],
		        's_text': (t('Also: %s') % other) if other and other not in ('No subtitles inside', t('No subtitles inside')) else other}

	# the 1-second check
	def _watch(self):
		"""Starts the checks: the row rested on for CHECK_AFTER seconds, then (Check sources: Automatically) the
		cached rows from the top, as many at a time as checkgate lets each service have."""
		last, since = None, 0
		while not self.closing and not xbmc.Monitor().abortRequested():
			time.sleep(0.15)
			try:
				pos = self.list.getSelectedPosition() if self.getFocusId() in (LIST, PRIMARY, DOWNLOAD, MORE) else -1
			except Exception:
				continue
			if pos != last:
				last, since = pos, time.time()
			if not self.inside:
				continue
			# the row rested on goes first; with Automatically every cached row is checked anyway, so at once
			rest = 0 if self.auto else CHECK_AFTER
			focused = self.view[pos] if 0 <= pos < len(self.view) and time.time() - since >= rest else None
			todo = [focused] if focused is not None and self._wants(focused, True) else []
			if self.auto:
				todo += [r for r in self.view if r is not focused and self._wants(r, False)]
			waiting = set()  # services with no room this pass
			for row in todo:
				svc = checkgate.service(row['item'])
				token = None if svc in waiting else checkgate.acquire(svc)
				if token is None:
					waiting.add(svc)
					if row is focused:
						why = checkgate.why(svc) or 'busy'
						if row.get('waiting') != why:
							row['waiting'] = why
							self._show_check(row)
					continue
				row.pop('waiting', None)
				row['checking'] = True
				threading.Thread(target=self._check_paced, args=(row, svc, token), name=CHECK_THREAD, daemon=True).start()

	def _wants(self, row, focused):
		"""A row with nothing known of its inside yet. Not rested on: cached or in the cloud only (a source of unknown
		state could be uncached, and adding one counts against TorBox's 60 uncached adds an hour)."""
		if row.get('full') or row['state'] not in CHECKABLE or row.get('check') or row.get('checking') or row.get('failed'):
			return False
		if not focused and row['state'] == 'unchecked':
			return False
		if 'known' not in row:  # checked before (the cache): worked out once, not on every pass
			row['known'] = bool(self.cache.get(check_key(row, self.meta)))
		return not row['known']

	def _check_paced(self, row, svc, token):
		try:
			self._check(row)
		finally:
			checkgate.release(svc, token, not row.get('no_link'))

	def _check(self, row, again=False):
		row['checking'] = True
		self._show_check(row)
		res = check_row(row, self.meta)
		if row.get('li') is not None:
			row['li'].setProperties(self._row_props(row))
		if res['state'] not in ('error', 'uncached'):
			with self.lock:
				self.cache[check_key(row, self.meta)] = res
				_save_cache(self.cache)
		self._show_check(row)

	def _resolve(self, row):
		return resolve(row, self.meta)

	# actions
	def _row(self):
		pos = self.list.getSelectedPosition()
		return self.view[pos] if 0 <= pos < len(self.view) else None

	def _choose(self, row, mode=None):
		if row is None:
			return
		if row.get('full'):
			self.selected = ('perform_full_search', '')
			return self.close()
		item = dict(row['item'])
		if row['state'] == 'uncached' and str(item.get('url', '')).startswith('magnet'):
			if xbmcgui.Dialog().yesno(t('Not cached'), t('This torrent isn\'t ready on %s yet. Add it to your cloud so it starts '
			                          'downloading there?') % DEBRIDS.get(item.get('debrid'), t('your debrid service')),
			                          nolabel=t('Back'), yeslabel=t('Add to cloud')):
				from modules.debrid import Source
				Source(item, self.meta).manual_add_magnet_to_cloud()
			return
		if mode or self.dl_mode:
			if mode:
				xbmcgui.Window(10000).setProperty('lumen.dl.mode', mode)
			self.selected = ('play', item)
			return self.close()
		if self.starting:
			return
		self.starting, self.cancelled = True, False
		threading.Thread(target=self._start_thread, args=(row,), name=CHECK_THREAD, daemon=True).start()

	def _start_thread(self, chosen):
		"""Play: the chosen source, or the most similar next ones when it fails (fallback.py), with the overlay."""
		picked = start(self.rows, chosen, self.meta, self._report, lambda: self.cancelled or self.closing)
		self.setProperty('src.start', '')
		self.starting = False
		if picked:
			self.selected = ('play', picked)
			self.close()
		elif not self.cancelled:
			for row in self.rows:  # say which ones failed
				if row.get('dead') and row.get('li') is not None:
					row['li'].setProperties(self._row_props(row))
			xbmcgui.Dialog().notification(t('Couldn\'t play it'), t('None of the sources tried worked. Choose another.'),
			                              xbmcgui.NOTIFICATION_WARNING, 5000, False)

	def _report(self, n, total, row, note):
		self.setProperty('src.start.head', t('Opening the source…') if n == 1 else t('Trying another source…'))
		self.setProperty('src.start.src', describe_short(row))
		self.setProperty('src.start.note', note)
		self.setProperty('src.start.count', (t('Source %d of %d') % (n, total)) if total > 1 else '')
		self.setProperty('src.start', '1')

	def _more(self):
		row = self._row()
		if row is None or row.get('full'):
			return
		episode = self.meta.get('mediatype') == 'episode'
		options = []
		if row['state'] in CHECKABLE and self.inside:
			options.append((t('Check subtitles again') if self.subs_on else t('Check the file again'), 'check'))
		downloads_on = bool(xbmcgui.Window(10000).getProperty('lumen.dl.enabled'))  # gear menu: Downloads on/off
		if row['state'] in ('cached', 'cloud', 'unchecked', 'direct') and not self.dl_mode and downloads_on:
			options.append((t('Download'), 'download'))
			if row['pack'] and episode and row['item'].get('package') == 'season':
				options.append((t('Download the whole season'), 'season'))
		if row['item'].get('package') in ('season', 'show', 'true') and row['state'] == 'cached':
			options.append((t('Choose a file from the pack'), 'browse'))
		if str(row['item'].get('url', '')).startswith('magnet'):
			options.append((t('Add to your debrid cloud'), 'cloud'))
		if self.subs_on:
			options.append((t('Show if files have subtitles in…'), 'look'))
		if self.audio_on:
			options.append((t('Show if files have audio in…'), 'alook'))
		if not options:
			return
		choice = xbmcgui.Dialog().contextmenu([o[0] for o in options])
		if choice < 0:
			return
		action = options[choice][1]
		if action == 'check':
			row.pop('check', None)
			row.pop('failed', None)
			self.cache.pop(check_key(row, self.meta), None)
			threading.Thread(target=self._check, args=(row, True), name=CHECK_THREAD, daemon=True).start()
		elif action in ('look', 'alook'):
			self._change_look(audio=action == 'alook')
		elif action == 'download':
			self._choose(row, '1')
		elif action == 'season':
			self._choose(row, 'season')
		elif action == 'browse':
			from modules.debrid import Source
			link = Source(row['item'], self.meta).browse_packs(row['item'].get('highlight', ''))
			if link and link != 'cancel':
				self.selected = ('play', dict(row['item'], unrestricted_link=link))
				self.close()
		elif action == 'cloud':
			from modules.debrid import Source
			Source(row['item'], self.meta).manual_add_magnet_to_cloud()

	def _change_look(self, audio=False):
		"""More > Show if files have subtitles in / audio in: the same settings as Lumen settings'; the rows show them
		at once from what their checks kept (older checks, which kept one language's answer, are checked again when
		rested on)."""
		from lumen import sublang
		if audio:
			if sublang.pick_audio():
				self.alook = sublang.audio_langs()
				self._look_props()
				for row in self.view:
					self._show_check(row)
			return
		if not sublang.pick_look():
			return
		self.look = sublang.look_langs()
		self.cache = _load_cache()
		for row in self.rows:
			row.pop('known', None)  # worked out again from the reloaded cache (_wants)
			if row.get('check') and row['check'].get('subs') is None and row['check'].get('state') in ('yes', 'no', 'forced'):
				row.pop('check')
		self._look_props()
		for row in self.view:
			self._show_check(row)

	def onClick(self, cid):
		if self.starting:
			return
		if cid in (LIST, PRIMARY):
			self._choose(self._row())
		elif cid == DOWNLOAD and xbmcgui.Window(10000).getProperty('lumen.dl.enabled'):
			self._choose(self._row(), '1')
		elif cid == MORE:
			self._more()
		elif cid in CHIPS:
			self.filter = CHIPS[cid]
			self._fill()
		elif cid == TOGGLE:
			self.cached_only = not self.cached_only
			self._fill()

	def onAction(self, action):
		aid = action.getId()
		if self.starting:  # trying sources: Back stops, the rest waits
			if aid in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU, 92):
				self.cancelled = True
				self.setProperty('src.start.head', t('Cancelling…'))
			return
		if aid in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU, 92):
			self.selected = (None, '')
			self.close()
		elif aid in (xbmcgui.ACTION_CONTEXT_MENU, xbmcgui.ACTION_MOUSE_LONG_CLICK) and self.getFocusId() == LIST:
			self._more()

	def close(self):
		self.closing = True
		super().close()


def _no_store_during_checks():
	"""POV's resolver asks settings whether to keep the torrent in the cloud; checks answer no."""
	from modules import settings
	if getattr(settings, '_lumen_wrapped', False):
		return
	torrent, usenet = settings.store_resolved_torrent_to_cloud, getattr(settings, 'store_resolved_usenet_to_cloud', None)

	def store_torrent(debrid):
		return False if threading.current_thread().name == CHECK_THREAD else torrent(debrid)
	settings.store_resolved_torrent_to_cloud = store_torrent
	if usenet:
		def store_usenet(debrid):
			return False if threading.current_thread().name == CHECK_THREAD else usenet(debrid)
		settings.store_resolved_usenet_to_cloud = store_usenet
	settings._lumen_store_torrent = torrent
	settings._lumen_wrapped = True


def store_to_cloud(item):
	"""The check skipped POV's "store torrent in the cloud"; do it now that the source is played."""
	try:
		from modules import settings
		from modules.debrid import import_debrid
		key = item.get('debrid') or ''
		store = getattr(settings, '_lumen_store_torrent', settings.store_resolved_torrent_to_cloud)  # unwrapped
		if key and str(item.get('url', '')).startswith('magnet') and store(key):
			threading.Thread(target=import_debrid(key).create_transfer, args=(item['url'],)).start()
	except Exception as e:
		log('store to cloud skipped: %r' % e, xbmc.LOGWARNING)


def resolve(row, meta, fresh=False):
	"""Resolve as POV's Play does. In a CHECK_THREAD thread the torrent is never stored in the debrid cloud (checks
	are only a look; Play stores it once a source is chosen: store_to_cloud). fresh: skip the link the
	subtitle check resolved earlier."""
	if not fresh and row.get('link') and time.time() - row.get('link_t', 0) < 3 * 3600:
		return row['link']
	item = row['item']
	if item.get('scrape_provider') == 'aiostreams':
		link = item.get('unrestricted_link') or item.get('url_dl')
	else:
		from modules.debrid import Source
		link = (None if fresh else item.get('unrestricted_link')) or Source(item, meta).resolve_sources()
	if link:
		row['link'], row['link_t'] = link, time.time()
	return link


def check_row(row, meta):
	"""Resolve the row's source (as Play would, never storing it in the cloud: run it in a CHECK_THREAD thread) and
	read what is inside (probe.check). Updates the row (check, state, failed) and returns the result."""
	started = time.time()
	try:
		link = resolve(row, meta)
		if not link and row['state'] == 'unchecked':
			res = {'state': 'uncached', 'heading': t('Not cached'), 'detail': t('%s doesn\'t have this file ready.') % DEBRIDS.get(row['item'].get('debrid'), t('The debrid service'))}
		elif not link:
			row['no_link'] = row['state'] in ('cached', 'cloud')
			disc = re.search(r'(?i)blu-?ray[ ._-]?disc|\bbdmv\b|\bm2ts\b|\bbd(?:25|50|66|100)\b|\biso\b|complete[ ._-]bluray', row['item'].get('name') or '')
			res = {'state': 'error', 'heading': t('Can\'t be played'),
			       'detail': t('It is a Blu-ray disc copy, which POV can\'t play.') if disc else t('POV couldn\'t get a playable file from it.')}
		else:
			from lumen import probe, sublang
			res = probe.check(link)
			res['lang'] = (sublang.current() or {}).get('name')
	except Exception as e:
		log('check failed: %r' % e, xbmc.LOGWARNING)
		res = {'state': 'error', 'heading': t('Couldn\'t check this source'), 'detail': str(e)[:120]}
	row['checking'] = False
	row['check'] = res
	if res['state'] == 'uncached':  # the check was also the cache check
		row['state'], row['status'], row['found_uncached'] = 'uncached', res['detail'], True
	elif row['state'] == 'unchecked':
		row['state'], row['status'] = 'cached', t('Cached on %s') % DEBRIDS.get(row['item'].get('debrid'), 'debrid')
	if res['state'] in ('error', 'uncached'):
		row['failed'] = True
	else:
		res['t'] = int(time.time())
	log('%s: %s (%.1f s)' % (row['item'].get('name'), res['heading'], time.time() - started))
	return res


PRECHECK_TOP = 6  # sources checked ahead, from the top of the list
PRECHECK_WAIT = 90  # seconds the checks ahead wait for room on a service (checkgate) before leaving the rest
PRECHECKED = 'lumen.prechecked'  # Home window property: {title key: time} of the titles checked ahead lately
PRECHECK_AGAIN = 30 * 60


def precheck(results, meta):
	"""POV searched out of sight (Up Next getting the next episode ready, or a title's page opened: ahead.py): check
	the top PRECHECK_TOP cached sources of the list now (paced by checkgate), so the list opens with what they have inside, and the automatic
	pick and the swaps (fallback.py) know it. Called in POV's process; returns when done."""
	from lumen import fallback, sublang
	if config_off('lumen_precheck_off') or config_off('lumen_lite') or (config_off(SUBS_OFF) and config_off(AUDIO_OFF)):
		return
	key = fallback.title_key(meta)
	home = xbmcgui.Window(10000)
	try:
		done = json.loads(home.getProperty(PRECHECKED) or '{}')
	except ValueError:
		done = {}
	now = time.time()
	done = {k: v for k, v in done.items() if now - v < PRECHECK_AGAIN}
	if key in done:
		log('checked ahead already: %s' % key)
		return
	done[key] = now
	home.setProperty(PRECHECKED, json.dumps(done))
	sublang.use(meta)
	_no_store_during_checks()
	cache = _load_cache()
	rows = [r for r in ordered_rows(results, meta, cache) if r['state'] in ('cached', 'cloud') and not r.get('dead')][:PRECHECK_TOP]
	todo = [r for r in rows if not cache.get(check_key(r, meta))]
	log('checking ahead: %s, %d of the top %d sources' % (key, len(todo), len(rows)))
	found, lock = {}, threading.Lock()
	give_up = time.time() + PRECHECK_WAIT

	def take():
		"""The next row whose service has room now (checkgate), with its token; (None, None) when none has."""
		with lock:
			for row in todo:
				svc = checkgate.service(row['item'])
				token = checkgate.acquire(svc)
				if token:
					todo.remove(row)
					return row, svc, token
		return None, None, None

	def work():
		while True:
			with lock:
				if not todo:
					return
			row, svc, token = take()
			if row is None:
				if time.time() > give_up:
					return
				time.sleep(1)
				continue
			try:
				res = check_row(row, meta)
			finally:
				checkgate.release(svc, token, not row.get('no_link'))
			if res['state'] not in ('error', 'uncached'):
				with lock:
					found[check_key(row, meta)] = res
	threads = [threading.Thread(target=work, name=CHECK_THREAD, daemon=True) for _ in range(checkgate.at_once())]
	for th in threads:
		th.start()
	for th in threads:
		th.join(PRECHECK_WAIT + 60)
	if todo:
		log('checked ahead: %d left for the source list (their services had no room)' % len(todo))
	if found:
		_save_cache(found)
	log('checked ahead: %s, %d saved' % (key, len(found)))


def config_off(name):
	return xbmc.getCondVisibility('Skin.HasSetting(%s)' % name)


def describe_short(row):
	"""One line for what is being tried: '1080p · Apple TV+ WEB-DL, by NTb · 3.0 GB'."""
	return ' · '.join(p for p in (row.get('bucket'), row.get('from'), row.get('size')) if p)


def _try(row, meta):
	"""(link, '') when the source gives a link that answers, else (None, why)."""
	from lumen import fallback
	name = DEBRIDS.get(row['item'].get('debrid'), '') or t('the debrid service')
	try:
		link = resolve(row, meta)
	except Exception as e:
		log('resolve failed: %r' % e, xbmc.LOGWARNING)
		link = None
	if not link:
		return None, t('%s gave no link') % name
	if not str(link).startswith(('http://', 'https://')):
		return link, ''  # a local or plugin path: Kodi opens it
	ok, why = fallback.reachable(link)
	if not ok and row.get('link_t', 0) and time.time() - row['link_t'] > 60:  # an older link from the check: ask again
		link = resolve(row, meta, fresh=True)
		ok, why = fallback.reachable(link) if link else (False, why)
	return (link, '') if ok else (None, why)


def start(rows, chosen, meta, report, cancelled=lambda: False):
	"""Play `chosen`, or when it fails the most similar next ones (fallback.candidates), MAX_TRIES at most.
	report(n, total, row, note) says what is being tried. Returns POV's item with its working link, or None."""
	from lumen import fallback, releases
	queue = [chosen] + fallback.candidates(rows, chosen, fallback.failed(meta))[:fallback.MAX_TRIES - 1]
	note = ''
	for n, row in enumerate(queue, 1):
		if cancelled():
			return None
		report(n, len(queue), row, note)
		started = time.time()
		link, why = _try(row, meta)
		if cancelled():
			return None
		if link:
			item = dict(row['item'])
			item['unrestricted_link'] = link  # POV plays it at once, without its own loop
			if threading.current_thread().name == CHECK_THREAD:  # resolved without storing: store it now
				store_to_cloud(item)
			releases.chosen(meta, row)
			log('start: %s (source %d of %d, %.1f s)' % (item.get('name'), n, len(queue), time.time() - started))
			if n > 1:
				xbmcgui.Dialog().notification(t('Playing another source'), describe_short(row), xbmcgui.NOTIFICATION_INFO, 4000, False)
			return item
		row['dead'] = True
		fallback.note(meta, fallback.file_key(row['item']))
		log('start: %s failed: %s' % (row['item'].get('name'), why), xbmc.LOGWARNING)
		note = t('The previous one didn\'t work: %s.') % why
	return None


def ordered_rows(results, meta, cache):
	"""The rows, described and in list order: for an episode, the cached sources of the release that last had
	subtitles for this show first (releases.py, tagged in their second line), then by quality and cache state."""
	from lumen import fallback, releases
	rows = merge(results)
	dead = fallback.failed(meta)
	last = releases.last(meta.get('tmdb_id')) if meta.get('mediatype') == 'episode' else None
	for row in rows:
		row.update(describe(row['item'], meta))
		if row['state'] == 'unchecked' and cache.get(check_key(row, meta)):  # checked on an earlier visit: it resolved then
			row['state'], row['status'] = 'cached', t('Cached on %s') % DEBRIDS.get(row['item'].get('debrid'), 'debrid')
		if fallback.file_key(row['item']) in dead:  # failed a moment ago (fallback.py)
			row['dead'] = True
		if releases.same_release(last, row):
			row['same'] = True
	order = {'cached': 0, 'cloud': 0, 'unchecked': 1, 'direct': 1, 'uncached': 2}
	rows.sort(key=lambda r: (bool(r.get('dead')), not (r.get('same') and r['state'] in ('cached', 'cloud')),
	                         QUALITY_RANK.get(r['bucket'], 3), order.get(r['state'], 1)))
	return rows


AUTOPICK = 'lumen.autopick'  # Home window property: pick by itself for this title (fallback.title_key)


def autopick(results, meta):
	"""Pick by itself, when asked for this title: by Up Next's "Pick automatically", or by the service reopening a
	title whose source failed to play (fallback.py). The first cached row (the release that last had
	subtitles first), or after a failure the most similar to the failed one; tried like Play, saying so in
	notifications. None: show the list (nothing cached, nothing worked, or not asked)."""
	from lumen import fallback
	home = xbmcgui.Window(10000)
	asked = home.getProperty(AUTOPICK)
	if not asked:
		return None
	home.clearProperty(AUTOPICK)
	if asked != fallback.title_key(meta):
		return None
	cache = _load_cache()
	rows = ordered_rows(results, meta, cache)
	for r in rows:  # what earlier visits found inside (subtitles, audio languages): the most similar source uses it
		if r['state'] in CHECKABLE and not r.get('check'):
			r['check'] = cache.get(check_key(r, meta))
	like = fallback.like(meta)
	pool = fallback.candidates(rows, like, fallback.failed(meta)) if like else rows
	row = next((r for r in pool if r['state'] in ('cached', 'cloud') and not r.get('dead')), None)
	if row is None:
		log('automatic pick: nothing cached left, showing the list')
		return None
	log('automatic pick: %s%s' % (row['item'].get('name'), ' (same release as last episode)' if row.get('same') else ''))

	def report(n, total, r, note):
		if n > 1 or like:
			xbmcgui.Dialog().notification(t('Trying another source…') if n > 1 or like else t('Opening the source…'),
			                              describe_short(r), xbmcgui.NOTIFICATION_INFO, 6000, False)
	picked = start(rows, row, meta, report)
	if not picked:
		xbmcgui.Dialog().notification(t('Couldn\'t play it'), t('None of the sources tried worked. Choose another.'),
		                              xbmcgui.NOTIFICATION_WARNING, 5000, False)
		return None
	return ('play', picked)


def run(results, meta, prescrape=False):
	"""What POV's SourceResults.run() returns. Raises if the window can't be shown (POV then shows its own)."""
	from lumen import sublang
	sublang.use(meta)  # the subtitle language may be this title's original one (Kodi's setting)
	if sublang.following_original():
		sublang.show_code()
	_no_store_during_checks()
	picked = autopick(results, meta)
	if picked:
		return picked
	import xbmcvfs
	path = xbmcvfs.translatePath('special://home/addons/plugin.video.lumen')
	if not xbmc.getSkinDir() == 'skin.lumen':
		raise RuntimeError('Lumen\'s source list needs the Lumen skin')
	window = SourceList(XML, path, 'Default', '1080i', results=results, meta=meta, prescrape=prescrape)
	try:
		window.doModal()
		return window.selected
	finally:
		window.closing = True
		del window
