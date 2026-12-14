"""Lumen's service (the code: resources/lib/lumen/servicemain.py).

When the add-on's code changes (tools/deploy.sh: every file in place, then addon.xml touched), the service stops,
Python forgets every Lumen module, and the service starts again on the new code, in the same Kodi service: the add-on
stays enabled, so nothing that calls it meanwhile (the home rows, a page) finds it missing. An update from a
repository restarts the service the usual way.
"""
import gc
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'resources', 'lib'))


def forget():
	"""Drop Lumen's modules, so the next import reads the new files."""
	for name in [m for m in sys.modules if m == 'lumen' or m.startswith('lumen.')]:
		del sys.modules[name]
	time.sleep(1)  # the old threads see the stop and end
	gc.collect()  # the old player and monitor go, and with them their Kodi callbacks


while True:
	from lumen import servicemain
	if servicemain.main() != 'restart':
		break
	del servicemain
	forget()
