"""The pages of an album and of an artist: one window of the skin's (WINDOW, tools/build_records.py), over Home.

The window has two sides, a and b, which take turns: the page that is opened fills the one that isn't seen, and is seen once lumen.mus.at names it. What a side shows is
in Home properties, lumen.mus.a.title..., and its songs and covers in lists of their own (addon_data/.../page_music), as the rows of Home are (rowfiles.py); the same
cards as Lumen reads them (music.py) are beside those in a .json, as a press only says which list and which place.
  lumen.mus.first     the side that is seen first, as the window opens
  lumen.mus.way       how the cover gets to its place: in, from the card in lumen.mus.spot; back, to it; or empty, it fades
  lumen.mus.home      the spot on Home that the first page came from
  lumen.mus.deep      there is a page to go back to in the window: Back is asked of the add-on then (back()), else the skin closes it
  lumen.mus.stack     those pages, the last one last: the key of each, the control that had the focus, the place in its list, the spot of the page after it
A page's key says all there is to make it again: album.12, artist.7, or folder.<crc>, an add-on's, of which PATHS knows the path."""
import json
import os
import re
import time
import zlib

import xbmc
import xbmcgui

from lumen import config, music, rowfiles, wrap
from lumen.lang import t
from lumen.store import save

WINDOW = 1180
SINCE = 0, 66  # the skin's version that has the window
FOLDER = 'special://profile/addon_data/plugin.video.lumen/page_music/'
LISTS = {'a': 2700, 'b': 2800}
SONGS, ALBUMS, PLAYED, MORE = 30, 40, 50, 60  # the lists' numbers on a side
TOP = 12  # songs of an artist
MOST = 200  # songs of an album or a folder
KEPT = 24  # lists on the disk: more than the pages one goes through before going back
WORDS = 'kind', 'key', 'title', 'short', 'long', 'head', 'heads', 'who', 'facts', 'cover', 'icon', 'wide', 'back', 'plot', 'plot3', 'about', 'artist', 'songs', 'more', 'albums', 'played', 'played_title', 'low'
SONG = music.SONG + ['track', 'disc', 'playcount']


def on():
	return config.lumen_skin() and not config.skin_before(*SINCE)


def _home():
	return xbmcgui.Window(10000)


def _get(name):
	return _home().getProperty('lumen.mus.' + name)


def _set(name, value):
	if value:
		_home().setProperty('lumen.mus.' + name, str(value))
	else:
		_home().clearProperty('lumen.mus.' + name)


def _is(condition):
	return bool(xbmc.getCondVisibility(condition))


def _until(condition, seconds):
	end = time.time() + seconds
	while not _is(condition):
		if time.time() > end:
			return False
		xbmc.sleep(15)
	return True


def open_():
	return _is('Window.IsActive(%d)' % WINDOW)


def seen():
	"""The key of the page that is there."""
	return _get(_get('at') + '.key') if _get('at') and open_() else ''


# --- what is on a page ------------------------------------------------------------------------------------------------


def _album(id):
	it = music.rpc('AudioLibrary.GetAlbumDetails', albumid=id, properties=music.ALBUM + ['artistid', 'compilation'])['albumdetails']
	got = music.rpc('AudioLibrary.GetSongs', filter={'albumid': id}, properties=SONG, limits={'start': 0, 'end': MOST}).get('songs') or []
	got.sort(key=lambda s: (s.get('disc') or 0, s.get('track') or 0))
	card, who = music.album(it), it.get('artistid') or []
	songs = [dict(music.song(s), number=s.get('track') or n + 1, disc=s.get('disc') or 0) for n, s in enumerate(got)]
	page = dict(_record(card, songs), key='album.%d' % id, id=id)
	if len(who) == 1 and not it.get('compilation') and any(s['sub'] == page['who'] for s in songs):  # not Various artists
		page['artist'] = who[0]
		others = [music.album(a) for a in music.albums_of(who[0], music.ALBUM) if a['albumid'] != id]
		page['lists']['more'] = others
	return page


def _record(card, songs):
	"""An album's page. A song says whose it is where that isn't the album's artist, and the first of each disc which one that is."""
	discs, last, by = len({s['disc'] for s in songs}) > 1, None, card.get('sub') or ''
	for s in songs:
		s['under'] = music._dots(t('Disc %d') % s['disc'] if discs and s['disc'] != last else '', s.get('sub') if s.get('sub') != by else '')
		last = s['disc']
	facts = [part for part in (card.get('facts') or '').split(music.DOT) if part and part != by]
	return {'kind': 'album', 'title': card['title'], 'who': by, 'facts': music.DOT.join(facts), 'text': card.get('plot') or '', 'cover': card.get('cover'), 'wide': card.get('wide'), 'what': 'album', 'lists': {'songs': songs}}


