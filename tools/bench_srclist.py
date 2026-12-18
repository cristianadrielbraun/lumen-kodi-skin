"""Kodi runs this (RunScript, from tools/bench_box.py): Lumen's source list window (script-lumen-sources.xml, the
skin's) with 40 made-up sources, as sourcelist.py fills it, each row with its subtitle and audio pills. Nothing is
searched, checked or played; Back closes it."""
import random

import xbmcgui
import xbmcvfs

LIST = 3100
LANGS = ('LATAM', 'EN', 'PT')


class Bench(xbmcgui.WindowXMLDialog):
	def onInit(self):
		home = xbmcgui.Window(10000)
		# the pills' places (sourcelist.SourceList._look_props): three subtitle languages, the first wide; two audio
		home.setProperty('lumen.src.layout', 'n3w1')
		home.setProperty('lumen.src.alayout', 'n2w0')
		home.setProperty('lumen.src.aclass', 's3')
		for i, code in enumerate(LANGS):
			home.setProperty('lumen.src.lc%d' % (i + 1), code)
		home.setProperty('lumen.src.ac1', 'ES')
		home.setProperty('lumen.src.ac2', 'EN')
		self.setProperty('src.title', 'Benchmark')
		self.setProperty('src.meta', '40 sources')
		rnd = random.Random(7)
		items = []
		for n in range(40):
			li = xbmcgui.ListItem('Some.Movie.2024.2160p.WEB-DL.DDP5.1.H.265-GROUP%d' % n)
			state = rnd.choice(('yes', 'no', 'checking', 'yes'))
			props = {'tile_q': rnd.choice(('4K', '1080p', '720p')), 'tile_sub': 'HDR', 'l1': 'Some Movie (2024) 2160p',
			         'size': '%.1f GB' % rnd.uniform(2, 60), 'l2': 'WEB-DL · DDP5.1 · H.265', 'prov': 'GROUP · Torrentio',
			         'cached': '1' if n % 3 else '', 'section': '4K · cached', 'fname': 'file%d.mkv' % n,
			         'in_mode': 'two', 's_state': 'done', 'a_state': 'done', 's_head': 'Subtitles', 'a_head': 'Audio'}
			for i, code in enumerate(LANGS):
				props['ls%d' % (i + 1)] = state if i else 'yes'
				props['lc%d' % (i + 1)] = code
			props.update(as1='yes', ac1='ES', as2=rnd.choice(('yes', 'no')), ac2='EN')
			li.setProperties(props)
			items.append(li)
		self.getControl(LIST).addItems(items)
		self.setFocusId(LIST)


Bench('script-lumen-sources.xml', xbmcvfs.translatePath('special://home/addons/plugin.video.lumen'), 'Default', '1080i').doModal()
