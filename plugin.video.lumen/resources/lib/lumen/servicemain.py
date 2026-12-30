"""Lumen's service: the home rows, downloads, the player's helpers (Up Next, track choice, fallbacks...).

Started by service.py, which starts it again on new code when a deploy changes it (code_version(): addon.xml, which
tools/deploy.sh touches last): main() returns 'restart', once nothing is playing, after stopping its threads.
"""
import json
import os
import threading
import time

import xbmc
import xbmcgui

from lumen import account, config, curtain, folders, history, lane, lang, library, mine, music, net, nowplaying, paths, refresh, relight, sources

ADDON_XML = os.path.normpath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'addon.xml'))
# Read by the box watchdog (tools/box/lumen-watchdog.py), on a CoreELEC box where it was installed.
HEARTBEAT = os.path.join(paths.STATE, 'heartbeat.json') if paths.COREELEC else None
WATCHDOG = '/storage/.config/system.d/lumen-watchdog.service'


def code_version():
	try:
		return os.path.getmtime(ADDON_XML)
	except OSError:  # mid-deploy: files are being replaced
		return None

# MDBList's quota (1000 calls/day on the free plan) is the account's, for every app it uses, so Lumen polls sparingly; see
# sources.mdblist_call for the reserves. A full lists pass is ~13 calls; asking whether anything changed (history.sync) is 1.
SYNC_EVERY = 15 * 60  # picks up what was watched on other devices
CONTINUE_EVERY = 60 * 60  # the rows that follow what you watch, when nothing changed: episodes air
RENEW_EVERY = 24 * 3600
ACCOUNT_EVERY = 3600  # is Lumen's MDBList sign-in due to be renewed?
POV_PATCH_EVERY = 3600  # re-apply the download patches after a POV update
RETRY_AFTER = 30 * 60  # after a network error
RETRY_ROWS = 120  # rows that could not be fetched (no network yet when Kodi started), then twice as long each time
RETRY_TELL = 30  # what MDBList couldn't be told (history.send), then twice as long each time
BACK = 5  # seconds before the place a video stopped at that it goes on from, as POV does
PAGES = ('system_values', 'page_events', 'page_files')  # what a settings page asks for as it opens (NotifyAll): tell_page
AFTER_STOP = 1.5  # seconds after a video before Continue Watching has it: the page under it comes back first
AFTER_PLAYBACK = 20  # and before the other rows that follow what you watch are made again
LIBRARY_AFTER = 30  # after the start: did Kodi's library change meanwhile (library.py)? Then every LIBRARY_EVERY
LIBRARY_EVERY = 3600
SWEEP_AFTER = 15 * 60  # after the start, then once a day: old files deleted (refresh.sweep)
VALUES_AFTER = 25  # after the start: how Kodi's settings are set (lumen/kodivalues.py)
PILLOW_AFTER = 15  # after the start: does Pillow load here? That takes the box 0.13 s, which Home needs more at first
CALM_AFTER = 20  # after the start, and after a video once its row is up to date: sources may be looked for ahead (ahead.rested)


