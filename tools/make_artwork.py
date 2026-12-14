#!/usr/bin/env python3
"""Lumen's add-on artwork: the icon (skin and plugin) and the skin's fanart, drawn here so they can be remade.

Run: python3 tools/make_artwork.py   (needs Pillow; uses the skin's own Inter font)
Writes skin.lumen/resources/icon.png + fanart.jpg and plugin.video.lumen/resources/icon.png + fanart.jpg.
"""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, 'skin.lumen', 'fonts', 'Inter-SemiBold.ttf')
BG = (11, 11, 15)  # the skin's background (FF0B0B0F)
LIGHT = (255, 236, 205)  # a warm white


def glow(size, centre, radius, strength):
	"""A soft round light: a disc, blurred wide."""
	layer = Image.new('L', size, 0)
	d = ImageDraw.Draw(layer)
	x, y = centre
	d.ellipse((x - radius, y - radius, x + radius, y + radius), fill=strength)
	return layer.filter(ImageFilter.GaussianBlur(radius * 0.9))


def lit(size, centre, radius):
	img = Image.new('RGB', size, BG)
	for r, s in ((radius * 2.4, 70), (radius * 1.3, 150), (radius * 0.55, 255)):
		img.paste(Image.new('RGB', size, LIGHT), mask=glow(size, centre, int(r), s))
	return img


def icon(path, px=512):
	scale = 4  # drawn large, scaled down: smooth edges
	size = (px * scale, px * scale)
	img = lit(size, (size[0] // 2, int(size[1] * 0.40)), int(size[0] * 0.13))
	d = ImageDraw.Draw(img)
	font = ImageFont.truetype(FONT, int(size[0] * 0.19))
	d.text((size[0] // 2, int(size[1] * 0.80)), 'Lumen', font=font, fill=(255, 255, 255), anchor='ms')
	img.resize((px, px), Image.LANCZOS).save(path, optimize=True)


def fanart(path, size=(1920, 1080)):
	img = lit(size, (int(size[0] * 0.72), int(size[1] * 0.42)), int(size[1] * 0.16))
	d = ImageDraw.Draw(img)
	font = ImageFont.truetype(FONT, 150)
	d.text((150, int(size[1] * 0.56)), 'Lumen', font=font, fill=(255, 255, 255), anchor='ls')
	img.save(path, quality=88, optimize=True)


if __name__ == '__main__':
	for addon in ('skin.lumen', 'plugin.video.lumen'):
		out = os.path.join(ROOT, addon, 'resources')
		os.makedirs(out, exist_ok=True)
		icon(os.path.join(out, 'icon.png'))
		fanart(os.path.join(out, 'fanart.jpg'))
		print('wrote', out)
