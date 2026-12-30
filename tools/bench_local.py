#!/usr/bin/env python3
"""Benchmarks Lumen without the box: the same scenarios (tools/bench_box.py) in a throwaway local Kodi, on a hidden screen.

    python3 tools/bench_local.py LABEL [--tree DIR] [--flatpak] [--rounds N] [--only a,b] [--starts N] [--lite] [--shots DIR]
    python3 tools/bench.py compare LABEL [LABEL...]

--tree: another checkout to measure (git worktree, git archive), the reference to compare with. --flatpak: the Flatpak's Kodi
(kodi_flatpak.sh: 21.3, what the box runs) instead of this machine's. Results go to
dist/bench/LABEL.json. The skin and plugin.video.lumen (with its service) run as they are; POV is an empty stand-in, and
the rows, their details and their pictures are made up here: ROWS rows of ITEMS titles per page. Every row counts as fresh,
so none is fetched; what a page asks TMDb or MDBList for is made up too (fake_tmdb.py). The internet is out of reach (offline).

Kodi draws with a real GPU in a headless gamescope, and a counter between Kodi and the graphics driver (bench_gl.c) tells
what every frame costs. Compare one tree against another on the same machine: this one is several times faster than the
box (SPEED), which has the last word. --xvfb draws on the CPU instead: there fps, cpu and cpu_s say little.

Two trees can run at the same time (--port), the same scenarios side by side, if nothing else keeps the machine
busy; with three rounds or more one disturbed round doesn't show (the median). Not Kodi's starts, at the end: measure those
one tree after the other (--only row_calls --no-warmup --starts 6).
"""
import argparse
import ctypes
import glob
import json
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench  # noqa: E402
import fake_tmdb  # noqa: E402
import window_shots as ws  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
ROWS, ITEMS, PICTURES = 20, 40, 60
EVENTS, TCP = 1000, 2000  # a test Kodi's event server and its remote control server: its web server's port + this
CONTINUE = 8  # titles in Continue Watching, the first row of both pages
SPEED = 18.5  # the box's time for a frame of home_scroll over this machine's (its main thread: 13.0 ms on Dec 18, Lumen 0.4.30; 0.70 here)
POV = '''<?xml version="1.0" encoding="UTF-8"?>
<addon id="plugin.video.pov" name="POV stand-in" version="1.0.0" provider-name="test">
	<requires><import addon="xbmc.python" version="3.0.1"/></requires>
	<extension point="xbmc.python.pluginsource" library="default.py"><provides>video</provides></extension>
	<extension point="xbmc.addon.metadata"><summary lang="en_GB">Nothing</summary><platform>all</platform></extension>
</addon>
'''
# mdblist.token: what trees before 0.12 sign in to MDBList with
POV_SETTINGS = '<settings>%s</settings>\n' % ''.join('<setting id="%s" type="text" default="%s" />' % kv for kv in (
	('mdblist.token', 'test'), ('tmdb_read_token', 'test'), ('watched_indicators', '2')))


def pictures(folder):
	"""Posters, backdrops, logos and bar slices the size TMDb and Lumen serve them; made once and kept."""
	if os.path.exists(os.path.join(folder, 'done')):
		return
	os.makedirs(folder, exist_ok=True)
	jobs = []
	for n in range(PICTURES):
		a, b = '#%06x' % (n * 2654435 % 0xffffff), '#%06x' % (n * 7919173 % 0xffffff)
		name = lambda kind, ext='jpg': os.path.join(folder, '%s%d.%s' % (kind, n, ext))
		jobs += [['magick', '-size', '342x513', '-seed', str(n), 'plasma:%s-%s' % (a, b), '-quality', '85', name('poster')],
		         ['magick', '-size', '1280x720', '-seed', str(n), 'plasma:%s-%s' % (b, a), '-quality', '85', name('fanart')],
		         ['magick', '-size', '634x84', '-seed', str(n), 'plasma:%s-%s' % (a, b), '-quality', '85', name('bar')],
		         ['magick', '-size', '500x180', 'xc:none', '-fill', a, '-draw', 'roundrectangle 10,40 490,140 30,30', name('logo', 'png')]]
	running = []
	for job in jobs:
		running.append(subprocess.Popen(job))
		if len(running) >= 6:
			running.pop(0).wait()
	if any(p.wait() for p in running):
		sys.exit('ImageMagick could not make the test pictures')
	open(os.path.join(folder, 'done'), 'w').close()


