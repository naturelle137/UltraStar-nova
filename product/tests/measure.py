# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""WP-M1-52 integration measurement on the host inside RC-SIM (ADR-0018, ADR-0021).

Runs the product (Godot + gdext + Rust cpal output) on a private null sink, inside
`usn-rcsim run`, for N seconds and combines the product's measurement JSON with the RC-SIM
verdict. Output stays under $USN_WORK_DIR/runs/ (never committed). Not part of check.sh.

  uv run --project tools --locked python -I product/tests/measure.py [--seconds 30] [--lc LC-0|LC-1]
        [--mode window|headless] [--driver device|null]
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from usn import rcsim

ROOT = Path(__file__).resolve().parents[2]
SINK = "usn_m52_sink"


def godot() -> str:
    env = os.environ.get("USN_GODOT")
    if env:
        return env
    return str(sorted((Path.home() / ".local/share/usn-godot").glob("Godot_v*_linux.x86_64"))[-1])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--lc", default="LC-1")
    ap.add_argument("--mode", choices=("window", "headless"), default="window")
    ap.add_argument("--driver", choices=("device", "null"), default="device")
    a = ap.parse_args()
    if a.lc.startswith("LC-2"):
        # `--usn-measure` prepares nothing (a resumed queue would load the machine) and plays no song:
        # the LC-2/MD2 condition (a gate song played while the product queue prepares) is `usn-lc2run`.
        print("measure.py: LC-2 needs the product queue running during play; use usn-lc2run (WP-M5-07)", file=sys.stderr)
        return 2
    work = Path(os.environ["USN_WORK_DIR"])
    out_dir = work / "runs" / f"m52-{time.strftime('%Y%m%dT%H%M%S')}"
    out_dir.mkdir(parents=True)
    out = out_dir / "measure.json"
    mod = subprocess.run(
        ["pactl", "load-module", "module-null-sink", f"sink_name={SINK}"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    try:
        env = dict(os.environ, USN_AUDIO_DEVICE=SINK, PULSE_SINK=SINK)
        prod = [
            godot(), "--path", str(ROOT / "product/godot"), "--audio-driver", "Dummy",
        ]
        user = [
            "--", f"--usn-audio={a.driver}", f"--usn-measure={a.seconds}",
            f"--usn-measure-out={out}", f"--usn-event-log={out_dir / 'events.jsonl'}",
        ]
        if a.mode == "headless":
            cmd = prod[:1] + ["--headless"] + prod[1:] + user
        else:
            gpu = rcsim.igpu_env(rcsim.drm_enumerate(), rcsim.load_config()["gpu"]["vendor"])
            prefer = (
                ["--prefer-vk-device", gpu["MESA_VK_DEVICE_SELECT"].rstrip("!")]
                if "MESA_VK_DEVICE_SELECT" in gpu else []
            )
            cmd = ["gamescope", "--backend", "headless", *prefer, "-W", "1280", "-H", "720",
                   "-r", "60", "--", *prod, "--display-driver", "x11", *user]
        r = subprocess.run(
            ["usn-rcsim", "run", "--lc", a.lc, "--", *cmd], env=env, capture_output=True, text=True
        )
        rc = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
        meas = json.loads(out.read_text()) if out.exists() else None
        res = {
            "schema": "usn.m52-run/0",
            "mode": a.mode,
            "driver": a.driver,
            "seconds": a.seconds,
            "rcsim": {k: rc.get(k) for k in ("run_id", "profile", "lc", "valid", "exit_code", "wall_s",
                                            "violations", "hygiene", "scope")},
            "measure": meas,
            "stderr_tail": r.stderr.splitlines()[-5:],
        }
        (out_dir / "result.json").write_text(json.dumps(res, indent=1) + "\n")
        print(json.dumps(res, indent=1))
        return 0 if meas else 1
    finally:
        subprocess.run(["pactl", "unload-module", mod], check=False)


if __name__ == "__main__":
    sys.exit(main())
