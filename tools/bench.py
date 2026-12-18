#!/usr/bin/env python3
"""Benchmarks Lumen on the box: CPU, memory and frame rate in fixed scenarios (tools/bench_box.py runs them there).

    KODI_PASS=... python3 tools/bench.py run LABEL [--rounds N] [--only home_idle,source_list] [--quick] [--lite]
    python3 tools/bench.py compare LABEL [LABEL...]

run copies bench_box.py and bench_srclist.py to /storage/.lumen/ on the box (KODI_HOST: tools/box.env), runs them,
and keeps the result in dist/bench/LABEL.json. compare puts runs side by side (the median of their rounds), the first
one as the reference. Nothing may play while it runs; it takes about a minute per round and scenario set.

What the columns mean:
  cpu / cpu_max   Kodi's whole process, % of one core (the box has several): average and highest half-second
  gui / gui_max   Kodi's main thread alone, the one that runs the skin and draws every frame
  fps / fps_min   System.FPS: frames Kodi drew per second (it draws less when nothing on screen changes)
  rss             Kodi's resident memory, MB (highest); avail_min: the system's available memory, MB (lowest),
                  which also counts textures in the GPU's memory
  t_*             seconds until something showed (t_window: the window, t_row / t_data: its content)
  call_*          seconds per plugin call behind a Home row
"""
import argparse
import json
import os
import statistics
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT = os.path.join(ROOT, 'dist', 'bench')
BOX = '/storage/.lumen'
QUICK = 'home_scroll,info_page,row_calls'
ORDER = ('cpu', 'cpu_max', 'gui', 'gui_max', 'fps', 'fps_min', 'rss', 'avail_min', 't_window', 't_row', 't_data',
         'call_avg', 'call_median', 'call_max')
LOWER_IS_BETTER = {'cpu', 'cpu_max', 'gui', 'gui_max', 'rss', 't_window', 't_row', 't_data', 'call_avg', 'call_median',
                   'call_max'}


def host():
	env = {}
	path = os.path.join(ROOT, 'tools', 'box.env')
	if os.path.exists(path):
		for line in open(path):
			k, _, v = line.strip().partition('=')
			if k and not k.startswith('#'):
				env[k] = v
	h = os.environ.get('KODI_HOST') or env.get('KODI_HOST')
	p = os.environ.get('KODI_PASS') or env.get('KODI_PASS')
	if not h or not p:
		sys.exit('set KODI_HOST and KODI_PASS (or write them to tools/box.env)')
	return h, p


def ssh(h, p, cmd, stdin=None):
	return subprocess.run(['sshpass', '-e', 'ssh', '-o', 'StrictHostKeyChecking=accept-new', h, cmd], input=stdin,
	                      env=dict(os.environ, SSHPASS=p), stdout=subprocess.PIPE, check=True).stdout


def run(a):
	h, p = host()
	for name in ('bench_box.py', 'bench_srclist.py', 'bench_mode.py'):
		with open(os.path.join(ROOT, 'tools', name), 'rb') as f:
			ssh(h, p, 'mkdir -p %s && cat > %s/%s' % (BOX, BOX, name), f.read())
	if a.quick:
		a.rounds, a.only = 1, a.only or QUICK
	cmd = 'python3 %s/bench_box.py --rounds %d' % (BOX, a.rounds) + (' --only %s' % a.only if a.only else '')
	if a.lite:
		mode(h, p, 'lite')
	try:
		result = json.loads(ssh(h, p, cmd))
	finally:
		if a.lite:
			mode(h, p, 'standard')
	os.makedirs(OUT, exist_ok=True)
	with open(os.path.join(OUT, a.label + '.json'), 'w') as f:
		json.dump(result, f, indent=1)
	print('saved', os.path.relpath(os.path.join(OUT, a.label + '.json'), ROOT))
	table([a.label])


def mode(h, p, which):
	"""Lumen in Lite or Standard, as the gear menu switches it (bench_mode.py); waits for the skin to reload."""
	print('switching to %s' % which, flush=True)
	ssh(h, p, 'kodi-send -a "RunScript(%s/bench_mode.py,%s)" >/dev/null; sleep 25' % (BOX, which))


def median(rounds, k):
	v = [r[k] for r in rounds if isinstance(r.get(k), (int, float))]
	return statistics.median(v) if v else None


def table(labels):
	runs = []
	for label in labels:
		with open(os.path.join(OUT, label + '.json')) as f:
			runs.append(json.load(f))
	for label, r in zip(labels, runs):
		b = r.get('_box', {})
		print('%s: Kodi %s, skin %s, plugin %s, GUI %s, lite %s, %s' % (label, b.get('kodi', '?').split(' ')[0], b.get('skin'),
		      b.get('plugin'), b.get('gui'), b.get('lite'), b.get('when')))
	scenarios = [s for s in runs[0] if not s.startswith('_')]
	width = max(18, *(len(x) for x in labels))
	for s in scenarios:
		print('\n%s' % s)
		print('  %-12s' % '' + ''.join('%*s' % (width + 2, x) for x in labels))
		for k in ORDER:
			vals = [median(r.get(s, []), k) for r in runs]
			if all(v is None for v in vals):
				continue
			cells = []
			for i, v in enumerate(vals):
				if v is None:
					cells.append('%*s' % (width + 2, '—'))
					continue
				text = ('%.3f' if k.startswith(('t_', 'call')) else '%.1f') % v
				base = vals[0]
				if i and base:
					change = (v - base) / base * 100
					better = (change < 0) == (k in LOWER_IS_BETTER)
					text += ' (%+.0f%%%s)' % (change, '' if abs(change) < 3 else ' ✓' if better else ' ✗')
				cells.append('%*s' % (width + 2, text))
			print('  %-12s' % k + ''.join(cells))


def main():
	ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	sub = ap.add_subparsers(dest='cmd', required=True)
	r = sub.add_parser('run')
	r.add_argument('label')
	r.add_argument('--rounds', type=int, default=3)
	r.add_argument('--only', default='')
	r.add_argument('--quick', action='store_true', help='one round of %s (about 4 minutes)' % QUICK)
	r.add_argument('--lite', action='store_true', help='in Lite mode: switched on before, back to Standard after')
	c = sub.add_parser('compare')
	c.add_argument('labels', nargs='+')
	a = ap.parse_args()
	if a.cmd == 'run':
		run(a)
	else:
		table(a.labels)


if __name__ == '__main__':
	main()
