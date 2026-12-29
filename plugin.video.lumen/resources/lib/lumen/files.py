"""Your files of a title: what is in each one, which one plays when there are several, and the extras next to a movie.

A title can be there more than once (versions()): a 4K and a 1080p one, a theatrical and an extended cut. They come from Kodi's library, which
has them as separate titles or, since Kodi 21, as versions of one; from what you identified (identify.py); and from Lumen's downloads. Play
takes the one you chose last; else the download; else the one with the best picture. The pages of a movie and an episode say what that one is
(lumen.movie.file, lumen.ep.file: "4K  ·  Dolby Vision  ·  Dolby Atmos 7.1  ·  English, Spanish  ·  58.3 GB"), and have a button when there are
more (.versions) and one for the movie's extras (.extras).

What is in a file is read from its first megabyte (probe.py), as soon as the page is open, in a thread of its own (follow()): the disk may have to
wake up. It is kept with the file's size and date, so the next time it is there at once. What that can't tell comes from Kodi, which knows a file it
has played, and from the file's name.

Extras are the videos that Plex, Jellyfin and Kodi take for such: in a folder next to the movie (Extras, Trailers, Deleted Scenes...), or named
after what they are (Heat (1995)-trailer.mkv).

  action=versions   which one to play: media movie | episode, tmdb_id, season, episode. It is the one that plays from then on
  action=extras     which extra to play: tmdb_id

files.db, in the profile: file (path, stamp, facts); choice (title, path): the one you chose; beside (title, found): a movie's extras, as last seen
"""
import collections
import json
import os
import re
import sqlite3
import threading

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, curtain, identify, library, paths, probe, sublang
from lumen.lang import t

FILE = os.path.join(paths.PROFILE, 'files.db')
TABLES = 'file (path TEXT PRIMARY KEY, stamp TEXT, facts TEXT)', 'choice (title TEXT PRIMARY KEY, path TEXT)', 'beside (title TEXT PRIMARY KEY, found TEXT)'
WAIT = 4  # seconds a plugin call waits for what is in the files; the service has the time (scores.py)
SOON = 5  # seconds the list of versions waits for what isn't known yet
GAP = '  ·  '
READS = '.mkv', '.webm', '.mp4', '.m4v', '.mov'  # what probe.py can look into
SUBS = '.srt', '.ass', '.ssa', '.sub', '.vtt', '.smi'
EDITIONS = (('Extended', r'extended'), ('Director\'s Cut', r'director\W?s[\W_]*cut'), ('Theatrical', r'theatrical'), ('Final Cut', r'final[\W_]cut'),
            ('Unrated', r'unrated'), ('Uncut', r'uncut'), ('Remastered', r'remaster(?:ed)?'), ('IMAX', r'imax'), ('Special Edition', r'special[\W_]edition'),
            ('Ultimate Edition', r'ultimate[\W_](?:edition|cut)'), ('Collector\'s Edition', r'collector\W?s[\W_]edition'), ('Criterion', r'criterion'))
EDITIONS = tuple((name, re.compile(r'(?:^|[\W_])%s(?=$|[\W_])' % words, re.I)) for name, words in EDITIONS)
NAMED = re.compile(r'\{edition-([^}]+)\}', re.I)  # as Plex has it
# The sound's format by its codec, in both containers' and Kodi's words; the best first, as sourcelist.AUDIO names them
SOUND = (('Dolby Atmos', 'truehd_atmos eac3_ddp_atmos'), ('DTS:X', 'dtshd_ma_x dtshd_ma_x_imax'), ('Dolby TrueHD', 'a_truehd truehd mlpa'), ('DTS-HD MA', 'dtshd_ma dtsl'),
         ('DTS-HD', 'dtshd_hra dtsh dtse'), ('FLAC', 'a_flac flac'), ('PCM', 'a_pcm pcm lpcm sowt twos in24 alac a_alac'), ('Dolby Digital+', 'a_eac3 ec-3 eac3'),
         ('DTS', 'a_dts dtsc dca dts'), ('Dolby Digital', 'a_ac3 ac-3 ac3'), ('AAC', 'a_aac mp4a aac'), ('Opus', 'a_opus opus'), ('Vorbis', 'a_vorbis vorbis'), ('MP3', 'a_mpeg/l3 mp3'))
