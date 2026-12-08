#!/usr/bin/env python3
"""Box maintenance, runs outside Kodi as a systemd service (lumen-watchdog.service) so it works while Kodi is stuck.

- Wi-Fi: checks the gateway every 30 s; when it is unreachable, escalates: reconnect -> restart connman ->
  restart the Wi-Fi radio -> reboot (only when nothing is playing). Replaces the old wifi-watchdog, which
  never reconnected: it took the 3rd word of `connmanctl services` as the service id, and the SSID has a space.
- Kodi: the Lumen service writes a heartbeat (HEARTBEAT) saying when Kodi's main thread last ran a queued
  no-op. If the main thread is stuck for UI_SNAPSHOT_AFTER, save evidence (thread states, network, log);
  after UI_HUNG_AFTER, restart Kodi. Fallback when there is no fresh heartbeat (Lumen not running): if
  JSON-RPC stops answering for KODI_HUNG_AFTER, restart. (JSON-RPC alone misses UI freezes: it is
  answered by the webserver thread.)
- Stuck in the kernel: when Kodi does not go away after a restart (a thread wedged in the Mali GPU driver
  leaves it a zombie, and then even `reboot` hangs behind it), or a normal reboot has not happened after
  REBOOT_GRACE, force an immediate kernel reboot through /proc/sysrq-trigger. Never in the first
  MIN_UPTIME_FOR_FORCE seconds after boot, so a fault at startup cannot become a reboot loop.
- Nightly: restart Kodi at 05:00 when idle and up for 20 h+ (32-bit Kodi; frees whatever accumulated).
- Evidence: archives kodi.old.log / crash logs at every Kodi start (they are overwritten otherwise), and writes
  a health line every 5 minutes to /storage/.lumen/logs/health.log.

Install / update: tools/box/install-watchdog.sh (from the repo).
"""
import base64
import glob
import json
import os
import re
import shutil
import subprocess
import time
import urllib.request

LOGS = '/storage/.lumen/logs'
HEALTH = os.path.join(LOGS, 'health.log')
KODI_TEMP = '/storage/.kodi/temp'
GUISETTINGS = '/storage/.kodi/userdata/guisettings.xml'

TICK = 15
HEALTH_EVERY = 300
KODI_GRACE = 240  # after Kodi (re)starts, give it time before judging it hung
KODI_HUNG_AFTER = 180
HEARTBEAT = '/storage/.lumen/heartbeat.json'
UI_SNAPSHOT_AFTER = 45
UI_HUNG_AFTER = 120
WIFI_STEPS = ((60, 'reconnect'), (180, 'restart_connman'), (360, 'restart_radio'), (900, 'reboot'))
REBOOT_GRACE = 90
MIN_UPTIME_FOR_FORCE = 600
NIGHTLY_HOUR, NIGHTLY_MIN_UPTIME = 5, 20 * 3600
KEEP_ARCHIVES = 12
HEALTH_MAX = 2 * 1024 * 1024


def log(msg):
	os.makedirs(LOGS, exist_ok=True)
	if os.path.exists(HEALTH) and os.path.getsize(HEALTH) > HEALTH_MAX:
		os.replace(HEALTH, HEALTH + '.1')
	with open(HEALTH, 'a') as f:
		f.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg))


def run(*cmd, timeout=30):
	try:
		return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
	except (subprocess.TimeoutExpired, OSError) as e:
		return 'ERR %s' % e


# ---- probes ------------------------------------------------------------------

def gateway():
	for line in run('ip', 'route').splitlines():
		if line.startswith('default via'):
			return line.split()[2]


