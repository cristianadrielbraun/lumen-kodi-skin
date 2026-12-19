"""Data for the skin's person page (Custom_1157_LumenPerson.xml): an actor's or a director's photo, what they do,
their birth (and death), biography, and the movies and shows they are known for.

A cast card's click copies the person's id, name and small photo into Window(Home).Property(lumen.person.*), so
the page shows them at once (Includes_Lumen.xml L_PersonOpen). The page's row then calls action=person, which
publishes the rest (lumen.person.photo / meta / bio / fanart) and lists the titles. TMDb: one call per person,
cached on disk for a week; the titles' details come from the shared metadata cache, the list itself is kept a day.
"""
import re
import time

import xbmcgui

from lumen import lang
from lumen.lang import t
from lumen.show import cached, _fetcher
from lumen.sources import IMG, _item

PERSON_TTL = 7 * 86400
ITEMS_TTL = 86400
PHOTO = 'h632'  # the page's photo (280 x 420); TMDb's profile sizes are w45, w185, h632 and original
KNOWN_FOR = 40
SKIP_GENRES = {10763, 10767}  # News, Talk: appearances, not roles
SELF = re.compile(r'^\s*(self|himself|herself|themselves)\b', re.I)  # documentaries, award shows, archive footage
JOBS = {'Director': 'Director', 'Screenplay': 'Writer', 'Writer': 'Writer', 'Teleplay': 'Writer', 'Story': 'Writer',
        'Novel': 'Writer', 'Creator': 'Creator'}
DEPARTMENTS = {'Acting', 'Directing', 'Writing', 'Production', 'Sound', 'Camera', 'Editing', 'Art',
               'Costume & Make-Up', 'Visual Effects', 'Crew', 'Lighting', 'Creator'}


def _details(profile, person_id):
	extra = ',translations' if lang.spanish() else ''
	return cached(profile, lang.key('person_%s' % person_id), PERSON_TTL, lambda: lang.overlay(_fetcher().tmdb(
		'/person/%s' % person_id, language='en-US', append_to_response='combined_credits' + extra), fields=('biography',)))


def _age(born, until):
	try:
		b, u = time.strptime(born, '%Y-%m-%d'), time.strptime(until, '%Y-%m-%d')
	except (TypeError, ValueError):
		return None
	return u.tm_year - b.tm_year - ((u.tm_mon, u.tm_mday) < (b.tm_mon, b.tm_mday))


def meta(d):
	"""'Acting  •  Born 4 Apr 1965 (age 61)  •  Manhattan, New York, USA'; for someone who died, both dates."""
	parts = []
	department = d.get('known_for_department') or ''
	if department:
		parts.append(t(department) if department in DEPARTMENTS else department)
	born, died = d.get('birthday') or '', d.get('deathday') or ''
	age = _age(born, died or time.strftime('%Y-%m-%d'))
	if born and died:
		parts.append((t('%s – %s (age %d)') % (lang.date(born), lang.date(died), age)) if age is not None else
		             '%s – %s' % (lang.date(born), lang.date(died)))
	elif born:
		parts.append((t('Born %s (age %d)') % (lang.date(born), age)) if age is not None else t('Born %s') % lang.date(born))
	elif died:
		parts.append(t('Died %s') % lang.date(died))
	if d.get('place_of_birth'):
		parts.append(d['place_of_birth'])
	return '  •  '.join(parts)


def picks(d):
	"""The titles a person is known for: [((media, tmdb_id), credit)], best known first. TMDb's vote count stands for
	how well known a title is; one-off TV appearances (guest spots) and, for an actor, crew credits count for less."""
	acting = (d.get('known_for_department') or 'Acting') == 'Acting'
	found = {}

	def entry(c):
		return found.setdefault((c['media_type'], c['id']), {'chars': [], 'jobs': [], 'votes': c.get('vote_count') or 0,
		                                                       'eps': 0, 'cast': False, 'crew': False})
	credits = d.get('combined_credits') or {}
	for c in credits.get('cast') or []:
		if c.get('media_type') not in ('movie', 'tv') or not c.get('id') or set(c.get('genre_ids') or ()) & SKIP_GENRES:
			continue
		character = (c.get('character') or '').strip()
		if SELF.match(character):
			continue
		e = entry(c)
		e['cast'] = True
		e['eps'] = max(e['eps'], c.get('episode_count') or 0)
		if character and character not in e['chars']:
			e['chars'].append(character)
	for c in credits.get('crew') or []:
		job = JOBS.get(c.get('job'))
		if c.get('media_type') not in ('movie', 'tv') or not c.get('id') or not job:
			continue
		e = entry(c)
		e['crew'] = True
		if job not in e['jobs']:
			e['jobs'].append(job)

	def score(item):
		(media, _), e = item
		weight = 1.0
		if media == 'tv' and e['cast'] and not e['crew'] and e['eps'] and e['eps'] < 3:
			weight = 0.1
		if acting and not e['cast']:
			weight *= 0.5
		elif not acting and not e['crew']:
			weight *= 0.5
		return e['votes'] * weight

	return [((media, tmdb_id), {'chars': e['chars'][:1], 'jobs': e['jobs'], 'eps': e['eps'] if media == 'tv' and e['cast'] else 0})
	        for (media, tmdb_id), e in sorted(found.items(), key=score, reverse=True)[:KNOWN_FOR]]


def role(credit):
	"""'as Tony Stark  ·  Director  ·  12 episodes', in the interface language."""
	parts = [t('as %s') % c for c in credit.get('chars') or []] + [t(j) for j in credit.get('jobs') or []]
	eps = credit.get('eps') or 0
	if eps:
		parts.append(t('1 episode') if eps == 1 else t('%d episodes') % eps)
	return '  ·  '.join(parts)


def known_for(profile, person_id, d):
	def fetch():
		from lumen import refresh
		chosen = picks(d)
		f = refresh.fetcher()
		metas = f.details_many([key for key, _ in chosen])
		refresh.store().write_meta(f.meta)
		items = []
		for (_, credit), m in zip(chosen, metas):
			if m:
				item = _item(m)
				item['credit'] = credit
				items.append(item)
		return items
	return cached(profile, lang.key('person_items_%s' % person_id, titled=True), ITEMS_TTL, fetch)


def page(profile, person_id):
	"""action=person: the person page's details on the Home window, and the titles they are known for as
	[(url, ListItem, folder)] (plugin.listitem's cards, with their role and the person they belong to)."""
	home = xbmcgui.Window(10000)
	d = _details(profile, person_id)
	items = known_for(profile, person_id, d)
	if home.getProperty('lumen.person.id') == str(person_id):  # still this person's page
		if d.get('name'):
			home.setProperty('lumen.person.name', d['name'])
		home.setProperty('lumen.person.photo', IMG + PHOTO + d['profile_path'] if d.get('profile_path') else '')
		home.setProperty('lumen.person.meta', meta(d))
		home.setProperty('lumen.person.bio', (d.get('biography') or '').strip())
		home.setProperty('lumen.person.fanart', next((i['art']['fanart'] for i in items if i['art'].get('fanart')), ''))
	from lumen import plugin
	out = []
	for item in items:
		url, li, folder = plugin.listitem(item)
		li.setProperty('role', role(item.get('credit') or {}))
		li.setProperty('owner', str(person_id))  # the skin shows only this person's cards (nav.py waits for them)
		out.append((url, li, folder))
	return out
