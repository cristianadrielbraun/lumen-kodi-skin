"""Lumen's logo: the mark (a poster lit from behind, its light showing as a rim at the poster's top and right), the
add-on icons and fanart of skin.lumen and plugin.video.lumen (Lumen Companion), the icon POV has on Lumen's pages, and SVG masters in tools/brand/.

The skin: the backlit poster, a dark card in front of warm light, on the near-black of Lumen's pages. Lumen Companion:
the same mark reversed, dark on a warm tile, so the two read as a pair and tell apart in Kodi's add-on lists.
Run: python3 tools/make_brand.py (PIL; the wordmark is Inter SemiBold from skin.lumen/fonts, SIL OFL)."""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAND = os.path.join(ROOT, 'tools', 'brand')
FONTS = os.path.join(ROOT, 'skin.lumen', 'fonts')
SS = 4  # supersampling: drawn SS times larger, then reduced

# The mark on a 256 grid: the poster (2:3, rounded) in front of the light (a disc up and right of it), a clean gap
# between them. Its box: x 41..215, y 32..226 (centred; a touch low, as the poster is the heavier part)
CARD = (41, 70, 104, 156, 14)  # x, y, width, height, corner
DISC = (133, 114, 82)  # centre x, y, radius
GAP = 10
GAP_SMALL = 16  # the small-size cut (32 px and under): a wider gap that stays open

INK = (20, 20, 24)  # Lumen's near-black, a shade above its page colour (lumen_page 0B0B0F) so the tile shows
WARM = (234, 219, 192)  # the light
POSTER = (64, 64, 74)  # the poster in front of the light
POSTER_SMALL = (82, 82, 95)  # in POV's icon, where it is small