class Player(xbmc.Player):
	"""Remembers what is playing (POV tags its items with TMDb ids) and how far it got."""

	def __init__(self, service):
		super().__init__()
		self.service = service
		self.play = None
		self.upnext = None  # the Up Next watcher of the episode playing (lumen/upnext.py)
		self.osd = None  # the player's track popovers (lumen/osdtracks.py)
		self.buffering = None  # the stream's buffering watcher (lumen/buffering.py)
		self.attempt = None  # a start of a source Lumen's list picked, until its video shows (lumen/fallback.py)
		self.stopping = False  # Lumen stopped a source that didn't start: not the user's Stop
		self.followed = None  # the hand-off (its time) attempt follows
		threading.Thread(target=self._handoffs, daemon=True).start()

	def _follow(self, picked):
		"""Follow the start of a source Lumen's list handed to POV (fallback.py), once per hand-off."""
		if picked.get('t') == self.followed or time.time() - picked.get('t', 0) > 60:
			return self.attempt
		self.followed = picked.get('t')
		self.attempt = {'picked': picked, 't': time.time(), 'url': '', 'opened': None}
		return self.attempt

	def _handoffs(self):
		"""Notices the source list handing a source to POV, and watches that start: Kodi's "Playback failed" box
		(Lumen closes it and says what it does instead), or no video fallback.START_WAIT seconds after Kodi began
		opening it. A link that hangs keeps Kodi busy before it even begins, so the wait starts there."""
		from lumen import fallback, releases
		while not self.service.pause(0.5):
			try:
				picked = releases.picked()
				if picked and picked.get('meta'):
					self._follow(picked)
				attempt = self.attempt
				if not attempt:
					continue
				if fallback.box() and not self.isPlaying():
					if self.attempt is attempt:  # else _judge() has it
						xbmc.executebuiltin('Dialog.Close(okdialog)')
						self.failed('error')
				elif attempt['opened'] and time.time() - attempt['opened'] > fallback.START_WAIT:
					self.failed('timeout')
				elif not attempt['opened'] and time.time() - attempt['t'] > 180:
					self.attempt = None  # never reached Kodi's player: POV stopped, or the user did
			except Exception as e:
				refresh.log('start watch failed: %s' % e, xbmc.LOGWARNING)

	def onPlayBackStarted(self):
		"""Kodi begins opening something: if it is a source Lumen's list handed over, its START_WAIT begins."""
		xbmcgui.Window(10000).clearProperty('lumen.stopping')  # the video before is closed, not this one to be stopped (the skin's Custom_1164)
		try:
			from lumen import releases
			picked = releases.picked()
			attempt = self._follow(picked) if picked and picked.get('meta') else self.attempt
			if attempt and not attempt['opened']:
				attempt['opened'] = time.time()
				try:
					attempt['url'] = self.getPlayingFile()
				except RuntimeError:
					pass
		except Exception as e:
			refresh.log('start watch failed: %s' % e, xbmc.LOGWARNING)

	def onPlayBackError(self):
		if not self.attempt:  # nobody looks for another source
			curtain.end()
		self.failed('error')
		self.finish(False)

	def _judge(self, attempt):
		"""Playback stopped before the video showed: a dead link (Kodi then shows its "Playback failed" box, or the
		link doesn't answer), or the user's Back while it opened (the link answers, no box). The box may be gone in no time, as POV closes every
		dialog then: looked for often at first, and noted by who plays (fallback.START), who knows of the Back too."""
		from lumen import fallback
		began, how = time.time(), ''
		while time.time() - began < 3 and not how:
			how = fallback.start_since(attempt['t']) or fallback.box() and 'failed'
			if not how:
				xbmc.sleep(20 if time.time() - began < 1 else 200)
		if how == 'failed' or not how and (attempt['url'].startswith('http') and not fallback.reachable(attempt['url'], timeout=8)[0]):
			if how and fallback.box():
				xbmc.executebuiltin('Dialog.Close(okdialog)')  # Kodi's "Playback failed": Lumen says it instead
			self.failed('error', attempt)
		else:
			if how != 'cancelled':  # that took it away, and another may be up by now
				curtain.end()
			refresh.log('source stopped while opening: %s' % attempt['picked'].get('name'))

	def failed(self, reason, attempt=None):
		"""The source Lumen's list picked didn't play: note it, say so, and reopen the title picking the most similar
		next source (sourcelist.autopick); after fallback.MAX_RETRIES the list opens instead."""
		if attempt is None:
			attempt, self.attempt = self.attempt, None
		if not attempt:
			return
		from lumen import fallback, povhost, releases
		picked = attempt['picked']
		meta = picked['meta']
		releases.drop()
		refresh.log('source %s: %s after %.0f s' % (reason, picked.get('name'), time.time() - attempt['t']), xbmc.LOGWARNING)
		head = lang.t('The source didn\'t start') if reason == 'timeout' else lang.t('The source failed')
		dialog = xbmcgui.Dialog()
		if fallback.retries(meta) >= fallback.MAX_RETRIES:
			fallback.note(meta, picked.get('file'))
			dialog.notification(head, lang.t('Choose another source'), xbmcgui.NOTIFICATION_WARNING, 6000, False)
			again = False
		else:
			fallback.note(meta, picked.get('file'), retry={'bucket': picked.get('bucket'), 'group': picked.get('group')})
			dialog.notification(head, lang.t('Looking for another…'), xbmcgui.NOTIFICATION_INFO, 6000, False)
			again = True
		curtain.again()  # the next one's: whoever had it lets go of it

		def reopen():
			if reason == 'timeout' and self.isPlaying():
				self.stopping = True
				fallback.note_start('failed')
				self.stop()
			for _ in range(50):  # until the player has let go
				if not self.isPlaying():
					break
				xbmc.sleep(200)
			xbmc.sleep(500)
			home = xbmcgui.Window(10000)
			home.clearProperty('lumen.dl.mode')
			if again:
				home.setProperty('lumen.autopick', fallback.title_key(meta))
			params = {'mode': 'play_media', 'mediatype': meta['media'], 'tmdb_id': meta['tmdb']}
			if meta['media'] == 'episode':
				params.update(season=meta['season'], episode=meta['episode'])
			povhost.start(**params)
		threading.Thread(target=reopen, daemon=True).start()

	def onAVStarted(self):
		if curtain.up():
			curtain.end(shown=True)
		else:  # not from Lumen: a Stop has no picture to bring back
			curtain.forget()
		self.attempt = None  # it plays: no fallback
		try:
			from lumen import fallback
			fallback.forget()
		except Exception:
			pass
		self.play = None
		if self.upnext:
			self.upnext.abort()
			self.upnext = None
		if self.osd:
			self.osd.abort()
			self.osd = None
		if self.buffering:
			self.buffering.abort()
			self.buffering = None
		lumen_skin = config.lumen_skin()  # the popovers, the track choice and Up Next need Lumen's windows
		if self.isPlayingAudio() and nowplaying.screen:
			nowplaying.screen.tell('song')
		if music.on():
			try:
				music.started(self)
			except Exception as e:
				refresh.log('music played not kept: %s' % e, xbmc.LOGWARNING)
		try:
			if lumen_skin and self.isPlayingVideo():
				from lumen import osdtracks
				self.osd = osdtracks.Watcher()
				self.osd.start()
		except Exception as e:
			refresh.log('track popovers not started: %s' % e, xbmc.LOGWARNING)
		try:
			tag = self.getVideoInfoTag()
			media = tag.getMediaType()
			if media in ('movie', 'episode'):
				tmdb, imdb = library.ids(tag)
				if tmdb:
					self.play = {'media': media, 'tmdb': tmdb, 'imdb': imdb, 'season': tag.getSeason(), 'episode': tag.getEpisode(),
					             'title': tag.getTitle() if media == 'episode' else '', 'percent': 0.0}
		except RuntimeError:
			pass
		if self.play:
			try:
				self._watch_buffering(lumen_skin)
			except Exception as e:
				refresh.log('buffering watch not started: %s' % e, xbmc.LOGWARNING)
		if self.play and lumen_skin:
			play = dict(self.play)

			def start_tracks():
				try:
					from lumen import tracks
					tracks.apply(play)
				except Exception as e:
					refresh.log('audio / subtitle tracks failed: %s' % e, xbmc.LOGWARNING)
			threading.Thread(target=start_tracks, daemon=True).start()
		if self.play and lumen_skin and self.play['media'] == 'episode':
			try:
				from lumen import upnext
				self.upnext = upnext.Watcher(self, dict(self.play), self.service)
				self.upnext.start()
			except Exception as e:
				refresh.log('up next not started: %s' % e, xbmc.LOGWARNING)

	def _watch_buffering(self, lumen_skin):
		"""The pill that offers another source when the stream keeps buffering (lumen/buffering.py): for a stream
		Lumen's source list handed over (so Lumen knows which source to skip), with Lumen's skin. And, if this is the
		title Lumen just switched away from, check it starts where that one was."""
		from lumen import buffering, releases
		play = dict(self.play)
		threading.Thread(target=buffering.resumed, args=(self, play), daemon=True).start()
		try:
			picked = releases.picked()  # read now: the track choice (tracks.apply) clears it for episodes
			url = self.getPlayingFile()
		except RuntimeError:
			return
		ours = picked and picked.get('meta') and releases.pending(play) and time.time() - picked.get('t', 0) < 600
		if lumen_skin and ours and url.startswith('http') and buffering.enabled():
			self.buffering = buffering.Watcher(self, play, picked, self.service)
			self.buffering.start()

	def sample(self):
		"""Called every loop while playing, and on a pause; the position is no longer readable once playback has stopped."""
		play = self.play
		try:
			if play and self.isPlayingVideo() and self.getTotalTime() > 0:
				self._at(play, self.getTime(), self.getTotalTime())
		except RuntimeError:
			pass
		if play and play['percent'] >= history.WATCHED and not play.get('marked'):  # now: Kodi may not live to see it stop
			play['marked'] = self.keep(play)

	@staticmethod
	def _at(play, seconds, total):
		play.update(percent=min(100.0, max(0.0, seconds) / total * 100), total=total, at=time.monotonic())

	def onPlayBackSeek(self, at, offset):
		play = self.play
		if play and play.get('total'):
			self._at(play, at / 1000, play['total'])

	def onPlayBackPaused(self):
		self.sample()
		if self.play:
			self.play['still'] = True

	def onPlayBackResumed(self):
		self.sample()
		if self.play:
			self.play['still'] = False

	def _stopped_at(self, play):
		"""Where it stopped: as far as it went since it was last looked at (every 10 s), and BACK seconds before that to pick it up from."""
		if play.get('total'):
			since = 0 if play.get('still') else min(time.monotonic() - play['at'], 15)
			self._at(play, play['percent'] * play['total'] / 100 + since, play['total'])
			if play['percent'] < history.WATCHED:
				self._at(play, play['percent'] * play['total'] / 100 - BACK, play['total'])

	@staticmethod
	def keep(play):
		"""Write how far a video got to Lumen's history (history.py), which tells MDBList. True when that changed something."""
		try:
			return (account.signed_in() or history.on()) and history.stopped(play)
		except Exception as e:
			refresh.log('play not kept: %s' % e, xbmc.LOGWARNING)
			return False

	def finish(self, ended):
		xbmcgui.Window(10000).clearProperty('lumen.playing')
		if self.osd:
			self.osd.abort()
			self.osd = None
		if self.buffering:
			self.buffering.abort()
			self.buffering = None
		if self.upnext:
			self.upnext.abort()
			self.upnext = None
		play, self.play = self.play, None
		now = time.time()
		self.service.continue_due = now + AFTER_PLAYBACK
		config.calm = time.monotonic() + AFTER_PLAYBACK + CALM_AFTER
		if play:
			if ended:
				play['percent'] = 100.0
			else:
				self._stopped_at(play)
			if self.keep(play):
				threading.Thread(target=self.service.after_play, args=(play,), daemon=True).start()
			try:  # where to resume a downloaded copy, to the second
				from lumen import downloads
				downloads.remember(play)
			except Exception as e:
				refresh.log('resume point not saved: %s' % e, xbmc.LOGWARNING)

	def left(self):
		"""The video was left: it is paused behind the page, and Kodi stops it in a moment (the skin's Custom_1164). What follows a stop is done
		now, for the page that opens to show it and for a second Play that comes first."""
		self.sample()
		if self.play:
			self.play['still'] = True
		self.finish(False)

	def onPlayBackStopped(self):
		attempt, self.attempt = self.attempt, None
		if self.stopping:  # Lumen stopped a source that didn't start
			self.stopping = False
		elif attempt:  # stopped before the video showed: failed, or the user's Back?
			threading.Thread(target=self._judge, args=(attempt,), daemon=True).start()
		self.finish(False)

	def onPlayBackEnded(self):
		self.finish(True)


