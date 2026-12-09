"""What is inside a source before playing it: the track list of a remote MKV, read with a few small range requests.

Called from POV's source list ("Check Spanish subtitles" in a source's context menu, see povpatch.py): POV resolves
the link as it would to play it, then report(link) reads only the MKV header (EBML: Segment > SeekHead / Tracks),
usually the first megabyte, and describes the subtitle and audio tracks with the Spanish ones first.
"""
import re
from urllib.request import Request, urlopen

from lumen import lang
from lumen.subs import LATAM_HINT, SPAIN_HINT

UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
FIRST = 1 << 20
EBML, SEGMENT, SEEKHEAD, SEEK, SEEK_ID, SEEK_POS = 0x1A45DFA3, 0x18538067, 0x114D9B74, 0x4DBB, 0x53AB, 0x53AC
TRACKS, TRACK, CLUSTER = 0x1654AE6B, 0xAE, 0x1F43B675

LANGS = {
	'eng': 'English', 'spa': 'Spanish', 'fre': 'French', 'fra': 'French', 'ger': 'German', 'deu': 'German',
	'ita': 'Italian', 'por': 'Portuguese', 'jpn': 'Japanese', 'rus': 'Russian', 'chi': 'Chinese', 'zho': 'Chinese',
	'kor': 'Korean', 'ara': 'Arabic', 'hin': 'Hindi', 'pol': 'Polish', 'dut': 'Dutch', 'nld': 'Dutch',
	'swe': 'Swedish', 'nor': 'Norwegian', 'nob': 'Norwegian', 'dan': 'Danish', 'fin': 'Finnish', 'tur': 'Turkish',
	'gre': 'Greek', 'ell': 'Greek', 'heb': 'Hebrew', 'cze': 'Czech', 'ces': 'Czech', 'hun': 'Hungarian',
	'rum': 'Romanian', 'ron': 'Romanian', 'ukr': 'Ukrainian', 'tha': 'Thai', 'vie': 'Vietnamese',
	'ind': 'Indonesian', 'may': 'Malay', 'msa': 'Malay', 'cat': 'Catalan', 'bul': 'Bulgarian', 'hrv': 'Croatian',
	'srp': 'Serbian', 'slv': 'Slovenian', 'slk': 'Slovak', 'slo': 'Slovak', 'est': 'Estonian', 'lav': 'Latvian',
	'lit': 'Lithuanian', 'ice': 'Icelandic', 'isl': 'Icelandic', 'per': 'Persian', 'fas': 'Persian', 'tam': 'Tamil',
	'tel': 'Telugu', 'fil': 'Filipino', 'baq': 'Basque', 'eus': 'Basque', 'glg': 'Galician', 'und': 'Unknown'}
LANGS2 = {'en': 'eng', 'es': 'spa', 'fr': 'fre', 'de': 'ger', 'it': 'ita', 'pt': 'por', 'ja': 'jpn', 'ru': 'rus',
          'zh': 'chi', 'ko': 'kor', 'ar': 'ara', 'pl': 'pol', 'nl': 'dut', 'sv': 'swe', 'no': 'nor', 'nb': 'nor',
          'da': 'dan', 'fi': 'fin', 'tr': 'tur', 'el': 'gre', 'he': 'heb', 'cs': 'cze', 'hu': 'hun', 'ro': 'rum',
          'uk': 'ukr', 'th': 'tha', 'vi': 'vie', 'id': 'ind', 'ca': 'cat', 'hi': 'hin'}
LATAM_TAGS = ('es-419', 'es-mx', 'es-ar', 'es-co', 'es-cl', 'es-pe', 'es-us', 'es-ve')


class NotMkv(Exception):
	pass


def _read(url, headers, start, length):
	h = {'User-Agent': UA}
	h.update(headers or {})
	h['Range'] = 'bytes=%d-%d' % (start, start + length - 1)
	with urlopen(Request(url, headers=h), timeout=20) as r:
		if r.status == 200 and start:  # the server ignored Range: not worth reading the whole file
			raise IOError('the server does not support partial reads')
		return r.read(length)


def _vint(b, i, strip=True):
	first, n, mask = b[i], 1, 0x80
	while n <= 8 and not first & mask:
		n, mask = n + 1, mask >> 1
	v = first & (mask - 1) if strip else first
	for k in range(1, n):
		v = (v << 8) | b[i + k]
	return v, i + n


def _children(b, i, end):
	"""(id, data start, data end or None when the size is unknown) for each element from i, as far as b goes."""
	end = min(end, len(b))
	while i < end:
		try:
			eid, j = _vint(b, i, strip=False)
			size, k = _vint(b, j)
		except IndexError:
			return
		unknown = size == (1 << (7 * (k - j))) - 1
		yield eid, k, None if unknown else k + size
		if unknown:
			return
		i = k + size


