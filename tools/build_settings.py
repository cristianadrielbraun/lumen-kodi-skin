"""Generates skin.lumen/xml/SkinSettings.xml (Lumen's settings page: Configure skin, and the first row of Settings) and
Includes_LumenSettings.xml (its label2 and help variables). Every value is a skin setting, read by the skin, the
plugin (lumen/config.py) and the service alike.

The page looks as a section of Kodi's settings does (build_pages.py: settings_category), and takes its measures from there: the
section's name and drawing, the focused row's help, the tabs in a line, the rows. It is all of Lumen's sections in one window: the
first page (Settings.xml) writes in a Home property which poster was pressed, and only that one's tabs are in the line. A tab is a
button, 9020 on in the order of TABS: the first page opens the page on one of them, and lumen_return_cat comes back to one."""
import os
from xml.sax.saxutils import escape

from build_dialogs import E, backlight, control, box, heading, image, ink_clocks, in_place, label, row_light, switch_clocks, switch_moves, use, vis, write
from build_dialogs import label as _label  # the rows' loops below have a label of their own
from build_pages import BESIDE_W, builds_home, BESIDE_X, CLOCK, HUB, LUMEN_PILLS, PILLS_Y, POSTER, ROWS_H, ROWS_W, ROWS_Y, FROM_HUB, LIGHTS, art_above, arrives, help_beside, leaves, light_left, lit_page, over_rows, page_opens, page_title, tab, tab_line, turns, use_if, which_way

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skin.lumen', 'xml')
PLUGIN = '$VAR[L_Run]action=%s)'  # Includes_Lumen.xml

