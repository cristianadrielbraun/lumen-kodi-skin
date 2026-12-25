"""Generates skin.lumen/xml/Includes_LumenTrip.xml: from a card on Home to its film's or show's page and back, as one movement.

Run: python3 tools/build_info_moves.py (after a change to Home's rows, its top bar or a card's look)

As in the settings (build_pages.py): the card comes closer while the others part to both sides, its light flies up and becomes the Play button, the
picture grows into the page's, and the title slides to its place there; and all of it back again. Kodi would wait for a page that closes with an
animation, so none does: each page draws for a moment what was on the other one. What Home had on the screen it leaves in properties as it closes
(lumen.trip.*, home_leaves()); the pages' own texts are properties anyway. Not in Lite.
"""
import os
import re
import xml.etree.ElementTree as ET

import build_home as home
from build_dialogs import E, LITE, OUT as XML, anim, control, box, effect, image, include, label, use, vis, write
from build_pages import OUT, from_there, settled

OPENS = 'lumen.info.opens'  # as build_pages.py's OPENS: holds only while the page opens
OPENING = '!String.IsEmpty(Window(Home).Property(%s))' % OPENS
MOVIE, SHOW = 1154, 1150
PAGES = '[%s]' % ' | '.join(home.PAGE % name for name in ('movies', 'tv', 'search'))  # not the Surprise page, which has its own places
KEPT = 'lumen.trip.'
kept = lambda name: 'Window(Home).Property(%s%s)' % (KEPT, name)
FROM_HOME, BACK, FROM_MOVIE, FROM_SHOW = ('$EXP[L_Trip%s]' % name for name in ('Out', 'Back', 'Film', 'Show'))  # expressions():
LEFT = '[Window.Previous(%d) | Window.Previous(%d)] + %s' % (MOVIE, SHOW, OPENING)
SAME = 'String.IsEqual(Container.ListItem.Property(tmdb_id),Window(Home).Property(lumen.%s.id))'
FLIGHT = 360  # the light's
LIFTS = dict(tween='sine', easing='inout')  # it lifts off from one and settles on the other
GOING, COMING = 420, 470  # how long the info page draws what was on Home, and Home its cards one by one before the row takes over
GROWS = 420  # the picture
AN_EPISODE = 'String.IsEqual(%s,episode)' % kept('kind')  # of Continue Watching
SCREEN_W, SCREEN_H = 1920, 1080
CARDS = home.ROWS_TOP + 40  # where the list of the row with the focus is
PLAY = 150  # about as wide as a Play button


def rows_of(look):
	"""Home's rows of these cards."""
	return [r for p in home.pages() for r in p['rows'] if (r['include'] == 'L_LandscapeRow') == (look is WIDE)]


def leaves(what='Leaves'):
	return '$EXP[L_Trip%s]' % what


def expressions():
	"""FROM_HOME: on a page. On Home, back from a page: only if the focus is still on that title's card. leaves(): Home closes for a page, with the focus on
	a row of these cards."""
	back = lambda window, which: '[Window.Previous(%d) + %s + %s + %s]' % (window, OPENING, PAGES, SAME % which)
	film, show = back(MOVIE, 'movie'), back(SHOW, 'show')
	return [E('expression', what, name='L_Trip' + name) for name, what in (('Out', '[Window.Previous(home) + %s]' % OPENING), ('Film', film), ('Show', show), ('Back', '[%s | %s]' % (film, show)),
		('Leaves', '[Window.Next(%d) | Window.Next(%d)]' % (MOVIE, SHOW)), *((look.name.title(), '[Window.Next(%d) | Window.Next(%d)] + [%s]' % (MOVIE, SHOW, home.on_rows(rows_of(look)))) for look in LOOKS))]


class Look:
	"""Home's two kinds of cards: from one to the next, how many are on the screen, in how many of those places the focus can be."""

	def __init__(self, name, pitch, height, places, stops, picture, zoom, centre, ring, shadow, mask):
		self.name, self.pitch, self.height, self.places, self.stops, self.picture = name, pitch, height, places, stops, picture
		self.zoom, self.centre, self.ring, self.shadow, self.mask = zoom, centre, ring, shadow, mask
		w, h = picture
		grown = lambda at, c: c + (at - c) * zoom / 100
		self.lit = grown(20, centre[0]), grown(20, centre[1]), w * zoom / 100, h * zoom / 100  # the picture of the one with the focus


POSTERS = Look('poster', 248, 370, 8, 7, (220, 330), 105, (130, 100), ('ring_poster.png', 240, 350), ('shadow_poster.png', 300, 410), 'mask_poster.png')
WIDE = Look('wide', 428, 310, 5, 4, (400, 225), 104, (220, 132), ('ring_landscape.png', 420, 245), ('shadow_landscape.png', 480, 305), 'mask_landscape.png')
LOOKS = POSTERS, WIDE


# --- A card drawn by itself, out of its list: made from what the list draws -----------------------------------------------------------------

LUMEN = ET.parse(os.path.join(XML, 'Includes_Lumen.xml')).getroot()


def drawn(e, params=()):
	"""An element of Includes_Lumen.xml as this file writes them, the includes in it written out."""
	def said(text):
		for k, v in dict(params).items():
			text = text.replace('$PARAM[%s]' % k, v)
		return text
	if e.tag == 'include':
		name = e.get('content') or e.text.strip()
		if name == 'L_FadeTime':  # these pictures are on the screen already
			return []
		found = next(i for i in LUMEN if i.tag == 'include' and i.get('name') == name)
		given = {p.get('name'): p.get('default') or p.text or '' for p in found if p.tag == 'param'}
		given.update({p.get('name'): said(p.get('value') or p.text or '') for p in e if p.tag == 'param'})
		body = found.find('definition')
		return [d for c in (found if body is None else body) if c.tag != 'param' for d in drawn(c, given)]
	text = (e.text or '').strip() if len(e) == 0 else None
	return [E(e.tag, *([said(text)] if text else []), *[d for c in e if isinstance(c.tag, str) for d in drawn(c, params)], **{k: said(v) for k, v in e.attrib.items()})]


