#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX18: the tarball's launcher inside the clean container of container-rootfs.sh, with the host's X socket
# (Gamescope), DRI nodes, sysfs (Mesa device lookup) and PipeWire/Pulse sockets; the smoke output directory
# $USN_SMOKE_OUT is bound at the same path. Usage (as the LAUNCHER of smoke.sh): container-launch.sh ROOTFS ARGS...
set -euo pipefail
rootfs=${1:?usage: container-launch.sh ROOTFS ARGS...}; shift
rt=/run/user/$(id -u)
exec bwrap --unshare-user --unshare-pid --share-net --bind "$rootfs" / --dev /dev --dev-bind /dev/dri /dev/dri --proc /proc \
  --ro-bind /sys /sys --tmpfs /tmp --ro-bind /tmp/.X11-unix /tmp/.X11-unix --tmpfs /run --dir "$rt" \
  --ro-bind "$rt/pipewire-0" "$rt/pipewire-0" --ro-bind "$rt/pulse" "$rt/pulse" --bind "${USN_SMOKE_OUT:?}" "$USN_SMOKE_OUT" \
  --setenv XDG_RUNTIME_DIR "$rt" --setenv HOME /root --setenv PATH /usr/sbin:/usr/bin:/sbin:/bin \
  --setenv DISPLAY "${DISPLAY:-}" --setenv DRI_PRIME "${DRI_PRIME:-}" --setenv PULSE_SINK "${PULSE_SINK:-}" \
  /opt/usn-nova/usn-nova "$@"
