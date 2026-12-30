"""Screenshots every window and dialog of skin.lumen in a throwaway local Kodi, and builds contact sheets.

Run: python3 tools/window_shots.py --out DIR [--only NAME,NAME...] [--group GROUP] [--settle SECONDS]

It makes a fresh Kodi profile under DIR/kodi (HOME for this Kodi only; your own Kodi profile is never touched), copies
skin.lumen into it without its plugin.video.lumen requirement (not installed locally), adds two small helper add-ons
(script.lumen.shots runs builtins and Python in Kodi; plugin.video.lumenshots lists a few films and episodes and plays
a generated test clip) and generated test media (silent), starts Xvfb and Kodi, opens each window by Kodi's window name
(ActivateWindow, or the Python dialog that shows it, with a test item where one is needed), screenshots it, and stops
Kodi and Xvfb when it ends, also on errors and Ctrl-C.

Output in DIR: shots/NN_name.png, shots.json (what each shot showed: Kodi's window, the XML file Kodi loaded, whether
it opened), contact_1.jpg, contact_2.jpg... (30 shots each). Window names are Kodi's (xbmc/input/WindowTranslator.cpp);
the XML files are whatever Kodi reports loading (Window(...).Property(xmlfile)).

Locally the rows of Home and Lumen's own pages stay empty: plugin.video.lumen fills them, and it is not installed here.
Live TV runs on pvr.iptvsimple when it is installed (Fedora: kodi-pvr-iptvsimple): eight TV and three radio channels
whose streams are the test clip, a guide around now, and four media entries shown as recordings; the
'live tv' group plays the first channel. Game windows open without a game only as far as Kodi lets them. Kodi 22
crashes opening peripherals here: it is left out; after any crash Kodi is started again.
"""
import argparse
import glob
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SKIN = os.path.join(ROOT, 'skin.lumen')
KODI = shutil.which('kodi') or '/usr/bin/kodi'
# Library views (MyVideoNav: 50 list, 51 poster, 52 wide; build_media.py), each tried on the films list.
SHEET = 30  # shots per contact sheet
VIEWS = (50, 51, 52)

# --- Shots ---------------------------------------------------------------------------------------------------------
# (name, window to wait for and report, steps). Steps: ('b', builtin) via the helper script, ('py', code) run in Kodi by
# the helper (its names: see HELPER), ('rpc', method, params), ('sleep', seconds). Groups run in order; each shot starts
# from its group's base (Home, the paused test clip, the playing test song, the slideshow).

def b(s):
	return ('b', s)


def py(s):
	return ('py', s)


def win(name, window=None):
	return (name, window or name, [b('ActivateWindow(%s)' % (window or name))])


