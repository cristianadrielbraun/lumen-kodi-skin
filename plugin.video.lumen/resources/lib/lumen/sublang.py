"""The language of Lumen's subtitles (Settings > Subtitles > Subtitle language).

One language for everything Lumen does with subtitles: the track it turns on at the start of playback (tracks.py), the
search online for streams (streamsubs.py), the subtitles fetched for downloads (subs.py), the source list's check of
what a file has inside (probe.py) and the language chips.

The choices are Kodi's own list of languages (the one under Settings > Player > Language), with Spanish split in two:
Latin American and Spain. Kodi only has "Spanish" (and "Spanish (Mexico)"), and the two read differently; subtitle
sites call both "Spanish", so Lumen tells them apart by the text (subs.classify) and by the track's tag or name.
"Follow Kodi's setting" takes Kodi's preferred subtitle language instead. Kodi's "Original language" means the
title's own (TMDb, tracks.original_language): English subtitles for Slow Horses, Japanese for an anime. That depends
on the title, so Lumen has to know which one: the video playing (Window(Home).Property(lumen.playing)), or the one a
piece of work is about (title(): the source list, a download's subtitles). With none, there is no language.

Skin string lumen_subs_lang: 'es-419' (Latin American, the default), 'es-ES', 'kodi', or a Kodi language name ('French',
'Portuguese (Brazil)'). The older bool lumen_subs_spain (Preferred Spanish: Spain) still counts while it is unset.
"""
import json
import re
import time

import xbmc

SETTING = 'lumen_subs_lang'
LABEL_SETTING = 'lumen_subs_lang_label'  # what the settings page shows
LATAM, SPAIN, KODI = 'es-419', 'es-ES', 'kodi'
ORIGINAL = 'original'  # Kodi's setting: the title's original language
ISO1_FIX = {'cn': 'zh'}  # TMDb's Cantonese
DEFAULT = LATAM

# ISO 639-2 has two forms for some languages: MKV and Kodi use the bibliographic one, other tools the terminology one
ALT = {'fre': 'fra', 'ger': 'deu', 'chi': 'zho', 'dut': 'nld', 'cze': 'ces', 'slo': 'slk', 'rum': 'ron', 'gre': 'ell',
       'ice': 'isl', 'per': 'fas', 'may': 'msa', 'baq': 'eus', 'arm': 'hye', 'geo': 'kat', 'mac': 'mkd', 'alb': 'sqi',
       'bur': 'mya', 'wel': 'cym', 'tib': 'bod'}
ALT.update({v: k for k, v in list(ALT.items())})
# how a track or a subtitle file may name the language itself (besides Kodi's English name)
NATIVE = {
	'Spanish': ('Español', 'Espanol', 'Castellano', 'Latino'), 'English': ('English',), 'French': ('Français', 'Francais'),
	'German': ('Deutsch',), 'Italian': ('Italiano',), 'Portuguese': ('Português', 'Portugues'),
	'Portuguese (Brazil)': ('Português (Brasil)', 'Brasileiro', 'Brazilian', 'pt-BR'), 'Dutch': ('Nederlands',),
	'Polish': ('Polski',), 'Czech': ('Čeština', 'Cesky'), 'Slovak': ('Slovenčina',), 'Hungarian': ('Magyar',),
	'Romanian': ('Română', 'Romana'), 'Greek': ('Ελληνικά',), 'Turkish': ('Türkçe', 'Turkce'), 'Swedish': ('Svenska',),
	'Danish': ('Dansk',), 'Norwegian': ('Norsk',), 'Finnish': ('Suomi',), 'Russian': ('Русский',),
	'Ukrainian': ('Українська',), 'Bulgarian': ('Български',), 'Serbian': ('Srpski', 'Српски'), 'Croatian': ('Hrvatski',),
	'Slovenian': ('Slovenščina',), 'Arabic': ('العربية',), 'Hebrew': ('עברית',), 'Persian': ('فارسی', 'Farsi'),
	'Hindi': ('हिन्दी',), 'Chinese': ('中文', 'Mandarin', 'Cantonese'), 'Japanese': ('日本語',), 'Korean': ('한국어',),
	'Thai': ('ไทย',), 'Vietnamese': ('Tiếng Việt',), 'Indonesian': ('Bahasa Indonesia',), 'Malay': ('Bahasa Melayu',),
	'Catalan': ('Català', 'Catala'), 'Basque': ('Euskara',), 'Galician': ('Galego',), 'Estonian': ('Eesti',),
	'Latvian': ('Latviešu',), 'Lithuanian': ('Lietuvių',), 'Icelandic': ('Íslenska',),
}
EXTRA_CODES = {'Portuguese (Brazil)': ('pob', 'pb', 'pt-br'), 'Portuguese': ('pt-pt',), 'Chinese': ('cmn', 'yue', 'zh-cn', 'zh-tw', 'zh-hans', 'zh-hant'),
               'Spanish': ('esp', 'es-419', 'es-es', 'es-mx', 'es-ar', 'es-co', 'es-cl', 'es-pe', 'es-us', 'es-ve'),
               'Norwegian': ('nob', 'nno', 'nb', 'nn')}
