"""Real music for the Music tab, fetched when it is asked for: nothing of it is in this add-on.

The albums are picked by hand and not searched for: on the Internet Archive anyone can mark a record that was sold in shops as public domain, and some do. Each one here was
put there, or given away, by who made it. The composers' pictures are old portraits, from Wikimedia Commons.

The files come with tags of all kinds, or none, so each song gets new ones, with its licence and where it is from: the Creative Commons ones ask for that."""
import http.client
import os
import re
import shutil
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ARCHIVE, COMMONS = 'https://archive.org/download/', 'https://commons.wikimedia.org/wiki/Special:FilePath/'
AGENT = 'LumenTestLibrary (Kodi add-on)'
AT_ONCE, TRIES, WAIT = 3, 3, 30  # files, times each, seconds without an answer

PUBLIC, ZERO, BY, NC = 'Public domain', 'CC0 1.0', 'CC BY 3.0', 'CC BY-NC-SA 3.0'
LINKS = {PUBLIC: 'https://creativecommons.org/publicdomain/mark/1.0/', ZERO: 'https://creativecommons.org/publicdomain/zero/1.0/',
	BY: 'https://creativecommons.org/licenses/by/3.0/', NC: 'https://creativecommons.org/licenses/by-nc-sa/3.0/us/'}

PORTRAITS = {
	'Ludwig van Beethoven': "Joseph Karl Stieler's Beethoven mit dem Manuskript der Missa solemnis.jpg",
	'Wolfgang Amadeus Mozart': 'The Mozart Family - Wolfgang Amadeus Mozart headshot.jpg',
	'Frédéric Chopin': 'Frederic Chopin photo.jpeg',
	'Edvard Grieg': 'Edvard Grieg portrait (cropped).jpg',
	'Antonín Dvořák': 'Dvorak.jpg',
}


def _numbered(before, after, *names):
	"""((file, song), ...) of files that are called as their songs, with a number."""
	return tuple(('%s%02d %s%s' % (before, n, name, after), name) for n, name in enumerate(names, 1))


