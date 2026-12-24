"""How Lumen blurs its pictures: the top bar's frosted glass (bar.py) and the stills of episodes not watched yet
(spoilers.py).

With Pillow where it's installed (CoreELEC's Python has it; Kodi's own on Android and Windows doesn't), unless Lumen
settings > General > Advanced > Blur with Pillow is off; otherwise with Lumen's own plain-Python code (jpegthumb.py reads the
JPEG, softpng.py softens and stretches it). The two look the same and take about as long: on the box Pillow takes 130 ms
to load in each Kodi call and is about 3 times quicker per picture, so it's ahead from about 14 pictures at once.
"""
SETTING = 'lumen_blur_builtin'  # skin bool: Blur with Pillow off
PROPERTY = 'lumen.pillow'  # Home property set by the service: Pillow works here (the setting's row reads it)
_PIL = []  # [Pillow's modules, or None when it can't be loaded], once tried
_FOUND = []  # [Pillow's package is there], once looked for


class _Pillow:
	def __init__(self):
		from PIL import Image, ImageEnhance, ImageFilter
		self.Image, self.ImageEnhance, self.ImageFilter = Image, ImageEnhance, ImageFilter


def _load():
	if not _PIL:
		try:
			_PIL.append(_Pillow())
		except Exception:  # not installed, or a broken install (its compiled part missing)
			_PIL.append(None)
	return _PIL[0]


def installed():
	"""Pillow loads here (loading it costs about 130 ms on the box the first time): for the service."""
	return _load() is not None


def wanted():
	"""Pillow is to be used: its package is there (looked for, not loaded) and the setting is on. Cheap enough to name
	files with before knowing whether any is missing."""
	from lumen import config
	if config.skin_bool(SETTING):
		return False
	if not _FOUND:
		import importlib.util
		try:
			_FOUND.append(importlib.util.find_spec('PIL') is not None)
		except (ImportError, ValueError):
			_FOUND.append(False)
	return _FOUND[0]


def pillow():
	"""Pillow's modules (.Image, .ImageEnhance, .ImageFilter) to blur with, or None: Lumen's own code (also when the
	package is there but doesn't load)."""
	return _load() if wanted() else None
