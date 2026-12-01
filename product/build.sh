#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Build the Rust core (gdext) and install it into the Godot project; import the project so
# Godot registers the extension. Usage: product/build.sh [--release]
# Env: USN_GODOT=/path/to/godot (default: godot on PATH or ~/.local/share/usn-godot/*).
set -euo pipefail
cd "$(dirname "$0")"
profile=debug; flag=()
if [ "${1:-}" = "--release" ]; then profile=release; flag=(--release); fi
cargo build "${flag[@]}" -p usn-gdext
mkdir -p godot/bin
cp "target/$profile/libusn_gdext.so" godot/bin/libusn_gdext.so
godot="${USN_GODOT:-}"
if [ -z "$godot" ]; then
  godot=$(command -v godot || true)
fi
if [ -z "$godot" ]; then
  godot=$(ls "$HOME"/.local/share/usn-godot/Godot_v*_linux.x86_64 2>/dev/null | head -1 || true)
fi
[ -n "$godot" ] || { echo "build.sh: Godot not found (set USN_GODOT)" >&2; exit 1; }
"$godot" --headless --path godot --import >/dev/null 2>&1 || true
test -f godot/.godot/extension_list.cfg || { echo "build.sh: Godot did not register the extension" >&2; exit 1; }
echo "build.sh: OK ($profile)"
