"""My List: the MDBList watchlist (the same one POV shows), added to / removed from the movie and show pages.

Whether a title is in the list is read from the My List rows on disk (no network when a page opens); the
toggle asks MDBList, then rebuilds those rows so Home shows the change straight away.
"""
import xbmc
import xbmcgui

from lumen import refresh, sources
from lumen.lang import t

PROPERTY = {'movie': 'lumen.movie.inlist', 'tv': 'lumen.show.inlist'}


def _keys(media):
	return [k for k, v in refresh.widgets().items() if v['source'] == 'watchlist' and v['media'] == media]


def contains(media, tmdb_id):
	"""From the My List row on disk; None when there is no such row (unknown)."""
	keys = _keys(media)
	if not keys:
		return None
	data = refresh.store().read_widget(keys[0]) or {}
	return any(str(i['meta']['tmdb_id']) == str(tmdb_id) for i in data.get('items') or [])


def publish(media, tmdb_id):
	"""Set the page's button state (lumen.movie.inlist / lumen.show.inlist)."""
	xbmcgui.Window(10000).setProperty(PROPERTY[media], '1' if contains(media, tmdb_id) else '')


def toggle(params):
	media, tmdb_id = params.get('media'), params.get('tmdb_id')
	if media not in PROPERTY or not tmdb_id:
		return
	token = refresh.tokens()[0]
	if not token:
		xbmcgui.Dialog().notification('Lumen', t('MDBList is not available (log in to MDBList in POV)'), xbmcgui.NOTIFICATION_WARNING, 3000)
		return
	home = xbmcgui.Window(10000)
	kind = 'movies' if media == 'movie' else 'shows'
	try:
		inside = contains(media, tmdb_id)
		if inside is None:  # no My List row: ask MDBList
			listed = sources.mdblist_call(token, '/watchlist/items?limit=500').get(kind) or []
			inside = any(str(r.get('id') or (r.get('ids') or {}).get('tmdb')) == str(tmdb_id) for r in listed)
		body = {kind: [{'tmdb': int(tmdb_id)}]}
		result = sources.mdblist_call(token, '/watchlist/items/%s' % ('remove' if inside else 'add'), body)
		changed = sum(((result or {}).get('removed' if inside else 'added') or {}).values())
	except sources.RateLimited as e:
		xbmcgui.Dialog().notification('Lumen', t('Not now: %s') % e, xbmcgui.NOTIFICATION_WARNING, 4000)
		return
	except Exception as e:
		refresh.log('My List change failed: %s' % e, xbmc.LOGWARNING)
		xbmcgui.Dialog().notification('Lumen', t('Could not reach MDBList'), xbmcgui.NOTIFICATION_WARNING, 3000)
		return
	now = not inside
	home.setProperty(PROPERTY[media], '1' if now else '')
	if not changed and not inside:
		refresh.log('MDBList did not add %s %s: %s' % (media, tmdb_id, result), xbmc.LOGWARNING)
	xbmcgui.Dialog().notification('Lumen', t('Added to My List') if now else t('Removed from My List'), xbmcgui.NOTIFICATION_INFO, 2000, False)
	try:
		refresh.refresh(_keys(media))
	except Exception as e:
		refresh.log('My List refresh failed: %s' % e, xbmc.LOGWARNING)
