"""The drawings of the settings (Settings.xml, SettingsCategory.xml): one per section, a few flat shapes with one of them lit
(the light in Lumen's mark). make_textures.py saves each twice under media/lumen/settings/: NAME.png, its poster (220 x 330,
square: mask_poster.png gives it the corners the user chose), and NAME_art.png, the drawing alone on nothing, for a page's right
side. build_pages.py uses them by these names. And avatars(), a light of the sky for each profile that has no picture
(LoginScreen.xml, SettingsProfile.xml), and scene(), the picture Lumen's Subtitles page shows the look of subtitles on.

Drawn as SVG and rendered by ImageMagick (librsvg)."""
import io
import math
import subprocess

from PIL import Image

L = '#EADBC0'  # the light in Lumen's mark
G1, G2, G3, G4 = '#4A4A54', '#3A3A42', '#2C2C33', '#212127'
BG = 'GAP'  # what a gap between two shapes shows: the poster's or the page's colour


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


# One drawing per section, in a poster's 200 x 300; the name goes under it. One thing in each is lit.
ART = {
 'player': c(100, 112, 64, L) + p('M82 80v64a5 5 0 0 0 7.6 4.3l52-32a5 5 0 0 0 0-8.6l-52-32A5 5 0 0 0 82 80z', BG),
 'media': c(126, 84, 50, L) + r(26, 78, 72, 104, 9, BG) + r(30, 82, 64, 96, 7, G1) + r(54, 94, 72, 104, 9, BG) + r(58, 98, 64, 96, 7, G2)
          + r(82, 110, 72, 104, 9, BG) + r(86, 114, 64, 96, 7, G3),
 'interface': r(26, 62, 148, 16, 8, G2) + r(26, 108, 148, 16, 8, G2) + r(26, 154, 148, 16, 8, G2) + c(66, 70, 24, BG) + c(66, 70, 19, G1)
          + c(130, 116, 32, BG) + c(130, 116, 27, L) + c(84, 162, 24, BG) + c(84, 162, 19, G1),
 'system': ''.join(r(x, 38, 12, 150, 6, G1) for x in (68, 94, 120)) + ''.join(r(25, y, 150, 12, 6, G1) for y in (81, 107, 133))
          + r(41, 54, 118, 118, 22, BG) + r(47, 60, 106, 106, 18, G3) + c(100, 113, 30, L),
 'services': ''.join('<path d="M%d 60A%d %d 0 0 1 46 %d" fill="none" stroke="%s" stroke-width="15" stroke-linecap="round"/>' % (46 + q, q, q, 60 + q, col)
          for q, col in ((50, G1), (84, G2), (118, G3))) + c(48, 62, 20, L),
 'tv': r(22, 54, 156, 104, 14, G3) + p('M46 158a54 54 0 0 1 108 0z', L) + r(22, 158, 156, 6, 3, BG) + r(66, 176, 68, 11, 5.5, G1),
 'games': c(100, 62, 27, G2) + c(48, 114, 27, G2) + c(100, 166, 27, G2) + c(152, 114, 27, L),
 'addons': ''.join(r(28 + 51 * i, 42 + 51 * j, 42, 42, 10, (G1, G2, G3)[(i * 2 + j) % 3]) for i in range(3) for j in range(3) if (i, j) != (2, 1))
          + c(151, 114, 21, L),
 'files': c(134, 82, 46, L) + p('M22 86a12 12 0 0 1 12-12h40a12 12 0 0 1 8.500 3.500L94 89h72a12 12 0 0 1 12 12v80a12 12 0 0 1-12 12H34a12 12 0 0 1-12-12z', BG)
          + p('M28 92a10 10 0 0 1 10-10h34a10 10 0 0 1 7 3L90 96h72a10 10 0 0 1 10 10v70a10 10 0 0 1-10 10H38a10 10 0 0 1-10-10z', G2)
          + r(28, 124, 144, 62, 10, G3),
 'profiles': c(132, 80, 25, G1) + p('M88 178a44 44 0 0 1 88 0z', G3) + c(80, 92, 39, BG) + c(80, 92, 33, L) + p('M18 190a62 62 0 0 1 124 0z', BG)
          + p('M24 190a56 56 0 0 1 112 0z', G2),
 'sysinfo': c(100, 112, 66, G3) + p(moon(100, 112, 66, .36), L),
 'eventlog': ''.join(r(60, y, w, 11, 5.5, col) + c(38, y + 5.5, 6, col) for y, w, col in ((52, 96, G3), (80, 116, G2), (136, 84, G2), (164, 108, G3)))
          + r(60, 107, 104, 13, 6.5, G1) + c(38, 113.5, 14, L),
 'general': c(100, 112, 38, L) + rays(100, 112, 57, 72, 12, 9, G1),
 'metadata': c(56, 74, 30, L) + r(98, 56, 76, 14, 7, G1) + r(98, 80, 48, 14, 7, G2) + r(26, 122, 148, 11, 5.5, G2) + r(26, 144, 132, 11, 5.5, G2)
          + r(26, 166, 142, 11, 5.5, G3) + r(26, 188, 78, 11, 5.5, G3),
 'appearance': p('M100 44a68 68 0 0 0 0 136z', L) + r(108, 44, 68, 136, 0, G3) ,
 'rows': ''.join(r(33 + 48 * i, 38 + 66 * j, 38, 56, 6, L if (i, j) == (1, 1) else (G1, G2, G3)[j]) for i in range(3) for j in range(3)),
 'surprise': '<g transform="rotate(-12 100 114)">' + r(38, 52, 124, 124, 28, G3) + c(68, 82, 11, G1) + c(132, 82, 11, G1) + c(68, 146, 11, G1) + c(132, 146, 11, G1)
          + c(100, 114, 19, L) + '</g>',
 'playback': c(100, 112, 58, 'none', 'stroke="%s" stroke-width="15"' % G3) + p('M100 54A58 58 0 1 1 44.8 129.9', 'none', 'stroke="%s" stroke-width="15" stroke-linecap="round"' % L)
          + p('M90 90l24 22-24 22', 'none', 'stroke="%s" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"' % G1),
 'sources': r(26, 46, 148, 26, 13, L) + r(26, 82, 124, 26, 13, G1) + r(26, 118, 100, 26, 13, G2) + r(26, 154, 76, 26, 13, G3) + r(26, 190, 52, 26, 13, G4),
 'subtitles': c(100, 96, 60, L) + r(22, 112, 156, 60, 16, BG) + r(32, 120, 136, 18, 9, G1) + r(56, 148, 88, 18, 9, G2),
 'downloads': r(94, 30, 12, 26, 6, G3) + r(62, 42, 12, 26, 6, G3) + r(126, 42, 12, 26, 6, G3) + c(100, 112, 40, L)
          + p('M34 142v26a22 22 0 0 0 22 22h88a22 22 0 0 0 22-22v-26', 'none', 'stroke="%s" stroke-width="14" stroke-linecap="round"' % G1),
 'advanced': c(100, 112, 66, 'none', 'stroke="%s" stroke-width="13" stroke-dasharray="80 58.23" stroke-linecap="round"' % G3)
          + c(100, 112, 42, 'none', 'stroke="%s" stroke-width="13" stroke-dasharray="52 35.96" stroke-linecap="round"' % G1) + c(100, 112, 17, L),
}


