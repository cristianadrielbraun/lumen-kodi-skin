# Lumen

A calm, poster-first Kodi skin for films and series, and the add-on that runs it.

- **skin.lumen** is the skin. It has home rows, show, film and episode pages, a source list and player controls, and its own take on every Kodi window: dialogs, settings, the library, music, pictures, live TV and games.
- **plugin.video.lumen** is its companion add-on:
  - It builds the rows in the background from MDBList and TMDb.
  - It shows POV's sources in Lumen's list and moves to the next similar source when one fails.
  - It adds Up Next, Skip Intro, the player's track menus and Back-stops-the-video.
  - It picks subtitles in your language, from inside the file or found online (OpenSubtitles, SubDL, Subsource). The choice is any of Kodi's languages, with Spanish split into Latin American and Spain, and Chinese into Simplified and Traditional (Kodi has one of each). For those and Portuguese (Brazil and Portugal), each subtitle's variant is told from the site's data, the track's tag or the text itself, and shown on a pill. It can also follow Kodi's own setting.

Playback is POV's (plugin.video.pov). Lumen finds nothing and plays nothing by itself.

Needs Kodi 21 (Omega) or newer, on any platform: Android TV, CoreELEC/LibreELEC, Windows, Linux, macOS.

## Install

1. In Kodi, go to Settings > System > Add-ons and turn on **Unknown sources**.
2. Go to Settings > File manager > Add source, and enter the repository's address:
   `https://cristianadrielbraun.github.io/lumen-kodi-skin/`
3. Go to Add-ons > Install from zip file. Pick that source, then `repository.lumen.zip`.
4. Go to Add-ons > Install from repository > Lumen repository > Look and feel > Skin > **Lumen**.
   Kodi installs the Lumen add-on and POV with it. POV comes from its author's repository, which the Lumen repository points to.
5. Switch to the skin, and keep it when Kodi asks.

**Without a repository:** install the zips from a USB stick or a download folder, in this order:
1. POV, from its own repository
2. `plugin.video.lumen-*.zip`
3. `skin.lumen-*.zip`

The zips don't update themselves; the repository does.

## First setup