SOUND = tuple((name, tuple(codecs.split())) for name, codecs in SOUND)
RANK = {name: n for n, (name, _) in enumerate(SOUND)}
HDR = {'dolbyvision': 'Dolby Vision', 'hdr10': 'HDR10', 'hdr10plus': 'HDR10+', 'hlg': 'HLG'}  # Kodi's words
# What an extra is, by its folder's name or the end of its own
KINDS = (('Trailer', 'trailer trailers'), ('Deleted scene', 'deleted deletedscene deletedscenes'), ('Behind the scenes', 'behindthescenes makingof'), ('Interview', 'interview interviews'),
         ('Featurette', 'featurette featurettes'), ('Scene', 'scene scenes clip clips'), ('Short', 'short shorts'), ('Extra', 'extra extras other others bonus'))
KIND = {word: name for name, words in KINDS for word in words.split()}
MOST = 60  # extras of a movie
dialog = xbmcgui.Dialog()

# path; number: Kodi's of the title (below 0: identify.py's; 0: a download); name: what Kodi calls this version; main: its library plays this one of a movie;
# resume: {position, total} of a version that isn't, as Kodi's calls have it for the others; job: the download's id
Version = collections.namedtuple('Version', 'path number name main resume job')


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] files: %s' % msg, level)


def _ask(question, values=(), many=False):
	"""One question of files.db, or something to write there. None when it can't be had."""
	for again in (True, False):
		con = None
		try:
			os.makedirs(paths.PROFILE, exist_ok=True)
			con = sqlite3.connect(FILE, timeout=5)
			with con:
				for table in TABLES:
					con.execute('CREATE TABLE IF NOT EXISTS ' + table)
				return (con.executemany if many else con.execute)(question, values).fetchall()
		except sqlite3.DatabaseError as e:
			log('%s' % e, xbmc.LOGWARNING)
			if type(e) is not sqlite3.DatabaseError or not again:  # busy, no space...
				return None
			con.close()  # not a database (any more)
			con = None
			try:
				os.remove(FILE)
			except OSError:
				return None
		finally:
			if con:
				con.close()


def key(media, tmdb, season=None, episode=None):
	return 'movie:%s' % tmdb if media == 'movie' else 'episode:%s:%s:%s' % (tmdb, int(season or 0), int(episode or 0))


# --- Which files there are ------------------------------------------------------------------------------------------------

def _of_kodi(numbers):
	"""{movie: [(path, what Kodi calls it, whether it is the main one, its resume point)]} from Kodi's database, and {movie: [(path, name)]} of the extras it
	took in. No call tells. {} where there is no way to ask, or before Kodi 21."""
	out, extras = {}, {}
	try:
		con = identify.database()
	except (LookupError, sqlite3.Error):
		return out, extras
	try:
		for number, path, name, called, of, kind, main, at, total in con.execute(
				'SELECT v.idMedia, p.strPath, f.strFilename, k.name, v.itemType != ' + identify.A_VERSION + ', v.idType, v.idFile = m.idFile, b.timeInSeconds, b.totalTimeInSeconds '
				'FROM videoversion v '
				"JOIN movie m ON m.idMovie = v.idMedia JOIN files f ON f.idFile = v.idFile JOIN path p ON p.idPath = f.idPath LEFT JOIN videoversiontype k ON k.id = v.idType "
				"LEFT JOIN bookmark b ON b.idFile = v.idFile AND b.type = 1 WHERE v.media_type = 'movie' AND v.idMedia IN (%s) ORDER BY 7 DESC, v.idFile" % ','.join('?' * len(numbers)), numbers):
			path = identify.whole(path, name)
			if of:
				extras.setdefault(number, []).append((path, called or ''))
			else:
				out.setdefault(number, []).append((path, '' if kind == identify.STANDARD else called or '', bool(main), {'position': at, 'total': total or 0} if at else {}))
	except sqlite3.Error as e:  # Kodi 20 has no versions
		log('no versions: %s' % e, xbmc.LOGDEBUG)
	finally:
		con.close()
	return out, extras


