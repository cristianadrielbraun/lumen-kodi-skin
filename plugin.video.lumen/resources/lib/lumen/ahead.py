"""Check sources ahead: when a title's page opens, POV searches for it out of sight and Lumen checks the top sources
of the list (sourcelist.precheck, through the POV patch on play_source), so by the time you press Play the list
already says what they have inside (subtitles, audio languages), and the automatic pick knows it.

The page: a movie's (Custom_1154_LumenMovie.xml, action=cast), an episode's (Custom_1155_LumenEpisode.xml,
action=episode_cast), a show's (Custom_1150_LumenShow.xml, action=seasons: the episode its Play button offers).
Up Next does the same for the next episode while the current one plays (upnext.prepare).
Not while a video plays, not for a downloaded title, not again for the same title within AGAIN seconds.
Setting: Sources > Check sources ahead (lumen_precheck_off); off as well with Sources > Check built-in subtitles and
Check audio tracks off (lumen_srcsubs_off, lumen_srcaudio_off), when the list looks inside no file.
"""
import json
import time

import xbmc
import xbmcgui

from lumen import config

ASKED = 'lumen.ahead'  # Home window property: {title key: time} of the searches started lately
AGAIN = 30 * 60


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] ahead: %s' % msg, level)


def enabled():
	return not config.skin_bool('lumen_precheck_off') and not (config.skin_bool('lumen_srcsubs_off') and config.skin_bool('lumen_srcaudio_off')) \
		and not config.lite() \
		and config.lumen_skin() and \
		xbmc.getCondVisibility('System.AddonIsEnabled(plugin.video.pov)')


def request(media, tmdb, season=None, episode=None):
	"""A title's page opened: start POV's search out of sight (it returns at once)."""
	try:
		_request(media, tmdb, season, episode)
	except Exception as e:
		log('not started: %s' % e, xbmc.LOGWARNING)


def _request(media, tmdb, season, episode):
	if not tmdb or not enabled() or xbmc.Player().isPlayingVideo():
		return
	from lumen import downloads, fallback
	if media == 'episode' and not (season and episode):
		return
	if downloads.state_of(downloads.index(), media, tmdb, season, episode)[0] == 'done':
		return  # downloaded: played from the file
	key = fallback.title_key({'media': media, 'tmdb': tmdb, 'season': season, 'episode': episode})
	home = xbmcgui.Window(10000)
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
	xbmc.executebuiltin('RunPlugin(%s)' % _pov(**params))
