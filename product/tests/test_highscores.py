# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Persistent highscores with name entry on the result screen (ML-C3, DR-SUB09, UID-S4).

Headless runs of the real app with a generated DS-SYN song and performance as the microphone;
each test has its own config directory. No corpus, media or real lyrics.
"""

import hashlib
import json
import subprocess
import time

import pytest
from usn import eventlog, fixtures

from test_headless import MIC_SONG, PROJECT, godot, open_mic, send, start

PROBE = PROJECT.parent / "tests" / "pad_probe.gd"


@pytest.fixture(scope="module")
def song(tmp_path_factory):
    d = tmp_path_factory.mktemp("hs-song")
    fixtures.write_audio_set(d)
    txt = d / "mic-song.txt"
    txt.write_text(MIC_SONG)
    model = fixtures.load_model(txt)
    wav = lambda kind: fixtures.write_synth(d, "mic", model, kind, None, timbre="pure", vibrato_cents=0.0)["wav"]
    return {"txt": txt, "perfect": wav("perfect"), "silence": wav("silence")}


def flags(song, mic="perfect"):
    return (f"--usn-song={song['txt']}", f"--usn-mic={song[mic]}")


def state(p):
    return send(p, cmd="state")["state"]


def sing(p):
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    deadline = time.time() + 60
    while (st := state(p))["screen"] != "result":
        assert time.time() < deadline, "song did not end"
        time.sleep(0.25)
    return st


def turn_to(p, choice):
    """Turn the character wheel with up/down until `choice` is selected, then confirm."""
    for _ in range(60):
        if state(p)["highscores"]["entry"]["choice"] == choice:
            return send(p, cmd="select")
        assert send(p, cmd="navigate", dir="down")["ok"]
    raise AssertionError(choice)


def finish(p, log):
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
    assert "ERROR" not in p.stderr.read()
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    return [e["state"] for e in events if e["kind"] == "readiness"]


def run(tmp_path, *extra):
    (tmp_path / "events.jsonl").unlink(missing_ok=True)  # one event log per run
    open_mic(tmp_path)  # the name entry belongs to Open Mic (test_players.py: the players' names)
    return start(tmp_path, *extra)


def test_sung_song_adds_an_entry_that_survives_a_restart(tmp_path, song):
    p, log = run(tmp_path, *flags(song))
    assert state(p)["highscores"] == {"status": "ok", "rule": "1", "contour": False, "notice": None, "top": [], "older": [], "entry": None}
    st = sing(p)
    points = st["score"]["points"]
    entry = st["highscores"]["entry"]
    assert points > 0 and (entry["rank"], entry["points"], entry["name"]) == (1, points, "")
    assert st["focus"] is None, "no menu item while the name is entered"
    assert turn_to(p, "N")["ok"] and turn_to(p, "O")["ok"] and turn_to(p, "done")["ok"]
    st = state(p)
    assert st["highscores"]["entry"] is None and st["focus"] == "back"
    assert st["highscores"]["top"] == [{"rank": 1, "name": "NO", "points": points, "new": True, "difficulty": "normal"}]
    finish(p, log)

    p, log = run(tmp_path, *flags(song))  # restart
    assert state(p)["highscores"]["top"] == [{"rank": 1, "name": "NO", "points": points, "new": False, "difficulty": "normal"}]
    st = sing(p)  # same performance again: ranked behind the earlier equal score
    assert st["highscores"]["entry"]["rank"] == 2
    assert send(p, cmd="abort")["ok"]  # skip the entry, stay on the result
    st = state(p)
    assert st["screen"] == "result" and st["highscores"]["entry"] is None
    assert len(st["highscores"]["top"]) == 1
    assert send(p, cmd="abort")["ok"] and state(p)["screen"] == "menu"
    finish(p, log)
    stored = json.loads((tmp_path / "cfg" / "highscores.json").read_text())
    assert stored["schema"] == "usn.highscores/1" and len(stored["entries"]) == 1
    assert stored["entries"][0]["rule_version"] == "1"


def test_naive_0_entries_are_not_listed_and_not_lost(tmp_path, song):
    """A store written by the former product rule `naive-0` stays; its entries never rank
    against rules v0 scores."""
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    old = {
        "performance_id": "old-1",
        "song_hash": hashlib.sha256(song["txt"].read_bytes()).hexdigest(),
        "player": "OLD",
        "score": 10000,
        "rule_version": "naive-0",
        "excluded_share": 0,
        "timestamp": 1,
    }
    (cfg / "highscores.json").write_text(json.dumps({"schema": "usn.highscores/0", "entries": [old]}))
    p, log = run(tmp_path, *flags(song))
    assert state(p)["highscores"]["top"] == []
    st = sing(p)
    assert st["highscores"]["notice"] is None and st["highscores"]["entry"]["rank"] == 1
    assert turn_to(p, "A")["ok"] and turn_to(p, "done")["ok"]
    assert [e["name"] for e in state(p)["highscores"]["top"]] == ["A"]
    finish(p, log)
    stored = json.loads((cfg / "highscores.json").read_text())["entries"]
    assert all(len(e.pop("seal")) == 64 for e in stored)  # sealed once on load (PFS-31)
    assert old in stored and [e["rule_version"] for e in stored] == ["naive-0", "1"]


def test_stored_v0_scores_stay_listed_under_their_version(tmp_path, song):
    """Rules v0 entries are kept and shown labelled; they never rank with a version 1 score."""
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    old = {
        "performance_id": "v0-1",
        "song_hash": hashlib.sha256(song["txt"].read_bytes()).hexdigest(),
        "player": "OLD",
        "score": 10000,
        "rule_version": "0",
        "excluded_share": 0,
        "timestamp": 1,
    }
    (cfg / "highscores.json").write_text(json.dumps({"schema": "usn.highscores/0", "entries": [old]}))
    p, log = run(tmp_path, *flags(song))
    hs = state(p)["highscores"]
    assert hs["rule"] == "1" and hs["top"] == []
    assert hs["older"] == [{"rule": "0", "top": [{"rank": 1, "name": "OLD", "points": 10000, "new": False, "difficulty": None}]}]
    st = sing(p)
    assert st["highscores"]["entry"]["rank"] == 1, "a version 1 score ranks only against version 1"
    assert turn_to(p, "A")["ok"] and turn_to(p, "done")["ok"]
    hs = state(p)["highscores"]
    assert [e["name"] for e in hs["top"]] == ["A"] and hs["older"][0]["top"][0]["name"] == "OLD"
    finish(p, log)
    stored = json.loads((cfg / "highscores.json").read_text())["entries"]
    assert all(len(e.pop("seal")) == 64 for e in stored)
    assert old in stored and [e["rule_version"] for e in stored] == ["0", "1"]


def test_nothing_sung_asks_for_no_name_and_writes_nothing(tmp_path, song):
    p, log = run(tmp_path, *flags(song, "silence"))
    st = sing(p)
    assert st["score"]["points"] == 0 and st["highscores"]["entry"] is None and st["focus"] == "back"
    finish(p, log)
    assert not (tmp_path / "cfg" / "highscores.json").exists()


def test_corrupt_store_is_reported_kept_aside_and_replaced(tmp_path, song):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "highscores.json").write_bytes(b"\xff{ not json")
    p, log = run(tmp_path, *flags(song))
    st = state(p)
    assert st["highscores"]["notice"] == "replaced" and st["highscores"]["status"] == "ok"
    sing(p)
    assert turn_to(p, "A")["ok"] and turn_to(p, "done")["ok"]
    assert "highscores.replaced" in finish(p, log)
    assert (cfg / "highscores.json.damaged").read_bytes() == b"\xff{ not json"
    assert json.loads((cfg / "highscores.json").read_text())["entries"][0]["player"] == "A"


def test_name_entry_works_with_controller_input_only(tmp_path, song):
    open_mic(tmp_path)
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROBE), "--",
         "--usn-audio=null", "--usn-skip-start", f"--usn-event-log={tmp_path / 'events.jsonl'}",
         f"--usn-config-dir={tmp_path / 'cfg'}", *flags(song)],
        capture_output=True, text=True, timeout=120,
    )
    line = next((x for x in r.stdout.splitlines() if x.startswith("PAD ")), None)
    assert line, r.stdout + r.stderr
    out = json.loads(line[4:])
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    assert out["sung"] and out["opened"]["entry"]["name"] == ""
    assert out["after_stick"] == "B", "a held stick turns the wheel once"
    assert (out["before_done"]["name"], out["before_done"]["choice"]) == ("ABC", "done")
    assert out["stored"]["entry"] is None
    assert [(e["name"], e["new"]) for e in out["stored"]["top"]] == [("ABC", True)]
    assert out["left"] == "menu"
