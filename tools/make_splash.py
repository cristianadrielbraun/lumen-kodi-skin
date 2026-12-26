"""The picture Kodi shows while it starts, with Lumen: skin.lumen/media/lumen/splash.jpg. Kodi's logo as it is, over the rim of a disc
with warm light behind it, and Lumen's mark and name small between the two.

Kodi draws it before there is a skin, from the user's media folder: Lumen Companion puts it there (lumen/splash.py), and knows it for Lumen's
by its comment. The skin goes on with the same picture until Home is there (Startup.xml, build_home.py start_picture). While Kodi updates its library its
own texts are centred 100 px from the bottom, over the dark disc: that place stays calm.
Run: python3 tools/make_splash.py (PIL, numpy, scipy). tools/brand/kodi-logo.png is Kodi's own, on black; it is not to be changed."""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, zoom

from make_brand import BRAND, CARD, DISC, FONTS, GAP_SMALL, ROOT, WARM

OUT = os.path.join(ROOT, 'skin.lumen', 'media', 'lumen', 'splash.jpg')
MARKER = b'Lumen splash'  # keep in sync with plugin.video.lumen/resources/lib/lumen/splash.py
W, H, SS = 1920, 1080, 3
PAGE, GLOW, RIM = (11, 11, 15), (244, 212, 164), (255, 244, 222)
CARD_SMALL = (120, 120, 132)  # the mark's poster, lighter than in the icon: it is 60 px high here


def mask(draw):
	img = Image.new('L', (W * SS, H * SS), 0)
	draw(ImageDraw.Draw(img))
	return np.asarray(img.resize((W, H), Image.BOX), np.float32) / 255


def disc(x, y, r):
	return mask(lambda d: d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=255))


def rounded(x, y, w, h, r):
	return mask(lambda d: d.rounded_rectangle([x * SS, y * SS, (x + w) * SS - 1, (y + h) * SS - 1], r * SS, fill=255))


def blur(m, sigma):
	"""At a quarter of the size, with room around, so that the light doesn't stop at the edge of the screen."""
	pad = int(sigma * 2 // 4 * 4)
	big = np.pad(m, pad)
	h, w = big.shape[0] // 4, big.shape[1] // 4
	small = gaussian_filter(big.reshape(h, 4, w, 4).mean((1, 3)), sigma / 4)
	return zoom(small, 4, order=1, grid_mode=True, mode='nearest')[pad:pad + H, pad:pad + W]


def over(img, m, colour, alpha=1.0):
	return img + (np.array(colour, np.float32) - img) * (m * alpha)[..., None]


def light(img, m, alpha):
	return 255 - (255 - img) * (1 - np.array(GLOW, np.float32) / 255 * np.clip(m * alpha, 0, 1)[..., None])


def lumen(img, middle, base, px):
	"""The mark and the name, px high, on this line."""
	font = ImageFont.truetype(os.path.join(FONTS, 'Inter-SemiBold.ttf'), px * SS)
	u = px * 1.5 / 194  # one unit of the mark's grid
	wide, between = 174 * u, px * .42
	x = middle - (wide + between + font.getlength('Lumen') / SS) / 2
	ox, oy, gap = x - 41 * u, base - px * .36 - 129 * u, GAP_SMALL - 2
	cx, cy, cw, ch, cr = CARD
	sun = disc(ox + DISC[0] * u, oy + DISC[1] * u, DISC[2] * u)
	around = rounded(ox + (cx - gap) * u, oy + (cy - gap) * u, (cw + 2 * gap) * u, (ch + 2 * gap) * u, (cr + gap) * u)
	img = over(over(img, sun * around, PAGE, .9), sun * (1 - around), WARM)
	img = over(img, rounded(ox + cx * u, oy + cy * u, cw * u, ch * u, cr * u), CARD_SMALL)
	name = mask(lambda d: d.text(((x + wide + between) * SS, base * SS), 'Lumen', font=font, fill=255, anchor='ls'))
	return over(img, name, WARM, .92)


def splash():
	img = np.ones((H, W, 3), np.float32) * np.array(PAGE, np.float32)
	planet = disc(960, 1530, 640)
	for sigma, alpha in ((60, .50), (150, .42), (330, .34)):
		img = light(img, blur(planet, sigma), alpha)
	img = over(img, planet, (9, 9, 12))
	img = over(img, np.clip(planet - np.roll(planet, 3, 0), 0, 1), RIM, .9)
	logo = Image.open(os.path.join(BRAND, 'kodi-logo.png')).convert('RGB')
	scale = .78
	logo = np.asarray(logo.resize((round(logo.width * scale), round(logo.height * scale)), Image.LANCZOS), np.float32)
	top, left = 110, 960 - round(229 * scale)  # 229: the middle of the diamond in it
	place = np.s_[top:top + logo.shape[0], left:left + logo.shape[1]]
	img[place] = np.maximum(img[place], logo)
	img = lumen(img, 960, 770, 40)
	rng = np.random.default_rng(7)  # dithered: no bands in the dark on a TV
	return Image.fromarray(np.clip(np.round(img + rng.random((H, W, 1)) - rng.random((H, W, 1))), 0, 255).astype(np.uint8))


if __name__ == '__main__':
	splash().save(OUT, quality=93, subsampling=0, optimize=True, comment=MARKER)
	print('ok')
