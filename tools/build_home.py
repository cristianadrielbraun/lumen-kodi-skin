"""Generates skin.lumen/xml/Home.xml.

Run: python3 tools/build_home.py

Each page is a grouplist exactly one row (+ peek) tall, and every row has the same height, so Kodi's native
scrolling always puts the focused row in the same place. Rows above the focused one fade out. Each row group is
PEEK taller than its slot and the grouplist overlaps them by that much (negative itemgap): the title and top of
the next row show below the focused one as a hint that there is more.
"""
import os
import re
from xml.sax.saxutils import escape, quoteattr

ROOT = os.path.join(os.path.dirname(__file__), '..')
OUT = os.path.join(ROOT, 'skin.lumen', 'xml', 'Home.xml')

ROWS_TOP = 530
GLASS = (686, 30, 634, 84)  # x, y, w, h; keep in sync with make_textures.py and lumen/bar.py
GLASS_WIDE = (110, 30, 1210, 84)  # grown left while search is focused
MOVIES, TV_SHOWS = '$LOCALIZE[31800]', '$LOCALIZE[31801]'  # skin strings (language/*/strings.po)
# Tab pills as rendered (x, width) at L_Menu size; the sliding highlight is built from these.
# Tabs: (button id, x, width, label, page, row group below). Widths fit the labels at L_Menu size.
TABS = ((9004, 770, 64, 'icon_download.png', 'downloads', 1160),  # icon tabs (a .png label). Downloads: hidden when
        (9005, 846, 64, 'icon_dice.png', 'surprise', 1721),  # off or unavailable, the tabs after it shift left
        (9002, 922, 168, MOVIES, 'movies', 1100), (9003, 1102, 208, TV_SHOWS, 'tv', 1200))
# Surprise page: list 1710 holds the pick (drawn by the hero below, opened by the page's Open button).
SURPRISE = 1710
PICKED = 'String.IsEqual(Window(Home).Property(lumen.page),surprise) + $EXP[L_SurprisePicked]'
ROW_HEIGHT = 440  # every row is one slot this tall; the grouplist shows exactly one plus the peek
PEEK = 110  # row groups in Includes_Lumen.xml are ROW_HEIGHT + PEEK tall
MENU = 'ControlGroup(8999).HasFocus()'
PAGE = 'String.IsEqual(Window(Home).Property(lumen.page),%s)'
# Set by the Lumen service when the download service exists (the CoreELEC box); elsewhere no Downloads tab.
DL_ON = '!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))'
SEARCH = 'Control.HasFocus(9001)'
# Row slots: the Lumen service fills lumen.<page>.<n>.title/.path from the user's row config (Manage rows).
# Slot 1 is Continue Watching (wide cards); an empty path means the slot is hidden and loads nothing.
SLOTS = 24  # keep in sync with lumen/config.py
# Lazy rows: a row only becomes visible (and so loads: Kodi fetches a container's content when it is first shown)
# once the focus is within PRELOAD rows above it; the first ALWAYS rows load with the page. A row costs ~0.6 s of
# CPU to load (a Python plugin call), so a 24-row page opens as cheaply as a 3-row one.
ALWAYS = 3
PRELOAD, PRELOAD_LITE = 2, 1
LITE = 'Skin.HasSetting(lumen_lite)'
SLOT_PROP = '$INFO[Window(Home).Property(lumen.{page}.{n}.{field})]'
# Kodi never loads a row whose path was empty when the window opened, even once the path gets a value,
# so an unfilled slot points at an empty folder (cheap: no Python) until the service publishes its path.
SLOT_VARS = os.path.join(ROOT, 'skin.lumen', 'xml', 'Includes_LumenSlots.xml')
EMPTY_DIR = 'special://skin/extras/empty/'
SEARCH_PATH = 'plugin://plugin.video.lumen/?action=search&media={media}&query=$INFO[Window(Home).Property(lumen.query)]'


def has_items(i):
	return 'Integer.IsGreater(Container(%d).NumItems,0)' % i


