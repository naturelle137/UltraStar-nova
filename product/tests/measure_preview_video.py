# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Host measurement of the song selection with the preview video (#614), inside RC-SIM
(ADR-0018, ADR-0021) on a rendering display (gamescope headless backend, default 1280x800 at
60 Hz; at 1920x1080, the size of the nested display, the main scene presented about once per
second on the dev PC on 2026-12-11, so frame times there are flagged invalid by the warm-up).

Runs `preview_video_probe.gd` on a library: every row is focused, its video faded in (or the
row settled without one), then the frame times of the next seconds are recorded; the CPU time
and memory of the Godot process are sampled around each span from /proc. Output stays under
$USN_WORK_DIR/runs/ (never committed). Not part of check.sh.

  uv run --project tools --locked python -I product/tests/measure_preview_video.py --library DIR
        [--seconds 10] [--size 1280x800] [--lc LC-0] [--shots DIR] [--no-rcsim]
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from usn import rcsim

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "product/tests/preview_video_probe.gd"
HZ = os.sysconf("SC_CLK_TCK")


def godot() -> str:
    env = os.environ.get("USN_GODOT")
    if env:
        return env
    return str(max((Path.home() / ".local/share/usn-godot").glob("Godot_v*_linux.x86_64")))


def sample(pid: int) -> dict:
    """CPU seconds (user + system, all threads) and memory of a process."""
    stat = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    status = dict(line.split(":", 1) for line in Path(f"/proc/{pid}/status").read_text().splitlines() if ":" in line)
    kib = lambda k: int(status[k].split()[0])
    return {"t": time.monotonic(), "cpu_s": (int(stat[11]) + int(stat[12])) / HZ, "rss_kib": kib("VmRSS"), "hwm_kib": kib("VmHWM")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--library", required=True)
    ap.add_argument("--seconds", type=float, default=10)
    ap.add_argument("--size", default="1280x800")
    ap.add_argument("--lc", default="LC-0")
    ap.add_argument("--shots")
    ap.add_argument("--no-rcsim", action="store_true")
    a = ap.parse_args()
    work = Path(os.environ["USN_WORK_DIR"])
    out_dir = work / "runs" / f"preview-video-{time.strftime('%Y%m%dT%H%M%S')}"
    out_dir.mkdir(parents=True)
    cfg = tempfile.mkdtemp(prefix="cfg-", dir=out_dir)
    user = ["--", "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={cfg}",
            f"--usn-probe-folder={a.library}", f"--usn-probe-seconds={a.seconds}"]
    if a.shots:
        user.append(f"--usn-shots={a.shots}")
    gpu = rcsim.igpu_env(rcsim.drm_enumerate(), rcsim.load_config()["gpu"]["vendor"])
    prefer = ["--prefer-vk-device", gpu["MESA_VK_DEVICE_SELECT"].rstrip("!")] if "MESA_VK_DEVICE_SELECT" in gpu else []
    w, h = a.size.split("x")
    cmd = ["gamescope", "--backend", "headless", *prefer, "-W", w, "-H", h, "-w", w, "-h", h, "-r", "60", "--",
           godot(), "--path", str(ROOT / "product/godot"), "--display-driver", "x11", "--audio-driver", "Dummy", "--resolution", a.size,
           "--script", str(PROBE), *user]
    if not a.no_rcsim:
        cmd = ["usn-rcsim", "run", "--lc", a.lc, "--", *cmd]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    pid, begin, phases, probe, last, warmup = None, {}, {}, None, "", None
    for line in p.stdout:
        last = line.strip() or last
        if line.startswith("PREVIEW_VIDEO_PID "):
            pid = int(line.split()[1])
        elif line.startswith("PREVIEW_VIDEO_WARMUP "):
            ms, verdict = line.split()[1:3]
            warmup = {"ms": int(ms), "frame_times_valid": verdict == "ok"}
        elif line.startswith("PREVIEW_VIDEO_PHASE ") and pid:
            _, row, edge = line.split()
            s = sample(pid)
            if edge == "begin":
                begin[row] = s
            else:
                b = begin[row]
                phases[row] = {"cpu_pct_of_core": round(100 * (s["cpu_s"] - b["cpu_s"]) / (s["t"] - b["t"]), 1),
                               "rss_mib": round(s["rss_kib"] / 1024, 1), "hwm_mib": round(s["hwm_kib"] / 1024, 1)}
        elif line.startswith("PREVIEW_VIDEO_PROBE "):
            probe = json.loads(line.split(" ", 1)[1])
    err = p.stderr.read()
    p.wait()
    rc = {}
    if not a.no_rcsim and last.startswith("{"):
        rc = json.loads(last)
    rows = [dict(r, process=phases.get(str(r["row"]))) for r in (probe or [])]
    res = {
        "schema": "usn.preview-video-run/0",
        "library": a.library,
        "seconds": a.seconds,
        "size": a.size,
        "warmup": warmup,
        "rcsim": {k: rc.get(k) for k in ("run_id", "profile", "lc", "valid", "exit_code", "wall_s", "violations", "hygiene", "scope")},
        "rows": rows,
        "stderr_tail": err.splitlines()[-5:],
    }
    (out_dir / "result.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
    return 0 if probe else 1


if __name__ == "__main__":
    sys.exit(main())
