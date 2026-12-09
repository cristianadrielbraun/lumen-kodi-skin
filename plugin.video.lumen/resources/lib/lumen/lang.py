"""Language: Lumen follows Kodi's interface language (Settings > Interface > Regional > Language).

Spanish Kodi (resource.language.es_*) turns two things Spanish:
  - TMDb metadata: titles, plots, taglines, genres, episode names. English stays the base record (it is always
    complete); the Spanish text is laid over it field by field, Latin American first, then Spain, so a title
    without a translation simply stays English.
  - Lumen's own interface text, through t('English text'): the Spanish is looked up in es.py by the English
    string itself, and falls back to the English when missing. Format after translating: t('%d titles') % n.
The skin's own strings live in skin.lumen/language/*/strings.po (Kodi picks them by the same setting).
"""
import json
import re
import time

_state = {'checked': 0, 'chain': ()}
RECHECK = 30  # seconds: the service is long-lived and the user may switch Kodi's language meanwhile


def _kodi_language():
	try:
		import xbmc
		res = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue',
		                                                  'params': {'setting': 'locale.language'}})))
		return (res.get('result') or {}).get('value') or ''
	except Exception:
		return ''


def chain():
	"""TMDb languages to lay over the English record, best first: () for English."""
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


def spanish():
	return bool(chain())


def code():
	"""The TMDb language to ask in, where one call has to do (search, season lists): the best one."""
	return chain()[0] if chain() else 'en-US'


def key(base):
	"""Cache key for language-dependent records: English records keep their old keys."""
	return base + ('|' + chain()[0] if chain() else '')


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
	month = MONTHS_ES[t.tm_mon - 1] if chain() else time.strftime('%b', t)
	return ('%d %s %d' % (t.tm_mday, month, t.tm_year)) if long else ('%d %s' % (t.tm_mday, month))


# ---- interface ------------------------------------------------------------

def t(text):
	"""Lumen's interface text in Kodi's language (Spanish from es.py, by the English string; English otherwise)."""
	if not text or not chain():
		return text
	from lumen.es import ES
	return ES.get(text, text)
