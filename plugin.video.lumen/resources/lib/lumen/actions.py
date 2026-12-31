"""What the skin's buttons, cards and settings start: $VAR[L_Run]action=<name>&...) in its XML. The running service does it
(lane.py), at once; while that isn't there, a plugin call does (plugin.py), after starting a Python of its own. POV's patches
(povpatch.py) and the service's own background jobs always start plugin calls.
"""
import importlib
import json
import os
import threading
import time
from urllib.parse import quote_plus

import xbmc
import xbmcgui

from lumen import config
from lumen.lang import t
from lumen.pages import PROFILE, fresh

HISTORY_FILE = os.path.join(PROFILE, 'search_history.json')
HISTORY_MAX = 15
FIELD_OPENS = .3  # s that the search field takes to open (tools/build_home.py)


def _history():
	try:
		with open(HISTORY_FILE, encoding='utf-8') as f:
			return [q for q in json.load(f) if isinstance(q, str) and q.strip()]
	except (OSError, ValueError):
		return []


def _save_history(queries):
	os.makedirs(PROFILE, exist_ok=True)
	with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
		json.dump(queries[:HISTORY_MAX], f, ensure_ascii=False)


RECENT = 8  # how many recent searches the skin shows (tools/build_home.py RECENT)
_asking = threading.Lock()


def _show_history(home, history):
	for n in range(RECENT):
		home.setProperty('lumen.recent.%d' % (n + 1), history[n] if n < len(history) else '')


def prompt(params):
	"""The skin's search field. auto: the focus has just come to it from a tab, so its page is empty, and the keyboard opens by itself; n: a recent search was
	pressed (its number, or clear). What is typed shows in the field itself (skin: DialogKeyboard.xml, while Home property lumen.typing is there), with the recent
	searches over the keys; one of those closes the keyboard and says so in lumen.recent.pick. Recent searches are kept newest first, without duplicates
	(case-insensitive)."""
	if not _asking.acquire(blocking=False):  # OK while the keyboard is on its way
		return
	try:
		_prompt(params)
	finally:
		_asking.release()


def _prompt(params):
	from lumen import find, findmusic, music
	home, began, sound = xbmcgui.Window(10000), time.time(), music.on()
	history, pick, query = _history(), params.get('n'), None
	_show_history(home, history)
	try:
		if not pick:
			threading.Thread(target=find.names, name='lumen-names', daemon=True).start()  # while you type
			if sound:
				threading.Thread(target=findmusic.names, name='lumen-music-names', daemon=True).start()
			if params.get('auto') and not config.lite():  # the field opens first, and whoever has gone on meanwhile isn't stopped
				xbmc.sleep(max(1, int(1000 * (FIELD_OPENS - time.time() + began))))
			if params.get('auto') and not xbmc.getCondVisibility('Window.IsActive(home) + Control.HasFocus(9001)'):
				return
			home.clearProperty('lumen.recent.pick')
			home.setProperty('lumen.typing', '1')
			query = xbmcgui.Dialog().input(t('Search movies, TV shows and music') if sound else t('Search movies and TV shows'), home.getProperty('lumen.query_raw'))
			pick = home.getProperty('lumen.recent.pick')
		if pick == 'clear':
			if xbmcgui.Dialog().yesno(t('Search'), t('Clear all %d recent searches?') % len(history)):
				_save_history([])
				_show_history(home, [])
				if xbmc.getCondVisibility('ControlGroup(1330).HasFocus()'):  # they had the focus
					xbmc.executebuiltin('SetFocus(9001)')
			return
		if pick:
			query = history[int(pick) - 1] if int(pick) <= len(history) else ''
		query = (query or '').strip()
		if query:
			home.setProperty('lumen.typing', 'done')  # the page is still empty, but the field says it
			_search(home, query, history)
	finally:
		home.clearProperty('lumen.typing')


def _search(home, query, history):
	"""Publish what is looked for as Home properties."""
	from lumen import find, findmusic
	history = [query] + [q for q in history if q.lower() != query.lower()]
	_save_history(history)
	_show_history(home, history)
	before = home.getProperty('lumen.query_raw')  # none: from a tab, as the skin empties it then
	other = query != before
	comes = home.getProperty('lumen.page') != 'search'
	new = other or comes  # from another page the rows may be in the other order
	home.setProperty('lumen.query_raw', query)
	if new:
		home.setProperty('lumen.query.turns', '1')  # the page goes to its top (build_home.py TURNED)
	try:
		home.setProperty('lumen.query.mine', '1' if find.look(query) else '')  # first: whether the row of what you have is there
		findmusic.show(query, home.getProperty('lumen.query.from') if not before else 'search')
		if other:  # else its rows aren't asked again
			for media in ('movie', 'tv'):
				home.clearProperty('lumen.found.' + media)
		if new:
			home.setProperty('lumen.query.new', '1')  # Down goes to the first row again (build_home.py into_search())
		home.setProperty('lumen.query', quote_plus(query))
		home.setProperty('lumen.page', 'search')
		home.clearProperty('lumen.typing')
		if new:
			xbmc.sleep(220 if comes else 100)  # some pictures of the page without the rows; from another one it waits 110 ms to come (build_home.py layer())
	finally:
		home.clearProperty('lumen.query.turns')


