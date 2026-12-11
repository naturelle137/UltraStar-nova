# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Song preview in the song selection (#613), null audio backend, synthetic songs: a focus that
rests starts the preview at the computed position, fast scrolling starts only the last song,
leaving the screen or starting a song stops it, volume Off plays nothing. The start rules have
unit tests in usn-core (`preview_start.rs`), the fades and the mixer in `preview.rs`.
"""

import struct
import time
import wave

from test_headless import send, start
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen

RATE = 44_100
TXT = "#VERSION:1.1.0\n#TITLE:{title}\n#ARTIST:{artist}\n#AUDIO:song.wav\n#BPM:300\n#GAP:0\n{tags}: 0 4 0 la\nE\n"


def silence(path, seconds):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(struct.pack("<h", 0) * int(RATE * seconds))


def library(tmp_path):
    """Four songs in artist order: a #PREVIEWSTART, a medley start beat, two plain ones."""
    songs = [("A", "#PREVIEWSTART:7.5\n", 20), ("B", "#MEDLEYSTARTBEAT:100\n", 30), ("C", "", 40), ("D", "", 600)]
    for artist, tags, seconds in songs:
        folder = tmp_path / "songs" / artist.lower()
        folder.mkdir(parents=True)
        (folder / "song.txt").write_text(TXT.format(title="Song", artist=artist, tags=tags), encoding="utf-8")
        silence(folder / "song.wav", seconds)
    return tmp_path / "songs"


def state(p):
    return send(p, cmd="state")["state"]


def focused(p):
    return next(r["path"] for r in state(p)["songs"]["rows"] if r["focus"])


def wait_preview(p, path, timeout=10):
    """The preview of `path` is audible: its state."""
    deadline = time.time() + timeout
    while True:
        pv = state(p)["preview"]
        cur = pv and pv["current"]
        if cur and cur["song"] == path and cur["audible"]:
            return pv
        assert time.time() < deadline, pv
        time.sleep(0.02)


def wait_gone(p, timeout=5):
    deadline = time.time() + timeout
    while (st := state(p))["preview"] is not None:
        assert time.time() < deadline, st["preview"]
        time.sleep(0.02)
    return st


def open_library(tmp_path, *settings):
    p, _ = start(tmp_path)
    p.log = tmp_path / "events.jsonl"
    assert send(p, cmd="folder", path=str(library(tmp_path)))["ok"]
    for key, value in settings:
        assert send(p, cmd="setting", key=key, value=value)["ok"]
    open_songs(p)
    wait_ready(p)
    return p


def test_a_rested_focus_starts_at_the_computed_position_and_fast_scrolling_starts_only_the_last(tmp_path):
    p = open_library(tmp_path)
    assert focused(p) == "a"
    pv = wait_preview(p, "a")
    cur = pv["current"]
    assert (cur["rule"], cur["start_ms"], cur["end_ms"]) == ("previewstart", 7500, 20000), cur
    assert pv["volume"] == 30 and pv["started"] == 1 and pv["backend"] == "null", pv
    assert cur["latency_ms"] < 500, cur  # request (end of the rest) to the first sample
    time.sleep(0.3)
    later = state(p)["preview"]["current"]
    assert later["song"] == "a" and later["pos_ms"] > cur["pos_ms"], later
    # three rows down within one rest: only the last one starts
    for _ in range(3):
        assert send(p, cmd="navigate", dir="down")["ok"]
    assert focused(p) == "d"
    pv = wait_preview(p, "d")
    # 600 s: a quarter would be 150 s, more than 120 s, so 60 s
    assert (pv["current"]["rule"], pv["current"]["start_ms"]) == ("quarter", 60000), pv
    assert pv["started"] == 2, pv
    # the playing song keeps playing while the focus stays
    time.sleep(0.3)
    assert state(p)["preview"]["started"] == 2
    assert send(p, cmd="navigate", dir="up")["ok"] and send(p, cmd="navigate", dir="up")["ok"]
    pv = wait_preview(p, "b")
    # medley start beat 100 at BPM 300: 5 s
    assert (pv["current"]["rule"], pv["current"]["start_ms"]) == ("medley", 5000), pv
    assert pv["started"] == 3, pv
    # leaving the selection stops it
    assert send(p, cmd="abort")["ok"]
    st = wait_gone(p)
    assert st["screen"] == "menu"
    # the preview leaves the event log and the song clock alone
    assert "preview" not in p.log.read_text() and '"kind":"t_play"' not in p.log.read_text()
    assert st["audio_backend"] is None, st
    quit_clean(p)


def test_starting_a_song_stops_the_preview_and_volume_off_plays_nothing(tmp_path):
    p = open_library(tmp_path)
    wait_preview(p, "a")
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert st["preview"] is None and st["playing"], st
    assert st["audio_backend"] == "null"
    quit_clean(p)

    off = tmp_path / "off"
    off.mkdir()
    p = open_library(off, ("preview-volume", "0"))
    time.sleep(0.6)
    assert state(p)["preview"] is None
    assert send(p, cmd="navigate", dir="down")["ok"]
    time.sleep(0.6)
    st = state(p)
    assert st["preview"] is None and st["preview_volume"] == 0, st
    # switched on while the focus rests: the focused song starts
    assert send(p, cmd="setting", key="preview-volume", value="50")["ok"]
    pv = wait_preview(p, "b")
    assert pv["volume"] == 50
    quit_clean(p)


def test_unreadable_audio_is_silent_and_the_list_stays_usable(tmp_path):
    root = library(tmp_path)
    (root / "a" / "song.wav").write_bytes(b"RIFF not a wave file")
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p, status="ready")
    deadline = time.time() + 5
    while not ((pv := state(p)["preview"]) and pv["current"] and pv["current"]["failed"]):
        assert time.time() < deadline, pv
        time.sleep(0.02)
    assert not pv["current"]["audible"], pv
    assert send(p, cmd="navigate", dir="down")["ok"]
    wait_preview(p, "b")
    quit_clean(p)
