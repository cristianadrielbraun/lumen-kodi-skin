"""How the lit part of a settings' drawing (setting_art.py) becomes the disc that flies back to Home's gear (build_pages.py flies(), sunk()). In most drawings it
is a whole dot, which simply lifts off. In seven it is something else, and becomes a disc about as large as it is within BEND ms: the half suns rise until
they are whole, the ring closes and fills, the triangle closes, the moon fills, and the light comes out from behind the cards or the folder. Kodi can't change
a shape, so that is a few pictures, one after the other. The user chose it on 2026-12-29 ("Keeps its size", not gathered to the size of General's).

pictures(), for media/lumen/settings/, in a shape of the Corners:
NAME_disc.png: the disc as it leaves, white, half a turn round, as it turns the other half on its way; the middle of the picture is LIGHTS'.
NAME_go1..6.png: the seven's, GO x GO on the screen around the same middle (drawn at half of that, as each is seen for STEP ms)."""
import math

from PIL import Image, ImageChops, ImageDraw

import setting_shapes
from setting_shapes import C, L, Polygon, affinity, box, draw, tri, unary_union, _box

# The disc each becomes: its middle and half its width in Round, in the drawings' 200 units. The other shapes' may be a little beside it
LIGHTS = {
 'general': (100, 112, 35.75), 'home': (100, 102.8, 29.1), 'appearance': (58.1, 70.1, 20), 'downloads': (100, 112.1, 36.9), 'interface': (128.9, 112.1, 27),
 'system': (100, 112, 28.8), 'services': (48.1, 60.1, 20), 'games': (147.4, 112, 24.6), 'addons': (130, 142, 42), 'profiles': (80.9, 80, 31), 'eventlog': (42, 112, 13.9),
 'player': (100, 112, 72), 'playback': (100, 112, 72), 'sysinfo': (100, 112, 72), 'subtitles': (100, 104, 64), 'tv': (100, 99, 56), 'files': (128.4, 84.2, 44), 'media': (125, 87, 47)}
PARTS = 'playback', 'subtitles', 'player', 'media', 'tv', 'files', 'sysinfo'
OTHERS = {'subtitles': 61, 'tv': 53, 'files': 42, 'media': 44.6}  # half the width in Soft and Square, around the same middle, or it would land beside the gear; else the same
BEND, STEP, STEPS = 110, 16, 6
GO = 608
DISC_R = 114.4  # half of General's on the screen, in a picture of 240: every disc is drawn as if it were that large
SS = 4

disc = lambda x, y, a: affinity.translate(affinity.scale(setting_shapes.draw.orb(0, 0, 100), a / 100, a / 100, origin=(0, 0)), x, y)
mix = lambda a, b, p: a + (b - a) * p
ease = lambda p: .5 - math.cos(math.pi * min(1, max(0, p))) / 2
rounded = lambda x, y, w, h, a: _box(x + a, y + a, x + w - a, y + h - a).buffer(a, 32)


def lit(k, m, shape):
	"""One of PARTS, m of the way to its disc (0..1)."""
	round_, down = shape == 'round', lambda g, by: affinity.translate(g, 0, by)
	draw.K = shape
	ex, ey, er = LIGHTS[k]
	if not round_: er = OTHERS.get(k, er)
	start = {'subtitles': (100, 104, 64), 'tv': (100, 155, 56), 'files': (128.4, 84.2, 44), 'media': (125, 87, 47) if round_ else (128, 84, 44)}.get(k, (100, 112, 72))
	x, y, a = (mix(p, q, m) for p, q in zip(start, (ex, ey, er)))
	to = lambda g: affinity.translate(affinity.scale(g, a / 72, a / 72, origin=(100, 112)), x - 100, y - 112)  # what was drawn in the square of 144
	if not round_ and k in ('subtitles', 'tv', 'files'):
		x, y, w, h = (mix(p, q, m) for p, q in zip({'subtitles': (28, 40, 144, 84), 'tv': (56, 96, 88, 59), 'files': (92, 40, 80, 70)}[k], (ex - er, ey - er, 2 * er, 2 * er)))
		if k == 'tv':  # its lower corners are cut off by the screen's edge
			return box(x, y, w, h).union(_box(x, y + h / 2, x + w, y + h - 11 * m))
		if k == 'files':
			e = 6
			return box(x, y, w, h).difference(down(C(Polygon([(28 - e, 82 - e), (76 + e * .4, 82 - e), (90 + e * .4, 96 - e), (160 + e, 96 - e), (160 + e, 220), (28 - e, 220)])), 72 * m - 2))
		return box(x, y, w, h)
	whole = disc(x, y, a) if round_ else box(x - a, y - a, 2 * a, 2 * a)
	if k in ('subtitles', 'tv'):
		return whole.intersection(_box(0, -100, 200, mix(124, 170, m) if k == 'subtitles' else 155))  # the one is uncovered, the other rises
	if k == 'player':
		if m > .97: return whole
		hole = unary_union([disc(px, py, 5) for px, py in ((83.9, 80), (83.9, 144), (135.9, 112))]).convex_hull if round_ else tri(100, 112, 1.25)
		if round_: hole = affinity.scale(hole, 1.125, 1.125, origin=(100, 112))
		return whole.difference(to(affinity.scale(hole, 1 - m, 1 - m, origin=(100, 112))))
	if k == 'sysinfo':
		q = .36 + .64 * m
		if not round_: return whole.intersection(_box(x + a - 2 * a * q, 0, 200, 220))
		half, rim = whole.intersection(_box(x, 0, 300, 300)), affinity.scale(whole, max(abs(1 - 2 * q), .001), 1, origin=(x, y))
		return half.difference(rim) if q < .5 else half.union(rim)
	if k == 'media':
		return whole.difference(down(unary_union([rounded(px, py, 63, 88, 9) if round_ else C(_box(px, py, px + 63, py + 88)) for px, py in ((24, 74), (54, 87), (84, 100))]), 75 * m))
	if k == 'files':
		folder = unary_union([rounded(22, 89, 156, 104, 12), rounded(22, 74, 60, 60, 12), Polygon([(70, 74), (80, 75.5), (94, 89), (94, 110), (70, 110)])])
		return whole.difference(down(affinity.affine_transform(folder, (.9474, 0, 0, .96, 28 - 28 * .9474, 40 - 36 * .96)), 70 * m))
	# playback: closes by .7 of the way, and gets as thick as it is wide
	w, on = mix(16.5 if round_ else 16, 72, .4 * m ** 3 + .6 * m * m), min(1, m / .7)
	h = 72 - w / 2
	if round_:
		n = 90
		way = [(100 + h * math.sin(t), 112 - h * math.cos(t)) for t in (math.radians(mix(252, 360, on)) * i / n for i in range(n + 1))]
		return to(setting_shapes.LineString(way).buffer(w / 2, 32).intersection(disc(100, 112, 72)))
	way, left = [(100, 112 - h), (100 + h, 112 - h), (100 + h, 112 + h), (100 - h, 112 + h)], 14 + 2 * h
	go = left * on
	way += [(100 - h, 126 - min(go, 14 + h))] + ([(100 - h + go - 14 - h, 112 - h)] if go > 14 + h + .01 else [])
	line = setting_shapes.LineString(way).buffer(w / 2, cap_style='flat', join_style='mitre')
	return to(C(line).intersection(box(28, 40, 144, 144)))