def _longpress():
	"""General > Long press a title was changed: the keymap, the rows' cards and who fills the pages' lists follow it at once."""
	from lumen import lane, longpress, refresh
	longpress.sync()
	lane.offer()
	refresh.publish()


def _glass():
	"""Rebuild the top bar's blurred glass for every row (after its size changed, or Lumen settings > General > Advanced > Blur with Pillow
	was switched); Lite mode has none."""
	from lumen import refresh
	if not config.lite():
		refresh.add_glass()
	refresh.publish()


def _subs_retry(params):
	from lumen import downloads, subs
	subs.retry(params)
	time.sleep(1)
	downloads.bump()


def _m(name):
	"""A module of Lumen's, loaded when first needed."""
	return importlib.import_module('lumen.' + name)


ACTIONS = {  # what one returns, if anything, is called afterwards: something it leaves for a few seconds later
	# the info pages' own history (person page and back)
	'nav_push': lambda p: _m('nav').push(p),
	'nav_snap': lambda p: _m('nav').snap(p),
	'nav_back': lambda p: _m('nav').back(),
	'prompt': prompt,
	'warm': lambda p: _m('warm').card(p),  # the focus rests on a card (Timers.xml)
	# a card's click / long press, and its menu (Custom_1156)
	'card_state': lambda p: _m('cardmenu').state(p),
	'play_show': lambda p: _m('cardmenu').play_show(p),
	'play_start': lambda p: _m('cardmenu').play_start(p),
	'cw_hide': lambda p: _m('cardmenu').hide(p),
	'mylist': lambda p: _m('mylist').toggle(p),
	'mark': lambda p: _m('movie').mark(p),
	'dl_menu': lambda p: _m('downloads').item_menu(p),
	'dl_group_menu': lambda p: _m('downloads').group_menu(p),
	'mine_order': lambda p: _m('mine').order(p),  # Home's Library tab
	'mine_go': lambda p: _m('overview').go(p),  # the Overview's tiles, and back to them
	'mine_jump': lambda p: _m('browse').jump(p),
	'mine_filter': lambda p: _m('browse').filter_(p),
	'mine_missing': lambda p: _m('browse').missing(p),
	'set_complete': lambda p: _m('browse').complete(p),  # what is missing of a collection
	'mine_manage': lambda p: _m('identify').manage(p),
	'mine_fix': lambda p: _m('correct').fix(p),
	'mine_edit': lambda p: _m('artwork').edit(p),  # a page's Edit
	'about': lambda p: _m('about').show(p),  # Kodi's information window, or one of POV's, was to open
	'dl_pause': lambda p: _m('downloads').pause_toggle(p),
	'dl_folder': lambda p: _m('downloads').pick_folder(tv=p.get('kind') == 'tv'),  # Lumen settings > Downloads > Download folder
	'dl_add': lambda p: _m('downloads').add(p),
	'dl_cancel': lambda p: _m('downloads').cancel(p),
	'dl_retry': lambda p: _m('downloads').retry(p),
	'dl_start': lambda p: _m('downloads').start(p),
	'dl_play': lambda p: _m('downloads').play(p),
	'lib_play': lambda p: _m('library').play(p),  # the file Kodi's library has of a title
	'versions': lambda p: _m('files').choose(p),  # which of your files of a title plays
	'extras': lambda p: _m('files').extras(p),
	'trailer': lambda p: _m('trailers').play(p),
	'toggle_trailers': lambda p: _m('trailers').toggle(),
	'dl_season': lambda p: _m('downloads').season(p),
	'follow': lambda p: _m('follow').choose(p),  # a show's Auto-download
	'follow_list': lambda p: _m('follow').shows(p),  # Lumen settings > Downloads > Automatic
	'space': lambda p: _m('space').review(p) and None,
	'subs': lambda p: _m('subs').run(p, PROFILE),
	'subs_retry': _subs_retry,
	'stream_subs': lambda p: _m('streamsubs').auto(p),
	'subtitles': lambda p: _m('streamsubs').panel(p),
	# Lumen's settings page, and the gear menu's entries (Custom_1103)
	'publish': lambda p: _m('refresh').publish(),  # show the rows again as they are set now
	'glass': lambda p: _glass(),
	'backstop': lambda p: _m('backstop').sync(),  # the setting was clicked: the keymap follows it at once
	'longpress': lambda p: _longpress(),
	'subs_style': lambda p: _m('subsstyle').press(p),  # Subtitles: size, colour, background...
	'subsites': lambda p: _m('subsites').settings(),  # Subtitles > Subtitle sites
	'subs_lang': lambda p: _m('sublang').pick(),  # Subtitles > Preferred language
	'subs_look': lambda p: _m('sublang').pick_look(),  # Sources > Show if files have subtitles in
	'audio_look': lambda p: _m('sublang').pick_audio(),  # Sources > Show if files have audio in
	'povpatch': lambda p: _m('povpatch').apply(),
	'pov': lambda p: _m('povhost').play(p),  # a title played through POV's search; these three only as plugin calls (povhost.py)
	'pov_relink': lambda p: _m('povhost').relink(p),
	'pov_fetch': lambda p: _m('fetch').fetch(p),
	'corners': lambda p: _m('corners').pick(),  # Appearance: Corners, and per section
	'corners_custom': lambda p: _m('corners').toggle_custom(),
	'corners_section': lambda p: _m('corners').pick_section(p.get('section')),
	'local_only': lambda p: _m('manager').local_only(),
	'manage': lambda p: _m('manager').manage(),
	'picks': lambda p: _m('choosepicks').run(),
	'music': lambda p: _m('music').press(p),  # Home's Music tab: a card, and what else there is to press
	'send_history': lambda p: _m('manager').send_history(),
	'mdblist': lambda p: _m('manager').mdblist_signin(),
	'tmdb_key': lambda p: _m('manager').tmdb_key(),
	'refresh_now': lambda p: _m('manager').refresh_now(),
	'display_mode': lambda p: _m('manager').display_mode(),
	'toggle_downloads': lambda p: _m('manager').toggle_downloads(),
	'language': lambda p: _m('manager').language(),
	'meta_language': lambda p: _m('manager').meta_language(),
	'country': lambda p: _m('manager').country(),
	'mdblist_quota': lambda p: _m('refresh').check_quota(p.get('force') == '1'),
}

