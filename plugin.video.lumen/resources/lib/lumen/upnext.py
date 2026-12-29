"""Up Next and Skip Intro: Lumen's cards over an episode (skin.lumen/xml/script-lumen-upnext.xml, script-lumen-skip.xml).

Run by Lumen's service (servicemain.py: Player.onAVStarted starts a Watcher for every episode with a TMDb id, from POV or
from Downloads). The episode's intro, recap and credits times come from IntroDB / TheIntroDB (segments.py).

Skip Intro: while a known intro or recap plays, a "Skip intro" pill jumps to its end. Back hides it; left and right
still seek. POV's own Skip Intro is switched off while Lumen's is on, and back on when Lumen's isn't in use; so is its next episode
(pov_sync, called by servicemain.py).

Up Next: the next episode comes from TMDb's season records (show.py's caches); one that has not aired yet, or a show
that is caught up, gets no card. The card shows when the credits start (when known), else lead() seconds before the
end, and counts down lead() seconds of playback (pausing pauses it; never past the end of the file).
  - Downloaded next episode, or one in Kodi's library: plays the file (cardmenu.play_own), straight over the current one.
  - Otherwise POV's search plays it (povhost.py). A while before the card, POV scrapes it in the background
    (background=true: nothing shows, the results land in POV's caches), so its source search is quick later.
    Settings > Playback chooses whether Lumen's source list opens or picks by itself (sourcelist.autopick: the
    release that last had subtitles in the subtitle language first, releases.py).
When the countdown ends the next episode starts, unless the setting says to wait, or three episodes in a row have
started that way without a key press (still watching?).
Settings (Lumen settings > Playback): lumen_upnext_off, lumen_upnext_time, lumen_upnext_auto, lumen_upnext_noauto,
lumen_skip_off.
"""
import os
import threading
import time
from urllib.parse import urlencode

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, curtain, paths, povhost
from lumen.lang import t

XML, SKIP_XML = 'script-lumen-upnext.xml', 'script-lumen-skip.xml'
PLAY, CANCEL, BAR, SKIP = 3301, 3302, 3310, 3401
MIN_LENGTH = 8 * 60  # shorter videos (extras, trailers) get no card
PREPARE_BEFORE = 150  # seconds before the card: POV scrapes the next episode in the background
MAX_UNATTENDED = 3  # episodes in a row started by the countdown, without a key press, before the card waits
SEEK_STEP = 10  # left / right while the Skip pill shows, like the player's own step
BACK_ACTIONS = (9, 10, 92)  # parent dir, previous menu, back
STOP_ACTION, LEFT, RIGHT = 13, 1, 2

_state = {'auto_count': 0, 'auto_at': 0.0}
CARD_LOCK = threading.Lock()  # one of Lumen's cards over the video at a time (Skip, Up Next, buffering.py's pill)


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] up next: %s' % msg, level)


def enabled():
	return not config.skin_bool('lumen_upnext_off')


def skip_enabled():
	return not config.skin_bool('lumen_skip_off')


def lead():
	"""The countdown, in seconds; also how long before the end the card shows when the credits are not known."""
	return int(config.skin_num('lumen_upnext_time', 30))


def pov_picks():
	return config.skin_bool('lumen_upnext_auto')


def plays_itself():
	return not config.skin_bool('lumen_upnext_noauto')


def pov_sync():
	"""POV's own over a video are switched off while Lumen's skin is in use: Skip Intro while Lumen's is on (two pills over one intro), and the next
	episode always, as it asks in a window of its own and Lumen has Up Next. With another skin, or Lumen's Skip Intro off, they come back, if Lumen was
	what switched them off. Called by the service."""
	ours = config.lumen_skin()
	for name, marker, off in (('skip_intro.enable', 'pov_skip_switched_off', ours and skip_enabled()),
	                          ('autoplay_next_episode', 'pov_autoplay_switched_off', ours), ('autoscrape_next_episode', 'pov_autoscrape_switched_off', ours)):
		marker = paths.state(marker)
		try:
			on = config.pov_setting(name) == 'true'
		except RuntimeError:  # POV not installed
			return
		if off:
			if on:
				_pov_switch(name, 'false')
				with open(marker, 'w') as f:
					f.write('1')
		elif os.path.exists(marker):
			if not on:
				_pov_switch(name, 'true')
			os.remove(marker)


def _pov_switch(name, value):
	import xbmcaddon
	xbmcaddon.Addon('plugin.video.pov').setSetting(name, value)
	log("POV's %s: %s" % (name, value))


