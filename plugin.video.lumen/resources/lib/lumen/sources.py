"""Network side: MDBList lists + TMDb metadata. No Kodi imports, so it runs anywhere."""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

MDBLIST = 'https://api.mdblist.com'
TMDB = 'https://api.themoviedb.org/3'
IMG = 'https://image.tmdb.org/t/p/'
POSTER, FANART, LOGO, STILL = 'w500', 'w1280', 'w500', 'w780'
LIST_LIMIT = 40  # titles per home row; longer lists get a 'See all' card
FULL_LIMIT = 200  # titles on the full-list page
META_TTL = 3 * 86400
UA = 'Lumen/0.1 (Kodi)'

# ---- MDBList quota ---------------------------------------------------------------
# The account's API quota (1000 calls/day on the free plan) is shared with POV, which needs it to save
# watched / resume points. Every Lumen call goes through mdblist_call(), which reads the remaining quota
# from the response headers and refuses calls that would eat into what POV needs:
#   reserve = how many calls must be left afterwards for this call to be worth making.
# After a 429 nothing is sent until MDBList's reset time.
RESERVE_LISTS = 450  # scheduled list refreshes: nice to have
RESERVE_CONTINUE = 200  # Continue Watching / renewing resume points
RESERVE_USER = 50  # something the user is waiting for (See all, browse lists, tracking after playback)
RATE_FILE = None  # set by the Kodi side (profile folder) so the service and the plugin share the state


class RateLimited(Exception):
	pass


