"""A JPEG at 1/4 of its size, in plain Python: no Pillow, which Kodi's Python lacks on Android and Windows.

A JPEG stores each 8 x 8 block as frequencies. The lowest four (the block's average, and its first horizontal, vertical
and diagonal change) are enough for the average of each 4 x 4 quarter of the block, so this reads only those: it walks
the Huffman stream (12-bit lookups; the rest of a block skipped two symbols per lookup), with no IDCT, and returns one
RGB pixel per 4 x 4 pixels. Off by a few levels from a full decode (the higher frequencies that are left out), which a
blur hides. On the box TMDb's 92 px still (about 3 KB, 23 x 13 once read) takes about 10 ms, plus about 10 ms for the
tables once per Kodi call; importing Pillow takes 130 ms there (on top of urllib, which a call loads anyway).

Baseline JPEGs: as above. Progressive ones (TMDb's CDN serves both): only the first scans, which hold the averages,
are read; each block's four quarters then get its average. Arithmetic-coded, lossless and hierarchical JPEGs raise
Unsupported, as does a damaged file.
"""
import struct


class Unsupported(Exception):
	pass


_LUTS = {}  # Huffman tables already built, by their DHT bytes: an encoder's tables are often the same from file to file
MASK = 0xFFFFFFFFFFFFFFFF
# A quarter's average of the first cosine (over the first 4 of 8 samples: 0.64073), with the IDCT's C(1) C(0) / 4 for a
# horizontal or vertical change, and 1/4 for the diagonal one; in 16.16 fixed point.
EDGE = int(round(0.70711 * 0.64073 / 4 * 65536))
DIAG = int(round(0.64073 * 0.64073 / 4 * 65536))
BITS = 12  # lookup window: longer codes (rare symbols) take the slow way
SLOW = 4096  # in a skip table: the symbol doesn't fit in BITS with its value: decode it one step at a time
OFF = 1024  # clamp table offset
CLAMP = [0] * OFF + list(range(256)) + [255] * (OFF + 256)  # CLAMP[v + OFF] = v clamped to 0..255
CENTRE = int((128.5 + OFF) * 65536)  # the level shift, rounding and clamp offset, in 16.16 fixed point
_CONVERT = {}  # colour conversion tables by level


def _lut(spec, ac):
	"""DHT counts + symbols -> (table, longer, skip). table: the next BITS bits -> (code length << 8) | symbol, or 0 when
	the code is longer (looked up in longer: {(length, code): symbol}) or no code. For an AC table, skip: the next BITS
	bits -> the bits used by one or two whole symbols (codes and values) | the positions they advance << 5 (64 for the
	end of the block, 16 for a run of 16 zeros), or SLOW << 5. Built with slices and map() only: a Python loop over
	every entry would cost more than decoding a still."""
	if (spec, ac) in _LUTS:
		return _LUTS[(spec, ac)]
	counts, symbols = spec[:16], spec[16:]
	lut = [0] * (1 << BITS)
	longer, codes = {}, []
	code = k = 0
	for length in range(1, 17):
		for _ in range(counts[length - 1]):
			rs = symbols[k]
			if length <= BITS:
				lut[code << (BITS - length):(code + 1) << (BITS - length)] = [(length << 8) | rs] * (1 << (BITS - length))
				codes.append((code, length, rs, length + (rs & 15)))
			else:
				longer[(length, code)] = rs
			code += 1
			k += 1
		code <<= 1
	skip = None
	if ac:
		def one(bits, empty):  # windows of this many bits -> the first symbol, when it fits whole in them
			table = [empty] * (1 << bits)
			for c, length, rs, used in codes:
				if used <= bits:
					adv = 64 if rs == 0 else (rs >> 4) + 1 if rs & 15 else 16
					table[c << (bits - length):(c + 1) << (bits - length)] = [used | (adv << 5)] * (1 << (bits - length))
			return table
		skip = one(BITS, SLOW << 5)
		rest = {}
		for c, length, rs, used in codes:  # a second symbol after the first, when both fit
			if rs == 0 or used >= BITS:
				continue
			if BITS - used not in rest:
				rest[BITS - used] = one(BITS - used, 0)
			first = skip[c << (BITS - length)]
			skip[c << (BITS - length):(c + 1) << (BITS - length)] = list(map(first.__add__, rest[BITS - used])) * (
				1 << (rs & 15))
	_LUTS[(spec, ac)] = lut, longer, skip
	return lut, longer, skip


