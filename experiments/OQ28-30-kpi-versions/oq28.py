# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""OQ-28 recomputation (disposable, ADR-0022): SP-K1 (a) level-adjusted VLI from the frozen st1-l1 rows.
Run: with-corpus uv run --project tools python experiments/OQ28-30-kpi-versions/oq28.py"""

import json, statistics, sys, math

from usn import stats
from usn.paths import resolve

rows = [
    json.loads(l)
    for l in open(str(resolve("USN_WORK_DIR") / "runs/st1-l1-dev60/results.jsonl"))
    if l.strip()
]
by = {}
for r in rows:
    by.setdefault(r["method"], {})[r["id"]] = r
ids = sorted(by["mask"])
M = ["centre", "mask", "spleeter", "htdemucs", "umxhq"]
adj = {
    m: {i: by[m][i]["vli_db"] - by[m][i]["off_note_level_db"] for i in ids} for m in M
}
raw = {m: {i: by[m][i]["vli_db"] for i in ids} for m in M}
lvl = {m: {i: by[m][i]["off_note_level_db"] for i in ids} for m in M}


def ci(v):
    b = stats.bootstrap([[x] for x in v], stats.mean, 1, 2000)
    return round(b["lower"], 2), round(b["upper"], 2)


out = {"n": len(ids), "rows": len(rows)}
for name, d in (("raw", raw), ("adj", adj)):
    o = {}
    for m in M:
        v = [d[m][i] for i in ids]
        o[m] = {
            "mean": round(statistics.mean(v), 2),
            "ci": ci(v),
            "median": round(statistics.median(v), 2),
        }
    out[name] = o


def paired(d, a, b):
    v = [d[a][i] - d[b][i] for i in ids]
    s = stats.bootstrap([[x] for x in v], stats.mean, 1, 2000)
    # one-sided 95 upper bound: 90% two-sided upper => approximate via percentile of resamples
    import random

    rng = random.Random(1)
    n = len(v)
    ms = sorted(sum(v[rng.randrange(n)] for _ in range(n)) / n for _ in range(2000))
    return {
        "mean": round(statistics.mean(v), 2),
        "ci": (round(s["lower"], 2), round(s["upper"], 2)),
        "upper1s": round(ms[int(0.95 * 2000) - 1], 2),
        "median": round(statistics.median(v), 2),
        "better": sum(x < 0 for x in v),
    }


out["paired_adj"] = {
    f"{a}-{b}": paired(adj, a, b)
    for a, b in (
        ("centre", "mask"),
        ("mask", "centre"),
        ("spleeter", "mask"),
        ("spleeter", "centre"),
        ("htdemucs", "mask"),
        ("htdemucs", "centre"),
        ("umxhq", "mask"),
        ("umxhq", "centre"),
    )
}
# 5 muted songs
muted = [i for i in ids if lvl["mask"][i] < -30]
out["muted_n"] = len(muted)
out["muted_adj_mask_centre"] = [
    (round(adj["mask"][i], 1), round(adj["centre"][i], 1), round(raw["mask"][i], 1))
    for i in muted
]
out["adj_range"] = {
    m: (round(min(adj[m].values()), 1), round(max(adj[m].values()), 1)) for m in M
}
# level-loss cap
for cap in (3, 6):
    out[f"level_loss_gt_{cap}dB_songs"] = {
        m: sum(lvl[m][i] < -cap for i in ids) for m in M
    }
# gate variant: candidate fails song if level loss > cap; raw VLI over songs passing for all
# sensitivity: median paired, n=55 w/o muted
nm = [i for i in ids if i not in muted]
for a in ("spleeter", "htdemucs", "umxhq"):
    v = [adj[a][i] - adj["mask"][i] for i in nm]
    out[f"adj_{a}-mask_no_muted_mean"] = round(statistics.mean(v), 2)
    v = [adj[a][i] - adj["mask"][i] for i in ids]
    out[f"adj_{a}-mask_median"] = round(statistics.median(v), 2)
print(json.dumps(out, indent=1))