def _pov(**params):
	return povhost.url(**params)


def _addon_path():
	return xbmcvfs.translatePath('special://home/addons/plugin.video.lumen')


def next_episode(tmdb_id, season, episode):
	"""The aired episode after (season, episode): a dict for the card, or None."""
	from lumen import show
	from lumen.sources import IMG, STILL
	profile = paths.PROFILE
	data = show.cached(profile, 'show_%s' % tmdb_id, show.SHOW_TTL,
	                   lambda: show._fetcher().tmdb('/tv/%s' % tmdb_id, language='en-US'))
	numbered = [s for s in data.get('seasons') or [] if s.get('season_number')]
	following = show._after(numbered, (season, episode))
	if not following:
		return None
	record = show.season_data(profile, tmdb_id, following[0])
	ep = next((e for e in record.get('episodes') or [] if e.get('episode_number') == following[1]), None)
	if not ep:
		return None
	air = ep.get('air_date') or ''
	if not air or air > time.strftime('%Y-%m-%d'):
		return None
	still = IMG + STILL + ep['still_path'] if ep.get('still_path') else ''
	from lumen import spoilers
	if still and spoilers.on() and tuple(following) not in show._history(tmdb_id)[0]:  # Hide episode spoilers
		still = spoilers.one(ep['still_path'], log)  # '' (the show's fanart) if it can't be made
	nxt = {'tmdb': str(tmdb_id), 'season': following[0], 'episode': following[1], 'name': ep.get('name') or '',
	       'runtime': ep.get('runtime') or 0, 'still': still, 'download': None, 'library': None}
	from lumen import downloads, library
	if downloads.enabled():
		job = downloads.index().get(downloads.job_id('episode', tmdb_id, following[0], following[1]))
		if job and job.get('status') == 'done' and xbmcvfs.exists(downloads.local_path(job)):
			nxt['download'] = job['id']
	if not nxt['download']:
		nxt['library'] = library.reached('episode', tmdb_id, following[0], following[1])
	return nxt


def play_url(nxt):
	if nxt['download']:
		return 'plugin://plugin.video.lumen/?' + urlencode({'action': 'dl_play', 'id': nxt['download'], 'percent': ''})
	if nxt['library']:
		return 'plugin://plugin.video.lumen/?' + urlencode({'action': 'lib_play', 'media': 'episode', 'tmdb_id': nxt['tmdb'],
		                                                    'season': nxt['season'], 'episode': nxt['episode']})
	return _pov(mode='play_media', mediatype='episode', tmdb_id=nxt['tmdb'], season=nxt['season'], episode=nxt['episode'])


def prepare(nxt):
	"""POV scrapes the next episode now, out of sight, so its source search is quick when it plays."""
	if nxt['download'] or nxt['library']:
		return
	log('preparing S%dE%d' % (nxt['season'], nxt['episode']))
	xbmc.executebuiltin('RunPlugin(%s)' % _pov(mode='play_media', mediatype='episode', tmdb_id=nxt['tmdb'],
	                                           season=nxt['season'], episode=nxt['episode'], background='true'))


class Card(xbmcgui.WindowXMLDialog):
	"""Either window: Up Next (Play now / Cancel) or Skip (one pill). choice: play | cancel | stop | skip."""

	def __init__(self, *args, **kwargs):
		super().__init__(*args)
		self.choice = None
		self.closed = False
		self.ready = threading.Event()
		self.focus = kwargs.get('focus', PLAY)
		self.player = kwargs.get('player')

	def onInit(self):
		self.setFocusId(self.focus)
		self.ready.set()

	def onClick(self, control_id):
		self.choice = {PLAY: 'play', CANCEL: 'cancel', SKIP: 'skip'}.get(control_id)
		if self.choice:
			self.close()

	def onAction(self, action):
		aid = action.getId()
		if aid in BACK_ACTIONS:
			self.choice = 'cancel'
			self.close()
		elif aid == STOP_ACTION:
			self.choice = 'stop'
			self.close()
		elif self.focus == SKIP and aid in (LEFT, RIGHT) and self.player:  # the pill alone: arrows still seek
			try:
				self.player.seekTime(max(self.player.getTime() + (SEEK_STEP if aid == RIGHT else -SEEK_STEP), 0))
			except RuntimeError:
				pass


