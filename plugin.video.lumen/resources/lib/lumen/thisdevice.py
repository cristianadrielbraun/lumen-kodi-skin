"""What Kodi doesn't tell a skin about the device, for the settings' System info page (skin.lumen SettingsSystemInfo.xml,
tools/build_pages.py: settings_system_info).

Kodi writes that page's lines itself, each as one text ('CPU: …'), and the disks as the table df prints. show() puts on Home the
same facts one by one, read where Kodi reads them or cut out of its texts: lumen.sys.os and .kernel, .gpu, .cpu, .soc, .hardware, .revision and .serial,
.name (the system's, in short), .screen, .link (how it is connected), .ram, .up, .uptime and .total (for how long it has been on) and, for each disk, lumen.sys.disk.1.name, .path, .room and .moon.
lumen.sys.ready says they are there: without it the page shows Kodi's lines. The service calls it each time the page opens (the page sends
NotifyAll system_values).

And, over and over while the page is open, how the device is doing: lumen.sys.use, .memory, .storage and .heat, each with its .unit, .about
(a few words on it) and .moon (how much of the moon beside it is lit: the skin has one for every 5 percent), and .says, a sentence.
"""
import os
import re
import time

import xbmc
import xbmcgui
import xbmcvfs

from lumen.downloads import GB, gb
from lumen.lang import t

DISKS = 6  # what the page has rows for
EVERY = 2  # seconds between two looks at how the device is doing
WARM, HOT = 70, 85  # °C: these boxes slow their processor down to cool it at about 85 to 95
SOC = '/sys/bus/soc/devices/soc0/'
PLUGGED = ('/var/media/', '/media/', '/run/media/', '/mnt/')  # where disks one plugs in go: the folder is the disk's name


def _read(path):
	try:
		with open(path, encoding='utf-8', errors='replace') as f:
			return f.read().strip().strip('\0')
	except OSError:
		return ''


def processor():
	"""{cpu, soc, hardware, revision, serial}: what the kernel says of them, as Kodi asks it (CPUInfoLinux.cpp)"""
	info = {}
	for line in _read('/proc/cpuinfo').splitlines():
		name, _, value = line.partition(':')
		info.setdefault(name.strip().lower(), value.strip())
	return {'cpu': info.get('model name', ''), 'soc': ' '.join(filter(None, (_read(SOC + 'family'), _read(SOC + 'soc_id')))),
	        'hardware': _read(SOC + 'machine') or info.get('hardware', ''), 'revision': _read(SOC + 'revision') or info.get('revision', ''),
	        'serial': _read(SOC + 'serial_number') or info.get('serial', '')}


def mounts():
	"""[(disk, folder)] of the disks in this device or plugged into it: not what is on the network, whose other end may not answer"""
	out = []
	for line in _read('/proc/self/mounts').splitlines():
		disk, folder, kind = (line.split(' ') + ['', ''])[:3]
		if disk.startswith('/dev/') and not disk.startswith(('/dev/loop', '/dev/zram')) and kind != 'squashfs':
			out.append((disk, re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), folder)))  # a blank is written \040
	return out


def disks():
	"""[(name, folder, bytes free, bytes in all)], the one Kodi keeps its things on first. A disk used in several folders comes once."""
	home = os.path.realpath(xbmcvfs.translatePath('special://home/'))
	own = lambda folder: (home + '/').startswith(folder.rstrip('/') + '/')
	out, seen = [], set()
	for disk, folder in sorted(mounts(), key=lambda m: (not own(m[1]), -len(m[1]) if own(m[1]) else 0, not m[1].startswith(PLUGGED), m[1])):
		if disk in seen:
			continue
		try:
			room = os.statvfs(folder)
		except OSError:
			continue
		if not room.f_blocks:
			continue
		seen.add(disk)
		name = t('This device') if not out and own(folder) else os.path.basename(folder) if folder.startswith(PLUGGED) else folder
		out.append((name, folder, room.f_bavail * room.f_frsize, room.f_blocks * room.f_frsize))
	return out


