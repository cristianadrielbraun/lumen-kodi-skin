#!/usr/bin/env python3
"""Builds Lumen's installable zips and a Kodi repository that serves them.

Run:  python3 tools/build_repo.py https://<where the repository will be served>/
      (or set LUMEN_REPO_URL; the address must end at the folder that holds addons.xml)

Writes dist/repo/, a folder to upload as it is (GitHub Pages, any web server, or a LAN folder):
  addons.xml, addons.xml.md5                       Kodi reads these to see what's new
  <id>/<id>-<version>.zip                          one per add-on: skin.lumen, plugin.video.lumen, script.lumen.testlibrary, repository.lumen,
                                                   with its icon and fanart at the paths its addon.xml gives
  repository.lumen.zip                             the one to "Install from zip" (always the latest version)
  index.html                                       a page listing the files, for Kodi's file manager to browse

repository.lumen points Kodi at this repository and at POV's own (kodifitzwell), so installing the skin pulls in
everything it needs. Kodi reports the whole repository as unreachable when any one address fails: list only what
Lumen requires. Versions come from each add-on's addon.xml: bump them there
before building, or Kodi will not see an update.

Kodi shows all of <news> as what is new in a version, so it holds that version's text and nothing older; the build stops
otherwise. Every version's text, the newest first, is in the add-on's changelog.txt.
"""
import hashlib
import os
import re
import shutil
import sys
import zipfile

import fit_screens
from xml.sax.saxutils import escape, unescape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'dist', 'repo')
ADDONS = ('plugin.video.lumen', 'skin.lumen', 'script.lumen.testlibrary')
REPO_ID, REPO_VERSION = 'repository.lumen', '1.0.1'
# Where Lumen's dependencies come from (their own repositories, as their authors publish them)
OTHERS = (
	('https://kodifitzwell.github.io/repo/packages/addons.xml', 'https://kodifitzwell.github.io/repo/packages/addons.xml.md5',
	 'https://kodifitzwell.github.io/repo/'),  # POV (kodifitzwell)
)
SKIP_DIRS = {'__pycache__'}
SKIP_FILES = re.compile(r'(\.pyc|\.pyo|\.lumen-orig|\.lumen-tmp|~)$|^\.|^Thumbs\.db$')


def addon_xml(folder):
	with open(os.path.join(folder, 'addon.xml'), encoding='utf-8') as f:
		text = f.read()
	return re.sub(r'^<\?xml[^>]*\?>\s*', '', text).strip()


def version(xml):
	return re.search(r'<addon\b[^>]*\bversion="([^"]+)"', xml).group(1)


def check_news(src, addon_id, xml):
	"""Stops the build unless <news> is this version's text alone, and the first line of changelog.txt."""
	news = unescape(re.search(r'<news>(.*?)</news>', xml, re.S).group(1)).strip()
	if not news.startswith(version(xml) + ': ') or re.search(r'^\s*\d+\.\d+\.\d+: ', news[1:], re.M):
		sys.exit("%s: <news> in addon.xml must be the text of %s alone; older ones go in changelog.txt" % (addon_id, version(xml)))
	with open(os.path.join(src, 'changelog.txt'), encoding='utf-8') as f:
		if not f.read().startswith(news + '\n'):
			sys.exit('%s: changelog.txt must start with the <news> of addon.xml' % addon_id)


def zip_addon(src, addon_id, dest):
	"""The add-on folder as Kodi installs it: one top folder named after the id, no caches or hidden files, and for the
	skin none of the PNGs its Textures.xbt holds (packed.py)."""
	count = 0
	skip = set()
	if addon_id == 'skin.lumen':
		from packed import packed_files
		skip = packed_files()
	with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
		for here, dirs, files in os.walk(src):
			dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith('.'))
			for name in sorted(files):
				if SKIP_FILES.search(name):
					continue
				path = os.path.join(here, name)
				if os.path.relpath(path, src).replace(os.sep, '/') in skip:
					continue
				z.write(path, os.path.join(addon_id, os.path.relpath(path, src)).replace(os.sep, '/'))
				count += 1
	return count


