"""The audio and subtitle tracks a movie or episode starts with. Called once per play by Lumen's service (servicemain.py,
Player.onAVStarted); tracks the user picks later are left alone.

Audio: the title's original language. Kodi plays the file's default track (locale.audiolanguage = mediadefault), and
multi-language releases often make their own dub the default (an Italian release of Slow Horses starts in Italian).
Kodi's "original language" option relies on a flag most releases don't set. TMDb knows the original language
(original_language, ISO 639-1); Kodi 21 reports the tracks' languages in ISO 639-1 too (639-2 elsewhere: both match).
Setting: lumen_audio_default (on = keep the file's default track).
No track in the original language (a dubbed-only release), every track's language known: origaudio.py says so.

Subtitles, in the subtitle language (sublang.py: Settings > Subtitles > Preferred language): Kodi shows the first track
tagged with it, which can be a forced one (signs and foreign lines only) or, for Spanish, Spain's when Latin American is
wanted. With audio in another language, Lumen turns on a full track in that language (for Spanish, the chosen variant,
told apart by the track's name or tag); with audio in that language, only a forced track, or none.
Setting: lumen_subs_pick_off (on = Kodi's choice).

Then releases.confirm() remembers the release if its file had full subtitles in the language (the next episode's
source list puts it first).
"""
import json
import re

import xbmc
import xbmcgui

from lumen import config, paths, sublang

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
UNKNOWN = ('', 'und', 'unk', 'mis', 'zxx', 'mul', 'xx')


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


def iso1(code):
	"""ISO 639-1 for a track's code ('ita' -> 'it')."""
	code = (code or '').lower().split('-')[0]
	if len(code) == 2:
		return code
	return next((k for k, v in CODES.items() if code in v), code)


def missing_original(streams, language):
	"""{'want': the original language, 'heard': the tracks' languages (ISO 639-1)} when no track is in the original
	language and every track's language is known; else None."""
	if not streams or not language or language in UNKNOWN or best_track(streams, language):
		return None
	heard = []
	for s in streams:
		code = (s.get('language') or '').lower()
		if code in UNKNOWN:
			return None
		if iso1(code) not in heard and iso1(code) != language and not any(w in (s.get('name') or '').lower() for w in SKIP_WORDS):
			heard.append(iso1(code))
	return {'want': language, 'heard': heard} if heard else None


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
	audio, missing = _audio(play, player)
	if missing:
		try:
			from lumen import origaudio
			origaudio.warn(play, picked, missing)
		except Exception as e:
			log('no original audio: warning failed: %s' % e, xbmc.LOGWARNING)
	subtitles = _rpc('Player.GetProperties', playerid=player, properties=['subtitles', 'currentsubtitle', 'subtitleenabled']) or {}
	full = [s for s in subtitles.get('subtitles') or [] if _in_language(s) and not _forced(s)]
	if subs_enabled():
		_subtitles(player, subtitles, audio)
	try:  # the subtitles saved for this title, back in the list (after the choice: it is about what's inside)
		from lumen import streamsubs
		streamsubs.reload(play)
	except Exception as e:
		log('saved subtitles not reloaded: %s' % e, xbmc.LOGWARNING)
	from lumen import streamsubs
	if streamsubs.enabled() and not full and not sublang.matches(audio) and _worth_a_search(subtitles):
		params = {k: play.get(k) or '' for k in ('media', 'tmdb', 'season', 'episode')}
		params['name'] = picked.get('name', '') if picked else ''
		from urllib.parse import urlencode
		xbmc.executebuiltin('RunPlugin(plugin://plugin.video.lumen/?action=stream_subs&%s)' % urlencode(params))
	try:
		group = releases.confirm(play, [_kind(s) for s in full])
		if group:
			log('remembered release %s for %s (subtitles inside in the language)' % (group, play['tmdb']))
	except Exception as e:
		log('release not remembered: %s' % e, xbmc.LOGWARNING)


