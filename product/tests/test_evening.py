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


def probe(tmp_path, root, wav, *extra, wrap=(), mode="flow", lang="en", input="pad"):
    args = [*wrap, godot(), "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
            f"--usn-event-log={tmp_path / 'events.jsonl'}", f"--usn-config-dir={tmp_path / 'cfg'}",
            f"--usn-lib={root}", f"--usn-mic={wav}", f"--usn-lang={lang}", f"--usn-input={input}", f"--usn-mode={mode}", *extra]
    if not wrap:
        args.insert(1, "--headless")
    r = subprocess.run(args, capture_output=True, text=True, timeout=600)
    line = next((x for x in r.stdout.splitlines() if x.startswith("EVENING ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    return json.loads(line[len("EVENING "):])


LISTS, ACTIONS, MEMBERS, NAME, DELETE, EVENING, ENTRY, CLEAR = range(8)


def run_flow(tmp_path, library, input, lang):
    root, wav = library
    root = shutil.copytree(root, tmp_path / "library")
    write_players(tmp_path, ["AB", "C"])
    return probe(tmp_path, root, wav, input=input, lang=lang)


@pytest.mark.parametrize("input,lang", [("pad", "en"), ("keys", "de")])
def test_a_player_builds_reorders_and_sings_the_evening_with_a_controller_or_the_keyboard_alone(tmp_path, library, input, lang):
    out = run_flow(tmp_path, library, input, lang)
    en = lang == "en"
    # the evening follows the collections (before the mood of the song, #865); it starts empty
    assert out["opened"]["level"] == LISTS and out["opened"]["panel"] == ["New collection \u2026" if en else "Neue Sammlung \u2026", "Singing evening (0)" if en else "Singabend (0)",
                                                                      "Mood of this song: not detected yet" if en else "Stimmung dieses Songs: noch nicht erkannt"]
    assert out["evening_empty"]["level"] == EVENING and out["evening_empty"]["blocked"][:3] == [0, 1, 1], "add is possible; sing and clear need songs"
    # three songs added in list order, each the focused one at the time
    songs = out["songs"]
    assert len(set(songs)) == 3 and [out[f"added{n}"]["focus_path"] for n in (1, 2, 3)] == songs
    assert [[m["id"] for m in out[f"added{n}"]["queue"]] for n in (1, 2, 3)] == [songs[:1], songs[:2], songs]
    assert out["added3"]["panel"][3].startswith("1. ") and out["added3"]["panel"][5].startswith("3. ")
    # reorder: the last moves to the front, then the first (now second) moves down
    assert out["entry"]["level"] == ENTRY and out["entry"]["blocked"] == [0, 1, 0, 0]  # the last entry cannot move down
    assert [m["id"] for m in out["moved_up"]["queue"]] == [songs[2], songs[0], songs[1]] and out["moved_up"]["blocked"][0] == 1
    assert [m["id"] for m in out["moved_down"]["queue"]] == [songs[2], songs[1], songs[0]]
    # remove the middle entry; clear asks first with the cursor on keep, then clears
    assert [m["id"] for m in out["removed"]["queue"]] == [songs[2], songs[0]] and out["removed"]["level"] == EVENING
    assert out["cleared_asked"]["level"] == CLEAR and out["cleared_asked"]["cursor"] == 1
    assert out["kept"]["level"] == EVENING and len(out["kept"]["queue"]) == 2
    assert out["cleared"]["queue"] == [] and out["cleared"]["level"] == EVENING
    # the third entry's file is gone: shown as such in the queue
    assert [m["unplayable"] for m in out["third_gone"]["queue"]] == [None, None, "missing"] and out["third_gone"]["queue"][2]["missing"]
    # the evening is sung: the result offers the next song, confirm sings it, the end names the skipped one
    first = out["result1"]
    assert first["screen"] == "result" and first["items"] == ["evening-next", "back"] and first["focus"] == 0 and first["next"] == songs[1]
    assert first["entries"][0].startswith("Next song 2/3: " if en else "N\u00e4chstes Lied 2/3: ")
    assert first["singer"] == "AB" and first["title_shown"] == first["current_title"] == "Mic Song A" and first["label"] == ""
    assert first["hint"] == [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]]
    second = out["result2"]
    assert second["items"] == ["back"] and second["singer"] == "C" and second["next"] is None and second["title_shown"] == "Mic Song B"
    assert second["skipped"] == [[songs[2], "missing"]]
    assert second["label"] == ("Skipped: C (file missing)\nThat was the last song of the evening" if en else
                               "\u00dcbersprungen: C (Datei fehlt)\nDas war das letzte Lied des Singabends")
    assert out["end"] == {"screen": "songs", "evening_active": False}
    # cancel on a result with an offer returns to the list as well
    assert out["result3"]["items"] == ["evening-next", "back"] and out["backed"] == {"screen": "songs", "evening_active": False}


@pytest.fixture(scope="module")
def fit(tmp_path_factory, library):
    tmp = tmp_path_factory.mktemp("evening-fit")
    root, wav = library
    root = shutil.copytree(root, tmp / "library")
    write_players(tmp, ["AB", "C"])
    return probe(tmp, root, wav, mode="fit")


def test_the_evening_fits_the_real_containers_at_both_window_sizes_and_locales(fit):
    rows = fit["panel"]
    assert {(r["locale"], r["res"]) for r in rows} == {(l, s) for l in ("de", "en") for s in ("1280x800", "1920x1080")}
    for r in rows:
        assert r["fits"] and r["min_font"] >= 22, r
        assert len(r["levels"]) == 4, r
        for level, v in r["levels"].items():
            assert v["title_fits"], (level, r)
            x0, y0, x1, y1 = v["rect"]
            assert x0 >= 0 and x1 <= r["view"][0] and y0 >= 0 and y1 <= r["view"][1], (level, r)
    results = fit["result"]
    assert {r["scenario"] for r in results} == {"offer", "end", "skipped_end"} and len(results) == 12
    for r in results:
        assert r["item_fits"] and r["item_font"] >= 22, r
        x0, y0, x1, y1 = r["label_rect"]
        ix0, iy0, ix1, iy1 = r["items_rect"]
        assert r["label_visible"] and r["label"], r
        hx0, hy0, hx1, hy1 = r["scores_rect"]
        assert y0 >= hy1 and x0 >= hx0 and x1 <= hx1, r  # under the highscores, in their column
        assert y1 <= r["hints_top"] and x1 <= r["view"][0] and y1 <= r["view"][1], r  # above the button hints, on screen
        assert ix1 <= r["view"][0] and iy1 <= r["view"][1] and not r["label_hit_items"], r
        assert r["label_font"] >= 22
        assert r["label_wraps"] == (2 if r["scenario"] == "skipped_end" else 1), r
    assert fit["narrow_fits"] is False, "the fit check must fail at a broken width"
