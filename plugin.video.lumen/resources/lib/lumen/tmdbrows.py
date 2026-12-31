"""Rows made of TMDb's filters, ready to add (tmdbpicker.py): what there is, and what TMDb is asked for each. A row keeps only its name here (what) and its
order (sort); dates, the country and the numbers of the services in it are worked out each time it is fetched. No window here."""
import itertools
import re
import time

from lumen import config

TABS = 'lumen', 'new', 'best', 'services', 'topics', 'studios', 'genres'
ORDERS = {'popular': 'Most popular', 'rated': 'Best rated', 'newest': 'Newest'}
ORDERED = 'services', 'topics', 'studios', 'genres'  # the tabs whose rows have an order to choose
OWN = {**dict.fromkeys(('trending_day', 'trending_week', 'top10', 'because_1', 'because_2'), 'As TMDb has it'), **dict.fromkeys(('classics', 'world', 'short_series'), 'Best rated'),
       'genres': 'By name', 'saga': 'Last watched first', 'new': 'Newest', 'soon_own': 'Soonest first'}  # what the others are ordered by, when it isn't the tab's
SINCE = 0, 98  # the skin whose window has the tab lumen
COUNTRY, COUNTRY_NAME = 'lumen_country', 'lumen_country_name'  # skin strings; empty: Kodi's region
LEAST = 10  # titles: a country TMDb knows fewer release dates of is taken for the United States