def repository_addon(url, folder):
	"""repository.lumen's own folder: its addon.xml and the icon."""
	os.makedirs(folder, exist_ok=True)
	dirs = ['\t\t<dir>\n\t\t\t<info compressed="false">%saddons.xml</info>\n\t\t\t<checksum>%saddons.xml.md5</checksum>\n'
	        '\t\t\t<datadir zip="true">%s</datadir>\n\t\t</dir>' % (escape(url), escape(url), escape(url))]
	for info, checksum, datadir in OTHERS:
		dirs.append('\t\t<dir>\n\t\t\t<info compressed="false">%s</info>\n\t\t\t<checksum>%s</checksum>\n'
		            '\t\t\t<datadir zip="true">%s</datadir>\n\t\t</dir>' % (escape(info), escape(checksum), escape(datadir)))
	xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<addon id="%s" name="Lumen repository" version="%s" provider-name="Cristián Braun">
	<extension point="xbmc.addon.repository" name="Lumen repository">
%s
	</extension>
	<extension point="xbmc.addon.metadata">
		<summary lang="en_GB">Lumen: the skin and its add-on, with POV from its own repository</summary>
		<summary lang="es_ES">Lumen: el skin y su complemento, con POV desde su propio repositorio</summary>
		<summary lang="es_MX">Lumen: el skin y su complemento, con POV desde su propio repositorio</summary>
		<platform>all</platform>
		<license>MIT</license>
		<assets>
			<icon>icon.png</icon>
		</assets>
	</extension>
</addon>
''' % (REPO_ID, REPO_VERSION, '\n'.join(dirs))
	with open(os.path.join(folder, 'addon.xml'), 'w', encoding='utf-8') as f:
		f.write(xml)
	shutil.copy(os.path.join(ROOT, 'skin.lumen', 'resources', 'icon.png'), os.path.join(folder, 'icon.png'))


def main():
	url = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get('LUMEN_REPO_URL', '')).strip()
	if not re.match(r'https?://', url):
		sys.exit(__doc__)
	url = url.rstrip('/') + '/'
	if not fit_screens.is_fitted():
		sys.exit('the pages are for 16:9 only: run tools/fit_screens.py first')
	if os.path.isdir(OUT):
		shutil.rmtree(OUT)
	os.makedirs(OUT)
	staging = os.path.join(ROOT, 'dist', 'staging')
	shutil.rmtree(staging, ignore_errors=True)
	repository_addon(url, os.path.join(staging, REPO_ID))
	sources = [(a, os.path.join(ROOT, a)) for a in ADDONS] + [(REPO_ID, os.path.join(staging, REPO_ID))]
	entries, links = [], []
	for addon_id, src in sources:
		xml = addon_xml(src)
		ver = version(xml)
		if addon_id in ADDONS:
			check_news(src, addon_id, xml)
		folder = os.path.join(OUT, addon_id)
		os.makedirs(folder)
		name = '%s-%s.zip' % (addon_id, ver)
		n = zip_addon(src, addon_id, os.path.join(folder, name))
		# Kodi asks for the pictures at the paths addon.xml declares, inside the add-on's folder here
		for art in re.findall(r'<(?:icon|fanart|banner|clearlogo|screenshot)>([^<]+)</', xml):
			os.makedirs(os.path.dirname(os.path.join(folder, art)), exist_ok=True)
			shutil.copy(os.path.join(src, art), os.path.join(folder, art))
		entries.append(xml)
		links.append('%s/%s' % (addon_id, name))
		print('%-22s %-8s %4d files' % (addon_id, ver, n))
	shutil.copy(os.path.join(OUT, REPO_ID, '%s-%s.zip' % (REPO_ID, REPO_VERSION)), os.path.join(OUT, REPO_ID + '.zip'))
	# Kodi remembers this page's listing once the source has been browsed, and takes any file missing from it in the
	# same folder as not there, without asking the server: unlisted, addons.xml fails with "could not connect"
	links += [REPO_ID + '.zip', 'addons.xml', 'addons.xml.md5']
	text = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addons>\n%s\n</addons>\n' % '\n'.join(entries)
	with open(os.path.join(OUT, 'addons.xml'), 'w', encoding='utf-8') as f:
		f.write(text)
	with open(os.path.join(OUT, 'addons.xml.md5'), 'w') as f:
		f.write(hashlib.md5(text.encode('utf-8')).hexdigest())
	with open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8') as f:  # Kodi's file manager browses links
		f.write('<!DOCTYPE html>\n<html><body>\n%s\n</body></html>\n' % '\n'.join(
			'<a href="%s">%s</a><br>' % (escape(l), escape(os.path.basename(l))) for l in links))
	open(os.path.join(OUT, '.nojekyll'), 'w').close()  # GitHub Pages: serve the files as they are
	shutil.rmtree(staging)
	print('repository for %s in %s' % (url, OUT))


if __name__ == '__main__':
	main()