def _next_utc_midnight():
	return (int(time.time()) // 86400 + 1) * 86400


def rate_state():
	try:
		with open(RATE_FILE) as f:
			state = json.load(f)
	except (TypeError, OSError, ValueError):
		return {'remaining': None, 'limit': None, 'reset': 0}
	if time.time() >= state.get('reset', 0):
		return {'remaining': None, 'limit': state.get('limit'), 'reset': 0}  # a new quota period
	return state


def _save_rate(remaining, limit, reset):
	if not RATE_FILE:
		return
	try:
		tmp = RATE_FILE + '.tmp'
		with open(tmp, 'w') as f:
			json.dump({'remaining': remaining, 'limit': limit, 'reset': reset, 'at': int(time.time())}, f)
		os.replace(tmp, RATE_FILE)
	except OSError:
		pass


def _int(value):
	try:
		return int(value)
	except (TypeError, ValueError):
		return None


def mdblist_call(token, path, body=None, reserve=RESERVE_USER):
	"""GET (or POST with body) an MDBList API path, within the quota. Raises RateLimited instead of calling
	when fewer than `reserve` calls would be left."""
	state = rate_state()
	if state['remaining'] is not None and state['remaining'] <= reserve:
		raise RateLimited('MDBList quota: %s left, keeping %d for POV (resets %s)' % (
			state['remaining'], reserve, time.strftime('%H:%M', time.localtime(state['reset']))))
	data = json.dumps(body).encode() if body is not None else None
	req = urllib.request.Request(MDBLIST + path, data=data, method='POST' if body is not None else 'GET', headers={
		'Authorization': 'Bearer ' + token, 'User-Agent': UA, 'Accept': 'application/json', 'Content-Type': 'application/json'})
	try:
		with urllib.request.urlopen(req, timeout=20) as r:
			h = r.headers
			_save_rate(_int(h.get('x-ratelimit-remaining')), _int(h.get('x-ratelimit-limit')),
			           _int(h.get('x-ratelimit-reset')) or _next_utc_midnight())
			return json.load(r)
	except urllib.error.HTTPError as e:
		if e.code == 429:
			reset = _int(e.headers.get('x-ratelimit-reset')) or _next_utc_midnight()
			_save_rate(0, _int(e.headers.get('x-ratelimit-limit')), reset)
			raise RateLimited('MDBList quota used up until %s' % time.strftime('%H:%M', time.localtime(reset)))
		raise


class Fetcher:
	def __init__(self, mdblist_token, tmdb_token, meta_cache, log=print, reserve=RESERVE_USER):
		self.mdblist_token = mdblist_token
		self.reserve = reserve  # see mdblist_call
		self.tmdb_token = tmdb_token
		self.meta = meta_cache  # dict: 'movie:123' -> {'t': fetched_at, 'd': {...}}
		self.log = log
		self.more = {}  # list id -> True when MDBList had more titles than we fetched

	# ---- http ----------------------------------------------------------

	def _get(self, url, token):
		req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token, 'User-Agent': UA, 'Accept': 'application/json'})
		with urllib.request.urlopen(req, timeout=15) as r:
			return json.load(r)

	def mdblist(self, path, reserve=None):
		return mdblist_call(self.mdblist_token, path, reserve=self.reserve if reserve is None else reserve)

	def tmdb(self, path, **params):
		url = TMDB + path + ('?' + urllib.parse.urlencode(params) if params else '')
		return self._get(url, self.tmdb_token)

	# ---- metadata ------------------------------------------------------

	def details(self, media, tmdb_id):
		key = '%s:%s' % (media, tmdb_id)
		hit = self.meta.get(key)
		if hit and time.time() - hit['t'] < META_TTL:
			return hit['d']
		try:
			d = self.tmdb('/%s/%s' % (media, tmdb_id), language='en-US', append_to_response='images', include_image_language='en,null')
		except Exception as e:
			self.log('tmdb %s failed: %s' % (key, e))
			return hit['d'] if hit else None
		data = _meta(media, d)
		self.meta[key] = {'t': time.time(), 'd': data}
		return data

	def details_many(self, pairs):
		with ThreadPoolExecutor(8) as pool:
			return list(pool.map(lambda p: self.details(*p), pairs))

	def find_tmdb(self, media, ids):
		for src, key in (('imdb', 'imdb_id'), ('tvdb', 'tvdb_id')):
			if not ids.get(src):
				continue
			try:
				res = self.tmdb('/find/%s' % ids[src], external_source=key)['%s_results' % media]
				if res:
					return res[0]['id']
			except Exception:
				pass

	# ---- widgets -------------------------------------------------------

	def mdblist_widget(self, list_id, media, limit=LIST_LIMIT):
		rows = self.mdblist('/lists/%s/items?unified=true&limit=%d' % (list_id, limit + 1))  # one extra tells us there is more
		self.more[list_id] = len(rows) > limit
		rows = rows[:limit]
		pairs = []
		wanted = 'movie' if media == 'movie' else 'show'
		for row in rows:
			if row.get('mediatype') not in (None, wanted):
				continue  # mixed lists: keep only what belongs on this page
			ids = row.get('ids') or {}
			tmdb_id = ids.get('tmdb') or self.find_tmdb(media, ids)
			if tmdb_id:
				pairs.append((media, tmdb_id))
		return [_item(m) for m in self.details_many(pairs) if m]

	def continue_widget(self, media):
		"""Movies: paused movies. TV: paused episodes mixed with MDBList up-next, one entry per show,
		newest activity first."""
		wanted = 'movie' if media == 'movie' else 'episode'
		entries = []  # (activity timestamp, tmdb_id, season, episode, episode title, progress %, runtime min)
		for row in self.mdblist('/sync/playback'):
			if row.get('type') != wanted or not 1 < float(row.get('progress') or 0) < 95:
				continue
			owner = row['movie'] if wanted == 'movie' else row['show']
			tmdb_id = (owner.get('ids') or {}).get('tmdb')
			if not tmdb_id:
				continue
			ep = row.get('episode') or {}
			entries.append((row.get('paused_at') or '', tmdb_id, ep.get('season'), ep.get('number'), ep.get('title') or '', float(row['progress']), row.get('runtime') or 0))
		if wanted == 'episode':
			upnext = self.mdblist('/upnext?limit=100').get('items') or []
			furthest = self.furthest_watched() if upnext else {}
			for row in upnext:
				ep, tmdb_id = row.get('next_episode') or {}, (row['show'].get('ids') or {}).get('tmdb')
				if tmdb_id and str(tmdb_id) in furthest:
					# MDBList's up-next is the first unwatched episode, so one skipped (or untracked) episode
					# pins a show far behind; continue after the furthest episode watched instead.
					ep = self.episode_after(tmdb_id, *furthest[str(tmdb_id)])
					if not ep:
						continue  # caught up with what has aired
				if tmdb_id and ep.get('season'):
					entries.append((row.get('last_watched_at') or '', tmdb_id, ep['season'], ep['episode'], ep.get('title') or '', 0, ep.get('runtime') or 0))
		entries.sort(key=lambda e: e[0], reverse=True)
		picked, seen = [], set()
		for e in entries:
			if e[1] not in seen:  # one entry per title: its most recent activity
				seen.add(e[1])
				picked.append(e)
		metas = self.details_many([(media, e[1]) for e in picked])
		items = []
		for (_, tmdb_id, season, episode, ep_title, progress, runtime), meta in zip(picked, metas):
			if not meta:
				continue
			item = _item(meta)
			if progress:
				total = int(runtime) * 60 or meta.get('duration') or 0
				item['resume'] = [round(total * progress / 100), total]
			if wanted == 'episode':
				item['mediatype'] = 'episode'
				item['label'] = meta['title']
				item['label2'] = 'S%d · E%d  %s' % (season, episode, ep_title)
				item['season'], item['episode'] = season, episode
				item['episode_title'] = ep_title
				item['path'] = _pov(mode='play_media', mediatype='episode', tmdb_id=tmdb_id, season=season, episode=episode)
				item['folder'] = False
			items.append(item)
		return items

	def furthest_watched(self):
		"""{show tmdb id: furthest (season, episode) watched}, specials ignored. One call per 1000 plays."""
		furthest, offset = {}, 0
		for _ in range(20):
			result = self.mdblist('/sync/watched?limit=1000&offset=%d' % offset)
			for e in result.get('episodes') or []:
				ep = e.get('episode') or {}
				tmdb = ((ep.get('show') or {}).get('ids') or {}).get('tmdb')
				if tmdb and ep.get('season'):
					key = str(tmdb)
					furthest[key] = max(furthest.get(key, (0, 0)), (int(ep['season']), int(ep.get('number') or 0)))
			page = result.get('pagination') or {}
			if not page.get('has_more'):
				break
			offset += page.get('limit') or 1000
		return furthest

	def episode_after(self, tmdb_id, season, episode):
		"""The aired episode after S{season}E{episode} as an up-next dict, or None. TMDb, cached a day."""
		key = 'next:%s:%s:%s' % (tmdb_id, season, episode)
		hit = self.meta.get(key)
		if hit and time.time() - hit['t'] < 86400:
			return hit['d']
		found = None
		for s, e in ((season, episode + 1), (season + 1, 1)):
			try:
				d = self.tmdb('/tv/%s/season/%s/episode/%s' % (tmdb_id, s, e), language='en-US')
			except urllib.error.HTTPError as err:
				if err.code == 404:
					continue
				raise
			if d.get('air_date') and d['air_date'] <= time.strftime('%Y-%m-%d'):
				found = {'season': s, 'episode': e, 'title': d.get('name') or '', 'runtime': d.get('runtime') or 0}
			break
		self.meta[key] = {'t': time.time(), 'd': found}
		return found

	def search(self, media, query):
		res = self.tmdb('/search/%s' % media, query=query, language='en-US', include_adult='false')['results']
		return [_item(_meta(media, d)) for d in res[:40]]


