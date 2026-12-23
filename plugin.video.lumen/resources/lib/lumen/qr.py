"""A QR code as a picture, in plain Python: the address MDBList's sign-in is approved at (signin.py), for a phone's camera. Made here,
so the code on the screen isn't sent to a website that draws it.

Bytes, error correction M, sizes 1 to 6: up to 106 characters. ISO/IEC 18004 has the names and numbers used below.
"""
import struct
import zlib

# size: (data bytes, blocks they are split in, correction bytes of each block)
SIZES = {1: (16, 1, 10), 2: (28, 1, 16), 3: (44, 1, 26), 4: (64, 2, 18), 5: (86, 2, 24), 6: (108, 4, 16)}
MASKS = (lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0, lambda x, y: (x + y) % 3 == 0,
         lambda x, y: (y // 2 + x // 3) % 2 == 0, lambda x, y: x * y % 2 + x * y % 3 == 0,
         lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0, lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0)


def _times(a, b):
	"""a x b in the field the correction bytes are reckoned in (256 values, modulo x^8 + x^4 + x^3 + x^2 + 1)."""
	out = 0
	while b:
		if b & 1:
			out ^= a
		a = a << 1 ^ (0x11d if a & 0x80 else 0)
		b >>= 1
	return out


def _correction(data, count):
	"""The count bytes that let a reader mend the block."""
	divisor, root = [0] * (count - 1) + [1], 1
	for _ in range(count):
		divisor = [_times(d, root) ^ (divisor[i + 1] if i + 1 < count else 0) for i, d in enumerate(divisor)]
		root = _times(root, 2)
	left = [0] * count
	for byte in data:
		factor = byte ^ left.pop(0)
		left.append(0)
		left = [a ^ _times(d, factor) for a, d in zip(left, divisor)]
	return left


def _codewords(text):
	"""(size, the bytes to draw)."""
	data = text.encode()
	size = next((s for s, (room, _, _) in SIZES.items() if len(data) + 2 <= room), None)
	if not size:
		raise ValueError('too long for a QR code: %d bytes' % len(data))
	room, blocks, count = SIZES[size]
	bits = (4 << 8 | len(data)) << 8 * len(data) | int.from_bytes(data, 'big')  # what follows is bytes, how many, the bytes
	out = list((bits << 4).to_bytes(len(data) + 2, 'big'))  # and the end: four zeros
	out += [(0xec, 0x11)[i % 2] for i in range(room - len(out))]
	each = room // blocks
	parts = [out[i * each:(i + 1) * each] for i in range(blocks)]
	return size, [b for group in (parts, [_correction(p, count) for p in parts]) for column in zip(*group) for b in column]


def _ugly(grid):
	"""How hard the drawing is to read: long runs of one colour, and squares of one colour."""
	score, side = 0, len(grid)
	for lines in (grid, list(zip(*grid))):
		for line in lines:
			run = 1
			for a, b in zip(line, list(line[1:]) + [None]):
				if a == b:
					run += 1
				else:
					score, run = score + (run - 2 if run >= 5 else 0), 1
	return score + 3 * sum(grid[y][x] == grid[y][x + 1] == grid[y + 1][x] == grid[y + 1][x + 1] for y in range(side - 1) for x in range(side - 1))


def grid(text):
	"""The QR code of text: rows of True (dark) and False."""
	size, words = _codewords(text)
	side = 17 + 4 * size
	fixed = {}  # (x, y): dark, of what isn't data

	def square(cx, cy, reach, dark):
		for y in range(cy - reach, cy + reach + 1):
			for x in range(cx - reach, cx + reach + 1):
				if 0 <= x < side and 0 <= y < side:
					fixed[x, y] = dark(max(abs(x - cx), abs(y - cy)))

	for i in range(side):
		fixed[i, 6] = fixed[6, i] = i % 2 == 0
	if size > 1:
		square(side - 7, side - 7, 2, lambda d: d != 1)
	for cx, cy in ((3, 3), (side - 4, 3), (3, side - 4)):
		square(cx, cy, 4, lambda d: d not in (2, 4))
	# where the 15 bits that name the mask go, twice; and a dark spot that is always there
	near = [(8, i) for i in (0, 1, 2, 3, 4, 5, 7, 8)] + [(i, 8) for i in (7, 5, 4, 3, 2, 1, 0)]
	far = [(side - 1 - i, 8) for i in range(8)] + [(8, side - 7 + i) for i in range(7)]
	fixed.update(dict.fromkeys(near + far, False))
	fixed[8, side - 8] = True

	path = []  # the data's way: up and down in columns two wide, from the right
	for n, right in enumerate([x for x in range(side - 1, 0, -2) if x > 6] + [5, 3, 1]):
		for y in range(side) if n % 2 else range(side - 1, -1, -1):
			path += [(x, y) for x in (right, right - 1) if (x, y) not in fixed]
	bits = [byte >> i & 1 for byte in words for i in range(7, -1, -1)]
	bits += [0] * (len(path) - len(bits))

	best = None
	for number, mask in enumerate(MASKS):
		cells = dict(fixed)
		cells.update({at: bool(bit) != mask(*at) for at, bit in zip(path, bits)})
		name = number << 10  # correction M is 00
		for i in range(4, -1, -1):
			name ^= 0x537 << i if name >> 10 + i & 1 else 0
		name = (number << 10 | name) ^ 0x5412
		for places in (near, far):
			cells.update({at: bool(name >> i & 1) for i, at in enumerate(places)})
		drawn = [[cells[x, y] for x in range(side)] for y in range(side)]
		score = _ugly(drawn)
		if best is None or score < best[0]:
			best = score, drawn
	return best[1]


def png(text, dot=12, margin=2):
	"""The code as a PNG, black on white: dot pixels to each of its squares, and a margin of so many squares."""
	rows = grid(text)
	side = (len(rows) + 2 * margin) * dot
	blank = b'\xff' * margin * dot
	lines = [b'\0' + b'\xff' * side] * margin * dot
	for row in rows:
		lines += [b'\0' + blank + b''.join((b'\0' if dark else b'\xff') * dot for dark in row) + blank] * dot
	lines += [b'\0' + b'\xff' * side] * margin * dot

	def chunk(kind, data):
		return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
	return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', side, side, 8, 0, 0, 0, 0)) + chunk(
		b'IDAT', zlib.compress(b''.join(lines), 9)) + chunk(b'IEND', b'')
