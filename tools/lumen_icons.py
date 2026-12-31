"""Lumen's icons: a dark tile, shapes in two greys, one part lit (approved by the user on 2026-12-29). Each in the skin's three corners, and Round's on
two tiles: a circle for rows that end in a half-circle, a rounded square for tall rows and cards. make_textures.py saves them; which place has which tile
is said there. Every shape is written with sharp corners and gets the level's own: fil() for outlines, bend() for lines, disc() for what is round only
because of the style, orb() for what is round by nature (a sun, a globe, a lens): in Round only, nothing is a circle in the other two. Grid: 200 x 200, drawings fill 28..172 x 40..184 (view 0 12 200 200)."""
import math
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, LineString, Point, box as _box
from shapely.ops import unary_union, substring
from shapely import affinity, minimum_bounding_circle
L, NEAR, FAR = '#EADBC0', '#5E5E6A', '#43434D'
LEVELS = ('round', 'soft', 'square')
K = 'round'
def by(round_, soft, square): return {'round': round_, 'soft': soft, 'square': square}[K]

def fil(g, t, most=26):
	"""g with the level's corners. t: how thick it is where it is thinnest."""
	r = by(min(most, t * .495), min(9, t * .27), 0)
	if not r: return g
	g = g.buffer(r * .5, join_style='mitre').buffer(-r * .5, quad_segs=12)
	return g.buffer(-r, join_style='mitre').buffer(r, quad_segs=16)
def box(x, y, w, h, most=26): return fil(_box(x, y, x + w, y + h), min(w, h), most)
def poly(*pts, t=40, most=22): return fil(Polygon(pts), t, most)
def orb(x, y, r): return Point(x, y).buffer(r, quad_segs=32)
def disc(x, y, r):
	a = r * .93
	return orb(x, y, r) if K == 'round' else sq(x, y, a)
def sq(x, y, a): return box(x - a, y - a, 2 * a, 2 * a)
def frame(x, y, a, w): return sq(x, y, a + w / 2).difference(fil(_box(x - a + w/2, y - a + w/2, x + a - w/2, y + a - w/2), a * .6, 5))
def squircle(x, y, a, r):
	pts = []
	for sx, sy, a0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
		for i in range(17):
			t = math.radians(a0 + 90 * i / 16); c_, s_ = math.cos(t), math.sin(t)
			pts.append((x + sx * (a - r) + r * math.copysign(abs(c_) ** .62, c_), y + sy * (a - r) + r * math.copysign(abs(s_) ** .62, s_)))
	return Polygon(pts)
def bend(pts, r):
	"""A line's own corners, r at most (round); soft less, square none."""
	r = by(r, min(r * .4, 14), 0)
	if not r: return pts
	out = [pts[0]]
	for a, b, c_ in zip(pts, pts[1:], pts[2:]):
		la, lc = math.dist(a, b), math.dist(b, c_)
		ang = math.acos(max(-1, min(1, ((a[0]-b[0])*(c_[0]-b[0]) + (a[1]-b[1])*(c_[1]-b[1])) / la / lc)))
		d = min(r / math.tan(ang / 2), la * .499, lc * .499) if ang < 3.1 else 0
		if d < .01: out.append(b); continue
		rr = d * math.tan(ang / 2)
		p0, p1 = [(b[0] + (q[0]-b[0]) * d / l, b[1] + (q[1]-b[1]) * d / l) for q, l in ((a, la), (c_, lc))]
		m = ((p0[0]+p1[0])/2, (p0[1]+p1[1])/2); dm = math.dist(m, b); dc = math.hypot(d, rr)
		c0 = (b[0] + (m[0]-b[0]) * dc / dm, b[1] + (m[1]-b[1]) * dc / dm)
		a0 = math.atan2(p0[1]-c0[1], p0[0]-c0[0]); a1 = math.atan2(p1[1]-c0[1], p1[0]-c0[0])
		da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
		out += [(c0[0] + rr * math.cos(a0 + da * i / 14), c0[1] + rr * math.sin(a0 + da * i / 14)) for i in range(15)]
	return out + [pts[-1]]
