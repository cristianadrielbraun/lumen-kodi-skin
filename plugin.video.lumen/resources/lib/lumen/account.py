"""Lumen's own MDBList sign-in (signin.py asks for it): kept in the profile, renewed before it runs out, given up on signing out.

The client id is Lumen's registration with MDBList, the same for everyone; it is no secret. What signs a person in is the token MDBList
gives this device once they approve it, in FILE, readable only by Kodi's user. It lasts 30 days, and comes with another token that
gets the next pair, once: two Pythons renewing at the same time would lose the sign-in, so ahead of time only the service does (keep).

POV's own sign-in is POV's: Lumen doesn't use it. What comes with being signed in is history.py's.
"""
import json
import os
import threading
import time
from urllib.parse import urlencode

import xbmc
import xbmcvfs

from lumen import net, sources, store

CLIENT_ID = 'XRv5QJ15RRWN1QJrmj6VgPGRLdosS78ySYi7UDSH'
FILE = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/plugin.video.lumen/'), 'mdblist.json')
AHEAD = 7 * 86400  # the service renews a token this long before it runs out
AGAIN = 600  # seconds after a renewal before the next: a new token MDBList refuses won't get better for another
RETRY = 60  # and after one that failed

_lock = threading.Lock()
_failed = 0  # time.monotonic() of the last renewal that didn't work


def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[lumen] MDBList sign-in: %s' % msg, level)


def ask(path, **fields):
	"""(MDBList's answer, '') to one of its sign-in requests, or ({}, the name of its error). Raises what net.ask does when it is
	neither: no network, or a server in trouble."""
	try:
		body, _ = net.ask(sources.MDBLIST + path, {'User-Agent': sources.UA, 'Accept': 'application/json',
		                                           'Content-Type': 'application/x-www-form-urlencoded'},
		                  urlencode(dict(fields, client_id=CLIENT_ID)).encode())
		return json.loads(body) if body.strip() else {}, ''
	except net.error.HTTPError as e:
		try:
			error = json.loads(e.read())['error']
		except (ValueError, KeyError, TypeError):
			error = None
		if not isinstance(error, str):
			raise e
		return {}, error


# --- What is kept -------------------------------------------------------------------------------------------------

def _load():
	try:
		with open(FILE, encoding='utf-8') as f:
			kept = json.load(f)
		return kept if isinstance(kept, dict) else {}
	except (OSError, ValueError):
		return {}


def _save(kept):
	os.makedirs(os.path.dirname(FILE), exist_ok=True)
	store.save(FILE, kept, private=True)


def _pair(answer, who):
	now = int(time.time())
	return {'token': answer['access_token'], 'refresh': answer.get('refresh_token') or '', 'name': who.get('name') or '', 'at': now,
	        'expires': now + int(answer.get('expires_in') or 30 * 86400)}


def signed_in():
	return bool(_load().get('token'))


def name():
	"""Whose sign-in it is: the MDBList user's name; '' when it isn't known, or there is none."""
	kept = _load()
	return kept.get('name') or '' if kept.get('token') else ''


def token():
	"""The token to ask MDBList with, '' when Lumen isn't signed in."""
	kept = _load()
	if kept.get('token') and time.time() >= kept.get('expires', 0):  # Kodi was closed for weeks
		return renew(kept['token'])
	return kept.get('token') or ''


# --- Signing in and out -------------------------------------------------------------------------------------------

def begin(answer):
	"""MDBList approved this device: keep its tokens, with the name of whose they are."""
	global _failed
	sources.forget_rate()  # what was known of the day's calls may be another account's
	who = {}
	try:
		me = sources.mdblist_call(answer['access_token'], '/user')
		who = {'name': str(me.get('username') or ''), 'user': me.get('user_id') or ''}
	except Exception as e:  # signed in all the same
		log('no name: %s' % e)
	from lumen import history
	history.owner(who.get('user'))
	with _lock:
		_failed = 0
		_save(_pair(answer, who))
	log('signed in')


def end():
	"""Sign out: MDBList is told to forget the tokens, and so does Lumen, whether that worked or not."""
	with _lock:
		kept = _load()
		try:
			os.remove(FILE)
		except OSError:
			pass
	sources.forget_rate()
	for kind in ('refresh', 'token'):
		if kept.get(kind):
			try:
				_, error = ask('/oauth/revoke_token/', token=kept[kind])
				if error:
					log('not revoked: %s' % error)
			except Exception as e:
				log('not revoked: %s' % e)
				break
	log('signed out')


# --- Renewing -----------------------------------------------------------------------------------------------------

def renew(old):
	"""The token that follows old, which ran out or MDBList refused: '' when the sign-in is over, old itself when MDBList can't be
	asked now. If someone else has renewed it meanwhile, theirs."""
	global _failed
	with _lock:
		kept = _load()
		if not kept.get('token') or kept['token'] != old:
			return kept.get('token') or ''
		if _failed and time.monotonic() - _failed < RETRY or time.time() - kept.get('at', 0) < AGAIN:
			return old
		try:
			answer, error = ask('/oauth/token/', grant_type='refresh_token', refresh_token=kept['refresh'])
			if not error:
				_save(_pair(answer, kept))
				_failed = 0
				log('renewed')
				return answer['access_token']
		except Exception as e:
			error = str(e)
		now = _load()
		if now.get('token') != old:  # another Python was first, or the user signed out
			return now.get('token') or ''
		if error == 'invalid_grant':  # the user removed Lumen from their account, or it wasn't renewed in time
			_save({'ended': int(time.time())})
			log('over: MDBList no longer takes it', xbmc.LOGWARNING)
			return ''
		_failed = time.monotonic()
		log('not renewed: %s' % error, xbmc.LOGWARNING)
		return old


def keep():
	"""The service, now and then: renew the token well before it runs out."""
	kept = _load()
	if kept.get('token') and time.time() >= kept.get('expires', 0) - AHEAD:
		renew(kept['token'])


def ended():
	"""True once after the sign-in ended by itself, for the service to tell."""
	kept = _load()
	if not kept.get('ended') or kept.get('token'):
		return False
	try:
		os.remove(FILE)
	except OSError:
		pass
	return True


sources.renew = renew  # a token MDBList refuses (sources.mdblist_call)
