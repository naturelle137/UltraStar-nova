#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# One slice-A run on the host. usage: run.sh RUN_ID QUANTUM [rcsim] [novsync]
# Needs: USN_WORK_DIR, built binary (APP, default $CARGO_TARGET_DIR/release/dr-ex02-slice-a),
# fixtures from `usn-fixtures generate --set ds-fix-audio`. Run on the host, never via distrobox enter (ADR-0021).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
: "${USN_WORK_DIR:?}"
export APP=${APP:-${CARGO_TARGET_DIR:?set CARGO_TARGET_DIR or APP}/release/dr-ex02-slice-a}
export FIX=${FIX:-$USN_WORK_DIR/fixtures}
run=$1; export QUANTUM=$2; shift 2
export OUT=$USN_WORK_DIR/runs/dr-ex02-a-$run; mkdir -p "$OUT"
mode=dev; extra=""
for a in "$@"; do case $a in rcsim) mode=rcsim ;; novsync) extra="--novsync" ;; esac; done
export EXTRA=$extra
# iGPU selection (recorded variables of usn-rcsim, ADR-0018)
eval "$(cd "$repo/tools" && uv run --quiet python -c "
from usn.rcsim import drm_enumerate, igpu_env
for k, v in igpu_env(drm_enumerate(), '0x8086').items(): print(f'export {k}={v}')")"
mod=$("$here/at02.sh" load); trap '"$here/at02.sh" unload "$mod" >/dev/null' EXIT
(
  for _ in $(seq 600); do grep -q "Created swapchain" "$OUT/app.log" 2>/dev/null && break; sleep 0.1; done
  python3 "$here/vpad.py" 6 0.8 down south up south > "$OUT/vpad.log" 2>&1
) &
vp=$!
set +e
# PipeWire-side cross-check of xruns (ERR column per node), sampled by the harness outside the scope
pw-top -b -n 30 > "$OUT/pw-top.log" 2>&1 &
ptop=$!
if [ "$mode" = rcsim ]; then
  (cd "$repo/tools" && uv run --quiet usn-rcsim run --lc LC-1 -- bash "$here/run-inner.sh") > "$OUT/app.log" 2>&1
else
  timeout 120 bash "$here/run-inner.sh" > "$OUT/app.log" 2>&1
fi
rc=$?
wait $vp 2>/dev/null; kill $ptop 2>/dev/null || true
echo "exit $rc ; $OUT"
