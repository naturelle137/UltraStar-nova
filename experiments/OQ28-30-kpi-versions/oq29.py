# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""OQ-29 recomputation: onset recall, candidate coverage forms and the coverage-guard check (SP-K2 vs sparse generators).
Run from the repository root: with-corpus uv run --project tools python experiments/OQ28-30-kpi-versions/oq29.py"""

import json, statistics, sys

sys.path.insert(0, "experiments/DR-EX08-st2")
import st2
from usn import metrics

chosen, _ = st2.songs()
refs = {r["id"]: st2.reference(r)[0] for r in chosen}
out = {}
for k in (1, 2, 4, 10):
    songs = [{"id": i, "ref": r, "gen": r[::k]} for i, r in refs.items()]
    k2, k3 = metrics.sp_k2(songs), metrics.sp_k3(songs)
    out[f"every_{k}th_exact"] = {
        "k2_match_macro": round(k2["macro"]["match"]["mean"], 3)
        if "mean" in k2["macro"]["match"]
        else k2["macro"]["match"],
        "k3_i_median": k3["median_over_songs"]["median_abs_onset_ms"]["value"],
        "k3_ii_median": k3["median_over_songs"]["abs_gap_error_ms"]["value"],
        "onset_recall_median": round(
            statistics.median(p["onset_recall"] for p in k3["per_song"].values()), 3
        ),
    }
# real: K2 match of the 2 songs passing K3 (spleeter/voiced)

from usn.paths import resolve

rdir = resolve("USN_WORK_DIR") / "runs" / "st2-l1-dev"
rows = {i: json.loads((rdir / "songs" / f"{i}.json").read_text()) for i in refs}
songs = [
    {"id": i, "ref": refs[i], "gen": rows[i]["sources"]["spleeter"]["notes"]["voiced"]}
    for i in refs
]
k2, k3 = metrics.sp_k2(songs), metrics.sp_k3(songs)
ps = [(k3["per_song"][i], k2["per_song"][i]) for i in refs]
ok = [
    (round(a["onset_recall"], 2), round(b["match"], 2))
    for a, b in ps
    if a["median_abs_onset_ms"] is not None
    and a["median_abs_onset_ms"] <= 36
    and a["abs_gap_error_ms"] <= 25
]
out["real_spleeter_voiced_songs_passing_k3_(recall,k2match)"] = ok
out["real_k2_macro"] = k2["macro"]["match"]
print(json.dumps(out, indent=1))
