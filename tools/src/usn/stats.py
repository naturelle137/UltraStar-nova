# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Confidence-interval methods of metrics.md KPI-G06..G09 (stdlib only, deterministic).

wilson        shares over songs (KPI-G08); two-sided 95 % and one-sided 95 % bounds
bootstrap     song-level percentile bootstrap, 2000 resamples, recorded seed (KPI-G08)
poisson       exact (Garwood) rate interval for event counts; rule of three at zero (KPI-G06)
percentile    empirical nearest-rank percentile; fewer than 20 samples -> maximum (KPI-G09)
paired        paired non-inferiority bound of candidate - reference per song (KPI-G07)
"""

import math
import random
from collections.abc import Callable, Sequence

Z_TWO = 1.959963984540054  # two-sided 95 %
Z_ONE = 1.6448536269514722  # one-sided 95 %
RESAMPLES = 2000
MIN_PERCENTILE_SAMPLES = 20
ALPHA_TWO = 0.025
ALPHA_ONE = 0.05


def wilson(k: int, n: int, z: float = Z_TWO) -> tuple[float, float]:
    """Wilson score interval for k successes in n trials."""
    if n <= 0 or not 0 <= k <= n:
        raise ValueError("need 0 <= k <= n and n > 0")
    p = k / n
    z2 = z * z
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def nearest_rank(values: Sequence[float], q: float) -> float:
    """Empirical percentile q in (0, 100]: the value at rank ceil(q/100 * n)."""
    if not values or not 0 < q <= 100:
        raise ValueError("need values and 0 < q <= 100")
    s = sorted(values)
    return s[max(1, math.ceil(q / 100 * len(s) - 1e-12)) - 1]


def percentile(values: Sequence[float], q: float) -> tuple[float, bool]:
    """KPI-G09: -> (value, replaced_by_max); n < 20 replaces p90/p95 by the maximum."""
    if len(values) < MIN_PERCENTILE_SAMPLES and q >= 90:
        return max(values), True
    return nearest_rank(values, q), False


def mean(values: Sequence[float]) -> float:
    return math.fsum(values) / len(values)


def median(values: Sequence[float]) -> float:
    s = sorted(values)
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2


def bootstrap(
    groups: Sequence[Sequence[float]],
    stat: Callable[[Sequence[float]], float],
    seed: int,
    resamples: int = RESAMPLES,
) -> dict:
    """Song-level bootstrap: resample whole groups (one per song), statistic over the pooled values.

    `groups[i]` = the samples of song i. Returns two-sided 95 % interval and one-sided 95 % bounds
    (nearest-rank percentiles of the resampled statistic).
    """
    if not groups:
        raise ValueError("no songs")
    rng = random.Random(seed)
    n = len(groups)
    dist = []
    for _ in range(resamples):
        pooled = [v for i in (rng.randrange(n) for _ in range(n)) for v in groups[i]]
        dist.append(stat(pooled))
    dist.sort()
    return {
        "lower": nearest_rank(dist, 100 * ALPHA_TWO),
        "upper": nearest_rank(dist, 100 * (1 - ALPHA_TWO)),
        "one_sided_lower": nearest_rank(dist, 100 * ALPHA_ONE),
        "one_sided_upper": nearest_rank(dist, 100 * (1 - ALPHA_ONE)),
    }


def _poisson_cdf(k: int, lam: float) -> float:
    term = total = math.exp(-lam)
    for i in range(1, k + 1):
        term *= lam / i
        total += term
    return total


def _solve(f: Callable[[float], float], lo: float, hi: float) -> float:
    """Root of the increasing function f on [lo, hi] by bisection."""
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return (lo + hi) / 2


def poisson_mean_bounds(k: int, alpha: float) -> tuple[float, float]:
    """Exact lower/upper Poisson mean bounds, each with tail probability alpha."""
    hi = k + 10 * math.sqrt(k + 1) + 20
    lower = 0.0 if k == 0 else _solve(lambda lam: (1 - _poisson_cdf(k - 1, lam)) - alpha, 0, hi)
    # the cdf decreases in lam, so the increasing function is alpha - cdf
    upper = _solve(lambda lam: alpha - _poisson_cdf(k, lam), 0, hi)
    return lower, upper


def poisson_rate(k: int, exposure: float) -> dict:
    """Exact 95 % interval of an event rate k / exposure, plus one-sided bounds."""
    if k < 0 or exposure <= 0:
        raise ValueError("need k >= 0 and exposure > 0")
    lo, hi = poisson_mean_bounds(k, ALPHA_TWO)
    lo1, hi1 = poisson_mean_bounds(k, ALPHA_ONE)
    out = {
        "lower": lo / exposure,
        "upper": hi / exposure,
        "one_sided_lower": lo1 / exposure,
        "one_sided_upper": hi1 / exposure,
    }
    if k == 0:
        out["rule_of_three_upper"] = 3 / exposure
    return out


def paired(
    candidate: dict[str, float],
    reference: dict[str, float],
    margin: float,
    seed: int,
    resamples: int = RESAMPLES,
) -> dict:
    """KPI-G07: paired by song id; pass iff the one-sided lower 95 % bound >= -margin."""
    ids = sorted(set(candidate) & set(reference))
    if not ids:
        raise ValueError("no songs in common")
    diffs = [[candidate[i] - reference[i]] for i in ids]
    b = bootstrap(diffs, mean, seed, resamples)
    return {
        "n": len(ids),
        "mean_difference": mean([d[0] for d in diffs]),
        "lower_bound": b["one_sided_lower"],
        "margin": margin,
        "pass": b["one_sided_lower"] >= -margin,
    }
