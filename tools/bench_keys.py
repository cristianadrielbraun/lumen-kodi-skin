"""Real key presses for the benchmarks (bench_box.py keys): the way of a remote's key into Kodi, through its keymap, which JSON-RPC
and builtins go around. On the box a keyboard made up through /dev/uinput; here the test Kodi's own X display
(LUMEN_BENCH_DISPLAY, tools/bench_local.py), so that nothing reaches your desktop."""
import ctypes
import fcntl
import os
import struct
import time

KEYS = {'ok': (28, 0xff0d), 'back': (158, 0x1008ff26), 'menu': (46, 0x63)}  # Linux key code, X key symbol; menu: the letter c, which is the same to Kodi


class Uinput:
	"""A keyboard of its own on the box. Kodi takes a moment to find it."""
	EV_KEY, EV_REP, SET_EV, SET_KEY, CREATE, DESTROY = 0x01, 0x14, 0x40045564, 0x40045565, 0x5501, 0x5502

	def __init__(self):
		self.fd = os.open('/dev/uinput', os.O_WRONLY | os.O_NONBLOCK)
		for kind in (self.EV_KEY, self.EV_REP):
			fcntl.ioctl(self.fd, self.SET_EV, kind)
		for code, _ in KEYS.values():
			fcntl.ioctl(self.fd, self.SET_KEY, code)
		os.write(self.fd, struct.pack('80s4HI1024x', b'lumen-bench', 3, 1, 1, 1, 0))  # struct uinput_user_dev
		fcntl.ioctl(self.fd, self.CREATE)
		time.sleep(2)

	def event(self, name, down):
		now = (0, 0)  # the kernel puts the time in
		os.write(self.fd, struct.pack('@LLHHi', *now, self.EV_KEY, KEYS[name][0], int(down)) + struct.pack('@LLHHi', *now, 0, 0, 0))

	def close(self):
		fcntl.ioctl(self.fd, self.DESTROY)
		os.close(self.fd)


class X:
	def __init__(self, display):
		self.x, self.test = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libXtst.so.6')
		self.x.XOpenDisplay.restype, self.x.XOpenDisplay.argtypes = ctypes.c_void_p, [ctypes.c_char_p]
		self.x.XKeysymToKeycode.restype, self.x.XKeysymToKeycode.argtypes = ctypes.c_ubyte, [ctypes.c_void_p, ctypes.c_ulong]
		self.x.XFlush.argtypes = self.x.XCloseDisplay.argtypes = [ctypes.c_void_p]
		self.test.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
		self.x.XInitThreads()
		self.display = self.x.XOpenDisplay(display.encode())
		if not self.display:
			raise OSError('no X display %s' % display)

	def event(self, name, down):
		self.test.XTestFakeKeyEvent(self.display, self.x.XKeysymToKeycode(self.display, KEYS[name][1]), int(down), 0)
		self.x.XFlush(self.display)

	def close(self):
		self.x.XCloseDisplay(self.display)


def keyboard():
	"""The keyboard to use, None where there is none: event(name, down), close()."""
	display = os.environ.get('LUMEN_BENCH_DISPLAY')
	try:
		if display:
			return X(display)
		return None if os.environ.get('LUMEN_BENCH_PID') else Uinput()  # a test Kodi without its display: never on this machine's desktop
	except OSError:
		return None
