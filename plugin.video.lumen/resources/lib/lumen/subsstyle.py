"""How subtitles look: Settings > Subtitles in Lumen's settings page, a few presets over Kodi's own settings.

The values live in Kodi (Settings > Player > Subtitles: subtitles.fontsize, colorpick, style, backgroundtype,
bordersize, marginvertical, overridestyles), so Kodi's dialogs and Lumen's rows always agree; a value set in
Kodi that isn't one of the presets shows as it is ("46") and the next press moves to the nearest preset.

  action=subs_style&row=<row>: one press on a row, the next preset (Bold and Styled subtitles: on / off).
  action=subs_style&row=reset: Kodi's defaults for every value here.
publish() writes what the rows show in Window(Home).Property(lumen.subst.<row>) (the service calls it while the
settings page is open, and after every press).

Kodi only lets the position change while nothing plays; the outline is unused with a box background.
"""
import json

import xbmc
import xbmcgui

PROP = 'lumen.subst.'

# row: (Kodi setting, [(value, label)], Kodi's default)
PRESETS = {
	'size': ('subtitles.fontsize', [(34, 'Small'), (42, 'Medium'), (50, 'Large'), (58, 'Extra large')], 42),
	'color': ('subtitles.colorpick', [('FFFFFFFF', 'White'), ('FFFFFF00', 'Yellow'), ('FFD0D0D0', 'Light grey')], 'FFFFFFFF'),
	'background': ('subtitles.backgroundtype', [(0, 'Outline'), (1, 'Shadow'), (2, 'Box')], 0),
	'outline': ('subtitles.bordersize', [(15, 'Thin'), (25, 'Normal'), (40, 'Thick')], 25),
	'position': ('subtitles.marginvertical', [(2.0, 'Lower'), (4.95, 'Normal'), (10.0, 'Higher'), (16.0, 'Highest')], 4.95),
}
OTHER = {3: 'Square box'}  # background values Kodi has and the presets skip
STYLE, OVERRIDE = 'subtitles.style', 'subtitles.overridestyles'  # bold: bit 1 of the style; styled (ASS) subtitles


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] subtitle style: %s' % msg, level)


def _rpc(method, **params):
	res = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
	if 'error' in res:
		raise RuntimeError('%s %s: %s' % (method, params.get('setting'), res['error'].get('message')))
	return res.get('result')


def get(setting):
	try:
		return (_rpc('Settings.GetSettingValue', setting=setting) or {}).get('value')
	except (RuntimeError, ValueError):
		return None


def put(setting, value):
	_rpc('Settings.SetSettingValue', setting=setting, value=value)
	log('%s = %r' % (setting, value))


def _same(a, b):
	if isinstance(b, float) or isinstance(a, float):
		try:
			return abs(float(a) - float(b)) < 0.01
		except (TypeError, ValueError):
			return False
	return str(a).upper() == str(b).upper()


def _label(row, value):
	from lumen.lang import t
	setting, presets, _ = PRESETS[row]
	for v, label in presets:
		if _same(value, v):
			return t(label)
	if row == 'background' and value in OTHER:
		return t(OTHER[value])
	if row == 'color' and isinstance(value, str):
		return '#' + value[2:]
	if row == 'position' and value is not None:
		return '%g%%' % float(value)
	return '' if value is None else str(value)


def _next(row, value):
	"""The preset after `value`; for a value that is no preset, the first preset above it (or the first)."""
	presets = [v for v, _ in PRESETS[row][1]]
	for i, v in enumerate(presets):
		if _same(value, v):
			return presets[(i + 1) % len(presets)]
	if row == 'color' or value is None:
		return presets[0]
	above = [v for v in presets if v > value]
	return above[0] if above else presets[0]


def press(params):
	"""action=subs_style&row=: the next preset for that row, or Kodi's defaults (row=reset)."""
	row = params.get('row')
	if row == 'show':  # the settings page opened: only what the rows show
		return publish()
	try:
		if row == 'reset':
			_reset()
		elif row == 'bold':
			style = int(get(STYLE) or 0)
			put(STYLE, style ^ 1)  # keeps italic
		elif row == 'styled':
			put(OVERRIDE, 0 if int(get(OVERRIDE) or 0) else 2)  # on: Lumen's look on styled (ASS) subtitles too
		elif row in PRESETS:
			if row == 'position' and xbmc.getCondVisibility('Player.HasVideo'):
				from lumen.lang import t
				xbmcgui.Dialog().notification(t('Subtitles'), t('The position can be changed when nothing is playing.'),
				                              xbmcgui.NOTIFICATION_INFO, 3500, False)
				return
			setting = PRESETS[row][0]
			put(setting, _next(row, get(setting)))
	except RuntimeError as e:
		log(str(e), xbmc.LOGWARNING)
	publish()


def _reset():
	for row, (setting, _, default) in PRESETS.items():
		if row == 'position' and xbmc.getCondVisibility('Player.HasVideo'):
			continue
		if not _same(get(setting), default):
			put(setting, default)
	if int(get(STYLE) or 0):
		put(STYLE, 0)


def publish():
	"""What the rows show, as Home properties: lumen.subst.<row> (text), .bold / .styled / .box ('1' or ''). And for the picture beside
	them that shows the look (tools/build_settings.py: look()) the values as numbers: .argb, .px, .up (percent), .back and .edge."""
	home = xbmcgui.Window(10000)
	values = {row: get(spec[0]) for row, spec in PRESETS.items()}
	shown = {row: _label(row, v) for row, v in values.items()}
	shown['bold'] = '1' if int(get(STYLE) or 0) & 1 else ''
	shown['styled'] = '1' if int(get(OVERRIDE) or 0) in (2, 3) else ''
	shown['box'] = '1' if values['background'] in (2, 3) else ''
	shown.update({key: '' if values[row] is None else str(values[row]) for key, row in (
		('argb', 'color'), ('px', 'size'), ('back', 'background'), ('edge', 'outline'))})
	shown['up'] = '' if values['position'] is None else '%.0f' % float(values['position'])
	for key, text in shown.items():
		if home.getProperty(PROP + key) != text:
			home.setProperty(PROP + key, text)
