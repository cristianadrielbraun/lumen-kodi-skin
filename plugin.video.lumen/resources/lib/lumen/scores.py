"""Scores from several sites on the movie and show pages: IMDb, Rotten Tomatoes (critics), Metacritic, from MDBList
(GET /tmdb/movie|show/<id>, one call per title, with POV's MDBList sign-in).

Published as Window(Home).Property(lumen.movie.scores) / (lumen.show.scores): "IMDb 8.8   Rotten Tomatoes 81%   Metacritic 67",
the site names dimmed. The page shows TMDb's score instead while it is empty (no MDBList sign-in, MDBList doesn't know
the title, or its daily calls are kept for the rows).

Cached a week per title (show.cached, in the profile's tmdb folder); older ones show until the new ones are in. The page doesn't
wait for them: they are asked for while the rest loads, and shown when they come, if that title's page is still the one open. A
plugin call has to wait, at most WAIT seconds: its Python ends with it.
"""
import threading

import xbmcgui

from lumen import config, net, sources

TTL = 7 * 86400
WAIT = 4
# site key in MDBList's ratings, the name shown, how its value is written
SITES = (('imdb', 'IMDb', '%.1f'), ('tomatoes', 'Rotten Tomatoes', '%d%%'), ('metacritic', 'Metacritic', '%d'))
NAME_COLOUR = '99FFFFFF'


def _fetch(media, tmdb_id):
	"""{site: value} from MDBList; {} for a title it doesn't know (kept, so it isn't asked again for a week)."""
	from lumen import refresh
	f = refresh.fetcher({}, reserve=sources.RESERVE_SCORES)
	try:
		data = f.mdblist('/tmdb/%s/%s' % ('movie' if media == 'movie' else 'show', tmdb_id))
	except net.error.HTTPError as e:
		if e.code == 404:
			return {}
		raise
	out = {}
	for r in data.get('ratings') or []:
		if r.get('source') in dict((s, 1) for s, _, _ in SITES) and r.get('value') not in (None, 0):
			out[r['source']] = r['value']
	return out


def line(scores):
	"""'[COLOR ..]IMDb[/COLOR] 8.8   [COLOR ..]Rotten Tomatoes[/COLOR] 81%   ...', in SITES order; '' when none."""
	parts = []
	for site, name, fmt in SITES:
		value = (scores or {}).get(site)
		if value is None:
			continue
		try:
			text = fmt % (float(value) if '.1f' in fmt else round(float(value)))
		except (TypeError, ValueError):
			continue
		parts.append('[COLOR %s]%s[/COLOR] %s' % (NAME_COLOUR, name, text))
	return '   '.join(parts)


def get(profile, media, tmdb_id, then=None):
	"""The title's scores (cached), {} when they can't be had now. then(old, new): called when old ones have been fetched again."""
	from lumen.show import OLD, cached
	try:
		return cached(profile, 'scores_%s_%s' % ('movie' if media == 'movie' else 'tv', tmdb_id), TTL,
		              lambda: _fetch(media, tmdb_id), OLD, then) or {}
	except Exception:  # no sign-in, MDBList's calls kept for the rows, no network: TMDb's score stays
		return {}


def start(profile, media, tmdb_id):
	"""Get lumen.movie.scores / lumen.show.scores for the page that is opening (movie.cast, show.seasons), in a thread of its
	own: wait() with what this returns before the call ends."""
	prefix = 'lumen.movie' if media == 'movie' else 'lumen.show'

	def show(_, found):
		text = line(found)
		home = xbmcgui.Window(10000)
		if home.getProperty(prefix + '.id') == str(tmdb_id) and home.getProperty(prefix + '.scores') != text:  # still this title's page
			home.setProperty(prefix + '.scores', text)

	thread = threading.Thread(target=lambda: show(None, get(profile, media, tmdb_id, show)), daemon=True)
	thread.start()
	return thread


def wait(thread):
	if not config.service:
		thread.join(WAIT)