def pages():
	out = []
	for page, conf_page, base, tab in (('movies', 'movie', 1100, 9002), ('tv', 'tv', 1200, 9003)):
		rows = [{'id': base + n, 'n': n, 'conf_page': conf_page, 'include': 'L_LandscapeRow' if n == 1 else 'L_PosterRow',
		         'title': SLOT_PROP.format(page=conf_page, n=n, field='title'),
		         'path': '$VAR[L_Slot_%s_%d]' % (conf_page, n),
		         # empty slots point at the placeholder folder (its ".." entry counts as an item), so hide by property
		         'active': '!String.IsEmpty(Window(Home).Property(lumen.%s.%d.path))' % (conf_page, n)} for n in range(1, SLOTS + 1)]
		out.append({'page': page, 'group': base, 'tab': tab, 'rows': rows})
	# Search rows must stay visible: a hidden container never loads a path that changed after the window opened.
	out.append({'page': 'search', 'group': 1300, 'tab': 9001, 'rows': [
		{'id': 1301, 'include': 'L_LandscapeRow', 'title': MOVIES, 'path': SEARCH_PATH.format(media='movie'), 'active': 'true', 'always': 'true'},
		{'id': 1302, 'include': 'L_LandscapeRow', 'title': TV_SHOWS, 'path': SEARCH_PATH.format(media='tv'), 'active': 'true', 'always': 'true'},
	]})
	return out


def featured(row):
	"""The page's featured row (its Top 10, published by the service as lumen.<page>.featured = slot number)."""
	return 'String.IsEqual(Window(Home).Property(lumen.%s.featured),%d)' % (row['conf_page'], row['n'])


def no_featured(row):
	return 'String.IsEmpty(Window(Home).Property(lumen.%s.featured))' % row['conf_page']


def hero_condition(p, i):
	"""Focused row; with the focus in the top bar: the featured row (it auto-scrolls, so the hero rotates through
	the Top 10), else the page's first non-empty row. Only row 1 may be empty."""
	rows = p['rows']
	row = rows[i]
	cond = 'Control.HasFocus(%d)' % row['id']
	top = '%s + %s' % (MENU, PAGE % p['page'])
	if 'n' in row:
		cond += ' | [%s + %s + %s]' % (top, featured(row), has_items(row['id']))
		if i == 0:
			cond += ' | [%s + %s + %s]' % (top, no_featured(row), has_items(row['id']))
		elif i == 1:
			cond += ' | [%s + %s + !%s]' % (top, no_featured(row), has_items(rows[0]['id']))
	elif i == 0:
		cond += ' | [%s + %s]' % (top, has_items(row['id']))
	elif i == 1:
		cond += ' | [%s + !%s]' % (top, has_items(rows[0]['id']))
	return cond


def lazy_condition(rows, i):
	"""Row i is shown (and loads) once the focus is on a row at most PRELOAD above it, or anywhere below,
	or once the row above it is reached, loaded and empty: hidden empty rows can't take focus, so without
	that two empty rows in a row would stop every row under them from ever loading."""
	if i < ALWAYS:
		return 'true'
	return '$EXP[%s]' % reach_name(rows, i)


def reach_name(rows, i):
	return 'L_Reach_%d' % rows[i]['id']


def reach_expressions(ps):
	"""<expression>s for lazy_condition (in Includes_LumenSlots.xml: a window can't define them)."""
	out = []
	for p in ps:
		rows = p['rows']
		for i in range(ALWAYS, len(rows)):
			near = lambda k: ' | '.join('Control.HasFocus(%d)' % r['id'] for r in rows[max(0, i - k):])
			prev = rows[i - 1]['id']
			above = 'true' if i - 1 < ALWAYS else '$EXP[%s]' % reach_name(rows, i - 1)
			cond = '[!%s + [%s]] | [%s + [%s]] | [%s + Integer.IsEqual(Container(%d).NumItems,0) + !Container(%d).IsUpdating]' % (
				LITE, near(PRELOAD), LITE, near(PRELOAD_LITE), above, prev, prev)
			out.append('\t<expression name="%s">%s</expression>' % (reach_name(rows, i), escape(cond)))
	return out


def autoscroll_condition(p, row):
	if 'n' not in row:
		return 'false'
	return '%s + %s + %s' % (MENU, PAGE % p['page'], featured(row))


def param(name, value):
	return '<param name="%s" value=%s />' % (name, quoteattr(value))