def line(*pts, w=16, r=0, flat=False): return fil(LineString(bend(list(pts), r)).buffer(w / 2, cap_style='flat' if flat else 'square', join_style='mitre'), w)
def arc(x, y, r, a0, a1, w): return fil(LineString([(x + r * math.cos(math.radians(a0 + (a1 - a0) * i / 40)), y + r * math.sin(math.radians(a0 + (a1 - a0) * i / 40))) for i in range(41)]).buffer(w / 2, cap_style='flat' if K == 'square' else 'square', join_style='mitre'), w)
def loop(x, y, h, f0, f1, w):
	"""Part of a way round, from f0 to f1 (0: the top's middle, 1: there again): a circle, a soft square, a square."""
	h *= by(1, .94, .92); r = by(h, 24, 0)
	pts = bend([(x, y-h), (x+h, y-h), (x+h, y+h), (x-h, y+h), (x-h, y-h), (x, y-h)], r / by(1, .4, 1) if r else 0) if K != 'soft' else None
	if K == 'round': pts = [(x + h * math.sin(2*math.pi*i/160), y - h * math.cos(2*math.pi*i/160)) for i in range(161)]
	if K == 'soft':
		q = list(squircle(x, y, h, 13).exterior.coords)[:-1]
		pts = [(x, y - h)] + q + [(x, y - h)]
	full = LineString(pts + pts[1:])
	g = substring(full, f0 * full.length / 2, f1 * full.length / 2)
	return fil(g.buffer(w / 2, cap_style='flat', join_style='mitre'), w)
def ring(x, y, r, w): return orb(x, y, r + w / 2).difference(orb(x, y, r - w / 2))
def tri(x, y, k):
	g = Polygon([(-20, -34), (36, 0), (-20, 34)])
	g = affinity.scale(g, *[by(1.1, 1.04, 1)] * 2, origin=(-1, 0))
	return centred(affinity.scale(fil(g, by(24, 26, 1)), k, k, origin=(0, 0)), x, y)
def centred(g, x, y):
	"""A play sign in the middle of what is around it. In a circle its three corners are equally far from the edge. In a square that would look too far to the
	right: halfway between its weight and its box."""
	if K == 'round': c_ = minimum_bounding_circle(g).centroid.x
	else: c_ = (g.centroid.x + (g.bounds[0] + g.bounds[2]) / 2) / 2
	return affinity.translate(g, x - c_, y)

class D:
	"""A drawing: shapes over one another. gap: how much of what is under a shape goes, around it."""
	def __init__(self): self.on = []
	def add(self, g, col, gap=0):
		if gap: self.cut(g.buffer(gap, join_style=by('round', 'round', 'mitre')))
		self.on.append((g, col)); return self
	def cut(self, g, last=False):
		self.on = [(a.difference(g) if not last or i == len(self.on) - 1 else a, c) for i, (a, c) in enumerate(self.on)]; return self
	def inside(self, g): self.on = [(a.intersection(g), c) for a, c in self.on]; return self
	def badge(self, *signs):
		self.add(disc(136, 148, 36), L, 8)
		return self.cut(unary_union(signs), last=True)
def cross(x, y, a, w): return unary_union([line((x-a, y-a), (x+a, y+a), w=w), line((x+a, y-a), (x-a, y+a), w=w)])
def plus(x=136, y=148, a=15, w=11): return unary_union([line((x-a, y), (x+a, y), w=w), line((x, y-a), (x, y+a), w=w)])
def tick(x, y, k, w): return line((x-16*k, y+1*k), (x-5*k, y+12*k), (x+16*k, y-11*k), w=w)
def arrow(x, y0, y1, a, w):
	"""From y0 to its point at y1."""
	s = 1 if y1 > y0 else -1
	return unary_union([line((x, y0), (x, y1 - s * w * .5), w=w), line((x-a, y1 - s*a), (x, y1), (x+a, y1 - s*a), w=w)])
def cap(x, y, a, turn):  # an arrow's head, pointing right, turned
	return affinity.rotate(poly((x-a*.7, y-a), (x+a*.9, y), (x-a*.7, y+a), t=a*.45), turn, origin=(x, y))

def lines(d, n=4):
	for y, w, c in ((48, 144, NEAR), (84, 110, FAR), (120, 76, FAR), (156, 56, FAR))[:n]: d.add(box(28, y, w, 18), c)
	return d
def sheet(d): return d.add(box(34, 40, 104, 144, 20), FAR).add(box(54, 64, 64, 13), NEAR).add(box(54, 91, 44, 13), NEAR)
def folder(d):
	whole = fil(Polygon([(28, 52), (80, 52), (98, 68), (172, 68), (172, 172), (28, 172)]), 40, 18)
	return d.add(whole.intersection(_box(0, 0, 200, 96)), FAR).add(whole.intersection(_box(0, 96, 200, 200)), NEAR)
def paper(d):
	whole = fil(Polygon([(42, 40), (108, 40), (158, 90), (158, 184), (42, 184)]), 50, 20)
	fold = fil(Polygon([(108, -160), (108, 90), (358, 90)]), 30, 10)
	return d.add(whole.difference(fold), NEAR).add(whole.intersection(fold), FAR)
