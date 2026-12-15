# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the reduced scoring mode (WP-M4-06, ADR-0034) from the scripted flow of
test_prepare.py: a synthetic plain audio file is dropped, prepared, sung and scored; the song list
row and the result screen carry the contour label. A classic fixture result screen (test_gameflow)
shows none. Synthetic audio only.

Usage: uv run --project tools python product/tests/contour_shots.py OUTDIR [--res 1440x900]
       [--locale de]      (needs gamescope and a built product, see product/build.sh)
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_gameflow import PROBE as CLASSIC_PROBE  # noqa: E402
from test_gameflow import make_library  # noqa: E402
from test_headless import PROJECT, godot  # noqa: E402
from test_prepare import PROBE, library  # noqa: E402


def run(out: Path, probe: Path, res: str, extra: list[str], tmp: Path, marker: str) -> dict:
    w, h = res.split("x")
    cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
           godot(), "--path", str(PROJECT), "--resolution", res, "--script", str(probe), "--",
           "--usn-audio=null", "--usn-skip-start", f"--usn-event-log={tmp / 'events.jsonl'}",
           f"--usn-config-dir={tmp / 'cfg'}", f"--usn-shots={out}", *extra]  # fmt: skip
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, check=False)
    line = next((x for x in r.stdout.splitlines() if x.startswith(marker)), None)
    assert line and "SCRIPT ERROR" not in r.stderr, r.stdout[-800:] + r.stderr[-800:]
    return json.loads(line[len(marker) :])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--res", default="1440x900")
    ap.add_argument("--locale", default="de")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="usn-shots-") as t:
        tmp = Path(t)
        auto = a.out / "auto"
        auto.mkdir(parents=True, exist_ok=True)
        root = library(tmp)
        flow = run(auto, PROBE, a.res, [f"--usn-lib={root}", f"--usn-locale={a.locale}",
                   f"--usn-mic={root / 'Testers - Plain Tune.wav'}"], tmp, "PREP ")  # fmt: skip
        classic = a.out / "classic"
        classic.mkdir(exist_ok=True)
        (tmp / "classic-lib").mkdir()
        lib, wav = make_library(tmp / "classic-lib")
        cflow = run(classic, CLASSIC_PROBE, a.res, [f"--usn-lib={lib}", f"--usn-mic={wav}"],
                    tmp / "c", "FLOW ")  # fmt: skip
    print(json.dumps({"auto": {k: flow[k] for k in ("after", "flags", "row", "card")} | {
        "score": {k: flow["score"][k] for k in ("points", "mode", "rule")}},
        "classic_card": cflow["card"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