def title(n, media, pics):
	tmdb, p = 900000 + n, n % PICTURES
	pic = lambda kind, ext='jpg': os.path.join(pics, '%s%d.%s' % (kind, p, ext))
	meta = {'media': media, 'tmdb_id': tmdb, 'title': 'Test title %d' % n, 'translated': '', 'year': 2000 + n % 25,
	        'premiered': '2020-01-01', 'plot': fake_tmdb.story(n),
	        'rating': 7.1, 'votes': 1200, 'genres': ['Drama', 'Mystery'], 'duration': 6300, 'status': '', 'seasons': 2,
	        'poster': pic('poster'), 'fanart': pic('fanart'), 'clearlogo': pic('logo', 'png'), 'collection': 0}
	art = {'poster': pic('poster'), 'fanart': pic('fanart'), 'landscape': pic('fanart'), 'thumb': pic('poster'),
	       'clearlogo': pic('logo', 'png'), 'bar': pic('bar')}
	return {'label': meta['title'], 'label2': str(meta['year']), 'mediatype': 'movie' if media == 'movie' else 'tvshow', 'meta': meta,
	        'art': art, 'path': 'plugin://plugin.video.pov/?tmdb_id=%d' % tmdb, 'folder': media == 'tv'}


def lumen_data(profile, pics):
	"""plugin.video.lumen's data folder: rows, what the info pages read, everything marked as just fetched."""
	for d in ('widgets', 'tmdb'):
		os.makedirs(os.path.join(profile, d))
	now, rows, checked, n = int(time.time()), {}, {}, 0

	def dump(data, *path):
		with open(os.path.join(profile, *path), 'w') as f:
			json.dump(data, f, separators=(',', ':'))  # as lumen/store.py writes them
	for page, key in (('movie', 'movies_continue'), ('tv', 'tv_continue')):  # Continue Watching: movies left halfway, episodes
		items = []
		for i in range(CONTINUE):
			it = title(2000 + i, page, pics)
			it['resume'] = [6300 * (10 + 9 * i) // 100, 6300]
			if page == 'tv':
				it.update(mediatype='episode', season=2, episode=i + 1, episode_title='Episode name %d' % i, label2='S2 · E%d  Episode name %d' % (i + 1, i), folder=False)
				if i != 3:  # its own picture, on its card; one has none
					it['still'] = fake_tmdb._episode(str(902000 + i), 2, i + 1)['still_path']
				if i % 2:
					del it['resume']  # the next one of a show
			items.append(it)
		dump({'title': 'Continue Watching', 'media': page, 'list_id': None, 'more': False, 'more_path': '', 'updated': now, 'items': items}, 'widgets', key + '.json')
		checked[key] = now + 10 ** 6
	for page in ('movie', 'tv'):
		rows[page] = []
		for r in range(ROWS):
			spec = {'key': '%s_bench_%d' % (page, r), 'source': 'mdblist', 'list_id': r + 1, 'media': page, 'title': 'Bench row %d' % (r + 1)}
			rows[page].append(spec)
			items = [title(n + i, page, pics) for i in range(ITEMS)]
			n += ITEMS
			dump({'title': spec['title'], 'media': page, 'list_id': r + 1, 'more': True, 'more_path': '', 'updated': now, 'items': items},
			     'widgets', spec['key'] + '.json')
			checked[spec['key']] = now + 10 ** 6
	dump(rows, 'rows.json')
	dump(checked, 'checked.json')
	dump({}, 'meta.json')
	person = lambda i, job=None: dict({'id': 100 + i, 'name': 'Person %d' % i, 'character': 'Role %d' % i, 'profile_path': None}, **({'job': job} if job else {}))
	details = {'tagline': 'Test', 'genres': [{'id': 18, 'name': 'Drama'}], 'release_dates': {'results': []},
	           'credits': {'cast': [person(i) for i in range(30)], 'crew': [person(50, 'Director'), person(51, 'Writer')]}}
	for i in range(ITEMS):  # the first row's titles
		tmdb = 900000 + i
		dump(details, 'tmdb', 'movie_%d.json' % tmdb)
		dump([title(1000 + k, 'movie', pics) for k in range(20)], 'tmdb', 'similar_row_movie_%d.json' % tmdb)
		dump([title(1100 + k, 'movie', pics) for k in range(20)], 'tmdb', 'movie_dir_150_%d.json' % tmdb)
	dump([title(1200 + k, 'movie', pics) for k in range(20)], 'tmdb', 'genre_row_movie_18.json')


def signed_in(profile):
	"""Sign Lumen in to MDBList (lumen/account.py), and what the account there has: Continue Watching as in lumen_data, and a history."""
	account, ago = fake_tmdb.Account(), lambda s: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() - s))
	for i in range(CONTINUE):
		show = ('episode', 902000 + i, 2, i + 1)
		account.pause(('movie', 902000 + i), 10 + 9 * i, ago(60 * i + 60))
		if i % 2:
			account.watched[show[:3] + (min(i, 4),)] = ago(60 * i + 60)  # the next one is on air
		else:
			account.pause(show, 10 + 9 * i, ago(60 * i + 60))
	for n in range(1800):  # titles of no row here
		account.watched[('movie', 910000 + n) if n < 300 else ('episode', 912000 + n % 50, 1, 1 + n // 50)] = ago(86400 * 9 + 3000 * n)
	now = int(time.time())
	with open(os.path.join(profile, 'mdblist.json'), 'w') as f:
		json.dump({'token': 'test', 'refresh': 'test', 'name': account.name, 'at': now, 'expires': now + 30 * 86400}, f)
	return account


def advanced(userdata, port, more='<loglevel>0</loglevel>'):
	"""advancedsettings.xml: Kodi's remote control server on a port of its own (its usual one, 9090, is taken on many machines)."""
	with open(os.path.join(userdata, 'advancedsettings.xml'), 'w') as f:
		f.write('<advancedsettings>%s<jsonrpc><tcpport>%d</tcpport></jsonrpc></advancedsettings>\n' % (more, port + TCP))


def make_profile(k, tree, pics, events, lite, server=None):
	"""server: fake_tmdb.serve()'s, asked instead of TMDb and MDBList."""
	userdata = ws.make_profile(k.work, k.port, os.path.join(k.work, 'media'))
	addons = os.path.join(k.home, '.kodi', 'addons')
	shutil.rmtree(os.path.join(addons, 'skin.lumen'))
	shutil.rmtree(os.path.join(userdata, 'addon_data', 'pvr.iptvsimple'))
	for name in ('skin.lumen', 'plugin.video.lumen'):
		shutil.copytree(os.path.join(tree, name), os.path.join(addons, name), ignore=shutil.ignore_patterns('__pycache__'))
	with open(os.path.join(k.home, '.asoundrc'), 'w') as f:  # a sound device that plays nothing: without any, Kodi 21 looks for one for 6 s
		f.write('pcm.!default { type null }\nctl.!default { type null }\n')
	if server:
		fake_tmdb.point(os.path.join(addons, 'plugin.video.lumen'), server.port)
	pov = os.path.join(addons, 'plugin.video.pov')
	os.makedirs(os.path.join(pov, 'resources'))
	open(os.path.join(pov, 'addon.xml'), 'w').write(POV)
	open(os.path.join(pov, 'resources', 'settings.xml'), 'w').write(POV_SETTINGS)
	open(os.path.join(pov, 'default.py'), 'w').close()
	path = os.path.join(userdata, 'guisettings.xml')
	text = open(path).read().replace('</settings>', '\t<setting id="services.esenabled">true</setting>\n\t<setting id="services.esport">%d</setting>\n'
	                                 '\t<setting id="audiooutput.streamsilence">0</setting>\n</settings>' % events)
	open(path, 'w').write(text)
	advanced(userdata, k.port)
	profile = os.path.join(userdata, 'addon_data', 'plugin.video.lumen')
	lumen_data(profile, pics)
	if server:
		server.account = signed_in(profile)
	data = os.path.join(userdata, 'addon_data', 'skin.lumen')
	os.makedirs(data)
	settings = {'lumen_precheck_off': 'true'}
	if lite:
		settings['lumen_lite'] = 'true'
	open(os.path.join(data, 'settings.xml'), 'w').write('<settings>%s</settings>\n' % ''.join(
		'<setting id="%s" type="bool">%s</setting>' % kv for kv in settings.items()))
	return userdata


def boot(k, userdata):
	"""Start X and the test Kodi with Lumen on, Home's rows filled."""
	k.start_x()
	k.start()
	for addon in ('plugin.video.pov', 'plugin.video.lumen', 'skin.lumen', 'script.lumen.shots'):
		for _ in range(50):  # Kodi may still be reading its add-ons, and then forgets it
			k.rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': True})
			if k.rpc('Addons.GetAddonDetails', {'addonid': addon, 'properties': ['enabled']})['addon']['enabled']:
				break
			time.sleep(0.2)
	k.stop_kodi()
	ws.set_skin(userdata, k.port)
	k.start()
	if k.rpc('Settings.GetSettingValue', {'setting': 'lookandfeel.skin'})['value'] != 'skin.lumen':
		raise RuntimeError('Kodi did not load skin.lumen')
	if not k.wait_for('Integer.IsGreater(Container(1102).NumItems,0)', 40):
		raise RuntimeError("Home's rows did not fill; see %s" % k.home)
	time.sleep(3)


def _die_with_me():
	"""In a new process: it ends when this one does, even killed (prctl PR_SET_PDEATHSIG). Kodi ends with its screen."""
	ctypes.CDLL(None).prctl(1, signal.SIGTERM)


class GpuKodi(ws.Kodi):
	"""The test Kodi in a headless gamescope: a real GPU (the small one, when there are two), 60 frames a second at most,
	and nothing drawn while nothing changes, like on a TV. Its own X server and socket folder: nothing on your desktop."""

	def start_x(self):
		self.run_dir = tempfile.mkdtemp(prefix='lumen-bench-', dir=os.environ.get('XDG_RUNTIME_DIR'))  # sockets: a short path
		env = {k: v for k, v in os.environ.items() if k not in ('WAYLAND_DISPLAY', 'DISPLAY', 'DBUS_SESSION_BUS_ADDRESS')}
		env.update(XDG_RUNTIME_DIR=self.run_dir, HOME=self.work)
		told = os.path.join(self.run_dir, 'display')
		wide, high = os.environ.get('LUMEN_SCREEN', '1920x1080').split('x')  # another shape of screen (tools/fit_screens.py)
		cmd = ['gamescope', '--backend', 'headless', '-W', wide, '-H', high, '-w', wide, '-h', high, '-r', '60']
		gpu = small_gpu()
		if gpu:
			cmd += ['--prefer-vk-device', gpu[1]]
		cmd += ['--', 'bash', '-c', 'echo "$DISPLAY" > "%s.new" && mv "%s.new" "%s"; exec sleep infinity' % (told, told, told)]
		log = open(os.path.join(self.work, 'gamescope.out'), 'ab')
		self.procs.append(subprocess.Popen(cmd, env=env, stdout=log, stderr=log, start_new_session=True, preexec_fn=_die_with_me))
		for _ in range(100):
			if os.path.exists(told):
				self.display = int(open(told).read().strip().lstrip(':').split('.')[0])
				return
			time.sleep(0.1)
		raise RuntimeError('gamescope did not start; see %s/gamescope.out' % self.work)

	def start(self):
		"""Twice, if it must be: of two Kodis that start at the same moment one hangs once in a while, and never the next time."""
		for _ in range(2):
			kodi = self.launch()
			for _ in range(60):
				if self.up():
					return
				if kodi.poll() is not None:
					break
				time.sleep(0.5)
			self.stop_kodi()
		raise RuntimeError('Kodi did not answer on port %d; see %s/kodi.out' % (self.port, self.work))

	def launch(self):
		gpu = small_gpu()
		if gpu:
			os.environ['DRI_PRIME'] = gpu[0]
		os.environ.update(LD_PRELOAD=counter(), LUMEN_BENCH_GL=self.gl)
		try:
			return super().launch()
		finally:
			del os.environ['LD_PRELOAD'], os.environ['LUMEN_BENCH_GL']

	@property
	def gl(self):
		"""The counters' file (bench_gl.c)."""
		return os.path.join(self.work, 'gl')

	def stop(self):
		super().stop()
		if getattr(self, 'run_dir', None):
			shutil.rmtree(self.run_dir, ignore_errors=True)

	def builtin(self, s):
		"""Through Kodi's event server, like bench_box.builtin: no Python started, and Kodi 21 splits the helper add-on's
		arguments at commas."""
		payload = b'\x01' + s.encode() + b'\0'
		head = b'XBMC\x02\x00' + struct.pack('!HIIHI', 0x0A, 1, 1, len(payload), os.getpid()) + b'\0' * 10
		with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as out:
			out.sendto(head + payload, ('127.0.0.1', self.port + EVENTS))
		time.sleep(0.05)

	def screenshot(self, path):
		"""Kodi's own (the X server's root window shows nothing here)."""
		folder = os.path.join(self.work, 'media')
		mine = os.path.join(folder, 'shot.png')
		if os.path.exists(mine):
			os.remove(mine)
		self.builtin('TakeScreenshot(%s,sync)' % mine)
		for _ in range(50):
			if os.path.exists(mine) and os.path.getsize(mine):
				time.sleep(0.3)
				shutil.move(mine, path)
				return
			time.sleep(0.1)
		raise RuntimeError('no screenshot')


def counter():
	"""bench_gl.c, built when it changed."""
	source = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bench_gl.c')
	built = os.path.join(bench.OUT, 'bench_gl.so')
	if not os.path.exists(built) or os.path.getmtime(built) < os.path.getmtime(source):
		mine = '%s.%d' % (built, os.getpid())  # runs started together
		subprocess.run(['cc', '-shared', '-fPIC', '-O2', '-o', mine, source, '-ldl'], check=True)
		os.replace(mine, built)
	return built


def small_gpu():
	"""(DRI_PRIME value, vendor:device) of the weakest GPU here (the one with the least memory of its own), or None with
	only one."""
	found = []
	for node in glob.glob('/sys/class/drm/renderD*/device'):
		path = os.path.realpath(node)
		try:
			ids = [open(os.path.join(path, f)).read().strip()[2:] for f in ('vendor', 'device')]
			memory = int(open(os.path.join(path, 'mem_info_vram_total')).read())
		except (OSError, ValueError):
			continue
		found.append((memory, 'pci-' + re.sub('[:.]', '_', os.path.basename(path)), ':'.join(ids)))
	return min(found)[1:] if len(found) > 1 else None


def kodi_bin(k):
	"""The test Kodi itself, not the shell script that starts it."""
	return next(p for p in k.mine() if open('/proc/%d/comm' % p).read().strip() == 'kodi.bin')


def offline():
	"""Nothing this process starts gets out to the internet: a page opened for a title without made-up details would ask TMDb.
	The proxy is a port nobody listens on; Kodi on this machine is reached directly."""
	nowhere = 'http://127.0.0.1:9'
	os.environ.update(http_proxy=nowhere, https_proxy=nowhere, HTTP_PROXY=nowhere, HTTPS_PROXY=nowhere, ALL_PROXY=nowhere,
	                  no_proxy='127.0.0.1,localhost', NO_PROXY='127.0.0.1,localhost')


def flatpak():
	"""Test the Flatpak's Kodi from now on (kodi_flatpak.sh)."""
	ws.KODI = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kodi_flatpak.sh')
	os.environ['LUMEN_TEST_KODI'] = '1'


def display(port):
	"""A free X display that follows from the port, so benches started together don't pick the same one."""
	n = 100 + port % 1000
	return n if not os.path.exists('/tmp/.X%d-lock' % n) else ws.free_display()


def service_start(k):
	"""Seconds from Kodi's first line in its log to Lumen's service."""
	log = open(os.path.join(k.home, '.kodi', 'temp', 'kodi.log'), errors='replace').read().splitlines()

	def at(needle):
		for line in log:
			if needle in line:
				h, m, s = line.split(' ')[1].split(':')
				return int(h) * 3600 + int(m) * 60 + float(s)
		return None
	start, service = at('Starting Kodi'), at('[lumen] service started')
	return None if start is None or service is None else round(service - start, 3)


def starts(k, times, env):
	"""bench_box.kodi_start of the test Kodi, times over, and when Lumen's service came up (t_data)."""
	os.environ.update(env)
	import bench_box as box

	def restart():
		k.stop_kodi()
		begin = time.time()
		k.launch()
		while True:
			try:
				return kodi_bin(k), begin
			except StopIteration:
				time.sleep(0.01)
	return [dict(box.kodi_start(restart), t_data=service_start(k)) for _ in range(times)]


def main():
	ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument('label')
	ap.add_argument('--tree', default=ROOT)
	ap.add_argument('--rounds', type=int, default=1)
	ap.add_argument('--only', default='')
	ap.add_argument('--starts', type=int, default=3, help='then start Kodi this many times, timing it')
	ap.add_argument('--flatpak', action='store_true', help="the Flatpak's Kodi (21.3) instead of this machine's: kodi_flatpak.sh")
	ap.add_argument('--lite', action='store_true')
	ap.add_argument('--work', help='folder for the test profile (default: dist/bench/work-LABEL, removed at the end)')
	ap.add_argument('--keep', action='store_true', help='keep the test profile (its kodi.log)')
	ap.add_argument('--no-warmup', action='store_true', help='measure the first run too: pictures not cached yet')
	ap.add_argument('--shots', help='folder for screenshots of Home, down its rows and an info page, after the run')
	ap.add_argument('--xvfb', action='store_true', help='draw on the CPU under Xvfb (no gamescope, no GPU)')
	ap.add_argument('--port', type=int, default=8930, help='give each bench run at the same time its own, 5 apart')
	a = ap.parse_args()
	offline()
	if a.flatpak:
		flatpak()
	pics = os.path.join(bench.OUT, 'pictures')
	pictures(pics)
	work = os.path.abspath(a.work or os.path.join(bench.OUT, 'work-' + a.label))
	os.makedirs(os.path.join(work, 'media'), exist_ok=True)
	port = ws.free_port(a.port)
	events = port + EVENTS
	k = (ws.Kodi if a.xvfb else GpuKodi)(work, port, display(port))
	userdata = make_profile(k, os.path.abspath(a.tree), pics, events, a.lite, fake_tmdb.serve(pics))

	def bail(*_):
		k.stop()
		sys.exit('stopped')
	signal.signal(signal.SIGTERM, bail)
	try:
		boot(k, userdata)
		here = os.path.dirname(os.path.abspath(__file__))
		env = dict(os.environ, LUMEN_BENCH_USERDATA=userdata, LUMEN_BENCH_PORT=str(port), LUMEN_BENCH_EVENTS=str(events),
		           LUMEN_BENCH_PID=str(kodi_bin(k)), LUMEN_BENCH_DISPLAY=':%d' % k.display)
		if a.xvfb:
			env['LUMEN_BENCH_SETTLE'] = '2'  # drawn on the CPU, nonstop: Kodi never goes quiet
		else:
			env.update(LUMEN_BENCH_GL=k.gl, LUMEN_BENCH_SPEED=str(SPEED))
		cmd = [sys.executable, os.path.join(here, 'bench_box.py'), '--rounds', str(a.rounds)] + (['--only', a.only] if a.only else []) + (
			['--no-warmup'] if a.no_warmup else [])
		done = subprocess.run(cmd, env=env, stdout=subprocess.PIPE)
		if done.returncode:
			raise RuntimeError('the scenarios failed (see above); Kodi %s' % ('is up' if k.up() else 'crashed'))
		result = json.loads(done.stdout)
		if a.shots:
			shots(k, a.shots, a.label)
		if a.starts:
			result['kodi_start'] = starts(k, a.starts, env)
		with open(os.path.join(bench.OUT, a.label + '.json'), 'w') as f:
			json.dump(result, f, indent=1)
	finally:
		k.stop()
		if not a.keep and not a.work:
			shutil.rmtree(work, ignore_errors=True)
	bench.table([a.label])


def shots(k, folder, label):
	os.makedirs(folder, exist_ok=True)
	snap = lambda name: k.screenshot(os.path.join(folder, '%s_%s.png' % (label, name)))
	go = lambda action, n=1, gap=0.6: [(k.rpc('Input.' + action), time.sleep(gap)) for _ in range(n)]
	k.builtin('ActivateWindow(Home)')
	time.sleep(1)
	k.builtin('SetFocus(9002)')
	time.sleep(2.5)
	snap('top')
	k.builtin('SetFocus(1102)')
	time.sleep(2)
	snap('row2')
	go('Right', 3)
	go('Down', 6)
	time.sleep(1.5)
	snap('row8')
	go('Up', 5)
	time.sleep(1.5)
	snap('row3_back')
	k.builtin('SetFocus(9003)')
	time.sleep(2.5)
	snap('tv')
	k.builtin('SetFocus(9002)')
	time.sleep(1)
	k.builtin('SetFocus(1102)')
	time.sleep(1)
	go('Select')
	time.sleep(4)
	snap('info')


if __name__ == '__main__':
	main()
