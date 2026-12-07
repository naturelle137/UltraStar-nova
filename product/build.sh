#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Build the Rust core (gdext) and install it into the Godot project; import the project so
# Godot registers the extension. Usage: product/build.sh [--release]
# Env: USN_GODOT=/path/to/godot (default: newest in ~/.local/share/usn-godot/).
set -euo pipefail
cd "$(dirname "$0")"
profile=debug; flag=()
if [ "${1:-}" = "--release" ]; then profile=release; flag=(--release); fi
cargo build "${flag[@]}" -p usn-gdext
mkdir -p godot/bin
cp "target/$profile/libusn_gdext.so" godot/bin/libusn_gdext.so
# Same lookup as usn.productrun.godot(), never PATH: an older engine cannot load the extension (#514).
godot="${USN_GODOT:-$(ls "$HOME"/.local/share/usn-godot/Godot_v*_linux.x86_64 2>/dev/null | LC_ALL=C sort | tail -1 || true)}"
[ -n "$godot" ] || { echo "build.sh: Godot not found (set USN_GODOT)" >&2; exit 1; }
# Cold-cache workaround (#381): Godot 4.7.2 aborts (SIGABRT) when --import loads a GDExtension
# for the first time during its file scan. Listing it beforehand makes Godot load it at startup.
mkdir -p godot/.godot
grep -qxF res://usn.gdextension godot/.godot/extension_list.cfg 2>/dev/null \
  || echo res://usn.gdextension >>godot/.godot/extension_list.cfg
# --import exits 0 even if a library, script or asset fails to load: check its error lines too.
rc=0
log=$("$godot" --headless --path godot --import 2>&1) || rc=$?
if [ "$rc" -ne 0 ] || sed 's/\x1b\[[0-9;]*m//g' <<<"$log" | grep -E '^(USER )?(SCRIPT |SHADER )?ERROR:' >/dev/null; then
  printf '%s\n' "$log" >&2
  echo "build.sh: Godot import failed (exit $rc)" >&2
  exit 1
fi
echo "build.sh: OK ($profile)"
