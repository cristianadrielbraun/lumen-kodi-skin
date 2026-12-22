"""Surprise me (the dice tab): one movie or show worth watching, picked from the user's own Home rows.

No network: the pool is what the rows already hold on disk. Not uniform: titles are weighed by rating and
how many people voted, and favoured when they are on My List, in a "Because you watched" row, or in several
of the user's lists. Already watched titles (POV's records) and the last RECENT picks are left out.

The skin's row asks for action=surprise&media=...&roll=...: the pick plus a few alternatives. The same roll
always returns the same list, so Kodi reloading Home (coming back from the movie page) does not re-roll.
"""
import json
import math
import os
import random

from lumen import paths, refresh
from lumen.store import save

SKIP = ('continue', 'genres')  # not titles to suggest (in progress / genre tiles)
RECENT = 40
STATE = os.path.join(paths.PROFILE, 'surprise.json')


def _load():
	try:
		with open(STATE) as f:
			return json.load(f)
	except (OSError, ValueError):
		return {}


def _save(state):
	os.makedirs(paths.PROFILE, exist_ok=True)
	save(STATE, state)


_pools = {}  # {media: (what its rows were, pool)}: the service, which answers the page, lives long


def pool(media):
	"""{tmdb id: {'rating', 'votes', 'rows': [row titles], 'sources': {row sources}, 'key': a row that has it}} from every row
	of that page."""
	store = refresh.store()
	rows = {key: spec for key, spec in refresh.widgets().items() if spec['media'] == media and spec['source'] not in SKIP}
	now = [(key, spec['title'], spec['source'], store.stamp(key)) for key, spec in rows.items()]
	if _pools.get(media, (None,))[0] == now:
		return _pools[media][1]
	found = {}
	for key, spec in rows.items():
		data = store.read_widget(key) or {}
		title = data.get('title') or spec['title']
		for item in data.get('items') or []:
			if item.get('kind') == 'tile' or item.get('mediatype') == 'episode':
				continue
			m = item['meta']
			entry = found.setdefault(str(m['tmdb_id']), {'rating': m.get('rating') or 0, 'votes': m.get('votes') or 0, 'rows': [],
			                                             'sources': set(), 'key': key})
			if title not in entry['rows']:
				entry['rows'].append(title)
			entry['sources'].add(spec['source'])
	_pools[media] = now, found
	return found


def _watched(media):
	from lumen import show
	return show.watched_titles(media)


def min_rating():
	"""Settings > Surprise: the rating a pick needs (only when too few qualify does it drop 0.5)."""
	from lumen import config
	return config.skin_num('lumen_surprise_min', 6.3)


def weight(entry, strict=True, floor=None):
	rating, votes = entry['rating'], entry['votes']
	floor = min_rating() if floor is None else floor
	if strict and (rating < floor or votes < 150):
		return 0
	if not strict and (rating < floor - 0.5 or votes < 30):
		return 0
	w = (rating - 5.5) ** 2 * math.log10(votes + 10)
	w *= 1 + 0.35 * (len(entry['rows']) - 1)  # in several of your lists
	if 'watchlist' in entry['sources']:
		w *= 2.5
	if 'because' in entry['sources']:
		w *= 1.6
	return w


def why(entry):
	rows, sources = entry['rows'], entry['sources']
	from lumen.lang import t
	rows = [t(r) for r in rows]  # row titles as the skin shows them
	if 'watchlist' in sources:
		reason = t('On My List')
	elif 'because' in sources:
		reason = next((r for r in rows if r.startswith(('Because', 'Porque'))), rows[0])
	elif len(rows) > 2:
		reason = t('In %s, %s and %d more of your lists') % (rows[0], rows[1], len(rows) - 2)
	elif len(rows) == 2:
		reason = t('In %s and %s') % (rows[0], rows[1])
	else:
		reason = t('From %s') % rows[0]
	return '★ %.1f  ·  %s' % (entry['rating'], reason)


def pick(media, roll, more=8):
	"""[(title, why)]: the pick first, then `more` alternatives drawn the same weighted way. The same roll gives the same
	list (each media keeps its own), as it was found."""
	from lumen import config, lang
	state = _load()
	last = state.get('last_' + media) or {}
	if last.get('roll') == roll and last.get('shown') and last.get('lang') == lang.signature():
		return [tuple(s) for s in last['shown']]
	candidates = pool(media)
	if last.get('roll') == roll and (last.get('ids') or [None])[0] in candidates:  # the same titles, in the language set now
		ids = [i for i in last['ids'] if i in candidates]
	else:
		ids = _draw(media, candidates, set(state.get('recent_' + media) or []), more, config)
		if not ids:
			return []
		state['recent_' + media] = ([ids[0]] + [r for r in state.get('recent_' + media) or [] if r != ids[0]])[:RECENT]
	shown = _titles(candidates, ids)
	state['last_' + media] = {'roll': roll, 'ids': ids, 'lang': lang.signature(), 'shown': shown}
	state.pop('last', None)
	_save(state)
	return [tuple(s) for s in shown]


def _draw(media, candidates, recent, more, config):
	"""The ids of a new roll."""
	seen = set() if config.skin_bool('lumen_surprise_seen') else _watched(media)  # Settings > Surprise
	floor = min_rating()
	for strict in (True, False):
		choices = {tid: weight(e, strict, floor) for tid, e in candidates.items() if tid not in seen and tid not in recent}
		choices = {t: w for t, w in choices.items() if w > 0}
		if len(choices) >= 10 or not strict:
			break
	if not choices:  # everything was picked lately: start over
		choices = {tid: weight(e, False, floor) or 1 for tid, e in candidates.items() if tid not in seen}
	ids = []
	while choices and len(ids) <= more:
		tid = random.choices(list(choices), weights=list(choices.values()))[0]
		ids.append(tid)
		del choices[tid]
	return ids


def _titles(candidates, ids):
	"""[(title as its row has it, why)] of the ids."""
	store, found = refresh.store(), {}
	for key in {candidates[i]['key'] for i in ids}:
		for item in (store.read_widget(key) or {}).get('items') or []:
			if item.get('meta'):
				found.setdefault(str(item['meta']['tmdb_id']), item)
	return [(found[i], why(candidates[i])) for i in ids if i in found]
