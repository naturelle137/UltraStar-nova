# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers of the corpus measurement harness (corpus_smoke.py, WP-M2-10) on a synthetic
library: it keeps every song in the denominator, names why a song is not playable and finds the
duplicate and the missing file. No corpus, media or real lyrics.
"""

import json
import os
import subprocess
import sys
import wave
from pathlib import Path

from test_headless import built  # noqa: F401  (fixture: the extension is built)
from usn.corpus import build_manifest, manifest_lines

HARNESS = Path(__file__).resolve().parent / "corpus_smoke.py"


def song(root, folder, title, seconds=3, beats=4, extra="", audio=True):
    d = root / folder
    d.mkdir(parents=True)
    (d / "a.txt").write_text(f"#TITLE:{title}\n#ARTIST:A\n#MP3:a.wav\n{extra}#BPM:240\n#GAP:500\n: 0 {beats} 0 la\nE\n")
    if audio:
        with wave.open(str(d / "a.wav"), "wb") as w:
            w.setparams((1, 2, 8000, 0, "NONE", ""))
            w.writeframes(bytes(2 * 8000 * seconds))
    return d


def test_every_song_is_counted_and_each_failure_has_its_reason(tmp_path):
    root = tmp_path / "corpus"
    song(root, "s1", "Short")  # ends long before the smoke window does
    song(root, "s2", "Long", seconds=14)  # reaches the window while still playing
    song(root, "s3", "Short", extra="#VIDEO:gone.mp4\n")  # duplicate of s1, missing video
    (song(root, "s4", "NoAudio", audio=False) / "notes.bak").write_bytes(b"x")  # a warning beside the fault
    (song(root, "s5", "Garbage") / "a.wav").write_bytes(b"not audio" * 100)
    song(root, "s6", "Overhang", beats=24)  # notes end at 2.0 s ...
    with wave.open(str(root / "s6" / "a.wav"), "wb") as w:  # ... the audio after 1 s
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(bytes(2 * 8000))
    work = tmp_path / "work"
    (work / "manifests").mkdir(parents=True)
    recs = build_manifest(root)
    (work / "manifests" / "corpus-v2.jsonl").write_text(manifest_lines(recs))
    ids = {Path(r["txt"]).parent.name: r["id"] for r in recs}
    env = os.environ | {"USN_CORPUS_DIR": str(root), "USN_WORK_DIR": str(work)}
    p = subprocess.run(
        [sys.executable, "-I", str(HARNESS), "--run-id", "t", "--workers", "2"],
        env=env, capture_output=True, text=True, timeout=300,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    s = json.loads((work / "runs" / "t" / "summary.json").read_text())
    assert (s["denominator"], s["measured"], s["playable"]) == (6, 6, 3)
    failed = {f["id"]: f["reasons"] for f in s["failures"]}
    assert failed == {
        ids["s4"]: ["LIB-AUDIO-MISSING"],
        ids["s5"]: ["audio-format-unsupported"],
        ids["s6"]: ["RC-SCR-DURATION-LONGER"],
    }
    lib = s["library"]
    assert lib["duplicates"]["flagged_ids"] == [ids["s3"]]
    assert lib["duplicates"]["expected_not_flagged"] == lib["duplicates"]["flagged_not_expected"] == []
    assert lib["missing_files"]["independent_counts"] == {"AUDIO:LIB-AUDIO-MISSING": 1, "VIDEO:LIB-REF-MISSING": 1}
    assert lib["missing_files"]["songs_with_mismatch"] == [] and lib["restart_parsed"] == 0
    assert "Overhang" not in json.dumps(s) and "Overhang" not in p.stdout
