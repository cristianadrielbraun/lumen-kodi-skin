"""On-TV row manager (opened from the skin's settings button). Plain Kodi dialogs, no custom windows."""
import xbmc
import xbmcgui

from lumen import config, refresh, rowstyles
from lumen.lang import t

# Whole sentences per page (Spanish word order and gender differ between "películas" and "series").
TITLES = {'movie': 'Movies rows', 'tv': 'TV Shows rows'}
REMOVE = {'movie': 'Remove "%s" from Movies?', 'tv': 'Remove "%s" from TV Shows?'}
ALL_ADDED = {'movie': 'Every Lumen row is already on Movies', 'tv': 'Every Lumen row is already on TV Shows'}
ALREADY = {'movie': 'That row is already on Movies', 'tv': 'That row is already on TV Shows'}
NO_LIBRARY = {'movie': "Kodi's library has no movies yet. Add the folder they are in, and Kodi finds out what each one is.",
              'tv': "Kodi's library has no shows yet. Add the folder they are in, and Kodi finds out what each one is."}
UNKNOWN = {'movie': "Kodi's library has movies, but Lumen can't tell which ones they are: they have no TMDb, IMDb or TVDB number.",
           'tv': "Kodi's library has shows, but Lumen can't tell which ones they are: they have no TMDb, IMDb or TVDB number."}
ADD_TO = {'movie': 'Add a list to Movies', 'tv': 'Add a list to TV Shows'}
NONE_FOUND = {'movie': 'No movies lists found there', 'tv': 'No tv shows lists found there'}
SOURCES = (
	('Top lists on MDBList', '/lists/top', None),
	('Search MDBList', '/lists/search', 'query'),
	('My lists', '/lists/user', None),
	('Liked lists', '/lists/liked', None),
)

dialog = xbmcgui.Dialog()


def notify(msg):
	dialog.notification('Lumen', msg, xbmcgui.NOTIFICATION_INFO, 2500)


def warn(heading, msg):
	"""Something did not happen (the heading), and why: long enough to read."""
	dialog.notification(heading, msg, xbmcgui.NOTIFICATION_WARNING, 6000)


def toggle_downloads():
	"""Off hides the downloads in the Library tab (and that tab, when Kodi's library has nothing), the Download buttons and the source list's
	download options. What is already downloaded stays."""
	from lumen import downloads, mine
	on = not downloads.enabled()
	downloads.set_enabled(on)
	xbmc.executebuiltin('SetProperty(lumen.dl.enabled,%s,home)' % ('1' if on else ''))  # now, not at the service's next tick
	mine.flag()
	xbmcgui.Dialog().notification('Lumen', t('Downloads on') if on else t('Downloads off'), sound=False)


def display_mode():
	"""Standard or Lite: lite trades artwork sharpness and some polish for speed on weak devices."""
	lite = config.lite()
	options = [
		xbmcgui.ListItem(t('Standard'), t('Sharp artwork, frosted glass, 40 titles per row')),
		xbmcgui.ListItem(t('Lite'), t('For weak devices: lighter, without animations')),
	]
	choice = dialog.select(t('Performance'), options, preselect=1 if lite else 0, useDetails=True)
	if choice < 0 or choice == int(lite):
		return
	if choice == 1:
		xbmc.executebuiltin('Skin.SetBool(%s)' % config.LITE_SETTING)
	else:
		xbmc.executebuiltin('Skin.Reset(%s)' % config.LITE_SETTING)
		xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
		try:
			refresh.add_glass()  # rows refreshed while in lite mode have no blurred glass yet
		except Exception as e:
			refresh.log('add_glass failed: %s' % e, xbmc.LOGWARNING)
		finally:
			xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	xbmc.sleep(200)  # let the skin setting land before the rows read it
	refresh.publish()
	# Lite's animations and scroll speed are read when a window loads (Includes_Animations.xml, L_Scroll): reload
	config.come_back(config.place())
	xbmc.executebuiltin('ReloadSkin()')
	xbmc.sleep(1500)
	notify(t('Performance: %s') % (t('Lite') if choice == 1 else t('Standard')))


