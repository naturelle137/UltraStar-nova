#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# User-level install, update and removal of the relocatable tarball (ADR-0037): no root, no package
# manager (works on an immutable Bazzite host). Install = update: extract beside the old version,
# switch the `current` link, keep exactly one previous version. Songs, settings and highscores live
# in the XDG directories and are never touched.
# Usage: install.sh TARBALL [PREFIX]     install or update (PREFIX default ~/.local)
#        install.sh --uninstall [PREFIX] remove the game and its links, keep user data
# Result: PREFIX/opt/ultrastar-nova/<stamp>/ (+ link current), PREFIX/bin/usn-nova,
#         PREFIX/share/applications/io.github.naturelle137.UltraStarNova.desktop (the entry Steam's
#         "Add a Non-Steam Game" lists; Steam starts the launcher in Gamescope) and the icon.
set -euo pipefail
id=io.github.naturelle137.UltraStarNova
die() { echo "install.sh: $*" >&2; exit 1; }
uninstall=0
if [ "${1:-}" = "--uninstall" ]; then uninstall=1; shift; fi
if [ "$uninstall" = 1 ]; then tarball=""; else tarball=${1:?usage: install.sh TARBALL [PREFIX] | --uninstall [PREFIX]}; shift; fi
prefix=${1:-${HOME:?HOME is not set}/.local}
case $prefix in /*) ;; *) die "PREFIX must be an absolute path" ;; esac
opt=$prefix/opt/ultrastar-nova
apps=$prefix/share/applications
icon=$prefix/share/icons/hicolor/256x256/apps/$id.png
mkdir -p "$prefix/opt"
lock=$prefix/opt/.ultrastar-nova.lock
# Uninstall deletes the lock file: after winning the lock, make sure it is still the file at the path.
while :; do
  exec 9>"$lock"
  flock 9
  [ "$(stat -L -c %d:%i /proc/self/fd/9)" = "$(stat -c %d:%i "$lock" 2>/dev/null || true)" ] && break
done

if [ "$uninstall" = 1 ]; then
  [ -L "$prefix/bin/usn-nova" ] && rm -f "$prefix/bin/usn-nova"
  rm -f "$apps/$id.desktop" "$icon"
  rm -rf -- "${opt:?}"
  rm -f -- "$lock"
  echo "removed the game from $prefix; songs and settings in the XDG directories are kept"
  exit 0
fi

[ -f "$tarball" ] || die "$tarball: no such file"
if [ -f "$tarball.sha256" ]; then
  (cd "$(dirname "$tarball")" && sha256sum -c --status "$(basename "$tarball").sha256") || die "checksum mismatch: $tarball"
fi
mkdir -p "$opt" "$prefix/bin" "$apps" "$(dirname "$icon")"
# Extract aside first: a broken archive never replaces a working install.
tmp=$(mktemp -d "$opt/.new.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
base=$(date +%Y%m%dT%H%M%S)
stamp=$base
i=0
while [ -e "$opt/$stamp" ] || [ -L "$opt/$stamp" ]; do
  i=$((i + 1))
  stamp=$base.$i
done
tar -C "$tmp" --strip-components=1 -xf "$tarball"
[ -x "$tmp/usn-nova" ] && [ -x "$tmp/game/usn-nova.x86_64" ] || die "$tarball is not a UltraStar nova artefact"
if [ -f "$tmp/glibc-min" ]; then
  need=$(cat "$tmp/glibc-min"); have=$(getconf GNU_LIBC_VERSION 2>/dev/null | sed 's/^glibc //' || true)
  if [ -n "$have" ] && [ "$(printf '%s\n%s\n' "$need" "$have" | sort -V | head -1)" != "$need" ]; then
    die "this game needs glibc $need or newer, this system has $have (Ubuntu 24.04 / Debian 13 or newer); nothing was installed"
  fi
fi
mv -T "$tmp" "$opt/$stamp"
old=$(readlink "$opt/current" 2>/dev/null || true)
ln -sfn "$stamp" "$opt/current.new" && mv -T "$opt/current.new" "$opt/current"
for d in "$opt"/*/; do
  n=$(basename "$d")
  [ "$n" = current ] || [ "$n" = "$stamp" ] || [ "$n" = "$old" ] || rm -rf -- "${opt:?}/${n:?}"
done
ln -sfn "$opt/current/usn-nova" "$prefix/bin/usn-nova"
[ ! -f "$opt/current/icon-256.png" ] || cp "$opt/current/icon-256.png" "$icon"
# Exec is the stable launcher link: an update needs no new entry, and Steam's shortcut keeps working.
cat >"$apps/$id.desktop" <<D
[Desktop Entry]
Type=Application
Name=UltraStar nova
Comment=Karaoke game
Exec=$opt/current/usn-nova
Icon=$id
Terminal=false
Categories=Game;
D
echo "installed $stamp (previous: ${old:-none}); start with $prefix/bin/usn-nova or from the menu"
