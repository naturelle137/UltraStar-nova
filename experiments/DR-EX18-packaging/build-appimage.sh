#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX18 format B: AppImage-class. Builds the AppDir and its squashfs payload (zstd); the type-2 runtime
# ELF that makes the file self-mounting is NOT fetched: an agent job downloads and executes no unpinned
# third-party binary. With a pinned runtime: cat runtime payload.squashfs > UltraStarNova.AppImage.
# Usage: build-appimage.sh OUT_DIR
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${1:?usage: build-appimage.sh OUT_DIR}; mkdir -p "$out"
app=$out/UltraStarNova.AppDir
"$here/stage.sh" "$app/usr"
cat >"$app/AppRun" <<'L'
#!/bin/sh
here=$(cd "$(dirname "$0")" && pwd -P)
exec "$here/usr/usn-nova" "$@"
L
chmod +x "$app/AppRun"
cat >"$app/io.github.naturelle137.UltraStarNova.desktop" <<'L'
[Desktop Entry]
Type=Application
Name=UltraStar nova
Exec=AppRun
Icon=ultrastar-nova
Categories=Game;
L
cp "$here/../../assets/brand/"app-icon-dark-256.png "$app/ultrastar-nova.png" 2>/dev/null || : >"$app/ultrastar-nova.png"
rm -f "$out/payload.squashfs"
mksquashfs "$app" "$out/payload.squashfs" -comp zstd -Xcompression-level 15 -noappend -quiet
ls -l "$out/payload.squashfs"
