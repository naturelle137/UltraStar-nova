# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""OQ-30 recomputation: SP-K4 syllable share over all vs text syllables from the frozen st3a-l1 rows.
Run: with-corpus uv run --project tools python experiments/OQ28-30-kpi-versions/oq30.py"""

import json, statistics, sys

from usn import stats
from usn.paths import resolve

r = [
    json.loads(l)
    for l in open(str(resolve("USN_WORK_DIR") / "runs/st3a-l1/results.jsonl"))
    if l.strip()
]
out = {}
for lang in ("en", "de"):
    rows = [
        x["methods"]["ctc/spleeter"]
        for x in r
        if x["language"] == lang and "ctc/spleeter" in x["methods"]
    ]
    for key in ("syllable_share", "text_syllable_share"):
        v = [x[key] for x in rows]
        b = stats.bootstrap([[a] for a in v], stats.mean, 20261204, 2000)
        out[f"{lang}/{key}"] = {
            "n": len(v),
            "mean": round(stats.mean(v), 4),
            "ci": [round(b["lower"], 4), round(b["upper"], 4)],
            "lb1s": round(b["one_sided_lower"], 4),
            "songs_ge_0.80": sum(a >= 0.8 for a in v),
        }
    tot = sum(x["n_syllables"] for x in rows)
    rule = sum(x["by_rule"] for x in rows)
    out[f"{lang}/by_rule_share"] = round(rule / tot, 4)
    out[f"{lang}/syllables"] = tot
    d = [x["text_syllable_share"] - x["syllable_share"] for x in rows]
    out[f"{lang}/diff_text_minus_all_mean"] = round(stats.mean(d), 4)
    out[f"{lang}/songs_changing_pass_0.80"] = sum(
        (x["text_syllable_share"] >= 0.8) != (x["syllable_share"] >= 0.8) for x in rows
    )
print(json.dumps(out, indent=1))