def build():
	ps = pages()
	x = []
	w = x.append
	w('<?xml version="1.0" encoding="UTF-8"?>')
	w('<!-- GENERATED by tools/build_home.py from widgets.json. Edit the generator, not this file. -->')
	w('<window>')
	# Only pick the starting tab once per Kodi session; afterwards Kodi restores the last focused control,
	# so coming back from the show page (or any other window) lands on the card you left.
	first = 'String.IsEmpty(Window(Home).Property(lumen.started))'
	w('\t<defaultcontrol always="false">9002</defaultcontrol>')
	start = 'String.IsEqual(Skin.String(lumen_start),tv)'  # Lumen settings > General > Start on
	w('\t<onload condition="%s">SetProperty(lumen.page,movies,home)</onload>' % escape('String.IsEmpty(Window(Home).Property(lumen.page)) + !' + start))
	w('\t<onload condition="%s">SetProperty(lumen.page,tv,home)</onload>' % escape('String.IsEmpty(Window(Home).Property(lumen.page)) + ' + start))
	# the Surprise tab was hidden (Lumen settings) while it was the current page
	gone = 'String.IsEqual(Window(Home).Property(lumen.page),surprise) + ' + SP_ON[1:]
	w('\t<onload condition="%s">SetFocus(9002)</onload>' % escape(gone))  # Movies' onfocus sets the page
	for p in ps:
		w('\t<onload condition="%s">SetFocus(%d)</onload>' % (escape(first + ' + ' + PAGE % p['page']), p['tab']))
	w('\t<onload condition="%s">SetFocus(9004)</onload>' % escape(first + ' + ' + PAGE % 'downloads'))
	w('\t<onload condition="%s">NotifyAll(plugin.video.lumen,dl_watch)</onload>' % escape(PAGE % 'downloads'))
	w('\t<onload>SetProperty(lumen.started,1,home)</onload>')
	# back on Home: the info pages were left, so Lumen's page history behind them goes (plugin.video.lumen lumen/nav.py)
	w('\t<onload>ClearProperty(lumen.nav,home)</onload>')
	for media in ('movie', 'tv'):  # Surprise: a fresh roll per Kodi session, kept until Roll again
		w('\t<onload condition="String.IsEmpty(Window(Home).Property(lumen.rnd.%s))">SetProperty(lumen.rnd.%s,$INFO[System.Time(hh:mm:ss)],home)</onload>' % (media, media))
	w('\t<include content="L_WinFade"><param name="open" value="300" /><param name="close" value="200" /></include>  <!-- Lite: none -->')
	w('\t<controls>')
	# lumen_page, dithered so that the fades below (grad_left, grad_bottom, grad_top) leave no bands: make_textures.py
	w('\t\t<control type="image"><width>1920</width><height>1080</height><texture>lumen/shade_base.png</texture></control>')

	w('\t\t<!-- Backdrops -->')
	for p in ps:
		for i, r in enumerate(p['rows']):
			w('\t\t<include content="L_Backdrop">%s%s</include>' % (param('id', str(r['id'])), param('visible', hero_condition(p, i))))
	w('\t\t<include content="L_Backdrop">%s%s</include>' % (param('id', str(SURPRISE)), param('visible', PICKED)))
	w('\t\t<control type="image"><width>1920</width><height>1080</height><texture colordiffuse="99000000">lumen/white.png</texture><visible>%s</visible></control>' % escape(PAGE % 'search'))
	w('\t\t<control type="image"><width>1400</width><height>1080</height><texture>lumen/grad_left.png</texture></control>')
	w('\t\t<control type="image"><top>380</top><width>1920</width><height>700</height><texture>lumen/grad_bottom.png</texture></control>')
	w('\t\t<control type="image"><width>1920</width><height>260</height><texture>lumen/grad_top.png</texture></control>')

	x.extend(lite_snap(top_bar_background(ps)))

	w('\t\t<!-- Hero text -->')
	for p in ps:
		for i, r in enumerate(p['rows']):
			w('\t\t<include content="L_HeroText">%s%s</include>' % (param('id', str(r['id'])), param('visible', hero_condition(p, i))))
	w('\t\t<control type="group"><top>90</top>')  # Surprise: below its Movies / TV Shows tabs
	w('\t\t<include content="L_HeroText">%s%s</include>' % (param('id', str(SURPRISE)), param('visible', PICKED)))
	w('\t\t</control>')
	# what the user has to set up first (refresh.py's lumen.setup: no MDBList account yet), over the backdrop
	setup = '!String.IsEmpty(Window(Home).Property(lumen.setup)) + [%s]' % ' | '.join(PAGE % p['page'] for p in ps)
	w('\t\t<control type="group"><left>1160</left><top>130</top><visible>%s</visible>' % escape(setup))
	w('\t\t\t<control type="image"><width>720</width><height>176</height><texture border="32" colordiffuse="E61C1C22">lumen/panel.png</texture></control>')
	w('\t\t\t<control type="textbox"><left>36</left><top>26</top><width>648</width><height>124</height><font>L_Plot</font><textcolor>E6FFFFFF</textcolor><label>$INFO[Window(Home).Property(lumen.setup)]</label></control>')
	w('\t\t</control>')

	for p in ps:
		rows = p['rows']
		w('\t\t<!-- Page: %s -->' % p['page'])
		w('\t\t<control type="group">')
		w('\t\t\t<visible>%s</visible>' % escape(PAGE % p['page']))
		w('\t\t\t<include>L_PageAnimation</include>')
		w('\t\t\t<control type="group">')
		w('\t\t\t\t<top>%d</top>' % ROWS_TOP)
		w('\t\t\t\t<control type="grouplist" id="%d">' % p['group'])
		w('\t\t\t\t\t<width>1920</width>')
		w('\t\t\t\t\t<height>%d</height>' % (ROW_HEIGHT + PEEK))
		w('\t\t\t\t\t<itemgap>%d</itemgap>' % -PEEK)
		w('\t\t\t\t\t<include content="L_Scroll"><param name="time" value="250" /></include>')  # Lite: quicker
		w('\t\t\t\t\t<orientation>vertical</orientation>')
		for i, r in enumerate(rows):
			up = str(p['tab']) if i == 0 else str(rows[i - 1]['id'])
			down = str(rows[i + 1]['id']) if i + 1 < len(rows) else 'noop'
			passed = ' | '.join('Control.HasFocus(%d)' % later['id'] for later in rows[i + 1:]) or 'false'
			w('\t\t\t\t\t<include content="%s">' % r['include'])
			for k, v in (('id', str(r['id'])), ('title', r['title']), ('path', r['path']), ('active', r['active']), ('up', up), ('down', down), ('back', 'SetFocus(%d)' % p['tab']), ('passed', passed), ('always', r.get('always', 'false')),
			             ('lazy', lazy_condition(rows, i)), ('autoscroll', autoscroll_condition(p, r))):
				w('\t\t\t\t\t\t%s' % param(k, v))
			w('\t\t\t\t\t</include>')
		w('\t\t\t\t</control>')
		w('\t\t\t</control>')
		w('\t\t</control>')

	w('\t\t<!-- Page: surprise -->')
	w('\t\t<control type="group">')
	w('\t\t\t<visible>%s</visible>' % escape(PAGE % 'surprise'))
	w('\t\t\t<include>L_PageAnimation</include>')
	w('\t\t\t<include>L_SurpriseBody</include>')
	w('\t\t</control>')

	w('\t\t<!-- Page: downloads -->')
	w('\t\t<control type="group">')
	w('\t\t\t<visible>%s</visible>' % escape(PAGE % 'downloads'))
	w('\t\t\t<include>L_PageAnimation</include>')
	w('\t\t\t<include>L_DownloadsBody</include>')
	w('\t\t</control>')

	x.extend(lite_snap(top_bar()))
	w('\t</controls>')
	w('</window>')
	return '\n'.join(x) + '\n'




