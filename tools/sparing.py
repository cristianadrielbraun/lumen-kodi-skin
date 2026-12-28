"""The actions a window runs as it opens or closes, without those that would change nothing. Its test: python3 tools/sparing.py

Kodi runs a window's own <onload> and <onunload> actions one by one, and sends each one it runs to every control of the window that is open
(CGUIAction::ExecuteActions with no parent id, then CGUIControlGroup::OnMessage): on Home, with its four thousand controls, half a million
instructions for one SetProperty, and forty of them as a page opens, in the one frame the page waits for. The actions of a control (onclick,
onfocus) aren't sent around. So spare() gives an action that sets a window property a condition more: that it isn't that already.

Kodi looks at the conditions of all of them before it runs the first, so such a condition sees the property as it was before. That is only right
if nothing has written it by then. So of several actions that write one property the earlier ones also get: not when a later one holds, as it
was the last one that counted. Then at most one of them runs, and it may be asked whether it is needed.

Kodi compares without minding capitals (String.IsEqual), so only what has none to mind is compared: plain words, numbers, places and paths of
pictures; not titles, names or other text, which are set as before. Nor what is made of several infos or of a variable, which Kodi can't compare
with ($VAR in a condition is read once, when Kodi first meets the condition).

Kodi works a condition out the first time it meets it after the skin is loaded, and keeps it by its whole text: one that many actions share is
worked out once, and each of those made here is one of a kind. For Home's list that was in the first opening of a page, a tenth more of the
longest wait there is. So the startup window asks them all first (tools/build_info_moves.py ahead()). There is no way to keep part of a list for
when it is needed: a skin timer's <onstart> list, which Skin.TimerStart starts at once, has its conditions looked at there and then, but its
actions run a turn later (CSkinTimerManager, with EnableSendThreadMessageMode).
"""
import itertools
import random
import re

PROP = 'Window(Home).Property(%s)'
SET = re.compile(r'SetProperty\(([^,()]+),(.*),home\)$', re.S)
CLEAR = re.compile(r'ClearProperty\(([^,()]+),home\)$')
READ = re.compile(r'Window\(Home\)\.Property\(([^()]+)\)', re.I)
ONE_INFO = re.compile(r'\$(?:ESC)?INFO\[([^\[\],$]+)\]$')  # one info, with nothing before, after or in case it is empty
PLAIN = re.compile(r'[A-Za-z0-9_]+$')
# infos whose values differ by more than capitals when they differ: pictures, marks, numbers
SURE = re.compile(r'\.(Position|Column|Row|NumItems|CurrentItem)$|'
                  r'[.(](poster|fanart|clearlogo|thumb|bar|tile|still|extra|badge|mark|rank|subs_code|subs_es|dbtype|download|local|percent|watched|year|complete|season|episode|person|tmdb_id|key|id)\)+$')


def parts(cond, sign):
	"""What a condition is made of at its top level: its parts between the signs (+ or |) that aren't in brackets."""
	out, depth, part = [], 0, ''
	for ch in cond:
		depth += (ch in '[(') - (ch in '])')
		if depth == 0 and ch == sign:
			out.append(part.strip())
			part = ''
		else:
			part += ch
	return out + [part.strip()]


def bare(term):
	"""Without the brackets around all of it."""
	while term.startswith('[') and term.endswith(']') and closes_at_end(term):
		term = term[1:-1].strip()
	return term


def closes_at_end(term):
	depth = 0
	for i, ch in enumerate(term):
		depth += (ch == '[') - (ch == ']')
		if depth == 0:
			return i == len(term) - 1
	return False


def needs(cond):
	"""Everything that must hold for the condition to hold, as far as it says so itself: its terms, if it is made with + only."""
	if cond is None:
		return []
	cond = bare(cond)
	if len(parts(cond, '|')) > 1:
		return [cond]
	if len(parts(cond, '+')) == 1:
		return [cond]
	return [n for part in parts(cond, '+') for n in needs(part)]


def never_both(a, b):
	"""Two terms of which only one can hold."""
	a, b = bare(a), bare(b)
	one = lambda term: len(parts(term, '|')) == 1 and len(parts(term, '+')) == 1  # a ! before it is for all of it
	if one(b) and a == '!' + b or one(a) and b == '!' + a or a == '![%s]' % b or b == '![%s]' % a:
		return True
	either = parts(a, '|')
	if len(either) > 1:  # one of several: none of them goes with b
		return all(never_both(one, b) for one in either)
	if len(parts(b, '|')) > 1:
		return never_both(b, a)
	for shape in (r'(.*\.Position)\((\d+)\)$', r'(Control\.HasFocus)\((\d+)\)$', r'(String\.IsEqual\(.*),([A-Za-z0-9_]+)\)$'):
		one, other = re.match(shape, a), re.match(shape, b)
		if one and other and one[1] == other[1] and one[2] != other[2]:
			return True
	return False