PLAYS = ('pov', 'dl_start', 'dl_play', 'lib_play', 'play_show', 'play_start')  # Back can come before they do


def done(at):
	"""The button that was waiting for this has its light taken away (skin.lumen Includes_Lumen.xml L_Works). at: which one it was; by now it can be another's."""
	home = xbmcgui.Window(10000)
	if home.getProperty('lumen.working') and home.getProperty('lumen.working.at') == at:
		home.clearProperty('lumen.working')


class Telling:
	"""A page's button says what is being told to MDBList while that is waited for (skin.lumen Includes_Lumen.xml L_MovieWatchedLabel...):
	lumen.<name> has the title's id, lumen.<name>.to 1 or 0, lumen.telling who is told. A card's menu has gone by then: a notification says it, if it takes a moment."""
	SHOWN = .8  # seconds it is there at least, to be read

	def __init__(self, name, title, to, on_page, text, who='mdblist'):
		self.name, self.on_page, self.text, self.home = 'lumen.' + name, on_page, text, xbmcgui.Window(10000)
		self.says = {'lumen.telling': who, self.name + '.to': '1' if to else '0', self.name: title}

	def __enter__(self):
		self.at, self.over = time.monotonic(), threading.Event()
		if self.on_page:
			for name, value in self.says.items():
				self.home.setProperty(name, value)
		else:
			threading.Thread(target=self._say, name='lumen-telling', daemon=True).start()

	def _say(self):
		if not self.over.wait(self.SHOWN):
			xbmcgui.Dialog().notification('Lumen', self.text, xbmcgui.NOTIFICATION_INFO, 2000, False)

	def __exit__(self, *_):
		self.over.set()
		if self.on_page:
			time.sleep(max(0, self.at + self.SHOWN - time.monotonic()))

	def end(self):
		"""Once the page shows how it is now."""
		if self.home.getProperty(self.name) == self.says[self.name]:
			self.home.clearProperty(self.name)


def told(how, done_, here):
	"""What came of it. how: history.py _told's. done_: when MDBList has it; here: when only Lumen has."""
	if how == 'told':
		xbmcgui.Dialog().notification('Lumen', done_, xbmcgui.NOTIFICATION_INFO, 2000, False)
	else:
		xbmcgui.Dialog().notification(here, t("MDBList didn't accept it") if how == 'refused' else t("MDBList didn't confirm it, will retry"), xbmcgui.NOTIFICATION_WARNING, 6000, False)


def run(params, later=None):
	"""Do an action. later: who runs what it leaves for afterwards (the service, in a thread of its own); else it runs here."""
	fresh()
	if params['action'] in PLAYS and params.get('background') != 'true' and _m('curtain').cancelled():
		return
	at = xbmcgui.Window(10000).getProperty('lumen.working.at')
	try:
		left = ACTIONS[params['action']](params)
	finally:
		done(at)
	if callable(left):
		(later or (lambda f: f()))(left)
