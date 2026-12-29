"""Pages that open complete: what one waits for on TMDb is fetched before it is opened, into the same files it reads (show.cached).

A card the focus has rested on for a second (skin timer lumen_warm, Timers.xml): the record of its movie, episode or person, or
its show's and the season that would show. With its backdrop and logo, which the pages other than Home and the full list don't
show before. A card of Continue Watching: its sources too (ahead.rested), as Play from there opens no page.
A show's page: the seasons next to the one it shows.

Not what counts against a daily allowance (MDBList's scores), nor what takes many calls (the rows under a movie's cast, a
person's titles).
"""
import threading
import time

import xbmc
import xbmcgui

from lumen import config, pictures
from lumen.pages import PROFILE

AGAIN = 600  # seconds in which a card isn't looked at again
SETTLE = 1  # seconds a show's page is left alone before its other seasons are fetched
_seen = {}  # {what a card is: when it was looked at}


def card(params):
	"""action=warm: person, or media (movie, tvshow, episode), tmdb_id, season and episode; page=1150: an episode on its show's
	page, which opens the episode's own; fanart, logo; continue: a card of Continue Watching."""
	if not params.get('person') and not (params.get('tmdb_id') and params.get('media') in ('movie', 'tvshow', 'episode')):
		return  # the focus had left the card when the skin sent this
	if params.get('continue'):
		from lumen import ahead
		threading.Thread(target=ahead.rested, name='lumen-rested', daemon=True).start()
	what, now = tuple(params.get(k) for k in ('page', 'person', 'media', 'tmdb_id', 'season', 'episode')), time.monotonic()
	for old in [k for k, at in list(_seen.items()) if now - at > AGAIN]:
		_seen.pop(old, None)
	if what in _seen:
		return
	_seen[what] = now
	try:
		shown = _records(params)
	except Exception as e:  # its page says so if it is opened; the next time the focus rests on it, it is tried again
		xbmc.log('[lumen] not fetched ahead: %s' % e)
		_seen.pop(what, None)
		return
	for url in shown:
		pictures.keep(url)


def _records(params):
	"""Fetch what isn't kept yet; the addresses of the pictures the page shows."""
	from lumen import movie, person, show, trailers
	from lumen.sources import IMG
	tmdb_id, media, season = params.get('tmdb_id'), params.get('media'), params.get('season')
	if params.get('person'):
		photo = person.details(PROFILE, params['person']).get('profile_path')
		return [IMG + person.PHOTO + photo] if photo else []
	if media == 'episode' and params.get('page') == '1150':
		from lumen import spoilers
		data = movie.episode_record(PROFILE, tmdb_id, season, params.get('episode'))
		hidden = spoilers.on() and not movie.is_watched(tmdb_id, season, params.get('episode'))
		return [] if hidden else [movie.still(data)]
	if media == 'movie':
		movie.details(PROFILE, tmdb_id)
		trailers.warm(PROFILE, 'movie', tmdb_id)
	else:
		data = show.show_data(PROFILE, tmdb_id, show.OLD)
		if not season:
			season = (show.next_up(PROFILE, tmdb_id, data) or {}).get('season')
		if season is not None:
			show.season_data(PROFILE, tmdb_id, season, show.OLD)
		trailers.warm(PROFILE, 'tv', tmdb_id)
	return [params.get('fanart'), params.get('logo')]


def seasons(tmdb_id, season):
	"""What a show's page does once Kodi has its episodes: the season after the one shown, and the one before."""
	def fetch():
		if not config.service or xbmc.Monitor().waitForAbort(SETTLE):
			return
		from lumen import show
		home = xbmcgui.Window(10000)
		try:
			there = {s.get('season_number') for s in show.show_data(PROFILE, tmdb_id, show.OLD).get('seasons') or []}
			for number in (int(season) + 1, int(season) - 1):
				if number in there and home.getProperty('lumen.show.id') == str(tmdb_id):
					show.season_data(PROFILE, tmdb_id, number, show.OLD)
		except Exception as e:  # choosing that season says so
			xbmc.log('[lumen] seasons not fetched ahead: %s' % e)
	return fetch
