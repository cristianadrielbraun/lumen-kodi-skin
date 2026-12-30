"""Network side: MDBList lists + TMDb metadata. No Kodi imports, so it runs anywhere."""
import json
import os
import time
import urllib.parse

from lumen import chosen, lang, net, povhost
from lumen.store import save

MDBLIST = 'https://api.mdblist.com'
TMDB = 'https://api.themoviedb.org/3'


def is_tmdb_api_key(key):
	"""TMDb's short API key (32 hex characters, themoviedb.org > Settings > API), as opposed to a read access token
	(a long JWT, sent as a Bearer header): the former goes in the query string."""
	return bool(key) and len(key) == 32 and all(c in '0123456789abcdef' for c in key.lower())


def tmdb_check(key):
	"""Does TMDb accept this key (an API key or a read access token)? True, False, or None when TMDb can't be reached."""
	url, headers = TMDB + '/configuration', {'User-Agent': UA, 'Accept': 'application/json'}
	if is_tmdb_api_key(key):
		url += '?api_key=' + urllib.parse.quote(key)
	else:
		headers['Authorization'] = 'Bearer ' + key
	try:
		net.ask(url, headers, timeout=10)
		return True
	except net.error.HTTPError as e:
		return False if e.code in (401, 403) else None
	except (net.error.URLError, OSError, ValueError):
		return None
IMG = 'https://image.tmdb.org/t/p/'
POSTER, FANART, LOGO, STILL = 'w500', 'w1280', 'w500', 'w780'
LIST_LIMIT = 40  # titles per home row; longer lists get a 'See all' card
FULL_LIMIT = 200  # titles on the full-list page
META_TTL = 3 * 86400
UA = 'Lumen/0.1 (Kodi)'

# ---- MDBList quota ---------------------------------------------------------------
# The account's API quota (1000 calls/day on the free plan) is shared by all its apps, and what you watch has to
# reach MDBList (history.py's outbox). Every Lumen call goes through mdblist_call(), which reads the remaining quota
# from the response headers and refuses calls that would eat into what that needs:
#   reserve = how many calls must be left afterwards for this call to be worth making.
# After a 429 nothing is sent until MDBList's reset time.
RESERVE_LISTS = 450  # scheduled list refreshes: nice to have
RESERVE_CONTINUE = 200  # Continue Watching / renewing resume points
RESERVE_SCORES = 250  # the scores on the movie and show pages (scores.py): nice to have, never Continue Watching's
RESERVE_USER = 50  # something the user is waiting for (See all, browse lists, tracking after playback)
RATE_FILE = None  # set by the Kodi side (profile folder) so the service and the plugin share the state
renew = None  # set by the Kodi side (account.py): the token that follows one MDBList refuses, '' or the same when there is none


class RateLimited(Exception):
	pass


class NoAccount(Exception):
	"""Not signed in to MDBList: nothing to ask it with."""


def quota_text(remaining, reset):
	"""Why MDBList was not asked (the text of RateLimited, under the heading of what did not happen): none left, or
	only what Lumen keeps for what you watch."""
	at = time.strftime('%H:%M', time.localtime(reset))
	if not remaining:
		return lang.t('No MDBList calls left until %s.') % at
	return lang.t('Only %s MDBList calls left, kept for what you watch, until %s.') % (remaining, at)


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
		save(RATE_FILE, {'remaining': remaining, 'limit': limit, 'reset': reset, 'at': int(time.time())})
	except OSError:
		pass


def forget_rate():
	"""Another account, or none: what was known of the day's calls isn't about it."""
	try:
		os.remove(RATE_FILE)
	except (TypeError, OSError):
		pass


def _int(value):
	try:
		return int(value)
	except (TypeError, ValueError):
		return None


