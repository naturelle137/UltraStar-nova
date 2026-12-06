# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2|
import json, statistics, sys

sys.path.insert(0, "experiments/DR-EX08-st2")
import st2
from usn import metrics
from usn.paths import resolve

chosen, info = st2.songs()
rdir = resolve("USN_WORK_DIR") / "runs" / "st2-l1-dev"
refs = {r["id"]: st2.reference(r) for r in chosen}
rows = {
    r["id"]: json.loads((rdir / "songs" / f"{r['id']}.json").read_text())
    for r in chosen
}
out = {"n": len(chosen)}
for src, var in (
    ("spleeter", "voiced"),
    ("spleeter", "base"),
    ("mask", "voiced"),
    ("mix", "voiced"),
):
    per = {}
    for i in rows:
        ref, _ = refs[i]
        gen = rows[i]["sources"][src]["notes"][var]
        per[i] = metrics.sp_k3_song(ref, gen)
    rec = [p["onset_recall"] or 0.0 for p in per.values()]

    def med(vals):
        v = [float("inf") if x is None else x for x in vals]
        m = statistics.median(v)
        return None if m == float("inf") else round(m, 1)

    res = {
        "recall_mean": round(statistics.mean(rec), 3),
        "recall_median": round(statistics.median(rec), 3),
        "recall_q": [round(x, 3) for x in statistics.quantiles(rec, n=4)],
        "i_all": med([p["median_abs_onset_ms"] for p in per.values()]),
        "ii_all": med([p["abs_gap_error_ms"] for p in per.values()]),
        "songs_i_le36": sum(
            p["median_abs_onset_ms"] is not None and p["median_abs_onset_ms"] <= 36
            for p in per.values()
        ),
        "songs_both": sum(
            p["median_abs_onset_ms"] is not None
            and p["median_abs_onset_ms"] <= 36
            and p["abs_gap_error_ms"] <= 25
            for p in per.values()
        ),
    }
    for rho in (0.3, 0.5, 0.7, 0.8):
        cov = {i: p for i, p in per.items() if (p["onset_recall"] or 0) >= rho}
        res[f"rho{rho}"] = {
            "covered": len(cov),
            "i_rank_above": med(
                [
                    p["median_abs_onset_ms"]
                    if (p["onset_recall"] or 0) >= rho
                    else None
                    for p in per.values()
                ]
            ),
            "ii_rank_above": med(
                [
                    p["abs_gap_error_ms"] if (p["onset_recall"] or 0) >= rho else None
                    for p in per.values()
                ]
            ),
            "songs_pass_both_and_cov": sum(
                (p["onset_recall"] or 0) >= rho
                and p["median_abs_onset_ms"] is not None
                and p["median_abs_onset_ms"] <= 36
                and p["abs_gap_error_ms"] <= 25
                for p in per.values()
            ),
        }
    # songs within 36/25 despite recall<0.5
    res["pass_both_recall_lt_0.5"] = sum(
        (p["onset_recall"] or 0) < 0.5
        and p["median_abs_onset_ms"] is not None
        and p["median_abs_onset_ms"] <= 36
        and p["abs_gap_error_ms"] <= 25
        for p in per.values()
    )
    # corr of n_matched share with recall
    res["matched_over_ref_median"] = round(
        statistics.median(p["n_matched"] / p["n_ref"] for p in per.values()), 3
    )
    out[f"{src}/{var}"] = res
print(json.dumps(out, indent=1))
