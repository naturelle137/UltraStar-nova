#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX18 smoke: start a format's normal launcher inside RC-SIM (host, usn-rcsim), in headless Gamescope
# (the gaming-mode compositor), audio on a null sink, the default microphone as capture (PipeWire path), the
# iGPU selected as in RC-SIM; 8 s measurement run of the product. The record `rcsim.json` states whether
# every PID stayed in the scope (KPI-11 (a), R-25).
# Usage: smoke.sh OUT_DIR LAUNCHER...   e.g. smoke.sh out/tar /opt/usn-nova/usn-nova
#        smoke.sh out/fp  flatpak run io.github.naturelle137.UltraStarNova
# Env: USN_WORK_DIR (run records), USN_SMOKE_SECONDS (default 8). Needs a Flatpak with
# --filesystem=OUT_DIR access for the sandboxed launcher (the script passes it).
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
out=$(mkdir -p "${1:?usage: smoke.sh OUT_DIR LAUNCHER...}" && cd "$1" && pwd); shift
sink=usn_ex18_$$
mod=$(pactl load-module module-null-sink "sink_name=$sink")
trap 'pactl unload-module "$mod" || true' EXIT
gpu=$(cd "$root" && uv run --project tools --locked python -I -c \
  'from usn import rcsim; g=rcsim.igpu_env(rcsim.drm_enumerate(), rcsim.load_config()["gpu"]["vendor"]); print(g.get("MESA_VK_DEVICE_SELECT","").rstrip("!"), g.get("DRI_PRIME",""))' 2>/dev/null || true)
read -r gpu dri <<<"$gpu"  # the iGPU for Vulkan (Gamescope) and for OpenGL (the product, DRI_PRIME)
prefer=(); igpu_vars=(); [ -z "$gpu" ] || { prefer=(--prefer-vk-device "$gpu"); igpu_vars=("DRI_PRIME=$dri"); }
args=(--display-driver x11 --audio-driver Dummy --
  --usn-audio=device --usn-mic=device --usn-measure="${USN_SMOKE_SECONDS:-8}"
  "--usn-measure-out=$out/measure.json" "--usn-event-log=$out/events.jsonl" "--usn-config-dir=$out/cfg")
cd "$root"
env USN_AUDIO_DEVICE="$sink" PULSE_SINK="$sink" USN_SMOKE_OUT="$out" $(printf "%s " ${igpu_vars[@]+"${igpu_vars[@]}"}) \
  uv run --project tools --locked usn-rcsim run --lc LC-1 --wait-lock 3600 -- \
  gamescope --backend headless "${prefer[@]}" -W 1280 -H 720 -r 60 -- "$@" "${args[@]}" \
  >"$out/rcsim.out" 2>"$out/rcsim.err" && rc=0 || rc=$?
echo "exit=$rc" >"$out/exit"
exit "$rc"
