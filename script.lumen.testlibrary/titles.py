"""What the pretend library has. Names as TMDb knows them, so that Kodi finds each one; those of ODD are there to go wrong."""

FILMS = (
	'12 Angry Men (1957)', '2001 A Space Odyssey (1968)', 'Alien (1979)', 'Aliens (1986)', 'Amélie (2001)', 'Arrival (2016)', 'Back to the Future (1985)',
	'Back to the Future Part II (1989)', 'Back to the Future Part III (1990)', 'Blade Runner (1982)', 'Casablanca (1942)', 'City of God (2002)',
	'Coco (2017)', 'El secreto de sus ojos (2009)', 'Fargo (1996)', 'Finding Nemo (2003)', 'Get Out (2017)', 'Gravity (2013)', 'Heat (1995)',
	'Inception (2010)', 'Jaws (1975)', 'La La Land (2016)', 'Mad Max Fury Road (2015)', 'Metropolis (1927)', 'Nosferatu (1922)', 'Paddington (2014)',
	'Paddington 2 (2017)', 'Parasite (2019)', 'Psycho (1960)', 'Rear Window (1954)', 'Roma (2018)', 'Some Like It Hot (1959)', 'Spirited Away (2001)',
	'The Godfather (1972)', 'The Godfather Part II (1974)', 'The Matrix (1999)', 'The Wizard of Oz (1939)', 'Toy Story (1995)', 'Toy Story 2 (1999)',
	'Toy Story 3 (2010)', 'Up (2009)', 'Vertigo (1958)', 'WALL·E (2008)', 'Whiplash (2014)', 'Zodiac (2007)',
)
SHOWS = {  # {show: {season: how many episodes, from the first}}
	'Avatar The Last Airbender (2005)': {1: 5}, 'Breaking Bad (2008)': {1: 7, 2: 5}, 'Chernobyl (2019)': {1: 4}, 'Dark (2017)': {1: 3},
	'Fleabag (2016)': {1: 6, 2: 6}, 'Planet Earth (2006)': {1: 4}, 'Severance (2022)': {1: 9}, 'Battlestar Galactica': {1: 3},
}
ODD = ('Dune/Dune', 'tgrndbdpsthtl.v2', 'mvi_0412')  # no year: Kodi takes the newest; unreadable; nothing at all
LATER = ('Ratatouille (2007)', 'The Truman Show (1998)')  # these come with "New files arrive", and the last episode of Chernobyl
LATER_EPISODE = ('Chernobyl (2019)', 1, 5)
GONE = ('Gravity (2013)', 'Zodiac (2007)')  # these go with "Files disappear", and an episode
GONE_EPISODE = ('Severance (2022)', 1, 9)
HALFWAY = ('Arrival (2016)', 'Whiplash (2014)')  # stopped in Kodi
FOLLOWED = ('Breaking Bad (2008)', 1, 2)  # watched in Kodi up to this one

RINGS = 'The Lord of the Rings The Fellowship of the Ring (2001)'
SPECIAL = {  # {file: which video of resources/ it is}: what is in a file, several versions of a movie, the extras next to one
	'Movies/Blade Runner 2049 (2017)/Blade Runner 2049 (2017) 2160p.mkv': 'clip4k.mkv',
	'Movies/Interstellar (2014)/Interstellar (2014) - 2160p.mkv': 'clip4k.mkv', 'Movies/Interstellar (2014)/Interstellar (2014) - 1080p.mp4': 'clip1080.mp4',
	'Movies/%s/%s Theatrical.mp4' % (RINGS, RINGS): 'clip1080.mp4', 'Movies/%s/%s Extended.mp4' % (RINGS, RINGS): 'clip1080.mp4',
	'Movies/The Matrix (1999)/The Matrix (1999)-trailer.mp4': 'clip.mp4', 'Movies/The Matrix (1999)/Deleted Scenes/The other phone call.mp4': 'clip.mp4',
	'Movies/The Matrix (1999)/Extras/Making of.mp4': 'clip.mp4', 'Movies/The Matrix (1999)/Interviews/Who made it.mp4': 'clip.mp4',
}


def film(name):
	return 'Movies/%s/%s.mp4' % (name, name)


def episode(show, season, number):
	return 'TV Shows/%s/Season %d/%s S%02dE%02d.mp4' % (show, season, show, season, number)


def every():
	"""The files of the library as it is made."""
	return [film(name) for name in FILMS] + ['Movies/%s.mp4' % name for name in ODD] + [
		episode(show, season, n) for show, seasons in SHOWS.items() for season, last in seasons.items() for n in range(1, last + 1)] + list(SPECIAL)
