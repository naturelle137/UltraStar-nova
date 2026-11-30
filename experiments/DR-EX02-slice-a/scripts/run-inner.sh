#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# The measured process tree: nested Gamescope 1920x1080@60 -> slice binary (-> pw-play for AT-02).
# Env: APP, FIX, OUT, QUANTUM, LOCALE, STALL (ms, xrun injection), EXTRA (extra app args).
set -euo pipefail
# wgpu ignores the Mesa device-select variables for adapter choice; select the iGPU by name (recorded finding)
export WGPU_ADAPTER_NAME="${WGPU_ADAPTER_NAME:-Intel}"
exec gamescope -W 1920 -H 1080 -w 1920 -h 1080 -r 60 -- "$APP" \
  --song "$FIX/version-modern.wav" --notes "$FIX/version-modern.notes.json" \
  --report "$OUT/report.json" --in-match usn_at02 --at02-target usn_at02 \
  --quantum "${QUANTUM:-0}" ${STALL:+--stall-ms $STALL} --locale "${LOCALE:-en}" ${EXTRA:-}
