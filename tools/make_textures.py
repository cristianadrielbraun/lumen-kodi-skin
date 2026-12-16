"""Generates skin.lumen/media/lumen/*.png and the corner themes. Run: python3 tools/make_textures.py

Corners (Lumen settings > Appearance > Corners) are Kodi skin themes: media/Soft.xbt and media/Square.xbt hold the
textures whose corners differ from the round ones (Round is the skin's own media), and Kodi takes a theme's texture
over the skin's wherever it is used, buttons and masks included. Every radius goes through corner(): Round keeps it,
Soft caps it at SOFT px on screen, Square makes it 0. The themes are written by xbt.py (the format Kodi 21 reads).
media/Textures.xbt holds Kodi's Default*.png icons (DEFAULT_ICONS), the ones it gives items without art."""
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import xbt

OUT = os.path.join(os.path.dirname(__file__), '..', 'skin.lumen', 'media', 'lumen')
SS = 4  # supersampling for smooth edges
GLASS = (686, 30, 634, 84)  # x, y, w, h of the glass bar behind the tabs (keep in sync with build_home.py)
GLASS_WIDE = (110, 30, 1210, 84)  # same bar, grown left to hold the open search field


SHAPES = ('round', 'soft', 'square')
THEMES = {'soft': 'Soft', 'square': 'Square'}  # media/<name>.xbt: the value of Kodi's lookandfeel.skintheme
SOFT = 8  # Soft's corner radius, in screen pixels (1080p)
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


def save(img, name):
	DONE[name] = img


def backdrop_masks(w=860, h=484, low=60, left=320, top=150, bottom=200):
	"""Backdrop size Small (Includes_Lumen.xml: L_BackdropSmall, L_BackdropMirror): alpha masks fading the w x h picture
	into the background, eased, over left / top / bottom px of a frame h tall. The picture is drawn low px lower than the
	frame (faces sit above the middle of most backdrops), its bottom low px masked off; above it a copy flipped upside
	down fills the frame's first low px with the picture's top rows mirrored. Kodi flips a flipy texture's mask with it,
	so that mask is drawn upside down, and covers the whole copy (a mask follows a scale crop, so the copy is not cropped)."""
	def ease(t):
		t = min(max(t, 0.0), 1.0)
		return t * t * t * (t * (t * 6 - 15) + 10)
	across = [ease((x + 0.5) / left) for x in range(w)]
	def mask(rows):  # rows: the frame alpha of each row
		img = Image.new('L', (w, len(rows)))
		img.putdata([round(255 * a * r) for r in rows for a in across])
		out = Image.new('RGBA', img.size, (255, 255, 255, 0)); out.putalpha(img)
		return out
	frame = lambda y: ease((y + 0.5) / top) * ease((h - y - 0.5) / bottom)
	picture = mask([frame(y + low) for y in range(h)])
	mirror = mask([frame(low - 1 - y) if y < low else 0.0 for y in range(h)])
	return picture, mirror


def rounded(w, h, r, fill=(255, 255, 255, 255), scale=1.0):
	big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
	ImageDraw.Draw(big).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), corner(r, scale) * SS, fill=fill)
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


def ring(w, h, r, width, exact=False):
	"""Focus ring: white outline of the given width, drawn at the very edge of a w x h image. exact: r is already the
	shape's radius (around())."""
	big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
	r = r if exact else corner(r)
	ImageDraw.Draw(big).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), r * SS, outline=(255, 255, 255, 255), width=width * SS)
	return big.resize((w, h), Image.LANCZOS)


def around(card_r, gap):
	"""The radius of a ring drawn gap px outside a card of radius card_r: concentric with it, square with it."""
	r = corner(card_r)
	return r + gap if r else 0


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
		d.rounded_rectangle((0, 0, N * S8 - 1, N * S8 - 1), r * S8, fill=255)
		d.rounded_rectangle((2 * S8, 2 * S8, (N - 2) * S8 - 1, (N - 2) * S8 - 1), max(r - 2, 0) * S8, fill=0)
	im = Image.new('RGBA', (N, N), (255, 255, 255, 0))
	im.putalpha(big.reduce(S8))
	return im


def subs_chip(w):
	"""The posters' subtitles chip (white, the skin writes the code on it): w x 88, shown at a third (52 x 30)."""
	S8 = 8
	big = Image.new('L', (w * S8, 88 * S8), 0)
	ImageDraw.Draw(big).rounded_rectangle((0, 3 * S8, w * S8 - 1, 85 * S8 - 1), radius=corner(41, 88 / 30) * S8, fill=255)
	im = Image.new('RGBA', (w, 88), (245, 245, 247, 0))
	im.putalpha(big.reduce(S8))
	return im


def season_pill(name):
	"""The season row's pills with a check disc (128 x 64, border="32,0,64,0"), made from the Round original: its
	colours and its check mark, on the shape's pill and disc."""
	src = Image.open(os.path.join(OUT, name)).convert('RGBA')
	bg, disc_col = src.getpixel((40, 32)), src.getpixel((85, 22))
	out = rounded(128, 64, 32, bg)
	inner = 25 if SHAPE == 'round' else min(corner(25), max(SOFT - 2, 0))
	mask = Image.new('L', (128, 64), 0)
	big = Image.new('L', (50 * SS, 50 * SS), 0)
	ImageDraw.Draw(big).rounded_rectangle((0, 0, 50 * SS - 1, 50 * SS - 1), inner * SS, fill=255)
	mask.paste(big.resize((50, 50), Image.LANCZOS), (71, 7))
	out = Image.composite(Image.new('RGBA', (128, 64), disc_col), out, mask)
	cx, cy = 95.5, 31.5  # the check mark: the original's pixels well inside its disc
	px, sp = out.load(), src.load()
	for y in range(64):
		for x in range(64, 128):
			if (x - cx) ** 2 + (y - cy) ** 2 <= 21 ** 2:
				px[x, y] = sp[x, y]
	return out


