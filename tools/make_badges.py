#!/usr/bin/env python3
"""Download state badges for the cards (skin.lumen/media/lumen/dl_*.png): a coloured disc with one of Lumen's icons
(tools/icons, rendered by make_textures.icon) on it. done: green, arrow into a tray; downloading: blue, arrow (pulses
in the skin); queued: dark with a white ring, clock; failed: red, "!". local, a title you have in Kodi's library: dark glass
with a thin grey ring, a drive, quieter than a download's, as a library's owner sees it on many cards."""
import os
from PIL import Image, ImageDraw

from make_textures import icon

OUT = os.path.join(os.path.dirname(__file__), '..', 'skin.lumen', 'media', 'lumen')
SIZE, K = 88, 4
S = SIZE * K
WHITE = (255, 255, 255, 255)


def badge(name, fill, glyph, outline=None, stroke=2.4, ring=6, box=52):
	im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
	d = ImageDraw.Draw(im)
	d.ellipse((2 * K, 2 * K, S - 2 * K, S - 2 * K), fill=fill)
	if outline:
		d.ellipse((2 * K, 2 * K, S - 2 * K, S - 2 * K), outline=outline, width=ring * K)
	im = im.resize((SIZE, SIZE), Image.BOX)
	im.alpha_composite(icon(glyph, SIZE, WHITE, stroke, box=box))
	im.save(os.path.join(OUT, name))


badge('dl_done.png', (34, 197, 94, 255), 'download')  # green
badge('dl_active.png', (59, 130, 246, 255), 'arrow_down')  # blue
badge('dl_queued.png', (20, 20, 24, 215), 'clock', outline=WHITE)  # dark, white ring
badge('dl_failed.png', (239, 68, 68, 255), 'alert', stroke=2.8)  # red
badge('dl_local.png', (20, 20, 24, 200), 'drive', outline=(138, 138, 140, 226), stroke=2, ring=4, box=56)  # dark, thin ring
# the subtitles chip next to them (subs_chip.png) is drawn by make_textures.py: its corners follow the Corners setting
print('badges written')
