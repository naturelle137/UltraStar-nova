# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from usn import combcmp, pipeline

COMBOS = {f"{i}+{p}" for i in combcmp.INPUTS for p in combcmp.PLACEMENTS}


@pytest.fixture(scope="module")
def work(tmp_path_factory):
    return tmp_path_factory.mktemp("combcmp-work")


@pytest.fixture(scope="module")
def report(work):
    mp = pytest.MonkeyPatch()
    mp.setenv("USN_WORK_DIR", str(work))
    try:
        yield combcmp.compare(seed=1, count=2)
    finally:
        mp.undo()


def test_every_combination_per_song_and_marked_synthetic(report):
    assert report["synthetic"] and report["diagnostic_only"]
    assert report["winner"] is None and report["margin_verdict"] is None
    assert report["seed"] == 1 and report["bootstrap"]["seed"] == 1
    got = {(r["song"], f"{r['input']}+{r['placement']}") for r in report["rows"]}
    assert got == {(s, c) for s in ("synth-0", "synth-1") for c in COMBOS}
    assert set(report["aggregate"]) == COMBOS


def test_failed_combinations_stay_in_table_with_stage_and_reason(report):
    failed = [r for r in report["rows"] if r["status"] == "failed"]
    assert failed and all(r["stage"] and r["reason"] for r in failed)
    ok = [r for r in report["rows"] if r["status"] == "ok"]
    assert all(r["stage"] is None and r["reason"] is None and r["k6s_ratio"] > 0 for r in ok)
    assert all(r["k6s_ratio"] == 0.0 for r in failed)
    agg = report["aggregate"]["centre+lyricline"]
    assert (agg["songs"], agg["ok"], agg["failed"]) == (2, 0, 2)
    # the click track leaks into the centre input and adds notes between the lines
    assert agg["failures"] == {"lyricline: line_count_mismatch": 2}
    assert report["aggregate"]["centre+align"]["failures"] == {"lyricline: incomplete_placement": 2}
    assert report["aggregate"]["mask+align"]["failed"] == 0


def test_failures_count_in_the_denominator(report):
    rows = [r for r in report["rows"] if (r["input"], r["placement"]) == ("centre", "align")]
    macro = report["aggregate"]["centre+align"]["macro"]["k4_syllable_share"]
    assert macro["n"] == 2
    assert macro["mean"] == pytest.approx(sum(r["k4_syllable_share"] for r in rows) / 2)
    sp = report["aggregate"]["centre+align"]["sp_k6_s"]
    assert sp["n"] == 2 and sp["median"] == pytest.approx(0.0)


def test_metrics_reach_the_table(report):
    row = next(r for r in report["rows"] if (r["song"], r["input"]) == ("synth-0", "mask"))
    assert row["status"] == "ok"
    assert row["k2_match"] > 0.9 and row["k3_onset_f"] == 1.0
    assert row["k4_syllable_share"] == 1.0 and row["k4_line_share"] == 1.0
    assert row["k6s_ratio"] == pytest.approx(1.0)


def test_paired_differences_without_verdict(report):
    assert len(report["contrasts"]) == 9
    c = next(
        c
        for c in report["contrasts"]
        if (c["first"], c["second"]) == ("centre+lyricline", "mask+lyricline")
    )
    d = c["difference"]["k6s_ratio"]
    assert d["n"] == 2 and d["mean"] == pytest.approx(1.0)
    assert d["lower"] <= d["mean"] <= d["upper"]
    assert "pass" not in json.dumps(report["contrasts"])


def test_deterministic(report, work, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    assert combcmp.compare(seed=1, count=2) == report


def test_stage_failure_is_data(tmp_path):
    got = combcmp._run(pipeline.BeatGridStage(), tmp_path / "missing.wav", {}, {})
    assert got == (None, ("beatgrid", "unreadable_input"))


def test_cli_boundaries(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("USN_WORK_DIR", raising=False)
    assert combcmp.main([]) == 2
    work = tmp_path / "work"
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    capsys.readouterr()
    assert combcmp.main(["--out", str(tmp_path / "elsewhere.json")]) == 1
    assert "output_outside_work" in capsys.readouterr().out
    assert combcmp.main(["--songs", "0"]) == 1
    monkeypatch.setattr(combcmp, "compare", lambda seed, count: {"seed": seed, "songs": count})
    out = work / "r" / "report.json"
    assert combcmp.main(["--seed", "7", "--songs", "2", "--out", str(out)]) == 0
    assert json.loads(out.read_text()) == {"seed": 7, "songs": 2}
