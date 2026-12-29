#!/usr/bin/env python3
"""Screens that aren't 16:9: Lumen is drawn for 1920x1080, and Kodi pulls a skin's drawing over the whole screen, whatever its shape. So the skin names
a canvas for each usual shape in addon.xml (Kodi takes the nearest), and this script, the last of all, makes the finished pages fit them:

- every window is moved: to the middle of a wider canvas, to the bottom of a taller one (rows run out over the bottom edge, so there they still do; a panel
  that stands in the middle stays in the middle);
- what reaches an edge of 1920x1080 (backgrounds, backdrops, their dark edges, rows that run out to the right) reaches the edge of the canvas.

The numbers that depend on the canvas are constants, one file of them for each (Includes_LumenScreen*.xml, picked by Skin.AspectRatio as the skin loads).
Their names say what they are on a 16:9 screen, where nothing changes: S_left0 is 0 there, S_wide1920 is 1920. On wider ones the rows hold more cards, and
Includes_LumenScreenWide.xml, before Includes_Lumen.xml, gives the ring that glides over them more places, and Includes_LumenTrip*Wide.xml
(build_info_moves.py), in place of those without Wide, the movements between the pages.

python3 tools/fit_screens.py          makes them fit (again: it takes its own work out first)
python3 tools/fit_screens.py --off    only takes it out, for the other scripts, which read the plain numbers: they do it themselves as they start (plain_pages).
                                      So after any of them: this one. build_repo.py doesn't build without"""
import glob
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
XML = os.path.join(ROOT, 'skin.lumen', 'xml')
ADDON = os.path.join(ROOT, 'skin.lumen', 'addon.xml')
W, H = 1920, 1080
# as wide as 1920x1080 or wider: 1080 high; taller: 1920 wide
SHAPES = [(1920, 1536), (1920, 1440), (1920, 1350), (1920, 1280), (1920, 1200), (1920, 1152), (1920, 1080), (2048, 1080), (2160, 1080), (2280, 1080), (2340, 1080),
          (2400, 1080), (2560, 1080), (2592, 1080), (2880, 1080), (3440, 1080), (3840, 1080)]
NOT = ('Pointer.xml', 'SettingsScreenCalibration.xml')  # Kodi puts these where they belong itself
START, END = '<!-- its screen -->', '<!-- /screen -->'
OVER_VIDEO = ('Includes_LumenPlayer.xml', 'Includes_LumenTracks.xml')  # what they hold goes straight into a window
ADDED = '<!-- not said -->'
PLACES = 20  # of the ring in a row, on the widest one (people, 176 apart)
SIZES = {'left': 'width', 'top': 'height'}


def value(name, shape):
	"""What a constant is on a canvas."""
	x, y = (shape[0] - W) / 2, shape[1] - H
	kind, n = re.fullmatch(r'S_([a-z]+)(-?[\d.]+)', name).groups()
	n = float(n) + {'x': x, 'y': y, 'mid': y / 2, 'left': -x, 'top': -y, 'midtop': -y / 2, 'right': x, 'wide': 2 * x, 'far': -3 * x, 'back': -2 * x, 'high': y, 'tall': 2 * y}[kind]
	return '%g' % n


# --- The pages, by their text: the rest of them stays as it is --------------------------------------------------------------------------------


class Node:
	def __init__(self, tag, attrs, up):
		self.tag, self.attrs, self.up, self.kids, self.inner = tag, attrs, up, [], None

	def child(self, tag):
		return next((k for k in self.kids if k.tag == tag), None)

	def said(self, tag, text):
		k = self.child(tag)
		return text[slice(*k.inner)].strip() if k and k.inner else ''

	def number(self, tag, text):
		try:
			return float(self.said(tag, text) or 0)
		except ValueError:
			return None


def parse(text):
	root = at = Node('', {}, None)
	for m in re.finditer(r'<!--.*?-->|<\?.*?\?>|<(/?)([\w.]+)((?:\s+[\w:]+\s*=\s*(?:"[^"]*"|\'[^\']*\'))*)\s*(/?)>', text, re.S):
		if not m.group(2):
			continue
		if m.group(1):
			at.inner = at.start, m.start()
			at = at.up
			continue
		node = Node(m.group(2), {a: b[1:-1] for a, b in re.findall(r'([\w:]+)\s*=\s*("[^"]*"|\'[^\']*\')', m.group(3))}, at)
		node.start = m.end()
		at.kids.append(node)
		if not m.group(4):
			at = node
	return root


