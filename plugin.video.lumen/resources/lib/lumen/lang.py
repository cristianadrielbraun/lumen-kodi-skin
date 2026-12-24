"""Languages: Lumen's own text follows Kodi's interface language (Settings > Interface > Regional > Language); the
metadata follows Lumen settings > General > Metadata > Metadata language, Kodi's language unless set.

  - Lumen's own interface text, through t('English text'): Spanish Kodi (resource.language.es_*) looks it up in es.py
    by the English string itself, and falls back to the English when missing. Format after translating:
    t('%d titles') % n. The skin's own strings live in skin.lumen/language/*/strings.po (Kodi picks them by its
    language). ui_spanish() and date() go with it.
  - TMDb metadata: titles, plots, taglines, genres, episode names. English stays the base record (it is always
    complete); in Spanish the translation is laid over it field by field, Latin American first, then Spain, or the
    other way round, so a title without a translation simply stays English. chain(), spanish(), code(), key(),
    overlay() and genre() go with it.
  - Titles in the original language (a skin bool): a movie's or show's title as TMDb has it originally, the rest in
    the metadata language, unless Lumen's font can't draw it (original_title()). The translated one rides along
    (translated()), for the skin to show under the logo.
"""
import json
import re
import time

_state = {'checked': 0, 'chain': ()}
RECHECK = 30  # seconds: the service is long-lived and the user may switch Kodi's language meanwhile
META_SETTING = 'lumen_meta_lang'  # skin string: empty (Kodi's language), en, es-MX, es-ES
ORIGINAL_SETTING = 'lumen_original_titles'  # skin bool
CHAINS = {'en': (), 'es-MX': ('es-MX', 'es-ES'), 'es-ES': ('es-ES', 'es-MX')}


def _kodi_language():
	try:
		import xbmc
		res = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue',
		                                                  'params': {'setting': 'locale.language'}})))
		return (res.get('result') or {}).get('value') or ''
	except Exception:
		return ''


HOLD = 1  # seconds the skin's settings are taken as read: a row asks for them once per title, and each time stops the screen
_held = {}  # {what was asked: (when, answer)}


def _hold(ask, what, missing):
	"""xbmc.<ask>(what), or the answer it gave less than HOLD seconds ago; missing: outside Kodi."""
	at, value = _held.get(what, (0, missing))
	now = time.time()
	if not 0 <= now - at < HOLD:
		try:
			import xbmc
			value = getattr(xbmc, ask)(what)
		except Exception:
			return missing
		_held[what] = (now, value)
	return value


def forget():
	"""Read Kodi's language and the skin's settings again when next asked: the service lives on while they change."""
	_state['checked'] = 0
	_held.clear()


def ui_chain():
	"""Kodi's language as TMDb languages, best first: () for English (and any language Lumen isn't translated into)."""
	now = time.time()
	if now - _state['checked'] > RECHECK:
		addon = _kodi_language()  # e.g. resource.language.es_mx
		m = re.search(r'\.([a-z]{2})_([a-z]{2})$', addon)
		if m and m.group(1) == 'es':
			_state['chain'] = ('es-ES', 'es-MX') if m.group(2) == 'es' else ('es-MX', 'es-ES')
		else:
			_state['chain'] = ()
		_state['checked'] = now
	return _state['chain']


def ui_spanish():
	"""Lumen's own text in Spanish (Kodi's language)."""
	return bool(ui_chain())


def meta_setting():
	value = _hold('getInfoLabel', 'Skin.String(%s)' % META_SETTING, '')
	return value if value in CHAINS else ''


def chain():
	"""TMDb languages to lay over the English record, best first: () for English. Lumen's Metadata language, or
	Kodi's."""
	value = meta_setting()
	return CHAINS[value] if value else ui_chain()


def spanish():
	"""Metadata in Spanish."""
	return bool(chain())


def code():
	"""The TMDb language to ask in, where one call has to do (search, season lists): the best one."""
	return chain()[0] if chain() else 'en-US'


def key(base, titled=False):
	"""Cache key for language-dependent records: English records keep their old keys. titled: records whose title
	follows Titles in the original language."""
	return base + ('|' + chain()[0] if chain() else '') + ('|original' if titled and originals() else '')


def signature():
	"""What the rows on disk depend on (servicemain rebuilds them when it changes): the metadata language, Kodi's
	when it differs (row names), original titles. The plain case stays the language code alone ('en-US', 'es-MX')."""
	sig = code()
	ui = ui_chain()[0] if ui_chain() else 'en-US'
	if ui != sig:
		sig += '.ui-' + ui
	return sig + ('.original' if originals() else '')


# ---- original titles --------------------------------------------------------

def originals():
	return bool(_hold('getInfoLabel', 'Skin.HasSetting(%s)' % ORIGINAL_SETTING, ''))  # as config.skin_bool


_drawn = []


