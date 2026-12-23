# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of Settings › Songs with the separation count and of the free-space dialog naming the
stems (#863). Synthetic songs (a 40 s noise tone each) and a stub worker that returns lossy Ogg stems for
three of four songs (no corpus, no model). The product separates them in the background in a first run;
then the real Settings are drawn on a rendering display (gamescope, headless backend) in German and
English at each resolution, driven by controller input only. Usage:
  uv run --project tools python product/tests/stems_shots.py OUTDIR [1280x800 1920x1080 ...]
Needs a built product (product/build.sh), ffmpeg, gamescope and USN_GODOT."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_headless import PROJECT, godot, send, start  # noqa: E402
from test_songlist import open_songs, quit_clean, wait_ready  # noqa: E402

NAMES = ["Aurora Fixtures - First Tune", "Blue Band - Second Tune", "Cobalt Trio - Third Tune", "Delta Choir - Fourth Tune"]
TXT = "#VERSION:1.1.0\n#TITLE:{title}\n#ARTIST:{artist}\n#AUDIO:{title}.wav\n#BPM:240\n#GAP:0\n: 0 4 0 la\nE\n"
# the fourth song fails (a separation that did not work), the others get the stems of a 40 s song
STUB = """while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; --source) src="$2"; shift;; esac; shift; done
case "$src" in *Delta*) echo '{{"event":"failed","reason":"STAGE_CRASH"}}'; exit 1;; esac
mkdir -p "$out"; cp '{ogg}' "$out/s [INSTR].ogg"; cp '{ogg}' "$out/s [VOC].ogg"
echo '{{"schema":"usn.prep-stems/0","pipeline":"usn-prep/8-contour","duration_s":40,"stems":{{"instrumental":"s [INSTR].ogg","vocals":"s [VOC].ogg"}}}}' > "$out/prep.json"
echo '{{"event":"done","flags":[],"reason":null}}'
"""


def make_library(root: Path, ogg: Path) -> None:
    # every song has audio of its own (the store key is the hash of the audio file)
    for i, name in enumerate(NAMES):
        artist, title = name.split(" - ")
        d = root / name
        d.mkdir()
        (d / "song.txt").write_text(TXT.format(title=title, artist=artist), encoding="utf-8")
        wav = d / f"{title}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"anoisesrc=d=40:a=0.2:c=pink:r=44100:s={i + 1}", "-ac", "2", str(wav)], check=True)
        if i == 0:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "libvorbis", "-q:a", "4", str(ogg)], check=True)


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sizes = sys.argv[2:] or ["1280x800", "1920x1080"]
    keep = os.environ.get("STEMS_KEEP")  # a directory that stays (and is reused) between runs: for debugging the probe
    with tempfile.TemporaryDirectory(prefix="usn-stems-") if not keep else __import__("contextlib").nullcontext(keep) as t:
        tmp = Path(t)
        tmp.mkdir(exist_ok=True)
        root = tmp / "songs"
        ogg = tmp / "stem.ogg"
        if not root.exists():
            root.mkdir()
            make_library(root, ogg)
        script = tmp / "worker.sh"
        script.write_text(STUB.format(ogg=ogg))
        os.environ["USN_PREP_CMD"] = f"sh {script}"
        os.environ.pop("USN_MODEL_DIR", None)
        os.environ.pop("USN_SEPARATE_BACKGROUND", None)
        p, _ = start(tmp)
        assert send(p, cmd="folder", path=str(root))["ok"]
        assert send(p, cmd="setting", key="online-lyrics", value="off")["ok"]  # the question is answered
        open_songs(p)
        wait_ready(p)
        end = time.time() + 120
        while time.time() < end:
            c = send(p, cmd="state")["state"]["settings"]["stems"]
            if c and c["done"] == 3:
                break
            time.sleep(0.5)
        assert c and (c["done"], c["total"]) == (3, 4), c
        # a budget that holds two of the three: the free-space dialog names the stems that go
        store = tmp / "cfg" / "prepared"
        one = max(sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) for d in store.iterdir() if d.is_dir() and len(d.name) == 16)
        budget = str(2 * one + one // 2)
        for locale in ("de", "en"):
            assert send(p, cmd="setting", key="locale", value=locale)["ok"]
            assert send(p, cmd="setting", key="storage-budget", value=budget)["ok"]
        quit_clean(p)
        for locale in os.environ.get("STEMS_LOCALES", "de en").split():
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
                       godot(), "--path", str(PROJECT), "--resolution", size, "--script", str(HERE / "stems_probe.gd"), "--",
                       "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={cfg}",
                       f"--usn-lib={root}", f"--usn-shots={shots}"]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                line = next((x for x in r.stdout.splitlines() if x.startswith("STEMS ")), None)
                assert line and "SCRIPT ERROR" not in r.stderr, r.stdout[-2000:] + r.stderr[-2000:]
                print(locale, size, json.dumps(json.loads(line[6:])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
