"""The menu that opens over a button near the bottom of the screen, out of it: the three dots of the source list's List look. Kodi's own menu puts itself over the middle of
the button, and there the edges of the screen push it into the corner. The window is the skin's script-lumen-dropup.xml (tools/build_dropup.py)."""
import xbmcgui
import xbmcvfs

XML = 'script-lumen-dropup.xml'
LIST = 9000  # keep both in sync with tools/build_dropup.py
MOST = 7
BACK = xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU, xbmcgui.ACTION_CONTEXT_MENU


class Menu(xbmcgui.WindowXMLDialog):
	names, chosen, started = (), -1, False

	def onInit(self):
		if self.started:
			return
		self.started = True
		self.getControl(LIST).addItems([xbmcgui.ListItem(name, offscreen=True) for name in self.names])
		self.setFocusId(LIST)

	def onClick(self, id):
		if id == LIST:
			self.chosen = self.getControl(LIST).getSelectedPosition()
			self.close()

	def onAction(self, action):
		if action.getId() in BACK:
			self.close()


def choose(names):
	"""Which one is chosen, from 0; -1: none."""
	if len(names) > MOST:
		return xbmcgui.Dialog().contextmenu(names)
	try:
		window = Menu(XML, xbmcvfs.translatePath('special://home/addons/plugin.video.lumen'), 'Default', '1080i')
	except RuntimeError:  # the add-on is updated before the skin
		return xbmcgui.Dialog().contextmenu(names)
	xbmcgui.Window(10000).setProperty('lumen.dropup', str(len(names)))  # its height, from the first picture on
	window.names = names
	window.doModal()
	chosen = window.chosen
	del window
	return chosen