class Service(xbmc.Monitor):
	def __init__(self):
		super().__init__()
		self.continue_due = self.sync_due = self.tell_due = 0
		self.sync_wait, self.tell_wait = RETRY_ROWS, RETRY_TELL  # after one that didn't work
		self.player = Player(self)
		self.beat = 0
		self.gui_alive = time.time()
		self.dl_signature = None
		self.language = None  # TMDb language the rows were built in (lang.py); a change rebuilds them
		self.font = None  # Kodi's font set and the interface's size: the rows' plots are broken into lines for them (wrap.py)
		self.dl_watcher = self.values_thread = None
		self.page_threads = {}  # what a page that is open has going on, by its message
		self.dl_thread = self.dl_stop = None  # the downloader, on a Kodi other than the CoreELEC box
		self.autodelete_due = time.time() + 120  # Delete watched downloads: checked every 10 minutes
		self.retry = None  # rows that could not be fetched: when they are tried again, and the wait before that
		self.held_keys = None  # on the box: tells a held OK or Back from a second press (heldkeys.py)
		self.stopped = threading.Event()  # restarting on new code: the threads end
		self.library = library.keeper = library.Keeper(self.pause)  # what Kodi's library has
		self.folders = folders.Watcher()  # new files in its folders
		self.music = music.keeper = music.Keeper(self.pause)  # Home's Music tab
		self.screen = nowplaying.screen = nowplaying.Screen(self.pause, self.player)  # of the music that plays

	def pause(self, seconds):
		"""Wait; True when the threads should end (Kodi closing, or a restart on new code)."""
		return self.waitForAbort(seconds) or self.stopped.is_set()

	def stop(self):
		self.stopped.set()
		lane.stop(self.abortRequested())
		if self.held_keys:
			self.held_keys.stop()
		self.downloader(False)
		for name in ('osd', 'upnext', 'buffering'):
			watcher = getattr(self.player, name, None)
			if watcher:
				watcher.abort()


	def heartbeat(self, now):
		"""Tell the box watchdog whether Kodi's main thread still works. JSON-RPC Ping is answered by the
		webserver thread even when the UI is frozen, so: post a no-op to the main thread (executebuiltin is
		queued for it) and check on the next round that it ran."""
		if not HEARTBEAT or not os.path.exists(WATCHDOG):  # nobody reads it: no writes every 10 s
			return
		home = xbmcgui.Window(10000)
		if home.getProperty('lumen.heartbeat') == str(self.beat):
			self.gui_alive = now
		self.beat += 1
		xbmc.executebuiltin('SetProperty(lumen.heartbeat,%d,home)' % self.beat)
		try:
			tmp = HEARTBEAT + '.tmp'
			with open(tmp, 'w') as f:
				json.dump({'service': int(now), 'gui': int(self.gui_alive), 'playing': self.player.isPlaying()}, f)
			os.replace(tmp, HEARTBEAT)
		except OSError:
			pass

	def dl_flags(self):
		"""Home properties lumen.dl.available (Lumen settings shows its Downloads page), lumen.dl.enabled (the downloads and their
		buttons) and lumen.lib.tab (Home's Library tab): cheap, so published first thing and at the top of every pass, before the row
		refreshes that can keep a pass busy for a while (once, Lumen settings opened without its Downloads page)."""
		from lumen import downloads
		dl_on = downloads.enabled()
		home = xbmcgui.Window(10000)
		for prop, value in (('lumen.dl.available', '1' if downloads.available() else ''), ('lumen.dl.enabled', '1' if dl_on else '')):
			if home.getProperty(prop) != value:
				xbmc.executebuiltin('SetProperty(%s,%s,home)' % (prop, value))
		mine.flag()
		return dl_on

	def library_tab(self):
		"""What Home's Library tab has."""
		try:
			mine.publish()
		except Exception as e:
			refresh.log('Library tab: %s' % e, xbmc.LOGWARNING)

	def run(self):
		refresh.log('service started')
		config.service, config.calm = True, time.monotonic() + CALM_AFTER
		for button in ('movie.marking', 'ep.marking', 'movie.listing', 'show.listing'):  # the service before this one ended while MDBList was told (actions.py Telling)
			xbmcgui.Window(10000).clearProperty('lumen.' + button)
		lane.start()
		try:
			self.dl_flags()
		except Exception as e:
			refresh.log('download flags: %s' % e, xbmc.LOGWARNING)
		refresh.publish()  # rows show straight away from the files on disk; the refresh below updates them
		try:
			from lumen import rowstyles
			rowstyles.sync(refresh.rows())
		except Exception as e:
			refresh.log('row styles not told: %s' % e, xbmc.LOGWARNING)
		self.library_tab()
		self.music.begin()
		if paths.COREELEC:
			try:
				from lumen import heldkeys
				self.held_keys = heldkeys.Watcher()
			except Exception as e:
				refresh.log('held keys: %s' % e, xbmc.LOGWARNING)
		try:
			from lumen import checkgate
			checkgate.migrate()
		except Exception as e:
			refresh.log('check settings: %s' % e, xbmc.LOGWARNING)
		try:  # Corners: Kodi's theme set in Kodi's settings, or a Custom theme a skin update removed
			from lumen import corners
			corners.check()
		except Exception as e:  # never stops the service
			refresh.log('corners: %s' % e)
		lists_due = renew_due = patch_due = account_due = 0
		pillow_due = time.time() + PILLOW_AFTER
		library_due = time.time() + LIBRARY_AFTER
		sweep_due = time.time() + SWEEP_AFTER
		values_due = time.time() + VALUES_AFTER
		stored = refresh.store()
		first = not any(stored.stamp(key) for key in refresh.widgets())  # Lumen's first start: Home is empty
		version = code_version()
		while not self.abortRequested():
			now = time.time()
			current = code_version()
			if current and current != version and not self.player.isPlaying():
				refresh.log('new code: restarting the service')
				self.stop()
				return 'restart'
			try:
				self.dl_flags()
			except Exception as e:
				refresh.log('download flags: %s' % e, xbmc.LOGWARNING)
			try:  # Back stops the video: the keymap follows the setting (lumen/backstop.py)
				from lumen import backstop
				backstop.sync()
			except Exception as e:
				refresh.log('back keymap: %s' % e, xbmc.LOGWARNING)
			try:  # a long OK press on a card: the keymap follows the setting (lumen/longpress.py); so does who fills the lists
				from lumen import longpress
				longpress.sync()
				lane.offer()
			except Exception as e:
				refresh.log('long press keymap: %s' % e, xbmc.LOGWARNING)
			self.start_picture()
			try:  # Home's Music tab, once there is music
				if not self.player.isPlayingVideo() and not music.keep_tab():
					self.music.begin()
			except Exception as e:
				refresh.log('music: %s' % e, xbmc.LOGWARNING)
			config._gui.clear()
			font = config.gui_font()
			if self.font not in (None, font):
				refresh.publish()
			self.font = font
			language = lang.signature()  # metadata language, Kodi's, original titles
			if self.language is None:  # what the rows on disk were built in (en-US before languages existed)
				try:
					with open(os.path.join(refresh.PROFILE, 'rows_language')) as f:
						self.language = f.read().strip() or 'en-US'
				except OSError:
					self.language = 'en-US'
			if language != self.language and not self.player.isPlaying():
				# Kodi's language, the metadata language or original titles changed: titles now, then every row
				self.language = language
				refresh.log('language now %s: rebuilding every row' % language)
				refresh.publish()
				self.attempt(lambda: refresh.refresh(None, sources.RESERVE_LISTS), now, 0)
				refresh.publish()
				lists_due, self.continue_due = now + config.lists_every(), now + CONTINUE_EVERY
				try:
					with open(os.path.join(refresh.PROFILE, 'rows_language'), 'w') as f:
						f.write(language)
				except OSError:
					pass
			if not self.player.isPlaying():
				try:
					from lumen import upnext
					upnext.pov_sync()
				except Exception as e:
					refresh.log("POV's Skip Intro and next episode not synced: %s" % e, xbmc.LOGWARNING)
				try:
					history.pov_provider()
				except Exception as e:
					refresh.log("POV's Watched Status Provider not set: %s" % e, xbmc.LOGWARNING)
			if pillow_due and (now >= pillow_due or config.in_front(config.SETTINGS_WINDOW)):
				pillow_due = 0
				try:  # Lumen settings > General > Advanced > Blur with Pillow: greyed out where Pillow doesn't load
					from lumen import blur
					xbmc.executebuiltin('SetProperty(%s,%s,home)' % (blur.PROPERTY, '1' if blur.installed() else ''))
				except Exception as e:
					refresh.log('pillow check: %s' % e, xbmc.LOGWARNING)
			if values_due and now >= values_due:  # so the settings' first page has them the first time it opens
				values_due = 0
				self.show_kodi_values()
			try:  # the settings page's Preferred language, and the language chips' code (ES, EN...)
				from lumen import sublang
				sublang.publish()
				if config.in_front(config.SETTINGS_WINDOW):  # Settings > Subtitles: the subtitle sites, and Kodi's values
					from lumen import subsites, subsstyle
					subsites.publish()
					subsstyle.publish()
			except Exception as e:
				refresh.log('subtitle settings not published: %s' % e, xbmc.LOGWARNING)
			self.tell(now)
			if not self.player.isPlaying():  # never compete with a stream for the (Wi-Fi) bandwidth
				if now >= self.sync_due and not first:
					self.sync(now)
				if first:  # every row, in the order Home shows them
					first = False
					self.continue_due = lists_due = self.attempt(lambda: refresh.refresh(None), now, CONTINUE_EVERY)
				elif now >= self.continue_due:
					self.continue_due = self.attempt(lambda: refresh.refresh(
						refresh.personal_keys(), sources.RESERVE_CONTINUE), now, CONTINUE_EVERY)
				elif now >= lists_due:
					lists = [k for k, v in refresh.widgets().items() if v['source'] not in config.PERSONAL]
					every = config.lists_every()  # Settings > Home
					lists_due = self.attempt(lambda: refresh.refresh(
						lists, sources.RESERVE_LISTS, max_age=every - 600), now, every)
				elif now >= renew_due:
					renew_due = now + RENEW_EVERY
					try:
						history.renew()
					except Exception as e:
						refresh.log('resume points not renewed: %s' % e, xbmc.LOGWARNING)
				elif now >= account_due:
					account_due = now + ACCOUNT_EVERY
					account.keep()
				elif now >= sweep_due:
					sweep_due = now + 24 * 3600
					try:
						refresh.sweep()
						if music.on():
							music.sweep()
					except Exception as e:
						refresh.log('old files: %s' % e, xbmc.LOGWARNING)
				else:
					self.retry_rows(now)
			if now >= library_due and not self.player.isPlaying():
				library_due = now + LIBRARY_EVERY
				try:
					self.library.check()
				except Exception as e:
					refresh.log("Kodi's library not looked at: %s" % e, xbmc.LOGWARNING)
			net.close_idle()
			if now >= patch_due:
				patch_due = now + POV_PATCH_EVERY
				try:
					from lumen import povpatch
					povpatch.apply(refresh.log)
				except Exception as e:
					refresh.log('POV patch failed: %s' % e, xbmc.LOGWARNING)
			signature = refresh.downloads_signature()
			if signature != self.dl_signature:  # a download finished / started / was deleted: badges
				if self.dl_signature is not None:
					refresh.publish()
					xbmc.executebuiltin('SetProperty(lumen.dl.eps_rev,%d,home)' % (now * 10))  # the show page's episodes
				self.dl_signature = signature
			self.library_tab()
			from lumen import downloads
			dl_on = downloads.enabled()
			try:  # Lumen settings > Downloads: to the downloader's config, the folder rows; finished / watched downloads
				downloads.sync_config()
				downloads.publish_folders()
				if dl_on:
					downloads.notify_finished(self.player.isPlaying())
					if now >= self.autodelete_due:
						self.autodelete_due = now + 600
						downloads.delete_watched_after(self.player.isPlaying())
			except Exception as e:
				refresh.log('download settings: %s' % e, xbmc.LOGWARNING)
			self.downloader(dl_on)
			try:
				refresh.tell_quota(self.player.isPlaying())  # MDBList's calls for today ran out: once, wherever the user is
			except Exception as e:
				refresh.log('quota notice: %s' % e, xbmc.LOGWARNING)
			try:
				refresh.publish_refreshed()  # the gear menu's "20 min ago"
			except Exception as e:
				refresh.log('last refresh not published: %s' % e, xbmc.LOGWARNING)
			self.dl_flags()  # again after this pass's slow part: a setting changed meanwhile shows now
			if dl_on and not self.player.isPlaying():
				try:
					downloads.request_relinks()
				except Exception as e:
					refresh.log('download link request failed: %s' % e, xbmc.LOGWARNING)
			if dl_on:
				try:
					from lumen import follow
					follow.tick(now, self.player.isPlaying())
				except Exception as e:
					refresh.log('automatic downloads: %s' % e, xbmc.LOGWARNING)
				try:
					from lumen import keep
					keep.tick(self.pause)
				except Exception as e:
					refresh.log('downloads to keep: %s' % e, xbmc.LOGWARNING)
				try:
					from lumen import subs
					subs.service_tick(self.player.isPlaying())
				except Exception as e:
					refresh.log('subtitles check failed: %s' % e, xbmc.LOGWARNING)
			try:
				self.folders.tick(now, self.player.isPlaying())
			except Exception as e:
				refresh.log('folders not looked at: %s' % e, xbmc.LOGWARNING)
			self.heartbeat(now)
			self.player.sample()
			if self.waitForAbort(10):
				break
		self.downloader(False)  # Kodi closes

	def downloader(self, on):
		"""Any Kodi but the CoreELEC box (whose download service runs outside Kodi): run the downloader
		(lumen/downloader.py) in a thread while downloads are on. Closing Kodi stops it; a partial file resumes at
		the next start."""
		if paths.COREELEC:
			return
		running = self.dl_thread is not None and self.dl_thread.is_alive()
		if on and not running and not self.stopped.is_set():
			from lumen import downloader
			self.dl_stop = threading.Event()
			self.dl_thread = threading.Thread(target=downloader.run, name='lumen-downloader', daemon=True, args=(
				self.dl_stop, paths.DL, paths.DOWNLOADS, os.path.join(paths.STATE, 'logs', 'downloads.log'), self.player.isPlaying))
			self.dl_thread.start()
			refresh.log('downloader started')
		elif not on and running:
			self.dl_stop.set()
			self.dl_thread.join(8)
			refresh.log('downloader stopped')

	def onNotification(self, sender, method, data):
		if method.startswith(('VideoLibrary.', 'AudioLibrary.')):
			relight.told(method, data)
		if method.startswith('VideoLibrary.'):
			self.library.told(method, data)
			self.folders.told(method)
		elif method.startswith('AudioLibrary.'):
			self.music.told(method)
		elif method.startswith('Playlist.') or method == 'Player.OnPropertyChanged':
			if method == 'Playlist.OnClear' and '"playlistid":0' in data.replace(' ', ''):
				music.emptied()
			self.screen.told(method, data)
		elif sender == 'plugin.video.lumen' and method.partition('.')[2].startswith('np.'):
			self.screen.tell(method.partition('.np.')[2])
		elif sender == 'plugin.video.lumen' and method.endswith('.home.back'):  # Kodi's Home keeps a Back to itself while music plays, but not one held for a second (Custom_1184)
			from lumen import longpress
			longpress.press_back()
		elif sender == 'plugin.video.lumen' and method.endswith('dl_watch'):
			self.watch_downloads()
			if xbmc.getCondVisibility('Control.HasFocus(9004)'):  # Home's Library tab: the Overview lists no titles, whose posters it has
				try:
					self.library.look()
				except Exception as e:
					refresh.log('library: %s' % e, xbmc.LOGWARNING)
		elif sender == 'plugin.video.lumen' and method.endswith('.keep'):
			from lumen import keep
			keep.tick(self.pause)
		elif sender == 'plugin.video.lumen' and method.endswith('.left'):
			self.player.left()
		elif sender == 'plugin.video.lumen' and method.endswith('start_picture'):
			self.start_picture()
		elif sender == 'plugin.video.lumen' and method.endswith('kodi_values'):
			self.show_kodi_values()
		elif sender == 'plugin.video.lumen' and method.endswith(PAGES):
			self.tell_page(method.rpartition('.')[2])
		elif sender == 'plugin.video.lumen' and method.endswith('addon_settings'):
			try:
				from lumen import kodivalues
				kodivalues.addon()
			except Exception as e:  # the page keeps the title Kodi gives it
				refresh.log("An add-on's name not read: %s" % e, xbmc.LOGWARNING)

	def start_picture(self):
		"""The picture Kodi starts with: Lumen's while it is the skin (lumen/splash.py). At once as the switch is used, as Kodi may be closed next."""
		try:
			from lumen import splash
			splash.sync(refresh.log)
		except Exception as e:
			refresh.log('start picture: %s' % e, xbmc.LOGWARNING)

	def show_kodi_values(self):
		"""How Kodi's settings are set, for the settings' first page (lumen/kodivalues.py) and Lumen's Subtitles page. On a
		thread: the service may be waiting for the internet, and Kodi takes a moment to answer."""
		if self.values_thread and self.values_thread.is_alive():
			return
		def ask():
			from lumen import kodivalues, subsstyle
			try:
				kodivalues.show()
				subsstyle.publish()  # Lumen's Subtitles page opens with the look on its picture
			except Exception as e:
				refresh.log("Kodi's settings not read: %s" % e, xbmc.LOGWARNING)
		self.values_thread = threading.Thread(target=ask, name='lumen-kodi-values', daemon=True)
		self.values_thread.start()

	def tell_page(self, page):
		"""What Kodi doesn't tell a skin, for a page that has just opened and for as long as it is open. On a thread of its own: a disk
		that was asleep takes seconds to say how full it is."""
		if page in self.page_threads and self.page_threads[page].is_alive():
			return
		def tell():
			from lumen import openpages, thisdevice
			try:
				{'system_values': thisdevice.show, 'page_events': openpages.events, 'page_files': openpages.files}[page](self.pause)
			except Exception as e:  # the page does without
				refresh.log('%s not told: %s' % (page, e), xbmc.LOGWARNING)
		self.page_threads[page] = threading.Thread(target=tell, name='lumen-' + page.replace('_', '-'), daemon=True)
		self.page_threads[page].start()

	def watch_downloads(self):
		"""Live download progress on an open info page: a thread that wakes only when such a page opens (the page
		sends dl_watch), updates once a second, and ends as soon as the page closes or the download is done."""
		if self.dl_watcher and self.dl_watcher.is_alive():
			return
		def loop():
			from lumen import downloads
			try:
				while not self.stopped.is_set() and not self.abortRequested() and downloads.refresh_open_pages():
					if self.pause(1):
						break
			except Exception as e:
				refresh.log('live download progress failed: %s' % e, xbmc.LOGWARNING)
		self.dl_watcher = threading.Thread(target=loop, daemon=True)
		self.dl_watcher.start()

	def after_play(self, play):
		"""A video stopped and Lumen's history has it: the page it was started from shows it, and Continue Watching, before the other rows
		and what other devices did."""
		from lumen import movie
		try:
			movie.played(play)
			self.library_tab()
			if self.pause(AFTER_STOP):
				return
			media = 'movie' if play['media'] == 'movie' else 'tv'
			rows = [k for k, v in refresh.widgets().items() if v['source'] == 'continue' and v['media'] == media]
			refresh.refresh(rows, sources.RESERVE_CONTINUE)
		except Exception as e:
			refresh.log('after a video: %s' % e, xbmc.LOGWARNING)

	def sync(self, now):
		"""What changed on MDBList since the last time; the rows that follow what you watch are made again when something did."""
		self.sync_due = now + SYNC_EVERY
		if not refresh.tokens()[0]:
			return
		try:
			if history.sync():
				self.continue_due = min(self.continue_due, now)
			self.sync_wait = RETRY_ROWS
		except sources.RateLimited as e:
			refresh.log('%s; waiting' % e, xbmc.LOGWARNING)
			self.sync_due = max(sources.rate_state().get('reset') or 0, now + RETRY_AFTER) + 60
		except Exception as e:
			refresh.log('MDBList not asked what changed: %s' % e, xbmc.LOGWARNING)
			self.sync_due, self.sync_wait = now + self.sync_wait, min(2 * self.sync_wait, RETRY_AFTER)

	def tell(self, now):
		"""Tell MDBList what it hasn't been told yet: a change made by a plugin call, or one that couldn't be sent."""
		if now < self.tell_due or not history.waiting():
			return
		self.tell_due, self.tell_wait = now + self.tell_wait, min(2 * self.tell_wait, RETRY_AFTER)

		def send():
			if history.send():
				self.tell_due, self.tell_wait = 0, RETRY_TELL
		threading.Thread(target=send, name='lumen-outbox', daemon=True).start()

	def retry_rows(self, now):
		"""The rows that could not be fetched, again before their next turn."""
		if not refresh.FAILED:
			self.retry = None
		elif not self.retry:
			self.retry = (now + RETRY_ROWS, RETRY_ROWS)
		elif now >= self.retry[0]:
			wait = min(2 * self.retry[1], config.lists_every())
			self.retry = (self.attempt(lambda: refresh.refresh(list(refresh.FAILED), sources.RESERVE_LISTS), now, wait), wait)

	def attempt(self, job, now, every):
		"""Run a scheduled MDBList job; returns when it is next due."""
		try:
			if job() is None:
				return now + RETRY_AFTER  # no MDBList token (yet)
			refresh.prune()
			return now + every
		except sources.RateLimited as e:
			refresh.log('%s; waiting' % e, xbmc.LOGWARNING)
			return max(sources.rate_state().get('reset') or 0, now + RETRY_AFTER) + 60
		except Exception as e:
			refresh.log('refresh error: %s' % e, xbmc.LOGERROR)
			return now + RETRY_AFTER


def main():
	"""Runs until Kodi closes (None) or the code changes ('restart')."""
	service = Service()
	try:
		return service.run()
	finally:
		service.stop()
