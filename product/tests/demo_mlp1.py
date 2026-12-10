# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""User-flow demo of ML-P1 (ML-E1, AC-P1 row 7): the real main scene in a window, German UI,
controller events only: song list -> sing -> result with points -> next song, three times, on the
synthetic fixture songs of test_gameflow.py with their performance injected as the microphone.

Usage: uv run --project tools python product/tests/demo_mlp1.py [--res 1440x900] [--run-id ID]
Writes $USN_WORK_DIR/runs/<id>/: summary.json (command, versions, input ids, FLOW result),
events.jsonl, output.log and one PNG per screen. Needs gamescope; build the product first.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_gameflow import PROBE, make_library  # noqa: E402
from test_headless import PROJECT, godot  # noqa: E402

from usn.paths import resolve  # noqa: E402


def out_of(*cmd: str) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=HERE).stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--res", default="1440x900")
    ap.add_argument("--run-id", default=f"demo-mlp1-{time.strftime('%Y%m%dT%H%M%S')}")
    a = ap.parse_args()
    w, h = a.res.split("x")
    out = resolve("USN_WORK_DIR") / "runs" / a.run_id
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="usn-demo-") as tmp:
        root, wav = make_library(Path(tmp))
        cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
               godot(), "--path", str(PROJECT), "--resolution", a.res, "--script", str(PROBE), "--",
               "--usn-audio=null", "--usn-skip-start", f"--usn-event-log={out / 'events.jsonl'}",
               f"--usn-config-dir={Path(tmp) / 'cfg'}", f"--usn-data-dir={Path(tmp) / 'data'}",
               f"--usn-lib={root}", f"--usn-mic={wav}", f"--usn-shots={out}"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        songs = {s.name: hashlib.sha256((s / "song.txt").read_bytes()).hexdigest() for s in sorted(root.iterdir())}
    (out / "output.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    line = next((x for x in r.stdout.splitlines() if x.startswith("FLOW ")), "FLOW {}")
    flow = json.loads(line[5:])
    ok = "SCRIPT ERROR" not in r.stderr and len(flow.get("songs", [])) == 3 and all(
        s["sung"] and s["points"] >= s["live"] > 0 and s["left"] == "songs" for s in flow["songs"])
    summary = {
        "ok": ok,
        "command": f"python product/tests/demo_mlp1.py --res {a.res}",
        "commit": out_of("git", "rev-parse", "HEAD"),
        "godot": out_of(godot(), "--version"),
        "inputs": {"fixture": "test_gameflow.make_library", "song_txt_sha256": songs},
        "flow": flow,
        "screenshots": sorted(p.name for p in out.glob("*.png")),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"run_id": a.run_id, "ok": ok, "flow": flow}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
