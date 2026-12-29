"""Lumen Test Library: a pretend library, for trying what Lumen does with files of your own on a device that has none.

The files are copies of a small video (a clock; two more are in 4K and 1080p), named like real movies and shows; Kodi finds them on TMDb with its own title finders. They are in
this add-on's own folder, in Movies and TV Shows. No call adds a folder to Kodi's library, and its dialogs can't get to that one on every device:
so the two are written into Kodi's database as its dialog would. Nothing else in it is touched, and Take it all out undoes it.

It also makes a music collection (records.py): albums and artists that don't exist, for Home's Music tab. Kodi takes that folder by a call. And it fetches real
albums that may be passed on freely (real.py), into a folder of their own.
"""
import glob
import json
import os
import re
import shutil
import sqlite3
import sys
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import real  # noqa: E402
import records  # noqa: E402
import titles  # noqa: E402

HERE = xbmcaddon.Addon()
NAME = HERE.getAddonInfo('name')
DATA = xbmcvfs.translatePath(HERE.getAddonInfo('profile'))
LIBRARY, UNPLUGGED = os.path.join(DATA, 'library'), os.path.join(DATA, 'unplugged')
CLIPS = os.path.join(xbmcvfs.translatePath(HERE.getAddonInfo('path')), 'resources')
KINDS = (('Movies', 'movies', 'metadata.themoviedb.org.python', 2147483647), ('TV Shows', 'tvshows', 'metadata.tvshows.themoviedb.org.python', 0))
MUSIC, REAL = os.path.join(DATA, 'music'), os.path.join(DATA, 'real music')
LENGTH = 1200  # seconds, of the video
dialog = xbmcgui.Dialog()

