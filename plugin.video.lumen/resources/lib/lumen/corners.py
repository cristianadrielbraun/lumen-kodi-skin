"""Corners: Round, Soft or Square, for the whole skin or for each section of it.

The skin's own textures are Round. Soft and Square are Kodi skin themes (skin.lumen/media/Soft.xbt, Square.xbt, made
by tools/make_textures.py): a theme's textures replace the skin's ones with the same name, wherever they are used.
Kodi has one theme at a time, so for sections that differ Lumen writes its own theme, media/Custom.xbt, from the
textures of each section's shape, and switches to it. Kodi keeps the textures of a theme it has loaded even when the
file changes, so a new one is written under the other of two names ('Custom', 'Custom 2') and the old one goes.

Settings (skin strings): lumen_corners (round, soft, square; empty: round), lumen_corners_custom (bool),
lumen_corners_<section> (empty: same as lumen_corners)."""
import contextlib
import json
import os
import struct
import zlib

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config
from lumen.lang import t

SHAPES = ('round', 'soft', 'square')
NAMES = {'round': 'Round', 'soft': 'Soft', 'square': 'Square'}
THEME = {'round': 'SKINDEFAULT', 'soft': 'Soft', 'square': 'Square'}
CUSTOM = ('Custom', 'Custom 2')
GLOBAL = 'lumen_corners'
CUSTOM_ON = 'lumen_corners_custom'
FILED = 'lumen_corners_filed'  # skin string: the SECTION_OF that the Custom theme was written with (filed())
SECTIONS = (('tabs', 'Tabs'), ('cards', 'Posters, cards and panels'), ('buttons', 'Buttons and pills'),
            ('lists', 'Settings lists'))
# Which section a texture of the themes belongs to, by the start of its name. The rest: buttons and pills. A texture
# shared by two sections needs a copy under its own name for one of them (make_textures.py: panel.png, list_pill.png).
# A new picture of a card, or a ring around one, has to be named here, or it follows the buttons
SECTION_OF = (
	('tabs', ('lumen/bar_', 'lumen/pill_l.png', 'lumen/pill_r.png', 'lumen/gear_', 'lumen/icon_search', 'lumen/icon_drive', 'lumen/icon_dice', 'lumen/tab_pill.png')),
	('cards', ('lumen/mask_', 'lumen/ring_poster', 'lumen/ring_landscape', 'lumen/ring_square', 'lumen/ring_face', 'lumen/shadow_', 'lumen/chip9',
	           'lumen/grad_rank', 'lumen/skel_line', 'lumen/prog/', 'lumen/subs_chip', 'lumen/badge_', 'lumen/dl_', 'lumen/card', 'lumen/panel.png',
	           'lumen/disc132', 'lumen/over_', 'lumen/slot_', 'lumen/ring_tile', 'lumen/ring_list', 'lumen/ring_style', 'lumen/shade_hero',
	           'lumen/settings/', 'lumen/moon/', 'lumen/lib_', 'default')),
	('lists', ('lumen/circle/', 'circle/', 'lumen/tile/', 'lumen/row_focus', 'lumen/list_', 'lumen/switch_', 'lumen/slider_')),
)


def section_of(name):
	for section, starts in SECTION_OF:
		if name.startswith(starts):
			return section
	return 'buttons'


def filed():
	return '%08x' % zlib.crc32(repr(SECTION_OF).encode('utf-8'))


def _media():
	return xbmcvfs.translatePath('special://skin/media/')


def _rpc(method, **params):
	res = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
	return res.get('result')


def theme():
	return (_rpc('Settings.GetSettingValue', setting='lookandfeel.skintheme') or {}).get('value') or 'SKINDEFAULT'


def _shape(value):
	return value if value in SHAPES else None


def overall():
	return _shape(xbmc.getInfoLabel('Skin.String(%s)' % GLOBAL)) or 'round'


def custom():
	return config.skin_bool(CUSTOM_ON)


def section(key):
	"""A section's own shape, or None: the same as Corners."""
	return _shape(xbmc.getInfoLabel('Skin.String(lumen_corners_%s)' % key))


def wanted(change=None):
	"""{section: shape} the settings ask for, with change ({'base': shape, 'custom': bool, <section>: shape or None})
	over them: skin strings set from Python reach Kodi a moment later."""
	change = change or {}
	base = change.get('base') or overall()
	on = change.get('custom', custom())
	return {key: ((change[key] if key in change else section(key)) or base) if on else base for key, _ in SECTIONS}


# --- the themes' files (Kodi .xbt, version 2: tools/xbt.py writes them) ---------------------------------------------

def _frames(path):
	"""{name: (header without the offset, compressed bytes)} of a bundle, its first frame each."""
	with open(path, 'rb') as f:
		d = f.read()
	if d[:5] != b'XBTF2':
		raise ValueError('not a version 2 texture bundle: %s' % path)
	count, off, out = struct.unpack_from('<I', d, 5)[0], 9, {}
	for _ in range(count):
		name = d[off:off + 256].split(b'\0')[0].decode('utf-8')
		frames = struct.unpack_from('<I', d, off + 260)[0]
		head = d[off + 264:off + 264 + 32]  # width, height, format, packed size, unpacked size, duration
		packed = struct.unpack_from('<Q', d, off + 264 + 12)[0]
		at = struct.unpack_from('<Q', d, off + 264 + 32)[0]
		out[name] = (head, d[at:at + packed])
		off += 264 + frames * 40
	return out


