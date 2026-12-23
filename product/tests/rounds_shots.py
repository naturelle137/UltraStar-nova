# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the Party round types (#832): the setup rows with the difficulty of each entrant, the
announced round, and the play screen of a Staffel (who has the microphone, the announced hand-over), a
Blind round (the lyrics fade out after the first line of a part) and a Medley (the excerpts), per locale
and window size. A generated song of twelve lines, generated microphone; no corpus, media or real lyrics.

Usage: uv run --project tools python product/tests/rounds_shots.py OUTDIR [--locale de --locale en]
       [--res 1280x800 --res 1920x1080]   (needs gamescope and a built product, see product/build.sh)
"""

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from usn import fixtures  # noqa: E402

from test_headless import PROJECT, godot  # noqa: E402

PROBE = HERE / "rounds_probe.gd"


def make_library(d: Path) -> tuple[Path, Path]:
    """Three copies of one generated song of twelve lines (about 30 s) and its perfect performance."""
    song = fixtures.make_song(random.Random("usn-rounds"), lines=12, bpm=240.0, syllables=["la", "li", "lo", "lu", "le"])
    txt_lines = fixtures.render_txt(song, "round-song")
    audio, _ = fixtures.render_tone(song)
    wav = d / "round-song.wav"
    wav.write_bytes(b"")
    fixtures._write_wav(wav, fixtures._pcm_bytes(audio))
    (d / "round-song.txt").write_text("\n".join(txt_lines) + "\n")
    model = fixtures.load_model(d / "round-song.txt")
    mic = fixtures.write_synth(d, "mic", model, "perfect", None, timbre="pure", vibrato_cents=0.0)["wav"]
    root = d / "library"
    for letter in "ABC":
        folder = root / letter
        folder.mkdir(parents=True)
        (folder / "song.txt").write_text(
            "\n".join(txt_lines).replace("#TITLE:Synthetic Song round-song", f"#TITLE:Round Song {letter}") + "\n"
        )
        shutil.copy(wav, folder / "round-song.wav")
    return root, Path(mic)


def shoot(out: Path, tmp: Path, lib: Path, wav: Path, locale: str, res: str) -> dict:
    w, h = res.split("x")
    cfg = tmp / f"cfg-{locale}-{res}"
    cfg.mkdir(parents=True, exist_ok=True)
    colours = ["turquoise", "red", "yellow", "violet"]
    avatars = ["comet", "rocket", "cat", "robot"]
    players = [{"name": n, "colour": colours[i], "avatar": avatars[i]} for i, n in enumerate(["ANNA", "BEN", "CARLA", "DAVID"])]
    (cfg / "players.json").write_text(json.dumps({"version": 1, "mode": "players", "players": players}))
    data = cfg.with_suffix(".data")
    data.mkdir(parents=True, exist_ok=True)
    cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
           godot(), "--path", str(PROJECT), "--resolution", res, "--script", str(PROBE), "--",
           "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={cfg}", f"--usn-event-log={cfg}.events.jsonl", f"--usn-lib={lib}",
           f"--usn-mic={wav}", f"--usn-mic2={wav}", f"--usn-locale={locale}", f"--usn-res={res}", f"--usn-shots={out}"]  # fmt: skip
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1200, check=False, env={**os.environ, "XDG_DATA_HOME": str(data)})
    line = next((x for x in r.stdout.splitlines() if x.startswith("ROUNDS ")), None)
    assert line and "SCRIPT ERROR" not in r.stderr, r.stdout[-800:] + r.stderr[-800:]
    return json.loads(line[7:])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--locale", action="append")
    ap.add_argument("--res", action="append")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        lib, wav = make_library(tmp)
        for locale in a.locale or ["de", "en"]:
            for res in a.res or ["1280x800", "1920x1080"]:
                shots = a.out / f"{locale}-{res}"
                shots.mkdir(exist_ok=True)
                shoot(shots, tmp, lib, wav, locale, res)
    print(len(list(a.out.rglob("*.png"))), "screenshots in", a.out)


if __name__ == "__main__":
    main()
