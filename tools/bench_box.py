"""Runs ON the box (tools/bench.py copies it to /storage/.lumen/ and starts it), or here against a test Kodi
(tools/bench_local.py, which sets the LUMEN_BENCH_* variables below): drives Kodi through fixed scenarios
and measures, every SAMPLE seconds, Kodi's CPU (the whole process and its main thread, the one that draws the screen),
its memory (RSS) and the system's available memory, and the frame rate Kodi reports (System.FPS). Prints one JSON
object: {scenario: [one result per round]}.

    python3 bench_box.py [--rounds N] [--only a,b] [--starts N]

Before the first round each scenario runs once unmeasured, so artwork is in Kodi's cache and Python files compiled.
Find sources ahead is switched off for the run (opening an info page would start a POV search) and put back after.
"""
import argparse
import base64
import html
import json
import mmap
import os
import re
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request

import bench_keys

SAMPLE = 0.5
HZ = os.sysconf('SC_CLK_TCK')
HERE = os.path.dirname(os.path.abspath(__file__))
AHEAD_STATE = os.path.join(os.environ.get('LUMEN_BENCH_USERDATA', HERE), 'bench-ahead-state')  # Find sources ahead before the run: on | off
ROW = 1102  # Home, Movies: the first poster row (1101 is Continue Watching, hidden when empty)

USERDATA = os.environ.get('LUMEN_BENCH_USERDATA', '/storage/.kodi/userdata')
PORT = int(os.environ.get('LUMEN_BENCH_PORT', 8080))  # Kodi's web server
EVENTS = int(os.environ.get('LUMEN_BENCH_EVENTS', 9777))  # Kodi's event server
_g = open(os.path.join(USERDATA, 'guisettings.xml')).read()
_val = lambda k, d='': (re.search(r'id="%s"[^>]*>([^<]*)' % k, _g) or [None, d])[1]
AUTH = base64.b64encode(('%s:%s' % (_val('services.webserverusername', 'kodi'), _val('services.webserverpassword'))).encode()).decode()


