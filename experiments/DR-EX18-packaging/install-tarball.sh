#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX18 prototype of the install and update path of the relocatable tarball (user level, no root,
# no package manager; works on an immutable Bazzite host). Install = update: extract next to the old
# version, switch the `current` link, keep the previous version one step back. User data lives in the
# XDG directories, never in the install tree.
# Usage: install-tarball.sh TARBALL [PREFIX]    (PREFIX default ~/.local; HOME-independent for tests)
set -euo pipefail
tarball=${1:?usage: install-tarball.sh TARBALL [PREFIX]}
prefix=${2:-$HOME/.local}
opt=$prefix/opt/ultrastar-nova
id=io.github.naturelle137.UltraStarNova
stamp=$(date +%Y%m%dT%H%M%S)
mkdir -p "$opt/$stamp" "$prefix/bin" "$prefix/share/applications"
tar -C "$opt/$stamp" --strip-components=1 -xf "$tarball"
old=$(readlink "$opt/current" 2>/dev/null || true)
ln -sfn "$stamp" "$opt/current.new" && mv -T "$opt/current.new" "$opt/current"
# Keep exactly one previous version for rollback; drop older ones.
for d in "$opt"/*/; do
  n=$(basename "$d")
  [ "$n" = current ] || [ "$n" = "$stamp" ] || [ "$n" = "$old" ] || rm -rf -- "${opt:?}/${n:?}"
done
ln -sfn "$opt/current/usn-nova" "$prefix/bin/usn-nova"
# The entry Steam's "Add a Non-Steam Game" lists and the desktop menu shows.
cat >"$prefix/share/applications/$id.desktop" <<D
[Desktop Entry]
Type=Application
Name=UltraStar nova
Exec=$opt/current/usn-nova
Categories=Game;
D
echo "installed $stamp (previous: ${old:-none}); launcher $prefix/bin/usn-nova"
