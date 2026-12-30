"""What is inside a source before playing it: the track list of a remote MKV or MP4, read with a few range requests. Of a file of yours too
(files.py), which Kodi reads wherever it is.

Called from Lumen's source list (sourcelist.py) and POV's ("Check subtitles" in a source's context menu, see
povpatch.py): POV resolves the link as it would to play it, then report(link) reads only the file's header and
describes the subtitle and audio tracks with the ones in the subtitle language (sublang.py) first.
  MKV: the EBML header (Segment > SeekHead / Tracks), usually within the first megabyte.
  MP4: the moov box (trak > tkhd, mdia > mdhd / hdlr / elng, stsd). Files made for streaming keep it at the start;
       others after the media data, which the first megabyte's box sizes point to: one more read, of moov alone.
       mdhd only has a 3-letter language ('spa' for both Spanishes); elng ('es-419') or the track's name tell
       them apart when the file has them.
"""
import re
import struct
from urllib.request import Request, urlopen

from lumen import lang, sublang

UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
FIRST = 1 << 20
EBML, SEGMENT, SEEKHEAD, SEEK, SEEK_ID, SEEK_POS = 0x1A45DFA3, 0x18538067, 0x114D9B74, 0x4DBB, 0x53AB, 0x53AC
TRACKS, TRACK, CLUSTER, INFO = 0x1654AE6B, 0xAE, 0x1F43B675, 0x1549A966
HDRS = {16: 'HDR10', 18: 'HLG'}  # by the video's transfer characteristics
DV_BOXES = {b'dvcC', b'dvvC', b'dvwC'}  # Dolby Vision's configuration, in both formats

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


class NotMkv(Exception):  # a format with no track list reader (AVI, ...)
	pass


def _read_own(path, start, length):
	"""From a file on a disk or in the network."""
	import xbmcvfs
	f = xbmcvfs.File(path)
	try:
		if start and f.seek(start, 0) != start:
			raise IOError('it ends before that')
		got = f.readBytes(length)
	finally:
		f.close()
	if not got:
		raise IOError('nothing to read')
	return bytes(got)


def _read(url, headers, start, length):
	if not url.startswith(('http://', 'https://')):
		return _read_own(url, start, length)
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
			elif eid4 == 0xE0:
				_picture(b, s4, e4, t)
			elif eid4 == 0x41E4 and any(eid5 == 0x41E7 and b[s5:e5] in DV_BOXES for eid5, s5, e5 in _children(b, s4, e4)):
				t['hdr'] = 'Dolby Vision'
		out.append(t)
	return out


def _picture(b, s, e, t):
	"""A video track's size, and its kind of HDR."""
	for eid, s2, e2 in _children(b, s, e):
		if eid in (0xB0, 0xBA):
			t['width' if eid == 0xB0 else 'height'] = _uint(b[s2:e2])
		elif eid == 0x55B0:  # its colours
			for eid2, s3, e3 in _children(b, s2, e2):
				if eid2 == 0x55BA:
					t['hdr'] = t.get('hdr') or HDRS.get(_uint(b[s3:e3]), '')


def _length(b, s, e):
	"""How many seconds an MKV says it takes, or 0."""
	scale, length = 1000000, b''
	for eid, s2, e2 in _children(b, s, e):
		if eid == 0x2AD7B1:
			scale = _uint(b[s2:e2])
		elif eid == 0x4489:
			length = b[s2:e2]
	return struct.unpack('>f' if len(length) == 4 else '>d', length)[0] * scale / 1e9 if len(length) in (4, 8) else 0


def _object_audio(b):
	"""Whether TrueHD sound that begins in b has Dolby Atmos: a fourth substream, which its first frame tells."""
	at = b.find(b'\xf8\x72\x6f\xba')
	return at >= 0 and at + 18 <= len(b) and b[at + 8:at + 10] == b'\xb7\x52' and b[at + 16] >> 4 == 4 and b[at + 17] >> 7 == 1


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


