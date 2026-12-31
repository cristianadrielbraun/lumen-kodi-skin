#!/usr/bin/env python3
"""The cover of the playlist Liked songs (plugin.video.lumen lumen/liked.py): a white heart on a warm colour. Writes plugin.video.lumen/resources/liked.png,
and liked_ground.png, the colour alone.

Run: python3 tools/make_liked_cover.py. One picture for all corners: the skin cuts them, as those of any cover."""
import os

import numpy as np
from PIL import Image, ImageDraw

import lumen_icons as art

SIDE, FINE = 540, 4
FROM, TO = (0xFF, 0x9A, 0x86), (0xC2, 0x35, 0x2B)  # top left, bottom right


def cover(heart=True):
	y, x = np.mgrid[0:SIDE, 0:SIDE] / (SIDE - 1)
	k = np.clip((.5 * x + .87 * y) / 1.37, 0, 1)[..., None]
	ground = Image.fromarray(np.round(np.array(FROM) * (1 - k) + np.array(TO) * k).astype('uint8'))
	if not heart:
		return ground
	mask = Image.new('L', (SIDE * FINE,) * 2)
	shape = art.heart(SIDE / 2, SIDE / 2 + 6, SIDE * .235)
	ImageDraw.Draw(mask).polygon([(a * FINE, b * FINE) for a, b in shape.exterior.coords], fill=255)
	ground.paste((255, 255, 255), mask=mask.resize((SIDE, SIDE), Image.BOX))
	return ground


if __name__ == '__main__':
	folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'plugin.video.lumen', 'resources')
	cover().save(os.path.join(folder, 'liked.png'), optimize=True)
	cover(False).save(os.path.join(folder, 'liked_ground.png'), optimize=True)
	print(folder)