LUMEN = b('SetProperty(lumen.settings,general,home)')  # Lumen's settings page shows the tabs of one poster (tools/build_settings.py)
SHOTS = {
	'windows': [
		win('home'),
		win('settings'),
		*[win(n) for n in ('systemsettings', 'servicesettings', 'playersettings', 'mediasettings', 'interfacesettings',
		                   'pvrsettings', 'gamesettings')],
		('skinsettings', 'skinsettings', [LUMEN, b('ActivateWindow(skinsettings)')]),
		('skinsettings (rows)', 'skinsettings', [LUMEN, b('ActivateWindow(skinsettings)'), ('sleep', 1.5), b('Action(down)')]),
		('skinsettings (switch)', 'skinsettings', [LUMEN, b('ActivateWindow(skinsettings)'), ('sleep', 1.5), b('Action(right)'),
		                                           ('sleep', 0.4), b('Action(right)'), ('sleep', 0.4), b('Action(down)'),
		                                           ('sleep', 0.4), b('Action(down)')]),
		win('profiles'),
		win('systeminfo'),
		win('screencalibration'),
		win('eventlog'),
		win('filemanager'),
		win('programs'),
		('favouritesbrowser', 'favouritesbrowser', [b('ActivateWindow(favouritesbrowser)'), ('sleep', 1.5), py('xbmc.log("[shots] favourites: " + "|".join(xbmc.getInfoLabel("Container(50).%s" % k) for k in ("NumItems", "ListItem.Label", "ListItem.Icon", "ListItem.Label2")), xbmc.LOGINFO)')]),
		win('addonbrowser'),
		('addoninformation', 'addoninformation', [
			b('ActivateWindow(addonbrowser,addons://user/xbmc.python.pluginsource/,return)'), ('sleep', 2),
			py('skip_parent()'), b('Action(info)')]),
		('addonsettings', 'addonsettings', [b('Addon.OpenSettings(plugin.video.lumenshots)')]),
		win('videos'),
		('videos (library root)', 'videos', [b('ActivateWindow(videos,library://video/,return)')]),
		('videos (films, plugin)', 'videos', [b('ActivateWindow(videos,plugin://plugin.video.lumenshots/?list=movies,return)')]),
		('videos (episodes, plugin)', 'videos', [b('ActivateWindow(videos,plugin://plugin.video.lumenshots/?list=episodes,return)')]),
		*[('view %d (films)' % v, 'videos', [b('ActivateWindow(videos,plugin://plugin.video.lumenshots/?list=movies,return)'),
		                                     ('sleep', 1.5), b('Container.SetViewMode(%d)' % v)]) for v in VIEWS],
		('view 50 (films, a film)', 'videos', [b('ActivateWindow(videos,plugin://plugin.video.lumenshots/?list=movies,return)'),
		                                       ('sleep', 1.5), b('Container.SetViewMode(50)'), b('Action(down)'), ('sleep', 1)]),
		('view 52 (episodes)', 'videos', [b('ActivateWindow(videos,plugin://plugin.video.lumenshots/?list=episodes,return)'),
		                                  ('sleep', 1.5), b('Container.SetViewMode(52)')]),
		('videos (options)', 'videos', [b('ActivateWindow(videos,plugin://plugin.video.lumenshots/?list=movies,return)'),
		                                ('sleep', 1.5), b('Container.SetViewMode(51)'), b('SetFocus(9000)')]),
		win('videoplaylist'),
		win('music'),
		('music (albums)', 'music', [b('ActivateWindow(music,plugin://plugin.video.lumenshots/?list=albums,return)'),
		                             ('sleep', 1.5), b('Container.SetViewMode(50)'), b('Action(down)')]),
		('music (albums, icons)', 'music', [b('ActivateWindow(music,plugin://plugin.video.lumenshots/?list=albums,return)'),
		                                    ('sleep', 1.5), b('Container.SetViewMode(53)')]),
		('music (songs)', 'music', [b('ActivateWindow(music,plugin://plugin.video.lumenshots/?list=songs,return)'),
		                            ('sleep', 1.5), b('Container.SetViewMode(50)'), b('Action(down)')]),
		win('musicplaylist'),
		win('musicplaylisteditor'),
		('pictures', 'pictures', [py('xbmc.executebuiltin("ActivateWindow(pictures,%s/,return)" % PICS)')]),
		win('games'),
		win('gamecontrollers'),
		*[win(n) for n in ('tvchannels', 'tvguide', 'tvrecordings', 'tvtimers', 'tvtimerrules', 'tvsearch', 'tvproviders',
		                   'radiochannels', 'radioguide', 'radiorecordings', 'radiotimers', 'radiotimerrules',
		                   'radiosearch', 'radioproviders')],
		win('pvrgroupmanager'),
		('pvrguideinfo (guide)', 'pvrguideinfo', [b('ActivateWindow(tvguide)'), ('sleep', 2), b('Action(info)')]),
		# the recordings are in folders (their channels' groups): into the first, then its first recording
		('pvrrecordinginfo (recording)', 'pvrrecordinginfo', [b('ActivateWindow(tvrecordings)'), ('sleep', 2), b('Action(select)'),
		                                                      ('sleep', 1.5), b('Action(down)'), b('Action(info)')]),
		# from the search window's 'New search...', so Kodi fills the dialog
		('pvrguidesearch (new search)', 'pvrguidesearch', [b('ActivateWindow(tvsearch)'), ('sleep', 2), b('Action(select)')]),
		('pvrguidecontrols (guide)', 'pvrguidecontrols', [b('ActivateWindow(tvguide)'), ('sleep', 2), b('ActivateWindow(pvrguidecontrols)')]),
		win('gameosd'),
		*[win(n) for n in ('pvrguidecontrols', 'pvrchannelguide', 'pvrosdchannels', 'pvrchannelmanager', 'pvrguidesearch', 'pvrguideinfo', 'pvrrecordinginfo', 'pvrradiordsinfo',
		                   'pvrtimersetting')],
		# Dialogs
		('yesnodialog', 'yesnodialog', [py('xbmcgui.Dialog().yesno("Remove this source?", "The files stay on the disk. '
		                                   'Only Kodi forgets the folder.")')]),
		('okdialog', 'okdialog', [py('xbmcgui.Dialog().ok("Couldn\'t connect", "The server didn\'t answer. Check that '
		                             'it is on and try again.")')]),
		('progressdialog', 'progressdialog', [py('progress()')]),
		('extendedprogressdialog', 'extendedprogressdialog', [py('progress_bg()')]),
		('selectdialog', 'selectdialog', [py('xbmcgui.Dialog().select("Choose a source", ["1080p WEB-DL", "720p HDTV", '
		                                     '"2160p HDR", "480p DVD", "1080p BluRay"])')]),
		('selectdialog (details)', 'selectdialog', [py('xbmcgui.Dialog().select("Choose a film", film_items(), '
		                                               'useDetails=True)')]),
		('selectdialog (multi)', 'selectdialog', [py('xbmcgui.Dialog().multiselect("Choose genres", ["Drama", "Comedy", '
		                                             '"Thriller", "Documentary"], preselect=[0, 2])')]),
		# the gear menu's variant (plugin.video.lumen manager.main_menu): Home's lumen.menu property, an icon per row
		('selectdialog (gear menu)', 'selectdialog', [py('gear_menu()')]),
		('contextmenu', 'contextmenu', [b('ClearProperty(lumen.menu,10000)'), py('xbmcgui.Dialog().contextmenu(["Play", "Resume from 12:04", "Add to My '
		                                   'List", "Information", "Mark as watched"])')]),
		('virtualkeyboard', 'virtualkeyboard', [py('xbmcgui.Dialog().input("Search films and series", "slow ho")')]),
		# navigation: from the last key of the long row down to shorter rows (expect the focus on ' and then on the
		# cursor-left key of the bottom row)
		('virtualkeyboard (down to a shorter row)', 'virtualkeyboard',
		 [py('xbmcgui.Dialog().input("Search films and series", "slow ho")'), ('sleep', 1.5)] + [b('Action(right)')] * 12
		 + [b('Action(down)')]),
		('virtualkeyboard (down to the bottom row)', 'virtualkeyboard',
		 [py('xbmcgui.Dialog().input("Search films and series", "slow ho")'), ('sleep', 1.5)] + [b('Action(right)')] * 12
		 + [b('Action(down)')] * 3),
		('numericinput', 'numericinput', [py('xbmcgui.Dialog().numeric(0, "Enter the PIN")')]),
		('numericinput (time)', 'numericinput', [py('xbmcgui.Dialog().numeric(2, "Go to time", "01:12")')]),
		('notification', 'notification', [py('xbmcgui.Dialog().notification("Download finished", "Slow Horses S03E01", '
		                                     'xbmcgui.NOTIFICATION_INFO, 4000)')]),
		('textviewer', 'textviewer', [py('xbmcgui.Dialog().textviewer("Changelog", LOREM)')]),
		('filebrowser', 'filebrowser', [py('xbmcgui.Dialog().browse(0, "Choose a folder", "files")')]),
		('dialogcolorpicker', 'dialogcolorpicker', [py('xbmcgui.Dialog().colorpicker("Choose a colour", "FF2A6BF2")')]),
		('busydialognocancel', 'busydialognocancel', [b('ActivateWindow(busydialognocancel)')]),
		('busydialog', 'busydialog', [b('ActivateWindow(busydialog)')]),
		win('shutdownmenu'),
		win('mediasource'),
		('volumebar', 'volumebar', [b('Action(volumedown)'), ('sleep', 0.3), b('Action(volumeup)')]),
		('movieinformation', 'movieinformation', [py('xbmcgui.Dialog().info(film_items()[0])')]),
		('movieinformation (episode)', 'movieinformation', [py('xbmcgui.Dialog().info(episode_items()[0])')]),
		win('managevideoversions'),
		win('managevideoextras'),
		win('smartplaylisteditor'),
		win('smartplaylistrule'),
		win('mediafilter'),
		win('contentsettings'),
		win('libexportsettings'),
		win('profilesettings'),
		win('locksettings'),
		('custom 1102', '1102', [b('SetProperty(lumen.text.title,The Quiet Harbour,home)'),
		                         b('SetProperty(lumen.text,' + 'A quiet story about people who keep a harbour running through a long winter. ' * 12 + ',home)'),
		                         b('ActivateWindow(1102)')]),
		*[win('custom %d' % i, str(i)) for i in (1104, 1109, 1150, 1151, 1153, 1154, 1155, 1157)],
		# the card menu, with what a card's click and plugin.video.lumen (action=card_state) would set: a movie part
		# watched in Continue Watching, not downloaded; an episode downloaded with subtitles missing
		('custom 1156 (movie)', '1156', [b('SetProperty(%s,home)' % kv) for kv in (
			'lumen.card.media,movie', 'lumen.card.key,movie_1_', 'lumen.card.loaded,movie_1_', 'lumen.card.cw,1',
			'lumen.card.percent,42', 'lumen.card.dl,', 'lumen.movie.id,1', 'lumen.movie.title,The Quiet Harbour',
			'lumen.movie.verb,Resume', 'lumen.movie.percent,42', 'lumen.movie.inlist,', 'lumen.movie.watched,',
			'lumen.movie.dl_state,', 'lumen.dl.enabled,1')] + [b('ActivateWindow(1156)')]),
		('custom 1156 (episode)', '1156', [b('SetProperty(%s,home)' % kv) for kv in (
			'lumen.card.media,episode', 'lumen.card.key,episode_2_1_3', 'lumen.card.loaded,episode_2_1_3', 'lumen.card.cw,',
			'lumen.card.percent,', 'lumen.card.dl,done', 'lumen.show.id,2', 'lumen.show.title,Slow Harbour',
			'lumen.ep.code,S1 · E3', 'lumen.ep.season,1', 'lumen.ep.number,3', 'lumen.ep.verb,Play', 'lumen.show.inlist,1',
			'lumen.ep.watched,1', 'lumen.ep.dl_state,done', 'lumen.ep.subs_state,none', 'lumen.dl.enabled,1')]
		 + [b('ActivateWindow(1156)')]),
		*[('script %s' % x, x, [py('script_window("%s")' % x)]) for x in
		  ('script-lumen-sources.xml', 'script-lumen-sources-unfold.xml', 'script-lumen-sources-shelves.xml', 'script-lumen-sources-one.xml', 'script-lumen-subtitles.xml', 'script-lumen-skip.xml', 'script-lumen-upnext.xml',
		   'progress_media.xml')],
		win('loginscreen'),
	],
	'video player': [
		('fullscreenvideo (paused)', 'fullscreenvideo', []),
		('videoosd', 'videoosd', [b('Action(osd)')]),
		('fullscreeninfo', 'fullscreeninfo', [b('Action(info)')]),
		('seekbar', 'seekbar', [b('Action(stepforward)')]),
		# the small player, as over Kodi's menus: the video goes on behind Home
		('playercontrols', 'playercontrols', [b('ActivateWindow(home)'), ('sleep', 1), b('ActivateWindow(playercontrols)')]),
		('playerprocessinfo', 'playerprocessinfo', [b('Action(playerprocessinfo)')]),
		win('osdvideosettings'),
		win('osdaudiosettings'),
		win('osdsubtitlesettings'),
		win('osdcmssettings'),
		win('videobookmarks'),
		# one bookmark in the test profile (Create bookmark: control 2)
		('videobookmarks (one)', 'videobookmarks', [b('ActivateWindow(videobookmarks)'), ('sleep', 1), b('SendClick(2)'),
		                                            ('sleep', 1.5), b('SetFocus(11)')]),
		win('subtitlesearch'),
		('sliderdialog', 'sliderdialog', [b('Action(audiodelay)')]),
		('volumebar (playing)', 'volumebar', [b('Action(volumedown)'), ('sleep', 0.3), b('Action(volumeup)')]),
		win('custom 1109', '1109'),
		('videoosd (seek)', 'videoosd', [b('Action(osd)'), ('sleep', 0.5), b('Action(up)')]),
		# the big dot on the bar's own dot, mid-way and near the end
		*[('videoosd (seek %s)' % w, 'videoosd', [b('Seek(%d)' % t), ('sleep', 1.5), b('Action(osd)'), ('sleep', 0.5), b('Action(up)')])
		  for w, t in (('middle', 140), ('end', 120))],
		('videoosd (subtitles list)', 'videoosd', [b('Action(osd)'), ('sleep', 0.5), b('Action(right)'), b('Action(right)'),
		                                           b('Action(right)'), b('Action(right)'), ('sleep', 0.5)]),
		# the OSD's settings menu, as VideoOSD and GameOSD open it
		*[('custom 1101 (%s)' % c, '1101', [b('SetProperty(lumen.menu,%s,home)' % c), b('ActivateWindow(1101)')])
		  for c in ('osd', '3d')],
		('custom 1101 (games)', '1101', [b('SetProperty(lumen.menu,games,home)'), b('ActivateWindow(1101)')]),
	],
	'music player': [
		win('visualisation'),
		('musicosd', 'musicosd', [b('ActivateWindow(visualisation)'), ('sleep', 1), b('Action(osd)')]),
		('visualisation (info)', 'visualisation', [b('ActivateWindow(visualisation)'), ('sleep', 1), b('Action(info)')]),
		# Kodi shows a song's page (songinformation, DialogMusicInfo.xml) for an item that is not in the library
		('songinformation', 'songinformation', [py('xbmcgui.Dialog().info(album_item())')]),
	],
	'live tv': [
		('fullscreenvideo (live tv)', 'fullscreenvideo', []),
		('videoosd (live tv)', 'videoosd', [b('Action(osd)')]),
		win('pvrosdchannels'),
		win('pvrchannelguide'),
		('pvrguideinfo (from the channel guide)', 'pvrguideinfo', [b('ActivateWindow(pvrchannelguide)'), ('sleep', 1.5),
		                                                          b('Action(info)')]),
		('seekbar (live tv)', 'seekbar', [b('Action(info)')]),
	],
	'pictures': [
		('slideshow', 'slideshow', []),
		('pictureinfo', 'pictureinfo', [b('Action(info)')]),
	],
}