def _artist(id):
	it = music.rpc('AudioLibrary.GetArtistDetails', artistid=id, properties=music.ARTIST)['artistdetails']
	card, albums = music.artist(dict(it, label=it.get('label') or it.get('artist'))), [music.album(a) for a in music.albums_of(id, music.ALBUM)]
	got = music.rpc('AudioLibrary.GetSongs', filter={'artistid': id}, properties=SONG, sort={'method': 'playcount', 'order': 'descending'}, limits={'start': 0, 'end': TOP})
	songs, total = got.get('songs') or [], (got.get('limits') or {}).get('total') or 0
	years = sorted({a['year'] for a in albums if a['year']})
	facts = music._dots(card['facts'], music.many(total, '1 song', '%d songs') if total else '', years[0] if len(years) == 1 else t('%d to %d') % (years[0], years[-1]) if years else '')
	return {'kind': 'artist', 'key': 'artist.%d' % id, 'id': id, 'title': card['title'], 'who': '', 'facts': facts, 'text': card['plot'], 'cover': card['cover'], 'wide': card['wide'], 'what': 'artist',
		'played_title': t('Most played songs') if any(s.get('playcount') for s in songs) else t('Songs'), 'lists': {'albums': albums, 'played': [dict(music.song(s), album_name=s.get('album') or '') for s in songs]}}


def _paths():
	return music.base('page_music', 'paths.json')


def _folder(key):
	"""An add-on's folder that holds only songs. None: it is another kind."""
	card = music._read(_paths(), {}).get(key)
	if not card:
		return None
	got = music.rpc('Files.GetDirectory', directory=card['path'], media='music', properties=music.FILE + ['track'], limits={'start': 0, 'end': MOST}).get('files') or []
	songs = [music.entry(it) for it in got]
	if not songs or any(s['what'] != 'song' for s in songs):
		return None
	whose = {s['sub'] for s in songs}
	card = dict(card, sub=whose.pop() if len(whose) == 1 else '', facts=music._dots(got[0].get('year') or '' if len({it.get('year') for it in got}) == 1 else '', music.many(len(songs), '1 song', '%d songs'),
		music.long(sum(s.get('seconds') or 0 for s in songs)), card.get('by')))
	return dict(_record(card, [dict(s, number=n + 1, disc=0) for n, s in enumerate(songs)]), key=key)


def folder_key(it):
	"""Keep an add-on's folder where its page finds it."""
	key, known = 'folder.%08x' % zlib.crc32(it['path'].encode()), music._read(_paths(), {})
	if known.get(key) != it:
		known.pop(key, None)
		known[key] = it
		os.makedirs(music.base('page_music'), exist_ok=True)
		save(_paths(), json.dumps(dict(list(known.items())[-200:]), ensure_ascii=False))
	return key


def make(key):
	kind, _, id = key.partition('.')
	return _folder(key) if kind == 'folder' else (_album if kind == 'album' else _artist)(int(id))


# --- to the skin ------------------------------------------------------------------------------------------------------


def _lines(name, items, owner, row, art):
	for n, it in enumerate(items):
		if name in ('albums', 'more'):
			props = music.card(it, n, None, 'cover', art)
			props['whose'] = str(it.get('year') or '')
		elif name == 'played':
			props = music.card(it, n, None, 'songs', art)
			props['whose'] = it.get('album_name') or ''
		else:
			props = {'dbtype': 'music', 'n': str(n), 'number': str(it['number']), 'time': it.get('time') or '', 'two' if it.get('under') else 'one': it['title'], 'under': it.get('under') or ''}
		props.update(owner=owner, row=row, file=it.get('path') or '')
		yield rowfiles.entry(it['title'], '/%s,%s,%d' % (owner, name, n), {k: v for k, v in props.items() if v})


def _write(page, art):
	"""{list: its path}: a page's lists, each under a new name when what is in it changed, as Kodi reads a path only once."""
	folder, out = music.base('page_music'), {}
	os.makedirs(folder, exist_ok=True)
	for name, items in page['lists'].items():
		if not items:
			continue
		sign = '%08x' % zlib.crc32(json.dumps([items, music.VERSION, config.gui_font(), list(art.of(items[0], False))], default=str).encode())
		row = 'page.%s.%s.%s' % (page['key'].replace('.', '_'), name, sign)
		path = os.path.join(folder, row)
		if not os.path.exists(path + '.m3u8'):
			save(path + '.json', json.dumps(items, ensure_ascii=False))
			save(path + '.m3u8', ''.join(['#EXTM3U\n', *_lines(name, items, page['key'], row, art)] + [rowfiles.HIDDEN] * (2 - len(items))))
		else:
			os.utime(path + '.m3u8')
		out[name] = FOLDER + row + '.m3u8'
	return out


