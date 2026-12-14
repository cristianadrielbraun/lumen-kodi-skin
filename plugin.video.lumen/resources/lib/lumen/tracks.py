"""The audio and subtitle tracks a movie or episode starts with. Called once per play by Lumen's service (service.py,
Player.onAVStarted); tracks the user picks later are left alone.

Audio: the title's original language. Kodi plays the file's default track (locale.audiolanguage = mediadefault), and
multi-language releases often make their own dub the default (an Italian release of Slow Horses starts in Italian).
Kodi's "original language" option relies on a flag most releases don't set. TMDb knows the original language
(original_language, ISO 639-1); Kodi 21 reports the tracks' languages in ISO 639-1 too (639-2 elsewhere: both match).
Setting: lumen_audio_default (on = keep the file's default track).

Subtitles: Kodi shows the first track tagged Spanish, which can be a forced one (signs and foreign lines only) or
Spain's when Latin American is wanted. With audio in another language, Lumen turns on a full Spanish track in the
preferred variant (subs.preferred(): Settings > Playback > Preferred Spanish), told apart by the track's name or tag;
with Spanish audio, only a forced Spanish track, or none. Setting: lumen_subs_pick_off (on = Kodi's choice).

Then releases.confirm() remembers the release if its file had full Spanish subtitles (the next episode's source list
puts it first).
"""
import json
import re

import xbmc
import xbmcgui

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
	xbmc.log('[lumen] tracks: %s' % msg, level)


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
	player = _video_player()
	if player is None:
		return
	from lumen import releases
	picked = releases.pending(play)
	home = xbmcgui.Window(10000)
	home.setProperty(PLAYING, json.dumps(dict(play, name=picked.get('name', '') if picked else '')))
	audio = _audio(play, player)
	subtitles = _rpc('Player.GetProperties', playerid=player, properties=['subtitles', 'currentsubtitle', 'subtitleenabled']) or {}
	full = [s for s in subtitles.get('subtitles') or [] if _spanish(s) and not _forced(s)]
	if subs_enabled():
		_subtitles(player, subtitles, audio)
	try:  # the subtitles saved for this title, back in the list (after the choice: it is about what's inside)
		from lumen import streamsubs
		streamsubs.reload(play)
	except Exception as e:
		log('saved subtitles not reloaded: %s' % e, xbmc.LOGWARNING)
	from lumen import streamsubs
	if streamsubs.enabled() and not full and audio not in SPANISH and _stream_without_spanish(subtitles):
		params = {k: play.get(k) or '' for k in ('media', 'tmdb', 'season', 'episode')}
		params['name'] = picked.get('name', '') if picked else ''
		from urllib.parse import urlencode
		xbmc.executebuiltin('RunPlugin(plugin://plugin.video.lumen/?action=stream_subs&%s)' % urlencode(params))
	try:
		group = releases.confirm(play, [_kind(s) for s in full])
		if group:
			log('remembered release %s for %s (Spanish subtitles inside)' % (group, play['tmdb']))
	except Exception as e:
		log('release not remembered: %s' % e, xbmc.LOGWARNING)


def _audio(play, player):
	"""Switch to the original-language track if needed; returns the language of the audio now playing."""
	props = _rpc('Player.GetProperties', playerid=player, properties=['audiostreams', 'currentaudiostream']) or {}
	streams, current = props.get('audiostreams') or [], props.get('currentaudiostream') or {}
	playing = (current.get('language') or '').lower()
	if not enabled() or len(streams) < 2:
		return playing
	language = original_language(play['media'], play['tmdb'])
	if not language or playing in _codes(language):
		return playing
	track = best_track(streams, language)
	if not track:
		log('no %s track (tracks: %s)' % (language, ', '.join(s.get('language') or '?' for s in streams)))
		return playing
	_rpc('Player.SetAudioStream', playerid=player, stream=track['index'])
	log('original language %s: %s (#%d) instead of %s (#%d)' % (language, track.get('language'), track['index'],
	                                                             playing or '?', current.get('index', -1)))
	return (track.get('language') or '').lower()