def apart(a, b):
	"""Two conditions that can be seen never to hold together. None: one that always holds."""
	return a is not None and b is not None and any(never_both(x, y) for x in needs(a) for y in needs(b))


def reads(text):
	return {name.strip() for name in READ.findall(text or '')}


class Does:
	"""One action: what it writes, if it is a SetProperty or a ClearProperty of Home's."""

	def __init__(self, text, cond):
		self.text, self.cond = text, cond
		sets, clears = SET.match(text or ''), CLEAR.match(text or '')
		self.name = (sets or clears)[1].strip() if sets or clears else None
		self.value = sets[2] if sets else None

	def plain(self):
		"""Its value is one Kodi can compare, and has no capitals to mind."""
		info = self.value is not None and ONE_INFO.match(self.value)
		return self.value is None or bool(PLAIN.match(self.value)) or bool(info and SURE.search(info[1]))

	def asks(self):
		"""The condition that says it is needed."""
		mine = PROP % self.name
		if self.value is None:
			return '!String.IsEmpty(%s)' % mine
		if PLAIN.match(self.value):
			return '!String.IsEqual(%s,%s)' % (mine, self.value)
		return '!String.IsEqual(%s,%s)' % (ONE_INFO.match(self.value)[1], mine)


def plan(does, others=()):
	"""For each action: (the later ones it must not run with, whether it may be asked). others: names that something else of the same window writes.
	It is asked only if all that the list writes into its property can be compared: text in it could differ from the new value by capitals alone."""
	return settled(does, others)[0]


def settled(does, others=()):
	"""plan(), and the names of which at most one action runs with it."""
	writers, readers, names = {}, {}, set()
	for i, d in enumerate(does):
		if d.name:
			writers.setdefault(d.name, []).append(i)
		for name in reads(d.text):
			readers.setdefault(name, []).append(i)
	out = [([], False)] * len(does)
	for name, at in writers.items():
		if name in others or any(i > at[0] for i in readers.get(name, [])):  # something reads it on the way: as it was
			continue
		later = {i: [j for j in at if j > i and not apart(does[i].cond, does[j].cond)] for i in at}
		if any(does[j].cond is None for js in later.values() for j in js):  # one after it that always runs: nothing to gain that is worth a rule
			continue
		plain = all(does[i].plain() for i in at)
		names.add(name)
		for i in at:
			unwritten = all(read not in writers or min(writers[read]) > i for read in reads(does[i].value))  # its value isn't written before it
			out[i] = (later[i], unwritten and (plain or does[i].value is None))
	return out, names


def wide(cond):
	return '[%s]' % cond if len(parts(cond, '|')) > 1 else cond


def _does(actions):
	return [Does(e.children[0] if e.children and isinstance(e.children[0], str) else None, e.attrs.get('condition')) if e.tag in ('onload', 'onunload') else Does(None, None) for e in actions]


def together(conds):
	"""The conditions of which none may hold, said shorter: 'A + B' and 'A + !B' are 'A'; then 'A + B' and 'A + C' are 'A + [B | C]'."""
	conds = list(dict.fromkeys(conds))
	again = True
	while again:
		again = False
		for a, b in itertools.combinations(conds, 2):
			one, other = needs(a), needs(b)
			if len(parts(bare(a), '|')) > 1 or len(parts(bare(b), '|')) > 1 or len(one) != len(other):
				continue
			odd = [(x, y) for x, y in zip(one, other) if x != y]
			if len(one) > 1 and len(odd) == 1 and any(len(parts(q, '|')) == 1 and len(parts(q, '+')) == 1 and p == '!' + q for p, q in (odd[0], odd[0][::-1])):
				conds[conds.index(a)] = ' + '.join(wide(x) for x, y in zip(one, other) if x == y)  # needs() gives an either-or without its brackets
				conds.remove(b)
				again = True
				break
	lasts = {}  # those that differ in their last part only, as one: by what is before it
	for cond in conds:
		lasts.setdefault(_before_last(cond), []).append(needs(cond)[-1])
	out, done = [], set()
	for cond in conds:
		first = _before_last(cond)
		ends = list(dict.fromkeys(lasts[first]))
		if first is None or len(ends) == 1:
			out.append(cond)
		elif first not in done:
			out.append(' + '.join([*map(wide, first), '[%s]' % ' | '.join(ends)]))
		done.add(first)
	return list(dict.fromkeys(out))


