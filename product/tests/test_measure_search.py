# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers of the search measurement harness (measure_search.py, WP-M2-18) against the
headless product on small synthetic libraries. No corpus, media or real lyrics; no timing is judged.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from usn import libscale

import measure_search
from corpus_smoke import Dead
from measure_search import Session, bg, igpu_renderer, presentations, rcsim_record, repetition
from test_headless import built, send, start  # noqa: F401  (built: fixture, the extension is built)
from test_songlist import open_songs, quit_clean, songs, wait_ready

HARNESS = Path(__file__).resolve().parent / "measure_search.py"


def harness(work, *args):
    env = os.environ | {"USN_WORK_DIR": str(work)}
    p = subprocess.run([sys.executable, "-I", str(HARNESS), "--run-id", "t", "--set", "40", *args],
                       env=env, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout)


def test_every_query_is_judged_and_the_fuzzy_class_is_kept_apart(tmp_path):
    out = harness(tmp_path, "--phase", "kpi06", "--per-class", "3")["kpi06"]
    assert out["listed"] == out["entries"] == 40 and out["green"]
    assert set(out["classes"]) == set(libscale.CLASSES)
    for name, c in out["classes"].items():
        assert c["n"] == c["pass"] == 3 and c["judged"] == (name != "fuzzy"), (name, c)
    # WP-M5-04: every grouping lists every song once in the order of the group operation, the jump visits
    # every group, the artist filter equals its oracle alone, with a query and with a facet
    assert set(out["organise"]) == {f"{k}-{by}" for k in ("group", "group-jump") for by in ("artist", "genre", "language", "decade")} | {
        "artist-filter artist", "artist-filter artist+query", "artist-filter artist+genre"}
    for name, c in out["organise"].items():
        assert c["n"] == c["pass"] >= 1, (name, c)


def test_inputs_imports_and_added_files_reach_the_response_report(tmp_path):
    out = harness(tmp_path, "--phase", "kpi04", "--display", "headless", "--per-class", "3", "--reps", "2",
                  "--samples", "20", "--files", "3", "--watch", "30", "--wait-quiet", "0", "--quiet-window", "0.2")
    for run in out["runs"]:
        r = run["response"]
        assert run["size"] == 40 and run["exit_code"] == 0
        assert r["SRCH"]["n"] >= 20 and r["NAV"]["n"] == 20
        assert r["LIST"]["n"] == 2  # the watched file is no sample
        assert [i["songs"] for i in r["IMP"]["runs"]] == [40]
        watch = run["list_watch"]  # the product rescans every 5 s by itself: well inside the window
        assert watch["listed_without_rescan"] and 0 <= watch["listed_after_s"] < watch["seconds"] == 30.0
    pooled = out["pooled"]["40"]
    assert pooled["NAV"]["n"] == 40 and pooled["LIST"]["n"] == 4 and len(pooled["IMP"]["runs"]) == 2


def test_lists_loaded_collection_switches_are_timed_and_the_lists_survive_the_rescans(tmp_path):
    """WP-M5-09: 6 stored lists (3 collections); NAV holds collection switches beside group and filter
    changes, each reported on its own, and the lists are all there afterwards."""
    out = harness(tmp_path, "--phase", "kpi04", "--display", "headless", "--per-class", "3", "--reps", "1",
                  "--samples", "40", "--files", "0", "--lists", "6", "--wait-quiet", "0", "--quiet-window", "0.2")
    run = out["runs"][0]
    assert out["lists"] == 6 and run["lists_kept"] == {"lists": 6, "expected": 6, "first_collection_songs": 10, "ok": True}
    ops = run["nav_ops_ms"]
    assert set(ops) == {"collection", "filter", "group", "move"} and ops["collection"]["n"] == 8  # i % 10 in (2, 3), 40 inputs
    assert measure_search.collection_ids(6) == ["L0001", "L0003", "L0005"]


def test_kpi05_reads_lists_and_classes_without_values():
    assert measure_search.items(" a, b ,,c ") == ["a", "b", "c"] and measure_search.items(None) == []
    assert measure_search.miss_class("Pop", {"Pop"}) is None
    assert measure_search.miss_class("Pop", {"pop"}) == "case-or-diacritics"
    assert measure_search.miss_class("Pop", set()) == "absent"
    assert measure_search.miss_class("Pop", {"Rock"}) == "other"


