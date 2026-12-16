"""Measures how much of skin.lumen still comes from Estuary, against the pristine copy in reference/skin.estuary
(git-ignored; Kodi 21's Estuary as CoreELEC ships it).

Run: python3 tools/estuary_check.py                    the whole skin
     python3 tools/estuary_check.py DialogSelect.xml   only these XML files, and the textures and strings they name
Options: --min-run N (default 3), --min-substantive N (default 3), --max-share PCT (default 0), --top N (default 15), --all (every run, every match).

What counts:
- XML: runs of N or more consecutive lines identical to consecutive lines of any Estuary file (lines compared with
  their indentation and spacing collapsed; blank lines skipped). Single lines such as </control> match by chance, so
  only runs count, and only runs with at least --min-substantive (default 3) lines that are not boilerplate: closing
  tags, bare opening tags, plain numbers such as <left>20</left>, single words such as <align>center</align>. Lumen's own screens, written
  without Estuary, show what chance looks like: their runs are all boilerplate. A file's share is the part of its
  lines inside runs.
- Names: references to an include, variable, expression, constant, font or colour that Estuary defines (Lumen's own
  start with L_ or lumen_). font13 is Kodi's fallback font name, so it does not count.
- Textures: a texture whose name is one of Estuary's (in Lumen's .xbt bundles or named in the XML), and any image
  whose pixels are identical to one of Estuary's, wherever it lives. Names Kodi itself asks the skin for (the files at
  the top of media/, such as DefaultFolder.png) are an interface: for those only identical pixels count.
- Strings: any text (msgid in en_gb, msgstr in the translations) identical to one of Estuary's. Ids alone are numbers
  (both skins use Kodi's skin range, 31000-31999): an id with a different text is listed as a note, not a match.
- Files: any other file byte for byte identical to one of Estuary's. Fonts and their licences are third-party (OFL)
  and only noted.

Exit code 1 when a file's share is over --max-share or anything else matches; the target is 0 runs found.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xbt  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SKIN = os.path.join(ROOT, 'skin.lumen')
ESTUARY = os.path.join(ROOT, 'reference', 'skin.estuary')
CACHE = os.path.join(ROOT, 'reference', '.estuary_check_cache.json')
IMAGE_EXT = ('.png', '.jpg', '.jpeg', '.gif')
# Lines any skin writes the same way: closing tags, a bare opening tag (or one with only a type), a plain number for a
# position or size, a single lowercase word (true, center, keep...). A run made mostly of these matches by chance.
BOILERPLATE = re.compile(r'^(</[\w.-]+>|<[\w.-]+( type="\w+")?>|<(?P<n>\w+)>-?[\d.]+r?%?</(?P=n)>|<(?P<w>\w+)>[a-z]+</(?P=w)>)$')
TEXTURE_REF = re.compile(r'[\w$\[\]().,/-]*?([\w./-]+\.(?:png|jpg|jpeg|gif))\b', re.I)
LOCALIZE = re.compile(r'\$LOCALIZE\[(\d+)\]|<(?:label|label2|altlabel|hinttext)>(\d+)</|label="(\d+)"')


def rel(path, base):
	return os.path.relpath(path, base).replace(os.sep, '/')


def files_under(base, exts=None):
	out = []
	for d, _, names in os.walk(base):
		for n in names:
			if exts is None or n.lower().endswith(exts):
				out.append(os.path.join(d, n))
	return sorted(out)


# --- XML -------------------------------------------------------------------------------------------------------

def xml_lines(path):
	"""[(line number, normalised text)] of the lines that carry something."""
	out = []
	with open(path, encoding='utf-8', errors='replace') as f:
		for i, line in enumerate(f, 1):
			t = ' '.join(line.split())
			if t and not t.startswith('<?xml'):
				out.append((i, t))
	return out


def estuary_xml():
	return [p for p in files_under(ESTUARY, ('.xml', '.xsp')) if '/language/' not in p.replace(os.sep, '/')]


def lumen_xml():
	return [p for p in files_under(SKIN, ('.xml',)) if '/language/' not in p.replace(os.sep, '/')]


def ngram_index(paths, n):
	"""{tuple of n normalised lines: (file, first line number)} over Estuary's XML."""
	index = {}
	for p in paths:
		lines = xml_lines(p)
		for i in range(len(lines) - n + 1):
			key = tuple(t for _, t in lines[i:i + n])
			index.setdefault(key, (rel(p, ESTUARY), lines[i][0]))
	return index