def _before_last(cond):
	"""All that a condition needs but the last of it, if it is made with + at its top; None if it isn't."""
	all_of = needs(cond)
	return tuple(all_of[:-1]) if len(parts(bare(cond), '|')) == 1 and len(all_of) > 1 else None


def _terms(d, later, sure, does):
	"""The parts of an action's new condition: its own, not with the later ones, and whether it is needed."""
	nots = ['![%s]' % cond for cond in together([does[j].cond for j in later])]
	return [*([wide(d.cond)] if d.cond else []), *nots, *([d.asks()] if sure else [])]


def spare(actions, others=()):
	"""The actions (build_dialogs.E, with the text as only child) with their new conditions. Those that aren't a property of Home's stay."""
	does = _does(actions)
	for e, d, (later, sure) in zip(actions, does, plan(does, others)):
		if not d.name:
			continue
		terms = _terms(d, later, sure, does)
		if terms:
			e.attrs['condition'] = ' + '.join(terms)
	return actions


def written(actions):
	"""The names a list writes."""
	return {d.name for e in actions if e.tag in ('onload', 'onunload') for d in [Does(e.children[0] if e.children and isinstance(e.children[0], str) else None, None)] if d.name}


# --- the test: the lists do the same as before, whatever holds and whatever was there -------------------------------------------------------

def _run(does, holds, state, infos, asked=None):
	"""Kodi's way: all conditions first, on what is there, then the actions in their order. asked: the plan, to try it."""
	before = dict(state)
	runs = []
	for i, d in enumerate(does):
		if not holds[i]:
			continue
		if asked:
			later, sure = asked[i]
			if any(holds[j] for j in later):
				continue
			if sure and before.get(d.name, '').lower() == _value(d, before, infos).lower():
				continue
		runs.append(i)
	for i in runs:
		state[does[i].name] = _value(does[i], state, infos)
	return state, len(runs)


def _value(d, state, infos):
	if d.value is None:
		return ''
	info = ONE_INFO.match(d.value)
	if info and READ.match(info[1]):
		return state.get(READ.match(info[1])[1], '')
	return infos.get(d.value, d.value)


def _test(rounds=20000):
	random.seed(7)
	names = ['p', 'q', 'r']
	terms = ['A', 'B', 'Container.Position(0)', 'Container.Position(1)', 'Control.HasFocus(5)', 'Control.HasFocus(6)', 'String.IsEqual(x,movies)', 'String.IsEqual(x,tv)', '!A']
	values = ['one', 'two', '$INFO[Container.ListItem.Property(poster)]', '$INFO[Window(Home).Property(q)]', '$VAR[Some]', '$ESCINFO[Container.ListItem.Label]']
	saved = 0
	for _ in range(rounds):
		does = []
		for _ in range(random.randint(1, 7)):
			cond = random.choice([None, *[' + '.join(random.sample(terms, k)) for k in (1, 1, 2, 2, 3)], '%s | %s' % tuple(random.sample(terms, 2))])
			name = random.choice(names)
			does.append(Does('ClearProperty(%s,home)' % name if random.random() < 0.25 else 'SetProperty(%s,%s,home)' % (name, random.choice(values)), cond))
		asked = plan(does)
		for _ in range(12):
			truth = {t: random.random() < 0.5 for t in terms}
			truth['!A'] = not truth['A']
			for group in (('Container.Position(0)', 'Container.Position(1)'), ('Control.HasFocus(5)', 'Control.HasFocus(6)'), ('String.IsEqual(x,movies)', 'String.IsEqual(x,tv)')):
				if all(truth[t] for t in group):
					truth[random.choice(group)] = False
			holds = [d.cond is None or any(all(truth[t.strip()] for t in parts(either, '+')) for either in parts(d.cond, '|')) for d in does]
			infos = {v: random.choice(['one', 'two', ''] + ['ONE'] * (not Does('SetProperty(p,%s,home)' % v, None).plain())) for v in values if v.startswith('$')}
			texts = {d.name for d in does if d.name and not d.plain()}  # what holds text: there capitals may be all that differs
			state = {n: random.choice(['', 'one', 'two'] + ['One'] * (n in texts)) for n in names}
			was, n_was = _run(does, holds, dict(state), infos)
			now, n_now = _run(does, holds, dict(state), infos, asked)
			if was != now:
				raise SystemExit('not the same: %s\nholds %s\nbefore %s infos %s\nwas %s\nnow %s\nplan %s' % ([(d.text, d.cond) for d in does], holds, state, infos, was, now, asked))
			saved += n_was - n_now
	for a, b, said in (('A + Container.Position(0)', 'A + Container.Position(1)', True), ('A + B', 'A', False), ('[A + Control.HasFocus(5)]', 'Control.HasFocus(6) + B', True),
	                   ('X + [String.IsEqual(p,movies) | String.IsEqual(p,tv)]', 'X + String.IsEqual(p,surprise)', True), ('A | B', '!A', False), ('X + !Y', 'X + Y', True), (None, 'A', False), ('A | Container.Position(1)', '!A | Container.Position(1)', False), ('[A | B]', '![A | B]', True),
	                   ('$EXP[L_One] + $EXP[L_Two]', '$EXP[L_One] + !$EXP[L_Two]', True), ('Container(5).Position(0)', 'Container(6).Position(1)', False)):
		if apart(a, b) != said or apart(b, a) != said:
			raise SystemExit('apart(%r, %r) should be %s' % (a, b, said))
	print('ok: the same in %d lists, %d actions fewer' % (rounds, saved))