def values():
	"""{property: text}"""
	out = processor()
	found = disks()[:DISKS]
	for n in range(DISKS):
		name, folder, free, size = found[n] if n < len(found) else ('', '', 0, 0)
		out.update({'disk.%d.name' % (n + 1): name, 'disk.%d.path' % (n + 1): folder if folder != name else '',
		            'disk.%d.room' % (n + 1): size and t('%s free of %s') % (gb(free), gb(size)) or '', 'disk.%d.moon' % (n + 1): size and moon(100 * (1 - free / size)) or ''})
	out['link'] = link()
	size = memory()[1]
	out['ram'] = size and gb(size) or ''
	if found:
		free, size = found[0][2:]
		out.update(gauge('storage', 100 * (1 - free / size), '%', part(size - free, size)))
	return out


def moon(percent):
	"""Which of the skin's moons says it: a sliver from the first percent on, and full only when it is"""
	return str(0 if percent < .5 else 100 if percent > 99.5 else min(95, max(5, 5 * round(percent / 5))))


def gauge(name, value, unit, about, percent=None):
	return {name: str(round(value)), name + '.unit': unit, name + '.about': about, name + '.moon': moon(value if percent is None else percent)}


def brief(n):
	"""'920 MB', '3.9 GB', '64 GB'"""
	return '%d GB' % round(n / GB) if n >= 10 * GB else gb(n)


def part(used, size):
	"""'1.5 of 3.9 GB', '23 of 64 GB'"""
	return t('%s of %s') % (brief(used).replace(' GB', ''), brief(size))


def link():
	"""Wi-Fi or a cable: what the way out to the internet goes through"""
	for line in _read('/proc/net/route').splitlines()[1:]:
		name, to = (line.split() + ['', ''])[:2]
		if to == '00000000':
			return 'Wi-Fi' if os.path.isdir('/sys/class/net/%s/wireless' % name) or name.startswith('wl') else t('Cable') if name.startswith(('e', 'en')) else ''
	return ''


def ticks():
	"""(busy, all) of the processor's time since it started"""
	line = _read('/proc/stat').partition('\n')[0].split()[1:9]
	if len(line) < 5:
		return None
	line = [int(n) for n in line]
	return sum(line) - line[3] - line[4], sum(line)


def memory():
	"""(bytes in use, bytes in all)"""
	info = {k: int(v.split()[0]) * 1024 for k, _, v in (line.partition(':') for line in _read('/proc/meminfo').splitlines()) if v.split()}
	size = info.get('MemTotal', 0)
	return size - info.get('MemAvailable', info.get('MemFree', 0)), size


def heat():
	"""(degrees in the user's unit, the unit, °C), or None where Kodi doesn't know"""
	found = re.match(r'\s*(-?[\d.,]+)\s*°\s*([CF])', xbmc.getInfoLabel('System.CPUTemperature'))
	if not found:
		return None
	degrees = float(found[1].replace(',', '.'))
	return degrees, '°' + found[2], degrees if found[2] == 'C' else (degrees - 32) / 1.8


def doing(uses, free):
	"""How busy the processor has been (percent, one for each look), and what room is left, in a sentence. Not the system's own load
	average: with the makers' kernels of these boxes what waits for a driver counts in it, and it is high with nothing going on."""
	use = sum(uses) / len(uses)
	how = t('Working lightly') if use < 35 else t('Working') if use < 75 else t('Working hard')
	return t('%s, with %s free.') % (how, free) if free else how + '.'


