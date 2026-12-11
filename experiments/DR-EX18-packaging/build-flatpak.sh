#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX18 format C: Flatpak bundle (single file, no repository published; OQ-26 default).
# Built with build-init/build-finish from the installed Platform runtime (no SDK download).
# Usage: build-flatpak.sh OUT_DIR
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${1:?usage: build-flatpak.sh OUT_DIR}; mkdir -p "$out"
id=io.github.naturelle137.UltraStarNova
b=$out/build; rm -rf "$b" "$out/repo"
flatpak build-init "$b" "$id" org.freedesktop.Platform org.freedesktop.Platform 25.08
"$here/stage.sh" "$b/files/usn-nova"
mkdir -p "$b/files/bin"; ln -s ../usn-nova/usn-nova "$b/files/bin/usn-nova"
# Microphone and sound over PipeWire (cpal/PipeWire client), GPU, display; no network, no home access.
flatpak build-finish "$b" --command=usn-nova --socket=pulseaudio --socket=wayland --socket=fallback-x11 \
  --share=ipc --device=dri --filesystem=xdg-run/pipewire-0 --filesystem=xdg-music:ro
flatpak build-export "$out/repo" "$b"
flatpak build-bundle "$out/repo" "$out/usn-nova.flatpak" "$id"
ls -l "$out/usn-nova.flatpak"
