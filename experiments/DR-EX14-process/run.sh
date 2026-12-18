#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX14 process driver: song outer, arm inner, arm order rotated by song index (README).
# Resumable: a cell with an eligible chunk for the song is skipped by this script. One chunk per
# call of usn-lc2run; blocks on the host lock.
# usage: run.sh STAGE(1|2) [MAX_CHUNKS]   (env: REPO = repo root, default: this checkout)
# Both stages are mandatory before the verdict (README); order is free.
#   stage 1: condition with ballast, arms capped, pause-in-product, core-limit
#   stage 2: condition without ballast, arms real, capped, pause-in-product, core-limit
set -uo pipefail
REPO=${REPO:-$(cd "$(dirname "$0")/../.." && pwd)}
stage=$1; max=${2:-1000}
cd "$REPO"
if [ "$stage" = 1 ]; then
  arms=(capped pause-in-product core-limit); bal=--ballast; tag=bal
else
  arms=(real capped pause-in-product core-limit); bal=--no-ballast; tag=nobal
fi
mapfile -t ids < <(uv run --project tools python -I -c '
from usn import syncrun
print("\n".join(i[:8] for i in syncrun.gate_ids()))')
n=0
for k in "${!ids[@]}"; do
  id=${ids[$k]}
  for j in "${!arms[@]}"; do
    arm=${arms[$(((j + k) % ${#arms[@]}))]}
    [ "$n" -ge "$max" ] && exit 0
    run="proc-$arm-$tag"
    status=$(/var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus uv run --project tools usn-lc2run status --run "$run" 2>/dev/null)
    case "$status" in *"\"$id"*) continue;; esac
    /var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus bwrap --dev-bind / / \
      --tmpfs /tmp/.X11-unix --tmpfs /dev/input --die-with-parent -- \
      uv run --project tools usn-lc2run run --run "$run" --worker "$arm" "$bal" \
      --songs "$id" --max-chunks 1
    n=$((n + 1))
  done
done