# (artist, album, year, genre, licence, item of the Internet Archive, its cover or None for the artist's portrait, MB, ((file, song), ...))
ALBUMS = (
	('Nine Inch Nails', 'The Slip', 2008, 'Industrial Rock', NC, 'nine_inch_nails_the_slip', 'cover.jpg', 64, (
		('01_999999_vbr.mp3', '999,999'), ('02_1000000_vbr.mp3', '1,000,000'), ('03_letting_you_vbr.mp3', 'Letting You'), ('04_discipline_vbr.mp3', 'Discipline'),
		('05_echoplex_vbr.mp3', 'Echoplex'), ('06_head_down_vbr.mp3', 'Head Down'), ('07_lights_in_the_sky_vbr.mp3', 'Lights in the Sky'),
		('08_corona_radiata_vbr.mp3', 'Corona Radiata'), ('09_the_four_of_us_are_dying_vbr.mp3', 'The Four of Us Are Dying'), ('10_demon_seed_vbr.mp3', 'Demon Seed'))),
	('Nine Inch Nails', 'Ghosts I', 2008, 'Ambient', NC, 'nineinchnails_ghosts_I_IV', 'cover.jpg', 38, tuple(('%02d_Ghosts_I_vbr.mp3' % n, '%d Ghosts I' % n) for n in range(1, 10))),
	('Broke For Free', 'Layers', 2012, 'Electronic', BY, 'BrokeForFreeLayers', 'cover.jpg', 46, _numbered('Broke For Free - Layers - ', '.mp3',
		'As Colourful As Ever', 'Knock Knock', 'Only Knows', 'If', 'Note Drop', 'Murmur') + (
		('BrokeForFree-Layers-07Spellbound.mp3', 'Spellbound'), ('BrokeForFree-Layers-08TheCollector.mp3', 'The Collector'),
		('BrokeForFree-Layers-09QuitBitching.mp3', 'Quit Bitching'), ('BrokeForFree-Layers-10AYear.mp3', 'A Year'))),
	('Kevin MacLeod', 'Jazz Sampler', 2011, 'Jazz', BY, 'Jazz_Sampler-9619', 'Jazz_Sampler-9619.jpg', 62, tuple(('Kevin_MacLeod_-_%s.mp3' % name.replace(' ', '_'), title or name) for name, title in (
		('AcidJazz', 'Acid Jazz'), ('Acid Trumpet', ''), ('As I Figure', ''), ('Backed Vibes Clean', ''), ('Corncob', ''), ('Dances and Dames', ''), ('Faster Does It', ''),
		('I Knew a Guy', ''), ('Night on the Docks - Sax', ''), ('Off to Osaka', ''), ('Vibe Ace', '')))),
	('Kevin MacLeod', 'Classical Sampler', 2011, 'Classical', BY, 'Classical_Sampler-9615', 'Classical_Sampler-9615.jpg', 67, tuple(('Kevin_MacLeod_-_%s.mp3' % name, title) for name, title in (
		('Also_Sprach_Zarathustra', 'Also Sprach Zarathustra'), ('Canon_in_D_Major', 'Canon in D Major'), ('Dance_of_the_Sugar_Plum_Fairy', 'Dance of the Sugar Plum Fairy'),
		('Danse_Macabre', 'Danse Macabre'), ('Gymnopedie_No_1', 'Gymnopédie No. 1'), ('Prelude_in_C_-_BWV_846', 'Prelude in C, BWV 846'),
		('Song_of_the_Volga_Boatmen', 'Song of the Volga Boatmen'), ('Waltz_-_Tschikovsky_Op_40', 'Waltz, Tchaikovsky Op. 40')))),
	('Ludwig van Beethoven', 'Overtures', 2012, 'Classical', PUBLIC, 'MusopenCollectionAsFlac', None, 25, (
		('Beethoven_EgmontOvertureOp.84/LudwigVanBeethoven-EgmontOvertureOp.84.mp3', 'Egmont Overture, Op. 84'),
		('Beethoven_CoriolanOverture/LudwigVanBeethoven-CoriolanOverture.mp3', 'Coriolan Overture, Op. 62'))),
	('Wolfgang Amadeus Mozart', 'Symphony No. 40 in G Minor', 2012, 'Classical', PUBLIC, 'MusopenCollectionAsFlac', None, 34, tuple(
		('Mozart_SymphonyNo.40inGMinor/WolfgangAmadeusMozart-SymphonyNo.40InGMinorK.550-%s.mp3' % name, title) for name, title in (
			('01-MoltoAllegro', 'I. Molto allegro'), ('02-Andante', 'II. Andante'), ('03-MenuettoAllegretto', 'III. Menuetto: Allegretto'), ('04-AllegroAssai', 'IV. Allegro assai')))),
	('Edvard Grieg', 'Peer Gynt Suite No. 1', 2012, 'Classical', PUBLIC, 'MusopenCollectionAsFlac', None, 20, tuple(
		('Greig_PeerGynt/EdvardGrieg-PeerGyntSuiteNo.1Op.46-%s.mp3' % name, title) for name, title in (
			('01-Morning', 'Morning Mood'), ('02-AasesDeath', "Åse's Death"), ('03-AnitrasDream', "Anitra's Dream"), ('04-InTheHallOfTheMountainKing', 'In the Hall of the Mountain King')))),
	('Antonín Dvořák', 'American String Quartet', 2012, 'Classical', PUBLIC, 'MusopenCollectionAsFlac', None, 31, tuple(
		('Dvorak_StringQuartetNo.12inFMajorOp.96/AntonnDvorak-StringQuartetNo.12InFMajorOp.96American-%s.mp3' % name, title) for name, title in (
			('01-AllegroMaNonTroppo', 'I. Allegro ma non troppo'), ('02-Lento', 'II. Lento'), ('03-MoltoVivace', 'III. Molto vivace'), ('04-Finale-VivaceMaNonTroppo', 'IV. Finale: Vivace ma non troppo')))),
	('Frédéric Chopin', 'Nocturnes, Waltzes and More', 2015, 'Classical', ZERO, 'musopen-chopin', None, 47, (
		('Nocturne Op. 9 no. 2 in E flat major.mp3', 'Nocturne in E-flat major, Op. 9 No. 2'), ('Fantasie Impromptu Op. 66.mp3', 'Fantaisie-Impromptu, Op. 66'),
		('Waltz Op. 64 no. 1 in D flat major.mp3', 'Minute Waltz, Op. 64 No. 1'), ('Waltz Op. 64 no. 2 in C sharp minor.mp3', 'Waltz in C-sharp minor, Op. 64 No. 2'),
		('Prelude Op. 28 no. 15.mp3', 'Raindrop Prelude, Op. 28 No. 15'), ('PolonaiseOp.53InAFlatMajorheroic.mp3', 'Heroic Polonaise, Op. 53'),
		('Ballade no. 1 - Op. 23.mp3', 'Ballade No. 1, Op. 23'))),
	('Kimiko Ishizaka', 'Open Goldberg Variations', 2012, 'Classical', ZERO, 'OpenGoldbergVariations', 'cover.jpg', 27, _numbered(
		'Kimiko Ishizaka - J.S. Bach- -Open- Goldberg Variations, BWV 988 (Piano) - ', '.mp3', 'Aria', 'Variatio 1 a 1 Clav.', 'Variatio 2 a 1 Clav.', 'Variatio 3 a 1 Clav. Canone all Unisuono',
		'Variatio 4 a 1 Clav.', 'Variatio 5 a 1 ovvero 2 Clav.', 'Variatio 6 a 1 Clav. Canone alla Seconda', 'Variatio 7 a 1 ovvero 2 Clav.', 'Variatio 8 a 2 Clav.',
		'Variatio 9 a 1 Clav. Canone alla Terza')),
	('Kimiko Ishizaka', 'Well-Tempered Clavier, Book 1', 2015, 'Classical', ZERO, 'bach-well-tempered-clavier-book-1', 'cover.jpg', 25, _numbered(
		'Kimiko Ishizaka - Bach- Well-Tempered Clavier, Book 1 - ', '.mp3', *['%s No. %d in %s, BWV %d' % (what, n, key, 845 + n) for n, key in enumerate(
			('C major', 'C minor', 'C-sharp major', 'C-sharp minor', 'D major'), 1) for what in ('Prelude', 'Fugue')])),
)


