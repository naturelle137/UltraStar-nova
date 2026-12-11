#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX18 spike: stage the relocatable tree all three formats wrap (ADR-0028 product, ADR-0032 worker).
# Needs product/build.sh --release done and a Godot 4.7.x binary (USN_GODOT or ~/.local/share/usn-godot).
# Usage: stage.sh DEST      -> DEST/{usn-nova,godot/Godot,game/,game/bin/usn-prep*}
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
dest=${1:?usage: stage.sh DEST}
godot=${USN_GODOT:-$(ls "$HOME"/.local/share/usn-godot/Godot_v*_linux.x86_64 | LC_ALL=C sort | tail -1)}
[ -f "$root/product/godot/bin/usn-prep" ] || { echo "stage.sh: run product/build.sh --release first" >&2; exit 1; }
rm -rf "$dest"; mkdir -p "$dest/godot" "$dest/game"
cp "$godot" "$dest/godot/Godot"
# The project without editor state: the import cache (.godot) is kept, it makes the first start cold-cache safe.
tar -C "$root/product/godot" --exclude='.godot/editor' -cf - . | tar -C "$dest/game" -xf -
cat >"$dest/usn-nova" <<'L'
#!/bin/sh
# Launcher: finds everything relative to itself, also through a symlink (relocatable); data and config follow XDG (Godot user dir).
here=$(dirname "$(readlink -f "$0")")
exec "$here/godot/Godot" --path "$here/game" "$@"
L
chmod +x "$dest/usn-nova"