# ---- shaping -----------------------------------------------------------

def _img(size, path):
	return IMG + size + path if path else ''


def _pick_logo(images):
	logos = (images or {}).get('logos') or []
	en = [l for l in logos if l.get('iso_639_1') == 'en'] or logos
	return _img(LOGO, en[0]['file_path']) if en else ''


def _meta(media, d):
	movie = media == 'movie'
	date = d.get('release_date' if movie else 'first_air_date') or ''
	if movie:
		runtime = d.get('runtime')
	else:
		runtime = (d.get('episode_run_time') or [None])[0] or (d.get('last_episode_to_air') or {}).get('runtime')
	return {
		'media': media,
		'tmdb_id': d['id'],
		'title': d.get('title' if movie else 'name') or '',
		'year': int(date[:4]) if date[:4].isdigit() else 0,
		'premiered': date,
		'plot': d.get('overview') or '',
		'rating': round(float(d.get('vote_average') or 0), 1),
		'votes': int(d.get('vote_count') or 0),
		'genres': [g['name'] for g in d.get('genres') or []],
		'duration': int(runtime or 0) * 60,
		'status': d.get('status') or '',
		'seasons': d.get('number_of_seasons') or 0,
		'poster': _img(POSTER, d.get('poster_path')),
		'fanart': _img(FANART, d.get('backdrop_path')),
		'clearlogo': _pick_logo(d.get('images')),
	}


def _pov(**params):
	return 'plugin://plugin.video.pov/?' + urllib.parse.urlencode(params)


def _item(m):
	movie = m['media'] == 'movie'
	logo = m['clearlogo']
	if logo.endswith('.svg'):
		logo = logo[:-4] + '.png'  # Kodi can't draw SVG; TMDb rasterises on request
	return {
		'label': m['title'],
		'label2': str(m['year'] or ''),
		'mediatype': 'movie' if movie else 'tvshow',
		'meta': m,
		'art': {'poster': m['poster'], 'fanart': m['fanart'], 'landscape': m['fanart'], 'thumb': m['fanart'] or m['poster'], 'clearlogo': logo},
		'path': _pov(mode='play_media', mediatype='movie', tmdb_id=m['tmdb_id']) if movie else _pov(mode='build_season_list', tmdb_id=m['tmdb_id']),
		'folder': not movie,
	}