def tracks(url, headers=None, more=None):
	"""Every track of the MKV or MP4 at url: [{type (1 video, 2 audio, 17 subtitles), lang, ietf, name, forced, ...}]; a video's with width, height
	and hdr. more: gets seconds, how long it is, and atmos, whether its TrueHD sound has that."""
	more = {} if more is None else more
	b = _read(url, headers, 0, FIRST)
	if b[4:8] in MP4_TOP:
		return mp4_tracks(url, headers, b, more)
	if b[:4] != b'\x1a\x45\xdf\xa3':
		raise NotMkv('AVI' if b[:4] == b'RIFF' else 'unknown')
	seg = next((s for eid, s, e in _children(b, 0, len(b)) if eid == SEGMENT), None)
	if seg is None:
		raise IOError('no Segment in the header')
	seeks = {}
	more['atmos'] = _object_audio(b)
	for eid, s, e in _children(b, seg, len(b)):
		if eid == INFO and e is not None and e <= len(b):
			more['seconds'] = _length(b, s, e)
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


# ---- MP4 (ISO base media file format) ----------------------------------------------------------------------------

MP4_TOP = (b'ftyp', b'moov', b'mdat', b'free', b'skip', b'wide', b'styp')
MOOV_MAX = 48 << 20  # a moov is a few MB even for long films (its sample tables); bigger is not worth reading
MP4_TYPES = {b'vide': 1, b'soun': 2, b'sbtl': 17, b'text': 17, b'subt': 17}  # handler type -> MKV track type
MP4_SUBS = (b'tx3g', b'wvtt', b'stpp', b'text')  # subtitle sample formats Kodi plays (not c608 closed captions)
GENERIC_NAMES = re.compile(r'^(?:sound|video|subtitle|text|timed ?text|hint)\s*handler$|^core media|^mainconcept|'
                           r'^apple |^l-smash|^gpac|^isomedia|^handler$', re.I)
AC3_CHANNELS = (2, 1, 2, 3, 3, 4, 4, 5)  # by acmod, without the LFE


def _boxes(b, i, end):
	"""(type, data start, box end) of the boxes in b[i:end]; the last one may end past len(b)."""
	while i + 8 <= end:
		size, kind, head = int.from_bytes(b[i:i + 4], 'big'), b[i + 4:i + 8], 8
		if size == 1:
			if i + 16 > len(b):
				return
			size, head = int.from_bytes(b[i + 8:i + 16], 'big'), 16
		elif size == 0:
			size = end - i
		if size < head:
			return
		yield kind, i + head, i + size
		i += size


def _child(b, s, e, kind):
	return next(((s2, e2) for k, s2, e2 in _boxes(b, s, e) if k == kind), (None, None))


def _cstring(v):
	return v.split(b'\0', 1)[0].decode('utf-8', 'replace').strip()


def _mp4_channels(b, s, e, codec):
	"""Channels from an audio sample entry (its data is b[s:e]): AC-3 / E-AC-3 from dac3 / dec3, else channelcount."""
	if e - s < 28:
		return 0
	count = int.from_bytes(b[s + 16:s + 18], 'big')
	for kind, s2, e2 in _boxes(b, s + 28, e):
		if kind == b'dac3' and e2 - s2 >= 3:
			v = int.from_bytes(b[s2:s2 + 3], 'big')
			return AC3_CHANNELS[(v >> 11) & 7] + ((v >> 10) & 1)
		if kind == b'dec3' and e2 - s2 >= 5:
			v = int.from_bytes(b[s2 + 2:s2 + 5], 'big')  # first substream: fscod bsid asvc bsmod acmod lfeon
			return AC3_CHANNELS[(v >> 9) & 7] + ((v >> 8) & 1)
	return count if codec in (b'mp4a', b'Opus', b'fLaC', b'alac') else 0


def _mp4_atmos(b, s, e):
	"""Whether E-AC-3 sound has Dolby Atmos: dec3 says so after its substreams."""
	for kind, at, end in _boxes(b, s + 28, e):
		if kind == b'dec3':
			many, at = (b[at + 1] & 7) + 1, at + 2
			for _ in range(many):
				if at + 3 > end:
					return False
				at += 4 if b[at + 2] >> 1 & 15 else 3
			return at < end and bool(b[at] & 1)
	return False