def _tidy():
	folder = music.base('page_music')
	some = sorted((f for f in os.scandir(folder) if f.name.endswith('.m3u8')), key=lambda f: -f.stat().st_mtime)
	for f in some[4 * KEPT:]:
		for path in (f.path, f.path[:-5] + '.json'):
			if os.path.exists(path):
				os.remove(path)


def _fill(side, page, art):
	lists, title, text, got = _write(page, art), page['title'], page['text'], art.of(page, False)
	fits = '[CR]' not in wrap.lines(title, 620, 'L_PageTitle')  # beside the songs
	large = '[CR]' not in wrap.lines(title, 1100 if page['wide'] and page['kind'] == 'artist' else 1480, 'L_Title')  # the other pages
	new = {'kind': page['kind'], 'key': page['key'], 'title': title, 'short': title if fits else '', 'long': '' if fits else wrap.lines(title, 620, 'L_Header', 2), 'head': title if large else '', 'heads': '' if large else wrap.lines(title, 1080, 'L_PageTitle', 2), 'who': page['who'], 'facts': page['facts'],
		'cover': page['cover'], 'icon': '' if page['cover'] else music.ICONS[page['what']], 'wide': page['wide'], 'back': got.get('back'), 'plot': wrap.lines(text, 1080, 'L_Plot', 4), 'plot3': wrap.lines(text, 880, 'L_Plot', 3),
		'about': text, 'artist': page.get('artist'), 'played_title': page.get('played_title'), 'low': '', **lists}
	for name in WORDS:
		_set('%s.%s' % (side, name), new.get(name) or '')


def _sharpen(side, page, art):
	"""What is made of its cover, once it is seen: that takes a while the first time."""
	if art.of(page, False).get('back') is None and page['cover']:
		back = art.of(page, True).get('back')
		if back and _get(side + '.key') == page['key']:
			_set(side + '.back', back)
	art.close()


def _other():
	return 'b' if _get('at') == 'a' else 'a'


def _first(side, kind):
	"""The button Play."""
	below = xbmc.getInfoLabel('Skin.String(lumen_album_page)') == 'below'
	return LISTS[side] + (21 if kind == 'artist' else 15 if below else 11)


def _focus(id, place=None):
	"""A control of the side that is seen now: it can have the focus with the next picture. A list only once its cards are there."""
	end = time.time() + 5
	want = 'Control.HasFocus(%d)' % id
	while time.time() < end and open_():
		if place is None or _is('Control.IsVisible(%d)' % id):
			xbmc.executebuiltin('SetFocus(%d)' % id if place is None else 'SetFocus(%d,%d,absolute)' % (id, place), True)
		if _is(want):
			return True
		xbmc.sleep(20)
	return False


# --- the ways -----------------------------------------------------------------------------------------------------------


def _stack():
	try:
		return json.loads(_get('stack') or '[]')
	except ValueError:
		return []


def _keep(stack):
	_set('stack', json.dumps(stack) if stack else '')
	_set('deep', '1' if stack else '')


def spot_of(row, params):
	"""Where the card is that was pressed (build_records.py spots()). Empty: nowhere the cover could come from."""
	place, column, line = (int(params[k]) if (params.get(k) or '').isdigit() else 0 for k in ('at', 'column', 'line'))
	if row is None:  # of a page
		name = (params.get('row') or '').split('.')[2:3]
		if name == ['more']:
			return 'more%d' % place
		wide = xbmc.getInfoLabel('Skin.String(lumen_artist_page)') == 'wide' and _get(_get('at') + '.wide')
		return '%s%d' % ('lower' if wide else 'albums', place) if name == ['albums'] else ''
	style = music.style_of(row)
	return '' if style == 'songs' else 'twin%d_%d' % (column, line) if style == 'twin' else '%s%d' % (style, place)


def show(key, spot='', page=None):
	"""Open a page, over Home or over the one that is there. False: it can't be made."""
	page = page or make(key)
	if not page:
		return False
	art, over = music.Artwork(), open_()
	side = _other() if over and _get('at') else 'a'
	if over:
		now = _get('at')
		if _get(now + '.key') == key:
			return True
		stack = _stack()
		stack.append({'key': _get(now + '.key'), 'focus': _focused(now), 'spot': spot, 'low': _get(now + '.low')})
		_keep(stack)
	else:
		_keep([])
		_set('at', '')
		_set('home', spot)
	_fill(side, page, art)
	_set('spot', spot)
	_set('way', 'in' if spot else '')
	_see(side, page['kind'], over)
	_sharpen(side, page, art)
	_tidy()
	return True


def _see(side, kind, over, focus=None):
	if over:
		_home().clearProperty('lumen.press')
		_set('at', side)
	else:
		_set('first', side)
		xbmc.executebuiltin('ActivateWindow(%d)' % WINDOW)
		if not _until('String.IsEqual(Window(Home).Property(lumen.mus.at),%s)' % side, 5):
			return
	if not focus:
		_from_the_top(side)
	_focus(*(focus or (_first(side, kind),)))


