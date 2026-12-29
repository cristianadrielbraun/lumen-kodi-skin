"""The pictures you chose for a title (artwork.py), in place of those TMDb puts first.

artwork.json, in the profile: {'movie:<tmdb>' | 'tv:<tmdb>': {'poster' | 'fanart' | 'clearlogo': its name at TMDb}}
"""
import json
import os
import threading
import time

from lumen import paths
from lumen.store import save

FILE = os.path.join(paths.PROFILE, 'artwork.json')
AGAIN = 1  # seconds in which the file isn't looked at again: every card asks
_kept, _lock = {'at': 0, 'stamp': None, 'of': {}}, threading.Lock()


def table():
	"""The table of the file."""
	now = time.monotonic()
	if now - _kept['at'] > AGAIN or not _kept['at']:
		try:
			st = os.stat(FILE)
			stamp = st.st_mtime_ns, st.st_size
		except OSError:
			stamp = None
		if stamp != _kept['stamp']:
			try:
				with open(FILE, encoding='utf-8') as f:
					read = json.load(f)
				_kept['of'] = read if isinstance(read, dict) else {}
			except (OSError, ValueError):
				_kept['of'] = {}
			_kept['stamp'] = stamp
		_kept['at'] = now
	return _kept['of']


def put(title, kind, name):
	with _lock:
		_kept['at'] = 0
		every = dict(table())
		mine = {k: v for k, v in dict(every.get(title) or {}, **{kind: name}).items() if v}
		every.pop(title, None)
		if mine:
			every[title] = mine
		os.makedirs(paths.PROFILE, exist_ok=True)
		save(FILE, every)
		_kept['at'] = 0


def address(kind, name):
	from lumen import sources
	made = sources._img({'poster': sources.POSTER, 'fanart': sources.FANART, 'clearlogo': sources.LOGO}[kind], name)
	return made[:-4] + '.png' if made.endswith('.svg') else made  # Kodi can't draw SVG


def over(it, art):
	"""A stored title's pictures (sources.py _item) with those you chose in their place. An episode's own still stays."""
	every = table()
	if not every:
		return art
	m = it.get('meta') or {}
	mine = every.get('%s:%s' % (m.get('media'), m.get('tmdb_id')))
	if not mine:
		return art
	art = dict(art)
	for kind, name in mine.items():
		if kind in ('poster', 'fanart', 'clearlogo'):
			new, tail = address(kind, name), os.path.basename(m.get(kind) or '')
			for place in ('fanart', 'landscape', 'thumb') if kind == 'fanart' else (kind,):
				if place == kind and it.get('mediatype') != 'episode' or not art.get(place) or tail and os.path.basename(art[place]) == tail:
					art[place] = new
	return art