FILE_CODE = {'Portuguese (Brazil)': 'pob'}  # the token Kodi reads in "<video>.<name>.<code>.srt"
# first in the picker, after the two Spanishes
COMMON = ('English', 'Portuguese (Brazil)', 'Portuguese', 'French', 'German', 'Italian')
# a few languages Kodi always has, for when its list can't be read
FALLBACK = ('Arabic', 'Chinese', 'Czech', 'Danish', 'Dutch', 'English', 'Finnish', 'French', 'German', 'Greek', 'Hebrew',
            'Hindi', 'Hungarian', 'Indonesian', 'Italian', 'Japanese', 'Korean', 'Norwegian', 'Polish', 'Portuguese',
            'Portuguese (Brazil)', 'Romanian', 'Russian', 'Swedish', 'Thai', 'Turkish', 'Ukrainian', 'Vietnamese')

# Spanish only: Latin American and Spain told apart by a track's tag or name, or a release name
SPAIN_HINT = re.compile(r'castellano|espa[nñ]a|\bspain\b|\bcast\b|\bspa\b', re.I)
LATAM_HINT = re.compile(r'latin|latam|\blat\b|latino|es[-_]?419|m[eé]xic|neutral', re.I)
LATAM_TAGS = ('es-419', 'es-mx', 'es-ar', 'es-co', 'es-cl', 'es-pe', 'es-us', 'es-ve')

_cache = {'t': 0, 'kodi': None, 'names': None, 'made': {}, 'orig': {}}
_title = {'now': None}  # (media, tmdb) this process works on (title()), before the video playing
RECHECK = 30  # seconds: Kodi's own subtitle language is read again after this (Lumen's setting, every time)


def _rpc(method, **params):
	try:
		res = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
		return res.get('result')
	except Exception:
		return None


def kodi_names():
	"""Kodi's language names, as its own subtitle-language setting lists them (English names: a4k searches by them)."""
	if _cache['names'] is None:
		res = _rpc('Settings.GetSettings', level='expert', filter={'section': 'player', 'category': 'language'}) or {}
		setting = next((s for s in res.get('settings') or [] if s.get('id') == 'locale.subtitlelanguage'), {})
		names = [o['value'] for o in setting.get('options') or [] if o.get('value') not in ('none', 'forced_only', 'original', 'default')]
		_cache['names'] = names or list(FALLBACK)
	return _cache['names']


def _codes(name):
	"""Every tag a track in this language may carry: ISO 639-1, both 639-2 forms, regional tags."""
	codes = set()
	for fmt in (xbmc.ISO_639_1, xbmc.ISO_639_2):
		try:
			code = (xbmc.convertLanguage(name, fmt) or '').lower()
		except Exception:
			code = ''
		if code:
			codes.add(code)
			if code in ALT:
				codes.add(ALT[code])
	codes.update(EXTRA_CODES.get(name, ()))
	if name == 'Portuguese (Brazil)':
		codes -= {'pt', 'por'}  # those are Portugal's (or unsaid): a Brazilian track says so
	return codes


