#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Product gate (WP-M1-52): build the Rust core + gdext, Rust unit/contract tests, headless
# Godot tests (start/quit, control interface, event log, no network socket, i18n).
# Toolchain: cargo on PATH (CI) or inside distrobox usn-dev (dev PC, ADR-0021); Godot 4.7.x via
# USN_GODOT or ~/.local/share/usn-godot/ (runs on the host).
set -euo pipefail
cd "$(dirname "$0")/.."

run=()
if ! command -v cargo >/dev/null 2>&1; then
  if command -v distrobox >/dev/null 2>&1; then
    run=(distrobox enter usn-dev --)
  else
    echo "ERROR: cargo not found (install Rust, or use distrobox usn-dev; ADR-0021)." >&2
    exit 1
  fi
fi

# the song preparation environment is synced on the host (uv may be missing in usn-dev)
uv sync --project product/prep --locked --quiet
"${run[@]}" product/build.sh
"${run[@]}" cargo test --manifest-path product/Cargo.toml --locked
uv run --project tools --locked python -I -m pytest product/tests -p no:cacheprovider