def _from_the_top(side):
	"""Kodi keeps a list's place when what is in it changes: an album would begin where the one before was left. Not with Control.Move,
	which goes through a list of columns a column at a time."""
	window = xbmcgui.Window(10000 + WINDOW)  # kept: Kodi crashes when a control is used after its window's object is gone
	for name in (SONGS, ALBUMS, PLAYED, MORE):
		id = LISTS[side] + name
		place = xbmc.getInfoLabel('Container(%d).CurrentItem' % id)
		if place.isdigit() and int(place) > 1:
			try:
				window.getControl(id).selectItem(0)
			except (RuntimeError, AttributeError):  # the window closed
				return


def _focused(side):
	"""(control, place) of what has the focus, as numbers a side has them."""
	n = LISTS[side]
	for name in (SONGS, ALBUMS, PLAYED, MORE):
		if _is('Control.HasFocus(%d)' % (n + name)):
			return name, int(xbmc.getInfoLabel('Container(%d).CurrentItem' % (n + name)) or 1) - 1
	for button in range(11, 24):
		if _is('Control.HasFocus(%d)' % (n + button)):
			return button, None
	return None


def back():
	"""To the page before. The other side has it as it was, unless there was another since."""
	stack = _stack()
	if not stack:
		return xbmc.executebuiltin('Dialog.Close(%d)' % WINDOW)
	before, side, now = stack.pop(), _other(), _get('at')
	kept, page, art = _get(side + '.key') == before['key'], None, music.Artwork()
	if not kept:
		page = make(before['key'])
		if not page:
			_keep(stack)
			return back() if stack else None
		_fill(side, page, art)
	focus = before.get('focus')
	place = focus[1] if focus else None
	_keep(stack)
	_set(now + '.low', '')
	_set(side + '.low', before.get('low') or '')
	# a list that was read anew has its card elsewhere, but for the first ones
	_set('spot', before['spot'] if kept or not place or re.sub(r'\D', '', before['spot']) == str(place) else '')
	_set('way', 'back' if _get('spot') else '')
	kind = _get(side + '.kind')
	_see(side, kind, True, (LISTS[side] + focus[0], place) if focus else None)
	if page:
		_sharpen(side, page, art)


def again():
	"""Home came back from the player, which was opened from a page: that is there again."""
	side = _get('again')
	_set('again', '')
	if side not in LISTS or open_() or not _get(side + '.key'):
		return
	focus = json.loads(_get('held') or 'null')
	_set('at', '')
	_set('way', '')
	_see(side, _get(side + '.kind'), False, (LISTS[side] + focus[0], focus[1]) if focus else None)


def to_player():
	"""The player, with nothing over it; Back from there comes to the page again (Home.xml)."""
	at = _get('at')
	if open_():
		if _is('Window.IsActive(visualisation)'):  # it was opened from there
			return xbmc.executebuiltin('Dialog.Close(%d)' % WINDOW)
		if _get(at + '.kind') == 'album':  # the cover goes on from here (build_now_playing.py FROM)
			_home().setProperty('lumen.np.from', 'below' if xbmc.getInfoLabel('Skin.String(lumen_album_page)') == 'below' else 'side')
		_set('held', json.dumps(_focused(at)))
		_set('again', at)
		_set('way', '')
		_set('at', '')
		xbmc.executebuiltin('Dialog.Close(%d)' % WINDOW, True)
		_until('!Window.IsActive(%d)' % WINDOW, 2)
	xbmc.executebuiltin('ActivateWindow(visualisation)')


# --- a press --------------------------------------------------------------------------------------------------------------


def cards(row):
	"""The cards of a page's list, by what a card says it is of."""
	return music._read(music.base('page_music', os.path.basename(row) + '.json'), []) if row.startswith('page.') else []


def _all_songs(page):
	if page['kind'] == 'album':
		return page['lists']['songs']
	got = music.rpc('AudioLibrary.GetSongs', filter={'artistid': page['id']}, properties=SONG).get('songs') or []
	got.sort(key=lambda s: (-(s.get('year') or 0), s.get('album') or '', s.get('albumid') or 0, s.get('disc') or 0, s.get('track') or 0))
	return [music.song(s) for s in got]


def press(do):
	"""The buttons of the page that is seen: page_play, page_shuffle, page_artist, page_back, page_again."""
	if do == 'page_back':
		return back()
	if do == 'page_again':
		return again()
	at = _get('at')
	if at not in LISTS:
		return None
	if do == 'page_artist':
		return show('artist.%s' % _get(at + '.artist'))
	page = make(_get(at + '.key'))
	songs = page and _all_songs(page)
	if songs:
		music.play_all(songs, do == 'page_shuffle')
	return None
