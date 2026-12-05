"""Run ON the box. Points skin.nimbus.custom's Movies/TV widgets at Lumen (Genres stays on POV).
Backs up the DB + generated XML to /storage/.lumen/backup-nimbus-<ts>/ first."""
import os, re, shutil, sqlite3, time
from xml.sax.saxutils import escape

K = '/storage/.kodi/'
DB = K + 'userdata/addon_data/script.nimbus.helper.custom/cpath_cache.db'
XML = K + 'addons/skin.nimbus.custom/xml/script-nimbus-widget_%s.xml'
L = 'plugin://plugin.video.lumen/?action=widget&key=%s&stamp=$INFO[Window(Home).Property(lumen.%s)]'
POV_GENRES = 'plugin://plugin.video.pov/?name=32470&iconImage=genres.png&mode=navigator.genres&menu_type=%s'

LAYOUT = {
	('movie', 'movies', 'MovieWidgets'): [
		('movies_continue', 'Continue Watching', 'WidgetListLandscape'),
		('movies_top_watched', 'Top Watched This Week', 'WidgetListPoster'),
		('movies_streaming', 'Latest on Streaming', 'WidgetListPoster'),
		('movies_top_week', 'Top Movies of the Week', 'WidgetListPoster'),
		(POV_GENRES % 'movie', 'Genres', 'WidgetListCategory'),
	],
	('tvshow', 'tvshows', 'TVShowWidgets'): [
		('tv_continue', 'Continue Watching', 'WidgetListLandscape'),
		('tv_latest', 'Latest TV Shows', 'WidgetListPoster'),
		('tv_netflix', 'Netflix Shows', 'WidgetListPoster'),
		('tv_trending', 'Trending Shows', 'WidgetListPoster'),
		(POV_GENRES % 'tvshow', 'Genres', 'WidgetListCategory'),
	],
}

backup = '/storage/.lumen/backup-nimbus-%d/' % time.time()
os.makedirs(backup)
shutil.copy(DB, backup)
for _, name, _ in LAYOUT:
	shutil.copy(XML % name, backup)

con = sqlite3.connect(DB)
for (media, name, include), rows in LAYOUT.items():
	first_id = int(re.search(r'name="list_id" value="(\d+)"', open(XML % name).read()).group(1))
	con.execute("DELETE FROM custom_paths WHERE cpath_setting LIKE ?", (media + '.widget.%',))
	body = []
	for i, (key, header, wtype) in enumerate(rows, 1):
		path = key if key.startswith('plugin://') else L % (key, key)
		con.execute('INSERT INTO custom_paths VALUES (?,?,?,?,?)', ('%s.widget.%d' % (media, i), path, header, wtype, '%s | %s' % (header, wtype.replace('WidgetList', ''))))
		body.append('''
    <include content="%s">
      <param name="content_path" value="%s"/>
      <param name="widget_header" value="%s"/>
      <param name="widget_target" value="videos"/>
      <param name="list_id" value="%d"/>
    </include>''' % (wtype, escape(path, {'"': '&quot;'}), escape(header), first_id + i - 1))
	with open(XML % name, 'w') as f:
		f.write('<?xml version="1.0" encoding="UTF-8"?>\n<includes>\n  <include name="%s">%s\n  </include>\n</includes>' % (include, ''.join(body)))
con.commit()
print('backup:', backup)
