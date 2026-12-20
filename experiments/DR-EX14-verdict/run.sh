#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX14 verdict driver (README): one chunk per call of the harness, each under a blocking flock
# on the host lock (the shared host's queue), until the harness reports done or stops.
# usage: run.sh lc0|lc2|lc2-r2 [MAX_CHUNKS] [SONGS]  (env: REPO = checkout to run from, default: this one)
set -uo pipefail
REPO=${REPO:-$(cd "$(dirname "$0")/../.." && pwd)}
mode=$1; max=${2:-1000}; songs=${3:-}
cd "$REPO"
lock=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/usn-rcsim.lock
wc=/var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus
bw=(bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --tmpfs /dev/input --die-with-parent --)
case "$mode" in
  lc0)    cmd=(uv run --project tools usn-lc0run run --run ver-lc0 --max-chunks 1) ;;
  lc2)    cmd=(uv run --project tools usn-lc2run run --run ver-lc2 --ballast --keep-traces --max-chunks 1) ;;
  lc2-r2) cmd=(uv run --project tools usn-lc2run run --run ver-lc2-r2 --ballast --keep-traces --max-chunks 1) ;;
  *) echo "usage: run.sh lc0|lc2|lc2-r2 [MAX_CHUNKS] [SONGS]" >&2; exit 2 ;;
esac
[ -n "$songs" ] && cmd+=(--songs "$songs")
n=0
while [ "$n" -lt "$max" ]; do
  out=$(flock -w 14400 "$lock" env USN_RCSIM_LOCK_HELD=flock "$wc" "${bw[@]}" "${cmd[@]}")
  rc=$?
  echo "$out"
  case "$out" in *'"done": true'*) exit 0;; esac
  case "$out" in
    *'"host not quiet"'*) sleep 15 ;;  # poll the shared host until it is quiet (10 s sampling)
    *) [ "$rc" -eq 0 ] || sleep 60 ;;  # lock timeout or a failed chunk: back off
  esac
  case "$out" in *'"host not quiet"'*) ;; *) n=$((n + 1)) ;; esac
done
