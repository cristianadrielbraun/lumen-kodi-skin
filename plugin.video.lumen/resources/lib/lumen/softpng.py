"""A small picture softened and stretched to 4 times its size, as a PNG, in plain Python.

Kodi stretches a picture with linear filtering: from a tiny one (TMDb's 92 px still read at 23 x 13) that leaves a grid
of creases, plain to see on a full-screen backdrop. This does the stretch smoothly first: a [1 2 1] pass both ways, then
two x2 passes of (5, 10, 1) / 16 and (1, 10, 5) / 16 (a smooth spline); Kodi's linear stretch of the result shows no
grid.

The picture is packed in a few big ints, several bits a value, so each pass is a handful of C-speed operations on all of
it rather than a Python loop over its pixels: about 2.7 ms on the box for 92 x 52, zlib included. Rows go out with PNG's
Up filter (each row less the one above), made the same way, which keeps the file at about 5 KB.

soften() adds [1 2 1] passes before, for a wider blur (the top bar's glass), and png(crop=...) keeps a part of the
result.
"""
import struct
import zlib

PAD = 3  # pixels repeated at each end of a row: the horizontal pass reads three either side
# The [1 2 1] / 4 pass and the two x2 passes in one: the 4 new pixels of each pixel, weights on pixels -3..+3, / 1024
PHASES = ((5, 111, 342, 386, 165, 15, 0), (1, 67, 286, 410, 225, 35, 0),
          (0, 35, 225, 410, 286, 67, 1), (0, 15, 165, 386, 342, 111, 5))
_CONSTS = {}


def _lanes(data, size, at):
	"""Bytes -> an int with each byte at byte `at` of a `size`-byte value."""
	buf = bytearray(size * len(data))
	buf[at::size] = data
	return int.from_bytes(buf, 'little')


def _consts(n, size, at):
	"""For n values of `size` bytes whose whole part is byte `at`: + 0.5 (rounding), the whole parts' mask, and 256 of
	each whole part (so the Up filter's differences don't borrow from the next value: the 1 lands in its low byte)."""
	key = (n, size, at)
	if key not in _CONSTS:
		_CONSTS[key] = (_lanes(b'\x80' * n, size, at - 1), _lanes(b'\xff' * n, size, at),
		                _lanes(b'\x01' * n, size, 0) << 8 * size)
	return _CONSTS[key]


def soften(width, height, pixels, passes):
	"""[1 2 1] passes both ways over flat r, g, b values (edges repeated), rounded: a wider blur before png()."""
	w3 = 3 * width
	rows = [pixels[y * w3:(y + 1) * w3] for y in range(height)]
	last = height - 1
	for _ in range(passes):
		out = []
		for y, mid in enumerate(rows):
			col = [a + 2 * b + c for a, b, c in zip(rows[y - 1 if y else 0], mid, rows[y + 1 if y < last else last])]
			out.append([(a + 2 * b + c + 8) >> 4 for a, b, c in zip(col[:3] + col[:-3], col, col[3:] + col[-3:])])
		rows = out
	return [v for row in rows for v in row]


