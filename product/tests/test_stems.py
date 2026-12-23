# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""A song with stems is played from them, any other from its audio file, and the event log names why
(WP-M2-47, PFS-44). Synthetic tones of different lengths show which file was loaded; the mix itself
has known-answer tests in usn-core (`wav.rs`), as the null output driver renders no samples.
"""

import math
import time
import struct
import wave

import pytest

from test_headless import send, start
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen

from usn import eventlog

RATE = 48_000
TXT = "#VERSION:1.1.0\n#TITLE:Stems\n#ARTIST:Nobody\n#AUDIO:song.wav\n{stems}#BPM:240\n#GAP:0\n: 0 4 0 la\nE\n"


def tone(path, seconds, peak=3000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(peak * math.sin(i / 20))) * 2 for i in range(int(RATE * seconds))))


@pytest.mark.parametrize(
    "tags,files,stems,event",
    [
        (("INSTRUMENTAL", "VOCALS"), ("inst.wav", "voc.wav"), True, None),
        ((), (), False, "audio.stems-none"),
        (("INSTRUMENTAL",), ("inst.wav",), False, "audio.stems-no-vocals"),
        (("VOCALS",), ("voc.wav",), False, "audio.stems-no-instrumental"),
        (("INSTRUMENTAL", "VOCALS"), ("inst.wav",), False, "audio.stems-no-vocals"),
        (("INSTRUMENTAL", "VOCALS"), ("inst.wav", "voc.wav"), False, "audio.stems-silent-instrumental"),
    ],
    ids=["both", "none", "instrumental-only", "vocals-only", "vocals-file-gone", "silent-instrumental"],
)
def test_a_song_from_the_list_plays_from_its_stems_or_names_the_fallback(tmp_path, tags, files, stems, event):
    folder = tmp_path / "songs" / "one"
    folder.mkdir(parents=True)
    lines = "".join(f"#{t}:{'inst.wav' if t == 'INSTRUMENTAL' else 'voc.wav'}\n" for t in tags)
    (folder / "song.txt").write_text(TXT.format(stems=lines), encoding="utf-8")
    tone(folder / "song.wav", 3)
    for name in files:
        silent = name == "inst.wav" and event == "audio.stems-silent-instrumental"
        tone(folder / name, 2, 0 if silent else 3000)
    p, log = start(tmp_path)
    assert send(p, cmd="folder", path=str(tmp_path / "songs"))["ok"]
    assert send(p, cmd="setting", key="song-vocals", value="0")["ok"]
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert st["playing"] and st["load_error"] is None, st
    assert (st["song"]["stems"], st["song"]["audio_frames"]) == (stems, (2 if stems else 3) * RATE), st["song"]
    assert send(p, cmd="abort")["ok"]
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == []
    assert [e["state"] for e in events if e["kind"] == "readiness" and e["state"].startswith("audio.stems")] == ([event] if event else [])


STUB = """while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; --wav) wav="$2"; shift;; esac; shift; done
echo started >> '{dir}/ran'
while [ ! -f '{dir}/go' ]; do sleep 0.1; done
mkdir -p "$out"; cp "$wav" "$out/s [INSTR].wav"; cp "$wav" "$out/s [VOC].wav"
echo '{{"schema":"usn.prep-stems/0","pipeline":"usn-prep/8-contour","duration_s":3,"stems":{{"instrumental":"s [INSTR].wav","vocals":"s [VOC].wav"}}}}' > "$out/prep.json"
echo '{{"event":"done","flags":[],"reason":null}}'
"""


def wait_for(cond, what, timeout=30):
    end = time.time() + timeout
    while not cond():
        assert time.time() < end, what
        time.sleep(0.1)


def test_a_classic_song_without_stems_starts_at_once_and_plays_from_its_stems_the_second_time(tmp_path, monkeypatch):
    """#859: the first start plays from `#AUDIO` while the background worker (a stub) is held back; it ends
    when the song starts; the stems are made once nothing plays and the second start plays from them."""
    folder = tmp_path / "songs" / "one"
    folder.mkdir(parents=True)
    (folder / "song.txt").write_text(TXT.format(stems=""), encoding="utf-8")
    tone(folder / "song.wav", 3)
    work = tmp_path / "work"
    work.mkdir()
    script = work / "worker.sh"
    script.write_text(STUB.format(dir=work))
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")
    monkeypatch.delenv("USN_SEPARATE_BACKGROUND", raising=False)
    p, log = start(tmp_path)
    assert send(p, cmd="folder", path=str(tmp_path / "songs"))["ok"]
    assert send(p, cmd="setting", key="song-vocals", value="0")["ok"]
    open_songs(p)
    wait_ready(p)
    wait_for(lambda: (work / "ran").exists(), "the worker did not start while the game was idle")
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert st["playing"] and st["load_error"] is None, st
    assert (st["song"]["stems"], st["song"]["audio_frames"]) == (False, 3 * RATE), st["song"]
    assert not list((tmp_path / "cfg" / "prepared").glob("*/prep.json")), "stems were made while the song played"
    assert send(p, cmd="abort")["ok"]
    wait_screen(p, "songs")
    (work / "go").write_text("")
    wait_for(lambda: list((tmp_path / "cfg" / "prepared").glob("*/prep.json")), "no stems were made in the background")
    # Settings › Songs counts the song as separated and the stems' bytes (#863)
    census = lambda: send(p, cmd="state")["state"]["settings"]["stems"]  # noqa: E731
    wait_for(lambda: (census() or {}).get("done") == 1, "the count of separated songs did not follow")
    assert census()["total"] == 1 and census()["bytes"] > 0, census()
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert (st["song"]["stems"], st["song"]["audio_frames"]) == (True, 3 * RATE), st["song"]
    assert send(p, cmd="abort")["ok"]
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == []


def test_a_full_store_keeps_counting_the_library_and_goes_on_when_the_budget_is_off(tmp_path, monkeypatch):
    """#863: six songs and a budget for two and a half stem entries. The count stays "of 6" and matches the
    store; once the budget is turned off the other songs are separated in the same run."""
    for n in range(6):
        folder = tmp_path / "songs" / f"s{n}"
        folder.mkdir(parents=True)
        (folder / "song.txt").write_text(TXT.format(stems="").replace("Stems", f"Song {n}"), encoding="utf-8")
        tone(folder / "song.wav", 3, 3000 + n)  # the store key is the hash of the audio file
    work = tmp_path / "work"
    work.mkdir()
    script = work / "worker.sh"
    script.write_text(STUB.format(dir=work))
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")
    monkeypatch.delenv("USN_SEPARATE_BACKGROUND", raising=False)
    store = tmp_path / "cfg" / "prepared"
    entries = lambda: len(list(store.glob("[0-9a-f]*/prep.json")))  # noqa: E731
    p, log = start(tmp_path)
    assert send(p, cmd="folder", path=str(tmp_path / "songs"))["ok"]
    open_songs(p)
    wait_ready(p)
    # the first worker is held back: its input gives the size of a stem
    wait_for(lambda: (work / "ran").exists(), "the worker did not start while the game was idle")
    stem = next(store.glob(".job-*/in.wav")).stat().st_size
    assert send(p, cmd="setting", key="storage-budget", value=str(5 * stem))["ok"]
    (work / "go").write_text("")
    census = lambda: send(p, cmd="state")["state"]["settings"]["stems"] or {}  # noqa: E731
    runs = lambda: len((work / "ran").read_text().splitlines())  # noqa: E731

    def settled():
        before = runs()
        time.sleep(1)
        c = census()
        return runs() == before and before >= 3 and (c.get("done"), c.get("total")) == (entries(), 6)

    wait_for(settled, "the full store did not settle on a count of the whole library", 60)
    assert entries() == 2 and runs() < 6, (entries(), runs())
    assert send(p, cmd="setting", key="storage-budget", value="off")["ok"]
    wait_for(lambda: census().get("done") == 6, "separation did not go on after the budget was turned off", 60)
    assert (census()["total"], entries()) == (6, 6)
    quit_clean(p)
    _, errors = eventlog.read(log.read_text())
    assert errors == []