ES = {
	'Make the test library': 'Crear la biblioteca de prueba',
	'%d small videos, %d MB in all': '%d videos pequeños, %d MB en total',
	'Add 4K, versions and extras': 'Agregar 4K, versiones y extras',
	'Make a music collection': 'Crear una colección de música',
	'%d albums by artists that don\'t exist, 7 MB': '%d álbumes de artistas que no existen, 7 MB',
	'Take the music out': 'Quitar la música',
	'%d of its songs are in Kodi': 'Hay %d de sus canciones en Kodi',
	'Writing the songs': 'Creando las canciones',
	'Take out the made-up music?': '¿Quitar la música inventada?',
	'Your library was made before these were in it': 'Tu biblioteca es de antes de que los tuviera',
	'New files arrive': 'Llegan archivos nuevos',
	'Two movies and an episode': 'Dos películas y un episodio',
	'Files disappear': 'Desaparecen archivos',
	'Two movies and an episode are deleted': 'Se borran dos películas y un episodio',
	'Unplug the drive': 'Desconectar el disco',
	'All the files go away': 'Se van todos los archivos',
	'Plug the drive back in': 'Volver a conectar el disco',
	'All the files come back': 'Vuelven todos los archivos',
	'Stop halfway in Kodi': 'Dejar a medias en Kodi',
	'Two movies and a show, outside Lumen': 'Dos películas y una serie, fuera de Lumen',
	'What to try': 'Qué probar',
	'Take it all out': 'Quitar todo',
	'The files, and their titles in Kodi\'s library': 'Los archivos y sus títulos en la biblioteca de Kodi',
	'%d movies · %d shows · %d episodes in Kodi': '%d películas · %d series · %d episodios en Kodi',
	'These are names of real titles. If Lumen has your MDBList account, playing them or marking them as watched counts there as having watched them. Go on?':
		'Son nombres de títulos reales. Si Lumen tiene tu cuenta de MDBList, reproducirlos o marcarlos como vistos cuenta allí como haberlos visto. ¿Continuar?',
	'Go on': 'Continuar',
	'Cancel': 'Cancelar',
	'Making the files': 'Creando los archivos',
	'There isn\'t enough space: it takes %d MB.': 'No hay espacio suficiente: ocupa %d MB.',
	'Kodi doesn\'t have its title finder: %s': 'Kodi no tiene su buscador de títulos: %s',
	'Kodi\'s library is on a server: this only works with one on this device.': 'La biblioteca de Kodi está en un servidor: esto solo funciona con una en este equipo.',
	'The files are there, and Kodi is looking them up on TMDb. It takes some minutes: they show in Lumen\'s Library tab when it is done.':
		'Los archivos ya están y Kodi los está buscando en TMDb. Tarda unos minutos: aparecen en la pestaña Biblioteca de Lumen cuando termina.',
	'Kodi is still going through its folders. Try again when it is done.': 'Kodi todavía está recorriendo sus carpetas. Vuelve a intentarlo cuando termine.',
	'Take out all the titles and files of the test library?': '¿Quitar todos los títulos y archivos de la biblioteca de prueba?',
	'It is all out.': 'Ya no queda nada.',
	'Taking it out': 'Quitando todo',
	'Fetch real music': 'Descargar música real',
	'Fetch more real music': 'Descargar más música real',
	'%d free albums on the internet, %d MB': '%d álbumes libres en internet, %d MB',
	'Which albums?': '¿Qué álbumes?',
	'Fetching the music': 'Descargando la música',
	'Take the real music out': 'Quitar la música real',
	'Take out the real music?': '¿Quitar la música real?',
	'None of the songs came. Is this device on the internet? The Internet Archive may also be down: try again later.':
		'No llegó ninguna canción. ¿Este equipo tiene internet? También puede ser que Internet Archive no funcione ahora: inténtalo más tarde.',
	'%d songs didn\'t come. Choose the same albums again to get only those.': '%d canciones no llegaron. Elige otra vez los mismos álbumes para descargar solo esas.',
	'Something went wrong: %s': 'Algo salió mal: %s',
	'MUSIC': 'La música ya está, y Kodi la está leyendo: tarda menos de un minuto. Después aparece la pestaña Música en el inicio de Lumen.\n\nCada canción es un acorde corto y luego silencio, con la '
	         'duración que tendría de verdad. Reproduce algunas, para que Escuchado recientemente y Lo más escuchado tengan algo. En Administrar filas, página Música, cada fila puede tener uno de nueve estilos.',
	'REAL': 'La música ya está, y Kodi la está leyendo: tarda menos de un minuto. Después aparece en la pestaña Música del inicio de Lumen.\n\nSon grabaciones reales que sus autores '
	        'regalan o que son de dominio público. La licencia de cada una está en las etiquetas de su archivo. Las de Nine Inch Nails no permiten uso comercial.',
	'ADDED': 'Ya están, y Kodi los está buscando en TMDb: tarda un minuto.\n\nBlade Runner 2049 en 4K; Interstellar en 4K y en 1080p; La comunidad del anillo en su versión de cine y la '
	         'extendida; y cuatro extras de Matrix. En Qué probar dice qué mirar.',
	'ARRIVED': 'Ya están: Ratatouille, The Truman Show y el último episodio de Chernobyl.\n\nEn Lumen: pestaña Biblioteca, botón Administrar, Buscar archivos nuevos. O no hagas nada: '
	           'Lumen los busca solo, una vez al día o como diga Ajustes, Inicio, Biblioteca.',
	'WENT': 'Borrados: Gravity, Zodiac y el último episodio de Severance.\n\nEn Lumen: pestaña Biblioteca, botón Administrar, Buscar archivos nuevos. Después el mismo botón dice cuántos '
	        'títulos no tienen su archivo, y eliges cuáles se van. Prueba también a reproducir Gravity antes de sacarla.',
	'UNPLUGGED': 'Todos los archivos se fueron, como al desconectar un disco.\n\nEn Lumen: Buscar archivos nuevos. Ningún título debe irse ni aparecer como perdido. Al reproducir uno, '
	             'Lumen debe decir que el disco no está conectado. Después vuelve aquí y conéctalo.',
	'PLUGGED': 'Todos los archivos volvieron. Los títulos deben reproducirse como antes.',
	'STOPPED': 'Kodi tiene Arrival (La llegada) y Whiplash a medias, y los dos primeros episodios de Breaking Bad como vistos.\n\nEn Lumen: Arrival y Whiplash deben estar en Seguir viendo, en Películas, y el '
	           'episodio 3 de Breaking Bad, en Series. Esto solo cambia la biblioteca de Kodi, no tu historial de MDBList.',
}
EN = {
	'MUSIC': 'The music is there, and Kodi is reading it: that takes less than a minute. After that, the Music tab is on Lumen\'s Home.\n\nEach song is a short chime and then silence, as long as a real '
	         'one would be. Play a few, so that Recently played and Most played have something. In Manage rows, on the page Music, each row can have one of nine styles.',
	'REAL': 'The music is there, and Kodi is reading it: that takes less than a minute. After that it is in the Music tab on Lumen\'s Home.\n\nThese are real recordings that their makers '
	        'give away, or in the public domain. The licence of each is in its file\'s tags. Those of Nine Inch Nails don\'t allow commercial use.',
	'ADDED': 'They are there, and Kodi is looking them up on TMDb: it takes a minute.\n\nBlade Runner 2049 in 4K; Interstellar in 4K and in 1080p; The Fellowship of the Ring in its theatrical '
	         'and its extended version; and four extras of The Matrix. What to try says what to look at.',
	'ARRIVED': 'They are there: Ratatouille, The Truman Show and the last episode of Chernobyl.\n\nIn Lumen: Library tab, Manage button, Look for new files. Or do nothing: Lumen looks by '
	           'itself, once a day or as Settings, Home, Library says.',
	'WENT': 'Deleted: Gravity, Zodiac and the last episode of Severance.\n\nIn Lumen: Library tab, Manage button, Look for new files. After that the same button says how many titles are '
	        'without their file, and you choose which ones go. Try to play Gravity too, before you take it out.',
	'UNPLUGGED': 'All the files are away, as when a drive is unplugged.\n\nIn Lumen: Look for new files. No title should go, or be listed as gone. When you play one, Lumen should say that the '
	             'drive isn\'t connected. Then come back here and plug it in.',
	'PLUGGED': 'All the files are back. The titles should play as before.',
	'STOPPED': 'Kodi has Arrival and Whiplash halfway, and the first two episodes of Breaking Bad as watched.\n\nIn Lumen: Arrival and Whiplash should be in Continue Watching, in Movies, and '
	           'episode 3 of Breaking Bad in TV Shows. This only changes Kodi\'s library, not your MDBList history.',
	'TRY': '''[B]What is in a file[/B]
Open the page of Blade Runner 2049: the line under the buttons says that it is 4K and HDR, its sound, languages, subtitles and size. Its languages are only names: the video has no sound. A TV with HDR switches to it when it plays.

[B]Several versions[/B]
Interstellar is there in 4K and in 1080p, The Fellowship of the Ring in its theatrical and its extended version. The button next to Play has them: the one you choose is the one that plays from then on. Stop one halfway and choose the other: it offers to go on from there.

[B]Extras[/B]
The Matrix has four: a trailer, a deleted scene, an interview and a making-of. Playing one must not mark the movie as watched.

[B]How much of a show[/B]
In the Library tab, Breaking Bad says 12 of 62 episodes. Its page says so too.

[B]Wrong title[/B]
Dune is the film of 1984, but Kodi took it for another one. Battlestar Galactica is the show of 1978. Open the menu of their cards (hold OK) and choose "Wrong title? Correct it".

[B]Unknown files[/B]
The Manage button in the Library tab has files that Kodi couldn't identify. For tgrndbdpsthtl choose Search by another name and type grand budapest. The other one is nothing: leave it out.

[B]Letters, filter and collections[/B]
Titles from A to Z and from the 1920s to the 2020s. Toy Story, Back to the Future, The Godfather, Alien and Paddington are in Collections; some have films missing.

[B]Missing episodes[/B]
Breaking Bad, Chernobyl, Dark and others lack some. Fleabag is complete.

[B]Search and Surprise[/B]
Search for "secreto", "amelie" or "matrix": yours come first. In Surprise, turn on From your library.

[B]Music[/B]
Make a music collection, in this add-on's menu, gives Lumen's Music tab 24 albums by 11 artists that don't exist. Fetch real music gets real ones from the internet, the albums you choose.

[B]Files that come and go[/B]
In this add-on's menu: New files arrive, Files disappear, Unplug the drive, Stop halfway in Kodi. Each one says what to look at.

[B]Playing[/B]
Every video is a clock of 20 minutes, those in 4K and 1080p of 10. Stop at any point: when you go on, the clock should show the same time.''',
}
ES['TRY'] = '''[B]Qué hay en un archivo[/B]
Abre la página de Blade Runner 2049: la línea debajo de los botones dice que es 4K y HDR, su sonido, idiomas, subtítulos y tamaño. Los idiomas son solo nombres: el video no tiene sonido. Un televisor con HDR cambia a ese modo al reproducirlo.

[B]Varias versiones[/B]
Interstellar está en 4K y en 1080p, La comunidad del anillo en su versión de cine y la extendida. El botón junto a Reproducir las tiene: la que elijas es la que se reproduce desde entonces. Deja una a medias y elige la otra: ofrece seguir desde ahí.

[B]Extras[/B]
Matrix tiene cuatro: un tráiler, una escena eliminada, una entrevista y un making-of. Reproducir uno no debe marcar la película como vista.

[B]Cuánto tienes de una serie[/B]
En la pestaña Biblioteca, Breaking Bad dice 12 de 62 episodios. Su página también.

[B]Título equivocado[/B]
Dune es la película de 1984, pero Kodi la tomó por otra. Battlestar Galactica es la serie de 1978. Abre el menú de sus tarjetas (mantén pulsado OK) y elige "¿Título equivocado? Corregirlo".

[B]Archivos desconocidos[/B]
El botón Administrar de la pestaña Biblioteca tiene archivos que Kodi no pudo identificar. En tgrndbdpsthtl elige Buscar por otro nombre y escribe budapest. El otro no es nada: descártalo.

[B]Letras, filtro y sagas[/B]
Títulos de la A a la Z y de los años 20 a hoy. Toy Story, Volver al futuro, El padrino, Alien y Paddington están en Sagas; a algunas les faltan películas.

[B]Episodios que faltan[/B]
A Breaking Bad, Chernobyl, Dark y otras les faltan algunos. Fleabag está completa.

[B]Búsqueda y Sorpresa[/B]
Busca "secreto", "amelie" o "matrix": los tuyos salen primero. En Sorpresa, activa De tu biblioteca.

[B]Música[/B]
Crear una colección de música, en el menú de este complemento, le da a la pestaña Música de Lumen 24 álbumes de 11 artistas que no existen. Descargar música real trae de internet álbumes de verdad, los que elijas.

[B]Archivos que van y vienen[/B]
En el menú de este complemento: Llegan archivos nuevos, Desaparecen archivos, Desconectar el disco, Dejar a medias en Kodi. Cada uno dice qué mirar.

[B]Reproducir[/B]
Cada video es un reloj de 20 minutos, los de 4K y 1080p de 10. Páralo en cualquier punto: al seguir, el reloj debe mostrar la misma hora.'''


