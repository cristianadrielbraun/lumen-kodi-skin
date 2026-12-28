"""Reads Kodi .xbt texture bundles (version 2, as kodi-TexturePacker writes them): entries() lists them, image() gives
one frame as a PIL image (ARGB, LZO1X-compressed or raw). write() makes one (version 2, LZO1X-compressed ARGB: the
version Kodi 21 reads; Kodi 22's TexturePacker writes version 3). make_textures.py writes the corner themes and the
skin's Textures.xbt (Kodi's Default*.png icons) with it."""
import struct
import sys
from PIL import Image


def lzo1x(data, out_len):
	dst, ip, state = bytearray(), 0, 0
	if data[0] > 17:
		t = data[0] - 17; ip = 1
		dst += data[ip:ip + t]; ip += t
		state = 4 if t >= 4 else t
	while True:
		t = data[ip]; ip += 1
		if t < 16:
			if state == 0:
				if t == 0:
					while data[ip] == 0:
						t += 255; ip += 1
					t += 15 + data[ip]; ip += 1
				t += 3
				dst += data[ip:ip + t]; ip += t
				state = 4
				continue
			if state == 4:
				m_pos = len(dst) - (1 + 0x0800) - (t >> 2) - (data[ip] << 2); ip += 1
				length = 3
			else:
				m_pos = len(dst) - 1 - (t >> 2) - (data[ip] << 2); ip += 1
				length = 2
			state = t & 3
		elif t >= 64:
			m_pos = len(dst) - 1 - ((t >> 2) & 7) - (data[ip] << 3); ip += 1
			length = (t >> 5) + 1
			state = t & 3
		elif t >= 32:
			length = t & 31
			if length == 0:
				while data[ip] == 0:
					length += 255; ip += 1
				length += 31 + data[ip]; ip += 1
			length += 2
			ds = data[ip] | (data[ip + 1] << 8); ip += 2
			m_pos = len(dst) - 1 - (ds >> 2)
			state = ds & 3
		else:
			m_pos = len(dst) - ((t & 8) << 11)
			length = t & 7
			if length == 0:
				while data[ip] == 0:
					length += 255; ip += 1
				length += 7 + data[ip]; ip += 1
			length += 2
			ds = data[ip] | (data[ip + 1] << 8); ip += 2
			m_pos -= ds >> 2
			if m_pos == len(dst):
				break
			m_pos -= 0x4000
			state = ds & 3
		for k in range(length):
			dst.append(dst[m_pos + k])
		if state:
			dst += data[ip:ip + state]; ip += state
	assert len(dst) == out_len, (len(dst), out_len)
	return bytes(dst)


def entries(path):
	d = open(path, 'rb').read()
	assert d[:4] == b'XBTF' and d[4:5] == b'2'
	n = struct.unpack_from('<I', d, 5)[0]; off = 9; out = {}
	for _ in range(n):
		name = d[off:off + 256].split(b'\0')[0].decode(); off += 256
		_, nframes = struct.unpack_from('<II', d, off); off += 8
		frames = []
		for _ in range(nframes):
			w, h, fmt = struct.unpack_from('<III', d, off); off += 12
			packed, unpacked = struct.unpack_from('<QQ', d, off); off += 20
			o = struct.unpack_from('<Q', d, off)[0]; off += 8
			frames.append((w, h, fmt, packed, unpacked, o))
		out[name] = frames
	return d, out


def image(d, frame):
	w, h, fmt, packed, unpacked, o = frame
	assert fmt & 16, fmt  # A8R8G8B8
	raw = d[o:o + packed]
	raw = raw if packed == unpacked else lzo1x(raw, unpacked)
	return Image.frombytes('RGBA', (w, h), raw, 'raw', 'BGRA')


def lzo1x_pack(src):
	"""LZO1X, greedy: literal runs and M2/M3/M4 matches, as lzo1x_1 writes them (lzo1x() reads it back)."""
	out, n, table = bytearray(), len(src), {}
	ip = lit = 0  # lit: where the pending literal run starts

	def literals(end):
		t = end - lit
		if t == 0:
			return
		if not out and t <= 238:
			out.append(17 + t)
		elif t <= 3:
			out[-2] |= t
		elif t <= 18:
			out.append(t - 3)
		else:
			out.append(0)
			tt = t - 18
			while tt > 255:
				out.append(0); tt -= 255
			out.append(tt)
		out.extend(src[lit:end])

	while ip + 4 <= n - 4:
		key = src[ip:ip + 4]
		cand = table.get(key)
		table[key] = ip
		off = ip - cand if cand is not None else 0
		if not off or off > 0xbfff:
			ip += 1
			continue
		m = 4
		step = 64
		while ip + m + step <= n and src[cand + m:cand + m + step] == src[ip + m:ip + m + step]:
			m += step
		while ip + m < n and src[cand + m] == src[ip + m]:
			m += 1
		literals(ip)
		if m <= 8 and off <= 0x0800:
			o = off - 1
			out += bytes(((m - 1) << 5 | (o & 7) << 2, o >> 3))
		else:
			if off <= 0x4000:
				o = off - 1
				if m <= 33:
					out.append(32 | (m - 2))
				else:
					out.append(32)
					mm = m - 33
					while mm > 255:
						out.append(0); mm -= 255
					out.append(mm)
			else:
				o = off - 0x4000
				if m <= 9:
					out.append(16 | ((o >> 11) & 8) | (m - 2))
				else:
					out.append(16 | ((o >> 11) & 8))
					mm = m - 9
					while mm > 255:
						out.append(0); mm -= 255
					out.append(mm)
			out += bytes(((o << 2) & 0xff, (o >> 6) & 0xff))
		for k in range(ip + 1, min(ip + m, n - 4), max(1, m // 8)):
			table[src[k:k + 4]] = k
		ip += m
		lit = ip
	literals(n)
	out += b'\x11\x00\x00'
	return bytes(out)


def write(path, images):
	"""A version 2 bundle from {name under media/ ('lumen/pill.png'): PIL image}, one ARGB frame each, LZO1X-compressed
	(what moves is a (list of images, milliseconds each) instead, for ever; Kodi takes it for that only if its name ends in .gif)
	(checked by unpacking it again). Names with the same pixels share one copy of the data (each entry gives the
	offset and size Kodi reads its frame from)."""
	names = sorted(images)
	frames = {n: images[n] if isinstance(images[n], tuple) else ([images[n]], 0) for n in names}
	head = len(b'XBTF2') + 4 + sum(256 + 8 + len(frames[n][0]) * (12 + 16 + 4 + 8) for n in names)
	blobs, entries, offset, stored = [], [], head, {}
	for name in names:
		pictures, time = frames[name]
		path_bytes = name.lower().encode('utf-8')
		assert len(path_bytes) < 256, name
		entry = path_bytes.ljust(256, b'\0') + struct.pack('<II', 0, len(pictures))
		for im in pictures:
			im = im.convert('RGBA')
			raw = im.tobytes('raw', 'BGRA')
			key = (im.size, raw)
			if key not in stored:
				packed = lzo1x_pack(raw)
				assert lzo1x(packed, len(raw)) == raw, name
				stored[key] = (offset, len(packed))
				blobs.append(packed)
				offset += len(packed)
			at, size = stored[key]
			entry += (struct.pack('<III', im.size[0], im.size[1], 16) + struct.pack('<QQ', size, len(raw))
			          + struct.pack('<I', time) + struct.pack('<Q', at))
		entries.append(entry)
	with open(path, 'wb') as f:
		f.write(b'XBTF2' + struct.pack('<I', len(names)) + b''.join(entries) + b''.join(blobs))