def _mp4_hdr(b, s, e, codec):
	hdr = 'Dolby Vision' if codec in (b'dvh1', b'dvhe', b'dav1') else ''
	for kind, at, _ in _boxes(b, s, e):
		if kind in DV_BOXES:
			hdr = 'Dolby Vision'
		elif kind == b'colr' and b[at:at + 4] in (b'nclx', b'nclc'):
			hdr = hdr or HDRS.get(int.from_bytes(b[at + 6:at + 8], 'big'), '')
	return hdr


def _mp4_track(b, s, e):
	t = {'type': 0, 'lang': 'und', 'ietf': '', 'name': '', 'forced': 0, 'default': 1, 'codec': '', 'channels': 0}
	ts, te = _child(b, s, e, b'tkhd')
	if ts is not None:
		t['default'] = b[ts + 3] & 1  # flags: track enabled
		at = ts + (20 if b[ts] == 1 else 12)
		t['id'] = int.from_bytes(b[at:at + 4], 'big')
	rs, re_ = _child(b, s, e, b'tref')
	cs, ce = _child(b, rs, re_, b'chap') if rs is not None else (None, None)
	if cs is not None:  # the track ids holding this track's chapter titles (a 'text' track, not subtitles)
		t['chapters'] = [int.from_bytes(b[i:i + 4], 'big') for i in range(cs, ce - 3, 4)]
	ms, me = _child(b, s, e, b'mdia')
	if ms is None:
		return t
	hs, he = _child(b, ms, me, b'hdlr')
	if hs is not None and he - hs >= 24:
		t['type'] = MP4_TYPES.get(b[hs + 8:hs + 12], 0)
		raw = b[hs + 24:he]
		if raw and raw[0] == len(raw) - 1:  # QuickTime: a Pascal string
			raw = raw[1:]
		name = _cstring(raw)
		if name and not GENERIC_NAMES.search(name):
			t['name'] = name
	ds, de = _child(b, ms, me, b'mdhd')
	if ds is not None:
		at = ds + (32 if b[ds] == 1 else 20)
		if at + 2 <= de:
			v = int.from_bytes(b[at:at + 2], 'big')
			code = ''.join(chr(((v >> sh) & 31) + 0x60) for sh in (10, 5, 0))
			if code.isalpha():
				t['lang'] = code
	ls, le = _child(b, ms, me, b'elng')
	if ls is not None:
		t['ietf'] = _cstring(b[ls + 4:le])
	us, ue = _child(b, s, e, b'udta')
	if us is not None:  # a track title in udta (name / title / \xa9nam) wins over the handler's name
		for kind in (b'name', b'titl', b'\xa9nam'):
			ns, ne = _child(b, us, ue, kind)
			if ns is not None:
				v = b[ns:ne]
				name = _cstring(v[4:] if kind == b'\xa9nam' else v)
				if name:
					t['name'] = name
					break
	ns, ne = _child(b, ms, me, b'minf')
	ss, se = _child(b, ns, ne, b'stbl') if ns is not None else (None, None)
	xs, xe = _child(b, ss, se, b'stsd') if ss is not None else (None, None)
	if xs is not None:
		entry = next(_boxes(b, xs + 8, xe), None)
		if entry:
			codec, es_, ee = entry
			t['codec'] = codec.decode('latin-1').strip()
			if t['type'] == 2:
				t['channels'] = _mp4_channels(b, es_, ee, codec)
				t['atmos'] = codec == b'ec-3' and _mp4_atmos(b, es_, ee)
			elif t['type'] == 1 and ee - es_ >= 28:
				t['width'], t['height'] = int.from_bytes(b[es_ + 24:es_ + 26], 'big'), int.from_bytes(b[es_ + 26:es_ + 28], 'big')
				t['hdr'] = _mp4_hdr(b, es_ + 78, ee, codec)
			if t['type'] == 17 and codec not in MP4_SUBS:
				t['type'] = 0
	if re.search(r'forced|forzad', t['name'], re.I):
		t['forced'] = 1
	return t