def tray(d): return d.add(line((36, 140), (36, 178), (164, 178), (164, 140), w=16, r=26), NEAR)
def screen(d, h=108): return d.add(box(28, 44, 144, h, 22), FAR)
def hills(d, frame, *pts):
	return d.add(fil(Polygon(pts), 34, 7).intersection(frame), NEAR)

I = {}
def icon(f): I[f.__name__.rstrip('_')] = f; return f
def tail(name, f): I[name] = f

@icon
def film(d):
	d.add(box(28, 96, 144, 88, 20), NEAR)
	bar = affinity.rotate(box(28, 56, 146, 30, 10), -9, origin=(28, 88))
	for x in (58, 104, 150): bar = bar.difference(affinity.rotate(Polygon([(x, 50), (x+18, 50), (x+2, 92), (x-16, 92)]), -9, origin=(28, 88)))
	d.add(unary_union([fil(q, 14, 5) for q in getattr(bar, 'geoms', [bar]) if q.area > 60]), L)
@icon
def video(d):
	d.add(box(28, 48, 144, 128, 22).difference(_box(62, 0, 138, 200)), FAR).add(_box(62, 48, 138, 176), NEAR)
	d.cut(unary_union([box(x, y, 14, 16) for x in (38, 148) for y in (60, 88, 120, 148)])); d.add(tri(100, 112, .95), L)
@icon
def tv(d): screen(d).add(box(64, 168, 72, 14), NEAR).add((orb(100, 152, 46) if K == 'round' else box(58, 88, 84, 120)).intersection(_box(0, 0, 200, 152)), L)
@icon
def episode_new(d): screen(d).add(box(48, 64, 66, 14), NEAR).add(box(48, 92, 40, 14), NEAR).badge(plus())
@icon
def season(d):
	for y, c in ((40, FAR), (92, L), (144, FAR)): d.add(box(28, y, 56, 40, 13), c).add(box(98, y + 6, 74, 12), NEAR).add(box(98, y + 25, 44, 10), FAR)
@icon
def episodes(d):
	for x, y in ((28, 40), (106, 40), (28, 118)): d.add(box(x, y, 66, 66, 20), NEAR)
	d.add(box(106, 118, 66, 66, 20).difference(box(118, 130, 42, 42, 9)), L)
I['missing'] = episodes
@icon
def collection(d): d.add(box(76, 40, 96, 112, 20), FAR).add(box(54, 58, 92, 108, 20), NEAR, 6).add(box(28, 76, 92, 108, 20), L, 6)
@icon
def note(d):
	d.add(unary_union([_box(68, 60, by(84, 82, 82), 152), _box(156, 40, by(172, 170, 170), 136), poly((68, 54), (by(172, 170, 170), 35), (by(172, 170, 170), 63), (68, 82), t=24, most=8)]), NEAR)
	d.add(disc(144, 140, 28), NEAR).add(disc(56, 156, 28), L, by(0, 0, 0))
@icon
def disc_(d):
	if K != 'round':
		d.add(sq(100, 112, 70), FAR).cut(frame(100, 112, 55, 4)).cut(frame(100, 112, 42, 4)).add(sq(100, 112, 25), L).cut(_box(93, 105, 107, 119))
		return
	d.add(orb(100, 112, 72), FAR); d.cut(ring(100, 112, 54, 3)).cut(ring(100, 112, 41, 3)); d.add(orb(100, 112, 27), L).cut(disc(100, 112, 7))
@icon
def mic(d):
	d.add(line((52, 98), (52, 148), (148, 148), (148, 98), w=13, r=48, flat=False), NEAR).add(unary_union([_box(93.5, 146, 106.5, 176), box(63, 171, 74, 13)]), NEAR)
	d.add(box(74, 40, 52, 88), L)
@icon
def person(d):
	body = fil(_box(28, 128, 172, 300), 144, 56).intersection(_box(0, 0, 200, 184)) if K == 'round' else poly((52, 128), (148, 128), (172, 184), (28, 184), t=52)
	d.add(body, NEAR).add(disc(100, 78, 38), L)
@icon
def tag(d): a = by(8, 4, 0); d.add(poly((28, 40), (98, 40), (170 + a, 112 + a), (100 + a, 182 + a), (28, 110), t=50, most=20), NEAR).cut(disc(66, 78, 25)).add(disc(66, 78, 17), L)
@icon
def calendar(d):
	w = box(28, 52, 144, 132, 24); d.add(w.intersection(_box(0, 90, 200, 200)), FAR).add(w.intersection(_box(0, 0, 200, 90)), NEAR)
	for x in (58, 128): d.add(box(x, 38, 14, 28), NEAR)
	d.add(box(104, 122, 44, 40, 14), L).add(box(52, 122, 34, 15), NEAR).add(box(52, 147, 34, 15), NEAR)
