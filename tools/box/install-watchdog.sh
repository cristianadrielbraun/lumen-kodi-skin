#!/bin/sh
# Install / update the box watchdog. Run from the repo:  KODI_PASS=... tools/box/install-watchdog.sh
# Replaces the old wifi-watchdog.service (disabled, files kept; re-enable with
# `systemctl enable --now wifi-watchdog` on the box to go back).
set -e
HERE=$(dirname "$0")
BOX=${BOX:-192.168.0.103}
SSH="sshpass -p $KODI_PASS ssh -o StrictHostKeyChecking=no root@$BOX"
cat "$HERE/lumen-watchdog.py" | $SSH 'mkdir -p /storage/.lumen && cat > /storage/.lumen/lumen-watchdog.py'
cat "$HERE/lumen-watchdog.service" | $SSH 'cat > /storage/.config/system.d/lumen-watchdog.service'
$SSH 'systemctl daemon-reload
if systemctl is-enabled wifi-watchdog >/dev/null 2>&1; then systemctl disable --now wifi-watchdog; fi
systemctl enable lumen-watchdog >/dev/null 2>&1; systemctl restart lumen-watchdog; sleep 3
systemctl is-active lumen-watchdog; tail -n 5 /storage/.lumen/logs/health.log'
