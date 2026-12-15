# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Game-flow loop (DR-N27, ML-C4, UID-S4): a song chosen in the list is sung, scored and left for
the next one, repeatedly in one process, through the control interface and through controller
events. Generated synthetic songs and microphone; no corpus, media or real lyrics.
"""

import json
import shutil
import subprocess
import time

import pytest
from usn import eventlog, fixtures

from test_headless import MIC_SONG, PROJECT, godot, open_mic, send, start
from test_highscores import state
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen

PROBE = PROJECT.parent / "tests" / "gameflow_probe.gd"


def make_library(d):
    """Three songs with the same notes and the perfect performance of them as the microphone."""
    fixtures.write_audio_set(d)
    txt = d / "mic-song.txt"
    txt.write_text(MIC_SONG)
    model = fixtures.load_model(txt)
    wav = fixtures.write_synth(d, "mic", model, "perfect", None, timbre="pure", vibrato_cents=0.0)["wav"]
    root = d / "library"
    for letter in "ABC":
        song = root / letter
        song.mkdir(parents=True)
        (song / "song.txt").write_text(MIC_SONG.replace("#TITLE:Mic Song", f"#TITLE:Mic Song {letter}"))
        shutil.copy(d / "sync-song.wav", song / "sync-song.wav")
    return root, wav


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    return make_library(tmp_path_factory.mktemp("flow-songs"))


def test_select_sing_result_next_repeats_in_one_process(tmp_path, library):
    root, wav = library
    open_mic(tmp_path)
    p, log = start(tmp_path, f"--usn-mic={wav}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    ids = []
    for index in range(3):
        st = state(p)
        assert (st["screen"], st["songs"]["focus"]) == ("songs", index), "focus kept"
        assert send(p, cmd="select")["ok"]
        st = wait_screen(p, "play")
        assert st["playing"] and st["score"] is None, "the former score is gone"
        st = wait_screen(p, "result")
        assert (st["session"], st["playing"]) == ("RESULT", False)
        assert st["score"]["points"] > 0 and st["highscores"]["entry"]["rank"] == 1, st
        ids.append(st["song"]["id"])
        assert send(p, cmd="abort")["ok"]  # skip the name entry
        assert state(p)["focus"] == "back"
        # both ways off the result: its item, and cancel
        assert send(p, cmd="select" if index % 2 == 0 else "abort")["ok"]
        st = state(p)
        assert (st["screen"], st["song"], st["songs"]["focus"]) == ("songs", None, index)
        if index < 2:
            assert send(p, cmd="navigate", dir="down")["ok"]
    assert len(set(ids)) == 3
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    assert [e["rep"] for e in events if e["kind"] == "t_sel"] == [1, 2, 3]
    states = [e["state"] for e in events if e["kind"] == "readiness"]
    assert states.count("song.end") == 3 and states.count("screen.result") == 3
    assert sum(e["kind"] == "t_play" for e in events) == 3


def test_unavailable_microphone_returns_to_the_list_with_a_message(tmp_path, library):
    root, _ = library
    p, log = start(tmp_path, "--usn-mic=device:usn-test-unplugged")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    for rep in (1, 2):  # plugging nothing in: the same again, no restart needed
        assert send(p, cmd="select")["ok"]
        deadline = time.monotonic() + 30
        while (st := state(p))["load_error"] is None:
            assert time.monotonic() < deadline, st
            time.sleep(0.05)
        assert (st["screen"], st["load_error"], st["session"]) == ("songs", "mic-unavailable", "LIST")
        assert (st["playing"], st["song"], st["audio_backend"], st["score"]) == (False, None, None, None)
    assert send(p, cmd="abort")["ok"]  # cancel dismisses the message and stays on the list
    st = state(p)
    assert (st["screen"], st["load_error"]) == ("songs", None)
    assert send(p, cmd="abort")["ok"] and state(p)["screen"] == "menu"
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    assert not any(e["kind"] == "t_play" for e in events)
    assert [e["state"] for e in events if e["kind"] == "readiness"].count("songs.mic-unavailable") == 2


@pytest.mark.parametrize("mic", ["performance", "unplugged"])
def test_controller_only(tmp_path, library, mic):
    root, wav = library
    open_mic(tmp_path)
    source = wav if mic == "performance" else "device:usn-test-unplugged"
    if mic == "unplugged":  # more than a page of songs: the message must fit below a full list
        root = shutil.copytree(root, tmp_path / "library")
        for i in range(12):
            shutil.copytree(root / "A", root / f"D{i}")
            txt = root / f"D{i}" / "song.txt"
            txt.write_text(txt.read_text().replace("Mic Song A", f"Mic Song D{i:02}"))
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROBE), "--",
         "--usn-audio=null", "--usn-skip-start", f"--usn-event-log={tmp_path / 'events.jsonl'}",
         f"--usn-config-dir={tmp_path / 'cfg'}", f"--usn-lib={root}", f"--usn-mic={source}"],
        capture_output=True, text=True, timeout=180,
    )
    line = next((x for x in r.stdout.splitlines() if x.startswith("FLOW ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    out = json.loads(line[5:])
    if mic == "performance":
        assert [(s["sung"], s["left"], s["focus"]) for s in out["songs"]] == [
            (True, "songs", i) for i in range(3)
        ], out
        c = out["card"]  # the large score never covers its caption (#580)
        assert c["caption_clear"] and c["points_above_tiles"] and c["tiles_inside"], out
        assert c["tile_height"] >= 120, out
        # a classic song is scored by its notes and shows no reduced-mode label (ADR-0034)
        assert (c["mode"], c["contour_label"]) == ("notes", False), out
        # a live score is shown while singing and the result total is not zero (#565)
        for s in out["songs"]:
            assert s["points"] >= s["live"] > 0, out
    else:
        assert (out["screen"], out["error"], out["dismissed"]) == ("songs", "mic-unavailable", ["songs", ""]), out
        # the message is its own panel above the help text, in another colour (#440)
        n = out["notice"]
        assert (out["rows"], n["shown"], n["panel"], n["in_help"], n["above_help"], n["fits"]) == (10, True, True, False, True, True), out
        assert n["font"] >= 16 and n["white"] and out["notice_after"] is False, out
