"""The service answers the skin itself, so that a page needs no plugin call: each of those starts a Python interpreter of its own,
0.3 to 0.6 s of the box's processor before the first line of Lumen's code runs, and four of them open a movie's page.

Lists. Kodi reads a playlist from an address as a folder, all in C++. The service gives the skin such an address on this machine
(Lane; Home property lumen.lane), the pages' lists ask it for their cards ($VAR[L_Call]action=cast&tmdb_id=..., Includes_Lumen.xml),
and pages.py makes them. Not where Kodi can't read from it (Lane.check), nor while a long press opens Kodi's own menu, which needs
cards with video details (rowfiles.py says why): the lists are plugin calls then.

Actions. A button's $VAR[L_Run]action=<name>&...) is a notification, which Listener hears and actions.py does (Home property
lumen.do while it listens).

Without the service both variables start plugin calls, as they always did.
"""
import codecs
import json
import os
import re
import socket
import threading
import time
from urllib.parse import parse_qsl

import xbmc
import xbmcgui
import xbmcvfs

from lumen import actions, nav, pages, rowfiles

LANE, DO = 'lumen.lane', 'lumen.do'
CHECK = 'check'  # asked for by Lane.check
KEEP = 10  # seconds an answer waits for Kodi to read it: it asks twice, first to see what it is
CLOSED = 2  # seconds after its cards that a row under a movie's cast is told its call is done (0.15 without cards)


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] lane: %s' % msg, level)


def playlist(cards):
	"""Cards as the playlist Kodi reads (rowfiles.py has the format)."""
	out = ['#EXTM3U\n']
	for card in cards:
		props, path = card.props, card.path
		if props.get('dbtype') in ('movie', 'episode'):
			props = dict(props, isplayable='true')  # for the remote's Play key
		else:
			path = rowfiles.still(path)
		out.append(rowfiles.entry(card.label, path, props))
	return ''.join(out + [rowfiles.HIDDEN] * (2 - len(cards)))  # a playlist of one is no folder to Kodi


class _Answer:
	def __init__(self, text=b''):
		self.ready, self.read = threading.Event(), threading.Event()
		self.page, self.text, self.at = None, text, time.monotonic()


class Lane:
	"""The lists' server, on a free port of this machine only; its address has a name nobody else knows."""

	def __init__(self):
		self.server = socket.create_server(('127.0.0.1', 0))
		self.name = '/%s.m3u?' % os.urandom(8).hex()  # .m3u with this mimetype: Kodi asks twice and not four times
		self.address = 'http://127.0.0.1:%d%smimetype=audio/x-mpegurl&' % (self.server.getsockname()[1], self.name)
		self.answers, self.lock, self.stopped = {}, threading.Lock(), threading.Event()
		self.read = None  # whether Kodi can read from it, once that is known
		threading.Thread(target=self._listen, name='lumen-lane', daemon=True).start()

	def _listen(self):
		while not self.stopped.is_set():
			try:
				connection = self.server.accept()[0]
			except OSError:
				break
			threading.Thread(target=self._serve, args=(connection,), name='lumen-page', daemon=True).start()

	def check(self):
		"""Has Kodi read a line from here, before any list does. Where its environment names a proxy, it asks that one for this machine's
		addresses too (its own proxy setting leaves them alone), and every page would stay empty."""
		for wait in (0, 5, 60):
			if self.stopped.wait(wait):
				return
			f = xbmcvfs.File(self.address + CHECK)
			self.read = f.read() == self.name
			f.close()
			offer()
			if self.read:
				return
		log("Kodi can't read from the service: the lists are plugin calls", xbmc.LOGWARNING)

	def stop(self):
		self.stopped.set()
		with self.lock:  # Kodi waits for every thread when it closes: none waits for a list to be read
			for answer in self.answers.values():
				answer.read.set()
		try:  # accept() doesn't notice its socket being closed
			socket.create_connection(self.server.getsockname(), 1).close()
		except OSError:
			pass
		self.server.close()

	def _serve(self, connection):
		made = None
		with connection:
			try:
				connection.settimeout(5)
				head = b''
				while b'\r\n\r\n' not in head:
					part = connection.recv(8192)
					if not part or len(head) > 32768:
						return
					head += part
				path = head.split(b' ', 2)[1].decode('latin-1')
				if not path.startswith(self.name):
					connection.sendall(b'HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
					return
				if path.endswith('&' + CHECK):
					answer, first = _Answer(self.name.encode()), True
				else:
					answer, first = self._answer(path)
					made = answer if first else None
				connection.settimeout(30)
				connection.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: audio/x-mpegurl\r\nContent-Length: %d\r\nConnection: close\r\n'
				                   b'Accept-Ranges: none\r\n\r\n' % len(answer.text) + (b'' if head.startswith(b'HEAD') else answer.text))
				if not first:
					answer.read.set()
			except (OSError, IndexError):
				pass
		if made:
			self._after(made)

	def _answer(self, path):
		"""The answer to a request, and whether it was made for this one: the second time Kodi asks it gets the same."""
		with self.lock:
			now = time.monotonic()
			for old in [p for p, a in self.answers.items() if a.ready.is_set() and now - a.at > KEEP]:
				del self.answers[old]
			answer = self.answers.pop(path, None)
			first = answer is None
			if first:
				answer = self.answers[path] = _Answer()
		if first:
			try:
				answer.page = pages.page(dict(parse_qsl(path.partition('?')[2])))
				answer.text = playlist(answer.page.cards).encode('utf-8')
			except Exception as e:  # pages.page says what goes wrong itself: this is a bug
				log('%s: %s' % (path.partition('&')[2], e), xbmc.LOGERROR)
				answer.page, answer.text = pages.Page(), playlist(()).encode()
			answer.at = time.monotonic()
			answer.ready.set()
		answer.ready.wait(60)
		return answer, first

	def _after(self, answer):
		"""What is left to do once Kodi has the cards, in the thread that made them."""
		page, waits = answer.page, nav.waiting()
		if not page.gone and not page.ahead and not waits:
			return
		answer.read.wait(KEEP)
		if waits:
			nav.settle(self.stopped.wait, 1)
		if page.gone and not self.stopped.wait(CLOSED if page.cards else 0.15):
			page.gone()
		if page.ahead and not self.stopped.is_set():
			page.ahead()