# Every text on the page is a skin string (skin.lumen/language/*/strings.po), looked up by its English text here so
# the table below stays readable. A new text needs an id in en_gb, es_mx and es_es.
STRINGS = {
    # downloads by themselves, and room for them (plugin.video.lumen lumen/follow.py, fetch.py, space.py)
    'Automatic': 31252,
    'Space': 31253,
    "New episodes of the shows you choose, and missing movies of your collections, downloaded by themselves. Turn a show on with Auto-download on its page or in its card's menu; for movies, open a collection in the Library tab.": 31254,
    "What to do when the disk fills up. Only downloads are ever deleted, never your own library's files.": 31255,
    'Shows and movies': 31256, 'Largest episode': 31262, 'Largest movie': 31280,
    'The largest file to take for a movie. Larger ones are left out, also when nothing else is there yet: then Lumen looks again later.': 31281,
    "What downloads by itself, and how it is doing: shows, with either their new episodes or always the next ones you haven't watched, and the missing movies of your collections that you asked for. Kodi has to be open: that is when it looks for them.": 31257,
    'Quality': 31258,
    'The best quality to take for an automatic download. What is not there in that quality is taken in the next one below.': 31259,
    'The largest file to take for one episode. Larger ones are left out, also when nothing else is there yet: then Lumen looks again later.': 31263,
    'Free up space': 31264,
    'A list of your downloads, with those you watched already ticked. Nothing is deleted before you say so.': 31265,
    'When space is needed': 31266,
    'None yet': 31267,
    'Movies': 31800, 'TV Shows': 31801,
    'Show on Home': 31290, 'Only what you have': 31291, 'Everything': 31292,
    "Everything: the rows you chose, and Search and Surprise look everywhere. Only what you have: Movies and TV Shows have rows of your own library and your downloads, and Search and Surprise find nothing else. Each keeps its own rows for when you switch back.": 31293,
    # the tabs, and what each is for
    'Source list': 31355,
    'What the list of sources looks like, and whether a few suggestions come before it.': 31356,
    'One at a time': 31207, 'List': 31357,
    'Unfold': 31358,
    'Shelves': 31359,
    'What the list of sources looks like when you press Play. OK shows a picture of each to choose from.': 31364,
    'Choose picks': 31367, 'Which suggestions come before the list, and in what order: switch each one on or off and move it up or down, with a preview beside them. The speed of the one about your connection is chosen there too.': 31368,
    'Show picks first': 31365,
    'Before the list, up to four sources Lumen suggests, and why: the best picture, the release of your last episode, the best with your subtitles, a lighter file. Only files your debrid service has ready. A button under them opens the whole list. Off: the list opens at once.': 31366,
    'Basics': 31171, 'Metadata': 31749, 'Advanced': 31894, 'Rows': 31901, 'Surprise': 31902, 'Screen': 31172, 'Corners': 31726, 'Sources': 31751,
    'While watching': 31173, 'Finding them': 31174, 'How they look': 31175, 'What and where': 31176, 'When and how fast': 31177,
    'The language, the page Lumen opens on, and what OK and a long press do on a title.': 31056,
    'The language of titles and plots, and your own TMDb key.': 31057,
    'How Lumen blurs pictures. There is rarely a reason to change it.': 31065,
    'Which rows Home shows and in what order, and the MDBList account they come from.': 31059,
    'What the dice may pick for you.': 31060,
    'Show the Library tab': 31233, 'The page of the top bar with the movies and shows you have. Your files play from Lumen either way.': 31234, 'Folders and files': 31235, "Add folders, look for what is new in them, and say what the files are that Kodi couldn't identify.": 31236, 'to identify': 31228,
    'Look for new files': 31230, "How often Lumen looks for new files in your folders by itself. It waits until nothing plays and you aren't using the remote. A drive's folders are looked at as soon as you connect it. Never: only when you ask for it, in Folders and files.": 31237, 'When Kodi starts': 31238, 'Every day': 31239, 'Every 6 hours': 31246,
    'Library': 31214, 'How the Library tab shows what you have.': 31215, 'Library view': 31216, 'Side menu': 31218, 'Details': 31273, 'Details, side menu': 31274, 'Show overview': 31275,
    "The Library tab opens with an overview: what you were watching, what came last, and a tile for each section. OK on a tile opens its titles in the view you chose. Off: the tab opens with the titles.": 31276,
    "How the Library tab in the top bar shows your titles, from Kodi's library and your downloads: the sections as tabs or in a menu at the side, and the titles as posters or as a list with details. OK shows a picture of each to choose from. Kodi reloads the skin to change it.": 31217,
    'The picture behind each page, the clock, and what the cards do when you reach them.': 31178,
    'Round, soft or square, for everything or for each part of the screen.': 31179,
    'Before you press Play: what Lumen looks for inside the files, and how far ahead.': 31062,
    'The controls over the video, Skip Intro, and the language of the audio.': 31180,
    'When an episode ends: the card that offers the next one, and where that one comes from.': 31181,
    'Your language, and the sites Lumen searches.': 31182,
    'The size, the colour and the place of the text. The picture above shows it.': 31183,
    'The folders, and what comes with a download.': 31184,
    'How many at once, at what speed, and at what hours.': 31185,
    'Downloads are off. The switch is in What and where.': 31212,
    'Hide episode spoilers': 31891,
    'Enable trailers': 31299, "A Trailer button on the pages of films and shows that have one. Trailers play from YouTube through Kodi's YouTube add-on, without signing in. If it isn't installed yet, Kodi asks to install it now, and it asks how you want it set up, which you can skip.": 31300,
    'Blur with Pillow': 31895,
    "The method used to blur pictures, such as the top bar or episodes you haven't watched. On: Pillow, a picture library some Kodi installs include. Off: Lumen's own code, which works everywhere. Both take about as long, but Pillow's blur looks slightly better, so it's recommended where installed.": 31896,
    'Pillow is not installed on this device': 31897,
    "Episodes you haven't watched yet show a blurred picture and no description: on a show's page, on the episode's page, on the Up Next card and in Downloads. In Continue Watching their pictures are blurred. Show anyway, on the episode's page, shows them that one time. Watched episodes look as usual.": 31892,
    'Download folder': 31752,
    'Where new downloads go: a folder on this device. Downloads already done stay where they are.': 31753,
    'Enable downloads': 31754,
    'Download subtitles automatically': 31755,
    'TV folder': 31756,
    'Where new episode downloads go. Same as the download folder unless you choose one: TV on a USB drive, for example.': 31757,
    'Downloads at the same time': 31758,
    'How many downloads run together. One finishes each title sooner; more use the connection better when a site is slow.': 31759,
    'Speed limit': 31760,
    'The most all downloads together may use, so streaming and the rest of the house keep their share.': 31761,
    'No limit': 31762,
    'Pause downloads while playing': 31763,
    'Downloads wait while something plays, so they never compete with the stream. Off: they keep going.': 31764,
    'Download hours': 31765,
    'Downloads only run between these hours; the rest wait in the queue. Mostly for a CoreELEC box or a device that keeps Kodi running: elsewhere Kodi has to be open then. Any time: whenever something is queued.': 31766,
    'Any time': 31767,
    'Notify when a download finishes': 31768,
    'A short message when a download is ready. During a video it waits until playback stops.': 31769,
    'Delete watched downloads': 31770,
    'Downloads you watched are deleted from the disk this long after watching them, subtitles included. When space is needed: only when an automatic download has no room, those watched longest ago first, and no more than it needs. Never: they stay until you delete them.': 31771,
    'Never': 31772,
    'After 1 day': 31773,
    'After a week': 31774,
    'After a month': 31775,
    'Disabled in Lite mode': 31776,
    'Limited to 20 in Lite mode': 31777,
    'Home backdrop': 31778,
    'The picture behind the title on the home page. Large: across the right of the screen. Small: on the right at about its own size, sharper. Card: the same, with rounded corners. Lite mode offers Small and Card only: its pictures are lower resolution and would look blurry larger. Kodi reloads the skin to change it.': 31779,
    'Large': 31780,
    'Small': 31781,
    'Card': 31782,
    'Info page backdrop': 31783,
    "The picture behind a movie's, show's or episode's info page. Full screen: behind the whole page. Large, Small and Card: as on the home page. Lite mode offers Small and Card only: its pictures are lower resolution and would look blurry larger. Kodi reloads the skin to change it.": 31784,
    'Full screen': 31785,
    'The sea was never this quiet.': 31085,
    'Language': 31910,
    "Lumen's menus and Kodi's. Titles and plots follow Metadata language.": 31911,
    'Start on': 31912,
    'The page Lumen opens on when Kodi starts.': 31913,
    'Performance': 31914,
    'Standard: sharp artwork, frosted glass top bar, 40 titles per row. Lite, for weak devices: lighter artwork, no animations, quicker scrolling, and Zoom on focus, Slide animations and Find sources ahead off.': 31915,
    'Lite': 31916, 'Standard': 31917,
    'Lumen start picture': 31248, "The picture Kodi starts with: Kodi's logo and Lumen's name over a warm light, until Home is there. Off: Kodi's own. You see the change the next time Kodi starts. On a device where Kodi shows no picture of its own, such as CoreELEC, off means none. A splash.jpg or splash.png of yours in Kodi's media folder is never changed.": 31249,
    'Show clock': 31918,
    'The time in the top bar, next to the settings gear.': 31919,
    'Player': 31331, 'Cover and queue': 31332, 'Large cover': 31333, 'Record': 31334, "Artist's picture": 31335, 'Look up lyrics': 31342, "Look for the lyrics of a song on lrclib.net when it has none of its own. That site is told the song's name, artist, album and length. Off: only lyrics in the song's file, or in an .lrc file beside it.": 31343, 'What the screen of the music that plays looks like. OK shows a picture of each to choose from. The last button on that screen changes it too, right as you look at it.': 31344,  # build_now_playing.py
    'Heart in the mini player': 31385, 'The controls that open with a long press on what plays, in the top bar, begin with a heart: OK likes the song, and OK again takes it back. The player has the heart either way.': 31386,
    'See all': 31375, 'What the page of all albums, artists or playlists looks like. The last card of a row opens it. OK shows a picture of each to choose from.': 31376, 'Wall': 31377, 'One row': 31378,
    'Album page': 31319, 'What the page of an album looks like. OK shows a picture of each to choose from. It goes for all albums.': 31320, 'Artist page': 31321, 'What the page of an artist looks like. OK shows a picture of each to choose from. It goes for all artists.': 31322, 'Songs beside the cover': 31323, 'Songs below': 31324, 'Portrait': 31325, 'Large picture': 31326,
    'Music': 31311, 'Show the Music tab': 31312, "The page of the top bar with your music: Kodi's music library, and rows from music and radio add-ons. It comes by itself once Kodi has music. While something plays, it says so beside the tabs. Kodi reloads the skin to change it.": 31313,
    'Show the Surprise tab': 31920,
    'The dice tab in the top bar, which picks a movie or show for you.': 31921,
    'Zoom on focus': 31922,
    'The focused card grows a little. Off in Lite mode.': 31923,
    'Top 10 rank numbers': 31924,
    'The big 1 to 10 numbers on the Top 10 rows.': 31925,
    'Slide animations': 31926,
    'Windows slide in instead of fading in. Off in Lite mode, where windows open without animation.': 31927,
    'Manage rows': 31928,
    'The rows of the Movies, TV Shows and Music pages: put them in order, give each a style, and add or remove some.': 31929,
    'Refresh lists now': 31930,
    'Fetch every row from MDBList right away.': 31931,
    'Titles per row': 31932,
    'How many titles a row shows before its "See all" card. Automatic: 40. Lite mode shows 20 at most.': 31933,
    'Automatic': 31934,
    'Refresh lists every': 31935,
    'How often the list rows are fetched again. Continue Watching, My List and the rows that follow what you watch update after every play anyway. A new value applies from the next refresh.': 31936,
    'hours': 31937,
    'Sync watch history to MDBList': 31938,
    'MDBList account': 31907,
    'Click a title': 31869,
    'What OK does on a movie, show or episode in the rows and lists. Info page: opens its page. Play: starts playing it. Menu: Play, its info page, My List, Download and more, in one menu.': 31870,
    'Long press a title': 31871,
    "What holding OK down does on a title in the rows and lists. With Nothing, OK works there the moment you press it, not when you let go. Kodi's menu: Kodi's own context menu. Needs a remote that sends a held button: the box's remotes do, many TV remotes through HDMI-CEC don't.": 31872,
    'Info page': 31873, 'Menu': 31874, "Kodi's menu": 31875, 'Play': 31809,
    'Play on a show': 31876,
    "When a click or a long press is set to Play, what it does on a show. Next episode: the one its page's Play offers (where you left off, or the first). Show page: its page instead.": 31877,
    'Next episode': 31878, 'Show page': 31879,
    'Shows in Continue Watching': 31381,
    "When a click or a long press is set to Info page, what a show in Continue Watching opens. Show page: the show's, on the episode you're at. Episode page: that episode's own, with Go to show for the rest. Movies open their page either way.": 31382,
    'Episode page': 31383,
    'MDBList usage': 31851,
    "Calls to MDBList today: your account's daily allowance is shared by every app that uses it (1,000 on the free plan). Lumen keeps the last ones for what you watch. OK checks again now.": 31852,
    'TMDb key': 31961,
    "Optional. Lumen gets titles, plots and pictures from TMDb with POV's shared key, and keeps working with it if you leave this alone. Add your own free key only if the shared one is ever busy or stops working: themoviedb.org > Settings > API, the API key.": 31999,
    "POV's shared key": 31849,
    'Your own key': 31850,
    "Most rows come from your MDBList lists, and what you watch is kept there. OK shows a code to scan with your phone, or to enter on mdblist.com.": 31908,
    'Signed in': 31909,
    'Not signed in': 31960,
    'Send MDBList the plays POV recorded only on this device.': 31939,
    'Skip titles I have watched': 31940,
    'Leave out movies you have seen and shows you have started.': 31941,
    'Minimum rating': 31942,
    'The TMDb rating a pick needs. If too few titles qualify, it goes half a point lower.': 31943,
    'Hide player controls automatically': 31944,
    'Close the on-screen controls during playback after a few seconds without a key press.': 31945,
    'Hide after': 31946,
    'Seconds without a key press before the player controls close.': 31947,
    'seconds': 31948,
    'Off hides your downloads and every download option. Files already downloaded stay.': 31949,
    'Look for subtitles in your subtitle language once a download finishes, on your subtitle sites.': 31951,
    'Preferred language': 31952,
    "The language of Lumen's subtitles: the track turned on at the start, the search online and the subtitles for downloads. Kodi's list, with Spanish split in two, Latin American and Spain, and Chinese in two, Simplified and Traditional; for those and Portuguese, the other variant when yours isn't there. Follow Kodi's setting: Kodi's preferred subtitle language; set to Original language, each title's own.": 31953,
    'Spain': 31954, 'Latin American': 31955,
    'Keep free space': 31956,
    'New downloads are refused if they would leave less than this free on the disk.': 31957,
    'Up Next card': 31964,
    'Near the end of an episode, a card offers the next one. A downloaded episode plays its file.': 31965,
    'Countdown': 31966,
    'The card shows when the credits start (from IntroDB / TheIntroDB), or this long before the end when they are not known. Then it counts down this long.': 31967,
    'Play the next episode by itself': 31968,
    'When the countdown ends. After three episodes in a row without a key press, the card waits for you.': 31969,
    "Next episode's source": 31970,
    "Choose from the list: Lumen's source list opens. Pick automatically: Lumen plays the top cached source, the release that had subtitles in your language in the last episode first.": 31971,
    'Choose from the list': 31972,
    'Pick automatically': 31973,
    'Skip Intro button': 31974,
    "While an episode's intro or recap plays, a button skips it. The times come from IntroDB and TheIntroDB, where someone has marked them. Replaces POV's Skip Intro, which Lumen switches off.": 31975,
    'Find subtitles online': 31980,
    'Back stops the video': 31984,
    "Back during playback stops the video, like the Stop button. Off: Kodi's way, the video keeps playing behind the menus.": 31985,
    'When a stream or one of your own files has no subtitles in your subtitle language, search your subtitle sites and turn on the best match.': 31981,
    'Choose the subtitle track': 31978,
    'At the start of playback, turn on full subtitles in your subtitle language, not a forced track. With audio in that language, only forced subtitles show.': 31979,
    'Original language audio': 31976,
    "When a source has several audio tracks, play the one in the title's original language (from TMDb), not the file's default: English for Slow Horses even in an Italian release. Off: the file's default track.": 31977,
    'Spanish (Latin America)': 31986,
    'Size': 31702,
    "The size of the subtitle text. These rows set Kodi's own subtitle settings, so Kodi's dialogs show the same values.": 31703,
    'Text colour': 31704,
    'The colour of the subtitle text.': 31705,
    'Bold': 31706,
    'Bold text, easier to read from the couch.': 31707,
    'Background': 31708,
    'Outline: a dark edge around each letter. Shadow: a soft shadow behind them. Box: a dark box behind each line, the easiest to read over bright scenes.': 31709,
    'Outline': 31710,
    'How thick the dark edge around the letters is. Not used with the box background.': 31711,
    'Position': 31712,
    'How far above the bottom of the picture subtitles sit. Raise them if your TV cuts off the edge of the picture. Kodi changes it only when nothing is playing.': 31713,
    'Styled subtitles': 31714,
    'Some subtitles (ASS, common in anime) bring their own fonts and colours. On: they get the look above too. Off: they keep their own.': 31715,
    'Reset the subtitle look': 31716,
    'Offer another source when buffering': 31718,
    'Subtitle sites': 31724,
    'Where Lumen looks for subtitles online: OpenSubtitles (with or without an account), SubDL and Subsource with your API keys.': 31725,
    'Only the one I stop on': 31859,
    'The one I stop on and the top': 31860,
    "When Lumen reads a source's subtitles and audio tracks (the rows above say which): it asks your debrid service for the file's link, as Play does, and reads about 1 MB. Only the one I stop on: the row you rest on in the source list. The one I stop on and the top 3 to 10: also that many sources from the top of the list as it shows them, one at a time, the one you are on first. For a Real-Debrid source it also finds out whether Real-Debrid has it.": 31861,
    'Nothing': 31862,
    'The top': 31863,
    'Find sources ahead, on the info page': 31864,
    "When a title's info page opens, or you rest on a card of Continue Watching for 3 seconds, POV searches for its sources in the background and keeps them: pressing Play opens the source list straight away, or as soon as that search is over. On the info page, a line under Play says how many it found. Off in Lite mode: the searches would slow a weak device down.": 31865,
    'Look inside ahead, on the info page': 31722,
    "Once Find sources ahead has the list, Lumen also looks inside its top sources, one at a time: the source list opens knowing their subtitles and audio, and the line under Play says what it found. Also for the next episode, which Lumen finds while one plays. Each asks your debrid service for the file's link, as Play does, and reads about 1 MB. Nothing: only the search.": 31723,
    'Look inside in the source list': 31858,
    'Checks per 5 minutes': 31866,
    "The most checks Lumen makes on each debrid service in any 5 minutes, in the source list and from the info page together; past that it waits. Each check uses one of the service's download links: TorBox gives about 100 every 5 minutes, and Play needs them too. Raising it can use up your debrid service's limits sooner: check them with your provider and plan.": 31867,
    "This can use up your debrid service's limits sooner. Check your plan.": 31868,
    'Show if files have subtitles in': 31853,
    'Check built-in subtitles': 31856,
    'Check audio tracks': 31786,
    "The audio tracks inside the file: a pill in each source for each language chosen below, and the file's tracks in the panel (English 5.1, Spanish (Latino) 2.0...). Read in the same look inside the file as the built-in subtitles. Off: not shown.": 31787,
    "The subtitles that come inside the file, not the ones from subtitle sites. Whenever Lumen looks inside a source, in the source list or from a title's info page (the two look inside rows below say when), it reads the file's subtitle tracks: a pill for each language you check. With this and Check audio tracks off, Lumen never looks inside files, in either place.": 31857,
    'Up to three languages to confirm among the subtitles that come inside each file. Nothing is downloaded: every source gets a pill per language, solid when the file has subtitles in it, and the line under Play on the info page counts the files with the first one. By default the Preferred language of the Subtitles section, the one Lumen turns on and downloads.': 31854,
    'Same as Subtitles > Preferred language': 31855,
    'Show if files have audio in': 31788,
    "Up to three languages to confirm among the audio tracks inside each file. It only shows, it doesn't change what plays: every source gets a pill per language, solid when the file has audio in it. By default each title's original language (from TMDb): you see at once which files keep the original audio and which are dubbed. With Check built-in subtitles off, the line under Play on the info page counts the files with the first one.": 31789,
    "Each title's original language": 31790,
    'Warn when the original audio is missing': 31720,
    "When a source has no audio track in the title's original language (a dubbed-only release), say so as it starts. For sources played from Lumen's source list, a pill at Skip Intro's spot offers another source, with the original language first.": 31721,
    "When a stream keeps stopping to buffer, a pill at Skip Intro's spot offers the most similar other source, which starts where you were. For sources played from Lumen's source list.": 31719,
    "Kodi's defaults for size, colour, bold, background, outline and position.": 31717,
    'Round, soft or square corners on every button, pill, card and poster. Kodi reloads the skin to change them.': 31727,
    'Round': 31728, 'Soft': 31729, 'Square': 31730,
    'Corners for each section': 31731,
    'Choose the corners of the top bar, the posters and cards, the buttons and the settings lists one by one. Off: Corners sets them all.': 31732,
    'Tabs': 31733,
    "The top bar: the tabs' highlight, the search circle and the settings gear.": 31734,
    'Posters, cards and panels': 31735,
    'Posters and episode cards with their badges and progress bars, the downloads, dialogs and panels.': 31736,
    'Buttons and pills': 31737,
    "Buttons, pills and chips, the season pills, the player's buttons and its seek bar.": 31738,
    'Settings lists': 31739,
    'The highlight of setting rows and lists, and their on/off switches and sliders.': 31740,
    'Same as Corners': 31741,
    'Metadata language': 31742,
    "Titles, plots, taglines, genres and episode names, from TMDb. Same as Kodi: in Kodi's language when Lumen has it, English otherwise.": 31743,
    'Same as Kodi': 31744,
    'Titles in the original language': 31745,
    "Movie and show titles as they were released (La casa de papel, Amélie); the rest stays in the metadata language. Titles in alphabets Lumen can't draw (Japanese, Korean, Chinese...) stay translated.": 31746,
    'Translated title below': 31747,
    "With original titles on: the title in the metadata language too, in smaller text under the title logo, when it reads differently (Le Fabuleux Destin d'Amélie Poulain, then Amélie).": 31748,
}


