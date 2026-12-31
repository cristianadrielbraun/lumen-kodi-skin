"""The drawings of the settings (Settings.xml, SettingsCategory.xml): one per section, a few flat shapes with one of them lit
(the light in Lumen's mark). make_textures.py saves each twice under media/lumen/settings/: NAME.png, its poster (220 x 330,
square: mask_poster.png gives it the corners the user chose), and NAME_art.png, the drawing alone on nothing, for a page's right
side. The sections' also as NAME_off.png and NAME_lit.png, that drawing with its light off (General's: without it) and the lit part alone, which goes over it
as the light turns on (both cut to what is in them: OFF_BOX, LIT_BOX), NAME_rest.png, the drawing without its lit part, for the way back to Home (setting_ways.py), and as NAME_on.png, the poster with some light behind the drawing. build_pages.py uses them by these names. And moons(), how much of something is in use, as the lit part of a moon
(SettingsSystemInfo.xml), mark(), Lumen's own (LoginScreen.xml), and scene(), the picture Lumen's Subtitles page shows the look of
subtitles on.

Those here are Round's; Soft and Square have their own (setting_shapes.py), and Home, Add-ons and Appearance are drawn there for all three.

Drawn as SVG and rendered by ImageMagick (librsvg)."""
import contextlib
import fcntl
import io
import math
import os
import re
import subprocess
import tempfile

from PIL import Image, ImageChops, ImageDraw

import setting_shapes
import setting_ways

L = '#EADBC0'  # the light in Lumen's mark
G1, G2, G3, G4 = '#4A4A54', '#3A3A42', '#2C2C33', '#212127'
BG = 'GAP'  # a gap between two shapes: the poster's colour, and nothing at all in a drawing that lies on a page (sheet)


def r(x, y, w, h, rx, f, extra=''):
	return '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"%s/>' % (x, y, w, h, rx, f, (' ' + extra) if extra else '')


def c(x, y, rad, f, extra=''):
	return '<circle cx="%s" cy="%s" r="%s" fill="%s"%s/>' % (x, y, rad, f, (' ' + extra) if extra else '')


def p(d, f='none', extra=''):
	return '<path d="%s" fill="%s"%s/>' % (d, f, (' ' + extra) if extra else '')


def moon(cx, cy, rad, k):
	"""The lit part of a disc, k of its area (0..1), from the right."""
	rx = round(rad * abs(1 - 2 * k), 2)
	return 'M%s %sA%s %s 0 0 1 %s %sA%s %s 0 0 %d %s %sZ' % (cx, cy - rad, rad, rad, cx, cy + rad, rx, rad, 1 if k > .5 else 0, cx, cy - rad)


def rays(cx, cy, r0, r1, n, w, f):
	return ''.join('<path d="M%.1f %.1fL%.1f %.1f" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (
		cx + r0 * math.cos(a), cy + r0 * math.sin(a), cx + r1 * math.cos(a), cy + r1 * math.sin(a), f, w)
		for a in (2 * math.pi * i / n for i in range(n)))


# where every drawing is, in its poster or alone: they are all exactly as wide, as tall and as high up as one another
LEFT, TOP, SIDE = 28, 40, 144


def fit(x, y, w, h, drawing):
	"""A drawing that takes w x h from x, y, in the place of all. One that isn't square would be stretched: move its parts instead."""
	return '<g transform="translate(%s %s) scale(%.5f %.5f) translate(%s %s)">%s</g>' % (LEFT, TOP, SIDE / w, SIDE / h, -x, -y, drawing)


# One drawing per section, in a poster's 200 x 300; the name goes under it. One thing in each is lit. Each fills the square above, to the
# pixel: pictures() checks it.
ART = {
 'player': fit(36, 48, 128, 128, c(100, 112, 64, L) + p('M78.9 80v64a5 5 0 0 0 7.6 4.3l52-32a5 5 0 0 0 0-8.6l-52-32A5 5 0 0 0 78.9 80z', BG)),
 'media': c(125, 87, 47, L) + r(24, 74, 63, 88, 9, BG) + r(28, 78, 55, 80, 7, G1) + r(54, 87, 63, 88, 9, BG) + r(58, 91, 55, 80, 7, G2)
          + r(84, 100, 63, 88, 9, BG) + r(88, 104, 55, 80, 7, G3),
 'interface': r(28, 51, 144, 16, 8, G2) + r(28, 104, 144, 16, 8, G2) + r(28, 157, 144, 16, 8, G2) + c(67, 59, 24, BG) + c(67, 59, 19, G1)
          + c(129, 112, 32, BG) + c(129, 112, 27, L) + c(84, 165, 24, BG) + c(84, 165, 19, G1),
 'system': fit(25, 38, 150, 150, ''.join(r(x, 38, 12, 150, 6, G1) for x in (68, 94, 120)) + ''.join(r(25, y, 150, 12, 6, G1) for y in (81, 107, 133))
          + r(41, 54, 118, 118, 22, BG) + r(47, 60, 106, 106, 18, G3) + c(100, 113, 30, L)),
 'services': fit(28, 42, 143.5, 143.5, ''.join('<path d="M%d 60A%d %d 0 0 1 46 %d" fill="none" stroke="%s" stroke-width="15" stroke-linecap="round"/>' % (46 + q, q, q, 60 + q, col)
          for q, col in ((50, G1), (84, G2), (118, G3))) + c(48, 62, 20, L)),
 'tv': r(28, 40, 144, 115, 14, G3) + p('M44 155a56 56 0 0 1 112 0z', L) + r(67, 173, 66, 11, 5.5, G1),
 'games': fit(21, 35, 158, 158, c(100, 62, 27, G2) + c(48, 114, 27, G2) + c(100, 166, 27, G2) + c(152, 114, 27, L)),
 'files': fit(28, 36, 152, 150, c(134, 82, 46, L) + p('M22 86a12 12 0 0 1 12-12h40a12 12 0 0 1 8.500 3.500L94 89h72a12 12 0 0 1 12 12v80a12 12 0 0 1-12 12H34a12 12 0 0 1-12-12z', BG)
          + p('M28 92a10 10 0 0 1 10-10h34a10 10 0 0 1 7 3L90 96h72a10 10 0 0 1 10 10v70a10 10 0 0 1-10 10H38a10 10 0 0 1-10-10z', G2)
          + r(28, 124, 144, 62, 10, G3)),
 'profiles': c(130, 64, 24, G1) + p('M88 172v-12a42 42 0 0 1 84 0v12z', G3) + c(81, 80, 37, BG) + c(81, 80, 31, L) + p('M22 184v-10a59 59 0 0 1 118 0v10z', BG)
          + p('M28 184v-10a53 53 0 0 1 106 0v10z', G2),
 'sysinfo': fit(34, 46, 132, 132, c(100, 112, 66, G3) + p(moon(100, 112, 66, .36), L)),
 'eventlog': ''.join(r(64, y - 5.5, w, 11, 5.5, col) + c(42, y, 6, col) for y, w, col in ((46, 90, G3), (79, 108, G2), (145, 78, G2), (178, 100, G3)))
          + r(64, 105.5, 97, 13, 6.5, G1) + c(42, 112, 14, L),
 'general': fit(23.5, 35.5, 153, 153, c(100, 112, 38, L) + rays(100, 112, 57, 72, 12, 9, G1)),
 'playback': fit(34.5, 46.5, 131, 131, c(100, 112, 58, 'none', 'stroke="%s" stroke-width="15"' % G3) + p('M100 54A58 58 0 1 1 44.8 129.9', 'none', 'stroke="%s" stroke-width="15" stroke-linecap="round"' % L)
          + p('M90 90l24 22-24 22', 'none', 'stroke="%s" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"' % G1)),
 'subtitles': p('M39.200 124A64 64 0 1 1 160.800 124z', L) + r(28, 132, 144, 20, 10, G1) + r(54, 164, 92, 20, 10, G2),
 'downloads': r(94, 40, 12, 22, 6, G3) + r(62, 50, 12, 22, 6, G3) + r(126, 50, 12, 22, 6, G3) + c(100, 112, 37, L)
          + p('M35 142v13a22 22 0 0 0 22 22h86a22 22 0 0 0 22-22v-13', 'none', 'stroke="%s" stroke-width="14" stroke-linecap="round"' % G1),
}


