#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# One command from a clean checkout to the installable artefact (ADR-0037, WP-M3-10): the relocatable
# tarball usn-nova.tar.xz with the game exported with the Godot release template (not the editor
# binary), the Rust library, the pruned song preparation bundle and the NOTICES/SBOM of the whole
# release build (`build.sh --release`, WP-M3-14). The tree finds everything relative to itself.
# Usage: product/package.sh [OUT_DIR]      (default product/dist; writes OUT_DIR/usn-nova.tar.xz and .sha256)
# Env: USN_GODOT (engine, default newest in ~/.local/share/usn-godot/, as build.sh);
#      USN_GODOT_TEMPLATES_DIR (cache of the export templates, default ~/.cache/usn-godot-templates;
#      downloaded once, sha512 pinned below); SOURCE_DATE_EPOCH (archive time, default commit time).
# Needs: cargo (else distrobox usn-dev), uv, unzip, curl (first run), xz, tar, and the build tools of
# video/build-ffmpeg.sh.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${1:-$here/dist}
# The template must match the engine that imports the project: one pinned release, sha512 from the
# upstream SHA512-SUMS of that release.
version=4.7.2.stable
tpz=Godot_v4.7.2-stable_export_templates.tpz
tpz_sha512=ca4d71c4d7b81dfc15d1a98baa07534aa95b03fdda78a0075b06672e1648d2e5f40980c9adc28d23e1b92e732ee7bf3461997aa804af74ec2fcd7a93ccb84079
tpz_url=https://github.com/godotengine/godot/releases/download/4.7.2-stable/$tpz
die() { echo "package.sh: $*" >&2; exit 1; }
for c in uv unzip xz tar; do command -v "$c" >/dev/null 2>&1 || die "$c not found"; done

godot="${USN_GODOT:-$(ls "$HOME"/.local/share/usn-godot/Godot_v*_linux.x86_64 2>/dev/null | LC_ALL=C sort | tail -1 || true)}"
[ -n "$godot" ] || die "Godot not found (set USN_GODOT)"
case "$("$godot" --version | head -1)" in
  "$version".*) ;;
  *) die "engine $("$godot" --version | head -1) does not match the pinned export template $version" ;;
esac

cache=${USN_GODOT_TEMPLATES_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/usn-godot-templates}
mkdir -p "$cache" "$out"
out=$(cd "$out" && pwd)
if ! { [ -f "$cache/$tpz" ] && echo "$tpz_sha512  $cache/$tpz" | sha512sum -c --status -; }; then
  command -v curl >/dev/null 2>&1 || die "curl not found (export templates)"
  curl -fsSL -o "$cache/$tpz.part" "$tpz_url"
  echo "$tpz_sha512  $cache/$tpz.part" | sha512sum -c --status - || { rm -f "$cache/$tpz.part"; die "export templates: sha512 mismatch"; }
  mv "$cache/$tpz.part" "$cache/$tpz"
fi
work=$(mktemp -d "$out/.package.XXXXXX")
trap 'rm -rf "$work"' EXIT
# Only the Linux release template, in a data home of its own: the engine finds it there and the user's
# Godot installation is untouched.
tdir=$work/xdg/godot/export_templates/$version
mkdir -p "$tdir"
unzip -q -j "$cache/$tpz" templates/linux_release.x86_64 templates/version.txt -d "$tdir"

# Build the game and the worker bundle with notices (release profile). cargo of the dev PC lives in a container.
if ! command -v cargo >/dev/null 2>&1; then
  distrobox=$(command -v distrobox) || die "cargo not found (install Rust, or use distrobox usn-dev; ADR-0021)"
  mkdir -p "$work/shim"
  # the container shares PATH and home: inside it the shim steps aside and the container's cargo runs
  cat >"$work/shim/cargo" <<L
