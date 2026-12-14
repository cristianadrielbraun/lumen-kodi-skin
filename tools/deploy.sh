#!/usr/bin/env bash
# Usage: KODI_PASS=... tools/deploy.sh [--hot] plugin.video.lumen [skin.lumen ...]   (KODI_HOST: see below)
#   default: copy, then disable/enable (first install)
#   --hot:   copy, UpdateLocalAddons, back to Home (ReloadSkin under an open custom window/dialog segfaulted
#            Kodi on 2026-12-05), ReloadSkin (safe while skin.lumen is the active skin;
#            bump the addon version for Kodi to restart Python code)
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f tools/box.env ] && . tools/box.env  # your box's address, kept out of git: KODI_HOST=root@<box ip>
HOST=${KODI_HOST:?set KODI_HOST (root@<box ip>), or write it to tools/box.env}
HOT=0; [ "${1:-}" = --hot ] && { HOT=1; shift; }
ssh_() { SSHPASS="${KODI_PASS:?set KODI_PASS}" sshpass -e ssh -o StrictHostKeyChecking=accept-new "$HOST" "$@"; }
ssh_ "mkdir -p /storage/.lumen && cat > /storage/.lumen/rpc.py" < tools/rpc.py
for ADDON in "$@"; do
	# Unpack beside the live copy, then swap, then touch addon.xml: the Lumen service reloads its code when
	# addon.xml changes, so it must only see the change once every file is in place.
	tar --exclude=__pycache__ -czf - "$ADDON" | ssh_ "set -e; A=/storage/.kodi/addons; rm -rf \$A/.$ADDON.new; mkdir \$A/.$ADDON.new
		tar -xzf - -C \$A/.$ADDON.new; rm -rf \$A/$ADDON; mv \$A/.$ADDON.new/$ADDON \$A/$ADDON; rmdir \$A/.$ADDON.new; touch \$A/$ADDON/addon.xml"
	if [ $HOT = 1 ]; then
		echo "$ADDON: copied"
		continue
	fi
	ssh_ "RPC='python3 /storage/.lumen/rpc.py'
		\$RPC Addons.SetAddonEnabled '{\"addonid\":\"$ADDON\",\"enabled\":false}' >/dev/null
		kodi-send -a UpdateLocalAddons >/dev/null; sleep 2
		\$RPC Addons.SetAddonEnabled '{\"addonid\":\"$ADDON\",\"enabled\":true}' | grep -q '\"OK\"' && echo \"$ADDON: deployed + enabled\" || \$RPC Addons.GetAddonDetails '{\"addonid\":\"$ADDON\",\"properties\":[\"enabled\",\"version\"]}'"
done
if [ $HOT = 1 ]; then
	ssh_ "L=\$(wc -l < ~/.kodi/temp/kodi.log); kodi-send -a UpdateLocalAddons >/dev/null; kodi-send -a \"Dialog.Close(all,true)\" >/dev/null; kodi-send -a \"ActivateWindow(Home)\" >/dev/null; sleep 2; kodi-send -a ReloadSkin >/dev/null; sleep 3
		tail -n +\$L ~/.kodi/temp/kodi.log | grep -E ' error |lumen' | grep -v FindAddons || true"
fi
