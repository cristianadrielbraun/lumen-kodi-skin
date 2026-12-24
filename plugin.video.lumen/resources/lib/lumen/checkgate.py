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
  - one check at a time, in all: the source list's and the checks ahead together;
  - on Real-Debrid 20 seconds between checks;
  - at most Lumen settings > Playback > Sources > Checks per 5 minutes on each service (AIOStreams sources count as theirs;
    plain web streams: no limit).
No pause after failed checks: through POV a refused call and a file it can't play (a Blu-ray disc copy, a torrent
with no single video file) look the same, no link, and the top sources of a 4K film are often disc copies. The
budget above already caps what a refusing service costs.
The counts live in a Home window property, so the source list and the checks ahead (POV's process too) share them.
"""
import json
import threading
import time
import uuid

import xbmc
import xbmcgui

PROP = 'lumen.checks'  # Home window property: {log: {service: [times]}, run: {service: {token: time}}}
WINDOW = 300  # seconds: the span Checks per 5 minutes counts over
STALE = 75  # a check still marked running after this is a leftover (its POV call was stopped mid-check); a real one
           # takes a few seconds: the link, then reads of 20 s at most
GAP = {'realdebrid': 20}
CLOUD = {'rd': 'realdebrid', 'ad': 'alldebrid', 'pm': 'premiumize', 'tb': 'torbox', 'oc': 'offcloud'}
LIST_LOOK, AHEAD_LOOK, BUDGET = 'lumen_list_look', 'lumen_ahead_look', 'lumen_check_budget'
DEFAULT_LIST, DEFAULT_AHEAD, DEFAULT_BUDGET = 0, 6, 40
TOP_MAX = 10
_lock = threading.Lock()


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] checks: %s' % msg, level)


# settings (Lumen settings > Playback > Sources)
def _string(name):
	return xbmc.getInfoLabel('Skin.String(%s)' % name)


def _int(name, default):
	try:
		return int(_string(name) or default)
	except ValueError:
		return default


def _top(name, default):
	return max(0, min(TOP_MAX, _int(name, default)))


def list_top():
	"""Look inside in the source list: 0 = only the one I stop on, else that one and the top N of the list as shown."""
	return _top(LIST_LOOK, DEFAULT_LIST)


def ahead_top():
	"""Look inside ahead: the top N of the list Find sources ahead gets; 0 = nothing (the search only)."""
	return _top(AHEAD_LOOK, DEFAULT_AHEAD)


def migrate():
	"""Once, from the settings before 0.8.18: Check sources (lumen_check_mode: focus | auto) and Sources to look
	inside (lumen_precheck_top, for the list and ahead). Check sources ahead (lumen_precheck_off) stays: it is Find
	sources ahead now."""
	old_mode, old_top = _string('lumen_check_mode'), _string('lumen_precheck_top')
	if not (old_mode or old_top):
		return
	top = old_top or str(DEFAULT_AHEAD)
	if not _string(LIST_LOOK) and old_mode == 'auto':
		xbmc.executebuiltin('Skin.SetString(%s,%s)' % (LIST_LOOK, top))
	if not _string(AHEAD_LOOK) and old_top:
		xbmc.executebuiltin('Skin.SetString(%s,%s)' % (AHEAD_LOOK, top))
	for name in ('lumen_check_mode', 'lumen_precheck_top'):
		xbmc.executebuiltin('Skin.Reset(%s)' % name)
	log('settings carried over: list %s, ahead top %s' % ('top ' + top if old_mode == 'auto' else 'the one I stop on', top))


def budget():
	return _int(BUDGET, DEFAULT_BUDGET)


def service(item):
	"""The service a source's check uses: a DEBRIDS key, 'direct' (a plain web stream, no service) or 'other'. An
	AIOStreams source counts as its service (POV keeps it in 'debrid'): its link points at the AIOStreams server,
	which adds the torrent to your account and asks for the download link when the link is first read."""
	sp = item.get('scrape_provider') or ''
	if sp == 'aiostreams':
		svc = (item.get('debrid') or '').lower()
		return svc if svc and svc != 'direct' else 'direct'
	if sp.endswith('_cloud'):
		return CLOUD.get(sp[:-len('_cloud')], 'other')
	return item.get('debrid') or 'other'


# the shared counts
def _load(now):
	try:
		s = json.loads(xbmcgui.Window(10000).getProperty(PROP) or '{}')
	except ValueError:
		s = {}
	s = {'log': {k: [t for t in v if now - t < WINDOW] for k, v in s.get('log', {}).items()},
	     'run': {k: {tok: t for tok, t in v.items() if now - t < STALE} for k, v in s.get('run', {}).items()}}
	return s


def _save(s):
	xbmcgui.Window(10000).setProperty(PROP, json.dumps(s))


def _blocked(s, svc, now):
	"""Why svc can't start a check now: 'budget', 'busy' (others running), 'gap' (Real-Debrid's 20 s) or None."""
	done = s['log'].get(svc, [])
	if svc != 'direct' and len(done) >= budget():
		return 'budget'
	if any(s['run'].values()):  # one check at a time, in all
		return 'busy'
	gap = GAP.get(svc)
	if gap and done and now - done[-1] < gap:
		return 'gap'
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


def release(svc, token):
	"""A check on svc ended."""
	with _lock:
		s = _load(time.time())
		s['run'].get(svc, {}).pop(token, None)
		_save(s)


def why(svc):
	"""Why a check on svc waits now ('budget', 'busy', 'gap'), for the source list's panel; None if it needn't."""
	now = time.time()
	with _lock:
		return _blocked(_load(now), svc, now)
