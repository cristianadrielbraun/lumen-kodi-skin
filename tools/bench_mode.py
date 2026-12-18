"""Kodi runs this (RunScript, from tools/bench.py --lite): switches Lumen to Lite or Standard the way the gear menu's
Performance entry does (manager.display_mode), without its dialog: the skin setting, glass for rows refreshed while in
Lite (back to Standard only), the rows' paths published again, a skin reload.

    RunScript(/storage/.lumen/bench_mode.py,lite)   or   ...,standard
"""
import sys

import xbmc

sys.path.insert(0, '/storage/.kodi/addons/plugin.video.lumen/resources/lib')
from lumen import config, refresh  # noqa: E402

if sys.argv[1] == 'lite':
	xbmc.executebuiltin('Skin.SetBool(%s)' % config.LITE_SETTING)
else:
	xbmc.executebuiltin('Skin.Reset(%s)' % config.LITE_SETTING)
	try:
		refresh.add_glass()
	except Exception as e:
		refresh.log('add_glass failed: %s' % e, xbmc.LOGWARNING)
xbmc.sleep(200)
refresh.publish()
xbmc.executebuiltin('Dialog.Close(all,true)')
xbmc.executebuiltin('ActivateWindow(Home)')
xbmc.sleep(1000)
xbmc.executebuiltin('ReloadSkin()')