def mark(size, disc, card, bg=None, scale=1.0, gap=GAP, origin=(0, 0)):
	"""The mark drawn on a size x size canvas (transparent unless bg), at scale of the canvas, centred, moved by
	origin (pixels). disc and card: RGB(A) colours."""
	w, h = size if isinstance(size, tuple) else (size, size)
	img = Image.new('RGBA', (w * SS, h * SS), bg + (255,) if bg else (0, 0, 0, 0))
	u = min(w, h) * scale / 256 * SS  # one grid unit
	ox = (w * SS - 256 * u) / 2 + origin[0] * SS
	oy = (h * SS - 256 * u) / 2 + origin[1] * SS
	at = lambda x, y: (ox + x * u, oy + y * u)
	cx, cy, r = DISC
	light = Image.new('L', img.size, 0)
	d = ImageDraw.Draw(light)
	d.ellipse([*at(cx - r, cy - r), *at(cx + r, cy + r)], fill=255)
	x, y, cw, ch, cr = CARD
	d.rounded_rectangle([*at(x - gap, y - gap), *at(x + cw + gap, y + ch + gap)], radius=(cr + gap) * u, fill=0)
	poster = Image.new('L', img.size, 0)
	ImageDraw.Draw(poster).rounded_rectangle([*at(x, y), *at(x + cw, y + ch)], radius=cr * u, fill=255)
	for m, colour in ((light, disc), (poster, card)):
		layer = Image.new('RGBA', img.size, colour[:3] + (255,))
		layer.putalpha(m if len(colour) == 3 else m.point(lambda v: v * colour[3] // 255))
		img.alpha_composite(layer)
	return img.resize((w, h), Image.LANCZOS)


def svg(name, disc, card, bg=None, gap=GAP):
	"""An SVG master of the mark (paths only; the light is the disc less the poster's surround)."""
	cx, cy, r = DISC
	x, y, cw, ch, cr = CARD
	gx, gy, gr = x + cw + gap, y - gap, cr + gap
	import math
	p1 = (gx, cy + math.sqrt(r * r - (gx - cx) ** 2))
	p2 = (cx - math.sqrt(r * r - (gy - cy) ** 2), gy)
	f = lambda v: ('%.2f' % v).rstrip('0').rstrip('.')
	light = 'M%s %sA%s %s 0 1 0 %s %sH%sA%s %s 0 0 1 %s %sZ' % tuple(map(f, (p1[0], p1[1], r, r, p2[0], p2[1], gx - gr, gr, gr, gx, gy + gr)))
	poster = ('M%s %sH%sA%s %s 0 0 1 %s %sV%sA%s %s 0 0 1 %s %sH%sA%s %s 0 0 1 %s %sV%sA%s %s 0 0 1 %s %sZ' %
	          tuple(map(f, (x + cr, y, x + cw - cr, cr, cr, x + cw, y + cr, y + ch - cr, cr, cr, x + cw - cr, y + ch,
	                        x + cr, cr, cr, x, y + ch - cr, y + cr, cr, cr, x + cr, y))))
	hexc = lambda c: '#%02X%02X%02X' % c[:3]
	body = ('<rect width="256" height="256" fill="%s"/>' % hexc(bg) if bg else '') + \
	       '<path fill="%s" d="%s"/><path fill="%s" d="%s"/>' % (hexc(disc), light, hexc(card), poster)
	with open(os.path.join(BRAND, name), 'w') as fh:
		fh.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">'
		         '<title>Lumen</title>%s</svg>\n' % body)


def icon(disc, card, bg):
	"""A Kodi add-on icon: 512 square, the mark at 80 % on its tile."""
	return mark(512, disc, card, bg, scale=0.8).convert('RGB')


def pov_icon():
	"""POV's icon on Lumen's pages: its name on a tile."""
	img = Image.new('RGBA', (512, 512), INK + (255,))
	img.alpha_composite(pov_name(512))
	return img.convert('RGB')


def pov_backdrop():
	"""1920x1080, behind a page while POV is focused there: its name right of the middle, in the light of its O, as fanart() has the mark."""
	size, name, x, y = (1920, 1080), 860, 1390, 540
	img = Image.new('RGBA', size, (11, 11, 15, 255))
	img.alpha_composite(glow(size, (x - name * 4 // 256, y), name * 0.3, WARM, 0.30))
	img.alpha_composite(pov_name(name), (x - name // 2, y - name // 2))
	return img.convert('RGB')


def pov_name(size):
	"""The word POV, the O a small cut of the mark, the poster standing on the letters' line; on the 256 grid, without a ground."""
	n, u = 256 * 8, 8
	at = lambda *v: [i * u for i in v]
	cap, middle = 78, 128
	light, poster = Image.new('L', (n, n), 0), Image.new('L', (n, n), 0)
	d = ImageDraw.Draw(light)
	d.ellipse(at(83, 87, 165, 169), fill=255)
	d.rounded_rectangle(at(91, 104, 132, 184), radius=11 * u, fill=0)
	ImageDraw.Draw(poster).rounded_rectangle(at(96.5, 109.5, 126.5, 167), radius=5 * u, fill=255)
	font = ImageFont.truetype(os.path.join(FONTS, 'Inter-Bold.ttf'), int(cap / 0.727 * u))  # its capitals are 0.727 of its size
	for letter, left, right in (('P', 20, None), ('V', None, 238)):
		ink = Image.new('L', (n, n), 0)
		ImageDraw.Draw(ink).text((n // 4, n // 4), letter, font=font, fill=255)
		ink = ink.crop(ink.getbbox())
		light.paste(255, (int(left * u if left else right * u - ink.width), int(middle * u - ink.height / 2)), ink)
	img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
	for shape, colour in ((light, WARM), (poster, POSTER_SMALL)):
		layer = Image.new('RGBA', (size, size), colour + (255,))
		layer.putalpha(shape.resize((size, size), Image.LANCZOS))
		img.alpha_composite(layer)
	return img


def glow(size, centre, radius, colour, strength):
	"""Soft light around a point: a blurred disc."""
	w, h = size
	g = Image.new('L', (w // 4, h // 4), 0)
	cx, cy, r = centre[0] / 4, centre[1] / 4, radius / 4
	ImageDraw.Draw(g).ellipse([cx - r, cy - r, cx + r, cy + r], fill=int(255 * strength))
	g = g.filter(ImageFilter.GaussianBlur(r * 0.9)).resize(size, Image.BICUBIC)
	layer = Image.new('RGBA', size, colour + (255,))
	layer.putalpha(g)
	return layer


def fanart(words, disc, card):
	"""1920x1080: the name on the left, the mark on the right in its light, on Lumen's near-black."""
	W, H = 1920, 1080
	img = Image.new('RGBA', (W, H), (11, 11, 15, 255))
	mx, my, scale = 430, 0, 0.62  # the mark's centre: right of the middle
	size = (W, H)
	u = H * scale / 256
	light = ((W / 2 + mx) + (DISC[0] - 128) * u, H / 2 + my + (DISC[1] - 128) * u)
	img.alpha_composite(glow(size, light, DISC[2] * u * 1.7, WARM, 0.30))
	img.alpha_composite(mark(size, disc, card, scale=scale, origin=(mx, my)))
	d = ImageDraw.Draw(img)
	x, y = 160, H // 2
	big = ImageFont.truetype(os.path.join(FONTS, 'Inter-SemiBold.ttf'), 168)
	if len(words) == 1:
		d.text((x, y), words[0], font=big, fill=(255, 255, 255), anchor='lm')
	else:
		small = ImageFont.truetype(os.path.join(FONTS, 'Inter-Medium.ttf'), 92)
		d.text((x, y - 18), words[0], font=big, fill=(255, 255, 255), anchor='ls')
		d.text((x + 6, y + 18), words[1], font=small, fill=WARM, anchor='lt')
	return img.convert('RGB')


def lockup(bg, ink, disc, card, gap=GAP):
	"""The mark beside the wordmark, 1200 wide (PNG, transparent unless bg)."""
	W, H = 1200, 360
	img = Image.new('RGBA', (W, H), bg + (255,) if bg else (0, 0, 0, 0))
	img.alpha_composite(mark((H, H), disc, card, gap=gap), (0, 0))
	font = ImageFont.truetype(os.path.join(FONTS, 'Inter-SemiBold.ttf'), 176)
	ImageDraw.Draw(img).text((H + 10, H // 2 + 4), 'Lumen', font=font, fill=ink, anchor='lm')
	return img


if __name__ == '__main__':
	os.makedirs(BRAND, exist_ok=True)
	black, white = (0, 0, 0), (255, 255, 255)
	# masters
	svg('lumen-mark.svg', black, black)
	svg('lumen-mark-white.svg', white, white)
	svg('lumen-mark-warm.svg', WARM, WARM)
	svg('lumen-mark-small.svg', black, black, gap=GAP_SMALL)  # 32 px and under
	svg('icon-skin.svg', WARM, POSTER, INK)
	svg('icon-companion.svg', INK, INK, WARM)
	# the add-ons
	for addon, (disc, card, bg), words in (('skin.lumen', (WARM, POSTER, INK), ['Lumen']),
	                                       ('plugin.video.lumen', (INK, INK, WARM), ['Lumen', 'Companion'])):
		res = os.path.join(ROOT, addon, 'resources')
		icon(disc, card, bg).save(os.path.join(res, 'icon.png'), optimize=True)
		# fanart: the skin's backlit poster; the companion's mark all in the light (its one-colour version)
		art = fanart(words, *((WARM, POSTER) if addon == 'skin.lumen' else (WARM, WARM)))
		art.save(os.path.join(res, 'fanart.jpg'), quality=90, optimize=True)
	pov = pov_icon()
	pov.save(os.path.join(ROOT, 'skin.lumen', 'media', 'lumen', 'pov.png'), optimize=True)
	wide = Image.new('RGB', (912, 513), INK)  # 16:9, for where an add-on's fanart is shown
	wide.paste(pov, ((912 - 512) // 2, 0))
	wide.save(os.path.join(ROOT, 'skin.lumen', 'media', 'lumen', 'pov_wide.png'), optimize=True)
	pov_backdrop().save(os.path.join(ROOT, 'skin.lumen', 'media', 'lumen', 'pov_backdrop.jpg'), quality=92, optimize=True)
	# lockups and small sizes, for anywhere else
	lockup(None, (0, 0, 0), black, black).save(os.path.join(BRAND, 'lumen-lockup-black.png'))
	lockup(None, (255, 255, 255), white, white).save(os.path.join(BRAND, 'lumen-lockup-white.png'))
	lockup(INK, (255, 255, 255), WARM, POSTER).save(os.path.join(BRAND, 'lumen-lockup-dark.png'))
	for px in (64, 32, 16):
		mark(px, black, black, gap=GAP_SMALL if px <= 32 else GAP).save(os.path.join(BRAND, 'lumen-mark-%d.png' % px))
	print('ok')