class _E:
	"""As build_dialogs.E, for the test."""

	def __init__(self, tag, *children, **attrs):
		self.tag, self.children, self.attrs = tag, list(children), {k: v for k, v in attrs.items() if v is not None}


def _holds(cond, leaf):
	"""A condition as Kodi reads it: | between + between what may have a ! before it; leaf: what one of its smallest parts says."""
	cond = cond.strip()
	either = parts(cond, '|')
	if len(either) > 1:
		return any([_holds(one, leaf) for one in either])  # all of them are looked at, as Kodi does not stop early either
	both = parts(cond, '+')
	if len(both) > 1:
		return all([_holds(one, leaf) for one in both])
	if cond.startswith('!'):
		return not _holds(cond[1:], leaf)
	if cond.startswith('[') and closes_at_end(cond):
		return _holds(cond[1:-1], leaf)
	return leaf(cond)


def _leaf(truth, state, infos, known):
	"""What Kodi answers to one question: once in a frame, however often it is asked and whatever has changed since (known)."""
	def answer(text):
		if text not in known:
			empty, equal = re.match(r'String\.IsEmpty\(%s\)$' % READ.pattern, text), re.match(r'String\.IsEqual\((.*),([^,]*)\)$', text)
			if text in truth:
				known[text] = truth[text]
			elif empty:
				known[text] = not state.get(empty[1], '')
			elif equal:
				side = lambda s: state.get(READ.match(s)[1], '') if READ.match(s) else infos.get('$INFO[%s]' % s, infos.get('$ESCINFO[%s]' % s, s))
				known[text] = side(equal[1]).lower() == side(equal[2]).lower()
			else:
				raise SystemExit('a question the test does not know: %r' % text)
		return known[text]
	return answer


def _run_texts(actions, truth, state, infos):
	"""Kodi's way, from the conditions as they are written: all of them first, then the actions in their order."""
	leaf = _leaf(truth, state, infos, {})
	runs = [text for cond, text in actions if cond is None or _holds(cond, leaf)]
	for text in runs:
		d = Does(text, None)
		state[d.name] = _value(d, state, infos)
	return state, len(runs)


