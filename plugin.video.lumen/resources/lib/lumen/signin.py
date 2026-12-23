"""Lumen settings > Rows > MDBList account: sign in to MDBList on this device (account.py keeps the sign-in).

MDBList gives a short code. The person approves Lumen on mdblist.com, on a phone or a computer, by scanning the QR code or by
typing the short one; meanwhile Lumen asks MDBList every few seconds whether they have. A code works for half an hour, and a new one
takes its place when it runs out. The window is the skin's (script-lumen-signin.xml); with a Lumen skin from before it, or another
skin, Kodi's progress dialog says the same without the QR code.
"""
import os
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from lumen import account
from lumen.lang import t

XML = 'script-lumen-signin.xml'
CANCEL = 10
PICTURE = 'special://temp/lumen-signin-%d.png'
GRANT = 'urn:ietf:params:oauth:grant-type:device_code'
RETRY = 5  # seconds before asking again when MDBList couldn't be reached


class Refused(Exception):
	"""They said no on mdblist.com, or MDBList doesn't let Lumen sign anyone in: another code won't help."""


def approve(ui):
	"""Until this device is approved (True) or ui.stopped: show a code, and ask. ui: present(code, site, address), say(text), wait(seconds)
	and stopped."""
	while not ui.stopped:
		try:
			code, error = account.ask('/oauth/device-authorization/', scope='write')
		except Exception as e:
			account.log('no code: %s' % e, xbmc.LOGWARNING)
			ui.say(t('Could not reach MDBList. Trying again…'))
			ui.wait(RETRY)
			continue
		if error:
			raise Refused(error)
		site = code['verification_uri'].split('//')[-1].rstrip('/')
		ui.present(code['user_code'], site, code.get('verification_uri_complete') or code['verification_uri'])
		if _approved(ui, code):
			return True
	return False


def _approved(ui, code):
	"""Ask until it is approved (True), the code runs out or ui.stopped (False)."""
	until, every = time.monotonic() + int(code.get('expires_in') or 300), int(code.get('interval') or 5)
	while not ui.stopped and time.monotonic() < until:
		minutes = int(until - time.monotonic()) // 60 + 1
		ui.say(t('Waiting for you to approve it. The code works for %d more min.') % minutes)
		ui.wait(every)
		if ui.stopped:
			break
		try:
			answer, error = account.ask('/oauth/token/', grant_type=GRANT, device_code=code['device_code'])
		except Exception as e:  # the network, for a moment: the code is still good
			account.log('not asked: %s' % e)
			continue
		if not error and not ui.stopped:
			account.begin(answer)
			return True
		if not error:  # closed just as it was approved
			break
		if error == 'slow_down':
			every += 5
		elif error == 'expired_token':
			break
		elif error != 'authorization_pending':
			raise Refused(error)
	return False


class Window(xbmcgui.WindowXMLDialog):
	done, error, stopped, picture = False, '', False, ''

	def onInit(self):
		if self.picture:  # Kodi makes the window again after a change of its size
			return
		self.picture = xbmcvfs.translatePath(PICTURE % int(time.time()))
		self.monitor = xbmc.Monitor()
		for name, text in (('title', t('Sign in to MDBList')), ('scan', t('Scan this with your phone')), ('open', t('or open this page')),
		                   ('enter', t('and enter this code')), ('cancel', t('Cancel'))):
			self.setProperty('signin.' + name, text)
		self.say(t('Getting a code from MDBList…'))
		self.setFocusId(CANCEL)
		self.thread = threading.Thread(target=self._run, name='lumen-signin', daemon=True)
		self.thread.start()

	def _run(self):
		try:
			self.done = approve(self)
		except Exception as e:
			self.error = str(e)
			account.log('failed: %s' % e, xbmc.LOGWARNING)
		self.close()

	def present(self, code, site, address):
		from lumen import qr
		try:
			with open(self.picture, 'wb') as f:
				f.write(qr.png(address, 10))
			self.getControl(20).setImage(self.picture, False)
		except (ValueError, OSError) as e:  # the code to type is there
			account.log('no QR code: %s' % e)
		self.setProperty('signin.site', site)
		self.setProperty('signin.code', code)

	def say(self, text):
		self.setProperty('signin.status', text)

	def wait(self, seconds):
		until = time.monotonic() + seconds
		while not self.stopped and time.monotonic() < until:
			if self.monitor.waitForAbort(0.2):
				self.stopped = True

	def stop(self):
		self.stopped = True
		self.close()

	def onClick(self, cid):
		if cid == CANCEL:
			self.stop()

	def onAction(self, action):
		if action.getId() in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU, xbmcgui.ACTION_STOP):
			self.stop()


class Plain:
	"""The same in Kodi's progress dialog."""

	def __init__(self):
		self.dialog, self.monitor, self.text = xbmcgui.DialogProgress(), xbmc.Monitor(), ''
		self.dialog.create(t('Sign in to MDBList'), t('Getting a code from MDBList…'))

	@property
	def stopped(self):
		return self.dialog.iscanceled() or self.monitor.abortRequested()

	def present(self, code, site, address):
		self.text = t('Open %s on your phone or computer and enter this code: %s') % (site, '[B]%s[/B]' % code) + '[CR]'

	def say(self, text):
		self.dialog.update(0, self.text + text)

	def wait(self, seconds):
		until = time.monotonic() + seconds
		while not self.stopped and time.monotonic() < until:
			self.monitor.waitForAbort(0.2)


def run():
	"""(signed in, why not: '' when they closed it)."""
	try:
		window = Window(XML, xbmcvfs.translatePath('special://home/addons/plugin.video.lumen'), 'Default', '1080i')
	except RuntimeError:  # this skin doesn't have it
		return _plain()
	window.doModal()
	window.stopped = True
	done, error = window.done, window.error
	try:
		os.remove(window.picture)
	except OSError:
		pass
	del window
	return done, error


def _plain():
	ui = Plain()
	try:
		return approve(ui), ''
	except Exception as e:
		account.log('failed: %s' % e, xbmc.LOGWARNING)
		return False, str(e)
	finally:
		ui.dialog.close()