# The same for the windows that aren't settings (build_media.py): the drawing alone, for beside a list's rows when a folder has no picture.
STAR = 'M100 62l15.4 32.8 36 4.500-26.600 24.700 7 35.600L100 141.800 68.200 159.600l7-35.600-26.600-24.700 36-4.500z'
PAGES = {
 'videos': r(24, 50, 152, 124, 14, G3) + ''.join(r(36 + 23 * i, y, 13, 10, 3, BG) for i in range(6) for y in (58, 156)) + r(36, 76, 128, 72, 6, G2)
           + '<clipPath id="v"><rect x="36" y="76" width="128" height="72" rx="6"/></clipPath><g clip-path="url(#v)">' + c(122, 108, 21, L) + p('M30 152l42-44 26 26 16-14 40 36z', G1) + '</g>',
 'music': c(100, 112, 68, G3) + c(100, 112, 54, 'none', 'stroke="%s" stroke-width="3"' % G2) + c(100, 112, 42, 'none', 'stroke="%s" stroke-width="3"' % G2) + c(100, 112, 25, L) + c(100, 112, 5, BG),
 'pictures': '<g transform="rotate(-9 90 100)">' + r(30, 48, 112, 92, 9, G1) + '</g>' + r(46, 70, 130, 108, 13, BG) + r(52, 76, 118, 96, 9, G3) + c(136, 106, 14, L)
             + '<clipPath id="i"><rect x="52" y="76" width="118" height="96" rx="9"/></clipPath><g clip-path="url(#i)">' + p('M46 178l42-52 26 30 14-14 44 40z', G1) + '</g>',
 'playlist': ''.join(r(30, y, w, 13, 6.5, col) for y, w, col in ((58, 140, G1), (86, 116, G2), (114, 74, G3), (142, 60, G3))) + c(134, 146, 40, BG) + c(134, 146, 33, L) + p('M125 130v32a3 3 0 0 0 4.600 2.500l24-16a3 3 0 0 0 0-5l-24-16A3 3 0 0 0 125 130z', BG),
 'favourites': c(100, 112, 68, G3) + '<g transform="translate(20 22.4) scale(.8)">' + p(STAR, L, 'stroke="%s" stroke-width="9" stroke-linejoin="round"' % L) + '</g>',
}