def now(before, uses, room):
	"""({property: text}, ticks()): how the device is doing. before: the last look's ticks. uses: the processor's use in the last looks,
	kept here. The first look isn't one of them, as the page that opens keeps it busy: that one says how it was since it started."""
	out, after = {}, ticks()
	if before and after and after[1] > before[1]:
		use = 100 * (after[0] - before[0]) / (after[1] - before[1])
		cores = os.cpu_count() or 1
		out.update(gauge('use', use, '%', t('%d cores') % cores if cores > 1 else t('One core')))
		uses.append(use if uses else 100 * after[0] / after[1])
		del uses[:-8]
		out['says'] = doing(uses, room)
	used, size = memory()
	if size:
		out.update(gauge('memory', 100 * used / size, '%', part(used, size)))
	warm = heat()
	if warm:
		out.update(gauge('heat', warm[0], warm[1], t('Normal') if warm[2] < WARM else t('Warm') if warm[2] < HOT else t('Hot'), min(100, max(0, warm[2]))))
	return out, after


def screen():
	"""{screen, screen.short}: '3840 x 2160, 60 Hz' and '4K, 60 Hz', out of Kodi's '3840x2160 @ 60.00 Hz - Full screen'"""
	found = re.match(r'(\d+)\s*x\s*(\d+)\D+([\d.]+)', xbmc.getInfoLabel('System.ScreenResolution'))
	if not found:
		return {}
	w, h, rate = int(found[1]), int(found[2]), ('%.2f' % float(found[3])).rstrip('0').rstrip('.')
	return {'screen': '%d × %d, %s Hz' % (w, h, rate), 'screen.short': '%s, %s Hz' % ('4K' if w >= 3840 else '%dp' % h, rate)}


def running():
	"""{up, uptime, total}: 'Up 3 days', '3 days, 4 hours' and the same for all the times it was on, without the smaller parts"""
	out = {}
	for name, info in (('uptime', 'System.Uptime'), ('total', 'System.TotalUptime')):
		parts = [part.strip().lower() for part in xbmc.getInfoLabel(info).split(',')]
		if parts[0][:1].isdigit():
			out[name] = ', '.join(parts[:2])
			if name == 'uptime':
				out['up'] = t('Up %s') % parts[0]
	return out


def from_kodi():
	"""{os, name, kernel, gpu}, which Kodi has in one text with something else; empty while it looks them up: the first time they are
	asked for it answers 'Busy'"""
	system = re.match(r'(.*?) \(kernel: (.*)\)$', xbmc.getInfoLabel('System.OSVersionInfo'))
	graphics = re.match(r'GPU: (.*)$', xbmc.getInfoLabel('System.VideoEncoderInfo'))
	if not system:
		return {}
	return {'os': system[1], 'name': re.split(r'[:(]| (?=v?\d)', system[1])[0].strip() or system[1], 'kernel': system[2], 'gpu': graphics[1] if graphics else ''}


def show(pause):
	"""Writes them all, and then how the device is doing for as long as the page is open. pause(seconds): the service's, True when it is
	stopping."""
	home, written = xbmcgui.Window(10000), {}
	def put(texts):
		for name, text in texts.items():
			if text != written.get(name):
				written[name] = text
				home.setProperty('lumen.sys.' + name, text)
	before, uses = ticks(), []
	put(values())
	put(screen())
	put({'ready': '1'})
	started, looks = time.time(), 0
	while True:
		found = from_kodi() if looks < 20 and 'name' not in written else {}
		put(found)
		put(running())
		# the first look comes soon after the page, so that its moons are there; a processor's use needs a moment to be measured
		if looks == 0 or time.time() - started >= EVERY:
			started = time.time()
			if looks == 0 and pause(.3):  # never pause(0): Kodi takes that for ever
				return
			disk = disks()[:1] if looks % 15 == 0 else None  # every half a minute
			if disk:
				room = brief(disk[0][2])
				put(gauge('storage', 100 * (1 - disk[0][2] / disk[0][3]), '%', part(disk[0][3] - disk[0][2], disk[0][3])))
			elif looks == 0:
				room = ''
			texts, before = now(before, uses, room)
			put(texts)
			looks += 1
		if pause(.25 if 'name' not in written else EVERY) or not xbmc.getCondVisibility('Window.IsActive(systeminfo)'):
			return
