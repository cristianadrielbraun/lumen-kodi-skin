"""Pre-blurred slice of each backdrop for the skin's top bar pill.

Blurring on the GPU every frame is too slow on this box, so the service does it once per title: take the
part of the backdrop that sits behind the pill, blur and darken it, save a small picture. The skin then only
draws it. With Pillow where it's installed (blur.py says which): a 634 x 84 JPEG. Otherwise with Lumen's own code: the
backdrop's top rows read at 1/4 (jpegthumb.py), the slice and a margin softened and stretched back to the backdrop's
size (softpng.py), the slice kept as a PNG of about 132 x 18 that Kodi stretches over the pill. The two look the same.
"""
import io
import os
import threading

from lumen import blur, chosen, jpegthumb, net, softpng
from lumen.store import save

BACKDROP = (480, 0, 1440, 810)  # x, y, w, h of the Home backdrop on screen; keep in sync with L_Backdrop
PILL = (686, 30, 634, 84)  # x, y, w, h on screen; keep in sync with tools/build_home.py GLASS
PILL_MUSIC = (566, 30, 786, 84)  # the same with the Music tab in it (GLASS_MUSIC)
SOURCE = 'w300'  # backdrop size to cut from; plenty for a blurred strip
BLUR = 6  # px on the 300px-wide source (~38px on screen)
MARGIN = BLUR * 3  # source px blurred with the slice, then cut off, so its edges stay soft and correct
SOFTEN = 3  # Lumen's own blur: [1 2 1] passes added to softpng's, as wide as Pillow's BLUR
DARKEN = 0.6
VERSION = 6  # bump to regenerate all files after changing the look


def pill():
	from lumen import config
	return PILL_MUSIC if config.skin_bool('lumen_music') else PILL


def _end(pil):
	"""How the files' names end: another look, another way of blurring or another bar has files of its own."""
	return '_v%d%s.%s' % (VERSION, 'm' if pill() is PILL_MUSIC else '', 'jpg' if pil else 'png')


def _path(folder, meta, end):
	return os.path.join(folder, '%s_%s%s' % (meta['media'], meta['tmdb_id'], end))


def _slice(width, height):
	"""Where the pill sits on a width x height backdrop: x0, y0, x1, y1 in its pixels."""
	bx, by, bw, bh = BACKDROP
	sx, sy = width / bw, height / bh
	x, y, w, h = pill()
	x, y = x - bx, y - by
	return x * sx, y * sy, (x + w) * sx, (y + h) * sy


def _pillow(data, pil):
	Image = pil.Image
	img = Image.open(io.BytesIO(data)).convert('RGB')
	x0, y0, x1, y1 = _slice(img.width, img.height)
	box = (max(0, x0 - MARGIN), max(0, y0 - MARGIN), min(img.width, x1 + MARGIN), min(img.height, y1 + MARGIN))
	area = img.crop(tuple(round(v) for v in box)).filter(pil.ImageFilter.GaussianBlur(BLUR))
	area = pil.ImageEnhance.Brightness(area).enhance(DARKEN)
	inner = (round(x0 - box[0]), round(y0 - box[1]), round(x1 - box[0]), round(y1 - box[1]))
	# Full pill size and no chroma subsampling: a half-size, odd-width JPEG left a coloured seam at the edge.
	out = io.BytesIO()
	area.crop(inner).resize(pill()[2:], Image.BICUBIC).save(out, 'JPEG', quality=88, subsampling=0)
	return out.getvalue()


def _plain(data):
	width, height = jpegthumb.size(data)
	x0, y0, x1, y1 = _slice(width, height)
	qw, qh, px = jpegthumb.quarters(data, level=round(DARKEN * 256), rows=min(height, int(y1 + MARGIN) + 1))
	# the slice and its margin on the 1/4 grid (a cell: 4 x 4 pixels), then the slice at full size
	cx0, cy0 = max(0, int(x0 - MARGIN) // 4), max(0, int(y0 - MARGIN) // 4)
	cx1, cy1 = min(qw, -(-int(x1 + MARGIN) // 4)), min(qh, -(-int(y1 + MARGIN) // 4))
	w3, cw, ch = 3 * qw, cx1 - cx0, cy1 - cy0
	cut = [v for y in range(cy0, cy1) for v in px[y * w3 + 3 * cx0:y * w3 + 3 * cx1]]
	crop = (round(x0) - 4 * cx0, round(y0) - 4 * cy0, round(x1) - 4 * cx0, round(y1) - 4 * cy0)
	return softpng.png(cw, ch, softpng.soften(cw, ch, cut, SOFTEN), crop=crop)


def _make(url, dest, pil):
	data, _ = net.ask(url, {'User-Agent': 'Lumen'})
	data = _pillow(data, pil) if pil else _plain(data)
	save(dest, data)


def attach(items, folder, log=print, wait=True):
	"""Set art['bar'] on every item that has a backdrop, creating missing files in parallel; without wait, in the background: until its file is
	there, a title has plain glass."""
	pil = blur.pillow()
	os.makedirs(folder, exist_ok=True)
	suffix = _end(pil)
	for name in os.listdir(folder):
		if not name.endswith(suffix) and not name.endswith('.tmp'):  # files from an older look or the other way of
			try:                                                      # blurring (.tmp: another process may be writing it)
				os.remove(os.path.join(folder, name))
			except FileNotFoundError:
				pass
	todo = []
	for item in items:
		meta, fanart = item['meta'], chosen.over(item, item['art']).get('fanart')
		if not fanart:
			continue
		dest = _path(folder, meta, suffix)
		item['art']['bar'] = dest
		if not os.path.exists(dest):
			todo.append((fanart.replace('/w1280/', '/%s/' % SOURCE), dest))

	def run(job):
		try:
			_make(*job, pil)
		except Exception as e:
			log('bar blur failed for %s: %s' % (job[0], e))

	def make():
		with net.ThreadPoolExecutor(6) as pool:
			list(pool.map(run, todo))

	if todo and wait:
		make()
	elif todo:
		threading.Thread(target=make, name='lumen-bar').start()