def drawn(g, at, size, scale):
	"""An alpha picture of g around at: scale pixels for each unit."""
	n = size * SS
	img = Image.new('L', (n, n), 0)
	d = ImageDraw.Draw(img)
	to = lambda ring: [((x - at[0]) * scale * SS + n / 2 - .5, (y - at[1]) * scale * SS + n / 2 - .5) for x, y in ring.coords]
	for p in getattr(g, 'geoms', [g]):
		if p.geom_type != 'Polygon' or p.is_empty: continue
		one = Image.new('L', (n, n), 0)
		e = ImageDraw.Draw(one)
		e.polygon(to(p.exterior), fill=255)
		for hole in p.interiors: e.polygon(to(hole), fill=0)
		img.paste(255, (0, 0), one)
	return img.resize((size, size), Image.BOX)


def coloured(alpha, colour):
	img = Image.new('RGBA', alpha.size, colour)
	img.putalpha(alpha)
	return img


def pictures(fade, shape, boxes):
	"""boxes: {name: the lit part's left, top, right, bottom in the page's 640 pixels}."""
	out = {}
	for k, (cx, cy, r) in LIGHTS.items():
		if k == 'general':  # setting_art.py's own
			continue
		draw.K = shape
		if k in PARTS:
			x, y, a = cx, cy, r if shape == 'round' else OTHERS.get(k, r)
		else:
			x0, y0, x1, y1 = boxes[k]
			x, y, a = (x0 + x1) / 6.4, 26 + (y0 + y1) / 6.4, (x1 - x0) / 6.4
			if shape == 'round' and max(abs(p - q) for p, q in zip((x, y, a), (cx, cy, r))) > .5:
				raise ValueError('the light of the drawing %s is %s: write it in LIGHTS' % (k, [round(v, 1) for v in (x, y, a)]))
		scale, size = DISC_R / r, 480 if r > 43 else 240  # sharp when it is drawn larger
		if max(abs(x - cx), abs(y - cy)) + a > 120 / scale + .3:
			raise ValueError('the disc of %s, %s, is larger than its picture' % (k, shape))
		g = disc(x, y, a) if shape == 'round' else box(x - a, y - a, 2 * a, 2 * a)
		out['settings/%s_disc.png' % k] = coloured(drawn(affinity.rotate(g, 180, origin=(cx, cy)), (cx, cy), size, scale * size / 240), '#FFFFFF')
	side = GO // 2
	for k in PARTS:
		cx, cy, _ = LIGHTS[k]
		for i in range(STEPS):
			t = STEP * (i + 1) + (STEP if i + 1 < STEPS else BEND - STEP * STEPS) / 2
			g = lit(k, ease(t / BEND), shape)
			if shape != 'round':  # it has begun to turn; a round one doesn't show it, and its level edge would
				g = affinity.rotate(g, 180 * ease((t - 30) / 380), origin=(cx, cy))
			alpha = drawn(g, (cx, cy), side, side / GO * 3.2)
			# the drawing fades out towards the bottom: that goes meanwhile
			rows, open_ = fade.getchannel('A').crop((0, 0, 1, 640)), min(1, t / 70)
			line = Image.new('L', (1, side))
			for row in range(side):
				line.putpixel((0, row), round(mix(rows.getpixel((0, min(639, max(0, round((cy - 26) * 3.2 - GO / 2 + (row + .5) * GO / side))))), 255, open_)))
			out['settings/%s_go%d.png' % (k, i + 1)] = coloured(ImageChops.multiply(alpha, line.resize((side, side), Image.NEAREST)), L)
	return out
