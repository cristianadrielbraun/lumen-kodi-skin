"""Generates skin.lumen/media/lumen/*.png and the corner themes. Run: python3 tools/make_textures.py

Corners (Lumen settings > Appearance > Corners) are Kodi skin themes: media/Soft.xbt and media/Square.xbt hold the
textures whose corners differ from the round ones (Round is the skin's own media), and Kodi takes a theme's texture
over the skin's wherever it is used, buttons and masks included. Every radius goes through corner(): Round keeps it,
Soft caps it at SOFT px on screen, Square makes it 0. The themes are written by xbt.py (the format Kodi 21 reads).
media/Textures.xbt holds every texture under media/lumen/ but LOOSE, and Kodi's Default*.png icons (DEFAULT_ICONS), the
ones it gives items without art. Kodi reads a texture from the bundle before a file of the same name (a theme's bundle
first of all), and unpacking a bundle's raw pixels is quicker than decoding a PNG, much so on the box's ARM cores. The
PNGs stay in the repository as the bundle's sources (hand-drawn ones included: KEEP_ROUND); build_repo.py and
deploy.sh leave the packed ones out of the skin.
Icons are drawn as SVG in tools/icons/ and rendered by ImageMagick (librsvg): see icon()."""
import functools
import io
import os
import subprocess

import math
from PIL import Image, ImageChops, ImageDraw, ImageFilter

import build_button_lights
import xbt

OUT = os.path.join(os.path.dirname(__file__), '..', 'skin.lumen', 'media', 'lumen')
SS = 8  # supersampling for smooth edges: shapes are drawn SS times larger, then box-filtered down (each pixel takes
# its exact coverage; Lanczos left ringing along small curves)
GLASS = (686, 30, 634, 84)  # x, y, w, h of the glass bar behind the tabs (keep in sync with build_home.py)
BAR_BESIDE = 60  # px of the bar beside its left end that are stretched as it opens for the search field (keep in sync with build_home.py)


SHAPES = ('round', 'soft', 'square')
THEMES = {'soft': 'Soft', 'square': 'Square'}  # media/<name>.xbt: the value of Kodi's lookandfeel.skintheme
SOFT = 12  # Soft's corner radius, in screen pixels (1080p): the size of the drawn squircle (rrect)
# drawn once by hand: Round keeps these files as they are; Soft and Square are made from them (season_pill) or
# drawn alike (disc, skel_line)
KEEP_ROUND = ('pill_check_fo.png', 'pill_check_nf.png', 'pill_check_sel.png', 'disc.png', 'skel_line.png')
SHAPE = 'round'
DONE = {}  # name -> image, for the shape being generated


def corner(r, scale=1.0):
	"""A corner radius (texture pixels) for the shape being generated. scale: texture pixels per screen pixel, for
	textures the skin draws smaller or larger than they are."""
	if SHAPE == 'square':
		return 0
	if SHAPE == 'soft':
		return min(r, SOFT * scale)
	return r


SQUIRCLE = 4  # Soft's corners: a squircle (superellipse of this exponent; a circle is 2). The curve eases out of the
# straight edges instead of meeting them at a kink, so a small corner reads smooth


def rrect(d, box, radius=0, fill=None, outline=None, width=1):
	"""ImageDraw.rounded_rectangle for the shape being generated: Soft draws its corners as squircles (SQUIRCLE)."""
	if SHAPE != 'soft' or radius <= 0:
		return d.rounded_rectangle(box, radius, fill=fill, outline=outline, width=width)
	x0, y0, x1, y1 = box
	n = SQUIRCLE

	def outline_of(x0, y0, x1, y1, r):
		r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
		if r <= 0:
			return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
		pts = []
		for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
			for i in range(65):
				t = math.radians(a0 + 90 * i / 64)
				c, s_ = math.cos(t), math.sin(t)
				pts.append((cx + r * math.copysign(abs(c) ** (2 / n), c), cy + r * math.copysign(abs(s_) ** (2 / n), s_)))
		return pts
	r = radius
	if fill is not None:
		d.polygon(outline_of(x0, y0, x1, y1, r), fill=fill)
	if outline is not None:
		im = d._image
		mask = Image.new('L', im.size, 0)
		m = ImageDraw.Draw(mask)
		m.polygon(outline_of(x0, y0, x1, y1, r), fill=255)
		if x1 - x0 > 2 * width and y1 - y0 > 2 * width:
			m.polygon(outline_of(x0 + width, y0 + width, x1 - width, y1 - width, max(r - width, 0)), fill=0)
		im.paste(outline, mask=mask)


def save(img, name):
	if name.startswith(('fill/', 'pill.', 'pill52', 'pill_', 'bar_beside')):  # zoomed as they are pressed or as the search field opens, what is clear beside an edge is mixed into it: white, not black
		clear = Image.new('RGBA', img.size, (255, 255, 255, 0))
		clear.paste(img, mask=img.getchannel('A').point(lambda a: 255 if a else 0))
		img = clear
	DONE[name] = img


def small_backdrop(x, y, w, h, low):
	"""Backdrop size Small (Includes_Lumen.xml: L_BackdropSmall, L_BackdropMirror): the masks of the picture and of its mirror.
	The w x h picture fades, eased, over its left, top and bottom (320, 150 and 200 px of 860 x 484) in a frame h tall at y. It
	is drawn low px lower than the frame (faces sit above the middle of most backdrops), its bottom low px masked off; above
	it a copy flipped upside down fills the frame's first low px with the picture's top rows mirrored (a mask follows a scale
	crop, so the copy is as large as the picture, and masked but for those rows)."""
	import numpy as np
	left, top, bottom = 320 * w / 860, 150 * h / 484, 200 * h / 484

	def ease(t):
		t = np.clip(t, 0, 1)
		return t * t * t * (t * (t * 6 - 15) + 10)
	frame = lambda down: ease((down + 0.5) / top) * ease((h - down - 0.5) / bottom)
	across = lambda x: ease((x + 0.5) / left)
	step = (4, 1)  # every row: the two meet inside a fade
	picture = backdrop_mask((x, y + low, w, h), lambda x, down: frame(down + low)[:, None] * across(x)[None, :], step)
	mirror = backdrop_mask((x, y + low - h, w, h), lambda x, down: frame(down - (h - low))[:, None] * across(x)[None, :], step, flip=True)
	return picture, mirror


def rounded(w, h, r, fill=(255, 255, 255, 255), scale=1.0, exact=False):
	"""A filled rounded rectangle; exact: r is already the shape's radius (around())."""
	big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
	rrect(ImageDraw.Draw(big), (0, 0, w * SS - 1, h * SS - 1), (r if exact else corner(r, scale)) * SS, fill=fill)
	return big.resize((w, h), Image.BOX)


def empty_slot(w, h, r, dash=0):
	"""An empty card, where there is no poster: solid, as they lie over each other. dash: with an edge of dashes this wide."""
	img = rounded(w, h, r, (0x2B, 0x2B, 0x30, 255))
	if not dash:
		return img
	inner, dashes = Image.new('L', (w, h), 255), Image.new('L', (w, h), 0)
	inner.paste(0, (dash, dash, w - dash, h - dash), rounded(w - 2 * dash, h - 2 * dash, max(0, corner(r) - dash), exact=True).getchannel('A'))
	draw = ImageDraw.Draw(dashes)
	for along, box in ((w, lambda a, b: (a, 0, b, h)), (h, lambda a, b: (0, a, w, b))):  # as many as fit, with one at each corner
		many = round(along / (4 * dash))
		step = along / (many + .5)
		for k in range(many + 1):
			a, b = round(k * step), round((k + .5) * step) - 1
			for edge in ((0, 0, w, dash - 1), (0, h - dash, w, h - 1)) if along == w and box(0, 1)[3] == h else ((0, 0, dash - 1, h), (w - dash, 0, w - 1, h)):
				x0, y0, x1, y1 = box(a, b)
				draw.rectangle((max(x0, edge[0]), max(y0, edge[1]), min(x1, edge[2]), min(y1, edge[3])), fill=255)
	alpha = img.getchannel('A')
	img = Image.composite(Image.new('RGBA', (w, h), (0x55, 0x55, 0x5D, 255)), Image.new('RGBA', (w, h), (0x1D, 0x1D, 0x21, 255)), ImageChops.multiply(inner, dashes))
	img.putalpha(alpha)
	return img