# The same for the windows that aren't settings (build_media.py): the drawing alone, for beside a list's rows when a folder has no picture.
# They fill the same square.
STAR = 'M100 62l15.4 32.8 36 4.500-26.600 24.700 7 35.600L100 141.800 68.200 159.600l7-35.600-26.600-24.700 36-4.500z'
PAGES = {
 'videos': r(28, 40, 144, 144, 14, G3) + ''.join(r(round(40 + 21.4 * i, 1), y, 13, 10, 3, BG) for i in range(6) for y in (48, 166)) + r(40, 66, 120, 92, 6, G2)
           + '<clipPath id="v"><rect x="40" y="66" width="120" height="92" rx="6"/></clipPath><g clip-path="url(#v)">' + c(121, 108, 23, L) + p('M34 162l40-52 25 31 15-17 40 42z', G1) + '</g>',
 'music': fit(32, 44, 136, 136, c(100, 112, 68, G3) + c(100, 112, 54, 'none', 'stroke="%s" stroke-width="3"' % G2) + c(100, 112, 42, 'none', 'stroke="%s" stroke-width="3"' % G2) + c(100, 112, 25, L)
          + c(100, 112, 5, BG)),
 'pictures': '<g transform="translate(4.2 -1.8) rotate(-9 90 100)">' + r(30, 48, 112, 100, 9, G1) + '</g>' + r(48, 72, 130, 118, 13, BG) + r(54, 78, 118, 106, 9, G3) + c(138, 109, 15, L)
             + '<clipPath id="i"><rect x="54" y="78" width="118" height="106" rx="9"/></clipPath><g clip-path="url(#i)">' + p('M48 190l42-57 26 33 14-15 44 44z', G1) + '</g>',
 'playlist': ''.join(r(28, y, w, 14, 7, col) for y, w, col in ((40, 144, G1), (72, 119, G2), (104, 76, G3), (136, 62, G3))) + c(137, 149, 42, BG) + c(137, 149, 35, L)
             + '<g transform="translate(136.4 149) scale(1.06) translate(-134 -146)">' + p('M125 130v32a3 3 0 0 0 4.600 2.500l24-16a3 3 0 0 0 0-5l-24-16A3 3 0 0 0 125 130z', BG) + '</g>',
 'favourites': fit(32, 44, 136, 136, c(100, 112, 68, G3) + '<g transform="translate(20 22.4) scale(.8)">' + p(STAR, L, 'stroke="%s" stroke-width="9" stroke-linejoin="round"' % L) + '</g>'),
}


# The middle of each section's lit part, in its drawing at 640 x 640 (NAME_art.png): where the page's light goes (build_pages.py
# light()). pictures() checks them
LIT_AT = {
 'general': (320, 275), 'home': (320, 246), 'appearance': (186, 141), 'playback': (374, 314), 'subtitles': (320, 195), 'downloads': (320, 275),
 'player': (319, 275), 'media': (421, 157), 'interface': (412, 275), 'system': (320, 275), 'services': (153, 109), 'tv': (320, 337), 'games': (471, 275),
 'addons': (416, 371), 'files': (412, 137), 'profiles': (259, 173), 'sysinfo': (445, 275), 'eventlog': (134, 275)}
# What NAME_off.png and NAME_lit.png are of that drawing: left, top, width, height. Cut to what is in them, as each move in the settings loads two
OFF_BOX = 88, 44, 464, 368
LIT_BOX = {
 'player': (88, 44, 464, 366), 'media': (248, 44, 304, 285), 'interface': (326, 188, 176, 174), 'system': (227, 183, 192, 185), 'services': (89, 44, 144, 130), 'tv': (141, 224, 368, 186),
 'games': (392, 196, 160, 158), 'addons': (280, 236, 272, 174), 'files': (264, 44, 288, 225), 'profiles': (160, 73, 208, 199), 'sysinfo': (312, 44, 240, 366), 'eventlog': (89, 230, 96, 90),
 'general': (205, 160, 240, 230), 'appearance': (120, 76, 144, 130), 'home': (227, 153, 192, 186), 'playback': (88, 44, 464, 366), 'subtitles': (88, 44, 464, 270), 'downloads': (201, 156, 240, 238)}
OUT = '#35322D'  # the lit part with its light off
# The light that flies between Home's gear and General's drawing (build_pages.py flies()): general_disc.png, this part of that drawing, is its lit part whole
# and white, and over it go light_1..12.png, in Round a shadow that grows until only a crescent is lit (empty in the others)
DISC_BOX = 200, 155, 240, 240
SHADES, CRESCENT = 12, .28  # how much of its width stays lit
SECTIONS = tuple(LIT_AT)


def drawn(shape):
	"""(the sections' drawings, the other windows') in a shape of the Corners."""
	own = lambda names, there: {k: there[k] if shape == 'round' and k in there else setting_shapes.svg(k, shape) for k in names}
	return own(SECTIONS, ART), own(PAGES, PAGES)


GRADIENT = ('<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#222229"/>'
            '<stop offset=".64" stop-color="#131317"/></linearGradient></defs>')


@contextlib.contextmanager
def one():
	"""ImageMagick may draw with Inkscape, of which there can't be two at a time: nor from another copy of this repository."""
	with open(os.path.join(tempfile.gettempdir(), 'lumen-svg-%d.lock' % os.getuid()), 'w') as lock:
		fcntl.flock(lock, fcntl.LOCK_EX)
		yield


def render(svg):
	with one():
		png = subprocess.run(['magick', '-background', 'none', 'svg:-', 'PNG32:-'], input=svg.encode(), capture_output=True, check=True).stdout
	return Image.open(io.BytesIO(png)).convert('RGBA')


def sheet(drawings, w, h, view, gap=None, back=''):
	"""{name: image}. One SVG with every drawing side by side, then cut up: ImageMagick takes about a second for each file. gap: the
	colour of the gaps between shapes; None: they are holes, so what is under the drawing shows through them. SVG has no such paint: they
	are drawn once in black and once in white, and what differs between the two is how much of each pixel is gap."""
	def draw(colour):
		cells = ''.join('<svg x="%d" y="0" width="%d" height="%d" viewBox="%s">%s%s</svg>' % (i * w, w, h, view, back, d.replace(BG, colour))
		                for i, d in enumerate(drawings.values()))
		whole = render('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">%s%s</svg>' % (len(drawings) * w, h, GRADIENT, cells))
		if whole.size != (len(drawings) * w, h):
			raise ValueError('the drawings rendered at %d x %d' % whole.size)
		return whole
	whole = draw(gap) if gap else holes(draw('#000000'), draw('#FFFFFF'))
	return {k: whole.crop((i * w, 0, (i + 1) * w, h)) for i, k in enumerate(drawings)}


def holes(black, white):
	"""The drawing without its gaps, from the two it was drawn with."""
	import numpy as np
	b, w = (np.asarray(i, dtype=np.float64) / 255 for i in (black, white))
	solid = b[..., 3:]
	b, w = b[..., :3] * solid, w[..., :3] * solid
	left = np.clip(solid - (w - b).mean(-1, keepdims=True), 0, 1)
	colour = np.clip(np.divide(b, left, out=np.zeros_like(b), where=left > 1 / 512), 0, 1)
	return Image.fromarray(np.round(255 * np.concatenate([colour, left], -1)).astype(np.uint8), 'RGBA')


