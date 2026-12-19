# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX14 process (WP-M5-10): paired aggregation of the arm x condition runs and the decision
rule of README.md. Reads `$USN_WORK_DIR/runs/<run>/chunks.jsonl` (`proc-<arm>-<bal|nobal>`, and
for `real`/`capped` with ballast also the runs of #749 §7); writes lyric-free aggregates (song ids:
first 8 hex digits).

    uv run --project tools python experiments/DR-EX14-process/compare.py [--out FILE.json] [--table]
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from pathlib import Path

from usn import syncrun

ARMS = ("real", "capped", "pause-in-product", "core-limit")
CANDIDATES = ("pause-in-product", "core-limit")
SHIPPED = "capped"
CONDS = ("bal", "nobal")
SCHEMA = "usn.dr-ex14-process/0"
# runs of #749 §7 (lc2-md2-tlk5-749): the unlimited reference and the repeat check of `capped`
EXTERNAL = {
    ("real", "bal"): ("lc2v-real", "lc2u-real"),
    ("capped", "bal", "check"): ("lc2v-capped", "lc2u-capped"),
}
LATE_RATE_MAX = 0.005  # rule 1: 95 % upper bound of the late rate (E41/#655)
MIN_EVENTS_SHIPPED = 4  # rule 2
RTF_RATIO_MAX = 2.0  # rule 3 (a)
SONGS_RATIO_MIN = 0.5  # rule 3 (c), at phi 0.5
PLAY_SHARES = (0.5, 0.8)
CHECK_DIFF_MAX = 3  # rule 5


