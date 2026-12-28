"""What two of the settings' pages can't know by themselves, told on Home for as long as they are open (the service runs each on a thread
when its page opens and sends NotifyAll page_events or page_files: servicemain.py). Without it they only show less.

events(): the event log (skin.lumen EventLog.xml) is a list of events, the newest or the oldest first, and a row knows nothing of the one before it.
lumen.events.first and .last hold the ids of the ones that start and end a day; .today and .yesterday, those days as Kodi writes dates.
files(): the file manager (FileManager.xml): lumen.files.1 and .2, how much room is left in the folder open at each side.
"""
import datetime
import os

import xbmc
import xbmcgui
import xbmcvfs

from lumen.thisdevice import brief
from lumen.lang import t

DAYS = 60  # as many as get a name
# pause(seconds): the service's, True when it is stopping


def _covered():
	"""A menu or a dialog is over the page. Kodi then looks for the page's list and labels in that one and finds nothing: what is told stays as it is."""
	return xbmc.getCondVisibility('System.HasActiveModalDialog')


def _put(home, texts):
	for name, text in texts.items():
		if home.getProperty('lumen.' + name) != text:
			home.setProperty('lumen.' + name, text)


def edges(count, day):
	"""[(first, last)] of each run of equal day(n), n from 0 to count - 1: it leaps ahead and halves, as most days have many events"""
	out, start = [], 0
	while start < count and len(out) < DAYS:
		name, low, step = day(start), start, 1
		while low + step < count and day(low + step) == name:
			low, step = low + step, 2 * step
		high = min(count, low + step)  # low is of that day, high isn't
		while high - low > 1:
			middle = (low + high) // 2
			low, high = (middle, high) if day(middle) == name else (low, middle)
		out.append((start, low))
		start = low + 1
	return out


def events(pause):
	home, seen = xbmcgui.Window(10000), None
	of = lambda n, what: xbmc.getInfoLabel('Container(50).ListItemAbsolute(%d).%s' % (n, what))
	short = xbmc.getRegion('dateshort')
	while xbmc.getCondVisibility('Window.IsActive(eventlog)'):
		today = datetime.date.today()
		count = int(xbmc.getInfoLabel('Container(50).NumItems') or 0)
		now = (today, count, of(0, 'Property(Event.ID)'), of(count - 1, 'Property(Event.ID)') if count else '')
		if now != seen and not _covered():
			days = edges(count, lambda n: of(n, 'Date')) if now[2] else []
			told = {'events.today': today.strftime(short), 'events.yesterday': (today - datetime.timedelta(1)).strftime(short),
			            'events.first': ' '.join(of(a, 'Property(Event.ID)') for a, _ in days), 'events.last': ' '.join(of(b, 'Property(Event.ID)') for _, b in days)}
			if not _covered():  # nor since it began to read
				_put(home, told)
				seen = now
		if pause(.3):
			return


def room(path):
	"""'212 GB free' in a folder of this device or of a disk plugged into it. Not on the network: the other end may not answer"""
	path = xbmcvfs.translatePath(path) if path.startswith('special://') else path
	if not path.startswith('/'):
		return ''
	try:
		disk = os.statvfs(path)
	except OSError:
		return ''
	return t('%s free') % brief(disk.f_bavail * disk.f_frsize) if disk.f_blocks else ''


def files(pause):
	home, seen, turns = xbmcgui.Window(10000), None, 0
	while xbmc.getCondVisibility('Window.IsActive(filemanager)'):
		now = [xbmc.getInfoLabel('Control.GetLabel(%d)' % n) for n in (101, 102)]
		if (now != seen or turns % 10 == 0) and not _covered():  # a copy leaves less
			_put(home, {'files.1': room(now[0]), 'files.2': room(now[1])})
			seen = now
		turns += 1
		if pause(.4):
			return