def versions(media, tmdb, season=None, episode=None):
	"""[Version] of a title, the one that plays first."""
	from lumen import downloads
	numbers = library.copies(media, tmdb, season, episode)
	kodis = _of_kodi([number for number in numbers if number > 0])[0] if media == 'movie' and any(number > 0 for number in numbers) else {}
	found = []
	for number in numbers:
		if number in kodis:
			found += [Version(path, number, name, main, resume, '') for path, name, main, resume in kodis[number]]
		else:
			path = library._about(media, number).get('file')
			if path:
				found.append(Version(path, number, '', True, {}, ''))
	state, job = downloads.state_of(downloads.index(), media, tmdb, season, episode)
	if state == 'done':
		found.append(Version(downloads.local_path(job), 0, '', True, {}, job['id']))
	out, there = [], set()
	for version in sorted(found, key=lambda version: bool(identify.beside(version.path))):  # an extra only when there is nothing else
		at = identify._key(version.path)
		if at not in there and not (out and identify.beside(version.path)):
			there.add(at)
			out.append(version)
	if len(out) < 2:
		return out
	mine, known = chosen(media, tmdb, season, episode), _known([version.path for version in out])
	return sorted(out, key=lambda version: (version.path != mine, not version.job, -_lines(known.get(version.path) or _by_name(version.path)), not version.main))


def chosen(media, tmdb, season=None, episode=None):
	"""The path of the one you chose, or ''."""
	got = _ask('SELECT path FROM choice WHERE title = ?', (key(media, tmdb, season, episode),))
	return got[0][0] if got else ''


def instead(job):
	"""You chose one of Kodi's library over this download: it plays."""
	of = job['media'], job['tmdb_id'], job.get('season'), job.get('episode')
	return bool(chosen(*of)) and not versions(*of)[0].job


# --- What is in one -------------------------------------------------------------------------------------------------------

def _known(some):
	"""{path: its facts} of those that were read before."""
	got = _ask('SELECT path, facts FROM file WHERE path IN (%s)' % ','.join('?' * len(some)), list(some)) or []
	return {path: json.loads(facts) for path, facts in got}


def _parts(path):
	return path[8:].split(' , ') if path.startswith('stack://') else [path]


def _stamp(path):
	"""(size, when it changed) of a file, of all its parts; None when it isn't there."""
	size = when = 0
	for part in _parts(path):
		try:
			stat = xbmcvfs.Stat(part)
			size, when = size + stat.st_size(), max(when, stat.st_mtime())
		except Exception:
			return None
	return (size, when) if size or when else None


def _names(path):
	"""A file's name and its folder's, without the kind of file: ('Heat (1995) 2160p', 'Heat (1995)'). A disc's folders are left out."""
	parts = [part for part in re.split(r'[\\/]', _parts(path)[0]) if part and part.lower() not in identify.DISCS]
	if parts and parts[-1].lower() in {name.lower() for name in identify.DISCS.values()}:
		parts = parts[:-1] + ['']
	return os.path.splitext(parts[-1])[0] if parts else '', parts[-2] if len(parts) > 1 else ''


