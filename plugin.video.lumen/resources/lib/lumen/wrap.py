"""Breaks a plot into the lines it takes on screen, before Kodi gets it.

Kodi 21 finds a text box's line breaks by measuring the line anew after each of its characters: 2 to 4 ms of a fast PC for a plot, some
40 of the box, on every step along a row, as the plot shown changes with the focus. A label draws the lines it is given as they are.
So whatever makes a card or a page breaks its plot here, once, with the widths of the skin's fonts (widths.json, made by
tools/make_widths.py), and the skin draws it with a label (Includes_Lumen.xml, L_PlotText); its text box is for a plot that
scrolls, once nobody presses a key.

A character is as wide as Kodi rounds it to, in pixels of the interface; the skin counts in those of a 1080p one.
"""
import json
import os
from bisect import bisect_right
from itertools import accumulate

from lumen import config

PLOT, BIO = 900, 1100  # how wide the skin's plots are, and a person's biography (Custom_1157_LumenPerson.xml)
FONTS = {'L_Plot': ('Inter-Regular.ttf', 27), 'L_Meta': ('Inter-Medium.ttf', 25), 'L_Small': ('Inter-Medium.ttf', 21), 'L_Search': ('Inter-Medium.ttf', 34),
         'L_Title': ('Inter-Medium.ttf', 75), 'L_PageTitle': ('Inter-Medium.ttf', 46), 'L_Header': ('Inter-Medium.ttf', 31)}  # these three are bolder, which is about that much wider
  # skin.lumen/xml/Font.xml; the set Arial has it for all
ROOM = 4  # pixels left free at the end of a line: its last character can be drawn a little wider than it counts
_tables = {}


class _Table(dict):
	"""{character: width}. One that isn't known is as wide as it is tall, as Chinese, Japanese and Korean ones are."""

	def __init__(self, size):
		super().__init__()
		self.size = size

	def __missing__(self, char):
		return self.size


def _table(font):
	name, size = FONTS[font]
	kind, height = config.gui_font()
	if kind == 'Arial':
		name = 'arial.ttf'
	key = name, size, height
	if key not in _tables:
		with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'widths.json'), encoding='utf-8') as f:
			data = json.load(f)[name]
		scale, table = height / 1080, _Table(size)
		for units, chars in data['widths'].items():
			table.update(dict.fromkeys(chars, int(int(units) * size * scale / data['em'] + 0.5) / scale))
		_tables[key] = table
	return _tables[key]


def width(text, font):
	"""How wide a line is."""
	return sum(map(_table(font).__getitem__, text))


def lines(text, width=PLOT, font='L_Plot', most=0):
	"""The text with [CR] wherever Kodi would start a new line in a text box this wide. most: no more lines than this, the last
	one ending in … when the text goes on."""
	if not text:
		return ''
	widths, limit, out = _table(font).__getitem__, width - ROOM, []
	for part in text.replace('[CR]', '\n').splitlines():
		ends, start = list(accumulate(map(widths, part))), 0  # where each character ends, in pixels
		while True:
			edge = limit + (ends[start - 1] if start else 0)
			if not ends or ends[-1] <= edge:
				out.append(part[start:])
				break
			over = bisect_right(ends, edge, start)  # the first character that doesn't fit
			space = part.rfind(' ', start + 1, over + 1)
			cut = space if space > 0 else max(over, start + 1)  # a word longer than the line is cut where it is full
			out.append(part[start:cut])
			start = cut + 1 if space > 0 else cut
			if start >= len(part):
				break
	if most and len(out) > most:
		last = out[most - 1]
		out[most - 1:] = [last[:bisect_right(list(accumulate(map(widths, last))), limit - widths('…'))].rstrip() + '…']
	return '[CR]'.join(out)
