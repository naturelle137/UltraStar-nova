# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Scoring rules v0: golden vectors, hand-derived anchors, determinism, KPI-10 (WP-M1-38)."""

import copy
import filecmp
import json
import sys

import pytest

from usn import conformance, scoring
from usn import scoring_suite as ss

CASES = sorted(d for d in ss.CASES_DIR.iterdir() if d.is_dir())
REFERENCE = [sys.executable, "-m", "usn.scoring"]


def _run(cid: str, voice: str | None = None) -> dict:
    d = ss.CASES_DIR / cid
    model = json.loads((d / "song.json").read_text())
    track = scoring.load_track(json.loads((d / "pitch-track.json").read_text()))
    return scoring.score(model, track, voice)


def test_reference_passes_golden_vectors():
    assert ss.run_scoring(REFERENCE) == {"ok": True, "cases": len(CASES), "failures": {}}


def test_vectors_in_sync_with_generator(tmp_path):
    ss.seed_cases(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == [c.name for c in CASES]
    for c in CASES:
        for f in c.iterdir():
            assert filecmp.cmp(f, tmp_path / c.name / f.name, shallow=False), f"{c.name}/{f.name}"


def test_vectors_cover_required_families():
    names = {c.name for c in CASES}
    for need in ("perfect", "silence", "detune-30", "shift-1", "golden-missed",
                 "all-freestyle", "flagged-segment"):  # fmt: skip
        assert need in names


def test_rule_version_on_every_output_and_no_per_song_params():
    for c in CASES:
        r = json.loads((c / "expected-score.json").read_text())
        assert r["rules"] == {"id": "usn.scoring-rules/0", "version": "0"}
        assert r["params"] == scoring.PARAMS


def test_spec_names_every_parameter():
    spec = (ss.SCORING_DIR / "SPEC.md").read_text()
    for name in scoring.PARAMS:
        assert name in spec or name in ("note_points", "line_bonus_points", "max_points")
    assert scoring.RULES_ID in spec


def test_hand_derived_anchors():
    assert _run("perfect")["total"] == 10000
    assert _run("octave-up")["total"] == _run("octave-down")["total"] == 10000
    assert _run("silence")["total"] == 0 == _run("detune-100")["total"]
    assert _run("low-confidence")["total"] == 0
    assert _run("confidence-at-threshold")["total"] == 10000
    # classic song: 24 normal ticks (weight 1) + 10 golden ticks (weight 2) = 44; freestyle excluded
    gm, nm = _run("golden-missed"), _run("normal-missed")
    assert (gm["earned_weight"], gm["max_weight"]) == (24, 44)
    assert (nm["earned_weight"], nm["max_weight"]) == (20, 44)
    assert (gm["note_points"], nm["note_points"]) == (4909, 4091)  # 9000*24/44, 9000*20/44
    assert gm["total"] != nm["total"]  # line bonus differs: lines weigh equally
    assert _run("freestyle-sung-off-pitch")["total"] == 10000
    assert _run("freestyle-sung-off-pitch")["unscored_notes"] == 1
    free = _run("all-freestyle")
    assert free["scorable"] is False and free["total"] == 0
    assert _run("rap-voiced")["total"] == 10000
    assert _run("rap-silent")["earned_weight"] == 4  # only the normal note (4 ticks of 4+4+8)
    assert _run("rap-silent")["max_weight"] == 16


def test_flagged_and_reduced_are_excluded_and_reported():
    r = _run("flagged-segment")
    assert r["excluded"] == {"notes": 4, "ticks": 16}
    assert {n["status"] for n in r["notes"]} == {"scored", "excluded", "unscored"}
    assert r["lines"][1]["max"] == 0 and r["lines"][1]["ratio"] is None


def test_timing_shift_is_monotone_on_vectors():
    t = [_run(f"shift-{k}")["total"] for k in (1, 2, 4)]
    assert 10000 > t[0] > t[1] > t[2] > 0


def test_deterministic():
    assert _run("detune-60") == _run("detune-60")


def test_voice_selection_and_errors():
    d = ss.CASES_DIR / "perfect"
    model = json.loads((d / "song.json").read_text())
    track = scoring.load_track(json.loads((d / "pitch-track.json").read_text()))
    duet = copy.deepcopy(model)
    v2 = copy.deepcopy(duet["voices"][0])
    v2["id"] = "P2"
    for line in v2["lines"]:
        for n in line["notes"]:
            n["pitch"] += 5  # voice 2 sings other pitches: perfect track misses them
    duet["voices"].append(v2)
    assert scoring.score(duet, track)["voice"] == "P1"
    assert scoring.score(duet, track, "P1")["total"] == 10000
    assert scoring.score(duet, track, "P2")["total"] == 0
    with pytest.raises(scoring.ScoreError):
        scoring.score(duet, track, "P3")
    for bad in ({}, {"schema": "x", "frames": []},
                {"schema": scoring.PITCH_TRACK_SCHEMA, "frames": [[1, None, 1], [0, None, 1]]},
                {"schema": scoring.PITCH_TRACK_SCHEMA, "frames": [[0, -5, 1]]},
                {"schema": scoring.PITCH_TRACK_SCHEMA, "frames": [[0, 440, 2]]}):  # fmt: skip
        with pytest.raises(scoring.ScoreError):
            scoring.load_track(bad)


def test_cli_exit_codes(tmp_path, capsys):
    c = ss.CASES_DIR / "perfect"
    args = ["batch", "--song", str(c / "song.json"), "--perf", str(c / "pitch-track.json")]
    assert scoring.main(args) == 0
    assert json.loads(capsys.readouterr().out)["total"] == 10000
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    assert scoring.main(["batch", "--song", args[2], "--perf", str(bad)]) == 1
    assert scoring.main(["batch", "--song", args[2], "--perf", str(tmp_path / "none.json")]) == 2


def test_cli_scores_classic_txt(tmp_path, capsys):
    txt = conformance.CASES_DIR / "duet" / "input.txt"
    track = tmp_path / "t.json"
    track.write_text(json.dumps({"schema": scoring.PITCH_TRACK_SCHEMA, "frames": [[0, None, 0]]}))
    assert scoring.main(["batch", "--song", str(txt), "--perf", str(track)]) == 0
    assert json.loads(capsys.readouterr().out)["total"] == 0


def test_runner_rejects_wrong_implementation(tmp_path):
    stub = tmp_path / "stub.py"
    stub.write_text("import json\nprint(json.dumps({'total': 1}))\n")
    report = ss.run_scoring([sys.executable, str(stub)])
    assert not report["ok"] and len(report["failures"]) == len(CASES)


# --- KPI-10 ------------------------------------------------------------------------------


def test_kpi10_f_check_all_families_monotone():
    report = ss.run_kpi10()
    assert report["ok"] and report["songs"] >= 10
    assert report["rules"]["version"] == "0"
    for fam in report["results"].values():
        assert fam["detune"]["monotone"] and fam["shift"]["monotone"]
        assert fam["silence"]["total"] <= 100


def test_kpi10_detects_non_monotone_scoring():
    songs = dict(list(ss.kpi10_songs().items())[:2])
    flat = ss.run_kpi10(songs, score_fn=lambda m, t: {"total": 5000})
    assert not flat["ok"]


# --- Rules v1 (ADR-0034) -------------------------------------------------------------------

CASES_V1 = sorted(d for d in ss.CASES_V1_DIR.iterdir() if d.is_dir())


def _v1(cid: str, rules: str = "1") -> dict:
    d = ss.CASES_V1_DIR / cid
    model = json.loads((d / "song.json").read_text())
    track = scoring.load_track(json.loads((d / "pitch-track.json").read_text()))
    return scoring.score(model, track, rules=rules)


def test_v1_reference_passes_golden_vectors():
    impl = [*REFERENCE, "--rules", "1"]
    want = {"ok": True, "cases": len(CASES_V1), "failures": {}}
    assert ss.run_scoring(impl, ss.CASES_V1_DIR) == want
    assert not ss.run_scoring(REFERENCE, ss.CASES_V1_DIR)["ok"]  # v0 is not conformant to v1


def test_v1_vectors_in_sync_with_generator(tmp_path):
    ss.seed_cases(tmp_path, "1")
    assert sorted(p.name for p in tmp_path.iterdir()) == [c.name for c in CASES_V1]
    for c in CASES_V1:
        for f in c.iterdir():
            assert filecmp.cmp(f, tmp_path / c.name / f.name, shallow=False), f"{c.name}/{f.name}"


def test_v1_stamp_and_params():
    spec = (ss.SCORING_DIR / "SPEC.md").read_text()
    r = _v1("perfect")
    assert r["rules"] == {"id": "usn.scoring-rules/1", "version": "1"}
    assert r["params"] == {**scoring.PARAMS, "timing_tolerance_s": 0.04, "timing_step_s": 0.01}
    assert r["rules"]["id"] in spec and "timing_tolerance_s" in spec and "timing_step_s" in spec
    with pytest.raises(scoring.ScoreError):
        _v1("perfect", rules="2")


def test_v1_hand_derived_anchors():
    # 300 BPM: 50 ms beats, tick centres 25, 75, ... ms into a note
    assert _v1("late-40")["total"] == _v1("early-40")["total"] == 10000
    assert _v1("late-40", "0")["total"] == 7726
    # 80 ms late: 40 ms remain, each note loses its first tick: 34 of 44 weighted ticks,
    # round(9000*34/44) + round(1000*(12/16 + 9/12 + 13/16)/3) = 6955 + 771
    assert _v1("late-80")["total"] == 7726
    assert _v1("late-80")["earned_weight"] == 34
    # a note sung 60 ms short at both ends gains nothing (one offset per note, no widening)
    assert _v1("clipped-60")["total"] == _v1("clipped-60", "0")["total"] == 5451
    # notes alternately 40 ms late and early: one offset for the whole song could not do this
    assert _v1("jitter-40")["total"] == 9774 > _v1("jitter-40", "0")["total"] == 7500


def test_v1_never_scores_below_v0_and_keeps_exclusions():
    for c in CASES_V1:
        old, new = _v1(c.name, "0"), _v1(c.name)
        assert new["total"] >= old["total"]
        assert (new["excluded"], new["max_weight"]) == (old["excluded"], old["max_weight"])
    assert _v1("silence")["total"] == 0


def test_v1_kpi10_f_check():
    report = ss.run_kpi10(rules="1")
    assert report["ok"] and report["songs"] >= 10 and report["rules"]["version"] == "1"
    for fam in report["results"].values():
        assert fam["detune"]["monotone"] and fam["shift"]["monotone"]
        assert fam["silence"]["total"] == 0
