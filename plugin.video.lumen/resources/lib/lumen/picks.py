"""Which sources Lumen suggests before the source list (sourcelist.py, Lumen settings > Playback > Source list > Show picks first).

Each suggestion answers a question of its own (RULES); which ones are asked, and in what order, is chosen in Choose picks (choosepicks.py). Up to MOST of them become cards. A source is shown once: under the first
question it answers, with the others it answers too said on its card, and the place that leaves goes to the next question. Only
files the debrid service has ready count, and none that failed a moment ago. What a source has inside is known only once Lumen has
looked: an answer that comes later is added to the cards there are (again()); cards never change places.
"""
import xbmc

from lumen.lang import t

RULES = 'best', 'last', 'subs', 'light', 'speed', 'hd', 'sound', 'dub'  # in this order, until another is chosen
UNASKED = 'sound', 'dub'  # until they are chosen
MOST = 4
SETTING, SPEED_SETTING = 'lumen_src_picks', 'lumen_src_speed'  # skin strings: the questions in their order, "best,last,-hd" (-: not asked), and Mbps
SPEED = 40  # Mbps, until another is chosen
SOUNDS = 'TrueHD Atmos', 'DTS:X', 'Dolby TrueHD', 'DTS-HD MA', 'FLAC', 'Dolby Atmos', 'DTS-HD', 'DTS', 'Dolby Digital+', 'Dolby Digital'  # the best first
QUALITIES = {'4K': 0, '1080p': 1, '720p': 2}


def order():
	"""[(question, whether it is asked)], as chosen."""
	out = []
	for word in xbmc.getInfoLabel('Skin.String(%s)' % SETTING).split(','):
		rule = word.lstrip('-')
		if rule in RULES and rule not in [r for r, _ in out]:
			out.append((rule, word == rule))
	return out + [(rule, rule not in UNASKED) for rule in RULES if rule not in [r for r, _ in out]]


def asked():
	return [rule for rule, on in order() if on]


def speed():
	value = xbmc.getInfoLabel('Skin.String(%s)' % SPEED_SETTING)
	return int(value) if value.isdigit() and int(value) else SPEED


def _sound(row):
	"""The best sound first: what it is, then how many channels, then the picture."""
	channels = row['sound'].split(' · ')[0].rsplit(' ', 1)[-1]
	return next((n for n, name in enumerate(SOUNDS) if row['sound'].startswith(name + ' ') or row['sound'] == name), len(SOUNDS)), -float(channels) if channels[:1].isdigit() and channels.count('.') == 1 else 0, _picture(row)


def _picture(row):
	"""The best picture first: its quality, then Dolby Vision before HDR before neither, then the larger file. One filmed in a cinema comes last."""
	return row['kind_name'] == 'CAM', QUALITIES.get(row['bucket'], 3), 0 if 'Vision' in row['hdr'] else 1 if row['hdr'] else 2, -row['size_gb']


def winners(rows, subtitled, dubbed, mbps=None):
	"""{question: the row that answers it}. subtitled(row): it has subtitles in the first language that is looked for; dubbed(row): it has audio in the user's (sublang.dub_lang)."""
	mbps = mbps or speed()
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
		'speed': best([r for r in ready if r.get('mbps') and r['mbps'] <= mbps]),
		# without a 4K one it says nothing the first question doesn't
		'hd': max(hd, key=lambda r: r['size_gb'], default=None) if any(r['bucket'] == '4K' for r in ready) else None,
		'sound': min([r for r in ready if r['sound'] and r['kind_name'] != 'CAM'], key=_sound, default=None),
		'dub': best([r for r in ready if dubbed(r)])}
	return {rule: row for rule, row in found.items() if row}


def choose(rows, subtitled, dubbed, rules=None, mbps=None):
	"""[(row, [the questions it answers, its own first])], the cards from left to right. rules: the questions, in their order; the chosen ones without."""
	cards, found = [], winners(rows, subtitled, dubbed, mbps)
	for rule in asked() if rules is None else rules:
		row = found.get(rule)
		card = next((c for c in cards if c[0] is row), None)
		if card:
			card[1].append(rule)
		elif row and len(cards) < MOST:
			cards.append((row, [rule]))
	return cards


def again(cards, rows, subtitled, dubbed):
	"""More is known of what the files have inside: the questions the cards answer now too. Returns the cards that changed."""
	found, changed, ask = winners(rows, subtitled, dubbed), [], asked()
	for row, rules in cards:
		new = [rule for rule in ask if found.get(rule) is row and rule not in rules]
		if new:
			rules.extend(new)
			changed.append((row, rules))
	return changed


def title(rule, dub=None, mbps=None):
	"""A card's heading: the question. dub: the language of the one about audio (sublang.dub_lang)."""
	if rule == 'dub':
		from lumen import sublang
		return t('%s audio') % sublang.plain(dub, True) if dub else t('Your audio language')
	return {'best': t('Best picture'), 'last': t('As last episode'), 'subs': t('Your subtitles'), 'light': t('Lighter file'), 'speed': t('Under %d Mbps') % (mbps or speed()), 'hd': t('Best 1080p'), 'sound': t('Best sound')}[rule]


def reason(rule, episode, last, language, dub=''):
	"""Why it is there, on its open card. last: the episode the release was watched in, if it is known; language: in_sentence of the first one looked for; dub: of the audio's."""
	if rule == 'last':
		return t('The release you watched episode %s in.') % last if last else t('The release you watched the last episode in.')
	return {
		'best': t('The sharpest file there is for this episode.') if episode else t('The sharpest file there is for this movie.'),
		'subs': t('The best picture that has %s subtitles.') % language,
		'light': t('Full HD with your subtitles, in a small file.'),
		'speed': t('The best picture your connection carries with ease.'),
		'hd': t("The best one that isn't 4K."),
		'sound': t('The richest sound of all the sources.'),
		'dub': t('The best picture with audio in %s.') % dub}[rule]


def also(rule, dub=''):
	"""What an open card says of another question it answers."""
	return {'best': t('The best picture'), 'last': t('Same as last episode'), 'subs': t('Best with your subtitles'), 'light': t('Smallest with subtitles'),
	        'speed': t('Best under %d Mbps') % speed(), 'hd': t('Best in 1080p'), 'sound': t('Best sound'), 'dub': t('Best with %s audio') % dub}[rule]
