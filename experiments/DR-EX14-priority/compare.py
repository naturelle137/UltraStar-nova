# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# ruff: noqa: E501
"""DR-EX14 priority (WP-M5-08): paired aggregation of the arm x condition runs and the decision
rule of README.md. Reads `$USN_WORK_DIR/runs/pri-<arm>-<bal|nobal>/chunks.jsonl`; writes
lyric-free aggregates (song ids: first 8 hex digits).

    uv run --project tools python experiments/DR-EX14-priority/compare.py [--out FILE.json]
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from pathlib import Path

from usn import syncrun

ARMS = ("nice19", "batch", "cgroup", "paused")
CONDS = ("bal", "nobal")
SCHEMA = "usn.dr-ex14-priority/0"
EFFECT_SHARE = 0.4  # README decision rule 2
LATE_RATE_MAX = 0.005  # rule 1: 95 % upper bound of the late rate (E41/#655)
MIN_PAIR_SHARE = 0.8  # rule 6: 8 of 10
STAGE1_STEP = 3


def load(root: Path, arm: str, cond: str) -> list[dict]:
    f = root / "runs" / f"pri-{arm}-{cond}" / "chunks.jsonl"
    return [json.loads(x) for x in f.read_text().splitlines() if x.strip()] if f.exists() else []


def k5_by_song(chunks: list[dict]) -> dict[str, dict]:
    """TL-K5 of the counted chunks (every completed pass), per song: events and exposure."""
    out: dict[str, dict] = {}
    for c in chunks:
        if c.get("eligible_k5_lc2"):
            o = out.setdefault(c["song_id"][:8], {"events": 0, "exposure_h": 0.0, "chunks": 0})
            o["events"] += c["events"]
            o["exposure_h"] += c["exposure_h"]
            o["chunks"] += 1
    return out


def k7_summary(chunks: list[dict]) -> dict:
    ok = {c["song_id"][:8]: c for c in chunks if c.get("eligible")}  # latest eligible per song
    q = [c["k7_q"] or {} for c in ok.values()]
    late = sum(x.get("late_events") or 0 for x in q)
    markers = sum(x.get("markers") or 0 for x in q)
    return {
        "songs": len(ok),
        "drift_ok": sum(bool(x.get("drift_ok")) for x in q),
        "display_ok": sum(bool(x.get("display_ok")) for x in q),
        "late_events": late,
        "late_non_isolated": sum(x.get("late_non_isolated") or 0 for x in q),
        "markers": markers,
        "late_rate_upper_95": syncrun.upper_bound(late, markers) if markers else None,
    }


def rtf_summary(chunks: list[dict]) -> dict:
    rtfs = [
        p["rtf"]
        for c in chunks
        if c.get("eligible")
        for p in c["lc2"]["preparations"]
        if p.get("finished") and p.get("rtf") is not None
    ]
    return {"n": len(rtfs), "p50": statistics.median(rtfs) if rtfs else None}


def event_moments(chunks: list[dict]) -> dict:
    """Counted TL-K5 events by time after play start: `start` (<= 1 s, the stream opens) or later."""
    t = [
        e["t_s"]
        for c in chunks
        if c.get("eligible_k5_lc2") and c.get("lc2")
        for e in c["lc2"].get("tl_k5_events", [])
    ]
    return {"start": sum(1 for x in t if x <= 1.0), "later": sum(1 for x in t if x > 1.0)}


def arm_cell(chunks: list[dict]) -> dict:
    k5 = k5_by_song(chunks)
    return {
        "chunks": len(chunks),
        "tl_k5": {
            "songs": len(k5),
            "event_songs": sum(1 for v in k5.values() if v["events"]),
            "events": sum(v["events"] for v in k5.values()),
            "exposure_h": round(sum(v["exposure_h"] for v in k5.values()), 3),
        },
        "event_moments": event_moments(chunks),
        "tl_k7": k7_summary(chunks),
        "sp_k8": rtf_summary(chunks),
        "worker_nice_observed": sorted(
            {n for c in chunks if c.get("lc2") for n in c["lc2"]["scope_sampler"]["worker_nice"]}
        ),
        "worker_cgroup": sorted(
            {
                g
                for c in chunks
                if c.get("lc2")
                for g in c["lc2"]["scope_sampler"].get("worker_cgroups", [])
            }
        ),
        "per_song_events": {s: v["events"] for s, v in sorted(k5.items())},
    }


def lc1_level(cell: dict) -> bool:
    """Rule 1: no TL-K5 event, TL-K7 drift and display on every counted song, late rule."""
    k7 = cell["tl_k7"]
    return bool(
        cell["tl_k5"]["songs"]
        and cell["tl_k5"]["events"] == 0
        and k7["songs"]
        and k7["drift_ok"] == k7["songs"]
        and k7["display_ok"] == k7["songs"]
        and k7["late_non_isolated"] == 0
        and (k7["late_rate_upper_95"] or 1) <= LATE_RATE_MAX
    )


def paired(a: dict[str, int], b: dict[str, int]) -> dict:
    """Songs present in both: n, event songs of each, songs better and worse in `a` than in `b`."""
    both = sorted(set(a) & set(b))
    return {
        "n": len(both),
        "event_songs_arm": sum(1 for s in both if a[s]),
        "event_songs_shipped": sum(1 for s in both if b[s]),
        "arm_fewer": sum(1 for s in both if a[s] < b[s]),
        "arm_more": sum(1 for s in both if a[s] > b[s]),
    }


def effect(p: dict) -> bool:
    """Rule 2 on the pairs: event songs down by >= 40 % of n; worse songs <= half of better."""
    return (
        p["n"] > 0
        and p["event_songs_shipped"] - p["event_songs_arm"] >= EFFECT_SHARE * p["n"]
        and p["arm_more"] <= p["arm_fewer"] / 2
    )


def build(root: Path, n_songs: int) -> dict:
    cells = {c: {a: arm_cell(load(root, a, c)) for a in ARMS} for c in CONDS}
    out: dict = {"schema": SCHEMA, "cells": cells, "pairs": {}, "verdict": {}}
    for c in CONDS:
        ship = cells[c]["nice19"]["per_song_events"]
        for a in ARMS[1:]:
            cell = cells[c][a]
            p = paired(cell["per_song_events"], ship)
            rs, ra = cells[c]["nice19"]["sp_k8"]["p50"], cell["sp_k8"]["p50"]
            out["pairs"][f"{a}/{c}"] = p | {
                "coverage_ok": p["n"] >= MIN_PAIR_SHARE * n_songs,
                "lc1_level": lc1_level(cell),
                "effect": effect(p),
                "rtf_ratio_to_shipped": round(ra / rs, 3) if ra and rs else None,
            }
    cands = [a for a in ARMS[1:] if a != "paused"]
    ref = {c: lc1_level(cells[c]["paused"]) for c in CONDS}
    out["verdict"] = {"paused_lc1_level": ref, "stage_songs": n_songs}
    for tier in ("lc1_level", "effect"):
        ok = [
            a
            for a in cands
            if all(
                out["pairs"][f"{a}/{c}"][tier] and out["pairs"][f"{a}/{c}"]["coverage_ok"]
                for c in CONDS
            )
        ]
        ok.sort(
            key=lambda a: max(out["pairs"][f"{a}/{c}"]["rtf_ratio_to_shipped"] or 9 for c in CONDS)
        )
        out["verdict"][tier] = ok
    return out


def table(doc: dict) -> str:
    rows = ["| Arm | Cond | Counted songs | Events | Event songs | Exposure h | vs shipped (n, fewer, more) | RTF p50 (n) | TL-K7 drift/display ok, late | LC-1 level | Effect |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]  # fmt: skip
    for c in CONDS:
        for a in ARMS:
            x = doc["cells"][c][a]
            k5, k7, k8 = x["tl_k5"], x["tl_k7"], x["sp_k8"]
            p = doc["pairs"].get(f"{a}/{c}")
            pv = f"{p['n']}, {p['arm_fewer']}, {p['arm_more']}" if p else "-"
            lv = ("yes" if p["lc1_level"] else "no") if p else "-"
            ef = ("yes" if p["effect"] else "no") if p else "-"
            rtf = f"{k8['p50']:.2f} ({k8['n']})" if k8["p50"] else "-"
            rows.append(
                f"| {a} | {c} | {k5['songs']} | {k5['events']} | {k5['event_songs']} | {k5['exposure_h']} | {pv} | {rtf} "
                f"| {k7['drift_ok']}/{k7['display_ok']} of {k7['songs']}, {k7['late_events']} | {lv} | {ef} |"
            )
    return "\n".join(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    ap.add_argument("--songs", type=int, default=10, help="songs of the stage (coverage rule)")
    ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    root = Path(os.environ["USN_WORK_DIR"])
    doc = build(root, a.songs)
    if a.out:
        a.out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(table(doc) if a.table else json.dumps(doc["verdict"] | {"pairs": doc["pairs"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
