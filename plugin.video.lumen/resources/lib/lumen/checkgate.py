"""Paces the source checks (sourcelist.py: the source list's checks and the checks ahead) so they stay inside each
debrid service's limits. A check resolves the source as Play does, then reads the file's header (probe.py): on
TorBox that is about four API calls, one of them a download link (requestdl); on Real-Debrid a torrent add.

What is known about the limits (2026-12):
  TorBox       300 calls a minute per API key; 60 uncached torrent adds an hour (official). Download links: about 100
               in any 5 minutes, then every call refused for about 5 minutes (measured by Debrid Media Manager,
               2026-08). Play needs a download link too, so checks must leave room for it.
  Real-Debrid  250 calls a minute (official). Two torrent adds need about 20 seconds between them; faster ones are
               refused for minutes (measured by Debrid Media Manager, 2026-08).
  Others       nothing published that Lumen relies on.

The rules here:
  - several checks at once only on TorBox and for streams that come with their link (AIOStreams), up to Lumen
    settings > Sources > Checks at once; Real-Debrid one at a time, 20 seconds apart; every other service one at a
    time. With Check several at once off, one check at a time in all;
  - at most Lumen settings > Sources > Checks per 5 minutes on each service (streams with their link: no limit);
  - after FAILS checks in a row on a service that got no link, its checks pause for PAUSE seconds.
The counts live in a Home window property, so the source list and the checks ahead (POV's process too) share them.
"""
import json
import threading
import time
import uuid

import xbmc
import xbmcgui

PROP = 'lumen.checks'  # Home window property: {log: {service: [times]}, run: {service: {token: time}}, fails, pause}
WINDOW = 300  # seconds: the span Checks per 5 minutes counts over
PAUSE = 300
FAILS = 3
STALE = 180  # a check still marked running after this is a leftover (Kodi was stopped mid-check)
PARALLEL = ('torbox', 'direct')
GAP = {'realdebrid': 20}
CLOUD = {'rd': 'realdebrid', 'ad': 'alldebrid', 'pm': 'premiumize', 'tb': 'torbox', 'oc': 'offcloud'}
MODE, ONE, AT_ONCE, BUDGET = 'lumen_check_mode', 'lumen_check_one', 'lumen_check_at_once', 'lumen_check_budget'
DEFAULT_AT_ONCE, DEFAULT_BUDGET = 3, 40
_lock = threading.Lock()


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] checks: %s' % msg, level)


# settings (Lumen settings > Sources)
def _string(name):
	return xbmc.getInfoLabel('Skin.String(%s)' % name)


def _int(name, default):
	try:
		return int(_string(name) or default)
	except ValueError:
		return default


def automatic():
	"""Check sources: Automatically (the source list checks the cached sources by itself, from the top)."""
	return _string(MODE) == 'auto'


def several():
	return not xbmc.getCondVisibility('Skin.HasSetting(%s)' % ONE)


def at_once():
	return _int(AT_ONCE, DEFAULT_AT_ONCE) if several() else 1


def budget():
	return _int(BUDGET, DEFAULT_BUDGET)


def service(item):
	"""The service a source's check calls: a DEBRIDS key, 'direct' (a stream with its link) or 'other'."""
	sp = item.get('scrape_provider') or ''
	if sp == 'aiostreams':
		return 'direct'
	if sp.endswith('_cloud'):
		return CLOUD.get(sp[:-len('_cloud')], 'other')
	return item.get('debrid') or 'other'


# the shared counts
def _load(now):
	try:
		s = json.loads(xbmcgui.Window(10000).getProperty(PROP) or '{}')
	except ValueError:
		s = {}
	for k in ('log', 'run', 'fails', 'pause'):
		s.setdefault(k, {})
	s['log'] = {k: [t for t in v if now - t < WINDOW] for k, v in s['log'].items()}
	s['run'] = {k: {tok: t for tok, t in v.items() if now - t < STALE} for k, v in s['run'].items()}
	s['pause'] = {k: v for k, v in s['pause'].items() if v > now}
	return s


def _save(s):
	xbmcgui.Window(10000).setProperty(PROP, json.dumps(s))


def _blocked(s, svc, now):
	"""Why svc can't start a check now: 'pause', 'budget', 'busy' or None."""
	if svc in s['pause']:
		return 'pause'
	done = s['log'].get(svc, [])
	if svc != 'direct' and len(done) >= budget():
		return 'budget'
	running = s['run'].get(svc, {})
	if not several() and any(s['run'].values()):
		return 'busy'
	if len(running) >= (at_once() if svc in PARALLEL else 1):
		return 'busy'
	gap = GAP.get(svc)
	if gap and done and now - done[-1] < gap:
		return 'busy'
	return None


def acquire(svc):
	"""Room for one more check on svc now: records it and returns its token; None when it has to wait."""
	now = time.time()
	with _lock:
		s = _load(now)
		if _blocked(s, svc, now):
			return None
		token = uuid.uuid4().hex  # unique even for checks started in the same instant
		s['run'].setdefault(svc, {})[token] = now
		s['log'].setdefault(svc, []).append(now)
		_save(s)
		return token


def release(svc, token, resolved=True):
	"""A check on svc ended. resolved False: the service gave no link for a source it says is ready, which is what a
	refused call looks like through POV; FAILS of those in a row pause the service's checks."""
	now = time.time()
	with _lock:
		s = _load(now)
		s['run'].get(svc, {}).pop(token, None)
		fails = 0 if resolved else s['fails'].get(svc, 0) + 1
		if fails >= FAILS:
			s['pause'][svc], fails = now + PAUSE, 0
			log('%s gave no link %d times in a row: checks on it pause for %d s' % (svc, FAILS, PAUSE), xbmc.LOGWARNING)
		s['fails'][svc] = fails
		_save(s)


def why(svc):
	"""Why a check on svc waits now ('pause', 'budget', 'busy'), for the source list's panel; None if it needn't."""
	now = time.time()
	with _lock:
		return _blocked(_load(now), svc, now)