def mp4_tracks(url, headers, first, more=None):
	"""The tracks of an MP4 whose first bytes are `first`: find moov among the top-level boxes, read it, parse it. more: as tracks()'s."""
	pos, b, base = 0, first, 0  # b holds file bytes from offset base
	for _ in range(12):
		if pos - base + 16 > len(b):  # the next box header lies past what we have
			b, base = _read(url, headers, pos, 16), pos
			if len(b) < 8:
				break
		i = pos - base
		size, kind = int.from_bytes(b[i:i + 4], 'big'), b[i + 4:i + 8]
		head = 8
		if size == 1:
			size, head = int.from_bytes(b[i + 8:i + 16], 'big'), 16
		if kind == b'moov':
			if size == 0 or size > MOOV_MAX:
				raise IOError('the MP4 track list is too big to read (%d MB)' % (size >> 20))
			if i + size > len(b):
				b, base, i = _read(url, headers, pos, size), pos, 0
			found = [_mp4_track(b, s, e) for k, s, e in _boxes(b, i + head, i + size) if k == b'trak']
			chapters = {c for t in found for c in t.pop('chapters', ())}
			s, _ = _child(b, i + head, i + size, b'mvhd')
			if s is not None and more is not None:
				long = b[s] == 1  # 64-bit times
				at = s + (20 if long else 12)
				scale = int.from_bytes(b[at:at + 4], 'big')
				more['seconds'] = int.from_bytes(b[at + 4:at + (12 if long else 8)], 'big') / scale if scale else 0
			return [t for t in found if t['type'] and t.get('id') not in chapters]
		if size < head:  # size 0: the box runs to the end of the file, so no moov after it
			break
		pos += size
	raise IOError('no MP4 track list (moov) found')


def lang_name(t):
	code = (t.get('ietf') or '').split('-')[0].lower()
	code = LANGS2.get(code, '') if code else ''
	return LANGS.get(code or t['lang'], LANGS.get(LANGS2.get(t['lang'], ''), t['lang'] or 'Unknown'))


def _lang():
	return sublang.current() or sublang.make(sublang.DEFAULT)


def in_language(t, lg=None):
	"""Is the track in the subtitle language? (its IETF tag, its 3-letter code or its name)"""
	lg = lg or _lang()
	return sublang.matches(t['ietf'], t['name'], lg) or sublang.matches(t['lang'], '', lg)


def spanish_kind(t):
	"""'Latino' | 'Spain' | 'Spanish' (Spanish tracks: the audio's label)."""
	es = sublang.make(sublang.LATAM)
	return sublang.kind_word(sublang.kind(t['ietf'], t['name'], es), es)


def track_kind(t, lg=None):
	"""What to call a track in the subtitle language: its variant's word (Latino / Spain / Spanish, Brasil /
	Portugal / Portuguese, Simplified / Traditional / Chinese: sublang.FAMILIES), or the language's name."""
	lg = lg or _lang()
	if lg.get('family'):
		return sublang.kind_word(sublang.kind(t['ietf'], t['name'], lg), lg)
	return sublang.shown(lg)


def _name(lg):
	"""The language in a sentence: a family's plain name (its variants are listed apart), else as Kodi names it."""
	return sublang.in_sentence(sublang.make(lg['family']) if lg.get('family') else lg)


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
	if sublang.matches(t['ietf'] or t['lang'], t['name'], sublang.make(sublang.LATAM)) and spanish_kind(t) != 'Spanish':
		label = lang.t('Spanish (%s)') % lang.t(spanish_kind(t))
	else:
		label = _label(t)
	ch = CHANNELS.get(t.get('channels') or 0)
	return '%s %s' % (label, ch) if ch else label