NTH = '$PARAM[c]'  # what is the same for each place is written once, an include of its own: Kodi keeps all of them in its memory
made = {}  # variables like those of the cards, but for one place on the screen


def in_text(text, told, place):
	"""What a text or a condition says about a card (ListItem.x) taken from elsewhere: told(what, asked), asked: as a yes or no. place: a name for it."""
	there = lambda text: in_text(text, told, place)
	for name in re.findall(r'\$VAR\[(\w+)\]', text):
		made['%s_%s' % (name, place)] = [(there(v.get('condition').replace('!Window.IsActive(1150)', 'false' if 'episode' in place else 'true')) if v.get('condition') else None, there(v.text)) for v in variable(name)]
		text = text.replace('$VAR[%s]' % name, '$VAR[%s_%s]' % (name, place))
	out, last = [], 0
	text = text.replace('Container(1152).ListItem', 'ListItem')
	for m in re.finditer(r'ListItem\.(Property\((\w+)\)|Label)', text):
		value = text[:m.start()].endswith(('$INFO[', 'IsEqual(', 'IsEmpty('))
		out += [text[last:m.start()], told(m.group(2) or 'label', not value)]
		last = m.end()
	return ''.join(out) + text[last:]


def of_card(e, told, place):
	"""A control that draws a card, so."""
	there = lambda text: in_text(text, told, place)
	e.attrs = {k: there(v) if isinstance(v, str) else v for k, v in e.attrs.items()}
	e.children = [there(c) if isinstance(c, str) else of_card(c, told, place) if hasattr(c, 'children') else c for c in e.children]
	return e


def variable(name):
	return next(v for v in LUMEN if v.tag == 'variable' and v.get('name') == name)


BADGE = {'left': '28', 'top': '28', 'es_left': '62'}


def pieces(look):
	"""What a card of this kind is made of: [(part, asked for only when the card has extras)]."""
	badge = [d for c in (ET.fromstring('<include content="L_DlBadge">%s</include>' % ''.join('<param name="%s" value="%s" />' % p for p in (
		*BADGE.items(), *([('show', '!String.IsEqual(ListItem.Property(dbtype),episode)')] if look is WIDE else [])))),) for d in drawn(c)]
	if look is WIDE:
		return drawn(ET.fromstring('<include content="L_LandscapeCard" />')), [], badge
	w, h = look.picture
	card = [masked(look, 'lumen/white.png', '1FFFFFFF'), control('image', *box(20, 20, w, h), E('aspectratio', 'scale', scalediffuse='false'), E('texture', '$INFO[ListItem.Property(poster)]', background='true', diffuse='lumen/' + look.mask))]
	return card, drawn(ET.fromstring('<include>L_PosterExtras</include>')), badge


def masked(look, texture, colour, cond=None):
	return control('image', *box(20, 20, *look.picture), E('texture', texture, diffuse='lumen/' + look.mask, colordiffuse=colour), vis(cond))


def progress(look, told):
	"""How far the card was watched, by what is left of it on the other page: a progress bar can't read that there, so a bar for each tenth."""
	how_far = told('percent', False)
	return control('group', *box(40, 220), vis(told('percent', True)), image(0, 0, 360, 8, 'lumen/bar.png', '59FFFFFF', 4), *[
		image(0, 0, 36 * k, 8, 'lumen/bar.png', 'FFFFFFFF', 4, ' + '.join(([] if k == 1 else ['Integer.IsGreater(%s,%d)' % (how_far, 10 * k - 6)]) + ([] if k == 10 else ['!Integer.IsGreater(%s,%d)' % (how_far, 10 * k + 4)])))
		for k in range(1, 11)])


# --- Home, as it closes, and what the info page draws of it ----------------------------------------------------------------------------------

asked_for = {}  # what the pages draw of the other one's cards: {first letter of their names: {what: only of a card with extras}}
of_extras = [False]  # while what only such a card has is being made


def from_kept(letter, c=NTH):
	def told(what, asked):
		mine = asked_for.setdefault(letter, {})
		mine[what] = mine.get(what, True) and of_extras[0]
		return ('!String.IsEmpty(%s)' if asked else '%s') % kept('%s%s.%s' % (letter, c, what))
	return told


def from_list(what, asked):
	"""On Home itself: the row's own cards."""
	return 'Container.ListItemPosition(%s).%s' % (NTH, 'Label' if what == 'label' else 'Property(%s)' % what)


def keeps(letter, places, of, cond):
	"""The onunload actions for them, few of them as each takes its time before the page shows. of: the list they are in."""
	card = lambda c, what: '%s.ListItemPosition(%d).%s' % (of, c, 'Label' if what == 'label' else 'Property(%s)' % what)
	return [put('%s%d.%s' % (letter, c, what), '$ESCINFO[%s]' % card(c, what), cond + (' + ' + card(c, 'extra') if extras else ''))
	        for c in range(places) for what, extras in sorted(asked_for[letter].items())]


def put(name, value, cond):
	return E('onunload', 'SetProperty(%s%s,%s,home)' % (KEPT, name, value), condition=cond)


def at(p):
	return 'String.IsEqual(%s,%s)' % (kept('at'), p)


def is_a(look):
	return 'String.IsEqual(%s,%s)' % (kept('row'), look.name)


def parts(name, where, here, back=False):
	"""How the c-th card on the screen leaves as the row parts around the one that was chosen, or comes as it closes around it (as build_pages.py's
	parting()): name0..7. here(p): the chosen one was, or is, in place p. $PARAM[centre]: a card's."""
	out = []
	for c in range(max(look.places for look in LOOKS)):
		moves_ = []
		for p in range(max(look.stops for look in LOOKS)):
			far, when = abs(c - p), '%s + %s' % (where, here(p))
			by = '%d,0' % ((40 + 26 * far) * (1 if c > p else -1))
			if not far:
				big = dict(center='$PARAM[centre]', **OUT)
				moves_.append(from_there(when, effect('zoom', '112', '100', '300', **big), effect('fade', '0', '100', '140')) if back else
				              from_there(when, effect('zoom', '100', '112', '300', **big), effect('fade', '100', '0', '180')))
			elif back:
				after = str(20 + 24 * far)
				moves_.append(from_there(when, effect('fade', '0', '100', '160', delay=after), effect('slide', by, '0,0', '270', delay=after, **OUT)))
			else:
				after = str(12 * (far - 1))
				moves_.append(from_there(when, effect('fade', '100', '0', '140', delay=after), effect('slide', '0,0', by, '300', delay=after, **OUT)))
		out.append(include('%s%d' % (name, c), *moves_, params={'centre': '0,0'}))
	return out


