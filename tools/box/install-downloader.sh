#!/bin/sh
# Install / update the Lumen download service. Run from the repo:  KODI_PASS=... tools/box/install-downloader.sh
set -e
HERE=$(dirname "$0")
[ -f "$HERE/../box.env" ] && . "$HERE/../box.env"  # KODI_HOST=root@<box ip>, kept out of git
BOX=${BOX:-${KODI_HOST#root@}}; [ -n "$BOX" ] || { echo "set BOX (the box's ip) or KODI_HOST in tools/box.env" >&2; exit 1; }
export SSHPASS="$KODI_PASS"
SSH="sshpass -e ssh -o StrictHostKeyChecking=accept-new root@$BOX"
cat "$HERE/lumen-downloader.py" | $SSH 'mkdir -p /storage/.lumen && cat > /storage/.lumen/lumen-downloader.py'
cat "$HERE/lumen-downloader.service" | $SSH 'cat > /storage/.config/system.d/lumen-downloader.service'
$SSH 'systemctl daemon-reload
systemctl enable lumen-downloader >/dev/null 2>&1; systemctl restart lumen-downloader; sleep 3
systemctl is-active lumen-downloader; tail -n 3 /storage/.lumen/logs/downloads.log'