def facts(all_tracks):
	"""{state: 'yes' | 'forced' | 'no', heading, count, kinds, other, audio} for the source list's panel; about the
	subtitle language (sublang.py)."""
	lg = _lang()
	subs = [t for t in all_tracks if t['type'] == 17]
	audio = [t for t in all_tracks if t['type'] == 2]
	mine = [t for t in subs if in_language(t, lg)]
	full = [t for t in mine if not is_forced(t)]
	kinds = []
	for t in full:
		if track_kind(t, lg) not in kinds:
			kinds.append(track_kind(t, lg))
	name = _name(lg)
	if full:
		state = 'yes'
		heading = lang.t('Subtitles in %s') % name
		if lg.get('family') and kinds != [sublang.kind_word('unknown', lg)]:
			heading = '%s: %s' % (heading, ', '.join(lang.t(k) for k in kinds))
	elif mine:
		state, heading = 'forced', lang.t('Only forced subtitles in %s') % name
	else:
		state, heading = 'no', lang.t('No subtitles in %s') % name
	others = [_label(t) for t in subs if t not in mine]
	return {'state': state, 'heading': heading, 'count': len(full), 'kinds': kinds, 'code': sublang.chip(kinds, lg),
	        'other': _short_list(others) if others else ('' if subs else lang.t('No subtitles inside')),
	        'audio': _short_list([_audio_label(t) for t in audio], 5), 'alangs': audio_codes(audio),
	        'subs': [[t['ietf'] or '', t['lang'] or '', t['name'] or '', 1 if t['forced'] else 0] for t in subs[:SUBS_KEPT]],
	        'aud': [[t['ietf'] or '', t['lang'] or '', t['name'] or '', t.get('channels') or 0] for t in audio[:AUDIO_KEPT]]}


SUBS_KEPT = 60  # the subtitle tracks a check keeps (look()), so any language can be read from it later
AUDIO_KEPT = 24  # the audio tracks, likewise (audio_panel())
COMMENTARY = re.compile(r'comment|comentario|kommentar|commento', re.I)


def _kept(subs):
	return [{'type': 17, 'ietf': c[0], 'lang': c[1], 'name': c[2], 'forced': c[3]} for c in subs]


def look(subs, lg):
	"""What a check's kept subtitle tracks ('subs') hold in a language: {state: yes | forced | no, kinds, code}."""
	tracks = [t for t in _kept(subs) if in_language(t, lg)]
	full = [t for t in tracks if not is_forced(t)]
	kinds = []
	for t in full:
		if track_kind(t, lg) not in kinds:
			kinds.append(track_kind(t, lg))
	return {'state': 'yes' if full else 'forced' if tracks else 'no', 'kinds': kinds,
	        'code': sublang.chip(kinds, lg) if full else ''}


def _named(lg, found):
	"""The language in a list, short: its variants found by name (Latino, Castellano), else its name."""
	kinds = [sublang.WORD_KIND.get(k, k) for k in found.get('kinds') or []]
	if lg.get('family') and kinds and kinds != ['unknown']:
		return ', '.join(sublang.kind_name(k, lg) for k in kinds)
	return sublang.in_sentence(lg)


def panel(res, langs):
	"""The source list's row chips and panel for a check (with its kept tracks) and the languages looked for:
	{lc<n>, ls<n>, chk, chk_head, chk_code, chk_l1, chk_l2}."""
	looks = [look(res['subs'], lg) for lg in langs]
	props = {}
	for i in range(sublang.LOOK_MAX):
		got = looks[i] if i < len(looks) else {}
		props['lc%d' % (i + 1)], props['ls%d' % (i + 1)] = got.get('code', ''), got.get('state', '')
	found = [(lg, f) for lg, f in zip(langs, looks) if f['state'] == 'yes']
	forced = [(lg, f) for lg, f in zip(langs, looks) if f['state'] == 'forced']
	missing = [(lg, f) for lg, f in zip(langs, looks) if f['state'] != 'yes']
	tracks = _kept(res['subs'])
	if not langs:  # no subtitle language: what there is
		props.update({'chk': 'no', 'chk_head': _short_list([_label(t) for t in tracks], 4) if tracks else lang.t('No subtitles inside'),
		              'chk_code': '', 'chk_l1': ''})
		return props
	if len(langs) == 1 and found:  # as before: "Subtitles in Spanish: Latino"
		head = lang.t('Subtitles in %s') % _name(langs[0])
		kinds = found[0][1]['kinds']
		if langs[0].get('family') and kinds != [sublang.kind_word('unknown', langs[0])]:
			head = '%s: %s' % (head, ', '.join(lang.t(k) for k in kinds))
	elif found:  # several: the panel's title and chip already say subtitles inside
		head = ', '.join(_named(lg, f) for lg, f in found)
		head = head[:1].upper() + head[1:]
	elif len(langs) == 1:
		head = (lang.t('Only forced subtitles in %s') if forced else lang.t('No subtitles in %s')) % _name(langs[0])
	else:
		head = lang.t('Only forced subtitles') if forced else lang.t('No subtitles in your languages')
	others = [_label(t) for t in tracks if not any(in_language(t, lg) for lg in langs)]
	l1 = []
	if forced and (found or len(langs) > 1):
		l1.append(lang.t('Only forced subtitles in %s') % ', '.join(_name(lg) for lg, _ in forced))
	none = [lg for lg, f in missing if f['state'] == 'no']
	if (found or forced) and none:
		l1.append(lang.t('No subtitles in %s') % ', '.join(_name(lg) for lg in none))
	if others:
		l1.append(lang.t('Also: %s') % _short_list(others, 4 if l1 else 6))
	elif not tracks:
		l1.append(lang.t('No subtitles inside'))
	props.update({'chk': 'yes' if found else 'forced' if forced else 'no', 'chk_head': head,
	              'chk_code': found[0][1]['code'] if found else sublang.chip(lang=langs[0]) if langs else '',
	              'chk_l1': ' · '.join(l1)})
	return props


