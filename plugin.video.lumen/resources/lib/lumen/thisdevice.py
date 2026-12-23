"""What Kodi doesn't tell a skin about the device, for the settings' System info page (skin.lumen SettingsSystemInfo.xml,
tools/build_pages.py: settings_system_info).

Kodi writes that page's lines itself, each as one text ('CPU: …'), and the disks as the table df prints. show() puts on Home the
same facts one by one, read where Kodi reads them or cut out of its texts: lumen.sys.os and .kernel, .gpu, .cpu, .soc, .hardware, .revision and .serial,
.room (what is left where Kodi keeps its things) and, for each disk, lumen.sys.disk.1.name, .path, .room and .used (percent).
lumen.sys.ready says they are there: without it the page shows Kodi's lines. The service calls it each time the page opens (the page sends
NotifyAll system_values).
"""
import os
import re

import xbmc
import xbmcgui
import xbmcvfs

from lumen.downloads import gb
from lumen.lang import t

DISKS = 6  # what the page has rows for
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
		            'disk.%d.room' % (n + 1): size and t('%s free of %s') % (gb(free), gb(size)) or '', 'disk.%d.used' % (n + 1): size and str(round(100 * (1 - free / size))) or ''})
	out['room'] = out['disk.1.room'] if found and found[0][0] == t('This device') else ''
	return out


def from_kodi():
	"""{os, kernel, gpu}, which Kodi has in one text with something else; empty while it looks them up: the first time they are
	asked for it answers 'Busy'"""
	system = re.match(r'(.*?) \(kernel: (.*)\)$', xbmc.getInfoLabel('System.OSVersionInfo'))
	graphics = re.match(r'GPU: (.*)$', xbmc.getInfoLabel('System.VideoEncoderInfo'))
	return {'os': system[1], 'kernel': system[2], 'gpu': graphics[1] if graphics else ''} if system else {}


def show():
	home = xbmcgui.Window(10000)
	def put(texts):
		for name, text in texts.items():
			if text != home.getProperty('lumen.sys.' + name):
				home.setProperty('lumen.sys.' + name, text)
	put(values())
	put({'ready': '1'})
	for _ in range(20):
		found = from_kodi()
		if found:
			return put(found)
		xbmc.sleep(250)