class Stopped(Exception):
	pass


def home(album):
	"""The album's folder: artist/album (year)."""
	artist, name, year = album[:3]
	return os.path.join(artist, '%s (%d)' % (name, year))


def files(album):
	"""[(where it is, what it is called here, its tags)] of its songs."""
	artist, name, year, genre, licence, item, _, _, songs = album
	return [(ARCHIVE + urllib.parse.quote('%s/%s' % (item, file)), os.path.join(home(album), '%02d %s.mp3' % (n, re.sub(r'[\\/:*?"<>|]', '', title).rstrip('. '))), {
		'TIT2': title, 'TPE1': artist, 'TPE2': artist, 'TALB': name, 'TDRC': str(year), 'TCON': genre, 'TRCK': '%d/%d' % (n, len(songs)),
		'TCOP': '%s, %s' % (licence, LINKS[licence]), 'WOAF': 'https://archive.org/details/' + item}) for n, (file, title) in enumerate(songs, 1)]


def pictures(album):
	"""[(where it is, what it is called here)]: its cover, and the portrait of a composer."""
	artist, item, cover = album[0], album[5], album[6]
	face = PORTRAITS.get(artist)
	face = face and COMMONS + urllib.parse.quote(face) + '?width=960'
	return [(ARCHIVE + urllib.parse.quote('%s/%s' % (item, cover)) if cover else face, os.path.join(home(album), 'folder.jpg'))] + (
		[(face, os.path.join(artist, 'folder.jpg'))] if face else [])


