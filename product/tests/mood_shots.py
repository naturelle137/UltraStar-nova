# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the mood facet (#865) at 1280x800 and 1920x1080 in German and English.

Generated synthetic songs, a stand-in analyzer (test_mood.WORKER). The real song list is drawn on a
rendering display (gamescope, headless backend) and driven by controller events only (mood_probe.gd).
Usage: uv run --project tools python product/tests/mood_shots.py OUTDIR [1280x800 ...]
Needs a built product (product/build.sh) and USN_GODOT."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_headless import PROJECT, godot, send, start  # noqa: E402
from test_mood import WORKER, make_library  # noqa: E402
from test_songlist import quit_clean  # noqa: E402


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    sizes = sys.argv[2:] or ["1280x800", "1920x1080"]
    for locale in ("de", "en"):
        for size in sizes:
            w, h = size.split("x")
            with tempfile.TemporaryDirectory(prefix="usn-mood-") as t:
                tmp = Path(t)
                root = tmp / "songs"
                make_library(root)
                (tmp / "worker.py").write_text(WORKER, encoding="utf-8")
                os.environ["USN_PREP_CMD"] = f"{sys.executable} {tmp / 'worker.py'}"
                os.environ["USN_MOOD_BACKGROUND"] = "on"
                os.environ["USN_SEPARATE_BACKGROUND"] = "off"
                os.environ["MOOD_CALLS"] = str(tmp / "calls")
                p, _ = start(tmp)
                assert send(p, cmd="setting", key="locale", value=locale)["ok"]
                assert send(p, cmd="setting", key="online-lyrics", value="off")["ok"]
                quit_clean(p)
                shots = out / locale / size
                shots.mkdir(parents=True, exist_ok=True)
                cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
                       godot(), "--path", str(PROJECT), "--resolution", size, "--script", str(HERE / "mood_probe.gd"), "--",
                       "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={tmp / 'cfg'}",
                       f"--usn-lib={root}", f"--usn-shots={shots}"]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                line = next((x for x in r.stdout.splitlines() if x.startswith("MOOD ")), None)
                assert line and "SCRIPT ERROR" not in r.stderr, r.stdout[-2000:] + r.stderr[-2000:]
                print(locale, size, json.dumps(json.loads(line[5:])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
