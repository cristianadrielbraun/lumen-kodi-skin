"""The settings' drawings (setting_art.py ART, PAGES) for Soft and Square: no circle anywhere in them, and Home, Add-ons and Appearance for Round too (approved by the
user on 2026-12-29). Square: right angles only. Soft: every outward corner is the theme's own, a squircle (make_textures.py rrect) of 12 screen pixels,
10.9 here (a poster's 200 units are 220 px), or half of the side where that is shorter. Each fills 28..172 x 40..184 of its poster, 200 x 300."""
import math
import lumen_icons as draw
from lumen_icons import _box, D, unary_union, affinity, Polygon, LineString
L, G1, G2, G3 = '#EADBC0', '#4A4A54', '#3A3A42', '#2C2C33'  # setting_art.py's
SOFT = 12 * 200 / 220
A = {}
def art(f): A[f.__name__] = f; return f
def C(g):
	"""g with the level's corners: the outward ones of its outline, and of its holes (a hole's own corners)."""
	if draw.K == 'square': return g
	def ring(co):
		p = Polygon(co).simplify(1e-6); q = list(p.exterior.coords)[:-1]
		if not p.exterior.is_ccw: q.reverse()
		out = []
		for a, b, c in zip(q[-1:] + q[:-1], q, q[1:] + q[:1]):
			la, lc = math.dist(a, b), math.dist(b, c)
			if (b[0]-a[0])*(c[1]-b[1]) - (b[1]-a[1])*(c[0]-b[0]) <= 1e-9: out.append(b); continue
			r = min(SOFT, la / 2, lc / 2); u = ((a[0]-b[0])/la, (a[1]-b[1])/la); v = ((c[0]-b[0])/lc, (c[1]-b[1])/lc)
			for i in range(17):
				t_ = math.pi / 2 * i / 16  # from the side of a to the side of c
				out.append((b[0] + u[0]*r*e2(t_) + v[0]*r*e1(t_), b[1] + u[1]*r*e2(t_) + v[1]*r*e1(t_)))
		return out
	e1 = lambda t_: 1 - abs(math.cos(t_)) ** .5
	e2 = lambda t_: 1 - abs(math.sin(t_)) ** .5
	parts = [Polygon(ring(p.exterior.coords), [ring(h.coords) for h in p.interiors]) for p in getattr(g, 'geoms', [g])]
	return unary_union([p.buffer(0) for p in parts])
def box(x, y, w, h): return C(_box(x, y, x + w, y + h))
def sq(x, y, a): return box(x - a, y - a, 2 * a, 2 * a)
def poly(*pts): return C(Polygon(pts))
def line(*pts, w): return C(LineString(pts).buffer(w / 2, cap_style='flat', join_style='mitre'))
def tri(x, y, k): return draw.centred(poly((-22*k, -34*k), (34*k, 0), (-22*k, 34*k)), x, y)
@art
def general(d):
	for i in range(8):
		s, c = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)][i]
		if s and c: d.add(affinity.rotate(box(100 + s*60 - 11, 112 + c*60 - 6, 22, 12), 45 if s == c else -45, origin=(100 + s*60, 112 + c*60)), G1)
		else: d.add(box(100 + s*61 - (11 if s else 6), 112 + c*61 - (11 if c else 6), 22 if s else 12, 22 if c else 12), G1)
	d.add(sq(100, 112, 34), L)
@art
def playback(d):
	a, w = 72, 16; h = a - w/2; X, Y = 100, 112
	d.add(C(_box(X-a, Y-a, X+a, Y+a)).difference(_box(X-a+w, Y-a+w, X+a-w, Y+a-w)), G3)
	lit = line((X, Y-h), (X+h, Y-h), (X+h, Y+h), (X-h, Y+h), (X-h, Y+14), w=w)
	d.cut(_box(X-4, 0, 300, Y-a+w+.1)).cut(_box(X-a-1, Y+10, X-a+w+.1, 300)).cut(_box(X+a-w-.1, 0, 300, 300)).cut(_box(0, Y+a-w-.1, 300, 300)).add(lit, L)
	d.add(line((84, 82), (114, 112), (84, 142), w=16), G1)
@art
def subtitles(d): d.add(box(28, 40, 144, 84), L).add(box(28, 132, 144, 20), G1).add(box(54, 164, 92, 20), G2)
@art
def downloads(d):
	for x, y in ((94, 40), (62, 50), (126, 50)): d.add(box(x, y, 12, 22), G3)
	d.add(sq(100, 113, 33), L).add(line((35, 142), (35, 177), (165, 177), (165, 142), w=14), G1)
