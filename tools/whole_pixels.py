"""The movements of what has text in it, by whole pixels and in steps (build_info_moves.py, for what it writes).

Kodi keeps a text ready to draw for as long as it moves by whole pixels and keeps its colour and strength. As a page slides in and fades, each text is a part of a
pixel further, or a little stronger, in every picture: so it is laid out and sent to the graphics chip again each time, some 40 texts of 700 letters as a film's
page opens, which took a third of the picture's time (2026-12-30). So a slide becomes many of 1 ms, each by whole pixels, and a fade a few levels: at each picture
of a 60 Hz screen the text is where the slide has it, to the nearest pixel. The slides are written for elapsed times just before those pictures, as these come a
little early or late, and for the ones halfway between too, for screens and moments that don't keep to them.

Pictures alone keep their smooth ones: they cost nothing more for it."""
import math

FRAME = 1000 / 60
EARLY = 4  # ms before a picture that what it shows is set
QUICK = 5  # pixels from one picture to the next
TEXTS = 'label', 'fadelabel', 'textbox', 'button', 'togglebutton', 'radiobutton', 'edit', 'list', 'fixedlist', 'wraplist', 'panel'


def eased(tween, easing, t):
	"""Kodi's (Tween.h)."""
	t = min(1, max(0, t))
	if tween is None:
		return t
	into = {'cubic': lambda t: t ** 3, 'quadratic': lambda t: t * t, 'sine': lambda t: 1 - math.cos(t * math.pi / 2)}[tween]
	if easing == 'inout':
		assert tween != 'quadratic'
		return .5 * into(2 * t) / into(1) if tween == 'cubic' and t < .5 else 1 - .5 * into(2 - 2 * t) if tween == 'cubic' else (1 - math.cos(math.pi * t)) / 2
	return into(t) if easing == 'in' else 1 - into(1 - t)


class Slide:
	"""An <effect type="slide"> or "fade" of a generated file, and how to write it in steps."""

	def __init__(self, e):
		get = lambda k, default=None: e.attrs.get(k, default)
		self.kind, self.time, self.delay, self.tween, self.easing = get('type'), int(get('time')), int(get('delay', 0) or 0), get('tween'), get('easing')
		self.start, self.end = ([float(v) for v in str(get(k)).split(',')] for k in ('start', 'end'))

	def at(self, t):
		part = eased(self.tween, self.easing, (t - self.delay) / self.time)
		return [a + (b - a) * part for a, b in zip(self.start, self.end)]


def moments(length, every, back, phase=0):
	"""[(when a step comes, the time of the picture it is for)] in the order they are seen, both as time passed; back: the animation is played backwards, from its end."""
	return [(k * every + phase - EARLY, k * every + phase) for k in range(1, int((length - phase) / every) + 2)]


def slide_steps(make, s, length, back, seen):
	"""seen: from when to when it is seen, by its fades: before it starts from where it is by then, and after it nothing more has to be drawn, so it is there at once."""
	if [0, 0] not in (s.start, s.end):
		return None
	passed = lambda t: s.at(length - t if back else t)
	whole = lambda t: [round(v) for v in passed(t)]
	first, last = ([round(v) for v in e] for e in ((s.end, s.start) if back else (s.start, s.end)))
	steps, was = [], first  # [(time passed, from, to)]
	for at, shown in moments(length, FRAME / 2, back):
		now = last if at >= seen[1] else whole(shown)
		fast = math.dist(passed(shown), passed(shown + FRAME)) > QUICK
		if now == was or at <= seen[0] - FRAME or not fast and round(shown / FRAME * 2) % 2 and math.dist(passed(shown), last) > 1:  # once for each picture is enough, but for a quick one on a screen that isn't at 60 Hz
			continue
		steps.append((min(max(0, at), length - 1), was, now))
		was = now
	if was != last:
		steps.append((length - 1, was, last))
	out, home = [], [0, 0] == last  # it ends where it is without a movement, or starts there
	for at, a, b in steps:
		by, back_by = '%d,%d' % (b[0] - a[0], b[1] - a[1]), '%d,%d' % (a[0] - b[0], a[1] - b[1])
		start, end = (back_by, '0,0') if home else ('0,0', by)  # as seen
		out.append(make('slide', *((end, start) if back else (start, end)), '1', delay=str(max(0, round(length - at - 1 if back else at)))))
	return out


