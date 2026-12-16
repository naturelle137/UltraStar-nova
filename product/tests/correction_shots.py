# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the correction path (WP-M4-08): the export offer on a prepared song, the result
line after the right trigger, and the song as the corrected classic entry. A generated tagged tone
and a stub worker (no corpus, no lyrics, no model); the store is made by the product itself in a
first run, then the real list is drawn on a rendering display (gamescope, headless backend). Usage:
  uv run --project tools python product/tests/correction_shots.py OUTDIR [1440x900 ...]
Needs a built product (product/build.sh) and USN_GODOT."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_auto_library import stub_worker, tone  # noqa: E402
from test_headless import PROJECT, godot, send, start  # noqa: E402
from test_prepare import wait_verdict  # noqa: E402
from test_songlist import open_songs, quit_clean, wait_ready  # noqa: E402


class Env:
    """`stub_worker` needs a monkeypatch: the environment of this process is enough."""

    @staticmethod
    def setenv(k, v):
        os.environ[k] = v


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sizes = sys.argv[2:] or ["1440x900", "1280x720"]
    with tempfile.TemporaryDirectory(prefix="usn-correction-") as t:
        tmp = Path(t)
        stub_worker(tmp, Env)
        os.environ.pop("USN_MODEL_DIR", None)
        (tmp / "cfg").mkdir()
        (tmp / "cfg" / "settings.json").write_text(json.dumps({"library.write_song_files": False}))
        p, _ = start(tmp)
        root = tmp / "songs"
        (root / "Blue Band - Prepared Tune").mkdir(parents=True)
        tone(root / "Blue Band - Prepared Tune" / "prepared.flac", "Prepared Tune", "Blue Band")
        assert send(p, cmd="folder", path=str(root))["ok"]
        open_songs(p)
        wait_ready(p)
        assert send(p, cmd="select")["ok"]
        wait_verdict(p)
        quit_clean(p)
        for size in sizes:
            w, h = size.split("x")
            shots = out / size
            shots.mkdir(exist_ok=True)
            cfg = tmp / f"cfg-{size}"  # the store key is the audio file's path: the library stays where it was prepared
            shutil.copytree(tmp / "cfg", cfg)
            for txt in root.rglob("*.txt"):  # the export of the run before
                txt.unlink()
            cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
                   godot(), "--path", str(PROJECT), "--resolution", size, "--script", str(HERE / "correction_probe.gd"), "--",
                   "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={cfg}",
                   f"--usn-lib={root}", f"--usn-shots={shots}"]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            line = next((x for x in r.stdout.splitlines() if x.startswith("CORRECTION ")), None)
            assert r.returncode == 0 and line and "ERROR" not in r.stderr, r.stdout[-2000:] + r.stderr[-2000:]
            result = json.loads(line[11:])
            assert result["offer_visible"] and "F7" in result["offer"], result
            assert result["export"] and result["export"]["ok"] and result["result_fits"], result
            assert [r["audio_only"] for r in result["after"]] == [False] and result["after"][0]["manual"], result
            print(size, json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
