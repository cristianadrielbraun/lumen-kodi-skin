"""Generates skin.lumen/media/lumen/*.png. Run: python3 tools/make_textures.py"""
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), '..', 'skin.lumen', 'media', 'lumen')
SS = 4  # supersampling for smooth edges
GLASS = (686, 30, 634, 84)  # x, y, w, h of the glass bar behind the tabs (keep in sync with build_home.py)
GLASS_WIDE = (110, 30, 1210, 84)  # same bar, grown left to hold the open search field


def save(img, name):
	img.save(os.path.join(OUT, name), optimize=True)


def rounded(w, h, r, fill=(255, 255, 255, 255)):
	big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
	ImageDraw.Draw(big).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), r * SS, fill=fill)
	return big.resize((w, h), Image.LANCZOS)


def shadow(w, h, r, pad, blur, alpha):
	img = Image.new('RGBA', (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
	img.paste(rounded(w, h, r, (0, 0, 0, alpha)), (pad, pad))
	return img.filter(ImageFilter.GaussianBlur(blur))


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


def ring(w, h, r, width):
	"""Focus ring: white outline of the given width, drawn at the very edge of a w x h image."""
	big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
	ImageDraw.Draw(big).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), r * SS, outline=(255, 255, 255, 255), width=width * SS)
	return big.resize((w, h), Image.LANCZOS)


