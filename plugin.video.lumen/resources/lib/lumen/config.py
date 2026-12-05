"""Row configuration: which lists appear on each page, in order.

User config lives in addon_data/plugin.video.lumen/rows.json; until the user edits it, the bundled
resources/widgets.json is the default. Each page's first row is always its Continue Watching row.

The skin has SLOTS fixed row slots per page and reads them from Home window properties:
  lumen.<page>.<n>.title / lumen.<page>.<n>.path   (n = 1..SLOTS; empty path = slot hidden, nothing loaded)
"""
import json
import os
import re

PAGES = ('movie', 'tv')
SLOTS = 8
CONTINUE = {'movie': 'movies_continue', 'tv': 'tv_continue'}


def _default(addon_path):
	"""Bundled widgets.json ({key: spec}) -> {page: [rows]}."""
	with open(os.path.join(addon_path, 'resources', 'widgets.json'), encoding='utf-8') as f:
		flat = json.load(f)
	rows = {page: [] for page in PAGES}
	for key, spec in flat.items():
		rows[spec['media']].append(dict(spec, key=key))
	return rows


def load(profile, addon_path):
	try:
		with open(os.path.join(profile, 'rows.json'), encoding='utf-8') as f:
			rows = json.load(f)
	except (OSError, ValueError):
		rows = _default(addon_path)
	for page in PAGES:  # Continue Watching is always present and first
		page_rows = [r for r in rows.get(page, []) if r['source'] != 'continue']
		rows[page] = [{'key': CONTINUE[page], 'source': 'continue', 'media': page, 'title': 'Continue Watching'}] + page_rows
	return rows


def save(profile, rows):
	os.makedirs(profile, exist_ok=True)
	path = os.path.join(profile, 'rows.json')
	with open(path + '.tmp', 'w', encoding='utf-8') as f:
		json.dump(rows, f, ensure_ascii=False, indent=1)
	os.replace(path + '.tmp', path)


def flat(rows):
	"""{key: spec} for every configured row (what the service builds)."""
	return {r['key']: r for page in PAGES for r in rows[page][:SLOTS]}


def list_row(page, mdb_list):
	"""Row spec for an MDBList list chosen in the manager."""
	return {
		'key': '%s_mdbl_%s' % (page, mdb_list['id']),
		'source': 'mdblist',
		'list_id': mdb_list['id'],
		'media': page,
		'title': re.sub(r'\s*/\s*>\d+$', '', mdb_list['name']).strip(),  # drop suffixes like " / >60"
	}