def switch(on, w=144, h=80, scale=2.0):
	"""Settings switch (Includes_LumenCore.xml: L_SettingToggle), drawn at twice its 72 x 40 on screen and tinted in the
	skin. On: a filled track with the knob cut out on the right, so the row behind shows through it (dark knob on a white
	track, white knob on a dark one when the row is focused). Off: an outline track with a filled knob on the left."""
	big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	track_r = corner(h / 2, scale) * SS
	inset = 10 * SS  # knob to track edge
	k = h * SS - 2 * inset  # knob size
	knob_rad = corner(k / 2 / SS, scale) * SS
	if on:
		d.rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), track_r, fill=(255, 255, 255, 255))
		x = w * SS - inset - k
		d.rounded_rectangle((x, inset, x + k - 1, inset + k - 1), knob_rad, fill=(0, 0, 0, 0))
	else:
		d.rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), track_r, outline=(255, 255, 255, 255), width=int(4 * SS))
		d.rounded_rectangle((inset, inset, inset + k - 1, inset + k - 1), knob_rad, fill=(255, 255, 255, 255))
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
	for pct in range(0, 101, 2):
		big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
		d = ImageDraw.Draw(big)
		r = h * SS // 2 if SHAPE == 'round' else corner(h / 2) * SS
		d.rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), r, fill=(255, 255, 255, 64))
		fill = round(w * SS * pct / 100.0)
		if fill >= h * SS:
			d.rounded_rectangle((0, 0, fill - 1, h * SS - 1), r, fill=(59, 130, 246, 255))
		save(big.resize((w, h), Image.LANCZOS), '%s/p%d.png' % (folder, pct))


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
	if bg and SHAPE == 'round':
		d.ellipse((0, 0, s - 1, s - 1), fill=bg)
	elif bg:
		d.rounded_rectangle((0, 0, s - 1, s - 1), corner(size / 2) * SS, fill=bg)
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