class Listener(threading.Thread):
	"""Does the actions the skin sends. Kodi hands notifications at once to whoever is connected to its remote control server (JSON-RPC
	over TCP, this machine only; Settings > Services > Control), but to a script's Monitor only when that looks, every 0.1 s: so the
	first where it is there, else the second. The pages' history (INLINE) is kept in the order the actions come, here; the rest run each
	in a thread of its own, as they ask, wait or fetch."""
	INLINE = ('nav_push', 'nav_snap', 'nav_back')
	METHOD = 'Other.do.'
	AGAIN = (2, 5, 10, 30, 60)  # seconds in which the server is looked for again, the last for good: it can start after this service
	HERE = 'lumen.here'  # Home property only this Kodi has: another one, or another program, may be at the server's port

	def __init__(self):
		super().__init__(name='lumen-actions', daemon=True)
		self.stopped, self.home = threading.Event(), xbmcgui.Window(10000)
		self.link, self.other = None, False  # the connection to the server; something else is at its port
		self.mark = os.urandom(4).hex()  # DO while this one listens

	def _listens(self, on):
		"""Tell the skin. A listener can end after the next one began (the service starts again on new code): what that one said stays."""
		if on:
			self.home.setProperty(DO, self.mark)
		elif self.home.getProperty(DO) == self.mark:
			self.home.clearProperty(DO)

	def stop(self):
		self.stopped.set()
		self._listens(False)
		link = self.link
		if link:
			try:
				link.shutdown(socket.SHUT_RDWR)
			except OSError:
				pass

	def run(self):
		try:
			while not self.stopped.is_set():
				messages = self._connect() or self._look()
				if messages:
					self._listen(messages)
		finally:
			self._listens(False)

	def _listen(self, messages):
		"""What Kodi's server sends, until it closes."""
		self._listens(True)
		try:
			for message in messages:
				self._heard((message.get('params') or {}).get('sender'), message.get('method') or '')
		except (OSError, ValueError):
			pass
		self._listens(False)
		self.link = None

	def _look(self):
		"""What this Kodi's Monitor is told, until the server is there: then its messages (None: the service ends)."""
		listener = self

		class Monitor(xbmc.Monitor):  # Kodi calls it in the thread that made it, while that one waits
			def onNotification(self, sender, method, data):
				listener._heard(sender, method)
		monitor, again, messages = Monitor(), list(self.AGAIN), None
		self._listens(True)
		while not messages:
			until = time.monotonic() + (again.pop(0) if len(again) > 1 else again[0])
			while time.monotonic() < until:
				# long waits: each one ends in up to a millisecond of Kodi doing nothing else
				if monitor.waitForAbort(min(5, max(0.1, until - time.monotonic()))) or self.stopped.is_set():
					self.stopped.set()
					return None
			messages = None if self.other else self._connect()
		# both hear now: nothing new is sent while the Monitor does what it was told until here, and the server's copy of that goes
		self._listens(False)
		monitor.waitForAbort(0.3)
		self.link.settimeout(0.01)
		try:
			while self.link.recv(65536):
				pass
		except OSError:
			pass
		self.link.settimeout(None)
		return _messages(self.link)  # not messages: it may hold what came along with the server's answer

	def _connect(self):
		"""The messages of this Kodi's remote control server; None when it isn't there."""
		try:
			link = socket.create_connection(('127.0.0.1', _port()), 1)
		except OSError:  # remote control is off, or Kodi hasn't started it yet
			return None
		token = os.urandom(8).hex()
		self.home.setProperty(self.HERE, token)
		try:
			link.settimeout(2)
			for n, (method, params) in enumerate((
					('JSONRPC.SetConfiguration', {'notifications': dict({k: False for k in (
						'Player', 'Playlist', 'GUI', 'System', 'VideoLibrary', 'AudioLibrary', 'Application', 'Input', 'PVR')}, Other=True)}),
					('XBMC.GetInfoLabels', {'labels': ['Window(Home).Property(%s)' % self.HERE]}))):
				link.sendall(json.dumps({'jsonrpc': '2.0', 'id': n, 'method': method, 'params': params}).encode())
			messages, until = _messages(link), time.monotonic() + 3
			for message in messages:
				if time.monotonic() > until:
					break
				if message.get('id') == 1:
					if token not in json.dumps(message.get('result')):
						break
					link.settimeout(None)
					self.link = link
					return messages
		except (OSError, ValueError):
			pass
		finally:
			self.home.clearProperty(self.HERE)
			if self.link is not link:
				link.close()
		self.other = True
		return None

	def _heard(self, sender, method):
		if sender != 'plugin.video.lumen' or not method.startswith(self.METHOD):
			return
		if self.stopped.is_set() and self.home.getProperty(DO):  # the next one hears it too
			return
		params = dict(parse_qsl(method[len(self.METHOD):]))
		name = params.get('action')
		if name not in actions.ACTIONS:
			log('no action %s' % params, xbmc.LOGWARNING)
		elif name in self.INLINE:
			_try(name, lambda: actions.run(params, later=lambda left: _thread(name, left)))
		else:
			_thread(name, lambda: actions.run(params))