def online():
	gw = gateway()
	return bool(gw) and subprocess.call(['ping', '-c', '2', '-W', '2', gw], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0


def wifi_service():
	for line in run('connmanctl', 'services').splitlines():
		words = line.split()
		if words and words[-1].startswith('wifi_') and words[-1].endswith('_managed_psk') and line.startswith('*'):
			return words[-1]  # the id is the LAST word; the SSID before it may contain spaces
	for line in run('connmanctl', 'services').splitlines():
		words = line.split()
		if words and words[-1].startswith('wifi_') and words[-1].endswith('_managed_psk'):
			return words[-1]


def wifi_signal():
	try:
		with open('/proc/net/wireless') as f:
			for line in f:
				if line.strip().startswith('wlan0:'):
					return int(float(line.split()[3]))
	except (OSError, ValueError, IndexError):
		pass


def wifi_rate():
	"""Negotiated Wi-Fi rate, e.g. 'rate=204Mbit'."""
	m = re.search(r'tx bitrate: ([\d.]+)', run('iw', 'dev', 'wlan0', 'link'))
	return 'rate=%sMbit' % m.group(1).split('.')[0] if m else 'rate=?'


REACH = (('tmdb_img', 'image.tmdb.org'), ('rd', 'api.real-debrid.com'), ('mdbl', 'api.mdblist.com'), ('google', 'www.google.com'))


def reachability():
	"""'tmdb_img=ok rd=FAIL ...': can a TCP connection to port 443 be opened (3 s)? The box has been cut off
	from some networks (TMDb's image CDN, Real-Debrid) while other devices on the LAN reach them."""
	import socket
	out = []
	for name, host in REACH:
		try:
			socket.create_connection((host, 443), timeout=3).close()
			out.append('%s=ok' % name)
		except OSError:
			out.append('%s=FAIL' % name)
	return ' '.join(out)


def kodi_pid():
	out = run('pidof', 'kodi.bin').split()
	return int(out[0]) if out else None


def kodi_age(pid):
	"""Seconds since kodi.bin started (from /proc/<pid>/stat field 22, in clock ticks since boot)."""
	try:
		with open('/proc/%d/stat' % pid) as f:
			started = int(f.read().rsplit(')', 1)[1].split()[19]) / os.sysconf('SC_CLK_TCK')
		with open('/proc/uptime') as f:
			return float(f.read().split()[0]) - started
	except (OSError, ValueError, IndexError):
		return 0


def kodi_mem(pid):
	stats = {}
	try:
		with open('/proc/%d/status' % pid) as f:
			for line in f:
				key, _, value = line.partition(':')
				if key in ('VmRSS', 'VmSize', 'Threads'):
					stats[key] = int(value.split()[0])
	except OSError:
		pass
	return stats


def rpc(method, params=None, timeout=10):
	"""Kodi JSON-RPC result, or None if Kodi did not answer."""
	try:
		with open(GUISETTINGS) as f:
			g = f.read()
		val = lambda k, d='': (re.search(r'id="%s"[^>]*>([^<]*)' % k, g) or [None, d])[1]
		auth = base64.b64encode(('%s:%s' % (val('services.webserverusername', 'kodi'), val('services.webserverpassword'))).encode()).decode()
		body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}).encode()
		req = urllib.request.Request('http://127.0.0.1:8080/jsonrpc', body, {'Content-Type': 'application/json', 'Authorization': 'Basic ' + auth})
		with urllib.request.urlopen(req, timeout=timeout) as r:
			return json.load(r).get('result')
	except Exception:
		return None


def heartbeat():
	"""(seconds since the Lumen service last wrote, seconds since Kodi's main thread last responded), or None."""
	try:
		with open(HEARTBEAT) as f:
			beat = json.load(f)
		now = time.time()
		return now - beat['service'], now - beat['gui']
	except (OSError, ValueError, KeyError, TypeError):
		return None


def playing():
	players = rpc('Player.GetActivePlayers')
	return bool(players)


def mem_available():
	with open('/proc/meminfo') as f:
		for line in f:
			if line.startswith('MemAvailable:'):
				return int(line.split()[1]) // 1024


