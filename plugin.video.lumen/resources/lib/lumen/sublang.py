"""The language of Lumen's subtitles (Settings > Subtitles > Preferred language).

One language for everything Lumen does with subtitles: the track it turns on at the start of playback (tracks.py), the
search online for streams (streamsubs.py), the subtitles fetched for downloads (subs.py), the source list's check of
what a file has inside (probe.py) and the language chips.

The choices are Kodi's own list of languages (the one under Settings > Player > Language), with Spanish split in two,
Latin American and Spain (Kodi only has "Spanish" and "Spanish (Mexico)"), and Chinese in two, Simplified and
Traditional characters (Kodi has one "Chinese"). Kodi already lists Portuguese twice, Brazil and Portugal.

Those three are families (FAMILIES): two variants ("kinds") each, which read differently, plus 'unknown' (in the
language, which variant unsaid). A subtitle or a track of the family counts as being in the language; the chosen
variant comes first (rank()), then an unknown one, then the other. A kind is told by the track's tag or name (kind()),
by what a subtitle site's data says (subsites.py), and by the text (subs.classify).
"Follow Kodi's setting" takes Kodi's preferred subtitle language instead. Kodi's "Original language" means the
title's own (TMDb, tracks.original_language): English subtitles for Slow Horses, Japanese for an anime. That depends
on the title, so Lumen has to know which one: the video playing (Window(Home).Property(lumen.playing)), or the one a
piece of work is about (title(): the source list, a download's subtitles). With none, there is no language.

The source list looks inside files for its own languages, up to three (look_langs(): Lumen settings > Playback > Sources >
Built-in subtitle languages), which by default is this one.

Skin string lumen_subs_lang: 'es-419' (Latin American, the default), 'es-ES', 'zh-Hans', 'zh-Hant', 'kodi', or a Kodi
language name ('French', 'Portuguese (Brazil)'). The older bool lumen_subs_spain (Preferred Spanish: Spain) still counts while it is unset.
"""
import json
import re
import time

import xbmc

from lumen import config


class Pattern:
	"""re.compile, done at the first use: every plugin call imports this module, and hardly any reads subtitles."""

	def __init__(self, *args):
		self._args = args

	def __getattr__(self, name):  # findall, search...: only until compiled
		compiled = re.compile(*self._args)
		self.findall, self.search, self.match, self.sub = compiled.findall, compiled.search, compiled.match, compiled.sub
		return getattr(compiled, name)

SETTING = 'lumen_subs_lang'
LABEL_SETTING = 'lumen_subs_lang_label'  # what the settings page shows
LATAM, SPAIN, KODI = 'es-419', 'es-ES', 'kodi'
CHS, CHT = 'zh-Hans', 'zh-Hant'  # Chinese in Simplified / Traditional characters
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
	'Hindi': ('हिन्दी',), 'Chinese': ('中文', '简体', '繁體', '繁体', '簡體', '國語', '粵語', 'Mandarin', 'Cantonese'), 'Japanese': ('日本語',), 'Korean': ('한국어',),
	'Thai': ('ไทย',), 'Vietnamese': ('Tiếng Việt',), 'Indonesian': ('Bahasa Indonesia',), 'Malay': ('Bahasa Melayu',),
	'Catalan': ('Català', 'Catala'), 'Basque': ('Euskara',), 'Galician': ('Galego',), 'Estonian': ('Eesti',),
	'Latvian': ('Latviešu',), 'Lithuanian': ('Lietuvių',), 'Icelandic': ('Íslenska',),
}
EXTRA_CODES = {'Portuguese (Brazil)': ('pob', 'pb', 'pt-br'), 'Portuguese': ('pt-pt',),
               'Chinese': ('cmn', 'yue', 'zh-cn', 'zh-tw', 'zh-hk', 'zh-sg', 'zh-mo', 'zh-hans', 'zh-hant', 'chs', 'cht', 'zht', 'zhe'),
               'Spanish': ('esp', 'es-419', 'es-es', 'es-mx', 'es-ar', 'es-co', 'es-cl', 'es-pe', 'es-us', 'es-ve'),
               'Norwegian': ('nob', 'nno', 'nb', 'nn')}