def drawn(text):
	"""Lumen's font draws every character of text (fontchars.py: Kodi has no fallback font, a missing one shows as a
	box). Latin with its extensions, Greek, Cyrillic: yes. Japanese, Korean, Chinese, Thai, Hindi, Arabic: no."""
	if not _drawn:
		from lumen.fontchars import RANGES
		for part in ''.join(RANGES).split(','):
			a, _, b = part.partition('-')
			_drawn.append((int(a, 16), int(b or a, 16)))
	import bisect
	starts = [a for a, _ in _drawn]
	for c in text:
		i = bisect.bisect_right(starts, ord(c)) - 1
		if i < 0 or ord(c) > _drawn[i][1]:
			return False
	return True


def translated(d, movie, original):
	"""With the original title shown: the title in the metadata language, when it reads differently ('' otherwise).
	The skin shows it under the title logo when Lumen settings > General > Metadata > Translated title below is on."""
	value = (d.get('title' if movie else 'name') or '').strip()
	return value if original and value and value.casefold() != original.casefold() else ''


def original_title(d, movie):
	"""The original title to show in place of the translated one, or '' (setting off, none, or not drawable)."""
	if not originals():
		return ''
	import unicodedata
	value = unicodedata.normalize('NFC', (d.get('original_title' if movie else 'original_name') or '').strip())
	return value if value and drawn(value) else ''


# ---- metadata -------------------------------------------------------------

def overlay(d, fields=('title', 'name', 'overview', 'tagline')):
	"""Lay the best Spanish translation over an English TMDb record fetched with append_to_response=translations
	(field by field: an empty Spanish field keeps the English). Returns d."""
	if not chain():
		return d
	found = {}
	for t in ((d.get('translations') or {}).get('translations') or []):
		found['%s-%s' % (t.get('iso_639_1'), t.get('iso_3166_1'))] = t.get('data') or {}
	for f in fields:
		for code_ in chain():
			value = (found.get(code_) or {}).get(f)
			if value and value.strip():
				d[f] = value
				break
		else:
			if f == 'tagline':  # a lone English line under Spanish text looks broken; no tagline reads fine
				d[f] = ''
			elif f in ('title', 'name') and (d.get('original_language') or '') == chain()[0][:2]:
				# a Spanish-language title has no Spanish translation (TMDb leaves it empty): its own title, not the
				# English one (La casa de papel, not Money Heist)
				d[f] = d.get('original_' + f) or d.get(f)
	if d.get('genres'):
		d['genres'] = [dict(g, name=genre(g.get('id'), g.get('name'))) for g in d['genres']]
	return d


GENRES_ES = {
	28: 'Acción', 12: 'Aventura', 16: 'Animación', 35: 'Comedia', 80: 'Crimen', 99: 'Documental', 18: 'Drama',
	10751: 'Familia', 14: 'Fantasía', 36: 'Historia', 27: 'Terror', 10402: 'Música', 9648: 'Misterio', 10749: 'Romance',
	878: 'Ciencia ficción', 10770: 'Película de TV', 53: 'Suspenso', 10752: 'Bélica', 37: 'Western',
	10759: 'Acción y aventura', 10762: 'Infantil', 10763: 'Noticias', 10764: 'Reality', 10765: 'Ciencia ficción y fantasía',
	10766: 'Telenovela', 10767: 'Programa de entrevistas', 10768: 'Guerra y política',
}


def genre(genre_id, english):
	return GENRES_ES.get(genre_id, english) if chain() else english


GENERIC_EPISODE = re.compile(r'^(Episodio|Capítulo|Episode)\s+\d+$', re.I)


def merge_episodes(local, english):
	"""Season record in the best Spanish + the same in English: per episode, the Spanish name and overview unless
	TMDb only had a placeholder ('Episodio 4') or nothing; then the English ones."""
	by_number = {e.get('episode_number'): e for e in (english or {}).get('episodes') or []}
	for e in (local or {}).get('episodes') or []:
		en = by_number.get(e.get('episode_number')) or {}
		if (not e.get('name') or GENERIC_EPISODE.match(e['name'])) and en.get('name'):
			e['name'] = en['name']
		if not (e.get('overview') or '').strip():
			e['overview'] = en.get('overview') or ''
	if local is not None and not (local.get('overview') or '').strip():
		local['overview'] = (english or {}).get('overview') or ''
	return local


MONTHS_ES = ('ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sept', 'oct', 'nov', 'dic')


def date(iso, long=True):
	"""'2026-03-07' -> '7 Mar 2026' / '7 mar 2026' (long) or '7 Mar' / '7 mar' (short)."""
	try:
		t = time.strptime(iso, '%Y-%m-%d')
	except (TypeError, ValueError):
		return iso or ''
	month = MONTHS_ES[t.tm_mon - 1] if ui_chain() else time.strftime('%b', t)
	return ('%d %s %d' % (t.tm_mday, month, t.tm_year)) if long else ('%d %s' % (t.tm_mday, month))


def kodi_date(iso):
	"""'2026-03-07' as Kodi writes a short date (Settings > Interface > Regional)."""
	try:
		import xbmc
		return time.strftime(xbmc.getRegion('dateshort'), time.strptime(iso, '%Y-%m-%d'))
	except (TypeError, ValueError):
		return ''


# ---- interface ------------------------------------------------------------

def t(text):
	"""Lumen's interface text in Kodi's language (Spanish from es.py, by the English string; English otherwise)."""
	if not text or not ui_chain():
		return text
	from lumen.es import ES
	return ES.get(text, text)
