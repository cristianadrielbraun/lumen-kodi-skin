"""Lumen's source list: replaces POV's results window (see povpatch.py, modules/sources.py display_results).

POV still scrapes, sorts and filters; it hands its results to run() and gets back what its own window would
return: ('play', source) | ('perform_full_search', '') | (None, ''). Then POV resolves and plays, or Lumen's
download patches take over (Window(Home).Property(lumen.dl.mode)). Runs inside POV's Python, so POV's modules
(modules.debrid ...) are importable here. If anything here fails, POV opens its own window instead.

The window has four looks, each a file of the skin's (LOOKS; tools/build_sources.py): a list with a panel, lines that open, a shelf for each
quality, or one source written large with a narrow list beside it. Lumen settings > Playback > Source list has which, and whether up to four
suggestions (picks.py) come first: a button under them leads to the list, and Back from there to them.
  - the same file from several providers (same info hash) is one row, "Torrentio +2";
  - each row is described from POV's tags and the release name: quality tile with where it comes from,
    "WEB-DL · H.264 · Dolby Digital+ 5.1", release group and short name, size;
  - chips filter by quality, a toggle hides uncached torrents;
  - the top sources may already be checked: precheck(), while Up Next gets the next episode ready or a title's
    page is open (ahead.py);
  - resting on a cached source for CHECK_AFTER seconds resolves it (as Play would) and reads its track list (MKV or MP4)
    (with Lumen settings > Playback > Sources > In the source list, look inside: the one I stop on and the top N, those are also checked by themselves,
    from the top; checkgate.py paces every check, here and ahead, within each debrid service's limits)
    (probe.py): the row's second line becomes pills, one per language looked for among the subtitles inside (up to
    three, sublang.look_langs(): Lumen settings > Playback > Sources > Show if files have subtitles in; by default the subtitle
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

from lumen import checkgate, config, curtain, dropup, fold, paths, picks, wrap
from lumen.lang import t
from lumen.store import save

FOLDS_AFTER = .4  # s: the list and the curtain under it are all there (fold.py)
CHECK_AFTER = 1.0
SUBS_OFF = 'lumen_srcsubs_off'  # Lumen settings > Playback > Sources > Check built-in subtitles off: no chips
AUDIO_OFF = 'lumen_srcaudio_off'  # Lumen settings > Playback > Sources > Check audio tracks off: no "Audio:" line. Both off: no checks
CACHE = os.path.join(paths.STATE, 'srccheck.json')
CACHE_MAX = 3000
# {value of the skin's lumen_src_look: (its window, how many rows get their details at a time)}
LOOKS = {'list': ('script-lumen-sources.xml', 9), 'unfold': ('script-lumen-sources-unfold.xml', 9), 'shelves': ('script-lumen-sources-shelves.xml', 16),
         'one': ('script-lumen-sources-one.xml', 10)}
PICKS_OFF = 'lumen_src_picks_off'  # Lumen settings > Playback > Source list > Show picks first
LIST, PRIMARY, DOWNLOAD, MORE, TOGGLE = 3100, 3201, 3202, 3203, 3006
SHELVES = 3110, 3120, 3130, 3140
TRACKS = {3211: 's', 3212: 'a'}  # List's panel: the subtitles and the audio, which open all there are
PICKS = {3: (3301, 3302, 3303), 4: (3311, 3312, 3313, 3314)}  # by which set of cards the window has
ALL = 3390  # from the picks to the list
CHIPS = {3001: None, 3002: '4K', 3003: '1080p', 3004: '720p', 3005: 'SD'}
QUALITY_RANK = {'4K': 0, '1080p': 1, '720p': 2, 'SD': 3}
CHECK_THREAD = 'lumen-check'
DEBRIDS = {'realdebrid': 'Real-Debrid', 'alldebrid': 'AllDebrid', 'premiumize': 'Premiumize', 'torbox': 'TorBox',
           'offcloud': 'Offcloud'}
CHECKABLE = ('cached', 'cloud', 'unchecked')
PANEL = 560, 'L_Small'  # how wide the panel's texts are, and their font (wrap.py)
# Every change to a row Kodi has waits for the moment between two frames when Kodi lets scripts in, and holds the picture up:
# 2 ms for up to 11 changes, but 80 ms for the 300 of a long list. So the list gets its rows with their first line only, and
# their details as many rows at a time as LOOKS says: the ones on the screen before it shows, then the nearest to the cursor.
STILL = .2  # seconds without a key before the cursor's place is asked for: that holds the picture up too
LONG_PRESS = 0x01000000  # in a key's code once it has been held down

PROVIDERS = {'torrentio': 'Torrentio', 'comet': 'Comet', 'bitmagnet': 'Bitmagnet', 'dmm': 'DMM', 'piratebay': 'Pirate Bay',
             'bitsearch': 'BitSearch', 'torz': 'Torz', 'mediafusion': 'MediaFusion', 'zilean': 'Zilean', 'knaben': 'Knaben',
             'rd_cloud': 'Your cloud', 'easynews': 'Easynews', 'aiostreams': 'AIOStreams', 'meteor': 'Meteor',
             'torrentsdb': 'TorrentsDB', 'nyaa': 'Nyaa', 'animetosho': 'AnimeTosho', 'therarbg': 'TheRARBG'}
SERVICES = (('Amazon', {'amzn', 'amazon'}), ('Netflix', {'nf', 'netflix'}), ('Disney+', {'dsnp', 'dsny', 'disney'}), ('Max', {'hmax', 'max'}),
            ('Apple TV+', {'atvp', 'aptv'}), ('Hulu', {'hulu'}), ('Peacock', {'pcok', 'peacock'}), ('Paramount+', {'pmtp', 'paramount'}),
            ('Stan', {'stan'}), ('Crave', {'crav'}), ('Sky', {'sky', 'skyshow'}), ('Crunchyroll', {'cr', 'crunchyroll'}), ('iTunes', {'itunes'}),
            ('MUBI', {'mubi'}))
NOT_GROUPS = {'dl', 'rip', 'hd', 'web', 'x264', 'x265', 'h264', 'h265', 'hevc', 'avc', 'aac', 'ddp', 'mkv', 'mp4',
              'remux', 'bluray', 'hdr', 'dv', 'atmos', 'eng', 'ita', 'spa', 'multi', '1080p', '720p', '2160p'}


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] sources: %s' % msg, level)


# --- describing a source -------------------------------------------------------------------------------------------

def _numbered(word):
	return {word} | {word + digit for digit in '0123456789'}


# What a release name says, the first line that fits: what Lumen calls it, POV's tag for it, the words for it, those with a
# separator inside, and what counts even as part of a word. Names come by the hundred, so there is no pattern search here.
KINDS = (('Remux', 'REMUX', {'remux'}, (), ()),
         ('Blu-ray', 'BLURAY', {'bluray', 'bdrip', 'brrip', 'bd25', 'bd50', 'bdmux'}, ('blu-ray',), ()),
         ('WEB-DL', '', {'webdl'}, ('web-dl',), ()),
         ('WEBRip', '', {'webrip'}, ('web-rip',), ()),
         ('WEB', 'WEB', {'web'}, (), ()),
         ('HDTV', 'HDTV', {'hdtv', 'pdtv', 'tvrip'}, (), ()),
         ('DVD', 'DVD', {'dvd', 'dvdrip', 'dvdscr'}, (), ()),
         ('CAM', '', {'cam', 'hdcam', 'ts', 'telesync', 'hdts', 'tc', 'telecine'}, (), ()))
CODECS = (('AV1', 'AV1', {'av1'}, (), ()),
          ('HEVC', 'HEVC', {'x265', 'h265', 'hevc'}, ('h.265',), ()),
          ('H.264', 'AVC', {'x264', 'h264', 'avc'}, ('h.264',), ()),
          ('XviD', 'XVID', {'xvid', 'divx'}, (), ()))
AUDIO = (('Dolby Atmos', 'ATMOS', {'atmos'}, (), ()),
         ('Dolby TrueHD', 'TRUEHD', {'truehd'}, (), ()),
         ('DTS-HD MA', 'DTS-HD MA', {'dtshdma', 'dtsma'}, ('dts-hd.ma', 'dts-hdma', 'dtshd.ma', 'dts-ma'), ()),
         ('DTS:X', 'DTS-X', {'dtsx'}, ('dts-x',), ()),
         ('DTS-HD', 'DTS-HD', {'dtshd'}, ('dts-hd',), ()),
         ('DTS', 'DTS', {'dts'}, (), ()),
         ('Dolby Digital+', 'DD+', _numbered('ddp') | {'eac3'}, ('dd+', 'e-ac-3'), ('ddp5', 'ddp2')),
         ('Dolby Digital', 'DD', _numbered('dd') | {'ac3', 'dolbydigital'}, ('dolby.digital',), ('dd5',)),
         ('AAC', 'AAC', _numbered('aac'), (), ('aac2', 'aac5')),
         ('Opus', 'OPUS', {'opus'}, (), ()),
         ('FLAC', 'FLAC', {'flac'}, (), ()))
VISION = (('Dolby Vision', 'D/VISION', {'dv', 'dovi', 'dolbyvision'}, ('dolby.vision',), ()),)
HDR = (('HDR10+', '', {'hdr10plus', 'hdr10p'}, ('hdr10+',), ()), ('HDR', 'HDR', {'hdr', 'hdr10'}, (), ()))
MULTI = {'multi', 'dual'}
WITH_CHANNELS = ('ddp', 'dd+', 'dd', 'aac', 'dts', 'truehd', 'atmos', 'opus', 'flac', 'ac3', 'ma', 'hd')  # "DDP5.1", "TrueHD.7.1"
LETTERS = frozenset('abcdefghijklmnopqrstuvwxyz0123456789')


def _apart(text, low):
	"""text is in low with no letter or digit right before or after it."""
	at = low.find(text)
	while at >= 0:
		end = at + len(text)
		if low[at - 1:at] not in LETTERS and low[end:end + 1] not in LETTERS:
			return True
		at = low.find(text, at + 1)
	return False


def _says(table, tags, words, low):
	for label, tag, any_of, parts, inside in table:
		if tag in tags or not words.isdisjoint(any_of):
			return label
		for part in parts:
			if _apart(part, low):
				return label
		for part in inside:
			if part in low:
				return label
	return ''


def _channels(tags, low):
	"""'5.1', from the name ("DDP5.1") or POV's tag, or ''."""
	for m in re.finditer(r'(?=([1-9])\.?([01])(?![0-9]))', low):
		before = low[:m.start()]
		if before.endswith(WITH_CHANNELS) or before[-1:] == '.' and before[:-1].endswith(WITH_CHANNELS):
			return '%s.%s' % m.groups()
	return next((value for tag, value in (('8CH', '7.1'), ('7CH', '6.1'), ('6CH', '5.1'), ('2CH', '2.0')) if tag in tags), '')


