"""On the info page, look inside: when a title's info page opens, POV searches for it out of sight and Lumen checks the top sources
of the list (sourcelist.precheck, through the POV patch on play_source), so by the time you press Play the list
already says what they have inside (subtitles, audio languages), and the automatic pick knows it.

The page: a movie's (Custom_1154_LumenMovie.xml, action=cast), an episode's (Custom_1155_LumenEpisode.xml,
action=episode_cast), a show's (Custom_1150_LumenShow.xml, action=seasons: the episode its Play button offers).
Up Next does the same for the next episode while the current one plays (upnext.prepare).
Not while a video plays, not for a downloaded title, not again for the same title within AGAIN seconds.
The line under the page's Play button says how it goes (status(), show(): Window(Home).Property(lumen.ahead.label)):
"Finding sources…", "18 sources · looking inside 2 of 6…", "18 sources · looked inside 6: 3 with Spanish subtitles".
Settings: Sources > Find sources ahead (lumen_precheck_off: the search), Look inside ahead (checkgate.ahead_top:
nothing, the top 3 to 10; also nothing with Check built-in subtitles and Check audio tracks off); off as well with Sources > Check built-in subtitles and
Check audio tracks off (lumen_srcsubs_off, lumen_srcaudio_off), when the list looks inside no file.
"""
import json
import time

import xbmc
import xbmcgui

from lumen import config

ASKED = 'lumen.ahead'  # Home window property: {title key: time} of the searches started lately
AGAIN = 30 * 60
LABELS = 'lumen.ahead.labels'  # Home window property: {title key: [time, state, line]} (state: finding, looking, done)
SHOWN_KEY, SHOWN = 'lumen.ahead.key', 'lumen.ahead.label'  # the title whose page is open; its line (the skin shows it)
FINDING_MAX = 150  # seconds: a "Finding sources…" older than this is a search that never reported back


def _labels(home):
	try:
		labels = json.loads(home.getProperty(LABELS) or '{}')
	except ValueError:
		return {}
	now = time.time()
	return {k: v for k, v in labels.items() if now - v[0] < AGAIN}


def _line(entry):
	if not entry or (entry[1] == 'finding' and time.time() - entry[0] > FINDING_MAX):
		return ''
	return entry[2]


def status(key, state, line):
	"""The checks ahead of a title got this far; shown under Play if its page is the one open. Any process."""
	home = xbmcgui.Window(10000)
	labels = _labels(home)
	labels[key] = [time.time(), state, line]
	home.setProperty(LABELS, json.dumps(labels))
	if home.getProperty(SHOWN_KEY) == key:
		home.setProperty(SHOWN, line)


def done_line(key):
	"""The finished line for a title checked ahead lately, or ''."""
	entry = _labels(xbmcgui.Window(10000)).get(key)
	return entry[2] if entry and entry[1] == 'done' else ''


def show(key):
	"""A title's page opened: show its line, if its checks ahead have one."""
	home = xbmcgui.Window(10000)
	home.setProperty(SHOWN_KEY, key or '')
	home.setProperty(SHOWN, _line(_labels(home).get(key)) if key else '')


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] ahead: %s' % msg, level)


def enabled():
	"""Lumen settings > Sources > Find sources ahead (lumen_precheck_off), not in Lite mode."""
	return not config.skin_bool('lumen_precheck_off') and not config.lite() \
		and config.lumen_skin() and \
		xbmc.getCondVisibility('System.AddonIsEnabled(plugin.video.pov)')


def request(media, tmdb, season=None, episode=None):
	"""A title's page opened: start POV's search out of sight (it returns at once)."""
	try:
		_request(media, tmdb, season, episode)
	except Exception as e:
		log('not started: %s' % e, xbmc.LOGWARNING)


def _request(media, tmdb, season, episode):
	from lumen import downloads, fallback
	if not tmdb or (media == 'episode' and not (season and episode)):
		show('')
		return
	key = fallback.title_key({'media': media, 'tmdb': tmdb, 'season': season, 'episode': episode})
	show(key if enabled() else '')
	if not enabled() or xbmc.Player().isPlayingVideo():
		return
	if downloads.state_of(downloads.index(), media, tmdb, season, episode)[0] == 'done':
		show('')  # downloaded: played from the file (its subtitle line has the spot)
		return
	home = xbmcgui.Window(10000)
	from lumen import sourcelist
	if done_line(key) and key in sourcelist.prechecked():  # looked inside lately (also by Up Next): no new search
		return
	try:
		asked = json.loads(home.getProperty(ASKED) or '{}')
	except ValueError:
		asked = {}
	now = time.time()
	asked = {k: v for k, v in asked.items() if now - v < AGAIN}
	if key in asked:
		return
	asked[key] = now
	home.setProperty(ASKED, json.dumps(asked))
	from lumen.upnext import _pov
	params = {'mode': 'play_media', 'mediatype': media, 'tmdb_id': tmdb, 'background': 'true'}
	if media == 'episode':
		params.update(season=int(season), episode=int(episode))
	log('searching %s out of sight' % key)
	from lumen.lang import t
	status(key, 'finding', t('Finding sources…'))
	xbmc.executebuiltin('RunPlugin(%s)' % _pov(**params))