# ---- top bar ----------------------------------------------------------------------------------------
# Everything that animates here stays "visible" and fades/slides with Conditional animations instead:
# Kodi frees a hidden control's textures and reloads them when it reappears, so pieces sharing one shape
# would pop in at different times.

SEARCH = 'Control.HasFocus(9001)'
NOT_SEARCH = '!Control.HasFocus(9001)'
DARK = 'FF141418'


# Instant animations take 1 ms, never 0: a 0 ms Conditional animation whose condition is false keeps Kodi redrawing the
# whole window every frame (Home at rest: about 180 redraws a second, 1 with 1 ms; the box drew it at 30 fps nonstop)
INSTANT = 1


def fade_out(condition, time=150):
	return '<animation effect="fade" start="100" end="0" time="%d" condition="%s">Conditional</animation>' % (time, escape(condition))


def image(left, top, width, height, texture, color='FFFFFFFF', extra='', border=None):
	b = ' border="%d"' % border if border else ''
	return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
	        '<texture%s colordiffuse="%s">lumen/%s</texture>%s</control>' % (left, top, width, height, b, color, texture, extra))


def into(page, rows):
	"""Click / Down on a top tab: into its page (Surprise: the selected Movies / TV Shows tab)."""
	if page != 'surprise':
		return '<onclick>SetFocus(%d)</onclick><ondown>%d</ondown>' % (rows, rows)
	tv = escape('String.IsEqual(Window(Home).Property(lumen.rnd.media),tv)')
	return ('<onclick condition="%s">SetFocus(1722)</onclick><onclick condition="!%s">SetFocus(1721)</onclick>'
	        '<ondown condition="%s">1722</ondown><ondown condition="!%s">1721</ondown>' % (tv, tv, tv, tv))