def shadow(w, h, r, pad, blur, alpha):
	img = Image.new('RGBA', (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
	img.paste(rounded(w, h, r, (0, 0, 0, alpha)), (pad, pad))
	return img.filter(ImageFilter.GaussianBlur(blur))


def under_card(w, h, r, lies, blur):
	"""The mask of a card that another one lies on, that much further left: with what it throws on this one. So a card is one picture, not its poster and a shadow (build_library_tab.py posters()). Where the
	cards are drawn apart, a bit more of it is seen."""
	card, pad = rounded(w, h, r), 3 * blur
	on_it = Image.new('L', (w + 2 * pad, h + 2 * pad), 0)
	on_it.paste(rounded(w, h, r).getchannel('A'), (pad - w + lies, pad))
	on_it = on_it.filter(ImageFilter.GaussianBlur(blur)).crop((pad, pad, pad + w, pad + h)).point(lambda a: round(255 - .35 * a))
	return Image.merge('RGBA', (on_it, on_it, on_it, card.getchannel('A')))


def gradient(w, h, horizontal, stops):
	"""stops: list of (position 0..1, alpha 0..255) on black."""
	img = Image.new('RGBA', (w, h))
	px = img.load()
	n = w if horizontal else h
	for i in range(n):
		t = i / (n - 1)
		for (p0, a0), (p1, a1) in zip(stops, stops[1:]):
			if p0 <= t <= p1:
				f = (t - p0) / (p1 - p0) if p1 > p0 else 0
				f = f * f * (3 - 2 * f)  # smoothstep: no visible banding edge
				a = round(a0 + (a1 - a0) * f)
				break
		for j in range(h if horizontal else w):
			px[(i, j) if horizontal else (j, i)] = (0, 0, 0, a)
	return img


def fade_down(w, h, top, bottom):
	"""White: solid down to top, nothing from bottom down."""
	img = gradient(w, h, False, [(0, 255), (top / h, 255), (bottom / h, 0), (1, 0)])
	white = Image.new('RGBA', (w, h), (255, 255, 255, 0))
	white.putalpha(img.getchannel('A'))
	return white


def ring(w, h, r, width, exact=False):
	"""Focus ring: white outline of the given width, drawn at the very edge of a w x h image. exact: r is already the
	shape's radius (around())."""
	big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
	r = r if exact else corner(r)
	rrect(ImageDraw.Draw(big), (0, 0, w * SS - 1, h * SS - 1), r * SS, outline=(255, 255, 255, 255), width=round(width * SS))
	out = Image.new('RGBA', (w, h), (255, 255, 255, 0))  # white where it is clear too: on a screen that isn't 1080p Kodi mixes that into the line's edge, and black made it dark
	out.putalpha(big.resize((w, h), Image.BOX).getchannel('A'))
	return out


def card_ring(name, w, h, r, width):
	"""A ring round a card."""
	save(ring(w, h, r, width, exact=True), name)


def around(card_r, gap):
	"""The radius of a shape drawn gap px around one of radius card_r (a focus ring round a card, a bar round its
	tabs, a panel round its rows): the inner corner plus the gap, so the two curves run parallel. Square: square."""
	r = corner(card_r)
	return r + gap if r else 0


RUN_LENGTH = .35  # of the way round the button: how long the light on it is (runner())


def runner(w, h, r, width, head):
	"""The light that runs round a ring while something is awaited: ring()'s, but for its light all clear. head: how far round its head is, 0 to 1, clockwise
	from where the top line begins; white there, and a warmer and warmer tail."""
	import numpy as np
	bits, r = [], max(0, r - width / 2)
	x0, y0, x1, y1 = width / 2, width / 2, w - width / 2, h - width / 2
	n = SQUIRCLE if SHAPE == 'soft' else 2
	for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):  # as rrect()'s
		for i in range(25):
			t = math.radians(a0 + 90 * i / 24)
			c, s = math.cos(t), math.sin(t)
			bits.append((cx + r * math.copysign(abs(c) ** (2 / n), c), cy + r * math.copysign(abs(s) ** (2 / n), s)))
	points, at, far = [], [], 0
	for (ax, ay), (bx, by) in zip(bits[-1:] + bits[:-1], bits):
		long = math.hypot(bx - ax, by - ay)
		for i in range(int(long) + 1 if long > .01 else 0):
			f = i / (int(long) + 1)
			points.append((ax + (bx - ax) * f, ay + (by - ay) * f)); at.append(far + long * f)
		far += long
	points, at = np.array(points), np.array(at) / far
	line = np.array(ring(w, h, r + width / 2, width, exact=True))
	ys, xs = np.nonzero(line[..., 3])
	place = np.concatenate([at[np.argmin(np.hypot(xs[i:i + 2000, None] + .5 - points[:, 0], ys[i:i + 2000, None] + .5 - points[:, 1]), axis=1)] for i in range(0, len(xs), 2000)])
	left = 1 - ((head - place) % 1) / RUN_LENGTH  # 1 at its head, 0 where its tail ends
	left = np.clip(left, 0, 1)
	out = np.zeros_like(line)
	white, warm = np.array((255, 255, 255)), np.array((255, 236, 196))
	out[ys, xs, :3] = (warm + (white - warm) * (left ** 2)[:, None]).round()
	out[ys, xs, 3] = (line[ys, xs, 3] * left ** 1.3).round()
	out[..., :3][out[..., 3] == 0] = 255
	return Image.fromarray(out, 'RGBA')


RUN_PILL, RUN_TIME = {}, 30  # shape: the frames of run_pill.gif; Kodi shows one for that many ms, and 50 of them are 1.5 s, once round


def run_pill():
	"""The light that runs round a button (build_button_lights.py runs()): a dim line 5 px outside the pill, and the light on it. Cut in nine (border 41), as buttons are of
	any width: drawn for one of 260 and its middle squeezed, so that the light is as fast there as at the ends."""
	w, h, r, line = 278, 82, around(32, 9), 4
	track = np_alpha(ring(w, h, r, line, exact=True)) * .26
	out = []
	for i in range(50):
		img = runner(w, h, r, line, i / 50)
		img.putalpha(Image.fromarray(np_alpha(img).clip(track, None).round().astype('uint8')))
		small = Image.new('RGBA', (142, h))
		small.paste(img.crop((0, 0, 41, h)), (0, 0))
		small.paste(img.crop((41, 0, w - 41, h)).resize((60, h), Image.BOX), (41, 0))
		small.paste(img.crop((w - 41, 0, w, h)), (101, 0))
		out.append(small)
	RUN_PILL[SHAPE] = out


PLAYS_FRAMES, PLAYS_TIME, PLAYS_BARS = 48, 60, ((12, 4), (22, 3), (16, 2))  # plays.gif: each bar's height, and how often it rises in one round (2.9 s)


def plays():
	"""The three bars that move while music plays, for the pill in Home's top bar (build_music.py pill()): pictures of 32 x 32, twice as large for 4K. Drawn beforehand
	and not moved by the skin: Kodi would draw all of Home for every picture on the screen, now some three times for each of these, about a third of the work in a test Kodi."""
	out, side = [], 64
	for i in range(PLAYS_FRAMES):
		big = Image.new('L', (side, side * SS), 0)
		d = ImageDraw.Draw(big)
		for k, (tall, times) in enumerate(PLAYS_BARS):
			now = tall * (.35 + .65 * (.5 - .5 * math.cos(2 * math.pi * (times * i / PLAYS_FRAMES + (.3, .5, .85)[k]))))
			d.rectangle((k * 18, round((side - 2 * now) * SS), k * 18 + 9, side * SS), fill=255)
		img = Image.new('RGBA', (side, side), (255, 255, 255, 255))
		img.putalpha(big.resize((side, side), Image.BOX))
		out.append(img)
	return out


def np_alpha(img):
	import numpy as np
	return np.array(img.getchannel('A')).astype(float)


def ring34():
	"""The subtitles panel's outlined pill (border="17"): a 2 px outline."""
	S8, N = 8, 34
	big = Image.new('L', (N * S8, N * S8), 0)
	d = ImageDraw.Draw(big)
	if SHAPE == 'round':
		d.ellipse((0, 0, N * S8 - 1, N * S8 - 1), fill=255)
		d.ellipse((2 * S8, 2 * S8, (N - 2) * S8 - 1, (N - 2) * S8 - 1), fill=0)
	else:
		r = corner(17)
		rrect(d, (0, 0, N * S8 - 1, N * S8 - 1), r * S8, fill=255)
		rrect(d, (2 * S8, 2 * S8, (N - 2) * S8 - 1, (N - 2) * S8 - 1), max(r - 2, 0) * S8, fill=0)
	im = Image.new('RGBA', (N, N), (255, 255, 255, 0))
	im.putalpha(big.reduce(S8))
	return im


def src_lane(kind, n, wide, states):
	"""A lane of a source list row's pills (build_srcpills.py) as one picture: the icon, then a pill per language: y solid, n an
	outline struck through, c an outline. White, the outlines and the icon as see-through as they were over the row; the skin
	tints it."""
	import build_srcpills as m
	out = Image.new('RGBA', (m.ICON + m.ICON_GAP + m.lane(n, wide), m.H), (255, 255, 255, 0))
	out.alpha_composite(icon({'s': 'subs', 'a': 'speaker'}[kind], m.ICON, (255, 255, 255, m.DIM)), (0, (m.H - m.ICON) // 2))
	faint = lambda im: im.putalpha(im.getchannel('A').point(lambda a: round(a * m.RING / 255))) or im
	for x, w, state in zip(m.lefts(n, wide), m.widths(n, wide), states):
		x += m.ICON + m.ICON_GAP
		half = m.H // 2
		end = rounded(m.H, m.H, half) if state == 'y' else faint(ring34())
		pill = Image.new('RGBA', (w, m.H), (255, 255, 255, 0))  # the two ends and what is between them, as Kodi draws border="17"
		pill.paste(end.crop((half, 0, half + 1, m.H)).resize((w - 2 * half, m.H)), (half, 0))
		pill.paste(end.crop((0, 0, half, m.H)), (0, 0))
		pill.paste(end.crop((half, 0, m.H, m.H)), (w - half, 0))
		if state == 'n':
			at, across = m.STRIKE[w]
			pill.paste((255, 255, 255, m.RING), (at, m.STRIKE_TOP, at + across, m.STRIKE_TOP + m.STRIKE_H))
		out.paste(pill, (x, 0))
	return out


def src_card():
	"""A source list row's card (22 px corners) with the tile of its quality on it: one picture, border="128,0,22,0", the tile lighter
	to the top left."""
	import numpy as np
	out = rounded(158, 100, 22, (0x1B, 0x1E, 0x25, 0xD9))
	across, down = np.meshgrid(np.arange(112) / 111, np.arange(72) / 71)
	light = Image.fromarray(np.round(0x38 + (0x12 - 0x38) * (across + down) / 2).astype(np.uint8), 'L')  # lighter to the top left
	tile, mask = Image.new('RGBA', out.size, (255, 255, 255, 0)), Image.new('L', out.size, 0)
	mask.paste(ImageChops.multiply(rounded(112, 72, 14).getchannel('A'), light), (14, 14))
	tile.putalpha(mask)
	return Image.alpha_composite(out, tile)


def src_marks(marks):
	"""The two icons of a source in the narrow list of One at a time: whether the file has subtitles and audio in the first language. y: it has; n: it hasn't: dim, struck through;
	-: not looked for."""
	size, gap, k = 30, 14, 4
	have = [(name, mark) for name, mark in zip(('subs', 'speaker'), marks) if mark != '-']
	out = Image.new('RGBA', (len(have) * (size + gap) - gap, 34), (255, 255, 255, 0))
	for i, (name, mark) in enumerate(have):
		alpha = icon(name, size * k).getchannel('A')
		if mark == 'n':
			line = lambda width, value: ImageDraw.Draw(alpha).line((3.5 * k, size * k - 3.5 * k, size * k - 3.5 * k, 3.5 * k), fill=value, width=round(width * k))
			line(8, 0)  # clear on both sides of the stroke
			line(2.6, 255)
		alpha = alpha.resize((size, size), Image.LANCZOS)
		out.paste(Image.merge('RGBA', [Image.new('L', (size, size), 255)] * 3 + [alpha.point(lambda a: round(a * .42)) if mark == 'n' else alpha]), (i * (size + gap), 2))
	return out


def src_backdrop(look):
	"""The mask of the picture behind One at a time (darker at both sides, for its texts) and behind the picks (darker below)."""
	import numpy as np
	n, m = (480, 8) if look == 'one' else (16, 270)
	at = (np.arange(n if look == 'one' else m) + .5) / (n if look == 'one' else m)
	left = np.interp(at, (0, .4, .55, .7), (.09, .34, .53, .09)) if look == 'one' else np.interp(at, (0, .2, .38, .74), (.37, .87, .87, .2))
	alpha = np.round(255 * (left[None, :].repeat(m, 0) if look == 'one' else left[:, None].repeat(n, 1))).astype(np.uint8)
	return Image.merge('RGBA', [Image.new('L', (n, m), 255)] * 3 + [Image.fromarray(alpha, 'L')])


def mask_still():
	"""The picture at the top of the source list's panel: the panel's corners, and it fades into it below."""
	import numpy as np
	alpha = rounded(640, 400, 30).getchannel('A').crop((0, 0, 640, 344))
	fade_ = np.round(255 * (1 - np.interp(np.arange(344) / 343, (.2, 1), (0, 1)))).astype(np.uint8)[:, None].repeat(640, 1)
	return Image.merge('RGBA', [Image.new('L', (640, 344), 255)] * 3 + [ImageChops.multiply(alpha, Image.fromarray(fade_, 'L'))])


def src_cached():
	"""The mark of a source that is cached on the debrid service: a faint disc (0x14 of 255) and a check."""
	from PIL import ImageFont
	font = ImageFont.truetype(os.path.join(OUT, '..', '..', 'fonts', 'Inter-Bold.ttf'), 18)
	out = rounded(34, 34, 17, (255, 255, 255, 0x14))
	ImageDraw.Draw(check := Image.new('RGBA', (34, 34), (255, 255, 255, 0))).text((17, 17), '✓', font=font, fill=(255, 255, 255, 255), anchor='mm')
	return Image.alpha_composite(out, check)


MARK, CHIP, SHADE = 52, 44, 8  # on screen: a card's marks are discs of MARK, the subtitles chip is CHIP high, both with SHADE of shadow around


def shaded(w, h, r, fill, ring=None):
	"""What a card's marks are drawn on, twice its size on screen: a w x h shape (r: its corners in Round) with a soft shadow around, so that it
	stands out from any picture; ring: (colour, width) of a line along its edge."""
	k, whole = 2 * SS, ((w + 2 * SHADE) * 2, (h + 2 * SHADE) * 2)
	shape = lambda dy=0: (SHADE * k, (SHADE + dy) * k, (SHADE + w) * k - 1, (SHADE + h + dy) * k - 1)
	dark, big = Image.new('L', (whole[0] * SS, whole[1] * SS), 0), Image.new('RGBA', (whole[0] * SS, whole[1] * SS), fill[:3] + (0,))
	rrect(ImageDraw.Draw(dark), shape(1), corner(r) * k, fill=150)
	rrect(ImageDraw.Draw(big), shape(), corner(r) * k, fill=fill)
	if ring:
		rrect(ImageDraw.Draw(big), shape(), corner(r) * k, outline=ring[0], width=ring[1] * k)
	out = Image.new('RGBA', whole, (0, 0, 0, 0))
	out.putalpha(dark.reduce(SS).filter(ImageFilter.GaussianBlur(6)))
	out.alpha_composite(big.reduce(SS))
	return out


def mark(glyph, fill, colour=(255, 255, 255, 255), box=36, stroke=2.4, ring=None):
	"""A mark in the corner of a card: a disc with one of Lumen's icons, box px on screen."""
	out = shaded(MARK, MARK, MARK / 2, fill, ring)
	out.alpha_composite(icon(glyph, out.width, colour, stroke, box * 2))
	return out


def marks():
	"""The marks in the corners of the cards. Downloads: done, green, an arrow into a tray; downloading, blue, an arrow (it pulses in the skin); queued,
	dark with a white ring, a clock; failed, red, "!". local, a title you have in Kodi's library: dark with a thin ring, a drive, quieter than a
	download's, as a library's owner sees it on many cards. Watched: white, a tick. And the chip with the language of the subtitles, on which the
	skin writes."""
	white, dark = (245, 245, 247, 255), (18, 18, 22, 255)
	save(mark('download', (34, 197, 94, 255)), 'dl_done.png')
	save(mark('arrow_down', (59, 130, 246, 255)), 'dl_active.png')
	save(mark('clock', dark, ring=((255, 255, 255, 255), 3)), 'dl_queued.png')
	save(mark('alert', (239, 68, 68, 255), box=38, stroke=2.8), 'dl_failed.png')
	save(mark('drive', dark, box=39, stroke=2.2, ring=((255, 255, 255, 120), 2)), 'dl_local.png')
	save(mark('check', white, dark, stroke=3), 'badge_check.png')
	for w, name in ((76, 'subs_chip.png'), (112, 'subs_chip_wide.png')):  # wide: LATAM
		save(shaded(w, CHIP, CHIP / 2, white), name)


def season_pill(name):
	"""The season row's pills with a check disc (128 x 64, border="32,0,64,0"), made from the Round original: its
	colours and its check mark, on the shape's pill and disc."""
	src = Image.open(os.path.join(OUT, name)).convert('RGBA')
	bg, disc_col = src.getpixel((40, 32)), src.getpixel((85, 22))
	out = rounded(128, 64, 32, bg)
	inner = 25 if SHAPE == 'round' else min(corner(25), max(SOFT - 2, 0))
	mask = Image.new('L', (128, 64), 0)
	big = Image.new('L', (50 * SS, 50 * SS), 0)
	rrect(ImageDraw.Draw(big), (0, 0, 50 * SS - 1, 50 * SS - 1), inner * SS, fill=255)
	mask.paste(big.resize((50, 50), Image.BOX), (71, 7))
	out = Image.composite(Image.new('RGBA', (128, 64), disc_col), out, mask)
	cx, cy = 95.5, 31.5  # the check mark: the original's pixels well inside its disc
	px, sp = out.load(), src.load()
	for y in range(64):
		for x in range(64, 128):
			if (x - cx) ** 2 + (y - cy) ** 2 <= 21 ** 2:
				px[x, y] = sp[x, y]
	return out


def switch(on, w=144, h=80, scale=2.0, border=3, inset=12, fill_alpha=110, part=None):
	"""Settings switch (Includes_LumenCore.xml: L_SettingToggle), drawn at twice its 72 x 40 on screen and tinted in the
	skin (white; dark on a focused row). The knob is the same solid shape in both states, so it looks the same size in
	both: a light shape on dark looks bigger than the same dark shape on light, so the knob never swaps for a hole. Off:
	an outline track, the knob on the left. On: the track filled half see-through, the knob on the right. The knob's
	corner and the track's run parallel (Soft): the knob's a small corner of its own, the track's that plus the gap.
	part: 'track', 'fill' or 'knob' alone, for a switch that turns (L_SwitchMoves); one over the other they are these pictures."""
	big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	k = h - 2 * inset  # knob size
	if SHAPE == 'round':
		track_r, knob_r = h / 2, k / 2
	elif SHAPE == 'soft':
		knob_r = 5 * scale
		track_r = knob_r + inset
	else:
		track_r = knob_r = 0
	track = (0, 0, w * SS - 1, h * SS - 1)
	if part == 'fill':  # ends under the outline, or it would show at that one's soft edge
		i = SS
		rrect(d, (i, i, track[2] - i, track[3] - i), max(0, track_r * SS - i), fill=(255, 255, 255, fill_alpha))
	elif on and not part:
		rrect(d, track, track_r * SS, fill=(255, 255, 255, fill_alpha))
	if part in (None, 'track'):
		rrect(d, track, track_r * SS, outline=(255, 255, 255, 255), width=border * SS)
	if part in ('fill', 'track'):
		return big.resize((w, h), Image.BOX)
	x = (w - inset - k if on else inset) * SS
	rrect(d, (x, inset * SS, x + k * SS - 1, (inset + k) * SS - 1), knob_r * SS, fill=(255, 255, 255, 255))
	out = big.resize((w, h), Image.BOX)
	return out.crop((inset, inset, inset + k, inset + k)) if part == 'knob' else out


PAGE = (11, 11, 15)  # lumen_page
BASE = (960, 540)  # shade_base: a quarter of the screen's pixels (dithered)


def base_grid():
	"""Where on the screen (1920x1080) the pixels of a BASE picture have their centres: x and y."""
	import numpy as np
	return tuple((np.arange(n, dtype=np.float64) + 0.5) * full / n - 0.5 for n, full in zip(BASE, (1920, 1080)))


def dithered(picture):
	"""A full-screen gradient (numpy array, shades as fractions) in 8 bits. One this shallow (some 10 to 24 shades from side to side)
	shows as bands when each pixel takes the nearest shade. Here an 8x8 pattern says which ones go up and which down, so that any
	spot has the right shade on average. Kodi stretches the picture to twice its size: each pixel is a square of four there, as
	the shades in between are rounded back. That is closer to the gradient, and less grainy, than random noise in a picture of the
	screen's full size (which these were), for a quarter of the memory; and a pattern packs well, so they can be in the bundle: as
	PNG files Kodi took 9 ms for each here, some 170 on a slow box, every time a page came up that didn't have it."""
	import numpy as np
	pattern = np.array([[0]])
	while len(pattern) < 8:
		pattern = np.block([[4 * pattern, 4 * pattern + 2], [4 * pattern + 3, 4 * pattern + 1]])
	h, w = picture.shape[:2]
	up = np.tile((pattern + 0.5) / 64, (h // 8 + 1, w // 8 + 1))[:h, :w, None]  # the same on R, G and B
	return Image.fromarray(np.clip(np.floor(picture + up + 1e-9), 0, 255).astype(np.uint8), 'RGB')


def smooth(t):
	return t * t * (3 - 2 * t)  # smoothstep: no visible banding edge


def fade(t, stops):
	"""gradient()'s alpha (0..1) at t (numpy array): stops of (position 0..1, alpha 0..255), 0 outside them."""
	import numpy as np
	out = np.zeros_like(t)
	for (p0, a0), (p1, a1) in zip(stops, stops[1:]):
		on = (t >= p0) & (t <= p1)
		out[on] = (a0 + (a1 - a0) * smooth((t[on] - p0) / (p1 - p0))) / 255
	return out


def shade(x, y):
	"""How much of the light Home's and the info pages' three fades leave, at screen positions x and y (numpy arrays): they
	darken to the left (the title and the plot), the bottom (the rows) and the top (the top bar). They used to be three
	pictures drawn over the page, most of a screen each; now the page (shade_base) and the backdrops' masks (backdrop_mask)
	have them in."""
	left = fade(x / 1399, [(0, 235), (0.45, 170), (1, 0)])
	bottom = fade((y - 380) / 699, [(0, 0), (0.55, 200), (1, 250)])
	top = fade(y / 259, [(0, 170), (1, 0)])
	return ((1 - bottom) * (1 - top))[:, None] * (1 - left)[None, :]


def shade_base():
	"""The bottom layer of Home and Lumen's show, list, film, episode and person pages: lumen_page under the three fades
	(shade), a near-black that goes down to black in about 11 shades."""
	import numpy as np
	keep = shade(*base_grid())
	return dithered(np.stack([v * keep for v in PAGE], -1))


def wall():
	"""Over a genre's covers (build_records.py wall()): the page, which lets less of them be seen towards the left and the bottom."""
	import numpy as np
	x, y = base_grid()
	keep = shade(x, y)
	seen = .72 * smooth(np.clip((x - 820) / 620, 0, 1))[None, :] * (1 - smooth(np.clip((y - 170) / 400, 0, 1)))[:, None]
	rgb = np.stack([v * keep for v in PAGE], -1)
	return Image.fromarray(np.dstack([rgb, 255 * (1 - seen)]).round().astype(np.uint8), 'RGBA')


WARM = (0xEA, 0xDB, 0xC0)  # the light in Lumen's mark


def glow_page():
	"""The page of the settings, the library and the TV: black, with Lumen's light on its right side, behind the drawing."""
	import numpy as np
	x, y = base_grid()
	away = np.sqrt(((x[None, :] - 1505) / 900) ** 2 + ((y[:, None] - 300) / 620) ** 2)
	light = .10 * np.clip(1 - away, 0, 1) * smooth(np.clip((x - 806) / 346, 0, 1))[None, :]
	return dithered(np.stack([v * light for v in WARM], -1))


def glow_light(w=640, h=560):
	"""The settings' own light, for a picture of some twice its size: it moves to the lit part of each section's drawing (build_pages.py
	light()). On black, as the page is, and black at its edges."""
	import numpy as np
	x, y = ((np.arange(n) + .5) / n * 2 - 1 for n in (w, h))
	light = .135 * smooth(np.clip(1 - np.sqrt(x[None, :] ** 2 + y[:, None] ** 2), 0, 1)) ** .9
	return dithered(np.stack([v * light for v in WARM], -1))


def glow_face(w=896, h=704):
	"""The light behind a face, for a picture of twice its size, on black as the page is: blended over it, its colours would come out in
	bands."""
	import numpy as np
	x, y = ((np.arange(n) + .5) / n * 2 - 1 for n in (w, h))
	away = np.sqrt(x[None, :] ** 2 + y[:, None] ** 2)
	light = np.interp(away, (0, .48, 1), (.20, .07, 0))
	return dithered(np.stack([v * light for v in WARM], -1))


def face_r(size):
	return {'round': size / 2, 'soft': round(size * .34), 'square': 0}[SHAPE]


WIDE = 16  # a picture Kodi stretches across has a width that is a multiple of this. Kodi widens the others to one, and fills
# the new columns of every row with the last pixel of the first row (21.3, CTexture::ClampToEdge): stretched, a gradient that
# begins see-through is lost in its last part


def backdrop_mask(box, alpha=None, step=(4, 4), flip=False):
	"""The mask (diffuse texture) of a backdrop drawn at box (x, y, w, h on the screen): its color is what the three fades
	leave of the picture there (shade), its alpha (alpha(across, down): numpy arrays, picture pixels) where the picture
	fades into the page. So one draw does what the picture, its edges and the fades took eight for. A mask pixel stands for
	step of the screen's (across, down): both are smooth, and Kodi stretches it. flip: for a flipy texture (Kodi flips its
	mask with it)."""
	import numpy as np
	x, y, w, h = box
	n, m = math.ceil(w / step[0] / WIDE) * WIDE, math.ceil(h / step[1])
	across, down = (np.arange(n) + 0.5) * w / n - 0.5, (np.arange(m) + 0.5) * h / m - 0.5
	rgb = np.round(255 * shade(x + across, y + down)).astype(np.uint8)
	a = np.round(255 * alpha(across, down)).astype(np.uint8) if alpha else np.full((m, n), 255, np.uint8)
	img = Image.fromarray(np.dstack([rgb, rgb, rgb, a]), 'RGBA')
	return img.transpose(Image.FLIP_TOP_BOTTOM) if flip else img


def dim_backdrop(over=(10, 10, 12), share=0xB8 / 255):
	"""The source list's and the source search's background (Includes_Lumen.xml L_DimBackdrop): the fanart under a near-black
	(over) that covers share of it, darker still to the left. As two draws instead of four: the page as it looks without a
	picture, and the picture's mask. Both change across only, so they are 8 px high and Kodi stretches them."""
	import numpy as np
	w = 960
	across = (np.arange(w) + 0.5) * 1920 / w - 0.5
	keep = 1 - fade(across / 1399, [(0, 235), (0.45, 170), (1, 0)])
	page = [v * (1 - share) + o * share for v, o in zip(PAGE, over)]
	row = np.stack([np.round(v * keep) for v in page], -1).astype(np.uint8)
	base = Image.fromarray(np.tile(row[None], (8, 1, 1)), 'RGB')
	a = round(255 * (1 - over[0] * share / page[0]))  # what is left of the page under the picture is over's part
	rgb = np.round(255 * keep * (1 - share) * 255 / a).astype(np.uint8)
	mask = np.dstack([np.tile(rgb, (8, 1))] * 3 + [np.full((8, w), a, np.uint8)])
	return base, Image.fromarray(mask, 'RGBA')


def large_edges(across, down):
	"""Backdrop size Large (1440 x 810 in the top right corner): its left 420 px and its bottom 300 fade into the page."""
	left = fade(across / 419, [(0, 255), (1, 0)])
	bottom = fade((down - 510) / 299, [(0, 0), (1, 255)])
	return (1 - bottom)[:, None] * (1 - left)[None, :]


def circled_arrow(d, cx, cy, s):
	"""The circled arrow of 'See all', 72 across at s = SS."""
	r, ink = 36 * s, dict(fill=(255, 255, 255, 255), width=4 * s)
	d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, 255), width=4 * s)
	d.line((cx - 16 * s, cy, cx + 14 * s, cy), **ink)
	d.line((cx + 2 * s, cy - 14 * s, cx + 16 * s, cy), **ink)
	d.line((cx + 2 * s, cy + 14 * s, cx + 16 * s, cy), **ink)


def more_card(w, h):
	"""'See all' poster: dark card, circled arrow, label. Drawn by the plugin as a normal poster."""
	from PIL import ImageFont
	font = ImageFont.truetype(os.path.join(OUT, '..', '..', 'fonts', 'Inter-SemiBold.ttf'), 26)
	img = Image.new('RGBA', (w, h), (0x2B, 0x2B, 0x32, 255))
	big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
	circled_arrow(ImageDraw.Draw(big), w // 2 * SS, (h // 2 - 22) * SS, SS)
	img.alpha_composite(big.resize((w, h), Image.BOX))
	d = ImageDraw.Draw(img)
	d.text((w // 2, h // 2 + 52), 'See all', font=font, fill=(255, 255, 255, 230), anchor='mm')
	return img


def more_arrow(side):
	"""That arrow by itself, for 'See all' cards of other shapes, whose words are the skin's: 80 across in them, and larger on a billboard (build_row_styles.py see_all())."""
	big = Image.new('RGBA', (side * SS, side * SS), (0, 0, 0, 0))
	circled_arrow(ImageDraw.Draw(big), side // 2 * SS, side // 2 * SS, SS * side // 80)
	return big.resize((side, side), Image.BOX)


def progress_steps(w, h, folder):
	"""Live progress bar for the Downloads tab: one image per 2 % (p0.png .. p100.png); the skin picks the file
	by a Home property, since Kodi's progress control can't read a window property as a number."""
	for pct in range(0, 101, 2):
		big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
		d = ImageDraw.Draw(big)
		r = h * SS // 2 if SHAPE == 'round' else corner(h / 2) * SS
		rrect(d, (0, 0, w * SS - 1, h * SS - 1), r, fill=(255, 255, 255, 64))
		fill = round(w * SS * pct / 100.0)
		if fill >= h * SS:
			rrect(d, (0, 0, fill - 1, h * SS - 1), r, fill=(59, 130, 246, 255))
		save(big.resize((w, h), Image.BOX), '%s/p%d.png' % (folder, pct))


def watched_bars(w, h, bar):
	"""How far a card was watched, as Kodi draws the progress bar of one w wide (bar.png with border="4", white over 35 % white), a picture for each
	per cent: prog/w188_37.png. For the cards that a page draws of the other one's as it opens (build_info_moves.py progress()): there the skin only has
	it as a window's property, which a progress bar can't read."""
	def drawn(wide):  # what Kodi makes of bar.png: its corners as they are, the rest stretched between them
		out = Image.new('RGBA', (wide, h))
		for x0, x1, to, size in ((0, 4, 0, 4), (4, 36, 4, wide - 8), (36, 40, wide - 4, 4)):
			for y0, y1, top, high in ((0, 4, 0, 4), (4, 36, 4, h - 8), (36, 40, h - 4, 4)):
				if size > 0 and high > 0:
					out.paste(bar.crop((x0, y0, x1, y1)).resize((size, high), Image.BILINEAR), (to, top))
		return out
	track = drawn(w)
	track.putalpha(track.getchannel('A').point(lambda a: round(a * 0x59 / 255)))
	for pct in range(1, 101):
		img = Image.new('RGBA', (w, h), (255, 255, 255, 0))
		img.paste(track)
		img.alpha_composite(drawn(max(8, round(w * pct / 100))))
		save(img, 'prog/w%d_%d.png' % (w, pct))


# Lumen's loading sign: its mark, the light circling behind the poster. LIGHT_SIZE px, of which the mark itself takes 100 / 140; the rest is
# room for its glow. Kodi can move a picture but not cut the gap round the poster out of it, so the whole round is drawn, in frames.
# Kodi shows one for at least LIGHT_TIME and changes only as it draws: two pictures of 60 a second, 2.4 s a round
LIGHT_SIZE, LIGHT_FRAMES, LIGHT_TIME = 224, 72, 30


def backlight():
	"""The frames of backlight.gif: on a grid of 100 a poster of 46 x 68, and a disc whose centre goes round 17 from the middle, faster on one side."""
	import numpy as np
	n = LIGHT_SIZE * 4
	y, x = (np.mgrid[0:n, 0:n] + .5) * 140 / n - 20
	shrink = lambda a: a.reshape(LIGHT_SIZE, 4, LIGHT_SIZE, 4).mean((1, 3))

	def poster(w, h, r):
		qx, qy = abs(x - 50) - w / 2 + r, abs(y - 50) - h / 2 + r
		return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) <= r
	card, beside, out = shrink(poster(46, 68, 7) * 1.0), ~poster(57, 79, 12), []
	for i in range(LIGHT_FRAMES):
		turn = 2 * math.pi * i / LIGHT_FRAMES
		a = turn - math.radians(26) * math.cos(turn)
		far = np.hypot(x - 50 - 17 * math.sin(a), y - 50 + 17 * math.cos(a))
		light = shrink(np.where(far <= 37, 1, .35 * np.clip((1 - far / 53) / .42, 0, 1)) * beside)
		colour = np.array((234, 219, 192)) + (np.array((120, 120, 132)) - np.array((234, 219, 192))) * card[..., None]
		out.append(Image.fromarray(np.dstack([colour, (light + card) * 255]).round().astype('uint8'), 'RGBA'))
	return out


def beam_light(w, h, thick, strength=255):
	"""Light that fades to both ends, and from the middle up and down (thick: as high as h) or with a plain edge."""
	img = Image.new('RGBA', (w, h), (255, 243, 220, 0))
	for x in range(w):
		along = 1 - abs((x + .5) / w * 2 - 1)
		for y in range(h):
			off = abs(y + .5 - h / 2)
			if thick == h:
				a = max(0, 1 - math.hypot((x + .5) / w * 2 - 1, off * 2 / h)) ** 1.5
			else:
				a = along * min(1, max(0, thick / 2 - off + .5))
			img.putpixel((x, y), (255, 243, 220, round(strength * a)))
	return img


# Icons: tools/icons/<name>.svg, line drawings on a 24 unit grid (stroke 1.75, round ends), white; the skin tints them.
# Kodi draws only bitmaps, so each one is rendered here at twice the size the skin shows it (exact at 4K, halved at 1080p).
ICONS = os.path.join(os.path.dirname(__file__), 'icons')


@functools.lru_cache(maxsize=None)  # some are drawn at one size for several files, and each takes ImageMagick a moment
def rendered(svg):
	import setting_art
	with setting_art.one():
		png = subprocess.run(['magick', '-background', 'none', 'svg:-', 'png:-'], input=svg.encode(), capture_output=True, check=True).stdout
	return Image.open(io.BytesIO(png)).convert('RGBA')


def icon(name, size, color=(255, 255, 255, 255), stroke=None, box=None):
	"""tools/icons/<name>.svg as a size x size image (box: the drawing's size inside it, centred; default: all of it),
	in color. stroke: another line width, in grid units. Soft and Square: its outline with their bends and ends (line_icons.py)."""
	px = box or size
	if SHAPE == 'round':
		svg = open(os.path.join(ICONS, name + '.svg')).read()
		if stroke:
			svg = svg.replace('stroke-width="1.75"', 'stroke-width="%s"' % stroke, 1)
		art = rendered(svg.replace('<svg ', '<svg width="%d" height="%d" ' % (px, px), 1))
		if art.size != (px, px):
			raise ValueError('%s.svg rendered at %s, not %d px' % (name, art.size, px))
		cover = art.getchannel('A')
	else:
		import line_icons
		cover = line_icons.alpha(name, SHAPE, px, stroke)
	out = Image.new('RGBA', (size, size), color[:3] + (0,))
	alpha = cover.point(lambda a: a * color[3] // 255)
	tinted = Image.new('RGBA', (px, px), color[:3] + (255,))
	tinted.putalpha(alpha)
	out.alpha_composite(tinted, ((size - px) // 2, (size - px) // 2))
	return out


def on_disc(name, size, disc, glyph, box, stroke=None):
	"""A glyph on a disc (round; a rounded square in Soft and Square): the Home gear when focused."""
	s = size * SS
	big = Image.new('RGBA', (s, s), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	if SHAPE == 'round':
		d.ellipse((0, 0, s - 1, s - 1), fill=disc)
	else:
		rrect(d, (0, 0, s - 1, s - 1), corner(size / 2) * SS, fill=disc)
	out = big.resize((size, size), Image.BOX)
	out.alpha_composite(icon(name, size, glyph, stroke, box))
	return out


def sym_key(kind, size=96):
	"""DialogKeyboard's symbols key: '#+=' (or 'abc' to go back), twice as wide as the other keys' icons."""
	from PIL import ImageFont
	s = size * SS
	big = Image.new('RGBA', (2 * s, s), (0, 0, 0, 0))
	font = ImageFont.truetype(os.path.join(OUT, '..', '..', 'fonts', 'Inter-SemiBold.ttf'), round(s * 0.5))
	ImageDraw.Draw(big).text((s, s / 2), '#+=' if kind == 'sym_off' else 'abc', font=font, fill=(255, 255, 255, 255), anchor='mm')
	return big.resize((2 * size, size), Image.BOX)


# Lumen's icon textures: file -> (drawing, size[, box]). size: twice the largest the skin shows it at; box: the drawing's
# size inside it, when the skin wants a margin around it (the player's buttons: the icon sits inside a disc).
ICON_FILES = {
	# Home's top bar (36) and the gear menu's round buttons (44) and gear (52); menu_reload also marks calibration (64), menu_plus a new profile
	'icon_down.png': ('chevron_down', 64, 60), 'icon_heart.png': ('heart', 72, 64), 'icon_heart_on.png': ('heart_fill', 72, 64),  # the list picker
	'icon_search.png': ('search', 72, 64), 'icon_drive.png': ('drive', 72, 64), 'icon_dice.png': ('dice', 72, 64),
	**{'menu_%s.png' % k: (k, 128, 112) for k in ('gear', 'reload', 'exit', 'restart_kodi', 'restart', 'moon', 'power', 'plus')},
	# the overview's tiles without a poster (Home's Library tab)
	**{'lib_%s.png' % k: (k, 64, 60) for k in ('tv', 'arrow_down', 'download', 'folder')},
	# the player's buttons (62)
	**{'osd_%s.png' % k: (k, 128, 64) for k in ('play', 'pause', 'stop', 'prev', 'next', 'back10', 'fwd10', 'record', 'subs',
	                                        'subsdl', 'audio', 'info', 'shuffle', 'repeat', 'repeat1', 'lock', 'lyrics', 'layout', 'queue', 'list_add', 'heart')},
	'osd_heart_on.png': ('heart_fill', 128, 64),
	'osd_settings.png': ('gear', 128, 64), 'osd_skip.png': ('skip', 128, 80),
	# the volume bar (36), the keyboard's keys (48), spin arrows (40), ticks (40)
	'vol_0.png': ('vol0', 72, 62), 'vol_1.png': ('vol1', 72, 62), 'vol_2.png': ('vol2', 72, 62),
	'vol_mute.png': ('mute', 72, 62),
	'kb_shift_off.png': ('shift', 96), 'kb_shift_on.png': ('shift_fill', 96), 'kb_caps_off.png': ('caps', 96),
	'kb_caps_on.png': ('caps_fill', 96), 'kb_back.png': ('backspace', 96), 'kb_left.png': ('left', 96),
	'kb_right.png': ('right', 96),
	'spin_left.png': ('left', 80, 70), 'spin_right.png': ('right', 80, 70), 'tick.png': ('check', 80, 70),
	# the source list: a row's pill lanes (26) and the panel's section titles (24)
	'src_subs.png': ('subs', 56), 'src_audio.png': ('speaker', 56), 'src_file.png': ('file', 56),
}


def icons():
	for path, (name, size, *box) in ICON_FILES.items():
		save(icon(name, size, box=box[0] if box else None), path)
	for kind in ('sym_off', 'sym_on'):
		save(sym_key(kind), 'kb_%s.png' % kind)
	# the Home gear (64): white, a little dim; focused, dark on the focus colour (lumen_focus)
	save(icon('gear', 128, (255, 255, 255, 170), box=90), 'gear_nf.png')
	save(icon('gear', 128, (20, 20, 24, 255), box=90), 'gear_ink.png')  # on the tabs' light, as that arrives
	save(on_disc('gear', 128, (221, 221, 226, 255), (20, 20, 24, 255), 90), 'gear_fo.png')

# Kodi's Default*.png: the icon Kodi gives an item without art (the names are Kodi's: xbmc/ in its source, and its
# library nodes in system/library). Lumen has a drawing of its own for each kind: drawing (lumen_icons.py) -> names.
DEFAULT_ICONS = {
	'film': 'Movies MovieTitle RecentlyAddedMovies',
	'video': 'Video VideoCover VideoExtras MusicVideos MusicVideoTitle RecentlyAddedMusicVideos AddonVideo',
	'tv': 'TVShows TVShowTitle InProgressShows PVRChannels PVRProvider PVRProviders AddonPVRClient',
	'episode_new': 'RecentlyAddedEpisodes',
	'note': 'Audio MusicSongs MusicTop100Songs MusicRecentlyAdded MusicRecentlyPlayed PartyMode AddonMusic AddonLyrics',
	'disc': 'AlbumCover MusicAlbums MusicTop100Albums MusicCompilations DVDEmpty DVDFull DVDRom Bluray CDDA VCD',
	'mic': 'Artist MusicArtists',
	'person': 'Actor Director User MusicRoles',
	'tag': 'Genre MusicGenres Tags',
	'calendar': 'Year MusicYears',
	'studio': 'Studios',
	'globe': 'Country AddonLanguage',
	'collection': 'Sets VideoVersions',
	'playlist': 'Playlist MusicPlaylists VideoPlaylists',
	'chart': 'MusicTop100',
	'folder': 'Folder MusicSources',
	'folder_up': 'FolderBack',
	'file': 'File MimetypeInfo',
	'picture': 'Picture AddonPicture AddonImages AddonImageDecoder',
	'apps': 'Program AddonProgram',
	'code': 'Script AddonHelper AddonService AddonContextItem AddonLibrary AddonInfoLibrary AddonVfs AddonInputstream',
	'info': 'IconInfo ExtensionInfo AddonInfoProvider AddonMovieInfo AddonTvInfo AddonMusicVideoInfo AddonAlbumInfo '
	        'AddonArtistInfo',
	'warning': 'IconWarning',
	'error': 'IconError',
	'addon': 'Addon AddonNone AddonsInstalled',
	'gamepad': 'AddonGame AddonPeripheral',
	'repo': 'AddonRepository AddonsRepo',
	'search': 'AddonsSearch PVRSearch',
	'refresh': 'AddonsUpdates AddonsRecentlyUpdated',
	'zip': 'AddonsZip',
	'font': 'AddonFont',
	'look': 'AddonSkin AddonLookAndFeel AddonWebSkin',
	'moon': 'AddonScreensaver',
	'wave': 'AddonVisualization',
	'speaker': 'AddonUISounds AddonAudioDecoder AddonAudioEncoder',
	'subtitles': 'AddonSubtitles',
	'weather': 'AddonWeather',
	'add': 'AddSource',
	'star': 'Favourites',
	'drive': 'HardDisk',
	'usb': 'RemovableDisk',
	'network': 'Network',
	'guide': 'PVRGuide',
	'record': 'PVRRecordings',
	'clock': 'PVRTimers PVRTimerRules',
	'trash': 'VideoDeleted',
}


# Lumen's own icons (lumen_icons.py) that its rows name: in rows of one line, whose light ends in a half-circle, on a circle (lumen/circle/, seen at 48);
# in rows of two lines on a rounded square (lumen/tile/, seen at 72). That is Round; Soft and Square have one tile for both
CIRCLES = ('play restart info tv episodes list_add list_in auto collection watched download stop sources subs_get trash similar pencil unwatch '  # a card's menu
           'settings refresh upload gauge '  # the gear menu
           'drive film clock downloading folder '  # the Library tab's sections
           'shuffle next move list_off note disc playlist person like unlike').split()  # the menu of a card or a song of music (build_card_menu.py)
TILES = ('identify gone scan add rows missing again space '  # Manage (lumen/identify.py: choices())
         'filter_off watched star length episodes season download drive search search_off refresh poster backdrop logo').split()  # the lists it opens


def lumen_icons():
	"""Those, and Kodi's Default*.png: rounded squares (384: the info panels show them at up to 383 px), and circle/Default*.png for rows of
	one line (up to 64), which the skin asks for by that path (build_dialogs.py: L_RowPicture)."""
	import lumen_icons as art
	for folder, names, circle in (('circle', CIRCLES, True), ('tile', TILES, False)):
		for name in names:
			save(art.picture(name, SHAPE, circle, 128 if circle else 144), '%s/%s.png' % (folder, name))
	for name, kinds in DEFAULT_ICONS.items():
		tile, small = art.picture(name, SHAPE, False, 384), art.picture(name, SHAPE, True, 128)
		for kind in kinds.split():
			save(tile, '/Default%s.png' % kind)
			save(small, '/circle/Default%s.png' % kind)


def calibration(kind, size=120):
	"""Screen calibration markers (SettingsScreenCalibration.xml): a corner with an arrow into it (top left, bottom
	right), the subtitle line, and a circle for the pixel ratio (it looks round when the ratio is right)."""
	import math
	s = size * SS
	white = (255, 255, 255, 255)
	if kind == 'sub':
		img = Image.new('RGBA', (16 * SS, 16 * SS), (0, 0, 0, 0))
		ImageDraw.Draw(img).rectangle((0, 7 * SS, 16 * SS, 9 * SS), fill=white)
		return img.resize((16, 16), Image.BOX)
	big = Image.new('RGBA', (s, s), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	w = round(s * 0.05)
	if kind == 'ratio':
		d.ellipse((w, w, s - w, s - w), outline=white, width=w)
		r = s * 0.03
		d.ellipse((s / 2 - r, s / 2 - r, s / 2 + r, s / 2 + r), fill=white)
		return big.resize((size, size), Image.BOX)
	# top left: the corner's two edges, and an arrow from the middle into the corner
	d.line([(0, s * 0.5), (0, 0), (s * 0.5, 0)], fill=white, width=2 * w)
	d.line([(s * 0.62, s * 0.62), (s * 0.14, s * 0.14)], fill=white, width=w)
	d.polygon([(s * 0.1, s * 0.1), (s * 0.36, s * 0.16), (s * 0.16, s * 0.36)], fill=white)
	if kind == 'br':
		big = big.rotate(180)
	return big.resize((size, size), Image.BOX)


def pointer(size=48):
	"""The mouse pointer (Pointer.xml): a white arrow with a thin dark edge, its tip at the top left corner."""
	s = size * SS
	big = Image.new('RGBA', (s, s), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	u = s / 48.0
	arrow = [(3, 2), (3, 36), (12, 28), (18, 42), (24, 39), (18, 26), (30, 26)]
	arrow = [(x * u, y * u) for x, y in arrow]
	d.polygon(arrow, fill=(20, 20, 24, 255))
	d.line(arrow + [arrow[0]], fill=(20, 20, 24, 255), width=round(4 * u), joint='curve')
	inner = Image.new('L', (s, s), 0)
	ImageDraw.Draw(inner).polygon(arrow, fill=255)
	inner = inner.filter(ImageFilter.MinFilter(round(2 * u) * 2 + 1))
	big.paste((255, 255, 255, 255), (0, 0), inner)
	return big.resize((size, size), Image.BOX)


def slider_bar(w=48, h=40, bar=8):
	"""A slider's track (9-slice, border="8,0,8,0"): a thin rounded bar across the middle of a control as tall as its
	nib (osd_nib.png), so Kodi can draw both at the control's height."""
	img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
	img.alpha_composite(rounded(w, bar, bar // 2), (0, (h - bar) // 2))
	return img


def nib(canvas, disc, shadow_alpha):
	"""Seek bar position dot: white disc with a soft shadow so it reads on bright pictures."""
	img = Image.new('RGBA', (canvas, canvas), (0, 0, 0, 0))
	o = (canvas - disc) // 2
	sh = Image.new('RGBA', (canvas, canvas), (0, 0, 0, 0))
	sh.paste(rounded(disc, disc, disc // 2, (0, 0, 0, shadow_alpha)), (o, o + 1))
	img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
	img.alpha_composite(rounded(disc, disc, disc // 2), (o, o))
	return img


def check_ink():
	"""The check mark of the season row's pill alone, a light mark on a dark disc: a button's light fills it with pills that have none
	(build_all_lights.py)."""
	lit = Image.open(os.path.join(OUT, 'pill_check_fo.png')).convert('RGBA') if SHAPE == 'round' else DONE['pill_check_fo.png']
	dark, white = lit.getpixel((85, 22)), lit.getpixel((40, 32))
	out = lit.copy()
	px = out.load()
	near = lit.convert('L').point(lambda v: 255 if v > 200 else 0)
	ImageDraw.floodfill(near, (40, 32), 128)  # what the pill's colour reaches: not the mark, which the disc surrounds
	outside = near.point(lambda v: 255 if v == 128 else 0).filter(ImageFilter.MaxFilter(3))
	edge = outside.load()
	for y in range(64):
		for x in range(128):
			if edge[x, y]:  # the disc's own colour, as much of it as covers the pill
				px[x, y] = dark[:3] + (max(0, min(255, round(255 * (white[1] - px[x, y][1]) / (white[1] - dark[1])))) if px[x, y][3] == 255 else 0,)
	return out


def fills():
	"""The pills a button's light is made of as it fills the button (build_button_lights.py): each empty at one end or both, by the way it still has to go.
	They lie over one another, and what is under an edge shows through it: that is as on the pill itself."""
	for way in build_button_lights.FILLS:
		for part in build_button_lights.PARTS:
			for size in (64, 52):
				name, border = build_button_lights.fill_picture(part, way, size // 2)
				left = int(border.split(',')[0]) - size // 2
				pic = Image.new('RGBA', (size + way, size), (255, 255, 255, 0))
				pic.paste(rounded(size, size, size // 2), (left, 0))
				if size == 64 or way <= 112:  # the source list's chips are short
					save(pic, name[len('lumen/'):])


def row_styles():
	"""What the rows' other styles need (build_row_styles.py): masks and rings of their cards, and the places of a Top 10."""
	save(rounded(587, 330, 16), 'mask_open.png')
	card_ring('ring_landscape_open.png', 607, 350, around(16, 10), 4)
	save(shadow(587, 330, 16, 40, 18, 170), 'shadow_open.png')
	save(rounded(122, 330, 12), 'mask_spine.png')
	save(rounded(300, 170, 14), 'mask_logo.png')
	card_ring('ring_landscape_logo.png', 320, 190, around(14, 10), 4)
	save(rounded(1560, 640, 22).resize((780, 320), Image.BOX), 'mask_bill.png')  # drawn at twice this
	card_ring('ring_landscape_bill.png', 96, 96, around(22, 10), 5)  # 9-slice, border 40
	left = rounded(240, 330, 16).crop((0, 0, 220, 330))  # a fact card's poster: its right side is the panel's
	save(left, 'mask_poster_left.png')
	save(rounded(240, 330, 16).crop((20, 0, 240, 330)), 'card_right.png')  # 9-slice, border 24
	save(rounded(590, 330, 16), 'mask_facts.png')
	save(rounded(390, 330, 16).crop((20, 0, 390, 330)), 'mask_card_right.png')  # its text as a picture (lumen/sheets.py)
	card_ring('ring_landscape_facts.png', 610, 350, around(16, 10), 4)
	save(rounded(140, 210, 10), 'mask_poster_small.png')
	card_ring('ring_poster_small.png', 160, 230, around(10, 10), 4)
	# a Top 10's numbers: cards that go on at the left with a strip, that strip, and the tab in a corner
	right = lambda w, h, r: rounded(w + 40, h, r).crop((40, 0, w + 40, h))
	save(right(220, 330, 16), 'mask_poster_right.png')
	save(right(400, 225, 16), 'mask_landscape_right.png')
	save(right(587, 330, 16), 'mask_open_right.png')
	save(right(1410, 640, 22).resize((705, 320), Image.BOX), 'mask_bill_right.png')  # drawn at twice this
	save(rounded(240, 330, 22).crop((0, 0, 200, 330)), 'card_left_big.png')  # 9-slice, border 32
	card_ring('ring_poster_strip.png', 316, 350, around(16, 10), 4)
	card_ring('ring_landscape_strip.png', 496, 245, around(16, 10), 4)
	card_ring('ring_landscape_open_strip.png', 683, 350, around(16, 10), 4)
	for name, side, outer, inner in (('card_tab.png', 78, 16, 18), ('card_tab_big.png', 150, 22, 30)):
		both = [rounded(side * 2, side * 2, r).getchannel('A').crop(at) for r, at in ((outer, (side, 0, side * 2, side)), (inner, (0, side, side, side * 2)))]
		tab = Image.new('RGBA', (side, side), (255, 255, 255, 0))
		tab.putalpha(ImageChops.darker(*both))
		save(tab, name)
	for name, w, h in (('grad_rank_open.png', 587, 330), ('grad_rank_wide.png', 400, 225)):
		shade = gradient(w, 140, False, [(0, 0), (1, 215)])
		shade.putalpha(ImageChops.multiply(shade.getchannel('A'), rounded(w, h, 16).getchannel('A').crop((0, h - 140, w, h))))
		save(shade, name)
	music_styles()
	if SHAPE == 'round':  # no corners
		save(record(), 'record.png')
		save(record(2.4, 2), 'record_big.png')  # the player's (build_now_playing.py)
		import lumen_icons as art
		save(art.picture('disc', SHAPE, False, 600, whole=True), 'cover_none.png')  # a song without a cover
		save(rounded(296, 296, 148, exact=True), 'record_face.png')  # its label, the cover
		save(rounded(104, 104, 52, exact=True), 'record_label.png')
		for n in range(1, 11):
			save(place(n, False), 'place_%d.png' % n)
			save(place(n, True), 'place_%d_on.png' % n)
			save(place(n, None, (378, 444, 6)), 'place_big_%d.png' % n)
		# over a billboard's picture, for the words on it
		save(gradient(256, 16, True, [(0, 215), (0.5, 95), (0.75, 0), (1, 0)]), 'bill_left.png')


def places():
	"""A Top 10's places on their shade over a poster or a wide picture, and on the tab in its corner (on: the selected card's): one picture, as Kodi draws a shade, a text and the text's shadow one by one. The
	places on the tabs are where Kodi had them (build_row_styles.py corner()); the large ones were cut by their picture's lower edge, as their line is higher than its box, and now they end 14 above it, as on an open card
	(on_picture())."""
	from PIL import ImageFont
	fonts = {size: ImageFont.truetype(os.path.join(OUT, '..', '..', 'fonts', 'Inter-Bold.ttf'), size) for size in (110, 44)}  # L_Rank, L_PageTitle
	def text(size, n, room, x, base, ink, mid=0):
		out, digits = Image.new('L', room), [(c, round(fonts[size].getlength(c))) for c in str(n)]
		wide = sum(w for _, w in digits)
		x = x - wide if mid == 1 else (room[0] - wide) // 2 if mid else x
		for c, w in digits:
			ImageDraw.Draw(out).text((x, base), c, font=fonts[size], fill=255, anchor='ls')
			x += w
		over = Image.new('RGBA', room, ink[:3] + (0,))
		over.putalpha(out.point(lambda a: a * ink[3] // 255))
		return over
	for n in range(1, 11):
		for name, x, mid in (('grad_rank', 12, 0), ('grad_rank_wide', 380, 1)):
			one = DONE[name + '.png'].copy()
			one.alpha_composite(text(110, n, one.size, x + 1, 127, (0, 0, 0, 0xB3), mid))
			one.alpha_composite(text(110, n, one.size, x, 126, (255, 255, 255, 255), mid))
			save(one, '%s_%d.png' % (name, n))
		for on, ground, ink in (('', (0x0B, 0x0B, 0x0F, 0xE6), (255, 255, 255, 255)), ('_on', (255, 255, 255, 255), (0x14, 0x14, 0x18, 255))):
			tab = DONE['card_tab.png'].getchannel('A')
			one = Image.new('RGBA', tab.size, ground)
			one.alpha_composite(text(44, n, tab.size, 0, 56, ink, 2))
			one.putalpha(ImageChops.multiply(one.getchannel('A'), tab))
			save(one, 'card_tab_%d%s.png' % (n, on))


def music_styles():
	"""The same for the rows of the Music tab (build_music.py), whose cards are square. Their names say to corners.py that they go with the cards."""
	save(rounded(270, 270, 16), 'mask_cover.png')
	card_ring('ring_square_cover.png', 290, 290, around(16, 10), 4)
	save(shadow(270, 270, 16, 40, 18, 170), 'shadow_cover.png')
	save(rounded(260, 260, face_r(260), exact=True), 'mask_round.png')
	save(ring(280, 280, face_r(260) + 10 if face_r(260) else 0, 4, exact=True), 'ring_face_big.png')
	save(rounded(330, 330, 10), 'mask_sleeve.png')
	save(rounded(480, 480, 14), 'mask_record.png')  # an album's page (build_records.py)
	card_ring('ring_square_sleeve.png', 350, 350, around(10, 10), 4)
	save(shadow(330, 330, 10, 40, 18, 170), 'shadow_sleeve.png')
	save(rounded(62, 330, 6), 'mask_cd.png')
	save(rounded(740, 330, 16), 'mask_tracks.png')
	save(rounded(350, 330, 16).crop((0, 0, 330, 330)), 'mask_cover_left.png')
	card_ring('ring_landscape_tracks.png', 760, 350, around(16, 10), 4)
	save(rounded(175, 175, 12), 'mask_cover_small.png')
	card_ring('ring_square_small.png', 195, 195, around(12, 10), 4)
	save(rounded(60, 60, 8), 'mask_song.png')
	# over the page while a card's menu is open (build_card_menu.py): all but the card, as large as the ring round it. White, for the colour of the dark
	for name, w, h, r in (('cover', 290, 290, around(16, 10)), ('face', 280, 280, face_r(260) + 10 if face_r(260) else 0), ('sleeve', 350, 350, around(10, 10)), ('tracks', 760, 350, around(16, 10)),
		('small', 195, 195, around(12, 10)), ('bill', 96, 96, around(22, 10)), ('song', 40, 40, corner(14)), ('pill', 72, 64, corner(32))):
		hole = Image.new('RGBA', (w, h), (255, 255, 255, 0))
		hole.putalpha(ImageChops.invert(rounded(w, h, r, exact=True).getchannel('A')))
		save(hole, 'over_hole_%s.png' % name)


def record(by=1, thin=3):
	"""A record, a little lighter than the page it lies on: grooves, two streaks of light, a hole for its label to show through. by: how much larger; thin: how many
	times it is drawn larger before it is made smaller."""
	side, k = round(320 * by), by * thin
	big = round(side * thin)
	mid = big / 2
	img = Image.new('RGB', (big, big), (0x26, 0x26, 0x2B))
	draw = ImageDraw.Draw(img)
	for n in range(26):
		r_ = mid - (8 + n * 3.6) * k
		tone = 0x31 if n % 5 else 0x1C
		draw.ellipse((mid - r_, mid - r_, mid + r_, mid + r_), outline=(tone, tone, tone + 5), width=round(k))
	light = Image.new('L', (big, big))
	lit = ImageDraw.Draw(light)
	for at in (215, 35):
		lit.pieslice((0, 0, big, big), at, at + 34, fill=62)
	img = Image.composite(Image.new('RGB', (big, big), (0xC8, 0xC8, 0xD2)), img, light.filter(ImageFilter.GaussianBlur(16 * k)))
	alpha = Image.new('L', (big, big))
	draw = ImageDraw.Draw(alpha)
	draw.ellipse((0, 0, big - 1, big - 1), fill=255)
	draw.ellipse((mid - 51 * k, mid - 51 * k, mid + 51 * k, mid + 51 * k), fill=0)
	img.putalpha(alpha)
	return img.resize((side, side), Image.LANCZOS if by > 1 else Image.BOX)


def place(n, on, size=(230, 270, 4)):
	"""The place in a ranking, as large as the poster beside it: 230 x 270, the number's right side goes behind the poster. on: white, else its outline; None: a white outline that
	darkens what is behind it. size: its width, height and line."""
	from PIL import ImageFont
	(w, h, line), k = size, 2 if on is None else 4
	font = ImageFont.truetype(os.path.join(OUT, '..', '..', 'fonts', 'Inter-Bold.ttf'), 350 * k * h // 270)
	glyphs = []
	for c in str(n):
		x0, y0, x1, y1 = font.getbbox(c)
		one = Image.new('L', (x1 - x0, y1 - y0))
		ImageDraw.Draw(one).text((-x0, -y0), c, font=font, fill=255)
		glyphs.append(one)
	room, tall = (w - 2 * line) * k, (h - 2 * line) * k
	gap = -8 * k if len(glyphs) > 1 else 0
	wide = sum(g.width for g in glyphs) + gap * (len(glyphs) - 1)
	shrink = min(1, room / wide)  # 10 is narrower, not smaller
	mask = Image.new('L', (w * k, h * k))
	x = w * k - line * k - round(wide * shrink)
	for g in glyphs:
		g = g.resize((round(g.width * shrink), g.height), Image.LANCZOS)
		mask.paste(ImageChops.lighter(g, mask.crop((x, line * k + tall - g.height, x + g.width, line * k + tall))), (x, line * k + tall - g.height))
		x += g.width + round(gap * shrink)
	if not on:
		inner = mask
		for _ in range(line * k // 2):  # 3 x 3 at a time, by turns a square and a cross: about round
			inner = inner.filter(ImageFilter.MinFilter(3))
			inner = ImageChops.darker(ImageChops.darker(inner, ImageChops.offset(inner, 1, 0)), ImageChops.darker(ImageChops.offset(inner, 0, 1), ImageChops.darker(ImageChops.offset(inner, -1, 0), ImageChops.offset(inner, 0, -1))))
		mask = ImageChops.subtract(mask, inner)
	if on is None:
		edge, dark = (m.resize((w, h), Image.BOX) for m in (mask, inner))
		out = Image.composite(Image.new('RGB', (w, h), 'white'), Image.new('RGB', (w, h)), edge).convert('RGBA')
		out.putalpha(ImageChops.lighter(edge, dark.point(lambda a: a * 36 // 100)))
		return out
	out = Image.new('RGBA', (w, h), (255, 255, 255, 0) if on else (0x8E, 0x8E, 0x96, 0))
	out.putalpha(mask.resize((w, h), Image.BOX))
	return out


LIGHT, FRONT, BODY, CARD = '#EADBC0', '#4A4A54', '#3A3A42', '#232328'  # Lumen's light, who or what stands before it, a person's shoulders, the card
LIT = .65  # how much light there is


def like_plate():
	"""Under the card that More like this is about, which stays beside its list (build_info_moves.py PLATE): 14 px more than the card all around."""
	w, h, r = 248, 358, {'round': 24, 'soft': 18, 'square': 0}[SHAPE]
	plate = rounded(w, h, r, (0x44, 0x44, 0x4D, 255), exact=True)
	plate.alpha_composite(rounded(w - 4, h - 4, max(0, r - 2), (0x2D, 0x2D, 0x34, 255), exact=True), (2, 2))
	return plate


def like_edge():
	"""What its list fades in before it passes under that card (build_info_moves.py EDGE): black, to nothing at the right."""
	edge = Image.new('RGBA', (16, 4), (0, 0, 0, 0))
	for x in range(16):
		t = (x + .5) / 16
		edge.paste((0, 0, 0, round(255 * (1 - t * t * (3 - 2 * t)))), (x, 0, x + 1, 4))
	return edge


def nothing(kind):
	"""What a card shows without a picture of its own: a person, a poster (film) or a frame (still) with Lumen's light behind it, turned down. It and its light are in the
	middle of the card together; a person stands on the card's lower edge, and a poster leaves room for the title that the skin writes under it (L_PosterBare). wide: a frame on a
	card as wide as the page, whose title is at its left (a billboard, the Overview's Continue): it is in the middle of what is right of that. spine: a small poster, near the
	top of a narrow card, as its title comes up from below."""
	(w, h), across, (lx, ly, lr) = {'person': ((150, 225), 288, (104, 80, 31)), 'film': ((200, 300), 240, (128, 96, 42)), 'still': ((400, 225), 416, (236, 84, 44)),
		'wide': ((550, 225), 1560, (236, 84, 44)), 'spine': ((122, 330), 122, (128, 96, 42))}[kind]
	high = kind in ('film', 'spine')
	soft, k = SHAPE == 'soft', 1 if SHAPE == 'round' else .9  # a disc, or a square that is a little smaller than it
	block = lambda x, y, w, h, r, fill, more='': '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"%s/>' % (x, y, w, h, r, fill, more)

	def disc(x, y, r, fill, more=''):
		if SHAPE == 'round':
			return '<circle cx="%g" cy="%g" r="%g" fill="%s"%s/>' % (x, y, r, fill, more)
		return block(x - r * k, y - r * k, 2 * r * k, 2 * r * k, min(9, r * .32) if soft else 0, fill, more)
	if kind == 'person':
		front, sides = lambda fill, gap=0: disc(75, 102, 29 + gap, fill), (75 - 29 * k, 75 + 29 * k, 73, 131)
	else:
		x, y, fw, fh = (50, 78, 72, 108) if high else (130, 78, 128, 80)
		front = lambda fill, gap=0: block(x - gap, y - gap, fw + 2 * gap, fh + 2 * gap, corner(12 + gap * .7) if SHAPE == 'round' else (12 + gap * .7) * .6 if soft else 0, fill)
		sides = x, x + fw, y, 237 if kind == 'film' else y + fh
	left, right, top, low = sides[0], max(sides[1], lx + lr * k), min(sides[2], ly - lr * k), sides[3]
	dx, dy = w / 2 - (left + right) / 2, 0 if kind == 'person' else h / 2 - (top + low) / 2
	small = {'spine': 'translate(61 104) scale(.62) translate(-61 -165) ', 'wide': 'translate(418 112.5) scale(.8) translate(-275 -112.5) '}.get(kind, '')  # dx, dy put it in the middle
	glow = LIT * .22
	if SHAPE == 'round':
		glow = ('<radialGradient id="g"><stop offset=".35" stop-color="%s" stop-opacity="%.3f"/><stop offset="1" stop-color="%s" stop-opacity="0"/></radialGradient>' % (LIGHT, glow, LIGHT)
		        + '<circle cx="%g" cy="%g" r="%g" fill="url(#g)"/>' % (lx, ly, lr * 2.05))
	else:
		half = lr * 1.3
		glow = ('<filter id="g" x="-60%%" y="-60%%" width="220%%" height="220%%" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="%.2f"/></filter>' % (lr * .441)
		        + block(lx - half, ly - half, 2 * half, 2 * half, 0, LIGHT, ' opacity="%.3f" filter="url(#g)"' % (glow * 1.1)))
	body = ''
	if kind == 'person':
		wide = min(58, 75 + dx - 13)
		body = ('<path d="M%g 225v%ga%g %g 0 0 1 %g 0v%gz" fill="%s"/>' % (75 - wide, wide - 78, wide, wide, 2 * wide, 78 - wide, BODY) if SHAPE == 'round'
		        else block(77 - wide, 150, 2 * wide - 4, 100, 12 if soft else 0, BODY))
	return rendered('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d"><rect width="%d" height="%d" fill="%s"/><g transform="%stranslate(%.2f %.2f)">%s</g></svg>' % (
		w, h, across, across * h // w, w, h, CARD, small, dx, dy, glow + disc(lx, ly, lr, LIGHT, ' opacity="%g"' % LIT) + front(CARD, 6) + front(FRONT) + body))


def generate(shape):
	"""Every texture, drawn for one shape: {name: image}."""
	global SHAPE, DONE
	SHAPE, DONE = shape, {}
	save(Image.new('RGBA', (8, 8), (255, 255, 255, 255)), 'white.png')
	# Card masks match card sizes exactly so the corner radius is not stretched.
	save(rounded(220, 330, 16), 'mask_poster.png')
	save(like_plate(), 'card_like.png')
	save(like_edge(), 'edge_like.png')
	save(rounded(400, 225, 16), 'mask_landscape.png')
	save(rounded(240, 240, 16), 'mask_square.png')  # albums, games, channel logos (Icons view, phase 6)
	# the backdrops' masks (Includes_Lumen.xml: L_Backdrop, L_InfoBackdrop), one per size: Home's Small is smaller
	save(backdrop_mask((0, 0, 1920, 1080)), 'bd_full.png')
	save(backdrop_mask((480, 0, 1440, 810), large_edges), 'bd_large.png')
	for name, box in (('bd_small', (1060, 90, 860, 484, 60)), ('bd_info', (920, 60, 1000, 563, 70))):
		picture, mirror = small_backdrop(*box)
		save(picture, name + '.png')
		save(mirror, name + '_top.png')
	base, dim = dim_backdrop()
	save(base, 'page_left.png')
	save(dim, 'bd_dim.png')
	card = backdrop_mask((1080, 128, 800, 450), step=(1, 1))
	card.putalpha(rounded(800, 450, 16).getchannel('A'))
	save(card, 'card_backdrop.png')  # (card_: Corners' section Posters, cards and panels, corners.py)
	save(shadow(220, 330, 16, 40, 18, 170), 'shadow_poster.png')
	save(shadow(400, 225, 16, 40, 18, 170), 'shadow_landscape.png')
	save(shadow(240, 240, 16, 40, 18, 170), 'shadow_square.png')
	# Rings sit 10 px outside the card (6 px gap + 4 px line); radius follows the card's.
	save(more_card(220, 330), 'more_poster.png')
	save(more_arrow(160), 'card_more.png')
	for kind in ('person', 'film', 'spine', 'still', 'wide'):
		save(nothing(kind), 'card_no_%s.png' % kind)
	progress_steps(640, 10, 'prog')
	card_ring('ring_poster.png', 240, 350, around(16, 10), 4)
	card_ring('ring_landscape.png', 420, 245, around(16, 10), 4)
	card_ring('ring_square.png', 260, 260, around(16, 10), 4)
	row_styles()
	# the guide's progress indicator (epggrid progresstexture, border="0,0,8,0"): drawn from the grid's left edge to
	# now; a faint tint over what has passed and a line at now
	now = Image.new('RGBA', (32, 8), (255, 255, 255, 14))
	now.paste((255, 255, 255, 255), (28, 0, 31, 8))
	now.paste((0, 0, 0, 0), (31, 0, 32, 8))
	save(now, 'epg_now.png')
	# Kodi dialog buttons (9-slice, border="44"): a pill with 12 px of transparent padding all round, the room
	# Estuary's dialogbutton textures had (dialog button lists stack them with negative gaps)
	pad = Image.new('RGBA', (88, 88), (0, 0, 0, 0))
	pad.alpha_composite(rounded(64, 64, 32), (12, 12))
	save(pad, 'pill_pad.png')
	save(pad, 'list_pad.png')  # the same, for list rows (context menu): its own file so Corners can tell them apart
	# list-row focus (9-slice, border="20"): small radius so short rows stay rounded rectangles, 4 px inset
	row = Image.new('RGBA', (48, 48), (0, 0, 0, 0))
	row.alpha_composite(rounded(40, 40, 14), (4, 4))
	save(row, 'row_focus.png')
	save(rounded(64, 64, 32), 'pill.png')  # 9-slice with border="32"
	save(rounded(52, 52, 26), 'pill52.png')  # the same for 52 px pills (border="26"): a 64 px one cut at 26 has pointy ends
	# the same pill under other names, one per Corners section (corners.py): panels and dialogs, list and setting row
	# highlights, the top bar's search circle. A section's own file is the only way its corners can differ from the
	# buttons' (a theme swaps textures by name)
	for name in ('list_pill.png', 'tab_pill.png'):
		save(rounded(64, 64, 32), name)
	# panels and cards hold rows' pills 16 px in: Soft gives them the pills' corner plus that gap
	panel_r = around(32, 16) if SHAPE == 'soft' else corner(32)
	save(rounded(64, 64, panel_r, exact=True), 'panel.png')
	save(rounded(64, 64, 22), 'card22.png')  # source list rows, border="22"
	# panels' faint edge, on panel.png's outline (L_Panel: border="32")
	save(ring(64, 64, panel_r, 1, exact=True), 'card_edge.png')
	# its two ends, for a card that grows with its label (the Skip intro pill: border="22,22,0,22" / "0,22,22,22")
	save(rounded(64, 64, 22).crop((0, 0, 32, 64)), 'card22_l.png')
	save(rounded(64, 64, 22).crop((32, 0, 64, 64)), 'card22_r.png')
	save(rounded(40, 40, 14), 'card14.png')  # quality tiles, border="14"
	save(rounded(80, 80, 30), 'card30.png')  # source panel, border="30"; its two ends: a pick's card (build_sources.py)
	save(rounded(80, 80, 30).crop((0, 0, 40, 80)), 'card30_l.png')
	save(rounded(80, 80, 30).crop((40, 0, 80, 80)), 'card30_r.png')
	save(rounded(64, 64, 26), 'card26.png')  # a shelf's cards, border="26"
	card_ring('ring_landscape_src.png', 96, 96, around(26, 8), 5)  # and the ring around those, border="40"
	card_ring('ring_landscape_pick.png', 96, 96, around(30, 8), 5)  # around a pick, border="44"
	# around the rows of List and One at a time, and Unfold's open one, which is lighter too, border="32"
	card_ring('ring_landscape_row.png', 80, 80, around(22, 7), 4)
	card_ring('ring_landscape_slim.png', 80, 80, around(22, 2), 4)
	line = rounded(80, 80, around(26, 2), (255, 255, 255, 24), exact=True)
	line.alpha_composite(ring(80, 80, around(26, 2), 4, exact=True))
	save(line, 'ring_landscape_line.png')
	save(mask_still(), 'mask_still.png')
	for look in ('one', 'picks'):
		save(src_backdrop(look), 'bd_%s.png' % look)
	for two in ('yy', 'yn', 'ny', 'nn', 'y-', 'n-', '-y', '-n'):
		save(src_marks(two), 'pills/m_%s.png' % two)
	save(rounded(24, 24, 9), 'chip9.png')  # ES chip, border="9"
	save(ring(24, 24, 9, 2), 'chip9_ring.png')  # ES chip outline, border="9"
	save(rounded(34, 34, 17), 'disc34.png')  # the panel's pills, border="17"
	# the source list's rows (L_SrcRow): what lies under a row's texts, as few pictures as possible
	save(src_card(), 'card_src.png')
	save(src_cached(), 'src_cached.png')
	import build_srcpills
	for kind in 'sa':
		for n, wide, states in build_srcpills.lanes():
			save(src_lane(kind, n, wide, states), 'pills/%s_n%dw%d_%s.png' % (kind, n, wide, states))
	# Top 10 number backing: the poster's bottom 140 px, darkening downwards, with the poster's rounded corners
	rank = gradient(220, 140, False, [(0, 0), (1, 215)])
	rank.putalpha(ImageChops.multiply(rank.getchannel('A'), rounded(220, 330, 16).getchannel('A').crop((0, 190, 220, 330))))
	save(rank, 'grad_rank.png')
	places()
	# the loading line (build_dialogs.py beam()): its light, and the glow round it
	save(beam_light(256, 16, 5), 'beam.png')
	save(beam_light(256, 64, 64, 64), 'beam_glow.png')
	save(rounded(40, 40, 8), 'bar.png')  # progress bar, border="8"
	for wide in (188, 360):
		watched_bars(wide, 8, rounded(40, 40, 8))
	save(rounded(8, 24, 4), 'scrollbar.png')  # L_ScrollBar, 8 wide, border="0,4,0,4": square, squircle or round ends
	save(rounded(8, 24, 4).crop((0, 0, 8, 4)), 'scroll_end.png')  # an end of it by itself (build_info_moves.py handle())
	save(gradient(WIDE, 700, False, [(0, 0), (0.55, 200), (1, 250)]), 'grad_bottom.png')
	save(gradient(WIDE, 260, False, [(0, 170), (1, 0)]), 'grad_top.png')
	save(gradient(400, 16, True, [(0, 255), (1, 0)]), 'grad_left.png')  # a full backdrop's edge, on its way from Home
	save(wall(), 'wall.png')
	save(shade_base(), 'shade_base.png')  # Home and Lumen's pages: lumen_page with the darkening in
	save(glow_page(), 'glow_page.png')  # the settings, the library and the TV's pages
	save(glow_light(), 'glow_light.png')  # the settings' pages, but in Lite
	save(glow_face(), 'glow_face.png')  # LoginScreen: behind the profile with the focus
	# a profile's face (LoginScreen, SettingsProfile): Corners' shapes at their fullest, a circle, a squircle or a square; its ring, and
	# the outline of the one that isn't there yet
	save(rounded(360, 360, face_r(360), exact=True), 'mask_face.png')
	card_ring('ring_face.png', 260, 260, face_r(240) and face_r(240) + 10, 4)
	save(ring(240, 240, face_r(240), 2, exact=True), 'ring_face_new.png')
	# Top bar pill: a blurred slice of the backdrop, drawn through masks, with a thin edge
	gx, gy, gw, gh = GLASS
	bar_r = around(32, (gh - 64) // 2)  # round its tabs (pill_l / pill_r: 64 px pills, 10 px in): gh / 2 in Round
	# with 0, 1 or 2 hidden tabs (Library / Surprise): cut from the left by one tab (76 px) each, on the full-size canvas so the blurred
	# slice drawn through it stays aligned with the backdrop behind. And in parts, for while search is open (build_home.py top_bar_background): the round left end, which goes
	# left as search opens, all the rest, and what is beside the end, which opens. The end and that go on for some px, below what is drawn after them
	for name, wide in ('', gw), ('_music', 786):  # with the Music tab in it: build_home.py WITH_MUSIC
		for k in range(3):
			cut, end = 76 * k, 76 * k + gh // 2
			whole = Image.new('RGBA', (wide, gh), (0, 0, 0, 0))
			whole.alpha_composite(rounded(wide - cut, gh, bar_r, exact=True), (cut, 0))
			save(whole, 'bar_mask%s%s.png' % (name, k or ''))
			for part, x0, x1 in ('end', cut, end + 4), ('body', end, wide), ('beside', end - 1, end + BAR_BESIDE + 4):
				piece = Image.new('RGBA', (wide, gh), (0, 0, 0, 0))
				piece.paste((255,) * 4 if part == 'beside' else whole.crop((x0, 0, x1, gh)), (x0, 0, x1, gh))
				save(piece, 'bar_%s%s%s.png' % (part, name, k or ''))
	save(rounded(gh, gh, bar_r, exact=True), 'bar_pill.png')  # 9-slice, border = gh/2
	save(rounded(gh, gh, bar_r, exact=True).crop((0, 0, gh // 2, gh)), 'bar_cap_l.png')
	save(rounded(gh, gh, bar_r, exact=True).crop((gh // 2, 0, gh, gh)), 'bar_cap_r.png')
	edge = Image.new('RGBA', (gh * SS, gh * SS), (0, 0, 0, 0))
	rrect(ImageDraw.Draw(edge), (0, 0, gh * SS - 1, gh * SS - 1), bar_r * SS, outline=(255, 255, 255, 255), width=2 * SS)
	edge = edge.resize((gh, gh), Image.BOX)
	save(edge, 'bar_edge.png')  # 9-slice, border = gh/2
	save(edge.crop((0, 0, gh // 2, gh)), 'bar_edge_l.png')
	save(edge.crop((gh // 2, 0, gh, gh)), 'bar_edge_r.png')
	# Search bar caps, so the expand animation never squashes the round ends.
	pill = rounded(64, 64, 32)
	save(pill.crop((0, 0, 32, 64)), 'pill_l.png')
	save(pill.crop((32, 0, 64, 64)), 'pill_r.png')
	save(pill.crop((0, 0, 32, 32)), 'pill_corner.png')  # of a button that changes its size (build_sources.py fold_plate())
	icons()  # every icon: Home's top bar, the gear menu, page titles, player, volume, keyboard, ticks
	# Player: seek bar track (9-slice, border="4", tinted in the skin), position dots
	save(rounded(24, 8, 4), 'osd_track.png')
	save(nib(40, 22, 150), 'osd_nib.png')
	save(nib(40, 32, 170), 'osd_nib_big.png')
	save(ring34(), 'ring34.png')
	# Phase 2 dialogs (build_dialogs.py): slider track, pointer, colour swatches
	save(slider_bar(), 'slider_bar.png')
	save(pointer(), 'pointer.png')
	save(rounded(88, 88, 18), 'swatch.png')
	save(ring(112, 112, around(18, 8), 4, exact=True), 'ring_swatch.png')
	# Phase 3 (build_pages.py): the settings groups' separator, calibration markers
	# the tiles of the Library tab's Overview (build_library_tab.py), cards with a card's corners: the tile, 9-slice, border 32, its picture's mask, and the ring 10 px around it, border 48.
	# The ring is 6 px (RING_LINE there): whole pixels at 720p, 1440p, 1620p and 4K too, so that its corners are as thick as its lines
	save(rounded(64, 64, 32), 'over_tile.png')
	tiles = ring(112, 112, around(32, 10), 6, exact=True)
	save(tiles, 'ring_landscape_tile.png')
	# the ring that glides between them is put together from its corners and lines. Drawn at twice its size: Kodi softens the edge of a picture it enlarges, but not that of a line
	save(ring(224, 224, around(32, 10) * 2, 12, exact=True).crop((0, 0, 96, 96)), 'ring_tile_corner.png')
	# and the one that goes from a row of Home to one of another look (build_ring_way.py): as the rings of the cards, 4 px
	save(ring(224, 224, around(16, 10) * 2, 8, exact=True).crop((0, 0, 64, 64)), 'ring_tile_way.png')
	save(rounded(900, 430, 32), 'mask_tile.png')
	save(empty_slot(220, 330, 16), 'slot_poster.png')
	save(empty_slot(140, 210, 10, 5), 'slot_poster_small.png')  # drawn at about half of this
	save(under_card(220, 330, 16, 80, 14), 'over_card.png')
	save(under_card(140, 210, 10, 61, 11), 'over_card_small.png')
	ramp = Image.new('L', (256, 1))
	ramp.putdata(range(256))
	dark = Image.new('RGBA', (256, 16), (255, 255, 255, 255))
	dark.putalpha(ramp.resize((256, 16)))
	save(dark, 'over_dark.png')
	sep = Image.new('RGBA', (16, 40), (0, 0, 0, 0))
	ImageDraw.Draw(sep).rectangle((0, 19, 15, 20), fill=(255, 255, 255, 255))
	save(sep, 'separator.png')
	for kind in ('tl', 'br', 'sub', 'ratio'):
		save(calibration(kind), 'calib_%s.png' % kind)
	import setting_art
	# the picture under the subtitles' look (SkinSettings.xml), with the cards' corners: hence card_
	scene = setting_art.scene(540, 248)
	scene.putalpha(rounded(540, 248, 16).getchannel('A'))
	save(scene, 'card_scene.png')
	# the looks of the Library tab of the pages of albums and artists and of the player, for the windows that choose one (build_settings.py choosers()), at a third of their size on screen
	for name, look in {**setting_art.looks(corner, 412, 232), **setting_art.record_looks(corner, 412, 232), **setting_art.player_looks(corner, 412, 232), **setting_art.source_looks(corner, 412, 232)}.items():
		look.putalpha(rounded(412, 232, 16).getchannel('A'))
		save(look, 'settings/view_%s.png' % name)
	lumen_icons()
	# Manage rows (build_manage_rows.py): Home's rows drawn small, and what lies under the selected one, as tall as its style takes
	from build_manage_rows import CORNER, PART, ROOM, SLOT
	for name, look in setting_art.row_looks(corner).items():
		if name.startswith('style_'):
			look.putalpha(rounded(228, 122, 12).getchannel('A'))
		save(look, 'settings/rows_%s.png' % name)
	for tall in sorted(set(ROOM.values())):
		plate = Image.new('RGBA', (868, SLOT), (255, 255, 255, 0))
		plate.paste(rounded(868, tall - 4, 16), (0, 0))
		save(plate, 'settings/rows_plate_%d.png' % tall)
		edge = Image.new('RGBA', (868, SLOT), (255, 255, 255, 0))
		edge.paste(ring(868, tall - 4, corner(CORNER), 4, exact=True), (0, 0))
		save(edge, 'settings/rows_ring_%d.png' % tall)
	# that ring goes with a row that is moved; the one that goes from row to row is in parts, as it gets taller and shorter on its way: its ends, and a piece of its sides
	edge = ring(868, 3 * PART, corner(CORNER), 4, exact=True)
	for part, y, tall in (('top', 0, PART - CORNER), ('side', PART, PART - 2 * CORNER), ('end', 2 * PART + CORNER, PART - CORNER)):
		save(edge.crop((0, y, 868, y + tall)), 'settings/rows_ring_%s.png' % part)
	save(ring(248, 142, around(12, 10), 4, exact=True), 'ring_style.png')
	# the list picker (build_list_picker.py): the ring round a list's card, and the large picture's mask and shade
	from build_list_picker import CARD_H, CARD_W, HERO_H, SIDE_W
	save(ring(CARD_W + 12, CARD_H + 12, around(16, 6), 4, exact=True), 'ring_list.png')
	save(rounded(SIDE_W, HERO_H, 22), 'mask_hero.png')
	shade = gradient(SIDE_W, HERO_H, False, [(0, 0), (0.25, 0), (1, 235)])
	shade.putalpha(ImageChops.multiply(shade.getchannel('A'), rounded(SIDE_W, HERO_H, 22).getchannel('A')))
	save(shade, 'shade_hero.png')
	# under the lists the next row shows and goes into the panel: white, for the panel's colour
	under = Image.new('RGBA', (16, 128), (255, 255, 255, 255))
	under.putalpha(gradient(16, 128, False, [(0, 0), (0.35, 110), (1, 255)]).getchannel('A'))
	save(under, 'fade_under.png')
	DONE.update(setting_art.pictures(fade_down(640, 640, 190, 420), SHAPE))  # the settings' posters and drawings
	# a drawing's mask: gone before what is under it starts. A list at the right (DialogSelect): the page it came from, dim, and
	# nearly black under the list; 256 wide, Kodi stretches it
	save(fade_down(16, 640, 190, 420), 'settings/fade.png')
	save(gradient(256, 16, True, [(0, 168), (0.3, 168), (0.62, 253), (1, 253)]), 'veil.png')
	# the same column over a video or a picture that fills the screen: only its side of it (build_dialogs.veil_side)
	save(gradient(256, 16, True, [(0, 0), (0.375, 244), (1, 252)]), 'veil_side.png')
	# Settings rows (Includes_LumenCore.xml): the switch of an on/off row
	save(switch(True), 'switch_on.png')
	save(switch(False), 'switch_off.png')
	for part in ('track', 'fill', 'knob'):
		save(switch(False, part=part), 'switch_%s.png' % part)
	marks()
	# drawn by hand for Round (KEEP_ROUND): the player's control discs (88, shown at 64), loading skeleton lines,
	# the season row's check pills
	save(rounded(88, 88, 44, scale=88 / 64), 'disc.png')
	save(rounded(32, 32, 5), 'skel_line.png')
	# the two lines under each of ten faces, in one picture (Includes_Lumen.xml L_SkelPeople), as skel_line.png gives them; its width a multiple of 16
	lines = Image.new('RGBA', (1712, 48), (255, 255, 255, 0))
	for x in range(0, 1760, 176):
		lines.paste(rounded(120, 20, 5), (x, 0))
		lines.paste(rounded(84, 18, 5), (x, 30))
	save(lines, 'skel_line_people.png')
	for name in ('pill_check_fo.png', 'pill_check_nf.png', 'pill_check_sel.png'):
		save(season_pill(name), name)
	fills()
	run_pill()
	save(check_ink(), 'pill_check_ink.png')
	return DONE


def drawn(shape):
	return generate(shape), RUN_PILL[shape]


# Kept out of the bundle, as a file: Lumen's add-on names it (special://skin/media/...), and Kodi reads those from disk, never
# from a bundle. And POV's icon and wide picture (make_brand.py), which are only seen on a few pages.
LOOSE = ('more_poster.png', 'pov.png', 'pov_wide.png')


def packed():
	"""The textures Textures.xbt holds, by their path under media/lumen/: the files on disk, all but LOOSE."""
	out = {}
	for folder, _, files in os.walk(OUT):
		for name in sorted(files):
			path = os.path.relpath(os.path.join(folder, name), OUT).replace(os.sep, '/')
			if name.endswith('.png') and path not in LOOSE:
				out[path] = Image.open(os.path.join(folder, name))
	return out


def pack(images, name):
	"""media/<name>.xbt from {path under media/lumen/ ('/' + path: under media/): image}."""
	bundle = {(path[1:] if path.startswith('/') else 'lumen/' + path): img for path, img in images.items()}
	xbt.write(os.path.join(OUT, '..', name + '.xbt'), bundle)


def same(a, b):
	# alpha_only=False: by default Pillow looks at an RGBA picture's alpha alone, and a change of color went unseen
	return a.size == b.size and ImageChops.difference(a.convert('RGBA'), b.convert('RGBA')).getbbox(alpha_only=False) is None


if __name__ == '__main__':
	from multiprocessing import get_context
	import setting_art  # noqa: F401: its lock is there before there is more than one process
	with get_context('fork').Pool(len(SHAPES)) as pool:  # each shape has a process
		done = pool.map(drawn, SHAPES)
	sets = {shape: images for shape, (images, _) in zip(SHAPES, done)}
	RUN_PILL.update((shape, pill) for shape, (_, pill) in zip(SHAPES, done))
	for path, img in sets['round'].items():
		dest = os.path.join(OUT, path)
		if path in KEEP_ROUND or path.startswith('/') or (os.path.exists(dest) and same(img, Image.open(dest))):
			continue  # unchanged pixels: the file stays as it is
		os.makedirs(os.path.dirname(dest), exist_ok=True)
		img.save(dest, optimize=True)
	print('textures written to', os.path.abspath(OUT))
	for shape, name in THEMES.items():
		changed = {p: img for p, img in sets[shape].items() if not same(img, sets['round'][p])}
		pack({**changed, 'run_pill.gif': (RUN_PILL[shape], RUN_TIME)}, name)
		print('%s.xbt: %d textures' % (name, len(changed)))
	defaults = {p: img for p, img in sets['round'].items() if p.startswith('/Default') or p.startswith('/circle/')}
	skin = packed()
	pack({**skin, **defaults, 'backlight.gif': (backlight(), LIGHT_TIME), 'plays.gif': (plays(), PLAYS_TIME), 'run_pill.gif': (RUN_PILL['round'], RUN_TIME)}, 'Textures')
	print('Textures.xbt: %d textures and %d Default*.png icons' % (len(skin), len(defaults)))