- **Accounts:** a debrid service, such as Real-Debrid, signed in from POV's My Services. This is how POV finds and plays sources.
- **MDBList: sign in** from Lumen settings > Home > MDBList account: scan the code with your phone, or enter it on mdblist.com. Being signed in to MDBList in POV is not enough: Lumen has its own sign-in. Most of Lumen's rows, plus Continue Watching and My List, come from your MDBList account, and what you watch is kept there. Until you sign in, the home page says so, and only the rows that need no account show: Top 10, Under 100 Minutes, Browse by Genre, those of your own files if you add them, and Continue Watching with what you left halfway in your own files.
- **TMDb (titles, plots, pictures): nothing to do.** Lumen uses POV's shared TMDb key. Your own free key (themoviedb.org > Settings > API) is optional, in Lumen settings > General > Metadata > TMDb key, for when the shared one is busy or stops working.
- **Subtitles online:** OpenSubtitles works with no account. For more results, add your SubDL and Subsource API keys (free, from each site's account page) in Lumen settings > Subtitles > Subtitle sites.
  - Your OpenSubtitles account (free) raises how many subtitles you can download a day: enter it in the same place.

Lumen's own settings are the first row of Settings (gear menu > Settings), or Settings > Interface > Skin > Configure skin.

## What Lumen changes outside itself

While it is installed, Lumen's service:

- **Patches a few parts of POV's code.** What you play or download in Lumen doesn't need this: Lumen runs POV's search itself, and changes nothing of POV's for it. The patches show Lumen's list and add Lumen's downloads for what starts in POV's own menus.
  - Each file is patched on its own: if a POV update changes the code of one, that one stays as POV made it, and the others are still patched.
  - POV keeps its originals next to the patched files (`*.lumen-orig`). Reinstalling POV removes the patches.
- **Turns off POV's own Skip Intro** while Lumen's is on, and turns it back on when you leave the skin.
- **Tells MDBList what you watch, instead of POV.** While Lumen is signed in to MDBList, POV's Watched Status Provider goes from MDBList to POV, and POV gets the places you stopped at from Lumen. It is set back when you sign out in Lumen settings > Home. If you use Trakt in POV, that stays as it is.
  - POV can stay signed in to MDBList, but no longer needs to be: signing out in its My Services saves part of your account's daily calls.
- **Writes a keymap** (`userdata/keymaps/lumen_back.xml`) so that Back stops the video. It is removed when you turn the setting off or switch to another skin.
- **Writes a keymap** (`userdata/keymaps/lumen_longpress.xml`). It is removed when you set Lumen settings > General > Long press a title to Kodi's menu, or switch to another skin.
  - On Home and the full-list page, a long OK press or the menu key on a card does what that setting says, and Info opens its page.
  - On Lumen's other pages, in menus, Kodi's settings and questions, and on the player's controls, OK works as soon as you press it, not when you let go. Holding it does nothing more there.
  - Back works as soon as you press it on all of Lumen's pages and menus. Holding it no longer goes Home there. In the source list and the player's controls, which open over a video, it still works when you let go.
- **CoreELEC: waits for OK and Back on some remotes.** Many Bluetooth and USB remotes repeat a key before Kodi can tell that it is held, and a press a little too long would count twice. So Lumen's service waits for those two keys on such remotes (`/dev/input`). It reads no other key, and changes nothing there.

To uninstall cleanly:
1. Sign out of MDBList in Lumen settings > Home, then switch to another skin, and wait about 10 seconds.
2. Uninstall the skin, then the Lumen add-on.
3. Reinstall POV if you want its original code back.

## Your own files

What you have in Kodi's library plays from your disk. On a film's, a show's or an episode's page, on the cards and in Up Next, Play plays your file, and **Search online** looks for sources as usual.
- **Library tab:** the drive in Home's top bar opens everything you have, Kodi's library and Lumen's downloads together. Lumen settings > Home > Library hides it.
  - **Overview:** the tab opens with tiles: what you can go on with, what came last, your movies, shows and collections, what you haven't watched, missing episodes, downloads, space and Manage. OK on one opens its section, and Back returns to the tiles. Only what you have something of has a tile. Show overview, in the same place, turns it off; the tab then opens with the sections.
  - **Library view** is how the sections look. **Tabs:** the sections as tabs, the titles as posters. **Side menu:** the sections on the left. **Details:** tabs, and the titles in a list with their year, quality and size; the one you are on has its picture and plot beside it. **Details, side menu:** both.
- **Letters:** a wall in A to Z order with 12 titles or more has its letters at the right edge. Go right from the last poster of a line: moving over the letters moves the wall, and Left or OK goes to the title. In order of year they are decades. The full lists of your library have them too, under the row.
- **Filter:** only what you haven't watched, a genre, a decade, a rating on TMDb or a length, and any of them together. For shows, also those with missing episodes. The filter stays until Kodi closes.
- **Collections:** the movies you have that belong together, when they are two or more. A collection opens with all its movies that have come out; yours have the drive.
- **Missing episodes:** those of your shows that have aired and aren't in Kodi's library or among Lumen's downloads. They are in the Manage button and in a show's menu. Choose an episode to open its page, or download what is missing of a season. Shows whose files are numbered in another way than TMDb's are left out.
- **What is in a file:** the page of a movie or an episode of yours says it under the buttons: 4K or 1080p, HDR or Dolby Vision, the sound, the languages, whether it has subtitles in yours, and the size. Lumen reads it from the first bit of the file when you open the page, and keeps it. This works for `.mkv`, `.mp4`, `.m4v`, `.mov` and `.webm`; of other files it says what Kodi knows since it played them, and what their names say.
- **Several versions:** when you have a title more than once, such as a 4K and a 1080p copy, a theatrical and an extended version, or a download and a file of your own, the button next to Play lists them. The one you choose plays, and is the one that plays from then on. Until you choose, it is the download, else the one with the best picture. If you stopped one halfway, the other offers to go on from there. The versions Kodi keeps of a movie count too.
- **Extras:** trailers, deleted scenes, interviews and making-ofs that are next to a movie have a button on its page. Lumen finds them in folders such as `Extras`, `Trailers`, `Deleted Scenes`, `Featurettes`, `Interviews` or `Behind The Scenes` inside the movie's own folder, or by the end of their names: `Heat (1995)-trailer.mkv`, `-deleted`, `-featurette`. Playing one doesn't mark the movie. Kodi sometimes takes one for another movie; Lumen leaves those out.
- **How much of a show:** its card in the Library tab and its page say how many of the episodes that have aired you have, such as 7 of 62.
- **Search:** what you have comes first, films and shows together, in a row above what TMDb finds. A part of the name is enough, without accents or punctuation, and it works without internet. The row is only there when something of yours matches.
- **Surprise:** From your library, beside Roll again, makes the dice pick only from what you have and haven't watched. It stays so until you press it again.
- **The drive on a card:** you have that film or episode in Kodi's library.
- **Rows for the home page:** New in Your Library, Not Watched in Your Library and Your Library, for films and for shows. Also Best Rated, films Under 90 Minutes, a genre or some years of what you have. Add them from Manage rows > Add a row, or from the Library tab's Manage button. They need no MDBList account.
- **Rows from TMDb:** Manage rows > Add a row > Choose from TMDb has some fifty rows for films and as many for shows: Lumen's own (the Top 10, those that follow what you watch, and some chosen by theme), what is new, the best rated, streaming services, topics, studios or networks, and genres. They need no MDBList account. Services and cinemas go by your country: Lumen settings > General > Metadata > Country.
  - **Your own ones:** choose something in the Library tab's Filter, such as comedies you haven't watched, then **Show it as a row in Movies**. The row stays when the filter is gone, and follows what you have. These, Best Rated and Under 90 Minutes include Lumen's downloads, as the tab does.
- **Only what you have:** Lumen settings > Home > Rows > Show on Home makes Movies and TV Shows show nothing but your library and Lumen's downloads: what came last, what you haven't watched, the best rated, everything, and the genres you have most of. Continue Watching, Search and Surprise keep to them too. Manage rows changes these rows; the ones you had are kept, and come back with Everything. The pages of films and people still show titles you don't have.
- **Watched marks:** what you mark in Lumen is marked in Kodi's library too, and what Kodi has as watched counts as watched in Lumen.
- **No files to try it with?** Lumen Test Library, a program add-on in the same repository, makes a pretend library of about 100 small videos named like real movies and shows, some in 4K, in two versions or with extras, and takes it all out again. For the Music tab it makes albums by artists that don't exist, or fetches real ones from the Internet Archive that are free to pass on, the ones you choose (`script.lumen.testlibrary/real.py` lists them with their licences).
- **What you started in Kodi:** a film or an episode of yours that was stopped halfway outside Lumen, before you had it or in another Kodi with the same library, is in Continue Watching and goes on from there. Of a show, also the next episode you have after the last one watched. This needs no MDBList account. What was last played more than a year ago stays out.
- **Your folders:** the Library tab's Manage button adds a folder, on this device or on the network, and looks for new files. Adding one opens Kodi's own dialogs, one after the other: the folder, then what is in it. The same is in Lumen settings > Home > Library > Folders and files.
- **New files by themselves:** once a day Lumen has Kodi go through your folders, when nothing plays and nobody uses the remote. When you connect a drive, its folders are looked at right away. Lumen settings > Home > Library > Look for new files changes how often: when Kodi starts, every 6 hours, every day or never.
- **Wrong title:** when Kodi took a file for another film, show or episode, open its card's menu and choose **Wrong title? Correct it**. You pick the right one among TMDb's, and Kodi's library has it from then on; the file isn't touched, and whether you watched it, and how far, stays. For a show you choose between all of it and one of its episodes. Leave it out takes the title out of Lumen only; the Manage button brings it back.
- **Files that are gone:** when a file was moved, renamed or deleted, its title stays in Kodi's library. The Manage button lists those titles, and takes out the ones you leave ticked. Nothing goes without asking, and a drive that isn't connected, or a server that is off, doesn't count as gone. Play says so too, when you ask for one of them.
- **What Kodi couldn't identify:** Kodi leaves a file out of its library, without a word, when it finds no title for it. The Manage button says how many there are. Choose one and Lumen looks it up on TMDb by the file's name, or by the name you type; or leave it out. What you say is kept in Lumen: nothing changes in your folders. With Kodi's library on a MySQL server Lumen can't tell which files are missing.
- **Subtitles:** a file without subtitles in your language gets them online, as a stream does. Not if you have put some beside it that don't say their language.
- **Which titles count:** those Kodi's scan gave a TMDb, IMDb or TVDB number, and those you identified. Streams that add-ons put in the library (`.strm` files) don't.

## Downloads

Lumen can download films and episodes, and whole seasons, to a folder on the device (Lumen settings > Downloads > Download folder).
- **Any Kodi:** switch them on in Lumen settings > Downloads. They run while Kodi is open; a download cut off by closing Kodi resumes when it opens again.
- **CoreELEC:** a small system service does the downloading outside Kodi, so downloads keep going while Kodi restarts or is closed. See `tools/box/`:
  - `install-downloader.sh` installs the download service (`plugin.video.lumen/resources/lib/lumen/downloader.py`, the same code Kodi runs elsewhere).
  - `install-watchdog.sh` installs an optional health watchdog.
- **By themselves:** a show's page has an **Auto-download** button, and so has its card's menu. Choose New episodes for each one that airs from then on, or the next one, three or five you haven't watched: watching one brings another. Lumen searches POV's sources out of sight, takes the best one within the quality and the size set in Lumen settings > Downloads > Automatic (1080p and 4 GB unless you change them), looks inside it first, and queues it. When there is none yet it looks again later, every few hours at first. The list of shows in the same tab says how each one is doing.
  - Kodi has to be open for it, and nothing is looked for while a video plays, while downloads are paused or outside the download hours.
  - An episode you delete isn't downloaded again.
  - Its episodes can be converted to local library by themselves: Lumen asks when you turn it on, and the show's Auto-download menu has a row to turn that on or off.
- **Convert to local library:** in the menu of a finished download, or of a whole season. It becomes a permanent file of your own library: it moves to one of the folders Kodi's library is made from, on this device or on the network, with its subtitles, and is no longer a download: Lumen never deletes it. An episode goes to its show's folder when you have the show.
  - **Download and convert to local library** does it from the start: choose it when Lumen asks about the download, and the file moves by itself once it is there, with the subtitles Lumen found for it. The menu of a download on its way has it too, or takes it back with Leave it as a download.
  - Lumen asks where, and remembers the folder. On the same disk it takes no time; to another one the file is copied, checked, and only then taken out of the downloads. It waits while a video plays, and starts the copy again if Kodi was closed halfway.
  - A small `.nfo` file goes beside it so that Kodi knows which title it is. A file that is there already is never replaced.
  - It needs downloads switched on, and doesn't work with Kodi's library on a MySQL server.
- **Free up space:** a list of your downloads, with those you watched ticked already, then what you also have in your library, then the rest. What you leave ticked is deleted after one question. It is in the downloads of the Library tab, in its Manage button, in Lumen settings > Downloads > Space, and is offered when a download doesn't fit.
  - **Delete watched downloads** in the same tab does it without you: a day, a week or a month after watching, or only when an automatic download needs the room. It is off until you choose one.
  - Only what Lumen downloaded is ever deleted, never the files of your own library.

## Building the repository

```sh
python3 tools/build_repo.py https://cristianadrielbraun.github.io/lumen-kodi-skin/
```

This writes `dist/repo/`. Upload that folder as it is: GitHub Pages, any web server, or a folder on your network. It contains:
- the zips
- `addons.xml` and `addons.xml.md5`
- `repository.lumen.zip`
- an `index.html` for Kodi's file manager

Every push to `main` builds it and publishes it to GitHub Pages (`.github/workflows/repository.yml`).

To release an update, bump `version` in the add-on's `addon.xml`, replace its `<news>` with what is new in that version only (Kodi shows all of it), add the same line at the top of the add-on's `changelog.txt`, and push to `main`. Without a new version, Kodi won't offer the update.

## Development

Several skin files are generated. Edit the generator, then run it:

| File | Generator |
|---|---|
| `Home.xml`, `Includes_LumenSlots.xml` and `Includes_LumenHomeTabs.xml`, the movement from tab to tab | `tools/build_home.py` |
| The other styles of the rows of Movies and TV Shows (`Includes_LumenRowStyles.xml`), read only when a row has one. The styles themselves are listed in `lumen/rowstyles.py`. A Top 10's style and numbers together make one look (`LOOKS` there); the movements of each to a page and to the full list are in a file of its own (`Includes_LumenTripStyle<Look>.xml`), read only while a row has it. Run it before `build_home.py` | `tools/build_row_styles.py` |
| Home's Library tab (`Includes_LumenLibraryTab.xml`) | `tools/build_library_tab.py` |
| `SkinSettings.xml` and `Includes_LumenSettings.xml` | `tools/build_settings.py` |
| `Includes_LumenTracks.xml` | `tools/build_osd_tracks.py` |
| The season row | `tools/build_season_row.py` |
| `Defaults.xml`, `Font.xml`, `Timers.xml` | `tools/build_foundation.py` |
| The dialogs (`Dialog*.xml`, `FileBrowser.xml`, `Pointer.xml`...) and `Includes_LumenCore.xml`, `Includes_LumenDialogs.xml` | `tools/build_dialogs.py` |
| Kodi's settings and add-on windows (`Settings*.xml`, `AddonBrowser.xml`...) and `Includes_LumenPages.xml` | `tools/build_pages.py` |
| Manage rows (`script-lumen-rows.xml`): the window where the rows of Movies and TV Shows are seen on a small page, given a style, moved, renamed, removed and added. `lumen/builder.py` runs it; its drawings are in `tools/setting_art.py` (`row_looks`), so a style whose look changes needs its drawing changed too. A Top 10 has few styles and a choice for its numbers, drawn together as `<style>_<numbers>`. Run it before `build_all_lights.py` | `tools/build_manage_rows.py` |
| The list picker (`script-lumen-lists.xml`): the window where MDBList lists are looked through and added to Movies or TV Shows, opened from Manage rows > Add a row. `lumen/picker.py` runs it, `lumen/lists.py` asks MDBList. Also the same window for rows made of TMDb's filters (`script-lumen-tmdb.xml`): `lumen/tmdbpicker.py` runs it, `lumen/tmdbrows.py` has the rows and asks TMDb. Run it before `build_all_lights.py` | `tools/build_list_picker.py` |
| The light of the buttons: `Includes_LumenButtons.xml` (the pages of films, shows, episodes and people, and Surprise) and `Includes_LumenLights.xml` with what stands between `<!-- its light -->` and `<!-- /light -->` in the other pages. Run both in this order after a change to any button, before `build_info_moves.py` | `tools/build_button_lights.py`, `tools/build_all_lights.py` |
| `Includes_LumenTrip.xml`, the movement between Home, the full list and the pages of films and shows, and `Includes_LumenTripTabs.xml` and `Includes_LumenTripColumns.xml`, the same from the posters of Home's Library tab: Kodi reads only that of the look which is chosen. Run it last, after a change to Home's rows, its top bar, the Library tab, the Surprise page, the cards or those pages | `tools/build_info_moves.py` |
| The player windows (`VideoOSD.xml`, `VideoFullScreen.xml`, `PlayerControls.xml`...) | `tools/build_player.py` |
| The video library and media windows (`MyVideoNav.xml`, `MyPrograms.xml`...) and `Includes_LumenMedia.xml` | `tools/build_media.py` |
| Music, pictures, live TV and games (`MyMusicNav.xml`, `MyPVR*.xml`, `MusicOSD.xml`...) and `Includes_LumenLibrary.xml` | `tools/build_library.py` |
| `media/lumen/*.png`, the marks in the corners of the cards among them, the Soft and Square corner themes (`media/Soft.xbt`, `media/Square.xbt`) and Kodi's Default*.png icons (`media/Textures.xbt`) | `tools/make_textures.py` |
| `media/lumen/splash.jpg`, the picture Kodi starts with (Lumen Companion puts it in Kodi's own media folder, `lumen/splash.py`) | `tools/make_splash.py` |
| `media/lumen/pov.png`, `pov_wide.png` and `pov_backdrop.jpg`, what Lumen's pages show for POV | `tools/make_brand.py` |
| `plugin.video.lumen/resources/lib/lumen/fontchars.py`, the characters the skin's font draws (for original titles) | `tools/make_fontchars.py` |
| `plugin.video.lumen/resources/lib/lumen/letters.bin`, the letters with which `lumen/sheets.py` draws the text of Home's fact cards as one picture. Run it after a change to those fonts or their sizes | `tools/make_letters.py` |

The first line of each generated file names its generator. `tools/estuary_check.py` checks that nothing in the skin
comes from Estuary and that every texture the windows name exists.

The icons are drawn as SVG in `tools/icons/` (a 24 unit grid, one line width) and `make_textures.py` renders each one
at twice the size the skin shows it, so they stay sharp at 4K. Kodi only draws bitmaps. Rendering needs ImageMagick
with librsvg (`magick`) and Pillow.

The settings' posters (`media/lumen/settings/`, one per section) are drawn in `tools/setting_art.py`; `make_textures.py`
renders those too.

To deploy to a box over SSH:
1. Write the box's address to `tools/box.env` as `KODI_HOST=root@<box ip>`. Git ignores that file.
2. Run `KODI_PASS=... tools/deploy.sh [--hot | --reinstall] plugin.video.lumen skin.lumen`.

The add-on stays enabled while it updates: its service starts again on the new code by itself, once nothing is
playing. Use `--hot` for the skin (it reloads the skin), and `--reinstall` when `addon.xml` changes what Kodi
registers (it switches the add-on off and on).

## Licences

- **skin.lumen:**
  - MIT, XML and artwork (see `skin.lumen/LICENSE.txt`)
  - Fonts: Inter and Noto Mono, under the SIL Open Font License
- **plugin.video.lumen:** MIT (see `plugin.video.lumen/LICENSE.txt`)
  - The subtitle sites' API calls (`subsites.py`) follow a4kSubtitles' provider code, MIT, (c) 2020 newt-sc.

POV, MDBList and TMDb belong to their authors. Lumen uses them and does not include them.