def card(name, look, told, here, ring, place, bright=None):
	"""An include: the $PARAM[c]-th card on the screen; here: it is the one with the focus; bright: it isn't dimmed."""
	body, extras, badge = pieces(look)
	if place != 'list':  # on the other page
		body = [progress(look, told) if e.attrs.get('type') == 'progress' else e for e in body]
	own = lambda es: [of_card(e, told, '%s_%s%s' % (place, look.name, NTH)) for e in es]
	body = own(body)
	of_extras[0] = True
	extras, badge = own(extras), own(badge)
	of_extras[0] = False
	shadow, sw, sh = look.shadow
	texture, rw, rh = look.ring
	return include(name, control('group',
		anim('Conditional', effect('zoom', '100', str(look.zoom), '1', center='%d,%d' % look.centre), condition='%s + !Skin.HasSetting(lumen_no_zoom)' % here),
		image(-20, 6, sw, sh, 'lumen/' + shadow, None, None, here),
		*body, control('group', vis(told('extra', True)), *extras) if extras else None,
		masked(look, 'lumen/white.png', '47000000', '![%s]' % (bright or here)), control('group', vis(told('extra', True)), *badge),
		image(10, 10, rw, rh, 'lumen/' + texture, None, None, here) if ring else None), params={'c': '0'})


