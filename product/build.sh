#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Build the Rust core (gdext) and install it into the Godot project with the song preparation
# launcher (bin/usn-prep, ADR-0032); import the project so Godot registers the extension.
# Usage: product/build.sh [--release]
# Env: USN_GODOT=/path/to/godot (default: newest in ~/.local/share/usn-godot/).
#      USN_IMPORT_TIMEOUT=whole seconds per Godot import attempt (default 90).
set -euo pipefail
cd "$(dirname "$0")"
profile=debug; flag=()
if [ "${1:-}" = "--release" ]; then profile=release; flag=(--release); fi
cargo build "${flag[@]}" -p usn-gdext -p usn-wish
mkdir -p godot/bin
cp "target/$profile/libusn_gdext.so" godot/bin/libusn_gdext.so
# LAN helper of the song wishes (issue #833, PFS-57): a process of its own, started by the game only
# while Settings > General > Song wishes is on; std only, no library beside it.
cp "target/$profile/usn-wishd" godot/bin/usn-wishd
# Video decoder (ADR-0038): the FFmpeg LGPL libraries the extension links, beside it under their
# sonames (its runpath is $ORIGIN); build-ffmpeg.sh reuses the build cargo just used.
ffmpeg=$(video/build-ffmpeg.sh)
rm -f godot/bin/libav*.so* godot/bin/libsw*.so*
for so in "$ffmpeg"/lib/lib*.so.*; do
  v=${so##*.so.}
  [[ $v == *.* ]] || cp -L "$so" godot/bin/  # only the soname (libavcodec.so.63)
done
# Song preparation worker (ADR-0032), started through a launcher that execs Python (one process:
# ending it ends the worker). --release: bundled beside the game, standalone CPython and the locked
# environment without dev tools, launcher relative to itself (bundle-prep.sh; needs uv, fails the
# build). Otherwise the locked environment of the checkout (`uv sync --project product/prep
# --locked`) with a launcher into it; without it the game runs without preparation.
if [ "$profile" = release ]; then
  ./bundle-prep.sh godot/bin
else
  if [ -f prep/pyproject.toml ] && command -v uv >/dev/null 2>&1; then
    uv sync --project prep --locked --quiet || echo "build.sh: uv sync of product/prep failed" >&2
  fi
  if [ -x prep/.venv/bin/python ]; then
    printf '#!/bin/sh\nexec "%s/prep/.venv/bin/python" -m usn_prep "$@"\n' "$(pwd)" >godot/bin/usn-prep
    chmod +x godot/bin/usn-prep
  else
    rm -f godot/bin/usn-prep
    [ ! -f prep/pyproject.toml ] || echo "build.sh: product/prep not synced; song preparation unavailable" >&2
  fi
fi
# Preparation models (ADR-0033): copied hash-checked from a local source into the model directory
# the game reads ($USN_MODEL_DIR, else <data dir>/models), so no one has to run a command (#611).
# Source: $USN_MODEL_SOURCE, else the data directory beside the main checkout (ADR-0021,
# .env.example). Without the files the build goes on and the game says which model is missing.
if [ -x godot/bin/usn-prep ]; then
  main=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null) && main=${main%/.git} || main=$(cd .. && pwd)
  source=${USN_MODEL_SOURCE:-$main-data/models}
  godot/bin/usn-prep install-models --from "$source" >&2 \
    || echo "build.sh: preparation models incomplete (source $source; set USN_MODEL_SOURCE)" >&2
fi
# Release: NOTICES and SBOM of the whole build (DR-REL-R3, WP-M3-14). Fails on a component with a
# missing or AGPL-incompatible licence and on a shipped font, image or library no one lists.
# Written to godot/bin/notices/ after the engine lookup below.
# Same lookup as usn.productrun.godot(), never PATH: an older engine cannot load the extension (#514).
godot="${USN_GODOT:-$(ls "$HOME"/.local/share/usn-godot/Godot_v*_linux.x86_64 2>/dev/null | LC_ALL=C sort | tail -1 || true)}"
[ -n "$godot" ] || { echo "build.sh: Godot not found (set USN_GODOT)" >&2; exit 1; }
if [ "$profile" = release ]; then
  command -v uv >/dev/null 2>&1 || { echo "build.sh: uv not found (release notices)" >&2; exit 1; }
  rm -rf godot/bin/notices; mkdir -p godot/bin/notices
  : >godot/bin/notices/.gdignore
  # cargo runs here, not inside the generator: on the dev PC it is a container command (package.sh)
  meta=$(mktemp); trap 'rm -f "$meta"' EXIT
  cargo metadata --format-version 1 --locked --filter-platform x86_64-unknown-linux-gnu >"$meta"
  uv run --project ../tools --locked usn-release-notices --game . --out godot/bin/notices --metadata "$meta" \
    --prep-notices godot/bin/usn-prep-env/notices --engine-version "$("$godot" --version | head -1)" \
    --commit "$(git rev-parse HEAD 2>/dev/null || echo unknown)" >/dev/null \
    || { echo "build.sh: release notices failed (unlisted or incompatible component)" >&2; exit 1; }
fi
# Cold-cache workaround (#381): Godot 4.7.2 aborts (SIGABRT) when --import loads a GDExtension
# for the first time during its file scan. Listing it beforehand makes Godot load it at startup.
mkdir -p godot/.godot
grep -qxF res://usn.gdextension godot/.godot/extension_list.cfg 2>/dev/null \
  || echo res://usn.gdextension >>godot/.godot/extension_list.cfg
# --import exits 0 even if a library, script or asset fails to load: check its error lines too.
#
# Godot 4.7.2 crashes sporadically (about 1 cold import in 10: SIGABRT "double free or corruption"
# or SIGSEGV) while reimporting the variable TTFs in godot/fonts; the same tree passes on the next
# run (#553 CI). It can also hang: a CI import did not end within 300 s and nothing was retried,
# where a cold import takes about 8 s on 4 loaded CPUs. So each attempt is time-limited. Only a
# crash (exit 134/139) or a hang is retried, at most 3 attempts in total (3 x 95 s stays below the
# 300 s of tests/test_build.py); an exit 0 with error lines or any other exit code fails at once.
limit=${USN_IMPORT_TIMEOUT:-90}
for attempt in 1 2 3; do
  rc=0; start=$SECONDS
  log=$(timeout --foreground -k 5 "$limit" "$godot" --headless --path godot --import 2>&1) || rc=$?
  # 124: ended by the limit. 137: ignored it and was killed (before the limit: someone else did).
  if [ "$rc" -eq 124 ] || { [ "$rc" -eq 137 ] && [ $((SECONDS - start)) -ge "$limit" ]; }; then
    why=hung
  elif [ "$rc" -eq 134 ] || [ "$rc" -eq 139 ]; then
    why=crashed
  else
    break
  fi
  [ "$attempt" -lt 3 ] || break
  echo "build.sh: Godot import $why (exit $rc), retrying" >&2
done
if [ "$rc" -ne 0 ] || sed 's/\x1b\[[0-9;]*m//g' <<<"$log" | grep -E '^(USER )?(SCRIPT |SHADER )?ERROR:' >/dev/null; then
  printf '%s\n' "$log" >&2
  echo "build.sh: Godot import failed (exit $rc)" >&2
  exit 1
fi
echo "build.sh: OK ($profile)"