def _audio(play, player):
	"""Switch to the original-language track if needed. (the language of the audio now playing, missing_original())."""
	props = _rpc('Player.GetProperties', playerid=player, properties=['audiostreams', 'currentaudiostream']) or {}
	streams, current = props.get('audiostreams') or [], props.get('currentaudiostream') or {}
	playing = (current.get('language') or '').lower()
	if not enabled() or not streams:
		return playing, None
	language = original_language(play['media'], play['tmdb'])
	missing = missing_original(streams, language)
	if missing:
		log('no %s track (tracks: %s)' % (language, ', '.join(s.get('language') or '?' for s in streams)))
	if len(streams) < 2 or not language or playing in _codes(language):
		return playing, missing
	track = best_track(streams, language)
	if not track:
		return playing, missing
	_rpc('Player.SetAudioStream', playerid=player, stream=track['index'])
	log('original language %s: %s (#%d) instead of %s (#%d)' % (language, track.get('language'), track['index'],
	                                                             playing or '?', current.get('index', -1)))
	return (track.get('language') or '').lower(), None


# ---- subtitles -----------------------------------------------------------------------------------------------------



PLAYING = 'lumen.playing'  # Home window property: {media, tmdb, season, episode, name} of the video playing


def _worth_a_search(props):
	"""Whether to look online for subtitles, as what plays has no full ones in the language: a stream, or a file of yours; not a download of
	Lumen's (those get theirs in subs.py), nor a file with subtitles beside it that don't say their language: you put them there."""
	from lumen import downloads, streamsubs
	try:
		playing = xbmc.Player().getPlayingFile()
	except RuntimeError:
		return False
	if not playing.startswith(('http://', 'https://')):
		if downloads.is_download(playing):
			return False
		if any(not s.get('language') and streamsubs.strip_external(s.get('name') or '')[1] for s in props.get('subtitles') or []):
			log('subtitles beside the file, in a language they don\'t say: none looked for')
			return False
	if not props.get('subtitles'):  # not listed by JSON-RPC (player 0): Kodi's languages only, forced can't be told
		return not any(sublang.matches(code) for code in xbmc.Player().getAvailableSubtitleStreams())
	return True


def subs_enabled():
	"""Settings > Playback: choose the subtitle track (on unless switched off, and a language is set)."""
	return sublang.active() and not config.skin_bool('lumen_subs_pick_off')


def _in_language(s):
	"""Is the track (Kodi's {language, name}) in the subtitle language?"""
	return sublang.matches(s.get('language'), s.get('name'))


def _forced(s):
	return bool(s.get('isforced')) or bool(re.search(r'forced|forzad', s.get('name') or '', re.I))


def _kind(s):
	"""'latam' | 'spain' | 'unknown', from the track's tag (es-419...) or its name ("Latino", "Castellano"...); any
	language but Spanish: 'unknown'."""
	return sublang.kind(s.get('language'), s.get('name'))


def _subtitles(player, props, audio):
	streams = props.get('subtitles') or []
	if not streams:
		if xbmc.Player().getAvailableSubtitleStreams():  # JSON-RPC lists them only for player 1, the video player
			log('subtitles not listed for player %d: left as they are' % player)
		return
	current, on = props.get('currentsubtitle') or {}, bool(props.get('subtitleenabled'))
	mine = [s for s in streams if _in_language(s)]
	if not mine:
		return
	if sublang.matches(audio):  # audio in the subtitle language: only what a forced track adds (foreign lines, signs)
		forced = [s for s in mine if _forced(s)]
		if forced:
			if not (on and current.get('index') == forced[0]['index']):
				_rpc('Player.SetSubtitle', playerid=player, subtitle=forced[0]['index'], enable=True)
				log('audio in the subtitle language: forced subtitles %s (#%d)' % (forced[0].get('name') or '', forced[0]['index']))
		elif on and _in_language(current) and not _forced(current):
			_rpc('Player.SetSubtitle', playerid=player, subtitle='off')
			log('audio in the subtitle language: subtitles off')
		return
	full = [s for s in mine if not _forced(s)]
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
