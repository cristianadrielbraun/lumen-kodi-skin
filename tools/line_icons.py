"""The line icons (tools/icons, 24 x 24) for Soft and Square: outlined again from the files, with that level's bends and ends (approved by the user on
2026-12-29). Round is the file as it is. make_textures.py icon() draws them."""
import math
import os
import re
import xml.etree.ElementTree as ET
from shapely.geometry import LineString, Polygon, Point
from shapely.ops import unary_union
from shapely import affinity
from PIL import Image, ImageDraw
import lumen_icons as draw
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icons')

def arc_points(x0, y0, rx, ry, large, sweep, x1, y1):
	dx, dy = (x0 - x1) / 2, (y0 - y1) / 2; k = dx*dx/rx/rx + dy*dy/ry/ry
	if k > 1: rx *= math.sqrt(k); ry *= math.sqrt(k)
	q = max(0, (rx*rx*ry*ry - rx*rx*dy*dy - ry*ry*dx*dx) / (rx*rx*dy*dy + ry*ry*dx*dx))
	s = (-1 if large == sweep else 1) * math.sqrt(q); cx_, cy_ = s*rx*dy/ry, -s*ry*dx/rx
	cx, cy = cx_ + (x0+x1)/2, cy_ + (y0+y1)/2
	a0 = math.atan2((y0-cy)/ry, (x0-cx)/rx); a1 = math.atan2((y1-cy)/ry, (x1-cx)/rx)
	da = (a1 - a0) % (2*math.pi) if sweep else -((a0 - a1) % (2*math.pi))
	return cx, cy, rx, da, [(cx + rx*math.cos(a0 + da*i/32), cy + ry*math.sin(a0 + da*i/32)) for i in range(33)]
def parse(d):
	"""[(points, closed, {index of a corner: its radius})]: a small arc is a corner; the large ones are drawn."""
	tok = re.findall(r'[a-zA-Z]|-?(?:\d*\.\d+|\d+)(?:e-?\d+)?', d); i = 0; out = []; x = y = 0; cmd = ''
	def n():
		nonlocal i; v = float(tok[i]); i += 1; return v
	def flag():  # arc flags can be written together
		nonlocal i; v = tok[i]
		if len(v) > 1 and v[0] in '01': tok[i] = v[1:]; return int(v[0])
		i += 1; return int(float(v))
	pts, cor = [], {}
	def end(closed):
		if pts: out.append((list(pts), closed, dict(cor)))
		pts.clear(); cor.clear()
	last = None
	while i < len(tok):
		if tok[i].isalpha(): cmd = tok[i]; i += 1
		c, rel = cmd.upper(), cmd.islower(); ox, oy = (x, y) if rel else (0, 0)
		if c == 'Z': sx, sy = pts[0]; end(True); x, y = sx, sy; last = None; continue
		if c == 'M': end(False); x, y = ox + n(), oy + n(); pts.append((x, y)); cmd = 'l' if rel else 'L'; continue
		if not pts: pts.append((x, y))
		if c == 'L': x, y = ox + n(), oy + n(); pts.append((x, y))
		elif c == 'H': x = ox + n(); pts.append((x, y))
		elif c == 'V': y = oy + n(); pts.append((x, y))
		elif c == 'C' or c == 'S':
			a = (ox + n(), oy + n()) if c == 'C' else (2*x - last[0], 2*y - last[1]); b = (ox + n(), oy + n()); e = (ox + n(), oy + n())
			pts += [tuple((1-t)**3*p + 3*(1-t)**2*t*q + 3*(1-t)*t*t*r_ + t**3*s for p, q, r_, s in zip((x, y), a, b, e)) for t in (k/24 for k in range(1, 25))]; x, y = e; last = b
		elif c == 'A':
			rx, ry, _, la, sw = n(), n(), n(), flag(), flag(); x1, y1 = ox + n(), oy + n()
			cx, cy, r, da, ps = arc_points(x, y, rx, ry, la, sw, x1, y1); m = ((x+x1)/2, (y+y1)/2); dd = (m[0]-cx)**2 + (m[1]-cy)**2
			if r <= 2.7 and abs(da) < 2.5:
				pts[-1:] = [pts[-1]]; k = r*r/dd; cor[len(pts)] = r; pts.append((cx + (m[0]-cx)*k, cy + (m[1]-cy)*k)); pts.append((x1, y1))
			else: pts += ps[1:]
			x, y = x1, y1
	end(False); return out