def _by_name(path):
	"""What a file's name says is in it, as _look has it."""
	from lumen import sourcelist
	low = re.sub(r'[._\s]+', '.', ' '.join(reversed(_names(path))).lower())
	words = set(re.findall('[a-z0-9]+', low))
	lines = next((lines for lines, some in ((2160, {'2160p', '4k', 'uhd', '2160'}), (1080, {'1080p', '1080i', '1080'}), (720, {'720p', '720'}), (576, {'576p', '576i'}), (480, {'480p', '480i'}))
	              if words & some), 0)
	vision, hdr = sourcelist._says(sourcelist.VISION, set(), words, low), sourcelist._says(sourcelist.HDR, set(), words, low)
	return {'lines': lines, 'hdr': vision or hdr, 'sound': sourcelist._says(sourcelist.AUDIO, set(), words, low), 'channels': sourcelist._channels(set(), low)}


def _lines(facts):
	"""How fine its picture is, as it is called: 2160, 1080... by the width too, as wide films have fewer lines; 0: unknown."""
	width, height = facts.get('width') or 0, facts.get('height') or 0
	if not width and not height:
		return facts.get('lines') or 0
	return next((lines for lines, wide, high in ((4320, 7000, 4000), (2160, 3200, 1700), (1440, 2300, 1300), (1080, 1700, 900), (720, 1100, 650)) if width >= wide or height >= high), height)


def _of_streams(streams):
	"""Kodi's stream details of a file it has played, as _look has it."""
	video, audio = (streams.get('video') or [{}])[0], streams.get('audio') or []
	return {'width': video.get('width') or 0, 'height': video.get('height') or 0, 'hdr': HDR.get((video.get('hdrtype') or '').lower(), ''), 'seconds': video.get('duration') or 0,
	        'aud': [['', track.get('language') or '', '', track.get('channels') or 0, _sound(track.get('codec') or '')] for track in audio],
	        'subs': [['', track.get('language') or '', '', 0] for track in streams.get('subtitle') or []]}


def _sound(codec, name='', atmos=False):
	low = codec.lower()
	kind = next((kind for kind, codecs in SOUND if low in codecs), '') or next((kind for kind, codecs in SOUND if low.startswith(codecs)), '')
	if kind in ('Dolby TrueHD', 'Dolby Digital+') and (atmos or re.search(r'\batmos\b', name, re.I)):
		return 'Dolby Atmos'
	if kind == 'DTS':  # its extensions are only in the sound itself, and in what people write
		return 'DTS:X' if re.search(r'dts[-:. ]?x\b', name, re.I) else 'DTS-HD MA' if re.search(r'dts-?(?:hd)?[ .]?ma\b|master audio', name, re.I) else kind
	return kind