# what: (name, a line under it, about it)
WORDS = {
	'movie': {
		'lumen': (('top10', 'Top 10 Movies Today', 'By Lumen', 'The ten films people look at most on TMDb today, with their numbers. It has styles of its own in Manage rows.'),
		          ('one_night', 'One-night thrillers', 'By Lumen', 'Well rated thrillers under 100 minutes: started and solved in one evening.'),
		          ('feel_good', 'Feel-good films', 'By Lumen', 'Well rated comedies and family films. Nobody goes to war, and nothing jumps out of the dark.'),
		          ('mind_benders', 'Mind-benders', 'By Lumen', 'Time loops, parallel worlds and endings that change everything before them.'),
		          ('classics', 'Modern classics', 'By Lumen', 'Films from 1990 to 2010 that many people saw and still rate highly.'),
		          ('world', 'World cinema', 'By Lumen', 'The highest rated films in ten languages that are not English, one of each in turn.'),
		          ('short', 'Under 100 Minutes', 'By Lumen', 'Popular films that leave you time to sleep.'),
		          ('genres', 'Browse by Genre', 'By Lumen', 'A card for each genre, which opens its films.'),
		          ('because_1', 'Because you watched...', 'From the last film you watched', 'What TMDb recommends after the last film you watched. The row has the name of that film.'),
		          ('because_2', 'Because you watched...', 'From the one before it', 'The same, after the film you watched before that one.'),
		          ('saga', 'Continue the Saga', 'From what you watch', 'The next film of the sagas you have begun.')),
		'new': (('trending_day', 'Trending today', 'Updates every day', 'What people are looking at on TMDb today, all over the world.'),
		        ('trending_week', 'Trending this week', 'Updates every day', 'The same over a week, so it changes less from one day to the next.'),
		        ('cinemas', 'In cinemas', 'New releases', 'Films that are in cinemas now.'),
		        ('soon', 'Coming soon', 'With their dates', 'Films that come out in the next three months.'),
		        ('popular', 'Popular', 'Changes slowly', 'The most popular films of the moment, old and new.'),
		        ('home', 'New at home', 'Digital releases', 'Films that came out to rent, buy or stream in the last three months.')),
		'best': (('best', 'Best rated ever', 'At least 300 votes', 'The highest rated films on TMDb.'),
		         ('best_year', 'Best of this year', 'Last twelve months', 'The highest rated films of the last twelve months.'),
		         ('best_2010', 'Best of the 2010s', 'By decade', 'The highest rated films from 2010 to 2019.'),
		         ('best_2000', 'Best of the 2000s', 'By decade', 'The highest rated films from 2000 to 2009.'),
		         ('best_1990', 'Best of the 90s', 'By decade', 'The highest rated films from 1990 to 1999.'),
		         ('best_1980', 'Best of the 80s', 'By decade', 'The highest rated films from 1980 to 1989.'),
		         ('gems', 'Hidden gems', 'Few votes, high marks', 'Good films that not many have seen: rated 7.5 or more, by few people.'),
		         ('best_spanish', 'Best in Spanish', 'By language', 'The highest rated films made in Spanish.')),
		'topics': (('true_story', 'Based on a true story', 'Topic', 'Films about something that happened.'),
		           ('heist', 'Heists', 'Topic', 'A plan, a team, and what goes wrong.'),
		           ('time_travel', 'Time travel', 'Topic', 'Then, now, and then again.'),
		           ('space', 'Space', 'Topic', 'Ships, stations and other planets.'),
		           ('whodunit', 'Whodunits', 'Topic', 'Somebody in this house did it.'),
		           ('survival', 'Survival', 'Topic', 'Alone against the cold, the sea or the island.'),
		           ('coming_of_age', 'Coming of age', 'Topic', 'Growing up, mostly in one summer.'),
		           ('christmas', 'Christmas', 'Topic', 'For December, or for whenever you like.')),
		'studios': tuple((what, name, 'Studio', 'Films made by %s.') for what, name in (
			('a24', 'A24'), ('pixar', 'Pixar'), ('ghibli', 'Studio Ghibli'), ('marvel', 'Marvel Studios'), ('blumhouse', 'Blumhouse'), ('working_title', 'Working Title'))),
		'genres': (('g28', 'Action', 'Genre', 'Action films.'), ('g35', 'Comedy', 'Genre', 'Comedies.'), ('g878', 'Science fiction', 'Genre', 'Science fiction films.'),
		           ('g27', 'Horror', 'Genre', 'Horror films.'), ('g16', 'Animation', 'Genre', 'Animated films.'), ('g53', 'Thriller', 'Genre', 'Thrillers.'),
		           ('g99', 'Documentary', 'Genre', 'Documentaries.'), ('g10751', 'Family', 'Genre', 'Films for everybody at home.')),
	},
	'tv': {
		'lumen': (('top10', 'Top 10 Shows Today', 'By Lumen', 'The ten shows people look at most on TMDb today, with their numbers. It has styles of its own in Manage rows.'),
		          ('short_series', 'Short series', 'By Lumen', 'Highly rated stories that are told in one season, and are over.'),
		          ('mind_benders', 'Mind-benders', 'By Lumen', 'Time loops, parallel worlds and endings that change everything before them.'),
		          ('classics', 'Modern classics', 'By Lumen', 'Shows that began from 1990 to 2010, that many people saw and still rate highly.'),
		          ('genres', 'Browse by Genre', 'By Lumen', 'A card for each genre, which opens its shows.'),
		          ('new', 'New Episodes', 'From what you watch', 'Your shows with an episode in the last three weeks.'),
		          ('soon_own', 'Coming Soon', 'From what you watch', 'Your shows whose next episode has a date.'),
		          ('because_1', 'Because you watched...', 'From the last show you watched', 'What TMDb recommends after the last show you watched. The row has the name of that show.'),
		          ('because_2', 'Because you watched...', 'From the one before it', 'The same, after the show you watched before that one.')),
		'new': (('trending_day', 'Trending today', 'Updates every day', 'What people are looking at on TMDb today, all over the world.'),
		        ('trending_week', 'Trending this week', 'Updates every day', 'The same over a week, so it changes less from one day to the next.'),
		        ('week', 'On this week', 'New episodes', 'Shows with a new episode in the next seven days.'),
		        ('fresh', 'New shows', 'First seasons', 'Shows that began in the last three months.'),
		        ('popular', 'Popular', 'Changes slowly', 'The most popular shows of the moment, old and new.'),
		        ('mini', 'Miniseries', 'One season', 'Stories that end after a few episodes.')),
		'best': (('best', 'Best rated ever', 'At least 300 votes', 'The highest rated shows on TMDb.'),
		         ('best_year', 'Best of this year', 'Last twelve months', 'The highest rated shows that began in the last twelve months.'),
		         ('best_2010', 'Best of the 2010s', 'By decade', 'The highest rated shows that began from 2010 to 2019.'),
		         ('best_2000', 'Best of the 2000s', 'By decade', 'The highest rated shows that began from 2000 to 2009.'),
		         ('best_1990', 'Best of the 90s', 'By decade', 'The highest rated shows that began from 1990 to 1999.'),
		         ('best_1980', 'Best of the 80s', 'By decade', 'The highest rated shows that began from 1980 to 1989.'),
		         ('gems', 'Hidden gems', 'Few votes, high marks', 'Good shows that not many have seen: rated 7.5 or more, by few people.'),
		         ('best_spanish', 'Best in Spanish', 'By language', 'The highest rated shows made in Spanish.')),
		'topics': (('true_story', 'Based on a true story', 'Topic', 'Shows about something that happened.'),
		           ('heist', 'Heists', 'Topic', 'A plan, a team, and what goes wrong.'),
		           ('time_travel', 'Time travel', 'Topic', 'Then, now, and then again.'),
		           ('space', 'Space', 'Topic', 'Ships, stations and other planets.'),
		           ('whodunit', 'Whodunits', 'Topic', 'Somebody in this house did it.'),
		           ('survival', 'Survival', 'Topic', 'Alone against the cold, the sea or the island.'),
		           ('coming_of_age', 'Coming of age', 'Topic', 'Growing up, one season at a time.'),
		           ('christmas', 'Christmas', 'Topic', 'For December, or for whenever you like.')),
		'studios': tuple((what, name, 'Network', 'Shows made for %s.') for what, name in (
			('hbo', 'HBO'), ('bbc', 'BBC One'), ('amc', 'AMC'), ('fx', 'FX'), ('netflix_own', 'Netflix originals'), ('apple_own', 'Apple TV originals'))),
		'genres': (('g18', 'Drama', 'Genre', 'Dramas.'), ('g35', 'Comedy', 'Genre', 'Comedies.'), ('g80', 'Crime', 'Genre', 'Crime shows.'),
		           ('g10765', 'Sci-fi and fantasy', 'Genre', 'Science fiction and fantasy shows.'), ('g16', 'Animation', 'Genre', 'Animated shows.'),
		           ('g99', 'Documentary', 'Genre', 'Documentary series.'), ('g9648', 'Mystery', 'Genre', 'Mysteries.'), ('g10764', 'Reality', 'Genre', 'Reality shows.')),
	},
}
# of the tab lumen, those that are rows of Lumen's own (config.BUILTIN), with their key there after the page's; and which follow what you watch
BUILT = {'top10': 'top10', 'short': 'short', 'genres': 'genres', 'because_1': 'because_1', 'because_2': 'because_2', 'saga': 'saga', 'new': 'new', 'soon_own': 'soon'}
MINE = 'because_1', 'because_2', 'saga', 'new', 'soon_own'
BRANDS = {'netflix_own': 'Netflix', 'apple_own': 'Apple TV'}  # in the line about them
TOPICS = {'true_story': 9672, 'heist': 10051, 'time_travel': 4379, 'space': 9882, 'whodunit': 12570, 'survival': 10349, 'coming_of_age': 10683, 'christmas': 207317}
# time travel, time loop, time paradox, parallel world and universe, multiverse, alternate dimension and timeline, altered reality, plot twist, twist and surprise ending, mind-bending,
# unreliable narrator
BENDS = '4379|10854|208757|33465|243230|336874|9820|186760|374099|275311|326438|335567|362567|174089'
LANGUAGES = 'fr', 'ja', 'ko', 'it', 'es', 'de', 'zh', 'hi', 'sv', 'pt'  # world cinema
STUDIOS = {'a24': 41077, 'pixar': 3, 'ghibli': 10342, 'marvel': 420, 'blumhouse': 3172, 'working_title': 10163}
NETWORKS = {'hbo': 49, 'bbc': 4, 'amc': 174, 'fx': 88, 'netflix_own': 213, 'apple_own': 2552}
# what: (name, how TMDb writes it, its number there where TMDb can't be asked). The numbers aren't the same in every country, and change as services are renamed.
SERVICES = {
	'netflix': ('Netflix', r'netflix\b', (8,)),
	'prime': ('Prime Video', r'(amazon )?prime video\b', (9, 119)),
	'disney': ('Disney+', r'disney ?(\+|plus)', (337,)),
	'hbomax': ('HBO Max', r'(hbo )?max\b', (1899, 384)),
	'apple': ('Apple TV', r'apple tv( ?\+| plus)?$', (350,)),
	'paramount': ('Paramount+', r'paramount ?(\+|plus)', (531,)),
	'mubi': ('Mubi', r'mubi\b', (11,)),
	'crunchyroll': ('Crunchyroll', r'crunchyroll\b', (283,)),
}
TALK = '10763,10766,10767'  # news, soaps and talk shows have an episode every day: they would fill what is new or popular