@icon
def studio(d):
	d.add(box(36, 40, 76, 144, 16), NEAR).add(box(118, 86, 50, 98, 16), FAR)
	d.cut(unary_union([box(x, y, 20, 20, 7) for x in (49, 79) for y in (60, 92, 124)] + [box(133, y, 20, 18, 7) for y in (108, 138)]))
	for x in (49, 79): d.add(box(x, 92, 20, 20, 7), L)
@icon
def globe(d):
	if K != 'round':
		# a flag: a globe without its round outline is a wall of tiles
		d.add(box(36, 40, 16, 144), NEAR).add(fil(Polygon([(60, 46), (172, 46), (146, 85), (172, 124), (60, 124)]), 34), L).add(box(28, 172, 32, 12), NEAR)
		return
	o = orb(100, 112, 72); el = affinity.scale(orb(100, 112, 72), 34 / 72, 1)
	d.add(o, FAR); d.add(o.difference(el).intersection(_box(100, 0, 200, 112)), L)
	d.cut(unary_union([affinity.scale(orb(100, 112, 72), 38.5/72, 1).difference(affinity.scale(orb(100, 112, 72), 29.5/72, 1)), _box(0, 107.5, 200, 116.5), _box(95.5, 0, 104.5, 200)]))
	d.on = [(fil(g, 8) if K != 'square' else g, c) for g, c in d.on]
@icon
def playlist(d): lines(d).add(disc(137, 149, 35), L, 8).cut(tri(137, 149, .55), last=True)
@icon
def chart(d):
	for x, y, c in ((28, 128, FAR), (67, 92, NEAR), (105, 40, L), (144, 108, FAR)): d.add(box(x, y, 28, 184 - y), c)
@icon
def folder_(d):
	d.add(fil(Polygon([(28, 48), (80, 48), (98, 64), (172, 64), (172, 150), (28, 150)]), 40, 18), FAR).add(box(48, 82, 104, 60, 10), L).add(box(28, 106, 144, 72, 20), NEAR, 6)
@icon
def folder_up(d): folder(d).badge(arrow(136, 165, 132, 14, 11))
I['add'] = lambda d: folder(d).badge(plus())
@icon
def file(d): paper(d).add(box(66, 112, 68, 14), L).add(box(66, 142, 44, 14), FAR)
@icon
def zip_(d): paper(d).cut(unary_union([box(66 + 14 * (i % 2), 54 + 15 * i, 14, 11, 4) for i in range(5)])).add(box(64, 134, 32, 36, 11), L)
@icon
def picture(d):
	f = box(28, 48, 144, 128, 24); d.add(f, FAR).add(orb(128, 88, 20) if K == 'round' else sq(130, 86, 18), L); hills(d, f, (12, 190), (76, 106), (114, 152), (134, 130), (196, 190))
@icon
def poster(d): d.add(box(48, 40, 104, 144, 20), FAR).add(orb(100, 92, 26) if K == 'round' else sq(100, 92, 24), L).add(box(66, 138, 68, 14), NEAR).add(box(66, 160, 40, 11), NEAR)
@icon
def backdrop(d):
	f = box(28, 48, 144, 128, 24); d.add(f, L); hills(d, f, (4, 196), (80, 104), (116, 148), (136, 126), (200, 196))
@icon
def logo(d): d.add(box(28, 60, 144, 104, 24), FAR).add(box(50, 90, 100, 26), L).add(box(76, 132, 48, 12), NEAR)
@icon
def apps(d):
	for x, y, c in ((28, 40, NEAR), (106, 40, L), (28, 118, FAR), (106, 118, NEAR)): d.add(box(x, y, 66, 66, 20), c)
@icon
def code(d): d.add(line((64, 74), (32, 112), (64, 150), w=17), NEAR).add(line((136, 74), (168, 112), (136, 150), w=17), NEAR).add(line((112, 60), (88, 164), w=15), L)
@icon
def addon(d):
	a = by(8, 4, 0)
	d.add(poly((100, 38), (170, 75), (100, 112), (30, 75), t=30, most=9), L).add(poly((28, 86), (95, 121), (95, 187), (28, 152), t=30, most=9), NEAR).add(poly((172, 86), (105, 121), (105, 187), (172, 152), t=30, most=9), FAR)
@icon
def repo(d): d.add(box(28, 48, 144, 40, 14), FAR).add(fil(_box(38, 98, 162, 184), 60, 22), NEAR).add(box(74, 118, 52, 16), L)
@icon
def gamepad(d):
	for x, y, c in ((100, 65, NEAR), (53, 112, NEAR), (100, 159, NEAR), (147, 112, L)): d.add(disc(x, y, 25), c)