def fit(node, text, x, y, middle, edits):
	"""x, y: where node's children are counted from, None where that isn't known."""
	for k in node.kids:
		if k.tag in ('include', 'definition', 'controls', 'window', 'includes'):
			fit(k, text, x, y, middle, edits)
		if k.tag != 'control':
			continue
		left, top, w, h = (k.number(tag, text) for tag in ('left', 'top', 'width', 'height'))
		X = None if x is None or left is None else x + left
		Y = None if y is None or top is None else y + top
		kind = k.attrs.get('type')
		new = edges(k, kind, X, Y, w, h, text, middle)
		for tag, name in new.items():
			own = k.child(tag)
			n = '%g' % k.number(tag, text)
			if own:
				edits.append((*own.inner, 'S_%s%s' % (name, n)))
			else:  # not said: 0
				edits.append((k.start, k.start, '<%s>S_%s0</%s>%s' % (tag, name, tag, ADDED)))
		if kind in ('group', 'grouplist'):
			line = kind == 'grouplist'
			down = k.said('orientation', text) == 'vertical'
			fit(k, text, None if line and not down else X, None if line and down else Y, middle, edits)


def edges(k, kind, X, Y, w, h, text, middle):
	if X is None or not w:
		return {}
	right, out = X + w == W, {}
	if kind in ('list', 'panel', 'grouplist'):
		row = k.said('orientation', text) == 'horizontal'
		if right and (kind == 'grouplist' and not row and (h or 0) > 300 or kind != 'grouplist' and row and X):
			out['width'] = 'right'
		return out
	if kind not in ('image', 'videowindow', 'visualisation', 'button') or kind == 'button' and w < W:
		return out
	if X == W and w == W:  # it waits outside, on the right
		out.update(left='right', width='wide')
	elif X == -W and w == W:  # or on the left
		out.update(left='far', width='wide')
	elif X == 0 and right:
		out.update(left='left', width='wide')
	elif X == 0 and Y == 0 and h == H:
		out.update(left='left', width='right')
	elif right and (h or 0) >= 40 and w > 100:
		out['width'] = 'right'
	if Y == 0 and h and (h >= 800 or w >= 900) and (out or h >= 800):
		plain = k.said('texture', text) == 'lumen/white.png'  # in both kinds of windows, through an include: it goes on below
		out.update(top='top', height='tall') if h == H and plain else out.update(top='midtop' if middle else 'top', height='high')
	elif middle and Y is not None and h and Y + h == H and out:
		out['height'] = 'high'
	return out


def from_the_left(node, text, x, edits):
	"""What is counted from the right edge of the canvas, as no group around it has a width: from the left one of 1920x1080."""
	for k in node.kids:
		if k.tag in ('include', 'definition', 'controls', 'window', 'includes'):
			from_the_left(k, text, x, edits)
		if k.tag != 'control':
			continue
		r = k.child('right')
		if r:
			edits.append((r.start - len('<right>'), r.inner[1] + len('</right>'),
			              '<left>%g</left><!-- right %s -->' % (W - x - k.number('width', text) - k.number('right', text), text[slice(*r.inner)])))
		if k.attrs.get('type') in ('group', 'grouplist') and not k.child('width') and not r and k.number('left', text) is not None:
			from_the_left(k, text, x + k.number('left', text), edits)


def backdrop(m):
	"""The pictures behind the pages, whose places are said as parameters."""
	at = lambda n: float(re.search(r'name="%s" value="([^"]*)"' % n, m[0])[1])
	new = {}
	if at('left') + at('width') == W:
		new = {'width': 'right'} if at('left') else {'left': 'left', 'width': 'wide'}
		if at('top') == 0:
			new.update(top='top', height='high')
	out = m[0]
	for n, name in new.items():
		out = re.sub(r'(name="%s" value=")([^"]*)' % n, lambda f: '%sS_%s%s' % (f[1], name, f[2]), out)
	return out


def in_the_middle(window, text):
	"""A dialog whose panel is half way down the page."""
	controls = window.child('controls')
	if window.attrs.get('type') != 'dialog' or not controls:
		return False
	panels = [k for k in controls.kids if k.tag == 'control' and k.attrs.get('type') == 'group' and (k.number('height', text) or 0) and (k.number('width', text) or W) < 1700]
	return len(panels) == 1 and abs(panels[0].number('top', text) + panels[0].number('height', text) / 2 - H / 2) <= 30


