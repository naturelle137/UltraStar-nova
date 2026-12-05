#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Run a host command with cargo available: cargo on PATH (CI), else the shim into distrobox
# usn-dev (dev PC, ADR-0021). Fails without both, so Rust tests are never skipped silently.
# Usage: with-cargo.sh COMMAND [ARG...]
set -euo pipefail

if ! command -v cargo >/dev/null 2>&1; then
  if ! command -v distrobox >/dev/null 2>&1; then
    echo "ERROR: cargo not found (install Rust, or use distrobox usn-dev; ADR-0021). Not run: $*" >&2
    exit 1
  fi
  PATH="$(cd "$(dirname "$0")" && pwd)/toolbox-bin:$PATH"
fi
exec "$@"
