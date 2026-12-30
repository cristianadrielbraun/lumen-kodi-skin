"""Choose picks (Lumen settings > Playback > Source list): which questions the suggestions before the source list answer (picks.py), and in what order, with
a preview of the cards that would come of it. The window is the skin's script-lumen-picks.xml (tools/build_choose_picks.py), which says what the properties are.
What is changed is kept at once."""
import threading

import xbmc
import xbmcgui
import xbmcvfs

from lumen import config, manager, picks, stage, sublang
from lumen.lang import t

XML = 'script-lumen-picks.xml'
# keep in sync with tools/build_choose_picks.py: a place's switch, its arrows and its speed, each and the place's number
SWITCH, MOVE, SPEED = 100, 200, 300
BACK = xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU
SPEEDS = 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 150
SAMPLE = [  # made-up sources: quality, picture, GB, Mbps, sound, and what else they have (s: subtitles, d: audio in the user's language, l: the last episode's release)
	('4K', 'Dolby Vision', 28.4, 73, 'TrueHD Atmos 7.1', 's'), ('4K', 'Dolby Vision', 9.8, 25, 'Dolby Atmos 5.1', 'sl'), ('4K', 'HDR', 7.1, 18, 'Dolby Digital+ 5.1', 'sd'),
	('4K', 'HDR', 3.9, 10, 'AAC 5.1', ''), ('1080p', '', 14.6, 37, 'DTS-HD MA 5.1', ''), ('1080p', '', 3.6, 9, 'Dolby Digital+ 5.1', 's'), ('1080p', '', 1.7, 4, 'AAC 5.1', ''),
	('720p', '', 1.5, 4, 'Dolby Digital+ 5.1', 'sd')]


def sample():
	return [{'bucket': bucket, 'hdr': hdr, 'size_gb': size, 'mbps': mbps, 'sound': sound, 'has': has, 'same': 'l' in has, 'state': 'cached', 'kind_name': 'WEB-DL'} for bucket, hdr, size, mbps, sound, has in SAMPLE]