def load_runs(root: Path, runs: tuple[str, ...]) -> list[dict]:
    out: list[dict] = []
    for r in runs:
        f = root / "runs" / r / "chunks.jsonl"
        if f.exists():
            out += [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
    return out


def cell_runs(arm: str, cond: str) -> tuple[str, ...]:
    # `-r2`: second round for cells whose tries of the first were used up on a busy host
    return (*EXTERNAL.get((arm, cond), ()), f"proc-{arm}-{cond}", f"proc-{arm}-{cond}-r2")


def first_per_song(chunks: list[dict], key: str) -> dict[str, dict]:
    """One chunk per song: the first that counts (README: repetition 1)."""
    out: dict[str, dict] = {}
    for c in chunks:
        if c.get(key):
            out.setdefault(c["song_id"][:8], c)
    return out


def k5_chunks(chunks: list[dict]) -> list[dict]:
    """Every TL-K5-counted chunk, repeats of a song included (rule 1)."""
    return [c for c in chunks if c.get("eligible_k5_lc2")]


def k5_by_song(chunks: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for c in k5_chunks(chunks):
        v = out.setdefault(
            c["song_id"][:8], {"chunks": 0, "events": 0, "exposure_h": 0.0}
        )
        v["chunks"] += 1
        v["events"] += c["events"]
        v["exposure_h"] += c["exposure_h"]
    return out


def k7_summary(chunks: list[dict]) -> dict:
    ok = first_per_song(chunks, "eligible")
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


def preps(chunks: list[dict]) -> list[dict]:
    return [
        p
        for c in first_per_song(chunks, "eligible").values()
        for p in c["lc2"]["preparations"]
        if p.get("finished") and p.get("rtf") is not None
    ]


def med(x: list[float]) -> float | None:
    return statistics.median(x) if x else None


def rtf_summary(chunks: list[dict]) -> dict:
    ps = preps(chunks)
    inside = [p for p in ps if (p.get("overlap") or 0) >= 0.5]
    outside = [p for p in ps if p.get("overlap") == 0]

    def part(rows: list[dict]) -> dict:
        return {
            "n": len(rows),
            "rtf": med([p["rtf"] for p in rows]),
            "audio_s": med([p["audio_s"] for p in rows if p.get("audio_s")]),
        }

    return {
        "n": len(ps),
        "p50": med([p["rtf"] for p in ps]),
        "in_play": part(inside),
        "after_play": part(outside),
    }


def songs_per_hour(rtf: dict, phi: float, paused: bool) -> float | None:
    """Rule 3 (c): songs prepared per hour at play share `phi`; a paused model prepares nothing in play."""
    out, inn = rtf["after_play"], rtf["in_play"]
    length = out["audio_s"] or inn["audio_s"]
    if not out["rtf"] or not length:
        return None
    rate_in = (
        0.0
        if paused
        else (1 / (inn["rtf"] * length) if inn["rtf"] and inn["audio_s"] else None)
    )
    if rate_in is None:
        return None
    return round(3600 * ((1 - phi) / (out["rtf"] * length) + phi * rate_in), 2)


def rtf_outside_play(paused: list[dict]) -> dict:
    """RTF_out of rule 3 (c), one value per condition for every arm: the time of the
    `pause-in-product` preparations outside the play window over their audio length. The worker
    is stopped in play, and outside play every arm runs the same worker."""
    ps = [p for p in preps(paused) if p.get("overlap") is not None and p["overlap"] < 1]
    return {
        "n": len(ps),
        "rtf": med([p["rtf"] * (1 - p["overlap"]) for p in ps]),
        "audio_s": med([p["audio_s"] for p in ps if p.get("audio_s")]),
    }


def event_moments(chunks: list[dict]) -> dict:
    t = [
        e["t_s"]
        for c in k5_chunks(chunks)
        if c.get("lc2")
        for e in c["lc2"].get("tl_k5_events", [])
    ]
    return {
        "start": sum(1 for x in t if x <= 1.0),
        "later": sum(1 for x in t if x > 1.0),
    }


def arm_cell(chunks: list[dict], arm: str, outside: dict | None = None) -> dict:
    k5 = k5_by_song(chunks)
    rtf = rtf_summary(chunks) | ({"after_play": outside} if outside else {})
    return {
        "chunks": len(chunks),
        "builds": sorted({str(c.get("commit")) for c in chunks}),
        "tl_k5": {
            "songs": len(k5),
            "event_songs": sum(1 for v in k5.values() if v["events"]),
            "events": sum(v["events"] for v in k5.values()),
            "exposure_h": round(sum(v["exposure_h"] for v in k5.values()), 3),
        },
        "event_moments": event_moments(chunks),
        "tl_k7": k7_summary(chunks),
        "sp_k8": rtf,
        "songs_per_play_hour": {
            str(p): songs_per_hour(rtf, p, arm == "pause-in-product")
            for p in PLAY_SHARES
        },
        "per_song_events": {s: v["events"] for s, v in sorted(k5.items())},
        "per_song_chunks": {s: v["chunks"] for s, v in sorted(k5.items())},
    }


def lc1_level(cell: dict) -> bool:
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


def per_chunk(cell: dict) -> dict[str, float]:
    """Events per TL-K5-counted chunk of each song: pairs with unequal chunk counts (rule 2)."""
    return {
        s: n / cell["per_song_chunks"][s] for s, n in cell["per_song_events"].items()
    }


def paired(cell_a: dict, cell_b: dict) -> dict:
    a, b = per_chunk(cell_a), per_chunk(cell_b)
    both = sorted(set(a) & set(b))
    return {
        "n": len(both),
        "events_arm": round(sum(a[s] for s in both), 6),
        "events_shipped": round(sum(b[s] for s in both), 6),
        "event_songs_arm": sum(1 for s in both if a[s]),
        "event_songs_shipped": sum(1 for s in both if b[s]),
        "arm_fewer": sum(1 for s in both if a[s] < b[s]),
        "arm_more": sum(1 for s in both if a[s] > b[s]),
    }


def effect(p: dict) -> bool:
    """Rule 2 on the pairs."""
    return (
        p["events_shipped"] >= MIN_EVENTS_SHIPPED
        and p["events_arm"] * 2 <= p["events_shipped"]
        and p["arm_more"] <= p["arm_fewer"] / 2
    )


def ratio(a: float | None, b: float | None) -> float | None:
    return round(a / b, 3) if a and b else None


def build(root: Path, n_songs: int = 30) -> dict:
    outside = {
        c: rtf_outside_play(load_runs(root, cell_runs("pause-in-product", c)))
        for c in CONDS
    }
    cells = {
        c: {a: arm_cell(load_runs(root, cell_runs(a, c)), a, outside[c]) for a in ARMS}
        for c in CONDS
    }
    check = {
        "capped_749": arm_cell(
            load_runs(root, EXTERNAL[("capped", "bal", "check")]), "capped"
        )
    }
    out: dict = {
        "schema": SCHEMA,
        "cells": cells,
        "pairs": {},
        "verdict": {},
        "repeat_check": {},
    }
    for c in CONDS:
        ship = cells[c][SHIPPED]
        real = cells[c]["real"]
        for a in ARMS:
            if a == SHIPPED:
                continue
            cell = cells[c][a]
            p = paired(cell, ship)
            rtf_a, rtf_s, rtf_r = (
                cell["sp_k8"]["p50"],
                ship["sp_k8"]["p50"],
                real["sp_k8"]["p50"],
            )
            sph = {
                k: ratio(cell["songs_per_play_hour"][k], ship["songs_per_play_hour"][k])
                for k in cell["songs_per_play_hour"]
            }
            ratio_a = ratio(rtf_a, rtf_s)
            affordable = bool(
                ratio_a is not None
                and ratio_a <= RTF_RATIO_MAX
                and (sph.get("0.5") or 0) >= SONGS_RATIO_MIN
            )
            out["pairs"][f"{a}/{c}"] = p | {
                "coverage_ok": covered(p, cell, ship, n_songs),
                "lc1_level": lc1_level(cell),
                "effect": effect(p),
                "rtf_ratio_to_shipped": ratio_a,
                "preparation_time_lost_to_play": round(1 - rtf_r / rtf_a, 3)
                if rtf_r and rtf_a
                else None,
                "songs_per_play_hour_ratio_to_shipped": sph,
                "affordable": affordable,
                "later_events_zero": cell["event_moments"]["later"] == 0
                and cell["tl_k5"]["songs"] > 0,
            }
    for c in CONDS:  # the remaining pairing of #749
        p = paired(cells[c]["real"], cells[c][SHIPPED])
        out["pairs"][f"real/{c}"] = p | {
            "coverage_ok": covered(p, cells[c]["real"], cells[c][SHIPPED], n_songs),
            "rtf_ratio_to_shipped": ratio(
                cells[c]["real"]["sp_k8"]["p50"], cells[c][SHIPPED]["sp_k8"]["p50"]
            )
        }
    p = paired(cells["bal"][SHIPPED], check["capped_749"])
    out["repeat_check"] = p | {
        "event_diff": abs(p["events_arm"] - p["events_shipped"]),
        "songs_diff": abs(p["event_songs_arm"] - p["event_songs_shipped"]),
        "ok": abs(p["events_arm"] - p["events_shipped"]) <= CHECK_DIFF_MAX
        and abs(p["event_songs_arm"] - p["event_songs_shipped"]) <= CHECK_DIFF_MAX,
    }
    out["verdict"] = verdict(out["pairs"], n_songs)
    return out


def covered(p: dict, cell: dict, ship: dict, n_songs: int) -> bool:
    """Rule 6: every song paired and with an eligible chunk in both cells."""
    return min(p["n"], cell["tl_k7"]["songs"], ship["tl_k7"]["songs"]) >= n_songs


def verdict(pairs: dict, n_songs: int) -> dict:
    """Rule 4: needs both conditions complete for all arms; else nothing is decided."""
    complete = all(p["coverage_ok"] for p in pairs.values())
    tiers: dict[str, list[str]] = {"lc1_level": [], "effect": []}
    for a in CANDIDATES if complete else ():
        rows = [pairs[f"{a}/{c}"] for c in CONDS]
        if not all(r["affordable"] for r in rows):
            continue
        if all(r["lc1_level"] for r in rows):
            tiers["lc1_level"].append(a)
        # a condition where `capped` is at the floor can show no effect, only harm
        resolved = [r for r in rows if r["events_shipped"] >= MIN_EVENTS_SHIPPED]
        floor = [r for r in rows if r["events_shipped"] < MIN_EVENTS_SHIPPED]
        if (
            resolved
            and all(r["effect"] for r in resolved)
            and all(r["events_arm"] <= r["events_shipped"] for r in floor)
        ):
            tiers["effect"].append(a)
    for names in tiers.values():
        names.sort(
            key=lambda a: max(pairs[f"{a}/{c}"]["rtf_ratio_to_shipped"] for c in CONDS)
        )
    return tiers | {"complete": complete, "songs": n_songs}


def table(doc: dict) -> str:
    rows = ["| Arm | Cond | Counted songs | Events | Event songs | Exposure h | Start / later | vs shipped (n, fewer, more) | RTF p50 (n) | TL-K7 drift/display ok, late | LC-1 level | Effect | Cost ratio (RTF; songs/h at 0.5) |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]  # fmt: skip
    for c in CONDS:
        for a in ARMS:
            x = doc["cells"][c][a]
            k5, k7, k8, mo = x["tl_k5"], x["tl_k7"], x["sp_k8"], x["event_moments"]
            p = doc["pairs"].get(f"{a}/{c}")
            pv = f"{p['n']}, {p['arm_fewer']}, {p['arm_more']}" if p else "-"
            lv = ("yes" if p["lc1_level"] else "no") if p and "lc1_level" in p else "-"
            ef = ("yes" if p["effect"] else "no") if p and "effect" in p else "-"
            rtf = f"{k8['p50']:.2f} ({k8['n']})" if k8["p50"] else "-"
            cost = (
                f"{p['rtf_ratio_to_shipped']}; {p['songs_per_play_hour_ratio_to_shipped'].get('0.5')}"
                if p and "songs_per_play_hour_ratio_to_shipped" in p
                else "-"
            )
            rows.append(
                f"| {a} | {c} | {k5['songs']} | {k5['events']} | {k5['event_songs']} | {k5['exposure_h']} | {mo['start']} / {mo['later']} | {pv} | {rtf} "
                f"| {k7['drift_ok']}/{k7['display_ok']} of {k7['songs']}, {k7['late_events']} | {lv} | {ef} | {cost} |"
            )
    return "\n".join(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    ap.add_argument(
        "--songs", type=int, default=30, help="songs of the stage (coverage rule)"
    )
    ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    doc = build(Path(os.environ["USN_WORK_DIR"]), a.songs)
    if a.out:
        a.out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(
        table(doc)
        if a.table
        else json.dumps(
            doc["verdict"]
            | {"pairs": doc["pairs"], "repeat_check": doc["repeat_check"]},
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
