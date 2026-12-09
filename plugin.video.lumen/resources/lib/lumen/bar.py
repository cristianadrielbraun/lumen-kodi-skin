"""Pre-blurred slice of each backdrop for the skin's top bar pill.

Blurring on the GPU every frame is too slow on this box, so the service does it once per title: take the
part of the backdrop that sits behind the pill, blur and darken it, save a tiny JPEG. The skin then only
draws a small image. Needs Pillow (bundled with CoreELEC's Python); without it the skin falls back to grey.
"""
import io
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor

try:
	from PIL import Image, ImageEnhance, ImageFilter
except ImportError:  # pragma: no cover - depends on the platform
	Image = None

BACKDROP = (480, 0, 1440, 810)  # x, y, w, h of the Home backdrop on screen; keep in sync with L_Backdrop
PILL = (686, 30, 634, 84)  # x, y, w, h on screen; keep in sync with tools/build_home.py GLASS
SOURCE = 'w300'  # backdrop size to cut from; plenty for a blurred strip
BLUR = 6  # px on the 300px-wide source (~38px on screen)
DARKEN = 0.6
VERSION = 6  # bump to regenerate all files after changing the look


def available():
	return Image is not None


def _path(folder, meta):
	return os.path.join(folder, '%s_%s_v%d.jpg' % (meta['media'], meta['tmdb_id'], VERSION))


def _make(url, dest):
	with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Lumen'}), timeout=15) as r:
		img = Image.open(io.BytesIO(r.read())).convert('RGB')
	bx, by, bw, bh = BACKDROP
	sx, sy = img.width / bw, img.height / bh
	x, y, w, h = PILL
	x, y = x - bx, y - by  # pill position on the backdrop image
	pad = BLUR * 3  # blur with surrounding pixels, then crop, so the slice edges stay soft and correct
	box = (max(0, x * sx - pad), max(0, y * sy - pad), min(img.width, (x + w) * sx + pad), min(img.height, (y + h) * sy + pad))
	area = img.crop(tuple(round(v) for v in box)).filter(ImageFilter.GaussianBlur(BLUR))
	area = ImageEnhance.Brightness(area).enhance(DARKEN)
	inner = (round(x * sx - box[0]), round(y * sy - box[1]), round((x + w) * sx - box[0]), round((y + h) * sy - box[1]))
	# Full pill size and no chroma subsampling: a half-size, odd-width JPEG left a coloured seam at the edge.
	out = area.crop(inner).resize((w, h), Image.BICUBIC)
	tmp = dest + '.tmp'
	out.save(tmp, 'JPEG', quality=88, subsampling=0)
	os.replace(tmp, dest)


def attach(items, folder, log=print):
	"""Set art['bar'] on every item that has a backdrop, creating missing files in parallel."""
	if not available():
		return
	os.makedirs(folder, exist_ok=True)
	suffix = '_v%d.jpg' % VERSION
	for name in os.listdir(folder):
		if not name.endswith(suffix) and not name.endswith('.tmp'):  # files from an older look (.tmp: another
			try:                                                      # process may be writing it right now)
				os.remove(os.path.join(folder, name))
			except FileNotFoundError:
				pass
	todo = []
	for item in items:
		meta, fanart = item['meta'], item['art'].get('fanart')
		if not fanart:
			continue
		dest = _path(folder, meta)
		item['art']['bar'] = dest
		if not os.path.exists(dest):
			todo.append((fanart.replace('/w1280/', '/%s/' % SOURCE), dest))

	def run(job):
		try:
			_make(*job)
		except Exception as e:
			log('bar blur failed for %s: %s' % (job[0], e))

	if todo:
		with ThreadPoolExecutor(6) as pool:
			list(pool.map(run, todo))