def _long(longer, acc, n):
	"""A code longer than BITS bits (the window holds at least 32): (length << 8) | symbol."""
	for length in range(BITS + 1, 17):
		rs = longer.get((length, (acc >> (n - length)) & ((1 << length) - 1)))
		if rs is not None:
			return (length << 8) | rs
	raise Unsupported('bad Huffman code')


def size(data):
	"""(width, height) from the frame header."""
	i = 2
	while i < len(data) - 8:
		if data[i] != 0xFF:
			i += 1
			continue
		marker = data[i + 1]
		if marker in (0xFF, 0x00, 0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
			i += 1 if marker == 0xFF else 2
			continue
		if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
			height, width = struct.unpack('>HH', data[i + 5:i + 9])
			return width, height
		if marker in (0xD9, 0xDA):
			break
		i += 2 + struct.unpack('>H', data[i + 2:i + 4])[0]
	raise Unsupported('no frame header')


def quarters(data, level=256, rows=None):
	"""(width, height, [r, g, b, r, g, b, ...] row by row): one pixel per 4 x 4 pixels of a JPEG. level: the brightness,
	/ 256. rows: only the picture's top rows are needed (pixels): decoding stops after the block rows that hold them,
	and the height returned covers those blocks."""
	if data[:2] != b'\xff\xd8':
		raise Unsupported('not a JPEG')
	i, quant, tables, frame, restart, progressive, grids = 2, {}, {}, None, 0, False, {}
	while i < len(data) - 1:
		if data[i] != 0xFF:
			i += 1
			continue
		marker = data[i + 1]
		if marker in (0xFF, 0x00, 0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
			i += 1 if marker == 0xFF else 2
			continue
		if marker == 0xD9:
			break
		length = struct.unpack('>H', data[i + 2:i + 4])[0]
		seg = data[i + 4:i + 2 + length]
		i += 2 + length
		if marker == 0xDB:  # quantisation tables: the steps of the first five frequencies (zigzag order) matter
			j = 0
			while j < len(seg):
				wide, tid = seg[j] >> 4, seg[j] & 15
				quant[tid] = list(struct.unpack('>5H', seg[j + 1:j + 11])) if wide else list(seg[j + 1:j + 6])
				j += 1 + 64 * (2 if wide else 1)
		elif marker == 0xC4:
			j = 0
			while j < len(seg):
				n = sum(seg[j + 1:j + 17])
				tables[(seg[j] >> 4, seg[j] & 15)] = _lut(bytes(seg[j + 1:j + 17 + n]), seg[j] >> 4)
				j += 17 + n
		elif marker == 0xDD:
			restart = struct.unpack('>H', seg[:2])[0]
		elif marker in (0xC0, 0xC1, 0xC2):
			height, width, count = struct.unpack('>HHB', seg[1:6])
			comps = [(seg[6 + 3 * k], seg[7 + 3 * k] >> 4, seg[7 + 3 * k] & 15, seg[8 + 3 * k]) for k in range(count)]
			if count not in (1, 3) or not width or not height or any(not c[1] or not c[2] for c in comps):
				raise Unsupported('%d components' % count)
			if rows:  # the blocks below aren't read: the frame ends with the ones that hold the top rows
				vmax = 8 * max(c[2] for c in comps)
				height = min(height, -(-rows // vmax) * vmax)
			frame, progressive = (width, height, comps), marker == 0xC2
		elif 0xC3 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
			raise Unsupported('SOF %x' % marker)
		elif marker == 0xDA:
			if not frame:
				raise Unsupported('no frame header')
			n = seg[0]
			scan = [(seg[1 + 2 * k], seg[2 + 2 * k] >> 4, seg[2 + 2 * k] & 15) for k in range(n)]  # id, DC, AC table
			ss, ah, al = seg[1 + 2 * n], seg[3 + 2 * n] >> 4, seg[3 + 2 * n] & 15
			parts, i = _entropy(data, i)
			if not progressive or (ss == 0 and ah == 0):  # a baseline scan, or a progressive one's first averages
				_decode(parts, frame, quant, tables, scan, restart, not progressive, al, grids)
				if all(c[0] in grids for c in frame[2]):
					return _pixels(frame, grids, level)
	raise Unsupported('no image data')


def _entropy(data, i):
	"""(the scan's coded bytes cut at each restart marker, stuffing removed; where the next marker starts)."""
	parts, cur, n = [], bytearray(), len(data)
	while i < n:
		j = data.find(b'\xff', i)
		if j < 0 or j + 1 >= n:
			cur += data[i:]
			i = n
			break
		cur += data[i:j]
		nxt = data[j + 1]
		if nxt == 0:
			cur.append(0xFF)
			i = j + 2
		elif 0xD0 <= nxt <= 0xD7:
			parts.append(bytes(cur))
			cur = bytearray()
			i = j + 2
		elif nxt == 0xFF:  # fill byte
			i = j + 1
		else:
			i = j  # end of the scan
			break
	parts.append(bytes(cur))
	return parts, i


def _decode(parts, frame, quant, tables, scan, restart, baseline, al, grids):
	"""One scan into grids {component id: rows of [DC, zigzag 1..4]}, dequantised, in the component's own blocks."""
	width, height, comps = frame
	info = {c[0]: c for c in comps}
	hmax, vmax = max(c[1] for c in comps), max(c[2] for c in comps)
	mcux, mcuy = -(-width // (8 * hmax)), -(-height // (8 * vmax))
	units = []
	for cid, td, ta in scan:
		if cid not in info or (0, td) not in tables or info[cid][3] not in quant or (baseline and (1, ta) not in tables):
			raise Unsupported('missing table')
		_, h, v, tq = info[cid]
		grid = grids.setdefault(cid, [[None] * (mcux * h) for _ in range(mcuy * v)])
		q = quant[tq]
		# baseline: each block's AC coefficients follow its DC one; progressive first scans: DC only
		act, along, skip = tables[(1, ta)] if baseline else (None, None, None)
		units.append((tables[(0, td)][0], tables[(0, td)][1], act, along, skip, q[0] << al, q))
	if len(units) == 1:  # a scan of one component: its blocks in raster order, its own size
		_, h, v, _ = info[scan[0][0]]
		grid = grids[scan[0][0]]
		cw, ch = -(-width * h // hmax), -(-height * v // vmax)  # the component's size in pixels
		order = [[(0, grid[y], x)] for y in range(-(-ch // 8)) for x in range(-(-cw // 8))]
	else:  # interleaved: MCU by MCU, each component's h x v blocks in turn
		order = [[(u, grids[cid][my * info[cid][2] + by], mx * info[cid][1] + bx) for u, (cid, _, _) in enumerate(scan)
		          for by in range(info[cid][2]) for bx in range(info[cid][1])]
		         for my in range(mcuy) for mx in range(mcux)]
	per = restart or len(order)
	slow, shift, window = SLOW, BITS, (1 << BITS) - 1
	done = 0
	for part in parts:
		if done >= len(order):
			break
		# the bits as 32-bit words (zeros past the end), read 32 at a time into a 64-bit window
		words = struct.unpack('>%dI' % (len(part) // 4 + 3), part + bytes(12 - len(part) % 4))
		wi, acc, n = 0, 0, 0
		pred = [0] * len(units)
		for group in order[done:done + per]:
			for u, row, x in group:
				dct, dlong, act, along, skip, step, q = units[u]
				if n < 32:
					acc = ((acc << 32) | words[wi]) & MASK
					wi += 1
					n += 32
				e = dct[(acc >> (n - shift)) & window] or _long(dlong, acc, n)
				s = e & 15
				n -= (e >> 8) + s
				if s:
					val = (acc >> n) & ((1 << s) - 1)
					if val < 1 << (s - 1):
						val -= (1 << s) - 1
					pred[u] += val
				cell = row[x] = [pred[u] * step, 0, 0, 0, 0]
				if act:
					k = 1
					while k <= 4:  # the kept frequencies, one symbol at a time
						if n < 32:
							acc = ((acc << 32) | words[wi]) & MASK
							wi += 1
							n += 32
						e = act[(acc >> (n - shift)) & window] or _long(along, acc, n)
						s = e & 15
						if s:
							k += (e >> 4) & 15
							n -= (e >> 8) + s  # the code, then the coefficient's own bits
							if k <= 4:
								val = (acc >> n) & ((1 << s) - 1)
								if val < 1 << (s - 1):
									val -= (1 << s) - 1
								cell[k] = val * q[k]
							k += 1
						else:
							n -= e >> 8
							k += 16 if e & 0xF0 == 0xF0 else 64  # 16 zeros, or the end of the block
					while k < 48:  # the rest is skipped, one lookup per one or two symbols (the first can't end the block here)
						if n < shift:
							acc = ((acc << 32) | words[wi]) & MASK
							wi += 1
							n += 32
						e = skip[(acc >> (n - shift)) & window]
						n -= e & 31
						k += e >> 5
						if k >= slow:  # a longer symbol
							k -= slow
							if n < 32:
								acc = ((acc << 32) | words[wi]) & MASK
								wi += 1
								n += 32
							e = act[(acc >> (n - shift)) & window] or _long(along, acc, n)
							n -= (e >> 8) + (e & 15)
							k += ((e >> 4) & 15) + 1 if e & 15 else 16 if e & 0xF0 == 0xF0 else 64
					while k < 64:  # near the end of the block: one symbol at a time
						if n < 32:
							acc = ((acc << 32) | words[wi]) & MASK
							wi += 1
							n += 32
						e = act[(acc >> (n - shift)) & window] or _long(along, acc, n)
						n -= (e >> 8) + (e & 15)
						k += ((e >> 4) & 15) + 1 if e & 15 else 16 if e & 0xF0 == 0xF0 else 64
			done += 1
		if wi * 32 - n > len(part) * 8:
			raise Unsupported('truncated')
	if done < len(order):
		raise Unsupported('truncated')


def _plane(grid, qw, qh):
	"""A component's quarters: qh rows of qw values 0..255 (integer maths, 16 fractional bits)."""
	edge, diag, centre = EDGE, DIAG, CENTRE
	rows = []
	for blocks in grid:
		top, bottom = [], []
		for c in blocks:
			if c:  # the four quarters: + or - the horizontal and vertical changes, the diagonal one + where they agree
				dc, h, v, _, d = c
				base = dc * 8192 + centre
				h *= edge
				v *= edge
				d *= diag
				a, b = base + v, base - v
				top += (CLAMP[(a + h + d) >> 16], CLAMP[(a - h - d) >> 16])
				bottom += (CLAMP[(b + h - d) >> 16], CLAMP[(b - h + d) >> 16])
			else:
				top += (128, 128)
				bottom += (128, 128)
		rows.append(top[:qw])
		rows.append(bottom[:qw])
	return rows[:qh]


def _tables(level):
	"""YCbCr -> RGB (JFIF) as integer lookups, scaled by level / 256, with the clamp table's offset folded in."""
	if level not in _CONVERT:
		f = level / 256
		_CONVERT[level] = ([int(round(f * y)) for y in range(256)],
		                   [OFF + int(round(f * 1.402 * (c - 128))) for c in range(256)],
		                   [OFF + int(round(f * -0.344136 * (c - 128))) for c in range(256)],
		                   [int(round(f * -0.714136 * (c - 128))) for c in range(256)],
		                   [OFF + int(round(f * 1.772 * (c - 128))) for c in range(256)])
	return _CONVERT[level]


def _pixels(frame, grids, level):
	"""Flat RGB, one pixel per 4 x 4 pixels; a subsampled chroma quarter covers several."""
	width, height, comps = frame
	hmax, vmax = max(c[1] for c in comps), max(c[2] for c in comps)
	ow, oh = -(-width // 4), -(-height // 4)
	planes = []
	for cid, h, v, _ in comps:
		sx, sy = hmax // h, vmax // v
		rows = _plane(grids[cid], -(-ow // sx), -(-oh // sy))
		if sx > 1:
			cols = [x // sx for x in range(ow)]
			rows = [[r[i] for i in cols] for r in rows]
		planes.append([rows[y // sy] for y in range(oh)] if sy > 1 else rows)
	ly, cr_r, cb_g, cr_g, cb_b = _tables(level)
	clamp = CLAMP
	out = []
	row = [0] * (3 * ow)
	if len(planes) == 1:
		for ys in planes[0]:
			row[0::3] = row[1::3] = row[2::3] = [ly[y] for y in ys]
			out += row
		return ow, oh, out
	for ys, cbs, crs in zip(*planes):
		ys = [ly[y] for y in ys]  # the chroma tables hold the clamp offset
		row[0::3] = [clamp[y + cr_r[cr]] for y, cr in zip(ys, crs)]
		row[1::3] = [clamp[y + cb_g[cb] + cr_g[cr]] for y, cb, cr in zip(ys, cbs, crs)]
		row[2::3] = [clamp[y + cb_b[cb]] for y, cb in zip(ys, cbs)]
		out += row
	return ow, oh, out