def xml_runs(path, index, n, substantive):
	"""(meaningful lines, [(first line, last line, length, estuary file, estuary line)]) for one Lumen file."""
	lines = xml_lines(path)
	covered = [False] * len(lines)
	origin = [None] * len(lines)
	for i in range(len(lines) - n + 1):
		hit = index.get(tuple(t for _, t in lines[i:i + n]))
		if hit:
			for j in range(i, i + n):
				covered[j] = True
				origin[j] = origin[j] or hit
	runs, i = [], 0
	while i < len(lines):
		if not covered[i]:
			i += 1
			continue
		j = i
		while j + 1 < len(lines) and covered[j + 1]:
			j += 1
		if sum(1 for _, t in lines[i:j + 1] if not BOILERPLATE.match(t)) >= substantive:
			runs.append((lines[i][0], lines[j][0], j - i + 1, origin[i][0], origin[i][1]))
		i = j + 1
	return len(lines), runs


# --- Names -----------------------------------------------------------------------------------------------------

NAME_DEFS = {
	'include': re.compile(r'<include\s+name="([^"]+)"'),
	'variable': re.compile(r'<variable\s+name="([^"]+)"'),
	'expression': re.compile(r'<expression\s+name="([^"]+)"'),
	'constant': re.compile(r'<constant\s+name="([^"]+)"'),
	'font': re.compile(r'<font>\s*<name>([^<]+)</name>'),
	'colour': re.compile(r'<color\s+name="([^"]+)"'),
}
NAME_REFS = {
	'include': re.compile(r'<include(?:\s+content="([^"]+)"[^>]*>|(?:\s+condition="[^"]*")?>([^<]+)</include>)'),
	'variable': re.compile(r'\$VAR\[([^\],]+)'),
	'expression': re.compile(r'\$EXP\[([^\]]+)\]'),
	'constant': re.compile(r'<(?:left|top|right|bottom|width|height|posx|posy|centerleft|centertop|itemgap)>([A-Za-z_][\w]*)<'),
	'font': re.compile(r'<font>([^<$]+)</font>|font="([^"$]+)"'),
	'colour': re.compile(r'(?:color|colordiffuse)>([^<$]+)<|(?:color|colordiffuse)="([^"$]+)"|\[COLOR ([^\]]+)\]'),
}
KODI_NAMES = {('font', 'font13')}


def estuary_names():
	"""{kind: set of names} defined by Estuary's XML and colours."""
	names = defaultdict(set)
	for p in estuary_xml():
		with open(p, encoding='utf-8', errors='replace') as f:
			text = f.read()
		for kind, rx in NAME_DEFS.items():
			if kind == 'colour' and '/colors/' not in p.replace(os.sep, '/'):
				continue
			names[kind].update(m.group(1).strip() for m in rx.finditer(text))
	return names


def name_refs(paths, theirs):
	"""{(kind, name): [file:line]} for references to Estuary's names in the given files."""
	refs = defaultdict(list)
	for p in paths:
		with open(p, encoding='utf-8', errors='replace') as f:
			for i, line in enumerate(f, 1):
				for kind, rx in NAME_REFS.items():
					for m in rx.finditer(line):
						name = next((g for g in m.groups() if g), '').strip()
						if name in theirs[kind] and (kind, name) not in KODI_NAMES:
							refs[(kind, name)].append('%s:%d' % (rel(p, SKIN), i))
	return refs


# --- Textures --------------------------------------------------------------------------------------------------

