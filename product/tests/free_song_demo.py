# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Demo record of the AC-P3 row 7 flow (WP-M4-12): the scripted user flow of test_free_song_flow.py
on a rendering display (Gamescope, headless backend), German and English, with screenshots of the
song list, the preparation, the prepared entry, the play screen and the result screen, and the
timings of the run. The song is FSS-02 from the cache (an excerpt, see free_song.py); no lyrics and
no media are written next to the screenshots.

Usage: uv run --project tools python product/tests/free_song_demo.py OUTDIR [--res 1440x900]
       [--worker stub|installed]     (installed: USN_MODEL_DIR must hold the models)
Needs gamescope, ffmpeg, USN_WORK_DIR (cache of the song) and a built product (product/build.sh).
Writes OUTDIR/summary.json and OUTDIR/<locale>/{unprepared,silence,in-tune}-*.png.
"""

import argparse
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
import free_song  # noqa: E402
from test_headless import PROJECT, godot  # noqa: E402
from test_free_song_flow import PROBE  # noqa: E402


def run(tmp: Path, root: Path, mic: Path, res: str, locale: str, shots: Path, play_shot_s: float) -> tuple[dict, float]:
    w, h = res.split("x")
    shots.mkdir(parents=True, exist_ok=True)
    cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
           godot(), "--path", str(PROJECT), "--resolution", res, "--script", str(PROBE), "--",
           "--usn-audio=null", "--usn-skip-start", f"--usn-event-log={tmp / 'events.jsonl'}",
           f"--usn-config-dir={tmp / 'cfg'}", f"--usn-lib={root}", f"--usn-mic={mic}",
           f"--usn-locale={locale}", f"--usn-shots={shots}", f"--usn-play-shot-s={play_shot_s}"]  # fmt: skip
    started = time.monotonic()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900, check=False)
    took = time.monotonic() - started
    line = next((x for x in r.stdout.splitlines() if x.startswith("FREESONG ")), None)
    assert line and "SCRIPT ERROR" not in r.stderr, r.stdout[-800:] + r.stderr[-800:]
    return json.loads(line[len("FREESONG ") :]), took


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--res", default="1440x900")
    ap.add_argument("--worker", choices=["stub", "installed"], default="stub")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    summary: dict = {"worker": a.worker, "resolution": a.res, "excerpt_s": free_song.SECONDS,
                     "excerpt_start_s": free_song.START_S, "song": free_song.SONG_ID, "runs": {}}  # fmt: skip
    with tempfile.TemporaryDirectory(prefix="usn-free-song-", dir=os.environ.get("TMPDIR")) as t:
        tmp = Path(t)
        source = free_song.fetch_song(tmp / "work")
        shot_s = 12.0 if a.worker == "installed" else 4.0  # the stub's tune ends after 6.4 s
        for locale in ("de", "en"):
            d = tmp / locale
            root = d / "songs"
            dropped = free_song.drop_song(root, source)
            if a.worker == "stub":
                os.environ["USN_PREP_CMD"] = free_song.stub_worker(d, dropped)
            silence = free_song.render_take({"frames": []}, d / "silence.wav", "silence")
            quiet, q_s = run(d, root, silence, a.res, locale, d / "shots-silence", shot_s)
            take = free_song.render_take(free_song.prepared_contour(d / "cfg"), d / "in-tune.wav", "in-tune")
            sung, s_s = run(d, root, take, a.res, locale, d / "shots-in-tune", shot_s)
            summary["runs"][locale] = {"silence": quiet, "silence_wall_s": round(q_s, 1),
                                       "in-tune": sung, "in-tune_wall_s": round(s_s, 1)}  # fmt: skip
            for kind, src in (("silence", d / "shots-silence"), ("in-tune", d / "shots-in-tune")):
                for png in sorted(src.glob("*.png")):
                    dest = a.out / locale
                    dest.mkdir(exist_ok=True)
                    shutil.copy(png, dest / f"{kind}-{png.name}")
    (a.out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({loc: {k: v["score"]["points"] for k, v in r.items() if isinstance(v, dict)}
                      for loc, r in summary["runs"].items()}))  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
