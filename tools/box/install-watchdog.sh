#!/bin/sh
# Install / update the box watchdog. Run from the repo:  KODI_PASS=... tools/box/install-watchdog.sh
# Replaces the old wifi-watchdog.service (disabled, files kept; re-enable with
# `systemctl enable --now wifi-watchdog` on the box to go back).
set -e
HERE=$(dirname "$0")
[ -f "$HERE/../box.env" ] && . "$HERE/../box.env"  # KODI_HOST=root@<box ip>, kept out of git
BOX=${BOX:-${KODI_HOST#root@}}; [ -n "$BOX" ] || { echo "set BOX (the box's ip) or KODI_HOST in tools/box.env" >&2; exit 1; }
export SSHPASS="$KODI_PASS"
SSH="sshpass -e ssh -o StrictHostKeyChecking=accept-new root@$BOX"
cat "$HERE/lumen-watchdog.py" | $SSH 'mkdir -p /storage/.lumen && cat > /storage/.lumen/lumen-watchdog.py'
cat "$HERE/lumen-watchdog.service" | $SSH 'cat > /storage/.config/system.d/lumen-watchdog.service'
$SSH 'systemctl daemon-reload
if systemctl is-enabled wifi-watchdog >/dev/null 2>&1; then systemctl disable --now wifi-watchdog; fi
systemctl enable lumen-watchdog >/dev/null 2>&1; systemctl restart lumen-watchdog; sleep 3
systemctl is-active lumen-watchdog; tail -n 5 /storage/.lumen/logs/health.log'