def load_cache():
	try:
		with open(CACHE) as f:
			return json.load(f)
	except (OSError, ValueError):
		return {}


def pixel_hash(im):
	im = im.convert('RGBA')
	return hashlib.sha1(('%dx%d' % im.size).encode() + im.tobytes()).hexdigest()


def bundle_hashes(path, cache):
	"""{entry name: pixel hash} for an .xbt bundle, cached by size and modification time."""
	st = os.stat(path)
	key = '%s:%d:%d' % (os.path.abspath(path), st.st_size, int(st.st_mtime))
	if key not in cache:
		for k in [k for k in cache if k.startswith(os.path.abspath(path) + ':')]:
			del cache[k]
		data, entries = xbt.entries(path)
		cache[key] = {name: pixel_hash(xbt.image(data, frames[0])) for name, frames in entries.items()}
	return cache[key]


def loose_hash(path):
	from PIL import Image
	try:
		with Image.open(path) as im:
			return pixel_hash(im)
	except Exception:
		return None


def estuary_images(cache):
	"""names: {texture name (lowercase): where}, pixels: {pixel hash: where}."""
	names, pixels = {}, {}
	for p in files_under(os.path.join(ESTUARY, 'media'), ('.xbt',)):
		for name, h in bundle_hashes(p, cache).items():
			where = '%s:%s' % (rel(p, ESTUARY), name)
			names.setdefault(name.lower(), where)
			pixels.setdefault(h, where)
	for p in files_under(ESTUARY, IMAGE_EXT):
		r = rel(p, ESTUARY)
		parts = r.split('/')
		if parts[0] == 'themes':  # themes/<theme>/buttons/x.png is served as buttons/x.png
			names.setdefault('/'.join(parts[2:]).lower(), r)
		h = loose_hash(p)
		if h:
			pixels.setdefault(h, r)
	return names, pixels


def interface_name(name):
	"""Kodi asks the skin for these by name (DefaultFolder.png, OverlayWatched.png...): matching the name is expected."""
	return '/' not in name


def texture_refs(paths):
	"""{texture name (lowercase): [file:line]} named in the given XML files, outside Lumen's own lumen/ folder."""
	refs = defaultdict(list)
	for p in paths:
		with open(p, encoding='utf-8', errors='replace') as f:
			for i, line in enumerate(f, 1):
				for m in TEXTURE_REF.finditer(line):
					name = m.group(1)
					if name.lower().startswith(('lumen/', 'special:', 'http')) or '$' in name:
						continue
					refs[name.lower()].append('%s:%d' % (rel(p, SKIN), i))
	return refs


# --- Strings ---------------------------------------------------------------------------------------------------

def po_entries(path):
	"""[(msgctxt, msgid, msgstr)]"""
	out, cur, field = [], {}, None
	unq = lambda s: json.loads(s) if s.startswith('"') else s

	def flush():
		if 'msgid' in cur:
			out.append((cur.get('msgctxt', ''), cur.get('msgid', ''), cur.get('msgstr', '')))
		cur.clear()
	with open(path, encoding='utf-8') as f:
		for line in f:
			line = line.strip()
			if not line or line.startswith('#'):
				if not line and cur:
					flush()
				continue
			m = re.match(r'(msgctxt|msgid|msgstr)\s+(".*")$', line)
			if m:
				if m.group(1) == 'msgctxt' and 'msgid' in cur:
					flush()
				field = m.group(1)
				cur[field] = unq(m.group(2))
			elif line.startswith('"') and field:
				cur[field] += unq(line)
	flush()
	return [e for e in out if e[1] or e[0]]


def string_id(ctxt):
	m = re.match(r'#(\d+)$', ctxt)
	return int(m.group(1)) if m else None


def used_string_ids(paths):
	ids = set()
	for p in paths:
		with open(p, encoding='utf-8', errors='replace') as f:
			for m in LOCALIZE.finditer(f.read()):
				ids.add(int(next(g for g in m.groups() if g)))
	return ids


# --- Report ----------------------------------------------------------------------------------------------------