def rpc(method, **params):
	body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}).encode()
	req = urllib.request.Request('http://127.0.0.1:%d/jsonrpc' % PORT, body, {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
	out = json.load(urllib.request.urlopen(req, timeout=60))
	if 'error' in out:
		raise RuntimeError('%s: %s' % (method, out['error']))
	return out['result']


def builtin(cmd):
	"""What kodi-send -a does (one event server packet), without starting a Python for it. The last number says who sends:
	always the same, as Kodi takes 20 senders at most."""
	payload = b'\x01' + cmd.encode() + b'\0'
	head = b'XBMC\x02\x00' + struct.pack('!HIIHI', 0x0A, 1, 1, len(payload), os.getpid()) + b'\0' * 10
	with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
		s.sendto(head + payload, ('127.0.0.1', EVENTS))
	time.sleep(0.05)


def label(info):
	return rpc('XBMC.GetInfoLabels', labels=[info])[info]


def cond(c):
	return rpc('XBMC.GetInfoBooleans', booleans=[c])[c]


def wait_for(c, timeout=15, step=0.05):
	"""Seconds until condition c holds (None: it didn't within timeout)."""
	start = time.time()
	while time.time() - start < timeout:
		if cond(c):
			return round(time.time() - start, 3)
		time.sleep(step)
	return None


def key(action, n=1, gap=0.15):
	for _ in range(n):
		rpc('Input.' + action)
		time.sleep(gap)


def kodi_pid():
	if os.environ.get('LUMEN_BENCH_PID'):
		return int(os.environ['LUMEN_BENCH_PID'])
	return int(subprocess.check_output(['pidof', 'kodi.bin']).split()[0])


def ticks(path):
	f = open(path).read().rsplit(')', 1)[1].split()
	return int(f[11]) + int(f[12])  # utime + stime (fields 14 and 15)


def main_ns(pid):
	"""CPU time of Kodi's main thread in ns (schedstat; ticks where the kernel has none: 10 ms steps)."""
	try:
		return int(open('/proc/%d/task/%d/schedstat' % (pid, pid)).read().split()[0])
	except (OSError, ValueError, IndexError):
		return ticks('/proc/%d/task/%d/stat' % (pid, pid)) * 1000000000 // HZ


def meminfo():
	m = dict(re.findall(r'^(\w+):\s+(\d+)', open('/proc/meminfo').read(), re.M))
	return int(m['MemAvailable']) // 1024


def rss(pid):
	return int(re.search(r'VmRSS:\s+(\d+)', open('/proc/%d/status' % pid).read()).group(1)) // 1024


class Gl:
	"""What Kodi asked of the graphics driver, from the counter tools/bench_local.py loads into it (tools/bench_gl.c: the
	layout of the file). LUMEN_BENCH_GL names its file; without it (on the box) there are no such numbers."""
	RING, HEAD = 16384, ('frames', 'draws', 'binds', 'upload', 'pixels', 'pixel_frames', 'holds', 'held')
	SPEED = float(os.environ.get('LUMEN_BENCH_SPEED', 1))  # how many times longer the box takes for the same work

	def __init__(self):
		path = os.environ.get('LUMEN_BENCH_GL')
		self.map = mmap.mmap(os.open(path, os.O_RDONLY), 0, prot=mmap.PROT_READ) if path else None

	def read(self):
		return dict(zip(self.HEAD, struct.unpack_from('<%dQ' % len(self.HEAD), self.map))) if self.map else None

	def ring(self, which, first, last):
		at = 8 * (len(self.HEAD) + which * self.RING)
		return [struct.unpack_from('<Q', self.map, at + 8 * (n % self.RING))[0] for n in range(first, last)]

	def between(self, a, b):
		"""Per frame drawn from read() a to read() b: draws, binds, layers (how many times the average pixel of the screen
		was painted), upload (MB, in all), holds and held_ms (how often and how long scripts made it wait), and what each frame cost
		the main thread in CPU ms: the mean, the 95th percentile, the worst, and late (% of frames that would miss 1/60 s on the box).
		A page that opens is in it too, loaded in its first frame; the turns at rest before it are not."""
		n = b['frames'] - a['frames']
		out = {'frames': n, 'upload': round((b['upload'] - a['upload']) / 1e6, 1), 'holds': b['holds'] - a['holds'],
		       'held_ms': round((b['held'] - a['held']) / 1e6)}
		if n < 2:
			return out
		out.update(draws=round((b['draws'] - a['draws']) / n, 1), binds=round((b['binds'] - a['binds']) / n, 1))
		if b['pixel_frames'] > a['pixel_frames']:
			out['layers'] = round((b['pixels'] - a['pixels']) / (b['pixel_frames'] - a['pixel_frames']) / (1920 * 1080), 2)
		first = max(a['frames'], b['frames'] - self.RING + 8)
		cost = sorted((done - began) / 1e6 for done, began in zip(self.ring(1, first, b['frames']), self.ring(2, first, b['frames'])))
		if cost:
			out.update(frame_ms=round(sum(cost) / len(cost), 3), frame_p95=round(cost[int(len(cost) * .95)], 3), frame_max=round(cost[-1], 2),
			           late=round(100 * sum(c * self.SPEED > 1000 / 60 for c in cost) / len(cost), 1))
		return out


class Pythons(threading.Thread):
	"""Counts the Python interpreters Kodi starts: one per plugin call or script, each in a thread Kodi names for it. On the box
	each costs 0.3 s or more of a core before its first line runs."""
	NAME, EVERY = 'LanguageInvoker', 0.04

	def __init__(self, pid):
		super().__init__(daemon=True)
		self.folder, self.count, self.stop = '/proc/%d/task' % pid, 0, threading.Event()
		self.known = set(os.listdir(self.folder))

	def run(self):
		while not self.stop.wait(self.EVERY):
			for task in set(os.listdir(self.folder)) - self.known:
				try:
					name = open('%s/%s/comm' % (self.folder, task)).read().strip()
				except OSError:
					continue
				if name != 'kodi.bin':  # not named yet: looked at again the next time
					self.known.add(task)
				self.count += name == self.NAME


class Sampler(threading.Thread):
	def __init__(self, pid):
		super().__init__(daemon=True)
		self.pid, self.rows, self.stop = pid, [], threading.Event()

	def run(self):
		proc, main = '/proc/%d/stat' % self.pid, '/proc/%d/task/%d/stat' % (self.pid, self.pid)
		t0, p0, m0 = time.time(), ticks(proc), ticks(main)
		while not self.stop.wait(SAMPLE):
			t1, p1, m1 = time.time(), ticks(proc), ticks(main)
			try:
				fps = float(label('System.FPS') or 0)
			except (ValueError, RuntimeError):
				fps = None
			dt = t1 - t0
			self.rows.append({'cpu': (p1 - p0) / HZ / dt * 100, 'gui': (m1 - m0) / HZ / dt * 100, 'fps': fps,
			                  'rss': rss(self.pid), 'avail': meminfo()})
			t0, p0, m0 = t1, p1, m1


def stats(rows):
	def avg(k):
		v = [r[k] for r in rows if r[k] is not None]
		return round(sum(v) / len(v), 1) if v else None

	def pick(k, f):
		v = [r[k] for r in rows if r[k] is not None]
		return round(f(v), 1) if v else None
	return {'cpu': avg('cpu'), 'cpu_max': pick('cpu', max), 'gui': avg('gui'), 'gui_max': pick('gui', max),
	        'fps': avg('fps'), 'fps_min': pick('fps', min), 'rss': pick('rss', max), 'avail_min': pick('avail', min),
	        'samples': len(rows)}


def measure(pid, body):
	"""Runs body() while sampling; returns the stats plus what body returned (timings)."""
	s, pythons = Sampler(pid), Pythons(pid)
	proc, gl = '/proc/%d/stat' % pid, Gl()
	g0, t0, p0, m0 = gl.read(), time.time(), ticks(proc), main_ns(pid)
	s.start()
	pythons.start()
	try:
		extra = body() or {}
	finally:
		took, p1, m1, g1 = time.time() - t0, ticks(proc), main_ns(pid), gl.read()
		s.stop.set()
		pythons.stop.set()
		s.join()
		pythons.join()
	out = dict(stats(s.rows), cpu_s=round((p1 - p0) / HZ, 2), gui_s=round((m1 - m0) / 1e9, 3), pythons=pythons.count, **extra)
	if g0:
		out.update(gl.between(g0, g1), fps=round((g1['frames'] - g0['frames']) / took, 1))
		out.pop('fps_min')  # System.FPS: it keeps its last value while nothing is drawn
	elif out.get('fps'):  # what one drawn frame costs the main thread: the number that decides whether a slow box keeps up
		out['frame_ms'] = round((m1 - m0) / 1e6 / (out['fps'] * took), 2)
	return out


SETTLE = float(os.environ.get('LUMEN_BENCH_SETTLE', 25))


def settle(pid, limit=SETTLE, quiet=15):
	"""Wait (up to limit seconds) until Kodi has used under quiet % of a core for 3 s: rows refreshing, artwork
	loading, a previous scenario's leftovers."""
	proc, calm, start = '/proc/%d/stat' % pid, 0, time.time()
	while time.time() - start < limit and calm < 3:
		a = ticks(proc)
		time.sleep(1)
		calm = calm + 1 if (ticks(proc) - a) / HZ * 100 < quiet else 0


def home(pid):
	if not cond('Window.IsActive(Home)'):
		builtin('Dialog.Close(all,true)')
		builtin('ActivateWindow(Home)')
		wait_for('Window.IsActive(Home)')
	builtin('SetFocus(9002)')  # the Movies tab
	time.sleep(1)
	settle(pid)


# ---- scenarios: each returns the stats while it runs ----------------------------------------------------------

def home_idle(pid):
	"""Home on the Movies tab, nothing pressed: the idle cost of the screen (the featured row scrolls itself)."""
	home(pid)
	return measure(pid, lambda: time.sleep(15))


def home_scroll(pid):
	"""Across the first poster row and back, then down the rows, a few titles into each."""
	home(pid)
	builtin('SetFocus(%d)' % ROW)
	time.sleep(1.5)

	def body():
		key('Right', 20)
		key('Left', 20)
		for _ in range(4):
			key('Down', 1, 0.5)
			key('Right', 5)
		return {'focused_row': label('System.CurrentControlId')}
	return measure(pid, body)


def home_open(pid):
	"""Back to Home from Settings: how long until Home and its first poster row are showing."""
	home(pid)
	builtin('ActivateWindow(settings)')
	wait_for('Window.IsActive(settings)')
	time.sleep(2)
	settle(pid)

	def body():
		builtin('ActivateWindow(Home)')
		out = {'t_window': wait_for('Window.IsActive(Home)'),
		       't_row': wait_for('Integer.IsGreater(Container(%d).NumItems,0)' % ROW)}
		time.sleep(5)
		return out
	return measure(pid, body)


def kodi_pages(pid):
	"""Kodi's own pages: its settings from Home (t_window), a section of them (t_page2), back at the settings (t_back) and on Home
	with its first poster row (t_row). The medians of three."""
	home(pid)
	settle(pid)
	times = {'t_window': [], 't_page2': [], 't_back': [], 't_row': []}

	def body():
		for _ in range(3):
			for name, go, there in (('t_window', 'ActivateWindow(settings)', 'Window.IsActive(settings)'),
			                        ('t_page2', 'ActivateWindow(interfacesettings)', 'Window.IsActive(interfacesettings)'),
			                        ('t_back', 'Action(Back)', 'Window.IsActive(settings)'),
			                        ('t_row', 'ActivateWindow(Home)', 'Window.IsActive(Home) + Integer.IsGreater(Container(%d).NumItems,0)' % ROW)):
				builtin(go)
				times[name].append(wait_for(there, step=0.01))
				time.sleep(0.8)
		return {name: middle(t) for name, t in times.items()}
	return measure(pid, body)


def settings_scroll(pid):
	"""Along the posters of Kodi's settings and down its rows, as fast as someone looking for one."""
	home(pid)
	settle(pid)
	builtin('ActivateWindow(settings)')
	wait_for('Window.IsActive(settings)')
	builtin('SetFocus(9001,0,absolute)')
	time.sleep(1.5)

	def body():
		for down in ('Down', 'Down', None):
			key('Right', 4, 0.3)
			key('Left', 4, 0.3)
			if down:
				key(down, 1, 0.6)
		key('Up', 2, 0.6)
	return measure(pid, body)


def settings_open(pid):
	"""Into sections of the settings from their posters with OK, down two rows, and back: what moves between the two pages."""
	home(pid)
	settle(pid)
	builtin('ActivateWindow(settings)')
	wait_for('Window.IsActive(settings)')

	def body():
		for row, place in ((9002, 2), (9002, 4), (9001, 3), (9003, 0)):  # Interface, Services, Lumen's Playback, Add-ons
			builtin('SetFocus(%d,%d,absolute)' % (row, place))
			time.sleep(0.8)
			key('Select', 1, 1.0)
			key('Down', 2, 0.3)
			key('Back', 1, 1.0)
	return measure(pid, body)


def home_settings(pid):
	"""From Home to the settings by its gear menu, and back: what moves between the two pages."""
	home(pid)
	settle(pid)

	def body():
		for _ in range(4):
			builtin('SetFocus(9010)')
			time.sleep(0.5)
			key('Select', 2, 0.8)  # the menu, its first row
			time.sleep(0.4)
			key('Back', 1, 1.2)
	return measure(pid, body)


def rows_scroll(pid):
	"""Down the rows of a settings page and back up, and the same in the gear menu: the light that goes from row to row."""
	home(pid)
	settle(pid)
	builtin('ActivateWindow(interfacesettings)')
	wait_for('Window.IsActive(interfacesettings)')
	time.sleep(1.5)

	def body():
		for _ in range(2):
			key('Down', 5, 0.25)
			key('Up', 5, 0.25)
		builtin('ActivateWindow(1103)')
		wait_for('Window.IsActive(1103)')
		for _ in range(3):
			key('Down', 3, 0.25)
			key('Up', 3, 0.25)
		builtin('Dialog.Close(1103,true)')
	return measure(pid, body)


def info_page(pid):
	"""A title's page from the first poster row: until the window shows, until its data is in, then 4 s on it."""
	home(pid)
	builtin('SetFocus(%d)' % ROW)
	time.sleep(1.5)
	title = label('Container(%d).ListItem.Label' % ROW)

	def body():
		key('Select', 1, 0)
		page = 'Window.IsActive(1150) | Window.IsActive(1154)'
		out = {'title': title, 't_window': wait_for(page)}
		prefix = 'lumen.show' if cond('Window.IsActive(1150)') else 'lumen.movie'
		tmdb = label('Window(Home).Property(%s.id)' % prefix)
		out['t_data'] = wait_for('String.IsEqual(Window(Home).Property(%s.loaded),%s)' % (prefix, tmdb)) if tmdb else None
		time.sleep(4)
		return out
	result = measure(pid, body)
	key('Back', 1, 1)
	return result


def middle(times):
	"""The median of what wait_for gave; None when one of them never came."""
	return None if not times or None in times else round(sorted(times)[len(times) // 2], 3)


def filled(page, about):
	"""Seconds until a page of Lumen's says its data is in: its property page is what the page is about."""
	page, about = ('Window(Home).Property(%s)' % p for p in (page, about))
	return wait_for('!String.IsEmpty(%s) + String.IsEqual(%s,%s)' % (page, page, about), step=0.01)


def title_pages(pid):
	"""The pages of five titles of the first poster row, one after the other: until each shows (t_window), until its data is in
	(t_data), 2 s on it, and back on Home (t_back). The medians."""
	home(pid)
	builtin('SetFocus(%d,1,absolute)' % ROW)
	time.sleep(1.5)
	settle(pid)
	shown, loaded, back = [], [], []

	def body():
		for _ in range(5):
			key('Right', 1, 0.8)
			key('Select', 1, 0)
			shown.append(wait_for('Window.IsActive(1154)', step=0.01))
			loaded.append(filled('lumen.movie.loaded', 'lumen.movie.id'))
			time.sleep(2)
			key('Back', 1, 0)
			back.append(wait_for('Window.IsActive(Home)', step=0.01))
			time.sleep(1.2)
		return {'t_window': middle(shown), 't_data': middle(loaded), 't_back': middle(back)}
	return measure(pid, body)


def show_page(pid):
	"""A show's page from the TV tab: until it shows (t_window), its seasons (t_data) and its episodes (t_episodes) are in; along
	the episodes; one episode's page, until its data is in (t_page2); and back to Home."""
	home(pid)
	builtin('SetFocus(9003)')
	time.sleep(2)
	builtin('SetFocus(1202,2,absolute)')
	time.sleep(1.5)
	settle(pid)

	def body():
		key('Select', 1, 0)
		out = {'t_window': wait_for('Window.IsActive(1150)', step=0.01), 't_data': filled('lumen.show.loaded', 'lumen.show.id'),
		       't_episodes': filled('lumen.show.eps_id', 'lumen.show.id')}
		time.sleep(1.5)
		builtin('SetFocus(1152)')
		time.sleep(0.5)
		key('Right', 5, 0.2)
		key('Left', 4, 0.2)
		key('Select', 1, 0)
		if wait_for('Window.IsActive(1155)', step=0.01) is not None:
			out['t_page2'] = filled('lumen.ep.loaded', 'lumen.ep.key')
			time.sleep(2)
			key('Back', 1, 1.2)
		return out
	result = measure(pid, body)
	key('Back', 1, 1)
	return result


def full_list(pid):
	"""See all, at the end of the first poster row: until the page shows (t_window) and its titles are in (t_data), then along them
	and back."""
	home(pid)
	builtin('SetFocus(%d,40,absolute)' % ROW)
	time.sleep(1.5)
	settle(pid)

	def body():
		key('Select', 1, 0)
		out = {'t_window': wait_for('Window.IsActive(1153)', step=0.01), 't_data': wait_for('Integer.IsGreater(Container(1170).NumItems,1)', step=0.01)}
		time.sleep(1.5)
		key('Right', 20)
		key('Left', 20)
		return out
	result = measure(pid, body)
	key('Back', 1, 1)
	return result


def long_press():
	"""The builtin that Lumen's keymap has for OK held on a card of Home (lumen/longpress.py); on the box the card itself finds out, and does what this one does."""
	with open(os.path.join(USERDATA, 'keymaps', 'lumen_longpress.xml'), encoding='utf-8') as f:
		held = html.unescape(re.search(r'<return mod="longpress">(.*?)</return>', f.read())[1])
	return 'ActivateWindow(1160)' if held == 'noop' else held


def menus(pid):
	"""The menus: a card's (a long press), the gear's, and Lumen settings, down its list and back: until each shows (t_window,
	t_page2, t_data: the medians)."""
	home(pid)
	builtin('SetFocus(%d,3,absolute)' % ROW)
	time.sleep(1.5)
	settle(pid)
	card, gear, held = [], [], long_press()

	def body():
		for _ in range(3):
			builtin(held)
			card.append(wait_for('Window.IsActive(1156)', step=0.01))
			key('Down', 3)
			key('Back', 1, 1.5)  # a long press in the first second after a dialog closed counts for the dialog (Custom_1160)
		for _ in range(3):
			builtin('ActivateWindow(1103)')
			gear.append(wait_for('Window.IsActive(1103)', step=0.01))
			key('Down', 3)
			key('Back', 1, 0.8)
		builtin('SetProperty(lumen.settings,playback,home)')  # its poster on the first page of Settings (tools/build_settings.py)
		builtin('ActivateWindow(SkinSettings)')
		settings = wait_for('Window.IsActive(SkinSettings)', step=0.01)
		time.sleep(0.8)
		key('Right', 2, 0.3)
		key('Left', 2, 0.3)
		key('Down', 9, 0.3)
		return {'t_window': middle(card), 't_page2': middle(gear), 't_data': settings}
	result = measure(pid, body)
	builtin('ActivateWindow(Home)')
	time.sleep(1)
	return result


def back_twice(board, n):
	"""Back held a little too long on a person's page over a film's: it went past the film's."""
	if not cond('Window.IsActive(1154)'):
		builtin('ActivateWindow(Home)')
		time.sleep(1)
		builtin('SetFocus(%d,1,absolute)' % ROW)
		time.sleep(1)
		key('Select', 1, 1.5)
	builtin('SetFocus(1181,1,absolute)')
	time.sleep(1)
	key('Select', 1, 1.5 + n * 0.007)  # not always at the same point of Kodi's own rhythm
	board.event('back', True)
	time.sleep(0.27)
	board.event('back', False)
	time.sleep(0.8)
	return not cond('Window.IsActive(1154)')


def keys(pid):
	"""Real key presses, let go after 0.1 s as with a remote (bench_keys.py): how long from a key going down until a card's page is
	there (t_window), a person's from its cast (t_page2), Back is on the page before (t_back), the menu key has opened a card's
	menu (t_menu), OK has done what an item of the gear menu says (t_item), and until OK held has opened the card's menu
	(t_held). The medians of five. On the box, whose made-up keyboard repeats after 250 ms as most Bluetooth remotes do, also how
	many of eight Backs held for 0.27 s went two pages back (twice): none should (plugin.video.lumen lumen/heldkeys.py)."""
	board = bench_keys.keyboard()
	if not board:
		return {'error': 'no keyboard to press'}
	home(pid)
	took = {k: [] for k in ('t_window', 't_page2', 't_back', 't_menu', 't_item', 't_held')}

	def press(name, until, into, held=0.1):
		start, up = time.time(), threading.Timer(held, board.event, (name, False))
		board.event(name, True)
		up.start()
		while not cond(until) and time.time() - start < 5:
			time.sleep(0.004)
		seconds = time.time() - start
		took[into].append(round(seconds, 3) if seconds < 5 else None)
		up.join()
		time.sleep(1.2)

	def body():
		for n in range(5):
			builtin('SetFocus(%d,%d,absolute)' % (ROW, n + 1))
			time.sleep(1.5)
			press('menu', 'Window.IsActive(1156)', 't_menu')
			key('Back', 1, 1.5)
			press('ok', 'Window.IsActive(1156)', 't_held', held=1)
			key('Back', 1, 1.5)
			press('ok', 'Window.IsActive(1154)', 't_window')
			builtin('SetFocus(1181,1,absolute)')
			time.sleep(1)
			press('ok', 'Window.IsActive(1157)', 't_page2')
			press('back', 'Window.IsActive(1154)', 't_back')
			key('Back', 1, 1)
			builtin('ActivateWindow(1103)')
			time.sleep(1)
			builtin('SetFocus(3,0,absolute)')  # Settings (until skin 0.8.0: Lumen settings, the fourth)
			time.sleep(0.5)
			press('ok', 'Window.IsActive(Settings)', 't_item')
			builtin('ActivateWindow(Home)')
			time.sleep(1)
		result = {k: middle(v) for k, v in took.items()}
		if isinstance(board, bench_keys.Uinput):
			result['twice'] = sum(back_twice(board, n) for n in range(8))
		return result
	try:
		return measure(pid, body)
	finally:
		board.close()


DEEP = 10  # rows down for home_deep: past the first rows, still within any row set-up worth measuring


def home_deep(pid):
	"""DEEP rows down, then along that row and back: does Home get slower the further down you are? (Kodi processes
	every visible row of a page each frame, on screen or not.)"""
	home(pid)
	builtin('SetFocus(%d)' % ROW)
	time.sleep(1)
	key('Down', DEEP, 0.5)
	time.sleep(1)
	settle(pid)

	def body():
		key('Right', 12)
		key('Left', 12)
		time.sleep(0.5)
		return {'focused_row': label('System.CurrentControlId')}
	return measure(pid, body)


def key_delay(pid):
	"""How long a press takes to show in Kodi's state, along the first poster row: median and worst of 30."""
	home(pid)
	builtin('SetFocus(%d)' % ROW)
	time.sleep(1.5)
	item = 'Container(%d).CurrentItem' % ROW
	times = []

	def body():
		for n in range(30):
			before, start = label(item), time.time()
			rpc('Input.Right' if n % 20 < 10 else 'Input.Left')
			while label(item) == before and time.time() - start < 2:
				time.sleep(0.002)
			times.append(time.time() - start)
			time.sleep(0.05)
		times.sort()
		return {'key_median': round(times[len(times) // 2], 4), 'key_max': round(times[-1], 4)}
	return measure(pid, body)


def home_tabs(pid):
	"""Movies, TV shows and back, five times: a page change."""
	home(pid)

	def body():
		for _ in range(5):
			key('Right', 1, 0.6)
			key('Left', 1, 0.6)
	return measure(pid, body)


def pages_rest(pid):
	"""Lumen's pages and menus with nothing pressed: how much of the main thread each takes once it has been open for a while
	(rest_gui: their average, rest_max: the worst, in % of a core), and how many go on drawing though nothing changes (restless;
	local runs only). A page that rests leaves the processor to the video, and the box cool."""
	home(pid)
	gl, gui, restless, held = Gl(), {}, [], long_press()

	def rest(name):
		time.sleep(2.5)  # its data and pictures are in, and its plot does not scroll yet
		drawn, spent, start = gl.read(), main_ns(pid), time.time()
		time.sleep(1.5)
		gui[name] = round((main_ns(pid) - spent) / 1e7 / (time.time() - start), 1)
		if drawn and gl.read()['frames'] - drawn['frames'] > 5:
			restless.append(name)

	def opened(window, name):
		wait_for('Window.IsActive(%s)' % window)
		rest(name)

	def body():  # a key before each: a plot scrolls once none has been pressed for some seconds
		key('Down', 1, 0.6)
		key('Up', 1, 0.6)
		rest('Home')
		builtin('SetFocus(%d,2,absolute)' % ROW)
		key('Right')
		rest('Home, on a card')
		builtin(held)
		opened(1156, "a card's menu")
		key('Back', 1, 1.5)
		key('Select', 1, 0)
		opened(1154, 'a film')
		builtin('SetFocus(1181)')
		key('Right')
		rest('a film, its cast')
		key('Back', 1, 1.2)
		builtin('SetFocus(%d,40,absolute)' % ROW)
		time.sleep(1)
		key('Select', 1, 0)
		opened(1153, 'See all')
		key('Back', 1, 1.2)
		builtin('SetFocus(9003)')
		rest('Home, TV shows')
		builtin('SetFocus(1202,2,absolute)')
		time.sleep(1.5)
		key('Select', 1, 0)
		opened(1150, 'a show')
		builtin('SetFocus(1152)')
		key('Right')
		rest('a show, its episodes')
		key('Select', 1, 0)
		opened(1155, 'an episode')
		key('Back', 2, 1.2)
		for window, name in ((1103, 'the gear menu'), ('settings', "Kodi's settings"), ('SkinSettings', 'Lumen settings')):
			if window == 'SkinSettings':
				builtin('SetProperty(lumen.settings,general,home)')
			builtin('ActivateWindow(%s)' % window)
			opened(window, name)
			key('Back', 1, 1.2)
		return {'rest_gui': round(sum(gui.values()) / len(gui), 1), 'rest_max': max(gui.values()), 'rest_pages': gui,
		        **({'restless': len(restless), 'restless_pages': restless} if gl.read() else {})}
	return measure(pid, body)


def skin_reload(pid):
	"""ReloadSkin until Home's first poster row is back: reading every include and building Home (as at Kodi's start)."""
	home(pid)
	loading = 'Integer.IsGreater(Container(%d).NumItems,0)' % ROW

	def body():
		start = time.time()
		builtin('ReloadSkin()')
		while cond(loading) and time.time() - start < 3:
			time.sleep(0.01)
		wait_for('Window.IsActive(Home)')
		window = time.time() - start
		wait_for(loading, step=0.02)
		return {'t_window': round(window, 3), 't_row': round(time.time() - start, 3)}
	return measure(pid, body)


def source_list(pid):
	"""Lumen's source list with 120 made-up sources (bench_srclist.py; no search, no checks): until it shows (t_window) and its
	first row says what it is (t_data), down the list and back, and two of its filters, until their rows are there (t_filter)."""
	home(pid)
	rows, active = 'Container(3100).NumItems', 'Window.IsActive(script-lumen-sources.xml)'

	def filtered(chip):
		builtin('SetFocus(%d)' % chip)
		time.sleep(0.5)
		before, start = label(rows), time.time()
		key('Select', 1, 0)
		while label(rows) in (before, '0', '') and time.time() - start < 3:
			time.sleep(0.002)
		took = time.time() - start
		time.sleep(0.5)
		return took

	def body():
		builtin('RunScript(%s)' % os.path.join(HERE, 'bench_srclist.py'))
		out = {'t_window': wait_for(active, step=0.01), 't_data': wait_for('!String.IsEmpty(Container(3100).ListItemAbsolute(0).Property(tile_q))', step=0.01)}
		if None in out.values():
			return {'error': 'the source list did not open'}
		time.sleep(2)
		key('Down', 30, 0.12)
		key('Up', 30, 0.12)
		return dict(out, t_filter=round(max(filtered(3002), filtered(3001)), 3))
	result = measure(pid, body)
	key('Back', 1, 1)
	return result


def row_calls(pid):
	"""Home rows as Kodi fetches them: what each of the first poster rows loads, three times each. A plugin call before skin
	0.6.0 (Python), a file since (build_home.py slot())."""
	home(pid)
	paths = [label('Container(9900).ListItemAbsolute(%d).Property(path)' % (2 * n - 2)) or label('Window(Home).Property(lumen.movie.%d.path)' % n) for n in range(2, 6)]
	paths = [p for p in paths if p]
	times = []

	def body():
		for p in paths:
			for _ in range(3):
				start = time.time()
				rpc('Files.GetDirectory', directory=p, media='files')
				times.append(time.time() - start)
		return {}
	result = measure(pid, body)
	if times:
		times.sort()
		result.update(calls=len(times), call_avg=round(sum(times) / len(times), 3), call_median=round(times[len(times) // 2], 3),
		              call_max=round(times[-1], 3))
	return result


START = 60 if Gl.SPEED == 1 else 12  # seconds of Kodi's start that are looked at: all of Lumen's own start work, on the box and here


def kodi_start(restart):
	"""Kodi's start: restart() stops it, starts it and returns its pid and when that was. Until Home shows (t_window) and its
	first poster row is in (t_row); and what its first START seconds took: the processor (cpu_s, the main thread's gui_s), memory
	then, and the Python interpreters started."""
	pid, begin = restart()
	pythons = Pythons(pid)
	pythons.known.clear()
	pythons.start()

	def until(c, limit=90):
		while time.time() - begin < limit:
			try:
				if cond(c):
					return round(time.time() - begin, 3)
			except (OSError, RuntimeError, ValueError):  # its web server isn't up yet
				pass
			time.sleep(0.02)
		return None
	out = {'t_window': until('Window.IsActive(Home)'), 't_row': until('Integer.IsGreater(Container(%d).NumItems,0)' % ROW)}
	time.sleep(max(0, begin + START - time.time()))
	out.update(cpu_s=round(ticks('/proc/%d/stat' % pid) / HZ, 2), gui_s=round(main_ns(pid) / 1e9, 3))
	pythons.stop.set()
	pythons.join()
	return dict(out, rss=rss(pid), pythons=pythons.count)


def restart_box():
	"""The box's Kodi, a service of the system."""
	subprocess.check_call(['systemctl', 'stop', 'kodi'])
	begin = time.time()
	subprocess.check_call(['systemctl', '--no-block', 'start', 'kodi'])
	while True:
		try:
			return kodi_pid(), begin
		except subprocess.CalledProcessError:
			time.sleep(0.02)


SCENARIOS = [home_idle, pages_rest, home_scroll, home_deep, home_tabs, key_delay, keys, home_open, kodi_pages, settings_scroll, settings_open, home_settings, rows_scroll, info_page, title_pages, show_page, full_list,
             menus, source_list, row_calls, skin_reload]


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument('--rounds', type=int, default=3)
	ap.add_argument('--only', default='')
	ap.add_argument('--no-warmup', action='store_true', help='the scenarios ran unmeasured already in this Kodi')
	ap.add_argument('--starts', type=int, default=0, help='then restart Kodi this many times, timing it (on the box)')
	a = ap.parse_args()
	only = [s for s in a.only.split(',') if s]
	todo = [s for s in SCENARIOS if not only or s.__name__ in only]
	pid = kodi_pid()
	if cond('Player.HasMedia'):
		sys.exit('something is playing: stop it first')
	# what Find sources ahead was before any run: kept in a file until it is put back, so a run that ends with Kodi
	# (a crash) does not make the next run take "off" for the user's own setting
	if os.path.exists(AHEAD_STATE):
		ahead_was_off = open(AHEAD_STATE).read().strip() == 'off'
	else:
		ahead_was_off = cond('Skin.HasSetting(lumen_precheck_off)')
		with open(AHEAD_STATE, 'w') as f:
			f.write('off' if ahead_was_off else 'on')
	builtin('Skin.SetBool(lumen_precheck_off)')
	out = {'_box': {'kodi': label('System.BuildVersion'), 'skin': label('System.AddonVersion(skin.lumen)'),
	                'plugin': label('System.AddonVersion(plugin.video.lumen)'), 'gui': '%sx%s' % (label('System.ScreenWidth'), label('System.ScreenHeight')),
	                'lite': cond('Skin.HasSetting(lumen_lite)'), 'cores': os.cpu_count(), 'when': time.strftime('%Y-%m-%d %H:%M')}}
	try:
		for s in todo if not a.no_warmup else []:
			print('warm-up', s.__name__, file=sys.stderr, flush=True)
			s(pid)
		for r in range(a.rounds):
			for s in todo:
				print('round %d: %s' % (r + 1, s.__name__), file=sys.stderr, flush=True)
				out.setdefault(s.__name__, []).append(s(pid))
	finally:
		if not ahead_was_off:
			builtin('Skin.Reset(lumen_precheck_off)')
		if cond('Skin.HasSetting(lumen_precheck_off)') == ahead_was_off:  # put back: forget it
			os.remove(AHEAD_STATE)
		builtin('Dialog.Close(all,true)')
		builtin('ActivateWindow(Home)')
	if a.starts:
		out['kodi_start'] = [kodi_start(restart_box) for _ in range(a.starts)]
	print(json.dumps(out))


if __name__ == '__main__':
	main()