def _test_texts(rounds=20000):
	"""What spare() writes does the same as the list it was given."""
	random.seed(11)
	names = ['p', 'q', 'r', 's']
	plain = ['A', 'B', 'H1', 'H2', 'Container.Position(0)', 'Container.Position(1)', 'Control.HasFocus(5)', 'Control.HasFocus(6)', 'String.IsEqual(x,movies)', 'String.IsEqual(x,tv)']
	terms = plain + ['!A', '!B', 'H1', 'H2', 'String.IsEqual(Window(Home).Property(free),tv)', '!String.IsEqual(Window(Home).Property(free),tv)', 'String.IsEmpty(Window(Home).Property(r))', '!String.IsEqual(Window(Home).Property(s),one)']
	values = ['one', 'two', '$INFO[Container.ListItem.Property(poster)]', '$INFO[Container(5).ListItem.Property(poster)]', '$INFO[Window(Home).Property(q)]', '$VAR[Some]', '$ESCINFO[Container.ListItem.Label]']
	fewer = 0
	for _ in range(rounds):
		acts = []
		for _ in range(random.randint(1, 8)):
			cond = random.choice([None, *[' + '.join(random.sample(terms, k)) for k in (1, 1, 2, 2, 3, 3)], '%s | %s' % tuple(random.sample(terms, 2))])
			if random.random() < 0.4:  # often two that differ in one part only: together()
				cond = ' + '.join(random.choice((['H1'], ['H2', 'A'], ['H2', '!A'], ['H2', 'B'], ['H2', '!B'])) + random.sample(terms[-4:] + ['B', 'Container.Position(0)'], random.randint(0, 2)))
			elif random.random() < 0.4:  # and several that begin alike, with an either-or in them
				cond = ' + '.join(random.choice((['H2'], ['[A | H1]'], ['[A | H1]', 'H2'], ['H1', '[!B | Control.HasFocus(5)]'])) + [random.choice(['Container.Position(0)', 'Container.Position(1)', 'Control.HasFocus(6)', 'A', '!A', '!B', '[B | H2]', 'String.IsEqual(x,tv)'])])
			elif random.random() < 0.3:  # and two that differ in one part only after an either-or
				cond = random.choice(('[A | H1] + H2 + %s', '[!A | Control.HasFocus(5)] + Container.Position(0) + %s', 'H1 + [Control.HasFocus(6) | H2] + %s')) % random.choice(('B', '!B'))
			name = random.choice(names)
			acts.append(('ClearProperty(%s,home)' % name if random.random() < 0.25 else 'SetProperty(%s,%s,home)' % (name, random.choice(values)), cond))
		was_list = [_E('onunload', text, condition=cond) for text, cond in acts]
		now_list = [(e.attrs.get('condition'), e.children[0]) for e in spare([_E('onunload', text, condition=cond) for text, cond in acts])]
		for _ in range(12):
			truth = {t: random.random() < 0.5 for t in plain}
			for group in (('Container.Position(0)', 'Container.Position(1)'), ('Control.HasFocus(5)', 'Control.HasFocus(6)'), ('String.IsEqual(x,movies)', 'String.IsEqual(x,tv)')):
				if all(truth[t] for t in group):
					truth[random.choice(group)] = False
			infos = {v: random.choice(['one', 'two', ''] + ['ONE'] * (not Does('SetProperty(p,%s,home)' % v, None).plain())) for v in values if v.startswith('$')}
			texts = {d.name for d in _does(was_list) if d.name and not d.plain()}
			state = {n: random.choice(['', 'one', 'two'] + ['One'] * (n in texts)) for n in names}
			state['free'] = random.choice(['tv', 'movie', ''])
			was, n_was = _run_texts([(cond, text) for text, cond in acts], truth, dict(state), infos)
			now, n_now = _run_texts(now_list, truth, dict(state), infos)
			if was != now:
				raise SystemExit('not the same: %s\ntruth %s\nbefore %s infos %s\nwas %s\nnow %s\nwritten %s' % (acts, truth, state, infos, was, now, now_list))
			fewer += n_was - n_now
	for conds, said in ((['A + B', 'A + !B'], ['A']), (['A + B', 'A + !B', 'C'], ['A', 'C']), (['A + [B | C]', 'A + ![B | C]'], ['A + [B | C | ![B | C]]']), (['A | B', 'A | !B'], ['A | B', 'A | !B']),
	                    (['X + Y + Z', 'X + !Y + Z', '!X + Z'], ['Z']), (['A + B', 'A + C'], ['A + [B | C]']), (['A', 'A'], ['A']), (['A', '!A'], ['A', '!A']),
	                    (['[A | B] + C + D', '[A | B] + C + !D'], ['[A | B] + C']), (['[A | B] + C', '[A | B] + D', 'E', '[A | B] + [D]', 'C + [F | G]', 'C + !H'], ['[A | B] + [C | D]', 'E', 'C + [F | G | !H]']),
	                    (['A + B', '[A + B]', 'C'], ['A + B', '[A + B]', 'C'])):
		if together(conds) != said:
			raise SystemExit('together(%r) should be %r, is %r' % (conds, said, together(conds)))
	print('ok: as they are written they do the same in %d lists, %d actions fewer' % (rounds, fewer))


if __name__ == '__main__':
	_test()
	_test_texts()