def corners_row(key):
    """A section's Corners row: shown with Corners for each section on; empty value: the same as Corners."""
    name = 'Skin.String(lumen_corners_%s)' % key
    return dict(onclick=PLUGIN % ('corners_section&amp;section=' + key), visible='Skin.HasSetting(lumen_corners_custom)',
                label2=[('String.IsEqual(%s,%s)' % (name, v), loc(v.title())) for v in ('round', 'soft', 'square')] +
                       [('String.IsEmpty(%s)' % name, loc('Same as Corners'))])


LITE = 'Skin.HasSetting(lumen_lite)'  # Lumen settings > Performance: Lite
NO_PILLOW = 'String.IsEmpty(Window(Home).Property(lumen.pillow))'  # set by the service (plugin.video.lumen lumen/blur.py)
CHECKS_ON = '[!Skin.HasSetting(lumen_srcsubs_off) | !Skin.HasSetting(lumen_srcaudio_off)]'  # the source list looks inside files


def warn_when(spec):
    """A cycle's warn condition: the step goes to one of spec['warn'] (raised past the default). Kodi tests a click's
    conditions before it runs its actions, so this reads the value the step starts from."""
    name, values = spec['name'], spec['values']
    parts = []
    for v in spec['warn']:
        prev = values[values.index(v) - 1]
        parts.append('String.IsEqual(Skin.String(%s),%s)' % (name, prev))
        if prev == spec['default']:
            parts.append('String.IsEmpty(Skin.String(%s))' % name)
    return '[%s]' % ' | '.join(parts)


def loc(text):
    return '$LOCALIZE[%d]' % STRINGS[text]

def cycle_next(name, values, default):
    """[(condition, next value)] for the variable a cycling button sets (one onclick: conditional onclicks run one
    after another, so a cycle written as several would step more than once)."""
    out = []
    for i, v in enumerate(values):
        cond = 'String.IsEqual(Skin.String(%s),%s)' % (name, v)
        if v == default:
            cond = '[%s | String.IsEmpty(Skin.String(%s))]' % (cond, name)
        out.append((cond, values[(i + 1) % len(values)]))
    return out


def label2(name, values, default, fmt):
    parts = []
    for v in values:
        cond = 'String.IsEqual(Skin.String(%s),%s)' % (name, v)
        if v == default:
            cond = '[%s | String.IsEmpty(Skin.String(%s))]' % (cond, name)
        parts.append((cond, fmt(v)))
    return parts

# (id, kind, label, help, spec); labels, help texts and value names are English keys of STRINGS.
# An action's label2 is a list of (condition, text key) or a plain label string.


# Library view: {value of lumen_library_view: (name, what it is: a string's id)}; the first is the default. Its row opens a window with a picture of each
VIEWS = {'wall': ('Tabs', 31269), 'columns': ('Side menu', 31271), 'details': ('Details', 31270), 'details_side': ('Details, side menu', 31272)}
VIEWS_WINDOW = 1170
# The same for the pages of an album and of an artist (build_records.py), which Kodi reads as they open: the skin isn't loaded again
ALBUMS, ALBUMS_WINDOW = {'side': ('Songs beside the cover', 31327), 'below': ('Songs below', 31328)}, 1181
PLAYERS, PLAYERS_WINDOW = {'side': ('Cover and queue', 31336), 'mid': ('Large cover', 31337), 'disc': ('Record', 31338), 'photo': ("Artist's picture", 31339)}, 1183  # build_now_playing.py
SOURCE_LOOKS, SOURCE_LOOKS_WINDOW = {'list': ('List', 31360), 'unfold': ('Unfold', 31361), 'shelves': ('Shelves', 31362), 'one': ('One at a time', 31363)}, 1185  # build_sources.py
ARTISTS, ARTISTS_WINDOW = {'portrait': ('Portrait', 31329), 'wide': ('Large picture', 31330)}, 1182
ALL, ALL_WINDOW = {'wall': ('Wall', 31379), 'row': ('One row', 31380)}, 1194  # of all albums, artists or playlists

# Kodi stands still while it loads the skin again, for seconds on a TV, with the last picture it drew. So that this one has the loading sign, the page shows it
# (reload_sign) and only then goes on: the focus goes through buttons nobody sees, from one to the next by an alarm of no seconds. Kodi's alarm clock has a
# thread of its own, which looks ten times a second and hands what is due to the loop that draws: so there is at least a picture for each, and 0.3 s in all.
# (An <onfocus> that goes to the next by itself doesn't do: Kodi goes through all of them at once.) No key does anything meanwhile. The last one puts the
# focus back, as Kodi gives it to the same control again afterwards. No dialog is open by then: with one Kodi can crash.
RELOADS, FIRST, PICTURES = 'lumen.reloads', 9091, 4
RELOAD = ['SetProperty(%s,1,home)' % RELOADS, 'SetFocus(%d)' % FIRST]  # after lumen_return_cat and lumen_return_row are set


def reload_sign():
    on = '!String.IsEmpty(Window(Home).Property(%s))' % RELOADS
    last = FIRST + PICTURES - 1
    does = lambda id: ['AlarmClock(lumen_reload,SetFocus(%d),00:00,silent)' % (id + 1)] if id < last else ['SetFocus($INFO[Skin.String(lumen_return_row)])', 'ClearProperty(%s,home)' % RELOADS, 'ReloadSkin()']
    return [control('group', vis(on), image(0, 0, 1920, 1080, 'lumen/white.png', 'lumen_dim'), backlight(960, 540, 160)),
            *[control('button', *box(0, 0, 1, 1), E('label', ''), E('texturefocus', ''), E('texturenofocus', ''), *[E('onfocus', what, condition=on) for what in does(id)], id=id) for id in range(FIRST, last + 1)]]


