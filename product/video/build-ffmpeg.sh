#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Video decoder libraries of the product (ADR-0037): FFmpeg as an LGPL build (no GPL, no nonfree,
# no autodetected system libraries) with dav1d for AV1, built from pinned, checksummed upstream
# sources into a per-user cache. Shared FFmpeg libraries (relinkable, LGPL); dav1d (BSD-2-Clause)
# is linked statically into libavcodec. Idempotent: an existing build of this script is reused.
# Needs gcc, make, pkg-config, nasm, meson and ninja/samu (usn-dev toolbox, CI apt packages).
# Prints the install prefix (include/, lib/) as the last line of stdout; everything else on stderr.
# Env: USN_FFMPEG_CACHE (default ${XDG_CACHE_HOME:-~/.cache}/usn-ffmpeg).
set -euo pipefail

FFMPEG_VERSION=9.1
FFMPEG_SHA256=1a4d394ae63d190a526cd052eb4415c156b5c5e2df37efab41a7de0b8fde2433
DAV1D_VERSION=1.5.5
DAV1D_SHA256=ca96b1d0ba3f01f55de7231d775892b64994ba061aaeeaaa4f662a390b3abf9e

# Only what the song selection and the play screen need: the MP4/MOV demuxer, H.264 and AV1
# (dav1d) decoders, scaling to RGB. Everything else (encoders, network, devices, filters,
# programs, hardware APIs) is off; --disable-autodetect keeps installed libraries out.
FFMPEG_CONFIG=(
  --disable-gpl --disable-nonfree --disable-version3
  --enable-shared --disable-static --enable-pic
  --disable-autodetect --disable-everything --disable-programs --disable-doc --disable-network
  --disable-avdevice --disable-avfilter --disable-swresample
  --enable-protocol=file --enable-demuxer=mov --enable-parser=h264,av1
  --enable-decoder=h264,libdav1d --enable-libdav1d --enable-swscale
)

script="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
key=$(sha256sum "$script" | cut -c1-16)
cache="${USN_FFMPEG_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/usn-ffmpeg}"
prefix="$cache/$key"
mkdir -p "$cache"

# one build at a time per cache (parallel worktrees, cargo build scripts)
exec 9>"$cache/.lock"
flock 9

if [ ! -f "$prefix/.done" ]; then
  for t in gcc make pkg-config nasm meson; do
    command -v "$t" >/dev/null || { echo "build-ffmpeg.sh: '$t' not found (usn-dev toolbox: scripts/dev/setup-distrobox.sh)" >&2; exit 1; }
  done
  command -v ninja >/dev/null || command -v samu >/dev/null \
    || { echo "build-ffmpeg.sh: neither 'ninja' nor 'samu' found" >&2; exit 1; }
  work=$(mktemp -d "$cache/build.XXXXXX")
  trap 'rm -rf "$work"' EXIT
  fetch() { # url sha256 file
    curl -fsSL --retry 3 -o "$work/$3" "$1" >&2
    echo "$2  $work/$3" | sha256sum -c --quiet - >&2
    tar -xf "$work/$3" -C "$work"
  }
  fetch "https://ffmpeg.org/releases/ffmpeg-$FFMPEG_VERSION.tar.xz" "$FFMPEG_SHA256" ffmpeg.tar.xz
  fetch "https://downloads.videolan.org/pub/videolan/dav1d/$DAV1D_VERSION/dav1d-$DAV1D_VERSION.tar.xz" "$DAV1D_SHA256" dav1d.tar.xz
  stage="$work/prefix"
  jobs=$(nproc)
  (
    cd "$work/dav1d-$DAV1D_VERSION"
    meson setup build --prefix="$stage" --libdir=lib --buildtype=release --default-library=static \
      -Db_staticpic=true -Denable_tools=false -Denable_tests=false -Denable_examples=false >&2
    meson compile -C build -j "$jobs" >&2
    meson install -C build >&2
  )
  (
    cd "$work/ffmpeg-$FFMPEG_VERSION"
    # no runpath of their own: the extension links all four libraries and finds them through its
    # $ORIGIN runpath (the dynamic loader reuses a library already loaded by its soname)
    PKG_CONFIG_PATH="$stage/lib/pkgconfig" ./configure --prefix="$stage" --libdir="$stage/lib" \
      --pkg-config-flags=--static "${FFMPEG_CONFIG[@]}" >&2
    make -j "$jobs" >&2
    make install >&2
  )
  rm -rf "$stage/share" "$stage/lib/pkgconfig" "$stage/lib/libdav1d.a" "$stage/include/dav1d"
  cp "$work/ffmpeg-$FFMPEG_VERSION/COPYING.LGPLv2.1" "$work/ffmpeg-$FFMPEG_VERSION/LICENSE.md" "$stage/"
  cp "$work/dav1d-$DAV1D_VERSION/COPYING" "$stage/COPYING.dav1d"
  printf 'ffmpeg %s sha256 %s\ndav1d %s sha256 %s\nconfigure %s\n' "$FFMPEG_VERSION" "$FFMPEG_SHA256" \
    "$DAV1D_VERSION" "$DAV1D_SHA256" "${FFMPEG_CONFIG[*]}" >"$stage/BUILDINFO"
  rm -rf "$prefix"
  mv "$stage" "$prefix"
  touch "$prefix/.done"
fi
echo "$prefix"