FILE_CODE = {'Portuguese (Brazil)': 'pob'}  # the token Kodi reads in "<video>.<name>.<code>.srt"
# first in the picker, after the two Spanishes
COMMON = ('English', 'Portuguese (Brazil)', 'Portuguese', 'French', 'German', 'Italian')
# a few languages Kodi always has, for when its list can't be read
FALLBACK = ('Arabic', 'Chinese', 'Czech', 'Danish', 'Dutch', 'English', 'Finnish', 'French', 'German', 'Greek', 'Hebrew',
            'Hindi', 'Hungarian', 'Indonesian', 'Italian', 'Japanese', 'Korean', 'Norwegian', 'Polish', 'Portuguese',
            'Portuguese (Brazil)', 'Romanian', 'Russian', 'Swedish', 'Thai', 'Turkish', 'Ukrainian', 'Vietnamese')

# the variants told apart by a track's tag or name, or a release name
SPAIN_HINT = Pattern(r'castellano|espa[nñ]a|\bspain\b|\bcast\b|\bspa\b', re.I)
LATAM_HINT = Pattern(r'latin|latam|\blat\b|latino|es[-_]?419|m[eé]xic|neutral', re.I)
LATAM_TAGS = ('es-419', 'es-mx', 'es-ar', 'es-co', 'es-cl', 'es-pe', 'es-us', 'es-ve')
BR_HINT = Pattern(r'brazil|brasil|pt[-_ .]?br\b|\bpob\b', re.I)
PT_HINT = Pattern(r'portugal|europeu|european|pt[-_ .]pt\b', re.I)
HANS_HINT = Pattern(r'简|simplified|\bchs\b|zh[-_ .]?(cn|hans|sg)\b', re.I)
HANT_HINT = Pattern(r'繁|traditional|\bcht\b|big5|zh[-_ .]?(tw|hant|hk)\b', re.I)

# the languages with two variants. chip: the source list's and the panel's pill; name: a subtitle's name in Kodi's
# list; word: in a download's subtitle file names and the source list's checks (probe.py)
FAMILIES = {
	'Spanish': {'kinds': ('latam', 'spain'), 'keys': {'latam': LATAM, 'spain': SPAIN}, 'names': ('Spanish',),
	            'chip': {'latam': 'LATAM', 'spain': 'ESP', 'unknown': 'ES'},
	            'name': {'latam': 'Latino', 'spain': 'Castellano', 'unknown': 'Español'},
	            'word': {'latam': 'Latino', 'spain': 'Spain', 'unknown': 'Spanish'},
	            'tags': {'latam': LATAM_TAGS, 'spain': ('es-es',)}, 'hint': {'latam': LATAM_HINT, 'spain': SPAIN_HINT}},
	'Portuguese': {'kinds': ('br', 'pt'), 'keys': {'br': 'Portuguese (Brazil)', 'pt': 'Portuguese'},
	               'names': ('Portuguese', 'Portuguese (Brazil)'),
	               'chip': {'br': 'BR', 'pt': 'PT', 'unknown': 'POR'},
	               'name': {'br': 'Português (Brasil)', 'pt': 'Português (Portugal)', 'unknown': 'Português'},
	               'word': {'br': 'Brasil', 'pt': 'Portugal', 'unknown': 'Portuguese'},
	               'tags': {'br': ('pt-br', 'pob', 'pb'), 'pt': ('pt-pt',)}, 'hint': {'br': BR_HINT, 'pt': PT_HINT}},
	'Chinese': {'kinds': ('hans', 'hant'), 'keys': {'hans': CHS, 'hant': CHT}, 'names': ('Chinese',),
	            'chip': {'hans': 'SC', 'hant': 'TC', 'unknown': 'ZH'},
	            # (not 简体中文: Lumen's font has no Chinese characters, and Kodi falls back to none)
	            'name': {'hans': 'Chinese (Simplified)', 'hant': 'Chinese (Traditional)', 'unknown': 'Chinese'},
	            'word': {'hans': 'Simplified', 'hant': 'Traditional', 'unknown': 'Chinese'},
	            'tags': {'hans': ('zh-hans', 'zh-cn', 'zh-sg', 'chs'), 'hant': ('zh-hant', 'zh-tw', 'zh-hk', 'zh-mo', 'cht', 'zht')},
	            'hint': {'hans': HANS_HINT, 'hant': HANT_HINT}},
}
VARIANT_OF = {key: (fam, kind) for fam, f in FAMILIES.items() for kind, key in f['keys'].items()}
LABELS = {LATAM: 'Spanish (Latin America)', SPAIN: 'Spanish (Spain)', CHS: 'Chinese (Simplified)', CHT: 'Chinese (Traditional)'}
KINDS = ('unknown',) + tuple(k for f in FAMILIES.values() for k in f['kinds'])
# a check's words back to kinds (probe.py; older checks: Latino / Spain / Spanish)
WORD_KIND = {w: k for f in FAMILIES.values() for k, w in f['word'].items()}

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
	"""Kodi's language names, as its own subtitle-language setting lists them (English names). GetSettings can change a setting while
	it lists its choices (kodivalues.py); this category's lists don't (LangInfo.cpp)."""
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
	return codes


