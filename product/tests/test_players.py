# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Player setup before the song selection and Open Mic (UID-S5, #588).

Headless runs of the real app with generated DS-SYN songs and performance; each test has its own
config directory. No corpus, media or real lyrics.
"""

import json
import subprocess

import pytest

from test_gameflow import make_library
from test_headless import PROJECT, built, godot, send, start  # noqa: F401  (built = fixture)
from test_highscores import finish, sing, state, turn_to
from test_songlist import open_songs, wait_ready, wait_screen

PROBE = PROJECT.parent / "tests" / "players_probe.gd"


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    return make_library(tmp_path_factory.mktemp("players-songs"))


def probe(tmp_path, library, *extra):
    root, wav = library
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROBE), "--",
         "--usn-audio=null", "--usn-skip-start", f"--usn-event-log={tmp_path / 'events.jsonl'}",
         f"--usn-config-dir={tmp_path / 'cfg'}", f"--usn-lib={root}", f"--usn-mic={wav}", *extra],
        capture_output=True, text=True, timeout=180,
    )
    line = next((x for x in r.stdout.splitlines() if x.startswith("PLAYERS ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    return json.loads(line[8:])


def stored(tmp_path):
    return json.loads((tmp_path / "cfg" / "players.json").read_text())


def write_players(tmp_path, names, mode="players"):
    colours = ["turquoise", "red", "yellow", "violet"]
    (tmp_path / "cfg").mkdir(exist_ok=True)
    players = [{"name": n, "colour": colours[i], "avatar": "cat"} for i, n in enumerate(names)]
    (tmp_path / "cfg" / "players.json").write_text(json.dumps({"version": 1, "mode": mode, "players": players}))


def test_two_players_take_turns_with_controller_input_only(tmp_path, library):
    out = probe(tmp_path, library)
    assert out["screen"] == "players" and out["start"]["mode"] == "players" and len(out["start"]["players"]) == 1
    want = [{"name": "AB", "colour": "violet", "avatar": "planet"}, {"name": "C", "colour": "yellow", "avatar": "moon"}]
    assert [{k: p[k] for k in ("name", "colour", "avatar")} for p in out["set"]["players"]] == want
    assert stored(tmp_path) == {"version": 1, "mode": "players", "players": want}
    assert out["panel"] == {"visible": True, "singer": "AB"} and out["changed"] == 1
    assert out["reopened"] == "players"
    assert out["reopened_difficulties"] == ["easy", "hard"]
    assert [s["difficulty"] for s in out["scores"]] == ["easy", "hard"]
    assert [[e["difficulty"] for e in top] for top in out["tops"]] == [["easy"], ["hard"]]
    assert out["turns"] == ["AB", "C"] and out["entering"] is False
    assert out["on_screen"] == {"play": "AB", "result": "AB"}
    assert [[e["name"] for e in top] for top in out["tops"]] == [["AB"], ["C"]]
    assert out["after_two"] == 0
    assert out["cancelled"] == ["songs", 0], "a cancelled song does not pass the turn"


def test_open_mic_with_controller_input_stores_open_mic(tmp_path, library):
    out = probe(tmp_path, library, "--usn-flow=open-mic")
    assert out["panel"] is False and out["entry"]["name"] == ""
    assert [e["name"] for e in out["top"]] == ["Open Mic"]
    assert stored(tmp_path)["mode"] == "open-mic"


def test_open_mic_name_entry_stores_the_typed_name_and_cancel_nothing(tmp_path, library):
    root, wav = library
    write_players(tmp_path, [""], mode="open-mic")
    flags = (f"--usn-song={root / 'A' / 'song.txt'}", f"--usn-mic={wav}")
    p, log = start(tmp_path, *flags)
    st = sing(p)
    assert st["highscores"]["entry"]["name"] == ""
    assert turn_to(p, "Z")["ok"] and turn_to(p, "done")["ok"]
    assert [e["name"] for e in state(p)["highscores"]["top"]] == ["Z"]
    assert send(p, cmd="abort")["ok"]
    st = sing(p)
    assert st["highscores"]["entry"] is not None
    assert send(p, cmd="abort")["ok"]  # cancel skips the entry
    assert [e["name"] for e in state(p)["highscores"]["top"]] == ["Z"]
    finish(p, log)


def test_an_unnamed_player_is_stored_by_number_in_the_ui_language(tmp_path, library):
    root, wav = library
    p, log = start(tmp_path, f"--usn-song={root / 'A' / 'song.txt'}", f"--usn-mic={wav}")
    st = sing(p)
    assert st["highscores"]["entry"] is None and st["highscores"]["top"][0]["name"] == "Spieler 1"
    finish(p, log)


def test_restart_restores_mode_and_players(tmp_path):
    p, _ = start(tmp_path)
    open_players = [{"cmd": "navigate", "dir": "down"}] * 2 + [{"cmd": "select"}]
    for c in open_players:
        assert send(p, **c)["ok"]
    for d in ("down", "down", "right", "right", "up", "right"):  # three players, then Open Mic
        assert send(p, cmd="navigate", dir=d)["ok"]
    before = state(p)["players"]
    assert before["mode"] == "open-mic"
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
    assert stored(tmp_path)["mode"] == "open-mic" and len(stored(tmp_path)["players"]) == 3
    p, _ = start(tmp_path)
    after = state(p)["players"]
    assert (after["mode"], after["players"]) == ("open-mic", before["players"])
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0


@pytest.mark.parametrize("damage", [
    b"{ not json",
    json.dumps({"version": 1, "mode": "players", "players": []}).encode(),
    json.dumps({"version": 1, "mode": "players", "players": [{"name": "", "colour": "red", "avatar": "cat"}] * 2}).encode(),
])
def test_a_damaged_players_file_gives_defaults_an_event_and_is_kept(tmp_path, damage):
    (tmp_path / "cfg").mkdir()
    (tmp_path / "cfg" / "players.json").write_bytes(damage)
    p, log = start(tmp_path)
    players = state(p)["players"]
    assert (players["mode"], players["players"]) == (
        "players", [{"name": "", "label": "Spieler 1", "colour": "turquoise", "avatar": "comet", "difficulty": "normal"}])
    for c in [{"cmd": "navigate", "dir": "down"}] * 2 + [{"cmd": "select"}]:
        assert send(p, **c)["ok"]
    assert send(p, cmd="navigate", dir="down")["ok"]  # mode row
    assert send(p, cmd="select")["ok"]  # a change is kept for the run only
    assert "prefs.players-damaged" in finish(p, log)
    assert (tmp_path / "cfg" / "players.json").read_bytes() == damage


def test_the_setup_is_on_every_way_to_the_songs_and_cancel_returns_to_the_menu(tmp_path, library):
    root, _ = library
    p, log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="players")["ok"] and state(p)["screen"] == "players"
    assert send(p, cmd="select")["ok"] and wait_screen(p, "songs")
    assert send(p, cmd="next-singer") == {"ok": False, "error": "no-other-singer"}
    assert send(p, cmd="players")["ok"] and send(p, cmd="abort")["ok"] and state(p)["screen"] == "menu"
    finish(p, log)


def test_setup_with_four_long_names_fits_the_real_containers(tmp_path, library):
    names = ["WWWWWWWWWWWW", "MMMMMMMMMMMM", "ÄÖÜ ÄÖÜ ÄÖÜ", "ANNA-LENA 12"]
    write_players(tmp_path, names)
    out = probe(tmp_path, library, "--usn-flow=fit")
    assert {(f["locale"], f["res"]) for f in out["fit"]} == {
        (loc, res) for loc in ("de", "en") for res in ("1280x800", "1920x1080")}
    for f in out["fit"]:
        assert f["fits"] and f["inside"] and f["min_font"] >= 28 and f["names"] == names, f
        assert f["width"] >= 1700, f  # laid out at the design width, no size override
    assert out["narrow_fits"] is False, "the fit check must fail at a broken width"
