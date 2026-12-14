"""The release that last gave a show subtitles in the subtitle language (sublang.py), so the next episode's source
list can put it first.

Within a season the same release group ("NTb", "FLUX"...) nearly always means the same subtitles. Two steps:
  1. chosen(): the source list (sourcelist.py, running in POV's Python) notes what was picked to play, in a Home
     window property, since playback starts in another process.
  2. confirm(): when the episode starts, Lumen's service (tracks.py) looks at the tracks really inside the file; only
     a release whose file has full subtitles in the language is remembered, per show, in STATE/releases.json.
The source list then tags and lists first that group's cached sources (same_release()), and Up Next's automatic pick
prefers them (sourcelist.autopick).
"""
import json
import os
import time

import xbmcgui

from lumen import paths

FILE = os.path.join(paths.STATE, 'releases.json')
PENDING = 'lumen.play.src'  # Home window property: what the source list just handed to POV to play
KEEP = 365 * 86400


def _load():
	try:
		with open(FILE, encoding='utf-8') as f:
			return json.load(f)
	except (OSError, ValueError):
		return {}


def _save(data):
	try:
		os.makedirs(paths.STATE, exist_ok=True)
		with open(FILE + '.tmp', 'w', encoding='utf-8') as f:
			json.dump(data, f)
		os.replace(FILE + '.tmp', FILE)
	except OSError:
		pass


def _key(tmdb, season, episode):
	return '%s:%s:%s' % (tmdb, int(season or 0), int(episode or 0))


def chosen(meta, row):
	"""The source list picked row to play. Its release name also goes to the subtitle search (streamsubs.py)."""
	episode = meta.get('mediatype') == 'episode'
	xbmcgui.Window(10000).setProperty(PENDING, json.dumps({
		'key': _key(meta.get('tmdb_id'), meta.get('season') if episode else 0, meta.get('episode') if episode else 0),
		'group': row.get('group') or '', 'file': _file(row), 't': int(time.time()),
		'bucket': row.get('bucket') or '', 'name': row['item'].get('name') or '',
		'meta': {'media': 'episode' if episode else 'movie', 'tmdb': meta.get('tmdb_id'),
		         'season': meta.get('season') if episode else None, 'episode': meta.get('episode') if episode else None}}))


def _file(row):
	from lumen import fallback
	return fallback.file_key(row['item'])


def picked():
	"""What the source list last handed to POV, whatever is playing: {key, group, bucket, name, file, meta}."""
	raw = xbmcgui.Window(10000).getProperty(PENDING)
	try:
		return json.loads(raw) if raw else None
	except ValueError:
		return None


def drop():
	xbmcgui.Window(10000).clearProperty(PENDING)


def pending(play):
	"""What the source list handed to POV for `play` ({key, group, bucket, name}), or None; confirm() clears it."""
	raw = xbmcgui.Window(10000).getProperty(PENDING)
	try:
		picked = json.loads(raw) if raw else None
	except ValueError:
		return None
	return picked if picked and picked.get('key') == _play_key(play) else None


def _play_key(play):
	episode = play.get('media') == 'episode'
	return _key(play['tmdb'], play.get('season') if episode else 0, play.get('episode') if episode else 0)


def confirm(play, kinds):
	"""The episode `play` started; kinds: the full subtitle tracks in the language inside it ('latam' | 'spain' | 'unknown')."""
	home = xbmcgui.Window(10000)
	raw = home.getProperty(PENDING)
	if not raw:
		return None
	home.clearProperty(PENDING)
	try:
		picked = json.loads(raw)
	except ValueError:
		return None
	if play.get('media') != 'episode' or picked.get('key') != _play_key(play):
		return None
	if not kinds or not picked.get('group'):
		return None
	data = _load()
	data[str(play['tmdb'])] = {'group': picked['group'], 'bucket': picked.get('bucket', ''), 'name': picked.get('name', ''),
	                           'season': play.get('season'), 'episode': play.get('episode'), 'kinds': sorted(set(kinds)),
	                           't': int(time.time())}
	now = time.time()
	_save({k: v for k, v in data.items() if now - v.get('t', 0) < KEEP})
	return picked['group']


def last(tmdb):
	"""{group, bucket, season, episode, kinds} that last had subtitles in the language for this show, or None."""
	entry = _load().get(str(tmdb))
	return entry if entry and time.time() - entry.get('t', 0) < KEEP else None


def same_release(entry, row):
	return bool(entry and row.get('group') and row['group'].lower() == entry['group'].lower())
