# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX14 verdict (WP-M5-11): the rules of README.md applied to the runs `ver-lc0` (row 5) and
`ver-lc2`, `ver-lc2-r2` (row 6) under `$USN_WORK_DIR/runs/`. Writes lyric-free aggregates (song
ids: first 8 hex digits; no title, artist, lyric or path) and, with `--table`, the tables of the
report.

    uv run --project tools python experiments/DR-EX14-verdict/compare.py [--out FILE.json] [--table]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from usn.lc2report import MEMORY_MAX
from usn.paths import resolve
from usn.stats import percentile, poisson_rate

SCHEMA = "usn.dr-ex14-verdict/0"
GATE_SONGS = 30
LC0_CHUNKS = 10
RTF_P90_MAX = 15.0  # SP-K8 F
K5_RATE_MAX = 1.0  # TL-K5 F, events per hour
K5_EXPOSURE_MIN_H = 2.0  # TL-K5 F
K7_DRIFT_MAX_MS = 25.0  # TL-K7 F
RAM_Q_SHARE = 0.85  # SP-K9 Q / TL-K8 Q


def load(root: Path, run: str) -> list[dict]:
    f = root / "runs" / run / "chunks.jsonl"
    return (
        [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
        if f.exists()
        else []
    )


def dist(values: list[float]) -> dict:
    if not values:
        return {"n": 0}
    p90, is_max = percentile(values, 90)
    return {
        "n": len(values),
        "p50": percentile(values, 50)[0],
        "p90": p90,
        "p90_is_max": is_max,
        "min": min(values),
        "max": max(values),
    }


def memory(chunks: list[dict]) -> dict:
    peaks = [
        c["scope"]["memory_peak"]
        for c in chunks
        if c["scope"].get("memory_peak") is not None
    ]
    top = max(peaks, default=None)
    ooms = sum(c["scope"].get("oom_kill") or 0 for c in chunks)
    return {
        "chunks": len(chunks),
        "peak_bytes_max": top,
        "peak_gib_max": None if top is None else round(top / 2**30, 3),
        "peak_share_max": None if top is None else round(top / MEMORY_MAX, 4),
        "oom_kills": ooms,
        "f_met": bool(chunks)
        and len(peaks) == len(chunks)
        and ooms == 0
        and all(p <= MEMORY_MAX for p in peaks),
        "q_met": top is not None and top <= RAM_Q_SHARE * MEMORY_MAX,
    }


def coverage(chunks: list[dict], key: str, valid: str) -> dict:
    tries: dict[str, int] = {}
    for c in chunks:
        tries[str(c[key])] = tries.get(str(c[key]), 0) + 1
    return {
        "chunks": len(chunks),
        "valid_host": sum(1 for c in chunks if c[valid]),
        "tries_per_unit": tries,
    }


def row5(chunks: list[dict]) -> dict:
    ok = [c for c in chunks if c["eligible"]]
    by_index = {}
    for c in ok:
        by_index.setdefault(c["chunk_index"], c)  # the first counted chunk of an index
    counted = [by_index[k] for k in sorted(by_index)]
    preps = [p for c in counted for p in c["lc0"]["preparations"]]
    rtf = [p["rtf"] for p in preps if p.get("finished") and p.get("rtf") is not None]
    songs = sum(len(c["song_ids"]) for c in counted)
    k8 = dist(rtf)
    mem = memory(counted)
    complete = (
        len(counted) == LC0_CHUNKS and len(rtf) == GATE_SONGS and songs == GATE_SONGS
    )
    k8_f = complete and k8["p90"] <= RTF_P90_MAX
    wall = [p["wall_s"] for p in preps if p.get("wall_s") is not None]
    audio = [p["audio_s"] for p in preps if p.get("wall_s") is not None]
    verdict = (
        "not decided"
        if not complete
        else "fits standalone"
        if k8_f and mem["f_met"]
        else "not met"
    )
    failures = []
    for c in chunks:
        if c["complete"] or not c["hygiene_ok"]:
            continue
        for p in c["lc0"]["preparations"] if c["lc0"] else []:
            if not p.get("finished"):
                failures.append(
                    {
                        "chunk_index": c["chunk_index"],
                        "run_id": c["run_id"],
                        "song": c["song_ids"][int(p["label"].split("-")[1]) - 1],
                        "stage": p.get("stage"),
                        "progress": p.get("progress"),
                        "final_row": (c["lc0"]["final_rows"] or {}).get(p["label"]),
                    }
                )
        if not c["lc0"]:
            failures.append(
                {
                    "chunk_index": c["chunk_index"],
                    "run_id": c["run_id"],
                    "cause": "chunk failed before the result",
                }
            )
    return {
        "verdict": verdict,
        "complete": complete,
        "chunks_counted": len(counted),
        "songs_prepared": len(rtf),
        "sp_k8": k8
        | {
            "f_met": k8_f,
            "p90_max": RTF_P90_MAX,
            "songs_per_hour_of_preparation": round(
                3600 * sum(audio) / sum(wall) / (sum(audio) / len(audio)), 2
            )
            if wall
            else None,
        },
        "ram": mem,
        "sp_k9": {
            "cpu_s_game_worker": [
                sum(c["lc0"]["scope_sampler"]["cpu_s"][r] for c in counted)
                for r in ("game", "worker")
            ],
            "rss_peak_kib_max": {
                r: max(
                    (c["lc0"]["scope_sampler"]["rss_peak_kib"][r] for c in counted),
                    default=None,
                )
                for r in ("game", "worker")
            },
            "worker_nice_observed": sorted(
                {n for c in counted for n in c["lc0"]["scope_sampler"]["worker_nice"]}
            ),
        },
        "profile": sorted({c["profile"] for c in chunks if c.get("profile")}, key=str),
        "commits": sorted({str(c["commit"]) for c in chunks}),
        "coverage": coverage(chunks, "chunk_index", "hygiene_ok"),
        "failures": failures,
        "chunk_records": [
            {
                "chunk_index": c["chunk_index"],
                "run_id": c["run_id"],
                "songs": c["song_ids"],
                "eligible": c["eligible"],
                "complete": c["complete"],
                "hygiene_ok": c["hygiene_ok"],
                "host_mean_pct": c["host_samples"]["mean_host_pct"],
                "wall_s": c["wall_s"],
                "memory_peak_bytes": c["scope"].get("memory_peak"),
            }
            for c in chunks
        ],
    }


def row6(chunks: list[dict]) -> dict:
    ok = [c for c in chunks if c["eligible"]]
    songs = {c["song_id"][:8] for c in ok}
    done = [c for c in chunks if (c.get("pass_summary") or {}).get("completed")]
    all_exp = sum(c["exposure_h"] for c in chunks if c["eligible_k5"])
    all_ev = sum(c["events"] for c in chunks if c["eligible_k5"])
    el_exp = sum(c["exposure_h"] for c in ok)
    el_ev = sum(c["events"] for c in ok)
    k5_f = all_exp >= K5_EXPOSURE_MIN_H and all_ev <= K5_RATE_MAX * all_exp
    k7_rows = []
    for c in ok:
        for k in c["k7"].values():  # one pass per chunk: the gate song
            k7_rows.append(
                {
                    "song": c["song_id"][:8],
                    "display_ok": k["display"],
                    "drift_ms": k["drift_ms"],
                    "max_abs_offset_ms": k["max_abs_offset_ms"],
                }
            )
    k7_f = bool(k7_rows) and all(
        r["display_ok"]
        and r["drift_ms"] is not None
        and abs(r["drift_ms"]) <= K7_DRIFT_MAX_MS
        for r in k7_rows
    )
    k7q = [c["k7_q"] for c in ok if c.get("k7_q")]
    late = sum(q.get("late_events") or 0 for q in k7q)
    rtf = [
        p["rtf"]
        for c in ok
        for p in c["lc2"]["preparations"]
        if p.get("finished") and p.get("rtf") is not None
    ]
    k8 = dist(rtf)
    k8_f = bool(rtf) and k8["p90"] <= RTF_P90_MAX
    mem = memory(done)
    complete = len(songs) == GATE_SONGS
    failed = [
        n
        for n, ok_ in (
            ("TL-K5 F", k5_f),
            ("TL-K7 F", k7_f),
            ("SP-K8 F", k8_f),
            ("SP-K9 F / TL-K8 F", mem["f_met"]),
        )
        if not ok_
    ]
    verdict = (
        "not decided"
        if not complete
        else "fits alongside play"
        if not failed
        else "not met: " + ", ".join(failed)
    )
    events = [
        {
            "song": c["song_id"][:8],
            "run_id": c["run_id"],
            "valid_host": c["hygiene_ok"],
            "eligible": c["eligible"],
            **e,
        }
        for c in chunks
        if c["eligible_k5"]
        for e in (c["lc2"] or {}).get("tl_k5_events", [])
    ]
    return {
        "verdict": verdict,
        "complete": complete,
        "songs_eligible": len(songs),
        "tl_k5": {
            "all_completed": {
                "chunks": sum(1 for c in chunks if c["eligible_k5"]),
                "exposure_h": round(all_exp, 3),
                "events": all_ev,
                "rate_per_h": all_ev / all_exp if all_exp else None,
                "bounds": poisson_rate(all_ev, all_exp) if all_exp else None,
            },
            "eligible": {
                "chunks": len(ok),
                "exposure_h": round(el_exp, 3),
                "events": el_ev,
                "bounds": poisson_rate(el_ev, el_exp) if el_exp else None,
            },
            "f_met": k5_f,
            "q_met": False,
            "q_note": "0 events over >= 10 h; not credited by this run",
        },
        "tl_k7": {
            "f_met": k7_f,
            "passes": len(k7_rows),
            "q_info": {
                "late_events": late,
                "passes": len(k7q),
                "display_ok_q": sum(1 for q in k7q if q.get("display_ok")),
                "drift_ok_q": sum(1 for q in k7q if q.get("drift_ok")),
            },
            "rows": k7_rows,
        },
        "sp_k8": k8 | {"f_met": k8_f, "p90_max": RTF_P90_MAX},
        "ram": mem,
        "profile": sorted({c["profile"] for c in chunks if c.get("profile")}, key=str),
        "commits": sorted({str(c["commit"]) for c in chunks}),
        "coverage": coverage(chunks, "song_id", "hygiene_ok"),
        "failures": events,
        "not_counted": [
            {
                "song": c["song_id"][:8],
                "run_id": c["run_id"],
                "rcsim_valid": c["rcsim_valid"],
                "hygiene_ok": c["hygiene_ok"],
                "queue_ok": c["queue_ok"],
                "k5_counted": c["eligible_k5"],
            }
            for c in chunks
            if not c["eligible"]
        ],
    }


def _gib(m: dict) -> str:
    if m["peak_gib_max"] is None:
        return "no chunk"
    return f"{m['peak_gib_max']} GiB ({100 * m['peak_share_max']:.0f} %)"


def _dist(k: dict) -> str:
    return f"p50 {k.get('p50')}, p90 {k.get('p90')}, max {k.get('max')} (n {k['n']})"


def table(doc: dict) -> str:
    a, b = doc["row5"], doc["row6"]
    k5 = b["tl_k5"]
    ex = k5["all_completed"]
    rows = [
        ("5", "SP-K8", _dist(a["sp_k8"]), "p90 <= 15", a["sp_k8"]["f_met"]),
        (
            "5",
            "SP-K9 / TL-K8 F",
            f"peak {_gib(a['ram'])}, OOM kills {a['ram']['oom_kills']}",
            "no OOM, peak <= MemoryMax",
            a["ram"]["f_met"],
        ),
        ("5", "SP-K9 / TL-K8 Q", "same peak", "<= 0.85 x MemoryMax", a["ram"]["q_met"]),
        (
            "6",
            "TL-K5 F",
            f"{ex['events']} events in {ex['exposure_h']} h (all completed chunks)",
            "<= 1/h, >= 2 h",
            k5["f_met"],
        ),
        (
            "6",
            "TL-K7 F",
            f"{b['tl_k7']['passes']} passes",
            "window and drift <= 25 ms",
            b["tl_k7"]["f_met"],
        ),
        ("6", "SP-K8", _dist(b["sp_k8"]), "p90 <= 15", b["sp_k8"]["f_met"]),
        (
            "6",
            "SP-K9 / TL-K8 F",
            f"peak {_gib(b['ram'])}, OOM kills {b['ram']['oom_kills']}",
            "no OOM, peak <= MemoryMax",
            b["ram"]["f_met"],
        ),
        ("6", "SP-K9 / TL-K8 Q", "same peak", "<= 0.85 x MemoryMax", b["ram"]["q_met"]),
    ]
    lines = ["| Row | Check | Figure | Rule | Met |", "|---|---|---|---|---|"]
    lines += [f"| {r} | {c} | {f} | {rule} | {m} |" for r, c, f, rule, m in rows]
    lines += ["", f"Row 5: **{a['verdict']}**. Row 6: **{b['verdict']}**."]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--table", action="store_true")
    a = ap.parse_args(argv)
    root = resolve("USN_WORK_DIR")
    doc = {
        "schema": SCHEMA,
        "row5": row5(load(root, "ver-lc0")),
        "row6": row6(load(root, "ver-lc2") + load(root, "ver-lc2-r2")),
    }
    if a.out:
        a.out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(table(doc) if a.table else json.dumps(doc, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