def _look(version, media):
	"""Read what is in a file: {width, height, hdr, seconds, size, aud: [[tag, language, name, channels, format]], subs: [[tag, language, name, forced]]}, None
	when it can't be reached. The subtitles next to it count as its own."""
	stamp = _stamp(version.path)
	if not stamp and not library._reached(version.path):
		return None
	stamp = stamp or (0, 0)
	first, facts = _parts(version.path)[0], {}
	kind = os.path.splitext(first)[1].lower()
	if kind in READS:
		try:
			more = {}
			tracks = probe.tracks(first, more=more)
			picture = next((track for track in tracks if track['type'] == 1), {})
			vision = any(track.get('hdr') == 'Dolby Vision' for track in tracks)  # it can be in a second track
			facts = {'width': picture.get('width') or 0, 'height': picture.get('height') or 0, 'hdr': 'Dolby Vision' if vision else picture.get('hdr') or '', 'seconds': round(more.get('seconds') or 0),
			         'aud': [[track['ietf'], track['lang'], track['name'], track['channels'], _sound(track['codec'], track['name'], track.get('atmos') or more.get('atmos'))]
			                 for track in tracks if track['type'] == 2][:probe.AUDIO_KEPT],
			         'subs': [[track['ietf'], track['lang'], track['name'], int(probe.is_forced(track))] for track in tracks if track['type'] == 17][:probe.SUBS_KEPT]}
		except Exception as e:  # not what its name says, or cut short
			log('%s: %s' % (os.path.basename(first), e))
	kodi = _of_streams(library._about(media, version.number, 'streamdetails').get('streamdetails') or {}) if version.number > 0 and version.main else {}
	for name, value in kodi.items():  # it played it: it knows a sound's extensions, and files that can't be looked into
		facts[name] = facts.get(name) or value
	for mine, its in zip(facts.get('aud') or (), kodi.get('aud') or ()):
		if RANK.get(its[4], 99) < RANK.get(mine[4], 99):
			mine[4] = its[4]
	named = _by_name(version.path)
	if not facts.get('width'):
		facts['lines'] = named['lines']
	facts['hdr'] = facts.get('hdr') or named['hdr']
	if facts['hdr'] == 'HDR10' and named['hdr'] in ('Dolby Vision', 'HDR10+'):  # more than the header has
		facts['hdr'] = named['hdr']
	best = _best(facts)
	if named['sound'] in ('Dolby Atmos', 'DTS:X', 'DTS-HD MA') and best and best[4] in {'Dolby Atmos': ('Dolby TrueHD', 'Dolby Digital+')}.get(named['sound'], ('DTS',)):
		best[4] = named['sound']
	elif not facts.get('aud') and named['sound']:
		facts['sound'] = ' '.join(filter(None, (named['sound'], named['channels'])))
	facts['size'], facts['beside'] = stamp[0], _subtitles_of(first)
	_ask('INSERT OR REPLACE INTO file VALUES (?, ?, ?)', (version.path, json.dumps(stamp), json.dumps(facts)))
	return facts


def _best(facts):
	"""The best sound of a file, its commentaries aside; None without any."""
	return min((track for track in facts.get('aud') or () if not probe.COMMENTARY.search(track[2])), key=lambda track: (RANK.get(track[4], 99), -track[3]), default=None)


def _subtitles_of(path):
	"""[[tag, name, forced]] of the subtitle files next to a video: Heat (1995).es.srt, Heat (1995).Latino (SubDL).es.srt."""
	folder, stem = path[:-len(identify._tail(path))], os.path.splitext(identify._tail(path))[0]
	try:
		names = xbmcvfs.listdir(folder)[1]
	except Exception:
		return []
	out = []
	for name in names:
		base, kind = os.path.splitext(name)
		if kind.lower() in SUBS and base.startswith(stem):
			said = [word for word in base[len(stem):].split('.') if word]
			forced = any(word.lower() == 'forced' for word in said)
			said = [word for word in said if word.lower() not in ('forced', 'default', 'sdh', 'hi', 'cc')]
			out.append([said[-1] if said else '', ' '.join(said), int(forced)])
	return out


def facts_of(version, media, fresh=True):
	"""What is in a file, read again when it has changed (fresh), else as it was last time; {} when nobody knows."""
	known = _ask('SELECT stamp, facts FROM file WHERE path = ?', (version.path,))
	if known and (not fresh or json.dumps(_stamp(version.path)) == known[0][0] and _subtitles_of(_parts(version.path)[0]) == json.loads(known[0][1]).get('beside')):
		return json.loads(known[0][1])
	return (fresh and _look(version, media)) or (json.loads(known[0][1]) if known else {})


# --- How it is said -------------------------------------------------------------------------------------------------------

def size(some):
	"""58.3 GB, 740 MB."""
	return '%.1f GB' % (some / 1073741824) if some >= 1073741824 else '%d MB' % max(1, round(some / 1048576)) if some else ''


def _picture(facts):
	lines = _lines(facts)
	return {4320: '8K', 2160: '4K'}.get(lines) or ('%dp' % lines if lines > 650 or lines in (480, 576) else 'SD' if lines else '')