def fillet(pts, closed, cor):
	"""The corners again, at the level's radius."""
	if draw.K == 'square': return pts
	out = []
	for i, b in enumerate(pts):
		if i not in cor: out.append(b); continue
		r = cor[i] * .42; a, c = pts[i-1], pts[(i+1) % len(pts)]; f = .42
		p, q = [tuple(bb + (v - bb) * f for bb, v in zip(b, e)) for e in (a, c)]
		out += [tuple((1-t)**2*u + 2*t*(1-t)*v + t*t*w for u, v, w in zip(p, b, q)) for t in (k/8 for k in range(9))]
	return out
def geometry(name, level, stroke=None):
	text = open(os.path.join(H, name + '.svg')).read()
	if stroke:
		text = text.replace('stroke-width="1.75"', 'stroke-width="%s"' % stroke, 1)
	draw.K = level; root = ET.fromstring(text); all_ = []
	get = lambda e, k, d=None: e.get(k, root.get(k, d))
	for e in root:
		t = e.tag.split('}')[1]; w = float(get(e, 'stroke-width', 1.75)); w *= .8 if name.endswith('10') and w == 1.6 else 1; fill = get(e, 'fill', 'none') != 'none'; f = lambda k: float(e.get(k, 0))
		if t == 'circle': subs = None; o = Point(f('cx'), f('cy')); g = o.buffer(f('r') + w/2, quad_segs=32) if fill else o.buffer(f('r') + w/2, quad_segs=32).difference(o.buffer(f('r') - w/2, quad_segs=32)); all_.append(g); continue
		if t == 'ellipse':
			p = [(f('cx') + f('rx')*math.cos(a), f('cy') + f('ry')*math.sin(a)) for a in (2*math.pi*k/96 for k in range(97))]; all_.append(LineString(p).buffer(w/2)); continue
		if t == 'rect':
			x, y, X, Y, r = f('x'), f('y'), f('x') + f('width'), f('y') + f('height'), f('rx')
			q = draw._box(x - w/2, y - w/2, X + w/2, Y + w/2); s = 0 if level == 'square' else min(1.1, r * .42 + .35)
			g = q.buffer(-s).buffer(s, quad_segs=10) if s else q
			if not fill:
				h = draw._box(x + w/2, y + w/2, X - w/2, Y - w/2); s2 = s * .45; g = g.difference(h.buffer(-s2).buffer(s2, quad_segs=10) if s2 and h.area > 1 else h)
			all_.append(g); continue
		for pts, closed, cor in parse(e.get('d')):
			ps = fillet(pts, closed, cor); ps = [p for k, p in enumerate(ps) if k == 0 or math.dist(p, ps[k-1]) > 1e-6]
			if closed: base = Polygon(ps); g = base.buffer(w/2, join_style='mitre', mitre_limit=2.2); g = g if fill else g.difference(base.buffer(-w/2, join_style='mitre'))
			elif fill and len(ps) > 3: g = Polygon(ps).buffer(w/2, join_style='mitre')
			else: g = LineString(ps).buffer(w/2, cap_style='square', join_style='mitre', mitre_limit=2.5)
			if level == 'soft': r = min(.5, w * .28); g = g.buffer(-r, join_style='mitre').buffer(r, quad_segs=8)
			all_.append(g)
	whole = unary_union(all_)
	if name in ('play', 'prev', 'next', 'skip'): k = draw.by(1, .97, .92); whole = affinity.scale(whole, k, k, origin='center')  # sharp points reach further
	return whole


def alpha(name, level, size, stroke=None, fine=8):
	"""How much of each pixel the icon covers, size x size."""
	big = Image.new('L', (size * fine,) * 2, 0)
	k = size * fine / 24
	for part in getattr(geometry(name, level, stroke), 'geoms', None) or [geometry(name, level, stroke)]:
		own = Image.new('1', big.size, 0)
		pen = ImageDraw.Draw(own)
		for i, ring in enumerate((part.exterior, *part.interiors)):
			pen.polygon([(x * k - .5, y * k - .5) for x, y in ring.coords], fill=int(i == 0))
		big.paste(255, mask=own)
	return big.reduce(fine)