def menu_icon(kind, size=72, color=(255, 255, 255, 255)):
	"""The gear menu's row icons (manager.main_menu, LumenMenuLayout in Includes_DialogSelect.xml): line drawings with
	the stroke of the top bar's search and download icons; the skin tints them dark on the focused row."""
	import math
	s = size * SS
	big = Image.new('RGBA', (s, s), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	w = round(s * 0.09)
	c = s / 2
	P = lambda x, y: (s * x, s * y)

	def dot(x, y, r=w / 2):  # round cap
		d.ellipse((x - r, y - r, x + r, y + r), fill=color)

	def line(pts):
		d.line(pts, fill=color, width=w, joint='curve')
		dot(*pts[0]); dot(*pts[-1])

	def arc(r, start, end, head=False):
		"""Clockwise from start to end (degrees from 3 o'clock); head: an arrowhead at end, pointing on round."""
		d.arc((c - r, c - r, c + r, c + r), start, end, fill=color, width=w)
		for a in (start, end):
			t = math.radians(a)
			dot(c + (r - w / 2) * math.cos(t), c + (r - w / 2) * math.sin(t))
		if head:  # a solid isosceles triangle: its base across the arc's end, its tip straight ahead along the arc's direction
			t = math.radians(end)
			fwd, out = (-math.sin(t), math.cos(t)), (math.cos(t), math.sin(t))
			rm = r - w / 2  # the stroke's middle
			base = (c + rm * math.cos(t), c + rm * math.sin(t))
			half, L = w * 1.25, s * 0.16
			tip = (base[0] + L * fwd[0], base[1] + L * fwd[1])
			d.polygon([(base[0] + half * out[0], base[1] + half * out[1]), tip,
			           (base[0] - half * out[0], base[1] - half * out[1])], fill=color)

	def outline(shape):
		"""A filled shape (L mask) drawn as a w-wide outline."""
		inner = shape.filter(ImageFilter.MinFilter(2 * w + 1))
		ring = ImageChops.subtract(shape, inner)
		big.paste(color, (0, 0), ring)

	R = s * 0.31
	if kind == 'refresh':  # two arrows round: fetch the lists again
		arc(R, 205, 300, head=True)
		arc(R, 25, 120, head=True)
	elif kind == 'reload':  # one arrow round, clockwise
		arc(R, -25, 235, head=True)
	elif kind == 'upload':  # sync watch history: an arrow up out of a tray (the Downloads icon, reversed)
		line([P(0.5, 0.64), P(0.5, 0.2)])
		line([P(0.3, 0.38), P(0.5, 0.18), P(0.7, 0.38)])
		line([P(0.2, 0.62), P(0.2, 0.8), P(0.8, 0.8), P(0.8, 0.62)])
	elif kind == 'gauge':  # Performance
		arc(R, 150, 390)
		t = math.radians(-50)
		line([(c, c + s * 0.06), (c + s * 0.22 * math.cos(t), c + s * 0.06 + s * 0.22 * math.sin(t))])
		dot(c, c + s * 0.06, w * 0.9)
	elif kind == 'sun':  # Lumen settings
		r = s * 0.13
		d.ellipse((c - r, c - r, c + r, c + r), outline=color, width=w)
		for i in range(8):
			a = 2 * math.pi * i / 8
			line([(c + s * 0.27 * math.cos(a), c + s * 0.27 * math.sin(a)), (c + s * 0.36 * math.cos(a), c + s * 0.36 * math.sin(a))])
	elif kind == 'gear':  # Kodi settings
		mask = Image.new('L', (s, s), 0)
		m = ImageDraw.Draw(mask)
		r_out, r_in, teeth = s * 0.42, s * 0.32, 8
		pts = []
		for i in range(teeth * 4):
			a = 2 * math.pi * (i - 0.5) / (teeth * 4)
			pts.append((c + (r_out if (i % 4) in (0, 1) else r_in) * math.cos(a), c + (r_out if (i % 4) in (0, 1) else r_in) * math.sin(a)))
		m.polygon(pts, fill=255)
		outline(mask)
		r = s * 0.085
		d.ellipse((c - r, c - r, c + r, c + r), outline=color, width=w)
	elif kind == 'exit':  # leave Kodi: a door bracket and an arrow out of it
		line([P(0.46, 0.2), P(0.2, 0.2), P(0.2, 0.8), P(0.46, 0.8)])
		line([P(0.42, 0.5), P(0.8, 0.5)])
		line([P(0.65, 0.35), P(0.8, 0.5), P(0.65, 0.65)])
	elif kind == 'power':
		arc(R, -55, 235)
		line([P(0.5, 0.14), P(0.5, 0.46)])
	elif kind == 'restart':  # the power symbol whose ring comes round again
		arc(R, -55, 205, head=True)
		line([P(0.5, 0.14), P(0.5, 0.46)])
	elif kind == 'moon':  # suspend
		mask = Image.new('L', (s, s), 0)
		m = ImageDraw.Draw(mask)
		r = s * 0.33
		m.ellipse((c - r, c - r, c + r, c + r), fill=255)
		r2, ox, oy = s * 0.27, s * 0.17, -s * 0.13
		m.ellipse((c + ox - r2, c + oy - r2, c + ox + r2, c + oy + r2), fill=0)
		big.paste(color, (0, 0), mask)  # filled: a w-wide outline of so thin a crescent fills it anyway
	# Kodi's settings hub (build_pages.py): one per section
	elif kind == 'play':  # Player: a rounded triangle in a ring
		d.ellipse((c - R * 1.25, c - R * 1.25, c + R * 1.25, c + R * 1.25), outline=color, width=w)
		line([P(0.43, 0.34), P(0.66, 0.5), P(0.43, 0.66), P(0.43, 0.34)])
	elif kind in ('folder', 'files'):  # Media; File manager: a folder (with a line across for files)
		line([P(0.16, 0.3), P(0.16, 0.78), P(0.84, 0.78), P(0.84, 0.38), P(0.5, 0.38), P(0.42, 0.26), P(0.16, 0.26), P(0.16, 0.3)])
		if kind == 'files':
			line([P(0.32, 0.58), P(0.68, 0.58)])
	elif kind == 'sliders':  # Interface: three sliders with their knobs
		for y, x in ((0.28, 0.36), (0.5, 0.64), (0.72, 0.44)):
			line([P(0.16, y), P(0.84, y)])
			r = s * 0.075
			d.ellipse((s * x - r, s * y - r, s * x + r, s * y + r), fill=color)
	elif kind == 'chip':  # System: a chip with pins
		line([P(0.3, 0.3), P(0.7, 0.3), P(0.7, 0.7), P(0.3, 0.7), P(0.3, 0.3)])
		for t in (0.42, 0.58):
			line([P(t, 0.14), P(t, 0.24)]); line([P(t, 0.76), P(t, 0.86)])
			line([P(0.14, t), P(0.24, t)]); line([P(0.76, t), P(0.86, t)])
	elif kind == 'network':  # Services: three linked nodes
		pts = (P(0.5, 0.22), P(0.24, 0.74), P(0.76, 0.74))
		line([pts[0], pts[1]]); line([pts[0], pts[2]]); line([pts[1], pts[2]])
		r = s * 0.09
		for x, y in pts:
			d.ellipse((x - r, y - r, x + r, y + r), fill=color)
	elif kind == 'tv':  # PVR & Live TV: a screen on a stand
		line([P(0.16, 0.24), P(0.84, 0.24), P(0.84, 0.68), P(0.16, 0.68), P(0.16, 0.24)])
		line([P(0.36, 0.82), P(0.64, 0.82)])
	elif kind == 'gamepad':  # Games
		d.rounded_rectangle((s * 0.1, s * 0.28, s * 0.9, s * 0.74), radius=s * 0.2, outline=color, width=w)
		line([P(0.3, 0.42), P(0.3, 0.6)]); line([P(0.21, 0.51), P(0.39, 0.51)])
		r = s * 0.05
		for x, y in ((0.64, 0.46), (0.74, 0.56)):
			d.ellipse((s * x - r, s * y - r, s * x + r, s * y + r), fill=color)
	elif kind == 'user':  # Profiles: a head and shoulders
		r = s * 0.14
		d.ellipse((c - r, s * 0.34 - r, c + r, s * 0.34 + r), outline=color, width=w)
		d.arc((s * 0.2, s * 0.6, s * 0.8, s * 1.12), 180, 360, fill=color, width=w)
		dot(s * 0.2 + w / 2, s * 0.86); dot(s * 0.8 - w / 2, s * 0.86)
	elif kind == 'box':  # Add-ons: an open-top box
		line([P(0.2, 0.36), P(0.5, 0.22), P(0.8, 0.36), P(0.5, 0.5), P(0.2, 0.36)])
		line([P(0.2, 0.36), P(0.2, 0.7), P(0.5, 0.84), P(0.8, 0.7), P(0.8, 0.36)])
		line([P(0.5, 0.5), P(0.5, 0.84)])
	elif kind == 'info':  # System information: an i in a ring
		d.ellipse((c - R * 1.25, c - R * 1.25, c + R * 1.25, c + R * 1.25), outline=color, width=w)
		line([P(0.5, 0.46), P(0.5, 0.68)])
		r = w * 0.7
		d.ellipse((c - r, s * 0.33 - r, c + r, s * 0.33 + r), fill=color)
	elif kind == 'log':  # Event log: lines of a list, with bullets
		for y in (0.3, 0.5, 0.7):
			r = w * 0.7
			d.ellipse((s * 0.2 - r, s * y - r, s * 0.2 + r, s * y + r), fill=color)
			line([P(0.36, y), P(0.82, y)])
	else:
		kodi_glyph(kind, d, s, w, color, P, dot, line, arc)
	return big.resize((size, size), Image.LANCZOS)


def kodi_glyph(kind, d, s, w, color, P, dot, line, arc):
	"""The drawings behind Kodi's Default*.png icons (DEFAULT_ICONS), on menu_icon's canvas and stroke."""
	import math
	c = s / 2

	def rect(x0, y0, x1, y1, r=0.06):
		d.rounded_rectangle((s * x0, s * y0, s * x1, s * y1), radius=s * r, outline=color, width=w)

	def ring(x, y, r):
		d.ellipse((s * (x - r), s * (y - r), s * (x + r), s * (y + r)), outline=color, width=w)

	def spot(x, y, r):
		d.ellipse((s * (x - r), s * (y - r), s * (x + r), s * (y + r)), fill=color)

	def bar(x0, y0, x1, y1):  # a straight line without round ends, for lines meeting a frame
		d.line([P(x0, y0), P(x1, y1)], fill=color, width=w)

	if kind == 'back':  # the '..' item: up and back
		line([P(0.74, 0.8), P(0.74, 0.5), P(0.3, 0.5)])
		line([P(0.44, 0.35), P(0.28, 0.5), P(0.44, 0.65)])
	elif kind == 'file':  # a page with its corner folded
		line([P(0.6, 0.14), P(0.24, 0.14), P(0.24, 0.86), P(0.76, 0.86), P(0.76, 0.3), P(0.6, 0.14)])
		line([P(0.6, 0.14), P(0.6, 0.3), P(0.76, 0.3)])
	elif kind == 'film':  # a strip of film
		rect(0.14, 0.2, 0.86, 0.8)
		for x in (0.32, 0.68):
			bar(x, 0.2, x, 0.8)
		for x0, x1 in ((0.14, 0.32), (0.68, 0.86)):
			for y in (0.4, 0.6):
				bar(x0, y, x1, y)
	elif kind == 'note':  # a quaver
		spot(0.42, 0.7, 0.13)
		line([P(0.53, 0.7), P(0.53, 0.16), P(0.78, 0.3)])
	elif kind == 'disc':
		ring(0.5, 0.5, 0.36)
		ring(0.5, 0.5, 0.09)
	elif kind == 'mic':
		d.rounded_rectangle((s * 0.38, s * 0.14, s * 0.62, s * 0.56), radius=s * 0.12, outline=color, width=w)
		d.arc((s * 0.25, s * 0.22, s * 0.75, s * 0.68), 10, 170, fill=color, width=w)
		line([P(0.5, 0.68), P(0.5, 0.84)])
		line([P(0.36, 0.84), P(0.64, 0.84)])
	elif kind == 'tag':  # a label with a hole: genres, tags
		line([P(0.18, 0.18), P(0.5, 0.18), P(0.84, 0.52), P(0.52, 0.84), P(0.18, 0.5), P(0.18, 0.18)])
		spot(0.34, 0.34, 0.05)
	elif kind == 'calendar':
		rect(0.16, 0.24, 0.84, 0.84)
		bar(0.16, 0.42, 0.84, 0.42)
		for x in (0.36, 0.64):
			line([P(x, 0.14), P(x, 0.3)])
		for x, y in ((0.36, 0.58), (0.5, 0.58), (0.64, 0.58), (0.36, 0.71), (0.5, 0.71)):
			spot(x, y, 0.035)
	elif kind == 'building':  # studios
		line([P(0.22, 0.84), P(0.22, 0.28), P(0.56, 0.16), P(0.56, 0.84)])
		line([P(0.56, 0.42), P(0.8, 0.5), P(0.8, 0.84)])
		line([P(0.14, 0.84), P(0.86, 0.84)])
		for y in (0.38, 0.54, 0.7):
			spot(0.39, y, 0.035)
	elif kind == 'globe':  # countries, languages
		ring(0.5, 0.5, 0.36)
		d.ellipse((s * 0.34, s * 0.14, s * 0.66, s * 0.86), outline=color, width=w)
		bar(0.15, 0.5, 0.85, 0.5)
	elif kind == 'stack':  # sets, versions: cards one behind the other
		rect(0.14, 0.38, 0.66, 0.86)
		line([P(0.26, 0.26), P(0.78, 0.26), P(0.78, 0.74)])
		line([P(0.38, 0.14), P(0.9, 0.14), P(0.9, 0.62)])
	elif kind == 'playlist':  # lines, and a play arrow
		for y, x1 in ((0.26, 0.84), (0.44, 0.84), (0.62, 0.46), (0.8, 0.46)):
			line([P(0.16, y), P(x1, y)])
		d.polygon([P(0.6, 0.58), P(0.88, 0.72), P(0.6, 0.86)], fill=color)
	elif kind == 'picture':  # hills and a sun in a frame
		rect(0.14, 0.2, 0.86, 0.8)
		line([P(0.26, 0.68), P(0.42, 0.48), P(0.56, 0.62), P(0.66, 0.52), P(0.76, 0.64)])
		ring(0.66, 0.36, 0.055)
	elif kind == 'apps':  # programs: four tiles
		for x, y in ((0.16, 0.16), (0.56, 0.16), (0.16, 0.56), (0.56, 0.56)):
			rect(x, y, x + 0.28, y + 0.28)
	elif kind == 'code':  # scripts, helpers, services
		line([P(0.34, 0.3), P(0.15, 0.5), P(0.34, 0.7)])
		line([P(0.66, 0.3), P(0.85, 0.5), P(0.66, 0.7)])
		line([P(0.56, 0.22), P(0.44, 0.78)])
	elif kind == 'repo':  # repositories: two server shelves
		for y in (0.14, 0.56):
			rect(0.16, y, 0.84, y + 0.3)
			spot(0.34, y + 0.15, 0.035)
	elif kind == 'zip':  # a packed file: a zip down the middle
		line([P(0.6, 0.14), P(0.24, 0.14), P(0.24, 0.86), P(0.76, 0.86), P(0.76, 0.3), P(0.6, 0.14)])
		for i, y in enumerate((0.18, 0.26, 0.34, 0.42)):
			x = 0.43 if i % 2 == 0 else 0.5
			d.rectangle((s * x, s * y, s * (x + 0.07), s * (y + 0.07)), fill=color)
		d.rounded_rectangle((s * 0.42, s * 0.52, s * 0.58, s * 0.7), radius=s * 0.03, fill=color)
	elif kind == 'plus':  # add a source
		ring(0.5, 0.5, 0.39)
		line([P(0.5, 0.32), P(0.5, 0.68)])
		line([P(0.32, 0.5), P(0.68, 0.5)])
	elif kind == 'star':  # favourites
		pts = []
		for i in range(10):
			a = math.radians(-90 + 36 * i)
			r = 0.38 if i % 2 == 0 else 0.17
			pts.append((c + s * r * math.cos(a), s * 0.53 + s * r * math.sin(a)))
		line(pts + [pts[0]])
	elif kind == 'drive':  # a hard disk
		rect(0.14, 0.3, 0.86, 0.7, 0.08)
		line([P(0.28, 0.5), P(0.5, 0.5)])
		spot(0.7, 0.5, 0.045)
	elif kind == 'usb':  # a removable disk
		rect(0.3, 0.36, 0.7, 0.86)
		rect(0.38, 0.14, 0.62, 0.36, 0.02)
	elif kind == 'warning':
		line([P(0.5, 0.16), P(0.86, 0.8), P(0.14, 0.8), P(0.5, 0.16)])
		line([P(0.5, 0.4), P(0.5, 0.58)])
		spot(0.5, 0.69, 0.04)
	elif kind == 'error':
		ring(0.5, 0.5, 0.39)
		line([P(0.37, 0.37), P(0.63, 0.63)])
		line([P(0.63, 0.37), P(0.37, 0.63)])
	elif kind == 'chart':  # top 100: rising bars
		for x, y in ((0.26, 0.58), (0.5, 0.38), (0.74, 0.18)):
			line([P(x, 0.82), P(x, y)])
	elif kind == 'clock':  # timers
		ring(0.5, 0.5, 0.38)
		line([P(0.5, 0.28), P(0.5, 0.5), P(0.65, 0.6)])
	elif kind == 'guide':  # the TV guide: a grid of programmes
		rect(0.14, 0.2, 0.86, 0.8)
		for y in (0.4, 0.6):
			bar(0.14, y, 0.86, y)
		for x, y0, y1 in ((0.42, 0.2, 0.4), (0.62, 0.4, 0.6), (0.34, 0.6, 0.8)):
			bar(x, y0, x, y1)
	elif kind == 'record':  # recordings
		ring(0.5, 0.5, 0.39)
		spot(0.5, 0.5, 0.16)
	elif kind == 'trash':  # deleted recordings
		line([P(0.18, 0.26), P(0.82, 0.26)])
		line([P(0.4, 0.26), P(0.42, 0.15), P(0.58, 0.15), P(0.6, 0.26)])
		line([P(0.26, 0.26), P(0.31, 0.85), P(0.69, 0.85), P(0.74, 0.26)])
		for x in (0.43, 0.57):
			line([P(x, 0.42), P(x, 0.7)])
	elif kind == 'font':  # an A and an a
		line([P(0.12, 0.8), P(0.34, 0.2), P(0.56, 0.8)])
		bar(0.21, 0.58, 0.47, 0.58)
		ring(0.72, 0.67, 0.13)
		bar(0.805, 0.6, 0.805, 0.8)
	elif kind == 'bars':  # visualisations: a spectrum
		for x, y in ((0.2, 0.56), (0.35, 0.3), (0.5, 0.44), (0.65, 0.22), (0.8, 0.5)):
			line([P(x, 0.8), P(x, y)])
	elif kind == 'speaker':  # sounds, audio encoders and decoders
		line([P(0.14, 0.4), P(0.3, 0.4), P(0.5, 0.22), P(0.5, 0.78), P(0.3, 0.6), P(0.14, 0.6), P(0.14, 0.4)])
		for r in (0.16, 0.3):
			d.arc((s * (0.52 - r), s * (0.5 - r), s * (0.52 + r), s * (0.5 + r)), -45, 45, fill=color, width=w)
	elif kind == 'subs':  # subtitles: two lines of text in a frame
		rect(0.12, 0.2, 0.88, 0.8, 0.08)
		line([P(0.29, 0.44), P(0.5, 0.44)]); line([P(0.62, 0.44), P(0.71, 0.44)])
		line([P(0.29, 0.62), P(0.38, 0.62)]); line([P(0.5, 0.62), P(0.71, 0.62)])
	elif kind == 'search':
		ring(0.44, 0.44, 0.25)
		line([P(0.63, 0.63), P(0.82, 0.82)])
	else:
		raise ValueError('no drawing for %r' % kind)


# Kodi's Default*.png: the icon Kodi gives an item without art (the names are Kodi's: xbmc/ in its source, and its
# library nodes in system/library). Lumen draws them all as line icons: name -> menu_icon kind.
DEFAULT_ICONS = {
	'film': 'Movies MovieTitle Video VideoCover VideoExtras RecentlyAddedMovies MusicVideos MusicVideoTitle '
	        'RecentlyAddedMusicVideos AddonVideo',
	'tv': 'TVShows TVShowTitle RecentlyAddedEpisodes InProgressShows PVRChannels PVRProvider PVRProviders AddonPVRClient',
	'note': 'Audio MusicSongs MusicTop100Songs MusicRecentlyAdded MusicRecentlyPlayed PartyMode AddonMusic AddonLyrics',
	'disc': 'AlbumCover MusicAlbums MusicTop100Albums MusicCompilations DVDEmpty DVDFull DVDRom Bluray CDDA VCD',
	'mic': 'Artist MusicArtists',
	'user': 'Actor Director User MusicRoles',
	'tag': 'Genre MusicGenres Tags',
	'calendar': 'Year MusicYears',
	'building': 'Studios',
	'globe': 'Country AddonLanguage',
	'stack': 'Sets VideoVersions',
	'playlist': 'Playlist MusicPlaylists VideoPlaylists',
	'chart': 'MusicTop100',
	'folder': 'Folder MusicSources',
	'back': 'FolderBack',
	'file': 'File MimetypeInfo',
	'picture': 'Picture AddonPicture AddonImages AddonImageDecoder',
	'apps': 'Program AddonProgram',
	'code': 'Script AddonHelper AddonService AddonContextItem AddonLibrary AddonInfoLibrary AddonVfs AddonInputstream',
	'info': 'IconInfo ExtensionInfo AddonInfoProvider AddonMovieInfo AddonTvInfo AddonMusicVideoInfo AddonAlbumInfo '
	        'AddonArtistInfo',
	'warning': 'IconWarning',
	'error': 'IconError',
	'box': 'Addon AddonNone AddonsInstalled',
	'gamepad': 'AddonGame AddonPeripheral',
	'repo': 'AddonRepository AddonsRepo',
	'search': 'AddonsSearch PVRSearch',
	'refresh': 'AddonsUpdates AddonsRecentlyUpdated',
	'zip': 'AddonsZip',
	'font': 'AddonFont',
	'sliders': 'AddonSkin AddonLookAndFeel AddonWebSkin',
	'moon': 'AddonScreensaver',
	'bars': 'AddonVisualization',
	'speaker': 'AddonUISounds AddonAudioDecoder AddonAudioEncoder',
	'subs': 'AddonSubtitles',
	'sun': 'AddonWeather',
	'plus': 'AddSource',
	'star': 'Favourites',
	'drive': 'HardDisk',
	'usb': 'RemovableDisk',
	'network': 'Network',
	'guide': 'PVRGuide',
	'record': 'PVRRecordings',
	'clock': 'PVRTimers PVRTimerRules',
	'trash': 'VideoDeleted',
}


def default_icons(size=256):
	"""{'/DefaultFolder.png': image, ...}: one drawing per kind, shared by its names."""
	out = {}
	for kind, names in DEFAULT_ICONS.items():
		img = menu_icon(kind, size)
		for name in names.split():
			out['/Default%s.png' % name] = img
	return out


def chevron(left, size=40):
	"""A spin control's arrow (settings pages): a small chevron pointing left or right, white (tinted in the skin)."""
	s = size * SS
	big = Image.new('RGBA', (s, s), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	w = round(s * 0.09)
	a, b = (0.58, 0.42) if left else (0.42, 0.58)
	pts = [(s * a, s * 0.3), (s * b, s * 0.5), (s * a, s * 0.7)]
	d.line(pts, fill=(255, 255, 255, 255), width=w, joint='curve')
	for x, y in (pts[0], pts[2]):
		d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=(255, 255, 255, 255))
	return big.resize((size, size), Image.LANCZOS)


def calibration(kind, size=120):
	"""Screen calibration markers (SettingsScreenCalibration.xml): a corner with an arrow into it (top left, bottom
	right), the subtitle line, and a circle for the pixel ratio (it looks round when the ratio is right)."""
	import math
	s = size * SS
	white = (255, 255, 255, 255)
	if kind == 'sub':
		img = Image.new('RGBA', (16 * SS, 16 * SS), (0, 0, 0, 0))
		ImageDraw.Draw(img).rectangle((0, 7 * SS, 16 * SS, 9 * SS), fill=white)
		return img.resize((16, 16), Image.LANCZOS)
	big = Image.new('RGBA', (s, s), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	w = round(s * 0.05)
	if kind == 'ratio':
		d.ellipse((w, w, s - w, s - w), outline=white, width=w)
		r = s * 0.03
		d.ellipse((s / 2 - r, s / 2 - r, s / 2 + r, s / 2 + r), fill=white)
		return big.resize((size, size), Image.LANCZOS)
	# top left: the corner's two edges, and an arrow from the middle into the corner
	d.line([(0, s * 0.5), (0, 0), (s * 0.5, 0)], fill=white, width=2 * w)
	d.line([(s * 0.62, s * 0.62), (s * 0.14, s * 0.14)], fill=white, width=w)
	d.polygon([(s * 0.1, s * 0.1), (s * 0.36, s * 0.16), (s * 0.16, s * 0.36)], fill=white)
	if kind == 'br':
		big = big.rotate(180)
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
	elif kind == 'skip':
		# two rounded triangles, >>: the Skip intro pill (script-lumen-skip.xml)
		tri([(36, 44), (36, 84), (64, 64)])
		tri([(66, 44), (66, 84), (94, 64)])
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
	elif kind == 'shuffle':
		# two crossing lines, an arrow head at the right end of each, along the line
		w = round(6.5 * u)
		for (x0, y0), (x1, y1) in (((38, 46), (80, 80)), ((38, 82), (80, 48))):
			d.line((x0 * u, y0 * u, x1 * u, y1 * u), fill=white, width=w)
			r = w / 2
			d.ellipse((x0 * u - r, y0 * u - r, x0 * u + r, y0 * u + r), fill=white)
			dx, dy = x1 - x0, y1 - y0
			n = math.hypot(dx, dy)
			dx, dy = dx / n, dy / n
			tip = (x1 + dx * 12, y1 + dy * 12)
			side = (-dy * 10, dx * 10)
			d.polygon([(tip[0] * u, tip[1] * u), ((x1 + side[0]) * u, (y1 + side[1]) * u),
			           ((x1 - side[0]) * u, (y1 - side[1]) * u)], fill=white)
	elif kind in ('repeat', 'repeat1'):
		# a loop: a rounded rectangle open at the top right, an arrow head there
		w = round(6 * u)
		d.rounded_rectangle((38 * u, 46 * u, 90 * u, 84 * u), 14 * u, outline=white, width=w)
		d.rectangle((66 * u, 40 * u, 80 * u, 52 * u), fill=(0, 0, 0, 0))
		d.polygon([(64 * u, 37 * u), (64 * u, 55 * u), (76 * u, 46 * u)], fill=white)
		if kind == 'repeat1':
			from PIL import ImageFont
			font = ImageFont.truetype(os.path.join(OUT, '..', '..', 'fonts', 'Inter-Bold.ttf'), round(24 * u))
			d.text((64 * u, 66 * u), '1', font=font, fill=white, anchor='mm')
	elif kind == 'lock':
		w = round(6 * u)
		d.arc((50 * u, 38 * u, 78 * u, 66 * u), 180, 360, fill=white, width=w)
		d.line((50 * u + w / 2, 52 * u, 50 * u + w / 2, 60 * u), fill=white, width=w)
		d.line((78 * u - w / 2, 52 * u, 78 * u - w / 2, 60 * u), fill=white, width=w)
		d.rounded_rectangle((42 * u, 58 * u, 86 * u, 90 * u), 6 * u, fill=white)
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


def kb_icon(kind, size=64):
	"""DialogKeyboard's function keys: white line icons, tinted dark on the focused key. shift / caps: an arrow up
	(outlined; filled when on), caps with a bar under it; sym: the symbols key ('#+=', or 'abc' to go back);
	back: backspace; left / right: move the cursor."""
	import math
	from PIL import ImageFont
	s = size * SS
	big = Image.new('RGBA', (s, s), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	white = (255, 255, 255, 255)
	w = round(s * 0.07)
	P = lambda x, y: (s * x, s * y)
	if kind.startswith(('shift', 'caps')):
		top = 0.16 if kind.startswith('caps') else 0.2
		arrow = [P(0.5, top), P(0.82, top + 0.34), P(0.64, top + 0.34), P(0.64, top + 0.6), P(0.36, top + 0.6),
		         P(0.36, top + 0.34), P(0.18, top + 0.34)]
		if kind.endswith('_on'):
			d.polygon(arrow, fill=white)
		d.line(arrow + [arrow[0], arrow[1]], fill=white, width=w, joint='curve')
		if kind.startswith('caps'):
			d.rounded_rectangle((*P(0.36, 0.84), *P(0.64, 0.84 + 0.07)), w / 2, fill=white)
	elif kind.startswith('sym'):  # twice as wide: the key shows it at 96 x 48
		big = Image.new('RGBA', (2 * s, s), (0, 0, 0, 0))
		d = ImageDraw.Draw(big)
		font = ImageFont.truetype(os.path.join(OUT, '..', '..', 'fonts', 'Inter-SemiBold.ttf'), round(s * 0.5))
		d.text((s, s / 2), '#+=' if kind == 'sym_off' else 'abc', font=font, fill=white, anchor='mm')
		return big.resize((2 * size, size), Image.LANCZOS)
	elif kind == 'back':  # a key cap pointing left, with an x in it
		body = [P(0.08, 0.5), P(0.32, 0.24), P(0.9, 0.24), P(0.9, 0.76), P(0.32, 0.76)]
		d.line(body + [body[0], body[1]], fill=white, width=w, joint='curve')
		for a, b in ((P(0.48, 0.38), P(0.72, 0.62)), (P(0.48, 0.62), P(0.72, 0.38))):
			d.line((a, b), fill=white, width=w)
			for x, y in (a, b):
				d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=white)
	elif kind in ('left', 'right'):
		pts = [P(0.6, 0.26), P(0.36, 0.5), P(0.6, 0.74)]
		d.line(pts, fill=white, width=round(w * 1.2), joint='curve')
		for x, y in (pts[0], pts[2]):
			r = w * 0.6
			d.ellipse((x - r, y - r, x + r, y + r), fill=white)
		if kind == 'right':
			big = big.transpose(Image.FLIP_LEFT_RIGHT)
	return big.resize((size, size), Image.LANCZOS)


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
	return big.resize((size, size), Image.LANCZOS)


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


def generate(shape):
	"""Every texture, drawn for one shape: {name: image}."""
	global SHAPE, DONE
	SHAPE, DONE = shape, {}
	save(Image.new('RGBA', (8, 8), (255, 255, 255, 255)), 'white.png')
	# Card masks match card sizes exactly so the corner radius is not stretched.
	save(rounded(220, 330, 16), 'mask_poster.png')
	save(rounded(400, 225, 16), 'mask_landscape.png')
	save(rounded(240, 240, 16), 'mask_square.png')  # albums, games, channel logos (Icons view, phase 6)
	save(rounded(800, 450, 16), 'mask_backdrop.png')
	picture, mirror = backdrop_masks()
	save(picture, 'bd_small_mask.png')
	save(mirror, 'bd_small_top.png')  # Backdrop size: Card (Includes_Lumen.xml: L_Backdrop)
	save(shadow(220, 330, 16, 40, 18, 170), 'shadow_poster.png')
	save(shadow(400, 225, 16, 40, 18, 170), 'shadow_landscape.png')
	save(shadow(240, 240, 16, 40, 18, 170), 'shadow_square.png')
	# Rings sit 10 px outside the card (6 px gap + 4 px line); radius follows the card's.
	save(more_card(220, 330), 'more_poster.png')
	progress_steps(640, 10, 'prog')
	save(badge_check(36), 'badge_check.png')
	save(ring(240, 350, around(16, 10), 4, exact=True), 'ring_poster.png')
	save(ring(420, 245, around(16, 10), 4, exact=True), 'ring_landscape.png')
	save(ring(260, 260, around(16, 10), 4, exact=True), 'ring_square.png')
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
	for name in ('panel.png', 'list_pill.png', 'tab_pill.png'):
		save(rounded(64, 64, 32), name)
	save(rounded(64, 64, 22), 'card22.png')  # source list rows, border="22"
	# its two ends, for a card that grows with its label (the Skip intro pill: border="22,22,0,22" / "0,22,22,22")
	save(rounded(64, 64, 22).crop((0, 0, 32, 64)), 'card22_l.png')
	save(rounded(64, 64, 22).crop((32, 0, 64, 64)), 'card22_r.png')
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
	edge = Image.new('RGBA', (gh * SS, gh * SS), (0, 0, 0, 0))
	ImageDraw.Draw(edge).rounded_rectangle((0, 0, gh * SS - 1, gh * SS - 1), corner(gh // 2) * SS, outline=(255, 255, 255, 255), width=2 * SS)
	save(edge.resize((gh, gh), Image.LANCZOS), 'bar_edge.png')  # 9-slice, border = gh/2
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
	for kind in ('refresh', 'upload', 'gauge', 'sun', 'gear', 'reload', 'exit', 'restart', 'moon', 'power'):
		save(menu_icon(kind), 'menu_%s.png' % kind)
	# Player: seek bar track (9-slice, border="4", tinted in the skin), position dots, control icons, volume icons
	save(rounded(24, 8, 4), 'osd_track.png')
	save(nib(40, 22, 150), 'osd_nib.png')
	save(nib(40, 32, 170), 'osd_nib_big.png')
	for kind in ('play', 'pause', 'stop', 'prev', 'next', 'back10', 'fwd10', 'record', 'subs', 'subsdl', 'audio', 'info', 'settings', 'skip',
	             'shuffle', 'repeat', 'repeat1', 'lock'):
		save(osd_icon(kind), 'osd_%s.png' % kind)
	for level in (0, 1, 2, 'mute'):
		save(volume_icon(level), 'vol_%s.png' % level)
	save(ring34(), 'ring34.png')
	# Phase 2 dialogs (build_dialogs.py): keyboard keys, slider track, pointer, profile pictures, colour swatches
	for kind in ('shift_off', 'shift_on', 'caps_off', 'caps_on', 'sym_off', 'sym_on', 'back', 'left', 'right'):
		save(kb_icon(kind), 'kb_%s.png' % kind)
	save(slider_bar(), 'slider_bar.png')
	save(pointer(), 'pointer.png')
	save(rounded(240, 240, 32), 'mask_avatar.png')
	save(ring(260, 260, around(32, 6), 4, exact=True), 'ring_avatar.png')
	save(rounded(88, 88, 18), 'swatch.png')
	save(ring(112, 112, around(18, 8), 4, exact=True), 'ring_swatch.png')
	# Phase 3 (build_pages.py): settings hub icons, spin arrows, the settings groups' separator, calibration markers
	for kind in ('play', 'folder', 'files', 'sliders', 'chip', 'network', 'tv', 'gamepad', 'user', 'box', 'info', 'log', 'sun'):
		save(menu_icon(kind, 96), 'set_%s.png' % kind)
	save(chevron(True), 'spin_left.png')
	save(chevron(False), 'spin_right.png')
	sep = Image.new('RGBA', (16, 40), (0, 0, 0, 0))
	ImageDraw.Draw(sep).rectangle((0, 19, 15, 20), fill=(255, 255, 255, 255))
	save(sep, 'separator.png')
	for kind in ('tl', 'br', 'sub', 'ratio'):
		save(calibration(kind), 'calib_%s.png' % kind)
	# Settings rows (Includes_LumenCore.xml): the switch of an on/off row
	save(switch(True), 'switch_on.png')
	save(switch(False), 'switch_off.png')
	for w, name in ((152, 'subs_chip.png'), (223, 'subs_chip_wide.png')):  # 52 x 30 and 76 x 30 (LATAM) in the skin
		save(subs_chip(w), name)
	# drawn by hand for Round (KEEP_ROUND): the player's control discs (88, shown at 64), loading skeleton lines,
	# the season row's check pills
	save(rounded(88, 88, 44, scale=88 / 64), 'disc.png')
	save(rounded(32, 32, 5), 'skel_line.png')
	for name in ('pill_check_fo.png', 'pill_check_nf.png', 'pill_check_sel.png'):
		save(season_pill(name), name)
	return DONE


def pack(images, name):
	"""media/<name>.xbt from {path under media/lumen/ ('/' + path: under media/): image}."""
	bundle = {(path[1:] if path.startswith('/') else 'lumen/' + path): img for path, img in images.items()}
	xbt.write(os.path.join(OUT, '..', name + '.xbt'), bundle)


def same(a, b):
	return a.size == b.size and ImageChops.difference(a.convert('RGBA'), b.convert('RGBA')).getbbox() is None


if __name__ == '__main__':
	sets = {shape: generate(shape) for shape in SHAPES}
	for path, img in sets['round'].items():
		dest = os.path.join(OUT, path)
		if path in KEEP_ROUND or path.startswith('/') or (os.path.exists(dest) and same(img, Image.open(dest))):
			continue  # unchanged pixels: the file stays as it is
		os.makedirs(os.path.dirname(dest), exist_ok=True)
		img.save(dest, optimize=True)
	print('textures written to', os.path.abspath(OUT))
	for shape, name in THEMES.items():
		changed = {p: img for p, img in sets[shape].items() if not same(img, sets['round'][p])}
		pack(changed, name)
		print('%s.xbt: %d textures' % (name, len(changed)))
	icons = default_icons()
	pack(icons, 'Textures')
	print('Textures.xbt: %d Default*.png icons' % len(icons))
