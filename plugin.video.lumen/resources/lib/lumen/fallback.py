"""When a source fails, try the most similar next one, and say so.

POV, given a source, walks down its list resolving each until one gives a link, showing only names flicking by; a
link that resolves but doesn't play ends there. Lumen takes over both:

  Before handing over (sourcelist.py): Play resolves the chosen source and checks its link answers (reachable():
  real bytes, not an error page). If not, the list says why and tries the next of candidates(), up to MAX_TRIES;
  POV gets a link that works.
  After handing over (servicemain.py): if playback errors, or hasn't started after START_WAIT seconds, the service
  notes the source as failed (FAILED, a Home window property), says so, and asks for the title again with the
  automatic pick (sourcelist.autopick), which skips failed sources. After MAX_RETRIES, the list opens instead.

Similar means, in order: cached before not-yet-checked, the nearest quality (lower first on a tie: more likely to
play), subtitles in the subtitle language found inside, the same release group, then the list's own order.
When the source was swapped for its audio (no track in the original language, tracks.py), the audio comes first:
sources whose check found the original language, then those whose name says it (or MULTI), then those not known,
then those whose check or name says another language (DUB_WORDS: ITA, Latino, VFF...); and not the same group
(likely the same dub).
"""
import re
import json
import time

import xbmc
import xbmcgui

FAILED = 'lumen.fallback'  # Home window property: {key, failed: [file keys], retries, t}
SWAPPED = 'lumen.swapped'  # Home window property: {key, files, t}: sources you swapped away from (it kept buffering,
# no original audio: buffering.py), kept when the next one starts, unlike FAILED
START = 'lumen.fallback.start'  # Home window property: how a start without a video ended, as who plays it saw: '<time> failed' or '<time> cancelled'
MAX_TRIES = 4  # sources tried per press of Play, the chosen one included
MAX_RETRIES = 2  # times the service reopens a title after its playback failed
START_WAIT = 45  # seconds for playback to start before it counts as failed
KEEP = 30 * 60  # failed sources are remembered this long
QUALITY_RANK = {'4K': 0, '1080p': 1, '720p': 2, 'SD': 3}
PLAYABLE = ('cached', 'cloud', 'unchecked', 'direct')


def box():
	"""Kodi's "Playback failed" box is open."""
	return xbmc.getCondVisibility('Window.IsActive(okdialog)') and xbmc.getInfoLabel('Control.GetLabel(1)') == xbmc.getLocalizedString(16026)


def note_start(how):
	"""How a start ended without a video, for the service (servicemain.py _judge): 'failed', or 'cancelled' by the user's Back."""
	xbmcgui.Window(10000).setProperty(START, '%.3f %s' % (time.time(), how))


def start_since(t):
	"""That, if it was noted after t; else ''."""
	at, _, how = xbmcgui.Window(10000).getProperty(START).partition(' ')
	return how if float(at or 0) > t else ''


def box_came(began, seconds=1):
	"""A start (at began) stopped before its video showed: wait for Kodi's box, which comes a moment later if it failed (not after a Stop), and note it.
	In POV's process (povhost.py), as POV closes every dialog right after, before the service sees this one; Kodi 21 has no other sign of it."""
	end = time.time() + seconds
	while time.time() < end and not start_since(began):
		if box():
			return note_start('failed')
		xbmc.sleep(20)


def title_key(meta):
	"""The title, as the source list's meta or the service's play dict describe it."""
	tmdb = meta.get('tmdb_id') or meta.get('tmdb')
	media = meta.get('mediatype') or meta.get('media')
	if media == 'episode':
		return 'ep_%s_%s_%s' % (tmdb, int(meta.get('season') or 0), int(meta.get('episode') or 0))
	return 'movie_%s' % tmdb


def file_key(item):
	"""One source's file across scrapes: its torrent hash, else its name and size."""
	return (item.get('hash') or '').lower() or '%s|%s' % (item.get('name') or '', item.get('size') or '')


def _state():
	try:
		data = json.loads(xbmcgui.Window(10000).getProperty(FAILED) or '{}')
	except ValueError:
		return {}
	return data if time.time() - data.get('t', 0) < KEEP else {}


def failed(meta):
	"""The file keys that failed for this title lately, and those you swapped away from."""
	data = _state()
	keys = set(data.get('failed', [])) if data.get('key') == title_key(meta) else set()
	return keys | swapped(meta)


def _swapped_state():
	try:
		data = json.loads(xbmcgui.Window(10000).getProperty(SWAPPED) or '{}')
	except ValueError:
		return {}
	return data if time.time() - data.get('t', 0) < KEEP else {}


def swapped(meta):
	data = _swapped_state()
	return set(data.get('files', [])) if data.get('key') == title_key(meta) else set()


def swap(meta, item_key):
	"""You swapped away from this source: the automatic pick skips it for this title from now on (KEEP)."""
	data = _swapped_state()
	if data.get('key') != title_key(meta):
		data = {'key': title_key(meta), 'files': []}
	if item_key and item_key not in data['files']:
		data['files'].append(item_key)
	data['t'] = time.time()
	xbmcgui.Window(10000).setProperty(SWAPPED, json.dumps(data))


def retries(meta):
	data = _state()
	return data.get('retries', 0) if data.get('key') == title_key(meta) else 0


