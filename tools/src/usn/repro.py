# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.repro: TL-K6 scoring reproducibility and its VM-09 noise check (DR-N23 tooling part).

Run: `python -m usn.repro SCORES.json [--sigma-take PCT]`; prints the JSON report. Exit 0 = report
written (read the verdicts), 1 = invalid input (including mixed rule versions). Definitions:
docs/strategy/metrics.md (TL-K6 block, VM-09). Stdlib plus `usn.stats`; no measurement, no media.

Input `usn.repro-scores/0`: {"schema", "sub": "D"|"L", "sigma_take": number|null (optional),
"recordings": [{"id", "song", "scores": [<score result of usn.scoring.score>, ...]}]}. One score
result per replay; only `total`, `max_total` and `rules` are read.

Report: per recording range and SD of the score in % of max; KPI = max range (headline) and median
SD; F (range <= 2 %) and Q (range <= 1 %) verdicts; rule version; TL-K6.D/.L marking. The refined Q
term (median SD <= 0.25 x sigma_take, VM-09) is `not_evaluated` without sigma_take, never a pass.

Prototype assumptions (choices the TL-K6 block leaves open, not decisions):
  P-1 Sufficiency: >= 10 recordings, >= 5 distinct songs and >= 10 replays per recording. Less is
      `insufficient`: verdicts are reported as `insufficient`, never pass (the measured values are
      still given). The count of replays is a minimum, so more than 10 is accepted.
  P-2 Score in % of max = 100 x total / max_total (exact rational), so recordings scored with
      different max totals stay comparable. All results must carry one rule version and id.
  P-3 SD is the sample SD (n - 1) of the replay scores in %; range = max - min.
  P-4 Limits are inclusive (range exactly 2 % passes F, exactly 1 % passes Q); the zero range of
      TL-K6.D (identical scores) is reported as `identical`, not required for Q.
  P-5 sigma_take is the human take-to-take SD in % of max score (same unit as the SD); the refined
      term compares the median SD with 0.25 x sigma_take, inclusive. Q verdict = range term
      and, when sigma_take is given, the refined term; without it the Q verdict covers the range
      term only and carries `refined: not_evaluated`.
  P-6 TL-K6.D is the headline only when no TL-K6.L input exists; the report marks its sub-KPI.
