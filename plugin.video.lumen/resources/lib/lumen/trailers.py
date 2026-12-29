"""A title's trailer, from its page.

  action=trailer   the page's Trailer: media movie | tv, tmdb_id

  action=toggle_trailers   Lumen settings > General > Basics > Enable trailers, off at first: without it there is no button and nothing is looked up

Which videos a title has comes from TMDb, kept for a week. They are on YouTube and play through Kodi's YouTube add-on (its sign-in isn't needed), which
is installed and set up when they are switched on. A movie of yours with a trailer next to its file (files.py) plays that one.

Of several: in your language, or else in English, or the title's own; a trailer rather than a teaser; and the one published closest to when the title came
out, which is a show's first one, that gives nothing away, and not the one for a movie's anniversary. One that is gone from YouTube: the next.

The page has the button once lumen.movie.trailer / lumen.show.trailer is its title's number.
"""
import contextlib
import os
import re
import sqlite3
import threading
import time
from urllib.parse import quote

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, curtain, lang
from lumen.lang import t

TTL = 7 * 86400
WAIT = 4
SETTING = 'lumen_trailers'  # skin setting
YOUTUBE = 'plugin.video.youtube'
ADDRESS = 'plugin://%s/play/?video_id=%%s&incognito=true' % YOUTUBE  # incognito: not in your history there
# TMDb gives those in the languages it is asked for: a title that has none in English has one in its own
LANGUAGES = 'en,null,es,fr,de,it,pt,ja,ko,zh,cn,hi,ta,te,ml,ru,uk,sv,da,no,nb,fi,is,nl,pl,cs,sk,hu,ro,bg,sr,hr,el,tr,ar,he,fa,th,id,vi,tl,ca,eu,gl'
KINDS = ('Trailer', 'Teaser')
TRIES = 3  # videos of a title that are tried
OPENS = 60  # seconds one has to begin
STARTS = 2000  # milliseconds the YouTube add-on's service has to start, after it was installed or switched on
dialog = xbmcgui.Dialog()
_preparing = threading.Lock()


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] trailer: %s' % msg, level)


# --- Which there are ------------------------------------------------------------------------------------------------

def _fetch(media, tmdb):
	from lumen.show import _fetcher
	d = _fetcher().tmdb('/%s/%s/videos' % (media, tmdb), include_video_language=LANGUAGES)
	return [{k: one.get(k) for k in ('key', 'type', 'official', 'iso_639_1', 'published_at')} for one in d.get('results') or []
	        if one.get('site') == 'YouTube' and one.get('type') in KINDS and one.get('key')]


def get(profile, media, tmdb):
	"""A title's trailers, [] too when they can't be had now."""
	from lumen.show import OLD, cached
	try:
		return cached(profile, 'videos_%s_%s' % (media, tmdb), TTL, lambda: _fetch(media, tmdb), OLD) or []
	except Exception:
		return []


def start(profile, media, tmdb):
	"""Say on the page that is opening (movie.cast, show.seasons) whether its title has one, in a thread of its own: wait() with what this returns."""
	if not config.skin_bool(SETTING):
		return None

	def look():
		if _there() and (get(profile, media, tmdb) or _own(media, tmdb)):
			home, of = xbmcgui.Window(10000), 'lumen.movie' if media == 'movie' else 'lumen.show'
			if home.getProperty(of + '.id') == str(tmdb) != home.getProperty(of + '.trailer'):
				home.setProperty(of + '.trailer', str(tmdb))

	thread = threading.Thread(target=look, name='lumen-trailer', daemon=True)
	thread.start()
	return thread


def warm(profile, media, tmdb):
	"""Have them there before its page opens (warm.py)."""
	if config.skin_bool(SETTING):
		get(profile, media, tmdb)


def wait(thread):
	if thread and not config.service:
		thread.join(WAIT)


def _own(media, tmdb):
	from lumen import files
	return files.trailer(tmdb) if media == 'movie' else ''


def _days(date):
	try:
		return time.mktime(time.strptime((date or '')[:10], '%Y-%m-%d')) / 86400
	except (ValueError, OverflowError):
		return None


def best(some, day):
	"""The best first. day: when the title came out."""
	languages, came = [code[:2] for code in lang.chain()[:1]] + ['en'], _days(day)

	def rank(one):
		out, its = _days(one.get('published_at')), one.get('iso_639_1')
		return (KINDS.index(one['type']), languages.index(its) if its in languages else len(languages), not one.get('official'),
		        abs(out - came) if out is not None and came is not None else 1e6)
	return sorted(some, key=rank)


# --- Playing it -----------------------------------------------------------------------------------------------------

def play(params):
	"""action=trailer. Returns what sees to it that one plays."""
	from lumen import movie, show
	from lumen.pages import PROFILE
	media, tmdb = 'movie' if params.get('media') == 'movie' else 'tv', str(params.get('tmdb_id'))
	own = _own(media, tmdb)
	if own and xbmcvfs.exists(own):
		addresses = [own]
	else:
		try:
			day = movie.details(PROFILE, tmdb).get('release_date') if media == 'movie' else show.show_data(PROFILE, tmdb, show.OLD).get('first_air_date')
		except Exception:  # no connection: YouTube says so
			day = ''
		addresses = [ADDRESS % one['key'] for one in best(get(PROFILE, media, tmdb), day)[:TRIES]]
		if addresses and not _there() and not _prepare():  # it was taken away since
			return None
	if not addresses:
		return _failed()
	xbmcgui.Window(10000).clearProperty('lumen.dl.mode')
	whose = curtain.of_page(media, t('Trailer'))
	curtain.way_clear()
	return lambda: _play(addresses, whose)


