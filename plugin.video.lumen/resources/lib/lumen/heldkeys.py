"""Tells a held OK or Back from a second press, on the CoreELEC box.

Lumen's keymap has both keys work as they go down (longpress.py). While they stay down they repeat, and Kodi takes a repeat for a
held key, which does nothing more there, once 250 ms have gone by since it saw the key go down. It sees that up to 40 ms late, as it
sleeps while nothing moves. An infrared remote repeats after 500 ms, but most Bluetooth and USB ones after 250: with those about
half of the presses that long counted two or three times, and Back went two pages back (tools/bench_box.py counts them: keys, twice).

Kodi tells nobody when a key is let go; the kernel does. On the box Kodi may read the input devices, so this thread waits for those
two keys, and no others (EVIOCSMASK), on the devices that repeat before SOON. While one has been down for longer than HELD, and a
moment after (AFTER), Home property lumen.held names it. The box's keymap sends OK and Back by way of two windows of the skin's
(Custom_1161, Custom_1162: tools/build_pages.py), which do nothing while it does. Without this thread a long press can count twice
again, no more than that.
"""
import array
import fcntl
import glob
import os
import select
import struct
import threading
import time

import xbmc
import xbmcgui

FOLDER = '/dev/input'
KEYS = {28: 'ok', 96: 'ok', 352: 'ok', 353: 'ok', 1: 'back', 158: 'back'}  # enter, the keypad's, ok, select; escape, back
HELD = 0.15  # seconds; a repeat comes 0.25 after the press at the soonest
AFTER = 0.1  # Kodi may take the last repeat only after the key is up: up to 40 ms, or as long as it draws
SOON = 300  # ms: Kodi's 250, the 40 it may be late, and some more
LOOK = 2  # seconds between looks for new devices: a Bluetooth remote that slept comes back as a new one
PROPERTY = 'lumen.held'
EVENT = struct.Struct('@llHHi')  # time (two numbers), type, code, value: 1 down, 0 up, 2 a repeat
EV_KEY = 1
EVIOCGREP, EVIOCGBIT_KEY, EVIOCSMASK = 0x80084503, 0x80604521, 0x40104593  # linux/input.h: the repeat's delay and rate, the keys it has, the events wanted


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] held keys: %s' % msg, level)


def _only(fd, kind, bits):
	"""Only these events of a kind reach this reader; kind 0: only these kinds. The kernel wants whole words: 8 bytes, or more of them."""
	codes = array.array('B', bits)
	fcntl.ioctl(fd, EVIOCSMASK, struct.pack('@IIQ', kind, len(codes), codes.buffer_info()[0]))


def _early(fd):
	"""The device has an OK or a Back, and repeats it before Kodi can tell."""
	try:
		delay = struct.unpack('@II', fcntl.ioctl(fd, EVIOCGREP, bytes(8)))[0]
	except OSError:  # it repeats nothing itself: Kodi then waits 400 ms
		return False
	has = fcntl.ioctl(fd, EVIOCGBIT_KEY, bytes(96))
	return delay < SOON and any(has[code >> 3] >> (code & 7) & 1 for code in KEYS)


def _open(path):
	"""The device, ready to wait for its OK and Back; None if there is no need."""
	fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
	if not _early(fd):
		os.close(fd)
		return None
	keys = bytearray(96)
	for code in KEYS:
		keys[code >> 3] |= 1 << (code & 7)
	try:
		_only(fd, EV_KEY, keys)
		_only(fd, 0, (1 << EV_KEY, 0, 0, 0, 0, 0, 0, 0))
	except OSError as e:  # the arrows wake the thread too, no more than that
		log('every key read: %s' % e, xbmc.LOGWARNING)
	return fd


class Watcher(threading.Thread):
	def __init__(self):
		super().__init__(name='lumen-held-keys', daemon=True)
		self.home = xbmcgui.Window(10000)
		self.home.clearProperty(PROPERTY)
		self.told = ''
		self.devices = {}  # open file: its path
		self.changed = None  # when the folder last changed
		self.poll = select.poll()
		self.end = os.pipe()
		self.poll.register(self.end[0], select.POLLIN)
		self.start()

	def stop(self):
		os.write(self.end[1], b'.')
		self.join(2)

	def run(self):
		try:
			self._watch()
		except Exception as e:
			log('no longer watched: %s' % e, xbmc.LOGWARNING)
		finally:
			self._tell('')
			for fd in (*self.devices, *self.end):
				os.close(fd)

	def _tell(self, name):
		if name != self.told:
			self.told = name
			if name:
				self.home.setProperty(PROPERTY, name)
			else:
				self.home.clearProperty(PROPERTY)

	def _look(self):
		changed = os.stat(FOLDER).st_mtime_ns
		if changed == self.changed:
			return
		self.changed = changed
		for path in sorted(glob.glob(FOLDER + '/event*')):
			if path in self.devices.values():
				continue
			try:
				fd = _open(path)
			except OSError:  # gone again
				continue
			if fd is not None:
				self.devices[fd] = path
				self.poll.register(fd, select.POLLIN)
				log('watching OK and Back on %s, which repeats early' % path)

	def _read(self, fd):
		"""The keys that went down or up on a device; None once it has gone."""
		try:
			return [(KEYS[code], value) for _, _, kind, code, value in EVENT.iter_unpack(os.read(fd, 64 * EVENT.size))
			        if kind == EV_KEY and code in KEYS and value != 2]
		except BlockingIOError:
			return []
		except OSError:
			self.poll.unregister(fd)
			os.close(fd)
			del self.devices[fd]
			return None

	def _watch(self):
		then, due, look = '', None, 0  # what to tell next, and when; the next look for devices
		while True:
			if time.monotonic() >= look:
				self._look()
				look = time.monotonic() + LOOK
			wait = min(look, due or look) - time.monotonic()
			for fd, _ in self.poll.poll(max(0, wait) * 1000):
				if fd == self.end[0]:
					return
				keys = self._read(fd)
				for name, value in [('', 0)] if keys is None else keys:
					if value:
						self._tell('')
						then, due = name, time.monotonic() + HELD
					else:
						then, due = '', time.monotonic() + AFTER if self.told else None
			if due and time.monotonic() >= due:
				self._tell(then)
				due = None
