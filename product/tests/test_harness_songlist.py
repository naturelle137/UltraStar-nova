# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The measurement harness drives the real song list (#877): `lc2run.open_songs`, `focus` and
`queue_songs` (shared by usn-lc2run and usn-lc0run) against the headless product on a synthetic
library. A song-list change that breaks the harness fails here. The workers are stubs; test tones
only, no corpus, media or lyrics."""

import time
from pathlib import Path

import numpy as np
from usn import lc2run, productrun

TXT = "#VERSION:1.0.0\n#TITLE:{title}\n#ARTIST:{artist}\n#BPM:240\n#GAP:0\n#AUDIO:{audio}\n{extra}: 0 8 0 la\nE\n"


def tone(path: Path, hz: float, seconds: float = 2.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    t = np.arange(round(seconds * productrun.RATE)) / productrun.RATE
    productrun.write_wav(path, 0.3 * np.sin(2 * np.pi * hz * t))
    return path


def classic(folder: Path, artist: str, hz: float, extra: str = "") -> Path:
    tone(folder / "audio.wav", hz)
    txt = folder / "song.txt"
    txt.write_text(TXT.format(title=folder.name, artist=artist, audio="audio.wav", extra=extra), encoding="utf-8")
    return txt


def worker(tmp_path: Path, monkeypatch) -> Path:
    """Stub in place of `usn-prep`: notes that it ran and stays busy."""
    for name in productrun.BYPASS_ENV:  # restored after the test (conftest sets one)
        monkeypatch.delenv(name, raising=False)
    ran = tmp_path / "ran"
    script = tmp_path / "worker.sh"
    script.write_text(f'echo "$@" >> "{ran}"\nexec sleep 60\n', encoding="utf-8")
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")
    return ran


def product(tmp_path: Path) -> productrun.Product:
    return productrun.Product(tmp_path / "product", "headless", "none", [], audio_backend="null")


def wait_for(done, what: str) -> None:
    deadline = time.monotonic() + 30
    while not done():
        assert time.monotonic() < deadline, what
        time.sleep(0.05)


def play_gate(p: productrun.Product) -> dict:
    lc2run.focus(p, lc2run.GATE_NAME)
    p.do(cmd="select")
    return p.wait(lambda st: st["playing"], 30)


def test_preparation_load_queues_the_files_and_plays_the_gate_song(tmp_path, monkeypatch):
    worker(tmp_path, monkeypatch)
    gate = classic(tmp_path / "corpus" / "gate-src", "Alpha", 300)
    bg = [tone(tmp_path / "corpus" / f"{n}.wav", 400 + 50 * n) for n in (1, 2, 3)]
    marked = tone(tmp_path / "marked.wav", 500)
    labels = lc2run.build_library(tmp_path / "lib", gate, bg, marked)
    with product(tmp_path) as p:
        lc2run.open_songs(p, tmp_path / "lib")
        lc2run.queue_songs(p, labels)
        wait_for(lambda: lc2run.songs_state(p)["preparation"], "the queue did not start")
        s = lc2run.queue_sample(lc2run.songs_state(p), 0.0)
        assert (s["running"], s["waiting"]) == ("bg-1", 2), s
        assert play_gate(p)["screen"] == "play"


def test_separation_load_lists_the_gate_song_last_and_plays_it_without_stems(tmp_path, monkeypatch):
    ran = worker(tmp_path, monkeypatch)
    gate = classic(tmp_path / "corpus" / "gate-src", "Alpha", 300)
    stems = "#VOCALS:v.wav\n#INSTRUMENTAL:i.wav\n"
    bg = [classic(tmp_path / "corpus" / f"c{n}", f"Beta {n}", 400 + 50 * n, stems) for n in (1, 2)]
    marked = tone(tmp_path / "marked.wav", 500)
    labels = lc2run.build_separation_library(tmp_path / "lib", gate, bg, marked)
    assert b"VOCALS" not in (tmp_path / "lib" / "bg-1" / "song.txt").read_bytes()
    with product(tmp_path) as p:
        s = lc2run.open_songs(p, tmp_path / "lib")
        rows = [lc2run.queue_label(r["path"]) or r["path"] for r in s["rows"]]
        assert rows == [*labels, lc2run.GATE_NAME]
        wait_for(ran.exists, "the product did not start its background separation")
        assert "--separate-only" in ran.read_text().split()
        assert lc2run.separating(tmp_path / "product" / "cfg" / "prepared")  # as the arm samples it
        st = play_gate(p)
        assert st["song"]["stems"] is False
    assert lc2run.stem_entries(tmp_path / "product" / "cfg" / "prepared") == 0

