# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Compute the KPI-G30 margin check for ADR-0011; this is tooling, not a recommendation.

Run: python -m usn.gap --direction higher --threshold 100 --baseline 0 \\
    --estimate 91 --ci-low 89 --ci-high 93

Prototype assumptions: direction is supplied explicitly; CI bounds describe a 95% interval
containing the estimate, and its half-width is half the interval's total width, including for
asymmetric intervals. Decimal inputs and JSON string values preserve decimal boundary decisions.
This check neither validates how the CI was computed (KPI-G08) nor decides on adaptation; the
cto retains that decision and the other ADR-0011 conditions still apply.
"""

import argparse
import json
from decimal import Decimal, InvalidOperation, localcontext


def compute(direction, threshold, baseline, estimate, ci_low, ci_high):
    """Return the recorded inputs and KPI-G30 check; reject invalid or incomplete inputs."""
    try:
        values = [Decimal(str(v)) for v in (threshold, baseline, estimate, ci_low, ci_high)]
    except InvalidOperation as exc:
        raise ValueError("all inputs, including both CI bounds, must be finite numbers") from exc
    if not all(v.is_finite() for v in values):
        raise ValueError("all inputs, including both CI bounds, must be finite numbers")
    t, b, e, low, high = values
    if direction not in ("higher", "lower"):
        raise ValueError("direction must be higher or lower")
    if (direction == "higher" and b >= t) or (direction == "lower" and b <= t):
        raise ValueError("baseline must be strictly worse than threshold")
    if not low <= e <= high:
        raise ValueError("CI bounds must be ordered and contain the estimate")
    # Retain exact decimal arithmetic even when inputs have different magnitudes.
    with localcontext() as ctx:
        ctx.prec = max(
            28, max(v.adjusted() for v in values) - min(v.as_tuple().exponent for v in values) + 4
        )
        margin = abs(t - b) * Decimal("0.1")
        half_width = (high - low) / 2
        meets = e >= t if direction == "higher" else e <= t
        miss = max(Decimal(0), t - e if direction == "higher" else e - t)
        return {
            "direction": direction,
            "threshold": str(t),
            "baseline": str(b),
            "estimate": str(e),
            "ci": [str(low), str(high)],
            "margin": str(margin),
            "ci_half_width": str(half_width),
            "meets_threshold": meets,
            "within_margin": miss <= margin,
            "statistically_uncertain": half_width > margin,
            "recommendation": "None; the decision stays with the cto.",
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--direction", required=True, choices=("higher", "lower"))
    for name in ("threshold", "baseline", "estimate", "ci-low", "ci-high"):
        parser.add_argument(f"--{name}", required=True)
    args = parser.parse_args()
    try:
        result = compute(
            args.direction, args.threshold, args.baseline, args.estimate, args.ci_low, args.ci_high
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
