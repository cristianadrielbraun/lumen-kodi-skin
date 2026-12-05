"""Trim the CoreELEC box down to what Lumen needs. Runs ON the box:

    python3 optimize.py apply    # records previous state in /storage/.lumen/optimize-undo.json first
    python3 optimize.py undo     # restores exactly what apply changed

Nothing is uninstalled: addons are disabled, settings and services switched off.
"""
import base64
import json
import os
import re
import subprocess
import sys
import urllib.request

UNDO = '/storage/.lumen/optimize-undo.json'

# Addons to disable. Kept on purpose: POV + its modules, Lumen, a4kSubtitles, Up Next, inputstreams,
# CoreELEC settings/driver tools, the Nimbus and Estuary skins (fallback).
ADDONS = [
	# background services of helpers for other skins / unused features
	'script.embuary.helper', 'script.embuary.info', 'script.fentastic.helper', 'script.nimbus.helper',
	'script.metadata.editor', 'script.module.pvr.artwork', 'service.library.data.provider',
	'script.skin.helper.skinbackup', 'script.cu.lrclyrics', 'script.tinyppi',
	'plugin.video.youtube', 'script.codex.subtitle',
	# unused programs / skin tools
	'skin.avdvplus.estuary', 'plugin.library.node.editor', 'plugin.program.autocompletion', 'script.globalsearch',
	'script.wikipedia', 'script.speedtester', 'script.texturemaker', 'script.swan.helper', 'script.skinvariables',
	'script.skinhelper', 'script.keymap', 'script.image.resource.select', 'script.favourites',
	# repositories checked at every start (funstersplace is plain HTTP)
	'repository.funstersplace', 'repository.thecrew', 'repository.marduk', 'repository.ivarbrandt',
	'repository.jurialmunkey', 'repository.kodinerds',
	# image packs for old skins
	'resource.images.languageflags.colour', 'resource.images.moviecountryicons.maps',
	'resource.images.moviegenrefanart.metrocity', 'resource.images.moviegenrefanart.panel',
	'resource.images.moviegenrefanart.wall-dark-grey', 'resource.images.moviegenreicons.arctic.zephyr',
	'resource.images.moviegenreicons.estuarymod', 'resource.images.moviegenreicons.grey',
	'resource.images.moviegenreicons.horizon', 'resource.images.moviegenreicons.poster',
	'resource.images.moviegenreicons.transparent', 'resource.images.moviegenreicons.white',
	'resource.images.moviegenreicons.xzener-flat', 'resource.images.recordlabels.white', 'resource.images.skin.swan',
	'resource.images.skinbackgrounds.clear', 'resource.images.skinbackgrounds.silver',
	'resource.images.skinbackgrounds.titanium', 'resource.images.skinbackgrounds.wallsquare',
	'resource.images.skinbackgrounds.zigzag', 'resource.images.skinicons.wide', 'resource.images.skinthemes.aeonmq',
	'resource.images.studios.coloured', 'resource.images.studios.white', 'resource.images.weatherfanart.multi',
	'resource.images.weathericons.default', 'resource.images.weathericons.outline-hd',
	'resource.images.weathericons.white', 'resource.uisounds.embuary',
]

# Kodi settings: id -> new value (order matters: sound skin must change before its addon is disabled)
SETTINGS = [
	('lookandfeel.soundskin', ''),
	('myvideos.extractthumb', False),
	('myvideos.extractflags', False),
	('myvideos.extractchapterthumbs', False),
	('eventlog.enabled', False),
	('input.enablejoystick', False),
	('services.airplay', False),
	('services.zeroconf', False),
]

# CoreELEC service toggles live in /storage/.cache/services/<name>.conf (present = enabled)
SERVICES = [('avahi', 'avahi-daemon.service')]
UNITS = ['debug-shell.service']


def _auth():
	g = open('/storage/.kodi/userdata/guisettings.xml').read()
	val = lambda k, d='': (re.search(r'id="%s"[^>]*>([^<]*)' % k, g) or [None, d])[1]
	return base64.b64encode(('%s:%s' % (val('services.webserverusername', 'kodi'), val('services.webserverpassword'))).encode()).decode()


AUTH = _auth()


def rpc(method, params=None):
	body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}).encode()
	req = urllib.request.Request('http://127.0.0.1:8080/jsonrpc', body, {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
	out = json.load(urllib.request.urlopen(req, timeout=60))
	if 'error' in out:
		raise RuntimeError('%s: %s' % (method, out['error']))
	return out['result']


def sh(*cmd):
	return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def apply():
	if os.path.exists(UNDO):
		sys.exit('already applied (%s exists); run "undo" first' % UNDO)
	undo = {'settings': {}, 'addons': [], 'services': [], 'units': []}
	for sid, value in SETTINGS:
		undo['settings'][sid] = rpc('Settings.GetSettingValue', {'setting': sid})['value']
	enabled = {a['addonid'] for a in rpc('Addons.GetAddons', {'enabled': True})['addons']}
	undo['addons'] = [a for a in ADDONS if a in enabled]
	for name, unit in SERVICES:
		if os.path.exists('/storage/.cache/services/%s.conf' % name):
			undo['services'].append(name)
	for unit in UNITS:
		if sh('systemctl', 'is-active', unit) == 'active':
			undo['units'].append(unit)
	json.dump(undo, open(UNDO, 'w'), indent=1)  # saved before touching anything

	for sid, value in SETTINGS:
		rpc('Settings.SetSettingValue', {'setting': sid, 'value': value})
		print('setting %-32s -> %r' % (sid, value))
	done, refused = [], []
	for addon in undo['addons']:
		try:
			rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': False})
			done.append(addon)
		except RuntimeError:
			refused.append(addon)  # e.g. system addons Kodi won't disable
	undo['addons'] = done
	json.dump(undo, open(UNDO, 'w'), indent=1)
	print('disabled %d addons%s' % (len(done), ('; Kodi refused: ' + ', '.join(refused)) if refused else ''))
	for name in undo['services']:
		os.rename('/storage/.cache/services/%s.conf' % name, '/storage/.cache/services/%s.disabled' % name)
		sh('systemctl', 'stop', dict(SERVICES)[name])
		print('service %s off' % name)
	for unit in undo['units']:
		sh('systemctl', 'stop', unit)
		sh('systemctl', 'mask', unit)
		print('unit %s stopped + masked' % unit)


def undo():
	if not os.path.exists(UNDO):
		sys.exit('nothing to undo')
	state = json.load(open(UNDO))
	for unit in state['units']:
		sh('systemctl', 'unmask', unit)
		sh('systemctl', 'start', unit)
	for name in state['services']:
		off = '/storage/.cache/services/%s.disabled' % name
		if os.path.exists(off):  # an interrupted apply may not have got this far
			os.rename(off, '/storage/.cache/services/%s.conf' % name)
		sh('systemctl', 'start', dict(SERVICES)[name])
	for addon in state['addons']:
		try:
			rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': True})
		except RuntimeError:
			print('could not re-enable', addon)
	for sid, value in reversed(list(state['settings'].items())):
		rpc('Settings.SetSettingValue', {'setting': sid, 'value': value})
	os.remove(UNDO)
	print('restored %d settings, %d addons, %d services, %d units' % (len(state['settings']), len(state['addons']), len(state['services']), len(state['units'])))


if __name__ == '__main__':
	{'apply': apply, 'undo': undo}[sys.argv[1] if len(sys.argv) > 1 else 'apply']()
