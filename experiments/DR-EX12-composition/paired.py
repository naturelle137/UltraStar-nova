# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX12 (WP-M4-05): paired song-level comparison of the arms scored by `usn.chainscore`.

  uv run --project tools python experiments/DR-EX12-composition/paired.py SCORING_RUN OUT.json [pr2 [EVAL_ONLY,...]]
Rules: README.md rule 3 (median of the per-song difference to the baseline arm, two-sided 95 %
song bootstrap CI, 2000 resamples, seed 20261214; minimum effect 0.03). Aggregates only.
"""

import json
import sys
from pathlib import Path

from usn import stats
from usn.paths import resolve

BASELINE = "seq-stem"
DECIDING = "ratio_md"  # SP-K6.S, metrics.md form
DIAG = ("ratio", "k2", "onset_f", "outside", "cover", "k3i")
MIN_EFFECT = 0.03
SEED = 20261214


def by_arm(rows: list[dict]) -> dict[str, dict[str, dict]]:
    out: dict[str, dict[str, dict]] = {}
    for r in rows:
        out.setdefault(r["arm"], {})[r["id"]] = r
    return out


def compare(base: dict[str, dict], arm: dict[str, dict], key: str) -> dict:
    ids = sorted(set(base) & set(arm))
    d = [arm[i][key] - base[i][key] for i in ids]
    b = stats.bootstrap([[x] for x in d], stats.median, SEED)
    return {
        "n": len(ids),
        "median_difference": stats.median(d),
        "median_difference_ci95": [b["lower"], b["upper"]],
        "mean_difference": stats.mean(d),
        "difference_of_medians": stats.median([arm[i][key] for i in ids])
        - stats.median([base[i][key] for i in ids]),
        "songs_better": sum(x > 0 for x in d),
        "songs_worse": sum(x < 0 for x in d),
    }


def verdict(c: dict) -> str:
    if c["median_difference"] >= MIN_EFFECT and c["median_difference_ci95"][0] > 0:
        return "effect"
    if c["median_difference"] <= -MIN_EFFECT and c["median_difference_ci95"][1] < 0:
        return "worse by the minimum effect"
    return "no effect"


PR1_PAIRS = (("seq-mix", "seq-stem"), ("joint-mix", "joint-stem"), ("joint-stem", "seq-stem"),
             ("joint-mix", "seq-mix"), ("stem-clean", "seq-stem"))  # fmt: skip
PR2_PAIRS = (("phrase-rsyl", "phrase"), ("phrase-rsyl", "rsyl"), ("ctc-gate", "ctc-lines"),
             ("ctc-rsyl", "ctc-gate"))  # fmt: skip


def build(rows: list[dict], pairs=PR1_PAIRS, eval_only=()) -> dict:
    arms = by_arm(rows)
    base = arms[BASELINE]
    out = {"eval_only": sorted(eval_only), "baseline": BASELINE, "deciding": DECIDING, "min_effect": MIN_EFFECT, "arms": {}}
    for name, a in sorted(arms.items()):
        own = {
            k: {"median": stats.median([r[k] for r in a.values()]),
                "mean": stats.mean([r[k] for r in a.values()])}
            for k in (DECIDING, *DIAG)
        }  # fmt: skip
        entry = {"n_scored": len(a), "values": own}
        if name != BASELINE:
            entry["vs_baseline"] = {k: compare(base, a, k) for k in (DECIDING, *DIAG)}
            entry["verdict"] = verdict(entry["vs_baseline"][DECIDING])
            entry["eval_only"] = name in eval_only
        out["arms"][name] = entry
    if eval_only and eval_only[0] in arms:  # control on the songs of the eval-only subset (README rule 7)
        ids = set(arms[eval_only[0]])
        sub = {n: {i: r for i, r in a.items() if i in ids} for n, a in arms.items()}
        out["subset_control"] = {
            "n": len(ids),
            "arms": {n: {"median": stats.median([r[DECIDING] for r in a.values()]),
                         **({"vs_baseline": compare(sub[BASELINE], a, DECIDING)} if n != BASELINE else {})}
                     for n, a in sorted(sub.items())},
        }  # fmt: skip
    out["contrasts"] = {
        f"{x} vs {y}": compare(arms[y], arms[x], DECIDING) for x, y in pairs if x in arms
    }
    return out


def main(argv: list[str]) -> int:
    run, dest = argv[:2]
    pr2 = len(argv) > 2 and argv[2] == "pr2"
    eval_only = tuple(argv[3].split(",")) if len(argv) > 3 else ()
    path = resolve("USN_WORK_DIR") / "runs" / run / "results.jsonl"
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    Path(dest).write_text(json.dumps(build(rows, PR2_PAIRS if pr2 else PR1_PAIRS, eval_only), indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
