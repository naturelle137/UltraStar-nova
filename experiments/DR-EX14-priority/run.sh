#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX14 priority driver: song outer, cell inner (README). Resumable: a cell with an eligible
# chunk for the song is skipped by usn-lc2run itself. One chunk per call; blocks on the host lock.
# usage: run.sh STAGE(1|2) [MAX_CHUNKS]   (env: REPO = repo root, default: this checkout)
set -uo pipefail
REPO=${REPO:-$(cd "$(dirname "$0")/../.." && pwd)}
stage=$1; max=${2:-1000}
cd "$REPO"
mapfile -t ids < <(uv run --project tools python -I -c '
import sys
from usn import syncrun
ids = syncrun.gate_ids()
stage = int(sys.argv[1])
print("\n".join(i[:8] for k, i in enumerate(ids) if (k % 3 == 0) == (stage == 1)))' "$stage")
n=0
for id in "${ids[@]}"; do
  for bal in --ballast --no-ballast; do
    for arm in nice19 batch cgroup paused; do
      [ "$n" -ge "$max" ] && exit 0
      tag=bal; [ "$bal" = --no-ballast ] && tag=nobal
      run="pri-$arm-$tag"
      status=$(/var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus uv run --project tools usn-lc2run status --run "$run" 2>/dev/null)
      case "$status" in *"\"$id"*) continue;; esac
      /var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus bwrap --dev-bind / / \
        --tmpfs /tmp/.X11-unix --tmpfs /dev/input --die-with-parent -- \
        uv run --project tools usn-lc2run run --run "$run" --policy "$arm" "$bal" \
        --songs "$id" --max-chunks 1
      n=$((n + 1))
    done
  done
done
