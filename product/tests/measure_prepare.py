# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Resource profile of one song preparation in the product, inside RC-SIM (SP-K8 indicative;
ADR-0018, ADR-0021). Host only, not part of check.sh.

The headless game on a folder holding a copy of one audio file, with the separation model
installed by `usn-prep install-models`, is told to prepare it (LC-0: song list, no playback).
Everything stays under $USN_WORK_DIR/runs/ (never committed); the printed JSON holds no title.

  product/build.sh --release   # once
  uv run --project tools --locked python -I product/tests/measure_prepare.py --audio FILE
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from usn.productrun import godot

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "product" / "godot"


def worker_peak_kib() -> int:
    """VmHWM of the running usn-prep worker, 0 when none runs."""
    peak = 0
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            argv = (d / "cmdline").read_bytes().split(b"\0")
            if b"usn_prep" not in argv:
                continue
            for line in (d / "status").read_text().splitlines():
                if line.startswith("VmHWM:"):
                    peak = max(peak, int(line.split()[1]))
        except OSError:
            continue
    return peak


def send(p, **cmd) -> dict:
    p.stdin.write(json.dumps(cmd) + "\n")
    p.stdin.flush()
    while True:
        line = p.stdout.readline()
        if not line:
            raise SystemExit("the game ended")
        if line.startswith("{"):
            return json.loads(line)


def inner(run: Path) -> int:
    env = {k: v for k, v in os.environ.items() if k not in ("USN_MODEL_DIR", "USN_PREP_CMD")}
    p = subprocess.Popen(
        [godot(), "--headless", "--path", str(PROJECT), "--", "--usn-audio=null", "--usn-skip-start",
         "--usn-control", f"--usn-config-dir={run / 'cfg'}", f"--usn-event-log={run / 'events.jsonl'}"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env,
    )  # fmt: skip
    send(p, cmd="folder", path=str(run / "lib"))
    for c in ({"cmd": "navigate", "dir": "down"}, {"cmd": "navigate", "dir": "down"}, {"cmd": "select"}, {"cmd": "select"}):
        send(p, **c)
    while send(p, cmd="state")["state"]["songs"]["status"] == "scanning":
        time.sleep(0.1)
    t0 = time.monotonic()
    send(p, cmd="select")  # the choice (#828)
    send(p, cmd="navigate", dir="down")
    reply = send(p, cmd="select")
    if not reply["ok"]:
        raise SystemExit(f"select refused: {reply}")
    stages, worker = {}, 0
    while (r := send(p, cmd="state")["state"]["songs"]["readiness"])["state"] == "preparing":
        if r["preparation"]:
            stages.setdefault(r["preparation"]["stage"], round(time.monotonic() - t0, 1))
        worker = max(worker, worker_peak_kib())
        time.sleep(0.2)
    wall = time.monotonic() - t0
    status = Path(f"/proc/{p.pid}/status").read_text()
    game = next(int(line.split()[1]) for line in status.splitlines() if line.startswith("VmHWM:"))
    send(p, cmd="quit")
    p.wait(timeout=30)
    rec = next((run / "cfg" / "prepared").glob("*/prep.json"), None)
    rec = json.loads(rec.read_text()) if rec else {}
    (run / "inner.json").write_text(json.dumps({
        "state": r["state"], "wall_s": round(wall, 1), "audio_s": rec.get("duration_s"),
        "separation": rec.get("stages", {}).get("separate", {}),
        "lyrics_source": rec.get("stages", {}).get("lyrics", {}).get("source"),
        "stage_start_s": stages, "worker_peak_rss_kib": worker, "game_peak_rss_kib": game,
    }))  # fmt: skip
    return 0 if r["state"].startswith("playable") else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", type=Path)
    ap.add_argument("--inner", type=Path)
    a = ap.parse_args()
    if a.inner:
        return inner(a.inner)
    run = Path(os.environ["USN_WORK_DIR"]) / "runs" / f"prep-{time.strftime('%Y%m%dT%H%M%S')}"
    (run / "lib").mkdir(parents=True)
    shutil.copyfile(a.audio, run / "lib" / f"song{a.audio.suffix.lower()}")
    subprocess.run(
        [str(PROJECT / "bin" / "usn-prep"), "install-models", "--from", os.environ["USN_MODEL_DIR"],
         "--model-dir", str(run / "cfg" / "models")],
        check=True,
    )  # fmt: skip
    r = subprocess.run(
        ["usn-rcsim", "run", "--lc", "LC-0", "--", sys.executable, "-I", __file__, "--inner", str(run)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    rc = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
    out = run / "inner.json"
    result = {"rcsim": rc, "preparation": json.loads(out.read_text()) if out.exists() else None}
    (run / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
    if not rc.get("valid") or not out.exists():
        print("\n".join(r.stderr.splitlines()[-10:]), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
