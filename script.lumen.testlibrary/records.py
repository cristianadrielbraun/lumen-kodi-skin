"""A pretend record collection for Home's Music tab: made up artists and albums, whose files are written here, as no recording can be handed around.

A song is a short chime and then silence: FLAC says of a silent half second only that it is one, so four minutes take 30 KB. The covers and the artists'
pictures are drawn, line by line, as Kodi's Python has nothing to draw with. Some artists have no picture, for what Lumen does then."""
import math
import os
import random
import struct
import zlib

RATE, BLOCK = 8000, 4096  # samples a second, and in a frame
CHIME = 6  # frames of it
SIDE, WIDE = 600, (1280, 720)

# (artist, genre, has a picture, ((album, year, songs), ...))
ARTISTS = (
	('Nora Vale', 'Jazz', True, (('Paper Lanterns', 2019, 9), ('The Quiet Hours', 2022, 11), ('Harbour Songs', 2025, 8))),
	('Costa Verde', 'Bossa Nova', True, (('Domingo', 1974, 10), ('Marea Alta', 1977, 9))),
	('Static Meadow', 'Rock', True, (('Overhead Wires', 1994, 12), ('Low Sun', 1996, 10), ('Signal Fires', 2003, 11))),
	('Ilse Brandt', 'Classical', True, (('Winter Preludes', 2011, 14), ('Nocturnes for No One', 2016, 8))),
	('The Tin Orchard', 'Folk', False, (('Fence Lines', 2008, 10), ('A Year of Rain', 2012, 9))),
	('Kilo Ocean', 'Electronic', True, (('Pressure', 2018, 8), ('Undertow', 2020, 9), ('Glass Tide', 2024, 7))),
	('Los Relojeros', 'Tango', False, (('Medianoche', 1958, 8), ('Calle Larga', 1961, 9))),
	('Amara Okoro', 'Soul', True, (('Honey and Smoke', 1971, 9), ('Second Summer', 1973, 10))),
	('Parallel Rooms', 'Electronic', False, (('Corridor', 2021, 6), ('Stairwell', 2023, 7))),
	('Big Dipper Trio', 'Jazz', False, (('Live at the Observatory', 1966, 5),)),
	('Mirador', 'Rock', True, (('Desde Arriba', 2009, 10), ('Ciudad Dormida', 2014, 11))),
)
FIRST = 'Slow', 'Last', 'Blue', 'Open', 'Paper', 'Silver', 'Hidden', 'Early', 'Northern', 'Broken', 'Golden', 'Distant'
SECOND = 'Light', 'Train', 'Window', 'River', 'Letter', 'Garden', 'Signal', 'Morning', 'Bridge', 'Radio', 'Field', 'Tide', 'Avenue'
PALETTES = ((0x1B2A41, 0xE07A5F, 0xF2CC8F), (0x264653, 0x2A9D8F, 0xE9C46A), (0x5F0F40, 0xFB8B24, 0xE36414), (0x22223B, 0x9A8C98, 0xF2E9E4), (0x0B3954, 0xBFD7EA, 0xFF6663), (0x3D405B, 0x81B29A, 0xF4F1DE),
	(0x7F5539, 0xEDE0D4, 0xB08968), (0x10002B, 0x7B2CBF, 0xE0AAFF), (0x344E41, 0xA3B18A, 0xDAD7CD), (0x780000, 0xFDF0D5, 0xC1121F), (0x001219, 0x0A9396, 0xEE9B00), (0x2B2D42, 0xEF233C, 0xEDF2F4))


def albums():
	"""[(folder, artist, genre, album, year, [(song, seconds)], number)]: the same ones each time."""
	out = []
	for artist, genre, _, records in ARTISTS:
		for album, year, count in records:
			dice, songs = random.Random(album), []
			while len(songs) < count:
				name = '%s %s' % (dice.choice(FIRST), dice.choice(SECOND))
				if name not in [s for s, _ in songs]:
					songs.append((name, dice.randint(120, 330)))
			out.append(('%s/%s (%d)' % (artist, album, year), artist, genre, album, year, songs, len(out)))
	return out


# --- a song -----------------------------------------------------------------------------------------------------------


def _table(poly, bits):
	top, full, out = 1 << bits - 1, (1 << bits) - 1, []
	for v in range(256):
		v <<= bits - 8
		for _ in range(8):
			v = (v << 1 ^ poly if v & top else v << 1) & full
		out.append(v)
	return out


CRC8, CRC16 = _table(0x07, 8), _table(0x8005, 16)


def _frame(n, body):
	"""FLAC's: 4096 samples of 8 bits, one channel, 8 kHz."""
	number = bytes([n]) if n < 0x80 else bytes([0xC0 | n >> 6, 0x80 | n & 63])
	head = b'\xff\xf8\xc4\x02' + number
	crc = 0
	for b in head:
		crc = CRC8[crc ^ b]
	data, crc = head + bytes([crc]) + body, 0
	for b in data:
		crc = (crc << 8 & 0xFF00) ^ CRC16[crc >> 8 ^ b]
	return data + struct.pack('>H', crc)


_silence, _chimes = {}, {}


