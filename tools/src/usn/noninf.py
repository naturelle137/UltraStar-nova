# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-13 progressive (MD3) vs background-prepared (MD2) non-inferiority comparison (ML-P5 tooling).

Run: python -m usn.noninf INPUT.json [--seed N]

Tooling only: no measured run, no corpus, no maturity credit. The bound is computed by
`stats.paired` (KPI-G07, candidate = progressive, reference = prepared); not reimplemented.

Input JSON (per-song ids, never lyrics or audio):
  {"sp_k6s": {"progressive": [{"id": "s1", "value": 0.97}, ...], "prepared": [...]},
   "ap":     {"progressive": [...], "prepared": [...]},        # per-song AP, 1 or 0 (SP-K7)
   "sp_k6r": {"progressive": [...], "prepared": [...]},        # optional; delta in % of max score
   "sigma_take": 2.0}                                          # optional; same unit as sp_k6r

Rules (metrics.md KPI-13, KPI-G07):
  F  SP-K6.S paired NI, margin 0.05; all-playable (AP) share paired NI, margin 0.05
  Q  F plus SP-K6.R mean delta paired NI, margin 0.5 x sigma_take. The Q values are [HYPOTHESIS]:
     the CEO confirms them; the output says so.
Per metric the verdict is "pass", "fail" or "undecided". "undecided" (reasons listed) when
songs exist in only one arm, ids are duplicated, a value is non-finite (or AP is not 0/1), or fewer
than 30 pairs remain. Missing sp_k6r or sigma_take leaves only Q undecided. Exit code: 0 if the
input was processed, 1 on unreadable input; verdicts are in the output.

Prototype assumptions (the specs leave these open):
  - SP-K6.R: each arm's value is the per-performance delta (score_auto - score_classic);
    pairing is by performance id; higher delta counts as better (same one-sided bound).
  - The minimum of 30 pairs (KPI-13) also applies to SP-K6.R and AP.
  - Margin boundary is inclusive (KPI-G07: bound >= -margin passes).
  - sigma_take must be finite and > 0 to be used.
  - Default seed 13 (recorded in the output); 2000 resamples (KPI-G08).
"""

import argparse
import json
import math
import sys
from pathlib import Path

from usn import stats

MIN_PAIRS = 30
MARGIN_S = 0.05
MARGIN_AP = 0.05
MARGIN_R_SIGMA = 0.5
DEFAULT_SEED = 13
Q_NOTE = "Q values are [HYPOTHESIS]; the CEO confirms the Q values"


def _arm(records, name: str, binary: bool, problems: list) -> dict[str, float]:
    out: dict[str, float] = {}
    dup: set = set()
    bad: list = []
    if not isinstance(records, list):
        problems.append(f"{name}: not a list")
        return out
    for r in records:
        sid, v = (r.get("id"), r.get("value")) if isinstance(r, dict) else (None, None)
        if (
            not isinstance(sid, str)
            or isinstance(v, bool)
            or not isinstance(v, int | float)
            or not math.isfinite(v)
        ):
            bad.append(sid)
            continue
        if binary and v not in (0, 1):
            bad.append(sid)
            continue
        if sid in out:
            dup.add(sid)
        out[sid] = float(v)
    if dup:
        problems.append(f"{name}: duplicate ids {sorted(dup)}")
    if bad:
        problems.append(f"{name}: invalid or non-finite values for {sorted(map(str, bad))}")
    return out


def compare(data: dict | None, margin: float, seed: int, label: str, binary: bool = False) -> dict:
    """One paired comparison; verdict 'undecided' with `problems` when the input is unusable."""
    problems: list[str] = []
    if not isinstance(data, dict):
        return {"metric": label, "verdict": "undecided", "problems": ["missing"]}
    prog = _arm(data.get("progressive"), f"{label}.progressive", binary, problems)
    prep = _arm(data.get("prepared"), f"{label}.prepared", binary, problems)
    only = sorted(set(prog) ^ set(prep))
    if only:
        problems.append(f"songs in only one arm: {only}")
    pairs = len(set(prog) & set(prep))
    if pairs < MIN_PAIRS:
        problems.append(f"fewer than {MIN_PAIRS} pairs ({pairs})")
    if problems:
        return {"metric": label, "verdict": "undecided", "pairs": pairs, "problems": problems}
    res = stats.paired(prog, prep, margin, seed)
    return {"metric": label, "verdict": "pass" if res["pass"] else "fail", "seed": seed, **res}


def evaluate(doc: dict, seed: int = DEFAULT_SEED) -> dict:
    s = compare(doc.get("sp_k6s"), MARGIN_S, seed, "SP-K6.S")
    ap = compare(doc.get("ap"), MARGIN_AP, seed, "AP-share", binary=True)
    sigma = doc.get("sigma_take")
    if (
        isinstance(sigma, bool)
        or not isinstance(sigma, int | float)
        or not math.isfinite(sigma)
        or sigma <= 0
    ):
        r = {
            "metric": "SP-K6.R",
            "verdict": "undecided",
            "problems": ["sigma_take missing or not finite > 0"],
        }
    else:
        r = compare(doc.get("sp_k6r"), MARGIN_R_SIGMA * sigma, seed, "SP-K6.R")
    f = _all([s, ap])
    q = _all([s, ap, r])
    return {"metrics": [s, ap, r], "F": f, "Q": q, "Q_note": Q_NOTE}


def _all(parts: list[dict]) -> str:
    v = [p["verdict"] for p in parts]
    if "undecided" in v:
        return "undecided" if "fail" not in v else "fail"
    return "fail" if "fail" in v else "pass"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.noninf", description=__doc__.split("\n")[0])
    ap.add_argument("input", type=Path)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = ap.parse_args(argv)
    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            raise ValueError("top level must be an object")
        out = evaluate(doc, args.seed)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