def fade_steps(make, s, length, back, phase):
	if s.time < 3 * FRAME or not {s.start[0], s.end[0]} & {0, 100}:
		return None
	passed = lambda t: s.at(length - t if back else t)[0]
	first, last = (s.end[0], s.start[0]) if back else (s.start[0], s.end[0])
	up, out, was = first < last, [], first
	for at, shown in moments(length, 2 * FRAME, back, phase):
		now = passed(shown + FRAME / 2)  # in the middle of the two pictures it is there for
		if abs(last - now) < 4:
			now = last
		if now == was or abs(now - was) < 4 and now != last:
			continue
		start, end = ('%.4g' % (100 * was / now), '100') if up else ('100', '%.4g' % (100 * now / was))  # as seen
		out.append(make('fade', *((end, start) if back else (start, end)), '1', delay=str(max(0, round(length - at - 1 if back else at)))))
		was = now
	return out if was == last else None


def seen(slides, length, back):
	"""From when to when it is, as time passed."""
	start, end = 0, length
	for s in slides:
		if s.kind == 'fade':
			first, last = (s.end[0], s.start[0]) if back else (s.start[0], s.end[0])
			a, b = (length - s.delay - s.time, length - s.delay) if back else (s.delay, s.delay + s.time)
			if first == 0:
				start = max(start, a)
			if last == 0:
				end = min(end, b)
	return start, end + 2 * FRAME


def stepped(animation, phase=0):
	"""The same in steps, or None: only of one that slides or fades and no more."""
	effects = animation.children
	if any(e.attrs['type'] not in ('slide', 'fade') or '$' in str(e.attrs['start']) + str(e.attrs['end']) for e in effects):
		return None
	back = animation.attrs.get('reversible') != 'false'
	slides = [Slide(e) for e in effects]
	length, out = max(s.delay + s.time for s in slides), []
	make = lambda kind, start, end, time, **more: type(effects[0])('effect', type=kind, start=start, end=end, time=time, **more)
	for e, s in zip(effects, slides):
		steps = slide_steps(make, s, length, back, seen(slides, length, back)) if s.kind == 'slide' and s.time > 1 else fade_steps(make, s, length, back, phase * FRAME) if s.kind == 'fade' else None
		out += [e] if steps is None else steps
	if len(out) == len(effects) and all(a is b for a, b in zip(out, effects)):
		return None
	if not any(int(e.attrs.get('delay', 0) or 0) == 0 and int(e.attrs['time']) == length for e in out):  # it starts when it did, and lasts as long
		out.append(make('fade', '100', '100', str(length)))
	return type(animation)(animation.tag, *out, **animation.attrs)


def has_text(e, of, seen=()):
	"""Whether a control, or what it includes, says something. of: {an include's name: its element}."""
	if not hasattr(e, 'attrs'):
		return False
	if e.tag == 'control' and e.attrs.get('type') in TEXTS:
		return True
	if e.tag == 'include':
		name = e.attrs.get('content') or (e.children[0] if e.children and isinstance(e.children[0], str) else None)
		if name in of and name not in seen and any(has_text(c, of, (*seen, name)) for c in of[name].children):
			return True
	return any(has_text(c, of, seen) for c in e.children if getattr(c, 'tag', None) in ('control', 'include', 'definition'))


def step_all(roots, named, phase, smooth):
	"""Every movement of what has text, in these elements; named: the includes of animations alone that belong to such parts, by their names (a regular expression);
	smooth: those to leave alone, with all that is in them;
	phase(control or include): 1 for what takes its steps in the pictures between those of the rest, so that they don't all fall together. How many it were."""
	of = {e.attrs['name']: e for e in roots if getattr(e, 'tag', None) == 'include' and 'name' in e.attrs}
	done = 0
	def visit(e, inside):
		nonlocal done
		if not hasattr(e, 'attrs') or e.tag == 'include' and smooth.fullmatch(e.attrs.get('name') or ''):
			return
		texts = has_text(e, of) if e.tag == 'control' else e.tag == 'include' and bool(named.fullmatch(e.attrs.get('name') or ''))
		p = phase(e) if e.tag == 'control' or 'name' in e.attrs else None
		p = inside if p is None else p
		for of_it in (e, *(c for c in e.children if getattr(c, 'tag', None) == 'definition')) if texts else ():
			for i, a in enumerate(of_it.children):
				if getattr(a, 'tag', None) == 'animation' and a.attrs.get('type') == 'Conditional':
					in_steps = stepped(a, p)
					if in_steps:
						of_it.children[i] = in_steps  # not in the old one, which other parts have too
						done += 1
		for c in e.children:
			visit(c, p)
	for e in roots:
		visit(e, 0)
	return done