def mdblist_call(token, path, body=None, reserve=RESERVE_USER, method=None, heads=None):
	"""GET (or POST with body) an MDBList API path, within the quota. Raises RateLimited instead of calling
	when fewer than `reserve` calls would be left. heads: a dict that gets the answer's headers, in small letters."""
	if not token:
		raise NoAccount(lang.t('Sign in to MDBList in Lumen settings > Home to see this list.'))
	state = rate_state()
	if state['remaining'] is not None and state['remaining'] <= reserve:
		raise RateLimited(quota_text(state['remaining'], state['reset']))
	try:
		answer, h = net.ask(MDBLIST + path, {'Authorization': 'Bearer ' + token, 'User-Agent': UA, 'Accept': 'application/json',
		                                     'Content-Type': 'application/json'},
		                    data=json.dumps(body).encode() if body is not None else None, timeout=20, method=method)
		if heads is not None:
			heads.update((k.lower(), v) for k, v in h.items())
		_save_rate(_int(h.get('x-ratelimit-remaining')), _int(h.get('x-ratelimit-limit')),
		           _int(h.get('x-ratelimit-reset')) or _next_utc_midnight())
		return json.loads(answer or b'null')
	except net.error.HTTPError as e:
		if e.code == 401 and renew:
			fresh = renew(token)
			if fresh and fresh != token:
				return mdblist_call(fresh, path, body, reserve, method, heads)
		if e.code == 429:
			reset = _int(e.headers.get('x-ratelimit-reset')) or _next_utc_midnight()
			_save_rate(0, _int(e.headers.get('x-ratelimit-limit')), reset)
			raise RateLimited(quota_text(0, reset))
		raise