def family_of(name):
	"""The family (FAMILIES) a setting value or a language name belongs to, or None."""
	if name in VARIANT_OF:
		return VARIANT_OF[name][0]
	return next((f for f, d in FAMILIES.items() if name in d['names']), None)


def make(key):
	"""The language for a setting value: {key, name, iso1, codes, family, variant, label (English, as Kodi names
	languages), file, short, words}. A family's variant (LATAM, 'Portuguese (Brazil)', CHS...) matches every track and
	subtitle of the family (codes, words), its variant first; the family's plain name ('Spanish') has no variant."""
	family, variant = VARIANT_OF.get(key, (family_of(key), None))
	name = key if family == 'Portuguese' or not family else family  # sites search the two Portugueses apart
	label = LABELS.get(key, key)
	names = FAMILIES[family]['names'] if family else (name,)
	codes = set().union(*(_codes(n) for n in names))
	iso1 = sorted(c for c in codes if len(c) == 2)[0] if any(len(c) == 2 for c in codes) else ''
	first = re.split(r'[,;]', name)[0].strip()  # 'Latvian, Lettish', 'Bengali; Bangla': the first name
	words = sorted({re.escape(w) for n in names for w in (n, re.split(r'[,;]', n)[0].strip()) + NATIVE.get(n, ()) if w},
	               key=len, reverse=True)
	return {'key': key, 'name': name, 'iso1': iso1, 'codes': codes, 'family': family, 'variant': variant, 'label': label,
	        'file': FILE_CODE.get(name) or iso1 or (sorted(codes, key=lambda c: (len(c), c)) or ['und'])[0],
	        'short': (iso1 or first[:2]).upper(),
	        'words': _words(words)}


def _words(words):
	"""A pattern for a language's names: whole words, but Chinese and Japanese ones anywhere (no spaces there)."""
	cjk = [w for w in words if re.search('[\u3040-\u9fff]', w)]
	latin = [w for w in words if w not in cjk]
	parts = ([r'(?<!\w)(?:%s)(?!\w)' % '|'.join(latin)] if latin else []) + (['(?:%s)' % '|'.join(cjk)] if cjk else [])
	return re.compile('|'.join(parts), re.I)


def shown(lang):
	"""The language's name in Lumen's language ('Francés' with Kodi in Spanish)."""
	from lumen.lang import t
	return t(lang['label'])


def in_sentence(lang):
	"""The language's name inside a sentence: lower case in Spanish ('Subtítulos en francés')."""
	from lumen import lang as ui
	name = shown(lang)
	return name[:1].lower() + name[1:] if ui.ui_spanish() else name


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
	if value.startswith('Chinese'):
		return _chinese('Tradition' in value)
	return re.sub(r'\s*\(.*?\)\s*$', '', value) if value not in kodi_names() else value


def _spanish(latam=False):
	"""Kodi's Spanish is Spain's unless Kodi's language is Latin American."""
	from lumen.lang import _kodi_language
	ui = _kodi_language()
	return LATAM if latam or (ui.startswith('resource.language.es_') and not ui.endswith('_es')) else SPAIN


def _chinese(traditional=False):
	"""Kodi's Chinese is Simplified unless Kodi's language is Taiwan's or Hong Kong's."""
	from lumen.lang import _kodi_language
	ui = _kodi_language()
	return CHT if traditional or ui.endswith(('_tw', '_hk')) else CHS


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
		cantonese = code == 'cn'  # Hong Kong's: Traditional characters
		code = ISO1_FIX.get(code, code)
		if not code or code in ('xx', 'und'):
			value = None
		elif code == 'es':
			value = _spanish()
		elif code == 'zh':
			value = _chinese(cantonese)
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
	return SPAIN if config.skin_bool('lumen_subs_spain') else DEFAULT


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