@icon
def font(d): d.add(unary_union([line((36, 172), (74, 58), (112, 172), w=16), _box(52, 128, 96, 143)]), NEAR).add(unary_union([ring(142, 146, 23, 14) if K == 'round' else loop(142, 146, 24, 0, 1, 14), box(158, 116, 14, 63)]), L, 6)
@icon
def look(d):
	for y in (67, 112, 157): d.add(box(28, y - 8, 144, 16), FAR)
	for x, y, r, c in ((67, 67, 19, NEAR), (129, 112, 27, L), (84, 157, 19, NEAR)): d.add(disc(x, y, r), c, 5)
@icon
def moon(d):
	if K != 'round':
		# in steps
		u = 18; rows_ = ((2, 5), (1, 4), (0, 3), (0, 3), (0, 4), (0, 5), (1, 8), (2, 6))
		m = unary_union([_box(28 + a*u, 40 + i*u, 28 + b*u, 58 + i*u) for i, (a, b) in enumerate(rows_)] + [_box(28 + 7*u, 40 + 5*u, 28 + 8*u, 40 + 6*u)])
		d.add(fil(m, 22), L).add(sq(140, 66, 12), NEAR).add(sq(114, 94, 7), FAR)
		return
	m = orb(98, 112, 72).difference(orb(136, 86, 60)); r = by(7, 3, 0)
	d.add(m.buffer(-r).buffer(r) if r else m, L).add(disc(140, 66, 10), NEAR).add(disc(164, 98, 7), FAR)
@icon
def wave(d):
	for x, h, c in ((28, 48, FAR), (59.5, 96, NEAR), (91, 144, L), (122.5, 84, NEAR), (154, 40, FAR)): d.add(box(x, 112 - h / 2, 18, h), c)
@icon
def speaker(d):
	d.add(poly((28, 82), (62, 82), (108, 42), (108, 182), (62, 142), (28, 142), t=40, most=12), NEAR)
	if K != 'round': d.add(line((126, 84), (142, 84), (142, 140), (126, 140), w=13, flat=True), L).add(line((126, 56), (166, 56), (166, 168), (126, 168), w=13, flat=True), FAR)
	else: d.add(arc(108, 112, 38, -44, 44, 14), L).add(arc(100, 112, 66, -46, 46, 14), FAR)
@icon
def subtitles(d): d.add(box(28, 48, 144, 128, 24), FAR).add(box(48, 116, 104, 16), L).add(box(66, 144, 68, 14), NEAR)
@icon
def weather(d):
	if K != 'round':
		d.add(sq(132, 78, 38), L).add(fil(unary_union([_box(28, 128, 172, 180), _box(58, 96, 122, 180)]), 50), NEAR, 7)
		return
	c = unary_union([orb(62, 146, 34), orb(98, 126, 42), orb(142, 144, 36), _box(62, 140, 142, 180)]) if K == 'round' else unary_union([orb(64, 140, 30), orb(98, 126, 42), orb(142, 142, 30), box(28, 142, 144, 38)])
	d.add(orb(128, 82, 42), L).add(c, NEAR, 7)
@icon
def star(d):
	p = [(100 + r * math.sin(math.pi * i / 5), 118 - r * math.cos(math.pi * i / 5)) for i in range(10) for r in ((84 if i % 2 == 0 else 38) * by(1.06, 1, .94),)]
	d.add(fil(Polygon(p), by(24, 18, 1), 11), L)
@icon
def drive(d): d.add(poly((48, 46), (152, 46), (172, 118), (28, 118), t=50, most=16), FAR).add(box(28, 126, 144, 54, 20), NEAR).add(disc(146, 153, 10), L).add(box(46, 148, 48, 10), FAR)
@icon
def usb(d): d.add(box(72, 40, 56, 48, 12), FAR).cut(unary_union([box(x, 56, 11, 14, 4) for x in (84, 105)])).add(box(56, 94, 88, 90, 24), NEAR).add(box(80, 118, 40, 13), L)
@icon
def network(d):
	d.add(unary_union([_box(93.5, 84, 106.5, 120), line((52, 150), (52, 118), (148, 118), (148, 150), w=13, r=18)]), FAR)
	d.add(box(74, 40, 52, 48, 17), L).add(box(28, 138, 50, 46, 17), NEAR).add(box(122, 138, 50, 46, 17), NEAR)
