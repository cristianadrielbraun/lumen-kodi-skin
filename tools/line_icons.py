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
_F = '<rect x="3.75" y="3.75" width="16.5" height="16.5" rx="2"/>'
_V = '<path d="M11 5L6.5 9H4a1 1 0 0 0-1 1v4a1 1 0 0 0 1 1h2.5L11 19z"/>'
_T = '<path d="M8.3 11.900l1.3-.9v5.300"/><rect stroke-width="1.6" x="12.600" y="11" width="3.2" height="5.300" rx="1.8"/>'
_R = 'M17 2.5l3 3-3 3M4 11.5v-4a2 2 0 0 1 2-2h14M7 21.5l-3-3 3-3M20 12.5v4a2 2 0 0 1-2 2H4'
_HEART = 'M12 20.3L3.3 11.6V7.2L6.3 4.2H9.2L12 7L14.8 4.2H17.7L20.7 7.2V11.6z'
# Soft and Square: the ones with a circle or a long bend in the file are drawn without (an arc here is a corner, at the level's radius)
OWN = {
	'search': '<rect x="3.5" y="3.5" width="12.5" height="12.5" rx="2"/><path d="M16 16l4.2 4.2"/>',
	'info': _F + '<path d="M12 11.2v4.8"/><path d="M12 7.8h.01" stroke-width="2.1"/>',
	'plus': _F + '<path d="M12 8.2v7.6M8.2 12h7.6"/>',
	'clock': _F + '<path d="M12 7.5v4.8l3 1.75"/>',
	'record': _F + '<rect x="9.4" y="9.4" width="5.2" height="5.2" rx="1.5" fill="#fff"/>',
	'reload': '<path d="M19.5 11v6.500a2 2 0 0 1-2 2H6.500a2 2 0 0 1-2-2V7.500a2 2 0 0 1 2-2H16M13 2.500l3 3-3 3"/>',
	'back10': '<path d="M9 5H18a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V9.500M11.500 2.500L9 5l2.500 2.500"/>' + _T,
	'fwd10': '<path d="M15 5H6a2 2 0 0 0-2 2V18a2 2 0 0 0 2 2H18a2 2 0 0 0 2-2V9.500M12.500 2.500L15 5l-2.500 2.500"/>' + _T,
	'power': '<path d="M12 3v8"/><path d="M16.500 5.500h1a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H6.500a2 2 0 0 1-2-2V7.500a2 2 0 0 1 2-2h1"/>',
	'restart': '<path d="M12.750 3v7"/><path d="M17.250 5.500h1a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H7.250a2 2 0 0 1-2-2V5.500M2.250 8.500l3-3 3 3"/>',
	'lock': '<rect x="4.5" y="10.5" width="15" height="10.5" rx="2"/><path d="M8 10.500V5.500a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v5M12 14.500v2.500"/>',
	'vol1': _V + '<path d="M14.800 9h1a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1h-1"/>',
	'vol2': _V + '<path d="M14.800 9h1a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1h-1M17 5.500h2.500a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H17"/>',
	'shuffle': '<path d="M3 6.500h4.250L16 17.500h5M3 17.500h4.250l2-2.500M14 9l2-2.500h5M18.500 4L21 6.500 18.500 9M18.500 15l2.500 2.500-2.500 2.500"/>',
	'repeat': '<path d="%s"/>' % _R, 'repeat1': '<path d="%s"/><path d="M11 10.600l1.200-.8v4.600"/>' % _R,
	'restart_kodi': '<path d="M9.500 20.500h-4a2 2 0 0 1-2-2v-13a2 2 0 0 1 2-2h4"/><path d="M9.500 7.500h8.500a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H9.500M12.750 11.250L9.500 14.500l3.250 3.250"/>',
	'heart': '<path d="%s"/>' % _HEART, 'heart_fill': '<path fill="#fff" d="%s"/>' % _HEART,
	'moon': '<path d="M10.300 3.300L5.700 5.900L3.400 10.300V14.600L6 18.700L10.200 20.700H14.600L18.700 18.300L20.700 13.800L15.800 14.200L11.600 12.200L9.600 8.200z"/>',
}
OWN['speaker'] = OWN['vol2']
def geometry(name, level, stroke=None):
	text = open(os.path.join(H, name + '.svg')).read()
	if name == 'gear': text = re.sub(r'<circle[^>]*>', '<rect x="9.4" y="9.4" width="5.2" height="5.2" rx="1.5"/>', text)
	elif name in OWN: text = re.sub(r'(<svg[^>]*>).*(</svg>)', lambda m: m[1] + OWN[name] + m[2], text, flags=re.S)
	if stroke:
		text = text.replace('stroke-width="1.75"', 'stroke-width="%s"' % stroke, 1)
	draw.K = level; root = ET.fromstring(text); all_ = []
	get = lambda e, k, d=None: e.get(k, root.get(k, d))
	tips = [p for e in root if e.get('d') for ps, _, _ in parse(e.get('d')) for p in ps[1:-1]]
	def short(p, q, w):
		"""A line that ends in an arrow's tip stops inside it: its square end would stick out beside the tip."""
		return tuple(a + (b - a) * w / 2 / math.dist(p, q) for a, b in zip(p, q)) if math.dist(p, q) > w and any(math.dist(p, t) < .01 for t in tips) else p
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
			else: ps[0], ps[-1] = short(ps[0], ps[1], w), short(ps[-1], ps[-2], w); g = LineString(ps).buffer(w/2, cap_style='square', join_style='mitre', mitre_limit=2.5)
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
