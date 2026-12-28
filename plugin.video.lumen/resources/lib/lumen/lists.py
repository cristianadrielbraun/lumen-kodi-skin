"""MDBList's lists, to choose from (picker.py): its own, the popular ones, those put together by hand, a search, someone's, and yours. No window here.

What it says of a list isn't the same everywhere (api.mdblist.com/schema/): only its own and the ones you like come with the day they were last changed.
For the others that is a call each, so it is asked for the lists that are on the screen, and kept (dates())."""
import calendar
import json
import os
import time
from urllib.parse import quote

from lumen import refresh, show, sources
from lumen.store import save

PAGE = 40  # lists asked for at a time
KEPT = {'official': 3600, 'popular': 3 * 3600, 'curated': 6 * 3600}  # seconds; what is yours, and searches, are asked every time
DATES, DATES_KEPT, DATES_MOST = 'list_dates.json', 12 * 3600, 600


def ask(path, reserve=sources.RESERVE_USER, method=None, heads=None):
	return sources.mdblist_call(refresh.tokens()[0], path, reserve=reserve, method=method, heads=heads)


def some(kind, what, page, start):
	"""(lists, where the next ones start or None). kind: official, popular, curated, search, mine, liked or person; what: the search's text, or the name."""
	def fetch():
		return _some(kind, what, page, start)
	if kind in KEPT:
		return show.cached(refresh.PROFILE, 'lists_%s_%s_%d' % (kind, page, start), KEPT[kind], fetch)
	return fetch()


def _some(kind, what, page, start):
	heads, wanted = {}, 'movie' if page == 'movie' else 'show'
	paged = '&limit=%d&offset=%d' % (PAGE, start)
	path = {'official': '/lists/official?mediatype=%s&append_to_response=poster' % wanted,
	        'popular': '/lists/top?append_to_response=poster' + paged,
	        'curated': '/lists/curated?append_to_response=poster' + paged,
	        'search': '/lists/search?query=%s&append_to_response=poster%s' % (quote(what or '', safe=''), paged),
	        'mine': '/lists/user?append_to_response=poster',
	        'liked': '/lists/liked?append_to_response=poster' + paged,
	        'person': '/lists/user/%s?append_to_response=poster' % quote(what or '', safe='')}[kind]
	answer = ask(path, heads=heads)
	pages = answer.get('pagination') or {} if isinstance(answer, dict) else {}
	found = (answer.get('lists') or []) if isinstance(answer, dict) else answer or []
	more = pages.get('has_more')
	if more is None and heads.get('x-has-more') is not None:
		more = heads['x-has-more'].lower() in ('true', '1')
	if more is None:
		total = sources._int(heads.get('x-total-items'))
		more = start + len(found) < total if total is not None else len(found) >= PAGE
	if kind in ('official', 'mine', 'person') or not found:
		more = False
	lists = [one(raw, kind, page, what) for raw in found]
	return [l for l in lists if l], start + len(found) if more else None


def one(raw, kind, page, owner=''):
	"""What the window needs of a list; None when it has nothing for this page."""
	media, wanted = raw.get('mediatype') or raw.get('media'), 'movie' if page == 'movie' else 'show'
	count = raw.get('movies' if page == 'movie' else 'shows')
	if kind != 'official' and media in ('movie', 'show') and media != wanted and not count or count == 0 and media != wanted:
		return None
	official = kind == 'official'
	hand = {'static': True, 'dynamic': False, 'ai': False, 'feed': False}.get(raw.get('type'), not raw['dynamic'] if raw.get('dynamic') is not None else kind == 'curated' or None)
	return {'id': 'official/' + raw['slug'] if official else raw['id'],
	        'name': ' '.join((raw.get('name') or '').split()),
	        'by': raw.get('user_name') or (owner if kind == 'person' else ''),
	        'face': raw.get('user_avatar_url') or '',
	        'text': ' '.join((raw.get('description') or '').split()),
	        'count': count if count is not None else raw.get('items'),
	        'likes': None if official else raw.get('likes'),
	        'kind': 'official' if official else {True: 'hand', False: 'itself', None: ''}[hand],
	        'updated': epoch(raw.get('last_updated_at') or raw.get('updated')),
	        'posters': [p for p in map(picture, raw.get('poster') or ()) if p][:5],
	        'liked': bool(raw.get('liked')) or kind == 'liked',
	        'mine': kind == 'mine'}


def picture(poster, size='w185'):
	"""The address of a poster as MDBList has it: an address, TMDb's name of a file, or either in an object."""
	if isinstance(poster, dict):
		texts = [v for v in poster.values() if isinstance(v, str)]
		poster = next((poster[k] for k in ('poster', 'url', 'path', 'poster_path', 'image') if isinstance(poster.get(k), str)),
		              next((v for v in texts if v.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))), ''))
	if not isinstance(poster, str) or not poster:
		return ''
	if poster.startswith('/'):
		return sources.IMG + size + poster
	if 'image.tmdb.org/t/p/' in poster:
		return sources.IMG + size + '/' + poster.rsplit('/', 1)[1]
	return poster if poster.startswith('http') else ''


def epoch(when):
	try:
		return calendar.timegm(time.strptime(when[:19].replace(' ', 'T'), '%Y-%m-%dT%H:%M:%S'))
	except (TypeError, ValueError):
		return 0


class Dates:
	"""When lists were last changed: a call for each, kept for half a day. Only while there are calls to spare."""

	def __init__(self):
		self.path = os.path.join(refresh.PROFILE, DATES)
		try:
			with open(self.path, encoding='utf-8') as f:
				self.known = json.load(f)
		except (OSError, ValueError):
			self.known = {}
		self.new = False

	def get(self, id):
		"""Seconds since 1970, 0 when MDBList doesn't say, or None when it has to be asked."""
		when, asked = self.known.get(str(id), (None, 0))
		return when if time.time() - asked < DATES_KEPT else None

	def ask(self, id):
		self.known[str(id)] = [epoch((ask('/lists/%s/changes' % id, sources.RESERVE_LISTS) or {}).get('updated')), int(time.time())]
		self.new = True
		return self.known[str(id)][0]

	def save(self):
		if self.new:
			keep = sorted(self.known.items(), key=lambda kv: kv[1][1])[-DATES_MOST:]
			save(self.path, dict(keep))


def first_titles(f, id, page, reserve):
	"""The first five titles of a list: [{title, poster, fanart}]. f: refresh.fetcher(). Which ones they are is kept for a day."""
	def fetch():
		rows = ask('/lists/%s/items?unified=true&limit=12&mediatype=%s' % (id, 'movie' if page == 'movie' else 'show'), reserve)
		if isinstance(rows, dict):  # in two, after all
			rows = rows.get('movies' if page == 'movie' else 'shows') or []
		return [n for n in ((r.get('ids') or {}).get('tmdb') or f.find_tmdb(page, r.get('ids') or {}) for r in rows
		                    if r.get('mediatype') in (None, 'movie' if page == 'movie' else 'show')) if n]
	ids = show.cached(refresh.PROFILE, 'listfirst_%s_%s' % (str(id).replace('/', '-'), page), 86400, fetch)
	return [{'title': m['title'], 'poster': m['poster'], 'fanart': m['fanart']} for m in f.details_many([(page, n) for n in ids[:6]]) if m][:5]


def like(id, on):
	ask('/lists/%s/like' % id, method='PUT' if on else 'DELETE')