def _stretch(width, height, pixels):
	"""The softened picture at 4 x the size: (values a row, values a group, bits a row, the groups' mask, the four
	groups of rows: row 4y + k is row y of group k, each value's whole part in byte 1 of 16 bits)."""
	w3 = 3 * width
	vals = []
	for y in range(height):
		row = pixels[y * w3:(y + 1) * w3]
		vals += row[:3] * PAD + row + row[-3:] * PAD
	n = len(vals)
	# 24 bits a value: [1 2 1] down the columns (x 4), then 4 pixels from each (x 1024 x 16): the result's whole part
	# is byte 2 of each value. A row's first and last pixels take neighbours from the rows around: only the padding.
	x = _lanes(bytes(vals), 3, 0)
	rb = 72 * (width + 2 * PAD)  # bits a row
	full = (1 << (24 * n)) - 1
	last = rb * (height - 1)
	x = (((x << rb) & full) | (x & ((1 << rb) - 1))) + 2 * x + ((x >> rb) | ((x >> last) << last))
	near = [(x << 216) & full, (x << 144) & full, (x << 72) & full, x, x >> 72, x >> 144, x >> 216]  # pixels -3..+3
	half = _consts(n, 3, 2)[0]
	phases = [(sum(16 * w * v for w, v in zip(ws, near) if w) + half).to_bytes(3 * n, 'little')[2::3] for ws in PHASES]
	wide = bytearray(4 * n)
	for p, values in enumerate(phases):
		for c in range(3):
			wide[3 * p + c::12] = values[c::3]
	line, skip, m = 4 * (w3 + 6 * PAD), 12 * PAD, 4 * w3
	rows = b''.join(wide[y + skip:y + skip + m] for y in range(0, line * height, line))
	# 16 bits a value: the two x2 passes down the columns (x 256), the second kept as four groups of rows (row 4y + k
	# in group k) so no big int is rebuilt from bytes; the first and last row repeated
	n = m * height
	x = _lanes(rows, 2, 0)
	rb = 16 * m
	full = (1 << (16 * n)) - 1
	last = rb * (height - 1)
	up = ((x << rb) & full) | (x & ((1 << rb) - 1))
	down = (x >> rb) | ((x >> last) << last)
	ten = 10 * x
	a = 5 * up + ten + down  # row y - 1/4
	b = up + ten + 5 * down  # row y + 1/4
	b_up = ((b << rb) & full) | (a & ((1 << rb) - 1))  # the row before each a
	a_down = (a >> rb) | ((b >> last) << last)  # the row after each b
	ten_a, ten_b = 10 * a, 10 * b
	half, whole, _ = _consts(n, 2, 1)
	groups = [(5 * b_up + ten_a + b + half) & whole, (b_up + ten_a + 5 * b + half) & whole,
	          (5 * a + ten_b + a_down + half) & whole, (a + ten_b + 5 * a_down + half) & whole]
	return m, n, rb, full, groups


def _scanlines(width, height, pixels):
	"""PNG scanlines (Up filter) of the softened picture at 4 x the size."""
	m, n, rb, full, groups = _stretch(width, height, pixels)
	borrow = _consts(n, 2, 1)[2]
	above = [(groups[3] << rb) & full] + groups[:3]  # each row's PNG row above (zeros above the first)
	out = [(g + borrow - u).to_bytes(2 * n + 1, 'little')[1::2] for g, u in zip(groups, above)]
	return b''.join(b'\x02' + out[k][y:y + m] for y in range(0, n, m) for k in range(4))


def _cropped(width, height, pixels, crop):
	"""PNG scanlines (no filter) of the part crop = (x0, y0, x1, y1) of the softened picture at 4 x the size."""
	m, n, _, _, groups = _stretch(width, height, pixels)
	rows = [g.to_bytes(2 * n, 'little')[1::2] for g in groups]
	x0, y0, x1, y1 = crop
	return b''.join(b'\x00' + rows[r % 4][r // 4 * m + 3 * x0:r // 4 * m + 3 * x1] for r in range(y0, y1))


def png(width, height, pixels, crop=None):
	"""Flat r, g, b values (0..255), row by row -> the PNG's bytes: 4 width x 4 height, or the part crop = (x0, y0, x1,
	y1) of it."""
	def chunk(kind, body):
		return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xFFFFFFFF)
	if crop:
		size, scan = (crop[2] - crop[0], crop[3] - crop[1]), _cropped(width, height, pixels, crop)
	else:
		size, scan = (4 * width, 4 * height), _scanlines(width, height, pixels)
	return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size[0], size[1], 8, 2, 0, 0, 0)) +
	        chunk(b'IDAT', zlib.compress(scan, 1)) + chunk(b'IEND', b''))