def missing(at, album):
	"""How many of its songs aren't there."""
	return sum(not os.path.exists(os.path.join(at, name)) for _, name, _ in files(album))


def retag(data, tags):
	"""An MP3 with these tags (ID3 2.4) in place of the ones at its start."""
	while data[:3] == b'ID3' and len(data) > 10:
		size = data[6] << 21 | data[7] << 14 | data[8] << 7 | data[9]
		data = data[10 + size + (10 if data[5] & 16 else 0):]
	data = data.lstrip(b'\0')
	if len(data) < 4 or data[0] != 0xFF or data[1] & 0xE0 != 0xE0:
		raise ValueError('not an MP3')
	safe = lambda n: bytes([n >> 21 & 127, n >> 14 & 127, n >> 7 & 127, n & 127])
	body = b''
	for name, value in tags.items():
		value = value.encode('latin-1') if name[0] == 'W' else b'\3' + value.encode()  # an address, or text in UTF-8
		body += name.encode() + safe(len(value)) + b'\0\0' + value
	return b'ID3\4\0\0' + safe(len(body)) + body + data


def _get(url, stop, came):
	"""What is at this address, whole. came: told how many bytes came, and less than none of them when it starts again."""
	for left in range(TRIES - 1, -1, -1):
		got, size = [], 0
		try:
			with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=WAIT) as answer:
				whole = answer.headers.get('Content-Length')
				while True:
					if stop.is_set():
						raise Stopped
					piece = answer.read(65536)
					if not piece:
						break
					got.append(piece)
					size += len(piece)
					came(len(piece))
			if whole and size != int(whole):
				raise OSError('%d bytes of %s' % (size, whole))
			return b''.join(got)
		except (OSError, http.client.HTTPException):  # urllib's own errors are the first
			came(-size)
			if not left or stop.wait(2 * (TRIES - left)):
				raise


def _save(at, name, data):
	"""Under its name only once it is whole, so that a file that is there is a good one."""
	to = os.path.join(at, name)
	os.makedirs(os.path.dirname(to), exist_ok=True)
	with open(to + '.part', 'wb') as f:
		f.write(data)
	os.replace(to + '.part', to)


def fetch(at, albums, step=lambda part: False, log=lambda text: None):
	"""Get what is missing of these albums into this folder. step: how much of it is done, 0 to 1; it says when to stop. How many songs came, and how many didn't."""
	stop, lock, here = threading.Event(), threading.Lock(), [0]
	songs = [one for album in albums for one in files(album) if not os.path.exists(os.path.join(at, one[1]))]
	looks = [one + (None,) for album in albums for one in pictures(album) if not os.path.exists(os.path.join(at, one[1]))]
	whole = sum(album[7] * 1e6 * missing(at, album) / len(album[8]) for album in albums) or 1

	def came(size):
		with lock:
			here[0] += size

	def one(job):
		url, name, tags = job
		if stop.is_set():
			return False
		try:
			data = _get(url, stop, came if tags else lambda size: None)
			_save(at, name, retag(data, tags) if tags else data)
			return True
		except Stopped:
			return False
		except Exception as e:
			log('%s: %s' % (url, e))
			return False
	with ThreadPoolExecutor(AT_ONCE) as pool:
		done = [pool.submit(one, job) for job in looks + songs]  # the pictures first: Kodi takes them as it reads the songs
		while not all(job.done() for job in done):
			if step(min(1, max(0, here[0] / whole))):
				stop.set()
			time.sleep(.2)
	good = sum(job.result() for job in done[len(looks):])
	return good, len(songs) - good


def there(at):
	"""Whether any of its songs is."""
	return any(name.endswith('.mp3') for _, _, names in os.walk(at) for name in names)


def room(at, albums):
	"""Whether what is missing of these fits, with some to spare."""
	return shutil.disk_usage(at).free > 1.2 * sum(album[7] * 1e6 for album in albums if missing(at, album))
