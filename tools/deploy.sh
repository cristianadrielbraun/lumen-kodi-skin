#!/usr/bin/env bash
# Usage: KODI_PASS=... tools/deploy.sh [--hot | --reinstall] plugin.video.lumen [skin.lumen ...]   (KODI_HOST: below)
#   default:     copy. The add-on stays enabled: its service sees the new addon.xml and starts again on the new code
#                (plugin.video.lumen/service.py), once nothing is playing; plugin calls read the files fresh anyway.
#                Not installed yet: Kodi is told about it and it is enabled.
#   --reinstall: copy, then disable/enable (Kodi re-reads addon.xml: needed when its extension points change)
#   --hot:       for the skin: copy, UpdateLocalAddons, back to Home (ReloadSkin under an open custom window/dialog
#                segfaulted Kodi on 2026-12-05), ReloadSkin (safe while skin.lumen is the active skin)
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f tools/box.env ] && . tools/box.env  # your box's address, kept out of git: KODI_HOST=root@<box ip>
HOST=${KODI_HOST:?set KODI_HOST (root@<box ip>), or write it to tools/box.env}
HOT=0; REINSTALL=0
[ "${1:-}" = --hot ] && { HOT=1; shift; }
[ "${1:-}" = --reinstall ] && { REINSTALL=1; shift; }
ssh_() { SSHPASS="${KODI_PASS:?set KODI_PASS}" sshpass -e ssh -o StrictHostKeyChecking=accept-new "$HOST" "$@"; }
ssh_ "mkdir -p /storage/.lumen && cat > /storage/.lumen/rpc.py" < tools/rpc.py
for ADDON in "$@"; do
	INSTALLED=$(ssh_ "python3 /storage/.lumen/rpc.py Addons.GetAddonDetails '{\"addonid\":\"$ADDON\",\"properties\":[\"enabled\"]}' | grep -c '\"enabled\": true' || true")
	# Unpack beside the live copy, then swap (two renames: the add-on is missing only between them), then touch
	# addon.xml: the Lumen service restarts on new code when addon.xml changes, so it must only see the change once
	# every file is in place.
	# the skin's PNGs that its Textures.xbt holds stay behind: Kodi reads them from the bundle (tools/packed.py)
	SKIP=()
	[ "$ADDON" = skin.lumen ] && while read -r P; do SKIP+=(--exclude="skin.lumen/$P"); done < <(python3 tools/packed.py)
	tar --exclude=__pycache__ --exclude=.ruff_cache "${SKIP[@]}" -czf - "$ADDON" | ssh_ "set -e; A=/storage/.kodi/addons; L=\$(wc -l < ~/.kodi/temp/kodi.log)
		rm -rf \$A/.$ADDON.new \$A/.$ADDON.old; mkdir \$A/.$ADDON.new; tar -xzf - -C \$A/.$ADDON.new
		[ -d \$A/$ADDON ] && mv \$A/$ADDON \$A/.$ADDON.old; mv \$A/.$ADDON.new/$ADDON \$A/$ADDON
		rm -rf \$A/.$ADDON.new \$A/.$ADDON.old; touch \$A/$ADDON/addon.xml; echo \$L > /tmp/.lumen-deploy-line"
	if [ $HOT = 1 ]; then
		echo "$ADDON: copied"
		continue
	fi
	if [ $REINSTALL = 1 ] || [ "$INSTALLED" != 1 ]; then
		ssh_ "RPC='python3 /storage/.lumen/rpc.py'
			\$RPC Addons.SetAddonEnabled '{\"addonid\":\"$ADDON\",\"enabled\":false}' >/dev/null
			kodi-send -a UpdateLocalAddons >/dev/null; sleep 2
			\$RPC Addons.SetAddonEnabled '{\"addonid\":\"$ADDON\",\"enabled\":true}' | grep -q '\"OK\"' && echo \"$ADDON: deployed + enabled\" || \$RPC Addons.GetAddonDetails '{\"addonid\":\"$ADDON\",\"properties\":[\"enabled\",\"version\"]}'"
	elif [ "$ADDON" = plugin.video.lumen ]; then  # its service restarts itself on the new code: wait for it
		ssh_ "L=\$(cat /tmp/.lumen-deploy-line); for i in \$(seq 40); do
				tail -n +\$L ~/.kodi/temp/kodi.log | grep -q '\[lumen\] service started' && { kodi-send -a UpdateLocalAddons >/dev/null; echo '$ADDON: deployed, service restarted'; exit 0; }
				sleep 0.5; done
			kodi-send -a UpdateLocalAddons >/dev/null  # Kodi's add-on list: the new name and version
			if tail -n +\$L ~/.kodi/temp/kodi.log | grep -q 'new code: restarting'; then echo '$ADDON: deployed, service restart not seen yet'
			else echo '$ADDON: deployed; the service restarts once playback stops (or: --reinstall)'; fi"
	else
		echo "$ADDON: copied"
	fi
done
if [ $HOT = 1 ]; then
	ssh_ "L=\$(wc -l < ~/.kodi/temp/kodi.log); kodi-send -a UpdateLocalAddons >/dev/null; kodi-send -a \"Dialog.Close(all,true)\" >/dev/null; kodi-send -a \"ActivateWindow(Home)\" >/dev/null; sleep 2; kodi-send -a ReloadSkin >/dev/null; sleep 3
		tail -n +\$L ~/.kodi/temp/kodi.log | grep -E ' error |lumen' | grep -v FindAddons || true"
fi