def _heard(facts):
	"""'Dolby Atmos 7.1', and 'English, Spanish'."""
	best = _best(facts)
	sound = ' '.join(filter(None, (best[4], probe.CHANNELS.get(best[3])))) if best else facts.get('sound') or ''
	names = []
	for tag, language, name, *_ in facts.get('aud') or ():
		if not probe.COMMENTARY.search(name) and (tag or language not in ('', 'und', 'unk', 'mis', 'zxx', 'mul')):
			name = t(probe.lang_name({'ietf': tag, 'lang': language}))
			if name not in names:
				names.append(name)
	return sound, probe._short_list(names, 3) if len(names) != 4 else ', '.join(names)


def _subtitled(facts):
	"""'Subtitles in Spanish': which of the languages you look for (sublang.py) it has subtitles in, inside or next to it."""
	tracks = (facts.get('subs') or []) + [[tag, '', name, forced] for tag, name, forced in facts.get('beside') or ()]
	names = []
	for lg in sublang.look_langs() if tracks else ():
		found = probe.look(tracks, lg)
		if found['state'] == 'yes':  # which Spanish it is only when the file says so
			names.append(probe._name(lg) if sublang.kind_word('unknown', lg) in found['kinds'] else probe._named(lg, found))
	return t('Subtitles in %s') % ', '.join(names) if names else ''


def _edition(version):
	"""'Extended', 'Director's Cut': as Kodi calls it, else as its name says after the year."""
	if version.name:
		return version.name
	for name in _names(version.path):
		said = NAMED.search(name)
		if said:
			return said.group(1).strip()
		years = list(identify.YEAR.finditer(name))
		for edition, words in EDITIONS if years else ():
			if words.search(name, years[-1].end()):
				return t(edition)
	return ''


