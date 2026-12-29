"""My List: the MDBList watchlist, added to / removed from the movie and show pages.

Which titles are in it is kept with the rest of what comes from the account (history.py): a page that opens asks nobody. A change
is told to MDBList, which is waited for a few seconds (history.py _told); without its answer it is kept here and told later.
"""
import xbmc
import xbmcgui

from lumen import actions, history, refresh, sources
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
		xbmcgui.Dialog().notification('Lumen', t('Sign in to MDBList first, in Lumen settings > Home'), xbmcgui.NOTIFICATION_WARNING, 3000)
		return
	home, telling = xbmcgui.Window(10000), None
	try:
		history.need(sources.RESERVE_USER)
		inside = history.in_mylist(media, tmdb_id)
		now = not (int(tmdb_id) in history.mylist(refresh.fetcher({}).mdblist, media) if inside is None else inside)
		telling = actions.Telling(PROPERTY[media][6:].replace('inlist', 'listing'), str(tmdb_id), now, params.get('page') == '1', t('Adding to My List') if now else t('Removing from My List'))
		with telling:
			how = history.listed(media, tmdb_id, now, history.WAIT)
		if home.getProperty('lumen.movie.id' if media == 'movie' else 'lumen.show.id') == str(tmdb_id):  # by now it can be another one's page
			home.setProperty(PROPERTY[media], '1' if now else '')
	except sources.RateLimited as e:
		xbmcgui.Dialog().notification('Lumen', t('Not now: %s') % e, xbmcgui.NOTIFICATION_WARNING, 4000)
		return
	except Exception as e:
		refresh.log('My List change failed: %s' % e, xbmc.LOGWARNING)
		xbmcgui.Dialog().notification('Lumen', t('Could not reach MDBList'), xbmcgui.NOTIFICATION_WARNING, 3000)
		return
	finally:
		if telling:
			telling.end()
	actions.told(how, t('Added to My List') if now else t('Removed from My List'), t('Added to My List in Lumen') if now else t('Removed from My List in Lumen'))

	def rows():
		"""Home's rows that follow it, afterwards: the button isn't to look busy for them (actions.py done())."""
		try:
			refresh.refresh(_keys(media))
		except Exception as e:
			refresh.log('My List refresh failed: %s' % e, xbmc.LOGWARNING)
	return rows
