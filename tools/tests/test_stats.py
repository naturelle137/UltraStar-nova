# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known-answer tests of every CI method (KPI-G06..G09)."""

import math

import pytest

from usn import stats


def close(a, b, tol=1e-4):
    return math.isclose(a, b, abs_tol=tol)


def test_wilson_known_answers():
    lo, hi = stats.wilson(8, 10)
    assert close(lo, 0.4902) and close(hi, 0.9433)
    lo, hi = stats.wilson(0, 10)
    assert lo == 0.0 and close(hi, 0.2775)
    lo, hi = stats.wilson(10, 10)
    assert close(lo, 0.7225) and close(hi, 1.0)
    lo, hi = stats.wilson(50, 100)
    assert close(lo, 0.4038) and close(hi, 0.5962)
    assert close(stats.wilson(50, 100, stats.Z_ONE)[0], 0.4188)  # one-sided bound
    with pytest.raises(ValueError):
        stats.wilson(1, 0)


def test_poisson_exact_known_answers():
    lo, hi = stats.poisson_mean_bounds(5, 0.025)
    assert close(lo, 1.6235) and close(hi, 11.6683)
    lo, hi = stats.poisson_mean_bounds(1, 0.025)
    assert close(lo, 0.0253) and close(hi, 5.5716)
    r = stats.poisson_rate(0, 10)  # zero events over 10 h
    assert r["lower"] == 0.0 and close(r["upper"], 0.36889)
    assert close(r["one_sided_upper"], 0.29957) and close(r["rule_of_three_upper"], 0.3)
    assert "rule_of_three_upper" not in stats.poisson_rate(3, 10)
    assert close(stats.poisson_rate(5, 2)["upper"], 11.6683 / 2)


def test_nearest_rank_and_percentile_rule():
    v = list(range(1, 21))  # 1..20
    assert stats.nearest_rank(v, 90) == 18 and stats.nearest_rank(v, 50) == 10
    assert stats.percentile(v, 90) == (18, False)  # 20 samples: empirical percentile
    assert stats.percentile(v[:19], 95) == (19, True)  # fewer than 20: maximum
    assert stats.percentile(v[:19], 50) == (10, False)  # only p90/p95 are replaced


def test_mean_median():
    assert stats.mean([1, 2, 6]) == 3 and stats.median([5, 1, 3]) == 3
    assert stats.median([1, 2, 3, 10]) == 2.5


def test_bootstrap_known_answers_and_determinism():
    const = stats.bootstrap([[0.5]] * 7, stats.mean, seed=1)
    assert set(const.values()) == {0.5}
    two = stats.bootstrap([[0.0], [1.0]], stats.mean, seed=3)  # resampled means in {0, .5, 1}
    assert (two["lower"], two["upper"]) == (0.0, 1.0)
    groups = [[float(i % 7)] for i in range(30)]
    a = stats.bootstrap(groups, stats.mean, seed=42)
    assert a == stats.bootstrap(groups, stats.mean, seed=42)
    assert a != stats.bootstrap(groups, stats.mean, seed=43)
    assert a["lower"] < stats.mean([g[0] for g in groups]) < a["upper"]
    assert a["one_sided_lower"] >= a["lower"] and a["one_sided_upper"] <= a["upper"]
    with pytest.raises(ValueError):
        stats.bootstrap([], stats.mean, 1)


def test_bootstrap_resamples_songs_not_samples():
    # two songs with 100 identical samples each: the mean can only be 0, 5 or 10
    b = stats.bootstrap([[0.0] * 100, [10.0] * 100], stats.mean, seed=5)
    assert b["lower"] == 0.0 and b["upper"] == 10.0


def test_paired_non_inferiority():
    ref = {f"s{i}": 0.8 for i in range(40)}
    same = stats.paired(dict(ref), ref, 0.05, seed=1)
    assert same["pass"] and same["lower_bound"] == 0.0 and same["n"] == 40
    worse = stats.paired({k: 0.6 for k in ref}, ref, 0.05, seed=1)
    assert not worse["pass"] and close(worse["mean_difference"], -0.2)
    assert stats.paired({k: 0.6 for k in ref}, ref, 0.25, seed=1)["pass"]
    # unmatched songs are ignored (paired by song)
    assert stats.paired({"a": 1.0, "x": 0.0}, {"a": 1.0, "y": 0.0}, 0, 1)["n"] == 1
    with pytest.raises(ValueError):
        stats.paired({"a": 1.0}, {"b": 1.0}, 0, 1)