def lite_snap(lines):
	"""Lite mode: the top bar's moves happen at once (the tab highlight jumps to the new tab, the search field opens
	and closes, pieces fade): each timed Conditional animation is written twice, as it is for Standard and instant
	(INSTANT) for Lite. Not to save work: it makes Lite feel quicker. (Conditional animations follow their condition
	live; only window-level ones need an include condition.)"""
	anim = re.compile(r'<animation ([^>]*?)time="(\d+)"([^>]*?)condition="([^"]*)">Conditional</animation>')

	def both(m):
		before, time, after, cond = m.groups()
		if int(time) <= INSTANT:  # already instant
			return m.group(0)
		regular = '<animation %stime="%s"%scondition="[%s] + !%s">Conditional</animation>' % (before, time, after, cond, LITE)
		lite = '<animation %stime="%d"%scondition="[%s] + %s">Conditional</animation>' % (before, INSTANT, after, cond, LITE)
		return regular + lite
	return [anim.sub(both, line) for line in lines]


def top_bar_background(ps):
	"""Pill behind search + tabs: pre-blurred backdrop slice normally; solid grey that grows left with the
	search field while search is focused (no blur is drawn during the animation)."""
	gx, gy, gw, gh = GLASS
	r = gh // 2
	wx = GLASS_WIDE[0]
	travel = gx - wx
	split = gx + r
	out = []
	for k, shown in hidden_count():
		# k hidden tabs: the bar starts k tab widths further right (mask cut from the left, so the blurred slice
		# keeps its place over the backdrop); only one of the three groups is ever visible
		cut, mask = DL_GAP * k, 'bar_mask%s.png' % (k or '')
		out.append('\t\t<!-- Top bar pill (%d hidden tabs) -->' % k)
		out.append('\t\t<control type="group"><left>%d</left><top>%d</top><visible>%s</visible>%s' % (gx, gy, escape(shown), fade_out(SEARCH)))
		out.append('\t\t\t' + image(cut, 0, gw - cut, gh, 'bar_pill.png', 'FF2B2B30', border=r))
		for p in ps:
			for i, row in enumerate(p['rows']):
				out.append('\t\t\t<control type="image"><width>%d</width><height>%d</height><include content="L_FadeTime"><param name="time" value="300" /></include>'
				           '<texture background="true" diffuse="lumen/%s">$INFO[Container(%d).ListItem.Art(bar)]</texture>'
				           '<visible>%s</visible></control>' % (gw, gh, mask, row['id'], escape(hero_condition(p, i))))
		out.append('\t\t\t<control type="image"><width>%d</width><height>%d</height><include content="L_FadeTime"><param name="time" value="300" /></include>'
		           '<texture background="true" diffuse="lumen/%s">$INFO[Container(%d).ListItem.Art(bar)]</texture>'
		           '<visible>%s</visible></control>' % (gw, gh, mask, SURPRISE, escape(PICKED)))
		out.append('\t\t\t' + image(cut, 0, gw - cut, gh, 'bar_edge.png', '2EFFFFFF', border=r))
		out.append('\t\t</control>')
	grey = 'FF2B2B30'
	shrink = '<animation effect="zoom" start="100,100" end="1,100" center="%d,72" time="280" tween="cubic" easing="out" condition="%s">Conditional</animation>' % (split, NOT_SEARCH)
	slide = '<animation effect="slide" end="%d,0" time="280" tween="cubic" easing="out" condition="%s">Conditional</animation>' % (travel, NOT_SEARCH)
	# body split into rect + right cap so no grey piece overlaps another (overlaps show while fading)
	for k, shown in hidden_count():
		cut = DL_GAP * k
		out.append('\t\t' + image(split + cut, gy, gw - 2 * r - cut, gh, 'white.png', grey,
		                            fade_out(NOT_SEARCH, 280) + '<visible>%s</visible>' % escape(shown)))
	out.append('\t\t' + image(gx + gw - r, gy, r, gh, 'bar_cap_r.png', grey, fade_out(NOT_SEARCH, 280)))
	# the part that grows left moves right with the search field while tabs are hidden
	out.append('\t\t<control type="group">%s' % shift_right('search'))
	out.append('\t\t\t' + image(wx + r, gy, travel, gh, 'white.png', grey, shrink + fade_out(NOT_SEARCH, 280)))
	out.append('\t\t\t' + image(wx, gy, r, gh, 'bar_cap_l.png', grey, slide + fade_out(NOT_SEARCH, 280)))
	out.append('\t\t</control>')
	return out


