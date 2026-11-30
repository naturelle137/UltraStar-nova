# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers for TL-K1 oracle calibration: separable, overlapping, degenerate data."""

import json

import pytest

from usn import oracle


def rec(song, k6, label, variant="V0", k4=0.9, **kw):
    r = {
        "song": song,
        "variant": variant,
        "sp_k6s": k6,
        "sp_k4_line": k4,
        "artefacts_complete": True,
        "label": label,
    }
    r.update(kw)
    return r


def text(*records):
    return "".join(json.dumps(r) + "\n" for r in records)


def separable(n=24):
    """Not playable below 0.70, playable from 0.80: any theta_a in (0.70, 0.80] is perfect."""
    return [
        rec(f"s{i}", 0.5 + 0.01 * i if i < 12 else 0.8 + 0.01 * (i - 12), i >= 12) for i in range(n)
    ]


def test_separable_perfect_youden_and_tie_rule():
    r = oracle.calibrate(text(*separable()))
    assert r["status"] == "decided"
    assert r["youden"] == 1.0
    # only observed values are candidates: 0.80 is the lowest perfect one
    assert r["theta_a"] == 0.8
    assert r["theta_b"] is None  # V0 only: not calibrated
    assert r["provisional"] == {"theta_a": 0.90, "theta_b": 0.80}
    assert r["labels"] == {"playable": 12, "not_playable": 12}
    ci = r["bootstrap95"]["theta_a"]
    assert ci["lower"] <= 0.8 <= ci["upper"]


def test_tie_prefers_provisional_then_lower():
    # theta_a 0.80 and 0.85 and 0.90 all separate perfectly: 0.90 is the provisional value
    rs = [rec(f"n{i}", 0.3, False) for i in range(10)]
    rs += [rec(f"p{i}", v, True) for i, v in enumerate([0.8, 0.85, 0.9] * 4)]
    assert (
        oracle.calibrate(text(*rs))["theta_a"] == 0.8
    )  # 0.30 candidate fails: J lower; 0.8 lowest perfect
    rs = [rec(f"n{i}", 0.3 + 0.001 * i, False) for i in range(10)] + [
        rec(f"p{i}", 0.95, True) for i in range(10)
    ]
    # perfect for any observed theta_a in (0.309, 0.95]; 0.95 is closest to 0.90
    assert oracle.calibrate(text(*rs))["theta_a"] == 0.95


def test_overlapping_known_answer():
    # 10 not playable at 0.5..0.95, 10 playable at 0.6..1.05-ish: hand-checked optimum
    neg = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
    pos = [0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.00, 1.00, 1.00, 1.00]
    rs = [rec(f"n{i}", v, False) for i, v in enumerate(neg)]
    rs += [rec(f"p{i}", v, True) for i, v in enumerate(pos)]
    r = oracle.calibrate(text(*rs))
    # J = tp/10 + tn/10 - 1 is 0.4 for every theta_a in {0.70, 0.80, 0.85, 0.90, 0.95, 1.00}
    # (e.g. 0.90: tp 6, fp 2; 1.00: tp 4, fp 0); the tie goes to the value closest to 0.90
    assert r["theta_a"] == 0.90
    assert r["youden"] == pytest.approx(0.4)


def test_joint_search_uses_theta_b_for_lyrics_variants():
    rs = []
    for i in range(12):  # good on both
        rs.append(rec(f"g{i}", 0.95, True, "V1", 0.9))
    for i in range(12):  # (a) fine but line share low: not playable
        rs.append(rec(f"b{i}", 0.95, False, "V1", 0.5))
    r = oracle.calibrate(text(*rs))
    assert r["youden"] == 1.0
    assert (
        r["theta_b"] == 0.9
    )  # candidates 0, 0.5, 0.9; 0.9 closest to provisional 0.8 among perfect (0.9 only)
    assert r["theta_a"] == 0.95


def test_incomplete_artefacts_and_null_fail_ap():
    rs = [rec(f"g{i}", 0.95, True) for i in range(10)]
    rs += [rec(f"a{i}", 0.99, False, artefacts_complete=False) for i in range(5)]
    rs += [rec(f"u{i}", None, False) for i in range(5)]
    r = oracle.calibrate(text(*rs))
    assert r["youden"] == 1.0


def test_seed_recorded_and_deterministic():
    a = oracle.calibrate(text(*separable()), seed=7)
    assert a == oracle.calibrate(text(*separable()), seed=7)
    assert a["seed"] == 7 and a["resamples"] == 2000


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda rs: rs[:19], "too_few_labels"),
        (lambda rs: [{**r, "label": True} for r in rs], "single_label_class"),
        (lambda rs: [{**rs[0], "held_out": True}, *rs[1:]], "held_out_song"),
        (lambda rs: [*rs, dict(rs[0])], "duplicate_label"),
    ],
)
def test_undecided_reasons_without_threshold(mutate, reason):
    r = oracle.calibrate(text(*mutate(separable())))
    assert r["status"] == "undecided"
    assert r["reason"] == reason
    assert "theta_a" not in r and "theta_b" not in r and "youden" not in r
    assert r["provisional"] == {"theta_a": 0.90, "theta_b": 0.80}


def test_several_reasons_listed():
    r = oracle.calibrate(text(*[{**x, "label": True} for x in separable(5)]))
    assert r["reasons"] == ["too_few_labels", "single_label_class"]


@pytest.mark.parametrize(
    "bad",
    [
        "",
        '{"song": "a"}',  # truncated (no newline)
        text({**rec("a", 0.9, True), "variant": "V9"}),
        text({**rec("a", 0.9, True), "label": "yes"}),
        text({**rec("a", 0.9, True), "held_out": 1}),
        text({**rec("a", -1, True)}),
        text({**rec("", 0.9, True)}),
    ],
)
def test_malformed_is_error(bad):
    with pytest.raises(ValueError):
        oracle.calibrate(bad)


def test_cli_prints_json_and_changes_no_file(tmp_path, capsys):
    p = tmp_path / "labels.jsonl"
    p.write_text(text(*separable()), encoding="utf-8")
    assert oracle.main([str(p), "--seed", "3"]) == 0
    assert json.loads(capsys.readouterr().out)["seed"] == 3
    assert [f.name for f in tmp_path.iterdir()] == ["labels.jsonl"]
    assert oracle.main([str(tmp_path / "missing")]) == 1