def t(text):
	return ES.get(text, text) if xbmc.getLanguage(xbmc.ISO_639_1) == 'es' else EN.get(text, text)


def log(text, level=xbmc.LOGINFO):
	xbmc.log('[lumen test library] %s' % text, level)


def rpc(method, **params):
	answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
	if 'error' in answer:
		log('%s: %s' % (method, answer['error']), xbmc.LOGWARNING)
	return answer.get('result') or {}


def path(name, base=LIBRARY):
	return os.path.join(base, *name.split('/'))


def folder(name):
	"""As Kodi has a folder in its library: with a slash at the end."""
	return os.path.join(LIBRARY, name, '')


# --- Kodi's library -----------------------------------------------------------------------------------------------------

def database():
	"""Kodi's library, or None when it is on a server."""
	try:
		with open(xbmcvfs.translatePath('special://profile/advancedsettings.xml'), encoding='utf-8', errors='replace') as f:
			if '<videodatabase>' in f.read():
				return None
	except OSError:
		pass
	found = glob.glob(os.path.join(glob.escape(xbmcvfs.translatePath('special://database/')), 'MyVideos*.db'))
	number = lambda name: int(re.search(r'(\d+)\.db$', name).group(1))
	return sqlite3.connect(max(found, key=number), timeout=30) if found else None