# ---- subtitles -----------------------------------------------------------------------------------------------------

SPANISH = ('es', 'spa', 'esp', 'es-419', 'es-es', 'es-mx')


PLAYING = 'lumen.playing'  # Home window property: {media, tmdb, season, episode, name} of the video playing


def _stream_without_spanish(props):
	"""A stream (not a downloaded file: those get theirs in subs.py) with no full Spanish subtitles: worth a search."""
	try:
		playing = xbmc.Player().getPlayingFile()
	except RuntimeError:
		return False
	if not playing.startswith(('http://', 'https://')):
		return False
	if not props.get('subtitles'):  # not listed by JSON-RPC (player 0): Kodi's languages only, forced can't be told
		return not any(code in SPANISH for code in xbmc.Player().getAvailableSubtitleStreams())
	return True


def subs_enabled():
	"""Settings > Playback; Lumen's subtitle features are about Spanish subtitles, so only with Kodi in Spanish."""
	from lumen import lang
	return lang.spanish() and not config.skin_bool('lumen_subs_pick_off')


def _spanish(s):
	language = (s.get('language') or '').lower()
	return language in SPANISH or language.startswith('es-') or \
		bool(re.search(r'espa[nñ]ol|spanish|latino|castellano', s.get('name') or '', re.I))


def _forced(s):
	return bool(s.get('isforced')) or bool(re.search(r'forced|forzad', s.get('name') or '', re.I))


def _kind(s):
	"""'latam' | 'spain' | 'unknown', from the track's tag (es-419...) or its name ("Latino", "Castellano"...)."""
	from lumen.subs import LATAM_HINT, SPAIN_HINT
	language, name = (s.get('language') or '').lower(), s.get('name') or ''
	if language in ('es-419', 'es-mx', 'es-ar', 'es-co', 'es-us') or LATAM_HINT.search(name):
		return 'latam'
	if language == 'es-es' or re.search(r'castellano|espa[nñ]a|\bspain\b|\bcast\b', name, re.I):
		return 'spain'
	return 'unknown'


def _subtitles(player, props, audio):
	streams = props.get('subtitles') or []
	if not streams:
		if xbmc.Player().getAvailableSubtitleStreams():  # JSON-RPC lists them only for player 1, the video player
			log('subtitles not listed for player %d: left as they are' % player)
		return
	current, on = props.get('currentsubtitle') or {}, bool(props.get('subtitleenabled'))
	spanish = [s for s in streams if _spanish(s)]
	if not spanish:
		return
	if audio in SPANISH:  # Spanish audio: only what a forced track adds (foreign lines, signs)
		forced = [s for s in spanish if _forced(s)]
		if forced:
			if not (on and current.get('index') == forced[0]['index']):
				_rpc('Player.SetSubtitle', playerid=player, subtitle=forced[0]['index'], enable=True)
				log('Spanish audio: forced subtitles %s (#%d)' % (forced[0].get('name') or '', forced[0]['index']))
		elif on and _spanish(current) and not _forced(current):
			_rpc('Player.SetSubtitle', playerid=player, subtitle='off')
			log('Spanish audio: subtitles off')
		return
	full = [s for s in spanish if not _forced(s)]
	if not full:
		return
	from lumen.subs import rank
	order = rank()
	best = sorted(full, key=lambda s: (order[_kind(s)], bool(s.get('isimpaired')), not s.get('isdefault'), s['index']))[0]
	if on and current.get('index') == best['index']:
		return
	_rpc('Player.SetSubtitle', playerid=player, subtitle=best['index'], enable=True)
	log('subtitles: %s (#%d, %s) instead of %s' % (best.get('name') or best.get('language'), best['index'], _kind(best),
	                                              ('%s (#%d)' % (current.get('name') or current.get('language'), current.get('index', -1)))
	                                              if on and current else 'none'))