def make(key):
	"""The language for a setting value: {key, name, iso1, codes, variant, label (English, as Kodi names languages),
	file, short, words}."""
	if key in (LATAM, SPAIN):
		name, variant = 'Spanish', 'latam' if key == LATAM else 'spain'
		label = 'Spanish (Latin America)' if key == LATAM else 'Spanish (Spain)'
	else:
		name, variant, label = key, None, key
	codes = _codes(name)
	iso1 = sorted(c for c in codes if len(c) == 2)[0] if any(len(c) == 2 for c in codes) else ''
	if name == 'Portuguese (Brazil)':
		iso1 = 'pt'  # its chip says PT; its tracks are told apart by codes and names, not by this
	first = re.split(r'[,;]', name)[0].strip()  # 'Latvian, Lettish', 'Bengali; Bangla': the first name
	words = sorted({re.escape(w) for w in (name, first) + NATIVE.get(name, ()) if w}, key=len, reverse=True)
	return {'key': key, 'name': name, 'iso1': iso1, 'codes': codes, 'variant': variant, 'label': label,
	        'file': FILE_CODE.get(name) or iso1 or (sorted(codes, key=lambda c: (len(c), c)) or ['und'])[0],
	        'short': (iso1 or first[:2]).upper(),
	        'words': re.compile(r'(?<!\w)(%s)(?!\w)' % '|'.join(words), re.I)}


def shown(lang):
	"""The language's name in Lumen's language ('Francés' with Kodi in Spanish)."""
	from lumen.lang import t
	return t(lang['label'])


def in_sentence(lang):
	"""The language's name inside a sentence: lower case in Spanish ('Subtítulos en francés')."""
	from lumen import lang as ui
	name = shown(lang)
	return name[:1].lower() + name[1:] if ui.spanish() else name


def _kodi_choice():
	"""Kodi's preferred subtitle language as a setting value, or None (none, forced only, original)."""
	value = (_rpc('Settings.GetSettingValue', setting='locale.subtitlelanguage') or {}).get('value') or ''
	if value == 'default':  # Kodi's interface language
		value = xbmc.getLanguage(xbmc.ENGLISH_NAME) or ''
	if value == 'original':
		return ORIGINAL
	if not value or value in ('none', 'forced_only'):
		return None
	if value.startswith('Spanish'):
		return _spanish(value == 'Spanish (Mexico)')
	return re.sub(r'\s*\(.*?\)\s*$', '', value) if value not in kodi_names() else value


def _spanish(latam=False):
	"""Kodi's Spanish is Spain's unless Kodi's language is Latin American."""
	from lumen.lang import _kodi_language
	ui = _kodi_language()
	return LATAM if latam or (ui.startswith('resource.language.es_') and not ui.endswith('_es')) else SPAIN


class title:
	"""with sublang.title(meta): the work inside is about this title ({media | mediatype, tmdb | tmdb_id}), for
	Kodi's "Original language". use(meta) sets it until changed."""

	def __init__(self, meta):
		self.meta = meta

	def __enter__(self):
		self.before = _title['now']
		use(self.meta)
		return self

	def __exit__(self, *exc):
		_title['now'] = self.before


def use(meta):
	media = (meta or {}).get('mediatype') or (meta or {}).get('media')
	tmdb = (meta or {}).get('tmdb_id') or (meta or {}).get('tmdb')
	_title['now'] = (('episode' if media in ('episode', 'tvshow', 'season') else 'movie'), str(tmdb)) if tmdb else None


def _playing():
	import xbmcgui
	try:
		data = json.loads(xbmcgui.Window(10000).getProperty('lumen.playing') or '{}')
	except ValueError:
		return None
	return (data['media'], str(data['tmdb'])) if data.get('tmdb') and data.get('media') else None


