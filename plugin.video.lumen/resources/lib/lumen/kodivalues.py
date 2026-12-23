"""How Kodi's own settings are set now, for the settings' first page (skin.lumen Settings.xml, tools/build_pages.py: HUB_VALUES).

A skin can ask Kodi whether a setting is on, but not for the value of any other. show() asks for two or three of each section and
writes a line per section on Home, as 'Refresh rate: Always  •  Audio: Original language': lumen.kodi.player, .media, .interface,
.system, .services, .tv and .games. The names are Lumen's, short (Kodi's own can take a whole line); the values are in Kodi's words
(JSON-RPC Settings.GetSettings has them, in its language). The service calls it a while after it starts and each time the page opens
(the page sends NotifyAll kodi_values), so a value changed in a section shows as you come back.
"""
import json

import xbmc
import xbmcgui

from lumen.lang import t

DOT = '  \u2022  '
# section: what its line says, in order: (Lumen's name for it, Kodi's section, its category, the setting). Not every Kodi has them all
SHOWN = {
	'player': (('Refresh rate', 'player', 'videoplayer', 'videoplayer.adjustrefreshrate'), ('Audio', 'player', 'language', 'locale.audiolanguage')),
	'media': (('Update at startup', 'media', 'library', 'videolibrary.updateonstartup'), ('Hidden files', 'media', 'filelists', 'filelists.showhidden')),
	'interface': (('Skin', 'interface', 'skin', 'lookandfeel.skin'), ('Screensaver', 'interface', 'screensaver', 'screensaver.mode')),
	'system': (('Screen', 'system', 'display', 'videoscreen.resolution'), ('Audio passthrough', 'system', 'audio', 'audiooutput.passthrough')),
	'services': (('Web control', 'services', 'control', 'services.webserver'), ('UPnP', 'services', 'upnp', 'services.upnp'),
	             ('AirPlay', 'services', 'airplay', 'services.airplay')),
	'games': (('Autosave', 'games', 'gamesgeneral', 'gamesgeneral.enableautosave'), ('Rewind', 'games', 'gamesgeneral', 'gamesgeneral.enablerewind')),
}


def _rpc(method, **params):
	try:
		return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result') or {}
	except ValueError:
		return {}


def text(setting):
	"""A setting's value in words, as its row in Kodi shows it; '' when there are none (a switch: said())."""
	value = setting.get('value')
	for option in setting.get('options') or ():
		if option.get('value') == value:
			return (option.get('label') or '').strip()
	if setting.get('type') == 'addon':
		found = _rpc('Addons.GetAddonDetails', addonid=value, properties=['name']) if value else {}
		return (found.get('addon') or {}).get('name') or t('None')
	return '' if value is None else str(value).strip()


def said(name, setting):
	"""'Refresh rate: Always'; '' for a setting this Kodi doesn't have."""
	if (setting or {}).get('type') == 'boolean':
		return (t('%s: On') if setting.get('value') else t('%s: Off')) % t(name)
	value = text(setting or {})
	return value and '%s: %s' % (t(name), value)


def lines():
	"""{section: its line}"""
	asked = {}

	def setting(section, category, name):
		if (section, category) not in asked:
			got = _rpc('Settings.GetSettings', level='expert', filter={'section': section, 'category': category}).get('settings')
			asked[section, category] = {s['id']: s for s in got or ()}
		return asked[section, category].get(name)
	out = {}
	for page, wanted in SHOWN.items():
		out[page] = DOT.join(filter(None, (said(name, setting(*where)) for name, *where in wanted)))
	clients = _rpc('Addons.GetAddons', type='xbmc.pvrclient', enabled=True, properties=['name']).get('addons') or ()
	out['tv'] = ', '.join(c['name'] for c in clients) or t('No TV add-on yet')
	return out


def show():
	home = xbmcgui.Window(10000)
	for page, line in lines().items():
		home.setProperty('lumen.kodi.' + page, line)
