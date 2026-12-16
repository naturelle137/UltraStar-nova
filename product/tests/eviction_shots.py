# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the storage budget, the free-space dialog and an evicted song (WP-M5-06).

Generated tagged tones and a stub worker (no corpus, no model). The product itself prepares three
songs in a first run and gets a budget of about one entry; then the real Settings and song list are
drawn on a rendering display (gamescope, headless backend) in German and English at each
resolution, driven by controller input only. Usage:
  uv run --project tools python product/tests/eviction_shots.py OUTDIR [1440x900 ...]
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
from test_prepare import wait_verdict  # noqa: E402
from test_songlist import open_songs, quit_clean, wait_ready  # noqa: E402

# artist order is the list order
FILES = {
    "one.flac": ("First Tune", "Aurora Fixtures"),
    "two.flac": ("Second Tune", "Blue Band"),
    "three.flac": ("Third Tune", "Cobalt Trio"),
}
STUB = """while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
mkdir -p "$out"
printf '#TITLE:t\\n#ARTIST:a\\n#AUDIO:x.flac\\n#BPM:300\\n#GAP:0\\n: 0 4 0 la \\nE\\n' > "$out/song.txt"
head -c 3000000 /dev/zero > "$out/stem.bin"
echo '{"schema":"usn.contour-ref/0","frames":[]}' > "$out/contour.json"
echo '{"pipeline":"usn-prep/8-contour","contour":{"file":"contour.json"},"duration_s":0.5,"note_coverage":[[0,4]],"flags":["lyrics-free"],"reason":null}' > "$out/prep.json"
echo '{"event":"done"}'
"""


def prepare(tmp, root):
    p, _ = start(tmp)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    for i, (_, (title, _artist)) in enumerate(FILES.items()):
        assert send(p, cmd="search", query=title)["ok"]
        assert send(p, cmd="select")["ok"]
        wait_verdict(p)
    quit_clean(p)


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sizes = sys.argv[2:] or ["1440x900", "1280x720"]
    with tempfile.TemporaryDirectory(prefix="usn-evict-") as t:
        tmp = Path(t)
        root = tmp / "songs"
        root.mkdir()
        for name, (title, artist) in FILES.items():
            tone(root / name, title, artist)
        script = tmp / "worker.sh"
        script.write_text(STUB)
        os.environ["USN_PREP_CMD"] = f"sh {script}"
        os.environ.pop("USN_MODEL_DIR", None)
        prepare(tmp, root)
        store = tmp / "cfg" / "prepared"
        dirs = [d for d in store.iterdir() if d.is_dir() and len(d.name) == 16]
        assert len(dirs) == 3
        one = sum(f.stat().st_size for f in dirs[0].rglob("*") if f.is_file())
        # a budget that holds one and a half songs: the two used longest ago go
        budget = str(one + one // 2)
        for locale in ("de", "en"):
            p, _ = start(tmp)
            assert send(p, cmd="setting", key="locale", value=locale)["ok"]
            assert send(p, cmd="setting", key="storage-budget", value=budget)["ok"]
            quit_clean(p)
            for size in sizes:
                w, h = size.split("x")
                shots = out / locale / size
                shots.mkdir(parents=True, exist_ok=True)
                cfg = tmp / f"cfg-{locale}-{size}"
                shutil.copytree(tmp / "cfg", cfg)
                cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
                       godot(), "--path", str(PROJECT), "--resolution", size, "--script", str(HERE / "eviction_probe.gd"), "--",
                       "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={cfg}",
                       f"--usn-lib={root}", f"--usn-shots={shots}"]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                line = next((x for x in r.stdout.splitlines() if x.startswith("EVICT ")), None)
                assert line and "SCRIPT ERROR" not in r.stderr, r.stdout[-2000:] + r.stderr[-2000:]
                print(locale, size, json.dumps(json.loads(line[6:])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
