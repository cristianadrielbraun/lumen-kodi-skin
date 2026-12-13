"""An episode's intro, recap and credits times, from two community databases (as POV's Skip Intro uses them):
  IntroDB      api.introdb.app/segments   by the show's IMDb id    intro, recap, outro (credits)
  TheIntroDB   api.theintrodb.org/v3/media by the show's TMDb id   intro, recap, credits
Times are for the episode, not the file: a different cut (another release, a recap added) can be off, so callers
check them against the file's length (usable()). Answers are cached for a few days, missing ones too.
"""
import json
import urllib.parse
import urllib.request

from lumen import paths

TTL = 3 * 86400
TIMEOUT = 6
HEADERS = {'User-Agent': 'Kodi', 'Accept': 'application/json'}


def _get(url, params):
	req = urllib.request.Request(url + '?' + urllib.parse.urlencode(params), headers=HEADERS)
	with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
		return json.loads(r.read().decode('utf-8'))


def _introdb(imdb_id, season, episode):
	data = _get('https://api.introdb.app/segments', {'imdb_id': imdb_id, 'season': season, 'episode': episode})
	out = {}
	for key, name in (('intro', 'intro'), ('recap', 'recap')):
		seg = data.get(key) or {}
		if seg.get('start_sec') is not None and seg.get('end_sec') is not None:
			out[name] = [float(seg['start_sec']), float(seg['end_sec'])]
	if (data.get('outro') or {}).get('start_sec') is not None:
		out['credits'] = float(data['outro']['start_sec'])
	return out


def _theintrodb(tmdb_id, season, episode):
	data = _get('https://api.theintrodb.org/v3/media', {'tmdb_id': tmdb_id, 'season': season, 'episode': episode})
	out = {}
	for key in ('intro', 'recap'):
		seg = next(iter(data.get(key) or []), {})
		if seg.get('start_ms') is not None and seg.get('end_ms') is not None:
			out[key] = [seg['start_ms'] / 1000.0, seg['end_ms'] / 1000.0]
	credits = next(iter(data.get('credits') or []), {})
	if credits.get('start_ms') is not None:
		out['credits'] = credits['start_ms'] / 1000.0
	return out


def _imdb(tmdb_id):
	"""The show's IMDb id from TMDb, when the playing item has none (Lumen's downloads only carry the TMDb id)."""
	from lumen import show
	ids = show.cached(paths.PROFILE, 'ext_%s' % tmdb_id, 30 * 86400,
	                  lambda: show._fetcher().tmdb('/tv/%s/external_ids' % tmdb_id))
	return ids.get('imdb_id') or ''


def lookup(tmdb_id, season, episode, imdb_id='', log=None):
	"""{'intro': [start, end], 'recap': [start, end], 'credits': start}, each only when known (seconds)."""
	from lumen import show

	def fetch():
		found, failed = {}, 0
		imdb = imdb_id
		if not imdb:
			try:
				imdb = _imdb(tmdb_id)
			except Exception as e:
				if log:
					log('no IMDb id for %s: %s' % (tmdb_id, e))
		for name, call in (('IntroDB', lambda: _introdb(imdb, season, episode) if imdb else {}),
		                   ('TheIntroDB', lambda: _theintrodb(tmdb_id, season, episode))):
			try:
				for k, v in call().items():
					found.setdefault(k, v)
			except Exception as e:
				failed += 1
				if log:
					log('%s: %s' % (name, e))
		if failed == 2:
			raise RuntimeError('neither database answered')  # not cached: try again next time
		return found
	try:
		return show.cached(paths.PROFILE, 'seg_%s_%s_%s' % (tmdb_id, season, episode), TTL, fetch)
	except Exception:
		return {}


def usable(found, total):
	"""Drop times that can't belong to this file: an intro or recap past its first half, credits outside its last
	quarter (or in its last few seconds)."""
	out = {}
	for key in ('recap', 'intro'):
		seg = found.get(key)
		if seg and 0 <= seg[0] < seg[1] <= total * 0.5 and seg[1] - seg[0] >= 5:
			out[key] = seg
	credits = found.get('credits')
	if credits and total * 0.75 <= credits <= total - 10:
		out['credits'] = credits
	return out