# --- Helper add-ons, written into the test profile ----------------------------------------------------------------

SCRIPT_ADDON = '''<?xml version="1.0" encoding="UTF-8"?>
<addon id="script.lumen.shots" name="Lumen shots" version="1.0.0" provider-name="test">
	<requires><import addon="xbmc.python" version="3.0.1"/></requires>
	<extension point="xbmc.python.script" library="default.py"/>
	<extension point="xbmc.addon.metadata"><summary lang="en_GB">Runs window_shots.py steps</summary><platform>all</platform></extension>
</addon>
'''

HELPER = r'''import sys, json, xbmc, xbmcgui, xbmcaddon
MEDIA = %(media)r
PICS = MEDIA + '/pics'
LOREM = ('Lumen 0.3.0\n\n- Works on Kodi 22.\n- A font set for more languages.\n- Lumen\'s own artwork.\n\n' +
         'Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore '
         'magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo '
         'consequat.\n\n') * 6
FILMS = [('The Quiet Harbour', 2021, 'Drama', 7.4), ('Paper Moons', 2019, 'Comedy', 6.8), ('North of Nowhere', 2023, 'Thriller', 7.1),
         ('Glass Orchard', 2018, 'Drama', 7.9), ('Night Ferry', 2022, 'Mystery', 6.5), ('The Long Field', 2020, 'Documentary', 8.1)]


def art(i):
	return {'poster': '%%s/poster%%d.png' %% (MEDIA, i %% 3), 'fanart': '%%s/fanart%%d.png' %% (MEDIA, i %% 3),
	        'thumb': '%%s/thumb%%d.png' %% (MEDIA, i %% 3), 'landscape': '%%s/thumb%%d.png' %% (MEDIA, i %% 3),
	        'clearlogo': MEDIA + '/logo.png', 'icon': '%%s/poster%%d.png' %% (MEDIA, i %% 3)}


def gear_menu():
	"""The gear menu as plugin.video.lumen shows it: Home's lumen.menu property, an icon on each row, one row dimmed."""
	xbmcgui.Window(10000).setProperty('lumen.menu', 'gear')
	items = []
	for label, icon in (('Refresh lists', 'refresh'), ('Sync watch history', 'upload'), ('Performance', 'gauge'),
	                    ('Lumen settings', 'sun'), ('Settings', 'gear'), ('Reload Lumen', 'reload'), ('Exit Kodi', 'exit')):
		li = xbmcgui.ListItem(label)
		li.setProperty('lumen.icon', 'lumen/menu_%%s.png' %% icon)
		items.append(li)
	items[1].setProperty('lumen.dim', '1')
	xbmcgui.Dialog().select('Lumen', items)


def film_items():
	out = []
	for i, (title, year, genre, rating) in enumerate(FILMS):
		li = xbmcgui.ListItem(title, '%%d' %% year)
		tag = li.getVideoInfoTag()
		tag.setMediaType('movie'); tag.setTitle(title); tag.setYear(year); tag.setGenres([genre]); tag.setRating(rating)
		tag.setDuration(6000 + i * 420); tag.setMpaa('PG-13'); tag.setDirectors(['A. Director'])
		tag.setPlot('A quiet story about people who keep a harbour running through a long winter, told in short scenes. ' * 3)
		tag.setTagLine('Some places keep you.')
		li.setArt(art(i))
		out.append(li)
	return out


def episode_items():
	out = []
	for i in range(6):
		title = ['Strange Games', 'Hello Goodbye', 'Negotiating with Tigers', 'Uneasy Lies', 'Footprints', 'Tall Tales'][i]
		li = xbmcgui.ListItem(title, 'S03E%%02d' %% (i + 1))
		tag = li.getVideoInfoTag()
		tag.setMediaType('episode'); tag.setTitle(title); tag.setTvShowTitle('Night Ferry'); tag.setSeason(3)
		tag.setEpisode(i + 1); tag.setYear(2023); tag.setDuration(2700); tag.setFirstAired('2023-11-%%02d' %% (i + 1))
		tag.setPlot('The crew finds a reason to stay one more night, and the town finds a reason to let them. ' * 2)
		li.setArt(art(i))
		out.append(li)
	return out


ALBUMS = (('Low Tide', 2020), ('Harbour Nights', 2018), ('Glass and Salt', 2021), ('North Wind', 2016),
          ('Paper Boats', 2022), ('The Long Field', 2019))


def album_items():
	out = []
	for i, (title, year) in enumerate(ALBUMS):
		li = xbmcgui.ListItem(title, 'The Harbour Lights')
		tag = li.getMusicInfoTag()
		tag.setMediaType('album'); tag.setAlbum(title); tag.setArtist('The Harbour Lights'); tag.setYear(year)
		tag.setGenres(['Ambient'])
		li.setProperty('Album_Description', 'Ten slow songs recorded in one week by the sea. ' * 3)
		li.setArt({'thumb': '%%s/cover%%d.png' %% (MEDIA, i %% 3), 'fanart': '%%s/fanart%%d.png' %% (MEDIA, i %% 3)})
		out.append(li)
	return out


def song_items():
	out = []
	for i, title in enumerate(('Low Tide', 'Harbour Lights', 'Salt Glass', 'North Wind', 'Paper Boats', 'Slow Ferry',
	                           'Night Shift', 'The Long Field')):
		li = xbmcgui.ListItem(title)
		tag = li.getMusicInfoTag()
		tag.setMediaType('song'); tag.setTitle(title); tag.setAlbum('Low Tide'); tag.setArtist('The Harbour Lights')
		tag.setTrack(i + 1); tag.setDuration(180 + i * 17); tag.setYear(2020); tag.setGenres(['Ambient'])
		li.setArt({'thumb': MEDIA + '/cover0.png', 'fanart': MEDIA + '/fanart0.png'})
		out.append(li)
	return out


def album_item():
	li = xbmcgui.ListItem('Low Tide')
	tag = li.getMusicInfoTag()
	tag.setMediaType('album'); tag.setAlbum('Low Tide'); tag.setArtist('The Harbour Lights'); tag.setYear(2020)
	tag.setGenres(['Ambient']); tag.setComment('Ten slow songs recorded in one week by the sea.')
	li.setArt({'thumb': MEDIA + '/poster1.png', 'fanart': MEDIA + '/fanart1.png'})
	return li


def hold(window, seconds=40):
	"""Keep this script (and the dialog it owns) alive until the window closes."""
	m = xbmc.Monitor()
	for _ in range(30):
		if xbmc.getCondVisibility('Window.IsVisible(%%s)' %% window) or m.waitForAbort(0.1):
			break
	end = seconds * 10
	while end > 0 and xbmc.getCondVisibility('Window.IsVisible(%%s)' %% window) and not m.waitForAbort(0.1):
		end -= 1


def progress():
	p = xbmcgui.DialogProgress()
	p.create('Scanning sources', 'Checking 14 of 38 sources...')
	p.update(37, 'Checking 14 of 38 sources...[CR]Found 6 so far')
	hold('progressdialog')
	p.close()


def progress_bg():
	p = xbmcgui.DialogProgressBG()
	p.create('Downloading', 'Slow Horses S03E01')
	p.update(58, 'Downloading', 'Slow Horses S03E01 - 1.2 GB of 2.1 GB')
	hold('extendedprogressdialog', 5)  # Dialog.Close(all) leaves it: end it before the next shots
	p.close()


def skip_parent():
	if xbmc.getInfoLabel('ListItem.Label') == '..':
		xbmc.executebuiltin('Action(down)')
		xbmc.sleep(400)


def script_window(xml):
	w = xbmcgui.WindowXMLDialog(xml, xbmcaddon.Addon().getAddonInfo('path'), 'Default', '1080i')
	w.show()
	hold(xml)
	w.close()


if __name__ == '__main__':  # the test plugin imports this file for its items
	if sys.argv[1] == 'builtin':
		xbmc.executebuiltin(sys.argv[2])
	else:
		exec(sys.argv[2])
'''