def original_value(media, tmdb):
	"""The setting value for the title's original language ('English', LATAM...), or None (unknown)."""
	key = (media, tmdb)
	if key not in _cache['orig']:
		try:
			from lumen import tracks
			code = tracks.original_language(media, tmdb)
		except Exception:
			return None  # no answer now (offline): asked again next time
		code = ISO1_FIX.get(code, code)
		if not code or code in ('xx', 'und'):
			value = None
		elif code == 'es':
			value = _spanish()
		elif code == 'pt':
			value = 'Portuguese'
		else:
			value = xbmc.convertLanguage(code, xbmc.ENGLISH_NAME) or None
		_cache['orig'][key] = value
	return _cache['orig'][key]


def setting():
	"""The raw setting value ('es-419', 'es-ES', 'kodi', a language name); the default while unset."""
	value = xbmc.getInfoLabel('Skin.String(%s)' % SETTING)
	if value:
		return value
	return SPAIN if xbmc.getCondVisibility('Skin.HasSetting(lumen_subs_spain)') else DEFAULT


def _kodi():
	now = time.time()
	if now - _cache['t'] > RECHECK:
		_cache['kodi'], _cache['t'] = _kodi_choice(), now
	return _cache['kodi']


def following_original():
	"""Following Kodi's setting, set to Original language."""
	return setting() == KODI and _kodi() == ORIGINAL


def active():
	"""Is there a subtitle language, or will there be one for each title (Original language)? For the switches that
	turn Lumen's subtitle work on."""
	return bool(current()) or following_original()


def current():
	"""The language Lumen's subtitles are in now, or None: following Kodi, set to none / forced only, or to original
	with no title known (see title()) or none known for it."""
	value = setting()
	if value == KODI:
		value = _kodi()
	if value == ORIGINAL:
		which = _title['now'] or _playing()
		value = original_value(*which) if which else None
	if not value:
		return None
	if value not in _cache['made']:
		_cache['made'][value] = make(value)
	return _cache['made'][value]


def a4k():
	"""Is a4kSubtitles there to search with (the online search and the subtitles for downloads)?"""
	return xbmc.getCondVisibility('System.AddonIsEnabled(service.subtitles.a4ksubtitles)')


def forget():
	"""Read Kodi's setting again now."""
	_cache['t'] = 0


# ---- tracks and results ------------------------------------------------------------------------------------------

def matches(language, name='', lang=None):
	"""Is a track (its language tag, its name) in the subtitle language?"""
	lang = lang or current()
	if not lang:
		return False
	tag = (language or '').lower()
	if tag in lang['codes']:
		return True
	if lang['iso1'] and tag.startswith(lang['iso1'] + '-') and lang['name'] != 'Portuguese (Brazil)' and not \
			(lang['name'] == 'Portuguese' and tag == 'pt-br'):
		return True
	return bool(lang['words'].search(name or ''))


def kind(language, name='', lang=None):
	"""'latam' | 'spain' | 'unknown': which Spanish a track is (tag es-419 / es-ES, or "Latino" / "Castellano" in its
	name). Every other language has one kind, 'unknown'."""
	lang = lang or current()
	if not lang or lang['name'] != 'Spanish':
		return 'unknown'
	tag = (language or '').lower()
	if tag in LATAM_TAGS or LATAM_HINT.search(name or ''):
		return 'latam'
	if tag == 'es-es' or SPAIN_HINT.search(name or ''):
		return 'spain'
	return 'unknown'


def preferred(lang=None):
	"""The kind to pick first: the chosen Spanish, or 'unknown' (the only kind) for any other language."""
	lang = lang or current()
	return (lang or {}).get('variant') or 'unknown'