def fitted(name, text):
	root = parse(text)
	window = root.child('window')
	edits, middle = [], bool(window) and in_the_middle(window, text)
	fit(root, text, 0, 0, middle, edits)
	if window and window.child('controls') and name != 'DialogContextMenu.xml':  # Kodi puts that one in the middle of the canvas itself
		edits.append((window.start, window.start, '\n\t%s<coordinates><left>S_x0</left><top>S_%s0</top></coordinates>%s' % (START, 'mid' if middle else 'y', END)))
	if window or name in OVER_VIDEO:
		from_the_left(root, text, 0, edits)
	for a, b, new in sorted(edits, key=lambda e: e[:2], reverse=True):
		text = text[:a] + new + text[b:]
	text = re.sub(r'<include content="L_BackdropPicture"[^>]*>(?:\s*<param [^>]*/>)+', backdrop, text)
	# and comes in from there: by the whole width
	text = re.sub(r'(type="slide" start=")(-?)1920,0" end="-?1920,0"', lambda m: m[1] + '{0},0" end="{0},0"'.format('S_back-1920' if m[2] else 'S_wide1920'), text)
	return re.sub(r'center="(1920(?:\.0+)?),', r'center="S_right\1,', text)


WIDER = ' | '.join('String.IsEqual(Skin.AspectRatio,%d:%d)' % s for s in SHAPES if s[0] > W)


def trips(text):
	"""Includes.xml: the movements for this width."""
	def both(m):
		return ('<include file="%s.xml" condition="![%s] + %s" />' % (m[1], WIDER, m[2])
		        + '\n\t%s<include file="%sWide.xml" condition="[%s] + %s" />%s' % (START, m[1], WIDER, m[2], END))
	return re.sub(r'<include file="(Includes_LumenTrip\w*)\.xml" condition="([^"]*)" />', both, text)


def plain(text):
	text = text.replace('![%s] + ' % WIDER, '')
	text = re.sub(r'\n\t%s.*?%s' % (START, END), '', text)
	text = re.sub(r'<left>[-\d.]+</left><!-- right (\d+) -->', r'<right>\1</right>', text)
	text = re.sub(r'<(left|top)>S_[a-z]+0</\1>' + ADDED, '', text)
	return re.sub(r'S_[a-z]+(-?[\d.]+)', r'\1', text)


# --- What goes with them -------------------------------------------------------------------------------------------------------------------------


def constants(names, shape):
	return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Generated by tools/fit_screens.py: a canvas of %dx%d -->\n<includes>\n' % shape
	        + ''.join('\t<constant name="%s">%s</constant>\n' % (n, value(n, shape)) for n in names) + '</includes>\n')