#!/bin/sh
if [ -n "\${CONTAINER_ID:-}" ]; then PATH=\${PATH#"$work/shim:"}; exec cargo "\$@"; fi
exec "$distrobox" enter usn-dev -- cargo "\$@"
L
  chmod +x "$work/shim/cargo"
  PATH=$work/shim:$PATH
fi
"$here/build.sh" --release

root=$work/usn-nova
mkdir -p "$root/game"
export_log=$(XDG_DATA_HOME=$work/xdg "$godot" --headless --path "$here/godot" --export-release Linux "$root/game/usn-nova.x86_64" 2>&1) \
  || { printf '%s\n' "$export_log" >&2; die "Godot export failed"; }
if sed 's/\x1b\[[0-9;]*m//g' <<<"$export_log" | grep -E '^(USER )?(SCRIPT |SHADER )?ERROR:' >/dev/null; then
  printf '%s\n' "$export_log" >&2; die "Godot export reported errors"
fi
for f in usn-nova.x86_64 usn-nova.pck libusn_gdext.so; do
  [ -f "$root/game/$f" ] || { printf '%s\n' "$export_log" >&2; die "export lacks game/$f"; }
done
# Song preparation worker beside the executable (the game looks there first), the notices at the top.
cp -a "$here/godot/bin/usn-prep" "$here/godot/bin/usn-prep-env" "$root/game/"
# LAN helper of the song wishes (#833), beside the executable like the worker.
cp -a "$here/godot/bin/usn-wishd" "$root/game/"
cp -a "$here/godot/bin/notices" "$root/NOTICES"
rm -f "$root/NOTICES/.gdignore" "$root/game/usn-prep-env/.gdignore"
# FFmpeg and dav1d (LGPL-2.1-or-later, BSD-2-Clause; ADR-0038 §Consequences): the four shared libraries beside
# the extension (its $ORIGIN runpath finds them; they stay replaceable, the soname files are kept), the licence
# texts and build record from the build prefix, and the corresponding source: the two pinned tarballs and the
# script that builds them.
prefix=$("$here/video/build-ffmpeg.sh" 2>/dev/null | tail -1)
[ -f "$prefix/BUILDINFO" ] || die "FFmpeg build prefix not found"
for lib in libavformat libavcodec libavutil libswscale; do
  ls "$here"/godot/bin/"$lib".so.* >/dev/null 2>&1 || die "$lib is not in godot/bin"
  cp -a "$here"/godot/bin/"$lib".so.* "$root/game/"
done
ff=$root/NOTICES/ffmpeg
mkdir -p "$ff"
cp "$prefix"/COPYING.LGPLv2.1 "$prefix"/LICENSE.md "$prefix"/COPYING.dav1d "$prefix"/BUILDINFO "$ff/"
cp "$here/video/build-ffmpeg.sh" "$ff/"
srcs=${XDG_CACHE_HOME:-$HOME/.cache}/usn-ffmpeg/source
mkdir -p "$srcs"
setting() { sed -n "s/^$1=//p" "$here/video/build-ffmpeg.sh" | head -1; }
fetch_source() { # file url sha256
  if [ -f "$srcs/$1" ] && echo "$3  $srcs/$1" | sha256sum -c --status -; then return 0; fi
  command -v curl >/dev/null 2>&1 || die "curl not found (FFmpeg source)"
  curl -fsSL --retry 3 -o "$srcs/$1.part" "$2"
  echo "$3  $srcs/$1.part" | sha256sum -c --status - || { rm -f "$srcs/$1.part"; die "$1: sha256 mismatch"; }
  mv "$srcs/$1.part" "$srcs/$1"
}
fv=$(setting FFMPEG_VERSION); dv=$(setting DAV1D_VERSION)
fetch_source "ffmpeg-$fv.tar.xz" "https://ffmpeg.org/releases/ffmpeg-$fv.tar.xz" "$(setting FFMPEG_SHA256)"
fetch_source "dav1d-$dv.tar.xz" "https://downloads.videolan.org/pub/videolan/dav1d/$dv/dav1d-$dv.tar.xz" "$(setting DAV1D_SHA256)"
cp "$srcs/ffmpeg-$fv.tar.xz" "$srcs/dav1d-$dv.tar.xz" "$ff/"
cat >"$root/usn-nova" <<'L'
#!/bin/sh
# Launcher: finds everything relative to itself, also through a link; config and data follow XDG.
here=$(dirname "$(readlink -f "$0")")
exec "$here/game/usn-nova.x86_64" "$@"
L
chmod +x "$root/usn-nova"
# The highest glibc the tree needs is recorded for install.sh, which refuses an older host with a readable
# message. The release build runs on the baseline distribution (Ubuntu 24.04, glibc 2.39); the Artefact
# workflow fails when the recorded version is higher.
"$here/glibc-check.sh" "$root" >"$root/glibc-min"
# Icon of the desktop entry and the install script (product/install.sh) beside the launcher.
cp "$here/../assets/brand/app-icon-dark-256.png" "$root/icon-256.png"
cp "$here/install.sh" "$root/install.sh"

# Archive: sorted names, fixed owner and time; xz because the Python bundle compresses well.
epoch=${SOURCE_DATE_EPOCH:-$(git -C "$here" log -1 --format=%ct 2>/dev/null || echo 0)}
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$epoch" -C "$work" -cf - usn-nova \
  | xz -T0 -6 >"$work/usn-nova.tar.xz"
mv -f "$work/usn-nova.tar.xz" "$out/usn-nova.tar.xz"
(cd "$out" && sha256sum usn-nova.tar.xz >usn-nova.tar.xz.sha256)
echo "package.sh: OK $out/usn-nova.tar.xz ($(du -h "$out/usn-nova.tar.xz" | cut -f1))"