# The languages Lumen is translated into (lang.py, es.py, the skin's strings.po), by their own name as the settings
# page shows them (Includes_LumenSettings.xml: LumenLanguageName)
LANGUAGES = (('resource.language.en_gb', 'English'), ('resource.language.es_mx', 'Español (México)'),
             ('resource.language.es_es', 'Español (España)'))
NOT_INSTALLED = 'FF808088'  # grey that reads on the dialog's dark rows and on its white focused one


def _rpc(method, **params):
	import json
	res = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
	return res.get('result') or {}


def language():
	"""Lumen settings > Language: Kodi's interface language, one of Lumen's. Lumen's text and the titles' plots follow
	it (lang.py). One not installed in Kodi shows grey; picking it offers to install it (Kodi asks), then switches."""
	now = _rpc('Settings.GetSettingValue', setting='locale.language').get('value')
	installed = [xbmc.getCondVisibility('System.HasAddon(%s)' % i) for i, _ in LANGUAGES]
	labels = [name if ok else '[COLOR %s]%s  %s[/COLOR]' % (NOT_INSTALLED, name, t('(not installed)'))
	          for (_, name), ok in zip(LANGUAGES, installed)]
	ids = [i for i, _ in LANGUAGES]
	choice = dialog.select(t('Language'), labels, preselect=ids.index(now) if now in ids else -1)
	if choice < 0 or ids[choice] == now:
		return
	addon = ids[choice]
	if not installed[choice]:
		xbmc.executebuiltin('InstallAddon(%s)' % addon, True)  # Kodi asks, then downloads it
		monitor = xbmc.Monitor()
		for _ in range(120):  # up to a minute
			if xbmc.getCondVisibility('System.HasAddon(%s)' % addon) or monitor.waitForAbort(0.5):
				break
		if not xbmc.getCondVisibility('System.HasAddon(%s)' % addon):
			return  # declined, or the download failed (Kodi says why)
	_rpc('Settings.SetSettingValue', setting='locale.language', value=addon)  # Kodi reloads in it


META_LANGUAGES = (('', None), ('en', 'English'), ('es-MX', 'Español (Latinoamérica)'), ('es-ES', 'Español (España)'))


def meta_language():
	"""Lumen settings > General > Metadata language: TMDb's titles, plots, genres and episode names in Kodi's language (empty)
	or a fixed one (lang.META_SETTING). The service rebuilds the rows in it (servicemain, lang.signature())."""
	from lumen import lang
	now = lang.meta_setting()
	labels = [name or t('Same as Kodi') for _, name in META_LANGUAGES]
	ids = [i for i, _ in META_LANGUAGES]
	choice = dialog.select(t('Metadata language'), labels, preselect=ids.index(now) if now in ids else 0)
	if choice < 0 or ids[choice] == now:
		return
	if ids[choice]:
		xbmc.executebuiltin('Skin.SetString(%s,%s)' % (lang.META_SETTING, ids[choice]))
	else:
		xbmc.executebuiltin('Skin.Reset(%s)' % lang.META_SETTING)


def refresh_now():
	"""Re-fetch every row from MDBList right away (the service does it every 6 hours)."""
	from lumen.sources import RateLimited
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
	try:
		changed = refresh.refresh()
	except RateLimited as e:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
		refresh.told_quota()
		warn(t('Lists not updated'), str(e))
		return
	except Exception as e:
		changed = None
		refresh.log('manual refresh failed: %s' % e, xbmc.LOGWARNING)
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	if changed is None:
		notify(t('Could not reach MDBList'))
	elif changed:
		notify(t('Lists updated (%d changed)') % len(changed))
	else:
		notify(t('Lists are already up to date'))