PLUGIN_ADDON = '''<?xml version="1.0" encoding="UTF-8"?>
<addon id="plugin.video.lumenshots" name="Lumen test items" version="1.0.0" provider-name="test">
	<requires><import addon="xbmc.python" version="3.0.1"/><import addon="script.lumen.shots" version="1.0.0"/></requires>
	<extension point="xbmc.python.pluginsource" library="default.py"><provides>video audio</provides></extension>
	<extension point="xbmc.addon.metadata"><summary lang="en_GB">Test items for window_shots.py</summary><platform>all</platform></extension>
</addon>
'''

PLUGIN = r'''import sys, urllib.parse, xbmcgui, xbmcplugin
sys.path.insert(0, %(helper_dir)r)
handle = int(sys.argv[1])
p = dict(urllib.parse.parse_qsl(sys.argv[2][1:]))
import importlib.util
spec = importlib.util.spec_from_file_location('shots_items', %(items)r)
items = importlib.util.module_from_spec(spec); spec.loader.exec_module(items)
if p.get('play'):
	li = items.episode_items()[0]
	li.setPath(items.MEDIA + '/clip.mp4')
	xbmcplugin.setResolvedUrl(handle, True, li)
elif p.get('list') in ('albums', 'songs'):
	xbmcplugin.setContent(handle, p['list'])
	for li in (items.album_items() if p['list'] == 'albums' else items.song_items()):
		xbmcplugin.addDirectoryItem(handle, items.MEDIA + '/song.mp3', li, False)
	xbmcplugin.endOfDirectory(handle)
elif p.get('list') in ('movies', 'episodes'):
	xbmcplugin.setContent(handle, p['list'])
	lis = items.film_items() if p['list'] == 'movies' else items.episode_items()
	for li in lis:
		li.setProperty('IsPlayable', 'true')
		xbmcplugin.addDirectoryItem(handle, 'plugin://plugin.video.lumenshots/?play=1', li, False)
	xbmcplugin.endOfDirectory(handle)
else:
	for name in ('movies', 'episodes'):
		xbmcplugin.addDirectoryItem(handle, 'plugin://plugin.video.lumenshots/?list=' + name, xbmcgui.ListItem(name.title()), True)
	xbmcplugin.endOfDirectory(handle)
'''