def follow(on):
	"""Have Kodi go through the two folders, or no longer. What it noted of the folders inside is forgotten: with that it would skip those it knew."""
	con = database()
	try:
		with con:
			start = LIBRARY.rstrip('/\\') + os.sep
			con.execute("UPDATE path SET strHash = NULL WHERE substr(strPath, 1, ?) = ?", (len(start), start))
			for name, content, finder, deep in KINDS:
				at = folder(name)
				if not con.execute('SELECT 1 FROM path WHERE strPath = ?', (at,)).fetchone():
					con.execute('INSERT INTO path (strPath) VALUES (?)', (at,))
				con.execute("UPDATE path SET strContent = ?, strScraper = ?, scanRecursive = ?, useFolderNames = 0, strSettings = '', noUpdate = 0, exclude = 0 "
				            "WHERE strPath = ?", (content, finder, deep, at) if on else ('', '', 0, at))
	finally:
		con.close()


def ours(what, name):
	"""{title: Kodi's number} of its titles that are of this library."""
	got = rpc('VideoLibrary.Get%ss' % what, properties=['file']).get(name + 's') or []
	return {one['file']: one[name + 'id'] for one in got if one['file'].startswith(LIBRARY)}


def scanning():
	return xbmc.getCondVisibility('Library.IsScanningVideo')