def _audio_tracks(res):
	"""A check's audio tracks as track dicts, or None: an older check, which kept their languages only ('alangs', and
	none when one was unknown)."""
	if res.get('aud') is not None:
		return [{'type': 2, 'ietf': c[0], 'lang': c[1], 'name': c[2], 'forced': 0, 'channels': c[3]} for c in res['aud']]
	codes = [c for c in res.get('alangs') or [] if len(c) == 3]
	return [{'type': 2, 'ietf': '', 'lang': c, 'name': '', 'forced': 0, 'channels': 0} for c in codes] if codes else None


def audio_look(tracks, lg):
	"""What audio tracks hold in a language: {state: yes | no, kinds, code}. Commentary tracks don't count."""
	mine = [t for t in tracks if in_language(t, lg) and not COMMENTARY.search(t['name'] or '')]
	kinds = []
	for t in mine:
		if track_kind(t, lg) not in kinds:
			kinds.append(track_kind(t, lg))
	return {'state': 'yes' if mine else 'no', 'kinds': kinds, 'code': sublang.chip(kinds, lg) if mine else ''}


def audio_panel(res, langs):
	"""The source list's audio pills and the panel's audio section for a check and the audio languages looked for:
	{ac<n>, as<n>, a_head, a_text}."""
	props = {'%s%d' % (k, i + 1): '' for k in ('ac', 'as') for i in range(sublang.LOOK_MAX)}
	tracks = _audio_tracks(res)
	if tracks is None:
		props.update(a_head=res.get('audio') or lang.t('No audio tracks listed'), a_text='')
		return props
	if not tracks:
		props.update(a_head=lang.t('No audio tracks listed'), a_text='')
		return props
	old = res.get('aud') is None  # labels without names or channels: the check's own list says it better
	looks = [audio_look(tracks, lg) for lg in langs]
	for i, got in enumerate(looks):
		props['ac%d' % (i + 1)], props['as%d' % (i + 1)] = got['code'], got['state']
	mine = [t for t in tracks if any(in_language(t, lg) for lg in langs) and not COMMENTARY.search(t['name'] or '')]
	others = [t for t in tracks if t not in mine]
	text = []
	if not langs or old:
		head = res.get('audio') if old and res.get('audio') else _short_list([_audio_label(t) for t in tracks], 4)
	elif mine:
		head = _short_list([_audio_label(t) for t in mine], 3)
		none = [lg for lg, got in zip(langs, looks) if got['state'] == 'no']
		if none:
			text.append(lang.t('No audio in %s') % ', '.join(_name(lg) for lg in none))
	else:
		head = (lang.t('No audio in %s') % _name(langs[0])) if len(langs) == 1 else lang.t('No audio in your languages')
	if others and langs and not old:
		text.append(lang.t('Also: %s') % _short_list([_audio_label(t) for t in others], 4))
	props.update(a_head=head, a_text=' · '.join(text))
	return props