# The tabs: (the poster they are under, name, what it is for, rows). A poster's tabs are together, in the order of the posters
# (build_pages.py: HUB). At most nine rows, so that no tab scrolls.
TABS = [
 ('general', 'Basics', 'The language, the page Lumen opens on, and what OK and a long press do on a title.', [
  (800, 'action', 'Language', "Lumen's menus and Kodi's. Titles and plots follow Metadata language.",
     dict(onclick=PLUGIN % 'language', label2='$VAR[LumenLanguageName]')),
  (801, 'cycle', 'Start on', 'The page Lumen opens on when Kodi starts.',
     dict(name='lumen_start', values=['movies', 'tv', 'music'], default='movies', fmt=lambda v: loc({'movies': 'Movies', 'tv': 'TV Shows', 'music': 'Music'}[v]), without=('music', 'Skin.HasSetting(lumen_music)'))),
  (802, 'action', 'Performance', 'Standard: sharp artwork, frosted glass top bar, 40 titles per row. Lite, for weak devices: lighter artwork, no animations, quicker scrolling, and Zoom on focus, Slide animations and Find sources ahead off.',
     dict(onclick=PLUGIN % 'display_mode', label2=[('Skin.HasSetting(lumen_lite)', loc('Lite')), ('!Skin.HasSetting(lumen_lite)', loc('Standard'))])),
  # a card's OK and long OK (Includes_Lumen.xml: L_RowClick; plugin.video.lumen lumen/cardmenu.py, lumen/longpress.py)
  (875, 'cycle', 'Click a title', 'What OK does on a movie, show or episode in the rows and lists. Info page: opens its page. Play: starts playing it. Menu: Play, its info page, My List, Download and more, in one menu.',
     dict(name='lumen_click', values=['info', 'play', 'menu'], default='info', fmt=lambda v: loc({'info': 'Info page', 'play': 'Play', 'menu': 'Menu'}[v]))),
  (876, 'cycle', 'Long press a title', "What holding OK down does on a title in the rows and lists. With Nothing, OK works there the moment you press it, not when you let go. Kodi's menu: Kodi's own context menu. Needs a remote that sends a held button: the box's remotes do, many TV remotes through HDMI-CEC don't.",
     dict(name='lumen_longpress', values=['menu', 'info', 'play', 'off', 'kodi'], default='menu',
          fmt=lambda v: loc({'menu': 'Menu', 'info': 'Info page', 'play': 'Play', 'off': 'Nothing', 'kodi': "Kodi's menu"}[v]), also=PLUGIN % 'longpress')),
  (877, 'cycle', 'Play on a show', "When a click or a long press is set to Play, what it does on a show. Next episode: the one its page's Play offers (where you left off, or the first). Show page: its page instead.",
     dict(name='lumen_show_play', values=['next', 'page'], default='next', fmt=lambda v: loc({'next': 'Next episode', 'page': 'Show page'}[v]),
          enable='String.IsEqual(Skin.String(lumen_click),play) | String.IsEqual(Skin.String(lumen_longpress),play)')),
  (902, 'cycle', 'Shows in Continue Watching', "When a click or a long press is set to Info page, what a show in Continue Watching opens. Show page: the show's, on the episode you're at. Episode page: that episode's own, with Go to show for the rest. Movies open their page either way.",
     dict(name='lumen_continue_page', values=['show', 'episode'], default='show', fmt=lambda v: loc({'show': 'Show page', 'episode': 'Episode page'}[v]))),
  # plugin.video.lumen lumen/spoilers.py: show.py's episode list, movie.py's episode page, upnext.py's card, downloads.py's list
  (878, 'toggle', 'Hide episode spoilers', "Episodes you haven't watched yet show a blurred picture and no description: on a show's page, on the episode's page, on the Up Next card and in Downloads. In Continue Watching their pictures are blurred. Show anyway, on the episode's page, shows them that one time. Watched episodes look as usual.",
     dict(name='lumen_spoilers', also=PLUGIN % 'publish')),
  # plugin.video.lumen lumen/trailers.py: on once Kodi's YouTube add-on is there and set up
  (892, 'action_toggle', 'Enable trailers', "A Trailer button on the pages of films and shows that have one. Trailers play from YouTube through Kodi's YouTube add-on, without signing in. If it isn't installed yet, Kodi asks to install it now, and it asks how you want it set up, which you can skip.",
     dict(onclick=PLUGIN % 'toggle_trailers', selected='Skin.HasSetting(lumen_trailers) + System.AddonIsEnabled(plugin.video.youtube)')),
 ]),
 ('general', 'Metadata', 'The language of titles and plots, and your own TMDb key.', [
  (863, 'action', 'Metadata language', "Titles, plots, taglines, genres and episode names, from TMDb. Same as Kodi: in Kodi's language when Lumen has it, English otherwise.",
     dict(onclick=PLUGIN % 'meta_language', label2=[('String.IsEqual(Skin.String(lumen_meta_lang),en)', 'English'),
                                                  ('String.IsEqual(Skin.String(lumen_meta_lang),es-MX)', 'Español (Latinoamérica)'),
                                                  ('String.IsEqual(Skin.String(lumen_meta_lang),es-ES)', 'Español (España)'),
                                                  ('String.IsEmpty(Skin.String(lumen_meta_lang))', loc('Same as Kodi'))])),
  (864, 'toggle', 'Titles in the original language', "Movie and show titles as they were released (La casa de papel, Amélie); the rest stays in the metadata language. Titles in alphabets Lumen can't draw (Japanese, Korean, Chinese...) stay translated.",
     dict(name='lumen_original_titles')),
  (865, 'toggle', 'Translated title below', "With original titles on: the title in the metadata language too, in smaller text under the title logo, when it reads differently (Le Fabuleux Destin d'Amélie Poulain, then Amélie).",
     dict(name='lumen_translated_titles', visible='Skin.HasSetting(lumen_original_titles)')),
  (874, 'action', 'TMDb key', "Optional. Lumen gets titles, plots and pictures from TMDb with POV's shared key, and keeps working with it if you leave this alone. Add your own free key only if the shared one is ever busy or stops working: themoviedb.org > Settings > API, the API key.",
     dict(onclick=PLUGIN % 'tmdb_key', label2=[('Skin.HasSetting(lumen_tmdb_own)', loc('Your own key')),
                                                ('!Skin.HasSetting(lumen_tmdb_own)', loc("POV's shared key"))])),
 ]),
 ('general', 'Advanced', 'How Lumen blurs pictures. There is rarely a reason to change it.', [
  # plugin.video.lumen lumen/blur.py: the top bar's glass (bar.py) and the spoiler stills (spoilers.py); glass: made
  # again the other way
  (879, 'toggle', 'Blur with Pillow', "The method used to blur pictures, such as the top bar or episodes you haven't watched. On: Pillow, a picture library some Kodi installs include. Off: Lumen's own code, which works everywhere. Both take about as long, but Pillow's blur looks slightly better, so it's recommended where installed.",
     dict(name='lumen_blur_builtin', invert=True, also=PLUGIN % 'glass', held=(NO_PILLOW, 'Pillow is not installed on this device', 880))),
 ]),
 ('home', 'Rows', 'Which rows Home shows and in what order, and the MDBList account they come from.', [
  (816, 'action', 'MDBList account', "Most rows come from your MDBList lists, and what you watch is kept there. OK shows a code to scan with your phone, or to enter on mdblist.com.",
     dict(onclick=PLUGIN % 'mdblist', label2=[('String.IsEqual(Window(Home).Property(lumen.mdblist),in) + !String.IsEmpty(Window(Home).Property(lumen.mdblist.user))', '$INFO[Window(Home).Property(lumen.mdblist.user)]'),
                                               ('String.IsEqual(Window(Home).Property(lumen.mdblist),in)', loc('Signed in')),
                                               ('String.IsEqual(Window(Home).Property(lumen.mdblist),out)', loc('Not signed in'))])),
  (817, 'action', 'MDBList usage', "Calls to MDBList today: your account's daily allowance is shared by every app that uses it (1,000 on the free plan). Lumen keeps the last ones for what you watch. OK checks again now.",
     dict(onclick=PLUGIN % 'mdblist_quota&amp;force=1', label2='$INFO[Window(Home).Property(lumen.mdblist.quota)]',
          help_more=' $INFO[Window(Home).Property(lumen.mdblist.reset)]', visible='String.IsEqual(Window(Home).Property(lumen.mdblist),in)')),
  (886, 'action', 'Show on Home', "Everything: the rows you chose, and Search and Surprise look everywhere. Only what you have: Movies and TV Shows have rows of your own library and your downloads, and Search and Surprise find nothing else. Each keeps its own rows for when you switch back.",
     dict(onclick=PLUGIN % 'local_only', label2=[('Skin.HasSetting(lumen_local)', loc('Only what you have')), ('!Skin.HasSetting(lumen_local)', loc('Everything'))])),
  (811, 'action', 'Manage rows', 'The rows of the Movies, TV Shows and Music pages: put them in order, give each a style, and add or remove some.', dict(onclick=PLUGIN % 'manage')),
  # plugin.video.lumen lumen/music.py
  (893, 'action_toggle', 'Show the Music tab', "The page of the top bar with your music: Kodi's music library, and rows from music and radio add-ons. It comes by itself once Kodi has music. While something plays, it says so beside the tabs. Kodi reloads the skin to change it.",
     dict(onclick=PLUGIN % 'music&amp;do=tab', selected='Skin.HasSetting(lumen_music)')),
  (894, 'action', 'Album page', 'What the page of an album looks like. OK shows a picture of each to choose from. It goes for all albums.',
     dict(onclick='ActivateWindow(%d)' % ALBUMS_WINDOW, visible='Skin.HasSetting(lumen_music)', label2=label2('lumen_album_page', list(ALBUMS), 'side', lambda v: loc(ALBUMS[v][0])))),  # chooser()
  (895, 'action', 'Artist page', 'What the page of an artist looks like. OK shows a picture of each to choose from. It goes for all artists.',
     dict(onclick='ActivateWindow(%d)' % ARTISTS_WINDOW, visible='Skin.HasSetting(lumen_music)', label2=label2('lumen_artist_page', list(ARTISTS), 'portrait', lambda v: loc(ARTISTS[v][0])))),
  (901, 'action', 'See all', 'What the page of all albums, artists or playlists looks like. The last card of a row opens it. OK shows a picture of each to choose from.',
     dict(onclick='ActivateWindow(%d)' % ALL_WINDOW, visible='Skin.HasSetting(lumen_music)', label2=label2('lumen_all_page', list(ALL), 'wall', lambda v: loc(ALL[v][0])))),
  (896, 'action', 'Player', 'What the screen of the music that plays looks like. OK shows a picture of each to choose from. The last button on that screen changes it too, right as you look at it.',
     dict(onclick='ActivateWindow(%d)' % PLAYERS_WINDOW, visible='Skin.HasSetting(lumen_music)', label2=label2('lumen_np', list(PLAYERS), 'side', lambda v: loc(PLAYERS[v][0])))),
  (897, 'toggle', 'Look up lyrics', "Look for the lyrics of a song on lrclib.net when it has none of its own. That site is told the song's name, artist, album and length. Off: only lyrics in the song's file, or in an .lrc file beside it.", dict(name='lumen_lyrics_net', visible='Skin.HasSetting(lumen_music)')),
  (903, 'toggle', 'Heart in the mini player', 'The controls that open with a long press on what plays, in the top bar, begin with a heart: OK likes the song, and OK again takes it back. The player has the heart either way.',
     dict(name='lumen_no_mini_heart', invert=True, visible='Skin.HasSetting(lumen_music)')),
  (815, 'cycle', 'Titles per row', 'How many titles a row shows before its "See all" card. Automatic: 40. Lite mode shows 20 at most.',
     dict(name='lumen_row_size', values=['0', '20', '40'], default='0', fmt=lambda v: {'0': loc('Automatic'), '20': '20', '40': '40'}[v],
          also=PLUGIN % 'publish', lite=('20', 'Limited to 20 in Lite mode'))),
  (813, 'cycle', 'Refresh lists every', 'How often the list rows are fetched again. Continue Watching, My List and the rows that follow what you watch update after every play anyway. A new value applies from the next refresh.',
     dict(name='lumen_refresh_hours', values=['3', '6', '12', '24'], default='6', fmt=lambda v: '%s %s' % (v, loc('hours')))),
  (812, 'action', 'Refresh lists now', 'Fetch every row from MDBList right away.', dict(onclick=PLUGIN % 'refresh_now')),
  (814, 'action', 'Sync watch history to MDBList', 'Send MDBList the plays POV recorded only on this device.', dict(onclick=PLUGIN % 'send_history')),
 ]),
 ('home', 'Surprise', 'What the dice may pick for you.', [
  (805, 'toggle', 'Show the Surprise tab', 'The dice tab in the top bar, which picks a movie or show for you.', dict(name='lumen_no_surprise', invert=True)),
  (821, 'toggle', 'Skip titles I have watched', 'Leave out movies you have seen and shows you have started.', dict(name='lumen_surprise_seen', invert=True)),
  (822, 'cycle', 'Minimum rating', 'The TMDb rating a pick needs. If too few titles qualify, it goes half a point lower.',
     dict(name='lumen_surprise_min', values=['6.0', '6.3', '7.0', '7.5'], default='6.3', fmt=lambda v: v + '+')),
 ]),
 ('home', 'Library', 'How the Library tab shows what you have.', [
  (827, 'toggle', 'Show the Library tab', 'The page of the top bar with the movies and shows you have. Your files play from Lumen either way.', dict(name='lumen_no_library', invert=True)),
  (830, 'action', 'Folders and files', "Add folders, look for what is new in them, and say what the files are that Kodi couldn't identify.",
     dict(onclick=PLUGIN % 'mine_manage', label2=[('!String.IsEmpty(Window(Home).Property(lumen.lib.unknown))', '$INFO[Window(Home).Property(lumen.lib.unknown)] ' + loc('to identify'))])),
  (820, 'cycle', 'Look for new files', "How often Lumen looks for new files in your folders by itself. It waits until nothing plays and you aren't using the remote. A drive's folders are looked at as soon as you connect it. Never: only when you ask for it, in Folders and files.",
     dict(name='lumen_library_scan', values=['never', 'start', '24', '6'], default='24',
          fmt=lambda v: loc({'never': 'Never', 'start': 'When Kodi starts', '24': 'Every day', '6': 'Every 6 hours'}[v]))),
  (829, 'action', 'Library view', "How the Library tab in the top bar shows your titles, from Kodi's library and your downloads: the sections as tabs or in a menu at the side, and the titles as posters or as a list with details. OK shows a picture of each to choose from. Kodi reloads the skin to change it.",
     dict(onclick='ActivateWindow(%d)' % VIEWS_WINDOW, label2=label2('lumen_library_view', list(VIEWS), 'wall', lambda v: loc(VIEWS[v][0])))),  # chooser()
  (887, 'toggle', 'Show overview', "The Library tab opens with an overview: what you were watching, what came last, and a tile for each section. OK on a tile opens its titles in the view you chose. Off: the tab opens with the titles.", dict(name='lumen_no_overview', invert=True)),
 ]),
 ('appearance', 'Screen', 'The picture behind each page, the clock, and what the cards do when you reach them.', [
  (809, 'cycle', 'Home backdrop', 'The picture behind the title on the home page. Large: across the right of the screen. Small: on the right at about its own size, sharper. Card: the same, with rounded corners. Lite mode offers Small and Card only: its pictures are lower resolution and would look blurry larger. Kodi reloads the skin to change it.',
     dict(name='lumen_backdrop', values=['large', 'small', 'card'], default='large', fmt=lambda v: loc({'large': 'Large', 'small': 'Small', 'card': 'Card'}[v]),
          also='ReloadSkin()', lite_values=['small', 'card'])),  # Home reads it when it loads (Includes_Lumen.xml: L_Backdrop)
  (810, 'cycle', 'Info page backdrop', "The picture behind a movie's, show's or episode's info page. Full screen: behind the whole page. Large, Small and Card: as on the home page. Lite mode offers Small and Card only: its pictures are lower resolution and would look blurry larger. Kodi reloads the skin to change it.",
     dict(name='lumen_info_backdrop', values=['full', 'large', 'small', 'card'], default='full',
          fmt=lambda v: loc({'full': 'Full screen', 'large': 'Large', 'small': 'Small', 'card': 'Card'}[v]),
          also='ReloadSkin()', lite_values=['small', 'card'])),  # the info pages read it when they load (L_InfoBackdrop)
  (803, 'toggle', 'Show clock', 'The time in the top bar, next to the settings gear.', dict(name='lumen_no_clock', invert=True)),
  (806, 'toggle', 'Zoom on focus', 'The focused card grows a little. Off in Lite mode.',
     dict(name='lumen_no_zoom', invert=True, lite=True)),
  (807, 'toggle', 'Top 10 rank numbers', 'The big 1 to 10 numbers on the Top 10 rows.', dict(name='lumen_no_rank', invert=True)),
  (881, 'toggle', 'Lumen start picture', "The picture Kodi starts with: Kodi's logo and Lumen's name over a warm light, until Home is there. Off: Kodi's own. You see the change the next time Kodi starts. On a device where Kodi shows no picture of its own, such as CoreELEC, off means none. A splash.jpg or splash.png of yours in Kodi's media folder is never changed.",
     dict(name='lumen_no_splash', invert=True, also='NotifyAll(plugin.video.lumen,start_picture)')),  # Startup.xml, and the add-on's splash.py
  (804, 'toggle', 'Slide animations', 'Windows slide in instead of fading in. Off in Lite mode, where windows open without animation.', dict(name='slide_animations', lite=True)),
 ]),
 ('appearance', 'Corners', 'Round, soft or square, for everything or for each part of the screen.', [
  (808, 'action', 'Corners', 'Round, soft or square corners on every button, pill, card and poster. Kodi reloads the skin to change them.',
     dict(onclick=PLUGIN % 'corners', label2=[('String.IsEqual(Skin.String(lumen_corners),soft)', loc('Soft')),
                                             ('String.IsEqual(Skin.String(lumen_corners),square)', loc('Square')),
                                             ('!String.IsEqual(Skin.String(lumen_corners),soft) + !String.IsEqual(Skin.String(lumen_corners),square)', loc('Round'))])),
  (858, 'action_toggle', 'Corners for each section', 'Choose the corners of the top bar, the posters and cards, the buttons and the settings lists one by one. Off: Corners sets them all.',
     dict(selected='Skin.HasSetting(lumen_corners_custom)', onclick=PLUGIN % 'corners_custom')),
  (859, 'action', 'Tabs', "The top bar: the tabs' highlight, the search circle and the settings gear.", corners_row('tabs')),
  (860, 'action', 'Posters, cards and panels', 'Posters and episode cards with their badges and progress bars, the downloads, dialogs and panels.', corners_row('cards')),
  (861, 'action', 'Buttons and pills', "Buttons, pills and chips, the season pills, the player's buttons and its seek bar.", corners_row('buttons')),
  (862, 'action', 'Settings lists', 'The highlight of setting rows and lists, and their on/off switches and sliders.', corners_row('lists')),
 ]),
 ('playback', 'Sources', 'Before you press Play: what Lumen looks for inside the files, and how far ahead.', [
  (819, 'toggle', 'Check built-in subtitles', "The subtitles that come inside the file, not the ones from subtitle sites. Whenever Lumen looks inside a source, in the source list or from a title's info page (the two look inside rows below say when), it reads the file's subtitle tracks: a pill for each language you check. With this and Check audio tracks off, Lumen never looks inside files, in either place.",
     dict(name='lumen_srcsubs_off', invert=True)),
  (818, 'action', 'Show if files have subtitles in', 'Up to three languages to confirm among the subtitles that come inside each file. Nothing is downloaded: every source gets a pill per language, solid when the file has subtitles in it, and the line under Play on the info page counts the files with the first one. By default the Preferred language of the Subtitles section, the one Lumen turns on and downloads.',
     dict(onclick=PLUGIN % 'subs_look', enable='!Skin.HasSetting(lumen_srcsubs_off)', label2=[('String.IsEmpty(Skin.String(lumen_subs_look_label))', loc('Same as Subtitles > Preferred language')),
                                                 ('!String.IsEmpty(Skin.String(lumen_subs_look_label))', '$INFO[Skin.String(lumen_subs_look_label)]')])),
  (823, 'toggle', 'Check audio tracks', "The audio tracks inside the file: a pill in each source for each language chosen below, and the file's tracks in the panel (English 5.1, Spanish (Latino) 2.0...). Read in the same look inside the file as the built-in subtitles. Off: not shown.",
     dict(name='lumen_srcaudio_off', invert=True)),
  (824, 'action', 'Show if files have audio in', "Up to three languages to confirm among the audio tracks inside each file. It only shows, it doesn't change what plays: every source gets a pill per language, solid when the file has audio in it. By default each title's original language (from TMDb): you see at once which files keep the original audio and which are dubbed. With Check built-in subtitles off, the line under Play on the info page counts the files with the first one.",
     dict(onclick=PLUGIN % 'audio_look', enable='!Skin.HasSetting(lumen_srcaudio_off)', label2=[('String.IsEmpty(Skin.String(lumen_audio_look_label))', loc("Each title's original language")),
                                                ('!String.IsEmpty(Skin.String(lumen_audio_look_label))', '$INFO[Skin.String(lumen_audio_look_label)]')])),
  (856, 'toggle', 'Find sources ahead, on the info page', "When a title's info page opens, or you rest on a card of Continue Watching for 3 seconds, POV searches for its sources in the background and keeps them: pressing Play opens the source list straight away, or as soon as that search is over. On the info page, a line under Play says how many it found. Off in Lite mode: the searches would slow a weak device down.",
     dict(name='lumen_precheck_off', invert=True, lite=True)),
  (826, 'cycle', 'Look inside ahead, on the info page', "Once Find sources ahead has the list, Lumen also looks inside its top sources, one at a time: the source list opens knowing their subtitles and audio, and the line under Play says what it found. Also for the next episode, which Lumen finds while one plays. Each asks your debrid service for the file's link, as Play does, and reads about 1 MB. Nothing: only the search.",
     dict(name='lumen_ahead_look', values=['0', '3', '6', '8', '10'], default='6', warn=['8', '10'], enable='!Skin.HasSetting(lumen_precheck_off) + ' + CHECKS_ON,
          lite=('0', 'Disabled in Lite mode'), fmt=lambda v: loc('Nothing') if v == '0' else '%s %s' % (loc('The top'), v))),
  (825, 'cycle', 'Look inside in the source list', "When Lumen reads a source's subtitles and audio tracks (the rows above say which): it asks your debrid service for the file's link, as Play does, and reads about 1 MB. Only the one I stop on: the row you rest on in the source list. The one I stop on and the top 3 to 10: also that many sources from the top of the list as it shows them, one at a time, the one you are on first. For a Real-Debrid source it also finds out whether Real-Debrid has it.",
     dict(name='lumen_list_look', values=['0', '3', '6', '8', '10'], default='0', warn=['8', '10'], enable=CHECKS_ON,
          fmt=lambda v: loc('Only the one I stop on') if v == '0' else '%s %s' % (loc('The one I stop on and the top'), v))),
  (828, 'cycle', 'Checks per 5 minutes', "The most checks Lumen makes on each debrid service in any 5 minutes, in the source list and from the info page together; past that it waits. Each check uses one of the service's download links: TorBox gives about 100 every 5 minutes, and Play needs them too. Raising it can use up your debrid service's limits sooner: check them with your provider and plan.",
     dict(name='lumen_check_budget', values=['20', '40', '60', '80'], default='40', fmt=lambda v: v, warn=['60', '80'],
          enable=CHECKS_ON)),
  (854, 'toggle', 'Offer another source when buffering', "When a stream keeps stopping to buffer, a pill at Skip Intro's spot offers the most similar other source, which starts where you were. For sources played from Lumen's source list.",
     dict(name='lumen_buffer_off', invert=True)),
 ]),
 ('playback', 'Source list', 'What the list of sources looks like, and whether a few suggestions come before it.', [
  (898, 'action', 'Source list', 'What the list of sources looks like when you press Play. OK shows a picture of each to choose from.',
     dict(onclick='ActivateWindow(%d)' % SOURCE_LOOKS_WINDOW, label2=label2('lumen_src_look', list(SOURCE_LOOKS), 'list', lambda v: loc(SOURCE_LOOKS[v][0])))),
  (899, 'toggle', 'Show picks first', 'Before the list, up to four sources Lumen suggests, and why: the best picture, the release of your last episode, the best with your subtitles, a lighter file. Only files your debrid service has ready. A button under them opens the whole list. Off: the list opens at once.',
     dict(name='lumen_src_picks_off', invert=True)),
  (900, 'action', 'Choose picks', 'Which suggestions come before the list, and in what order: switch each one on or off and move it up or down, with a preview beside them. The speed of the one about your connection is chosen there too.',
     dict(onclick=PLUGIN % 'picks', enable='!Skin.HasSetting(lumen_src_picks_off)')),
 ]),
 ('playback', 'While watching', 'The controls over the video, Skip Intro, and the language of the audio.', [
  (831, 'toggle', 'Hide player controls automatically', 'Close the on-screen controls during playback after a few seconds without a key press.', dict(name='OSDAutoClose')),
  (832, 'cycle', 'Hide after', 'Seconds without a key press before the player controls close.',
     dict(name='OSDAutoCloseTime', values=['4', '6', '10', '15'], default='4', fmt=lambda v: '%s %s' % (v, loc('seconds')), enable='Skin.HasSetting(OSDAutoClose)')),
  (845, 'toggle', 'Back stops the video', "Back during playback stops the video, like the Stop button. Off: Kodi's way, the video keeps playing behind the menus.",
     dict(name='lumen_backstop_off', invert=True, also=PLUGIN % 'backstop')),
  (837, 'toggle', 'Skip Intro button', "While an episode's intro or recap plays, a button skips it. The times come from IntroDB and TheIntroDB, where someone has marked them. Replaces POV's Skip Intro, which Lumen switches off.",
     dict(name='lumen_skip_off', invert=True)),
  (838, 'toggle', 'Original language audio', "When a source has several audio tracks, play the one in the title's original language (from TMDb), not the file's default: English for Slow Horses even in an Italian release. Off: the file's default track.",
     dict(name='lumen_audio_default', invert=True)),
  (855, 'toggle', 'Warn when the original audio is missing', "When a source has no audio track in the title's original language (a dubbed-only release), say so as it starts. For sources played from Lumen's source list, a pill at Skip Intro's spot offers another source, with the original language first.",
     dict(name='lumen_origaudio_off', invert=True, enable='!Skin.HasSetting(lumen_audio_default)')),
 ]),
 ('playback', 'Next episode', 'When an episode ends: the card that offers the next one, and where that one comes from.', [
  (833, 'toggle', 'Up Next card', 'Near the end of an episode, a card offers the next one. A downloaded episode plays its file.',
     dict(name='lumen_upnext_off', invert=True)),
  (834, 'cycle', 'Countdown', 'The card shows when the credits start (from IntroDB / TheIntroDB), or this long before the end when they are not known. Then it counts down this long.',
     dict(name='lumen_upnext_time', values=['20', '30', '45', '60'], default='30', fmt=lambda v: '%s %s' % (v, loc('seconds')),
          enable='!Skin.HasSetting(lumen_upnext_off)')),
  (835, 'toggle', 'Play the next episode by itself', 'When the countdown ends. After three episodes in a row without a key press, the card waits for you.',
     dict(name='lumen_upnext_noauto', invert=True, enable='!Skin.HasSetting(lumen_upnext_off)')),
  (836, 'cycle', "Next episode's source", "Choose from the list: Lumen's source list opens. Pick automatically: Lumen plays the top cached source, the release that had subtitles in your language in the last episode first.",
     dict(name='lumen_upnext_auto', bool=True, labels=('Pick automatically', 'Choose from the list'), enable='!Skin.HasSetting(lumen_upnext_off)')),
 ]),
 ('subtitles', 'Finding them', 'Your language, and the sites Lumen searches.', [
  (843, 'action', 'Preferred language', "The language of Lumen's subtitles: the track turned on at the start, the search online and the subtitles for downloads. Kodi's list, with Spanish split in two, Latin American and Spain, and Chinese in two, Simplified and Traditional; for those and Portuguese, the other variant when yours isn't there. Follow Kodi's setting: Kodi's preferred subtitle language; set to Original language, each title's own.",
     dict(onclick=PLUGIN % 'subs_lang', label2=[('String.IsEmpty(Skin.String(lumen_subs_lang_label))', loc('Spanish (Latin America)')),
                                                ('!String.IsEmpty(Skin.String(lumen_subs_lang_label))', '$INFO[Skin.String(lumen_subs_lang_label)]')])),
  (857, 'action', 'Subtitle sites', 'Where Lumen looks for subtitles online: OpenSubtitles (with or without an account), SubDL and Subsource with your API keys.',
     dict(onclick=PLUGIN % 'subsites', label2='$INFO[Skin.String(lumen_subsites_label)]')),
  (839, 'toggle', 'Choose the subtitle track', 'At the start of playback, turn on full subtitles in your subtitle language, not a forced track. With audio in that language, only forced subtitles show.',
     dict(name='lumen_subs_pick_off', invert=True)),
  (840, 'toggle', 'Find subtitles online', "When a stream or one of your own files has no subtitles in your subtitle language, search your subtitle sites and turn on the best match.",
     dict(name='lumen_streamsubs_off', invert=True)),
 ]),
 ('subtitles', 'How they look', 'The size, the colour and the place of the text. The picture above shows it.', [
  (846, 'action', 'Size', "The size of the subtitle text. These rows set Kodi's own subtitle settings, so Kodi's dialogs show the same values.",
     dict(onclick=PLUGIN % 'subs_style&amp;row=size', label2='$INFO[Window(Home).Property(lumen.subst.size)]')),
  (847, 'action', 'Text colour', 'The colour of the subtitle text.',
     dict(onclick=PLUGIN % 'subs_style&amp;row=color', label2='$INFO[Window(Home).Property(lumen.subst.color)]')),
  (848, 'action_toggle', 'Bold', 'Bold text, easier to read from the couch.',
     dict(onclick=PLUGIN % 'subs_style&amp;row=bold', selected='!String.IsEmpty(Window(Home).Property(lumen.subst.bold))')),
  (849, 'action', 'Background', 'Outline: a dark edge around each letter. Shadow: a soft shadow behind them. Box: a dark box behind each line, the easiest to read over bright scenes.',
     dict(onclick=PLUGIN % 'subs_style&amp;row=background', label2='$INFO[Window(Home).Property(lumen.subst.background)]')),
  (850, 'action', 'Outline', 'How thick the dark edge around the letters is. Not used with the box background.',
     dict(onclick=PLUGIN % 'subs_style&amp;row=outline', label2='$INFO[Window(Home).Property(lumen.subst.outline)]',
          enable='String.IsEmpty(Window(Home).Property(lumen.subst.box))')),
  (851, 'action', 'Position', 'How far above the bottom of the picture subtitles sit. Raise them if your TV cuts off the edge of the picture. Kodi changes it only when nothing is playing.',
     dict(onclick=PLUGIN % 'subs_style&amp;row=position', label2='$INFO[Window(Home).Property(lumen.subst.position)]', enable='!Player.HasVideo')),
  (852, 'action_toggle', 'Styled subtitles', 'Some subtitles (ASS, common in anime) bring their own fonts and colours. On: they get the look above too. Off: they keep their own.',
     dict(onclick=PLUGIN % 'subs_style&amp;row=styled', selected='!String.IsEmpty(Window(Home).Property(lumen.subst.styled))')),
  (853, 'action', 'Reset the subtitle look', "Kodi's defaults for size, colour, bold, background, outline and position.",
     dict(onclick=PLUGIN % 'subs_style&amp;row=reset')),
 ]),
 ('downloads', 'What and where', 'The folders, and what comes with a download.', [
  (841, 'action_toggle', 'Enable downloads', 'Off hides your downloads and every download option. Files already downloaded stay.',
     dict(onclick=PLUGIN % 'toggle_downloads', selected='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (866, 'action', 'Download folder', 'Where new downloads go: a folder on this device. Downloads already done stay where they are.',
     dict(onclick=PLUGIN % 'dl_folder', label2='$INFO[Window(Home).Property(lumen.dl.root)]',
          enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (867, 'action', 'TV folder', 'Where new episode downloads go. Same as the download folder unless you choose one: TV on a USB drive, for example.',
     dict(onclick=PLUGIN % 'dl_folder&amp;kind=tv', label2='$INFO[Window(Home).Property(lumen.dl.root_tv)]', enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (842, 'toggle', 'Download subtitles automatically', 'Look for subtitles in your subtitle language once a download finishes, on your subtitle sites.',
     dict(name='lumen_subs_off', invert=True, enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (872, 'toggle', 'Notify when a download finishes', 'A short message when a download is ready. During a video it waits until playback stops.',
     dict(name='lumen_dl_notify_off', invert=True, enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
 ]),
 ('downloads', 'When and how fast', 'How many at once, at what speed, and at what hours.', [
  (868, 'cycle', 'Downloads at the same time', 'How many downloads run together. One finishes each title sooner; more use the connection better when a site is slow.',
     dict(name='lumen_dl_concurrent', values=['1', '2', '3'], default='1', fmt=lambda v: v, enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (869, 'cycle', 'Speed limit', 'The most all downloads together may use, so streaming and the rest of the house keep their share.',
     dict(name='lumen_dl_limit', values=['0', '1', '2', '5', '10', '20'], default='0',
          fmt=lambda v: loc('No limit') if v == '0' else '%s MB/s' % v, enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (870, 'toggle', 'Pause downloads while playing', 'Downloads wait while something plays, so they never compete with the stream. Off: they keep going.',
     dict(name='lumen_dl_keep_playing', invert=True, enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (871, 'cycle', 'Download hours', 'Downloads only run between these hours; the rest wait in the queue. Mostly for a CoreELEC box or a device that keeps Kodi running: elsewhere Kodi has to be open then. Any time: whenever something is queued.',
     dict(name='lumen_dl_hours', values=['any', '22-07', '00-08', '01-07', '02-06'], default='any',
          fmt=lambda v: loc('Any time') if v == 'any' else '%s:00 – %s:00' % tuple(v.split('-')), enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
 ]),
 ('downloads', 'Automatic', "New episodes of the shows you choose, and missing movies of your collections, downloaded by themselves. Turn a show on with Auto-download on its page or in its card's menu; for movies, open a collection in the Library tab.", [
  (882, 'action', 'Shows and movies', "What downloads by itself, and how it is doing: shows, with either their new episodes or always the next ones you haven't watched, and the missing movies of your collections that you asked for. Kodi has to be open: that is when it looks for them.",
     dict(onclick=PLUGIN % 'follow_list', label2=[('!String.IsEmpty(Window(Home).Property(lumen.follow.count))', '$INFO[Window(Home).Property(lumen.follow.count)]'),
                                                  ('String.IsEmpty(Window(Home).Property(lumen.follow.count))', loc('None yet'))], enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (883, 'cycle', 'Quality', 'The best quality to take for an automatic download. What is not there in that quality is taken in the next one below.',
     dict(name='lumen_auto_quality', values=['1080p', '720p', '4K'], default='1080p', fmt=lambda v: v, enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (884, 'cycle', 'Largest episode', 'The largest file to take for one episode. Larger ones are left out, also when nothing else is there yet: then Lumen looks again later.',
     dict(name='lumen_auto_size', values=['4', '8', '15', '0', '1', '2'], default='4', fmt=lambda v: loc('No limit') if v == '0' else '%s GB' % v, enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (888, 'cycle', 'Largest movie', 'The largest file to take for a movie. Larger ones are left out, also when nothing else is there yet: then Lumen looks again later.',
     dict(name='lumen_auto_size_movie', values=['15', '25', '40', '0', '4', '8'], default='15', fmt=lambda v: loc('No limit') if v == '0' else '%s GB' % v, enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
 ]),
 ('downloads', 'Space', "What to do when the disk fills up. Only downloads are ever deleted, never your own library's files.", [
  (885, 'action', 'Free up space', 'A list of your downloads, with those you watched already ticked. Nothing is deleted before you say so.',
     dict(onclick=PLUGIN % 'space', label2='$INFO[Window(Home).Property(lumen.dl.free)]', enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (873, 'cycle', 'Delete watched downloads', 'Downloads you watched are deleted from the disk this long after watching them, subtitles included. When space is needed: only when an automatic download has no room, those watched longest ago first, and no more than it needs. Never: they stay until you delete them.',
     dict(name='lumen_dl_autodelete', values=['0', 'space', '1', '7', '30'], default='0',
          fmt=lambda v: loc({'0': 'Never', 'space': 'When space is needed', '1': 'After 1 day', '7': 'After a week', '30': 'After a month'}[v]), enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
  (844, 'cycle', 'Keep free space', 'New downloads are refused if they would leave less than this free on the disk.',
     dict(name='lumen_keep_free', values=['5', '10', '20', '50'], default='10', fmt=lambda v: '%s GB' % v,
          enable='!String.IsEmpty(Window(Home).Property(lumen.dl.enabled))')),
 ]),
]


def group_id(n):
    """A tab's grouplist (its scroll bar: + 9): 600, 610... below the rows' 800s."""
    return 600 + n * 10


NO_POSTER = 'String.IsEmpty(Window(Home).Property(%s))' % POSTER
of_poster = lambda key: 'String.IsEqual(Window(Home).Property(%s),%s)' % (POSTER, key)
L = []
w = L.append
w('<?xml version="1.0" encoding="UTF-8"?>')
w('<!-- Generated by tools/build_settings.py: Lumen\'s settings page (Configure skin, and the first row of Settings). -->')
w('<window>')
w('\t<defaultcontrol always="true">9000</defaultcontrol>')
# each only in the section that shows it: a plugin call is another Python to start, just as the page moves in
w('\t<onload condition="%s">%s</onload>' % (of_poster('subtitles'), PLUGIN % 'subs_style&amp;row=show'))
w('\t<onload condition="%s">%s</onload>' % (of_poster('home'), PLUGIN % 'mdblist_quota'))  # Rows > MDBList usage: up to date when older than 10 minutes
# opened from elsewhere (Configure skin, in Kodi's Interface section), so on no poster: to the posters
w('\t<onload condition="%s">ReplaceWindow(settings)</onload>' % NO_POSTER)
w('\t<onload condition="%s">SetFocus(%d,0,absolute)</onload>' % (NO_POSTER, 9001))
# after a change that reloads the skin (Backdrop size, Performance, Corners): back on the tab and row it was made on. The two last
# digits of the tab's button: plugin.video.lumen lumen/config.py come_back() writes them too
w('\t<onload condition="!String.IsEmpty(Skin.String(lumen_return_cat))">SetFocus(%d$INFO[Skin.String(lumen_return_cat)])</onload>' % (LUMEN_PILLS // 100))
w('\t<onload condition="!String.IsEmpty(Skin.String(lumen_return_row))">SetFocus($INFO[Skin.String(lumen_return_row)])</onload>')
# only when there is something to reset: Kodi writes all of its settings to disk each time, before the page shows
# and only when Home is there: else the page opens once more (builds_home), and goes to that row then
BUILT = ' + Skin.TimerIsRunning(lumen_home)'
w('\t<onload condition="!String.IsEmpty(Skin.String(lumen_return_cat))' + BUILT + '">Skin.Reset(lumen_return_cat)</onload>')
w('\t<onload condition="!String.IsEmpty(Skin.String(lumen_return_row))' + BUILT + '">Skin.Reset(lumen_return_row)</onload>')
for e in builds_home('skinsettings', when='!' + NO_POSTER):
	L.extend(e.lines(1))
L.extend(page_opens(FROM_HUB).lines(1))
AT_UNLOAD = len(L)  # light_left()'s, below
w('\t<controls>')


# Kodi loads this window from its XML every time it opens (its own sections only once), and all of it before the first picture. So what only one of
# the posters needs is an include of its own, and Kodi reads just the one of the poster that was opened: {name: lines}, in Includes_LumenSettings.xml
PARTS = {}


def part(name, key, since, depth):
    """The lines since that place become an include that is there only for that poster."""
    new = name not in PARTS
    PARTS.setdefault(name, []).extend(L[since:])
    del L[since:]
    if new:
        w('\t' * depth + '<include condition="%s">%s</include>' % (of_poster(key), name))


def put(*elements, depth=2):
    for e in elements:
        L.extend(e.lines(depth))


# the first page's posters of Lumen's settings: each opens on the first of its tabs
POSTERS = HUB[0][1]
KEYS = [tab[0] for tab in TABS]
assert [(key, at) for key, _, _, at, _, _ in POSTERS] == [(key, KEYS.index(key)) for key in dict.fromkeys(KEYS)], 'build_pages.py: HUB and TABS'
assert KEYS == sorted(KEYS, key=KEYS.index), "a poster's tabs are together"
assert 10 <= LUMEN_PILLS % 100 and LUMEN_PILLS % 100 + len(TABS) <= 100, 'lumen_return_cat is two digits'
here = lambda n: 'ControlGroup(9000).HasFocus(%d)' % (LUMEN_PILLS + n)  # the group keeps its last button while the rows have the focus
LOOKS = [tab[1] for tab in TABS].index('How they look')
# while downloads are off every row of these tabs is greyed out (the switch is in the first one): OK on them would leave the focus nowhere
GREYED, DOWNLOADS_OFF = ('When and how fast', 'Automatic', 'Space'), 'String.IsEmpty(Window(Home).Property(lumen.dl.enabled))'
LOOK = 'String.IsEmpty(Window(Home).Property(lumen.subst.argb))'  # the add-on hasn't said how subtitles look yet


def look(x, y, w_, h):
    """How subtitles look now, on a picture: the bottom middle of the screen at 0.6 of its size (plugin.video.lumen
    lumen/subsstyle.py writes the values). Kodi's font for them is another; the size, colour, weight, edge and place are theirs."""
    prop = lambda name: 'Window(Home).Property(lumen.subst.%s)' % name
    snap = lambda effect, end, cond, **more: E('animation', 'Conditional', effect=effect, end=end, time='1', condition=cond, **more)

    def bands(name, steps):
        """[(below this value or None, what then)] as [(condition, what then)]"""
        out, floor = [], None
        for top, then in steps:
            cond = [] if floor is None else ['!Integer.IsLess(%s,%d)' % (prop(name), floor)]
            out.append((' + '.join(cond + ([] if top is None else ['Integer.IsLess(%s,%d)' % (prop(name), top)])), then))
            floor = top
        return out
    colour = '$INFO[%s]' % prop('argb')
    back = lambda *values: ' | '.join('String.IsEqual(%s,%d)' % (prop('back'), v) for v in values)
    kinds = []
    for bold, font, size in ((False, 'L_Search', 34), (True, 'L_PageTitle', 44)):
        # wider than the picture: they are drawn at full size and then zoomed out
        text = lambda dx, dy, col, cond=None: label(dx - 200, h - 44 + dy, w_ + 400, 60, font, col, loc('The sea was never this quiet.'), None, 'center', vis(cond))
        edges = [control('group', vis(cond), *[text(dx * d * size / 34, dy * d * size / 34, 'FF000000') for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy])
                 for cond, d in bands('edge', [(20, 1), (32, 2), (None, 3)])]
        kinds.append(control('group', vis(('!' if bold else '') + 'String.IsEmpty(%s)' % prop('bold')),
            *[snap('zoom', '%d' % round(100 * px / 58 * 34 / size), cond, start='100', center='%d,%d' % (w_ // 2, h)) for cond, px in bands('px', [(38, 34), (46, 42), (54, 50), (None, 58)])],
            control('group', vis(back(0)), *edges),
            text(3, 3, 'C0000000', back(1)),
            control('grouplist', *box(-200, h - 40, w_ + 400, 52), E('orientation', 'horizontal'), E('align', 'center'), vis(back(2, 3)),
                    control('button', E('width', 'auto'), E('height', 52), E('font', font), E('align', 'center'), E('aligny', 'center'), E('textoffsetx', 14),
                            E('textcolor', '00FFFFFF'), E('texturefocus'), E('texturenofocus', 'lumen/white.png', colordiffuse='D9000000'),
                            E('label', loc('The sea was never this quiet.')), E('enable', 'true'))),
            text(0, 0, colour)))
    return turns(control('group', *box(x, y, w_, h), vis('%s + !%s' % (here(LOOKS), LOOK)), image(0, 0, w_, h, 'lumen/card_scene.png'),
                   control('group', *[snap('slide', '0,-%d' % up, cond) for cond, up in bands('up', [(4, 13), (8, 32), (13, 65), (None, 104)])], *kinds)), name='L_TabCrossfades')


IN_TABS = 'ControlGroup(9000).HasFocus()'


def reached(n):
    """For tab_line: the n-th row in sight, or a later one, has the light, in whichever tab's rows are there."""
    return ' | '.join('[Control.IsVisible(%d) + Integer.IsGreater(Container(%d).Position,%d)]' % (group_id(pos), group_id(pos), n - 1)
                      for pos, (_, _, _, items) in enumerate(TABS) if len(items) > n) or 'false'


ROWS_LIT = 'ControlGroup(10000).HasFocus()', reached
L[AT_UNLOAD:AT_UNLOAD] = [line for e in light_left(9000, IN_TABS, wide=True, rows=ROWS_LIT) for line in e.lines(1)]
# the tab in the n-th place of its poster, from 0, or a later one, had the focus last: true at once, where Kodi knows the place only after the first picture
KEPT = [' | '.join(here(m) for m, key in enumerate(KEYS) if m - KEYS.index(key) >= n) for n in range(1, max(map(KEYS.count, KEYS)))]
BAR, NAMES = over_rows(tab_line(9000, 10000, IN_TABS, wide=True, rows=ROWS_LIT, row=0, kept=KEPT, *[
    tab(LUMEN_PILLS + n, E('label', loc(name)), E('altlabel', '[COLOR lumen_text]%s[/COLOR]' % loc(name)), E('usealttexture', '%s + !ControlGroup(9000).HasFocus()' % here(n)),
        E('onclick', 'SetFocus(10000)', condition='!' + DOWNLOADS_OFF if name in GREYED else None), vis(of_poster(key)), focused='$VAR[L_InkTab]', wide=True)
    for n, (key, name, _, _) in enumerate(TABS)]))
HELP = help_beside('$VAR[LumenSettingHelp]')
HELP.children.append(use_if('!' + LITE, 'L_TabHelp', of='9000'))
put(*lit_page('L_LightLumen', [(key, of_poster(key)) for key, *_ in POSTERS]),
    turns(control('group', vis('!%s | %s' % (here(LOOKS), LOOK)), *art_above('$VAR[LumenPosterArt]')), name='L_TabCrossfades'),
    use_if(of_poster(TABS[LOOKS][0]), 'L_LumenLook'),
    label(40, 48, 900, 40, 'L_Header', 'lumen_text_dim', '$LOCALIZE[5]'), CLOCK,
    page_title('$VAR[LumenPosterName]'), which_way(9000)[0],
    *arrives(FROM_HUB, HELP, *BAR))
# each tab's rows have their own bar (a shared one keeps the last tab's length), right of them
for n, (key, *_) in enumerate(TABS):
    mark = len(L)
    put(*arrives(FROM_HUB, use('L_ScrollBar', id=str(group_id(n) + 9), of=str(group_id(n)), left='1300', top=str(ROWS_Y + 4), height=str(ROWS_H - 8))))
    part('L_LumenBars_' + key, key, mark, 2)
PARTS['L_LumenLook'] = [line for e in arrives(FROM_HUB, look(BESIDE_X, PILLS_Y, BESIDE_W, 248)) for line in e.lines(2)]  # it ends where the other tabs' drawing does
ROWS = dict(left=40, top=ROWS_Y, width=ROWS_W)  # a row's switch sits 36 px in from its right end
w('\t\t<control type="group" id="10000">')
w('\t\t\t<left>%(left)d</left><top>%(top)d</top>' % ROWS)
L.extend(arrives(FROM_HUB, E('control', type='group'), spread=True)[0].children[0].lines(3))
# one set of clocks for all of them: only one is there at a time
L.extend(switch_clocks().lines(3))
places = [' | '.join('[%s]' % in_place(gid, 'ControlGroup(%d).HasFocus()' % gid, which) for gid in map(group_id, range(len(TABS)))) for which in ('Odd', 'Even')]
L.extend(ink_clocks('0', 'ControlGroup(10000).HasFocus()', *places, '![%s]' % IN_TABS).lines(3))
helps = []
for pos, (key, name, _, items) in enumerate(TABS):
    gid, mark = group_id(pos), len(L)
    L.extend(row_light(gid, 0, 0, ROWS['width'], 76, ('Position', '0,80'), shown='ControlGroup(%d).HasFocus()' % gid, comes='![%s]' % IN_TABS, group=True).lines(3))
    if any(kind in ('toggle', 'action_toggle') for _, kind, *_ in items):
        # not on a greyed-out row, which only says why it can't be turned
        greyed = [spec['held'][2] for *_, spec in items if spec.get('held')]
        L.extend(switch_moves(gid, 0, 0, ROWS['width'], 76, 80, ' + '.join(['ControlGroup(%d).HasFocus()' % gid, *['!Control.HasFocus(%d)' % n for n in greyed]])).lines(3))
    w('\t\t\t<control type="grouplist" id="%d">' % gid)
    w('\t\t\t\t<top>0</top><left>0</left><width>%(width)d</width><height>%(height)d</height><itemgap>4</itemgap><pagecontrol>%(bar)d</pagecontrol>' % dict(ROWS, height=ROWS_H, bar=gid + 9))
    w('\t\t\t\t<onup>9000</onup><ondown>%d</ondown><onback>9000</onback>' % gid)  # Back: build_pages.py to_tabs()
    w('\t\t\t\t<visible>%s</visible>' % here(pos))
    # from one tab to the next (build_pages.py turn_includes); only among its own poster's
    L.extend(turns(control('group'), *[' | '.join(here(n) for n, tab_ in enumerate(TABS) if tab_[0] == key and side(n, pos)) for side in (int.__lt__, int.__gt__)]).children[-1].lines(4))
    for iid, kind, label, help_, spec in items:
        helps.append((iid, loc(help_) + spec.get('help_more', '')))
        ctype = 'radiobutton' if kind in ('toggle', 'action_toggle') else 'button'
        w('\t\t\t\t<control type="%s" id="%d">' % (ctype, iid))
        w('\t\t\t\t\t<label>%s</label>' % loc(label))
        if ctype == 'radiobutton':
            w('\t\t\t\t\t<include content="L_SettingToggle"><param name="width" value="%d" /><param name="switchx" value="%d" /><param name="ink" value="$VAR[L_InkFar]" /><param name="switch" value="$VAR[L_SwitchFar]" /></include>'
              % (ROWS['width'], ROWS['width'] - 36 - 72))
        else:
            w('\t\t\t\t\t<include content="L_SettingRow"><param name="width" value="%d" /><param name="ink" value="$VAR[L_InkFar]" /></include>' % ROWS['width'])
        if kind == 'toggle' and spec.get('lite'):
            # turned off by Lite mode: shows Off there, and OK says why instead of changing it
            sel = ('!' if spec.get('invert') else '') + 'Skin.HasSetting(%s)' % spec['name']
            w('\t\t\t\t\t<selected>[%s] + !%s</selected>' % (sel, LITE))
            w('\t\t\t\t\t<onclick condition="%s">Notification(Lumen,%s,3000)</onclick>' % (LITE, loc('Disabled in Lite mode')))
            w('\t\t\t\t\t<onclick condition="!%s">Skin.ToggleSetting(%s)</onclick>' % (LITE, spec['name']))
        elif kind == 'toggle':
            sel = ('!' if spec.get('invert') else '') + 'Skin.HasSetting(%s)' % spec['name']
            w('\t\t\t\t\t<selected>%s</selected>' % sel)
            w('\t\t\t\t\t<onclick>Skin.ToggleSetting(%s)</onclick>' % spec['name'])
            if spec.get('also'):
                w('\t\t\t\t\t<onclick>%s</onclick>' % spec['also'])
            if spec.get('held'):
                w('\t\t\t\t\t<visible>!%s</visible>' % escape(spec['held'][0]))
        elif kind == 'action_toggle':
            w('\t\t\t\t\t<selected>%s</selected>' % escape(spec['selected']))
            w('\t\t\t\t\t<onclick>%s</onclick>' % spec['onclick'])
        elif kind == 'action':
            w('\t\t\t\t\t<onclick>%s</onclick>' % spec['onclick'])
            if isinstance(spec.get('label2'), str):
                w('\t\t\t\t\t<label2>%s</label2>' % escape(spec['label2']))
            elif spec.get('label2'):
                w('\t\t\t\t\t<label2>$VAR[LumenSetting%d]</label2>' % iid)
        elif kind == 'cycle':
            if spec.get('bool'):
                w('\t\t\t\t\t<onclick>Skin.ToggleSetting(%s)</onclick>' % spec['name'])
                on, off = spec.get('labels', ('Spain', 'Latin American'))
                spec['label2'] = [('Skin.HasSetting(%s)' % spec['name'], loc(on)), ('!Skin.HasSetting(%s)' % spec['name'], loc(off))]
            else:
                only = ''
                if spec.get('lite'):  # held by Lite mode: shows its value there, and OK says why instead of stepping
                    only = ' condition="!%s"' % LITE
                    head = loc(spec['lite'][2]) if len(spec['lite']) > 2 else 'Lumen'  # (shown value, note[, heading])
                    w('\t\t\t\t\t<onclick condition="%s">Notification(%s,%s,4000)</onclick>' % (LITE, head, loc(spec['lite'][1])))
                w('\t\t\t\t\t<onclick%s>Skin.SetString(%s,$VAR[LumenNext%d])</onclick>' % (only, spec['name'], iid))
                if spec.get('also'):
                    if 'ReloadSkin' in spec['also']:  # come back to this row (the window's onload)
                        w('\t\t\t\t\t<onclick%s>Skin.SetString(lumen_return_cat,%d)</onclick>' % (only, LUMEN_PILLS % 100 + pos))
                        w('\t\t\t\t\t<onclick%s>Skin.SetString(lumen_return_row,%d)</onclick>' % (only, iid))
                    for what in RELOAD if 'ReloadSkin' in spec['also'] else [spec['also']]:
                        w('\t\t\t\t\t<onclick%s>%s</onclick>' % (only, what))
                if spec.get('warn'):  # a step that raises it past the default: say what it can cost
                    when = warn_when(spec) if not spec.get('lite') else '!%s + [%s]' % (LITE, warn_when(spec))
                    w('\t\t\t\t\t<onclick condition="%s">Notification(Lumen,%s,10000)</onclick>' % (escape(when), loc("This can use up your debrid service's limits sooner. Check your plan.")))
                spec['next'] = cycle_next(spec['name'], spec['values'], spec['default'])
                spec['label2'] = label2(spec['name'], spec['values'], spec['default'], spec['fmt'])
                if spec.get('without'):  # a value that is only there under a condition: else it is left out, and shows (and counts) as the default
                    gone, there = spec['without']
                    left = [v for v in spec['values'] if v != gone]
                    spec['next'] = [('!%s + %s' % (there, cond), v) for cond, v in cycle_next(spec['name'], left, spec['default'])] + [('!%s' % there, left[1])] + spec['next']
                    spec['label2'] = [('!%s + String.IsEqual(Skin.String(%s),%s)' % (there, spec['name'], gone), spec['fmt'](spec['default']))] + spec['label2']
                if spec.get('lite_values'):  # Lite steps through these only; another value shows (and counts) as the first
                    lv, n = spec['lite_values'], spec['name']
                    others = ' + '.join('!String.IsEqual(Skin.String(%s),%s)' % (n, v) for v in lv[1:])
                    spec['next'] = [('%s + String.IsEqual(Skin.String(%s),%s)' % (LITE, n, v), lv[(i + 1) % len(lv)]) for i, v in enumerate(lv) if i] \
                        + [(LITE, lv[1 % len(lv)])] + spec['next']
                    spec['label2'] = [('%s + %s' % (LITE, others), spec['fmt'](lv[0]))] + spec['label2']
                if spec.get('lite'):
                    spec['label2'] = [(LITE, spec['fmt'](spec['lite'][0]))] + spec['label2']
            w('\t\t\t\t\t<label2>$VAR[LumenSetting%d]</label2>' % iid)
        if spec.get('enable'):
            w('\t\t\t\t\t<enable>%s</enable>' % escape(spec['enable']))
        if spec.get('visible'):
            w('\t\t\t\t\t<visible>%s</visible>' % escape(spec['visible']))
        w('\t\t\t\t</control>')
        if kind == 'toggle' and spec.get('held'):
            # held: a copy in place of the row that looks greyed out (Kodi can't focus a disabled control, so it
            # couldn't say why), shows Off, and OK says why instead of changing it
            when, note, hid = spec['held']
            helps.append((hid, loc(help_)))
            w('\t\t\t\t<control type="radiobutton" id="%d">' % hid)
            w('\t\t\t\t\t<label>%s</label>' % loc(label))
            w('\t\t\t\t\t<include content="L_SettingToggle"><param name="width" value="%d" /><param name="switchx" value="%d" /><param name="textcolor" value="lumen_disabled" /><param name="ink" value="lumen_focus_disabled" /><param name="switch" value="lumen_focus_disabled" /></include>'
              % (ROWS['width'], ROWS['width'] - 36 - 72))
            w('\t\t\t\t\t<selected>false</selected>')
            w('\t\t\t\t\t<onclick>Notification(Lumen,%s,4000)</onclick>' % loc(note))
            w('\t\t\t\t\t<visible>%s</visible>' % escape(when))
            w('\t\t\t\t</control>')
    w('\t\t\t</control>')
    part('L_LumenRows_' + key, key, mark, 3)
w('\t\t</control>')
put(which_way(9000)[1], use_if('!' + LITE, 'L_Wave'), *arrives(FROM_HUB, *NAMES), leaves(0), *reload_sign())
w('\t</controls>')
L.append('</window>')
xml = '\n'.join(L)


def chooser(title, name, views, number, art, row=None):
    """A window with the looks of something side by side, each drawn small (setting_art.py), with its name and what it is: {value of the skin string: (name, about)}. It opens
    on the one in use; OK on another changes to it. row: Kodi has to load the skin again for it, and the settings come back to that row, which this was opened from."""
    w_, h, gap, pad, now = 412, 232, 28, 48, 'Skin.String(%s)' % name
    step, panel_h = w_ + gap, 640
    panel_w = len(views) * step - gap + 2 * pad
    pos = row and next(n for n, tab_ in enumerate(TABS) if any(r_[0] == row for r_ in tab_[3]))
    chosen = lambda key: '[String.IsEqual(%s,%s)%s]' % (now, key, ' | String.IsEmpty(%s)' % now if key == next(iter(views)) else '')
    items = [E('item', E('label', loc(shown)), E('label2', '$LOCALIZE[%d]' % about), E('icon', 'lumen/settings/view_%s%s.png' % (art, key)), E('property', key, name='key'),
               # closed at once: the loading sign is there with the next picture (reload_sign), and nothing of this when the skin goes
               E('onclick', 'Dialog.Close(%d)' % number, condition=chosen(key)),
               *[E('onclick', what, condition='!' + chosen(key)) for what in ((
                   RELOAD[0], 'Dialog.Close(%d,true)' % number, 'Skin.SetString(lumen_return_cat,%d)' % (LUMEN_PILLS % 100 + pos), 'Skin.SetString(lumen_return_row,%d)' % row,
                   'Skin.SetString(%s,%s)' % (name, key), RELOAD[1]) if row else ('Skin.SetString(%s,%s)' % (name, key), 'Dialog.Close(%d)' % number))], id=n) for n, key in enumerate(views, 1) for shown, about in (views[key],)]
    used = 'String.IsEqual(ListItem.Property(key),%s) | String.IsEmpty(%s) + String.IsEqual(ListItem.Property(key),%s)' % (now, now, next(iter(views)))

    def card(on):
        words = 'lumen_text' if on else 'lumen_text_dim'
        return [image(10, 10, w_, h, '$INFO[ListItem.Icon]', None if on else 'B3FFFFFF'),
                _label(12, h + 30, w_ - 4, 40, 'L_Header', words, '$INFO[ListItem.Label]'),
                control('group', *box(w_ - 162, h - 42, 160, 40), vis(used), image(0, 0, 160, 40, 'lumen/chip9.png', 'E60B0B0F', '9'), _label(0, 0, 160, 40, 'L_SrcL2', 'FFFFFFFF', '$LOCALIZE[31120]', None, 'center')),
                control('textbox', *box(12, h + 79, w_ - 4, 210), E('font', 'L_Plot'), E('textcolor', 'lumen_text_dim'), E('label', '$INFO[ListItem.Label2]'))]
    glide = [use_if(lite, 'L_GlideStep', at=' | '.join('Container(3).Position(%d)' % k for k in range(n, len(views))), by='%d,0' % step, time=time)
             for lite, time in (('!' + LITE, 180), (LITE, 1)) for n in range(1, len(views))]
    lst = control('list', *box(pad - 10, 106, len(views) * step, 530), E('orientation', 'horizontal'), E('onup', 'noop'), E('ondown', 'noop'), E('onleft', 'noop'), E('onright', 'noop'),
                  E('itemlayout', *card(False), width=step, height=530), E('focusedlayout', *card(True), width=step, height=530), E('content', *items), id=3)
    ring = image(pad - 10, 106, w_ + 20, h + 20, 'lumen/ring_landscape.png', None, '30', None, *glide)
    window = E('window', E('defaultcontrol', 3, always='true'), E('include', 'L_DialogOpen'), *[E('onload', 'SetFocus(3,%d,absolute)' % n, condition=chosen(key)) for n, key in enumerate(views)],
             E('controls', E('include', 'L_Dim'), control('group', *box((1920 - panel_w) // 2, (1080 - panel_h) // 2, panel_w, panel_h), E('include', 'L_PanelIn'),
               use('L_Panel', width=str(panel_w), height=str(panel_h)), control('group', E('include', 'L_PanelIn1'), heading(pad, 36, panel_w - 2 * pad, None, loc(title)), lst, ring))),
             type='dialog', id=str(number))
    if row:
        window.leaves_when = 'String.IsEmpty(Window(Home).Property(%s))' % RELOADS  # its dark isn't left behind then: the sign has its own
    return window


# label2 values and the help line are <variable>s, which live in an includes file
var = ['<?xml version="1.0" encoding="UTF-8"?>', '<!-- Generated by tools/build_settings.py -->', '<includes>']
for name, lines in PARTS.items():
    var += ['\t<include name="%s">' % name, *lines, '\t</include>']
for _, _, _, items in TABS:
    for iid, kind, label, help_, spec in items:
        if spec.get('label2') and not isinstance(spec['label2'], str):
            var.append('\t<variable name="LumenSetting%d">' % iid)
            for cond, text in spec['label2']:
                var.append('\t\t<value condition="%s">%s</value>' % (escape(cond), escape(text)))
            var.append('\t</variable>')
        if spec.get('next'):
            var.append('\t<variable name="LumenNext%d">' % iid)
            for cond, nxt in spec['next']:
                var.append('\t\t<value condition="%s">%s</value>' % (escape(cond), nxt))
            var.append('\t</variable>')
# Kodi's System.Language is the English name ('Spanish (Mexico)'); show languages by their own names
var.append('\t<variable name="LumenLanguageName">')
for cond, native in (('String.Contains(System.Language,Mexico)', 'Español (México)'),
                     ('String.Contains(System.Language,Argentina)', 'Español (Argentina)'),
                     ('String.IsEqual(System.Language,Spanish)', 'Español (España)'), ('String.StartsWith(System.Language,English)', 'English')):
    var.append('\t\t<value condition="%s">%s</value>' % (cond, escape(native)))  # no parentheses inside conditions
var.append('\t\t<value>$INFO[System.Language]</value>')
var.append('\t</variable>')
var.append('\t<variable name="LumenSettingHelp">')
for iid, h in helps:
    var.append('\t\t<value condition="Control.HasFocus(%d)">%s</value>' % (iid, h))
for n, (key, name, about, _) in enumerate(TABS):  # on the tabs: what this one is for
    if name in GREYED:
        var.append('\t\t<value condition="%s + %s">%s</value>' % (here(n), DOWNLOADS_OFF, loc('Downloads are off. The switch is in What and where.')))
    var.append('\t\t<value condition="%s">%s</value>' % (here(n), loc(about)))
var.append('\t</variable>')
for variable, texts in (('LumenPosterName', [(p[0], '$LOCALIZE[%d]' % p[1]) for p in POSTERS]), ('LumenPosterArt', [(p[0], 'lumen/settings/%s_art.png' % p[0]) for p in POSTERS])):
    var.append('\t<variable name="%s">' % variable)
    for key, text in texts:
        var.append('\t\t<value condition="%s">%s</value>' % (of_poster(key), text))
    var.append('\t</variable>')
for one in LIGHTS.values():
    var.extend(one.lines(1))
var.append('</includes>')
open(os.path.join(OUT, 'SkinSettings.xml'), 'w').write(xml + '\n')
open(os.path.join(OUT, 'Includes_LumenSettings.xml'), 'w').write('\n'.join(var) + '\n')
for args, file, about in (
        (('Library view', 'lumen_library_view', VIEWS, VIEWS_WINDOW, '', 829), 'LibraryView', 'the looks of the Library tab, to choose one'),
        (('Album page', 'lumen_album_page', ALBUMS, ALBUMS_WINDOW, 'album_'), 'AlbumLook', "the looks of an album's page, to choose one"),
        (('Player', 'lumen_np', PLAYERS, PLAYERS_WINDOW, 'np_'), 'PlayerLook', 'the looks of the screen of the music that plays, to choose one'),
        (('Source list', 'lumen_src_look', SOURCE_LOOKS, SOURCE_LOOKS_WINDOW, 'src_'), 'SourceLook', 'the looks of the source list, to choose one'),
        (('See all', 'lumen_all_page', ALL, ALL_WINDOW, 'all_'), 'AllLook', "the looks of the page of all albums, artists or playlists, to choose one"),
        (('Artist page', 'lumen_artist_page', ARTISTS, ARTISTS_WINDOW, 'artist_'), 'ArtistLook', "the looks of an artist's page, to choose one")):
    write('Custom_%d_Lumen%s.xml' % (args[3], file), chooser(*args), about)
print('ok')
