# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.latcal: user latency calibration offset from tap or loopback events (ML-C18, DR-M12, OA-06).

Tooling only, ahead of the calibration screen (no UI, no capture, no host run, no product-stack
choice): inputs are cue times and response times on ONE clock, produced elsewhere (user taps or
detected onsets of a loopback capture). Deterministic, stdlib plus `usn.stats`. Nothing is
written; the report goes to stdout.

Run: `python -m usn.latcal EVENTS.json`; one JSON report on stdout, exit 0 only if `accepted`.
EVENTS: {"cues_s": [...], "responses_s": [...]} in seconds. Offset = response - cue (positive:
the response comes late). Report keys: `offset_ms` (median), `spread_ms` (sample SD of the used
offsets), `n_cues`, `n_responses`, `n_used`, `n_rejected` (responses not used), `accepted`,
`reason` (`ok` or `too_few`, `ambiguous_period`, `clock_jump`, `too_scattered`; the first that
applies in this order). `apply_offset(responses, offset_s)` shifts responses by the offset;
estimating again on the shifted responses gives a residual offset of about 0.

Prototype assumptions (choices the specs leave open, not decisions, not KPI thresholds):
  P-1 Pairing: each response goes to its nearest cue after removing the circular mean phase of
      the response-minus-cue deltas (so a cluster near the +-period/2 edge does not split). Per
      cue only the response closest to the centre is kept; the others (double taps, strays) and
      cues without a response (missing taps) count as rejected / unused.
  P-2 Outliers: used offsets lie within max(3.5 * 1.4826 * MAD, 10 ms) of the median; the rest
      are rejected. Offset = median of the used ones (robust to jitter and outliers).
  P-3 Too few: fewer than 2 cues, or fewer than `MIN_USED` (8) used offsets, or fewer than half
      of the cues used.
  P-4 Ambiguous period: the cue period is the median cue interval. A period below `MIN_PERIOD_S`
      (0.6 s, twice a plausible 0.3 s offset) or an estimate with |offset| >= 0.4 * period is
      `ambiguous_period`: the offset is not reported as accepted and never wrapped by whole
      periods. Limit: with strictly periodic cues an offset of exactly k periods plus d cannot
      be told from d; only the guard above and the period floor protect against it.
  P-5 Clock jump: the medians of the first and second half of the used offsets (cue order)
      differ by more than `CLOCK_JUMP_S` (50 ms) and twice the mean SD within the halves
      (so plain scatter is not read as a jump); slow drift of that size is reported alike.
  P-6 Too scattered: spread above `MAX_SPREAD_S` (40 ms) or mean resultant length of the
      phases below `MIN_CONCENTRATION` (0.5).
"""

import argparse
import bisect
import json
import math
import sys
from pathlib import Path

from usn import stats

MIN_USED = 8
MIN_USED_FRACTION = 0.5
OUTLIER_K = 3.5
OUTLIER_FLOOR_S = 0.010
MIN_PERIOD_S = 0.6
AMBIGUITY_FRACTION = 0.4
CLOCK_JUMP_S = 0.050
MAX_SPREAD_S = 0.040
MIN_CONCENTRATION = 0.5


def apply_offset(responses: list[float], offset_s: float) -> list[float]:
    """Responses with the estimated latency removed (same clock as the cues)."""
    return [r - offset_s for r in responses]


def _nearest(cues: list[float], t: float) -> int:
    i = bisect.bisect_left(cues, t)
    if i == 0:
        return 0
    if i == len(cues):
        return len(cues) - 1
    return i if cues[i] - t < t - cues[i - 1] else i - 1


def _sd(values: list[float]) -> float:
    m = stats.mean(values)
    return math.sqrt(math.fsum((v - m) ** 2 for v in values) / (len(values) - 1))


def _jump(a: list[float], b: list[float]) -> bool:
    within = (_sd(a) + _sd(b)) / 2
    return abs(stats.median(a) - stats.median(b)) > max(CLOCK_JUMP_S, 2 * within)


def _report(
    cues: list[float], responses: list[float], used: list[tuple[float, float]], reason: str
) -> dict:
    offs = [d for _, d in used]
    return {
        "n_cues": len(cues),
        "n_responses": len(responses),
        "n_used": len(offs),
        "n_rejected": len(responses) - len(offs),
        "offset_ms": round(stats.median(offs) * 1000, 6) if offs else None,
        "spread_ms": round(_sd(offs) * 1000, 6) if len(offs) > 1 else None,
        "accepted": reason == "ok",
        "reason": reason,
    }


def estimate(cues_s: list[float], responses_s: list[float]) -> dict:
    """Robust offset, spread, counts and `accepted` or a reason code (P-1..P-6)."""
    cues, resp = sorted(cues_s), sorted(responses_s)
    if len(cues) < 2 or not resp or not all(map(math.isfinite, cues + resp)):
        return _report(cues, resp, [], "too_few")
    period = stats.median([b - a for a, b in zip(cues, cues[1:], strict=False)])
    if period <= 0:
        return _report(cues, resp, [], "too_few")
    # P-1: circular centre of the phases, then nearest-cue pairing around it
    phases = [2 * math.pi * (r - cues[_nearest(cues, r)]) / period for r in resp]
    sx, sy = math.fsum(map(math.cos, phases)), math.fsum(map(math.sin, phases))
    concentration = math.hypot(sx, sy) / len(resp)
    centre = math.atan2(sy, sx) * period / (2 * math.pi)
    best: dict[int, float] = {}
    for r in resp:
        k = _nearest(cues, r - centre)
        d = r - cues[k]
        if abs(d - centre) <= period / 2 and (
            k not in best or abs(d - centre) < abs(best[k] - centre)
        ):
            best[k] = d
    pairs = sorted((cues[k], d) for k, d in best.items())
    # P-2: outliers
    if pairs:
        med = stats.median([d for _, d in pairs])
        mad = stats.median([abs(d - med) for _, d in pairs])
        lim = max(OUTLIER_K * 1.4826 * mad, OUTLIER_FLOOR_S)
        pairs = [(c, d) for c, d in pairs if abs(d - med) <= lim]
    if len(pairs) < MIN_USED or len(pairs) < MIN_USED_FRACTION * len(cues):  # P-3
        return _report(cues, resp, pairs, "too_few")
    offs = [d for _, d in pairs]
    offset = stats.median(offs)
    half = len(offs) // 2
    if period < MIN_PERIOD_S or abs(offset) >= AMBIGUITY_FRACTION * period:  # P-4
        reason = "ambiguous_period"
    elif _jump(offs[:half], offs[half:]):  # P-5
        reason = "clock_jump"
    elif _sd(offs) > MAX_SPREAD_S or concentration < MIN_CONCENTRATION:  # P-6
        reason = "too_scattered"
    else:
        reason = "ok"
    return _report(cues, resp, pairs, reason)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn.latcal", description=__doc__.split("\n")[0])
    ap.add_argument("events", type=Path, help='JSON {"cues_s": [...], "responses_s": [...]}')
    a = ap.parse_args(argv)
    ev = json.loads(a.events.read_text())
    report = estimate(ev["cues_s"], ev["responses_s"])
    print(json.dumps(report, indent=2))
    return 0 if report["accepted"] else 1


if __name__ == "__main__":
    sys.exit(main())