def temperature():
	temps = []
	for path in glob.glob('/sys/class/thermal/thermal_zone*/temp'):
		try:
			with open(path) as f:
				temps.append(int(f.read()) // 1000)
		except (OSError, ValueError):
			pass
	return max(temps) if temps else None


# ---- actions -------------------------------------------------------------------

def archive_logs(reason):
	"""Copy Kodi logs that would otherwise be overwritten; keep the newest KEEP_ARCHIVES."""
	os.makedirs(LOGS, exist_ok=True)
	seen_file = os.path.join(LOGS, '.archived')  # names already archived, so pruned ones are not copied again
	try:
		with open(seen_file) as f:
			seen = set(f.read().split())
	except OSError:
		seen = set()
	for src in [os.path.join(KODI_TEMP, 'kodi.old.log')] + glob.glob(os.path.join(KODI_TEMP, 'kodi_crashlog_*.log')):
		if not os.path.isfile(src):
			continue
		stamp = time.strftime('%Y%m%d-%H%M%S', time.localtime(os.path.getmtime(src)))
		name = '%s-%s' % (stamp, os.path.basename(src))
		if name not in seen:
			shutil.copy2(src, os.path.join(LOGS, name))
			seen.add(name)
			log('archived %s (%s)' % (name, reason))
	with open(seen_file, 'w') as f:
		f.write('\n'.join(sorted(seen)))
	archives = sorted(p for p in glob.glob(os.path.join(LOGS, '*.log')) if os.path.basename(p) != 'health.log')
	for old in archives[:-KEEP_ARCHIVES]:
		os.remove(old)
	for old in sorted(glob.glob(os.path.join(LOGS, '*-stuck.txt')))[:-KEEP_ARCHIVES]:
		os.remove(old)


def save_current_log(tag):
	src = os.path.join(KODI_TEMP, 'kodi.log')
	if os.path.isfile(src):
		shutil.copy2(src, os.path.join(LOGS, '%s-%s-kodi.log' % (time.strftime('%Y%m%d-%H%M%S'), tag)))


def snapshot(pid, reason):
	"""Evidence of a stuck Kodi, taken before anyone pulls the plug: what each thread waits on, network state."""
	name = os.path.join(LOGS, '%s-stuck.txt' % time.strftime('%Y%m%d-%H%M%S'))
	lines = ['reason: %s' % reason, '', '== threads (state, kernel wait channel, cpu ticks)']
	for task in sorted(glob.glob('/proc/%d/task/*' % pid)):
		try:
			with open(task + '/comm') as f:
				comm = f.read().strip()
			with open(task + '/stat') as f:
				fields = f.read().rsplit(')', 1)[1].split()
			with open(task + '/wchan') as f:
				wchan = f.read().strip()
			lines.append('%-8s %-16s %s %-28s utime=%s stime=%s' % (os.path.basename(task), comm, fields[0], wchan, fields[11], fields[12]))
		except (OSError, IndexError):
			pass
	gw = gateway()
	lines += ['', '== network', 'gateway %s ping: %s' % (gw, online()), run('iw', 'dev', 'wlan0', 'link'),
	          'dns api.mdblist.com: %s' % run('nslookup', 'api.mdblist.com', timeout=10).strip()[-200:],
	          'tcp connections: %d' % len(run('cat', '/proc/net/tcp').splitlines()),
	          '', '== memory', run('free', '-m'), '== top', run('top', '-b', '-n', '1')[:3000]]
	with open(name, 'w') as f:
		f.write('\n'.join(lines))
	save_current_log('stuck')
	log('Kodi main thread stuck: %s; evidence in %s' % (reason, os.path.basename(name)))


def uptime():
	try:
		with open('/proc/uptime') as f:
			return float(f.read().split()[0])
	except OSError:
		return 0


def process_state(pid):
	"""'R', 'S', 'D' (uninterruptible, in the kernel), 'Z' (zombie)... or None when the process is gone."""
	try:
		with open('/proc/%d/stat' % pid) as f:
			return f.read().rsplit(')', 1)[1].split()[0]
	except (OSError, IndexError):
		return None


def force_reboot(reason):
	"""Reboot without asking anyone: systemd and Kodi may be blocked in the kernel, which a normal reboot waits on."""
	if uptime() < MIN_UPTIME_FOR_FORCE:
		log('NOT forcing a reboot (%s): booted only %d s ago' % (reason, uptime()))
		return
	log('FORCING a reboot: %s' % reason)
	try:
		with open('/proc/sysrq-trigger', 'w') as f:
			for key, pause in (('s', 3), ('u', 2), ('b', 0)):  # sync disks, remount read-only, reboot
				f.write(key)
				f.flush()
				time.sleep(pause)
	except OSError as e:
		log('  sysrq failed: %s' % e)


def restart_kodi(reason):
	log('restarting Kodi: %s' % reason)
	old = kodi_pid()
	save_current_log(re.sub(r'[^a-z]', '', reason.split()[0]))
	run('systemctl', 'restart', 'kodi', timeout=90)
	state = process_state(old) if old else None
	if state:
		# The old Kodi survived a restart: it is stuck in the kernel (state D/Z), nothing short of a reboot frees it
		snapshot(old, 'Kodi did not exit after a restart (state %s)' % state)
		force_reboot('Kodi stuck in the kernel after a restart (state %s)' % state)


def wifi_action(step):
	service = wifi_service()
	log('wifi recovery: %s (service %s)' % (step, service))
	if step == 'reconnect' and service:
		run('connmanctl', 'disconnect', service)
		time.sleep(2)
		log('  ' + run('connmanctl', 'connect', service, timeout=40).strip())
	elif step == 'restart_connman':
		run('systemctl', 'restart', 'connman', timeout=60)
		time.sleep(10)
		if service:
			run('connmanctl', 'connect', service, timeout=40)
	elif step == 'restart_radio':
		run('connmanctl', 'disable', 'wifi')
		time.sleep(3)
		run('connmanctl', 'enable', 'wifi')
		time.sleep(10)
		service = wifi_service()
		if service:
			run('connmanctl', 'connect', service, timeout=40)
	elif step == 'reboot':
		if playing():
			log('  not rebooting: something is playing')
			return False
		save_current_log('wifi-reboot')
		log('  rebooting: network unreachable for 15 minutes')
		run('sync', timeout=20)
		run('reboot')
		time.sleep(REBOOT_GRACE)  # a normal reboot stops this service long before this returns
		force_reboot('the normal reboot did not happen within %d s' % REBOOT_GRACE)
	return True


# ---- main loop -----------------------------------------------------------------

def main():
	log('watchdog started')
	archive_logs('boot')
	clock = time.monotonic  # durations: the wall clock jumps at boot (no RTC) when NTP syncs
	down_since, wifi_done = None, set()
	unresponsive_since = None
	snapped = False
	last_pid, last_health, nightly_day = None, -HEALTH_EVERY, None
	while True:
		now = clock()

		# Wi-Fi
		if online():
			if down_since:
				log('network back after %d s (signal %s dBm)' % (now - down_since, wifi_signal()))
			down_since, wifi_done = None, set()
		else:
			if not down_since:
				down_since = now
				log('network down (gateway %s unreachable, signal %s dBm, playing %s)' % (gateway(), wifi_signal(), playing()))
			for after, step in WIFI_STEPS:
				if now - down_since >= after and step not in wifi_done:
					if wifi_action(step):
						wifi_done.add(step)
					break

		# Kodi
		pid = kodi_pid()
		if pid and pid != last_pid:
			last_pid = pid
			unresponsive_since, snapped = None, False
			archive_logs('kodi start')
		beat = heartbeat() if pid and kodi_age(pid) > KODI_GRACE else None
		if beat and beat[0] < 90:
			# Lumen's service is alive and reporting: judge the main thread by its heartbeat
			unresponsive_since = None
			stuck = beat[1]
			if stuck < UI_SNAPSHOT_AFTER:
				if snapped:
					log('Kodi main thread responding again')
				snapped = False
			elif not snapped:
				snapped = True
				snapshot(pid, 'no main-thread heartbeat for %d s' % stuck)
			if stuck >= UI_HUNG_AFTER:
				restart_kodi('hang: main thread stuck for %d s' % stuck)
				snapped = False
		elif pid and kodi_age(pid) > KODI_GRACE:
			if rpc('JSONRPC.Ping', timeout=15) is None:
				unresponsive_since = unresponsive_since or now
				if now - unresponsive_since >= 60 and not snapped:
					snapped = True
					snapshot(pid, 'no JSON-RPC answer for %d s' % (now - unresponsive_since))
				if now - unresponsive_since >= KODI_HUNG_AFTER:
					restart_kodi('hang: no JSON-RPC answer for %d s' % (now - unresponsive_since))
					unresponsive_since, snapped = None, False
			else:
				if unresponsive_since:
					log('Kodi answering again after %d s' % (now - unresponsive_since))
				unresponsive_since, snapped = None, False
		if pid and kodi_age(pid) > KODI_GRACE and not unresponsive_since and not snapped:
			local = time.localtime()
			if local.tm_hour == NIGHTLY_HOUR and nightly_day != local.tm_yday and kodi_age(pid) > NIGHTLY_MIN_UPTIME:
				nightly_day = local.tm_yday
				if not playing():
					restart_kodi('nightly maintenance (idle, up %.0f h)' % (kodi_age(pid) / 3600))

		# Health line
		if now - last_health >= HEALTH_EVERY:
			last_health = now
			m = kodi_mem(pid) if pid else {}
			log('health kodi_rss=%sM threads=%s kodi_up=%.1fh mem_avail=%sM temp=%sC wifi=%sdBm %s online=%s playing=%s heartbeat=%s %s' % (
				m.get('VmRSS', 0) // 1024, m.get('Threads'), kodi_age(pid) / 3600 if pid else 0,
				mem_available(), temperature(), wifi_signal(), wifi_rate(), down_since is None, playing() if pid else None,
				'%d/%ds' % beat if beat else None, reachability()))
		time.sleep(TICK)


if __name__ == '__main__':
	main()
