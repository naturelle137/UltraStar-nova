# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers per RDY row, properties over seeded random inputs, integration with consumers."""

import json
import random

import pytest

from usn import autoplay, metrics, verdict

THETA = 0.5  # test value only
BASE = ("CLASSIC", "RETRY")
RANK = {"failed": 0, "fallback": 1, "playable-reduced": 2, "playable": 3}


def run(segments=(0.9, 0.8), **kw):
    kw.setdefault("complete", True)
    kw.setdefault("decodable", True)
    kw.setdefault("theta", THETA)
    return verdict.decide(list(segments), **kw)


def test_rdy09_playable():
    r = run()
    assert (r["state"], r["verdict"], r["reason"], r["flags"], r["offers"]) == (
        "playable",
        "playable",
        None,
        [],
        [],
    )
    assert r["min_confidence"] == 0.8


def test_value_at_theta_is_not_low():
    assert run((0.5, 0.9))["state"] == "playable"
    assert run((0.4999, 0.9))["state"] == "fallback-offered"


def test_rdy10_rdy32_low_confidence_reduced():
    r = run((0.9, 0.2), reduced_modes=["contour"])
    assert (r["state"], r["reason"], r["flags"]) == (
        "playable-reduced",
        "LOW_CONFIDENCE",
        ["contour"],
    )
    assert r["offers"] == [*BASE, "EDIT_REIMPORT"]


def test_rdy11_rdy32_low_confidence_fallback():
    r = run((0.9, 0.2))
    assert (r["state"], r["verdict"], r["reason"], r["flags"]) == (
        "fallback-offered",
        "fallback",
        "LOW_CONFIDENCE",
        [],
    )
    assert r["offers"] == [*BASE, "CONTOUR", "EDIT_REIMPORT"]


def test_rdy31_missing_lyrics_fallback():
    r = run(lyrics_present=False)
    assert (r["state"], r["reason"]) == ("fallback-offered", "MISSING_LYRICS")
    assert r["offers"] == [*BASE, "SUPPLY_LYRICS", "LYRICS_FREE"]


def test_rdy38_missing_lyrics_reduced():
    r = run(lyrics_present=False, reduced_modes=["lyrics-free"])
    assert (r["state"], r["reason"], r["flags"]) == (
        "playable-reduced",
        "MISSING_LYRICS",
        ["lyrics-free"],
    )
    assert r["offers"] == [*BASE, "SUPPLY_LYRICS"]


def test_both_conditions_accumulate_or_fall_back():
    both = run((0.1,), lyrics_present=False, reduced_modes=["lyrics-free", "contour"])
    assert both["flags"] == ["lyrics-free", "contour"] and both["reason"] == "MISSING_LYRICS"
    part = run((0.1,), lyrics_present=False, reduced_modes=["lyrics-free"])
    assert (part["state"], part["reason"]) == ("fallback-offered", "LOW_CONFIDENCE")


@pytest.mark.parametrize("kw", [{"complete": False}, {"decodable": False}])
def test_rdy12_rdy20_rdy36_incomplete_or_undecodable(kw):
    r = run(reduced_modes=["lyrics-free", "contour"], **kw)
    assert (r["state"], r["verdict"], r["reason"], r["flags"]) == (
        "failed",
        "failed",
        "INCOMPLETE",
        [],
    )
    assert r["offers"] == list(BASE)


def test_no_segments_is_incomplete():
    assert run(())["reason"] == "INCOMPLETE"


@pytest.mark.parametrize(
    "kw",
    [
        {"segments": [1.1]},
        {"segments": [float("nan")]},
        {"segments": [True]},
        {"segments": "ab"},
        {"theta": -0.1},
        {"complete": 1},
        {"reduced_modes": ["x"]},
    ],
)
def test_invalid_input_raises(kw):
    with pytest.raises(ValueError):
        run(**kw)


def _random_case(rng):
    return {
        "segments": [rng.random() for _ in range(rng.randint(0, 5))],
        "complete": rng.random() < 0.7,
        "decodable": rng.random() < 0.7,
        "theta": rng.random(),
        "lyrics_present": rng.random() < 0.7,
        "reduced_modes": rng.sample(verdict.MODES, rng.randint(0, 2)),
    }


def test_property_incomplete_never_playable():
    rng = random.Random(1)
    for _ in range(2000):
        c = _random_case(rng)
        r = verdict.decide(c.pop("segments"), **c)
        if not (c["complete"] and c["decodable"] and r["min_confidence"] is not None):
            assert r["verdict"] == "failed"
        if r["verdict"] in ("playable", "playable-reduced"):
            assert c["complete"] and c["decodable"] and r["min_confidence"] is not None
        if r["verdict"] in ("fallback", "failed"):
            assert r["reason"] and r["offers"]


def test_property_monotone_in_confidence():
    rng = random.Random(2)
    for _ in range(2000):
        c = _random_case(rng)
        segs = c.pop("segments")
        if not segs:
            continue
        before = verdict.decide(segs, **c)
        i = rng.randrange(len(segs))
        lowered = list(segs)
        lowered[i] = lowered[i] * rng.random()
        after = verdict.decide(lowered, **c)
        assert RANK[after["verdict"]] <= RANK[before["verdict"]]


def test_integration_autoplay_and_sp_k7():
    cases = [
        ("a", run((0.9,)), True),
        ("b", run((0.9, 0.1), reduced_modes=["contour"]), True),
        ("c", run((0.1,)), True),
        ("d", run((0.9,), complete=False), False),
    ]
    recs = [
        verdict.autoplay_record(
            r, song=s, variant="V0", stratum="x", artefacts_complete=ap, sp_k6s=0.95
        )
        for s, r, ap in cases
    ]
    out = autoplay.compute("".join(json.dumps(r) + "\n" for r in recs))
    total = out["variants"]["V0"]["all"]
    assert total["total"]["k"] == 2 and total["full"]["k"] == 1 and total["reduced"]["k"] == 1
    k7 = metrics.sp_k7([{"id": s, "verdict": r["verdict"], "ap": ap} for s, r, ap in cases])
    assert k7["verdict_shares"]["playable"]["k"] == 1
    assert k7["verdict_shares"]["fallback"]["k"] == 1 and k7["verdict_shares"]["failed"]["k"] == 1


def test_cli(tmp_path, capsys):
    f = tmp_path / "in.json"
    f.write_text(json.dumps({"segments": [0.9], "complete": True, "decodable": True}))
    assert verdict.main([str(f), "--theta", "0.5"]) == 0
    assert json.loads(capsys.readouterr().out)["state"] == "playable"
    f.write_text("[]")
    assert verdict.main([str(f), "--theta", "0.5"]) == 1
    with pytest.raises(SystemExit):
        verdict.main([str(f)])