def rows(page, tab):
	"""[(what, name, a line under it, about it)] of a tab, in English; the line of the services is empty: it is the country's."""
	if tab == 'services':
		return [(what, name, '', 'Films you can stream on %s.' if page == 'movie' else 'Shows you can stream on %s.') for what, (name, _, _) in SERVICES.items()]
	return WORDS[page][tab]


def spec(page, what, sort, title):
	"""The row, as Manage rows keeps it."""
	return {'key': '%s_tmdb_%s' % (page, what), 'source': 'tmdb', 'what': what, 'sort': sort, 'media': page, 'title': title}


def built(page, what):
	"""The key of a row that is Lumen's own, or None."""
	return '%s_%s' % (page, BUILT[what]) if what in BUILT else None


def country():
	"""(two letters, its name or ''): the one that was chosen (manager.country()), else that of Kodi's region."""
	import xbmc
	chosen = xbmc.getInfoLabel('Skin.String(%s)' % COUNTRY)
	if re.match(r'^[A-Z]{2}$', chosen):
		return chosen, xbmc.getInfoLabel('Skin.String(%s)' % COUNTRY_NAME)
	found = re.search(r'[-_]([A-Za-z]{2})$', xbmc.getLanguage(xbmc.ISO_639_1, True) or '')
	return (found.group(1).upper() if found else 'US'), ''


