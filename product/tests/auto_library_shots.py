# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the song list with auto-prepared songs in every state (WP-M4-07).

Generated tagged tones and a stub worker (no corpus, no lyrics, no model); the store is made by the
product itself in a first run, one entry is damaged, then the real list is drawn on a rendering
display (gamescope, headless backend) at each resolution. Usage:
  uv run --project tools python product/tests/auto_library_shots.py OUTDIR [1440x900 ...]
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

from test_auto_library import tone  # noqa: E402
from test_headless import PROJECT, godot, send, start  # noqa: E402
from test_songlist import open_songs, quit_clean, wait_ready  # noqa: E402
from test_prepare import wait_verdict  # noqa: E402

# artist order is the list order
FILES = {
    "Aurora Fixtures - Fresh Start.flac": ("Aurora Fixtures - Fresh Start (Official Video)", "Uploader | Label"),
    "prepared.flac": ("Prepared Tune", "Blue Band"),
    "reduced.flac": ("Without Words", "Cobalt Trio"),
    "broken.flac": ("Damaged Store", "Delta Group"),
}
STUB = """while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
while [ -e '{hold}' ]; do sleep 0.1; done
mkdir -p "$out"
printf '#TITLE:t\\n#ARTIST:a\\n#AUDIO:x.flac\\n#BPM:300\\n#GAP:0\\n: 0 4 0 la \\nE\\n' > "$out/song.txt"
echo '{{"schema":"usn.contour-ref/0","frames":[[0.0,261.626,null],[0.2,null,null]]}}' > "$out/contour.json"
echo '{{"pipeline":"usn-prep/8-contour","contour":{{"file":"contour.json"}},"duration_s":0.5,"note_coverage":[[0,4]],"flags":'"$(cat '{flags}')"',"reason":null}}' > "$out/prep.json"
echo '{{"event":"done"}}'
"""


def prepare(tmp, root, query, flags):
    (tmp / "flags").write_text(flags)
    p, _ = start(tmp)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="search", query=query)["ok"]
    assert send(p, cmd="select")["ok"]
    wait_verdict(p)
    quit_clean(p)


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sizes = sys.argv[2:] or ["1440x900", "1280x720"]
    with tempfile.TemporaryDirectory(prefix="usn-autolib-") as t:
        tmp = Path(t)
        root = tmp / "songs"
        root.mkdir()
        for name, (title, artist) in FILES.items():
            tone(root / name, title, artist)
        tone(root / "busy.flac", "Busy Song", "Echo Ensemble")
        hold = tmp / "hold"
        script = tmp / "worker.sh"
        script.write_text(STUB.format(hold=hold, flags=tmp / "flags"))
        os.environ["USN_PREP_CMD"] = f"sh {script}"
        os.environ.pop("USN_MODEL_DIR", None)
        prepare(tmp, root, "prepared tune", "[]")
        prepare(tmp, root, "without words", '["lyrics-free"]')
        prepare(tmp, root, "damaged store", "[]")
        entries = {e.parent: e for e in (tmp / "cfg" / "prepared").glob("*/prep.json")}
        assert len(entries) == 3
        # the third result is damaged: the row reads "cache damaged" and offers a retry
        damaged = sorted(entries.values(), key=lambda e: e.stat().st_mtime_ns)[-1]
        damaged.write_bytes(b"{")
        hold.touch()
        for size in sizes:
            w, h = size.split("x")
            shots = out / size
            shots.mkdir(exist_ok=True)
            cfg = tmp / f"cfg-{size}"  # a fresh copy: the held preparation of one size must not resume in the next
            shutil.copytree(tmp / "cfg", cfg)
            cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
                   godot(), "--path", str(PROJECT), "--resolution", size, "--script", str(HERE / "auto_library_probe.gd"), "--",
                   "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={cfg}",
                   f"--usn-lib={root}", f"--usn-shots={shots}"]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            line = next((x for x in r.stdout.splitlines() if x.startswith("AUTOLIB ")), None)
            assert r.returncode == 0 and line and "ERROR" not in r.stderr, r.stdout[-2000:] + r.stderr[-2000:]
            result = json.loads(line[8:])
            assert len(result["mode_fits"]) == 2 and all(result["mode_fits"]), result
            assert result["after"] == "preparing", result
            print(size, json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
