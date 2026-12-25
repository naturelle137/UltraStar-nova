# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Party from a fresh game start (#892): main menu -> "Wer singt?" -> Party with the evening list or
a collection as the source, without the song list ever being opened. The library is scanned when the
round is asked for; the party screen says so and the round starts after it. Generated fixture songs
and microphones only.
"""

import shutil
import time

import pytest

from test_evening import build_evening, lists_cmd, state
from test_headless import send, start
from test_party import library, nav, sing_round_ended, to_row  # noqa: F401  (module fixture)
from test_players import write_players
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen

TYPES = ["duell", "staffel", "medley", "blind"]


def prepared(tmp_path, library):
    """An earlier run of the game: the folder, the evening list B, C, A and the collection "Hits"."""
    root, wav, silent = library
    root = shutil.copytree(root, tmp_path / "library")
    write_players(tmp_path, ["AA", "BB"])
    mics = [f"--usn-mic={wav}", f"--usn-mic2={silent}"]
    p, _ = start(tmp_path, *mics)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    build_evening(p)
    coll = lists_cmd(p, cmd="list-create", kind="collection", name="Hits")["id"]
    lists_cmd(p, cmd="list-add", list=coll, song="B")
    quit_clean(p)
    return root, mics


def menu_to_round(p, kind, source):
    """Main menu -> "Wer singt?" -> Party with `kind` and `source` -> the announced round."""
    assert state(p)["screen"] == "menu"
    nav(p, "down", "down")  # play, settings, songs, quit
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "players")
    to_row(p, "mode")
    nav(p, "right", "right")
    assert state(p)["players"]["mode"] == "party"
    to_row(p, "type")
    for _ in range(TYPES.index(kind)):
        nav(p, "right")
    to_row(p, "songs")
    if source == "collection":
        nav(p, "right")
    st = state(p)["players"]["party"]
    assert (st["type"], st["source"]) == (kind, source)
    to_row(p, "continue")
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "party")


@pytest.mark.parametrize("source", ["evening", "collection"])
@pytest.mark.parametrize("kind", TYPES)
def test_a_round_starts_from_a_fresh_game_start(tmp_path, library, kind, source):  # noqa: F811
    _, mics = prepared(tmp_path, library)
    p, _ = start(tmp_path, *mics, "--usn-scan-delay-ms=1500")
    menu_to_round(p, kind, source)
    assert send(p, cmd="select")["ok"]
    st = state(p)
    assert (st["screen"], st["party"]["loading_songs"], st["party"]["error"]) == ("party", True, None), st
    assert send(p, cmd="select")["ok"], "asking again keeps waiting"
    st = wait_screen(p, "play")
    assert st["playing"] and (st["party"]["phase"], st["party"]["type"]) == ("singing", kind), st["party"]
    quit_clean(p)


def test_leaving_the_party_screen_while_loading_starts_nothing(tmp_path, library):  # noqa: F811
    _, mics = prepared(tmp_path, library)
    p, _ = start(tmp_path, *mics, "--usn-scan-delay-ms=1500")
    menu_to_round(p, "duell", "evening")
    assert send(p, cmd="select")["ok"]
    assert send(p, cmd="abort")["ok"]  # back to the setup
    wait_screen(p, "players")
    time.sleep(3)  # longer than the delayed scan
    st = state(p)
    assert st["screen"] == "players" and not st["playing"]
    quit_clean(p)


def test_a_song_folder_that_is_gone_is_not_an_empty_source(tmp_path, library):  # noqa: F811
    root, mics = prepared(tmp_path, library)
    shutil.rmtree(root)
    p, _ = start(tmp_path, *mics)
    menu_to_round(p, "duell", "evening")
    assert send(p, cmd="select")["ok"]
    deadline = time.time() + 30
    while (st := state(p)["party"])["loading_songs"]:
        assert time.time() < deadline, st
        time.sleep(0.05)
    assert (st["phase"], st["error"]) == ("next", "songs-failed")
    quit_clean(p)


def test_cancel_after_a_sung_round_leads_to_the_menu_and_the_next_evening_starts(tmp_path, library):  # noqa: F811
    _, mics = prepared(tmp_path, library)
    p, _ = start(tmp_path, *mics)
    menu_to_round(p, "duell", "evening")
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "play")
    assert sing_round_ended(p)["party"]["phase"] == "standings"
    assert send(p, cmd="abort")["ok"]  # the table -> "Wer singt?"
    wait_screen(p, "players")
    assert send(p, cmd="abort")["ok"]
    assert state(p)["screen"] == "menu", "not the song list: the round did not come from there"
    nav(p, "down", "down")  # play, settings, songs
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "players")
    to_row(p, "continue")
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "party")
    assert send(p, cmd="select")["ok"]
    assert wait_screen(p, "play")["playing"]
    quit_clean(p)