def mdblist_signin():
	"""Lumen settings > Home > MDBList account: sign in on this device (signin.py), or out. On a sign-in Lumen's history is filled
	(history.py) and the rows are fetched at once, instead of at the next refresh; signed out, what came from the account goes."""
	from lumen import account, history, signin
	if account.signed_in():
		who = account.name()
		text = t('Signed in as %s.') % who if who else t('Signed in')
		if not dialog.yesno(t('MDBList account'), text, nolabel=t('Back'), yeslabel=t('Sign out')):
			return
		if history.waiting() and not history.send() and not dialog.yesno(
				t('Sign out'), t('MDBList has not been told all you watched yet, and cannot be reached now. That would be lost.'),
				nolabel=t('Back'), yeslabel=t('Sign out')):
			return
		account.end()
		history.forget()
		refresh.forget_account()
		refresh.publish_account('')
		refresh.publish_quota()
		notify(t('Signed out of MDBList'))
		return
	done, error = signin.run()
	if done:
		_signed_in()
	elif error:
		warn(t('Not signed in'), t('MDBList did not approve it.') if error == 'access_denied' else t('MDBList answered: %s') % error)


def _signed_in():
	from lumen import history, tracking
	refresh.publish_account(refresh.tokens()[0])
	notify(t('Signed in to MDBList. Fetching your rows'))
	own = history.pov_keeps()  # POV has kept its own list until now
	try:
		history.need(0)
		history.pov_provider()
		new, halfway = tracking.missing() if own else ({}, [])
		if (new or halfway) and dialog.yesno(t('MDBList account'), t(
				'POV recorded titles on this device that MDBList does not have: %d watched, %d stopped halfway. Add them?') % (len(new), len(halfway)), nolabel=t('No'), yeslabel=t('Add')):
			tracking.bring(new, halfway)
	except Exception as e:  # the service fills it
		refresh.log('history not filled: %s' % e, xbmc.LOGWARNING)
	refresh_now()


def tmdb_key():
	"""Lumen settings > General > Metadata > TMDb key. Optional: Lumen reads TMDb with POV's shared key and keeps doing so unless
	you add your own (free, themoviedb.org > Settings > API). A key is checked with TMDb before it is saved; removing it
	goes back to POV's. Skin.HasSetting(lumen_tmdb_own) tells the settings row which one is in use."""
	from lumen import sources
	own = refresh.own_tmdb_key()
	if own:
		choice = dialog.select(t('TMDb key'), [t('Change your key'), t("Go back to POV's shared key")])
		if choice < 0:
			return
		if choice == 1:
			refresh.set_own_tmdb_key('')
			xbmc.executebuiltin('Skin.Reset(lumen_tmdb_own)')
			notify(t("Using POV's shared TMDb key again"))
			return
	key = dialog.input(t('Your TMDb API key (optional)')).strip()
	if not key:
		notify(t("Nothing changed: still using %s") % (t('your TMDb key') if own else t("POV's shared TMDb key")))
		return
	ok = sources.tmdb_check(key)
	if ok is None:
		notify(t('Could not reach TMDb. Nothing changed'))
	elif not ok:
		notify(t('TMDb did not accept that key. Nothing changed'))
	else:
		refresh.set_own_tmdb_key(key)
		xbmc.executebuiltin('Skin.SetBool(lumen_tmdb_own)')
		notify(t('Lumen now uses your TMDb key'))


def send_history():
	"""Send MDBList what POV recorded only locally (plays whose upload failed, older local history)."""
	from lumen import history, sources, tracking
	if not refresh.tokens()[0]:
		notify(t('Sign in to MDBList first, in Lumen settings > Home'))
		return
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
	try:
		history.sync(0)
		new, halfway = tracking.missing()
		tracking.bring(new, halfway)
		sent = history.send()
		refresh.refresh(refresh.personal_keys())
	except sources.RateLimited as e:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
		refresh.told_quota()
		warn(t('Not synced'), str(e))
		return
	except Exception as e:
		import traceback
		refresh.log('POV history not brought in: %s\n%s' % (e, traceback.format_exc()), xbmc.LOGWARNING)
		sent = False
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	if not sent:
		notify(t('Could not reach MDBList'))
	elif new or halfway:
		notify(t('Sent %d watched and %d in progress') % (len(new), len(halfway)))
	else:
		notify(t('Nothing missing on MDBList'))