def cards(name, look, moves_=None, top=CARDS, shown=None):
	"""All of them, in their places. moves_: parts(); shown(c): when there is a c-th."""
	centre = '%d,%d' % (20 + look.picture[0] // 2, 20 + look.picture[1] // 2)
	return [control('group', *box(20 + look.pitch * c, top, look.pitch, look.height), vis(shown(c)) if shown else None, use('%s%d' % (moves_, c), centre=centre) if moves_ else None, use(name, c=c)) for c in range(look.places)]


def standing(where, time, *controls):
	"""build_pages.py's visiting(), for the pages here."""
	return control('group', vis(where), anim('Hidden', effect('fade', '100', '100', str(time))), *controls)


def bar():
	"""Home's top bar, as it looks with the focus on a row."""
	root = ET.fromstring('<r>%s</r>' % '\n'.join(home.top_bar_background() + home.top_bar(lambda name: '')))
	never = re.compile(r'Control\.HasFocus\(\d+\)|ControlGroup\(\d+\)\.HasFocus\(\)')
	lasting = lambda cond: re.fullmatch(r'!Control\.HasFocus\(\d+\)|!ControlGroup\(\d+\)\.HasFocus\(\)', cond)  # always true on the other page
	def kept_ones(e):
		for c in list(e):
			if c.tag != 'control':
				if c.tag == 'animation' and never.fullmatch(c.get('condition')):
					e.remove(c)
				continue
			gone = any(a.get('effect') == 'fade' and a.get('end') == '0' and lasting(a.get('condition')) for a in c.findall('animation'))
			if gone or c.get('type') in ('button', 'grouplist'):
				e.remove(c)
				continue
			c.attrib.pop('id', None)
			kept_ones(c)
			if c.get('type') == 'group' and not c.findall('control'):
				e.remove(c)
	kept_ones(root)
	gear = home.top_bar(lambda name: '')
	out = [d for c in root for d in drawn(c)]
	x, y, w, h = (int(re.search(r'id="9010">.*?<%s>(\d+)' % side, '\n'.join(gear), re.S).group(1)) for side in ('left', 'top', 'width', 'height'))
	return [of_bar(e) for e in out] + [image(x, y, w, h, 'lumen/gear_nf.png')]


def of_bar(e):
	e.children = [c.replace('$VAR[L_Hero_bar]', '$INFO[%s]' % kept('bar')) if isinstance(c, str) else of_bar(c) for c in e.children]
	return e


def goes(where, time, *more, late=0):
	return from_there(where, effect('fade', '100', '0', str(time), **({'delay': str(late)} if late else {})), *more)


def late(delay):
	return {'delay': str(delay)} if delay else {}


def slides(start, end, time=FLIGHT, delay=0):
	return effect('slide', start, end, str(time), **late(delay), **OUT)


def poster(x, y, w, h, texture, cond=None, look=POSTERS):
	return control('image', *box(x, y, w, h), E('aspectratio', 'scale', scalediffuse='false'), E('texture', texture, background='true', diffuse='lumen/' + look.mask), vis(cond))


def home_left():
	"""L_HomeLeft: over the info page, what was on Home, on its way out."""
	below = home.ROWS_TOP + home.ROW_HEIGHT
	heading = lambda y, text: label(40, y, 1200, 40, 'L_Header', 'E6FFFFFF', '$INFO[%s]' % text)
	panel = [d for c in ET.fromstring('<r>%s</r>' % '\n'.join(home.setup_panel())) for d in drawn(c)]
	peek = include('L_CardBelow', poster(20, 20, 220, 330, '$INFO[%s]' % kept('n' + NTH)), masked(POSTERS, 'lumen/white.png', '47000000', '!String.IsEqual(%s,%s)' % (kept('nextat'), NTH)), params={'c': '0'})
	of_look = {look: 'L_CardOut_' + look.name for look in LOOKS}
	return [peek, *parts('L_PartOut', FROM_HOME, at), *[card(of_look[look], look, from_kept(look.name[0]), at(NTH), True, 'kept') for look in LOOKS],
	        include('L_HomeLeft', standing(FROM_HOME, GOING,
		control('group', goes(FROM_HOME, 130, slides('0,0', '0,-50', 300)), *bar(), *panel),
		control('group', goes(FROM_HOME, 130), heading(home.ROWS_TOP - 10, kept('title'))),
		control('group', goes(FROM_HOME, 140, slides('0,0', '0,60', 300)), heading(below - 10, kept('next')),
			*[control('group', vis('!String.IsEmpty(%s)' % kept('n%d' % c)), *box(20 + 248 * c, below + 40), use('L_CardBelow', c=c)) for c in range(8)]),
		*[control('group', vis(is_a(look)), *cards(of_look[look], look, 'L_PartOut')) for look in LOOKS]))]


# --- The light between the card and what has the focus on the page ----------------------------------------------------------------------------

def flies(where, start, end, texture, border, *fades_, base):
	"""One picture of the light: from the place and size start to end (x, y, w, h), its own size being base; its corner is at 0,0 of a group that goes from one
	place to the other."""
	scale = lambda at: '%.2f,%.2f' % (100 * at[0] / base[0], 100 * at[1] / base[1])
	return image(0, 0, *base, 'lumen/' + texture, 'lumen_focus', border, None, from_there(where, effect('zoom', scale(start), scale(end), str(FLIGHT), center='0,0', **LIFTS), *fades_))


def light_goes(look, x, y):
	"""From the card that was chosen to the page's Play button, a pill at x, y: two pictures, as build_pages.py's light_goes()."""
	lx, ly, lw, lh = look.lit
	pill = PLAY, 64
	return control('group', *box(x, y), vis(is_a(look) + (' + !' + AN_EPISODE if look is WIDE else '')),  # with an episode, the focus goes on to it
		*[from_there('%s + %s' % (FROM_HOME, at(p)), effect('slide', '%g,%g' % (20 + look.pitch * p + lx - x, CARDS + ly - y), '0,0', str(FLIGHT), **LIFTS)) for p in range(look.stops)],
		flies(FROM_HOME, (lw, lh), pill, look.mask, None, effect('fade', '0', '100', '100'), effect('fade', '100', '0', '40', delay='235'), base=(lw, lh)),
		flies(FROM_HOME, (lw, lh), pill, 'pill.png', '32', effect('fade', '0', '100', '40', delay='215'), effect('fade', '100', '0', '60', delay='350'), base=pill))


def had(name):
	return 'String.IsEqual(%s,%s)' % (kept('from'), name)


def light_back(where, look, starts):
	"""And back, from what had the focus as the page closed: starts: [(when, x, y, w, h, is it a card)]. The card's ring takes over."""
	lx, ly, lw, lh = look.lit
	out = []
	for w, h, is_card in sorted({s[3:] for s in starts}):
		mine = [s for s in starts if s[3:] == (w, h, is_card)]
		fits = look.mask if (w > h) == (look is WIDE) or not is_card else (WIDE if w > h else POSTERS).mask
		out.append(control('group', vis(' | '.join('[%s]' % s[0] for s in mine)), from_there(where, *((effect('fade', '0', '55', '60'), effect('fade', '100', '0', '230', delay='70')) if is_card else (effect('fade', '100', '0', '230', delay='90'),))),
			*[from_there('%s + %s' % (where, when), effect('slide', '%g,%g' % (x, y), '0,0', str(FLIGHT), **LIFTS)) for when, x, y, *_ in mine],
			flies(where, (w, h), (lw, lh), fits, None, *(() if is_card else (effect('fade', '0', '100', '50', delay='110'),)), base=(lw, lh)),
			None if is_card else flies(where, (w, h), (lw, lh), 'pill.png', '32', effect('fade', '100', '0', '50', delay='150'), base=(w, h))))
	wide = '[%s]' % home.on_rows(rows_of(WIDE))
	return control('group', vis(wide if look is WIDE else '![%s]' % wide),
		*[from_there('%s + Container.Position(%d)' % (where, p), effect('slide', '0,0', '%g,%g' % (20 + look.pitch * p + lx, CARDS + ly), str(FLIGHT), **LIFTS)) for p in range(look.stops)], *out)


# --- The pages' own parts ---------------------------------------------------------------------------------------------------------------------

class Page:
	"""A film's or a show's page. title: how much further down its title is on Home; meta, plot: where its facts and its plot are; buttons: its row of them."""

	def __init__(self, name, window, what, back, title, meta, plot, lines, buttons):
		self.name, self.window, self.what, self.back, self.title, self.meta, self.plot, self.lines, self.buttons = name, window, what, back, title, meta, plot, lines, buttons
		self.root = ET.parse(os.path.join(XML, {MOVIE: 'Custom_1154_LumenMovie.xml', SHOW: 'Custom_1150_LumenShow.xml'}[window])).getroot()
		self.row = next(e for e in self.root.iter('control') if e.get('id') == str({MOVIE: 1179, SHOW: 1159}[window]))

	def moves(self):
		"""Its parts as it opens from Home, each an include of animations."""
		n = self.name
		comes = lambda *effects: from_there(FROM_HOME, *effects)
		def lower(part, delay, by=110):
			return include('L_%s%s' % (n, part), comes(effect('fade', '0', '100', '200', **late(delay)), slides('0,%d' % by, '0,0', 400, delay), settled(delay + 400)))
		return [
			include('L_%sLogo' % n, comes(slides('0,%d' % self.title, '0,0'), effect('zoom', '90', '100', str(FLIGHT), center='0,%d' % (310 - self.title), **OUT))),
			include('L_%sName' % n, comes(slides('0,%d' % self.title, '0,0'))),
			include('L_%sMeta' % n, comes(effect('fade', '0', '100', '160'), slides('0,%d' % (330 - self.meta), '0,0'), settled(FLIGHT))),
			include('L_%sPlot' % n, comes(effect('fade', '0', '100', '160'), slides('0,%d' % (374 - self.plot), '0,0'), settled(FLIGHT))),
			include('L_%sLate' % n, comes(effect('fade', '0', '100', '200', delay='140'))),
			include('L_%sPlay' % n, comes(effect('fade', '0', '100', '80', delay='280'))),
			*[include('L_%sButton%d' % (n, k), comes(effect('fade', '0', '100', '160', **late(190 + 35 * k)), slides('-40,0', '0,0', 260, 190 + 35 * k), settled(450 + 35 * k))) for k in range(1, 5)],
			lower('Lower', 100), lower('Lowest', 150),
			include('L_%sTrip' % n, standing(FROM_HOME, GOING, *words('$INFO[%s]' % kept('meta'), 330, '$INFO[Window(Home).Property(lumen.%s.plot)]' % self.what, 374, 93, FROM_HOME, self.meta, self.plot),
				E('include', 'L_HomeLeft'), *[light_goes(look, 40, self.buttons) for look in LOOKS]))]

	def lit_buttons(self, places):
		"""Where the light starts from a button: places: {id: (x, w)}, about, as they are as wide as their texts."""
		return [(had(id), x, self.buttons, w, 64, False) for id, (x, w) in places.items()]

	def focus_kept(self, there):
		return [put('from', b.get('id'), '%s + Control.HasFocus(%s)' % (there, b.get('id'))) for b in self.row.findall('control')]

	def button_row(self):
		"""Its buttons, as they looked."""
		out = []
		for b in self.row.findall('control'):
			mine = had(b.get('id'))
			made['L_TripPill%s' % b.get('id')] = [(mine, 'lumen_focus'), (None, b.find('texturenofocus').get('colordiffuse'))]
			made['L_TripInk%s' % b.get('id')] = [(mine, 'FF141418'), (None, 'FFFFFFFF')]
			colour = lambda what: '$VAR[L_Trip%s%s]' % (what, b.get('id'))
			out.append(control('button', E('width', 'auto'), E('height', 64), E('label', b.findtext('label')), E('font', 'L_MenuFocus'), E('textcolor', colour('Ink')), E('focusedcolor', colour('Ink')), E('textoffsetx', 40), E('aligny', 'center'),
				*[E(texture, 'lumen/pill.png', border='32', colordiffuse=colour('Pill')) for texture in ('texturefocus', 'texturenofocus')], vis(b.findtext('visible'))))
		return control('grouplist', *box(40, self.buttons, 1840, 64), E('orientation', 'horizontal'), E('itemgap', self.row.findtext('itemgap')), *out)

	def facts(self):
		return next(e.findtext('label') for e in self.root.iter('control') if e.get('type') == 'label' and 'lumen.%s.genre' % self.what in (e.findtext('label') or ''))

	def copy(self, when, *moves_, without=()):
		"""Its labels when(their top), as they are."""
		out = []
		for e in self.root.iter('control'):
			if e.get('type') == 'label' and e.findtext('top') and when(int(e.findtext('top')), e):
				at_left = [] if e.find('left') is not None else [E('left', 40)]
				out.append(control('label', *at_left, *[d for c in e if isinstance(c.tag, str) and c.tag not in ('animation', 'include', *without) for d in drawn(c)]))
		return control('group', *moves_, *out)


def words(meta, meta_y, plot, plot_y, lines, where, meta_to, plot_to):
	"""One page's facts and plot, drawn by the other as its own come."""
	return [control('label', *box(40, meta_y, 1700, 36), E('font', 'L_Meta'), E('textcolor', 'CCFFFFFF'), E('label', meta), goes(where, 160, slides('0,0', '0,%d' % (meta_to - meta_y)))),
	        control('label', *box(40, plot_y, 900, lines), E('aligny', 'top'), E('font', 'L_Plot'), E('textcolor', 'B3FFFFFF'), E('label', plot), goes(where, 160, slides('0,0', '0,%d' % (plot_to - plot_y))))]


FILM = Page('Mv', MOVIE, 'movie', FROM_MOVIE, 40, 290, 378, 124, 588)
SERIES = Page('Sh', SHOW, 'show', FROM_SHOW, 0, 332, 380, 93, 510)
PEOPLE = 11


def film_left():
	"""L_FilmLeft: over Home, what was on the film's page. And that page's onunload actions."""
	where = FILM.back
	sinks = lambda time, by=60: goes(where, time, slides('0,0', '0,%d' % by, 320))
	told = from_kept('c')
	person = include('L_TripPerson', vis(told('thumb', True) + ' | ' + told('label', True)),
			control('image', *box(20, 0, 150, 225), E('texture', 'lumen/white.png', diffuse='lumen/mask_poster.png', colordiffuse='1FFFFFFF')), poster(20, 0, 150, 225, '$INFO[%s]' % told('thumb', False)),
			control('label', *box(20, 236, 150, 30), E('font', 'L_Small'), E('textcolor', 'CCFFFFFF'), E('label', '$INFO[%s]' % told('label', False))),
			control('label', *box(20, 266, 150, 30), E('font', 'L_Small'), E('textcolor', '80FFFFFF'), E('label', '$INFO[%s]' % told('label2', False))), params={'c': '0'})
	people = [control('group', *box(20 + 176 * k, 740), use('L_TripPerson', c=k)) for k in range(PEOPLE)]
	starts = [*FILM.lit_buttons({1180: (40, PLAY), 1187: (260, 220), 1182: (230, 240), 1188: (520, 180), 1183: (720, 180), 1185: (520, 180), 1186: (760, 220)}),
	          *[(had('c%d' % k), 40 + 176 * k, 740, 150, 225, True) for k in range(PEOPLE - 1)]]
	left = [person, include('L_FilmLeft', standing(where, 360, *words(FILM.facts(), 290, '$INFO[Window(Home).Property(lumen.movie.plot)]', 378, 124, where, 330, 374),
		FILM.copy(lambda top, e: top in (334, 522, 658, 662), goes(where, 90)),
		control('group', sinks(120), FILM.button_row()),
		control('group', sinks(120, 110), FILM.copy(lambda top, e: top == 690, without=['visible']), *people),
		*[light_back(where, look, starts) for look in LOOKS]))]
	there = 'Window.Next(home)'
	return left, [E('onunload', 'SetProperty(%s,1,home)' % OPENS, condition='![$EXP[L_MvInRows]]'),
	              *FILM.focus_kept(there),
	              *[put('from', 'c%d' % k, '%s + Control.HasFocus(1181) + Container(1181).Position(%d)' % (there, k)) for k in range(PEOPLE - 1)],
	              *keeps('c', PEOPLE, 'Container(1181)', there)]


SEASONS, FIRST = 8, 1400  # as many as fit; build_season_row.py


def show_left():
	"""L_ShowLeft: the same of a show's page, with its seasons and episodes; while one of these had the focus, the top was about it."""
	where = SERIES.back
	there = 'Window.Next(home)'
	sinks = lambda time, by=60: goes(where, time, slides('0,0', '0,%d' % by, 320))
	aired = '!String.IsEmpty(Window(Home).Property(lumen.show.air_head))'
	plot = '$INFO[Window(Home).Property(lumen.show.plot)]'
	of_show = words(SERIES.facts(), 332, plot, 380, 93, where, 330, 374)
	of_show[1].children.append(vis('!' + aired))
	of_show.append(words('', 0, plot, 418, 62, where, 0, 374)[1])
	of_show[2].children.append(vis(aired))
	texts = [e.findtext('label') for e in SERIES.root.iter('control') if e.get('type') == 'label' and 'Container(1152)' in (e.findtext('label') or '')]  # its number and name; its facts
	name, state = (in_text(text, from_kept('f', 0), '_episode') for text in (text.replace('Container(1152).ListItem', 'ListItem') for text in texts))
	of_episode = words(state, 332, '$INFO[%s]' % kept('plot'), 380, 93, where, 330, 374)
	of_episode.append(control('label', *box(40, 250, 1300, 60), E('font', 'L_Search'), E('label', name), goes(where, 90)))
	told = from_kept('s')
	seasons = []
	for i in range(SEASONS):
		chosen = '[%s]' % ' | '.join('String.IsEqual(Window(Home).Property(lumen.show.season_btn),%d)' % (FIRST + 3 * i + k) for k in (0, 2))
		lit_ = '%s + %s' % (had('season'), chosen)
		made['L_TripSeason%d' % i] = [(lit_, 'lumen_focus'), (chosen, 'FF4A4A52'), (None, 'FF2B2B30')]
		made['L_TripSeasonInk%d' % i] = [(lit_, 'FF141418'), (None, 'DDFFFFFF')]
		made['L_TripSeasonCheck%d' % i] = [(lit_, 'lumen/pill_check_fo.png'), (chosen, 'lumen/pill_check_sel.png'), (None, 'lumen/pill_check_nf.png')]
		seasons.append(use('L_TripSeasonPill', c=i))
	look = lambda text, texture, border, colour, cond: control('button', E('width', 'auto'), E('height', 64), E('label', text), E('font', 'L_Menu'), *[E(name, '$VAR[L_TripSeasonInk%s]' % NTH) for name in ('textcolor', 'focusedcolor')], E('textoffsetx', 40), E('aligny', 'center'),
		*[E(name, texture, border=border, colordiffuse=colour) for name in ('texturefocus', 'texturenofocus')], vis(cond))
	pill = include('L_TripSeasonPill', look('$INFO[%s]' % told('label', False), 'lumen/pill.png', '32', '$VAR[L_TripSeason%s]' % NTH, '%s + !%s' % (told('label', True), told('complete', True))),
		look('$INFO[%s][COLOR 00FFFFFF]__[/COLOR]' % told('label', False), '$VAR[L_TripSeasonCheck%s]' % NTH, '32,0,64,0', None, '%s + %s' % (told('label', True), told('complete', True))), params={'c': '0'})
	lit = lambda c: had('e%d' % c)
	episode = card('L_TripEpisode', WIDE, from_kept('e'), had('e' + NTH), True, 'episode', 'String.IsEqual(%s,%s)' % (kept('episode'), NTH))
	episodes = cards('L_TripEpisode', WIDE, top=710, shown=lambda c: '!String.IsEmpty(%s)' % kept('e%d.fanart' % c))
	x, y, w, h = WIDE.lit
	starts = [*SERIES.lit_buttons({1160: (40, PLAY), 1161: (320, 260), 1158: (420, 180)}),
	          *[('%s + String.IsEqual(Window(Home).Property(lumen.show.season_btn),%d)' % (had('season'), FIRST + 3 * i + k), 40 + 211 * i, 624, 195, 64, False) for i in range(SEASONS) for k in (0, 2)],
	          *[(lit(c), 20 + WIDE.pitch * c + x, 710 + y, w, h, True) for c in range(WIDE.stops)]]
	on_episode = '[%s]' % ' | '.join(lit(c) for c in range(WIDE.stops))
	left = [pill, episode, include('L_ShowLeft', standing(where, 360,
		control('group', vis('!' + on_episode), *of_show, SERIES.copy(lambda top, e: top == 372, goes(where, 90))), control('group', vis(on_episode), *of_episode),
		SERIES.copy(lambda top, e: top == 584, goes(where, 90)),
		control('group', sinks(120), SERIES.button_row()),
		control('group', sinks(130, 85), control('grouplist', *box(40, 624, 1840, 64), E('orientation', 'horizontal'), E('itemgap', 16), *seasons)),
		control('group', sinks(110, 110), *episodes), *[light_back(where, look, starts) for look in LOOKS]))]
	on_list = '%s + Control.HasFocus(1152)' % there
	return left, [E('onunload', 'SetProperty(%s,1,home)' % OPENS), *SERIES.focus_kept(there), put('from', 'season', there + ' + ControlGroup(1170).HasFocus()'),
	              *[put('from', 'e%d' % c, '%s + Container(1152).Position(%d)' % (on_list, c)) for c in range(WIDE.stops)], put('episode', '$INFO[Container(1152).Position]', there),
	              put('plot', '$ESCVAR[L_EpisodePlot]', on_list), *[put('f0.' + what, '$ESCINFO[Container(1152).ListItem.Property(%s)]' % what, on_list) for what in sorted(asked_for['f'])],
	              *[put('s%d.%s' % (i, what), '$ESCINFO[Container(1151).ListItemAbsolute(%d).%s]' % (i, 'Label' if what == 'label' else 'Property(%s)' % what), there) for i in range(SEASONS) for what in sorted(asked_for['s'])],
	              *keeps('e', WIDE.places, 'Container(1152)', there)]


# --- Home, on the way back --------------------------------------------------------------------------------------------------------------------

def home_back():
	"""What Home's parts do as it opens from one of those pages, and what it draws itself meanwhile."""
	comes = lambda *effects: from_there(BACK, *effects)
	each = lambda *of_page: [from_there(p.back, *effects(p)) for p in (FILM, SERIES) for effects in of_page]
	down = comes(effect('fade', '0', '100', '200', delay='60'), slides('0,-60', '0,0', 380, 60), settled(440))
	rises = lambda cond: from_there('%s + %s' % (BACK, cond), effect('fade', '0', '100', '200', delay='120'), slides('0,80', '0,0', 380, 120), settled(500))
	ours = lambda cond, *effects: from_there('%s + %s' % (BACK, cond), *effects)
	focus = 'Control.HasFocus($PARAM[id])'
	wide = '[%s]' % home.on_rows(rows_of(WIDE))
	here = lambda p: 'Container.Position(%s)' % p
	on_episode = '[%s]' % ' | '.join(had('e%d' % c) for c in range(WIDE.stops))
	of_look = {look: 'L_CardIn_' + look.name for look in LOOKS}
	return [
		*parts('L_PartIn', BACK, here, back=True), *[card(of_look[look], look, from_list, here(NTH), False, 'list') for look in LOOKS],
		include('L_HomeOpensElse', from_there('%s + !%s' % (LEFT, BACK), effect('fade', '40', '100', '200'))),
		*[include('L_Home%sBack' % part, down) for part in ('Bar', 'Clock', 'Gear')],
		include('L_BackTitle', from_there(FROM_MOVIE, slides('0,-40', '0,0')), from_there('%s + %s' % (FROM_SHOW, on_episode), slides('0,-90', '0,0')),
			*[from_there('%s + Container.ListItem.Property(clearlogo)' % when, effect('zoom', size, '100', str(FLIGHT), center='0,310', **OUT)) for when, size in (('%s + !%s' % (BACK, on_episode), '111'), ('%s + %s' % (FROM_SHOW, on_episode), '72'))]),
		include('L_BackName', from_there('%s + Container.ListItem.Property(clearlogo)' % BACK, effect('fade', '0', '100', '1', delay='100'))),  # until its logo is there it would take the logo's place
		include('L_BackMeta', *each(lambda p: [effect('fade', '0', '100', '160'), slides('0,%d' % (p.meta - 330), '0,0'), settled(FLIGHT)])),
		include('L_BackPlot', *each(lambda p: [effect('fade', '0', '100', '160'), slides('0,%d' % (p.plot - 374), '0,0'), settled(FLIGHT)])),
		include('L_RowTitleBack', ours(focus, effect('fade', '0', '100', '200', delay='100')), rises('!' + focus), params={'id': '0'}),
		include('L_RowBack', ours(focus, effect('fade', '0', '100', '1', delay=str(COMING - 1))), rises('!' + focus), params={'id': '0'}),
		include('L_RingBack', comes(effect('fade', '0', '100', '120', delay='300'))),
		include('L_CardsBack', standing(BACK, COMING, *[control('group', vis(wide if look is WIDE else '![%s]' % wide),
			*cards(of_look[look], look, 'L_PartIn')) for look in LOOKS]))]


def pictures(name):
	"""A backdrop's pictures by its setting: [(condition, [what L_BackdropPicture gets])]. From Includes_Lumen.xml, L_Backdrop and L_InfoBackdrop."""
	out = {}
	found = lambda name: next(i for i in LUMEN if i.tag == 'include' and i.get('name') == name).find('definition').findall('include')
	for i in found(name):
		inner = i if i.get('content') == 'L_BackdropPicture' else found(i.get('content'))[0]
		out.setdefault(i.get('condition'), []).append({p.get('name'): p.get('value') for p in inner.findall('param') if p.get('name') != 'art'})
	return list(out.items())


def as_one(group):
	"""The place of a backdrop's picture (Small has a mirrored strip on top): x, y, w, h."""
	return tuple(int(group[0][k]) for k in ('left', 'top', 'width', 'height'))


def grows(a, b):
	"""From one place to another, both 16:9: the zoom of a picture that is in its own place at 100: about the point that stays."""
	s = b[2] / a[2]
	centre = tuple((b[k] - s * a[k]) / (1 - s) for k in (0, 1)) if abs(s - 1) > .001 else (0, 0)
	return s, '%.2f,%.2f' % centre


def backdrop():
	"""The picture, which goes from Home's place to the page's, by the settings of both. L_HomeArt, on the page: Home's under the page's. L_InfoArt: the page's
	own, and over it L_ArtEdge: a full page's picture is dark at its left and its bottom, not black, which shows on the way. On Home L_PageArt and
	L_HomePictureBack."""
	out, lists = [], {name: [] for name in ('L_HomeArt', 'L_InfoArt', 'L_ArtEdge', 'L_PageArt', 'L_HomePictureBack')}
	still = lambda art, group: [control('image', *box(*as_one([p])), E('aspectratio', 'scale', scalediffuse='false'), E('texture', art, background='true', flipy=p.get('flip'), diffuse='lumen/' + p['mask'])) for p in group]
	for h, (home_is, of_home) in enumerate(pictures('L_Backdrop')):
		for i, (info_is, of_info) in enumerate(pictures('L_InfoBackdrop')):
			a, b = as_one(of_home), as_one(of_info)
			(up, centre), (down, back) = grows(a, b), grows(b, a)
			full = b[2] == SCREEN_W
			zoom = lambda start, end, middle: effect('zoom', '%.3f' % (100 * start), '%.3f' % (100 * end), str(GROWS), center=middle, **OUT) if start != end else None
			waits = 380 if full else 160  # one that covers the other only has to be there; from a larger one to a smaller, its rim goes with it
			rims = edges(a[1] > 0) if full else []
			parts_ = {
				'L_HomeArt': [standing(FROM_HOME, waits + 200, control('group', from_there(FROM_HOME, effect('fade', '100', '0', '200', delay=str(waits)), zoom(1, up, centre)), *still('$INFO[%s]' % kept('art'), of_home)),
					image(0, 0, SCREEN_W, SCREEN_H, 'lumen/white.png', '99000000', None, home.PAGE % 'search', goes(FROM_HOME, 200)))],
				'L_InfoArt': [from_there(FROM_HOME, effect('fade', '0', '100', '260'), zoom(down, 1, back))],
				'L_ArtEdge': [standing(FROM_HOME, GROWS, control('group', goes(FROM_HOME, GROWS), *rims))] if full else [],
				'L_PageArt': [standing(p.back, 540, control('group', from_there(p.back, effect('fade', '100', '0', '200', delay='340' if not a[1] else '140'), zoom(1, down, back)),
					*still('$INFO[Window(Home).Property(lumen.%s.fanart)]' % p.what, of_info),
					control('group', from_there(p.back, effect('fade', '0', '100', '100')), *rims) if full else None)) for p in (FILM, SERIES)],
				'L_HomePictureBack': [from_there(BACK, effect('fade', '0', '100', '200'), zoom(up, 1, centre))]}
			for name, body in parts_.items():
				if not body:
					continue
				out.append(include('%s%d%d' % (name, h, i), *body))
				lists[name].append(E('include', '%s%d%d' % (name, h, i), condition='[%s] + [%s]' % (home_is, info_is)))
	return [*out, *[include(name, *each) for name, each in lists.items()],
	        include('L_InfoOpens', anim('WindowOpen', effect('fade', '40', '100', '200'), condition='![%s]' % FROM_HOME))]


def edges(top):
	"""Black that softens a full picture's left and bottom edges, and its top one where Home's picture isn't at the top of the screen."""
	return [image(0, 0, 400, SCREEN_H, 'lumen/grad_left.png'), image(0, SCREEN_H - 300, SCREEN_W, 300, 'lumen/grad_bottom.png'),
	        control('image', *box(0, 0, SCREEN_W, 300), E('texture', 'lumen/grad_bottom.png', flipy='true')) if top else None]


def home_leaves():
	"""Home's onunload actions: what the info page needs of it."""
	there = leaves()
	out = [E('onunload', 'SetProperty(%s,1,home)' % OPENS, condition='%s + %s + [%s | %s]' % (there, PAGES, SAME % 'movie', SAME % 'show'))]
	out += [put('row', look.name, leaves(look.name.title())) for look in LOOKS]
	out += [put('at', p, '%s + Container.Position(%d)' % (there, p)) for p in range(max(look.stops for look in LOOKS))]
	out.append(put('kind', '$INFO[Container.ListItem.Property(dbtype)]', there))
	out += [put(name, '$ESCVAR[%s]' % value, there) for name, value in (('art', 'L_Hero_fanart'), ('bar', 'L_Hero_bar'), ('meta', 'L_Hero_meta'), ('title', 'L_TripTitle'), ('next', 'L_TripNext'), ('nextat', 'L_TripNextAt'), *(('n%d' % c, 'L_TripNext%d' % c) for c in range(8)))]
	return out + [k for look in LOOKS for k in keeps(look.name[0], look.places, 'Container', leaves(look.name.title()))]


def var(name, values):
	return E('variable', *[E('value', value, condition=cond) for cond, value in values], name=name)


def places_vars():
	"""The variables made for each place."""
	out = []
	for name, values in made.items():
		if NTH not in name:
			out.append(var(name, values))
			continue
		for c in range((POSTERS if POSTERS.name in name else WIDE).places):
			nth = lambda text: text and text.replace(NTH, str(c))
			out.append(var(nth(name), [(nth(cond), nth(value)) for cond, value in values if cond is None or 'false' not in cond]))
	return out


def row_vars():
	"""What a row's title is, and of the next one that shows its title, the place of its own last card, and its posters. L_TripBelow...: that row is it, or
	would be if none before it is."""
	titles, below, nexts = [], [], []
	for p in home.pages():
		rows = p['rows']
		for i, r in enumerate(rows):
			titles.append((home.on_rows([r]), r['title']))
			if i:
				below.append(E('expression', '[%s]%s' % (home.on_rows(rows[max(0, i - 1 - home.GAP):i]), ' + ' + home.has_cards(r) if 'n' in r else ''), name='L_TripBelow%d' % r['id']))
				nexts.append(r)
	each = lambda says, rows: [('$EXP[L_TripBelow%d]' % r['id'], says(r)) for r in rows]
	posters = [r for r in nexts if r['include'] == 'L_PosterRow']
	return [*below, var('L_TripTitle', titles), var('L_TripNext', each(lambda r: r['title'], nexts)), var('L_TripNextAt', each(lambda r: '$INFO[Container(%d).Position]' % r['id'], posters)),
	        *[var('L_TripNext%d' % c, each(lambda r: '$INFO[Container(%d).ListItemPosition(%d).Property(poster)]' % (r['id'], c), posters)) for c in range(8)]]


if __name__ == '__main__':
	left, (film, film_leaves), (show, show_leaves) = home_left(), film_left(), show_left()
	body = [*expressions(), *backdrop(), *left, *film, *show, *home_back(), *FILM.moves(), *SERIES.moves(),
	        include('L_HomeLeaves', *home_leaves()), include('L_FilmLeaves', *film_leaves), include('L_ShowLeaves', *show_leaves)]
	write('Includes_LumenTrip.xml', E('includes', *row_vars(), *places_vars(), *body), 'from a card on Home to its page, and back')
	print('ok', len(made), 'variables')