PLUGIN_SETTINGS = '''<?xml version="1.0" encoding="utf-8" standalone="yes"?>
<settings>
	<category label="General">
		<setting label="Rows" type="lsep"/>
		<setting id="rows" type="bool" label="Show the rows on Home" default="true"/>
		<setting id="count" type="slider" label="Items per row" default="20" range="5,5,40" option="int"/>
		<setting id="quality" type="select" label="Preferred quality" values="2160p|1080p|720p" default="1080p"/>
		<setting id="name" type="text" label="Profile name" default="Living room"/>
		<setting label="Accounts" type="lsep"/>
		<setting id="mdblist" type="text" label="MDBList key" default="" option="hidden"/>
		<setting id="trakt" type="action" label="Connect Trakt" action=""/>
	</category>
	<category label="Player">
		<setting id="skip" type="bool" label="Skip intros" default="false"/>
	</category>
</settings>
'''

GUISETTINGS = '''<settings version="2">
	<setting id="lookandfeel.skin">%(skin)s</setting>
	<setting id="services.webserver">true</setting>
	<setting id="services.webserverport">%(port)d</setting>
	<setting id="services.webserverauthentication">false</setting>
	<setting id="general.addonupdates">2</setting>
	<setting id="general.addonnotifications">false</setting>
	<setting id="screensaver.mode"></setting>
	<setting id="lookandfeel.soundskin"></setting>
	<setting id="musicplayer.visualisation">visualization.spectrum</setting>
</settings>
'''

# Live TV: IPTV Simple (system package kodi-pvr-iptvsimple) on a generated channel list and guide (make_tv). Written as
# the add-on's pre-instance settings, which it moves into its first instance when it starts.
IPTV_SETTINGS = '''<settings version="2">
	<setting id="m3uPathType">0</setting>
	<setting id="m3uPath">%(m3u)s</setting>
	<setting id="epgPathType">0</setting>
	<setting id="epgPath">%(epg)s</setting>
	<setting id="logoPathType">0</setting>
	<setting id="logoPath">%(logos)s/</setting>
	<setting id="mediaEnabled">true</setting>
	<setting id="mediaVODAsRecordings">true</setting>
</settings>
'''
TV_CHANNELS = (('Harbour One', 'News'), ('Northline', 'News'), ('Glass TV', 'Films'), ('Paper Moon', 'Films'),
               ('Long Field', 'Documentaries'), ('Night Ferry', 'Kids'), ('Quiet Coast', 'Documentaries'),
               ('Low Tide', 'Sport'))
RADIO_CHANNELS = ('Tideline FM', 'Harbour Radio', 'Coast Jazz')
SHOWS = (('Morning Harbour', 'News'), ('The Long Field', 'Documentary'), ('Glass Orchard', 'Movie / Drama'),
         ('Night Ferry', 'Children'), ('Coastal Weather', 'News'), ('Paper Moons', 'Movie / Drama'),
         ('Tide Tables', 'Sports'), ('North of Nowhere', 'Documentary'), ('Late Edition', 'News'),
         ('Quiet Hours', 'Music'))
RECORDINGS = (('The Long Field', 'Documentaries'), ('Glass Orchard', 'Films'), ('Night Ferry', 'Kids'),
              ('Morning Harbour', 'News'))


# --- Kodi control -----------------------------------------------------------------------------------------------

