# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Duet voice selection through the real Godot control interface."""

import json
import time

from usn import fixtures
from test_headless import send, start
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen


def traced_notes(trace):
    lines = [json.loads(line) for line in trace.read_text().splitlines()]
    starts = sum(line["kind"] == "note_start" for line in lines)
    assert starts == lines[0]["notes"]
    return starts


def test_missing_voices_are_not_offered_or_started(tmp_path):
    root = tmp_path / "songs"
    duet = root / "duet"
    duet.mkdir(parents=True)
    fixtures.write_audio_set(duet)
    header = "#VERSION:1.0.0\n#TITLE:Duet\n#ARTIST:USN\n#AUDIO:sync-song.wav\n#BPM:240\n#GAP:0\n"
    txt = duet / "song.txt"
    txt.write_text(header + "P1\n: 0 4 0 ba\nP3\n: 0 8 7 du\nE\n")
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    assert wait_screen(p, "voice")["focus"] == "voice-p1"
    assert send(p, cmd="voice", voice="P2") == {"ok": False, "error": "voice-missing"}
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "voice" and not st["playing"]
    assert send(p, cmd="navigate", dir="down")["ok"]
    assert send(p, cmd="state")["state"]["focus"] == "voice-p1"
    assert send(p, cmd="abort")["ok"]

    txt.write_text(header + "P3\n: 0 4 0 ba\nP4\n: 0 8 7 du\nE\n")
    wait_screen(p, "songs")
    assert send(p, cmd="select")["ok"]
    deadline = time.monotonic() + 10
    while (st := send(p, cmd="state")["state"])["load_error"] is None:
        assert time.monotonic() < deadline, st
        time.sleep(0.05)
    assert st["load_error"] == "voice-unsupported"
    assert st["screen"] == "songs" and not st["playing"] and st["song"] is None
    quit_clean(p)


def test_duet_selection_and_solo_skip(tmp_path):
    root = tmp_path / "songs"
    duet = root / "duet"
    duet.mkdir(parents=True)
    fixtures.write_audio_set(duet)
    header = "#VERSION:1.0.0\n#TITLE:Duet\n#ARTIST:USN\n#AUDIO:sync-song.wav\n#BPM:240\n#GAP:0\n"
    txt = duet / "song.txt"
    # no #END, and P1 ends (beat 4) long before P2 (beat 48 = 3 s)
    txt.write_text(header + "P1\n: 0 2 0 ba\n: 2 2 2 ko\nP2\n: 0 48 7 du\nE\n")
    trace = tmp_path / "trace.jsonl"
    p, _ = start(tmp_path, f"--usn-present-trace={trace}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "voice")
    assert st["focus"] == "voice-p1" and not st["playing"]
    chosen = time.monotonic()
    assert send(p, cmd="voice", voice="P2")["ok"]
    st = wait_screen(p, "play")
    assert st["voice"] == "P2" and st["playing"]
    assert send(p, cmd="pause")["ok"]
    assert send(p, cmd="start") == {"ok": False, "error": "already-playing"}
    assert send(p, cmd="resume")["ok"]
    st = wait_screen(p, "result")
    assert st["voice"] == "P2" and st["score"]["notes"] == 1
    assert time.monotonic() - chosen >= 3.0
    assert traced_notes(trace) == 1
    assert send(p, cmd="select")["ok"]
    assert wait_screen(p, "songs")
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "voice")
    chosen = time.monotonic()
    assert send(p, cmd="select")["ok"]
    assert wait_screen(p, "play")["voice"] == "P1"
    st = wait_screen(p, "result")
    assert st["score"]["notes"] == 2 and st["highscores"]["top"] == []
    assert time.monotonic() - chosen >= 3.0  # the shorter voice does not end the song
    assert traced_notes(trace) == 2
    quit_clean(p)

    txt.write_text(header + ": 0 8 0 ba\nE\n")
    p, _ = start(tmp_path)
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    assert wait_screen(p, "play")["playing"]
    quit_clean(p)