def _uint(v):
	return int.from_bytes(v, 'big') if v else 0


def _track_list(b, s, e):
	out = []
	for eid, s3, e3 in _children(b, s, e):
		if eid != TRACK or e3 is None:
			continue
		t = {'type': 0, 'lang': 'eng', 'ietf': '', 'name': '', 'forced': 0, 'default': 1, 'codec': '', 'channels': 0}
		for eid4, s4, e4 in _children(b, s3, e3):
			v = b[s4:e4]
			if eid4 == 0x83:
				t['type'] = _uint(v)
			elif eid4 == 0x22B59C:
				t['lang'] = v.decode('ascii', 'replace').strip('\0').lower()
			elif eid4 == 0x22B59D:
				t['ietf'] = v.decode('ascii', 'replace').strip('\0')
			elif eid4 == 0x536E:
				t['name'] = v.decode('utf-8', 'replace').strip('\0').strip()
			elif eid4 == 0x55AA:
				t['forced'] = _uint(v)
			elif eid4 == 0x88:
				t['default'] = _uint(v)
			elif eid4 == 0x86:
				t['codec'] = v.decode('ascii', 'replace').strip('\0')
			elif eid4 == 0xE1:  # Audio > Channels
				for eid5, s5, e5 in _children(b, s4, e4):
					if eid5 == 0x9F:
						t['channels'] = _uint(b[s5:e5])
		out.append(t)
	return out


def _tracks_at(url, headers, pos):
	"""Parse a Tracks element that starts at file offset pos."""
	blk = _read(url, headers, pos, 256 << 10)
	for eid, s, e in _children(blk, 0, len(blk)):
		if eid != TRACKS or e is None:
			break
		if e > len(blk):  # a long track list (many subtitles): read all of it
			blk = _read(url, headers, pos, e)
		return _track_list(blk, s, e)
	raise IOError('no track list where the file says it is')


def tracks(url, headers=None):
	"""Every track of the MKV at url: [{type (1 video, 2 audio, 17 subtitles), lang, ietf, name, forced, ...}]."""
	b = _read(url, headers, 0, FIRST)
	if b[:4] != b'\x1a\x45\xdf\xa3':
		raise NotMkv('MP4' if b[4:8] == b'ftyp' else 'AVI' if b[:4] == b'RIFF' else 'unknown')
	seg = next((s for eid, s, e in _children(b, 0, len(b)) if eid == SEGMENT), None)
	if seg is None:
		raise IOError('no Segment in the header')
	seeks = {}
	for eid, s, e in _children(b, seg, len(b)):
		if eid == TRACKS:
			if e is not None and e <= len(b):
				return _track_list(b, s, e)
			return _tracks_at(url, headers, s - _header_len(b, s))  # it runs past the first read
		if eid == SEEKHEAD and e is not None and e <= len(b):
			for eid2, s2, e2 in _children(b, s, e):
				if eid2 != SEEK:
					continue
				sid = pos = None
				for eid3, s3, e3 in _children(b, s2, e2):
					if eid3 == SEEK_ID:
						sid = _uint(b[s3:e3])
					elif eid3 == SEEK_POS:
						pos = _uint(b[s3:e3])
				if sid is not None and pos is not None:
					seeks.setdefault(sid, pos)
		if eid == CLUSTER:
			break
	if TRACKS in seeks:
		return _tracks_at(url, headers, seg + seeks[TRACKS])
	raise IOError('no track list in the first %d KB' % (FIRST >> 10))


def _header_len(b, data_start):
	"""Length of the id + size header of the element whose data starts at data_start (walks back over it)."""
	for n in range(2, 13):
		i = data_start - n
		if i < 0:
			break
		try:
			eid, j = _vint(b, i, strip=False)
			size, k = _vint(b, j)
		except IndexError:
			continue
		if k == data_start and eid == TRACKS:
			return n
	return 0


def lang_name(t):
	code = (t.get('ietf') or '').split('-')[0].lower()
	code = LANGS2.get(code, '') if code else ''
	return LANGS.get(code or t['lang'], LANGS.get(LANGS2.get(t['lang'], ''), t['lang'] or 'Unknown'))


def is_spanish(t):
	return (t['lang'] in ('spa', 'es', 'esp') or t['ietf'].lower().startswith('es')
	        or bool(re.search(r'espa[nñ]ol|spanish|latino|castellano', t['name'], re.I)))


def spanish_kind(t):
	ietf = t['ietf'].lower()
	if ietf in LATAM_TAGS or LATAM_HINT.search(t['name']):
		return 'Latino'
	if ietf == 'es-es' or SPAIN_HINT.search(t['name']):
		return 'Spain'
	return 'Spanish'