def rank(lang=None):
	"""Order of the kinds, best first (a sort key)."""
	first = preferred(lang)
	if first == 'spain':
		return {'spain': 0, 'unknown': 1, 'latam': 2}
	if first == 'latam':
		return {'latam': 0, 'unknown': 1, 'spain': 2}
	return {'unknown': 0, 'latam': 1, 'spain': 1}


# the chips: which Spanish a file has (LATAM / ESP; ES when its tracks don't say); other languages, their code
CHIP = {'latam': 'LATAM', 'spain': 'ESP', 'unknown': 'ES'}
WORD_KIND = {'Latino': 'latam', 'Spain': 'spain', 'Spanish': 'unknown'}  # probe.py's words for the kinds


def chip(kinds=None, lang=None):
	"""The chip's text for subtitles of these kinds (the best by rank()), or, without kinds, for the preferred one."""
	lang = lang or current()
	if not lang:
		return ''
	if lang['name'] != 'Spanish':
		return lang['short']
	kinds = [WORD_KIND.get(k, k) for k in kinds or ()]
	order = rank(lang)
	best = min(kinds, key=lambda k: order.get(k, 1)) if kinds else preferred(lang)
	return CHIP.get(best, 'ES')


def hint(lang=None):
	"""A release name pattern that says the preferred kind (Spanish only), or None."""
	first = preferred(lang)
	return LATAM_HINT if first == 'latam' else SPAIN_HINT if first == 'spain' else None


# ---- the setting -------------------------------------------------------------------------------------------------

def options():
	"""[(value, label)] for the picker: Kodi's setting, the two Spanishes, the most asked for (a long list on a
	remote), then the rest of Kodi's languages."""
	from lumen.lang import t
	out = [(KODI, t("Follow Kodi's setting")), (LATAM, shown(make(LATAM))), (SPAIN, shown(make(SPAIN)))]
	names = [n for n in kodi_names() if not n.startswith('Spanish')]
	common = [n for n in COMMON if n in names]
	rest = [(n, shown(make(n))) for n in names if n not in common]
	return out + [(n, shown(make(n))) for n in common] + sorted(rest, key=lambda o: o[1].lower())


def label():
	"""What the settings page shows for the current value."""
	from lumen.lang import t
	value = setting()
	if value == KODI:
		lang = current()
		if following_original():
			return '%s: %s' % (t("Kodi's setting"), t('Original language') + (' (%s)' % shown(lang) if lang else ''))
		return '%s: %s' % (t("Kodi's setting"), shown(lang) if lang else t('None'))
	return shown(make(value))


def _set(name, value):
	"""Skin.SetString with the value quoted: some of Kodi's language names have commas ('Latvian, Lettish')."""
	xbmc.executebuiltin('Skin.SetString(%s,"%s")' % (name, value.replace('"', "'")))


def publish():
	"""The settings page's label, and the chips' code (ES, EN...), as skin and window values."""
	lang = current()
	text = label()
	if xbmc.getInfoLabel('Skin.String(%s)' % LABEL_SETTING) != text:
		_set(LABEL_SETTING, text)
	import xbmcgui
	home = xbmcgui.Window(10000)
	if lang is None and following_original():  # no title known here: the source list sets its own (show_code())
		return
	code = chip(lang=lang)  # the empty chips (none inside, checking) and the player's download button
	if home.getProperty('lumen.subs.code') != code:
		home.setProperty('lumen.subs.code', code)


def show_code():
	"""The chips' code for the title in use (title() / use()): the source list, with Kodi's Original language."""
	import xbmcgui
	xbmcgui.Window(10000).setProperty('lumen.subs.code', chip())


def pick():
	"""action=subs_lang: the settings page's Subtitle language row."""
	import xbmcgui
	from lumen.lang import t
	opts = options()
	value = setting()
	keys = [k for k, _ in opts]
	chosen = xbmcgui.Dialog().select(t('Subtitle language'), [l for _, l in opts], preselect=keys.index(value) if value in keys else 1)
	if chosen < 0:
		return
	_set(SETTING, keys[chosen])
	xbmc.sleep(100)
	forget()
	publish()
