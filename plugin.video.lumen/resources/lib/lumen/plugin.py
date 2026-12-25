"""What Kodi's plugin calls run: the pages' lists (pages.py) and the actions (actions.py), when the running service doesn't
answer them itself (lane.py). Home's rows need neither (rowfiles.py)."""
from urllib.parse import parse_qsl

import xbmcgui
import xbmcplugin

from lumen import actions, pages


def listitem(card):
	"""(path, ListItem, folder) of a card (cards.Card). The skin shows its properties; Kodi's own menus, dialogs and keys go by
	the art and the video details."""
	props, it = card.props, card.title or {}
	li = xbmcgui.ListItem(card.label, props.get('label2', ''), offscreen=True)
	li.setArt(card.art)
	li.setProperties(props)
	if 'meta' not in it:
		if props.get('more'):  # a genre tile, a See all card, a row in Lumen's own folder
			li.getVideoInfoTag().setPlot(props.get('plot', ''))
		return card.path, li, bool(props.get('more'))
	tag, m, episode = li.getVideoInfoTag(), it['meta'], it['mediatype'] == 'episode'
	tag.setMediaType(it['mediatype'])
	tag.setTitle(it.get('episode_title') if episode else m['title'])
	tag.setYear(m['year'])
	tag.setPlot(m['plot'])
	tag.setGenres(m['genres'])
	tag.setPremiered(m['premiered'])
	tag.setRating(m['rating'], m['votes'], 'tmdb', True)
	if m['tmdb_id']:
		tag.setUniqueIDs({'tmdb': str(m['tmdb_id'])}, 'tmdb')
	if m['duration']:
		tag.setDuration(m['duration'])
	if m['media'] == 'tv':
		tag.setTvShowTitle(m['title'])
		tag.setTvShowStatus(m['status'])
	if episode:
		tag.setSeason(it['season'])
		tag.setEpisode(it['episode'])
	if it.get('watched'):
		tag.setPlaycount(1)
	if it.get('resume'):
		tag.setResumePoint(*it['resume'])
	return card.path, li, bool(it.get('folder'))


def run(argv):
	handle, params = int(argv[1]), dict(parse_qsl(argv[2].lstrip('?')))
	if params.get('action') in actions.ACTIONS:
		actions.run(params)
		return
	page = pages.page(argv[2].lstrip('?'))
	xbmcplugin.setContent(handle, page.content)
	xbmcplugin.addDirectoryItems(handle, [listitem(c) for c in page.cards], len(page.cards))
	xbmcplugin.endOfDirectory(handle, succeeded=True, cacheToDisc=False)
	if page.gone:
		page.gone()
	if page.ahead:
		page.ahead()