@icon
def guide(d):
	for x, y, w, c in ((28, 48, 40, NEAR), (76, 48, 96, FAR), (28, 94, 74, FAR), (110, 94, 62, L), (28, 140, 52, NEAR), (88, 140, 84, FAR)): d.add(box(x, y, w, 36, 12), c)
@icon
def record(d): d.add(disc(100, 112, 72).difference(disc(100, 112, 54)), FAR).add(disc(100, 112, 38), L)
@icon
def clock(d): d.add(disc(100, 112, 72), FAR).add(line((100, 72), (100, 114), (128, 132), w=15), L)
@icon
def length(d):
	whole = disc(100, 112, 72).difference(disc(100, 112, 30)); w = Polygon([(100, 112), (100, -100), (400, -100), (400, 285)])
	d.add(whole.difference(w), FAR).add(whole.intersection(w), L)
@icon
def info(d): d.add(disc(100, 112, 72), FAR).add(disc(100, 77, 11), L).add(box(90, 98, 20, 56), L)
@icon
def warning(d): d.add(poly((100, by(24, 32, 38)), (by(184, 178, 174), 182), (by(16, 22, 26), 182), t=by(44, 32, 1), most=20), FAR).add(box(91, 88, 18, 44), L).add(disc(100, 154, 11), L)
@icon
def error(d): d.add(disc(100, 112, 72), FAR).add(cross(100, 112, 24, 18), L)
@icon
def play(d): d.add(disc(100, 112, 72), FAR).add(tri(100, 112, 1.15), L)
@icon
def restart(d):
	d.add(loop(100, 114, 62, 0, .80, 15), NEAR).add(cap(98, by(52, 55.7, 57), 21, 180), NEAR).add(tri(100, 114, .82), L)
@icon
def watched(d): d.add(disc(100, 112, 72), L).cut(tick(100, 112, 1.9, 17))
@icon
def list_add(d): lines(d).badge(plus())
@icon
def list_in(d): lines(d).badge(tick(136, 148, .95, 11))
@icon
def download(d): tray(d).add(arrow(100, 50, 142, 34, 18), L)
@icon
def upload(d): tray(d).add(arrow(100, 134, 50, 34, 18), L)
@icon
def downloading(d): d.add(disc(100, 112, 72), FAR).add(arrow(100, 78, 148, 28, 17), L)
@icon
def auto(d): screen(d).add(box(64, 168, 72, 14), NEAR).add(arrow(100, 68, 126, 24, 17), L)
@icon
def stop(d): d.add(disc(100, 112, 72), FAR).add(box(74, 86, 52, 52, 14), L)
def lens(d, c, x=90, y=102, r=51, w=17, far=NEAR):
	k = (r + w / 2) * .707; return d.add(line((x + k + 6, y + k + 6), (166, 178), w=20), far).add(ring(x, y, r, w) if K == 'round' else frame(x, y, r * .95, w), c, 5)
@icon
def search(d): lens(d, L)
@icon
def search_off(d): lens(d, NEAR).add(cross(90, 102, 16, 15), L)
@icon
def sources(d):
	lines(d, 3); d.cut(orb(126, 134, 43) if K == 'round' else sq(126, 134, 41)); d.add(line((151, 159), (165, 174), w=16), L).add(ring(126, 134, 27, 14) if K == 'round' else frame(126, 134, 26, 14), L)
@icon
def scan(d): folder(d).cut(unary_union([orb(120, 134, 48) if K == 'round' else sq(120, 134, 45), line((146, 160), (166, 180), w=34)])).add(line((145, 159), (165, 180), w=17), L).add(ring(120, 134, 31, 15) if K == 'round' else frame(120, 134, 29, 15), L)
@icon
def refresh(d):
	d.add(loop(100, 112, 60, .78, 1.17, 16), NEAR).add(loop(100, 112, 60, .28, .67, 16), L)
	if K == 'round': d.add(cap(158, 84, 22, 62), NEAR).add(cap(42, 140, 22, 242), L)
	else: d.add(cap(by(0, 156.4, 155.2), 92, 22, 90), NEAR).add(cap(by(0, 43.6, 44.8), 132, 22, 270), L)
@icon
def similar(d): d.add(box(28, 62, 60, 100, 14), FAR).add(box(112, 62, 60, 100, 14), FAR).add(box(62, 46, 76, 132, 18), L, 8)
@icon
def pencil(d):
	r = lambda g: affinity.rotate(g, 45, origin=(100, 112))
	d.add(r(fil(_box(79, 24, 121, 50), 24, 12)), FAR).add(r(_box(79, 57, 121, 146)), NEAR).add(r(poly((79, 153), (121, 153), (100, by(204, 200, 196)), t=by(18, 18, 1))), L)
