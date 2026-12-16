# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Singing-evening lists (WP-M5-03, ML-C8, FLD-36, UID-S3, UID-S4): the evening is an ordered list of
songs; after the result of a song of the evening the game offers the next one, confirm starts it, an
entry whose file is gone is skipped with its reason, and the end of the list returns to the song
list. Highscores, player turns and the result screen behave as for a song chosen from the list.
Three generated fixture songs and a generated microphone; no corpus, media or real lyrics.
"""

import json
import shutil
import subprocess
import time

import pytest
from usn import eventlog

from test_gameflow import make_library
from test_headless import PROJECT, godot, open_mic, send, start
from test_players import write_players
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen

PROBE = PROJECT.parent / "tests" / "evening_probe.gd"


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    return make_library(tmp_path_factory.mktemp("evening-songs"))


def state(p):
    return send(p, cmd="state")["state"]


def wait_result_of(p, song_id, previous=None):
    """The result screen of the song `song_id` (a result of another song may still be on show)."""
    deadline = time.time() + 60
    while True:
        st = state(p)
        if st["screen"] == "result" and st["song"] is not None and st["song"]["id"] == song_id and st["score"] is not None:
            return st
        assert time.time() < deadline, f"no result of {song_id}: {st['screen']} {st['song']}"
        time.sleep(0.05)


def lists_cmd(p, **cmd):
    r = send(p, **cmd)
    assert r["ok"], (cmd, r)
    return r.get("result")


def members(p, evening):
    return [m["id"] for m in lists_cmd(p, cmd="list-members", list=evening)]


def build_evening(p):
    """Add A, B, C and put them in the order B, C, A with two moves."""
    evening = lists_cmd(p, cmd="list-create", kind="evening", name="Friday")["id"]
    for song in "ABC":
        lists_cmd(p, cmd="list-add", list=evening, song=song)
    assert members(p, evening) == ["A", "B", "C"]
    lists_cmd(p, cmd="list-reorder", list=evening, src=1, dst=0)
    lists_cmd(p, cmd="list-reorder", list=evening, src=2, dst=1)
    assert members(p, evening) == ["B", "C", "A"]
    return evening


def test_the_evening_offers_the_next_song_skips_a_missing_one_and_ends_on_the_list(tmp_path, library):
    root, wav = library
    root = shutil.copytree(root, tmp_path / "library")
    write_players(tmp_path, ["AB", "C"])
    p, log = start(tmp_path, f"--usn-mic={wav}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    evening = build_evening(p)
    # the third entry's file is gone before the evening starts: its place stays in the list
    shutil.rmtree(root / "A")
    deadline = time.time() + 20
    while not [m for m in lists_cmd(p, cmd="list-members", list=evening) if m["missing"]]:
        assert time.time() < deadline, "the vanished song was not noticed"
        time.sleep(0.1)
    assert members(p, evening) == ["B", "C", "A"]
    assert state(p)["evening"]["active"] is False

    assert send(p, cmd="evening-start") == {"ok": True}
    first = wait_screen(p, "play")
    assert first["evening"]["current"]["id"] == "B" and first["evening"]["pos"] == 0
    st = wait_screen(p, "result")
    ids = [st["song"]["id"]]
    assert st["score"]["points"] > 0 and st["highscores"]["entry"] is None, st["highscores"]  # a player's score has no name entry
    assert st["players"]["singer"]["name"] == "AB"
    offer = st["evening"]["offer"]
    assert offer["next"]["id"] == "C" and offer["next"]["pos"] == 1 and offer["skipped"] == []
    assert (st["focus"], st["evening"]["count"]) == ("evening-next", 3)
    # confirm sings the second; the turn has passed to the next player as after any song
    assert send(p, cmd="select") == {"ok": True}
    st = wait_result_of_next(p, ids)
    ids.append(st["song"]["id"])
    assert st["evening"]["current"]["id"] == "C" and st["players"]["singer"]["name"] == "C"
    assert st["score"]["points"] > 0
    # the entry after it is missing: skipped with its reason, nothing more to offer, back is the only item
    offer = st["evening"]["offer"]
    assert offer["next"] is None and [(k["id"], k["reason"]) for k in offer["skipped"]] == [("A", "missing")]
    assert st["focus"] == "back"
    assert send(p, cmd="select") == {"ok": True}
    st = wait_screen(p, "songs")
    assert st["evening"]["active"] is False and st["song"] is None
    assert send(p, cmd="evening-start", pos=2) == {"ok": False, "error": "entry-unplayable"}
    assert send(p, cmd="evening-start", pos=7) == {"ok": False, "error": "bad-position"}
    assert len(set(ids)) == 2
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    states = [e["state"] for e in events if e["kind"] == "readiness"]
    assert states.count("song.end") == 2 and states.count("screen.result") == 2
    assert [e["rep"] for e in events if e["kind"] == "t_sel"] == [1, 2]
    scores = json.loads((tmp_path / "cfg" / "highscores.json").read_text())
    assert sorted(e["player"] for e in scores["entries"]) == ["AB", "C"], scores
    assert len({e["song_hash"] for e in scores["entries"]}) == 2, "one entry per song, each under its own song"


def wait_result_of_next(p, seen):
    deadline = time.time() + 60
    while True:
        st = state(p)
        if st["screen"] == "result" and st["song"] is not None and st["song"]["id"] not in seen and st["score"] is not None:
            return st
        assert time.time() < deadline, f"no next result: {st['screen']}"
        time.sleep(0.05)


def test_back_on_the_result_returns_to_the_list_and_a_song_of_the_list_gets_no_offer(tmp_path, library):
    root, wav = library
    open_mic(tmp_path)
    p, log = start(tmp_path, f"--usn-mic={wav}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    # no list yet: nothing to sing
    assert send(p, cmd="evening-start") == {"ok": False, "error": "nothing-to-sing"}
    evening = build_evening(p)
    # a song chosen in the list is no part of the evening
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "result")
    assert st["evening"] == {"active": False, "pos": None, "current": None, "count": 3, "offer": None}
    assert st["highscores"]["entry"]["rank"] == 1 and st["focus"] is None  # the name is asked first
    assert send(p, cmd="abort")["ok"]  # skip the name
    assert state(p)["focus"] == "back"
    assert send(p, cmd="abort")["ok"] and state(p)["screen"] == "songs"
    # the evening: sing the first, the result offers the second, cancel returns to the list
    assert send(p, cmd="evening-start", pos=1) == {"ok": True}
    st = wait_screen(p, "result")
    assert st["evening"]["current"]["id"] == "C" and st["evening"]["offer"]["next"]["id"] == "A"
    assert send(p, cmd="abort")["ok"]  # skips the name entry
    assert state(p)["focus"] == "evening-next"
    assert send(p, cmd="abort")["ok"]
    st = state(p)
    assert (st["screen"], st["evening"]["active"], st["song"]) == ("songs", False, None)
    assert members(p, evening) == ["B", "C", "A"], "the list is as it was"
    # remove and clear with the position commands
    lists_cmd(p, cmd="list-remove-at", list=evening, pos=0)
    assert members(p, evening) == ["C", "A"]
    quit_clean(p)
