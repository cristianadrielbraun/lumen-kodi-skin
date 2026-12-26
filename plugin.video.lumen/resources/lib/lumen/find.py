"""Search among what you have (mine.py): the row In Your Library of Home's search page, above what TMDb finds.

A title is found by the name Kodi has for it, the one Lumen shows, its translation and the original one, whichever of them you typed, without its accents, its
punctuation or the end of its words ("spiderm" is Spider-Man), and with its year beside it ("dune 2021"). No network: it is there before
TMDb has answered, and without internet.

  action=mine_find   the cards of what query finds. The search field (actions.prompt()) looks first how many there are, so that the row is
                     only there when it has some: Home property lumen.query.mine.
"""
import re
import threading
import unicodedata

from lumen import library

MOST = 40  # cards in the row
SMALL = {'a', 'an', 'and', 'the', 'el', 'la', 'los', 'las', 'un', 'una', 'y', 'o', 'of', 'de', 'del'}  # a name found without them will do
_lock, _known = threading.Lock(), {'sig': None, 'names': []}


def words(text):
	"""A name or a search as its words: small, without accents, "Don't" and "S.W.A.T." one word each."""
	plain = ''.join(c for c in unicodedata.normalize('NFD', text.casefold()) if not unicodedata.combining(c))
	return re.findall(r'\w+', re.sub(r"(?<=\w)['’´`]|(?<=\b\w)\.(?=\w\b)", '', plain))


def _signature():
	from lumen import lang, mine
	return mine._signature()[0], lang.signature()


def names():
	"""[(library.Title, [its names, each as its words])] of all that you have. Kept until something changes."""
	from lumen import mine, refresh
	with _lock:
		sig = _signature()
		if sig != _known['sig']:
			titles, first = [title for media in ('movie', 'tv') for title in mine.titles(media)], library.originals()
			_known.update(sig=sig, names=[
				(title, [list(some) for some in {tuple(words(name)) for name in (
					title.title, item['label'], item['meta'].get('translated'), first.get((title.media, title.tmdb))) if name} if some])
				for title, item in zip(titles, library.items(refresh.fetcher(), titles, 0))])
		return _known['names']


def _fits(asked, name):
	"""How well a name goes with what was asked, both as words: 0 the same, 1 it begins so, 2 it has all of it; None: it doesn't."""
	whole, typed = ''.join(name), ''.join(asked)
	if whole == typed:
		return 0
	if whole.startswith(typed):
		return 1
	if all(any(word.startswith(part) for word in name) for part in asked):
		return 2
	if any(''.join(name[n:]).startswith(typed) for n in range(1, len(name))):  # "bay watch", "wall e"
		return 2
	return 2 if not typed.isascii() and typed in whole else None  # no blanks between words, as in Japanese


def look(query):
	"""[library.Title] of what you have that a search is about, the closest first."""
	asked = words(query)
	if not asked:
		return []

	def found(some):
		out = []
		for title, called in names():
			year = str(title.year or '')
			tries = [some] + ([[part for part in some if part != year]] if year in some and len(some) > 1 else [])
			fits = [fit for one in tries for name in called for fit in (_fits(one, name),) if fit is not None]
			if fits:
				out.append((min(fits), library.alphabetical(title.title), title.media, title.tmdb, title))
		return [one[-1] for one in sorted(out, key=lambda one: one[:-1])]
	short = [part for part in asked if part not in SMALL]
	return found(asked) or (found(short) if short and short != asked else [])


def page(params):
	"""action=mine_find: [Card]."""
	from lumen import cards, mine
	style, out = cards.Look(), []
	titles = look(params.get('query') or '')[:MOST]
	for title, item in zip(titles, mine.shown(titles)):
		card = cards.of(item, style, mine=True, asked=params['query'])
		if title.done:
			card.props.update(watched='1', extra='1')
		out.append(card)
	return out
