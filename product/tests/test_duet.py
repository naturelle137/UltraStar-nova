# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Duet voice selection through the real Godot control interface."""

import json
from usn import fixtures
from test_headless import send, start
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen


def test_duet_selection_and_solo_skip(tmp_path):
    root = tmp_path / "songs"
    duet = root / "duet"
    duet.mkdir(parents=True)
    fixtures.write_audio_set(duet)
    header = "#VERSION:1.0.0\n#TITLE:Duet\n#ARTIST:USN\n#AUDIO:sync-song.wav\n#BPM:240\n#GAP:0\n"
    txt = duet / "song.txt"
    txt.write_text(header + "P1\n: 0 4 0 ba\n: 4 4 2 ko\nP2\n: 0 8 7 du\nE\n")
    trace = tmp_path / "trace.jsonl"
    p, _ = start(tmp_path, f"--usn-present-trace={trace}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "voice")
    assert st["focus"] == "voice-p1" and not st["playing"]
    assert send(p, cmd="voice", voice="P2")["ok"]
    st = wait_screen(p, "play")
    assert st["voice"] == "P2" and st["playing"]
    assert send(p, cmd="pause")["ok"]
    assert send(p, cmd="start") == {"ok": False, "error": "already-playing"}
    assert send(p, cmd="resume")["ok"]
    st = wait_screen(p, "result")
    assert st["voice"] == "P2" and st["score"]["notes"] == 1
    assert send(p, cmd="select")["ok"]
    assert wait_screen(p, "songs")
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "voice")
    assert send(p, cmd="select")["ok"]
    assert wait_screen(p, "play")["voice"] == "P1"
    st = wait_screen(p, "result")
    assert st["score"]["notes"] == 2 and st["highscores"]["top"] == []
    quit_clean(p)
    assert trace.exists() and json.loads(trace.read_text().splitlines()[0])

    txt.write_text(header + ": 0 8 0 ba\nE\n")
    p, _ = start(tmp_path)
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    assert wait_screen(p, "play")["playing"]
    quit_clean(p)