def note(meta, item_key, retry=None):
	"""Remember a source that failed for this title. retry: the service is reopening the title after the source
	{bucket, group} failed to play; the automatic pick then starts from the most similar one (like())."""
	data = _state()
	if data.get('key') != title_key(meta):
		data = {'key': title_key(meta), 'failed': [], 'retries': 0}
	if item_key and item_key not in data['failed']:
		data['failed'].append(item_key)
	if retry is not None:
		data['retries'] = data.get('retries', 0) + 1
		data['like'] = retry
	data['t'] = time.time()
	xbmcgui.Window(10000).setProperty(FAILED, json.dumps(data))


def like(meta):
	"""{bucket, group} of the source whose playback failed, while the service reopens the title; else None."""
	data = _state()
	return data.get('like') if data.get('key') == title_key(meta) else None


def forget():
	xbmcgui.Window(10000).clearProperty(FAILED)


# ISO 639-1 -> words in release names that mean audio in that language
DUB_WORDS = {
	'it': r'ita|italian|italiano', 'es': r'spa|spanish|latino|lat|castellano|esp|espanol', 'fr': r'fre|french|truefrench|vff|vfq|vfi|vf2?',
	'de': r'ger|german|deu|deutsch', 'pt': r'por|portuguese|dublado|ptbr|pt-br', 'ru': r'rus|russian', 'pl': r'pol|polish|lektor|dubpl',
	'tr': r'tur|turkish', 'hi': r'hin|hindi', 'ta': r'tam|tamil', 'te': r'tel|telugu', 'uk': r'ukr|ukrainian', 'cs': r'cze|czech|cz',
	'hu': r'hun|hungarian', 'nl': r'dut|dutch|nl', 'ja': r'jpn|japanese', 'ko': r'kor|korean', 'en': r'eng|english',
}
MULTI_WORDS = r'multi|dual|multi-?lang|dual-?audio'


def _word(pattern, name):
	return re.search(r'(?<![a-z0-9])(?:%s)(?![a-z0-9])' % pattern, name)


def audio_rank(row, want, heard):
	"""0: its check found the original language; 1: its name says the original language or MULTI / DUAL; 2: not
	known; 3: its check found only other languages, or its name says another language and not the original.
	want: ISO 639-1; heard: the languages of the source swapped away from (their words count even without a list)."""
	from lumen import tracks
	langs = (row.get('check') or {}).get('alangs')
	if langs:
		return 0 if set(langs) & set(tracks._codes(want)) else 3
	name = (row['item'].get('name') or '').lower()
	if _word(MULTI_WORDS, name) or (want in DUB_WORDS and _word(DUB_WORDS[want], name)):
		return 1
	others = set(DUB_WORDS) | set(heard)
	return 3 if any(_word(DUB_WORDS[h], name) for h in others if h in DUB_WORDS and h != want) else 2


def _spanish(row):
	return (row.get('check') or {}).get('state') == 'yes'


def candidates(rows, chosen, skip=()):
	"""The rows to try after `chosen` fails, most similar first."""
	rank = QUALITY_RANK.get(chosen.get('bucket'), 3)
	group = (chosen.get('group') or '').lower()
	order = {id(r): i for i, r in enumerate(rows)}
	want, heard = chosen.get('want'), chosen.get('heard') or ()

	def similar(r):
		r_rank = QUALITY_RANK.get(r.get('bucket'), 3)
		same_group = bool(group and (r.get('group') or '').lower() == group)
		if want:  # swapped for its audio
			return (r['state'] not in ('cached', 'cloud'), audio_rank(r, want, heard), same_group, abs(r_rank - rank),
			        r_rank < rank, not _spanish(r), order[id(r)])
		return (r['state'] not in ('cached', 'cloud'), abs(r_rank - rank), r_rank < rank, not _spanish(r),
		        not same_group, order[id(r)])
	pool = [r for r in rows if r is not chosen and not r.get('full') and r['state'] in PLAYABLE and not r.get('failed')
	        and not r.get('dead') and file_key(r['item']) not in skip]
	return sorted(pool, key=similar)


def reachable(url, timeout=12):
	"""(ok, why): does the link give the file? Reads its first 64 KB; an error status or an HTML page is a no.
	why completes "The previous one didn't work: ..."."""
	import socket
	from urllib.parse import unquote
	from urllib.request import Request, urlopen
	from lumen import probe
	from lumen.lang import t
	url, _, extra = url.partition('|')
	headers = {'User-Agent': probe.UA, 'Range': 'bytes=0-65535'}
	for part in extra.split('&') if extra else ():
		k, _, v = part.partition('=')
		if k:
			headers[k] = unquote(v)
	try:
		with urlopen(Request(url, headers=headers), timeout=timeout) as r:
			status = r.status
			kind = (r.headers.get('Content-Type') or '').lower()
			head = r.read(65536) if status in (200, 206) else b''
	except Exception as e:
		code = getattr(e, 'code', None)
		reason = getattr(e, 'reason', None) or e
		if code:
			return False, t('the server answered with error %d') % code
		if isinstance(reason, (socket.timeout, TimeoutError)) or 'timed out' in str(reason):
			return False, t('it took too long to answer')
		return False, t('it couldn\'t be reached')
	if status not in (200, 206):
		return False, t('the server answered with error %d') % status
	if 'text/html' in kind or head.lstrip()[:1] == b'<':
		return False, t('it gave an error page instead of the video')
	if len(head) < 1024:
		return False, t('it gave an empty answer')
	return True, ''