def _port():
	"""The port of Kodi's remote control server."""
	try:
		with open(xbmcvfs.translatePath('special://profile/advancedsettings.xml'), encoding='utf-8') as f:
			return int(re.search(r'<tcpport>\s*(\d+)', f.read()).group(1))
	except (OSError, AttributeError, ValueError):
		return 9090


def _messages(link):
	"""The JSON objects that come through a connection, one after the other. ValueError: it isn't JSON."""
	decoder, chars, text = json.JSONDecoder(), codecs.getincrementaldecoder('utf-8')('replace'), ''
	while True:
		data = link.recv(65536)
		if not data:
			return
		text = (text + chars.decode(data)).lstrip()
		while text:
			if text[0] != '{' or len(text) > 4000000:
				raise ValueError('not Kodi')
			try:
				message, end = decoder.raw_decode(text)
			except ValueError:  # the rest of it is on its way
				break
			text = text[end:].lstrip()
			yield message


def _thread(name, work):
	threading.Thread(target=_try, args=(name, work), name='lumen-' + name, daemon=True).start()


def _try(name, work):
	try:
		work()
	except Exception:
		import traceback
		log('%s failed: %s' % (name, traceback.format_exc()), xbmc.LOGERROR)


_lane = _listener = None


def start():
	"""The service: answer the skin from now on."""
	global _lane, _listener
	_listener = Listener()
	_listener.start()
	try:
		_lane = Lane()
	except OSError as e:
		log('no address for the lists: %s' % e, xbmc.LOGWARNING)
		xbmcgui.Window(10000).clearProperty(LANE)  # the last service's, if it is still there
	else:
		threading.Thread(target=_lane.check, name='lumen-lane-check', daemon=True).start()


def offer():
	"""Give the skin the lists' address, or take it back, as Long press a title is set now (Lane.check; the service, every loop, and
	when the setting changes)."""
	lane = _lane
	if not lane or lane.read is None:
		return
	address = lane.address if lane.read and not rowfiles.plain() else ''
	home = xbmcgui.Window(10000)
	if home.getProperty(LANE) != address:
		home.setProperty(LANE, address)


def stop(closing):
	"""The service ends. closing: Kodi closes, or the add-on is about to be updated: the address stays, as its lists would all
	start plugin calls, and the next service brings its own."""
	global _lane, _listener
	if _listener:
		_listener.stop()
	if _lane:
		_lane.stop()
		if not closing:
			xbmcgui.Window(10000).clearProperty(LANE)
	_lane = _listener = None