class Rescanning:
    """A product whose rescan ends 3 commands after it was asked for (the real one takes under a
    frame on a library small enough for a test, so no input would fall into it)."""

    def __init__(self):
        self.t, self.sent, self.end, self.focus, self.log = 0, (0, 0), 0, 0, []

    def ok(self, **cmd):
        self.t += 10
        self.sent = (self.t, self.t + 1)
        if cmd["cmd"] == "rescan":
            self.end = self.t + 35
        else:
            self.log.append(cmd.get("op") or cmd["dir"])
            self.focus += {"down": 1, "up": -1}.get(cmd.get("dir"), 0)
            assert self.focus >= 0  # a move against the end of the list would draw nothing

    def state(self):
        return {"songs": {"focus": self.focus}}

    def wait_event(self, state, after_ms):
        return {"t_ms": self.end}


def test_bg_types_and_moves_until_enough_inputs_fell_into_rescans(monkeypatch, tmp_path):
    app = Rescanning()
    song = tmp_path / "song.txt"
    song.touch()
    os.utime(song, (0, 0))
    monkeypatch.setattr(measure_search, "now_ms", lambda: app.t)  # the fake's clock
    s = Session(app, 1)
    intervals = bg(s, 40, 7, touch=(song,))
    assert song.stat().st_mtime > 0  # a touched song is read again by the rescan
    assert [i[0] for i in intervals] == ["bg0", "bg1", "bg2"]  # 3 of the 4 inputs of a round are inside
    assert all(start < end and size == 40 for _, start, end, size in intervals)
    assert app.log[:4] == ["type", "erase", "down", "up"]
    assert [c["kind"] for c in s.commands[:4]] == ["SRCH", "SRCH", "NAV", "NAV"]


def test_a_command_without_exactly_one_presentation_fails_the_run():
    command = {"id": "c0", "sent_ms": 100, "reply_ms": 120}
    shown = {"kind": "ui_presented", "t_ms": 130, "input_t_ms": 110}
    assert presentations([shown], [command])[0]["shown_ms"] == 130
    with pytest.raises(ValueError):
        presentations([], [command])  # a window that does not draw
    with pytest.raises(ValueError):
        presentations([shown, {**shown, "input_t_ms": 115}], [command])  # a real key press in between


def test_a_title_prefix_match_stays_in_the_top_ten_beside_a_prolific_artist(tmp_path):
    root = tmp_path / "songs"
    names = [("Fjord", f"Lantern {i:02d}") for i in range(12)] + [("Willow", "Fjordland")]
    for i, (artist, title) in enumerate(names):
        e = {"id": f"S{i:02d}", "artist": artist, "title": title, "genre": "Pop", "language": "English", "year": 2000}
        (root / e["id"]).mkdir(parents=True)
        (root / e["id"] / "song.txt").write_bytes(libscale._txt(e, 7))
        (root / e["id"] / "song.wav").write_bytes(b"RIFF")
    p, _ = start(tmp_path)
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="search", query="Fjord")["ok"]
    shown = [r["path"] for r in songs(p)["rows"]]
    quit_clean(p)
    assert "S12" in shown, shown


def test_only_valid_runs_count_and_a_repeated_call_keeps_them(tmp_path):
    runs = iter([{"quiet": False, "rcsim": 1}, {"quiet": True, "rcsim": 2}])
    cache = tmp_path / "r1.json"
    result, discarded = repetition(lambda: next(runs), cache, "abc", 2)
    assert result["rcsim"] == 2 and [d["rcsim"] for d in discarded] == [1]
    assert repetition(lambda: pytest.fail("measured again"), cache, "abc", 2) == (result, discarded)
    other = repetition(lambda: {"quiet": True, "rcsim": 3}, cache, "def", 2)[0]
    assert other["rcsim"] == 3  # a result of another commit is not kept
    with pytest.raises(Dead):
        repetition(lambda: {"quiet": False, "rcsim": 4}, tmp_path / "r2.json", "abc", 2)


def test_a_drawing_run_counts_only_on_the_igpu():
    intel = "OpenGL API 4.6 - Compatibility - Using Device: Intel - Mesa Intel(R) UHD Graphics 630"
    assert igpu_renderer(["Godot Engine v4.7.2", intel, "other"]) == ["Godot Engine v4.7.2", intel]
    for banner in ([], [intel.replace("Intel", "AMD")]):
        with pytest.raises(Dead):
            igpu_renderer(banner)


def test_the_run_record_is_read_after_the_product_output():
    rec = {"ok": True, "run_id": "r", "profile": "p", "lc": "LC-U", "valid": True, "violations": [],
           "hygiene": {"host_nonscope_pct": 1.0, "group_nonscope_pct": 2.0}, "ballast_ok": True, "scope": {}}
    out = rcsim_record('{"ok": true}\n' + json.dumps(rec) + "\n")
    assert out["run_id"] == "r" and out["valid"] and out["violations"] == 0
    with pytest.raises(Dead):
        rcsim_record('{"ok": true}\n')