DL_GAP = 76  # an icon tab's width + gap
SP_ON = '!Skin.HasSetting(lumen_no_surprise)'  # Lumen settings > Surprise > Show the Surprise tab
HIDEABLE = (('downloads', DL_ON), ('surprise', SP_ON))  # icon tabs that can be hidden; the tabs after them slide over


def tab_on(page):
	return dict(HIDEABLE).get(page)


def hidden_count():
	"""[(k, condition)]: exactly k of the hideable tabs are hidden."""
	(_, a), (_, b) = HIDEABLE
	return [(0, '%s + %s' % (a, b)), (1, '[%s + %s] | [%s + %s]' % (a, b[1:], a[1:], b)), (2, '%s + %s' % (a[1:], b[1:]))]


def hidden_after(page):
	"""Conditions (shown) of the hideable tabs right of `page` ('search' is left of every tab)."""
	names = ['search'] + [t[4] for t in TABS]
	return [on for name, on in HIDEABLE if names.index(page) < names.index(name)]


def shift_right(page, time=INSTANT):
	"""The bar shrinks from the left when tabs are hidden: whatever is left of a hidden tab moves right one tab
	width (one animation per hidden tab; Kodi adds them up). Tabs right of it keep their place."""
	return ''.join('<animation effect="slide" end="%d,0" time="%d" tween="cubic" easing="out" condition="%s">Conditional</animation>' % (
		DL_GAP, time, escape(on[1:])) for on in hidden_after(page))


def tab_highlight():
	"""One highlight sliding between the tabs, made of three pieces that never overlap (overlapping
	translucent pieces look darker/brighter than the rest while fading): left cap and right cap slide with
	the tabs' edges; the middle bar slides with the left cap and stretches between them.
	Drawn at the first tab, then chained: step i moves it from tab i-1 to tab i and stays applied for every tab
	from i on, so going to a neighbouring tab runs exactly one step (two zooms running at once, one reversing,
	multiply and throw the middle bar off). Kodi applies the last listed animation first, so the steps are
	listed last-to-first."""
	r = 32
	anim = '<animation effect="%s" %s time="220" tween="cubic" easing="out" condition="%s">Conditional</animation>'
	steps = []
	for i in range(1, len(TABS)):
		(_, xa, wa, _, _, _), (_, xb, wb, _, _, _) = TABS[i - 1], TABS[i]
		cond = escape(' | '.join(PAGE % t[4] for t in TABS[i:]))
		steps.append((anim % ('slide', 'end="%d,0"' % (xb - xa), cond), anim % ('slide', 'end="%d,0"' % ((xb + wb) - (xa + wa)), cond)))
	left, right = (''.join(st[j] for st in reversed(steps)) for j in range(2))
	(_, x1, w1, _, _, _) = TABS[0]
	# Middle bar: a 1 px sliver at the left cap's inner edge while on an icon tab (2r wide: the caps alone make the
	# circle), that slides with the left cap and stretches horizontally to fill the text tabs: zoomed about its own
	# left edge, then slid (slides listed before zooms), so it moves as one piece with the caps
	zooms = []
	for i in range(1, len(TABS)):
		wa, wb = (max(1, TABS[k][2] - 2 * r) for k in (i - 1, i))
		if wa != wb:
			cond = escape(' | '.join(PAGE % t[4] for t in TABS[i:]))
			end = ('%.3f' % (wb * 100.0 / wa)).rstrip('0').rstrip('.')
			zooms.append(anim % ('zoom', 'start="100,100" end="%s,100" center="%d,72"' % (end, x1 + r), cond))
	middle = ''.join(st[0] for st in steps) + ''.join(zooms)
	out = []
	for name, hidden, color in (
		# position follows the page (set when a tab gets focus), not the focus itself, so leaving the
		# tabs (down into the rows, or to search) fades the pill out in place instead of sliding it back
		('focused', '!ControlGroup(9000).HasFocus()', 'lumen_focus'),
		('current page', 'ControlGroup(9000).HasFocus() | %s | String.IsEqual(Window(Home).Property(lumen.page),search)' % SEARCH, 'FF4A4A52'),
	):
		out.append('\t\t\t<!-- Tab highlight: %s -->' % name)
		out.append('\t\t\t<control type="group">%s' % fade_out(hidden))
		names = [t[4] for t in TABS]
		shifts = ''
		for name, on in HIDEABLE:  # on a tab left of a hidden one: that tab moved right
			earlier = ' | '.join(PAGE % n for n in names[:names.index(name)])
			if earlier:
				shifts += '<animation effect="slide" end="%d,0" time="220" tween="cubic" easing="out" condition="%s">Conditional</animation>' % (
					DL_GAP, escape('%s + [%s]' % (on[1:], earlier)))
		out.append('\t\t\t<control type="group">' + shifts)
		out.append('\t\t\t\t' + image(x1, 40, r, 64, 'pill_l.png', color, left))
		out.append('\t\t\t\t' + image(x1 + r, 40, 1, 64, 'white.png', color, middle))
		out.append('\t\t\t\t' + image(x1 + w1 - r, 40, r, 64, 'pill_r.png', color, right))
		out.append('\t\t\t</control>')
		out.append('\t\t\t</control>')
	return out