def _sound(kind, frames):
	if kind not in _chimes:
		notes = [220 * 2 ** (step / 12) for step in ((0, 4, 7), (0, 3, 7), (2, 5, 9), (5, 9, 12))[kind]]
		tone = lambda i: sum(math.sin(2 * math.pi * note * i / RATE) * math.exp(-1.6 * i / RATE) * min(1, i / 80) for note in notes) * 24
		_chimes[kind] = [_frame(n, b'\x02' + bytes(round(tone(n * BLOCK + i)) & 0xFF for i in range(BLOCK))) for n in range(CHIME)]
	for n in range(CHIME, frames):
		if n not in _silence:
			_silence[n] = _frame(n, b'\x00\x00')
	return b''.join(_chimes[kind] + [_silence[n] for n in range(CHIME, frames)])


def song(seconds, kind, **tags):
	frames = seconds * RATE // BLOCK
	block = lambda type_, body, last=0: bytes([type_ | last << 7]) + struct.pack('>I', len(body))[1:] + body
	info = struct.pack('>HH', BLOCK, BLOCK) + bytes(6) + struct.pack('>Q', RATE << 44 | 0 << 41 | 7 << 36 | frames * BLOCK) + bytes(16)
	text = lambda s: struct.pack('<I', len(s.encode())) + s.encode()
	said = ['%s=%s' % (k, v) for k, v in tags.items()]
	return b'fLaC' + block(0, info) + block(4, text('Lumen') + struct.pack('<I', len(said)) + b''.join(map(text, said)), 1) + _sound(kind, frames)


# --- a picture --------------------------------------------------------------------------------------------------------


def _png(w, h, rows):
	chunk = lambda kind, body: struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
	return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b''.join(b'\0' + r for r in rows), 6)) + chunk(b'IEND', b'')


def _mix(a, b, k):
	return b''.join(bytes([round((a >> s & 255) * (1 - k) + (b >> s & 255) * k)]) for s in (16, 8, 0))


def _over(row, x0, x1, colour, w):
	x0, x1 = max(0, int(x0)), min(w, int(x1))
	return row[:3 * x0] + colour * (x1 - x0) + row[3 * x1:] if x1 > x0 else row


def picture(n, w=SIDE, h=SIDE):
	"""Shapes over a slow gradient, in the n-th colours."""
	dark, mid, light = PALETTES[n % len(PALETTES)]
	dice, kind, rows = random.Random(n), (n + n // len(PALETTES)) % 4, []
	discs = [(dice.uniform(.2, .8) * w, dice.uniform(.25, .75) * h, dice.uniform(.12, .34) * h, _mix(mid, light, k / 2)) for k in range(3)]
	for y in range(h):
		row = _mix(dark, mid, .55 * y / h) * w
		if kind == 0:  # a sun over the sea
			r = .3 * h
			half = math.sqrt(max(0, r * r - (y - .45 * h) ** 2))
			if y < .62 * h:
				row = _over(row, w / 2 - half, w / 2 + half, _mix(light, mid, .5 * y / h), w)
			elif y // 14 % 2:
				row = _over(row, w * .18, w * .82, _mix(light, dark, y / h), w)
		elif kind == 1:  # discs
			for x, cy, r, colour in discs:
				half = math.sqrt(max(0, r * r - (y - cy) ** 2))
				row = _over(row, x - half, x + half, colour, w)
		elif kind == 2:  # bars
			for k in range(9):
				if y > h * (.2 + .5 * abs(math.sin(k * 1.7 + n))):
					row = _over(row, w * (.08 + .095 * k), w * (.08 + .095 * k + .07), _mix(mid, light, k / 9), w)
		else:  # hills
			for k in range(4):
				row = _over(row, w * (.5 + .25 * k) - (y - h * (.3 + .13 * k)) * 1.3, w * (.1 + .3 * k) + (y - h * (.3 + .13 * k)) * 1.5, _mix(light, dark, k / 3.5), w) if y > h * (.3 + .13 * k) else row
		rows.append(row)
	return _png(w, h, rows)


# --- all of them ------------------------------------------------------------------------------------------------------


def write(at, step=lambda part: None):
	"""Write the collection into this folder. step: how much of it is done, 0 to 1; it says when to stop."""
	every = albums()
	for folder, artist, genre, album, year, songs, n in every:
		if step(n / len(every)):
			return False
		here = os.path.join(at, *folder.split('/'))
		os.makedirs(here, exist_ok=True)
		for k, (name, seconds) in enumerate(songs, 1):
			with open(os.path.join(here, '%02d %s.flac' % (k, name)), 'wb') as f:
				f.write(song(seconds, (n + k) % 4, TITLE=name, ARTIST=artist, ALBUMARTIST=artist, ALBUM=album, DATE=year, GENRE=genre, TRACKNUMBER=k))
		with open(os.path.join(here, 'folder.jpg'), 'wb') as f:  # what it is Kodi sees by itself, and by this name it takes it for the cover
			f.write(picture(n))
	for n, (artist, _, has, _) in enumerate(ARTISTS):
		if has:
			for name, shape in (('folder.jpg', (SIDE, SIDE)), ('fanart.jpg', WIDE)):
				with open(os.path.join(at, artist, name), 'wb') as f:
					f.write(picture(n * 5 + 3, *shape))
	return True