class Chooser(stage.Stage):
	mark = 'lumen.picks.'
	lock = threading.RLock()  # as in builder.py
	started, moving, at = False, None, 0  # moving: the order before, and the place it was taken from

	def onInit(self):
		if self.started:
			return
		self.started = True
		self.begin()
		look = sublang.look_langs()
		self.dub, self.subs = sublang.dub_lang(), sublang.plain(look[0], True) if look else ''
		self.rules, self.mbps, self.cards, self.rows = picks.order(), picks.speed(), {}, sample()
		with self.together():
			self.say('title', t('Choose picks'))
			self.say('sub', t('What Lumen suggests before the source list. The order decides which come first, and the title of a source that answers several.'))
			self.say('preview', t('What an episode could show'))
			self.say('none', t('No picks: the whole list opens at once.'))
			self.draw()
			self.say('open', '1')
		if not self.still:
			xbmc.sleep(int(1000 * stage.COMES))
		self.say('ready', '1')
		self.settle(SWITCH)

	def setProperty(self, key, value):
		"""Home's, by a builtin: Kodi takes all of them between two pictures, and a change is some twenty; the window's own would each wait for the next one."""
		xbmc.executebuiltin('SetProperty(%s,"%s",home)' % (key, value.replace('\\', '\\\\').replace('"', '\\"')))

	def say(self, key, value):
		self.said.setdefault(key, None)  # Home still has what the last visit said, so an empty one has to be said too
		super().say(key, value)

	def about(self, rule):
		subs, audio = config.skin_bool('lumen_srcsubs_off'), config.skin_bool('lumen_srcaudio_off')
		if subs and rule in ('subs', 'light'):
			return t('Needs Check built-in subtitles, in Sources')
		if subs and audio and rule == 'dub':
			return t('Needs Check audio tracks, in Sources')
		return {'best': t('The highest quality, then Dolby Vision or HDR, then size'),
			'last': t('The release you watched the episode before in'),
			'subs': t('The best picture with %s subtitles') % self.subs if self.subs else t('The best picture with your subtitles'),
			'light': t('The smallest 1080p file with your subtitles'),
			'speed': t('The best picture your connection carries with ease'),
			'hd': t("The largest 1080p file, for a TV that isn't 4K"),
			'sound': t('Lossless sound and Atmos first'),
			'dub': t('The best picture with audio in %s') % sublang.plain(self.dub, True) if self.dub else t('The best picture dubbed in your language')}[rule]

	def draw(self):
		with self.together():
			n = 0
			for place, (rule, on) in enumerate(self.rules):
				n += on
				self.say(rule + '.at', ''.join('.%d.' % k for k in range(1, place + 1)))
				self.say(rule + '.no', n if on else '')
				self.say(rule + '.on', '1' if on else '')
				self.say(rule + '.name', picks.title(rule, self.dub, self.mbps))
				self.say(rule + '.about', self.about(rule))
				if rule == 'speed':
					self.say('speed.is', place)
			self.say('speed.mbps', t('%d Mbps') % self.mbps)
			self.say('hint', t('Up and Down move it, OK leaves it there') if self.moving else t('OK switches it on or off. Left: move it'))
			self.preview()

	def preview(self):
		cards = picks.choose(self.rows, lambda row: 's' in row['has'], lambda row: 'd' in row['has'], [rule for rule, on in self.rules if on], self.mbps)
		for n in range(picks.MOST):
			row, rules = cards[n] if n < len(cards) else (None, [])
			told = ()
			if row:
				told = (picks.title(rules[0], self.dub, self.mbps), ' · '.join(p for p in (row['bucket'], row['hdr'], '%.1f GB' % row['size_gb']) if p),
					', '.join(picks.title(rule, self.dub, self.mbps) for rule in rules[1:]))
			if self.cards.get(n) != told:
				if n in self.cards and told:
					self.turn('p%d.turn' % n)
				self.cards[n] = told
			for key, text in zip(('title', 'line', 'also'), told or ('', '', '')):
				self.say('p%d.%s' % (n, key), text)
		self.say('empty', '' if cards else '1')

	def keep(self):
		value = ','.join(('' if on else '-') + rule for rule, on in self.rules)
		xbmc.executebuiltin('Skin.SetString(%s,"%s")' % (picks.SETTING, value))

	# what the user does
	def onFocus(self, id):
		with self.lock:
			if self.started and self.moving and MOVE <= id < MOVE + len(self.rules):
				place = id - MOVE
				if place != self.at:
					self.rules.insert(place, self.rules.pop(self.at))
					self.at = place
					self.draw()

	def onClick(self, id):
		with self.lock:
			kind, place = id // 100 * 100, id % 100
			if not self.started or not 0 <= place < len(self.rules):
				return
			if kind == SWITCH:
				rule, on = self.rules[place]
				self.rules[place] = rule, not on
				self.draw()
				self.keep()
			elif kind == MOVE:
				if self.moving:
					before = self.moving[0]
					self.drop()
					if before != self.rules:
						self.keep()
				else:
					self.moving, self.at = (list(self.rules), place), place
					self.say('moving', '1')
					self.say('hint', t('Up and Down move it, OK leaves it there'))
			elif kind == SPEED:
				self.speed()

	def drop(self):
		self.moving = None
		self.say('moving', '')
		self.draw()

	def speed(self):
		some = sorted({*SPEEDS, self.mbps})
		n = manager.dialog.select(t('The most a file may need'), [t('%d Mbps') % mbps for mbps in some], preselect=some.index(self.mbps))
		if n >= 0 and some[n] != self.mbps:
			self.mbps = some[n]
			xbmc.executebuiltin('Skin.SetString(%s,%d)' % (picks.SPEED_SETTING, self.mbps))
			self.draw()

	def onAction(self, action):
		with self.lock:
			if not self.started or action.getId() not in BACK:
				return
			if self.moving:
				self.rules, place = self.moving
				self.drop()
				self.setFocusId(MOVE + place)
			else:
				self.close()


def run():
	"""action=picks."""
	try:
		window = Chooser(XML, xbmcvfs.translatePath('special://home/addons/plugin.video.lumen'), 'Default', '1080i')
	except RuntimeError:  # the add-on is updated before the skin
		return manager.notify(t('Update the Lumen skin first'))
	home = xbmcgui.Window(10000)
	for key in ('open', 'ready', 'moving'):  # from the last time
		home.clearProperty(Chooser.mark + key)
	window.doModal()
	del window