def top_bar():
	out = ['\t\t<!-- Top bar: search field that expands left, tabs, clock + settings -->',
	       '\t\t<control type="group" id="8999">']
	w = lambda line: out.append('\t\t\t' + line)
	w('<control type="group">%s<!-- search: moves right with the bar while tabs are hidden -->' % shift_right('search'))
	# collapsed search icon (+ faint pill while results are shown)
	w(image(696, 40, 64, 64, 'tab_pill.png', '2EFFFFFF', '<visible>%s + String.IsEqual(Window(Home).Property(lumen.page),search)</visible>' % NOT_SEARCH, border=32))
	w(image(710, 54, 36, 36, 'icon_search.png', 'D9FFFFFF', fade_out(SEARCH, 120)))
	# expanded field: right cap stays, middle stretches left, left cap (with icon) slides out
	travel = 576
	# all three pieces fade with identical timing, otherwise one of them shows up before the others
	collapse = lambda: fade_out(NOT_SEARCH, 200)
	w(image(728, 40, 32, 64, 'pill_r.png', 'FFFFFFFF', collapse()))
	w(image(152, 40, 576, 64, 'white.png', 'FFFFFFFF',
	        '<animation effect="zoom" start="100,100" end="1,100" center="728,72" time="280" tween="cubic" easing="out" condition="%s">Conditional</animation>' % NOT_SEARCH + collapse()))
	w('<control type="group">')
	w('\t<animation effect="slide" end="%d,0" time="280" tween="cubic" easing="out" condition="%s">Conditional</animation>%s' % (travel, NOT_SEARCH, collapse()))
	w('\t' + image(120, 40, 32, 64, 'pill_l.png'))
	w('\t' + image(140, 54, 36, 36, 'icon_search.png', DARK))
	w('</control>')
	w('<control type="label"><left>190</left><top>40</top><width>520</width><height>64</height><aligny>center</aligny>'
	  '<font>L_Menu</font><textcolor>%s</textcolor><label>$VAR[L_SearchLabel]</label>%s</control>' % (DARK, fade_out(NOT_SEARCH, 120)))
	w('<control type="button" id="9001"><left>696</left><top>40</top><width>64</width><height>64</height><label /><texturefocus /><texturenofocus />')
	w('\t<onfocus condition="!String.IsEmpty(Window(Home).Property(lumen.query))">SetProperty(lumen.page,search,home)</onfocus>')
	w('\t<onclick>RunPlugin(plugin://plugin.video.lumen/?action=prompt)</onclick>')
	w('\t<onright condition="%s">9004</onright><onright condition="%s">9005</onright><onright condition="%s">9002</onright>'
	  '<onback>9002</onback><ondown>1300</ondown>' % (escape(DL_ON), escape('%s + %s' % (DL_ON[1:], SP_ON)),
	  escape('%s + %s' % (DL_ON[1:], SP_ON[1:]))))  # right: first visible tab; back: to Movies
	w('</control>')
	w('</control>')  # search group
	out.extend(tab_highlight())
	# tabs: invisible buttons for focus; labels drawn separately so white/dark text can crossfade
	(_, x1, w1, _, _, _), (_, x2, _, _, _, _) = TABS[:2]
	w('<control type="grouplist" id="9000"><left>%d</left><top>40</top><width>800</width><height>64</height>'
	  '<orientation>horizontal</orientation><itemgap>%d</itemgap><onleft>9001</onleft><onright>9010</onright>' % (x1, x2 - x1 - w1))
	for tid, _, width, label, page, rows in TABS:
		live = ('<visible>%s</visible>' % tab_on(page)) if tab_on(page) else ''
		if page == 'downloads':
			live += '<onfocus>NotifyAll(plugin.video.lumen,dl_watch)</onfocus>'
		w(('\t<control type="button" id="%d"><width>%d</width><height>64</height><label /><texturefocus /><texturenofocus />'
		   '<onfocus>SetProperty(lumen.page,%s,home)</onfocus>' % (tid, width, page)) + live +
		  '<onfocus>ClearProperty(lumen.query,home)</onfocus><onfocus>ClearProperty(lumen.query_raw,home)</onfocus>' + into(page, rows) + '</control>')
	w('</control>')
	for tid, left, width, label, page, _ in TABS:
		for color, hidden in (('E6FFFFFF', 'Control.HasFocus(%d)' % tid), (DARK, '!Control.HasFocus(%d)' % tid)):
			if label.endswith('.png'):  # icon tab, drawn like the search icon
				only = ('<visible>%s</visible>' % tab_on(page) if tab_on(page) else '') + shift_right(page)
				w(image(left + (width - 36) // 2, 54, 36, 36, label, color,
				        fade_out(hidden, 220).replace('time="220"', 'time="220" tween="cubic" easing="out"') + only))
				continue
			w('<control type="label"><left>%d</left><top>40</top><width>%d</width><height>64</height><align>center</align><aligny>center</aligny>'
			  '<font>L_Menu</font><textcolor>%s</textcolor><label>%s</label>%s%s</control>' % (left, width, color, label,
			  fade_out(hidden, 220).replace('time="220"', 'time="220" tween="cubic" easing="out"'), shift_right(page)))
	w('<control type="label"><left>1430</left><top>40</top><width>350</width><height>64</height><align>right</align><aligny>center</aligny>'
	  '<font>L_Clock</font><textcolor>B3FFFFFF</textcolor><label>$INFO[System.Time]</label>'
	  '<visible>!Skin.HasSetting(lumen_no_clock)</visible></control>')  # Lumen settings > Appearance > Show clock
	w('<control type="button" id="9010"><left>1816</left><top>40</top><width>64</width><height>64</height><label />'
	  '<texturefocus>lumen/gear_fo.png</texturefocus><texturenofocus>lumen/gear_nf.png</texturenofocus>'
	  '<onclick>ActivateWindow(1103)</onclick><onleft>%d</onleft>' % TABS[-1][0])
	for page, rows in (('movies', 1100), ('tv', 1200), ('surprise', 1721), ('downloads', 1160), ('search', 1300)):
		on = 'String.IsEqual(Window(Home).Property(lumen.page),%s)' % page
		if page == 'surprise':  # land on the selected Movies / TV Shows tab
			tv = 'String.IsEqual(Window(Home).Property(lumen.rnd.media),tv)'
			w('\t<ondown condition="%s + %s">1722</ondown>' % (on, tv))
			on += ' + !' + tv
		w('\t<ondown condition="%s">%d</ondown>' % (on, rows))
	w('</control>')
	out.append('\t\t</control>')
	return out


def slot_vars():
	out = ['<?xml version="1.0" encoding="UTF-8"?>', '<!-- GENERATED by tools/build_home.py -->', '<includes>']
	for page in ('movie', 'tv'):
		for n in range(1, SLOTS + 1):
			prop = 'Window(Home).Property(lumen.%s.%d.path)' % (page, n)
			out.append('\t<variable name="L_Slot_%s_%d"><value condition="!String.IsEmpty(%s)">$INFO[%s]</value><value>%s</value></variable>' % (page, n, prop, prop, EMPTY_DIR))
	out.extend(reach_expressions([p for p in pages() if p['page'] in ('movies', 'tv')]))
	out.append('</includes>')
	return '\n'.join(out) + '\n'


if __name__ == '__main__':
	with open(OUT, 'w') as f:
		f.write(build())
	with open(SLOT_VARS, 'w') as f:
		f.write(slot_vars())
	print('wrote', os.path.abspath(OUT))