GENRES, FEWEST = 4, 5  # rows of this many genres when Home begins to show only what you have, each with at least so many titles
NOTHING = "You have nothing yet: Kodi's library is empty, and so are your downloads. Add the folder your movies or shows are in, and Kodi finds out what each one is."


def _switch(on):
	"""The skin's setting; Kodi sets it a moment later."""
	xbmc.executebuiltin('Skin.%s(%s)' % ('SetBool' if on else 'Reset', config.LOCAL_SETTING), True)
	for _ in range(40):
		if config.local_only() == on:
			return
		xbmc.sleep(50)


def _begin_local():
	"""The first time, the rows of what you have are those that are ready and the genres you have most of."""
	import collections
	from lumen import browse
	rows = refresh.rows(True)
	for page in config.PAGES:
		count = collections.Counter(genre for one in browse.choices_for(page) for genre in one.genres)
		rows[page] += [config.own_row(page, {'genre': genre}, 'added', genre) for genre, n in count.most_common(GENRES) if n >= FEWEST]
	return rows


def local_only():
	"""Lumen settings > Home > Rows > Show on Home: everything, or only what you have, in Kodi's library or among Lumen's downloads. Each has rows of its own
	(config.py). Returns what is left to do once Home has them: the rows further down, or those that weren't fetched meanwhile."""
	from lumen import library, mine
	on, rows = not config.local_only(), None
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
	try:
		if on:
			for page in config.PAGES:  # the first time, the whole library is read
				library.titles(page)
			nothing = not any(mine.titles(page) for page in config.PAGES)
			if not nothing and not config.chosen(refresh.PROFILE, True):
				rows = _begin_local()
		if not on or not nothing:
			_switch(on)
			if rows:
				config.save(refresh.PROFILE, rows)
			refresh.publish_account(refresh.tokens()[0])
			refresh.publish()
			todo = list(refresh.widgets())
			first, rest = (todo[:6], todo[6:]) if on else ([], todo)  # the others are there from before: shown as they are, then brought up to date
			_make(first)
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	if on and nothing:
		if dialog.yesno(t('Your library'), t(NOTHING), yeslabel=t('Add a folder'), nolabel=t('Cancel'), defaultbutton=xbmcgui.DLG_YESNO_YES_BTN):
			from lumen import identify
			identify.manage({'do': 'add'})
		return None
	rowstyles.sync(refresh.rows())  # other rows, in the same places
	notify(t('Home shows only what you have') if on else t('Home shows everything again'))
	return lambda: _make(rest, 0 if on else LATELY)


LATELY = 600  # seconds: rows fetched since then are left as they are when Home shows everything again


def _make(keys, max_age=0):
	try:
		if keys:
			refresh.refresh(keys, max_age=max_age)
	except Exception as e:  # the service goes on with them
		refresh.log('rows not made: %s' % e, xbmc.LOGWARNING)


_open = False  # Manage rows is: it tells the skin the rows' styles as it closes


def manage():
	global _open
	_open = True
	while True:
		choice = dialog.select(t('Manage rows'), [t('Movies'), t('TV Shows')])
		if choice < 0:
			break
		page_menu(config.PAGES[choice])
	rowstyles.sync(refresh.rows())  # not at each change: the skin is loaded again


def _save(rows):
	config.save(refresh.PROFILE, rows)
	refresh.prune()
	refresh.publish()


