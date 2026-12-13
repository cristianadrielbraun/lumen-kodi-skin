"""Original-language audio: when a movie or episode starts, switch to its audio track in the title's original language.

Kodi picks the file's default track (locale.audiolanguage = mediadefault), and multi-language releases often make
their own dub the default (an Italian release of Slow Horses starts in Italian). Kodi's "original language" option
relies on a flag most releases don't set. TMDb knows the original language (original_language, ISO 639-1); Kodi 21
reports the tracks' languages in ISO 639-1 too (639-2 elsewhere, so both are matched). Called once per play by Lumen's
service (service.py, Player.onAVStarted); a track the user picks later is left alone.
Setting: Lumen settings > Playback > lumen_audio_default (on = keep the file's default track).
"""
import json

import xbmc

from lumen import config, paths

# ISO 639-1 (TMDb) -> ISO 639-2 codes a track may carry (bibliographic and terminology forms)
CODES = {
	'en': ('eng',), 'es': ('spa',), 'fr': ('fre', 'fra'), 'de': ('ger', 'deu'), 'it': ('ita',), 'pt': ('por',),
	'ja': ('jpn',), 'ko': ('kor',), 'zh': ('chi', 'zho', 'cmn'), 'cn': ('chi', 'zho', 'yue'), 'ru': ('rus',),
	'hi': ('hin',), 'ta': ('tam',), 'te': ('tel',), 'ml': ('mal',), 'sv': ('swe',), 'da': ('dan',),
	'no': ('nor', 'nob', 'nno'), 'nb': ('nob', 'nor'), 'fi': ('fin',), 'is': ('ice', 'isl'), 'nl': ('dut', 'nld'),
	'pl': ('pol',), 'cs': ('cze', 'ces'), 'sk': ('slo', 'slk'), 'hu': ('hun',), 'ro': ('rum', 'ron'), 'el': ('gre', 'ell'),
	'tr': ('tur',), 'ar': ('ara',), 'he': ('heb',), 'fa': ('per', 'fas'), 'th': ('tha',), 'vi': ('vie',),
	'id': ('ind',), 'ms': ('may', 'msa'), 'tl': ('tgl', 'fil'), 'uk': ('ukr',), 'ca': ('cat',), 'eu': ('baq', 'eus'),
	'gl': ('glg',), 'hr': ('hrv',), 'sr': ('srp',), 'bg': ('bul',), 'et': ('est',), 'lv': ('lav',), 'lt': ('lit',),
	'bn': ('ben',), 'ur': ('urd',), 'pa': ('pan',), 'mr': ('mar',), 'kn': ('kan',),
}
SKIP_WORDS = ('comment', 'descri', 'director')  # commentary and audio-description tracks


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] audio: %s' % msg, level)


def enabled():
	return not config.skin_bool('lumen_audio_default')


def _rpc(method, **params):
	res = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
	return res.get('result')


def _video_player():
	"""The id of the active video player (0 or 1, depending on how playback started), or None."""
	return next((p['playerid'] for p in _rpc('Player.GetActivePlayers') or [] if p.get('type') == 'video'), None)


def original_language(media, tmdb_id):
	from lumen import show
	if media == 'episode':
		data = show.cached(paths.PROFILE, 'show_%s' % tmdb_id, show.SHOW_TTL,
		                   lambda: show._fetcher().tmdb('/tv/%s' % tmdb_id, language='en-US'))
	else:
		data = show.cached(paths.PROFILE, 'orig_movie_%s' % tmdb_id, 90 * 86400,
		                   lambda: {'original_language': show._fetcher().tmdb('/movie/%s' % tmdb_id).get('original_language')})
	return (data.get('original_language') or '').lower()


def _codes(language):
	"""Every code a track in `language` may carry: Kodi 21 reports ISO 639-1 ('en'), files and older Kodis 639-2."""
	return (language,) + CODES.get(language, ())


def best_track(streams, language):
	"""The track to play for `language` (ISO 639-1), or None: not commentary or audio description; the file's
	default among them, else the one with the most channels."""
	codes = _codes(language)
	tracks = [s for s in streams if (s.get('language') or '').lower() in codes
	          and not s.get('isimpaired') and not any(w in (s.get('name') or '').lower() for w in SKIP_WORDS)]
	if not tracks:
		return None
	return sorted(tracks, key=lambda s: (not s.get('isdefault'), -(s.get('channels') or 0), s.get('index', 0)))[0]


def apply(play):
	"""play: the service's {'media', 'tmdb', ...} for the video that just started."""
	if not enabled():
		return
	language = original_language(play['media'], play['tmdb'])
	if not language:
		return
	player = _video_player()
	if player is None:
		return
	props = _rpc('Player.GetProperties', playerid=player, properties=['audiostreams', 'currentaudiostream']) or {}
	streams, current = props.get('audiostreams') or [], props.get('currentaudiostream') or {}
	if len(streams) < 2:
		return
	if (current.get('language') or '').lower() in _codes(language):
		return
	track = best_track(streams, language)
	if not track:
		log('no %s track (tracks: %s)' % (language, ', '.join(s.get('language') or '?' for s in streams)))
		return
	_rpc('Player.SetAudioStream', playerid=player, stream=track['index'])
	log('original language %s: %s (#%d) instead of %s (#%d)' % (language, track.get('language'), track['index'],
	                                                             current.get('language') or '?', current.get('index', -1)))
