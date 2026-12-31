"""How each row of Home looks: chosen row by row in Manage rows (builder.py), kept with the row in rows.json as style.

The skin has a drawing for each style, and more for a Top 10's numbers (LOOKS; tools/build_row_styles.py) and reads which row has which as Home loads, from one skin string, SETTING:
1102spine.1204bill, the row's place on Home (tools/build_home.py: 1101 on for movies, 1201 on for shows) and its style, only those that
don't have the look they come with. Places, not rows: a row that moves takes its style along, so the string changes with the order too.
When it does the skin is loaded again.

BUILT_FOR says for how many rows of a page the skin has to build lists as Home loads, by fours: it has room for config.SLOTS, and each takes its time whether it is
used or not."""
import xbmc

from lumen import config
from lumen.lang import t

SETTING = 'lumen_styles'
SINCE = 0, 52  # the skin's version that knows them
FIRST = {'movie': 1101, 'tv': 1201}
BUILT_FOR, BLOCK = 'lumen_slots_%s', 4  # keep in sync with tools/build_home.py; without it, an older add-on's, the skin builds all
STYLES = (  # keep in sync with tools/build_row_styles.py
	('poster', 'Posters', 'Upright posters'),
	('wide', 'Wide', 'Wide pictures, with the name below'),
	('unfold', 'Unfold', 'Posters; the selected one opens wide'),
	('spine', 'Spines', 'A shelf; the selected one is pulled out'),
	('bill', 'Billboard', 'One large title at a time, with its plot'),
	('logo', 'Logos', 'Small tiles with only the logo'),
	('facts', 'Fact cards', 'The poster with the rating and the plot beside it'),
	('double', 'Two lines', 'Small posters in two lines, to see many at once'),
)
# A Top 10 has few of them, those that ten titles fill the screen with and that have room for a number, and how its numbers look, kept with the row as numbers
OF_TOP10 = 'poster', 'wide', 'unfold', 'bill'
NUMBERS = (
	('none', 'No numbers', 'Only the pictures, in their order'),
	('over', 'On the picture', 'Over the lower edge of the picture'),
	('beside', 'Beside', 'As tall as the picture'),
	('corner', 'Corner', 'On a small tab in the corner of the picture'),
	('strip', 'Side strip', 'On a strip beside the picture, which stays free'),
)
# The cards of their own that some of these need: what the skin string says in place of the style. The rest are the style's cards, which show what the card says (told_as())
LOOKS = {
	('poster', 'beside'): 'num', ('poster', 'corner'): 'tab', ('poster', 'strip'): 'slip',
	('wide', 'over'): 'scene', ('wide', 'corner'): 'scene', ('wide', 'beside'): 'broad', ('wide', 'strip'): 'slat',
	('unfold', 'beside'): 'opens', ('unfold', 'strip'): 'flap', ('bill', 'strip'): 'bord',
}
LOOKS_SINCE = 0, 95  # the skin's version that knows them; num is older
NAMES = {key: name for key, name, _ in STYLES}
# What a style can't show of a row: the text on new and coming episodes, the genre tiles that have no plot or logo of their own
NOT_FOR = {'airing': ('wide', 'spine', 'double'), 'genres': ('bill', 'facts'), 'continue': ('double',)}


def default(row):
	return 'wide' if row['source'] == 'continue' else 'poster'


def for_row(row):
	"""The styles a row can have, in the same order for every row."""
	if row['source'] == 'top10':
		return list(OF_TOP10)
	return [key for key, _, _ in STYLES if key not in NOT_FOR.get(row['source'], ())]


def of(row):
	style = row.get('style')
	return style if style in for_row(row) else default(row)


def numbers(row):
	"""How a Top 10 shows its numbers; None: another row. Until skin 0.95 there was a style with large ones, num, and a setting without any."""
	if row['source'] != 'top10':
		return None
	if row.get('numbers') in dict((key, name) for key, name, _ in NUMBERS):
		return row['numbers']
	return 'beside' if row.get('style') == 'num' else 'none' if config.skin_bool('lumen_no_rank') else 'over'


def told_as(row):
	"""The property of its cards that the number goes in (cards.py), '': none."""
	look = numbers(row)
	return {'none': '', 'corner': 'corner'}.get(look, 'big' if look == 'beside' and of(row) == 'bill' else 'rank')


def look(row, old=False):
	"""What the skin draws the row with. old: a skin that has only the styles, and num."""
	one = LOOKS.get((of(row), numbers(row)), of(row))
	return of(row) if old and one != 'num' else one


def put_numbers(row, look):
	style = of(row)
	row['numbers'] = look
	put(row, style)  # num is no longer one


def put(row, style):
	"""Give a row a style."""
	if row['source'] == 'top10':
		row['numbers'] = numbers(row)
	row.pop('style', None)
	if style != default(row):
		row['style'] = style


def told(rows):
	"""The skin string for these rows (config.load)."""
	old = config.skin_before(*LOOKS_SINCE)
	every = [(FIRST[page] + n, row, look(row, old)) for page in config.PAGES for n, row in enumerate(rows[page][:config.SLOTS])]
	return '.'.join('%d%s' % (id, one) for id, row, one in every if one != default(row))


def room(rows):
	"""Tell the skin for how many rows to build lists. True when a page has more than it has them for: it has to be loaded again. When it has
	fewer, that goes with the next time Home is built."""
	more = False
	for page in config.PAGES:
		name = BUILT_FOR % page
		need, now = -(-min(len(rows[page]), config.SLOTS) // BLOCK) * BLOCK, xbmc.getInfoLabel('Skin.String(%s)' % name)
		if now != str(need):
			more = more or now.isdigit() and int(now) < need
			xbmc.executebuiltin('Skin.SetString(%s,%d)' % (name, need))
	return more


def sync(rows):
	"""Give the skin the rows' styles if they aren't what it has, or room for more rows: it is loaded again, and comes back where it was."""
	if not config.lumen_skin():
		return
	more = room(rows)
	if config.skin_before(*SINCE):
		return
	from lumen import music
	new, changed = told(rows), music.sync() or more  # the Music tab's have a string of their own
	if new != xbmc.getInfoLabel('Skin.String(%s)' % SETTING):
		xbmc.executebuiltin('Skin.SetString(%s,%s)' % (SETTING, new) if new else 'Skin.Reset(%s)' % SETTING)
	elif not changed:
		return
	xbmc.sleep(200)  # let it land
	back = config.place()
	config.come_back(back)
	if back:  # Kodi stands still meanwhile: Lumen settings shows its loading sign first, and then loads the skin (tools/build_settings.py reload_sign)
		xbmc.executebuiltin('SetProperty(lumen.reloads,1,home)')
		xbmc.executebuiltin('SetFocus(9091)')
	else:
		xbmc.executebuiltin('ReloadSkin()')