def _failed():
	dialog.notification('Lumen', t('The trailer can\'t be played'), xbmcgui.NOTIFICATION_WARNING, 4000)


def _play(addresses, whose):
	player = xbmc.Player()
	for address in addresses:
		row = xbmcgui.ListItem(t('Trailer'), path=address, offscreen=True)
		row.getVideoInfoTag().setTitle(t('Trailer'))  # no more than that: it isn't the title
		player.play(address, row)
		how = _begins(player)
		if how == 'plays':
			return curtain.end_soon(whose, 1, True)  # the service does it at once (servicemain.py)
		if how == 'cancelled':
			curtain.end(whose)
			return player.stop()
		if how == 'waits':
			return curtain.end(whose)
		log('%s: nothing came of it' % address, xbmc.LOGWARNING)
	curtain.end(whose)
	_failed()


def _begins(player):
	"""Wait until it plays: 'plays', 'cancelled' (Back was pressed), 'waits' (still, after OPENS seconds: for an answer, or the
	connection), or '' if it won't. While the YouTube add-on looks for the video Kodi has its busy disc up,
	which takes the Back for itself: all there is to see of that is that a key was pressed."""
	monitor, began, idle, pressed = xbmc.Monitor(), time.time(), 0, False
	while time.time() - began < OPENS and not monitor.abortRequested():
		if curtain.cancelled():
			return 'cancelled'
		if player.isPlayingVideo():
			return 'plays'
		pressed = pressed or xbmc.getGlobalIdleTime() < int(time.time() - began - 0.05)  # Kodi counts whole seconds: less of them than have gone by
		busy = player.isPlaying() or xbmc.getCondVisibility('Window.IsActive(busydialog) | Window.IsActive(busydialognocancel) | System.HasActiveModalDialog')
		idle = 0 if busy else idle or time.time()
		if idle and time.time() - idle > 1:
			return 'cancelled' if pressed else ''
		xbmc.sleep(50)
	return 'waits'


# --- The option -----------------------------------------------------------------------------------------------------

def on():
	"""Whether Lumen settings > General > Basics has them on, and they can play."""
	return config.skin_bool(SETTING) and _there()


def toggle():
	"""action=toggle_trailers. On only once everything they need is there, so that the button just plays."""
	if on():
		xbmc.executebuiltin('Skin.Reset(%s)' % SETTING)
		return dialog.notification('Lumen', t('Trailers off'), sound=False)
	if not _preparing.acquire(False):  # pressed again meanwhile
		return None
	try:
		if _prepare():
			xbmc.executebuiltin('Skin.SetBool(%s)' % SETTING)
			dialog.notification('Lumen', t('Trailers on'), sound=False)
	finally:
		_preparing.release()


def _there(what='AddonIsEnabled'):
	return xbmc.getCondVisibility('System.%s(%s)' % (what, YOUTUBE))


def _prepare():
	"""Have the YouTube add-on there, asking to install it or to switch it on, and set up: it asks about that itself, the first time it is opened (and again
	after some of its updates). So it is opened here, unseen, and its questions come now and not before a trailer. Whether it is there."""
	from lumen import identify, library
	if not _there():
		if _there('HasAddon'):
			if not dialog.yesno(t('Trailer'), t('Trailers play through Kodi\'s YouTube add-on, which is switched off. Switch it on?')):
				return False
			library._rpc('Addons.SetAddonEnabled', addonid=YOUTUBE, enabled=True)
			come = _soon(5)
		else:
			xbmc.executebuiltin('InstallAddon(%s)' % YOUTUBE, True)  # Kodi asks
			come = _soon(1)
			if not come and not _offered():
				dialog.notification('Lumen', t('Kodi can\'t find its YouTube add-on'), xbmcgui.NOTIFICATION_WARNING, 4000)
		if not come:
			return False
		with identify._Busy():
			xbmc.sleep(STARTS)
	library._rpc('Files.GetDirectory', directory='plugin://%s/' % YOUTUBE)  # answers once its questions were
	return _there()


def _offered():
	"""Whether a repository has it: else Kodi doesn't even ask."""
	folder = xbmcvfs.translatePath('special://database/')
	try:
		newest = max((name for name in os.listdir(folder) if re.match(r'Addons\d+\.db$', name)), key=lambda name: int(re.sub(r'\D', '', name)))
		with contextlib.closing(sqlite3.connect('file:%s?mode=ro' % quote(os.path.join(folder, newest)), uri=True, timeout=5)) as db:
			return bool(db.execute('SELECT 1 FROM addons WHERE addonID = ?', (YOUTUBE,)).fetchone())
	except (OSError, ValueError, sqlite3.Error) as e:
		log('add-ons on offer: %s' % e, xbmc.LOGWARNING)
		return False


def _soon(seconds):
	end_by = time.time() + seconds
	while not _there():
		if time.time() > end_by:
			return False
		xbmc.sleep(100)
	return True