def is_forced(t):
	return bool(t['forced']) or bool(re.search(r'forced|forzad', t['name'], re.I))


def _label(t, english=None):
	english = english or lang_name(t)
	shown = lang.t(english)  # the language's name in Kodi's language (LANGS is English)
	name = t['name']
	if name and all(n.lower() != name.lower() and n.lower() not in name.lower() for n in (english, shown)):
		return '%s (%s)' % (shown, name)
	return name or shown


def _short_list(items, most=6):
	seen = []
	for i in items:
		if i not in seen:
			seen.append(i)
	more = len(seen) - most
	return lang.t('%s, +%d more') % (', '.join(seen[:most]), more) if more > 0 else ', '.join(seen[:most])


CHANNELS = {1: 'mono', 2: '2.0', 3: '2.1', 6: '5.1', 7: '6.1', 8: '7.1'}


def _audio_label(t):
	if is_spanish(t) and spanish_kind(t) != 'Spanish':
		label = lang.t('Spanish (%s)') % lang.t(spanish_kind(t))
	else:
		label = _label(t)
	ch = CHANNELS.get(t.get('channels') or 0)
	return '%s %s' % (label, ch) if ch else label


def facts(all_tracks):
	"""{state: 'yes' | 'forced' | 'no', heading, spanish (kinds), other, audio} for the source list's panel."""
	subs = [t for t in all_tracks if t['type'] == 17]
	audio = [t for t in all_tracks if t['type'] == 2]
	spanish = [t for t in subs if is_spanish(t)]
	full = [t for t in spanish if not is_forced(t)]
	kinds = []
	for t in full:
		if spanish_kind(t) not in kinds:
			kinds.append(spanish_kind(t))
	if full:
		state = 'yes'
		heading = lang.t('Spanish subtitles: %s') % ', '.join(lang.t(k) for k in kinds) if kinds != ['Spanish'] else lang.t('Spanish subtitles')
	elif spanish:
		state, heading = 'forced', lang.t('Only forced Spanish subtitles')
	else:
		state, heading = 'no', lang.t('No Spanish subtitles')
	others = [_label(t) for t in subs if t not in spanish]
	return {'state': state, 'heading': heading, 'count': len(full), 'kinds': kinds,
	        'other': _short_list(others) if others else ('' if subs else lang.t('No subtitles inside')),
	        'audio': _short_list([_audio_label(t) for t in audio], 5)}


def describe(all_tracks):
	"""(heading, text, has full Spanish subtitles) for a dialog."""
	f = facts(all_tracks)
	subs = [t for t in all_tracks if t['type'] == 17]
	spanish = [t for t in subs if is_spanish(t)]
	lines = []
	if f['count']:
		heading = lang.t('Spanish subtitles inside: %d') % f['count']
	elif spanish:
		heading = lang.t('Only forced Spanish subtitles inside')
	else:
		heading = lang.t('No Spanish subtitles inside')
	if spanish:
		kinds = ' · '.join((lang.t('%s, forced') if is_forced(t) else '%s') % lang.t(spanish_kind(t)) for t in spanish)
		lines.append('[B]%s[/B] %s' % (lang.t('Spanish:'), kinds))
	if f['other'] in ('No subtitles inside', lang.t('No subtitles inside')):
		lines.append(lang.t('This file has no subtitles inside.'))
	elif f['other']:
		lines.append(lang.t('Other subtitles: %s') % f['other'])
	if f['audio']:
		lines.append(lang.t('Audio: %s') % f['audio'])
	return heading, '[CR]'.join(lines), bool(f['count'])


def check(url, headers=None):
	"""facts() for the file at url, or {state: 'na' | 'error', heading, detail}; never raises."""
	try:
		return facts(tracks(url, headers))
	except NotMkv as e:
		kind = str(e)
		return {'state': 'na', 'heading': lang.t('Can\'t look inside this file'),
		        'detail': (lang.t('It is an %s file: only MKV track lists can be read.') % kind) if kind != 'unknown' else lang.t('Its format can\'t be read.')}
	except Exception as e:
		return {'state': 'error', 'heading': lang.t('Couldn\'t read this file'), 'detail': str(getattr(e, 'reason', None) or e)[:120]}


def report(url, headers=None):
	"""(heading, text, has full Spanish subtitles) for the file at url; never raises."""
	try:
		return describe(tracks(url, headers))
	except NotMkv as e:
		kind = str(e)
		return (lang.t('Can\'t check this file'), (lang.t('It is an %s file; Lumen can only read the track list of MKV files.') % kind)
		        if kind != 'unknown' else lang.t('Its format is not one Lumen can read the track list of.'), False)
	except Exception as e:
		return lang.t('Can\'t check this file'), lang.t('Reading its header failed: %s') % (getattr(e, 'reason', None) or e), False
