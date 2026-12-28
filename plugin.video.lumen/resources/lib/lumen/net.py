"""The network: requests over connections that stay open, and Python's network modules, loaded when first used.

ask() is what TMDb, MDBList and TMDb's pictures are asked with. A row or a page can take forty requests: on a new connection
each spends more on greeting the server (three trips there and back, the check of its certificate) than on its answer. Here
they share a few connections, kept for the next page too while the service answers it, and one TLS context: making one
reads the system's whole list of certificates.

net.request, net.error (urllib's) and net.ThreadPoolExecutor: loading them is most of what a plugin call spends before its own
work, and a page or row whose data is on disk never needs them.
"""
import importlib
import os
import sys
import threading
import time

IDLE = 45  # seconds a connection is kept after its last answer: servers close theirs after a minute or more
KEPT = 8  # connections kept per server: as many as sources.details_many asks at once

_free = {}  # (scheme, server): [(connection, when it last answered)]
_lock = threading.Lock()
_context = None


def __getattr__(name):
	if name in ('request', 'error'):
		value = importlib.import_module('urllib.' + name)
	elif name == 'ThreadPoolExecutor':
		from concurrent.futures import ThreadPoolExecutor as value
	else:
		raise AttributeError(name)
	globals()[name] = value
	return value


def ask(url, headers=None, data=None, timeout=15, method=None):
	"""(body, headers) of the answer to a GET, or a POST of data, or another method. Raises as urllib does: error.HTTPError when the server says
	no, error.URLError when it can't be reached or takes longer than timeout."""
	from http.client import HTTPException
	from urllib.parse import urlsplit
	parts, method = urlsplit(url), method or ('GET' if data is None else 'POST')
	if _proxy(parts.scheme, parts.hostname):
		return _urllib(url, headers, data, timeout, method)
	server, path = (parts.scheme, parts.netloc), parts.path + ('?' + parts.query if parts.query else '')
	headers = dict(headers or {}, **{'Accept-Encoding': 'gzip'})
	while True:
		connection = _take(server) if method == 'GET' else None  # a POST isn't sent twice: always on a new one
		kept = connection is not None
		try:
			if kept:
				connection.sock.settimeout(timeout)
			else:
				connection = _connect(server, timeout)
			connection.request(method, path, body=data, headers=headers)
			answer = connection.getresponse()
			body = answer.read()
		except (HTTPException, OSError) as e:
			connection.close()
			if kept and not isinstance(e, TimeoutError):  # the server had closed it meanwhile
				continue
			raise _module('error').URLError(e) from e
		if answer.will_close:
			connection.close()
		else:
			with _lock:
				_free.setdefault(server, []).append((connection, time.monotonic()))
		if answer.status in (301, 302, 303, 307, 308):
			return _urllib(url, headers, data, timeout, method)
		if answer.getheader('Content-Encoding') == 'gzip':
			import zlib
			body = zlib.decompress(body, 31)
		if not 200 <= answer.status < 300:
			import io
			raise _module('error').HTTPError(url, answer.status, answer.reason, answer.headers, io.BytesIO(body))
		return body, answer.headers


def close_idle(everything=False):
	"""Close the connections no longer wanted: those unused for IDLE seconds, those past KEPT."""
	now = time.monotonic()
	with _lock:
		for server, free in _free.items():
			stay = [] if everything else [c for c in free if now - c[1] < IDLE][-KEPT:]
			for c in free:
				if c not in stay:
					c[0].close()
			_free[server] = stay


def _take(server):
	close_idle()
	with _lock:
		return _free[server].pop()[0] if _free.get(server) else None


def _connect(server, timeout):
	from http.client import HTTPConnection, HTTPSConnection
	scheme, host = server
	if scheme != 'https':
		return HTTPConnection(host, timeout=timeout)
	global _context
	with _lock:
		if _context is None:
			import ssl
			_context = ssl.create_default_context()
			_context.set_alpn_protocols(['http/1.1'])
	return HTTPSConnection(host, timeout=timeout, context=_context)


def _proxy(scheme, host):
	"""A proxy is set for the system, also for this server: urllib knows how to use it. (Kodi's own proxy setting never applied to
	add-ons.)"""
	if sys.platform.startswith('linux') and not (os.environ.get(scheme + '_proxy') or os.environ.get(scheme.upper() + '_PROXY')):
		return False
	request = _module('request')
	return scheme in request.getproxies() and not request.proxy_bypass(host)


def _urllib(url, headers, data, timeout, method):
	request = _module('request')
	headers = {k: v for k, v in (headers or {}).items() if k != 'Accept-Encoding'}
	with request.urlopen(request.Request(url, data=data, headers=headers, method=method), timeout=timeout) as r:
		return r.read(), r.headers


def _module(name):
	return globals().get(name) or __getattr__(name)