class Fetcher:
	def __init__(self, mdblist_token, tmdb_token, meta_cache, log=print, reserve=RESERVE_USER, mine=None):
		self.mdblist_token = mdblist_token
		self.reserve = reserve  # see mdblist_call
		self.tmdb_token = tmdb_token
		self.meta = meta_cache  # metadb.Meta, or a dict: 'movie:123' -> {'t': fetched_at, 'd': {...}}
		self.log = log
		self.more = {}  # list id (or a library row's key) -> True when there were more titles than the row holds
		self.row_title = None  # set by builders whose row title depends on the data ("Because you watched X")
		self.mine = mine  # history.py: what you watched, where you stopped, My List

	# ---- http ----------------------------------------------------------

	def _get(self, url, token):
		headers = {'User-Agent': UA, 'Accept': 'application/json'}
		if token:
			headers['Authorization'] = 'Bearer ' + token
		return json.loads(net.ask(url, headers)[0])

	def mdblist(self, path, reserve=None):
		return mdblist_call(self.mdblist_token, path, reserve=self.reserve if reserve is None else reserve)

	def tmdb(self, path, **params):
		token = self.tmdb_token
		if is_tmdb_api_key(token):  # your own key (Lumen settings > General > Metadata > TMDb key): sent as api_key
			params, token = dict(params, api_key=token), None
		url = TMDB + path + ('?' + urllib.parse.urlencode(params) if params else '')
		return self._get(url, token)

	# ---- metadata ------------------------------------------------------

	def _known(self, media, tmdb_id):
		"""(key, record or None, whether it is still good) of a title's details as they are kept."""
		key = lang.key('%s:%s' % (media, tmdb_id), titled=True)  # each language apart (switching back is instant)
		hit = self.meta.get(key)
		return key, hit, bool(hit) and time.time() - hit['t'] < META_TTL

	def details(self, media, tmdb_id):
		key, hit, good = self._known(media, tmdb_id)
		if good:
			return hit['d']
		try:
			logos = ORIGINAL_LOGOS if lang.originals() else 'es,en,null' if lang.spanish() else 'en,null'
			if lang.spanish():  # English record + translations laid over it (lang.py)
				d = lang.overlay(self.tmdb('/%s/%s' % (media, tmdb_id), language='en-US', append_to_response='images,translations',
				                           include_image_language=logos))
			else:
				d = self.tmdb('/%s/%s' % (media, tmdb_id), language='en-US', append_to_response='images', include_image_language=logos)
		except Exception as e:
			self.log('tmdb %s failed: %s' % (key, e))
			return hit['d'] if hit else None
		data = _meta(media, d)
		self.meta[key] = {'t': time.time(), 'd': data}
		return data

	def _load(self, keys):
		"""Read kept records at once, instead of one by one as they are asked for."""
		if hasattr(self.meta, 'load'):
			self.meta.load(keys)

	def details_many(self, pairs):
		self._load(lang.key('%s:%s' % p, titled=True) for p in pairs)
		found = {}
		for p in dict.fromkeys(pairs):
			_, hit, good = self._known(*p)
			if good:
				found[p] = hit['d']
		missing = [p for p in dict.fromkeys(pairs) if p not in found]
		if missing:
			with net.ThreadPoolExecutor(min(8, len(missing))) as pool:
				found.update(zip(missing, pool.map(lambda p: self.details(*p), missing)))
		return [found[p] for p in pairs]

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
		only = '&mediatype=%s' % ('movie' if media == 'movie' else 'show') if str(list_id).startswith('official/') else ''  # these have both in one
		rows = self.mdblist('/lists/%s/items?unified=true&limit=%d%s' % (list_id, limit + 1, only))  # one extra tells us there is more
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
		"""Movies: those stopped halfway. TV: episodes stopped halfway, and the next one of the shows you follow; one entry per show,
		newest activity first. With what goes on where it was left in Kodi (library.py), which is all there is without an MDBList account."""
		from lumen import library
		account = bool(self.mdblist_token) or self.mine.on()
		entries = []  # (when, tmdb_id, season, episode, episode title, progress %, seconds)
		if account:
			self.mine.need(self.reserve)
			entries = [e for e in self.mine.paused(media) if 1 < e[5] < 95]
		entries += [(when, tmdb_id, s, e, library.episode_name(tmdb_id, s, e) if media != 'movie' else '', percent, seconds)
		            for when, tmdb_id, s, e, percent, seconds in library.elsewhere(media)]
		if media != 'movie' and account:
			upnext, asked = self.mine.upnext(self.mdblist)
			shows = self.mine.shows()
			follow = {tmdb_id: (when, {'season': s, 'episode': e, 'title': title, 'runtime': minutes})
			          for when, tmdb_id, s, e, title, minutes in upnext if tmdb_id}
			for tmdb_id, (last, when) in shows.items():
				# MDBList's next episode is the first one not watched, so one that was skipped pins a show far behind: Lumen goes on
				# after the furthest one watched. A show watched since MDBList was asked isn't among its own yet.
				if tmdb_id in follow or self.mine.epoch(when) > asked - 600:
					follow[tmdb_id] = (when, self.episode_after(tmdb_id, *last))
			for tmdb_id, (when, ep) in follow.items():
				if ep and ep.get('season'):  # else caught up with what has aired
					entries.append((when, tmdb_id, ep['season'], ep['episode'], ep.get('title') or '', 0, (ep.get('runtime') or 0) * 60))
		entries.sort(key=lambda e: e[0], reverse=True)
		from lumen import cardmenu  # titles removed from the row (card menu), until played again
		hidden = cardmenu.hidden()
		picked, seen = [], set()
		for e in entries:
			if e[1] not in seen:  # one entry per title: its most recent activity
				seen.add(e[1])
				if not cardmenu.is_hidden(hidden, media, e[1], e[0]):
					picked.append(e)
		metas = self.details_many([(media, e[1]) for e in picked])
		stills = self.stills([e[1:4] for e in picked]) if media != 'movie' else {}
		items = []
		for (when, tmdb_id, season, episode, ep_title, progress, seconds), meta in zip(picked, metas):
			if not meta:
				continue
			item = dict(_item(meta), when=str(when or ''))
			if progress:
				total = seconds or meta.get('duration') or 0
				item['resume'] = [round(total * progress / 100), total]
			if media != 'movie':
				item['mediatype'] = 'episode'
				item['label'] = meta['title']
				item['label2'] = lang.t('S%d · E%d  %s') % (season, episode, ep_title)
				item['season'], item['episode'] = season, episode
				item['episode_title'] = ep_title
				if stills.get((tmdb_id, season, episode)):
					item['still'] = stills[tmdb_id, season, episode]  # its name at TMDb: cards.py makes the address
				item['path'] = _pov(mode='play_media', mediatype='episode', tmdb_id=tmdb_id, season=season, episode=episode)
				item['folder'] = False
			items.append(item)
		return items

	def stills(self, episodes):
		"""{(tmdb id, season, episode): its picture's name at TMDb}, of those that have one: from the seasons as the show's page has them, and then
		kept with the titles' details. One without is looked for again."""
		from lumen import paths, show
		def season(which):
			try:
				return show.season_data(paths.PROFILE, *which, old=show.OLD).get('episodes') or []
			except Exception as e:  # the show's picture will do
				self.log('season %s of %s failed: %s' % (which[1], which[0], e))
		key, now = lambda e: 'still:%s:%s:%s' % e, time.time()
		hits = {e: self.meta.get(key(e)) for e in episodes}
		ask = [e for e, hit in hits.items() if not hit or now - hit['t'] > (META_TTL if hit['d'] else show.SEASON_TTL)]
		found = {e: hit['d'] for e, hit in hits.items() if hit}
		seasons = list(dict.fromkeys(e[:2] for e in ask))
		if seasons:
			with net.ThreadPoolExecutor(min(8, len(seasons))) as pool:
				records = dict(zip(seasons, pool.map(season, seasons)))
			for e in ask:
				if records[e[:2]] is not None:
					found[e] = next((one.get('still_path') or '' for one in records[e[:2]] if one.get('episode_number') == e[2]), '')
					self.meta[key(e)] = {'t': now, 'd': found[e]}
		return found

	def history(self, media):
		"""[tmdb id] of the movies watched (media 'movie'), or of the shows ('tv'), the last one first."""
		self.mine.need(self.reserve)
		return self.mine.titles(media)

	def _cached(self, key, ttl, fetch):
		"""Small TMDb answers kept in the meta cache (saved with it), so a refresh only asks what changed."""
		hit = self.meta.get(key)
		if hit and time.time() - hit['t'] < ttl:
			return hit['d']
		try:
			data = fetch()
		except Exception as e:
			self.log('%s failed: %s' % (key, e))
			return hit['d'] if hit else None
		self.meta[key] = {'t': time.time(), 'd': data}
		return data

	def _items(self, media, ids, limit=LIST_LIMIT, min_votes=0):
		metas = self.details_many([(media, i) for i in ids[:limit * 2 if min_votes else limit]])
		return [_item(m) for m in metas if m and m['votes'] >= min_votes][:limit]

	# ---- personal rows (refreshed with Continue Watching) -----------------------

	def watchlist_widget(self, media):
		"""My List: the MDBList watchlist, most recently added first."""
		self.mine.need(self.reserve)
		return self._items(media, self.mine.mylist(self.mdblist, media), limit=200)

	def because_widget(self, media, n=1):
		"""Because you watched <the n-th most recent title>: TMDb's recommendations, minus what you watched."""
		history = self.history(media)
		self.row_title = None
		if len(history) < n:
			return []
		tmdb_id, seen = history[n - 1], set(history)
		recs = self._cached('rec:%s:%s' % (media, tmdb_id), 7 * 86400, lambda: [
			r['id'] for page in (1, 2) for r in self.tmdb('/%s/%s/recommendations' % (media, tmdb_id), language='en-US', page=page).get('results') or []])
		owner = self.details(media, tmdb_id)
		if not owner or recs is None:  # TMDb can't be asked now: the row stays as it was
			raise LookupError('nothing from TMDb about %s %s' % (media, tmdb_id))
		self.row_title = lang.t('Because you watched %s') % owner['title']  # translated here: publish() can't
		return self._items(media, [i for i in recs if i not in seen], limit=30, min_votes=50)

	def similar_widget(self, media, tmdb_id, limit=60):
		"""More like this (the card menu): TMDb's recommendations for the title, else its similar titles."""
		def ids(kind, pages):
			return [r['id'] for page in pages for r in
			        self.tmdb('/%s/%s/%s' % (media, tmdb_id, kind), language='en-US', page=page).get('results') or []]
		found = self._cached('similar:%s:%s' % (media, tmdb_id), 7 * 86400,
		                     lambda: ids('recommendations', (1, 2)) + ids('similar', (1,)))
		unique = list(dict.fromkeys(i for i in found or [] if str(i) != str(tmdb_id)))
		return self._items(media, unique, limit=limit, min_votes=20)

	def saga_widget(self):
		"""Continue the saga: for each collection you watched a movie of, the released part right after the
		furthest one you watched (nothing when you are caught up)."""
		history = self.history('movie')
		seen = set(history)
		today = time.strftime('%Y-%m-%d')
		picks = []
		self._load(lang.key('movie:%s' % i, titled=True) for i in history[:60])
		for tmdb_id in history[:60]:
			m = self.details('movie', tmdb_id)
			if m is not None and 'collection' not in m:  # cached before collections were recorded
				self.meta.pop(lang.key('movie:%s' % tmdb_id, titled=True), None)
				m = self.details('movie', tmdb_id)
			coll = (m or {}).get('collection')
			if not coll:
				continue
			parts = self._cached('coll:%s' % coll, 7 * 86400, lambda: sorted(
				[(p.get('release_date') or '', p['id']) for p in self.tmdb('/collection/%s' % coll, language='en-US').get('parts') or []]))
			order = [part for _, part in parts or []]
			furthest = max(order.index(p) for p in order if p in seen) if any(p in seen for p in order) else -1
			for date, part in (parts or [])[furthest + 1:]:
				if date and date <= today and part not in seen and part not in picks:
					picks.append(part)
				break
		return self._items('movie', picks)

	def airing_widget(self, mode):
		"""Shows you watch: 'new' = an episode aired in the last 3 weeks; 'soon' = the next one has a date (within a year).
		Each card gets a badge (New · S2 E4 / Fri 12 Dec · S2 E5)."""
		today = time.strftime('%Y-%m-%d')
		found = []
		shows = self.history('tv')[:50]
		self._load('air:%s' % i for i in shows)
		for tmdb_id in shows:
			air = self._cached('air:%s' % tmdb_id, 12 * 3600, lambda: _airing(self.tmdb('/tv/%s' % tmdb_id, language='en-US')))
			if not air:
				continue
			if mode == 'new' and air.get('last') and _days(air['last']['date'], today) <= 21:
				found.append((air['last']['date'], tmdb_id, lang.t('New · S%d E%d') % (air['last']['season'], air['last']['episode'])))
			elif mode == 'soon' and air.get('next') and 0 <= -_days(air['next']['date'], today) <= 365:
				found.append((air['next']['date'], tmdb_id, lang.t('%s · S%d E%d') % (_short_date(air['next']['date']), air['next']['season'], air['next']['episode'])))
		found.sort(reverse=mode == 'new')
		items = []
		for (_, tmdb_id, badge), m in zip(found, self.details_many([('tv', f[1]) for f in found])):
			if m:
				item = _item(m)
				item['badge'] = badge
				items.append(item)
		return items

	# ---- TMDb rows (refreshed with the lists) ------------------------------------

	def top10_widget(self, media):
		res = self.tmdb('/trending/%s/day' % ('movie' if media == 'movie' else 'tv'), language='en-US').get('results') or []
		items = self._items(media, [r['id'] for r in res], limit=10)
		for rank, item in enumerate(items, 1):
			item['rank'] = rank
		return items

	def discover_ids(self, media, params, pages=2):
		kind = 'movie' if media == 'movie' else 'tv'
		query = dict({'language': 'en-US', 'sort_by': 'popularity.desc', 'include_adult': 'false',
		              'vote_count.gte': 300 if media == 'movie' else 100}, **params)
		ids = []
		for page in range(1, pages + 1):
			ids += [r['id'] for r in self.tmdb('/discover/%s' % kind, page=page, **query).get('results') or []]
		return ids

	def discover_widget(self, media, params, limit=LIST_LIMIT):
		return self._items(media, self.discover_ids(media, params, pages=(limit + 19) // 20), limit=limit)

	def genres_widget(self, media):
		"""One tile per genre, pictured with that genre's most popular title; opens the genre's full list."""
		def top(genre_id):
			return self._cached('genre:%s:%s' % (media, genre_id), 86400,
			                    lambda: self.discover_ids(media, {'with_genres': genre_id}, pages=1)[:3]) or []
		with net.ThreadPoolExecutor(6) as pool:
			tops = list(pool.map(top, (genre_id for genre_id, _ in GENRES[media])))
		titles = [(media, i) for ids in tops for i in ids]
		details = dict(zip(titles, self.details_many(titles)))
		tiles = []
		for (genre_id, name), ids in zip(GENRES[media], tops):
			name = lang.genre(genre_id, name)
			m = next((x for x in (details[media, i] for i in ids) if x and x['poster']), None)
			tiles.append({'kind': 'tile', 'label': name, 'poster': m['poster'] if m else '', 'fanart': m['fanart'] if m else '',
			              'path': _lumen(action='discover', media=media, genre=genre_id, title=name)})
		return tiles

	def episode_after(self, tmdb_id, season, episode):
		"""The aired episode after S{season}E{episode} as an up-next dict, or None. TMDb, cached a day."""
		key = lang.key('next:%s:%s:%s' % (tmdb_id, season, episode))
		hit = self.meta.get(key)
		if hit and time.time() - hit['t'] < 86400:
			return hit['d']
		found = None
		for s, e in ((season, episode + 1), (season + 1, 1)):
			try:
				d = lang.overlay(self.tmdb('/tv/%s/season/%s/episode/%s' % (tmdb_id, s, e), language='en-US',
				                           **({'append_to_response': 'translations'} if lang.spanish() else {})))
			except net.error.HTTPError as err:
				if err.code == 404:
					continue
				raise
			if d.get('air_date') and d['air_date'] <= time.strftime('%Y-%m-%d'):
				found = {'season': s, 'episode': e, 'title': d.get('name') or '', 'runtime': d.get('runtime') or 0}
			break
		self.meta[key] = {'t': time.time(), 'd': found}
		return found

	def search(self, media, query):
		res = self.tmdb('/search/%s' % media, query=query, language=lang.code(), include_adult='false')['results']
		if lang.spanish():  # search results carry no fallbacks: full records (cached, and reused by the pages)
			return [_item(m) for m in self.details_many([(media, d['id']) for d in res[:40]]) if m]
		return [_item(_meta(media, d)) for d in res[:40]]


# ---- shaping -----------------------------------------------------------

GENRES = {
	'movie': ((28, 'Action'), (12, 'Adventure'), (16, 'Animation'), (35, 'Comedy'), (80, 'Crime'), (99, 'Documentary'),
	          (18, 'Drama'), (10751, 'Family'), (14, 'Fantasy'), (36, 'History'), (27, 'Horror'), (10402, 'Music'),
	          (9648, 'Mystery'), (10749, 'Romance'), (878, 'Science Fiction'), (53, 'Thriller'), (10752, 'War'), (37, 'Western')),
	'tv': ((10759, 'Action & Adventure'), (16, 'Animation'), (35, 'Comedy'), (80, 'Crime'), (99, 'Documentary'), (18, 'Drama'),
	       (10751, 'Family'), (10762, 'Kids'), (9648, 'Mystery'), (10764, 'Reality'), (10765, 'Sci-Fi & Fantasy'),
	       (10768, 'War & Politics'), (37, 'Western')),
}


def _airing(d):
	def ep(e):
		if not e or not e.get('air_date'):
			return None
		return {'date': e['air_date'], 'season': e.get('season_number') or 0, 'episode': e.get('episode_number') or 0}
	return {'last': ep(d.get('last_episode_to_air')), 'next': ep(d.get('next_episode_to_air'))}


def _days(date, today):
	"""Days from date to today (positive: date is in the past)."""
	try:
		return (time.mktime(time.strptime(today, '%Y-%m-%d')) - time.mktime(time.strptime(date, '%Y-%m-%d'))) // 86400
	except ValueError:
		return 9999


WEEKDAYS_ES = ('lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom')


def _short_date(date):
	"""'2026-12-12' -> 'Sat 12 Dec' / 'sáb 12 dic'."""
	try:
		t = time.strptime(date, '%Y-%m-%d')
	except ValueError:
		return date
	if lang.ui_spanish():
		return '%s %d %s' % (WEEKDAYS_ES[t.tm_wday], t.tm_mday, lang.MONTHS_ES[t.tm_mon - 1])
	return '%s %d %s' % (time.strftime('%a', t), t.tm_mday, time.strftime('%b', t))


def _lumen(**params):
	return 'plugin://plugin.video.lumen/?' + urllib.parse.urlencode(params)


def _img(size, path):
	return IMG + size + path if path else ''


# Titles in the original language: the logos fetched with a record (TMDb sends only the languages asked for), so the
# original title's own logo is there. Languages whose titles Lumen's font draws (lang.drawn)
ORIGINAL_LOGOS = ('en,null,es,fr,de,it,pt,nl,sv,da,no,nb,fi,is,pl,cs,sk,sl,hr,sr,bs,hu,ro,bg,ru,uk,el,tr,ca,eu,gl,et,lv,lt,'
                  'vi,id,ms,tl,sq,mk,af')


def _pick_logo(images, original=None):
	"""The title logo: in the metadata language, else English, else any. original: the original title is shown
	(language code): its own logo, or one without language; none else (the text title, not a translated logo)."""
	logos = (images or {}).get('logos') or []
	if original:
		own = [l for l in logos if l.get('iso_639_1') == original] or [l for l in logos if not l.get('iso_639_1')]
		return _img(LOGO, own[0]['file_path']) if own else ''
	en = []
	if lang.spanish():  # a Spanish title wants a Spanish logo when there is one
		en = [l for l in logos if l.get('iso_639_1') == 'es']
	en = en or [l for l in logos if l.get('iso_639_1') == 'en'] or logos
	return _img(LOGO, en[0]['file_path']) if en else ''


def _aired(d):
	"""How many episodes each season of a show has, and how many of them have aired: {'seasons': {number: [all, aired]}, 'next': [season,
	episode, date] of the next one}; None when TMDb's record doesn't say (search results)."""
	if 'seasons' not in d:
		return None
	last, coming = d.get('last_episode_to_air') or {}, d.get('next_episode_to_air') or {}
	on, until = last.get('season_number') or 0, last.get('episode_number') or 0
	seasons = {}
	for season in d['seasons'] or []:
		number, every = season.get('season_number') or 0, season.get('episode_count') or 0
		if number:  # not the specials
			seasons[number] = [every, every if number < on else min(until, every) if number == on else 0]
	return {'seasons': seasons, 'next': [coming.get('season_number') or 0, coming.get('episode_number') or 0, coming['air_date']] if coming.get('air_date') else None}


def _meta(media, d):
	movie = media == 'movie'
	date = d.get('release_date' if movie else 'first_air_date') or ''
	original = lang.original_title(d, movie)
	if movie:
		runtime = d.get('runtime')
	else:
		runtime = (d.get('episode_run_time') or [None])[0] or (d.get('last_episode_to_air') or {}).get('runtime')
	return {
		'media': media,
		'tmdb_id': d['id'],
		'title': original or d.get('title' if movie else 'name') or '',
		'translated': lang.translated(d, movie, original),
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
		'clearlogo': _pick_logo(d.get('images'), (d.get('original_language') or 'xx') if original else None),
		'collection': (d.get('belongs_to_collection') or {}).get('id') if movie else None,
		**({} if movie else {'aired': _aired(d)}),
	}


def _pov(**params):
	return povhost.url(**params)


def _item(m):
	movie = m['media'] == 'movie'
	logo = m['clearlogo']
	if logo.endswith('.svg'):
		logo = logo[:-4] + '.png'  # Kodi can't draw SVG; TMDb rasterises on request
	art = {'poster': m['poster'], 'fanart': m['fanart'], 'landscape': m['fanart'], 'thumb': m['fanart'] or m['poster'], 'clearlogo': logo}
	return {
		'label': m['title'],
		'label2': str(m['year'] or ''),
		'mediatype': 'movie' if movie else 'tvshow',
		'meta': m,
		'art': chosen.over({'meta': m}, art),
		'path': _pov(mode='play_media', mediatype='movie', tmdb_id=m['tmdb_id']) if movie else povhost.pov_url(mode='build_season_list', tmdb_id=m['tmdb_id']),
		'folder': not movie,
	}
