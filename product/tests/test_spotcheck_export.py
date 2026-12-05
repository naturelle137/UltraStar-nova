# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The spot-check path of WP-M2-23 headless on a synthetic fixture: synthetic strand outputs ->
usn.strandrun export -> played in the product through the control interface. No corpus, media or
real lyrics.
"""

import json
import os
import subprocess
import sys
import wave
from pathlib import Path

from test_headless import built  # noqa: F401  (fixture: the extension is built)
from usn import strandrun

HARNESS = Path(__file__).resolve().parent / "spotcheck_export.py"
TXT = "#TITLE:Spot\n#ARTIST:A\n#MP3:x.wav\n#BPM:240\n#GAP:0\n" + "".join(
    f": {i * 8} 4 0 la{i}\n" for i in range(8)
) + "E\n"


def export(tmp_path, name, audio_s):
    """Notes of 0.25 s every 0.5 s from 0.5 s on, over a silent stem of `audio_s` seconds."""
    stem = tmp_path / f"{name}.wav"
    with wave.open(str(stem), "wb") as w:
        w.setparams((2, 2, 44100, 0, "NONE", ""))
        w.writeframes(bytes(int(4 * 44100 * audio_s)))
    onsets = [0.5 + i * 0.5 for i in range(8)]
    notes = [{"start_s": t + 0.01, "duration_s": 0.25, "pitch": 60 + i, "confidence": 0.4} for i, t in enumerate(onsets)]
    st2 = {"sources": {"spleeter": {"notes": {"voiced": notes}}}, "lgrid": {"beat_grid": {"bpm": 240.0, "gap_s": 0.0}}}
    row = strandrun.convert(TXT.encode(), st2, onsets, stem, tmp_path / "export" / name)
    assert row["outcome"] == "export" and row["counts"]["paired"] == 8, row


def run(tmp_path, run_id):
    env = os.environ | {"USN_WORK_DIR": str(tmp_path / "work")}
    argv = [sys.executable, "-I", str(HARNESS), str(tmp_path / "export"), "--run-id", run_id, "--seconds", "3"]
    p = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=300)
    return p, json.loads((tmp_path / "work" / "runs" / run_id / "spotcheck.json").read_text())


def test_exported_song_plays_with_its_stem_and_shows_the_due_notes(tmp_path):
    (tmp_path / "work").mkdir()
    export(tmp_path, "good", 6)
    p, out = run(tmp_path, "ok")
    assert p.returncode == 0, p.stdout + p.stderr
    song = out["songs"][0]
    assert (out["passed"], out["total"], song["failures"]) == (1, 1, [])
    assert song["first_line_presented"] and song["notes_presented"] >= song["notes_due"] >= 5, song
    assert song["decoded_s"] == 6.0


def test_a_stem_shorter_than_the_notes_fails_the_spot_check(tmp_path):
    (tmp_path / "work").mkdir()
    export(tmp_path, "short", 1)
    p, out = run(tmp_path, "short")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "RC-SCR-DURATION-LONGER" in out["songs"][0]["failures"], out