def forget():
	"""Read Kodi's setting again now."""
	_cache['t'] = 0


# ---- tracks and results ------------------------------------------------------------------------------------------

def matches(language, name='', lang=None):
	"""Is a track (its language tag, its name) in the subtitle language? (Any variant of a family's.)"""
	lang = lang or current()
	if not lang:
		return False
	tag = (language or '').lower()
	if tag in lang['codes']:
		return True
	if lang['iso1'] and tag.startswith(lang['iso1'] + '-'):
		return True
	return bool(lang['words'].search(name or ''))


def family(lang=None):
	"""The language's family (FAMILIES entry), or None (a language with one variant)."""
	lang = lang or current()
	return FAMILIES.get((lang or {}).get('family'))


def kind(language, name='', lang=None):
	"""Which variant a track is, from its tag (es-419, pt-BR, zh-Hant...) or its name ("Latino", "Brasil", "繁體"...):
	'latam' | 'spain', 'br' | 'pt', 'hans' | 'hant', or 'unknown' (unsaid, or a language with one variant)."""
	fam = family(lang)
	if not fam:
		return 'unknown'
	tag = (language or '').lower()
	for k in fam['kinds']:
		if tag in fam['tags'][k] or fam['hint'][k].search(name or ''):
			return k
	return 'unknown'


def preferred(lang=None):
	"""The kind to pick first: the chosen variant, or 'unknown' (the only kind) for any other language."""
	lang = lang or current()
	return (lang or {}).get('variant') or 'unknown'


def rank(lang=None):
	"""Order of the kinds, best first (a sort key): the chosen variant, an unknown one, the other."""
	first = preferred(lang)
	order = {k: 2 for k in KINDS}
	order['unknown'] = 0 if first == 'unknown' else 1
	order[first] = 0
	return order


def kind_chip(kind, lang=None):
	"""The pill's text for a kind: LATAM / ESP / ES, BR / PT / POR, SC / TC / ZH; '' for other languages."""
	fam = family(lang)
	return fam['chip'].get(kind, fam['chip']['unknown']) if fam else ''


def kind_name(kind, lang=None):
	"""A subtitle's name in Kodi's list: Latino / Castellano / Español, Português (Brasil)..., Chinese (Simplified)
	(in Lumen's language)..."""
	from lumen.lang import t
	fam = family(lang)
	return t(fam['name'].get(kind, fam['name']['unknown'])) if fam else shown(lang or current())


def kind_word(kind, lang=None):
	"""The kind's word in file names and checks: Latino / Spain / Spanish, Brasil / Portugal / Portuguese..."""
	fam = family(lang)
	return fam['word'].get(kind, fam['word']['unknown']) if fam else (lang or current())['name']


def kind_file(kind, lang=None):
	"""The language code a subtitle file of this kind carries (Kodi reads it): Portugal's and Brazil's apart."""
	lang = lang or current()
	return {'br': 'pob', 'pt': 'pt'}.get(kind) if lang.get('family') == 'Portuguese' and kind in ('br', 'pt') else lang['file']


def same_language(name, lang=None):
	"""Is a saved entry's language (a language name) this one, or of its family?"""
	lang = lang or current()
	return bool(lang) and (name == lang['name'] or (lang['family'] is not None and family_of(name) == lang['family']))


def chip(kinds=None, lang=None):
	"""The chip's text for subtitles of these kinds (the best by rank()), or, without kinds, for the preferred one;
	a language with one variant: its code (EN...)."""
	lang = lang or current()
	if not lang:
		return ''
	if not family(lang):
		return lang['short']
	kinds = [WORD_KIND.get(k, k) for k in kinds or ()]
	order = rank(lang)
	best = min(kinds, key=lambda k: order.get(k, 1)) if kinds else preferred(lang)
	return kind_chip(best, lang)


def hint(lang=None):
	"""A release name pattern that says the preferred kind (a family's language), or None."""
	fam, first = family(lang), preferred(lang)
	return fam['hint'].get(first) if fam else None


# ---- the setting -------------------------------------------------------------------------------------------------

