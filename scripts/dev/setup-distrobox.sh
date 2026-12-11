#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Idempotent create/update of distrobox usn-dev (ADR-0021). Usage: setup-distrobox.sh [--dry-run]
set -euo pipefail

NAME=usn-dev
IMAGE=registry.fedoraproject.org/fedora-toolbox:44
PACKAGES=(git gcc gcc-c++ make cmake pkgconf-pkg-config clang rust cargo python3 python3-devel
  ffmpeg-free sox alsa-lib-devel pipewire-devel nasm meson samurai)

dry=0
case "${1:-}" in
  "") ;;
  --dry-run) dry=1 ;;
  *) echo "usage: $0 [--dry-run]" >&2; exit 2 ;;
esac

run() { if [ "$dry" -eq 1 ]; then echo "[dry-run] $*"; else "$@"; fi; }

command -v distrobox >/dev/null || { echo "ERROR: distrobox not found" >&2; exit 1; }

if distrobox list --no-color 2>/dev/null | awk -F'|' 'NR>1 {gsub(/ /,"",$2); print $2}' | grep -qx "$NAME"; then
  echo "container $NAME exists; skipping create"
else
  run distrobox create --yes --name "$NAME" --image "$IMAGE"
fi

# dnf install is itself idempotent: already installed packages are skipped.
if [ "$dry" -eq 1 ]; then
  echo "[dry-run] distrobox enter $NAME -- sudo dnf install -y ${PACKAGES[*]}"
elif distrobox enter "$NAME" -- rpm -q "${PACKAGES[@]}" >/dev/null 2>&1; then
  echo "packages already installed; nothing to do"
else
  distrobox enter "$NAME" -- sudo dnf install -y "${PACKAGES[@]}"
fi
