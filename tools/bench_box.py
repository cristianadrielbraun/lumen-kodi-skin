"""Runs ON the box (tools/bench.py copies it to /storage/.lumen/ and starts it): drives Kodi through fixed scenarios
and measures, every SAMPLE seconds, Kodi's CPU (the whole process and its main thread, the one that draws the screen),
its memory (RSS) and the system's available memory, and the frame rate Kodi reports (System.FPS). Prints one JSON
object: {scenario: [one result per round]}.

    python3 bench_box.py [--rounds N] [--only a,b]

Before the first round each scenario runs once unmeasured, so artwork is in Kodi's cache and Python files compiled.
Find sources ahead is switched off for the run (opening an info page would start a POV search) and put back after.
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request

SAMPLE = 0.5
HZ = os.sysconf('SC_CLK_TCK')
HERE = os.path.dirname(os.path.abspath(__file__))
AHEAD_STATE = os.path.join(HERE, 'bench-ahead-state')  # Find sources ahead before the run: on | off
ROW = 1102  # Home, Movies: the first poster row (1101 is Continue Watching, hidden when empty)

_g = open('/storage/.kodi/userdata/guisettings.xml').read()
_val = lambda k, d='': (re.search(r'id="%s"[^>]*>([^<]*)' % k, _g) or [None, d])[1]
AUTH = base64.b64encode(('%s:%s' % (_val('services.webserverusername', 'kodi'), _val('services.webserverpassword'))).encode()).decode()


def rpc(method, **params):
	body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}).encode()
	req = urllib.request.Request('http://127.0.0.1:8080/jsonrpc', body, {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
	out = json.load(urllib.request.urlopen(req, timeout=60))
	if 'error' in out:
		raise RuntimeError('%s: %s' % (method, out['error']))
	return out['result']


def builtin(cmd):
	subprocess.run(['kodi-send', '-a', cmd], stdout=subprocess.DEVNULL, check=True)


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
	return int(subprocess.check_output(['pidof', 'kodi.bin']).split()[0])


def ticks(path):
	f = open(path).read().rsplit(')', 1)[1].split()
	return int(f[11]) + int(f[12])  # utime + stime (fields 14 and 15)


def meminfo():
	m = dict(re.findall(r'^(\w+):\s+(\d+)', open('/proc/meminfo').read(), re.M))
	return int(m['MemAvailable']) // 1024


def rss(pid):
	return int(re.search(r'VmRSS:\s+(\d+)', open('/proc/%d/status' % pid).read()).group(1)) // 1024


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
	s = Sampler(pid)
	s.start()
	try:
		extra = body() or {}
	finally:
		s.stop.set()
		s.join()
	return dict(stats(s.rows), **extra)


def settle(pid, limit=25, quiet=15):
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


def source_list(pid):
	"""Lumen's source list with 40 made-up sources (bench_srclist.py; no search, no checks), each row's pills
	showing: down the list and back."""
	home(pid)
	builtin('RunScript(%s)' % os.path.join(HERE, 'bench_srclist.py'))
	if wait_for('Window.IsActive(script-lumen-sources.xml)') is None:
		return {'error': 'the source list did not open'}
	time.sleep(2)
	settle(pid)

	def body():
		key('Down', 30, 0.12)
		key('Up', 30, 0.12)
		time.sleep(2)
	result = measure(pid, body)
	key('Back', 1, 1)
	return result


def row_calls(pid):
	"""Home rows as Kodi fetches them: the plugin call behind each of the first poster rows, three times each (the
	Python cost of a row; reuselanguageinvoker)."""
	home(pid)
	paths = [label('Window(Home).Property(lumen.movie.%d.path)' % n) for n in range(2, 6)]
	paths = [p for p in paths if p]
	times = []

	def body():
		for p in paths:
			for _ in range(3):
				start = time.time()
				rpc('Files.GetDirectory', directory=p, media='video')
				times.append(time.time() - start)
		return {}
	result = measure(pid, body)
	if times:
		times.sort()
		result.update(calls=len(times), call_avg=round(sum(times) / len(times), 3), call_median=round(times[len(times) // 2], 3),
		              call_max=round(times[-1], 3))
	return result


SCENARIOS = [home_idle, home_scroll, home_open, info_page, source_list, row_calls]


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument('--rounds', type=int, default=3)
	ap.add_argument('--only', default='')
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
		for s in todo:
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
	print(json.dumps(out))


if __name__ == '__main__':
	main()
