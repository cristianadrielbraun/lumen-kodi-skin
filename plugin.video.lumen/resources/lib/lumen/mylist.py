"""My List: the MDBList watchlist, added to / removed from the movie and show pages.

Which titles are in it is kept with the rest of what comes from the account (history.py): a page that opens asks nobody, and a change
shows at once and is told to MDBList behind it.
"""
import xbmc
import xbmcgui

from lumen import history, refresh, sources
from lumen.lang import t

PROPERTY = {'movie': 'lumen.movie.inlist', 'tv': 'lumen.show.inlist'}


def _keys(media):
	return [k for k, v in refresh.widgets().items() if v['source'] == 'watchlist' and v['media'] == media]


def contains(media, tmdb_id):
	return bool(history.in_mylist(media, tmdb_id))


def publish(media, tmdb_id):
	"""Set the page's button state (lumen.movie.inlist / lumen.show.inlist)."""
	xbmcgui.Window(10000).setProperty(PROPERTY[media], '1' if contains(media, tmdb_id) else '')


def toggle(params):
	media, tmdb_id = params.get('media'), params.get('tmdb_id')
	if media not in PROPERTY or not tmdb_id:
		return
	token = refresh.tokens()[0]
	if not token:
		xbmcgui.Dialog().notification('Lumen', t('Sign in to MDBList first, in Lumen settings > Rows'), xbmcgui.NOTIFICATION_WARNING, 3000)
		return
	try:
		history.need(sources.RESERVE_USER)
		inside = history.in_mylist(media, tmdb_id)
		now = not (int(tmdb_id) in history.mylist(refresh.fetcher({}).mdblist, media) if inside is None else inside)
		history.listed(media, tmdb_id, now)
	except sources.RateLimited as e:
		xbmcgui.Dialog().notification('Lumen', t('Not now: %s') % e, xbmcgui.NOTIFICATION_WARNING, 4000)
		return
	except Exception as e:
		refresh.log('My List change failed: %s' % e, xbmc.LOGWARNING)
		xbmcgui.Dialog().notification('Lumen', t('Could not reach MDBList'), xbmcgui.NOTIFICATION_WARNING, 3000)
		return
	xbmcgui.Window(10000).setProperty(PROPERTY[media], '1' if now else '')
	xbmcgui.Dialog().notification('Lumen', t('Added to My List') if now else t('Removed from My List'), xbmcgui.NOTIFICATION_INFO, 2000, False)
	try:
		refresh.refresh(_keys(media))
	except Exception as e:
		refresh.log('My List refresh failed: %s' % e, xbmc.LOGWARNING)