def page_menu(page):
	pos = 0
	while True:
		rows = refresh.rows()
		lists = rows[page]  # the first is Continue Watching, always there
		labels = ['%d.  %s   [COLOR FF808088]%s[/COLOR]' % (i + 1, t(r['title']), t(rowstyles.NAMES[rowstyles.of(r)])) for i, r in enumerate(lists)] + ['[B]+  %s[/B]' % t('Add a list')]
		choice = dialog.select(t(TITLES[page]), labels, preselect=pos)
		if choice < 0:
			return
		if choice == len(lists):
			if len(lists) >= config.SLOTS:
				notify(t('A page holds up to %d lists; remove one first') % (config.SLOTS - 1))
			else:
				had = {r['key'] for r in rows[page]}
				add_list(page, rows)
				pos = next((n for n, r in enumerate(refresh.rows()[page]) if r['key'] not in had), len(lists))
			continue
		pos = row_menu(page, rows, choice)


def row_menu(page, rows, index):
	"""Edit one row; returns the position to preselect afterwards."""
	lists = rows[page]
	row = lists[index]
	choices = ['%s   [COLOR FF808088]%s[/COLOR]' % (t('Style'), t(rowstyles.NAMES[rowstyles.of(row)]))]
	if row['source'] != 'continue':  # that one is always there, and first
		choices += [t('Move up'), t('Move down'), t('Rename'), t('Remove')]
	choice = dialog.select(t(row['title']), choices) - 1
	if choice == -1:
		if not rowstyles.choose(row):
			return index
	elif choice == 0 and index > 1:
		lists[index - 1], lists[index] = lists[index], lists[index - 1]
		index -= 1
	elif choice == 1 and index < len(lists) - 1:
		lists[index + 1], lists[index] = lists[index], lists[index + 1]
		index += 1
	elif choice == 2:
		title = dialog.input(t('Row title'), t(row['title']))
		if not title or title == t(row['title']):  # unchanged: keep the stored (English) title
			return index
		row['title'] = title
	elif choice == 3:
		if not dialog.yesno(t('Remove row'), t(REMOVE[page]) % t(row['title'])):
			return index
		lists.pop(index)
		index -= 1
	else:
		return index
	_save(rows)
	return index


def _in_library(page):
	"""Whether Kodi's library has movies, or shows; when it hasn't, how they get there is said."""
	from lumen import library, mine
	if config.local_only() and mine.titles(page):  # its rows have the downloads too
		return True
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')  # the first time, the whole library is read
	try:
		has, known = library.titles(page)
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	if not known and dialog.yesno(t('Your library'), t((UNKNOWN if has else NO_LIBRARY)[page]), yeslabel=t('Say what they are') if has else t('Add a folder'), nolabel=t('Cancel'),
	                                  defaultbutton=xbmcgui.DLG_YESNO_YES_BTN):
		from lumen import identify
		identify.manage({'do': 'identify' if has else 'add'})
	return bool(known)


def add_builtin(page, rows):
	"""A row Lumen builds itself."""
	have = {r['key'] for r in rows[page]}
	free = [r for r in config.BUILTIN[page] if r['key'] not in have and r['source'] != 'library']
	if not free:
		notify(t(ALL_ADDED[page]))
		return
	pick = dialog.select(t('Lumen rows'), [t(r['title']) for r in free])
	if pick >= 0:
		_add(page, rows, config.builtin_row(page, free[pick]['key']))


def _add(page, rows, row, first=False):
	"""A row Lumen builds itself goes on a page, at its end or right after Continue Watching, and is made."""
	rows[page].insert(1 if first else len(rows[page]), row)
	config.save(refresh.PROFILE, rows)
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
	try:
		refresh.refresh([row['key']])
	except Exception as e:
		refresh.log('building %s failed: %s' % (row['key'], e), xbmc.LOGWARNING)
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	refresh.publish()
	notify(t('Added "%s"') % t(row['title']))