"""

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

from usn import stats

SCHEMA = "usn.repro-scores/0"
LIMIT_PCT = {"F": Fraction(2), "Q": Fraction(1)}
SIGMA_FACTOR = 0.25
MIN_RECORDINGS, MIN_SONGS, MIN_REPLAYS = 10, 5, 10


class ReproError(ValueError):
    """Invalid input (CLI exit 1)."""


def _pct(res: dict) -> Fraction:
    try:
        total, mx = res["total"], res["max_total"]
    except (KeyError, TypeError) as e:
        raise ReproError(f"score result lacks total/max_total: {e!r}") from e
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (total, mx)):
        raise ReproError("total and max_total must be integers")
    if mx <= 0 or not 0 <= total <= mx:
        raise ReproError("need max_total > 0 and 0 <= total <= max_total")
    return Fraction(100 * total, mx)


def _rules(res: dict) -> tuple[str, str]:
    try:
        return res["rules"]["id"], res["rules"]["version"]
    except (KeyError, TypeError) as e:
        raise ReproError(f"score result lacks rules id/version: {e!r}") from e


def _sd(values: list[Fraction]) -> float:
    m = sum(values) / len(values)
    return float(sum((v - m) ** 2 for v in values) / (len(values) - 1)) ** 0.5


def analyse(raw: dict, sigma_take: float | None = None) -> dict:
    """TL-K6 report of a `usn.repro-scores/0` document."""
    try:
        if raw["schema"] != SCHEMA:
            raise ReproError(f"schema must be {SCHEMA!r}")
        sub = raw["sub"]
        recs = raw["recordings"]
    except (KeyError, TypeError) as e:
        raise ReproError(f"malformed input: {e!r}") from e
    if sub not in ("D", "L"):
        raise ReproError("sub must be 'D' or 'L'")
    sigma_take = raw.get("sigma_take") if sigma_take is None else sigma_take
    if sigma_take is not None and (
        isinstance(sigma_take, bool) or not isinstance(sigma_take, int | float) or sigma_take <= 0
    ):
        raise ReproError("sigma_take must be a positive number (% of max score)")
    if not isinstance(recs, list) or not recs:
        raise ReproError("recordings must be a non-empty list")

    rules, per = set(), []
    for rec in recs:
        try:
            rid, song, scores = rec["id"], rec["song"], rec["scores"]
        except (KeyError, TypeError) as e:
            raise ReproError(f"malformed recording: {e!r}") from e
        if not isinstance(scores, list) or len(scores) < 2:
            raise ReproError(f"recording {rid!r}: need >= 2 replay scores")
        rules.update(_rules(s) for s in scores)
        pct = [_pct(s) for s in scores]
        rng = max(pct) - min(pct)
        per.append(
            {
                "id": rid,
                "song": song,
                "replays": len(pct),
                "range_pct": float(rng),
                "sd_pct": _sd(pct),
                "_range": rng,
            }  # fmt: skip
        )
    if len({r["id"] for r in per}) != len(per):
        raise ReproError("recording ids must be unique")
    if len(rules) != 1:
        raise ReproError(f"mixed rule versions rejected: {sorted(rules)}")
    rules_id, rules_version = rules.pop()

    songs = len({r["song"] for r in per})
    reasons = []
    if len(per) < MIN_RECORDINGS:
        reasons.append(f"recordings {len(per)} < {MIN_RECORDINGS}")
    if songs < MIN_SONGS:
        reasons.append(f"songs {songs} < {MIN_SONGS}")
    short = [r["id"] for r in per if r["replays"] < MIN_REPLAYS]
    if short:
        reasons.append(f"replays < {MIN_REPLAYS} for {short}")
    sufficient = not reasons

    max_range = max(r["_range"] for r in per)
    med_sd = stats.median([r["sd_pct"] for r in per])
    refined = "not_evaluated"
    if sigma_take is not None:
        refined = "pass" if med_sd <= SIGMA_FACTOR * sigma_take else "fail"

    def verdict(ok: bool) -> str:
        return ("pass" if ok else "fail") if sufficient else "insufficient"

    return {
        "kpi": "TL-K6",
        "sub": f"TL-K6.{sub}",
        "marking": f"TL-K6.{sub}" + (" (headline only without TL-K6.L)" if sub == "D" else ""),
        "rules": {"id": rules_id, "version": rules_version},
        "recordings": len(per),
        "songs": songs,
        "sufficient": sufficient,
        "insufficient_reasons": reasons,
        "max_range_pct": float(max_range),
        "median_sd_pct": med_sd,
        "identical": max_range == 0,
        "F": {"limit_pct": 2, "verdict": verdict(max_range <= LIMIT_PCT["F"])},
        "Q": {
            "limit_pct": 1,
            "verdict": verdict(max_range <= LIMIT_PCT["Q"] and refined != "fail"),
            "refined": refined if sufficient or refined == "not_evaluated" else "insufficient",
            "sigma_take_pct": sigma_take,
        },
        "per_recording": [{k: v for k, v in r.items() if k != "_range"} for r in per],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.repro", description=__doc__.split("\n")[0])
    ap.add_argument("scores", type=Path, help="usn.repro-scores/0 JSON")
    ap.add_argument("--sigma-take", type=float, help="human take-to-take SD in %% of max score")
    a = ap.parse_args(argv)
    try:
        report = analyse(json.loads(a.scores.read_text()), a.sigma_take)
    except (OSError, json.JSONDecodeError, ReproError) as e:
        print(f"usn.repro: {e}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