def options():
	"""[(value, label)] for the picker: Kodi's setting, the two Spanishes, the most asked for (a long list on a
	remote), then the rest of Kodi's languages (Chinese as its two variants)."""
	from lumen.lang import t
	out = [(KODI, t("Follow Kodi's setting")), (LATAM, shown(make(LATAM))), (SPAIN, shown(make(SPAIN)))]
	names = [n for n in kodi_names() if not n.startswith('Spanish')]
	common = [n for n in COMMON if n in names]
	rest = [(n, shown(make(n))) for n in names if n not in common and not n.startswith('Chinese')]
	if any(n.startswith('Chinese') for n in names):
		rest += [(CHS, shown(make(CHS))), (CHT, shown(make(CHT)))]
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


# ---- the languages the source list looks for inside a file --------------------------------------------------------

LOOK_SETTING = 'lumen_subs_look'  # skin string: setting values joined by '|'; SUBS = the subtitle language (the default)
LOOK_LABEL = 'lumen_subs_look_label'  # what the settings page shows ('' = the default)
SUBS = 'subs'
LOOK_MAX = 3  # the chips a source list row has room for


def _made(key):
	if key not in _cache['made']:
		_cache['made'][key] = make(key)
	return _cache['made'][key]


def _look_pairs(keys):
	"""[(setting value, language)] for these values, in order: SUBS is the subtitle language (left out when there is
	none); two of one family (both Spanishes) are one, the first one's variant first."""
	out, seen = [], set()
	for key in keys:
		lang = current() if key == SUBS else _made(key)
		ident = lang and (lang['family'] or lang['name'])
		if lang and ident not in seen:
			seen.add(ident)
			out.append((key, lang))
	return out


def _look(keys):
	return [lang for _, lang in _look_pairs(keys)]


def look_keys():
	value = xbmc.getInfoLabel('Skin.String(%s)' % LOOK_SETTING)
	return [k for k in value.split('|') if k] or [SUBS]


def look_langs():
	"""The languages the source list looks for in the subtitles inside a file (up to LOOK_MAX): a chip for each."""
	return _look(look_keys())[:LOOK_MAX]


def wide(lang):
	"""Does the language's chip need the wide pill (a family with LATAM among its codes)?"""
	fam = family(lang)
	return bool(fam) and max(len(c) for c in fam['chip'].values()) > 3


def look_label():
	from lumen.lang import t
	keys = look_keys()
	if keys == [SUBS]:
		return ''
	return ', '.join(t('Preferred language') if key == SUBS else shown(lang) for key, lang in _look_pairs(keys)[:LOOK_MAX])


def pick_look():
	"""action=subs_look (Lumen settings > Playback > Sources > Show if files have subtitles in, and the source list's More menu): up to
	LOOK_MAX languages. True when it changed."""
	import xbmcgui
	from lumen.lang import t
	now = current()
	opts = [(SUBS, t('Subtitles > Preferred language: %s') % (shown(now) if now else t('None')))]
	opts += [o for o in options() if o[0] != KODI]
	keys = [k for k, _ in opts]
	before = look_keys()
	chosen = xbmcgui.Dialog().multiselect(t('Show if files have subtitles in (up to %d)') % LOOK_MAX, [l for _, l in opts],
	                                      preselect=[keys.index(k) for k in before if k in keys])
	if chosen is None:
		return False
	picked, langs = [], []
	for key in [keys[i] for i in sorted(chosen)] or [SUBS]:
		got = _look([key])
		if got and any(got[0] is l or (got[0]['family'] or got[0]['name']) == (l['family'] or l['name']) for l in langs):
			continue  # another of a family already chosen
		picked.append(key)
		langs += got
	if len(langs) > LOOK_MAX:
		picked, langs = picked[:LOOK_MAX], langs[:LOOK_MAX]
		xbmcgui.Dialog().notification(t('Up to %d languages') % LOOK_MAX, ', '.join(shown(l) for l in langs),
		                              xbmcgui.NOTIFICATION_INFO, 5000)
	if picked == before:
		return False
	_set(LOOK_SETTING, '|'.join(picked))
	xbmc.sleep(100)
	publish_look()
	return True


def publish_look():
	for name, text in ((LOOK_LABEL, look_label()), (AUDIO_LABEL, audio_label())):
		if xbmc.getInfoLabel('Skin.String(%s)' % name) != text:
			_set(name, text)


# ---- the languages the source list looks for among a file's audio tracks -------------------------------------------

AUDIO_SETTING = 'lumen_audio_look'  # skin string: setting values joined by '|'; ORIGINAL = the title's own (the default)
AUDIO_LABEL = 'lumen_audio_look_label'  # what the settings page shows ('' = the default)


