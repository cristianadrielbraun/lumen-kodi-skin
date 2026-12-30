"""Kodi runs this (RunScript, from tools/bench_box.py): the source list of the installed Lumen, window and all, with 120 made-up
sources: a third looked inside before (their pills show), one in 13 being read. Nothing is searched, checked or played; Back
closes it."""
import sys

import xbmcvfs

ADDON = xbmcvfs.translatePath('special://home/addons/plugin.video.lumen')
sys.path.insert(0, ADDON + '/resources/lib')
from lumen import checkgate, sourcelist, sublang  # noqa: E402

SOURCES = 120
NAME = 'Some.Show.S01E02.%s.AMZN.WEB-DL.DDP5.1.HDR.H.265-GROUP%d.mkv'
SPANISH, ENGLISH = ['es-419', 'spa', 'Latino', 0], ['en', 'eng', '', 0]
OTHERS = [[code, lang, '', 0] for code, lang in (('cs', 'cze'), ('de', 'ger'), ('fr', 'fre'), ('it', 'ita'), ('pl', 'pol'), ('ro', 'rum'))]
LANGUAGES = [sublang.make(sublang.LATAM), sublang.make('English')]  # the first of them needs the wide pill


def source(n):
	quality = ('2160p', '1080p', '720p')[n % 3]
	return {'name': NAME % (quality, n), 'quality': {'2160p': '4K'}.get(quality, quality), 'size': 1.5 + n * 3.7 % 60, 'debrid': 'realdebrid',
	        'scrape_provider': 'external', 'cache_provider': 'Uncached Real-Debrid' if n % 4 == 3 else 'Real-Debrid', 'provider': 'torrentio',
	        'extraInfo': 'WEB | HEVC | HDR | DD+ | 6CH', 'hash': '%040x' % (n + 1), 'url': 'magnet:x'}


def inside(n):
	"""What an earlier look inside source n found."""
	latam = n % 2 == 0
	return {'state': 'yes' if latam else 'no', 'heading': 'Subtitles in Spanish', 'lang': 'Spanish', 'subs': [SPANISH] * latam + [ENGLISH] + OTHERS,
	        'aud': [['en', 'eng', '', 6], ['es-419', 'spa', 'Latino', 2]][:1 + latam]}


class Bench(sourcelist.SourceList):
	def _wants(self, row, focused):  # no checks
		return False


sublang.look_langs = sublang.audio_langs = lambda: LANGUAGES
checkgate.list_top = lambda: 0
sourcelist._load_cache = lambda: {'%040x:1:2' % (n + 1): inside(n) for n in range(0, SOURCES, 3)}
META = {'mediatype': 'episode', 'title': 'Some Show', 'ep_name': 'Benchmark', 'season': 1, 'episode': 2, 'tmdb_id': '0', 'scrape_time': '4.2'}
sourcelist.look = lambda: 'list'  # with its picks off: the list is what is measured
sourcelist.config_off = lambda name, off=sourcelist.config_off: name == sourcelist.PICKS_OFF or off(name)
window = Bench(sourcelist.LOOKS['list'][0], ADDON, 'Default', '1080i', results=[source(n) for n in range(SOURCES)], meta=META)
for row in window.rows[5::13]:
	row['checking'] = True
window.ready()
window.doModal()
del window