def by_country(what):
	return what in SERVICES or what in ('cinemas', 'home')


def _day(days):
	return time.strftime('%Y-%m-%d', time.localtime(time.time() + days * 86400))


def _service(f, media, what, where):
	"""The numbers of a service in a country, for with_watch_providers."""
	_, name, numbers = SERVICES[what]
	kind = 'movie' if media == 'movie' else 'tv'
	every = f._cached('providers:%s:%s' % (kind, where), 7 * 86400, lambda: [
		[p['provider_id'], p.get('provider_name') or ''] for p in f.tmdb('/watch/providers/' + kind, watch_region=where).get('results') or []])
	found = [n for n, called in every or [] if re.match(name, called, re.I) and 'channel' not in called.lower()]
	return '|'.join(map(str, dict.fromkeys(found or numbers)))


def query(f, media, what, sort, where):
	"""(path, parameters) to ask TMDb with."""
	movie = media == 'movie'
	kind, first = ('movie', 'primary_release_date') if movie else ('tv', 'first_air_date')
	if what in ('trending_day', 'trending_week'):
		return '/trending/%s/%s' % (kind, what[9:]), {'language': 'en-US'}
	ask = {'language': 'en-US', 'include_adult': 'false', 'sort_by': 'popularity.desc', 'vote_count.gte': 20}
	best = {'sort_by': 'vote_average.desc', 'vote_count.gte': 300}
	if what == 'popular':
		ask.update({'vote_count.gte': 100}, **{} if movie else {'without_genres': TALK})
	elif what == 'cinemas':
		ask.update({'region': where, 'with_release_type': '2|3', 'release_date.gte': _day(-42), 'release_date.lte': _day(0), 'vote_count.gte': 0})
	elif what == 'home':
		ask.update({'region': where, 'with_release_type': '4|5', 'release_date.gte': _day(-91), 'release_date.lte': _day(0), 'vote_count.gte': 5})
	elif what == 'soon':
		ask.update({first + '.gte': _day(1), first + '.lte': _day(91), 'vote_count.gte': 0})
	elif what == 'week':
		ask.update({'air_date.gte': _day(0), 'air_date.lte': _day(7), 'without_genres': TALK})
	elif what == 'fresh':
		ask.update({first + '.gte': _day(-91), first + '.lte': _day(0), 'vote_count.gte': 5, 'without_genres': TALK})
	elif what == 'mini':
		ask.update({'with_type': 2, 'vote_count.gte': 50})
	elif what == 'best':
		ask.update(best)
	elif what == 'best_year':
		ask.update(best, **{first + '.gte': _day(-365), first + '.lte': _day(0), 'vote_count.gte': 200 if movie else 50})
	elif re.match(r'best_\d{4}$', what):
		year = int(what[5:])
		ask.update(best, **{first + '.gte': '%d-01-01' % year, first + '.lte': '%d-12-31' % (year + 9), 'vote_count.gte': 300 if movie else 100})
	elif what == 'best_spanish':
		ask.update(best, **{'with_original_language': 'es', 'vote_count.gte': 200 if movie else 50})
	elif what == 'one_night':
		ask.update({'with_genres': 53, 'without_genres': '27,16', 'with_runtime.gte': 60, 'with_runtime.lte': 100, 'vote_average.gte': 6.5, 'vote_count.gte': 500})
	elif what == 'feel_good':
		ask.update({'with_genres': '35|10751', 'without_genres': '27,53,80,10752', 'vote_average.gte': 7, 'vote_count.gte': 1000})
	elif what == 'mind_benders':
		ask.update({'with_keywords': BENDS, 'without_genres': '10751,16', 'vote_average.gte': 7, 'vote_count.gte': 1000 if movie else 200})
	elif what == 'classics':
		ask.update(best, **{first + '.gte': '1990-01-01', first + '.lte': '2010-12-31', 'vote_count.gte': 5000 if movie else 1000})
	elif what == 'short_series':
		ask.update(best, **{'with_type': 2, 'with_status': 3, 'vote_count.gte': 200})
	elif what.startswith('world_'):
		ask.update(best, **{'with_original_language': what[6:], 'vote_count.gte': 300})
	elif what == 'gems':
		ask.update(best, **{'vote_average.gte': 7.5, 'vote_count.gte': 80, 'vote_count.lte': 400})
	else:
		if what in SERVICES:
			ask.update({'with_watch_providers': _service(f, media, what, where), 'watch_region': where, 'with_watch_monetization_types': 'flatrate|free|ads'})
		elif what in TOPICS:
			ask['with_keywords'] = TOPICS[what]
		elif what in STUDIOS:
			ask['with_companies'] = STUDIOS[what]
		elif what in NETWORKS:
			ask['with_networks'] = NETWORKS[what]
		elif re.match(r'g\d+$', what):
			ask['with_genres'] = what[1:]
		else:
			raise ValueError('unknown row %s' % what)
		if sort == 'rated':
			ask.update({'sort_by': 'vote_average.desc', 'vote_count.gte': 100 if what in STUDIOS or what in NETWORKS else 300 if movie else 100})
		elif sort == 'newest':
			ask.update({'sort_by': first + '.desc', first + '.lte': _day(0), 'vote_count.gte': 10})
	return '/discover/' + kind, ask