def main():
	ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
	ap.add_argument('files', nargs='*', help='XML files to check (names in skin.lumen/xml or paths); default: all')
	ap.add_argument('--min-run', type=int, default=3)
	ap.add_argument('--min-substantive', type=int, default=3, help='lines in a run that are not boilerplate')
	ap.add_argument('--max-share', type=float, default=0.0, help='percent of a file allowed inside runs')
	ap.add_argument('--top', type=int, default=15)
	ap.add_argument('--all', action='store_true', help='list every run and match')
	ap.add_argument('--json', help='also write the numbers to this file')
	a = ap.parse_args()
	if not os.path.isdir(ESTUARY):
		sys.exit('reference/skin.estuary is missing: unpack Kodi 21 Estuary there first')
	top = None if a.all else a.top
	failed = False
	summary = {}

	# XML
	if a.files:
		paths = []
		for f in a.files:
			p = f if os.path.exists(f) else os.path.join(SKIN, 'xml', f)
			if not os.path.exists(p):
				sys.exit('no such file: %s' % f)
			paths.append(os.path.abspath(p))
	else:
		paths = lumen_xml()
	index = ngram_index(estuary_xml(), a.min_run)
	rows = []
	for p in paths:
		total, runs = xml_runs(p, index, a.min_run, a.min_substantive)
		inside = sum(r[2] for r in runs)
		rows.append((rel(p, SKIN), total, inside, runs))
	rows.sort(key=lambda r: (-r[2], r[0]))
	all_lines = sum(r[1] for r in rows)
	all_inside = sum(r[2] for r in rows)
	all_runs = sum(len(r[3]) for r in rows)
	over = [r for r in rows if r[1] and 100.0 * r[2] / r[1] > a.max_share]
	clean = [r for r in rows if not r[3]]
	print('XML: %d files, %d lines; %d runs of %d+ lines identical to Estuary cover %d lines (%.1f%%)'
	      % (len(rows), all_lines, all_runs, a.min_run, all_inside, 100.0 * all_inside / max(all_lines, 1)))
	print('     %d files with no run, %d over the %.0f%% limit' % (len(clean), len(over), a.max_share))
	for name, total, inside, runs in [r for r in rows if r[3]][:top]:
		print('  %5.1f%%  %-40s %5d of %5d lines in %d runs' % (100.0 * inside / total, name, inside, total, len(runs)))
		if a.all or len(a.files) > 0:
			for first, last, length, efile, eline in sorted(runs, key=lambda r: -r[2])[:None if a.all else 5]:
				print('           lines %d-%d (%d) = %s:%d' % (first, last, length, efile, eline))
	if top and len([r for r in rows if r[3]]) > top:
		print('  ... and %d more files with runs (--all lists them)' % (len([r for r in rows if r[3]]) - top))
	failed |= bool(over)
	summary['xml'] = {'files': len(rows), 'lines': all_lines, 'runs': all_runs, 'lines_in_runs': all_inside,
	                  'files_with_runs': len(rows) - len(clean),
	                  'per_file': {r[0]: {'lines': r[1], 'in_runs': r[2], 'runs': len(r[3])} for r in rows}}

	# Names
	theirs = estuary_names()
	nrefs = name_refs(paths, theirs)
	kinds = defaultdict(int)
	for kind, _ in nrefs:
		kinds[kind] += 1
	print('\nNames: %d of Estuary\'s names referenced in %d places (%s)'
	      % (len(nrefs), sum(len(v) for v in nrefs.values()), ', '.join('%d %ss' % (v, k) for k, v in sorted(kinds.items())) or 'none'))
	for (kind, name), where in sorted(nrefs.items(), key=lambda kv: -len(kv[1]))[:top]:
		files = sorted({w.rsplit(':', 1)[0] for w in where})
		print('    %-10s %-34s %4d x in %d files, e.g. %s' % (kind, name, len(where), len(files), where[0]))
	if top and len(nrefs) > top:
		print('    ... and %d more' % (len(nrefs) - top))
	failed |= bool(nrefs)
	summary['names'] = {'names': len(nrefs), 'places': sum(len(v) for v in nrefs.values()), 'by_kind': dict(kinds)}

	# Textures
	cache = load_cache()
	est_names, est_pixels = estuary_images(cache)
	lumen_imgs = []  # (where, name or None, pixel hash)
	for p in files_under(os.path.join(SKIN, 'media'), ('.xbt',)):
		for name, h in bundle_hashes(p, cache).items():
			lumen_imgs.append(('%s:%s' % (rel(p, SKIN), name), name.lower(), h))
	for p in files_under(SKIN, IMAGE_EXT):
		r = rel(p, SKIN)
		name = r[len('media/'):].lower() if r.startswith('media/') else None
		lumen_imgs.append((r, name, loose_hash(p)))
	try:
		with open(CACHE, 'w') as f:
			json.dump(cache, f)
	except OSError:
		pass
	refs = texture_refs(paths)
	if a.files:  # only the textures these files name
		lumen_imgs = [i for i in lumen_imgs if i[1] in refs]
	by_name = [i for i in lumen_imgs if i[1] in est_names and not interface_name(i[1])]
	by_pixels = [i for i in lumen_imgs if i[2] in est_pixels]
	ref_names = sorted(n for n in refs if n in est_names and not interface_name(n))
	iface = sorted({i[1] for i in lumen_imgs if i[1] in est_names and interface_name(i[1])})
	print('\nTextures: %d images in Lumen (bundles and files)' % len(lumen_imgs))
	print('  %d carry an Estuary name, %d are pixel-identical to an Estuary image' % (len(by_name), len(by_pixels)))
	per_place = defaultdict(lambda: [0, 0])  # bundle or folder: [Estuary names, identical images]
	for where, _, _ in by_name:
		per_place[where.split(':')[0] if ':' in where else os.path.dirname(where)][0] += 1
	for where, _, _ in by_pixels:
		per_place[where.split(':')[0] if ':' in where else os.path.dirname(where)][1] += 1
	for place, (n, px) in sorted(per_place.items()):
		print('    %-30s %4d Estuary names, %4d identical images' % (place, n, px))
	if a.all:
		for where, _, h in by_pixels:
			print('    identical: %-50s = %s' % (where, est_pixels[h]))
	print('  %d Estuary texture names used in the XML (%d places)' % (len(ref_names), sum(len(refs[n]) for n in ref_names)))
	for n in sorted(ref_names, key=lambda n: -len(refs[n]))[:top]:
		print('    %-50s %3d x, e.g. %s' % (n, len(refs[n]), refs[n][0]))
	if iface:
		print('  note: %d names Kodi asks for (Default*.png and the like) also exist in Estuary; only their pixels count'
		      % len(iface))
	failed |= bool(by_name or by_pixels or ref_names)
	# every texture the windows name, by a fixed path, has to exist in Lumen's media (files or bundles); an include's
	# parameter may hold a name its include puts under lumen/
	have = {i[1] for i in lumen_imgs if i[1]}
	missing = defaultdict(list)
	for p in paths:
		if not rel(p, SKIN).startswith('xml/'):
			continue
		with open(p, encoding='utf-8', errors='replace') as f:
			text = re.sub(r'<!--.*?-->', lambda c: '\n' * c.group(0).count('\n'), f.read(), flags=re.S)  # comments
			for i, line in enumerate(text.split('\n'), 1):
				for m in TEXTURE_REF.finditer(line):
					name = m.group(1).lower()
					if '$' in m.group(0) or name.startswith(('special:', 'http')) or name in have:
						continue
					if '<param' in line and 'lumen/' + name in have:
						continue
					missing[name.lower()].append('%s:%d' % (rel(p, SKIN), i))
	print('  %d textures named in the XML are missing from media/' % len(missing))
	for n in sorted(missing)[:top]:
		print('    %-50s %3d x, e.g. %s' % (n, len(missing[n]), missing[n][0]))
	failed |= bool(missing)
	summary['textures'] = {'missing': len(missing),'images': len(lumen_imgs), 'estuary_names': len(by_name), 'identical_pixels': len(by_pixels),
	                       'estuary_names_in_xml': len(ref_names), 'interface_names': len(iface)}

	# Strings
	used = used_string_ids(paths) if a.files else None
	text_hits, id_notes, total_strings = [], [], 0
	for lang_dir in sorted(os.listdir(os.path.join(SKIN, 'language'))):
		lp = os.path.join(SKIN, 'language', lang_dir, 'strings.po')
		ep = os.path.join(ESTUARY, 'language', lang_dir, 'strings.po')
		if not os.path.exists(lp):
			continue
		mine = po_entries(lp)
		theirs = po_entries(ep) if os.path.exists(ep) else []
		source = lang_dir.endswith('en_gb')
		pick = (lambda e: e[1]) if source else (lambda e: e[2])
		est_texts = {pick(e): e[0] for e in theirs if pick(e)}
		est_ids = {string_id(e[0]): pick(e) for e in theirs if string_id(e[0]) is not None}
		for e in mine:
			sid = string_id(e[0])
			if used is not None and sid not in used:
				continue
			text = pick(e)
			if not text:
				continue
			total_strings += 1
			if text in est_texts:
				text_hits.append((lang_dir, e[0], text, est_texts[text]))
			elif sid in est_ids and source:
				id_notes.append((e[0], text, est_ids[sid]))
	print('\nStrings: %d texts across %d languages' % (total_strings, len(os.listdir(os.path.join(SKIN, 'language')))))
	langs = defaultdict(int)
	for h in text_hits:
		langs[h[0]] += 1
	print('  %d identical to Estuary\'s (%s)' % (len(text_hits), ', '.join('%s %d' % kv for kv in sorted(langs.items())) or 'none'))
	for lang, ctxt, text, ectxt in sorted(text_hits, key=lambda h: not h[0].endswith('en_gb'))[:top]:
		print('    %-6s %-8s %-40s = Estuary %s' % (lang.rsplit('.', 1)[1], ctxt or '(header)', json.dumps(text, ensure_ascii=False)[:40], ectxt))
	if id_notes:
		print('  note: %d en_gb ids share a number with an Estuary string but not its text' % len(id_notes))
	failed |= bool(text_hits)
	summary['strings'] = {'texts': total_strings, 'identical': len(text_hits), 'by_language': dict(langs),
	                      'same_id_other_text': len(id_notes)}

	# Other files
	if not a.files:
		est_files = {}
		for p in files_under(ESTUARY):
			if not p.lower().endswith(IMAGE_EXT + ('.xbt', '.xml', '.po', '.xsp')):
				with open(p, 'rb') as f:
					est_files.setdefault(hashlib.sha1(f.read()).hexdigest(), rel(p, ESTUARY))
		same, third_party = [], []
		for p in files_under(SKIN):
			if p.lower().endswith(IMAGE_EXT + ('.xbt', '.xml', '.po')):
				continue
			with open(p, 'rb') as f:
				h = hashlib.sha1(f.read()).hexdigest()
			if h in est_files:
				(third_party if rel(p, SKIN).startswith('fonts/') else same).append((rel(p, SKIN), est_files[h]))
		print('\nOther files: %d identical to Estuary\'s' % len(same))
		for mine_, theirs_ in same:
			print('    %-40s = %s' % (mine_, theirs_))
		if third_party:
			print('  note: %d font files are the same third-party files (OFL): %s'
			      % (len(third_party), ', '.join(m for m, _ in third_party)))
		failed |= bool(same)
		summary['files'] = {'identical': len(same), 'fonts_same': len(third_party)}

	print('\n%s' % ('FAIL: Estuary content found' if failed else 'OK: nothing from Estuary found'))
	if a.json:
		with open(a.json, 'w') as f:
			json.dump(summary, f, indent=1)
	return 1 if failed else 0


if __name__ == '__main__':
	sys.exit(main())