@icon
def unwatch(d): d.add(disc(100, 112, 72), FAR).add(line((96, 74), (96, 112), (72, 126), w=15), NEAR).badge(cross(136, 148, 12, 11))
@icon
def trash(d):
	d.add(unary_union([box(32, 58, 136, 18), fil(_box(76, 40, 124, 72), 40, 12).difference(_box(90, 53, 110, 58))]), L).add(poly((44, 87), (156, 87), (148, 184), (52, 184), t=40, most=18), NEAR)
	for x in (78, 110): d.add(box(x, 106, 12, 56), FAR)
@icon
def gauge(d):
	if K != 'round':
		d.add(line((37, 164), (37, 98), (75, 58), (125, 58), (163, 98), (163, 164), w=18, flat=True), FAR).add(line((100, 142), (130, 100), w=16), L).add(sq(100, 144, 18), NEAR, 5)
		return
	d.add(arc(100, 118, 64, 140, 400, 18), FAR).add(line((100, 132), (130, 90), w=16), L).add(disc(100, 132, 17), NEAR, 5)
@icon
def settings(d):
	if K != 'round':
		d.add(sq(100, 112, 33), L)
		for x, y in ((0, -1), (1, 0), (0, 1), (-1, 0)): d.add(box(100 + x*61 - (10 if x else 5.5), 112 + y*61 - (10 if y else 5.5), 20 if x else 11, 20 if y else 11), NEAR)
		for x, y in ((1, -1), (1, 1), (-1, 1), (-1, -1)): d.add(affinity.rotate(box(100 + x*59 - 10, 112 + y*59 - 5.5, 20, 11), 45 * x * y, origin=(100 + x*59, 112 + y*59)), NEAR)
		return
	d.add(orb(100, 112, 37), L)
	for i in range(12):
		a = math.pi * i / 6; d.add(line((100 + 57*math.cos(a), 112 + 57*math.sin(a)), (100 + 67*math.cos(a), 112 + 67*math.sin(a)), w=9), NEAR)
@icon
def filter_off(d): d.add(poly((24, 46), (176, 46), (116, 114), (116, 160), (80, 182), (80, 114), t=34, most=10), NEAR).badge(cross(136, 148, 12, 11))
@icon
def rows(d):
	for y, h, c in ((40, 32, FAR), (81, 62, L), (152, 32, FAR)):
		for i in range(3): d.add(box(28 + 51 * i, y, 42, h, 13), c)
@icon
def subs_get(d): d.add(box(28, 44, 144, 116, 24), FAR).add(box(48, 98, 72, 14), L).add(box(48, 126, 34, 14), NEAR).badge(arrow(136, 132, 165, 14, 11))
@icon
def identify(d):
	q = line((124, 143), (124, 128), (148, 128), (148, 145), (136, 145), (136, 156), w=10, r=10, flat=True) if K != 'round' else unary_union([arc(136, 139, 11, -170, 60, 11), line((136, 151), (136, 155), w=11)])
	sheet(d).badge(q, disc(136, 171, 6))
@icon
def again(d): sheet(d).badge(tick(136, 148, .95, 11))
@icon
def gone(d):
	z = ((138, 122), (112, 142), (86, 122), (60, 142), (34, 122)); a = fil(Polygon([(34, 40), (138, 40)] + list(z)), 40, 8)
	z = ((62, 126), (88, 146), (114, 126), (140, 146), (166, 126)); b = fil(Polygon(list(z) + [(166, 184), (62, 184)]), 40, 8)
	big = lambda g, w: g.intersection(fil(w, 60, 20)); d.add(big(a, _box(34, 40, 138, 200)), NEAR).add(big(b, _box(62, 60, 166, 184)), L, 7)
@icon
def space(d):
	d.add(box(34, 40, 132, 144, 24), FAR); o = orb(100, 100, 48) if K == 'round' else sq(100, 100, 45); w = Polygon([(100, 100), (100, 0), (300, 0), (300, 215)])
	d.add(o.difference(w), NEAR).add(o.intersection(w), L).cut(disc(100, 100, 13)).add(box(54, 160, 54, 10), NEAR).add(disc(144, 165, 7), L)
@icon
def shuffle(d):
	d.add(line((26, 146), (60, 146), (78, 126), w=16, r=12), NEAR).add(line((104, 96), (122, 78), (144, 78), w=16, r=12), NEAR).add(cap(163, 78, 24, 0), NEAR)
	d.add(line((26, 78), (60, 78), (122, 146), (144, 146), w=16, r=12), L, 7).add(cap(163, 146, 24, 0), L)