def titles(f, media, what, sort, pages=1):
	"""(TMDb's short records of the titles, how many there are in all)."""
	if what == 'world':
		some = [titles(f, media, 'world_' + language, sort)[0] for language in LANGUAGES]
		every = [r for turn in itertools.zip_longest(*some) for r in turn if r]
		return every, len(every)

	def ask(where):
		path, params = query(f, media, what, sort, where)
		found, every = [], 0
		for page in range(1, pages + 1):
			answer = f.tmdb(path, page=page, **params)
			found += answer.get('results') or []
			every = answer.get('total_results') or len(found)
			if page >= (answer.get('total_pages') or 1):
				break
		return list({r['id']: r for r in found}.values()), every  # a title can be on two pages, as the order changes meanwhile
	where = country()[0] if by_country(what) else ''
	found, every = ask(where)
	if what in ('cinemas', 'home') and len(found) < LEAST and where != 'US':
		found, every = ask('US')
	return found, every


def widget(f, spec, limit):
	"""The titles of a row, or of its full list."""
	from lumen import sources
	media, what = spec['media'], spec['what']
	found, every = titles(f, media, what, spec.get('sort') or 'popular', (limit + 19) // 20)
	f.more[spec.get('key')] = every > limit
	items = f._items(media, [r['id'] for r in found], limit=limit)
	if what == 'soon':
		for item in items:
			item['badge'] = sources._short_date(item['meta']['premiered'])
	return items


def first_titles(f, media, what, sort):
	"""The first titles of a row, to look at: [{title, poster, fanart}], and how many there are. From one answer, but in Spanish, where each title's own is asked for."""
	from lumen import lang, refresh, show, sources

	def fetch():
		found, every = titles(f, media, what, sort)
		if lang.spanish():
			some = [m for m in f.details_many([(media, r['id']) for r in found[:6]]) if m]
		else:
			some = [sources._meta(media, r) for r in found[:6]]
		return [[{'title': m['title'], 'poster': m['poster'], 'fanart': m['fanart']} for m in some][:5], every]
	where = '_' + country()[0] if by_country(what) else ''
	return show.cached(refresh.PROFILE, lang.key('tmdbfirst_%s_%s_%s%s' % (media, what, sort, where), titled=True), 6 * 3600, fetch)


def preview(f, media, what):
	"""first_titles() of a row that is Lumen's own: as it is on Home already, or made for this."""
	from lumen import refresh, show, sources
	key = built(media, what)
	kept = refresh.store().read_widget(key) or {}
	if kept.get('items') and key in refresh.widgets():
		return [_first(i) for i in kept['items'][:5]], len(kept['items'])

	def fetch():
		if what == 'genres':  # all of them are a question each
			names = sources.GENRES[media]
			some = [_genre(f, media, *genre) for genre in names[:5]]
			return [some, len(names)]
		items = refresh.build(f, config.builtin_row(media, key))
		return [[_first(i) for i in items[:5]], len(items)]
	from lumen import lang
	return show.cached(refresh.PROFILE, lang.key('tmdbfirst_%s' % key, titled=True), 600 if what in MINE else 6 * 3600, fetch)


def _first(item):
	art = item.get('art') or {}
	return {'title': item['label'], 'poster': item.get('poster') or art.get('poster') or '', 'fanart': item.get('fanart') or art.get('fanart') or ''}


def _genre(f, media, number, name):
	from lumen import lang, sources
	found = f.tmdb('/discover/' + ('movie' if media == 'movie' else 'tv'), language='en-US', sort_by='popularity.desc', with_genres=number, **{'vote_count.gte': 300 if media == 'movie' else 100})
	m = next((m for m in (sources._meta(media, r) for r in found.get('results') or []) if m['poster']), {})
	return {'title': lang.genre(number, name), 'poster': m.get('poster', ''), 'fanart': m.get('fanart', '')}


def keys_by_country():
	from lumen import refresh
	return [k for k, r in refresh.widgets().items() if r['source'] == 'tmdb' and by_country(r['what'])]


def every():
	"""Hours between two looks at a row."""
	return config.lists_every() // 3600
