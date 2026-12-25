"""On-TV row manager (opened from the skin's settings button). Plain Kodi dialogs, no custom windows."""
import xbmc
import xbmcgui

from lumen import config, refresh
from lumen.lang import t

# Whole sentences per page (Spanish word order and gender differ between "películas" and "series").
TITLES = {'movie': 'Movies rows  (Continue Watching is always first)', 'tv': 'TV Shows rows  (Continue Watching is always first)'}
REMOVE = {'movie': 'Remove "%s" from Movies?', 'tv': 'Remove "%s" from TV Shows?'}
ALL_ADDED = {'movie': 'Every Lumen row is already on Movies', 'tv': 'Every Lumen row is already on TV Shows'}
ALL_LIBRARY = {'movie': "Your library's rows are already on Movies", 'tv': "Your library's rows are already on TV Shows"}
NO_LIBRARY = {'movie': "Kodi's library has no movies yet. Add the folder they are in, in %s, and Kodi scans it.",
              'tv': "Kodi's library has no shows yet. Add the folder they are in, in %s, and Kodi scans it."}
SOURCES_PATH = (5, 14211, 14202, 14242)  # Settings, Media, Library, Videos...: where Kodi adds them, by its own names
UNKNOWN = {'movie': "Kodi's library has movies, but Lumen can't tell which ones they are: they have no TMDb, IMDb or TVDB number. "
                    'Scan them again with The Movie Database.',
           'tv': "Kodi's library has shows, but Lumen can't tell which ones they are: they have no TMDb, IMDb or TVDB number. "
                 'Scan them again with The Movie Database.'}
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
	"""Off hides the Downloads tab, the Download buttons and the source list's download options. What is
	already downloaded stays."""
	from lumen import downloads
	on = not downloads.enabled()
	downloads.set_enabled(on)
	xbmc.executebuiltin('SetProperty(lumen.dl.enabled,%s,home)' % ('1' if on else ''))  # now, not at the service's next tick
	if not on and xbmc.getCondVisibility('String.IsEqual(Window(Home).Property(lumen.page),downloads)'):
		xbmc.executebuiltin('SetFocus(9002)')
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


def manage():
	while True:
		choice = dialog.select(t('Manage rows'), [t('Movies'), t('TV Shows')])
		if choice < 0:
			return
		page_menu(config.PAGES[choice])


def _save(rows):
	config.save(refresh.PROFILE, rows)
	refresh.prune()
	refresh.publish()


def page_menu(page):
	pos = 0
	while True:
		rows = refresh.rows()
		lists = rows[page][1:]  # first row is Continue Watching, always there
		labels = ['%d.  %s' % (i + 1, t(r['title'])) for i, r in enumerate(lists)] + ['[B]+  %s[/B]' % t('Add a list')]
		choice = dialog.select(t(TITLES[page]), labels, preselect=pos)
		if choice < 0:
			return
		if choice == len(lists):
			if len(lists) >= config.SLOTS - 1:
				notify(t('A page holds up to %d lists; remove one first') % (config.SLOTS - 1))
			else:
				add_list(page, rows)
			pos = len(rows[page]) - 1
			continue
		pos = row_menu(page, rows, choice)


def row_menu(page, rows, index):
	"""Edit one row; returns the position to preselect afterwards."""
	lists = rows[page][1:]
	row = lists[index]
	choice = dialog.select(t(row['title']), [t('Move up'), t('Move down'), t('Rename'), t('Remove')])
	if choice == 0 and index > 0:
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
		index = max(0, index - 1)
	else:
		return index
	rows[page] = rows[page][:1] + lists
	_save(rows)
	return index


def _in_library(page):
	"""Whether Kodi's library has movies, or shows; when it hasn't, how they get there is said."""
	from lumen import library
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')  # the first time, the whole library is read
	try:
		has, known = library.titles(page)
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	if not known:
		dialog.ok(t('Your library'), t(UNKNOWN[page]) if has else t(NO_LIBRARY[page]) % ' > '.join(
			xbmc.getLocalizedString(i).rstrip('.…') for i in SOURCES_PATH))
	return bool(known)


def add_builtin(page, rows, library=False):
	"""A row Lumen builds itself. library: one of what Kodi's library has, which are offered apart."""
	if library and not _in_library(page):
		return
	have = {r['key'] for r in rows[page]}
	free = [r for r in config.BUILTIN[page] if r['key'] not in have and (r['source'] == 'library') == library]
	if not free:
		notify(t((ALL_LIBRARY if library else ALL_ADDED)[page]))
		return
	pick = dialog.select(t('Your library') if library else t('Lumen rows'), [t(r['title']) for r in free])
	if pick < 0:
		return
	row = config.builtin_row(page, free[pick]['key'])
	rows[page].append(row)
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


def add_list(page, rows):
	choice = dialog.select(t(ADD_TO[page]), [t('Lumen rows (Top 10, My List, Because you watched...)'), t(
		'Your library (new, not watched, everything)')] + [t(s[0]) for s in SOURCES])
	if choice < 0:
		return
	if choice < 2:
		return add_builtin(page, rows, library=choice == 1)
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
