"""What you change about a title of yours from its page: its pictures, and its details fetched again.

  action=mine_edit   the page's Edit: media movie | tv, tmdb_id. A menu: Refresh details, Choose poster, background, logo

Pictures are TMDb's, every one it has of the title, in the skin's window script-lumen-pictures.xml (tools/build_about.py). The one you choose is shown
wherever Lumen shows the title, and Kodi's library gets it too, for the player and for other skins. Automatic goes back to the one TMDb puts first.

Refresh details asks TMDb again about the title, for Lumen's pages and for Kodi's library; a show with all of its episodes. Kodi's own way (Refresh)
deletes the title before it has the new details, and with it when it was added and where it was stopped; here nothing changes until they are there.
What TMDb doesn't have stays as it is, and so do the pictures.
"""
import os
import re
import time

import xbmc
import xbmcgui
import xbmcvfs

from lumen import chosen, identify, library, paths
from lumen.lang import t

XML = 'script-lumen-pictures.xml'
# kind in Lumen and in Kodi: TMDb's name of them, the size to choose from, the grid of the window
KINDS = {'poster': ('posters', 'w342', 51), 'fanart': ('backdrops', 'w500', 52), 'clearlogo': ('logos', 'w300', 53)}
MOST = 120  # pictures to choose from
dialog = xbmcgui.Dialog()


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] artwork: %s' % msg, level)


# --- The menu -------------------------------------------------------------------------------------------------------

def edit(params):
	"""action=mine_edit."""
	from lumen import refresh
	media, tmdb = params.get('media'), str(params.get('tmdb_id'))
	if media not in ('movie', 'tv') or not tmdb.isdigit():
		return None
	rows = [identify._row(t('Refresh details'), t('Ask TMDb about it again') if media == 'movie' else t('Ask TMDb about it again, and about its episodes'), 'lumen/tile/refresh.png'),
	        identify._row(t('Choose poster'), t('On its card'), 'lumen/tile/poster.png'), identify._row(t('Choose background'), t('Behind its page'), 'lumen/tile/backdrop.png'),
	        identify._row(t('Choose logo'), t('Its name over the page'), 'lumen/tile/logo.png')]
	at = dialog.select(t('Edit'), rows, useDetails=True)
	if at < 0:
		return None
	f = refresh.fetcher()
	return again(f, media, tmdb) if at == 0 else picture(f, media, tmdb, tuple(KINDS)[at - 1])


# --- Refresh details ------------------------------------------------------------------------------------------------

def _forget(media, tmdb):
	"""What Lumen has kept of a title counts as old from now on: it is fetched again, and still there without a connection."""
	folder = os.path.join(paths.PROFILE, 'tmdb')
	about = re.compile(r'(?:%s)_%s[_.]' % ('movie|movie_ids|videos_movie' if media == 'movie' else 'show|season|episode|videos_tv', tmdb))
	for name in os.listdir(folder) if os.path.isdir(folder) else ():
		if about.match(name):
			try:
				os.utime(os.path.join(folder, name), (1, 1))
			except OSError:
				pass


def again(f, media, tmdb):
	from lumen import correct
	try:
		with identify._Busy():
			about = correct.record(f, media, tmdb)
			if media == 'movie':
				for number in library.copies('movie', tmdb):
					if number > 0:
						correct.renew('Movie', 'movieid', number, correct._of_movie(about))
						library.update({('movie', number)})
	except Exception as e:
		return correct._failed(e)
	_forget(media, tmdb)
	if media == 'tv':
		for number, in library._read('SELECT id FROM show WHERE tmdb = ? AND id > 0', (tmdb,)):
			correct.renew_show(about, number, tmdb)
			library.update({('show', number)})
	key, hit, _ = f._known(media, tmdb)
	if hit:
		f.meta[key] = dict(hit, t=0)
	f.details(media, tmdb)
	f.meta.save()
	_show(f, media, tmdb)
	dialog.notification(t('Details refreshed'), correct._called(about), xbmcgui.NOTIFICATION_INFO, 3000, False)
	return library.spread


def _show(f, media, tmdb):
	"""Its page, if it is open, has what is new."""
	from lumen import cards, nav, show
	home, of = xbmcgui.Window(10000), 'lumen.%s.' % ('movie' if media == 'movie' else 'show')
	if home.getProperty(of + 'id') != tmdb:
		return
	title = library.known(media).get(tmdb) or library.Title(media, tmdb, home.getProperty(of + 'title'), 0, 0, 0, '', '', '', False)
	card = cards.of(library.items(f, [title], 1)[0], cards.Look())
	for name, value in dict({k: card.props.get(k) for k in ('translated', 'fanart', 'plot', 'year', 'genre', 'rating')}, title=card.label, logo=card.props.get('clearlogo')).items():
		if value or name in ('translated', 'logo'):
			home.setProperty(of + name, value or '')
	if media == 'movie':
		home.setProperty(of + 'rev', str(int(time.time() * 10)))
		nav.peek()
	else:
		show._again(tmdb)


# --- Choose a picture -----------------------------------------------------------------------------------------------