def _write(path, picks):
	names = sorted(picks)
	at = 9 + len(names) * (256 + 8 + 40)
	entries, blobs, there = [], [], {}
	for name in names:
		head, blob = picks[name]
		if blob not in there:  # many of Kodi's names have the same icon: one copy of it
			there[blob] = at
			blobs.append(blob)
			at += len(blob)
		entries.append(name.encode('utf-8').ljust(256, b'\0') + struct.pack('<II', 0, 1) + head + struct.pack('<Q', there[blob]))
	tmp = path + '.tmp'
	with open(tmp, 'wb') as f:
		f.write(b'XBTF2' + struct.pack('<I', len(names)) + b''.join(entries) + b''.join(blobs))
	os.replace(tmp, path)


def build(shapes, name):
	"""media/<name>.xbt: each section's textures in its shape (Round: none, the skin's own)."""
	media = _media()
	sources = {s: _frames(os.path.join(media, THEME[s] + '.xbt')) for s in ('soft', 'square')}
	picks = {}
	for texture in set(sources['soft']) | set(sources['square']):
		shape = shapes[section_of(texture)]
		if shape != 'round' and texture in sources[shape]:  # not there: the same as Round
			picks[texture] = sources[shape][texture]
	_write(os.path.join(media, name + '.xbt'), picks)


def _setting(name):
	return (_rpc('Settings.GetSettingValue', setting=name) or {}).get('value')


def _set_theme(value, ready):
	"""When the theme changes, Kodi gives the colours and font settings the theme's name too (a theme is meant to come
	with a colour file and a font set of that name), and reloads the skin for every such setting that is changed: only
	Arial is put back. Lumen's themes only hold textures, and with a name it doesn't find Kodi uses the skin's own
	colours and its first font set."""
	font = _setting('lookandfeel.font')
	here = ready()
	config.come_back(here)  # Lumen settings comes back on this row
	_rpc('Settings.SetSettingValue', setting='lookandfeel.skintheme', value=value)
	if font in config.FONTS[1:]:
		config.come_back(here)
		_rpc('Settings.SetSettingValue', setting='lookandfeel.font', value=font)


def apply(change=None, *keep):
	"""Puts Kodi's theme in line with the settings (and change: wanted()): a shipped one when every section has the
	same shape, else a Custom theme written for them. Kodi reloads the skin when the theme changes, under Lumen's loading
	sign (config.covered). keep: what to tell Kodi, to keep the choice."""
	shapes = wanted(change)
	now = theme()
	if len(set(shapes.values())) == 1:
		target = THEME[next(iter(shapes.values()))]
	else:
		target = CUSTOM[1] if now == CUSTOM[0] else CUSTOM[0]
	if target == now:
		for does in keep:
			xbmc.executebuiltin(does)
	else:
		# at the service's start (check) the start picture stays
		with config.covered() if keep else contextlib.nullcontext(config.place) as ready:
			for does in keep:
				xbmc.executebuiltin(does)
			if target in CUSTOM:
				build(shapes, target)
				xbmc.executebuiltin('Skin.SetString(%s,%s)' % (FILED, filed()))
			_set_theme(target, ready)
	for name in CUSTOM:  # the one Kodi no longer uses
		path = os.path.join(_media(), name + '.xbt')
		if name != target and os.path.exists(path):
			os.remove(path)


def check():
	"""At the service's start. Kodi's theme set elsewhere (Kodi's own settings) becomes Lumen's Corners; a Custom
	theme gone, older than the shipped ones (a skin update) or with textures in other sections than now (an add-on
	update) is written again."""
	now = theme()
	if now not in CUSTOM:
		shape = next((s for s, v in THEME.items() if v == now), None)
		if shape and (custom() or overall() != shape):
			xbmc.executebuiltin('Skin.SetString(%s,%s)' % (GLOBAL, shape))
			xbmc.executebuiltin('Skin.Reset(%s)' % CUSTOM_ON)
		return
	media = _media()
	path = os.path.join(media, now + '.xbt')
	shipped = max(os.path.getmtime(os.path.join(media, THEME[s] + '.xbt')) for s in ('soft', 'square'))
	if not custom() or not os.path.exists(path) or os.path.getmtime(path) < shipped \
			or xbmc.getInfoLabel('Skin.String(%s)' % FILED) != filed():
		apply()


# --- the settings page's rows -----------------------------------------------------------------------------------

def pick():
	"""action=corners: Corners, for the whole skin."""
	now = overall()
	choice = xbmcgui.Dialog().select(t('Corners'), [t(NAMES[s]) for s in SHAPES], preselect=SHAPES.index(now))
	if choice < 0 or SHAPES[choice] == now:
		return
	apply({'base': SHAPES[choice]}, 'Skin.SetString(%s,%s)' % (GLOBAL, SHAPES[choice]))


def toggle_custom():
	"""action=corners_custom: Corners for each section, on or off."""
	on = not custom()
	apply({'custom': on}, ('Skin.SetBool(%s)' if on else 'Skin.Reset(%s)') % CUSTOM_ON)


def pick_section(key):
	"""action=corners_section&section=<key>: one section's corners, or the same as Corners."""
	label = dict(SECTIONS)[key]
	now = section(key)
	options = ['%s (%s)' % (t('Same as Corners'), t(NAMES[overall()]))] + [t(NAMES[s]) for s in SHAPES]
	choice = xbmcgui.Dialog().select(t(label), options, preselect=SHAPES.index(now) + 1 if now else 0)
	if choice < 0 or (choice == 0 and not now) or (choice and SHAPES[choice - 1] == now):
		return
	shape = SHAPES[choice - 1] if choice else None
	apply({key: shape}, 'Skin.SetString(lumen_corners_%s,%s)' % (key, shape) if shape else 'Skin.Reset(lumen_corners_%s)' % key)
