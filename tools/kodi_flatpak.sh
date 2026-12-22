#!/bin/bash
# Kodi as Flathub packages it (tv.kodi.Kodi, installed for the whole system), for the test Kodis of tools/bench_local.py --flatpak
# and tools/window_shots.py: 21.3, what the box runs, where this machine's own Kodi is newer. bench_local.py starts it, with HOME
# set to its test profile. It runs the Flatpak's files without flatpak: nothing of the desktop's own Kodi (~/.var/app) is read or
# written, and of the disk it sees the system, this repository (both read only) and the folder of the test profile.
set -e
F=/var/lib/flatpak
APP=$F/app/tv.kodi.Kodi/current/active
[ -r "$APP/metadata" ] || { echo "tv.kodi.Kodi is not installed (flatpak install --system flathub tv.kodi.Kodi)" >&2; exit 3; }
[ -n "$LUMEN_TEST_KODI" ] && [ "$HOME" != "$(getent passwd "$(id -u)" | cut -d: -f6)" ] || { echo "only for the test Kodis: HOME is $HOME" >&2; exit 3; }
runtime=$(sed -n 's/^runtime=//p' "$APP/metadata" | head -1)          # org.freedesktop.Platform/x86_64/26.08
arch=$(cut -d/ -f2 <<<"$runtime") version=$(cut -d/ -f3 <<<"$runtime")
RT=$F/runtime/$runtime/active/files
GL=$F/runtime/org.freedesktop.Platform.GL.default/$arch/$version/active/files
CX=$F/runtime/org.freedesktop.Platform.codecs-extra/$arch/$version-extra/active/files
L=/usr/lib/$arch-linux-gnu
work=$(dirname "$HOME") repo=$(cd "$(dirname "$0")/.." && pwd)
preload=$LD_PRELOAD; unset LD_PRELOAD
args=(--die-with-parent --ro-bind "$RT" /usr --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin --symlink usr/sbin /sbin
  --dir /etc --ro-bind /etc/resolv.conf /run/resolv.conf --ro-bind "$APP/files" /app --tmpfs "$L/GL" --ro-bind "$GL" "$L/GL/default"
  --proc /proc --dev /dev --dev-bind /dev/dri /dev/dri --ro-bind /sys /sys --tmpfs /tmp --bind /tmp/.X11-unix /tmp/.X11-unix
  --ro-bind "$repo" "$repo" --bind "$work" "$work"
  --setenv LD_LIBRARY_PATH "/app/lib:/app/lib/pulseaudio:$L/GL/default/lib:$L/codecs-extra/lib"
  --setenv __EGL_VENDOR_LIBRARY_DIRS "$L/GL/default/glvnd/egl_vendor.d" --setenv LIBGL_DRIVERS_PATH "$L/GL/default/lib/dri"
  --setenv GBM_BACKENDS_PATH "$L/GL/default/lib/gbm" --setenv KODI_DATA "$HOME/.kodi" --setenv KODI_HOME /app/share/kodi
  --setenv PATH /app/bin:/usr/bin --setenv XDG_DATA_DIRS /app/share:/usr/share --setenv MALLOC_MMAP_THRESHOLD_ 131072)
[ -n "$preload" ] && args+=(--setenv LD_PRELOAD "$preload")
[ -d "$CX" ] && args+=(--ro-bind "$CX" "$L/codecs-extra")
for f in "$RT"/etc/* "$RT"/etc/.[a-z]*; do [ -e "$f" ] && args+=(--ro-bind "$f" "/etc/${f##*/}"); done
args+=(--ro-bind /etc/hosts /etc/hosts)  # "localhost", which Kodi's own servers ask for
exec bwrap "${args[@]}" -- /app/lib/kodi/kodi.bin "$@"