# --- The menu's rows ----------------------------------------------------------------------------------------------------

def clip(name):
	return os.path.join(CLIPS, titles.SPECIAL.get(name, 'clip.mp4'))


def size():
	"""Of the whole library, in bytes."""
	return sum(os.path.getsize(clip(name)) for name in titles.every())


def make():
	names = titles.every()
	if not dialog.yesno(NAME, t('These are names of real titles. If Lumen has your MDBList account, playing them or marking them as watched counts there as having watched them. Go on?'),
	                    yeslabel=t('Go on'), nolabel=t('Cancel')):
		return
	for _, _, finder, _ in KINDS:
		if not xbmc.getCondVisibility('System.HasAddon(%s)' % finder):
			dialog.ok(NAME, t('Kodi doesn\'t have its title finder: %s') % finder)
			return
	con = database()
	if not con:
		dialog.ok(NAME, t('Kodi\'s library is on a server: this only works with one on this device.'))
		return
	con.close()
	os.makedirs(DATA, exist_ok=True)
	if shutil.disk_usage(DATA).free < size() * 1.5:
		dialog.ok(NAME, t('There isn\'t enough space: it takes %d MB.') % (size() // 1000000))
		return
	bar = xbmcgui.DialogProgress()
	bar.create(NAME, t('Making the files'))
	try:
		for n, name in enumerate(names):
			if bar.iscanceled():
				shutil.rmtree(LIBRARY, ignore_errors=True)
				return
			bar.update(100 * n // len(names), name.rpartition('/')[2])
			put(name)
	finally:
		bar.close()
	follow(True)
	rpc('VideoLibrary.Scan')
	log('%d files made' % len(names))
	dialog.ok(NAME, t('The files are there, and Kodi is looking them up on TMDb. It takes some minutes: they show in Lumen\'s Library tab when it is done.'))


def put(name):
	at = path(name)
	os.makedirs(os.path.dirname(at), exist_ok=True)
	shutil.copyfile(clip(name), at)


def add():
	for name in titles.SPECIAL:
		put(name)
	rpc('VideoLibrary.Scan')
	dialog.textviewer(t('Add 4K, versions and extras'), t('ADDED'))


def arrive():
	for name in [titles.film(film) for film in titles.LATER] + [titles.episode(*titles.LATER_EPISODE)]:
		put(name)
	dialog.textviewer(t('New files arrive'), t('ARRIVED'))


def disappear():
	for name in [titles.film(film) for film in titles.GONE] + [titles.episode(*titles.GONE_EPISODE)]:
		try:
			os.remove(path(name))
		except FileNotFoundError:
			pass
	dialog.textviewer(t('Files disappear'), t('WENT'))


def unplug():
	os.rename(LIBRARY, UNPLUGGED)
	dialog.textviewer(t('Unplug the drive'), t('UNPLUGGED'))


def plug():
	os.rename(UNPLUGGED, LIBRARY)
	dialog.ok(NAME, t('PLUGGED'))


def stop():
	films, episodes, now = ours('Movie', 'movie'), ours('Episode', 'episode'), time.time()
	when = lambda ago: time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now - ago))
	for n, name in enumerate(titles.HALFWAY):
		number = films.get(path(titles.film(name)))
		if number:
			rpc('VideoLibrary.SetMovieDetails', movieid=number, resume={'position': LENGTH * (0.4 - 0.15 * n), 'total': LENGTH}, lastplayed=when(60 * n))
	show, season, last = titles.FOLLOWED
	for n in range(1, last + 1):
		number = episodes.get(path(titles.episode(show, season, n)))
		if number:
			rpc('VideoLibrary.SetEpisodeDetails', episodeid=number, playcount=1, lastplayed=when(3600 * (last - n)))
	dialog.textviewer(t('Stop halfway in Kodi'), t('STOPPED'))


def music(at):
	"""How many songs of this folder Kodi has."""
	return rpc('AudioLibrary.GetSongs', filter={'field': 'path', 'operator': 'startswith', 'value': os.path.join(at, '')}, limits={'start': 0, 'end': 1}).get('limits', {}).get('total', 0)


def sing():
	bar = xbmcgui.DialogProgress()
	bar.create(NAME, t('Writing the songs'))

	def step(part):
		bar.update(int(100 * part))
		return bar.iscanceled()
	try:
		whole = records.write(MUSIC, step)
	finally:
		bar.close()
	if not whole:
		shutil.rmtree(MUSIC, ignore_errors=True)
		return
	rpc('AudioLibrary.Scan', directory=os.path.join(MUSIC, ''))
	dialog.textviewer(t('Make a music collection'), t('MUSIC'))


def fetch():
	line = lambda album: '%s · %d MB · %s' % (album[0], album[7], album[4])
	albums = [album for album in real.ALBUMS if real.missing(REAL, album)]
	picked = dialog.multiselect(t('Which albums?'), [xbmcgui.ListItem(album[1], line(album)) for album in albums], preselect=list(range(len(albums))), useDetails=True)
	if not picked:
		return
	albums = [albums[n] for n in picked]
	os.makedirs(REAL, exist_ok=True)
	if not real.room(REAL, albums):
		dialog.ok(NAME, t('There isn\'t enough space: it takes %d MB.') % sum(album[7] for album in albums))
		return
	bar = xbmcgui.DialogProgress()
	bar.create(NAME, t('Fetching the music'))
	stopped = []

	def step(part):
		bar.update(int(100 * part))
		if bar.iscanceled() or xbmc.Monitor().abortRequested():
			stopped.append(True)
		return bool(stopped)
	try:
		came, failed = real.fetch(REAL, albums, step, lambda text: log(text, xbmc.LOGWARNING))
	finally:
		bar.close()
	log('%d songs fetched, %d not' % (came, failed))
	if came:
		rpc('AudioLibrary.Scan', directory=os.path.join(REAL, ''))
	elif not real.there(REAL):
		shutil.rmtree(REAL, ignore_errors=True)
	if stopped:
		return  # what came whole stays, and the rest can be fetched later
	if not came:
		dialog.ok(NAME, t('None of the songs came. Is this device on the internet? The Internet Archive may also be down: try again later.'))
	else:
		dialog.textviewer(t('Fetch real music'), (t('%d songs didn\'t come. Choose the same albums again to get only those.') % failed + '\n\n' if failed else '') + t('REAL'))


def hush(at, question=None):
	"""Kodi forgets the songs of a folder that it finds without them. It isn't told to clean its library, as that would also lose what is on a drive that is off now."""
	if question and not dialog.yesno(NAME, question, yeslabel=t('Take the music out'), nolabel=t('Cancel')):
		return
	bar = xbmcgui.DialogProgress()
	bar.create(NAME, t('Taking it out'))
	try:
		for inside, _, files in os.walk(at):
			for name in files:
				os.remove(os.path.join(inside, name))
		rpc('AudioLibrary.Scan', directory=os.path.join(at, ''), showdialogs=False)
		for n in range(60):
			xbmc.sleep(500)
			bar.update(min(99, n * 5))
			if not xbmc.getCondVisibility('Library.IsScanningMusic') and n > 1:
				break
		shutil.rmtree(at, ignore_errors=True)
	finally:
		bar.close()


def what():
	dialog.textviewer(t('What to try'), t('TRY'))


def take_out():
	if not dialog.yesno(NAME, t('Take out all the titles and files of the test library?'), yeslabel=t('Take it all out'), nolabel=t('Cancel')):
		return
	films, shows = ours('Movie', 'movie'), ours('TVShow', 'tvshow')
	bar = xbmcgui.DialogProgress()
	bar.create(NAME, t('Taking it out'))
	try:
		follow(False)
		for n, (method, name, number) in enumerate([('Movie', 'movieid', number) for number in films.values()] + [('TVShow', 'tvshowid', number) for number in shows.values()]):
			bar.update(100 * n // (len(films) + len(shows) or 1))
			rpc('VideoLibrary.Remove' + method, **{name: number})
		for at in (LIBRARY, UNPLUGGED):
			shutil.rmtree(at, ignore_errors=True)
	finally:
		bar.close()
	for at in (MUSIC, REAL):
		if os.path.isdir(at):
			hush(at)
	rpc('VideoLibrary.Scan', showdialogs=False)  # Lumen looks at what is left when a scan ends
	log('%d movies and %d shows taken out' % (len(films), len(shows)))
	dialog.ok(NAME, t('It is all out.'))


def menu():
	plugged, away = os.path.isdir(LIBRARY), os.path.isdir(UNPLUGGED)
	sounds = [(t('Take the music out'), t('%d of its songs are in Kodi') % music(MUSIC), lambda: hush(MUSIC, t('Take out the made-up music?')))] if os.path.isdir(MUSIC) else [
		(t('Make a music collection'), t('%d albums by artists that don\'t exist, 7 MB') % len(records.albums()), sing)]
	have = os.path.isdir(REAL)
	left = [album[7] for album in real.ALBUMS if real.missing(REAL, album)]
	if left:
		sounds.append((t('Fetch more real music') if have else t('Fetch real music'), t('%d free albums on the internet, %d MB') % (len(left), sum(left)), fetch))
	if have:
		sounds.append((t('Take the real music out'), t('%d of its songs are in Kodi') % music(REAL), lambda: hush(REAL, t('Take out the real music?'))))
	if not (plugged or away):
		return [(t('Make the test library'), t('%d small videos, %d MB in all') % (len(titles.every()), size() // 1000000), make)] + sounds
	there = t('%d movies · %d shows · %d episodes in Kodi') % (len(ours('Movie', 'movie')), len(ours('TVShow', 'tvshow')), len(ours('Episode', 'episode')))
	older = plugged and not any(os.path.exists(path(name)) for name in titles.SPECIAL)
	return [(t('What to try'), there, what)] + ([(t('Add 4K, versions and extras'), t('Your library was made before these were in it'), add)] if older else []) + ([
		(t('New files arrive'), t('Two movies and an episode'), arrive),
		(t('Files disappear'), t('Two movies and an episode are deleted'), disappear),
		(t('Stop halfway in Kodi'), t('Two movies and a show, outside Lumen'), stop),
		(t('Unplug the drive'), t('All the files go away'), unplug)] if plugged else [
		(t('Plug the drive back in'), t('All the files come back'), plug)]) + sounds + [
		(t('Take it all out'), t('The files, and their titles in Kodi\'s library'), take_out)]


def main():
	while True:
		rows = menu()
		picked = dialog.select(NAME, [xbmcgui.ListItem(label, line) for label, line, _ in rows], useDetails=True)
		if picked < 0:
			return
		if rows[picked][2] is not what and (scanning() or xbmc.getCondVisibility('Library.IsScanningMusic')):
			dialog.ok(NAME, t('Kodi is still going through its folders. Try again when it is done.'))
			continue
		rows[picked][2]()


try:
	main()
except Exception as e:
	import traceback
	log(traceback.format_exc(), xbmc.LOGERROR)
	dialog.ok(NAME, t('Something went wrong: %s') % e)
