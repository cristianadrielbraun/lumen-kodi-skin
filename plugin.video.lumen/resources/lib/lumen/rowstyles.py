"""How each row of Home looks: chosen row by row in Manage rows (builder.py), kept with the row in rows.json as style.

The skin has a drawing for each style (tools/build_row_styles.py) and reads which row has which as Home loads, from one skin string, SETTING:
1102spine.1204bill, the row's place on Home (tools/build_home.py: 1101 on for movies, 1201 on for shows) and its style, only those that
don't have the look they come with. Places, not rows: a row that moves takes its style along, so the string changes with the order too.
When it does the skin is loaded again."""
import xbmc

from lumen import config
from lumen.lang import t

SETTING = 'lumen_styles'
SINCE = 0, 52  # the skin's version that knows them
FIRST = {'movie': 1101, 'tv': 1201}
STYLES = (  # keep in sync with tools/build_row_styles.py
	('poster', 'Posters', 'Upright posters'),
	('wide', 'Wide', 'Wide pictures, with the name below'),
	('unfold', 'Unfold', 'Posters; the selected one opens wide'),
	('spine', 'Spines', 'A shelf; the selected one is pulled out'),
	('bill', 'Billboard', 'One large title at a time, with its plot'),
	('logo', 'Logos', 'Small tiles with only the logo'),
	('facts', 'Fact cards', 'The poster with the rating and the plot beside it'),
	('double', 'Two lines', 'Small posters in two lines, to see many at once'),
	('num', 'Big numbers', 'The place in the ranking, as large as the poster'),
)
NAMES = {key: name for key, name, _ in STYLES}
# What a style can't show of a row: the text on new and coming episodes, the genre tiles that have no plot or logo of their own
NOT_FOR = {'airing': ('wide', 'spine', 'double'), 'genres': ('bill', 'facts'), 'continue': ('double',)}


def default(row):
	return 'wide' if row['source'] == 'continue' else 'poster'


def for_row(row):
	"""The styles a row can have, in the same order for every row."""
	return [key for key, _, _ in STYLES if key not in NOT_FOR.get(row['source'], ()) and (key != 'num' or row['source'] == 'top10')]


def of(row):
	style = row.get('style')
	return style if style in for_row(row) else default(row)


def put(row, style):
	"""Give a row a style."""
	row.pop('style', None)
	if style != default(row):
		row['style'] = style


def told(rows):
	"""The skin string for these rows (config.load)."""
	return '.'.join('%d%s' % (FIRST[page] + n, of(row)) for page in config.PAGES for n, row in enumerate(rows[page][:config.SLOTS]) if of(row) != default(row))


def sync(rows):
	"""Give the skin the rows' styles if they aren't what it has: it is loaded again, and comes back where it was."""
	if not config.lumen_skin() or config.skin_before(*SINCE):
		return
	from lumen import music
	new, changed = told(rows), music.sync()  # the Music tab's have a string of their own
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
