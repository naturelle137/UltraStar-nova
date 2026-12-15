# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Contour mode of rules v1 (`:auto`, SP-F5, ADR-0034): golden vectors, hand-derived anchors,
KPI-10, and that a notes-mode result stays byte for byte what it was (WP-M4-06)."""

import filecmp
import json
import sys

import pytest

from usn import scoring
from usn import scoring_suite as ss

CASES = sorted(d for d in ss.CASES_CONTOUR_DIR.iterdir() if d.is_dir())
REFERENCE = [sys.executable, "-m", "usn.scoring", "--rules", "1"]


def _run(cid: str) -> dict:
    d = ss.CASES_CONTOUR_DIR / cid
    return scoring.score(
        json.loads((d / "song.json").read_text()),
        scoring.load_track(json.loads((d / "pitch-track.json").read_text())),
        rules="1",
        contour=scoring.load_track(
            json.loads((d / "contour.json").read_text()), scoring.CONTOUR_SCHEMA
        ),
    )


def test_reference_passes_the_contour_vectors():
    report = ss.run_scoring(REFERENCE, ss.CASES_CONTOUR_DIR)
    assert report == {"ok": True, "cases": len(CASES), "failures": {}}


def test_vectors_in_sync_with_generator(tmp_path):
    ss.seed_contour_cases(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == [c.name for c in CASES]
    for c in CASES:
        for f in c.iterdir():
            assert filecmp.cmp(f, tmp_path / c.name / f.name, shallow=False), f"{c.name}/{f.name}"


def test_every_result_carries_mode_and_rule_version():
    for c in CASES:
        r = json.loads((c / "expected-score.json").read_text())
        assert r["mode"] == "contour"
        assert r["rules"] == {"id": "usn.scoring-rules/1", "version": "1"}
        assert "unvoiced_reference_ticks" in r["contour"]


def test_hand_derived_anchors():
    assert _run("perfect")["total"] == 10000
    assert _run("silence")["total"] == 0
    assert _run("octave-up")["total"] == _run("octave-down")["total"] == 10000
    # the contour, not the note pitch, is the target: five semitones off the notes, on the contour
    assert _run("contour-followed")["total"] == 10000
    assert _run("notes-sung-against-contour")["total"] == 0
    # the same timing and detune numbers as rules v1 in notes mode (ADR-0034 golden table)
    assert [_run(f"shift-{k}")["total"] for k in (1, 2, 4)] == [7726, 5451, 1366]
    assert [_run(f"detune-{k}")["total"] for k in (30, 60, 100)] == [8170, 2761, 0]
    assert _run("late-40")["total"] == 10000


def test_unvoiced_reference_ticks_leave_the_maximum_and_are_reported():
    gap, full = _run("reference-gap"), _run("perfect")
    assert gap["contour"]["unvoiced_reference_ticks"] == 8
    assert gap["max_weight"] == full["max_weight"] - 8
    assert gap["excluded"] == {"notes": 2, "ticks": 0}  # exclusion by flags is a separate count
    assert gap["total"] == 10000
    assert _run("reference-gap-silent")["total"] == 10000  # silent where nothing is expected
    assert _run("reference-gap-sung-wrong")["total"] == 0  # the rest still counts
    none = _run("reference-unvoiced")  # the whole reference below the confidence cut
    assert (none["scorable"], none["total"], none["max_weight"]) == (False, 0, 0)


def test_flags_and_segments_stay_excluded_and_reported():
    r = _run("flagged-segment")
    v1 = json.loads((ss.CASES_V1_DIR / "flagged-segment" / "expected-score.json").read_text())
    assert (r["total"], r["excluded"]) == (v1["total"], v1["excluded"]) == (5643, r["excluded"])
    assert r["excluded"]["notes"] == 4 and r["excluded"]["ticks"] == 16


def test_rap_needs_voicing_only_and_no_reference_pitch():
    assert _run("rap-voiced")["total"] == 10000


def test_notes_mode_result_has_no_contour_keys():
    d = ss.CASES_V1_DIR / "perfect"
    model = json.loads((d / "song.json").read_text())
    track = scoring.load_track(json.loads((d / "pitch-track.json").read_text()))
    out = scoring.score(model, track, rules="1")
    assert "mode" not in out and "contour" not in out
    assert out == json.loads((d / "expected-score.json").read_text())


def test_kpi10_in_contour_mode_is_strictly_monotone_with_silence_zero():
    report = ss.run_kpi10(rules="1", mode="contour")
    assert report["ok"] and report["mode"] == "contour" and report["songs"] >= 10
    for fam in report["results"].values():
        assert fam["detune"]["monotone"] and fam["shift"]["monotone"]
        assert fam["silence"]["total"] == 0


def test_contour_needs_the_contour_schema():
    d = ss.CASES_CONTOUR_DIR / "perfect"
    raw = json.loads((d / "pitch-track.json").read_text())
    with pytest.raises(scoring.ScoreError):
        scoring.load_track(raw, scoring.CONTOUR_SCHEMA)
    with pytest.raises(scoring.ScoreError):
        scoring.load_track(json.loads((d / "contour.json").read_text()))


def test_cli_mode_contour_needs_contour_and_back(capsys):
    d = ss.CASES_CONTOUR_DIR / "perfect"
    base = ["--rules", "1", "batch", "--song", str(d / "song.json")]
    base += ["--perf", str(d / "pitch-track.json")]
    assert scoring.main([*base, "--mode", "contour"]) == 1
    assert scoring.main([*base, "--contour", str(d / "contour.json")]) == 1
    capsys.readouterr()
    assert scoring.main([*base, "--mode", "contour", "--contour", str(d / "contour.json")]) == 0
    assert json.loads(capsys.readouterr().out)["total"] == 10000
