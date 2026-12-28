"""How wide a button is at least: Kodi gives it the width of its text, in the language of the moment, and a skin can't ask for it. Its light grows by a fixed
way (build_button_lights.py), which has to fit the shortest text it can have: in English and in Spanish, of every value of its variable."""
import glob
import os
import re
from xml.sax.saxutils import unescape

from PIL import ImageFont

SKIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'skin.lumen')
SURE = .957  # Kodi draws a text a little narrower than Pillow measures it
KODI = .7  # and another language can have a shorter one than Kodi's in English
# What is written into a property or by Kodi itself, at its shortest. Anything else that isn't known counts as nothing
SAID = {
	'lumen.show.next_label': ('Play', 'Reproducir'), 'lumen.show.dl_label': ('Season 1 downloaded', 'Temporada 1 descargada', 'Paused'),
	'lumen.movie.dl_label': ('Paused', 'Queued', 'En cola'), 'lumen.ep.dl_label': ('Paused', 'Queued', 'En cola'),
	'lumen.movie.versions': ('2 versions', '2 versiones'), 'lumen.ep.versions': ('2 versions', '2 versiones'), 'lumen.movie.extras': ('1 extra',),
	'lumen.lib.unknown': ('1',), 'b.move': ('Move', 'Mover'), 'b.rename': ('Rename', 'Cambiar nombre'), 'b.remove': ('Remove', 'Quitar'), 'un.play': ('Play now', 'Reproducir ahora'), 'un.cancel': ('Cancel', 'Cancelar'),
	**{'src.chip.300%d' % n: ('4K  1', 'SD  1', 'All  1') for n in range(1, 6)}}
SEASON = ('Season 1', 'Specials', 'Temporada 1', 'Especiales')  # show.py
BY_KODI = {'2': 'View: List', '3': 'Sort by: Date'}  # the first two buttons over the full lists (My*.xml)


def _strings(path):
	text = open(path, encoding='utf-8').read()
	return {int(n): (a, b) for n, a, b in re.findall(r'msgctxt "#(\d+)"\s*\nmsgid "(.*?)"\nmsgstr "(.*?)"', text)}


class Widths:
	def __init__(self, texts):
		self.ours = [_strings(f) for f in glob.glob(os.path.join(SKIN, 'language', '*', 'strings.po'))]
		self.kodis = _strings(self._kodi())
		self.vars = {}
		for text in texts:
			for name, body in re.findall(r'<variable name="([^"]+)">(.*?)</variable>', text, re.S):
				self.vars[name] = [unescape(v) for v in re.findall(r'<value[^>]*>([^<]*)</value>', body)]
		fonts = re.findall(r'<name>(.*?)</name>\s*<filename>(.*?)</filename>\s*<size>(\d+)</size>', open(os.path.join(SKIN, 'xml', 'Font.xml'), encoding='utf-8').read())
		self.fonts = {name: ImageFont.truetype(os.path.join(SKIN, 'fonts', f), int(size)) for name, f, size in reversed(fonts) if f.startswith('Inter')}

	@staticmethod
	def _kodi():
		"""Kodi's own English texts: tools/kodi_strings.po, those the skin's labels use."""
		return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kodi_strings.po')

	def text(self, label, font):
		"""The width of a label at its shortest."""
		measure = lambda s: self.fonts[font].getlength(s) * SURE
		total = 0
		for kind, what, plain in re.findall(r'\$(LOCALIZE|VAR|INFO)\[((?:[^\[\]]|\[[^\]]*\])*)\]|([^$]+)', re.sub(r'\[/?(?:COLOR|B|I)[^\]]*\]', '', label)):
			if plain:
				total += measure(plain)
			elif kind == 'VAR':
				total += min(self.text(v, font) for v in self.vars[what])
			elif kind == 'LOCALIZE':
				n = int(what)
				if 31000 <= n < 32000:
					total += min(measure(t) for s in self.ours for t in s.get(n, ()) if t)
				else:
					total += measure(self.kodis.get(n, ('',))[0]) * KODI
			else:
				name = re.search(r'Property\(([^)]*)\)', what)
				total += min(measure(t) for t in (SEASON if re.match(r'Container\(1151\).*\.Label$', what) else SAID.get(name.group(1) if name else '', ('',))))
		return total

	def of(self, page, id, value, width=None, min_=0):
		"""value(tag): what the button has; width: its <width>, min_: the attribute of it."""
		if width != 'auto':
			return int(width)
		labels = [value(t) for t in ('label', 'altlabel') if value(t)]
		if page.startswith('My') and id in BY_KODI and not labels:
			labels = [BY_KODI[id]]
			text = self.text(labels[0], value('font')) * KODI
		else:
			text = min([self.text(unescape(l), value('font')) for l in labels] or [0])
		return max(int(min_ or 0), int(text) + 2 * int(value('textoffsetx') or 0))
