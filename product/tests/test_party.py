# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Party mode (#830): "Wer singt?" offers Party; a group sets up 2..4 teams or players and 3/5/7
rounds and a round type (#832: Duell, Staffel, Medley or Blind), sings Duell rounds (two sing the
same song at once, a silent or missing channel scores nothing), sees the points table after each
round and a podium at the end. The evening survives a
restart and stays apart from the highscores. Driven through the real control interface (the same
commands as the keys). Three generated fixture songs and generated microphones; no corpus, media
or real lyrics.
"""

import json
import shutil
import time

import pytest
from usn import fixtures

from test_gameflow import make_library
from test_headless import MIC_SONG, send, start
from test_evening import build_evening, lists_cmd, state
from test_players import write_players
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    d = tmp_path_factory.mktemp("party-songs")
    root, wav = make_library(d)
    txt = d / "mic-song.txt"
    model = fixtures.load_model(txt)
    silent = fixtures.write_synth(d, "mic", model, "silence", None)["wav"]
    return root, wav, silent


def nav(p, *dirs):
    for d in dirs:
        assert send(p, cmd="navigate", dir=d)["ok"], d


def to_party_setup(p):
    """From the song list to the setup, Party chosen: the cursor starts on the last row."""
    assert send(p, cmd="players")["ok"]
    assert wait_screen(p, "players")["players"]["mode"] == "players"
    nav(p, "down", "right", "right")  # wraps to the mode row: players -> Open Mic -> Party
    st = state(p)
    assert st["players"]["mode"] == "party" and st["players"]["row"] == "mode"


def sing_round(p, n):
    """Party screen of round `n` -> the Duell is sung -> the table is on show."""
    st = wait_screen(p, "party")
    assert (st["party"]["phase"], st["party"]["round"], st["focus"]) == ("next", n, "party-sing"), st["party"]
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert st["playing"]
    deadline = time.time() + 60
    while (st := state(p))["screen"] == "play":
        assert time.time() < deadline, "the song did not end"
        time.sleep(0.05)
    assert st["screen"] == "party", st["screen"]
    return st


def table(st):
    return [(r["name"], r["points"], r["rank"]) for r in st["party"]["standings"]]


def test_setup_to_three_duell_rounds_and_the_podium(tmp_path, library):
    root, wav, silent = library
    root = shutil.copytree(root, tmp_path / "library")
    write_players(tmp_path, ["AA", "BB", "CC", "DD"])
    p, log = start(tmp_path, f"--usn-mic={wav}", f"--usn-mic2={silent}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    build_evening(p)  # B, C, A

    to_party_setup(p)
    st = state(p)
    assert st["players"]["party"] == {"split": False, "kind": "players", "rounds": 3, "type": "duell", "source": "evening", "collection": None, "resumable": False}
    assert len(st["players"]["players"]) == 2, "an evening has two to four entrants"
    nav(p, "down", "right")  # the kind: teams
    assert state(p)["players"]["party"]["kind"] == "teams"
    nav(p, "left")
    nav(p, "down", "right")  # three entrants
    st = state(p)
    assert [e["label"] for e in st["players"]["players"]] == ["AA", "BB", "CC"]
    nav(p, "down", "left", "right", "right")  # rounds 3 -> 7 -> 3 -> 5
    assert state(p)["players"]["party"]["rounds"] == 5
    nav(p, "left")
    assert state(p)["players"]["party"]["rounds"] == 3
    assert state(p)["players"]["row"] == "rounds"
    assert json.loads((tmp_path / "cfg" / "party.json").read_text())["config"] == {
        "selected": True, "kind": "players", "type": "duell", "count": 3, "rounds": 3, "source": {"kind": "evening"}}
    nav(p, "down")  # the round type: Duell, Staffel, Medley, Blind, then Duell again
    assert state(p)["players"]["row"] == "type"
    nav(p, "right", "right", "right")
    assert state(p)["players"]["party"]["type"] == "blind"
    nav(p, "right")
    assert state(p)["players"]["party"]["type"] == "duell"
    nav(p, "down")  # songs: Evening list, then picking in the song list, then back
    nav(p, "right")
    assert state(p)["players"]["party"]["source"] == "pick"
    nav(p, "right")
    assert state(p)["players"]["party"]["source"] == "evening"
    nav(p, "down", "down", "down", "down")  # entrants 1..3, then start
    assert state(p)["players"]["row"] == "continue"
    assert send(p, cmd="select")["ok"]

    # round 1: AA (channel 1, sings) against BB (channel 2, silent)
    st = wait_screen(p, "party")
    assert st["party"]["pair"][0]["name"] == "AA" and st["party"]["pair"][1]["name"] == "BB"
    assert st["party"]["rounds"] == 3 and [e["name"] for e in st["party"]["standings"]] == ["AA", "BB", "CC"]
    st = sing_round(p, 1)
    assert st["party"]["phase"] == "standings" and st["focus"] == "party-next"
    last = st["party"]["last"]
    assert (last["song"], last["winner"]["name"]) == ("B", "AA"), "the first song of the evening list"
    assert last["sides"][0]["points"] > 0 and last["sides"][1]["points"] == 0, "a silent channel scores nothing"
    assert last["sides"][0]["streak"] > 0 and last["sides"][0]["line"] > 0
    assert table(st)[0][:2] == ("AA", 2)
    assert send(p, cmd="select")["ok"]
    # round 2: AA against CC; round 3: BB against CC
    st = sing_round(p, 2)
    assert st["party"]["last"]["song"] == "C" and st["party"]["last"]["winner"]["name"] == "AA"
    assert send(p, cmd="select")["ok"]
    st = state(p)
    assert (st["party"]["pair"][0]["name"], st["party"]["pair"][1]["name"]) == ("BB", "CC")
    st = sing_round(p, 3)
    assert st["party"]["last"]["song"] == "A" and st["party"]["last"]["winner"]["name"] == "BB"
    assert st["party"]["round"] == 3 and send(p, cmd="state")["state"]["focus"] == "party-next"
    assert send(p, cmd="select")["ok"]
    st = state(p)
    assert (st["screen"], st["party"]["phase"], st["focus"]) == ("party", "podium", "party-done")
    assert table(st) == [("AA", 4, 1), ("BB", 2, 2), ("CC", 0, 3)]
    assert st["party"]["best_streak"]["value"] > 0 and st["party"]["best_line"]["value"] > 0
    assert send(p, cmd="select")["ok"]
    assert state(p)["screen"] == "menu" and state(p)["party"] is None
    assert not (tmp_path / "cfg" / "highscores.json").exists() or json.loads((tmp_path / "cfg" / "highscores.json").read_text())["entries"] == []
    assert json.loads((tmp_path / "cfg" / "party.json").read_text())["run"] is None
    quit_clean(p)


def test_the_evening_survives_a_restart_and_cancel_goes_back_to_the_setup(tmp_path, library):
    root, wav, silent = library
    root = shutil.copytree(root, tmp_path / "library")
    write_players(tmp_path, ["AA", "BB"])
    p, _ = start(tmp_path, f"--usn-mic={wav}", f"--usn-mic2={silent}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    to_party_setup(p)
    nav(p, "down", "down", "down", "down", "down", "right")  # kind, count, rounds, type, songs: picked
    assert state(p)["players"]["party"]["source"] == "pick"
    nav(p, "down", "down", "down")  # entrants 1, 2, start
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "party")
    # cancel goes back to the setup, where the evening can be resumed
    assert send(p, cmd="abort")["ok"]
    assert wait_screen(p, "players")["players"]["party"]["resumable"] is True
    nav(p, "up")
    assert state(p)["players"]["row"] == "resume"
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "party")
    assert send(p, cmd="select")["ok"]  # sing the Duell of the evening: the song list opens
    wait_screen(p, "songs")
    assert send(p, cmd="abort")["ok"]
    assert wait_screen(p, "party")["party"]["phase"] == "next"
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "songs")
    assert send(p, cmd="select")["ok"]  # the first song of the list
    wait_screen(p, "play")
    assert send(p, cmd="abort")["ok"]  # a round left is announced again
    st = wait_screen(p, "party")
    assert (st["party"]["phase"], st["party"]["round"]) == ("next", 1)
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "songs")
    assert send(p, cmd="select")["ok"]
    st = sing_round_ended(p)
    assert (st["party"]["phase"], st["party"]["last"]["winner"]["name"]) == ("standings", "AA")
    quit_clean(p)

    # a restart: the table is still there, the next round is announced after it
    p, _ = start(tmp_path, f"--usn-mic={wav}", f"--usn-mic2={silent}")
    st = state(p)
    assert st["party"]["phase"] == "standings" and table(st)[0][:2] == ("AA", 2)
    nav(p, "down", "down")
    assert send(p, cmd="select")["ok"]  # the menu entry of the song list opens "Wer singt?"
    st = wait_screen(p, "players")
    assert (st["players"]["mode"], st["players"]["party"]["resumable"], st["players"]["row"]) == ("party", True, "continue")
    nav(p, "up")
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "party")
    assert (st["party"]["phase"], st["focus"]) == ("standings", "party-next")
    assert send(p, cmd="select")["ok"]
    st = state(p)
    assert (st["party"]["phase"], st["party"]["round"], st["party"]["pair"][0]["name"]) == ("next", 2, "AA")
    # end the evening: it is gone after another restart
    nav(p, "down")
    assert send(p, cmd="select")["ok"]
    assert state(p)["screen"] == "menu" and state(p)["party"] is None
    quit_clean(p)
    p, _ = start(tmp_path)
    assert state(p)["party"] is None
    quit_clean(p)


def sing_round_ended(p):
    deadline = time.time() + 60
    while (st := state(p))["screen"] != "party":
        assert time.time() < deadline, st["screen"]
        time.sleep(0.05)
    return st


def test_a_random_song_of_a_collection(tmp_path, library):
    root, wav, silent = library
    root = shutil.copytree(root, tmp_path / "library")
    write_players(tmp_path, ["AA", "BB"])
    p, _ = start(tmp_path, f"--usn-mic={wav}", f"--usn-mic2={silent}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    coll = lists_cmd(p, cmd="list-create", kind="collection", name="Hits")["id"]
    lists_cmd(p, cmd="list-add", list=coll, song="B")
    to_party_setup(p)
    nav(p, "down", "down", "down", "down", "down", "right")  # kind, count, rounds, type, songs: the collection
    st = state(p)["players"]["party"]
    assert (st["source"], st["collection"]) == ("collection", coll)
    nav(p, "down", "down", "down")  # entrants 1, 2, start
    assert state(p)["players"]["row"] == "continue"
    assert send(p, cmd="select")["ok"]
    st = sing_round(p, 1)
    assert st["party"]["last"]["song"] == "B", "the only song of the collection"
    quit_clean(p)


def test_an_empty_song_source_says_so_and_the_round_stays_announced(tmp_path, library):
    root, wav, silent = library
    root = shutil.copytree(root, tmp_path / "library")
    write_players(tmp_path, ["AA", "BB"])
    p, _ = start(tmp_path, f"--usn-mic={wav}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    to_party_setup(p)
    nav(p, "up")
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "party")
    assert send(p, cmd="select") == {"ok": False, "error": "nothing-to-sing"}
    st = state(p)
    assert (st["screen"], st["party"]["phase"], st["party"]["error"]) == ("party", "next", "nothing-to-sing")
    quit_clean(p)


def to_row(p, row):
    for _ in range(14):
        if state(p)["players"]["row"] == row:
            return
        nav(p, "down")
    raise AssertionError(row)


def start_typed_evening(tmp_path, library, kind, names=("AA", "BB"), mic2=True):
    """An evening of the round type `kind` (steps right from Duell) on the evening list B, C, A."""
    root, wav, silent = library
    root = shutil.copytree(root, tmp_path / "library")
    write_players(tmp_path, list(names))
    args = [f"--usn-mic={wav}"] + ([f"--usn-mic2={silent}"] if mic2 else [])
    p, _ = start(tmp_path, *args)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    build_evening(p)
    to_party_setup(p)
    to_row(p, "type")
    for _ in range(["duell", "staffel", "medley", "blind"].index(kind)):
        nav(p, "right")
    assert state(p)["players"]["party"]["type"] == kind
    to_row(p, "continue")
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "party")
    assert st["party"]["type"] == kind
    return p, st


def play_round(p):
    """Sing the announced round; the state on the play screen and the party screen after it."""
    assert send(p, cmd="select")["ok"]
    playing = wait_screen(p, "play")
    assert playing["playing"]
    mid = playing
    deadline = time.time() + 90
    while (st := state(p))["screen"] == "play":
        assert time.time() < deadline, "the song did not end"
        mid = st
        time.sleep(0.05)
    assert st["screen"] == "party", st["screen"]
    return playing, st


def test_a_staffel_splits_the_song_and_each_side_scores_its_own_parts(tmp_path, library):
    p, st = start_typed_evening(tmp_path, library, "staffel", mic2=False)
    assert st["players"]["party"]["split"] is False
    playing, st = play_round(p)
    plan = playing["round"]
    assert plan["type"] == "staffel" and [q["first_line"] for q in plan["parts"]] == [0, 1], plan
    assert playing["duet"] is not None, "two sides score on one microphone"
    sides = st["party"]["last"]["sides"]
    a, b = sides[0]["points"], sides[1]["points"]
    assert a > 0 and b > 0, "each side sang its own part"
    assert 8000 <= a + b <= 10000, (a, b)
    assert st["party"]["last"]["winner"] is not None or a == b
    quit_clean(p)


def test_a_blind_round_is_a_duell_with_fading_lyrics(tmp_path, library):
    p, st = start_typed_evening(tmp_path, library, "blind")
    playing, st = play_round(p)
    assert playing["round"]["type"] == "blind" and len(playing["round"]["parts"]) == 2
    last = st["party"]["last"]
    assert last["winner"]["name"] == "AA" and last["sides"][1]["points"] == 0
    quit_clean(p)


def test_a_medley_joins_excerpts_of_four_songs(tmp_path, library):
    p, st = start_typed_evening(tmp_path, library, "medley")
    playing, st = play_round(p)
    plan = playing["round"]
    assert plan["type"] == "medley" and len(plan["segments"]) == 4, "three songs and the first one again"
    assert plan["segments"][0][0] == 0.0 and plan["segments"][1][0] == plan["segments"][0][1]
    assert st["party"]["last"]["song"] == "B"
    assert st["party"]["last"]["sides"][1]["points"] == 0
    quit_clean(p)


def test_the_difficulty_of_each_entrant_is_set_in_the_party_rows_and_applies(tmp_path, library):
    root, wav, silent = library
    root = shutil.copytree(root, tmp_path / "library")
    write_players(tmp_path, ["AA", "BB"])
    p, _ = start(tmp_path, f"--usn-mic={wav}", f"--usn-mic2={wav}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    build_evening(p)
    to_party_setup(p)
    to_row(p, "player")
    nav(p, "right", "right", "right")
    st = state(p)["players"]
    assert (st["field"], st["players"][0]["difficulty"]) == ("difficulty", "normal")
    assert send(p, cmd="select")["ok"]  # normal -> hard
    nav(p, "down")
    assert send(p, cmd="select")["ok"] and send(p, cmd="select")["ok"]  # normal -> hard -> easy
    players = state(p)["players"]["players"]
    assert [e["difficulty"] for e in players] == ["hard", "easy"]
    to_row(p, "continue")
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "party")
    _, st = play_round(p)
    assert st["score"]["difficulty"] == "hard" and st["duet"]["score2"]["difficulty"] == "easy"
    quit_clean(p)
