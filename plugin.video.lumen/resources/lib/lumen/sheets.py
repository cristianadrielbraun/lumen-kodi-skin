"""Text of Home's cards as pictures: a fact card's, its panel with it, and the name on a spine (rowstyles.py).

To Kodi every line of text is a drawing of its own, and such a card has up to nine: with four of them on screen that was half of all Home asked of the graphics chip, on
every frame while the row moves. So the card's text is drawn here once, when its row is written (rowfiles.py), with the letters that Kodi would draw (letters.bin,
tools/make_letters.py) where it would draw them, and kept in addon_data/.../sheets. The card with the focus has live text, and so has any that can't be drawn
here: another font or interface size, a character that letters.bin lacks (drawn(): '').

A spine's name runs up it, and as Kodi cuts a turned text at the wrong edge, it took two (tools/build_row_styles.py spine()).

Plain Python: Kodi's own on Android has no Pillow. About 1 ms for a card on a PC.
"""
import hashlib
import json
import os
import struct
import zlib

from lumen import config

WIDTH, HEIGHT = 370, 330  # the card's right side (tools/build_row_styles.py facts())
GROUND = 0x1C, 0x1C, 0x21  # its colour there
SPINE = 300, 50  # a spine's name before it is turned
VERSION = 1  # bump after a change to the look
KEEP = 2000  # files (about 10 KB each); the ones longest unused go past that
CASE, SIGNS = 0xF0000, '()*+-:<=>@[]{}~×–—•'  # make_letters.py; the signs Inter draws higher among capitals
CLOSED = {')': '(', ']': '[', '}': '{'}
_letters = {}


def _load():
	if not _letters:
		with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'letters.bin'), 'rb') as f:
			head, bits = zlib.decompress(f.read()).split(b'\n', 1)
		at = 0
		for name, font in json.loads(head).items():
			for glyph in font['glyphs'].values():
				glyph.append(at)
				at += glyph[3] * glyph[4]
			_letters[name] = dict(font, upper=set(font['upper']), lower=set(font['lower']), bits=bits)
	return _letters


def _shaped(text, font):
	"""The text with its signs as Inter draws them there (its feature calt), or None: signs side by side, which it may join to an arrow."""
	upper, lower, out = font['upper'], font['lower'], list(text)
	for i, c in enumerate(text):
		if c not in SIGNS:
			continue
		before, after = text[i - 1:i], text[i + 1:i + 2]
		if before and before in SIGNS or after and after in SIGNS:
			return None
		opens = next((n for n in range(3, 8) if text[max(i - n, 0)] == CLOSED.get(c) and i >= n), 0)
		if opens:
			high = out[i - opens] != text[i - opens]
		elif before in upper:
			high = text[i + 1:].lstrip(' ')[:1] not in lower or len(text[i + 1:]) - len(text[i + 1:].lstrip(' ')) > 2
		elif after in upper:
			high = before not in lower
		else:
			left, right = text[:i].rstrip(' '), text[i + 1:].lstrip(' ')
			high = left[-1:] in upper and right[:1] in upper and i - len(left) < 3 and len(text) - i - 1 - len(right) < 3
		if high:
			out[i] = chr(CASE + ord(c))
	return out


def _line(rows, text, name, x, y, light, room):
	"""Draw a line of text, its top at y; light: how white, of 255. One wider than room ends in three dots, as in Kodi. False: it can't be drawn."""
	font = _load()[name]
	glyphs, bits, text = font['glyphs'], font['bits'], _shaped(text, font)
	if text is None or not all(c in glyphs for c in text):
		return False
	if sum(glyphs[c][0] for c in text) > room:
		dots, at = 3 * glyphs['.'][0], 0
		for n, c in enumerate(text):
			if at + glyphs[c][0] + dots > room:
				text = text[:n] + ['.'] * 3
				break
			at += glyphs[c][0]
	shade, end = bytes(v * light // 255 for v in range(256)), 0
	for c in text:
		advance, left, top, wide, high, at = glyphs[c]
		if wide:
			first, last, over = x + left, x + left + wide, end - x - left
			if first < 0 or last > len(rows[0]):
				return False
			for row in rows[y + top:y + top + high]:
				new = bits[at:at + wide].translate(shade)
				at += wide
				if over > 0:  # the letter before reaches into this one
					new = bytes(a + b - a * b // 255 for a, b in zip(row[first:first + over], new)) + new[over:]
				row[first:last] = new
			end = last
		x += advance
	return True


def _png(rows, ground=None):
	"""In 256 colours, from the ground's to white, or from nothing to white. A picture that could have see-through colours is one Kodi keeps as it is, not as a JPEG."""
	part = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
	colours = b''.join(bytes(g + round((255 - g) * n / 255) for g in ground) for n in range(256)) if ground else b'\xff' * 768
	return b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', len(rows[0]), len(rows), 8, 3, 0, 0, 0)) + part(b'PLTE', colours) + (b'' if ground else part(b'tRNS', bytes(range(256)))) + part(b'IDAT', zlib.compress(b''.join(b'\0' + r for r in rows), 1)) + part(b'IEND', b'')


def picture(name, facts, genre, plot):
	"""The PNG's bytes, or None."""
	rows = [bytearray(WIDTH) for _ in range(HEIGHT)]
	small = _load()['L_Small']
	lines = [(name, 'L_Header', 14, 255, 330), (facts, 'L_Small', 58, 217, 330), (genre, 'L_Small', 88, 153, 330)]  # tools/build_row_styles.py facts(): in the middle of each label
	lines += [(line, 'L_Small', 126 + n * round(small['line']), 166, 340) for n, line in enumerate(plot.split('[CR]'))]
	for text, font, y, light, room in lines:
		if '[' in text or not _line(rows, text, font, 22, y, light, room):  # [: it could be one of Kodi's marks, as [B]
			return None
	return _png(rows, GROUND)


def up(name):
	"""The same of a spine's name, white on nothing, running up."""
	rows, font = [bytearray(SPINE[0]) for _ in range(SPINE[1])], _load()['L_MenuFocus']
	if '[' in name or not _line(rows, name, 'L_MenuFocus', 0, (SPINE[1] - font['cell'] + 1) // 2, 255, SPINE[0]):
		return None
	return _png([bytes(column) for column in zip(*rows)][::-1])


def _prune(folder):
	files = sorted((e.stat().st_mtime, e.path) for e in os.scandir(folder) if e.name.endswith('.png'))
	for _, path in files[:max(len(files) - KEEP, 0)]:
		os.remove(path)


def drawn(name, label2, rating, genre, plot):
	"""The path of the card's picture, made now if it isn't there; '': the card needs live text."""
	facts = (label2 + '  •  ' if label2 else '') + ('TMDb ' + rating if rating else '')
	return _kept(picture, name, facts, genre, plot)


def spine(name):
	"""The same for the name on a spine."""
	return _kept(up, name)


def _kept(make, *texts):
	from lumen import paths
	from lumen.store import save
	if config.gui_font() != (config.FONTS[0], 1080):
		return ''
	key = hashlib.md5('\0'.join((str(VERSION), *texts)).encode('utf-8', 'replace')).hexdigest()[:20]
	folder = os.path.join(paths.PROFILE, 'sheets')
	path = os.path.join(folder, key + '.png')
	try:
		try:
			os.utime(path)
			return path
		except OSError:
			pass
		data = make(*texts)
		if not data:
			return ''
		os.makedirs(folder, exist_ok=True)
		save(path, data)
		if key.startswith('00'):
			_prune(folder)
		return path
	except OSError:
		return ''
