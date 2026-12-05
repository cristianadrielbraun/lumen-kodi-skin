"""On-TV row manager (opened from the skin's settings button). Plain Kodi dialogs, no custom windows."""
import xbmc
import xbmcgui

from lumen import config, refresh

PAGE_NAMES = {'movie': 'Movies', 'tv': 'TV Shows'}
SOURCES = (
	('Top lists on MDBList', '/lists/top', None),
	('Search MDBList', '/lists/search', 'query'),
	('My lists', '/lists/user', None),
	('Liked lists', '/lists/liked', None),
)

dialog = xbmcgui.Dialog()


def notify(msg):
	dialog.notification('Lumen', msg, xbmcgui.NOTIFICATION_INFO, 2500)


def main_menu():
	choice = dialog.select('Lumen', ['Refresh lists now', 'Manage rows', 'Downloads', 'Sync watch history to MDBList', 'Kodi settings'])
	if choice == 2:
		xbmc.executebuiltin('SetFocus(9004)')  # the Home Downloads tab (the menu opens from Home)
		return
	if choice > 2:
		choice -= 1
	if choice == 0:
		refresh_now()
	elif choice == 1:
		manage()
	elif choice == 2:
		send_history()
	elif choice == 3:
		xbmc.executebuiltin('ActivateWindow(Settings)')


def refresh_now():
	"""Re-fetch every row from MDBList right away (the service does it every 6 hours)."""
	from lumen.sources import RateLimited
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
	try:
		changed = refresh.refresh()
	except RateLimited as e:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
		notify('Not now: %s' % e)
		return
	except Exception as e:
		changed = None
		refresh.log('manual refresh failed: %s' % e, xbmc.LOGWARNING)
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	if changed is None:
		notify('Could not reach MDBList')
	elif changed:
		notify('Lists updated (%d changed)' % len(changed))
	else:
		notify('Lists are already up to date')


def send_history():
	"""Send MDBList what POV recorded only locally (plays whose upload failed, older local history)."""
	from lumen import tracking
	token = refresh.tokens()[0]
	if not token:
		notify('MDBList is not available (log in to MDBList in POV)')
		return
	xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
	try:
		watched, progress = tracking.backfill(token, refresh.log)
		refresh.refresh(refresh.keys_for('continue'))
	except Exception as e:
		import traceback
		refresh.log('backfill failed: %s\n%s' % (e, traceback.format_exc()), xbmc.LOGWARNING)
		watched = None
	finally:
		xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
	if watched is None:
		notify('Could not reach MDBList')
	elif watched or progress:
		notify('Sent %d watched and %d in progress' % (watched, progress))
	else:
		notify('Nothing missing on MDBList')


def manage():
	while True:
		choice = dialog.select('Manage rows', ['Movies', 'TV Shows'])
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
		labels = ['%d.  %s' % (i + 1, r['title']) for i, r in enumerate(lists)] + ['[B]+  Add a list[/B]']
		choice = dialog.select('%s rows  (Continue Watching is always first)' % PAGE_NAMES[page], labels, preselect=pos)
		if choice < 0:
			return
		if choice == len(lists):
			if len(lists) >= config.SLOTS - 1:
				notify('A page holds up to %d lists; remove one first' % (config.SLOTS - 1))
			else:
				add_list(page, rows)
			pos = len(rows[page]) - 1
			continue
		pos = row_menu(page, rows, choice)


def row_menu(page, rows, index):
	"""Edit one row; returns the position to preselect afterwards."""
	lists = rows[page][1:]
	row = lists[index]
	choice = dialog.select(row['title'], ['Move up', 'Move down', 'Rename', 'Remove'])
	if choice == 0 and index > 0:
		lists[index - 1], lists[index] = lists[index], lists[index - 1]
		index -= 1
	elif choice == 1 and index < len(lists) - 1:
		lists[index + 1], lists[index] = lists[index], lists[index + 1]
		index += 1
	elif choice == 2:
		title = dialog.input('Row title', row['title'])
		if not title:
			return index
		row['title'] = title
	elif choice == 3:
		if not dialog.yesno('Remove row', 'Remove "%s" from %s?' % (row['title'], PAGE_NAMES[page])):
			return index
		lists.pop(index)
		index = max(0, index - 1)
	else:
		return index
	rows[page] = rows[page][:1] + lists
	_save(rows)
	return index


def add_list(page, rows):
	choice = dialog.select('Add a list to %s' % PAGE_NAMES[page], [s[0] for s in SOURCES])
	if choice < 0:
		return
	label, path, query_param = SOURCES[choice]
	if query_param:
		query = dialog.input('Search MDBList lists')
		if not query:
			return
		from urllib.parse import quote_plus
		path += '?%s=%s' % (query_param, quote_plus(query))
	f = refresh.fetcher()
	if not f.mdblist_token:
		notify('MDBList is not available (log in to MDBList in POV)')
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
		notify('No %s lists found there' % PAGE_NAMES[page].lower())
		return
	labels = ['%s   [COLOR 99FFFFFF]%s items · %s[/COLOR]' % (l['name'], l.get('items', '?'), l.get('user_name') or '') for l in found]
	pick = dialog.select(label, labels)
	if pick < 0:
		return
	row = config.list_row(page, found[pick])
	title = dialog.input('Row title', row['title'])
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
	notify('Added "%s"' % row['title'])