def pictures(fade, shape):
	"""{path under media/lumen/: image}, in a shape of the Corners. The pages show all three in the same places: those are Round's (LIT_AT) and what holds
	the lit part of any of them (LIT_BOX)."""
	art, pages = drawn(shape)
	posters = sheet(art, 220, 330, '0 0 200 300', '#18181D', '<rect width="200" height="300" fill="url(#g)"/>')
	arts = sheet({**art, **pages}, 640, 640, '0 26 200 200')
	for k in arts:  # all as wide, as tall and in the same place
		box, scale = arts[k].getchannel('A').point(lambda a: 255 * (a > 40)).getbbox(), 640 / 200
		if max(abs(a - b * scale) for a, b in zip(box, (LEFT, TOP - 26, LEFT + SIDE, TOP - 26 + SIDE))) > 1.5:
			raise ValueError('the drawing %s takes %s, not the square of the others' % (k, [round(v / scale, 1) for v in box]))
	off = sheet({k: d.replace(L, BG if k == 'general' else OUT) for k, d in art.items()}, 640, 640, '0 26 200 200')
	lit = sheet({k: re.sub('|'.join((G1, G2, G3, G4)), BG, d) for k, d in art.items()}, 640, 640, '0 26 200 200')
	at = {k: middle(img) for k, img in lit.items()}
	x, y, w, h = DISC_BOX
	disc = Image.new('RGBA', (w, h), '#FFFFFF')
	ways = setting_ways.pictures(fade, shape, {k: img.getchannel('A').point(lambda a: 255 * (a > 127)).getbbox() for k, img in lit.items()})
	rest = sheet({k: d.replace(L, BG) for k, d in art.items() if k not in ('general', 'player')}, 640, 640, '0 26 200 200')  # General's _off is that already; the player has none
	rest = {'settings/%s_rest.png' % k: faded(img, fade).crop((OFF_BOX[0], OFF_BOX[1], OFF_BOX[0] + OFF_BOX[2], OFF_BOX[1] + OFF_BOX[3])) for k, img in rest.items()}
	disc.putalpha(lit['general'].getchannel('A').crop((x, y, x + w, y + h)))
	for k in SECTIONS:
		if shape == 'round' and max(abs(a - b) for a, b in zip(at[k], LIT_AT[k])) > 2:
			raise ValueError('the lit part of the drawing %s is around %s: write it in LIT_AT' % (k, at[k]))
	for k in SECTIONS:
		off[k], lit[k] = faded(off[k], fade), faded(lit[k], fade)
		if not inside(lit[k], LIT_BOX[k]):
			raise ValueError('the lit part of the drawing %s, %s, is in %s: make its LIT_BOX hold it' % (k, shape, lit_box(lit[k])))
		if not inside(off[k], OFF_BOX):
			raise ValueError('the drawing %s is larger than OFF_BOX' % k)
		off[k], lit[k] = (img.crop((x, y, x + w, y + h)) for img, (x, y, w, h) in ((off[k], OFF_BOX), (lit[k], LIT_BOX[k])))
	named = {'': posters, '_art': arts, '_off': off, '_lit': lit, '_on': posters_on(art, at)}
	return {**{'settings/%s%s.png' % (k, kind): img for kind, some in named.items() for k, img in some.items()}, **moons(shape), **shades(shape), **ways, **rest, 'settings/general_disc.png': disc, 'mark.png': mark(152)}


def shades(shape):
	"""light_1..12.png: the shadow over the disc, each covering all of the one before. Round's only: the others are empty."""
	size, ss = 192, 4  # drawn at 240 and more, but seen only on its way
	out = {}
	for i in range(1, SHADES + 1):
		img = Image.new('L', (size * ss, size * ss), 0)
		if shape == 'round':
			k = size * ss / DISC_BOX[2]
			radius, middle_ = 114.4 * k, 120 * k
			edge = radius + .8 * k  # a little past the disc's, or that would show as a thin light line
			low = -(1 - 2 * (1 + (CRESCENT - 1) * i / SHADES))  # where the shadow starts in the middle: 1 the bottom, -1 the top
			xs = [middle_ - edge + 2 * edge * n / 360 for n in range(361)]
			arc = lambda x, by: middle_ + by * math.sqrt(max(0, edge ** 2 - (x - middle_) ** 2))
			ImageDraw.Draw(img).polygon([(x, arc(x, low)) for x in xs] + [(x, arc(x, 1)) for x in reversed(xs)], fill=255)
		dark = Image.new('RGBA', (size, size), '#25242B')
		dark.putalpha(img.resize((size, size), Image.BOX))
		out['settings/light_%d.png' % i] = dark
	return out


def faded(img, fade):
	"""With what the pages' drawings get from settings/fade.png already in it."""
	img = img.copy()
	img.putalpha(ImageChops.multiply(img.getchannel('A'), fade.getchannel('A')))
	return img