@art
def player(d): d.add(sq(100, 112, 72).difference(tri(100, 112, 1.25)), L)
@art
def media(d):
	d.add(box(84, 40, 88, 88), L)
	for x, y, c in ((28, 78, G1), (58, 91, G2), (88, 104, G3)): d.cut(C(_box(x-4, y-4, x+59, y+84))).add(box(x, y, 55, 80), c)
@art
def interface(d):
	for y in (51, 104, 157): d.add(box(28, y, 144, 16), G2)
	for x, y, r, c in ((67, 59, 18, G1), (129, 112, 25, L), (84, 165, 18, G1)): d.cut(sq(x, y, r + 5)).add(sq(x, y, r), c)
@art
def system(d):
	for t in (74, 100, 126):
		d.add(box(t - 6, 38, 12, 150), G1).add(box(25, t + 7, 150, 12), G1)
	d.cut(sq(100, 113, 59)).add(sq(100, 113, 53), G3).add(sq(100, 113, 28), L)
@art
def services(d):
	for q, c in ((50, G1), (84, G2), (118, G3)): d.add(line((46 + q, 42), (46 + q, 60 + q), (28, 60 + q), w=15), c)
	d.add(box(28, 42, 40, 40), L)
@art
def tv(d): d.add(box(28, 40, 144, 115), G3).add(C(_box(56, 96, 144, 200)).intersection(_box(0, 0, 200, 155)), L).add(box(67, 173, 66, 11), G1)
@art
def games(d):
	for x, y, c in ((100, 65, G2), (53, 112, G2), (100, 159, G2), (147, 112, L)): d.add(sq(x, y, 23), c)
# Home and Add-ons were both walls of tiles. The user chose these (2026-12-29): a house with a lit window, and tiles of several sizes with a large lit one.
# They are drawn for Round too, where the lit part is a circle; it is a square in the other two
ROUND = {'home', 'addons', 'appearance'}
def piece(g, t_, most): return draw.fil(g, t_, most) if draw.K == 'round' else C(g)
def dot(x, y, a):
	"""a circle in Round; the others' square is a little smaller, to look as large."""
	return draw.orb(x, y, a) if draw.K == 'round' else sq(x, y, a * .92)
def hole(x, y, a): return draw.orb(x, y, a) if draw.K == 'round' else C(_box(x - a*.92, y - a*.92, x + a*.92, y + a*.92))
@art
def addons(d):
	# one large, and smaller ones that join it
	d.add(piece(_box(28, 40, 116, 128), 88, 18), G2).add(piece(_box(28, 138, 74, 184), 46, 11), G3).add(piece(_box(126, 40, 172, 86), 46, 11), G1)
	d.cut(hole(130, 142, 52)).add(dot(172 - 42*(1 if draw.K == 'round' else .92), 184 - 42*(1 if draw.K == 'round' else .92), 42), L)
@art
def home(d):
	d.add(piece(Polygon([(100, {'round': 34, 'soft': 38}.get(draw.K, 40)), (172, 82), (172, 184), (28, 184), (28, 82)]), 100, 14), G1).cut(hole(100, 101, 36)).add(dot(100, 101, 29), L)  # the window is high, as the drawing fades out towards the bottom on its page; G1, as the focused card's light is right behind the roof
@art
def appearance(d):
	# a fan of colour samples, a lit spot on the front one (chosen by the user on 2026-12-29; it was half light, half dark, much like System information)
	w = 60; at = (28 + w/2, 184 - w/2)
	for a, y, c in ((90, 40, G3), (45, 26, G2)):
		g = affinity.rotate(piece(_box(28, y, 28 + w, 184), w, 16), a, origin=at)
		d.cut(g.buffer(7, join_style='round' if draw.K == 'round' else 'mitre')).add(g, c)
	d.cut(_box(0, 0, 28 + w + 7, 300)).add(piece(_box(28, 40, 28 + w, 184), w, 16), G1)
	at = at[0], 40 + w/2  # the pin would be at the bottom, where the drawing fades out on its page
	d.cut(hole(*at, 27)).add(dot(*at, 20), L)
FILES = 160, 112  # the folder's right side, and how far down the sheet behind it goes: it shows past the folder, as Round's sun does
@art
def files(d):
	FR, b = FILES
	d.add(box(92, 42, 80, b - 42), L)
	back = lambda e: C(Polygon([(28-e, 82-e), (76+e*.4, 82-e), (90+e*.4, 96-e), (FR+e, 96-e), (FR+e, 186+e), (28-e, 186+e)]))
	d.cut(back(6)).add(back(0), G2).add(back(0).intersection(_box(0, 124, 200, 200)), G3)
