"""What Lumen's large windows have in common (builder.py, picker.py): they say what they show in properties of the window, and start the
skin's movements by a word that changes. Their pages come from tools/build_manage_rows.py and tools/build_list_picker.py."""
import contextlib

import xbmc
import xbmcgui

from lumen import config

COMES = .3  # seconds: a panel's movement (L_PanelIn), and a little


class Stage(xbmcgui.WindowXMLDialog):
	mark = ''  # what its properties' names begin with
	hold, gone, still = None, False, False  # together(), close(), and whether nothing moves

	def begin(self):
		self.said, self.turns, self.still = {}, {}, config.lite()

	def settle(self, id):
		"""Give this one the focus once it has been drawn, as nothing can have it before."""
		for _ in range(50):
			xbmc.sleep(20)
			if self.gone:
				return
			self.setFocusId(id)
			if self.focused() == id:
				return

	def focused(self):
		try:
			return self.getFocusId()
		except RuntimeError:  # nothing has it
			return 0

	def close(self):
		self.gone = True
		super().close()

	def say(self, key, value):
		value = str(value)
		if self.said.get(key, '') != value:
			self.said[key] = value
			if self.hold is None:
				self.setProperty(self.mark + key, value)
			else:
				self.hold[key] = value

	@contextlib.contextmanager
	def together(self):
		"""What is said meanwhile goes to the window at the end, all in a moment: what moves has to be where it starts from as soon as the rest has changed."""
		if self.hold is not None:
			yield
			return
		self.hold = {}
		try:
			yield
		finally:
			now, self.hold = self.hold, None
			for key, value in now.items():
				self.setProperty(self.mark + key, value)

	def again(self, key):
		"""The other of a and b: the movement with this name starts."""
		self.turns[key] = 'b' if self.turns.get(key) == 'a' else 'a'
		return self.turns[key]

	def turn(self, key):
		if not self.still:
			self.say(key, self.again(key))
