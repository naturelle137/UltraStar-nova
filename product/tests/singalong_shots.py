# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of singing an unprepared song at once (#828): the choice, the line-synced play screen,
the list with the preparation queued after the song, and a song without line times, in German and
English at each resolution, driven by controller input only. Synthetic tones, synthetic lyrics, a
stub worker. Usage:
  uv run --project tools python product/tests/singalong_shots.py OUTDIR [1440x900 ...]
Needs a built product (product/build.sh), ffmpeg and USN_GODOT; drawn on gamescope's headless backend."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_headless import PROJECT, godot, send, start  # noqa: E402
from test_songlist import quit_clean  # noqa: E402

SECONDS = 14
STUB = """while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
echo '{"event":"progress","stage":"separate","progress":0.4}'
sleep 120
"""
LRC = """[ar:Aurora Fixtures]
[ti:First Tune]
[00:00.50]Synthetic lines for a sing-along
[00:04.00]The sweep follows the singing
[00:08.00]No notes and no score today
[00:11.50]Preparation starts after the song
"""


def tone(path, args=()):
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
         f"sine=frequency=330:sample_rate=44100:duration={SECONDS}", "-ac", "2", *args, str(path)],
        check=True,
    )


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sizes = sys.argv[2:] or ["1440x900", "1280x720"]
    with tempfile.TemporaryDirectory(prefix="usn-sing-") as t:
        tmp = Path(t)
        root = tmp / "songs"
        root.mkdir()
        tone(root / "Aurora Fixtures - First Tune.wav")
        (root / "Aurora Fixtures - First Tune.lrc").write_text(LRC)
        tone(root / "Blue Band - Second Tune.flac", ["-c:a", "flac"])
        tone(root / "Cobalt Trio - Third Tune.flac", ["-c:a", "flac"])
        script = tmp / "worker.sh"
        script.write_text(STUB)
        os.environ["USN_PREP_CMD"] = f"sh {script}"
        os.environ.pop("USN_MODEL_DIR", None)
        for locale in ("de", "en"):
            shutil.rmtree(tmp / "cfg", ignore_errors=True)
            p, _ = start(tmp)
            assert send(p, cmd="setting", key="locale", value=locale)["ok"]
            quit_clean(p)
            for size in sizes:
                w, h = size.split("x")
                shots = out / locale / size
                shots.mkdir(parents=True, exist_ok=True)
                cfg = tmp / f"cfg-{locale}-{size}"
                shutil.rmtree(cfg, ignore_errors=True)
                shutil.copytree(tmp / "cfg", cfg) if (tmp / "cfg").exists() else cfg.mkdir()  # German is the default
                cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
                       godot(), "--path", str(PROJECT), "--resolution", size, "--script", str(HERE / "singalong_probe.gd"), "--",
                       "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={cfg}",
                       f"--usn-lib={root}", f"--usn-shots={shots}"]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                line = next((x for x in r.stdout.splitlines() if x.startswith("SING ")), None)
                assert line and "SCRIPT ERROR" not in r.stderr, r.stdout[-2000:] + r.stderr[-2000:]
                print(locale, size, json.dumps(json.loads(line[5:])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