# The profiles' pictures, in 200 x 200, on a lighter tile than the posters': the page behind them is darker still.
SKY = (
 # a moon
 '<g transform="rotate(-24 100 100)">' + c(100, 100, 58, G2) + p(moon(100, 100, 58, .3), L) + '</g>' + c(38, 52, 4.5, G1) + c(166, 40, 6, G1) + c(158, 158, 4.5, G1),
 # a sun
 c(100, 100, 36, L) + rays(100, 100, 56, 72, 12, 9, G1),
 # a planet with its ring, which goes behind it at the top
 '<g transform="rotate(-22 100 100)">' + p('M28 100a72 20 0 0 1 144 0', 'none', 'stroke="%s" stroke-width="9" stroke-linecap="round"' % G2) + c(100, 100, 42, L)
 + p('M28 100a72 20 0 0 0 144 0', 'none', 'stroke="%s" stroke-width="19"' % BG) + p('M28 100a72 20 0 0 0 144 0', 'none', 'stroke="%s" stroke-width="9" stroke-linecap="round"' % G1) + '</g>',
 # the sun on the sea
 p('M48 108a52 52 0 0 1 104 0z', L) + r(24, 118, 152, 10, 5, G1) + r(46, 138, 108, 10, 5, G2) + r(70, 158, 60, 10, 5, G2),
 # a world going round another
 c(100, 100, 66, 'none', 'stroke="%s" stroke-width="8"' % G2) + c(100, 100, 26, G1) + c(146.7, 53.3, 29, BG) + c(146.7, 53.3, 21, L),
 # a comet
 '<g transform="rotate(-38 100 100)">' + r(26, 80, 88, 11, 5.5, G2) + r(8, 97, 104, 11, 5.5, G1) + r(40, 114, 74, 11, 5.5, G2) + c(134, 102, 37, BG) + c(134, 102, 29, L) + '</g>',
)


GRADIENT = ('<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#222229"/>'
            '<stop offset=".64" stop-color="#131317"/></linearGradient></defs>')


def render(svg):
	png = subprocess.run(['magick', '-background', 'none', 'svg:-', 'PNG32:-'], input=svg.encode(), capture_output=True, check=True).stdout
	return Image.open(io.BytesIO(png)).convert('RGBA')


def sheet(drawings, w, h, view, gap, back=''):
	"""{name: image}. One SVG with every drawing side by side, then cut up: ImageMagick takes about a second for each file."""
	cells = ''.join('<svg x="%d" y="0" width="%d" height="%d" viewBox="%s">%s%s</svg>' % (i * w, w, h, view, back, d.replace(BG, gap))
	                for i, d in enumerate(drawings.values()))
	whole = render('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">%s%s</svg>' % (len(drawings) * w, h, GRADIENT, cells))
	if whole.size != (len(drawings) * w, h):
		raise ValueError('the drawings rendered at %d x %d' % whole.size)
	return {k: whole.crop((i * w, 0, (i + 1) * w, h)) for i, k in enumerate(drawings)}


def pictures():
	"""{path under media/lumen/: image}"""
	posters = sheet(ART, 220, 330, '0 0 200 300', '#18181D', '<rect width="200" height="300" fill="url(#g)"/>')
	arts = sheet({**ART, **PAGES}, 640, 640, '0 26 200 200', '#0B0B0E')
	return {**{'settings/%s.png' % k: img for k, img in posters.items()}, **{'settings/%s_art.png' % k: img for k, img in arts.items()}}


def avatars():
	"""{path under media/lumen/: image}, 1.png to 6.png, and add.png for a new one: square, their corners come from the mask they are
	drawn with."""
	s, tile = 416, '#1E1E24'
	all_ = {**{str(i + 1): d for i, d in enumerate(SKY)}, 'add': r(94, 58, 12, 84, 6, L) + r(58, 94, 84, 12, 6, L)}
	cells = ''.join('<svg x="%d" y="0" width="%d" height="%d" viewBox="0 0 200 200">%s%s</svg>' % (i * s, s, s, r(0, 0, 200, 200, 0, tile), d.replace(BG, tile)) for i, d in enumerate(all_.values()))
	whole = render('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">%s</svg>' % (len(all_) * s, s, cells))
	return {'avatars/%s.png' % k: whole.crop((i * s, 0, (i + 1) * s, s)) for i, k in enumerate(all_)}


def scene(w, h):
	"""A night by the sea. The moon's light on the water ends above where the words usually are."""
	return render('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 44 560 256" preserveAspectRatio="xMidYMid slice">' % (w, h)
		+ r(0, 0, 560, 315, 0, '#3B4152') + c(372, 122, 58, L) + p('M0 176L92 118l70 44 84-70 106 84 62-34 146 70v127H0z', '#23262F') + r(0, 206, 560, 109, 0, '#2B313D')
		+ p('M318 218h108M334 230h76M348 242h48', 'none', 'stroke="%s" stroke-width="6" stroke-linecap="round" opacity=".45"' % L) + '</svg>')
