#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX18: clean non-Bazzite userland without podman (podman was unusable on the dev PC): the Ubuntu 24.04
# image through skopeo, unpacked to a directory, the runtime libraries the tarball needs from apt (what an
# Ubuntu user has installed for any SDL/Godot game: audio, X11, Mesa, PipeWire), then the tarball unpacked
# to /opt. Run with bwrap in a user namespace; nothing is installed on the host.
# Usage: container-rootfs.sh ROOTFS_DIR TARBALL      (ROOTFS_DIR must not exist)
set -euo pipefail
rootfs=${1:?usage: container-rootfs.sh ROOTFS_DIR TARBALL}; tarball=${2:?tarball}
[ ! -e "$rootfs" ] || { echo "container-rootfs.sh: $rootfs exists" >&2; exit 1; }
tmp=$(mktemp -d); trap 'rm -rf -- "${tmp:?}"' EXIT
skopeo copy docker://docker.io/library/ubuntu:24.04 "dir:$tmp/img"
mkdir -p "$rootfs"
for d in $(python3 -I -c "import json,sys;print(' '.join(l['digest'].split(':')[1] for l in json.load(open(sys.argv[1]))['layers']))" "$tmp/img/manifest.json"); do
  tar -C "$rootfs" -xf "$tmp/img/$d" 2>/dev/null || true   # device nodes cannot be created unprivileged
done
bw=(bwrap --unshare-user --uid 0 --gid 0 --unshare-pid --share-net --bind "$rootfs" / --dev /dev --proc /proc --tmpfs /tmp
    --ro-bind /etc/resolv.conf /etc/resolv.conf --setenv HOME /root --setenv PATH /usr/sbin:/usr/bin:/sbin:/bin)
"${bw[@]}" sh -c 'echo "APT::Sandbox::User \"root\";" >/etc/apt/apt.conf.d/99usn; apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends libasound2t64 libpipewire-0.3-0t64 \
  pipewire pipewire-pulse libx11-6 libxcursor1 libxi6 libxrandr2 libxinerama1 libxext6 libxrender1 libxfixes3 libgl1 \
  libgl1-mesa-dri libglx-mesa0 libvulkan1 mesa-vulkan-drivers libudev1 libdbus-1-3 libfontconfig1 libxkbcommon0 \
  libwayland-client0 libwayland-cursor0 libwayland-egl1 libdecor-0-0' >/dev/null 2>&1 || true  # dpkg triggers fail (chown); the files are in place
mkdir -p "$rootfs/opt"; tar -C "$rootfs/opt" -xf "$tarball"
"${bw[@]}" sh -c 'ldconfig; ldd /opt/usn-nova/godot/Godot /opt/usn-nova/game/bin/libusn_gdext.so | grep -c "not found" || true'