def length(seconds):
	return t('%d h %d min') % (seconds // 3600, seconds % 3600 // 60) if seconds >= 3600 else t('%d min') % round(seconds / 60) if seconds else ''


def line(version, facts):
	"""Everything about one, for the page."""
	return GAP.join(filter(None, (_edition(version), _picture(facts), facts.get('hdr'), *_heard(facts), _subtitled(facts), size(facts.get('size') or 0))))


def said(media, tmdb, season=None, episode=None, some=None):
	"""{file, versions, instead, extras} of a title's page, as far as they are known without going to the disk."""
	some = versions(media, tmdb, season, episode) if some is None else some
	out = {'file': '', 'versions': '', 'instead': ''}
	if media == 'movie':
		out['extras'] = ''
	if some:
		out['instead'] = '1' if not some[0].job and any(version.job for version in some) else ''  # one of yours plays, though it is downloaded too
		out['file'] = line(some[0], facts_of(some[0], media, fresh=False))
		out['versions'] = t('%d versions') % len(some) if len(some) > 1 else ''
		if media == 'movie':
			got = _ask('SELECT found FROM beside WHERE title = ?', (key(media, tmdb),))
			out['extras'] = _counted(json.loads(got[0][0]) if got else ())
	return out


def trailer(tmdb):
	"""The trailer next to a movie, as last seen; '' if there is none."""
	got = _ask('SELECT found FROM beside WHERE title = ?', (key('movie', tmdb),))
	return next((path for path, _, kind in json.loads(got[0][0]) if kind == 'Trailer'), '') if got else ''


def _counted(extras_):
	return '' if not extras_ else t('1 extra') if len(extras_) == 1 else t('%d extras') % len(extras_)


def follow(media, tmdb, season=None, episode=None, some=()):
	"""Read what is in a title's files, in a thread of its own, and say so on its page, if that is still the one that is open. some: versions(). The
	thread, or None: there is nothing to read."""
	if not some:
		return None
	thread = threading.Thread(target=_follow, args=((media, tmdb, season, episode), list(some)), name='lumen-files', daemon=True)
	thread.start()
	return thread


def wait(thread):
	if thread and not config.service:
		thread.join(WAIT)


def _follow(title, some):
	try:
		facts_of(some[0], title[0])
		if len(some) == 1 or some[0].job or some[0].path == chosen(*title):  # else which one plays isn't sure yet
			_say(title)
		for version in some[1:]:
			facts_of(version, title[0])
		if len(some) > 1:
			_say(title)
		if title[0] == 'movie':
			found, known = json.dumps(_beside(some)), _ask('SELECT found FROM beside WHERE title = ?', (key(*title),))
			if [(found,)] != known and (known or found != '[]'):
				_ask('INSERT OR REPLACE INTO beside VALUES (?, ?)', (key(*title), found))
			_say(title)
	except Exception as e:
		log('%s: %s' % (key(*title), e), xbmc.LOGWARNING)


def _say(title):
	"""On the title's page."""
	media, tmdb, season, episode = title
	home, prefix = xbmcgui.Window(10000), 'lumen.movie.' if media == 'movie' else 'lumen.ep.'
	values = said(*title)
	if home.getProperty(prefix + ('id' if media == 'movie' else 'key')) == (str(tmdb) if media == 'movie' else '%s_%s_%s' % (tmdb, season, episode)):
		for name, value in values.items():
			if home.getProperty(prefix + name) != value:
				home.setProperty(prefix + name, value)


# --- Which one plays ------------------------------------------------------------------------------------------------------

def _title(params):
	media = 'movie' if params.get('media') == 'movie' else 'episode'
	return (media, params.get('tmdb_id'), None, None) if media == 'movie' else (media, params.get('tmdb_id'), params.get('season'), params.get('episode'))


def choose(params):
	"""action=versions: say which one to play, and play it."""
	from lumen import downloads
	title = _title(params)
	some = versions(*title)
	if not some:
		return
	facts = _all_of(some, title[0])
	rows = []
	for version, its in zip(some, facts):
		sound, languages = _heard(its)
		head = GAP.join(filter(None, (_edition(version), _picture(its), its.get('hdr')))) or _names(version.path)[0] or identify._tail(version.path)
		more = GAP.join(filter(None, (t('Downloaded') if version.job else '', sound, languages, size(its.get('size') or 0), length(its.get('seconds') or 0), _subtitled(its))))
		rows.append(identify._row(head, more or identify._tail(version.path), 'DefaultVideo.png'))
	at = dialog.select(t('Which version?'), rows, useDetails=True, preselect=0) if len(rows) > 1 else 0
	if at < 0:
		return
	if len(rows) > 1:
		_ask('INSERT OR REPLACE INTO choice VALUES (?, ?)', (key(*title), some[at].path))
		_say(title)
	curtain.of_page(title[0])
	xbmc.executebuiltin('Dialog.Close(1155%s)' % (',true' if config.skin_bool('lumen_lite') else ''))  # the episode's page, which stayed open under the question
	if some[at].job:
		downloads.play({'id': some[at].job})
	else:
		library.play(dict(zip(('media', 'tmdb_id', 'season', 'episode'), title)))


def _all_of(some, media):
	"""What is in each of them, waiting a little for those that weren't read yet."""
	facts = [facts_of(version, media, fresh=False) for version in some]
	if not all(facts):
		def read(at):
			facts[at] = facts_of(some[at], media)
		threads = [threading.Thread(target=read, args=(at,), daemon=True) for at, its in enumerate(facts) if not its]
		with identify._Busy():
			for thread in threads:
				thread.start()
			for thread in threads:
				thread.join(SOON)
	return [its or dict(_by_name(version.path)) for version, its in zip(some, facts)]


# --- The extras -----------------------------------------------------------------------------------------------------------

def _kind(words):
	"""What an extra is, by a folder's name or the end of its own."""
	return KIND.get(re.sub(r'[\W_]+', '', words).lower(), '')


def _beside(some):
	"""[[path, name, kind]] of a movie's extras, whichever of its versions they are next to."""
	numbers = [version.number for version in some if version.number > 0]
	found = {}
	for version in some:
		for path, name, kind in _in_folder(_parts(version.path)[0], [_parts(other.path)[0] for other in some]):
			found.setdefault(identify._key(path), [path, name, kind])
	for extras_ in _of_kodi(numbers)[1].values() if numbers else ():
		for path, called in extras_:
			found.setdefault(identify._key(path), [path, called or _tidy(_names(path)[0]), 'Extra'])
	order = [name for name, _ in KINDS]
	return sorted(found.values(), key=lambda extra: (order.index(extra[2]), extra[1].casefold()))[:MOST]


def _in_folder(path, all_of_it):
	"""The extras next to a movie's file. The folder has to be that movie's own, for what doesn't carry its name."""
	parts = re.split(r'(?<=[\\/])', path)
	if len(parts) > 1 and parts[-2][:-1].lower() in identify.DISCS:  # a disc: next to its folder
		parts = parts[:-1]
	folder, line = ''.join(parts[:-1]), '\\' if '\\' in path and '/' not in path else '/'
	stem = os.path.splitext(parts[-1])[0]
	inside, files = identify._list(folder)
	videos = [name for name in files if os.path.splitext(name)[1].lower() in identify.VIDEO and not name.startswith('.')]
	mine = {identify._key(one) for one in all_of_it}
	own = all(identify._key(folder + name) in mine or identify.NOT_ONE.search(os.path.splitext(name)[0]) for name in videos)
	for name in videos:
		base = os.path.splitext(name)[0]
		ends = identify.NOT_ONE.search(base)
		if ends and identify._key(folder + name) not in mine and (own or base.startswith(stem)):
			kind = _kind(re.sub(r'\d+$', '', ends.group().strip(' -_.')))
			if kind:  # a sample is none
				left = base[:ends.start()]
				left = left[len(stem):] if left.startswith(stem) else left
				yield folder + name, _tidy(left) or t(kind), kind
	if not own:
		return
	for name in inside:
		kind = _kind(name)
		if kind:
			yield from _all_in(folder + name + line, kind, line)


def _all_in(folder, kind, line, deep=2):
	inside, files = identify._list(folder)
	for name in files:
		base, sort = os.path.splitext(name)
		if sort.lower() in identify.VIDEO and not name.startswith('.'):
			ends = identify.NOT_ONE.search(base)
			its = _kind(re.sub(r'\d+$', '', ends.group().strip(' -_.'))) if ends else ''
			yield folder + name, _tidy(base[:ends.start()] if its else base) or t(its or kind), its if its and kind == 'Extra' else kind
	for name in inside if deep else ():
		yield from _all_in(folder + name + line, _kind(name) or kind, line, deep - 1)


def _tidy(name):
	"""A file's name as a title: 'the_kitchen.deleted' without its dots and lines."""
	name = re.sub(r'\s+', ' ', re.sub(r'[._]+', ' ', name)).strip(' -')
	return name[:1].upper() + name[1:]


def extras(params):
	"""action=extras: choose one of a movie's extras, and play it."""
	title = 'movie', params.get('tmdb_id'), None, None
	some = versions(*title)
	with identify._Busy():
		found = _beside(some) if some else []
	if not found:
		_ask('DELETE FROM beside WHERE title = ?', (key(*title),))
		_say(title)
		dialog.notification('Lumen', t('The extras aren\'t there any more'), xbmcgui.NOTIFICATION_WARNING, 3000)
		return
	rows = [identify._row(name, GAP.join(filter(None, (t(kind) if t(kind) != name else '', size((_stamp(path) or (0, 0))[0])))), 'DefaultVideo.png') for path, name, kind in found]
	at = dialog.select(t('Extras'), rows, useDetails=True)
	if at >= 0:
		path, name, _ = found[at]
		row = xbmcgui.ListItem(name, offscreen=True)
		row.getVideoInfoTag().setTitle(name)  # no more than that: it isn't the movie
		xbmcgui.Window(10000).clearProperty('lumen.dl.mode')
		curtain.of_page('movie', name)
		curtain.way_clear()
		xbmc.Player().play(path, row)
