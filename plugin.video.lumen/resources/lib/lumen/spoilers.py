"""Spoiler guard (Lumen settings > General > Hide episode spoilers): episodes not watched yet show a blurred picture
and no description, on the show page, the episode page and the Up Next card.

Kodi can't blur a picture as it draws it, so the blurred copy is made here once per still, like the top bar's glass
(bar.py): TMDb's 300 px still, blurred and a little darker, saved as a small JPEG in addon_data/.../spoilers. Without
Pillow, or when the download fails, the episode gets no picture at all rather than a sharp one.
"""
import io
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor

try:
	from PIL import Image, ImageEnhance, ImageFilter
except ImportError:  # pragma: no cover - depends on the platform
	Image = None

SETTING = 'lumen_spoilers'  # skin bool
SOURCE = 'w300'  # TMDb still size to blur; plenty once blurred
SIZE = (480, 270)  # saved size: the episode cards are 400 x 225
BLUR = 9  # px on the 300 px source: shapes and colours stay, faces and text don't
DARKEN = 0.8
VERSION = 1  # bump to regenerate every file after changing the look
KEEP = 3000  # files kept (about 15 KB each); the oldest go past that


def on():
	from lumen import config
	return config.skin_bool(SETTING)


def _folder():
	from lumen import paths
	return os.path.join(paths.PROFILE, 'spoilers')


def _name(still_path):
	return '%s_v%d.jpg' % (os.path.splitext(os.path.basename(still_path))[0], VERSION)


def _make(still_path, dest):
	from lumen.sources import IMG
	url = IMG + SOURCE + still_path
	with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Lumen'}), timeout=15) as r:
		img = Image.open(io.BytesIO(r.read())).convert('RGB')
	# blur at the source size (cheap), then scale up: the scaling only softens it more
	img = img.filter(ImageFilter.GaussianBlur(BLUR))
	img = ImageEnhance.Brightness(img).enhance(DARKEN).resize(SIZE, Image.BICUBIC)
	from lumen.store import tmp_name
	tmp = tmp_name(dest)  # the show page and the episode page can make the same one at once
	img.save(tmp, 'JPEG', quality=85)
	os.replace(tmp, dest)


def _prune(folder):
	try:
		entries = [e for e in os.scandir(folder) if e.is_file() and not e.name.endswith('.tmp')]
	except OSError:
		return
	if len(entries) <= KEEP:
		return
	entries.sort(key=lambda e: e.stat().st_mtime)
	for e in entries[:len(entries) - KEEP]:
		try:
			os.remove(e.path)
		except OSError:
			pass


def blurred(still_paths, log=None):
	"""{TMDb still_path: local blurred JPEG} for each still, making the missing ones in parallel. A still that could
	not be made is left out: the caller shows no picture for it."""
	if Image is None or not still_paths:
		return {}
	folder = _folder()
	os.makedirs(folder, exist_ok=True)
	out, todo = {}, []
	for sp in set(still_paths):
		dest = os.path.join(folder, _name(sp))
		if os.path.exists(dest):
			out[sp] = dest
		else:
			todo.append((sp, dest))

	def run(job):
		try:
			_make(*job)
			return job
		except Exception as e:
			if log:
				log('spoiler blur failed for %s: %s' % (job[0], e))
			return None

	if todo:
		with ThreadPoolExecutor(6) as pool:
			for job in pool.map(run, todo):
				if job:
					out[job[0]] = job[1]
		_prune(folder)
	return out


def one(still_path, log=None):
	"""The blurred copy of one still ('' when it could not be made)."""
	return blurred([still_path], log).get(still_path, '') if still_path else ''