class Watcher(threading.Thread):
	"""Follows one episode's playback; ends when it ends, is stopped, or another video starts (abort())."""

	def __init__(self, player, play, monitor):
		super().__init__(daemon=True, name='lumen-upnext')
		self.player, self.play, self.monitor = player, play, monitor
		self.aborted = threading.Event()

	def abort(self):
		self.aborted.set()

	def _where(self):
		"""(position, total) of the video this watcher follows; None once it is gone."""
		if self.aborted.is_set() or self.monitor.abortRequested():
			return None
		try:
			if not self.player.isPlayingVideo():
				return None
			return self.player.getTime(), self.player.getTotalTime()
		except RuntimeError:
			return None

	def _wait(self, seconds):
		return self.aborted.wait(seconds) or self.monitor.abortRequested()

	def run(self):
		try:
			self._run()
		except Exception as e:
			log('failed: %s' % e, xbmc.LOGWARNING)

	def _run(self):
		play = self.play
		if not play.get('season') or not (enabled() or skip_enabled()):  # specials (season 0): no next, no times
			return
		for _ in range(60):  # the length is known a moment after the video starts
			where = self._where()
			if where is None:
				return
			if where[1] > 0:
				break
			if self._wait(1):
				return
		total = where[1]
		if total < MIN_LENGTH:
			return
		from lumen import segments
		found = segments.lookup(play['tmdb'], play['season'], play['episode'], play.get('imdb') or '', log)
		times = segments.usable(found, total)
		log('S%dE%d of %s: %s (from %s)' % (play['season'], play['episode'], play['tmdb'], times or 'no times', found or 'nothing'))
		nxt = None
		if enabled():
			nxt = next_episode(play['tmdb'], play['season'], play['episode'])
			if nxt:
				log('next: S%dE%d%s' % (nxt['season'], nxt['episode'], ' (downloaded)' if nxt['download'] else ''))
		skips = [(k, times[k]) for k in ('recap', 'intro') if k in times] if skip_enabled() else []
		if not nxt and not skips:
			return
		show_name = xbmc.getInfoLabel('VideoPlayer.TVShowTitle')
		fanart = xbmc.getInfoLabel('Player.Art(fanart)') or xbmc.getInfoLabel('Player.Art(tvshow.fanart)')
		self.show_name, self.fanart = show_name, fanart
		dismissed = set()
		prepared = False
		while True:
			where = self._where()
			if where is None:
				return
			pos, total = where
			for kind, (start, end) in skips:
				if kind not in dismissed and start <= pos < end - 2:
					with CARD_LOCK:
						choice = self._skip(kind, start, end)
					if choice in ('cancel', 'skip'):
						dismissed.add(kind)
					break
			if nxt:
				show_at = times.get('credits') or total - lead()
				if not prepared and pos >= show_at - PREPARE_BEFORE:
					prepared = True
					prepare(nxt)
				if show_at <= pos < total - 2:
					with CARD_LOCK:
						choice = self._card(nxt, show_name, fanart, pos, total)
					if choice != 'reshow':
						return
			if self._wait(0.5):
				return

	def _skip(self, kind, start, end):
		"""The Skip pill while a recap or intro plays: 'skip' (jumped to its end), 'cancel', or 'gone' (it ended)."""
		card = Card(SKIP_XML, _addon_path(), 'Default', '1080i', focus=SKIP, player=self.player)
		card.setProperty('skip.label', t('Skip recap') if kind == 'recap' else t('Skip intro'))

		def tick():
			card.ready.wait(5)
			while not card.closed:
				where = self._where()
				if where is None or not (start - 1 <= where[0] < end - 2):
					card.close()
					return
				if self._wait(0.25):
					card.close()
					return

		ticker = threading.Thread(target=tick, daemon=True)
		ticker.start()
		try:
			card.doModal()
		finally:
			card.closed = True
			card.ready.set()  # a timer still waiting for the window lets go
			ticker.join(2)  # before the window goes: its timer reads it
			choice = card.choice
			del card
		log('%s pill closed: %s' % (kind, choice or 'gone'))
		if choice == 'skip':
			try:
				self.player.seekTime(end)
			except RuntimeError:
				pass
		elif choice == 'stop':
			curtain.stop(self.player)
		return choice or 'gone'

	def _card(self, nxt, show_name, fanart, shown_at, total):
		"""Show the card until a choice, the end of the countdown, or a seek back. 'reshow' after a seek back."""
		waits = not plays_itself() or self._unattended()
		deadline = min(shown_at + lead(), total - 1)
		card = Card(XML, _addon_path(), 'Default', '1080i')
		props = {'un.still': nxt['still'] or fanart, 'un.code': 'S%d · E%d' % (nxt['season'], nxt['episode']),
		         'un.title': nxt['name'] or t('Episode %d') % nxt['episode'], 'un.play': t('Play now'),
		         'un.cancel': t('Cancel'), 'un.counting': '' if waits else '1',
		         'un.meta': '  •  '.join(x for x in (show_name, t('Downloaded') if nxt['download'] else
		                                              t('In your library') if nxt['library'] else (t('%d min') % nxt['runtime'] if nxt['runtime'] else '')) if x)}
		for k, v in props.items():
			card.setProperty(k, v)
		outcome = {'end': None}

		def tick():
			card.ready.wait(5)
			span = max(deadline - shown_at, 1)
			while not card.closed:
				where = self._where()
				if where is None:  # stopped, or something else started
					outcome['end'] = 'gone'
					card.close()
					return
				pos = where[0]
				if pos < shown_at - 15:  # sought back
					outcome['end'] = 'reshow'
					card.close()
					return
				left = deadline - pos
				if waits:
					card.setProperty('un.head', t('Still watching?') if plays_itself() else t('Next episode'))
					if pos >= total - 1:
						outcome['end'] = 'ended'
						card.close()
						return
				elif left <= 0:
					outcome['end'] = 'ended'
					card.close()
					return
				else:
					card.setProperty('un.head', t('Next episode in %d') % max(int(left + 0.99), 1))
					try:
						card.getControl(BAR).setPercent(100.0 * left / span)
					except RuntimeError:
						pass
				if self._wait(0.25):
					card.close()
					return

		ticker = threading.Thread(target=tick, daemon=True)
		ticker.start()
		try:
			card.doModal()
		finally:
			card.closed = True
			card.ready.set()  # a timer still waiting for the window lets go
			ticker.join(2)  # before the window goes: its timer reads it
			choice = card.choice
			del card
		log('card closed: choice=%s, end=%s' % (choice, outcome['end']))
		if choice == 'play':
			_state['auto_count'] = 0
			self._go(nxt)
		elif choice == 'stop':
			curtain.stop(self.player)
		elif choice is None and outcome['end'] == 'ended' and not waits:
			self._count_auto()
			self._go(nxt)
		elif choice is None and outcome['end'] == 'reshow':
			return 'reshow'
		return choice or outcome['end']

	def _unattended(self):
		"""Three episodes in a row started by the countdown, no key pressed since: let the card wait."""
		if xbmc.getGlobalIdleTime() < time.time() - _state['auto_at']:
			_state['auto_count'] = 0  # a key was pressed since the last one
		return _state['auto_count'] >= MAX_UNATTENDED

	def _count_auto(self):
		if xbmc.getGlobalIdleTime() < time.time() - _state['auto_at']:
			_state['auto_count'] = 0
		_state['auto_count'] += 1
		_state['auto_at'] = time.time()

	def _go(self, nxt):
		url = play_url(nxt)
		log('playing %s' % url)
		self.abort()
		mine = nxt['download'] or nxt['library']
		art = xbmc.getInfoLabel
		curtain.begin('file' if mine else 'search', art=nxt['still'] or self.fanart, title=self.show_name, code='S%d · E%d' % (nxt['season'], nxt['episode']),
		              logo=art('Player.Art(tvshow.clearlogo)') or art('Player.Art(clearlogo)'), name=nxt['name'])
		xbmc.sleep(300)  # it has come over the video, which now ends under it
		if mine:  # a file: it replaces the current video straight away
			xbmc.executebuiltin('RunPlugin(%s)' % url)
			return
		# POV: stop first, as its own next-episode does, then play (POV's search, then the source list or its pick)
		self.player.stop()
		for _ in range(50):
			if not self.player.isPlaying():
				break
			xbmc.sleep(100)
		home = xbmcgui.Window(10000)
		home.clearProperty('lumen.dl.mode')
		if pov_picks():  # Lumen's source list picks instead of opening (sourcelist.autopick)
			from lumen import fallback
			home.setProperty('lumen.autopick', fallback.title_key({'media': 'episode', 'tmdb': nxt['tmdb'],
			                                                       'season': nxt['season'], 'episode': nxt['episode']}))
		else:
			home.clearProperty('lumen.autopick')
		xbmc.executebuiltin('RunPlugin(%s)' % url)  # not PlayMedia (povhost.start)
