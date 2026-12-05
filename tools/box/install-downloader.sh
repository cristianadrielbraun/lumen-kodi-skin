#!/bin/sh
# Install / update the Lumen download service. Run from the repo:  KODI_PASS=... tools/box/install-downloader.sh
set -e
HERE=$(dirname "$0")
BOX=${BOX:-192.168.0.103}
SSH="sshpass -p $KODI_PASS ssh -o StrictHostKeyChecking=no root@$BOX"
cat "$HERE/lumen-downloader.py" | $SSH 'mkdir -p /storage/.lumen && cat > /storage/.lumen/lumen-downloader.py'
cat "$HERE/lumen-downloader.service" | $SSH 'cat > /storage/.config/system.d/lumen-downloader.service'
$SSH 'systemctl daemon-reload
systemctl enable lumen-downloader >/dev/null 2>&1; systemctl restart lumen-downloader; sleep 3
systemctl is-active lumen-downloader; tail -n 3 /storage/.lumen/logs/downloads.log'