class Kodi:
	def __init__(self, work, port, display):
		self.work, self.port, self.display = work, port, display
		self.home = os.path.join(work, 'home')
		self.procs = []

	def rpc(self, method, params=None, timeout=15):
		body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}).encode()
		req = urllib.request.Request('http://127.0.0.1:%d/jsonrpc' % self.port, body, {'Content-Type': 'application/json'})
		with urllib.request.urlopen(req, timeout=timeout) as r:
			out = json.loads(r.read())
		if 'error' in out:
			raise RuntimeError('%s: %s' % (method, out['error']))
		return out['result']

	def up(self):
		try:
			self.rpc('JSONRPC.Ping', timeout=2)
			return True
		except Exception:
			return False

	def start_x(self):
		x = subprocess.Popen(['Xvfb', ':%d' % self.display, '-screen', '0', '1920x1080x24', '-nolisten', 'tcp'],
		                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
		self.procs.append(x)
		for _ in range(50):
			if os.path.exists('/tmp/.X11-unix/X%d' % self.display):
				return
			time.sleep(0.1)
		raise RuntimeError('Xvfb did not start')

	def start(self):
		k = self.launch()
		for _ in range(90):
			if self.up():
				return
			if k.poll() is not None:
				raise RuntimeError('Kodi exited early; see %s/kodi.out' % self.work)
			time.sleep(1)
		raise RuntimeError('Kodi did not answer on port %d' % self.port)

	def launch(self):
		# Xvfb has no GPU: Mesa's llvmpipe draws every frame on the CPU, one thread per core by default. Four threads and
		# a low priority keep the test Kodi from crowding out the rest of the machine.
		env = dict(os.environ, HOME=self.home, DISPLAY=':%d' % self.display, LP_NUM_THREADS='4')
		env.pop('WAYLAND_DISPLAY', None)
		log = open(os.path.join(self.work, 'kodi.out'), 'ab')
		k = subprocess.Popen([KODI, '--windowing=x11', '-fs'], env=env, stdout=log, stderr=log, start_new_session=True,
		                     preexec_fn=lambda: os.nice(10))
		self.procs.append(k)
		return k

	def mine(self):
		"""Kodi processes running with this test profile's HOME (never any other Kodi)."""
		out = []
		for p in glob.glob('/proc/[0-9]*'):
			try:
				env = open(p + '/environ', 'rb').read().split(b'\0')
				comm = open(p + '/comm').read().strip()
			except OSError:
				continue
			if ('HOME=' + self.home).encode() in env and comm.startswith('kodi'):
				out.append(int(p.rsplit('/', 1)[1]))
		return out

	def stop_kodi(self):
		try:
			self.rpc('Application.Quit', timeout=3)
		except Exception:
			pass
		for _ in range(15):
			if not self.mine():
				break
			time.sleep(1)
		for k in [p for p in self.procs if p.args[0] == KODI]:
			try:
				os.killpg(k.pid, signal.SIGKILL)
			except OSError:
				pass
			k.wait()
			self.procs.remove(k)
		for pid in self.mine():
			try:
				os.kill(pid, signal.SIGKILL)
			except OSError:
				pass

	def stop(self):
		self.stop_kodi()
		for p in self.procs:
			try:
				os.killpg(p.pid, signal.SIGTERM)
				p.wait(5)
			except Exception:
				try:
					os.killpg(p.pid, signal.SIGKILL)
				except OSError:
					pass
		self.procs = []

	# In-Kodi helpers
	def run(self, mode, arg):
		self.rpc('Addons.ExecuteAddon', {'addonid': 'script.lumen.shots', 'params': [mode, arg], 'wait': False})

	def builtin(self, s):
		self.run('builtin', s)

	def bools(self, *conds):
		return self.rpc('XBMC.GetInfoBooleans', {'booleans': list(conds)})

	def labels(self, *labels):
		return self.rpc('XBMC.GetInfoLabels', {'labels': list(labels)})

	def wait_for(self, cond, timeout):
		end = time.time() + timeout
		while time.time() < end:
			if self.bools(cond).get(cond):
				return True
			time.sleep(0.2)
		return False

	def screenshot(self, path):
		subprocess.run(['import', '-display', ':%d' % self.display, '-window', 'root', path], check=True,
		               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def free_display():
	for d in range(99, 200):
		if not os.path.exists('/tmp/.X%d-lock' % d) and not os.path.exists('/tmp/.X11-unix/X%d' % d):
			return d
	raise RuntimeError('no free X display')


def free_port(start):
	for port in range(start, start + 100):
		with socket.socket() as s:
			if s.connect_ex(('127.0.0.1', port)) != 0:
				return port
	raise RuntimeError('no free port')


# --- Setup ---------------------------------------------------------------------------------------------------------

def make_media(media):
	os.makedirs(os.path.join(media, 'pics'), exist_ok=True)
	q = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
	if not os.path.exists(os.path.join(media, 'clip.mp4')):
		subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=1280x720:rate=24:duration=300',
		                '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', '-t', '300', '-c:v', 'libx264', '-preset',
		                'ultrafast', '-crf', '35', '-c:a', 'aac', '-b:a', '64k', os.path.join(media, 'clip.mp4')], **q)
	if not os.path.exists(os.path.join(media, 'song.mp3')):
		subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-t', '240', '-c:a', 'libmp3lame',
		                '-b:a', '96k', '-metadata', 'title=Low Tide', '-metadata', 'artist=The Harbour Lights',
		                '-metadata', 'album=Low Tide', '-metadata', 'date=2020', '-metadata', 'track=1',
		                os.path.join(media, 'song.mp3')], **q)
	colours = (('#1d3557', '#457b9d'), ('#3d2c4e', '#c06c84'), ('#1b4332', '#95d5b2'))
	for i, (a, c) in enumerate(colours):
		for name, size, text in (('poster', '600x900', 'Poster %d' % (i + 1)), ('fanart', '1920x1080', 'Fanart %d' % (i + 1)),
		                         ('thumb', '960x540', 'Still %d' % (i + 1))):
			out = os.path.join(media, '%s%d.png' % (name, i))
			if not os.path.exists(out):
				subprocess.run(['magick', '-size', size, 'gradient:%s-%s' % (a, c), '-gravity', 'center', '-fill',
				                '#ffffff80', '-pointsize', str(int(size.split('x')[1]) // 12), '-annotate', '0', text,
				                out], **q)
		cover = os.path.join(media, 'cover%d.png' % i)
		if not os.path.exists(cover):
			subprocess.run(['magick', '-size', '600x600', 'gradient:%s-%s' % (a, c), '-gravity', 'center', '-fill',
			                '#ffffff80', '-pointsize', '60', '-annotate', '0', 'Cover %d' % (i + 1), cover], **q)
		pic = os.path.join(media, 'pics', 'picture%d.jpg' % (i + 1))
		if not os.path.exists(pic):
			subprocess.run(['magick', '-size', '1920x1280', 'plasma:%s-%s' % (a, c), '-seed', str(i), pic], **q)
	logo = os.path.join(media, 'logo.png')
	if not os.path.exists(logo):
		subprocess.run(['magick', '-size', '800x310', 'xc:none', '-gravity', 'center', '-fill', 'white', '-pointsize',
		                '110', '-annotate', '0', 'NIGHT FERRY', logo], **q)


def make_tv(media):
	"""Channel list, logos, recordings (media entries) and a guide from three hours ago to a day ahead."""
	import datetime
	q = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
	logos = os.path.join(media, 'logos')
	os.makedirs(logos, exist_ok=True)
	tints = ('#457b9d', '#c06c84', '#95d5b2', '#e9c46a', '#8d99ae')
	clip = os.path.join(media, 'clip.mp4')
	m3u = ['#EXTM3U']
	names = [(n, g, False) for n, g in TV_CHANNELS] + [(n, 'Radio', True) for n in RADIO_CHANNELS]
	for i, (name, group, radio) in enumerate(names):
		cid = 'ch%d' % (i + 1)
		logo = os.path.join(logos, cid + '.png')
		if not os.path.exists(logo):
			initials = ''.join(w[0] for w in name.split())[:2]
			subprocess.run(['magick', '-size', '256x256', 'xc:none', '-fill', tints[i % len(tints)], '-draw',
			                'circle 128,128 128,8', '-gravity', 'center', '-fill', 'white', '-pointsize', '110',
			                '-annotate', '0', initials, logo], **q)
		m3u.append('#EXTINF:-1 tvg-id="%s" tvg-name="%s" tvg-chno="%d" tvg-logo="%s" group-title="%s"%s,%s'
		           % (cid, name, i + 1, logo, group, ' radio="true"' if radio else '', name))
		m3u.append(clip)
	for title, folder in RECORDINGS:
		m3u.append('#EXTINF:-1 media="true" media-dir="%s" tvg-logo="%s",%s'
		           % (folder, os.path.join(media, 'thumb0.png'), title))
		m3u.append(clip)
	open(os.path.join(media, 'channels.m3u'), 'w', encoding='utf-8').write('\n'.join(m3u) + '\n')
	now = datetime.datetime.now(datetime.timezone.utc).replace(minute=0, second=0, microsecond=0)
	fmt = lambda t: t.strftime('%Y%m%d%H%M%S +0000')
	xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<tv>']
	for i, (name, _, _) in enumerate(names):
		xml.append('<channel id="ch%d"><display-name>%s</display-name></channel>' % (i + 1, name))
	for i in range(len(names)):
		t, k = now - datetime.timedelta(hours=3), i
		while t < now + datetime.timedelta(hours=24):
			title, genre = SHOWS[k % len(SHOWS)]
			length = datetime.timedelta(minutes=(30, 60, 90, 45)[(k + i) % 4])
			xml.append('<programme start="%s" stop="%s" channel="ch%d"><title>%s</title><sub-title>Part %d</sub-title>'
			           '<desc>%s, part %d: a quiet story told in short scenes, made for the Lumen test guide.</desc>'
			           '<category>%s</category><episode-num system="xmltv_ns">%d.%d.</episode-num>'
			           '<icon src="%s"/></programme>'
			           % (fmt(t), fmt(t + length), i + 1, title, k % 6 + 1, title, k % 6 + 1, genre, k % 3, k % 6,
			              os.path.join(media, 'thumb%d.png' % (k % 3))))
			t, k = t + length, k + 1
	xml.append('</tv>')
	open(os.path.join(media, 'guide.xml'), 'w', encoding='utf-8').write('\n'.join(xml) + '\n')


def make_profile(work, port, media):
	home = os.path.join(work, 'home')
	if os.path.exists(home):
		shutil.rmtree(home)
	addons = os.path.join(home, '.kodi', 'addons')
	userdata = os.path.join(home, '.kodi', 'userdata')
	os.makedirs(addons)
	os.makedirs(userdata)
	with open(os.path.join(userdata, 'guisettings.xml'), 'w') as f:
		f.write(GUISETTINGS % {'skin': 'skin.estuary', 'port': port})
	with open(os.path.join(userdata, 'advancedsettings.xml'), 'w') as f:
		f.write('<advancedsettings><loglevel>1</loglevel></advancedsettings>\n')
	skin = os.path.join(addons, 'skin.lumen')
	shutil.copytree(SKIN, skin)
	with open(os.path.join(skin, 'addon.xml'), encoding='utf-8') as f:
		text = f.read()
	with open(os.path.join(skin, 'addon.xml'), 'w', encoding='utf-8') as f:
		f.write(re.sub(r'\s*<import addon="plugin\.video\.lumen"[^>]*/>', '', text))
	script = os.path.join(addons, 'script.lumen.shots')
	os.makedirs(script)
	open(os.path.join(script, 'addon.xml'), 'w').write(SCRIPT_ADDON)
	open(os.path.join(script, 'default.py'), 'w').write(HELPER % {'media': media})
	plugin = os.path.join(addons, 'plugin.video.lumenshots')
	os.makedirs(os.path.join(plugin, 'resources'))
	open(os.path.join(plugin, 'addon.xml'), 'w').write(PLUGIN_ADDON)
	open(os.path.join(plugin, 'resources', 'settings.xml'), 'w').write(PLUGIN_SETTINGS)
	iptv = os.path.join(userdata, 'addon_data', 'pvr.iptvsimple')
	os.makedirs(iptv)
	open(os.path.join(iptv, 'settings.xml'), 'w').write(IPTV_SETTINGS % {
		'm3u': os.path.join(media, 'channels.m3u'), 'epg': os.path.join(media, 'guide.xml'),
		'logos': os.path.join(media, 'logos')})
	open(os.path.join(plugin, 'default.py'), 'w').write(PLUGIN % {'helper_dir': script,
	                                                               'items': os.path.join(script, 'default.py')})
	return userdata


def set_skin(userdata, port):
	path = os.path.join(userdata, 'guisettings.xml')
	text = open(path, encoding='utf-8').read()
	text = re.sub(r'<setting id="lookandfeel\.skin"[^>]*>[^<]*</setting>',
	              '<setting id="lookandfeel.skin">skin.lumen</setting>', text)
	open(path, 'w', encoding='utf-8').write(text)


# --- Run -------------------------------------------------------------------------------------------------------

def base(k, group, media):
	"""Bring Kodi to the group's starting point."""
	k.builtin('Dialog.Close(all,true)')
	time.sleep(0.4)
	k.wait_for('!Window.IsVisible(extendedprogressdialog) + !Window.IsVisible(notification)', 8)  # not closed by the above
	if group == 'windows':
		if not k.bools('Window.IsActive(home)').get('Window.IsActive(home)'):
			k.builtin('ActivateWindow(home)')
			k.wait_for('Window.IsActive(home)', 6)
	elif group == 'video player':
		if not k.bools('Player.HasVideo').get('Player.HasVideo'):
			k.rpc('Player.Open', {'item': {'file': 'plugin://plugin.video.lumenshots/?play=1'}})
			k.wait_for('Player.HasVideo', 20)
			time.sleep(3)
			k.rpc('Player.PlayPause', {'playerid': 1, 'play': False})
		if not k.bools('Window.IsActive(fullscreenvideo)').get('Window.IsActive(fullscreenvideo)'):
			k.builtin('ActivateWindow(fullscreenvideo)')
			k.wait_for('Window.IsActive(fullscreenvideo)', 6)
	elif group == 'music player':
		if not k.bools('Player.HasAudio').get('Player.HasAudio'):
			k.rpc('Player.Open', {'item': {'file': os.path.join(media, 'song.mp3')}})
			k.wait_for('Player.HasAudio', 20)
			time.sleep(2)
		if not k.bools('Window.IsActive(home)').get('Window.IsActive(home)'):
			k.builtin('ActivateWindow(home)')
			k.wait_for('Window.IsActive(home)', 6)
	elif group == 'live tv':
		if not k.bools('Player.HasVideo').get('Player.HasVideo'):
			channels = k.rpc('PVR.GetChannels', {'channelgroupid': 'alltv'}).get('channels', [])
			k.rpc('Player.Open', {'item': {'channelid': channels[0]['channelid']}})
			k.wait_for('Player.HasVideo', 20)
			time.sleep(3)
		if not k.bools('Window.IsActive(fullscreenvideo)').get('Window.IsActive(fullscreenvideo)'):
			k.builtin('ActivateWindow(fullscreenvideo)')
			k.wait_for('Window.IsActive(fullscreenvideo)', 6)
	elif group == 'pictures':
		if not k.bools('Window.IsActive(slideshow)').get('Window.IsActive(slideshow)'):
			k.builtin('SlideShow(%s/pics,notrandom,pause)' % media)
			k.wait_for('Window.IsActive(slideshow)', 10)
			time.sleep(2)


def end_group(k, group):
	k.builtin('Dialog.Close(all,true)')
	time.sleep(0.5)
	if group in ('video player', 'music player', 'live tv'):
		try:
			for p in k.rpc('Player.GetActivePlayers'):
				k.rpc('Player.Stop', {'playerid': p['playerid']})
		except Exception:
			pass
	if group == 'pictures':
		k.builtin('Action(stop)')
	time.sleep(1)
	k.builtin('ActivateWindow(home)')
	k.wait_for('Window.IsActive(home)', 6)


def restart(k):
	"""Kodi died (some windows crash it): start it again on the same profile."""
	k.stop_kodi()
	k.start()
	k.wait_for('Window.IsActive(home)', 30)
	time.sleep(3)


def shoot(k, out, n, group, name, window, steps, settle):
	for step in steps:
		if step[0] == 'b':
			k.builtin(step[1])
		elif step[0] == 'py':
			k.run('py', step[1])
		elif step[0] == 'rpc':
			k.rpc(step[1], step[2])
		elif step[0] == 'sleep':
			time.sleep(step[1])
		time.sleep(0.3)
	cond = 'Window.IsVisible(%s)' % window
	opened = k.wait_for(cond, 6)
	time.sleep(settle)
	slug = re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')
	path = os.path.join(out, 'shots', '%03d_%s.png' % (n, slug))
	k.screenshot(path)
	info = k.labels('Window(%s).Property(xmlfile)' % window, 'System.CurrentWindow', 'Container.Viewmode',
	                'System.CurrentControlId')
	xml = os.path.basename(info.get('Window(%s).Property(xmlfile)' % window, '') or '')
	if not xml and window.endswith('.xml') and opened:  # script windows don't report it; they are opened by file name
		xml = window
	rec = {'n': n, 'group': group, 'name': name, 'window': window, 'opened': bool(opened), 'xml': xml,
	       'current': info.get('System.CurrentWindow', ''), 'file': os.path.relpath(path, out)}
	if name.startswith('view ') or name.startswith('videos'):
		rec['view'] = info.get('Container.Viewmode', '')
	return rec


def contact_sheet(records, out, path, title):
	args = ['montage', '-font', 'DejaVu-Sans', '-pointsize', '15', '-fill', '#e8e8ec', '-background', '#1b1b20']
	for r in records:
		label = '%d  %s\n%s' % (r['n'], r['name'], (r['xml'] or '?') + ('' if r['opened'] else '  (did not open)'))
		if r.get('view'):
			label += '  [%s]' % r['view']
		args += ['-label', label, os.path.join(out, r['file'])]
	args += ['-tile', '6x', '-geometry', '480x270+8+8', '-title', title, '-depth', '8', '-quality', '88', path]
	subprocess.run(args, check=True)


def main():
	ap = argparse.ArgumentParser(description='Screenshots every Lumen window in a throwaway local Kodi.')
	ap.add_argument('--out', required=True, help='output folder (shots, shots.json, contact sheets, the test profile)')
	ap.add_argument('--group', action='append', choices=list(SHOTS), help='only these groups (repeatable)')
	ap.add_argument('--only', help='only shots whose name contains one of these words, comma-separated')
	ap.add_argument('--settle', type=float, default=1.5, help='seconds between a window opening and its screenshot')
	ap.add_argument('--port', type=int, default=8899)
	a = ap.parse_args()

	out = os.path.abspath(a.out)
	work = os.path.join(out, 'kodi')
	media = os.path.join(work, 'media')
	os.makedirs(os.path.join(out, 'shots'), exist_ok=True)
	for f in glob.glob(os.path.join(out, 'shots', '*.png')):
		os.remove(f)
	os.makedirs(media, exist_ok=True)
	print('test media...', flush=True)
	make_media(media)
	make_tv(media)
	port = free_port(a.port)
	k = Kodi(work, port, free_display())
	userdata = make_profile(work, port, media)

	def bail(*_):
		k.stop()
		sys.exit('stopped')
	signal.signal(signal.SIGTERM, bail)
	records = []
	try:
		k.start_x()
		print('first start: enabling the add-ons...', flush=True)
		k.start()
		for addon in ('skin.lumen', 'script.lumen.shots', 'plugin.video.lumenshots', 'pvr.iptvsimple',
		              'visualization.spectrum'):
			k.rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': True})
		k.stop_kodi()
		set_skin(userdata, port)
		print('second start with skin.lumen...', flush=True)
		k.start()
		if k.rpc('Settings.GetSettingValue', {'setting': 'lookandfeel.skin'})['value'] != 'skin.lumen':
			raise RuntimeError('Kodi did not load skin.lumen')
		k.wait_for('Window.IsActive(home)', 30)
		time.sleep(4)
		k.wait_for('PVR.HasTVChannels', 40)  # IPTV Simple loads the channel list and the guide in the background
		only = [w.strip().lower() for w in a.only.split(',')] if a.only else None
		n = 0
		for group, shots in SHOTS.items():
			if a.group and group not in a.group:
				continue
			todo = [s for s in shots if not only or any(w in s[0].lower() for w in only)]
			if not todo:
				continue
			print('== %s (%d)' % (group, len(todo)), flush=True)
			for name, window, steps in todo:
				n += 1
				if not k.up():
					print('  Kodi is down (it crashed on the window before): restarting it', flush=True)
					if records:
						records[-1]['error'] = (records[-1].get('error', '') + ' Kodi crashed').strip()
					restart(k)
				try:
					base(k, group, media)
					rec = shoot(k, out, n, group, name, window, steps, a.settle)
				except Exception as e:  # one failing shot must not end the run
					rec = {'n': n, 'group': group, 'name': name, 'window': window, 'opened': False, 'xml': '',
					       'error': str(e), 'file': None}
				records.append(rec)
				print('  %3d %-32s %-6s %s%s' % (n, name, 'ok' if rec['opened'] else 'NO', rec['xml'],
				                                 ('  ' + rec['error']) if rec.get('error') else ''), flush=True)
			try:
				if not k.up():
					restart(k)
				end_group(k, group)
			except Exception as e:
				print('  ending %s: %s' % (group, e), flush=True)
	finally:
		k.stop()
		print('Kodi and Xvfb stopped', flush=True)

	with open(os.path.join(out, 'shots.json'), 'w') as f:
		json.dump(records, f, indent=1)
	shot = [r for r in records if r.get('file')]
	for f in glob.glob(os.path.join(out, 'contact*.jpg')):
		os.remove(f)
	sheets = []
	for i in range(0, len(shot), SHEET):  # sheets of SHEET shots: one sheet of all is too big to view
		part = shot[i:i + SHEET]
		sheets.append(os.path.join(out, 'contact_%d.jpg' % (len(sheets) + 1)))
		contact_sheet(part, out, sheets[-1], 'skin.lumen: shots %d-%d of %d' % (part[0]['n'], part[-1]['n'], len(records)))
	seen = {r['xml'] for r in records if r['opened'] and r['xml']}
	windows = sorted(os.path.basename(p) for p in glob.glob(os.path.join(SKIN, 'xml', '*.xml'))
	                 if not re.match(r'(Includes|Defaults|Font|Variables|Timers|View_|Pointer)', os.path.basename(p)))
	missing = [w for w in windows if w not in seen]
	print('\n%d shots, %d opened, %d did not' % (len(records), sum(r['opened'] for r in records),
	                                               sum(not r['opened'] for r in records)))
	print('window XML files never shown: %s' % (', '.join(missing) or 'none'))
	print('contact sheets: %s' % ' '.join(sheets))


if __name__ == '__main__':
	main()
