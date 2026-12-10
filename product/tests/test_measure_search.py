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

from corpus_smoke import Dead
from measure_search import igpu_renderer, presentations, rcsim_record, repetition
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


def test_inputs_imports_and_added_files_reach_the_response_report(tmp_path):
    out = harness(tmp_path, "--phase", "kpi04", "--display", "headless", "--per-class", "3", "--reps", "2",
                  "--samples", "20", "--bg-samples", "4", "--scan-delay-ms", "500", "--files", "3", "--watch", "1", "--wait-quiet", "0", "--quiet-window", "0.2")
    for run in out["runs"]:
        r = run["response"]
        assert run["size"] == 40 and run["exit_code"] == 0
        assert r["SRCH"]["n"] >= 20 and r["NAV"]["n"] == 20
        assert r["BG.SRCH"]["n"] >= 4 and r["BG.NAV"]["n"] >= 4 and r["bg_rescan_s"]
        assert r["LIST"]["n"] == 2  # the watched file is no sample
        assert [i["songs"] for i in r["IMP"]["runs"]] == [40]
        assert run["list_watch"]["seconds"] == 1.0  # whether the automatic scan fell into it is chance
    pooled = out["pooled"]["40"]
    assert pooled["BG.NAV"]["n"] >= 8
    assert pooled["NAV"]["n"] == 40 and pooled["LIST"]["n"] == 4 and len(pooled["IMP"]["runs"]) == 2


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