def _tracks_of(res, kind):
	"""A check's subtitle ('s') or audio ('a') tracks; none for an older check, which didn't keep them."""
	return _kept(res.get('subs') or ()) if kind == 's' else (_audio_tracks(res) or [] if res.get('aud') is not None else [])


def every(res, kind, langs):
	"""The names of all the tracks of a kind that a check found, those in the languages looked for first."""
	tracks, names = _tracks_of(res, kind), []
	place = lambda track: next((n for n, lg in enumerate(langs) if in_language(track, lg)), len(langs))
	for track in sorted(tracks, key=place):
		name = _label(track) if kind == 's' else _audio_label(track)
		if kind == 's' and track['forced'] and not re.search(r'forced|forzad', name, re.I):
			name = '%s · %s' % (name, lang.t('Forced'))
		if name not in names:
			names.append(name)
	return names


def untold(res, kind, langs):
	"""How many tracks every() names, when the source list's panel (panel, audio_panel) doesn't say them all; else 0."""
	names, tracks = every(res, kind, langs), _tracks_of(res, kind)
	mine = [track for track in tracks if any(in_language(track, lg) for lg in langs)]
	if kind == 's':
		if not langs:
			told = 4
		else:
			looks = [look(res['subs'], lg) for lg in langs]
			found = sum(got['state'] == 'yes' for got in looks)
			several = found and any(got['state'] != 'yes' for got in looks) or not found and any(got['state'] == 'forced' for got in looks)
			told = sum(len(got['kinds']) or got['state'] == 'forced' for got in looks) + min(len({_label(track) for track in tracks if track not in mine}), 4 if several else 6)
	else:
		told = 4 if not langs else min(len({_audio_label(track) for track in mine if not COMMENTARY.search(track['name'] or '')}), 3)
	return len(names) if len(names) > told else 0


def audio_codes(audio):
	"""The audio tracks' languages, ISO 639-2 and 639-1 ('eng', 'en'), for fallback.audio_rank; [] if any is unknown."""
	codes = []
	for t in audio:
		iso1 = (t.get('ietf') or '').split('-')[0].lower()
		code = LANGS2.get(iso1, '') if iso1 else ''
		code = code or (t.get('lang') or '').lower()
		if code in ('', 'und', 'unk', 'mis', 'zxx', 'mul'):
			return []
		codes += [c for c in (code, iso1 or next((k for k, v in LANGS2.items() if v == code), '')) if c and c not in codes]
	return codes


def describe(all_tracks):
	"""(heading, text, has full subtitles in the subtitle language) for a dialog."""
	lg = _lang()
	f = facts(all_tracks)
	subs = [t for t in all_tracks if t['type'] == 17]
	mine = [t for t in subs if in_language(t, lg)]
	name = _name(lg)
	lines = []
	if f['count']:
		heading = lang.t('Subtitles in %s inside: %d') % (name, f['count'])
	elif mine:
		heading = lang.t('Only forced subtitles in %s inside') % name
	else:
		heading = lang.t('No subtitles in %s inside') % name
	if mine:
		kinds = ' · '.join((lang.t('%s, forced') if is_forced(t) else '%s') % lang.t(track_kind(t, lg)) for t in mine)
		lines.append('[B]%s:[/B] %s' % (name[:1].upper() + name[1:], kinds))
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
		        'detail': (lang.t('It is an %s file: only MKV and MP4 track lists can be read.') % kind) if kind != 'unknown' else lang.t('Its format can\'t be read.')}
	except Exception as e:
		return {'state': 'error', 'heading': lang.t('Couldn\'t read this file'), 'detail': str(getattr(e, 'reason', None) or e)[:120]}


def report(url, headers=None):
	"""(heading, text, has full subtitles in the subtitle language) for the file at url; never raises."""
	try:
		return describe(tracks(url, headers))
	except NotMkv as e:
		kind = str(e)
		return (lang.t('Can\'t check this file'), (lang.t('It is an %s file; Lumen can only read the track list of MKV and MP4 files.') % kind)
		        if kind != 'unknown' else lang.t('Its format is not one Lumen can read the track list of.'), False)
	except Exception as e:
		return lang.t('Can\'t check this file'), lang.t('Reading its header failed: %s') % (getattr(e, 'reason', None) or e), False
