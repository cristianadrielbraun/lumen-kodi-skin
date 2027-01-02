#!/usr/bin/env python3
"""Makes a running test Kodi (tools/bench_local.py, GpuKodi) as slow as a weak TV, or as it is again.

    python3 tools/weak.py COUNTERS tv | box | off | cpu=30,fill=700,draw=0
    python3 tools/weak.py room PID 25 | off
    systemd-run --user --scope -p MemoryHigh=450M ..the command that starts the test Kodi..

COUNTERS: the file of its counters (the folder of its profile, "gl"). What is slowed down is what draws the screen (bench_gl.c): the processor's
part of each frame takes cpu times as long, the GPU paints fill million pixels a second. So Kodi really loses the frames that device would lose, and
in the same way each time, whatever else this PC does.

tv: a cheap TCL: four A55 at 1.1 to 1.45 GHz and a Mali-G31 MP2 at 550 MHz (1.1 Gpixel/s on paper; 0.7 here, as it shares its memory with the picture
on the screen: a guess). Its cpu follows from the box's, which was measured (bench_local.py SPEED, 18.5), by their clocks (the box: 2 GHz). No TV was
measured: what this tells is which of two skins is quicker and roughly by how much, not how many frames a TV shows.

room: how much of the processor (percent of one core here) all of that Kodi gets, its pictures' and scripts' threads too, in a systemd scope of its own. Four cores of the
TV are about 13 % of one here, but what draws is slowed down by the other way already and counts here too: below 25 it is slowed down twice. Only for a Kodi that was
started for a test. Memory has to be limited from the start, as Linux doesn't count what a program already has: past MemoryHigh it takes pages away from it, as on a TV short
of memory.
"""
import mmap
import os
import struct
import subprocess
import sys
import time

DEVICES = {'tv': (30, 700, 0), 'box': (18.5, 1000, 0), 'off': (0, 0, 0)}  # times the CPU time; million pixels a second; us for each draw call, besides
AT = 8 * (8 + 6 * 16384)  # bench_gl.c: struct counters, weak[]


def told(text):
	if text in DEVICES:
		return DEVICES[text]
	parts = dict(p.split('=') for p in text.split(','))
	return tuple(float(parts.get(k, 0)) for k in ('cpu', 'fill', 'draw'))


def weak(path, device):
	cpu, fill, draw = told(device)
	with open(path, 'r+b') as f, mmap.mmap(f.fileno(), 0) as m:
		struct.pack_into('<3Q', m, AT, int(cpu * 1000), int(fill), int(draw * 1000))


def room(pid, percent):
	"""percent: of one core here; None: as much as it wants."""
	unit, call = 'lumen-weak-%d.scope' % pid, ['busctl', '--user', 'call', 'org.freedesktop.systemd1', '/org/freedesktop/systemd1', 'org.freedesktop.systemd1.Manager']
	quota = ['CPUQuotaPerSecUSec', 't', str(2 ** 64 - 1 if percent is None else int(percent * 10000))]
	def there():
		with open('/proc/%d/cgroup' % pid) as f:
			return unit in f.read()
	if there():
		subprocess.run(call + ['SetUnitProperties', 'sba(sv)', unit, 'true', '1'] + quota, check=True, stdout=subprocess.DEVNULL)
		return
	subprocess.run(call + ['StartTransientUnit', 'ssa(sv)a(sa(sv))', unit, 'fail', '2', 'PIDs', 'au', '1', str(pid)] + quota + ['0'], check=True, stdout=subprocess.DEVNULL)
	for _ in range(50):  # systemd moves it a moment later
		if there():
			return
		time.sleep(.1)
	sys.exit('%d is not in %s' % (pid, unit))


if __name__ == '__main__':
	if len(sys.argv) == 4 and sys.argv[1] == 'room':
		sys.exit(room(int(sys.argv[2]), None if sys.argv[3] == 'off' else float(sys.argv[3])))
	if len(sys.argv) != 3:
		sys.exit(__doc__)
	weak(*sys.argv[1:])
