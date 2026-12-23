# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the key choice (#862): the song list, the picker in its original key, at +3 and
at -5, and the play screen whose title names the key, in German and English at each resolution,
driven by controller input only. A synthetic tone and a synthetic song. Usage:
  uv run --project tools python product/tests/key_shots.py OUTDIR [1440x900 ...]
Needs a built product (product/build.sh), ffmpeg and USN_GODOT; drawn on gamescope's headless backend."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_headless import PROJECT, godot, send, start  # noqa: E402
from test_songlist import quit_clean  # noqa: E402

TXT = "#VERSION:1.0.0\n#TITLE:Aurora Tune\n#ARTIST:Fixture Band\n#AUDIO:a.wav\n#BPM:240\n#GAP:0\n: 0 8 0 la\n: 8 8 4 la\n- 16\n: 20 8 7 la\n: 32 8 4 la\nE\n"


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sizes = sys.argv[2:] or ["1440x900", "1280x720"]
    with tempfile.TemporaryDirectory(prefix="usn-key-") as t:
        tmp = Path(t)
        d = tmp / "songs" / "Fixture Band - Aurora Tune"
        d.mkdir(parents=True)
        (d / "song.txt").write_text(TXT)
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
             "sine=frequency=261.6:sample_rate=48000:duration=12", "-ac", "2", str(d / "a.wav")],
            check=True,
        )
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
                       godot(), "--path", str(PROJECT), "--resolution", size, "--script", str(HERE / "key_probe.gd"), "--",
                       "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={cfg}",
                       f"--usn-lib={tmp / 'songs'}", f"--usn-shots={shots}"]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                line = next((x for x in r.stdout.splitlines() if x.startswith("KEY ")), None)
                assert line and "SCRIPT ERROR" not in r.stderr, r.stdout[-2000:] + r.stderr[-2000:]
                print(locale, size, json.dumps(json.loads(line[4:])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