def ladders():
	"""The same for the rows with a look of their own (build_row_styles.py, build_music.py, build_records.py): two animations for each place, there and back."""
	out = []
	for name in ('RowStyles', 'Music', 'Records'):
		text = open(os.path.join(XML, 'Includes_Lumen%s.xml' % name), encoding='utf-8').read()
		for m in re.finditer(r'<include name="\w+">(?:(?!<include\b).)*?</include>', text, re.S):
			steps = [a for a in re.finditer(r'<animation [^>]*effect="slide"[^>]*>Conditional</animation>', m[0])
			         if re.search(r'(?:start|end)="[1-9]\d*,0"', a[0]) and re.search(r'condition="!?\[?Container[^|"]*\.(?:Column|Position)\(1\) \|', a[0])]
			every = [a for a in re.finditer(r'<animation [^>]*effect="slide"[^>]*>Conditional</animation>', m[0]) if re.search(r'(?:start|end)="[1-9]\d*,0"', a[0]) and re.search(r'\.(?:Column|Position)\(', a[0])]
			if len(steps) != 2:
				continue
			pitch = int(re.search(r'(?:start|end)="([1-9]\d*),0"', steps[0][0])[1])
			what, last = re.search(r'(Container(?:\([^)]*\))?\.(?:Column|Position))\((\d+)\)[\]"]', steps[0][0]).groups()
			places = int(last) + -(-(max(s[0] for s in SHAPES) - W) // 2 // pitch) + 1
			said = lambda k: ' | '.join('%s(%d)' % (what, n) for n in range(k, places + 1))
			one = lambda a, k: a[:a.index('condition="')] + 'condition="%s">Conditional</animation>' % ('![%s]' % said(k) if 'condition="!' in a else said(k))
			new = ''.join(one(a[0], k) for k in range(1, places + 1) for a in steps)
			out.append('\t' + m[0][:every[0].start()] + new + m[0][every[-1].end():] + '\n')
	return ''.join(out)


def ring():
	"""More places in a row for what glides over it (as Includes_Lumen.xml has them, for ten): Kodi keeps the first of two with the same name."""
	at = lambda what, n, end: ' | '.join('%s(%d)' % (what, p) for p in range(n, end))
	step = lambda cond, by: '\t\t<include content="$PARAM[step]"><param name="at" value="%s" /><param name="by" value="%s" /><param name="time" value="$PARAM[time]" /></include>\n' % (cond, by)
	body = lambda name, steps: '\t<include name="%s">\n\t\t<param name="step">L_GlideStep</param>\n\t\t<definition>\n%s\t\t</definition>\n\t</include>\n' % (name, ''.join(steps))
	out = ''.join('\t<expression name="L_At%d">%s</expression>\n' % (n, at('Container.Position', n, PLACES)) for n in range(1, PLACES))
	out += body('L_GlideSteps', [step('$EXP[L_At%d]' % n, '$PARAM[pitch],0') for n in range(1, PLACES)])
	out += '\t<include name="L_GlideStepsTen"><visible>true</visible></include>\n'
	out += body('L_GlideWallAcross', [step(at('Container($PARAM[of]).Column', n, 16), '$PARAM[pitch],0') for n in range(1, 16)])
	out += ladders()
	return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Generated by tools/fit_screens.py: the ring, for rows on a screen wider than 16:9 -->\n<includes>\n%s</includes>\n' % out


def shape_name(shape):
	return '16:9' if shape == (W, H) else '%d:%d' % shape


def of(shape):
	return 'Includes_LumenScreen%dx%d.xml' % shape


def is_fitted():
	return open(ADDON, encoding='utf-8').read().count('<res ') > 1


def plain_pages():
	if is_fitted():
		work(off=True)
		print('the pages are for 16:9 only now: run tools/fit_screens.py when you are done', file=sys.stderr)


def work(off=False):
	for path in glob.glob(os.path.join(XML, 'Includes_LumenScreen*.xml')):
		os.remove(path)
	names, changed = set(), 0
	for path in sorted(glob.glob(os.path.join(XML, '*.xml'))):
		name = os.path.basename(path)
		was = open(path, encoding='utf-8').read()
		text = plain(was)
		if name == 'Includes.xml':
			text = re.sub(r'\n\t%s.*?%s' % (START, END), '', text, flags=re.S)
			if not off:
				is_ = lambda s: 'String.IsEqual(Skin.AspectRatio,%s)' % shape_name(s)
				lines = ['<!-- the canvas for the shape of this screen (tools/fit_screens.py) -->']
				lines += ['<include file="%s" condition="%s" />' % (of(s), is_(s)) for s in SHAPES if s != (W, H)]
				lines += ['<include file="%s" />  <!-- the first one with a name counts: only what none of the others said -->' % of((W, H)),
				          '<include file="Includes_LumenScreenWide.xml" condition="%s" />' % WIDER]
				text = trips(text)
				text = text.replace('<includes>', '<includes>\n\t%s\n\t%s\n\t%s' % (START, '\n\t'.join(lines), END), 1)
		elif not off and name not in NOT:
			text = fitted(name, text)
			names.update(re.findall(r'S_[a-z]+-?[\d.]+', text))
		if text != was:
			open(path, 'w', encoding='utf-8').write(text)
			changed += 1
	addon = open(ADDON, encoding='utf-8').read()
	res = lambda s: '\t\t<res width="%d" height="%d" aspect="%s"%s folder="xml" />\n' % (*s, shape_name(s), ' default="true"' if s == (W, H) else '')
	new = re.sub(r'(?:\t\t<res [^\n]*\n)+', ''.join(res(s) for s in ([(W, H)] if off else SHAPES)), addon)
	if new != addon:
		open(ADDON, 'w', encoding='utf-8').write(new)
	if not off:
		names = sorted(names)
		for s in SHAPES:
			open(os.path.join(XML, of(s)), 'w', encoding='utf-8').write(constants(names, s))
		open(os.path.join(XML, 'Includes_LumenScreenWide.xml'), 'w', encoding='utf-8').write(ring())
	print('%d files, %d numbers that depend on the screen' % (changed, len(names)), file=sys.stderr)


if __name__ == '__main__':
	work('--off' in sys.argv)