def lit_box(img):
	"""Where there is something in it: left, top, width (of whole 16s, as Kodi keeps pictures) and height, inside OFF_BOX."""
	x0, y0, x1, y1 = img.getchannel('A').point(lambda a: 255 * (a > 1)).getbbox()
	w = -(-(x1 - x0) // 16) * 16
	return min(x0, OFF_BOX[0] + OFF_BOX[2] - w), y0, w, y1 - y0


def inside(img, box):
	x, y, w, h = box
	x0, y0, x1, y1 = img.getchannel('A').point(lambda a: 255 * (a > 1)).getbbox()
	return x0 >= x and y0 >= y and x1 <= x + w and y1 <= y + h


def middle(img):
	import numpy as np
	a = np.asarray(img.getchannel('A'), dtype=np.float64)
	return tuple(round(float((a.sum(axis) * np.arange(n)).sum() / a.sum())) for axis, n in ((0, img.width), (1, img.height)))


def posters_on(art, at):
	"""The posters with a faint light behind the drawing, around its lit part: the focused one's. Its gaps show the light too."""
	drawings = sheet(art, 220, 330, '0 0 200 300')
	light = ('<defs><radialGradient id="l"><stop offset="0" stop-color="%s" stop-opacity=".24"/><stop offset=".45" stop-color="%s" stop-opacity=".09"/>'
	         '<stop offset="1" stop-color="%s" stop-opacity="0"/></radialGradient></defs>' % (L, L, L))
	backs = sheet({k: light + c(x * 200 / 640, 26 + y * 200 / 640, 190, 'url(#l)') for k, (x, y) in at.items()}, 220, 330, '0 0 200 300', '#18181D',
	              '<rect width="200" height="300" fill="url(#g)"/>')
	return {k: Image.alpha_composite(backs[k], img) for k, img in drawings.items()}


def moons(shape, size=132):
	"""moon/0.png to moon/100.png: a moon of which that many percent are lit, 5 apart; a square in Soft and Square."""
	steps = {'moon/%d.png' % k: setting_shapes.moon(k / 100, shape) for k in range(0, 101, 5)} if shape != 'round' else {'moon/%d.png' % k: c(66, 66, 64, '#26262C') + (c(66, 66, 64, L) if k == 100 else p(moon(66, 66, 64, k / 100), L) if k else '') for k in range(0, 101, 5)}
	return sheet(steps, size, size, '0 0 132 132')


def mark(size):
	"""Lumen's mark as make_brand.py draws it, in this page's greys."""
	return sheet({'mark': p('M155 192.990A82 82 0 1 0 71.290 60H131A24 24 0 0 1 155 84Z', L)
	              + p('M55 70H131A14 14 0 0 1 145 84V212A14 14 0 0 1 131 226H55A14 14 0 0 1 41 212V84A14 14 0 0 1 55 70Z', G1)}, size, size, '0 0 256 256')['mark']


# Posters nobody made: a sky, what stands in it, and the ground. Muted, so that what shines in a look is its light (L)
PAINTS = (('#33475C', '#C98F6B', '#1D2A38'), ('#5B3A44', '#D9B38C', '#2E1D25'), ('#2F4F4A', '#A9C2A0', '#1A2F2D'), ('#4A4266', '#B79BC4', '#262238'), ('#6A5238', '#E0C28A', '#38291B'),
          ('#38424F', '#8FA6BC', '#1F262F'), ('#5C3B32', '#D98E6E', '#2F1D19'), ('#2E4560', '#86AFCB', '#192737'))


def looks(corner, w, h):
	"""{name: picture}: the four views of Home's Library tab, for the page that chooses one (build_settings.py chooser), drawn over the real ones
	(1920 x 1080, build_library_tab.py). Words are bars, as they would be too small to read, in any language. corner: a radius as the user's Corners have it."""
	def poster(n, x, y, light=False):
		sky, thing, ground = PAINTS[n % len(PAINTS)]
		inside = (c(x + 110 + (n % 3 - 1) * 34, y + 128, 50 + n % 2 * 12, thing), r(x + 78, y + 70, 64, 200, 6, thing), p('M%d %dl78-130 88 130z' % (x + 28, y + 240), thing))[n % 3]
		name = 'p%d_%d' % (x, y)
		return ('<clipPath id="%s">%s</clipPath><g clip-path="url(#%s)">' % (name, r(x, y, 220, 330, corner(16), '#fff'), name) + r(x, y, 220, 330, 0, sky) + inside
		        + p('M%d %dq60-50 120-16t100-14v130h-220z' % (x, y + 230), ground) + r(x + 30, y + 282, 110 + n * 37 % 50, 14, 7, '#FFFFFF', 'opacity=".55"') + '</g>'
		        + (r(x - 9, y - 9, 238, 348, corner(24), 'none', 'stroke="%s" stroke-width="8"' % L) if light else ''))
	bar = lambda x, y, w_, h_=18, f='#8A8A92': r(x, y, w_, h_, h_ / 2, f)
	pill = lambda x, y, w_, f, h_=64: r(x, y, w_, h_, corner(h_ / 2), f)
	top = pill(686, 30, 634, G4, 84) + pill(770, 40, 64, G1) + ''.join(c(x, 72, 11, '#8A8A92') for x in (728, 802, 878)) + bar(954, 63, 100) + bar(1136, 63, 140) + bar(1670, 63, 108) + c(1848, 72, 15, '#8A8A92')
	wall = lambda x, y, across, step, down=3: ''.join(poster(n * 11 + k, x + k * step, y + n * 372) for n in range(down) for k in range(across))
	pills = lambda *some, y=144: ''.join(pill(x, y, w_, G2) + bar(x + 36, y + 23, w_ - 72) for x, w_ in some)
	tabs_ = pill(666, 140, 588, G4, 72) + pill(670, 144, 246, L) + bar(724, 167, 138, f=BG) + bar(972, 167, 138) + r(1190, 162, 32, 28, 7, '#8A8A92') + pills((44, 186), (238, 144), y=226)
	menu = (bar(64, 163, 190, 22, '#D0D0D4') + pill(40, 236, 372, L, 80) + ''.join(r(70, y + 26, 28, 28, 7, f) + bar(120, y + 31, w_, f=f) + bar(340, y + 31, 40, f=f)
		for y, w_, f in ((236, 130, BG), (324, 150, '#8A8A92'), (412, 176, '#8A8A92'), (500, 160, '#8A8A92'), (588, 140, '#8A8A92'))) + bar(472, 166, 130, 20, '#D0D0D4') + pills((1462, 242), (1720, 144)))
	def lines(x, y, w_, year, what, many=11):
		"""The titles one under the other, the second with the light on it."""
		out = pill(x, y + 72, w_, L, 72)
		for k in range(many):
			f, at = BG if k == 1 else '#8A8A92', y + k * 72 + 27
			out += bar(x + 30, at, 150 + k * 67 % 190, f=BG if k == 1 else '#D0D0D4') + ''.join(bar(x + left, at, wide, f=f) for left, wide in ((year, 56), (what, 60 + k % 3 * 24), (w_ - 180, 90)))
		return out
	def panel(x, y, w_):
		"""What is known of that one: its picture, its name and its plot."""
		h_ = w_ * 9 // 16
		return ('<clipPath id="pic">%s</clipPath><g clip-path="url(#pic)">' % r(x, y, w_, h_, corner(28), '#fff') + r(x, y, w_, h_, 0, 'url(#sky)') + c(x + w_ * .7, y + h_ * .36, h_ * .19, '#C98F6B', 'opacity=".8"')
		        + p('M%d %dL%d %d %d %d %d %d %d %dV%dH%dz' % (x, y + h_ * .8, x + w_ * .25, y + h_ * .45, x + w_ * .5, y + h_ * .7, x + w_ * .75, y + h_ * .5, x + w_, y + h_ * .75, y + h_, x), '#1D2A38') + '</g>'
		        + bar(x, y + h_ + 36, w_ * .6, 30, '#E8E8EA') + bar(x, y + h_ + 92, w_ * .75) + ''.join(bar(x, y + h_ + 146 + k * 36, w_ * part, 14, '#5E5E66') for k, part in enumerate((.96, .9, .94, .5))))
	drawn = {
		'wall': tabs_ + bar(1430, 249, 180, f='#D0D0D4') + bar(1632, 249, 232) + wall(40, 326, 7, 262),
		'columns': menu + wall(472, 236, 5, 278),
		'details': tabs_ + lines(36, 306, 1080, 500, 660, 10) + panel(1180, 306, 700),
		'details_side': menu + lines(456, 236, 880, 370, 470) + panel(1396, 236, 480)}
	fades_ = ('<defs><linearGradient id="sky" x2="0" y2="1"><stop offset="0" stop-color="#26384C"/><stop offset="1" stop-color="#6E5A5C"/></linearGradient></defs>')
	return {k: render('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 1920 1080">%s%s%s</svg>' % (
		w, h, fades_, r(0, 0, 1920, 1080, 0, '#0D0D10'), (d + top).replace(BG, '#141418'))) for k, d in drawn.items()}


def record_looks(corner, w, h):
	"""{name: picture}: the looks of an album's and an artist's page (build_records.py), for the windows that choose one, over the real ones."""
	drawn = []

	def cut(x, y, w_, h_, rad, inside):
		drawn.append(0)
		return '<clipPath id="m%d">%s</clipPath><g clip-path="url(#m%d)">%s</g>' % (len(drawn), r(x, y, w_, h_, rad, '#fff'), len(drawn), inside)
	bar = lambda x, y, w_, h_=20, f='#8A8A92': r(x, y, w_, h_, h_ / 2, f)

	def cover(n, x, y, side, rad=14):
		sky, thing, ground = PAINTS[n % len(PAINTS)]
		return cut(x, y, side, side, corner(rad), r(x, y, side, side, 0, sky) + c(x + side * .62, y + side * .36, side * .2, thing) + p('M%d %dl%d-%d %d %dv%dh-%dz' % (x, y + side * .72, side * .4, side * .24, side * .6, side * .3, side, side), ground))
	def person(x, y, side, rad):
		sky, thing, ground = PAINTS[2]
		return cut(x, y, side, side, rad, r(x, y, side, side, 0, sky) + c(x + side * .5, y + side * .4, side * .17, L) + p('M%d %da%d %d 0 0 1 %d 0v%dh-%dz' % (x + side * .16, y + side * .96, side * .34, side * .34, side * .68, side, side * .68), ground))
	pill = lambda x, y, w_, f, ink: r(x, y, w_, 72, corner(36), f) + bar(x + 44, y + 27, w_ - 88, f=ink)
	buttons = lambda x, y, *more: pill(x, y, 210, L, BG) + ''.join(pill(x + 230 + k * 250, y, 230, G2, '#8A8A92') for k in range(len(more)))

	def line(x, y, w_, k, lit=False):
		ink, soft = (BG, BG) if lit else ('#D0D0D4', '#8A8A92')
		return (r(x, y, w_, 74, corner(16), L) if lit else '') + bar(x + 30, y + 27, 26, f=soft) + bar(x + 90, y + 27, (.28 + k * 37 % 30 / 100) * w_, f=ink) + bar(x + w_ - 90, y + 27, 60, f=soft)
	words = lambda x, y, w_: bar(x, y, w_, 56, '#E8E8EA') + bar(x, y + 106, w_ * .8, 22) + ''.join(bar(x, y + 160 + k * 38, w_ * part * 1.6, 16, '#5E5E66') for k, part in enumerate((.98, .92, .6)))
	covers = lambda y, first=3: ''.join(cover(first + k * 5, 40 + k * 298, y, 270) for k in range(7))
	columns = lambda y, many: ''.join(line(40 + k * 614, y + n * 84, 590, k * many + n) for k in range(3) for n in range(many))
	looks_ = {
		'album_side': cover(4, 40, 90, 480) + bar(40, 612, 420, 48, '#E8E8EA') + bar(40, 690, 260, 24) + bar(40, 734, 380) + buttons(40, 800, 1) + ''.join(line(700, 80 + k * 84, 1180, k, k == 2) for k in range(12)),
		'album_below': cover(4, 40, 86, 320) + words(400, 96, 640) + buttons(400, 400, 1, 1) + columns(540, 5) + bar(40, 1000, 300, 26, '#D0D0D4'),
		'artist_portrait': person(40, 86, 320, 160) + words(400, 96, 640) + buttons(400, 400, 1, 1) + bar(40, 546, 200, 28, '#D0D0D4') + covers(600) + bar(40, 990, 300, 28, '#D0D0D4'),
		'artist_wide': '<g>%s</g>' % r(700, 0, 1220, 700, 0, 'url(#wide)') + c(1360, 300, 120, L) + p('M1100 700a260 260 0 0 1 520 0z', PAINTS[2][2]) + r(700, 0, 1220, 700, 0, 'url(#side)') + r(700, 400, 1220, 302, 0, 'url(#low)')
			+ words(40, 150, 600) + buttons(40, 460, 1, 1) + covers(650),
		'all_wall': bar(40, 48, 300, 44, '#E8E8EA') + buttons(40, 124, 1, 1) + ''.join(cover(2 + k * 5 + n * 3, 40 + k * 298, 220 + n * 340, 270) for n in range(3) for k in range(6)) + ''.join(bar(1850, 224 + k * 40, 24, 14) for k in range(21)),
		'all_row': buttons(40, 40, 1, 1) + bar(40, 210, 700, 64, '#E8E8EA') + bar(40, 330, 520, 24) + bar(40, 536, 300, 28, '#D0D0D4') + covers(600)}
	fades_ = ('<defs><linearGradient id="wide" x2="0" y2="1"><stop offset="0" stop-color="#5A4A62"/><stop offset="1" stop-color="#33405A"/></linearGradient><linearGradient id="side"><stop offset="0" stop-color="#0D0D10"/><stop offset=".45" stop-color="#0D0D10" stop-opacity="0"/></linearGradient>'
		'<linearGradient id="low" x2="0" y2="1"><stop offset="0" stop-color="#0D0D10" stop-opacity="0"/><stop offset="1" stop-color="#0D0D10"/></linearGradient></defs>')
	return {k: render('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 1920 1080">%s%s%s</svg>' % (w, h, fades_, r(0, 0, 1920, 1080, 0, '#0D0D10'), d.replace(BG, '#141418'))) for k, d in looks_.items()}


def player_looks(corner, w, h):
	"""{name: picture}: the four looks of the player's screen (build_now_playing.py), for the settings and for the panel on the screen itself."""
	drawn = []
	sky, thing, ground = PAINTS[4 % len(PAINTS)]

	def cut(x, y, w_, h_, rad, inside):
		drawn.append(0)
		return '<clipPath id="p%d">%s</clipPath><g clip-path="url(#p%d)">%s</g>' % (len(drawn), r(x, y, w_, h_, rad, '#fff'), len(drawn), inside)
	bar = lambda x, y, w_, h_=24, f='#8A8A92': r(x, y, w_, h_, h_ / 2, f)
	cover = lambda x, y, side, rad: cut(x, y, side, side, rad, r(x, y, side, side, 0, sky) + c(x + side * .62, y + side * .36, side * .2, thing) + p('M%d %dl%d-%d %d %dv%dh-%dz' % (x, y + side * .72, side * .4, side * .24, side * .6, side * .3, side, side), ground))
	line = lambda x, y, w_, part=.4: bar(x, y, w_, 14, '#4A4A52') + bar(x, y, w_ * part, 14, L)
	round_ = lambda x, y, big=False: c(x, y, 50 if big else 38, L if big else G2)
	buttons = lambda x, y: ''.join(round_(x + 40 + k * 104, y, k == 2) for k in range(5))
	name = lambda x, y, w_: bar(x, y, w_, 52, '#E8E8EA') + bar(x, y + 84, w_ * .55, 26)
	middle = lambda x, w_, y: bar(x + w_ * .2, y, w_ * .6, 52, '#E8E8EA') + bar(x + w_ * .33, y + 84, w_ * .34, 26)

	def song(k):
		y, lit = 170 + k * 98, k == 1
		ink = BG if lit else '#D0D0D4'
		return (r(690, y - 8, 1180, 92, corner(16), L) if lit else '') + r(706, y, 76, 76, corner(10), PAINTS[k % len(PAINTS)][1]) + bar(812, y + 14, 260 + k * 97 % 220, 24, ink) + bar(812, y + 48, 150, 16, '#8A8A92') + bar(1770, y + 28, 70, 18, '#8A8A92')
	groove = ''.join(c(460, 540, 390 - k * 34, G1 if k % 2 else '#1C1C20') for k in range(7))
	looks_ = {
		'side': cover(40, 90, 540, corner(16)) + name(40, 670, 420) + line(40, 830, 540) + buttons(40, 950) + bar(706, 80, 220, 40, '#E8E8EA') + ''.join(song(k) for k in range(9)),
		'mid': cover(660, 70, 600, corner(16)) + middle(510, 900, 716) + line(510, 868, 900) + buttons(710, 970),
		'disc': groove + cover(312, 392, 296, 148) + c(460, 540, 12, BG) + name(960, 330, 640) + line(960, 546, 860) + buttons(960, 680),
		'photo': r(0, 0, 1920, 1080, 0, 'url(#stage)') + c(1080, 330, 150, L) + p('M750 1080a330 420 0 0 1 660 0z', '#0D0A12') + c(1080, 330, 150, '#C9A48F') + r(0, 480, 1920, 600, 0, 'url(#foot)') + cover(40, 692, 220, corner(12)) + name(300, 730, 620) + line(40, 942, 1840) + buttons(40, 1010).replace('r="38"', 'r="30"').replace('r="50"', 'r="38"')}
	fades_ = ('<defs><linearGradient id="stage" x2=".6" y2="1"><stop stop-color="#B5563F"/><stop offset="1" stop-color="#3A1530"/></linearGradient><linearGradient id="foot" x2="0" y2="1"><stop stop-color="#0D0D10" stop-opacity="0"/>'
		'<stop offset=".6" stop-color="#0D0D10" stop-opacity=".9"/><stop offset="1" stop-color="#0D0D10"/></linearGradient></defs>')
	return {'np_' + k: render('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 1920 1080">%s%s%s</svg>' % (w, h, fades_, r(0, 0, 1920, 1080, 0, '#0D0D10'), d.replace(BG, '#141418'))) for k, d in looks_.items()}


def source_looks(corner, w, h):
	"""{name: picture}: the four looks of the source list (build_sources.py), for the window that chooses one, over the real ones."""
	bar = lambda x, y, w_, h_=20, f='#8A8A92': r(x, y, w_, h_, h_ / 2, f)
	scene = lambda x, y, w_, h_, sun=.7: r(x, y, w_, h_, 0, 'url(#sky)') + c(x + w_ * sun, y + h_ * .34, h_ * .17, '#C98F6B', 'opacity=".85"') + p('M%d %dL%d %d %d %d %d %d %d %dV%dH%dz' % (
		x, y + h_ * .8, x + w_ * .25, y + h_ * .45, x + w_ * .5, y + h_ * .7, x + w_ * .75, y + h_ * .5, x + w_, y + h_ * .75, y + h_, x), '#1D2A38')
	pills = lambda x, y, many, f=L, h_=34: ''.join(r(x + k * 74, y, 62, h_, corner(h_ / 2), f) for k in range(many))
	head = bar(110, 60, 560, 44, '#E8E8EA') + bar(110, 134, 380)
	chip = lambda x, y, w_, on=False: r(x, y, w_, 52, corner(26), L if on else G2) + bar(x + 34, y + 17, w_ - 68, f=BG if on else '#8A8A92')
	chips = lambda x, y: chip(x, y, 130, True) + ''.join(chip(x + 144 + k * 144, y, 130) for k in range(3))
	# the selected one: a little lighter, with the ring `gap` around it, as thick as a shelf's
	LIFT, round_ = '#33333A', lambda x, y, w_, h_, rad, gap: r(x - gap, y - gap, w_ + 2 * gap, h_ + 2 * gap, corner(rad + gap), 'none', 'stroke="%s" stroke-width="7"' % L)
	digits = lambda x, y, size, f='#E8E8EA': '<g transform="translate(%s %s) scale(%s)" fill="none" stroke="%s" stroke-width="15" stroke-linecap="round" stroke-linejoin="round"><path d="M52 92V10L8 66H70"/><path d="M96 10V92M150 10L98 58M116 42L152 92"/></g>' % (x, y, size / 100, f)  # 4K

	def row(k, lit):
		y, ink, soft = 290 + k * 110, '#E8E8EA' if lit else '#D0D0D4', '#8A8A92'
		return r(110, y, 1070, 100, corner(22), LIFT if lit else G4) + (round_(110, y, 1070, 100, 22, 6) if lit else '') + r(124, y + 14, 112, 72, corner(14), G1 if lit else G2) + bar(148, y + 38, 64, 24, ink) + bar(262, y + 24, 300 + k * 67 % 160, 24, ink) + bar(262, y + 64, 220 + k * 41 % 120, 16, soft) + bar(980, y + 24, 110, 24, ink) + bar(1010, y + 64, 80, 16, soft)
	panel = (r(1210, 128, 640, 912, corner(30), G4) + '<clipPath id="pic">%s</clipPath><g clip-path="url(#pic)">%s%s</g>' % (r(1210, 128, 640, 400, corner(30), '#fff'), scene(1210, 128, 640, 340), r(1210, 128, 640, 342, 0, 'url(#foot)'))
		+ digits(1250, 316, 84) + bar(1250, 440, 400, 28, '#D0D0D4') + ''.join(bar(1250, 506 + k * 42, 90, 16, '#5E5E66') + bar(1400, 506 + k * 42, 200 + k * 53 % 120, 16) for k in range(4)) + bar(1250, 690, 220, 26, '#D0D0D4') + pills(1250, 736, 3) + bar(1250, 836, 150, 26, '#D0D0D4') + pills(1250, 882, 2) + r(1250, 944, 200, 64, corner(32), L) + r(1464, 944, 170, 64, corner(32), G2))

	def line(y, k, lit=False):
		ink, soft = '#E8E8EA' if lit else '#D0D0D4', '#8A8A92'
		return ((r(110, y, 1700, 264, corner(26), LIFT) + round_(110, y, 1700, 264, 26, 2) if lit else '') + bar(138, y + 28, 80, 26, ink) + bar(280, y + 28, 150 + k * 57 % 90, 24, ink) + bar(580, y + 30, 170 + k * 31 % 80, f=soft) + bar(890, y + 30, 200 + k * 43 % 70, f=soft) + pills(1220, y + 23, 1 + k % 3)
			+ bar(1690, y + 28, 90, 24, ink) + ((bar(280, y + 88, 820, 18, soft) + bar(280, y + 122, 640, 20, ink) + r(280, y + 170, 190, 64, corner(32), L) + r(484, y + 170, 220, 64, corner(32), G1) + r(718, y + 170, 150, 64, corner(32), G1)) if lit else r(138, y + 79, 1644, 2, 0, G2)))
	unfold = ''.join(line(290 + k * 80 + (192 if k > 1 else 0), k, k == 1) for k in range(8))

	def shelf(y, open_, part):
		out, x = bar(110, y + 34, 120, 44, '#E8E8EA') + bar(110, y + 98, 80, 16), 330
		for k in range(5):
			w_ = 690 if k == open_ else 300
			out += (r(x - 8, y + 6, w_ + 16, 272, corner(32), 'none', 'stroke="%s" stroke-width="7"' % L) if k == open_ else '') + r(x, y + 14, w_, 256, corner(26), G4) + bar(x + 28, y + 46, 150 + k * 47 % 60, 26, '#D0D0D4') + bar(x + 28, y + 92, 120 + k * 31 % 70, 18) + bar(x + 28, y + 168, 130, 32, '#E8E8EA') + pills(x + 28, y + 216, 2)
			if k == open_:
				out += ''.join(bar(x + 330, y + 52 + n * 42, 80, 16, '#5E5E66') + bar(x + 456, y + 52 + n * 42, 110 + n * 37 % 70, 16) for n in range(5))
			x += w_ + 22
		return '<g opacity="%s">%s</g>' % (part, out)
	shelves = shelf(215, 1, 1) + shelf(515, None, .55) + shelf(815, None, .55)

	def slim(k, lit):
		y, ink, soft = 256 + k * 96, '#E8E8EA' if lit else '#D0D0D4', '#8A8A92'
		return (r(1250, y, 560, 92, corner(22), LIFT) + round_(1250, y, 560, 92, 22, 2) if lit else '') + bar(1276, y + 24, 60, 24, ink) + bar(1376, y + 24, 150 + k * 47 % 90, 24, ink) + bar(1376, y + 58, 120 + k * 31 % 80, 16, soft) + bar(1700, y + 24, 86, 24, ink) + r(1716, y + 56, 30, 24, 6, soft) + r(1756, y + 56, 30, 24, 6, soft)
	one = (scene(0, 0, 1920, 1080, .47) + r(0, 0, 1920, 1080, 0, 'url(#side)') + head + digits(110, 230, 210) + bar(110, 488, 620, 48, '#E8E8EA') + bar(110, 566, 420, 24, '#D0D0D4') + ''.join(bar(110 + k * 240, 632, 90, 14) + bar(110 + k * 240, 664, 150, 24, '#D0D0D4') for k in range(4))
		+ pills(110, 746, 4) + r(110, 914, 210, 64, corner(32), L) + r(334, 914, 220, 64, corner(32), G2) + chips(1250, 176) + ''.join(slim(k, k == 1) for k in range(9)))
	drawn = {'list': head + chips(110, 182) + ''.join(row(k, k == 1) for k in range(8)) + panel, 'unfold': head + chips(110, 176) + unfold, 'shelves': head + shelves, 'one': one}
	fades_ = ('<defs><linearGradient id="sky" x2="0" y2="1"><stop offset="0" stop-color="#26384C"/><stop offset="1" stop-color="#6E5A5C"/></linearGradient><linearGradient id="foot" x2="0" y2="1"><stop offset=".2" stop-color="%s" stop-opacity="0"/><stop offset="1" stop-color="%s"/></linearGradient>'
		'<linearGradient id="side"><stop stop-color="#0D0D10" stop-opacity=".88"/><stop offset=".4" stop-color="#0D0D10" stop-opacity=".62"/><stop offset=".6" stop-color="#0D0D10" stop-opacity=".45"/><stop offset=".68" stop-color="#0D0D10" stop-opacity=".9"/></linearGradient></defs>' % (G4, G4))
	return {'src_' + k: render('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 1920 1080">%s%s%s</svg>' % (w, h, fades_, r(0, 0, 1920, 1080, 0, '#0D0D10'), d.replace(BG, '#141418'))) for k, d in drawn.items()}


# The rows of Home as Manage rows draws them (build_manage_rows.py), over the real ones (build_row_styles.py): {style: how tall its cards are}
ROWS = {'poster': 330, 'wide': 286, 'unfold': 330, 'spine': 330, 'bill': 640, 'logo': 170, 'facts': 330, 'double': 436}
TOP_ROWS, NUMBERS = ('poster', 'wide', 'unfold', 'bill'), ('none', 'over', 'beside', 'corner', 'strip')  # a Top 10's, each with each: <style>_<numbers> (lumen/rowstyles.py)
MUSIC_ROWS = 'cover', 'round', 'vinyl', 'shelf', 'stage', 'tracks', 'twin', 'rank', 'songs'  # those of the Music tab
ROW_SCALE = .44
ROW_W, ROW_H = 845, 282  # a row's picture: the screen's width and the tallest row, at that scale


def row_looks(corner):
	"""{name: picture} for Manage rows: ROW_<style>_<0, 1>, a whole row across the screen, in two sets of colours; STYLE_<style>, a piece of it, to choose
	it by; and TOP_<page>, what is over the rows of Home. Words are bars, in any language. corner: a radius as the user's Corners have it."""
	drawn = []

	def cut(x, y, w, h, rad, inside):
		drawn.append(0)
		return '<clipPath id="k%d">%s</clipPath><g clip-path="url(#k%d)">%s</g>' % (len(drawn), r(x, y, w, h, corner(rad), '#fff'), len(drawn), inside)
	bar = lambda x, y, w, h=18, f='#8A8A92', extra='': r(x, y, w, h, h / 2, f, extra)

	def upright(n, x, y, w=220, h=330, rad=16, name=True):
		sky, thing, ground = PAINTS[n % len(PAINTS)]
		inside = (c(110 + (n % 3 - 1) * 34, 128, 50 + n % 2 * 12, thing), r(78, 70, 64, 200, 6, thing), p('M28 240l78-130 88 130z', thing))[n % 3]
		return cut(x, y, w, h, rad, '<g transform="translate(%s %s) scale(%.4f %.4f)">' % (x, y, w / 220, h / 330) + r(0, 0, 220, 330, 0, sky) + inside + p('M0 230q60-50 120-16t100-14v130h-220z', ground)
			+ (bar(30, 282, 110 + n * 37 % 50, 14, '#FFFFFF', 'opacity=".55"') if name else '') + '</g>')

	def across(n, x, y, w, h, rad=16, over=''):
		sky, thing, ground = PAINTS[n % len(PAINTS)]
		return cut(x, y, w, h, rad, '<g transform="translate(%s %s) scale(%.4f %.4f)">' % (x, y, w / 587, h / 330) + r(0, 0, 587, 330, 0, sky) + p('M150 260l130-150 120 150z', thing, 'opacity=".5"')
			+ p('M0 230q120-60 250-20t337-30v150h-587z', ground) + '</g>' + c(x + w * .72, y + h / 3, h * .14, thing) + over)
	bright = lambda x, y, w, h=22: bar(x, y, w, h, '#F2F2F4')

	def record_row(style, n):
		def sleeve(i, x, y, side, rad=14):
			sky, thing, ground = PAINTS[n(i) % len(PAINTS)]
			inside = (c(150, 130, 78, thing) + c(196, 176, 50, ground), ''.join(r(34 + j * 38, 270 - tall, 24, tall, 4, thing) for j, tall in enumerate((90, 150, 120, 200, 140, 170))), p('M-10 300L110 110l80 110 50-60 110 140z', thing), c(150, 150, 96, thing) + c(150, 150, 60, sky) + c(150, 150, 26, thing))[n(i) % 4]
			return cut(x, y, side, side, rad, '<g transform="translate(%s %s) scale(%.4f)">' % (x, y, side / 300) + r(0, 0, 300, 300, 0, sky) + inside + '</g>')
		disc = lambda x, y, rad: c(x, y, rad, '#1D1D21') + ''.join(c(x, y, rad * part, 'none', 'stroke="#3A3A42" stroke-width="3"') for part in (.9, .74, .58)) + c(x, y, rad * .33, PAINTS[n(0) % len(PAINTS)][1]) + c(x, y, rad * .05, '#0D0D10')
		two = lambda i, x, y: bar(x, y, 130 + i * 53 % 90, 18) + bar(x, y + 30, 90 + i * 37 % 60, 14, '#5E5E66')
		if style == 'cover':
			return ''.join(sleeve(i, 40 + i * 298, 0, 270) + two(i, 40 + i * 298, 288) for i in range(7))
		if style == 'round':
			return ''.join('<clipPath id="o%d">%s</clipPath><g clip-path="url(#o%d)">%s</g>' % (i, c(170 + i * 296, 130, 130, '#fff'), i, sleeve(i + 1, 40 + i * 296, 0, 260, 0)) + bar(100 + i * 296, 282, 140, 18) for i in range(7))
		if style == 'vinyl':
			return disc(365, 165, 158) + ''.join(sleeve(i, 40 + i * 358 + (160 if i else 0), 0, 330) for i in range(5))
		if style == 'shelf':
			side = lambda i, x: r(x, 0, 62, 330, 5, PAINTS[n(i) % len(PAINTS)][i % 3 and 0 or 2]) + r(x, 0, 62, 330, 5, '#FFFFFF', 'opacity=".07"') + r(x + 23, 120 - i * 31 % 60, 16, 186 + i * 31 % 60, 8, '#C9C9CF')
			return side(0, 40) + sleeve(1, 110, 0, 330) + ''.join(side(i + 2, 448 + i * 70) for i in range(22))
		if style == 'stage':
			return (across(n(0), 40, 0, 1560, 640, 22, r(40, 0, 1560, 640, 0, 'url(#left)') + sleeve(1, 96, 284, 300) + bright(436, 330, 520, 84) + bar(436, 456, 460, 22, '#D0D0D4') + bar(436, 506, 640, 18))
				+ across(n(1), 1628, 0, 1560, 640, 22))
		if style == 'tracks':
			return ''.join(cut(40 + i * 768, 0, 740, 330, 16, r(40 + i * 768, 0, 740, 330, 0, '#33333A' if not i else '#26262C') + sleeve(i, 40 + i * 768, 0, 330, 0)) + bright(396 + i * 768, 30, 220, 24)
				+ ''.join(bar(396 + i * 768, 88 + j * 32, 200 + j * 47 % 90, 14, '#6E6E77') + bar(716 + i * 768, 88 + j * 32, 40, 14, '#55555E') for j in range(7)) for i in range(3))
		if style == 'twin':
			return ''.join(sleeve(i + j * 3, 40 + i * 195, j * 211, 175, 12) for i in range(10) for j in range(2))
		if style == 'rank':
			return ''.join('<text x="%d" y="262" font-family="Inter, DejaVu Sans, sans-serif" font-weight="800" font-size="280" text-anchor="middle" fill="%s" stroke="#8A8A92" stroke-width="%d">%d</text>' % (
				130 + i * 460, '#F2F2F4' if not i else '#0D0D10', 0 if not i else 5, i + 1) + sleeve(i, 210 + i * 460, 0, 270) + two(i, 210 + i * 460, 288) for i in range(5))
		return r(28, -4, 590, 80, corner(16), '#F2F2F4') + ''.join(sleeve(i * 4 + j, 40 + i * 614, 6 + j * 86, 60, 8) + bar(120 + i * 614, 14 + j * 86, 170 + (i + j) * 53 % 110, 18, '#141418' if not i + j else '#8A8A92')
			+ bar(120 + i * 614, 44 + j * 86, 120 + (i + j) * 37 % 60, 14, '#5E5E66') + bar(548 + i * 614, 28 + j * 86, 44, 14, '#5E5E66') for i in range(4) for j in range(4))

	def digits(n, x, y, size, on=True, anchor='middle'):
		"""y: their lower edge. Not on: only their outline."""
		return '<text x="%.1f" y="%.1f" font-family="Inter, DejaVu Sans, sans-serif" font-weight="800" font-size="%d" text-anchor="%s" fill="%s" stroke="#8A8A92" stroke-width="%d">%d</text>' % (x, y, size, anchor, '#F2F2F4' if on else '#0D0D10', 0 if on else 5, n)

	def top_row(style, numbers, n):
		"""A Top 10: its number on the picture, beside it, in its corner or on a strip; the first card is the selected one."""
		h, wide, step, rad, away, side = {'poster': (330, 220, 248, 16, 170, 76), 'wide': (225, 400, 428, 16, 150, 76), 'unfold': (330, 220, 248, 16, 170, 76), 'bill': (640, 1560, 1588, 22, 0, 150)}[style]
		away, side = away if numbers == 'beside' else 0, side if numbers == 'strip' else 0
		out, x = '', 40
		for i in range(8 if style == 'poster' else 7 if style == 'unfold' else 5 if style == 'wide' else 2):
			w, on = 587 if style == 'unfold' and not i else wide, not i
			flat = w > 220  # a wide picture has its title at the left, and so its number at the right
			if away:
				out += digits(i + 1, x + away * .53, h - 12, 330 if h > 300 else 270, on)
			at, w = x + away, w - side if style == 'bill' else w
			total = w + side
			words = (bright(at + side + 56, 300, 520, 84) + bar(at + side + 56, 446, 460, 22, '#D0D0D4') + ''.join(bar(at + side + 56, 496 + j * 38, long, 18) for j, long in enumerate((800, 760, 520)))) if style == 'bill' else (
				bright(at + side + 26, h - 47, 130 if style == 'wide' else 230, 22 if style == 'wide' else 30) if flat else '')
			picture = across(n(i), at + side, 0, w, h, 0, (r(at + side, 0, w, h, 0, 'url(#left)') if style == 'bill' else '') + words) if flat else upright(n(i), at + side, 0, w, h, 0, numbers != 'over')
			on_it = ''
			if numbers == 'over':
				on_it = digits(i + 1, at + w - 24, h - 22, 300 if style == 'bill' else 130, True, 'end') if flat else digits(i + 1, at + 18, h - 20, 130, True, 'start')
			elif numbers == 'beside' and style == 'bill':
				on_it = digits(i + 1, at + w - 60, h - 50, 520, False, 'end')
			elif numbers == 'corner':
				box = 150 if style == 'bill' else 86
				on_it = r(at + w - box, -30, box + 30, box + 30, corner(24), '#F2F2F4' if on else '#0D0D10') + digits(i + 1, at + w - box / 2, box * .74, box * .66).replace('#F2F2F4', '#141418' if on else '#F2F2F4')
			elif side:
				on_it = r(at, 0, side, h, 0, '#F2F2F4' if on else '#33333A') + digits(i + 1, at + side / 2, h / 2 + side * .25, side * .72).replace('#F2F2F4', '#141418' if on else '#D0D0D4')
			out += cut(at, 0, total, h, rad, picture + on_it)
			out += bar(at + 2, 250, 210 + i * 53 % 90, 20) if style == 'wide' else ''
			x = at + total + step - wide
		return out

	def row(style, k):
		n = lambda i: i * 5 + k * 4
		if '_' in style:
			return top_row(*style.split('_'), n)
		if style == 'poster':
			return ''.join(upright(n(i), 40 + i * 248, 0) for i in range(8))
		if style == 'wide':
			return ''.join(across(n(i), 40 + i * 428, 0, 400, 225, 16, bright(66 + i * 428, 178, 130)) + bar(42 + i * 428, 250, 210 + i * 53 % 90, 20) for i in range(5))
		if style == 'unfold':
			return across(n(0), 40, 0, 587, 330, 16, bright(76, 262, 230, 30)) + ''.join(upright(n(i + 1), 655 + i * 248, 0) for i in range(6))
		if style == 'spine':
			side = lambda i, x: upright(n(i), x, 0, 122, 330, 12, False) + cut(x, 0, 122, 330, 12, r(x, 0, 122, 330, 0, '#0D0D10', 'opacity=".45"')) + r(x + 52, 140 - i * 31 % 60, 18, 160 + i * 31 % 60, 9, '#C9C9CF')
			return side(0, 40) + across(n(1), 178, 0, 587, 330, 16, bright(214, 262, 230, 30)) + ''.join(side(i + 2, 793 + i * 138) for i in range(9))
		if style == 'bill':
			return (across(n(0), 40, 0, 1560, 640, 22, r(40, 0, 1560, 640, 0, 'url(#left)') + bright(96, 300, 520, 84) + bar(96, 446, 460, 22, '#D0D0D4') + ''.join(bar(96, 496 + i * 38, w, 18) for i, w in enumerate((800, 760, 520))))
				+ across(n(1), 1628, 0, 1560, 640, 22))
		if style == 'logo':
			return ''.join(cut(40 + i * 328, 0, 300, 170, 14, r(40 + i * 328, 0, 300, 170, 0, PAINTS[n(i) % len(PAINTS)][0]) + r(40 + i * 328 + (300 - w) / 2, 62, w, 46, 12, PAINTS[n(i) % len(PAINTS)][1]))
				for i, w in enumerate((190, 150, 210, 170, 140, 200)))
		if style == 'facts':
			return ''.join(cut(40 + i * 618, 0, 590, 330, 16, r(40 + i * 618, 0, 590, 330, 0, '#33333A' if not i else '#26262C') + upright(n(i), 40 + i * 618, 0, 220, 330, 0)) + bright(284 + i * 618, 34, 190 + i * 40, 24)
				+ bar(284 + i * 618, 82, 230, 16) + ''.join(bar(284 + i * 618, 140 + j * 32, w, 14, '#6E6E77') for j, w in enumerate((310, 290, 316, 280, 180))) for i in range(4))
		if style == 'double':
			return ''.join(upright(n(i) + j * 5, 40 + i * 160, j * 226, 140, 210, 10) for i in range(12) for j in range(2))
		if style in MUSIC_ROWS:
			return record_row(style, n)
	fades_ = '<defs><linearGradient id="left"><stop offset="0" stop-color="#0D0D10" stop-opacity=".85"/><stop offset=".6" stop-color="#0D0D10" stop-opacity="0"/></linearGradient></defs>'
	svg = lambda w, h, view, body: render('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="%s">%s%s</svg>' % (w, h, view, fades_, body))
	out = {'row_%s_%d' % (style, k): svg(ROW_W, ROW_H, '0 0 %.2f %.2f' % (ROW_W / ROW_SCALE, ROW_H / ROW_SCALE), row(style, k)) for style in (*ROWS, *MUSIC_ROWS, *(s + '_' + n for s in TOP_ROWS for n in NUMBERS)) for k in (0, 1)}
	# how much of the row a choice shows: as much as makes them all begin 12 from the frame's side and look about as large; and how tall what is in it is
	seen = {'poster': (800, 330), 'wide': (790, 270), 'unfold': (890, 330), 'spine': (880, 330), 'bill': (1640, 640), 'logo': (600, 170), 'facts': (860, 330), 'double': (1000, 436),
		'cover': (800, 330), 'round': (800, 310), 'vinyl': (880, 330), 'shelf': (880, 330), 'stage': (1640, 640), 'tracks': (860, 330), 'twin': (900, 386), 'rank': (880, 330), 'songs': (640, 330)}
	seen.update({'%s_%s' % (style, n): seen[style] for style in TOP_ROWS for n in NUMBERS})
	for style, (w, tall) in seen.items():
		h, left = w * 122 / 228, 30 if style == 'rank' else 24 if style == 'songs' else 40
		out['style_' + style] = svg(228, 122, '%.1f %.1f %d %.1f' % (left - 12 * w / 228, (tall - h) / 2, w, h), r(-1000, -1000, 6000, 3000, 0, '#0D0D10') + row(style, 0))
	pill = lambda x, y, w, f, h=64: r(x, y, w, h, corner(h / 2), f)
	top = lambda tv: (r(700, 0, 1240, 500, 0, '#26384C') + c(1560, 190, 90, '#C98F6B', 'opacity=".8"') + p('M620 470L960 260 1180 370 1400 240 1660 360 1930 260V520H620z', '#1D2A38') + r(690, 0, 1240, 520, 0, 'url(#side)') + r(0, 240, 1930, 280, 0, 'url(#down)')
		+ pill(686, 30, 634, G4, 84) + (pill(1100, 40, 212, L) if tv else pill(918, 40, 172, L)) + bar(954, 63, 100, f='#8A8A92' if tv else '#141418') + bar(1136, 63, 140, f='#141418' if tv else '#8A8A92') + ''.join(c(x, 72, 11, '#8A8A92') for x in (728, 802, 878))
		+ bright(40, 180, 480, 74) + bar(40, 306, 560) + ''.join(bar(40, 354 + i * 34, w, 14, '#5E5E66') for i, w in enumerate((880, 830, 640))))
	more = ('<defs><linearGradient id="side"><stop offset="0" stop-color="#0D0D10"/><stop offset=".6" stop-color="#0D0D10" stop-opacity="0"/></linearGradient>'
	        '<linearGradient id="down" x2="0" y2="1"><stop offset="0" stop-color="#0D0D10" stop-opacity="0"/><stop offset=".8" stop-color="#0D0D10"/></linearGradient></defs>')
	for tv, page in enumerate(('movie', 'tv')):
		out['top_' + page] = svg(ROW_W, 210, '0 0 %.2f %.2f' % (ROW_W / ROW_SCALE, 210 / ROW_SCALE), more + top(tv))
	bars = ''.join(bar(x, 63, wide, f='#141418' if x == 1236 else '#8A8A92') for x, wide in ((834, 100), (1016, 140), (1236, 72))) + ''.join(c(x, 72, 11, '#8A8A92') for x in (608, 682, 758))
	record = ('<g transform="translate(1490 150) scale(1.1333)">' + cut(0, 0, 300, 300, 14, r(0, 0, 300, 300, 0, '#5B3A44') + c(150, 130, 78, '#D9B38C') + c(196, 176, 50, '#2E1D25')) + '</g>')
	out['top_music'] = svg(ROW_W, 210, '0 0 %.2f %.2f' % (ROW_W / ROW_SCALE, 210 / ROW_SCALE), more + r(700, 0, 1240, 500, 0, '#3A2730') + c(1300, 200, 190, '#5B3A44') + r(690, 0, 1240, 520, 0, 'url(#side)') + r(0, 240, 1930, 280, 0, 'url(#down)')
		+ pill(566, 30, 786, G4, 84) + pill(1202, 40, 140, L) + bars + bright(40, 180, 480, 74) + bar(40, 306, 560) + ''.join(bar(40, 354 + i * 34, w, 14, '#5E5E66') for i, w in enumerate((880, 640))) + record)
	return out


def scene(w, h):
	"""A night by the sea. The moon's light on the water ends above where the words usually are."""
	return render('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 44 560 256" preserveAspectRatio="xMidYMid slice">' % (w, h)
		+ r(0, 0, 560, 315, 0, '#3B4152') + c(372, 122, 58, L) + p('M0 176L92 118l70 44 84-70 106 84 62-34 146 70v127H0z', '#23262F') + r(0, 206, 560, 109, 0, '#2B313D')
		+ p('M318 218h108M334 230h76M348 242h48', 'none', 'stroke="%s" stroke-width="6" stroke-linecap="round" opacity=".45"' % L) + '</svg>')
