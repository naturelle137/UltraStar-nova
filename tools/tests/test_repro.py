# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""TL-K6 reproducibility: known answers, sufficiency, mixed rules, sigma_take, DS-SYN replay."""

import copy
import json

import pytest

from usn import repro, scoring
from usn import scoring_suite as ss


def _res(total, version="0", mx=10000):
    return {
        "total": total,
        "max_total": mx,
        "rules": {"id": "usn.scoring-rules/0", "version": version},
    }


def _doc(spreads, n_songs=5, replays=10, sub="D", **kw):
    """One recording per entry of `spreads`: replays alternate 9000 and 9000 + spread (points)."""
    recs = [
        {
            "id": f"r{i}",
            "song": f"s{i % n_songs}",
            "scores": [_res(9000 + (j % 2) * sp) for j in range(replays)],
        }  # fmt: skip
        for i, sp in enumerate(spreads)
    ]
    return {"schema": repro.SCHEMA, "sub": sub, "recordings": recs, **kw}


def test_identical_replays_range_zero():
    r = repro.analyse(_doc([0] * 10))
    assert r["max_range_pct"] == 0 and r["median_sd_pct"] == 0 and r["identical"]
    assert r["F"]["verdict"] == r["Q"]["verdict"] == "pass"
    assert r["sub"] == "TL-K6.D" and r["rules"]["version"] == "0"


def test_limits_inclusive():
    # 200 points = exactly 2 %, 100 points = exactly 1 % of 10000
    assert repro.analyse(_doc([200] * 10))["F"]["verdict"] == "pass"
    assert repro.analyse(_doc([201] * 10))["F"]["verdict"] == "fail"
    assert repro.analyse(_doc([100] * 10))["Q"]["verdict"] == "pass"
    assert repro.analyse(_doc([101] * 10))["Q"]["verdict"] == "fail"


def test_outlier_recording_decides_headline():
    r = repro.analyse(_doc([0] * 9 + [150]))
    assert r["max_range_pct"] == 1.5
    assert r["median_sd_pct"] == 0
    assert (r["F"]["verdict"], r["Q"]["verdict"]) == ("pass", "fail")


def test_mixed_rule_versions_rejected():
    d = _doc([0] * 10)
    d["recordings"][3]["scores"][0] = _res(9000, version="1")
    with pytest.raises(repro.ReproError, match="mixed rule versions"):
        repro.analyse(d)


@pytest.mark.parametrize(
    "kw",
    [
        {"spreads": [0] * 9},
        {"spreads": [0] * 10, "n_songs": 4},
        {"spreads": [0] * 10, "replays": 9},
    ],
)
def test_insufficient_gives_no_pass(kw):
    r = repro.analyse(_doc(kw.pop("spreads"), **kw))
    assert not r["sufficient"] and r["insufficient_reasons"]
    assert r["F"]["verdict"] == r["Q"]["verdict"] == "insufficient"


def test_sigma_take_refinement():
    d = _doc([100] * 10)  # sample SD of 10 alternating values, 1 point apart: 0.5 % x sqrt(10/9)
    sd = repro.analyse(d)["median_sd_pct"]
    off = repro.analyse(d)["Q"]
    assert off["refined"] == "not_evaluated" and off["verdict"] == "pass"
    ok = repro.analyse(d, sigma_take=sd / 0.25 * 1.001)["Q"]
    assert ok["refined"] == "pass" and ok["verdict"] == "pass"
    bad = repro.analyse(d, sigma_take=sd / 0.25 * 0.999)["Q"]
    assert bad["refined"] == "fail" and bad["verdict"] == "fail"
    assert (
        repro.analyse({**d, "sigma_take": sd / 0.25})["Q"]["refined"] == "pass"
    )  # exactly at limit


def test_sigma_take_never_passes_when_insufficient():
    q = repro.analyse(_doc([0] * 3), sigma_take=5)["Q"]
    assert q["verdict"] == "insufficient" and q["refined"] == "insufficient"


def test_bad_input():
    for bad in ({}, {"schema": "x", "sub": "D", "recordings": []}):
        with pytest.raises(repro.ReproError):
            repro.analyse(bad)
    d = _doc([0] * 10)
    d["sub"] = "X"
    with pytest.raises(repro.ReproError):
        repro.analyse(d)
    d = _doc([0] * 10)
    d["recordings"][0]["scores"][0] = {"total": 1}
    with pytest.raises(repro.ReproError):
        repro.analyse(d)


def test_ds_syn_replays_with_scoring_py_range_zero():
    songs = ss.kpi10_songs(5)
    recs = []
    for sid, model in songs.items():
        track = scoring.load_track(ss.syn_track(model, "perfect"))
        for k in range(2):
            scores = [scoring.score(copy.deepcopy(model), track) for _ in range(10)]
            recs.append({"id": f"{sid}-{k}", "song": sid, "scores": scores})
    r = repro.analyse({"schema": repro.SCHEMA, "sub": "D", "recordings": recs})
    assert r["recordings"] == 10 and r["songs"] == 5 and r["sufficient"]
    assert r["max_range_pct"] == 0 and r["identical"] and r["Q"]["verdict"] == "pass"


def test_cli(tmp_path, capsys):
    p = tmp_path / "s.json"
    p.write_text(json.dumps(_doc([0] * 10)))
    assert repro.main([str(p)]) == 0
    assert json.loads(capsys.readouterr().out)["kpi"] == "TL-K6"
    p.write_text("{")
    assert repro.main([str(p)]) == 1
