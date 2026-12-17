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
MIN_PAIRS = 24  # rule 6: of 30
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
    return (*EXTERNAL.get((arm, cond), ()), f"proc-{arm}-{cond}")


def first_per_song(chunks: list[dict], key: str) -> dict[str, dict]:
    """One chunk per song: the first that counts (README: repetition 1)."""
    out: dict[str, dict] = {}
    for c in chunks:
        if c.get(key):
            out.setdefault(c["song_id"][:8], c)
    return out


def k5_by_song(chunks: list[dict]) -> dict[str, dict]:
    return {
        s: {"events": c["events"], "exposure_h": c["exposure_h"]}
        for s, c in first_per_song(chunks, "eligible_k5_lc2").items()
    }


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


def event_moments(chunks: list[dict]) -> dict:
    t = [
        e["t_s"]
        for c in first_per_song(chunks, "eligible_k5_lc2").values()
        if c.get("lc2")
        for e in c["lc2"].get("tl_k5_events", [])
    ]
    return {
        "start": sum(1 for x in t if x <= 1.0),
        "later": sum(1 for x in t if x > 1.0),
    }


def arm_cell(chunks: list[dict], arm: str) -> dict:
    k5 = k5_by_song(chunks)
    rtf = rtf_summary(chunks)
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


def paired(a: dict[str, int], b: dict[str, int]) -> dict:
    both = sorted(set(a) & set(b))
    return {
        "n": len(both),
        "events_arm": sum(a[s] for s in both),
        "events_shipped": sum(b[s] for s in both),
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
    cells = {
        c: {a: arm_cell(load_runs(root, cell_runs(a, c)), a) for a in ARMS}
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
            p = paired(cell["per_song_events"], ship["per_song_events"])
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
                "coverage_ok": p["n"] >= MIN_PAIRS and p["n"] >= 0.8 * n_songs,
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
        p = paired(
            cells[c]["real"]["per_song_events"], cells[c][SHIPPED]["per_song_events"]
        )
        out["pairs"][f"real/{c}"] = p | {
            "rtf_ratio_to_shipped": ratio(
                cells[c]["real"]["sp_k8"]["p50"], cells[c][SHIPPED]["sp_k8"]["p50"]
            )
        }
    fresh, old = (
        cells["bal"][SHIPPED]["per_song_events"],
        check["capped_749"]["per_song_events"],
    )
    p = paired(fresh, old)
    out["repeat_check"] = p | {
        "event_diff": abs(p["events_arm"] - p["events_shipped"]),
        "songs_diff": abs(p["event_songs_arm"] - p["event_songs_shipped"]),
        "ok": abs(p["events_arm"] - p["events_shipped"]) <= CHECK_DIFF_MAX
        and abs(p["event_songs_arm"] - p["event_songs_shipped"]) <= CHECK_DIFF_MAX,
    }
    out["verdict"]["stage_songs"] = n_songs
    for tier in ("lc1_level", "effect"):
        ok = [
            a for a in CANDIDATES
            if all(out["pairs"][f"{a}/{c}"][tier] and out["pairs"][f"{a}/{c}"]["coverage_ok"] and out["pairs"][f"{a}/{c}"]["affordable"] for c in CONDS_RUN(cells))
        ]  # fmt: skip
        ok.sort(
            key=lambda a: max(
                out["pairs"][f"{a}/{c}"]["rtf_ratio_to_shipped"] or 9
                for c in CONDS_RUN(cells)
            )
        )
        out["verdict"][tier] = ok
    out["verdict"]["conditions"] = list(CONDS_RUN(cells))
    return out


def CONDS_RUN(cells: dict) -> tuple[str, ...]:
    """Conditions with data for the candidates: stage 1 alone is the ballast condition."""
    return tuple(
        c for c in CONDS if any(cells[c][a]["tl_k5"]["songs"] for a in CANDIDATES)
    ) or ("bal",)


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