def more_card(w, h):
	"""'See all' poster: dark card, circled arrow, label. Drawn by the plugin as a normal poster."""
	from PIL import ImageFont
	font = ImageFont.truetype(os.path.join(OUT, '..', '..', 'fonts', 'Inter-SemiBold.ttf'), 26)
	img = Image.new('RGBA', (w, h), (0x2B, 0x2B, 0x32, 255))
	big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	cx, cy, r = w // 2 * SS, (h // 2 - 22) * SS, 36 * SS
	d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, 255), width=4 * SS)
	d.line((cx - 16 * SS, cy, cx + 14 * SS, cy), fill=(255, 255, 255, 255), width=4 * SS)
	d.line((cx + 2 * SS, cy - 14 * SS, cx + 16 * SS, cy), fill=(255, 255, 255, 255), width=4 * SS)
	d.line((cx + 2 * SS, cy + 14 * SS, cx + 16 * SS, cy), fill=(255, 255, 255, 255), width=4 * SS)
	img.alpha_composite(big.resize((w, h), Image.LANCZOS))
	d = ImageDraw.Draw(img)
	d.text((w // 2, h // 2 + 52), 'See all', font=font, fill=(255, 255, 255, 230), anchor='mm')
	return img


def progress_steps(w, h, folder):
	"""Live progress bar for the Downloads tab: one image per 2 % (p0.png .. p100.png); the skin picks the file
	by a Home property, since Kodi's progress control can't read a window property as a number."""
	os.makedirs(os.path.join(OUT, folder), exist_ok=True)
	for pct in range(0, 101, 2):
		big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
		d = ImageDraw.Draw(big)
		d.rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), h * SS // 2, fill=(255, 255, 255, 64))
		fill = round(w * SS * pct / 100.0)
		if fill >= h * SS:
			d.rounded_rectangle((0, 0, fill - 1, h * SS - 1), h * SS // 2, fill=(59, 130, 246, 255))
		big.resize((w, h), Image.LANCZOS).save(os.path.join(OUT, folder, 'p%d.png' % pct))


def spinner(size, spokes=12):
	"""Activity indicator: rounded spokes, the leading one opaque and the rest fading behind it (clockwise)."""
	import math
	big = Image.new('RGBA', (size * SS, size * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	c, r_in, r_out, w = size * SS / 2, size * SS * 0.24, size * SS * 0.46, size * SS * 0.085
	for i in range(spokes):
		a = math.radians(-90 - i * 360 / spokes)  # i = 0 at the top, then counter-clockwise: trailing behind
		alpha = int(255 * max(0.16, 1 - i / spokes))
		x1, y1 = c + r_in * math.cos(a), c + r_in * math.sin(a)
		x2, y2 = c + r_out * math.cos(a), c + r_out * math.sin(a)
		d.line((x1, y1, x2, y2), fill=(255, 255, 255, alpha), width=int(w))
		for x, y in ((x1, y1), (x2, y2)):
			d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=(255, 255, 255, alpha))
	return big.resize((size, size), Image.LANCZOS)


def badge_check(size):
	"""Watched badge: white disc with a dark check mark."""
	big = Image.new('RGBA', (size * SS, size * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	s = size * SS
	d.ellipse((0, 0, s - 1, s - 1), fill=(255, 255, 255, 240))
	d.line([(s * 0.28, s * 0.52), (s * 0.44, s * 0.67), (s * 0.73, s * 0.36)], fill=(0x14, 0x14, 0x18, 255), width=round(s * 0.1), joint='curve')
	return big.resize((size, size), Image.LANCZOS)


def icon_search(size, color):
	big = Image.new('RGBA', (size * SS, size * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	s = size * SS
	w = round(s * 0.09)
	d.ellipse((s * 0.2, s * 0.2, s * 0.62, s * 0.62), outline=color, width=w)
	d.line((s * 0.57, s * 0.57, s * 0.8, s * 0.8), fill=color, width=w)
	return big.resize((size, size), Image.LANCZOS)


def icon_download(size, color):
	"""The Home Downloads tab: arrow down into a tray, same stroke as the search icon."""
	big = Image.new('RGBA', (size * SS, size * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	s = size * SS
	w = round(s * 0.09)
	d.line((s * 0.5, s * 0.16, s * 0.5, s * 0.62), fill=color, width=w)
	d.line([(s * 0.3, s * 0.43), (s * 0.5, s * 0.63), (s * 0.7, s * 0.43)], fill=color, width=w, joint='curve')
	d.line([(s * 0.2, s * 0.62), (s * 0.2, s * 0.8), (s * 0.8, s * 0.8), (s * 0.8, s * 0.62)], fill=color, width=w, joint='curve')
	return big.resize((size, size), Image.LANCZOS)


def icon_dice(size, color):
	"""The Home Surprise tab: a die showing five, same stroke as the search and download icons."""
	big = Image.new('RGBA', (size * SS, size * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	s = size * SS
	w = round(s * 0.09)
	d.rounded_rectangle((s * 0.17, s * 0.17, s * 0.83, s * 0.83), radius=s * 0.16, outline=color, width=w)
	r = s * 0.056
	for cx, cy in ((0.36, 0.36), (0.64, 0.36), (0.5, 0.5), (0.36, 0.64), (0.64, 0.64)):
		d.ellipse((s * cx - r, s * cy - r, s * cx + r, s * cy + r), fill=color)
	return big.resize((size, size), Image.LANCZOS)


def icon_gear(size, color, bg=None):
	big = Image.new('RGBA', (size * SS, size * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	s = size * SS
	c = s / 2
	if bg:
		d.ellipse((0, 0, s - 1, s - 1), fill=bg)
	import math
	r_out, r_in, teeth = s * 0.30, s * 0.22, 8
	pts = []
	for i in range(teeth * 4):
		a = 2 * math.pi * i / (teeth * 4)
		r = r_out if (i % 4) in (0, 1) else r_in
		pts.append((c + r * math.cos(a), c + r * math.sin(a)))
	d.polygon(pts, fill=color)
	hole = s * 0.10
	d.ellipse((c - hole, c - hole, c + hole, c + hole), fill=bg or (0, 0, 0, 0))
	return big.resize((size, size), Image.LANCZOS)



def icon_lumen(size, color):
	"""Lumen's tile on Kodi's settings page: a small filled sun (light, as in the name), like Kodi's other tile icons."""
	import math
	big = Image.new('RGBA', (size * SS, size * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	s = size * SS
	c = s / 2
	w = s * 0.07  # ray width
	r = s * 0.20
	d.ellipse((c - r, c - r, c + r, c + r), fill=color)
	for i in range(8):
		a = 2 * math.pi * i / 8
		r1, r2 = s * 0.29, s * 0.42
		x1, y1, x2, y2 = c + r1 * math.cos(a), c + r1 * math.sin(a), c + r2 * math.cos(a), c + r2 * math.sin(a)
		d.line((x1, y1, x2, y2), fill=color, width=int(w))
		for x, y in ((x1, y1), (x2, y2)):  # round caps
			d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=color)
	return big.resize((size, size), Image.LANCZOS)

def osd_icon(kind, size=128):
	"""Player controls (VideoOSD): white glyph centred on a transparent square, drawn to sit inside a 64 px disc
	(the skin shows it at 64 x 64 over lumen/disc.png and tints it dark when focused)."""
	import math
	big = Image.new('RGBA', (size * SS, size * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	s = size * SS
	u = s / 128.0  # drawn on a 128 grid
	white = (255, 255, 255, 255)

	def tri(pts):
		# rounded triangle: the polygon plus a stroke along its edges (round joins soften the corners)
		pts = [(x * u, y * u) for x, y in pts]
		d.polygon(pts, fill=white)
		d.line(pts + [pts[0]], fill=white, width=round(7 * u), joint='curve')
		for x, y in pts:
			r = 3.5 * u
			d.ellipse((x - r, y - r, x + r, y + r), fill=white)

	def box(x0, y0, x1, y1, r):
		d.rounded_rectangle((x0 * u, y0 * u, x1 * u, y1 * u), r * u, fill=white)

	if kind == 'play':
		tri([(52, 42), (52, 86), (89, 64)])
	elif kind == 'pause':
		box(45, 42, 57, 86, 3)
		box(71, 42, 83, 86, 3)
	elif kind == 'stop':
		box(45, 45, 83, 83, 7)
	elif kind in ('prev', 'next'):
		tri([(84, 44), (84, 84), (54, 64)])
		box(42, 44, 50, 84, 3)
		if kind == 'next':
			big = big.transpose(Image.FLIP_LEFT_RIGHT)
	elif kind in ('back10', 'fwd10'):
		from PIL import ImageFont
		cx, cy, r, w = 64 * u, 66 * u, 30 * u, round(6.5 * u)
		# open circle, gap at the top left where the arrow head sits (drawn for 'back', mirrored for 'fwd')
		d.arc((cx - r, cy - r, cx + r, cy + r), -95, 215, fill=white, width=w)
		a = math.radians(-95)
		hx, hy = cx + r * math.cos(a), cy + r * math.sin(a)
		head = [(hx - 13 * u, hy), (hx + 3 * u, hy - 11 * u), (hx + 3 * u, hy + 11 * u)]
		d.polygon(head, fill=white)
		if kind == 'fwd10':
			big = big.transpose(Image.FLIP_LEFT_RIGHT)
			d = ImageDraw.Draw(big)
		font = ImageFont.truetype(os.path.join(OUT, '..', '..', 'fonts', 'Inter-Bold.ttf'), round(25 * u))
		d.text((cx, cy + 1 * u), '10', font=font, fill=white, anchor='mm')
	elif kind == 'record':
		d.ellipse((46 * u, 46 * u, 82 * u, 82 * u), fill=white)
	elif kind in ('subs', 'subsdl'):
		# a screen with two caption lines; 'subsdl' adds a small down arrow on a cut-out disc at the bottom right
		w = round(6 * u)
		d.rounded_rectangle((38 * u, 44 * u, 90 * u, 84 * u), 9 * u, outline=white, width=w)
		d.line((49 * u, 60 * u, 67 * u, 60 * u), fill=white, width=w)
		d.line((73 * u, 60 * u, 79 * u, 60 * u), fill=white, width=w)
		d.line((49 * u, 70 * u, 55 * u, 70 * u), fill=white, width=w)
		d.line((61 * u, 70 * u, 79 * u, 70 * u), fill=white, width=w)
		for x, y in ((49, 60), (67, 60), (73, 60), (79, 60), (49, 70), (55, 70), (61, 70), (79, 70)):  # round caps
			r = w / 2
			d.ellipse((x * u - r, y * u - r, x * u + r, y * u + r), fill=white)
		if kind == 'subsdl':
			cx, cy, r = 88 * u, 84 * u, 17 * u
			d.ellipse((cx - r - 5 * u, cy - r - 5 * u, cx + r + 5 * u, cy + r + 5 * u), fill=(0, 0, 0, 0))
			d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=white)
			clear = (0, 0, 0, 0)
			aw = round(4.5 * u)
			d.line((cx, cy - 9 * u, cx, cy + 7 * u), fill=clear, width=aw)
			d.line([(cx - 7 * u, cy + 1 * u), (cx, cy + 8 * u), (cx + 7 * u, cy + 1 * u)], fill=clear, width=aw, joint='curve')
	elif kind == 'audio':
		# sound bars of different heights, rounded
		w = 8
		for x, h in ((42, 16), (54, 34), (66, 44), (78, 26), (90, 12)):
			x0 = x - w / 2
			d.rounded_rectangle((x0 * u - 2 * u, (64 - h / 2) * u, (x0 + w) * u - 2 * u, (64 + h / 2) * u), w / 2 * u, fill=white)
	elif kind == 'info':
		w = round(6 * u)
		d.ellipse((38 * u, 38 * u, 90 * u, 90 * u), outline=white, width=w)
		d.ellipse((60.5 * u, 49 * u, 67.5 * u, 56 * u), fill=white)
		d.rounded_rectangle((61 * u, 61 * u, 67 * u, 79 * u), 3 * u, fill=white)
	elif kind == 'settings':
		r_out, r_in, teeth, c = 27 * u, 20 * u, 8, 64 * u
		pts = []
		for i in range(teeth * 4):
			a = 2 * math.pi * (i + 0.5) / (teeth * 4)
			r = r_out if (i % 4) in (0, 1) else r_in
			pts.append((c + r * math.cos(a), c + r * math.sin(a)))
		d.polygon(pts, fill=white)
		d.line(pts + [pts[0]], fill=white, width=round(3 * u), joint='curve')
		hole = 9 * u
		d.ellipse((c - hole, c - hole, c + hole, c + hole), fill=(0, 0, 0, 0))
	return big.resize((size, size), Image.LANCZOS)


def volume_icon(level, size=64):
	"""DialogVolumeBar: speaker with 0-2 waves, or crossed out when muted (level 'mute')."""
	big = Image.new('RGBA', (size * SS, size * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	s = size * SS
	white = (255, 255, 255, 255)
	w = round(s * 0.075)
	d.polygon([(s * 0.14, s * 0.39), (s * 0.27, s * 0.39), (s * 0.45, s * 0.22), (s * 0.45, s * 0.78), (s * 0.27, s * 0.61), (s * 0.14, s * 0.61)], fill=white)
	if level == 'mute':
		d.line((s * 0.58, s * 0.38, s * 0.82, s * 0.62), fill=white, width=w)
		d.line((s * 0.58, s * 0.62, s * 0.82, s * 0.38), fill=white, width=w)
	else:
		for i in range(level):
			r = s * (0.16 + 0.15 * i)
			c = s * 0.45
			d.arc((c - r, s / 2 - r, c + r, s / 2 + r), -50, 50, fill=white, width=w)
	return big.resize((size, size), Image.LANCZOS)


def nib(canvas, disc, shadow_alpha):
	"""Seek bar position dot: white disc with a soft shadow so it reads on bright pictures."""
	img = Image.new('RGBA', (canvas, canvas), (0, 0, 0, 0))
	o = (canvas - disc) // 2
	sh = Image.new('RGBA', (canvas, canvas), (0, 0, 0, 0))
	sh.paste(rounded(disc, disc, disc // 2, (0, 0, 0, shadow_alpha)), (o, o + 1))
	img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
	img.alpha_composite(rounded(disc, disc, disc // 2), (o, o))
	return img


if __name__ == '__main__':
	os.makedirs(OUT, exist_ok=True)
	save(Image.new('RGBA', (8, 8), (255, 255, 255, 255)), 'white.png')
	# Card masks match card sizes exactly so the corner radius is not stretched.
	save(rounded(220, 330, 16), 'mask_poster.png')
	save(rounded(400, 225, 16), 'mask_landscape.png')
	save(shadow(220, 330, 16, 40, 18, 170), 'shadow_poster.png')
	save(shadow(400, 225, 16, 40, 18, 170), 'shadow_landscape.png')
	# Rings sit 10 px outside the card (6 px gap + 4 px line); radius follows the card's.
	save(more_card(220, 330), 'more_poster.png')
	progress_steps(640, 10, 'prog')
	save(badge_check(36), 'badge_check.png')
	save(ring(240, 350, 26, 4), 'ring_poster.png')
	save(ring(420, 245, 26, 4), 'ring_landscape.png')
	# Kodi dialog buttons (9-slice, border="44"): a pill with 12 px of transparent padding all round, the room
	# Estuary's dialogbutton textures had (dialog button lists stack them with negative gaps)
	pad = Image.new('RGBA', (88, 88), (0, 0, 0, 0))
	pad.alpha_composite(rounded(64, 64, 32), (12, 12))
	save(pad, 'pill_pad.png')
	# list-row focus (9-slice, border="20"): small radius so short rows stay rounded rectangles, 4 px inset
	row = Image.new('RGBA', (48, 48), (0, 0, 0, 0))
	row.alpha_composite(rounded(40, 40, 14), (4, 4))
	save(row, 'row_focus.png')
	save(ring(240, 350, 0, 4), 'ring_poster_sq.png')  # lite mode: square cards, square ring
	save(ring(420, 245, 0, 4), 'ring_landscape_sq.png')
	save(rounded(64, 64, 32), 'pill.png')  # 9-slice with border="32"
	save(rounded(64, 64, 22), 'card22.png')  # source list rows, border="22"
	save(rounded(40, 40, 14), 'card14.png')  # quality tiles, border="14"
	save(rounded(80, 80, 30), 'card30.png')  # source panel, border="30"
	save(rounded(24, 24, 9), 'chip9.png')  # ES chip, border="9"
	save(ring(24, 24, 9, 2), 'chip9_ring.png')  # ES chip outline, border="9"
	save(rounded(34, 34, 17), 'disc34.png')  # cached mark
	# Top 10 number backing: the poster's bottom 140 px, darkening downwards, with the poster's rounded corners
	rank = gradient(220, 140, False, [(0, 0), (1, 215)])
	rank.putalpha(ImageChops.multiply(rank.getchannel('A'), rounded(220, 330, 16).getchannel('A').crop((0, 190, 220, 330))))
	save(rank, 'grad_rank.png')
	save(spinner(160), 'spinner.png')  # DialogBusy
	save(rounded(132, 132, 66), 'disc132.png')  # DialogBusy backing
	save(rounded(40, 40, 8), 'bar.png')  # progress bar, border="8"
	save(gradient(1400, 8, True, [(0, 235), (0.45, 170), (1, 0)]), 'grad_left.png')
	save(gradient(8, 700, False, [(0, 0), (0.55, 200), (1, 250)]), 'grad_bottom.png')
	save(gradient(8, 260, False, [(0, 170), (1, 0)]), 'grad_top.png')
	# Home backdrop (top right, 1440x810): its left and bottom edges fade into the page colour (tinted in the skin)
	white = lambda img: Image.merge('RGBA', (*(Image.new('L', img.size, 255),) * 3, img.getchannel('A')))
	save(white(gradient(420, 8, True, [(0, 255), (1, 0)])), 'fade_edge_l.png')
	save(white(gradient(8, 300, False, [(0, 0), (1, 255)])), 'fade_edge_b.png')
	# Top bar pill. Normal: pill-sized blurred backdrop (mask) + thin edge. Search open: solid grey pill
	# built from parts (9-slice body + left cap) so it can expand without squashing the round ends.
	gx, gy, gw, gh = GLASS
	save(rounded(gw, gh, gh // 2), 'bar_mask.png')
	# the same bar with 1 or 2 hidden tabs (Downloads / Surprise): cut from the left by one tab (76 px) each, on the
	# full-size canvas so the blurred slice drawn through it stays aligned with the backdrop behind
	for k in (1, 2):
		cut = Image.new('RGBA', (gw, gh), (0, 0, 0, 0))
		cut.alpha_composite(rounded(gw - 76 * k, gh, gh // 2), (76 * k, 0))
		save(cut, 'bar_mask%d.png' % k)
	save(rounded(gh, gh, gh // 2), 'bar_pill.png')  # 9-slice, border = gh/2
	save(rounded(gh, gh, gh // 2).crop((0, 0, gh // 2, gh)), 'bar_cap_l.png')
	save(rounded(gh, gh, gh // 2).crop((gh // 2, 0, gh, gh)), 'bar_cap_r.png')
	ring = Image.new('RGBA', (gh * SS, gh * SS), (0, 0, 0, 0))
	ImageDraw.Draw(ring).rounded_rectangle((0, 0, gh * SS - 1, gh * SS - 1), gh // 2 * SS, outline=(255, 255, 255, 255), width=2 * SS)
	save(ring.resize((gh, gh), Image.LANCZOS), 'bar_edge.png')  # 9-slice, border = gh/2
	# Search bar caps, so the expand animation never squashes the round ends.
	pill = rounded(64, 64, 32)
	save(pill.crop((0, 0, 32, 64)), 'pill_l.png')
	save(pill.crop((32, 0, 64, 64)), 'pill_r.png')
	save(icon_search(64, (255, 255, 255, 255)), 'icon_search.png')
	save(icon_download(64, (255, 255, 255, 255)), 'icon_download.png')
	save(icon_dice(64, (255, 255, 255, 255)), 'icon_dice.png')
	save(icon_gear(64, (255, 255, 255, 170)), 'gear_nf.png')
	save(icon_gear(64, (20, 20, 24, 255), bg=(255, 255, 255, 255)), 'gear_fo.png')
	save(icon_lumen(256, (255, 255, 255, 255)), 'settings_lumen.png')
	# Player: seek bar track (9-slice, border="4", tinted in the skin), position dots, control icons, volume icons
	save(rounded(24, 8, 4), 'osd_track.png')
	save(nib(40, 22, 150), 'osd_nib.png')
	save(nib(40, 32, 170), 'osd_nib_big.png')
	for kind in ('play', 'pause', 'stop', 'prev', 'next', 'back10', 'fwd10', 'record', 'subs', 'subsdl', 'audio', 'info', 'settings'):
		save(osd_icon(kind), 'osd_%s.png' % kind)
	for level in (0, 1, 2, 'mute'):
		save(volume_icon(level), 'vol_%s.png' % level)
	print('textures written to', os.path.abspath(OUT))
