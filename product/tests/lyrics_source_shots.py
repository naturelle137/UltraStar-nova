# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the song list with the lyrics source of prepared songs (#823, PFS-53).

Generated tones and a stub worker (no corpus, no model, no network): the product prepares five
songs whose records name tag, lrc, online, asr and no words; the real song list is drawn on a
rendering display (gamescope, headless backend) in German and English. Usage:
  uv run --project tools python product/tests/lyrics_source_shots.py OUTDIR [1440x900 ...]
Needs a built product (product/build.sh), ffmpeg and USN_GODOT."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_auto_library import tone  # noqa: E402
from test_headless import PROJECT, godot, send, start  # noqa: E402
from test_lyrics_source import SOURCES, STUB  # noqa: E402
from test_prepare import wait_verdict  # noqa: E402
from test_songlist import open_songs, prepare_focused, quit_clean, wait_ready  # noqa: E402


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sizes = sys.argv[2:] or ["1440x900", "1280x720"]
    with tempfile.TemporaryDirectory(prefix="usn-lsrc-") as t:
        tmp = Path(t)
        root = tmp / "songs"
        root.mkdir()
        for title in SOURCES:
            tone(root / f"{title.split()[0].lower()}.flac", title, "Test Artist")
        script = tmp / "worker.sh"
        script.write_text(STUB)
        os.environ["USN_PREP_CMD"] = f"sh {script}"
        os.environ.pop("USN_MODEL_DIR", None)
        p, _ = start(tmp)
        assert send(p, cmd="folder", path=str(root))["ok"]
        open_songs(p)
        wait_ready(p)
        for title in SOURCES:
            assert send(p, cmd="search", query=title)["ok"]
            prepare_focused(p)
            wait_verdict(p)
        quit_clean(p)
        for locale in ("de", "en"):
            p, _ = start(tmp)
            assert send(p, cmd="setting", key="locale", value=locale)["ok"]
            quit_clean(p)
            for size in sizes:
                w, h = size.split("x")
                shots = out / locale / size
                shots.mkdir(parents=True, exist_ok=True)
                cfg = tmp / f"cfg-{locale}-{size}"
                shutil.copytree(tmp / "cfg", cfg)
                cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
                       godot(), "--path", str(PROJECT), "--resolution", size, "--script", str(HERE / "lyrics_source_probe.gd"), "--",
                       "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={cfg}", f"--usn-lib={root}", f"--usn-shots={shots}"]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                line = next((x for x in r.stdout.splitlines() if x.startswith("SRC ")), None)
                assert line and "SCRIPT ERROR" not in r.stderr, r.stdout[-2000:] + r.stderr[-2000:]
                print(locale, size, json.dumps(json.loads(line[4:])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
