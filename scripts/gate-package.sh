#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Gate package for the owner session (VM-06, WP-M3-15): see tools/src/usn/gatepkg.py.
# Usage: scripts/gate-package.sh --run RUN_ID   (needs gh, uv, ffmpeg and USN_WORK_DIR)
set -euo pipefail
cd "$(dirname "$0")/.."
exec uv run --project tools --locked usn-gate-package "$@"
