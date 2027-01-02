#!/usr/bin/env python3
"""Writes plugin.video.lumen/resources/lib/lumen/letters.bin: the letters of the fonts of a fact card and a spine, drawn as Kodi draws them, for lumen/sheets.py, which
makes pictures of their text. Run it when those fonts or their sizes change (needs fontTools and freetype-py).

zlib of a line of JSON, {font: {cell, base, line, upper, lower, glyphs: {character: [advance, left, top, width, height]}}}, and the letters themselves, one byte for each
pixel (0 to 255), in the order of the glyphs. cell, base, line: how high a line is to Kodi, where it stands in it, and how far it is to the next one (GUIFontTTF.cpp).
CASE + a sign: as Inter draws it among capitals; upper, lower: which characters decide that (its feature calt).
"""
import json
import os
import zlib

import freetype
from fontTools.ttLib import TTFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'plugin.video.lumen', 'resources', 'lib', 'lumen', 'letters.bin')
FONTS = {'L_Header': ('Inter-SemiBold.ttf', 30), 'L_MenuFocus': ('Inter-SemiBold.ttf', 29), 'L_Small': ('Inter-Medium.ttf', 21)}  # build_foundation.py
# Latin, Greek, Cyrillic, Vietnamese, punctuation, currency. A card with anything else keeps its live text
RANGES = (0x20, 0x7E), (0xA0, 0xAC), (0xAE, 0x17F), (0x218, 0x21B), (0x386, 0x3CE), (0x401, 0x45F), (0x490, 0x491), (0x1E9E, 0x1E9E), (0x1EA0, 0x1EF9), (0x2010, 0x2026), (0x20AC, 0x20AC), (0x2122, 0x2122)
CASE = 0xF0000


def letters(name, size):
	path = os.path.join(ROOT, 'skin.lumen', 'fonts', name)
	font, face = TTFont(path), freetype.Face(path)
	face.set_char_size(0, size * 64, 72, 72)
	cmap, order = font.getBestCmap(), font.getGlyphID
	up, down, signs = contexts(font)
	scale = size / face.units_per_EM
	base = round(max(face.bbox.yMax, face.ascender) * scale + .5)
	out, bits, upper, lower = {}, b'', '', ''
	def add(key, glyph):
		nonlocal bits
		face.load_glyph(order(glyph), freetype.FT_LOAD_TARGET_LIGHT)
		advance = round(face.glyph.advance.x / 64)
		face.glyph.render(freetype.FT_RENDER_MODE_NORMAL)
		b = face.glyph.bitmap
		out[key] = [advance, face.glyph.bitmap_left, base - face.glyph.bitmap_top, b.width, b.rows]
		bits += b''.join(bytes(b.buffer[y * b.pitch:y * b.pitch + b.width]) for y in range(b.rows))
	for first, last in RANGES:
		for code in range(first, last + 1):
			glyph = cmap.get(code)
			if not glyph:
				continue
			add(chr(code), glyph)
			upper += chr(code) if glyph in up else ''
			lower += chr(code) if glyph in down else ''
			if glyph in signs:
				add(chr(CASE + code), signs[glyph])
	return {'cell': base - round(min(face.bbox.yMin, face.descender) * scale - .5), 'base': base, 'line': face.size.height / 64, 'upper': upper, 'lower': lower, 'glyphs': out}, bits


def contexts(font):
	"""(what counts as a capital, as a small letter, {sign: the same among capitals}) of calt."""
	gsub = font['GSUB'].table
	look = lambda i: [getattr(s, 'ExtSubTable', s) for s in gsub.LookupList.Lookup[i].SubTable]
	for feature in gsub.FeatureList.FeatureRecord:
		if feature.FeatureTag == 'calt':
			for i in feature.Feature.LookupListIndex:
				for rule in look(i):
					ahead, before = getattr(rule, 'LookAheadCoverage', []), getattr(rule, 'BacktrackCoverage', [])
					if len(ahead) == len(before) == 1 and len(rule.InputCoverage[0].glyphs) > 20 and not rule.SubstLookupRecord and 'H' in before[0].glyphs:
						return set(before[0].glyphs), set(ahead[0].glyphs), {k: v for s in look(next(r for r in look(i) if r.SubstLookupRecord).SubstLookupRecord[0].LookupListIndex) for k, v in s.mapping.items()}
	raise SystemExit('calt is not as it was: lumen/sheets.py case()')


def main():
	head, bits = {}, b''
	for key, (name, size) in FONTS.items():
		head[key], more = letters(name, size)
		bits += more
	with open(OUT, 'wb') as f:
		f.write(zlib.compress(json.dumps(head, ensure_ascii=False, separators=(',', ':')).encode() + b'\n' + bits, 9))
	print('%s: %d KB, %s' % (os.path.relpath(OUT, ROOT), os.path.getsize(OUT) // 1024, {k: (len(v['glyphs']), v['cell'], v['base'], v['line']) for k, v in head.items()}))


if __name__ == '__main__':
	main()