def add_library(page):
	"""A row of what you have: one of those that are ready, or a genre or some years of it. Whether it is done, as add_own()."""
	from lumen import browse
	if not _in_library(page):
		return
	have = {r['key'] for r in refresh.rows()[page]}
	free = [r for r in config.ready(page) if r['key'] not in have]
	kinds = (('genre', t('Genre'), t('A genre…')), ('years', t('Years'), t('Some years…')))
	while True:
		pick = dialog.select(t('Your library'), [t(r['title']) for r in free] + [name for _, _, name in kinds])
		if pick < 0:
			return
		if pick < len(free):
			return _add_own(page, config.builtin_row(page, free[pick]['key']))
		what, name, _ = kinds[pick - len(free)]
		xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
		try:
			every = browse.choices_for(page)
		finally:
			xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
		if not any(one.genres for one in every):
			notify(t('Could not reach TMDb'))
			return True
		value = browse._value(what, name, {}, every, whole=False)
		if value:
			return add_own(page, {what: value}, 'added')


def add_own(page, by, sort):
	"""A row of what you have, by these filters of the Library tab. Whether it is done, or why not was said: the menu it was chosen in closes then,
	as it would cover the message. False: went back."""
	from lumen import browse
	return _add_own(page, config.own_row(page, by, sort, browse.titled(by)))


def _add_own(page, row):
	rows = refresh.rows()
	if row['key'] in {r['key'] for r in rows[page]}:
		notify(t(ALREADY[page]))
		return True
	if len(rows[page]) >= config.SLOTS:
		notify(t('A page holds up to %d lists; remove one first') % (config.SLOTS - 1))
		return True
	at = dialog.select(t(row['title']), [t('Right after Continue Watching'), t('At the end of the page')])
	if at >= 0:
		_add(page, rows, row, first=not at)
		if not _open:  # the rows after it have other places, and the skin knows their styles by those
			rowstyles.sync(refresh.rows())
	return at >= 0


def add_list(page, rows):
	if config.local_only():
		return add_library(page)
	choice = dialog.select(t(ADD_TO[page]), [t('Lumen rows (Top 10, My List, Because you watched...)'), t(
		'Your library (new, a genre...)')] + [t(s[0]) for s in SOURCES])
	if choice < 0:
		return
	if choice < 2:
		return add_library(page) if choice else add_builtin(page, rows)
	label, path, query_param = SOURCES[choice - 2]
	if query_param:
		query = dialog.input(t('Search MDBList lists'))
		if not query:
			return
		from urllib.parse import quote_plus
		path += '?%s=%s' % (query_param, quote_plus(query))
	f = refresh.fetcher()
	if not f.mdblist_token:
		notify(t('Sign in to MDBList first, in Lumen settings > Home'))
		return
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
	try:
		result = f.mdblist(path)
	except Exception as e:
		result = []
		refresh.log('list browse failed: %s' % e, xbmc.LOGWARNING)
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	if isinstance(result, dict):
		result = result.get('lists') or result.get('items') or []
	wanted = 'movie' if page == 'movie' else 'show'
	have = {r.get('list_id') for r in rows[page]}
	found = [l for l in result if l.get('mediatype') in (wanted, None) and l.get('id') not in have]
	if not found:
		notify(t(NONE_FOUND[page]))
		return
	labels = ['%s   [COLOR 99FFFFFF]%s[/COLOR]' % (l['name'], t('%s items · %s') % (l.get('items', '?'), l.get('user_name') or '')) for l in found]
	pick = dialog.select(t(label), labels)
	if pick < 0:
		return
	row = config.list_row(page, found[pick])
	title = dialog.input(t('Row title'), row['title'])
	if title:
		row['title'] = title
	rows[page].append(row)
	config.save(refresh.PROFILE, rows)
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
	try:
		refresh.refresh([row['key']])  # build it now so the row appears straight away
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	refresh.publish()
	notify(t('Added "%s"') % t(row['title']))