def describe(item, meta):
	"""Row and panel texts for one POV result."""
	name = item.get('name') or item.get('display_name') or ''
	low = re.sub(r'[._\s]+', '.', name.lower())
	words = set(re.findall('[a-z0-9]+', low))
	extra = (item.get('extraInfo') or '').upper()
	tags = {tag.strip() for tag in extra.split('|')} - {''}

	service = next((label for label, any_of in SERVICES if not words.isdisjoint(any_of)), '')
	kind = _says(KINDS, tags, words, low)
	vision = 'Dolby Vision' if '[B]D/VISION[/B]' in extra else _says(VISION, tags, words, low)
	hdr = ' · '.join(p for p in (vision, _says(HDR, tags, words, low)) if p)
	codec = _says(CODECS, tags, words, low)
	audio = _says(AUDIO, tags, words, low)
	if audio == 'Dolby Atmos' and ('TRUEHD' in tags or 'truehd' in words):
		audio = 'TrueHD Atmos'
	channels = _channels(tags, low)
	audio_full = ('%s %s' % (audio, channels)).strip() if audio else (channels and t('Audio %s') % channels)
	multi = 'MULTI-LANG' in tags or not words.isdisjoint(MULTI)

	group = ''
	g = re.search(r'-([A-Za-z0-9]{2,15})(?:\.?\[[^\]]*\])?(?:\.(?:mkv|mp4|avi|m4v|ts))?(?:\.?\[[^\]]*\])?\s*\.?$', name)
	if g and g.group(1).lower() not in NOT_GROUPS:
		group = g.group(1)

	# the release name without the title and episode code
	short = re.sub(r'\.(mkv|mp4|avi|m4v|ts)$', '', name, flags=re.I)
	cut = re.search(r'(?i)s\d{1,2}[ ._-]?e\d{1,3}(?:-e?\d{1,3})?|s\d{1,2}(?=[ ._-])|season[ ._]?\d+|(?<![0-9])(?:19|20)\d{2}(?![0-9])', short)
	if cut and cut.end() < len(short) - 3:
		short = short[cut.end():].lstrip(' ._-')
	if '[' in short:
		short = re.sub(r'\s*\[(?:eztv[^\]]*|tgx|rarbg|ettv|vtv|tvrx)\]\s*', '', short, flags=re.I)
	short = short.strip(' .')

	quality = item.get('quality') or 'SD'
	bucket = quality if quality in ('4K', '1080p', '720p') else 'SD'
	pack = item.get('package') in ('true', 'show', 'season')
	tile_sub = (service or {'Remux': 'REMUX', 'Blu-ray': 'BLU-RAY', 'WEB-DL': 'WEB', 'WEBRip': 'WEB', 'WEB': 'WEB',
	                        'HDTV': 'TV', 'DVD': 'DVD', 'CAM': 'CAM'}.get(kind, '')).upper()
	size = item.get('size') or 0
	try:
		size = float(size)
	except (TypeError, ValueError):
		size = 0
	size_label = ('%.1f GB' % size if size >= 1 else '%d MB' % round(size * 1024)) if size else (item.get('size_label') or '')
	where = ' '.join(p for p in (service, kind) if p) or t('Unknown source')
	sound = ' · '.join(p for p in (audio_full, t('Multi-language') if multi else '') if p)
	try:
		mbps = size * 8000 / float(meta.get('duration') or 0)  # duration: seconds
	except (TypeError, ValueError, ZeroDivisionError):
		mbps = 0
	return {
		'hdr': hdr, 'kind': where, 'known': bool(service or kind), 'kind_name': kind, 'codec': codec, 'sound': sound, 'mbps': mbps,
		'quality': quality, 'bucket': bucket, 'tile_q': {'4K': '4K'}.get(quality, quality if quality in ('1080p', '720p') else quality.upper()),
		'tile_sub': tile_sub, 'l2': ' · '.join(p for p in (group, short) if p),
		'group': group, 'short': short,
		'size': size_label, 'size_gb': size, 'from': t('%s, by %s') % (where, group) if group else where,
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
	if '[' in name:
		name = re.sub(r'[\s._-]*\[[^\]]*\][\s._-]*', '', name)
	name = name.strip(' .')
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


def lane(kind, states, codes, own, wide):
	"""A row's pills, the subtitles' (kind s) or the audio's (a), as the skin draws them (tools/build_srcpills.py): one picture for
	the lane, and each code in the place its pill has. states: yes | no | forced | checking, one per language looked for, none:
	no pills; codes: what was found; own: the languages' own codes, for the pills of what is missing; wide: the pill that needs
	more room (LATAM), 0 none."""
	states = [state for state in states[:len(own)] if state]
	if not states:
		return {}
	wide = wide if wide <= len(states) else 0
	letters = ''.join({'yes': 'y', 'checking': 'c'}.get(state, 'n') for state in states)
	props = {'p' + kind: '%s_n%dw%d_%s' % (kind, len(states), wide, letters), '%sv%d' % (kind, wide): '1', kind + '_busy': '1' if 'c' in letters else ''}
	for i, letter in enumerate(letters, 1):
		place = '%d%s' % (i, 'w' if i == wide else 'm' if 0 < wide < i else '')
		props['%s%s%s' % (kind, place, 'y' if letter == 'y' else 'n')] = codes[i - 1] if letter == 'y' else own[i - 1]
	return props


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


def _cache_mtime():
	try:
		return os.path.getmtime(CACHE)
	except OSError:
		return 0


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
		save(CACHE, cache)
	except OSError as e:
		log('could not save checks: %s' % e, xbmc.LOGWARNING)


def check_key(row, meta):
	h = (row['item'].get('hash') or row['key'] or '').lower()
	if meta.get('mediatype') == 'episode':
		return '%s:%s:%s' % (h, meta.get('season'), meta.get('episode'))
	return h


# --- the window ----------------------------------------------------------------------------------------------------

def look():
	"""The look of the list: Lumen settings > Playback > Source list."""
	chosen = xbmc.getInfoLabel('Skin.String(lumen_src_look)')
	return chosen if chosen in LOOKS else 'list'


def _lane_names(kind):
	return ['p' + kind, kind + '_busy', *('%sv%d' % (kind, n) for n in range(4)), *('%s%d%s%s' % (kind, n, place, state) for n in (1, 2, 3) for place in ('', 'w', 'm') for state in 'yn')]


PICK_PILLS = tuple(_lane_names('s'))  # lane()'s properties: the subtitles'
PILLS = frozenset(PICK_PILLS) | frozenset(_lane_names('a'))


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
		self.cache_mtime = _cache_mtime()
		self.cache = _load_cache()
		self.checking_keys = set()  # files being looked inside now: a twin row (the same file on another service) waits
		self.style = look()
		self.batch = LOOKS[self.style][1]
		self.rows = ordered_rows(kwargs['results'], self.meta, self.cache)
		self.selected = (None, '')
		self.filter = None
		self.cached_only = any(r['state'] == 'uncached' for r in self.rows)  # hides only what is known uncached
		self.view = []
		self.full = {'key': 'full', 'full': True}  # the last row of a list with quick results only: Search all providers
		self.painting = threading.Lock()  # who gives rows their details
		self.moved = 0  # when the last key came
		self.closing = False
		self.busy_key = None
		self.lock = threading.Lock()
		self.starting = self.cancelled = False
		self.top = checkgate.list_top()  # In the source list, look inside: the one I stop on and the top N
		self.auto = self.top > 0
		self.lists = {}  # {a list's id: its rows}: one, or one for each shelf
		self.at = {}  # {a list's id: the row its cursor was on when last asked}
		self.on_shelf = SHELVES[0]  # the one the cursor is on, or was
		self.filled = False
		self.filling = threading.Lock()
		self.said = {}  # what the skin was told of the picks and the shelves (_tell)
		wanted = not (config_off(PICKS_OFF) or self.prescrape or self.dl_mode == 'season')  # quick results only: the best may be still to come
		self.dub = sublang.dub_lang(self.meta) if wanted and self.inside and 'dub' in picks.asked() else None  # the language of the pick about audio
		self.picks = picks.choose(self.rows, self._subtitled, self._dubbed) if wanted else []
		self.pick_ids = PICKS[max(3, len(self.picks))]
		self.pick = 0  # the one the cursor was on
		self.picking = bool(self.picks)
		self.ground = self.arming = self.folds = None  # where Back leads to (fold.look), who is about to prepare that, and how it goes, once it is
		# read as the window loads
		xbmcgui.Window(10000).setProperty('lumen.src.picks', str(max(3, len(self.picks))) if self.picks else '')

	# building
	def ready(self):
		"""What the window has to know before it is on the screen."""
		self.setProperty('src.wait', '1')  # until onInit has filled it
		self.setProperty('src.bare', '1' if curtain.up() else '')
		self.setProperty('src.stage', 'picks' if self.picking else '')
		self.setProperty('src.pick', '1')
		self.setProperty('src.picks', str(len(self.picks)))
		self._look_props()
		self._header()
		if self.picks:
			self._tell_picks()

	def onInit(self):
		_list_open()  # the checks ahead leave the rest to the list (precheck)
		self.opened = time.time()
		if self.picking:
			self.setFocusId(self.pick_ids[0])
		else:
			self._fill(focus_list=True)
		self.setProperty('src.wait', '')
		threading.Thread(target=self._watch, name=CHECK_THREAD, daemon=True).start()
		self._arm()

	def _arm(self):
		"""What goes back to the page on Back gets its way there (fold.py), once what the list does now is over."""
		self.folds = None
		if self.ground:
			self.arming = timer = threading.Timer(FOLDS_AFTER, self._arm_now)
			timer.daemon = True
			timer.start()

	def _arm_now(self):
		try:
			if threading.current_thread() is self.arming and not self.closing:
				fold.arm(self, self.ground)
		except Exception as e:  # it closes as it did before
			log('the way back from the source list: %s' % e)

	def _tell(self, props):
		"""Texts for the skin that aren't a row's, many at once. Kodi takes them all between two pictures; through setProperty each would wait for the next one."""
		for name, text in props.items():
			text = str(text or '')
			if self.said.get(name, '') != text or name not in self.said:
				self.said[name] = text
				xbmc.executebuiltin('SetProperty(lumen.src.%s,"%s",home)' % (name, text.replace('\\', '\\\\').replace('"', '\\"')))

	def _subtitled(self, row):
		"""It has subtitles in the first language that is looked for, as far as is known."""
		res = self._known(row)
		if not self.look or not res or res['state'] not in ('yes', 'no', 'forced'):
			return False
		if res.get('subs') is None:  # an older check
			return res['state'] == 'yes'
		from lumen import probe
		return probe.look(res['subs'], self.look[0])['state'] == 'yes'

	def _dubbed(self, row):
		"""It has audio in the user's language, in a title made in another one, as far as is known."""
		res = self.dub and self._known(row)
		if not res:
			return False
		from lumen import probe
		return probe.audio_look(probe._audio_tracks(res) or [], self.dub)['state'] == 'yes'

	def _known(self, row):
		return row.get('check') or self.cache.get(check_key(row, self.meta))

	def _tell_picks(self, only=None):
		"""The cards. only: this row's."""
		from lumen import releases, sublang
		episode = self.meta.get('mediatype') == 'episode'
		last = releases.last(self.meta.get('tmdb_id')) if episode else None
		last = last.get('episode') if last and str(last.get('season')) == str(self.meta.get('season')) else None
		for n in range(1, len(self.pick_ids) + 1):
			row, rules = self.picks[n - 1] if n <= len(self.picks) else ({}, [])
			if only is not None and row is not only:
				continue
			props = {}
			if row:
				checked = self._check_props(row)
				un = self._unread(row, checked)
				dub = sublang.plain(self.dub, True) if self.dub else ''
				why = wrap.lines(picks.reason(rules[0], episode, last, sublang.in_sentence(self.look[0]) if self.look else '', dub), 350, 'L_Meta', most=3)
				ticks = [picks.also(rule, dub) for rule in rules[1:]]
				props = {'title': picks.title(rules[0], self.dub), 'q': row['tile_q'], 'main': row['hdr'] or row['codec'] or row['kind'], 'kind': row['kind'], 'size': row['size'],
				         'more': '+%d' % len(ticks) if ticks else '', 'un': un, 'why%d' % (why.count('[CR]') + 1): why, 'sound': row['sound'] or '—',
				         'group': row['group'] if len(ticks) < 2 else '', 'need': self._need(row) or '—', **{'t%d' % k: text for k, text in enumerate(ticks, 1)},
				         **{k: v for k, v in checked.items() if k in PICK_PILLS and not un}}
			names = 'title', 'q', 'main', 'kind', 'size', 'more', 'un', 'why1', 'why2', 'why3', 'sound', 'group', 'need', 't1', 't2', 't3', 't4', 't5', *PICK_PILLS
			self._tell({'p%d.%s' % (n, name): props.get(name) for name in names})

	def _look_props(self):
		"""What the pills need to know of the languages looked for (lane()): their own codes, and which one is wide (Spanish:
		LATAM). lumen.src.aclass: s<subtitle pills>, where the audio pills start in a row."""
		from lumen import sublang
		self.lanes = {kind: ([sublang.chip(lang=lg) for lg in langs], next((i for i, lg in enumerate(langs, 1) if sublang.wide(lg)), 0))
		              for kind, langs in (('s', self.look), ('a', self.alook))}
		xbmcgui.Window(10000).setProperty('lumen.src.aclass', 's%d' % len(self.look))

	def _header(self):
		m = self.meta
		episode = m.get('mediatype') == 'episode'
		self.setProperty('src.fanart', curtain.up() and xbmcgui.Window(10000).getProperty(curtain.UP + '.art') or m.get('fanart') or '')  # the one behind it already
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
		self.setProperty('src.primary', {'season': t('Download season'), '': '▶  ' + t('Play')}.get(self.dl_mode, t('Download')))
		self.setProperty('src.all', t('All %d sources') % len(self.rows) + '  ↓' if len(self.rows) > 1 else t('All sources') + '  ↓')
		self.setProperty('src.inside', t('Subtitles inside') if self.look else t('Audio inside') if self.alook else '')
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
			self.setProperty('src.chip.%d' % cid, (name if self.style == 'one' else '%s  [COLOR 80A0A0A8]%d[/COLOR]' % (name, n)) if n or bucket is None else '')
		if self.filter and not any(r['bucket'] == self.filter for r in base):
			self.filter = None
		self.setProperty('src.filter', str(next(c for c, b in CHIPS.items() if b == self.filter)))
		self.setProperty('src.cached_only', '1' if self.cached_only else '')
		self.setProperty('src.has_uncached', '1' if any(r['state'] == 'uncached' and not r.get('found_uncached') for r in self.rows) else '')
		self.view = [r for r in self.rows if self._visible(r)] + ([self.full] if self.prescrape else [])
		if self.style == 'shelves':
			shelves = [(bucket, [r for r in self.view if r.get('bucket') == bucket]) for bucket in QUALITY_RANK]
			shelves = [(bucket, rows) for bucket, rows in shelves if rows]
			if self.prescrape:
				if shelves:
					shelves[-1][1].append(self.full)
				else:
					shelves = [(t('More'), [self.full])]
			self.lists = dict(zip(SHELVES, (rows for _, rows in shelves)))
			for n in range(len(SHELVES)):
				bucket, rows = shelves[n] if n < len(shelves) else ('', [])
				many = sum(1 for r in rows if not r.get('full'))
				self._tell({'sh%d.q' % (n + 1): bucket, 'sh%d.n' % (n + 1): (t('1 source') if many == 1 else t('%d sources') % many) if many else ''})
		else:
			self.lists = {LIST: self.view}
			section = None
			for row in self.view:  # a line where another quality, or what isn't cached, begins
				row['starts'], section = section is not None and section != self._section(row), self._section(row)
		for row in self.view:
			if 'li' not in row:
				words = self._words(row)
				row['li'], row['due'] = xbmcgui.ListItem(words[0], words[1]), True
			else:
				row['due'] = True  # whether it begins a group may have changed
		self.at = {}
		self._paint()
		for id in SHELVES if self.style == 'shelves' else (LIST,):
			control = self.getControl(id)
			control.reset()
			control.addItems([row['li'] for row in self.lists.get(id, ())])
		self.filled = True
		self.moved = time.time()  # the cursor is on the first one
		self.setProperty('src.empty', '' if self.view else '1')
		if focus_list and self.view:
			self._focus_list()

	def _focus_list(self):
		self.setFocusId(self.on_shelf if self.style == 'shelves' else LIST)

	def _paint(self):
		"""The next rows get the details they lack, the nearest to the cursor first; those of the other shelves count as further away."""
		with self.painting:
			due = []
			for id, rows in self.lists.items():
				away = 5 * abs(SHELVES.index(id) - SHELVES.index(self.on_shelf)) if id in SHELVES else 0
				due += [(abs(i - self.at.get(id, 0)) + away, len(due) + i, row) for i, row in enumerate(rows) if row.get('due')]
			rows = [row for _, _, row in sorted(due, key=lambda d: d[:2])[:self.batch]]
			details = [self._details(row) for row in rows]  # all worked out first, so that Kodi waits once, and briefly
			for row, props in zip(rows, details):
				row['due'] = False
				self._set(row, props)

	def _show(self, row):
		"""What a row says changed. One that has no details yet gets them in its turn."""
		with self.painting:
			if row.get('due') is False:
				self._set(row, self._details(row))
		if any(row is one for one, _ in self.picks):
			self._tell_picks(row)

	def _set(self, row, props):
		had, props = row.get('shown') or {}, {k: v for k, v in props.items() if v}
		new = {**dict.fromkeys(set(had) - set(props), ''), **{k: v for k, v in props.items() if had.get(k) != v}}
		row['shown'] = props
		if new:
			row['li'].setProperties(new)

	def _words(self, row):
		"""What a list's row says first, for Kodi to have as it gets the row: the picture's format, or what else sets it apart, and the rest."""
		if row.get('full'):
			return t('Search all providers'), ''
		main, kind = self._lead(row, True), row['kind_name']  # the service is on the tile
		pack = (t('Season pack') if row['item'].get('package') == 'season' else t('Pack')) if row['pack'] else ''
		return main, ' · '.join(p for p in (pack, kind if main != kind else '', row['codec'] if not row['hdr'] and main != row['codec'] else '', row['sound']) if p)

	@staticmethod
	def _lead(row, short=False):
		"""What sets a source apart from the others of its quality: the picture's format, or without one what it was made from, or the codec."""
		return row['hdr'] or (row['kind_name'] if short else row['kind'] if row['known'] else '') or row['codec'] or row['kind']

	def _section(self, row):
		if row.get('full'):
			return t('More')
		return '%s · %s' % (row['bucket'], {'cached': t('cached'), 'cloud': t('in your cloud'), 'unchecked': t('not checked yet'), 'uncached': t('not cached')}.get(row['state'], t('direct')))

	@staticmethod
	def _need(row):
		return t('About %d Mbps') % max(1, round(row['mbps'])) if row['mbps'] else ''

	def _unread(self, row, checked):
		"""What is said where the pills would be, when there are none."""
		if row.get('dead'):
			return t("Didn't work")
		if checked.get('ps') or checked.get('pa') or not self.inside:
			return ''
		if checked.get('nochk'):
			return checked['nochk'] if self.style == 'one' else checked['nochk'].split('  ·  ')[0]  # why: only where there is room
		if row['state'] == 'uncached':
			return t('Not cached')
		if row['state'] not in CHECKABLE:
			return ''
		if checked.get('in_one'):
			return checked['in_head']
		return '' if self._known(row) else t('Not looked inside yet')

	def _details(self, row):
		starts = '1' if row.get('starts') else ''
		if row.get('full'):
			search, only = t('Search all providers'), t('These are only your cloud and quick results')
			return {'list': {'l2': only}, 'unfold': {'hdr': search, 'fname': only, 'starts': starts}, 'shelves': {'main': t('More sources'), 'kind': search},
			        'one': {'main': search, 'hero': search, 'what': only}}[self.style] | {'full': '1', 'tile_q': '…', 'section': t('More')}
		checked = self._check_props(row)
		off = '1' if row['state'] == 'uncached' or row.get('dead') else ''
		service = DEBRIDS.get(row['item'].get('debrid'), '')
		status = {'cached': t('Cached'), 'cloud': t('In your cloud'), 'unchecked': t('Not checked yet'), 'uncached': t('Not cached')}.get(row['state'], row['status'])
		if row['state'] == 'uncached' and isinstance(row['item'].get('seeders'), int):
			status = t('Not cached, %d seeders') % row['item']['seeders']
		if row.get('dead'):
			status = t("Didn't work")
		n = len(row['providers'])
		about = {'tile_q': row['tile_q'], 'size': row['size'], 'need': self._need(row) or '—', 'sound': row['sound'] or '—', 'on': service or t('Status'), 'status': status,
		         'found': ', '.join(row['providers'][:2]) + (' +%d' % (n - 2) if n > 2 else '')}
		if self.style == 'list':
			# second line: the release name, or the pills once the file is checked; under the size, the release group (the provider when
			# there is none), after a word when it didn't work or is last episode's release
			where = row['group'] or service or row['providers'][0] + (' +%d' % (n - 1) if n > 1 else '')
			note = t("Didn't work") if row.get('dead') else t('Same release') if row.get('same') else ''
			return {**about, **checked, 'tile_sub': row['tile_sub'], 'l2': row['short'] or row['l2'], 'prov': ' · '.join(p for p in (note, where) if p),
			        'cached': '1' if row['state'] in ('cached', 'cloud') else '', 'section': self._section(row), 'what': row['hdr'] or row['codec'] or t('Standard'), 'source': row['from']}
		un = self._unread(row, checked)
		if un:
			checked = {k: v for k, v in checked.items() if k not in PILLS}  # said in their place
		if self.style == 'one':
			return {**about, **{k: v for k, v in checked.items() if k in PILLS}, **self._marks(row, checked), 'main': self._lead(row),
			        'kind': row['kind'] if row['hdr'] else row['codec'] if row['known'] else '', 'hero': self._lead(row), 'what': ' · '.join(p for p in (row['from'], row['codec']) if p), 'un': un,
			        'fname': row['item'].get('name') or '', 'off': off}
		# one lane: the subtitles', or the audio's when those aren't looked for
		pills = {k: v for k, v in checked.items() if k in PILLS and (k in PICK_PILLS or not self.look)}
		if self.style == 'shelves':
			if row['state'] == 'uncached':
				about['status'] = t("Didn't work") if row.get('dead') else t('Not cached')  # no room for the seeders
			return {**about, **pills, 'main': row['hdr'] or row['codec'] or row['kind'], 'kind': row['kind'], 'group': row['group'] or '—', 'codec': row['codec'] or '—', 'sound': row['sound'], 'un': un, 'off': off}
		line = [t('Same release as last episode') if row.get('same') else '', row['from'], row['codec'], t('needs about %d Mbps') % max(1, round(row['mbps'])) if row['mbps'] else '',
		        t('found by %s') % about['found'], status if off else '']
		return {**pills, 'tile_q': row['tile_q'], 'hdr': row['hdr'], 'plain': '' if row['hdr'] else t('Standard'), 'kind': row['kind'], 'sound': row['sound'], 'size': row['size'],
		        'un': un, 'fname': row['item'].get('name') or '', 'line': ' · '.join(p for p in line if p), 'starts': starts, 'off': off, 'section': self._section(row)}

	def _marks(self, row, checked):
		"""The narrow list's two icons, for the first language of each: in the file, or not (tools/make_textures.py src_marks)."""
		if row.get('checking'):
			return {'marks': ('y' if self.look else '-') + ('y' if self.alook else '-'), 'marks_busy': '1'}
		have = ''.join('-' if not checked.get('p' + kind) else 'y' if any(checked.get('%s1%sy' % (kind, wide)) for wide in ('', 'w')) else 'n' for kind in 'sa')
		return {'marks': have if have != '--' else ''}

	def _check_props(self, row):
		"""The row's pills and the panel's lower part (script-lumen-sources.xml): one block (in_one: in_head, in_text) when
		there is nothing to look inside, or a section each for the subtitles and the audio (in_two: s_off | s_reading |
		s_done, s_head, s_text, and a_ the same)."""
		one = lambda head, text='': {'in_one': '1', 'in_head': head, 'in_text': wrap.lines(text, *PANEL, most=4)}
		res = self._known(row)
		if not self.inside:
			props = one(t('Not checked'), t('Check built-in subtitles and Check audio tracks are off: Lumen settings > Playback > Sources.'))
		elif row.get('waiting') and not res and not row.get('checking'):
			name = DEBRIDS.get(checkgate.service(row['item']), t('your debrid service'))
			props = one(t('Waiting to check'), {
				'budget': t('Lumen has made as many checks on %s in the last 5 minutes as Lumen settings > Playback > Sources allows. '
				            'It checks this one as soon as it can.') % name,
				'gap': t('%s takes one check every 20 seconds, so this one starts in a moment.') % name,
				}.get(row['waiting'], t('It starts when the checks running now end.')))
		elif row['state'] not in CHECKABLE:
			uncached = row['state'] == 'uncached'
			props = one(t('Not cached') if uncached else t('Nothing to check'),
			            t('There is no file to look inside until it is.') if uncached else '')
		elif res and not row.get('checking') and res['state'] not in ('yes', 'no', 'forced'):
			props = one(res['heading'], res.get('detail', ''))
			if res['state'] in ('error', 'na'):  # the row's second line says so, where the pills would be
				why = {'disc': t('Blu-ray disc copy'), 'nofile': t('no playable file')}.get(res.get('why')) or \
				      (t('a format it can\'t read') if res['state'] == 'na' else t('the file didn\'t load') if res['heading'] == t('Couldn\'t read this file') else '')
				props['nochk'] = t('Couldn\'t check') + ('  ·  ' + why if why else '')
		else:
			props = {'in_two': '1'}
			for on, p, langs in ((self.subs_on, 's', self.look), (self.audio_on, 'a', self.alook)):
				if not on:
					props.update({p + '_off': '1', p + '_head': wrap.lines(t('Off: Lumen settings > Playback > Sources > %s') % (
						t('Check built-in subtitles') if p == 's' else t('Check audio tracks')), *PANEL)})
				elif row.get('checking') or not res:
					props.update({p + '_reading': '1', p + '_head': t('Reading the file…')})
					if row.get('checking'):
						props.update(lane(p, ['checking'] * len(langs), (), *self.lanes[p]))
				else:
					from lumen import probe
					got = self._subs_props(res) if p == 's' else probe.audio_panel(res, langs)
					state, code = ('ls%d', 'lc%d') if p == 's' else ('as%d', 'ac%d')
					pills = range(1, len(langs) + 1)
					props.update({p + '_done': '1', p + '_head': got[p + '_head'], p + '_text': wrap.lines(got[p + '_text'], *PANEL, most=2)})
					if self.style == 'list':
						count = len(probe.every(res, p, langs))
						props[p + '_all'] = t('See all %d') % count if count > 1 else t('See all') if count else ''
					props.update(lane(p, [got.get(state % i, '') for i in pills], [got.get(code % i, '') for i in pills], *self.lanes[p]))
		return props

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
		"""Gives the rows their details, the nearest to the cursor first (_paint), and starts the checks, one at a time
		(checkgate): the row rested on for CHECK_AFTER seconds, then (Check sources: Automatically) the cached rows from the
		top, as the list shows them."""
		monitor = xbmc.Monitor()
		here, since, beat, looked, seen = None, time.time(), 0, 0, 0
		while not self.closing and not monitor.abortRequested():
			time.sleep(0.15)
			now = time.time()
			if now - beat > 2:
				beat = _list_open()
				self._reload_saved()
			if not self.filled:  # behind the picks, once they have come in
				if now - self.opened > .8 and now - self.moved > STILL:
					self._fill_once()
				continue
			due, moved = any(row.get('due') for row in self.view), self.moved
			if due or (moved != seen and now - moved > STILL) or now - looked > 2:
				seen, looked = moved, now
				try:
					row = self._row(True)
				except Exception:
					continue
				if row is not here:
					here, since = row, moved if now - moved < CHECK_AFTER else now
			if due:
				self._paint()
			if not self.inside:
				continue
			# one check at a time (checkgate): the row rested on first; with Automatically every cached row is checked
			# anyway, so it needn't rest
			rest = 0 if self.auto else CHECK_AFTER
			focused = here if now - max(since, moved) >= rest else None
			todo = [focused] if focused is not None and self._wants(focused, True) else []
			if self.auto:  # the top N rows (In the source list, look inside) of the list as it shows them (filters too)
				todo += [r for r in self._top() if r is not focused and self._wants(r, False)]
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
							self._show(row)
					continue
				row.pop('waiting', None)
				row['checking'] = True
				self.checking_keys.add(check_key(row, self.meta))
				threading.Thread(target=self._check_paced, args=(row, svc, token), name=CHECK_THREAD, daemon=True).start()

	def _wants(self, row, focused):
		"""A row with nothing known of its inside yet: not looked inside before (the saved checks, by file: a twin row,
		the same file on another service, counts) and not being looked inside now. Rows not checked on their service
		yet (Real-Debrid and AllDebrid can't say what they have cached: POV marks all their results so) are looked
		inside too, in their turn: the check also says whether the service has the file. TorBox says what it has, so
		it never adds an uncached torrent here (60 uncached adds an hour)."""
		if row.get('full') or row['state'] not in CHECKABLE or row.get('check') or row.get('checking') or row.get('failed'):
			return False
		key = check_key(row, self.meta)
		return key not in self.checking_keys and not self.cache.get(key)

	def _top(self):
		"""The first rows of the list as shown that could be looked inside, as many as Lumen settings > Playback > Sources >
		In the source list, look inside says (the one I stop on and the top N)."""
		rows = [r for r in self.view if not r.get('full') and r['state'] in CHECKABLE and not r.get('dead')]
		return rows[:self.top]

	def _reload_saved(self):
		"""Checks saved since the list opened (the checks ahead, still finishing): shown, and not made again."""
		mtime = _cache_mtime()
		if mtime == self.cache_mtime:
			return
		self.cache_mtime = mtime
		saved = _load_cache()
		with self.lock:
			new = {k: v for k, v in saved.items() if k not in self.cache}
			self.cache.update(new)
		if new and self.picks:
			with self.painting:
				picks.again(self.picks, self.rows, self._subtitled, self._dubbed)
			self._tell_picks()
		for row in self.rows:
			if new and not row.get('check') and check_key(row, self.meta) in new and 'li' in row:
				row['due'] = True  # _watch shows it

	def _check_paced(self, row, svc, token):
		try:
			self._check(row)
		finally:
			self.checking_keys.discard(check_key(row, self.meta))
			checkgate.release(svc, token)

	def _check(self, row, again=False):
		row['checking'] = True
		self._show(row)
		res = check_row(row, self.meta)
		key = check_key(row, self.meta)
		if res['state'] not in ('error', 'uncached'):
			with self.lock:
				self.cache[key] = res
				_save_cache(self.cache)
			self.cache_mtime = _cache_mtime()
			with self.painting:
				told = picks.again(self.picks, self.rows, self._subtitled, self._dubbed)
			for one, _ in told:  # what a card answers now too
				self._tell_picks(one)
			for twin in self.rows:  # the same file on another service: the same inside
				if twin is not row and not twin.get('check') and check_key(twin, self.meta) == key:
					self._show(twin)
		self._show(row)

	def _resolve(self, row):
		return resolve(row, self.meta)

	# actions
	def _row(self, on_it=False):
		"""The source the cursor is on: a pick, or a list's row, also while its buttons have the focus. on_it: none while the focus is elsewhere (the chips)."""
		focus = self.getFocusId()
		if self.picking:
			if focus in self.pick_ids:
				self.pick = self.pick_ids.index(focus)
			return self.picks[self.pick][0] if focus in self.pick_ids else None
		if focus in SHELVES:
			self.on_shelf = focus
		elif on_it and focus not in (LIST, PRIMARY, DOWNLOAD, MORE):
			return None
		id = self.on_shelf if self.style == 'shelves' else LIST
		rows, pos = self.lists.get(id, ()), self.getControl(id).getSelectedPosition()
		self.at[id] = max(0, pos)
		return rows[pos] if 0 <= pos < len(rows) else None

	def _fill_once(self):
		with self.filling:
			if not self.filled:
				self._fill()

	def _turn(self, to_list):
		"""From the picks to the list, or back."""
		if to_list:
			self._fill_once()
		self.picking = not to_list
		self.setProperty('src.stage', '' if to_list else 'picks')
		id = (self.on_shelf if self.style == 'shelves' else LIST) if to_list else self.pick_ids[self.pick]
		end = time.time() + 1
		while not xbmc.getCondVisibility('Control.IsVisible(%d)' % id) and time.time() < end:  # Kodi gives the focus only to what is there
			time.sleep(.005)
		self.setFocusId(id)
		self._arm()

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
		if not picked:
			curtain.step('list')
		if picked:
			self.selected = ('play', picked)
			self.close()
		elif not self.cancelled:
			for row in self.rows:  # say which ones failed
				if row.get('dead'):
					self._show(row)
			xbmcgui.Dialog().notification(t('Couldn\'t play it'), t('None of the sources tried worked. Choose another.'),
			                              xbmcgui.NOTIFICATION_WARNING, 5000, False)

	def _report(self, n, total, row, note):
		says = tried(n, total, row, note)
		for name, text in says.items():  # without the curtain the list says it itself
			self.setProperty('src.start.' + name, text)
		self.setProperty('src.start', '1')
		curtain.step('open', **says)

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
		if not options:
			xbmcgui.Dialog().notification(t('More'), t('There is nothing more to do with this source.'), xbmcgui.NOTIFICATION_INFO, 3000, False)
			return
		names = [o[0] for o in options]
		choice = dropup.choose(names) if self.style == 'list' else xbmcgui.Dialog().contextmenu(names)
		if choice < 0:
			return
		action = options[choice][1]
		if action == 'check':
			row.pop('check', None)
			row.pop('failed', None)
			self.cache.pop(check_key(row, self.meta), None)
			threading.Thread(target=self._check, args=(row, True), name=CHECK_THREAD, daemon=True).start()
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

	def _tracks(self, kind):
		"""The panel's subtitles or audio, chosen: all that the file has, one below the other."""
		from lumen import probe
		row = self._row()
		res = self._known(row) if row else None
		if not res:
			return
		names = probe.every(res, kind, self.look if kind == 's' else self.alook)
		if names:
			xbmcgui.Dialog().select((t('Subtitles in this file (%d)') if kind == 's' else t('Audio in this file (%d)')) % len(names), names)

	def onClick(self, cid):
		self.moved = time.time()
		if self.starting:
			return
		if cid == ALL:
			if self.picking:
				self._turn(True)
		elif cid in (LIST, PRIMARY, *SHELVES, *self.pick_ids):
			self._choose(self._row())
		elif cid == DOWNLOAD and xbmcgui.Window(10000).getProperty('lumen.dl.enabled'):
			self._choose(self._row(), '1')
		elif cid == MORE:
			self._more()
		elif cid in TRACKS:
			self._tracks(TRACKS[cid])
		elif cid in CHIPS:
			self.filter = CHIPS[cid]
			self._fill()
		elif cid == TOGGLE:
			self.cached_only = not self.cached_only
			self._fill()

	def onAction(self, action):
		aid, self.moved = action.getId(), time.time()
		if self.starting:  # trying sources: Back stops, the rest waits
			if aid in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU, 92):
				self.cancelled = True
				self.setProperty('src.start.head', t('Cancelling…'))
				curtain.step('open', head=t('Cancelling…'))
			return
		if aid in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU, 92):
			if self.picks and not self.picking:
				return self._turn(False)
			self.selected = (None, '')
			if self.ground:
				fold.go(self)
			curtain.end()  # both go at once
			self.close()
		elif aid in (xbmcgui.ACTION_CONTEXT_MENU, xbmcgui.ACTION_MOUSE_LONG_CLICK) and self.getFocusId() in (LIST, *SHELVES, *self.pick_ids):
			if not (action.getButtonCode() & LONG_PRESS and time.time() - self.opened < 1):  # the OK on Play, still held (longpress.py)
				self._more()

	def close(self):
		self.closing = True
		xbmcgui.Window(10000).clearProperty(LIST_OPEN)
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
			disc = re.search(r'(?i)blu-?ray[ ._-]?disc|\bbdmv\b|\bm2ts\b|\bbd(?:25|50|66|100)\b|\biso\b|complete[ ._-]bluray', row['item'].get('name') or '')
			res = {'state': 'error', 'heading': t('Can\'t be played'), 'why': 'disc' if disc else 'nofile',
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


LIST_OPEN = 'lumen.sources.open'  # Home window property: when the open source list last said so (every 2 s)


def _list_open():
	now = time.time()
	xbmcgui.Window(10000).setProperty(LIST_OPEN, str(now))
	return now


def list_is_open():
	try:
		return time.time() - float(xbmcgui.Window(10000).getProperty(LIST_OPEN) or 0) < 5
	except ValueError:
		return False

PRECHECK_WAIT = 90  # seconds the checks ahead wait for room on a service (checkgate) before leaving the rest
PRECHECKED = 'lumen.prechecked'  # Home window property: {title key: time} of the titles checked ahead lately
PRECHECK_AGAIN = 30 * 60


KEPT = os.path.join(paths.STATE, 'kept_sources.json')  # the lists the searches ahead found, for Play (povpatch)
KEPT_TITLES = 6


def keep_results(results, orig, meta):
	"""A search ahead finished (POV's process): keep its list, so Play within PRECHECK_AGAIN opens the source list
	without searching again. Only a full search's: one that stopped at your cloud and local files (prescrape) needs
	Search all providers to work as usual."""
	from lumen import fallback
	try:
		with open(KEPT) as f:
			kept = json.load(f)
	except (OSError, ValueError):
		kept = {}
	now = time.time()
	kept = {k: v for k, v in kept.items() if now - v.get('t', 0) < PRECHECK_AGAIN}
	kept[fallback.title_key(meta)] = {'t': now, 'results': results, 'orig': orig or results}
	for k in sorted(kept, key=lambda k: kept[k]['t'])[:-KEPT_TITLES]:
		del kept[k]
	try:
		os.makedirs(paths.STATE, exist_ok=True)
		save(KEPT, kept)
	except (OSError, TypeError, ValueError) as e:
		log('could not keep the sources found: %s' % e, xbmc.LOGWARNING)


def _join(meta, search):
	"""Play while the search ahead for this title is still at it: wait for it behind POV's search screen. One more would ask the same
	sites again, next to the first. Up to the time a search can take (search: POV's Sources, with its limit for the sites, then again for
	what the debrid services have): after that POV searches as usual."""
	from lumen import ahead, fallback
	key = fallback.title_key(meta)
	began = ahead.finding(key)
	if not began:
		return
	log('waiting for the search ahead, %d s old' % (time.time() - began))
	monitor, screen, sites = xbmc.Monitor(), search.progress_dialog, int(search.timeout) + 1
	if screen.full_screen:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
		screen.make(meta)
	try:
		while ahead.finding(key) and not _kept_since(key, began) and time.time() - began < 2 * sites + 3 and not monitor.waitForAbort(0.2):
			if screen.full_screen:
				screen.update('', min(95, int(100 * (time.time() - began) / sites)))
	finally:
		if screen.full_screen:
			screen.kill()


def _kept(key):
	"""keep_results' entry for a title, or None."""
	try:
		with open(KEPT) as f:
			return json.load(f).get(key)
	except (OSError, ValueError):
		return None


def _kept_since(key, began):
	"""Whether a title's list has been kept since then; the file is only read once it has changed."""
	try:
		return os.path.getmtime(KEPT) >= began and (_kept(key) or {}).get('t', 0) >= began
	except OSError:
		return False


def kept_results(meta, search=None):
	"""(results, all results before POV's filters) the search ahead found for this title lately, or None. search: see _join."""
	from lumen import fallback
	if search:
		_join(meta, search)
	entry = _kept(fallback.title_key(meta))
	if not entry or time.time() - entry.get('t', 0) >= PRECHECK_AGAIN or not entry.get('results'):
		return None
	log('using the %d sources found ahead %d s ago: no search' % (len(entry['results']), time.time() - entry['t']))
	return entry['results'], entry.get('orig') or entry['results']


def prechecked():
	"""{title key: time} of the titles checked ahead in the last PRECHECK_AGAIN seconds."""
	try:
		done = json.loads(xbmcgui.Window(10000).getProperty(PRECHECKED) or '{}')
	except ValueError:
		return {}
	now = time.time()
	return {k: v for k, v in done.items() if now - v < PRECHECK_AGAIN}


def _ahead_line(total, rows, meta, results, left):
	"""The finished line under Play: '18 sources · looked inside 6: 3 with Spanish subtitles'."""
	from lumen import probe, sublang
	parts = [(t('%d source') if total == 1 else t('%d sources')) % total]
	if not rows:
		parts.append(t('none cached on your debrid service'))
		return ' · '.join(parts)
	got = [r for r in (results.get(check_key(row, meta)) for row in rows) if r and r.get('state') not in ('error', 'na', 'uncached')]
	seen = len(rows) - left
	head = (t('looked inside %d') % seen) if not left else (t('looked inside %d of %d') % (seen, len(rows)))
	look = sublang.look_langs() if not config_off(SUBS_OFF) else []
	alook = sublang.audio_langs() if not look and not config_off(AUDIO_OFF) else []
	if look:
		n = sum(1 for r in got if probe.look(r.get('subs') or [], look[0])['state'] == 'yes')
		head += ': ' + t('%d with %s subtitles') % (n, sublang.in_sentence(look[0]))
	elif alook:
		n = sum(1 for r in got if probe.audio_look(probe._audio_tracks(r) or [], alook[0])['state'] == 'yes')
		head += ': ' + t('%d with audio in %s') % (n, sublang.in_sentence(alook[0]))
	parts.append(head)
	return ' · '.join(parts)


def precheck(results, meta):
	"""POV searched out of sight (Up Next getting the next episode ready, or a title's info page opened with Find
	sources ahead: ahead.py), which also keeps the results for the source list. The line under Play gets the count;
	with Look inside ahead, the top checkgate.ahead_top() sources of the list are looked inside now (paced by
	checkgate), so the list opens with what they have inside, and the automatic pick and the swaps (fallback.py) know
	it. Called in POV's process; returns when done."""
	from lumen import ahead, fallback, sublang
	if config_off('lumen_lite'):
		return
	key = fallback.title_key(meta)
	home = xbmcgui.Window(10000)
	done = prechecked()
	if key in done:
		log('checked ahead already: %s' % key)
		ahead.status(key, 'done', ahead.done_line(key))  # a search started anyway: no "Finding sources…" left behind
		return
	done[key] = time.time()
	home.setProperty(PRECHECKED, json.dumps(done))
	if not results:
		ahead.status(key, 'done', t('No sources found'))
		return
	sublang.use(meta)
	_no_store_during_checks()
	cache = _load_cache()
	listed = ordered_rows(results, meta, cache)
	if not checkgate.ahead_top() or (config_off(SUBS_OFF) and config_off(AUDIO_OFF)):  # Look inside ahead: Nothing
		ahead.status(key, 'done', (t('%d source') if len(listed) == 1 else t('%d sources')) % len(listed))
		return
	rows = [r for r in listed if r['state'] in CHECKABLE and not r.get('dead')][:checkgate.ahead_top()]  # as the list shows them
	todo, keys = [], set()
	for r in rows:  # a twin row (the same file on another service) is looked inside once
		k = check_key(r, meta)
		if not cache.get(k) and k not in keys:
			keys.add(k)
			todo.append(r)
	log('checking ahead: %s, %d of the top %d sources' % (key, len(todo), len(rows)))
	total, count = len(listed), len(todo)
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
			if list_is_open():  # the list checks the row you are on first, then from the top: its turn
				return
			row, svc, token = take()
			if row is None:
				if time.time() > give_up:
					return
				time.sleep(1)
				continue
			ahead.status(key, 'looking', t('%d sources · looking inside %d of %d…') % (total, count - len(todo), count))
			try:
				res = check_row(row, meta)
			finally:
				checkgate.release(svc, token)
			if res['state'] not in ('error', 'uncached'):
				with lock:
					found[check_key(row, meta)] = res
	th = threading.Thread(target=work, name=CHECK_THREAD, daemon=True)  # one at a time (checkgate)
	th.start()
	th.join(PRECHECK_WAIT + 120)
	if todo:
		log('checked ahead: %d left for the source list (their services had no room)' % len(todo))
	if found:
		_save_cache(found)
	ahead.status(key, 'done', _ahead_line(total, rows, meta, {**cache, **found}, len(todo)))
	log('checked ahead: %s, %d saved' % (key, len(found)))


def config_off(name):
	return config.skin_bool(name)


def tried(n, total, row, note):
	"""What is said while a source is opened: the number of tries only once the first one didn't work."""
	return {'head': t('Opening the source…') if n == 1 else t('Trying another source…'), 'src': describe_short(row), 'note': note,
	        'count': (t('Source %d of %d') % (n, total)) if n > 1 else ''}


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
		curtain.step('open', **tried(n, total, r, note))
		if (n > 1 or like) and not curtain.up():  # which says it itself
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
	ground = fold.look_ahead()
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
	window = SourceList(LOOKS[look()][0], path, 'Default', '1080i', results=results, meta=meta, prescrape=prescrape)
	window.ready()
	window.ground = ground()
	curtain.step('list')
	try:
		window.doModal()
		return window.selected
	finally:
		window.closing = True
		del window
