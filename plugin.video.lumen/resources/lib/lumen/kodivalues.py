"""How Kodi's own settings are set now, for the settings' first page (skin.lumen Settings.xml, tools/build_pages.py: HUB_VALUES).

A skin can ask Kodi whether a setting is on, but not for the value of any other. show() asks for two or three of each section and
writes a line per section on Home, as 'Refresh rate: Always  •  Audio: Original language': lumen.kodi.player, .media, .interface,
.system, .services, .tv and .games. The names are Lumen's, short (Kodi's own can take a whole line); the values are in Kodi's words.
The service calls it a while after it starts and each time the page opens (the page sends NotifyAll kodi_values), so a value changed
in a section shows as you come back.

One setting at a time, with Settings.GetSettingValue: it only reads. Settings.GetSettings, which has the values' names too, makes Kodi
list each setting's choices again, and a value that isn't among them at that moment is CHANGED (Setting.cpp, UpdateDynamicOptions):
the audio device goes to the first one while the receiver is off, the screen can switch, and Kodi can freeze if its settings close
meanwhile. So never here, whatever it would save.
"""
import json
import re

import xbmc
import xbmcaddon
import xbmcgui

from lumen.lang import t

DOT = '  \u2022  '
# section: what its line says, in order: (Lumen's name for it, the setting). Not every Kodi has them all
SHOWN = {
	'player': (('Refresh rate', 'videoplayer.adjustrefreshrate'), ('Audio', 'locale.audiolanguage')),
	'media': (('Update at startup', 'videolibrary.updateonstartup'), ('Hidden files', 'filelists.showhidden')),
	'interface': (('Skin', 'lookandfeel.skin'), ('Screensaver', 'screensaver.mode')),
	'system': (('Audio passthrough', 'audiooutput.passthrough'),),
	'services': (('Web control', 'services.webserver'), ('UPnP', 'services.upnp'), ('AirPlay', 'services.airplay')),
	'games': (('Autosave', 'gamesgeneral.enableautosave'), ('Rewind', 'gamesgeneral.enablerewind')),
}
# values Kodi has a name for: the number of its text (system/settings/settings.xml, LangInfo.cpp). A language is its own name
NAMES = {
	'videoplayer.adjustrefreshrate': {0: 351, 1: 36035, 2: 36036, 3: 36050},
	'locale.audiolanguage': {'mediadefault': 307, 'original': 308, 'default': 309},
}
ADDON_SETTINGS = 10140  # Kodi's window
ADDONS = ('lookandfeel.skin', 'screensaver.mode')  # the value is an add-on


def _rpc(method, **params):
	try:
		return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result') or {}
	except ValueError:
		return {}


def text(setting, value):
	"""A setting's value in words, as its row in Kodi shows it."""
	if setting in ADDONS:
		found = _rpc('Addons.GetAddonDetails', addonid=value, properties=['name']) if value else {}
		return (found.get('addon') or {}).get('name') or t('None')
	names = NAMES.get(setting, {})
	if value in names:
		return xbmc.getLocalizedString(names[value]).strip()
	return '' if isinstance(value, int) else str(value).strip()  # a number Lumen has no name for: nothing


def said(name, setting):
	"""'Refresh rate: Always'; '' for a setting this Kodi doesn't have."""
	value = _rpc('Settings.GetSettingValue', setting=setting).get('value')
	if value is None:
		return ''
	if isinstance(value, bool):
		return (t('%s: On') if value else t('%s: Off')) % t(name)
	value = text(setting, value)
	return value and '%s: %s' % (t(name), value)


def screen():
	"""'Screen: 3840x2160, 60 Hz': what is on now (Kodi says '3840x2160 @ 60.00 Hz - Full screen')"""
	now = re.match(r'(\d+)\s*x\s*(\d+)\s*@\s*([\d.]+)', xbmc.getInfoLabel('System.ScreenResolution'))
	return now and '%s: %sx%s, %g Hz' % (t('Screen'), now[1], now[2], round(float(now[3]), 2))


def lines():
	"""{section: its line}"""
	out = {page: [said(*one) for one in wanted] for page, wanted in SHOWN.items()}
	out['system'].insert(0, screen())
	out = {page: DOT.join(filter(None, said_)) for page, said_ in out.items()}
	clients = _rpc('Addons.GetAddons', type='xbmc.pvrclient', enabled=True, properties=['name']).get('addons') or ()
	out['tv'] = ', '.join(c['name'] for c in clients) or t('No TV add-on yet')
	return out


def show():
	home = xbmcgui.Window(10000)
	for page, line in lines().items():
		home.setProperty('lumen.kodi.' + page, line)
	# the add-ons' page says of one that it updates by itself: only when Kodi does that at all (0: installs updates; 1: tells; 2: never)
	home.setProperty('lumen.kodi.addons', 'auto' if _rpc('Settings.GetSettingValue', setting='general.addonupdates').get('value') == 0 else '')


def addon():
	"""The name and the icon of the add-on whose settings are open (DialogAddonSettings.xml), which Kodi only gives the id of:
	lumen.addon.id, .name and .icon on Home. The id last: the page shows the other two once it is this add-on's."""
	home, id = xbmcgui.Window(10000), xbmcgui.Window(ADDON_SETTINGS).getProperty('Addon.ID')
	if not id or home.getProperty('lumen.addon.id') == id:
		return
	home.clearProperty('lumen.addon.id')
	one = xbmcaddon.Addon(id)
	home.setProperty('lumen.addon.name', one.getAddonInfo('name'))
	home.setProperty('lumen.addon.icon', one.getAddonInfo('icon'))
	home.setProperty('lumen.addon.id', id)
