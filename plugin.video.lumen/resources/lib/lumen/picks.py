"""Which sources Lumen suggests before the source list (sourcelist.py, Lumen settings > Playback > Source list > Show picks first).

Each suggestion answers a question of its own (RULES); up to MOST of them become cards. A source is shown once: under the first
question it answers, with the others it answers too said on its card, and the place that leaves goes to the next question. Only
files the debrid service has ready count, and none that failed a moment ago. What a source has inside is known only once Lumen has
looked: an answer that comes later is added to the cards there are (again()); cards never change places.
"""
from lumen.lang import t

RULES = 'best', 'last', 'subs', 'light', 'speed', 'hd'  # in this order
MOST = 4
SPEED = 40  # Mbps
QUALITIES = {'4K': 0, '1080p': 1, '720p': 2}


def _picture(row):
	"""The best picture first: its quality, then Dolby Vision before HDR before neither, then the larger file. One filmed in a cinema comes last."""
	return row['kind_name'] == 'CAM', QUALITIES.get(row['bucket'], 3), 0 if 'Vision' in row['hdr'] else 1 if row['hdr'] else 2, -row['size_gb']


def winners(rows, subtitled):
	"""{question: the row that answers it}. subtitled(row): it has subtitles in the first language that is looked for."""
	ready = [r for r in rows if r['state'] in ('cached', 'cloud') and not r.get('dead')]
	best = lambda some: min(some, key=_picture, default=None)
	hd = [r for r in ready if r['bucket'] == '1080p' and r['size_gb'] and r['kind_name'] != 'CAM']
	subs = [r for r in ready if subtitled(r)]
	light = [r for r in hd if subtitled(r)]
	found = {
		'best': best(ready),
		'last': best([r for r in ready if r.get('same')]),
		'subs': best(subs),
		'light': min(light, key=lambda r: r['size_gb'], default=None),
		'speed': best([r for r in ready if r.get('mbps') and r['mbps'] <= SPEED]),
		# without a 4K one it says nothing the first question doesn't
		'hd': max(hd, key=lambda r: r['size_gb'], default=None) if any(r['bucket'] == '4K' for r in ready) else None}
	return {rule: row for rule, row in found.items() if row}


def choose(rows, subtitled):
	"""[(row, [the questions it answers, its own first])], the cards from left to right."""
	cards, found = [], winners(rows, subtitled)
	for rule in RULES:
		row = found.get(rule)
		card = next((c for c in cards if c[0] is row), None)
		if card:
			card[1].append(rule)
		elif row and len(cards) < MOST:
			cards.append((row, [rule]))
	return cards


def again(cards, rows, subtitled):
	"""More is known of what the files have inside: the questions the cards answer now too. Returns the cards that changed."""
	found, changed = winners(rows, subtitled), []
	for row, rules in cards:
		new = [rule for rule in RULES if found.get(rule) is row and rule not in rules]
		if new:
			rules.extend(new)
			changed.append((row, rules))
	return changed


def title(rule):
	"""A card's heading: the question."""
	return {'best': t('Best picture'), 'last': t('As last episode'), 'subs': t('Your subtitles'), 'light': t('Lighter file'), 'speed': t('Under %d Mbps') % SPEED, 'hd': t('Best 1080p')}[rule]


def reason(rule, episode, last, language):
	"""Why it is there, on its open card. last: the episode the release was watched in, if it is known; language: in_sentence of the first one looked for."""
	if rule == 'last':
		return t('The release you watched episode %s in.') % last if last else t('The release you watched the last episode in.')
	return {
		'best': t('The sharpest file there is for this episode.') if episode else t('The sharpest file there is for this movie.'),
		'subs': t('The best picture that has %s subtitles.') % language,
		'light': t('Full HD with your subtitles, in a small file.'),
		'speed': t('The best picture your connection carries with ease.'),
		'hd': t("The best one that isn't 4K.")}[rule]


def also(rule):
	"""What an open card says of another question it answers."""
	return {'best': t('The best picture'), 'last': t('Same as last episode'), 'subs': t('Best with your subtitles'), 'light': t('Smallest with subtitles'),
	        'speed': t('Best under %d Mbps') % SPEED, 'hd': t('Best in 1080p')}[rule]
