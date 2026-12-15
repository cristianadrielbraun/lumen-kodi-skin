#!/usr/bin/env python3
"""Download state badges for the cards (skin.lumen/media/lumen/dl_*.png): drawn at 4x and downsampled.
done: green + arrow into tray, downloading: blue + arrow (pulses in the skin), queued: dark + outline + clock,
failed: red + "!"."""
import os
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(__file__), '..', 'skin.lumen', 'media', 'lumen')
SIZE, K = 88, 4
S = SIZE * K
WHITE = (255, 255, 255, 255)


def disc(fill, outline=None):
	im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
	d = ImageDraw.Draw(im)
	d.ellipse((2 * K, 2 * K, S - 2 * K, S - 2 * K), fill=fill)
	if outline:
		d.ellipse((2 * K, 2 * K, S - 2 * K, S - 2 * K), outline=outline, width=6 * K)
	return im, d


def arrow(d, tray):
	w = 8 * K
	c = S // 2
	top, tip = 20 * K, (52 if tray else 60) * K
	d.line((c, top, c, tip), fill=WHITE, width=w)
	head = 15 * K
	d.line((c - head, tip - head, c, tip), fill=WHITE, width=w, joint='curve')
	d.line((c + head, tip - head, c, tip), fill=WHITE, width=w, joint='curve')
	for x, y in ((c, tip), (c - head, tip - head), (c + head, tip - head), (c, top)):
		d.ellipse((x - w // 2, y - w // 2, x + w // 2, y + w // 2), fill=WHITE)
	if tray:
		y = 66 * K
		d.line((24 * K, y, S - 24 * K, y), fill=WHITE, width=w)
		for x in (24 * K, S - 24 * K):
			d.ellipse((x - w // 2, y - w // 2, x + w // 2, y + w // 2), fill=WHITE)


def save(im, name):
	im.resize((SIZE, SIZE), Image.LANCZOS).save(os.path.join(OUT, name))


im, d = disc((34, 197, 94, 255))  # green
arrow(d, tray=True)
save(im, 'dl_done.png')

im, d = disc((59, 130, 246, 255))  # blue
arrow(d, tray=False)
save(im, 'dl_active.png')

im, d = disc((20, 20, 24, 215), outline=WHITE)  # dark, white ring, clock
c, w = S // 2, 7 * K
d.ellipse((c - w // 2, c - w // 2, c + w // 2, c + w // 2), fill=WHITE)
d.line((c, c, c, 24 * K), fill=WHITE, width=w)
d.line((c, c, c + 16 * K, c + 8 * K), fill=WHITE, width=w)
for x, y in ((c, 24 * K), (c + 16 * K, c + 8 * K)):
	d.ellipse((x - w // 2, y - w // 2, x + w // 2, y + w // 2), fill=WHITE)
save(im, 'dl_queued.png')

im, d = disc((239, 68, 68, 255))  # red, "!"
c, w = S // 2, 10 * K
d.rounded_rectangle((c - w // 2, 20 * K, c + w // 2, 54 * K), radius=w // 2, fill=WHITE)
d.ellipse((c - w // 2 - K, 61 * K, c + w // 2 + K, 61 * K + w + 2 * K), fill=WHITE)
save(im, 'dl_failed.png')
# the subtitles chip next to them (subs_chip.png) is drawn by make_textures.py: its corners follow the Corners setting
print('badges written')