def _audio_pairs(keys):
	"""[(setting value, language)] as _look_pairs, ORIGINAL being the title's original language (left out when it is
	not known: no title in use, or TMDb has none)."""
	out, seen = [], set()
	for key in keys:
		if key == ORIGINAL:
			which = _title['now'] or _playing()
			value = original_value(*which) if which else None
			lang = _made(value) if value else None
		else:
			lang = _made(key)
		ident = lang and (lang['family'] or lang['name'])
		if lang and ident not in seen:
			seen.add(ident)
			out.append((key, lang))
	return out


def audio_keys():
	value = xbmc.getInfoLabel('Skin.String(%s)' % AUDIO_SETTING)
	return [k for k in value.split('|') if k] or [ORIGINAL]


def audio_langs():
	"""The languages the source list looks for among the audio tracks inside a file (up to LOOK_MAX): a pill for each."""
	return [lang for _, lang in _audio_pairs(audio_keys())][:LOOK_MAX]


def dub_lang(meta=None):
	"""The language the user would hear a dubbed title in, for the source list's pick about audio: the first one looked for among the audio that isn't the
	title's own, or else the first one of the subtitles. None: neither, or the title was made in it. meta: of the title; without, in general."""
	key = next((k for k in audio_keys() if k != ORIGINAL), None)
	lang = _made(key) if key else next(iter(look_langs()), None)
	if lang and meta:
		which = use(meta) or _title['now']
		value = original_value(*which) if which else None
		own = _made(value) if value else None
		if own and (own['family'] or own['name']) == (lang['family'] or lang['name']):
			return None
	return lang


def plain(lang, sentence=False):
	"""Its name without a variant ('Spanish'). sentence: in_sentence()."""
	from lumen.lang import t, ui_spanish
	name = t(lang['family'] or lang['label'])
	return name[:1].lower() + name[1:] if sentence and ui_spanish() else name


def audio_label():
	from lumen.lang import t
	keys = audio_keys()
	if keys == [ORIGINAL]:
		return ''
	names, seen = [], set()
	for key in keys:
		lang = None if key == ORIGINAL else _made(key)
		ident = lang['family'] or lang['name'] if lang else ORIGINAL
		if ident not in seen:
			seen.add(ident)
			names.append(shown(lang) if lang else t('Original language'))
	return ', '.join(names[:LOOK_MAX])


def pick_audio():
	"""action=audio_look (Lumen settings > Playback > Sources > Show if files have audio in, and the source list's More menu): up to LOOK_MAX
	languages. True when it changed."""
	import xbmcgui
	from lumen.lang import t
	opts = [(ORIGINAL, t("Each title's original language"))] + [o for o in options() if o[0] != KODI]
	keys = [k for k, _ in opts]
	before = audio_keys()
	chosen = xbmcgui.Dialog().multiselect(t('Show if files have audio in (up to %d)') % LOOK_MAX, [l for _, l in opts],
	                                      preselect=[keys.index(k) for k in before if k in keys])
	if chosen is None:
		return False
	picked, seen = [], set()
	for key in [keys[i] for i in sorted(chosen)] or [ORIGINAL]:
		if key != ORIGINAL:
			lang = _made(key)
			ident = lang['family'] or lang['name']
			if ident in seen:
				continue  # another of a family already chosen
			seen.add(ident)
		picked.append(key)
	if len(picked) > LOOK_MAX:
		picked = picked[:LOOK_MAX]
		xbmcgui.Dialog().notification(t('Up to %d languages') % LOOK_MAX, ', '.join(
			t('Original language') if k == ORIGINAL else shown(_made(k)) for k in picked), xbmcgui.NOTIFICATION_INFO, 5000)
	if picked == before:
		return False
	_set(AUDIO_SETTING, '|'.join(picked))
	xbmc.sleep(100)
	publish_look()
	return True


def publish():
	"""The settings page's labels, and the chips' code (ES, EN...), as skin and window values."""
	publish_look()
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
	"""action=subs_lang: the settings page's Preferred language row."""
	import xbmcgui
	from lumen.lang import t
	opts = options()
	value = setting()
	keys = [k for k, _ in opts]
	chosen = xbmcgui.Dialog().select(t('Preferred language'), [l for _, l in opts], preselect=keys.index(value) if value in keys else 1)
	if chosen < 0:
		return
	_set(SETTING, keys[chosen])
	xbmc.sleep(100)
	forget()
	publish()
