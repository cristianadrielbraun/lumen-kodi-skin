"""Spoiler guard (Lumen settings > General > Hide episode spoilers): episodes not watched yet show a blurred picture
and no description, on the show page, the episode page, the Up Next card and in Downloads.

Kodi can't blur a picture as it draws it, so the blurred copy is made here once per still and kept in
addon_data/.../spoilers. TMDb's 92 px still (about 3 KB) is read at one pixel per 4 x 4 pixels (23 x 13), softened,
smoothly stretched to 92 x 52 and darkened a little, so Kodi's own stretch over a card or the whole screen shows no grid:
with Lumen's own code (jpegthumb.py, softpng.py; about 13 ms per still on the box) or with Pillow, which looks the same
(blur.py says which). The download takes longer. When a still can't be made (no connection, an unusual JPEG), the
episode gets no picture rather than a sharp one.
"""
import io
import os
import urllib.request

from lumen import blur, jpegthumb, softpng

SETTING = 'lumen_spoilers'  # skin bool
SOURCE = 'w92'  # TMDb still size read: 23 x 13 pixels once read, 92 x 52 once stretched
DARKEN = 205  # / 256: about 0.8
VERSION = 4  # bump to make every file again after changing the look
KEEP = 3000  # files kept (about 5 KB each); the oldest go past that


def on():
	from lumen import config
	return config.skin_bool(SETTING)


def _folder():
	from lumen import paths
	return os.path.join(paths.PROFILE, 'spoilers')


def _name(still_path, pillow):
	"""The blurred copy's file name: the way it was made in it, so switching makes them again."""
	return '%s_v%d%s.png' % (os.path.splitext(os.path.basename(still_path))[0], VERSION, 'p' if pillow else '')


def picture(jpeg, pil=None):
	"""TMDb still (JPEG bytes) -> the blurred PNG's bytes; pil: Pillow's modules (blur.pillow()) to make it with."""
	if not pil:
		return softpng.png(*jpegthumb.quarters(jpeg, level=DARKEN))
	Image, ImageFilter = pil.Image, pil.ImageFilter
	img = Image.open(io.BytesIO(jpeg))
	img.draft('RGB', (-(-img.width // 4), -(-img.height // 4)))  # read at 1/4, as jpegthumb does
	img = img.convert('RGB')
	w, h = img.size
	# the same steps: [1 2 1], then a smooth x4 (a linear stretch and a Gaussian of 2 come closest to softpng's)
	img = img.filter(ImageFilter.Kernel((3, 3), (1, 2, 1, 2, 4, 2, 1, 2, 1), 16)).resize((4 * w, 4 * h), Image.BILINEAR)
	img = img.filter(ImageFilter.GaussianBlur(2)).point([v * DARKEN // 256 for v in range(256)] * 3)
	out = io.BytesIO()
	img.save(out, 'PNG', compress_level=1)
	return out.getvalue()


def _make(still_path, dest):
	from lumen.sources import IMG
	url = IMG + SOURCE + still_path
	with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Lumen'}), timeout=15) as r:
		data = picture(r.read(), blur.pillow())  # Pillow loads only once a still is missing
	from lumen.store import tmp_name
	tmp = tmp_name(dest)  # the show page and the episode page can make the same one at once
	with open(tmp, 'wb') as f:
		f.write(data)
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
	"""{TMDb still_path: local blurred PNG} for each still, making the missing ones (downloads in parallel). A still
	that could not be made is left out: the caller shows no picture for it."""
	if not still_paths:
		return {}
	from concurrent.futures import ThreadPoolExecutor
	folder = _folder()
	os.makedirs(folder, exist_ok=True)
	out, todo = {}, []
	pillow = blur.wanted()
	for sp in set(still_paths):
		dest = os.path.join(folder, _name(sp, pillow))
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