@icon
def next_(d): d.add(tri(46, 63, .62), L).add(box(80, 54, 92, 18), L).add(box(28, 102, 144, 18), NEAR).add(box(28, 150, 100, 18), FAR)
@icon
def move(d): d.add(arrow(68, 160, 62, 30, 17), NEAR).add(arrow(132, 64, 162, 30, 17), L)
@icon
def list_off(d): lines(d).badge(cross(136, 148, 12, 11))

def heart(x, y, k):
	"""A heart, as line_icons.py's: with bends, or cut straight for Square; Soft is between."""
	if K == 'round':  # icons/heart.svg: two circles, and a curve down to the point
		p = (0, .9), (0, .9), (-.956, .367), (-.956, -.322)
		half = [tuple((1-t)**3*a + 3*t*(1-t)**2*b + 3*t*t*(1-t)*c + t**3*d for a, b, c, d in zip(*p)) for t in (n/32 for n in range(33))]
		low = Polygon(half + [(0, -.6)] + [(-a, b) for a, b in half[:0:-1]])
		g = unary_union([low] + [Point(m * .4333, -.309).buffer(.5222, quad_segs=48) for m in (-1, 1)])
	else:
		half = [(0, .92), (-.99, -.07), (-.99, -.55), (-.65, -.87), (-.32, -.87), (0, -.55)]
		g = Polygon(half + [(-a, b) for a, b in half[-2:0:-1]])
	return fil(affinity.translate(affinity.scale(g, k, k, origin=(0, 0)), x, y), by(8, 12, 1), by(4, 10, 1))
@icon
def like(d): d.add(heart(100, 112, 70), L)
@icon
def unlike(d): d.add(heart(100, 112, 70), NEAR).badge(cross(136, 148, 12, 11))

ROOM = 74  # how far from the middle a drawing may reach in the round tile, whose radius is 100
def into_circle(d):
	"""The drawing as large as the round tile has room for, around the tile's middle. Compact ones don't grow to the edge: they would look larger than the others."""
	b = minimum_bounding_circle(unary_union([g for g, _ in d.on])); r = math.sqrt(b.area / math.pi); k = min(ROOM / r, .92); c_ = b.centroid
	d.on = [(affinity.translate(affinity.scale(g, k, k, origin=(c_.x, c_.y)), 100 - c_.x, 112 - c_.y), col) for g, col in d.on]


TILE = (0x26, 0x26, 0x2D), (0x15, 0x15, 0x19)  # its colour at the top and at the bottom


def rgb(colour):
	return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def picture(name, level, circle, size, fine=8, whole=False):
	"""One icon as an image. Drawn `fine` times larger, one number for each colour; then how much of a pixel each colour has.
	whole: its tile keeps its corners, as something else rounds them."""
	global K
	K = level
	d = D()
	I[name](d)
	if level == 'round' and circle:
		into_circle(d)
	tile = _box(0, 12, 200, 212) if whole or level == 'square' else squircle(100, 112, 100, 34) if level == 'soft' else orb(100, 112, 100) if circle else _box(56, 68, 144, 156).buffer(56, quad_segs=24)
	big = Image.new('L', (size * fine,) * 2, 0)
	k = size * fine / 200
	colours = []
	for shape, colour in [(tile, None), *d.on]:
		if colour not in colours:
			colours.append(colour)
		mask = Image.new('1', big.size, 0)
		pen = ImageDraw.Draw(mask)
		for part in getattr(shape, 'geoms', [shape]):
			if part.geom_type != 'Polygon' or part.is_empty:
				continue
			put = lambda ring, ink, pen=pen: pen.polygon([(x * k - .5, (y - 12) * k - .5) for x, y in ring.coords], fill=ink)
			if part.interiors:  # its holes let what is under it through
				own = Image.new('1', big.size, 0)
				put(part.exterior, 1, ImageDraw.Draw(own))
				for ring in part.interiors:
					put(ring, 0, ImageDraw.Draw(own))
				mask.paste(1, mask=own)
			else:
				put(part.exterior, 1)
		big.paste(colours.index(colour) + 1, mask=mask)
	ink = np.asarray(big).reshape(size, fine, size, fine)
	total, alpha = np.zeros((size, size, 3)), np.zeros((size, size))
	down = np.linspace(0, 1, size)[:, None]
	for i, colour in enumerate(colours, 1):
		share = (ink == i).mean((1, 3))
		of = np.stack([np.broadcast_to(a + (b - a) * down, share.shape) for a, b in zip(*TILE)], -1) if colour is None else np.array(rgb(colour), float)
		total += share[..., None] * of
		alpha += share
	total /= np.maximum(alpha, 1e-6)[..., None]
	return Image.fromarray(np.dstack([total, alpha * 255]).round().astype('uint8'), 'RGBA')
