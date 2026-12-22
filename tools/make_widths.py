#!/usr/bin/env python3
"""Writes plugin.video.lumen/resources/lib/lumen/widths.json: how wide each character of the skin's fonts is, for lumen/wrap.py, which
breaks plots into lines before Kodi gets them. Run it when a font of the skin changes (needs fontTools).

	{font file: {"em": units per em, "widths": {units: "the characters this wide"}}}

arial.ttf is Kodi's own (the skin's second font set), taken from the Kodi installed here.
"""
import collections
import json
import os
import sys

from fontTools.ttLib import TTFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'plugin.video.lumen', 'resources', 'lib', 'lumen', 'widths.json')
KODI = ('/usr/share/kodi/media/Fonts/arial.ttf', '/var/lib/flatpak/app/tv.kodi.Kodi/current/active/files/share/kodi/media/Fonts/arial.ttf')
# Latin, Greek, Cyrillic, Hebrew, Arabic, Devanagari, Thai, more Latin and Greek, punctuation, currency, letter-like. The rest counts as
# one em wide, which the Chinese, Japanese and Korean characters are.
RANGES = ((0x20, 0x52F), (0x590, 0x6FF), (0x900, 0x97F), (0xE00, 0xE7F), (0x1E00, 0x1FFF), (0x2000, 0x206F), (0x20A0, 0x20BF), (0x2100, 0x214F))


def widths(path):
	font = TTFont(path)
	cmap, advance = font.getBestCmap(), font['hmtx']
	out = collections.defaultdict(str)
	for first, last in RANGES:
		for code in range(first, last + 1):
			if code in cmap:
				out[advance[cmap[code]][0]] += chr(code)
	return {'em': font['head'].unitsPerEm, 'widths': {str(k): out[k] for k in sorted(out)}}


def main():
	arial = next((p for p in KODI if os.path.exists(p)), None)
	if not arial:
		sys.exit('no Kodi here to take arial.ttf from')
	fonts = [os.path.join(ROOT, 'skin.lumen', 'fonts', f) for f in ('Inter-Regular.ttf', 'Inter-Medium.ttf')] + [arial]
	with open(OUT, 'w', encoding='utf-8') as f:
		json.dump({os.path.basename(p): widths(p) for p in fonts}, f, ensure_ascii=False, separators=(',', ':'))
	print('%s: %d KB' % (os.path.relpath(OUT, ROOT), os.path.getsize(OUT) // 1024))


if __name__ == '__main__':
	main()