@art
def profiles(d):
	d.add(box(108, 40, 44, 44), G1).add(box(100, 118, 72, 54), G3)
	d.cut(C(_box(47, 46, 115, 114))).add(box(53, 52, 56, 56), L)
	d.cut(C(_box(22, 115, 140, 200))).add(box(28, 121, 106, 63), G2)
@art
def sysinfo(d): d.add(full(100, 112, 72, 1), G3).add(full(100, 112, 72, .36), L)
def full(x, y, a, k): return sq(x, y, a).intersection(_box(x + a - 2*a*k, y - a, x + a, y + a))
@art
def eventlog(d):
	for y, w, c in ((46, 90, G3), (79, 108, G2), (112, 97, G1), (145, 78, G2), (178, 100, G3)):
		h = 13 if y == 112 else 11
		d.add(box(64, y - h/2, w, h), c).add(sq(42, y, 13 if y == 112 else 5.5), L if y == 112 else c)
HILLS = lambda f, *p: C(Polygon(p)).intersection(f)
@art
def videos(d):
	d.add(box(28, 40, 144, 144), G3).cut(unary_union([box(40 + 21.4*i, y, 13, 10) for i in range(6) for y in (48, 166)]))
	f = box(40, 66, 120, 92); d.add(f, G2).add(box(100, 82, 42, 42), L).add(HILLS(f, (34, 164), (74, 112), (99, 143), (114, 126), (156, 175), (34, 175)), G1)
@art
def music(d):
	d.add(sq(100, 112, 68), G3)
	for a in (54, 42): d.add(sq(100, 112, a + 1.5).difference(sq(100, 112, a - 1.5)), G2)
	d.add(sq(100, 112, 25), L).cut(sq(100, 112, 5))
@art
def pictures(d):
	d.add(affinity.translate(affinity.rotate(box(30, 48, 112, 100), -9, origin=(90, 100)), 4.2, -1.8), G1)
	d.cut(C(_box(48, 72, 178, 190))); f = box(54, 78, 118, 106); d.add(f, G3).add(box(124, 94, 30, 30), L)
	d.add(HILLS(f, (48, 192), (90, 135), (116, 168), (130, 153), (174, 210), (48, 210)), G1)
@art
def playlist(d):
	for y, w, c in ((40, 144, G1), (72, 119, G2), (104, 76, G3), (136, 62, G3)): d.add(box(28, y, w, 14), c)
	d.cut(sq(137, 149, 42)).add(sq(137, 149, 35), L).cut(tri(137, 149, .58), last=True)
@art
def favourites(d):
	d.add(sq(100, 112, 68), G3).add(poly(*[(100 + r*math.sin(math.pi*i/5), 115 - r*math.cos(math.pi*i/5)) for i, r in ((i, (58, 26)[i % 2]) for i in range(10))]), L)

def shapes(name, level):
	draw.K = level; d = D(); A[name](d)
	x0, y0, x1, y1 = unary_union([g for g, _ in d.on]).bounds
	kx, ky = 144/(x1-x0), 144/(y1-y0)
	assert .96 < kx/ky < 1.04, (name, level, round(x1-x0, 1), round(y1-y0, 1))
	return [(affinity.affine_transform(g, [kx, 0, 0, ky, 28 - x0*kx, 40 - y0*ky]), c) for g, c in d.on if not g.is_empty]
def path(g):
	out = []
	for q in getattr(g, 'geoms', [g]):
		if q.geom_type != 'Polygon' or q.area < .4: continue
		for ring_ in (q.exterior, *q.interiors):
			out.append('M' + 'L'.join('%g %g' % (round(x, 2), round(y, 2)) for x, y in list(ring_.simplify(.02).coords)[:-1]) + 'Z')
	return ''.join(out)
def svg(name, level):
	return ''.join('<path fill="%s" fill-rule="evenodd" d="%s"/>' % (c, path(g)) for g, c in shapes(name, level))
def moon(k, level):
	"""A square of which k (0..1) is lit, from the right: setting_art.moons() for these two, in 132 x 132."""
	draw.K = level
	return ''.join('<path fill="%s" d="%s"/>' % (c, path(g)) for g, c in ((sq(66, 66, 64), '#26262C'), (full(66, 66, 64, k), L)) if not g.is_empty)