def picture(f, media, tmdb, kind):
	from lumen import correct, lang
	of, size, grid = KINDS[kind]
	try:
		with identify._Busy():
			own = f.details(media, tmdb)
			languages = [code[:2] for code in lang.chain()[:1]] + ['en', 'null']
			d = f.tmdb('/%s/%s' % (media, tmdb), language='en-US', append_to_response='images', include_image_language=','.join(dict.fromkeys(languages)))
			some = [one for one in (d.get('images') or {}).get(of) or [] if one.get('file_path')]
			if d.get('original_language') and d['original_language'] not in languages:
				more = f.tmdb('/%s/%s/images' % (media, tmdb), include_image_language=d['original_language'])
				some += [one for one in more.get(of) or [] if one.get('file_path')]
	except Exception as e:
		return correct._failed(e)
	if not some:
		return dialog.notification('Lumen', t('TMDb has no pictures of this kind'), xbmcgui.NOTIFICATION_INFO, 3000, False)
	title = '%s:%s' % (media, tmdb)
	now = (chosen.table().get(title) or {}).get(kind) or ''
	first = '/' + os.path.basename((own or {}).get(kind) or '') if (own or {}).get(kind) else ''
	names = list(dict.fromkeys(one['file_path'] for one in some))[:MOST]
	about = {one['file_path']: one for one in some}
	cards_ = [(first, t('Automatic'), not now)] if first else []
	for name in names:
		one = about[name]
		size_ = '%d px' % one.get('width', 0) if kind == 'poster' else '%d × %d' % (one.get('width', 0), one.get('height', 0))  # a poster's card is narrow
		words = [size_ if one.get('width') else '', (one.get('iso_639_1') or '').upper()]
		cards_.append((name, '  ·  '.join(filter(None, words)), name == now))
	at = _pick({'poster': t('Choose poster'), 'fanart': t('Choose background'), 'clearlogo': t('Choose logo')}[kind], (own or {}).get('title') or '', cards_, size, grid)
	if at is None:
		return None
	automatic = bool(first) and at == 0
	name = '' if automatic else cards_[at][0]
	if name == now:
		return None
	chosen.put(title, kind, name)
	kodis = correct.ORIGINAL + cards_[at][0]
	if kodis.endswith('.svg'):
		kodis = kodis[:-4] + '.png'
	if media == 'movie':
		numbers = [('Movie', 'movieid', number) for number in library.copies('movie', tmdb) if number > 0]
	else:
		numbers = [('TVShow', 'tvshowid', number) for number, in library._read('SELECT id FROM show WHERE tmdb = ? AND id > 0', (tmdb,))]
	for what, by, number in numbers:
		if library._rpc('VideoLibrary.Set%sDetails' % what, art={kind: kodis}, **{by: number}) != 'OK':
			log("Kodi didn't take it for %s %d" % (what, number), xbmc.LOGWARNING)
	library.update({('movie' if media == 'movie' else 'show', number) for _, _, number in numbers})
	if kind == 'fanart':
		_glass(media, tmdb)
	_show(f, media, tmdb)
	return library.spread


def _glass(media, tmdb):
	"""The top bar's blurred slice of its backdrop is of the old one."""
	from lumen import config, refresh
	folder = os.path.join(paths.PROFILE, 'bar')
	for name in os.listdir(folder) if os.path.isdir(folder) else ():
		if name.startswith('%s_%s_' % (media, tmdb)):
			os.remove(os.path.join(folder, name))
	if not config.lite():
		refresh.add_glass()


def _pick(title, of, pictures, size, grid):
	"""Which of them you choose, or None. pictures: [(name at TMDb, a line, whether it is the one now)]."""
	window = Pictures(XML, xbmcvfs.translatePath('special://home/addons/plugin.video.lumen'), 'Default', '1080i')
	window.about, window.grid = (title, of, pictures, size), grid
	window.doModal()
	at = window.at
	del window
	return at


class Pictures(xbmcgui.WindowXMLDialog):
	about, grid, at, filled = None, 0, None, False

	def onInit(self):
		if self.filled:
			return
		self.filled = True
		from lumen.sources import IMG
		title, of, pictures, size = self.about
		for name, value in (('title', title), ('of', of), ('grid', str(self.grid)), ('many', t('%d pictures') % len(pictures) if len(pictures) != 1 else t('1 picture'))):
			self.setProperty('pictures.' + name, value)
		rows = []
		for name, line, now in pictures:
			row = xbmcgui.ListItem(line, offscreen=True)
			address = IMG + size + name
			row.setArt({'thumb': address[:-4] + '.png' if address.endswith('.svg') else address})
			if now:
				row.setProperty('now', '1')
			rows.append(row)
		grid = self.getControl(self.grid)
		grid.addItems(rows)
		grid.selectItem(next((n for n, one in enumerate(pictures) if one[2]), 0))
		for _ in range(50):  # it can't have the focus before it has been drawn
			self.setFocusId(self.grid)
			xbmc.sleep(20)
			if xbmc.getCondVisibility('Control.HasFocus(%d)' % self.grid):
				break

	def onClick(self, control):
		if control == self.grid:
			self.at = self.getControl(self.grid).getSelectedPosition()
			self.close()
