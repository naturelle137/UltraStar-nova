# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Report of `usn-lc2run` runs (WP-M5-07): per gate song the LC-2/MD2 figures next to the LC-1
figures of the same song, SP-K8 per preparation, the summed SP-K9 profile, the failure catalogue.

Aggregates and gate-song id prefixes only (M1-R1): no title, artist, lyric or path. No threshold is
edited and no verdict (`passes`) is stated: the report gives figures and differences. LC-1
reference: `docs/evidence/reports/ac-p2-sync.json` (TL-K7 verdict chunk of each song, TL-K5 of the
final product). Pure functions; `main_report` reads the run directories.
"""

from __future__ import annotations

import json

from usn import resfit, syncrun
from usn.paths import REPO_ROOT, resolve
from usn.stats import percentile

SCHEMA = "usn.lc2-baseline/0"
K7_KEYS = (
    "markers", "matched", "offset_ms", "scoring_drift_ms", "late_events",
    "late_non_isolated", "early_events", "display_ok", "drift_ok",
)  # fmt: skip
RESFIT_KEYS = ("lc", "profile", "runs", "oom_kills", "memory_peak_bytes", "memory_peak_share",
               "tl_k8", "sp_k9")  # fmt: skip
MISS_KEYS = ("late_events", "late_non_isolated", "early_events", "late_index",
             "scoring_drift_ms", "offset_ms")  # fmt: skip
OVERLAP_MIN = 0.9  # a preparation counts as "during play" when this share of it ran inside the song
LC1_REPORT = REPO_ROOT / "docs" / "evidence" / "reports" / "ac-p2-sync.json"
MEMORY_MAX = 12 * 2**30  # the RC-SIM scope limit (profile), as in the TL-K8 evaluation


def lc1_reference(doc: dict) -> dict[str, dict]:
    """Per gate song id: TL-K7 Q values of its verdict chunk and TL-K5 of the final product
    (chunks of the final run: events of the gate pass and the exposure of the chunk)."""
    ref: dict[str, dict] = {}
    for i, q in doc["tl_k7_q"]["songs"].items():
        ref[i] = {"k7": {k: q[k] for k in K7_KEYS},
                  "k5": {"chunks": 0, "exposure_h": 0.0, "events": 0}}  # fmt: skip
    for c in doc["tl_k5_final"]["chunk_records"]:
        if not c.get("eligible_k5") or c["song_id"] not in ref:
            continue
        k5 = ref[c["song_id"]]["k5"]
        k5["chunks"] += 1
        k5["exposure_h"] += c["exposure_h"]
        k5["events"] += sum(1 for e in c.get("event_list", []) if not e.get("sync_song"))
    return ref


def latest_eligible(chunks: list[dict]) -> dict[str, dict]:
    """Latest eligible chunk per gate song (a later run replaces an earlier one)."""
    out: dict[str, dict] = {}
    for c in chunks:
        if c["eligible"]:
            out[c["song_id"]] = c
    return out


def song_row(song_id: str, c: dict | None, lc1: dict | None) -> dict:
    """The LC-2/MD2 figures of one song next to its LC-1 figures, and the differences."""
    row: dict = {"song": song_id[:8], "lc1": lc1}
    if c is None:
        return row | {"lc2": None, "status": "not measured"}
    q = c["k7_q"] or {}
    lc2 = {
        "chunk": c["run_id"],
        "k7": {k: q.get(k) for k in K7_KEYS},
        "k5": {"exposure_h": c["exposure_h"], "events": c["events"], "per_source": c["per_source"]},
        "queue_covered": c["lc2"]["queue"]["covered"],
        "bg": c["bg_ids"],
        "play_s": c["lc2"]["play_s"],
    }  # fmt: skip
    row["lc2"] = lc2
    diff: dict = {}
    if lc1:
        a, b = lc1["k7"], lc2["k7"]
        if a["offset_ms"] and b["offset_ms"] and None not in (*a["offset_ms"], *b["offset_ms"]):
            diff["offset_ms"] = [
                round(b["offset_ms"][0] - a["offset_ms"][0], 3),
                round(b["offset_ms"][1] - a["offset_ms"][1], 3),
            ]
        if None not in (a["scoring_drift_ms"], b["scoring_drift_ms"]):
            diff["scoring_drift_ms"] = round(b["scoring_drift_ms"] - a["scoring_drift_ms"], 3)
        diff["late_events"] = (b["late_events"] or 0) - (a["late_events"] or 0)
        diff["k5_events"] = lc2["k5"]["events"] - lc1["k5"]["events"]
    row["diff"] = diff
    row["disturbance"] = disturbance(lc1, lc2)
    return row


def disturbance(lc1: dict | None, lc2: dict) -> list[str]:
    """A TL-K5 or TL-K7 miss of LC-2/MD2 that LC-1 does not show for the same song."""
    out = []
    k7 = lc2["k7"]
    if lc2["k5"]["events"] and not (lc1 and lc1["k5"]["events"]):
        out.append("TL-K5 event")
    if not k7["display_ok"] and (lc1 is None or lc1["k7"]["display_ok"]):
        out.append("TL-K7 display (Q window)")
    if k7["drift_ok"] is False and (lc1 is None or lc1["k7"]["drift_ok"]):
        out.append("TL-K7 scoring drift")
    return out


def sp_k8(chunks: list[dict]) -> dict:
    """RTF per finished preparation over the eligible chunks; `during_play` is the subset of which
    at least `OVERLAP_MIN` ran inside the song (the rest outlasted it by a tail at LC-0 load)."""
    rows, open_ = [], 0
    for c in chunks:
        if not c["eligible"]:
            continue
        for p in c["lc2"]["preparations"]:
            if p.get("finished") and p.get("rtf") is not None:
                bg = c["bg_ids"][int(p["label"].split("-")[1]) - 1]
                row = {k: p[k] for k in ("audio_s", "wall_s", "rtf", "overlap")}
                rows.append({"song": c["song_id"][:8], "bg": bg} | row)
            else:
                open_ += 1
    out: dict = {"preparations_finished": len(rows), "preparations_in_flight": open_, "rows": rows}
    for name, sel in (
        ("all", rows),
        ("during_play", [r for r in rows if r["overlap"] >= OVERLAP_MIN]),
    ):
        rtfs = [r["rtf"] for r in sel]
        out[name] = {"n": len(sel)}
        if rtfs:
            p90, is_max = percentile(rtfs, 90)
            out[name] |= {"p50": percentile(rtfs, 50)[0], "p90": p90, "p90_is_max": is_max,
                          "min": min(rtfs), "max": max(rtfs)}  # fmt: skip
    return out


def sp_k9(chunks: list[dict]) -> dict:
    """Summed profile of game and worker (maxima) and the RC-SIM scope peak, eligible chunks."""
    ok = [c for c in chunks if c["eligible"]]
    if not ok:
        return {}
    smp = [c["lc2"]["scope_sampler"] for c in ok]
    cpu_game = [s["cpu_s"]["game"] / c["wall_s"] * 100 for s, c in zip(smp, ok, strict=True)]
    cpu_worker = [s["cpu_s"]["worker"] / c["wall_s"] * 100 for s, c in zip(smp, ok, strict=True)]
    peaks = [c["scope"]["memory_peak"] for c in ok if c["scope"].get("memory_peak") is not None]
    res = resfit.evaluate(
        {"runs": [{"record": c["record"], "memory_max_bytes": MEMORY_MAX} for c in ok]}
    )
    return {
        "chunks": len(ok),
        "scope_memory_peak_bytes_max": max(peaks, default=None),
        "scope_memory_peak_share_max": max(peaks, default=0) / MEMORY_MAX,
        "memory_max_sampled_bytes_max": max(s["memory_max_sampled"]["current"] for s in smp),
        "memory_with_worker_bytes_max": max(s["memory_max_with_worker"] for s in smp),
        "rss_peak_kib_max": {k: max(s["rss_peak_kib"][k] for s in smp) for k in ("game", "worker")},
        "cpu_percent_of_one_cpu": {
            "game_mean": sum(cpu_game) / len(cpu_game),
            "game_max": max(cpu_game),
            "worker_mean": sum(cpu_worker) / len(cpu_worker),
            "worker_max": max(cpu_worker),
        },  # fmt: skip
        "worker_nice_observed": sorted({n for s in smp for n in s["worker_nice"]}),
        "oom_kills": sum(c["scope"].get("oom_kill") or 0 for c in ok),
        "resfit": {k: res["groups"][0][k] for k in RESFIT_KEYS} if res["groups"] else None,
    }


def failures(chunks: list[dict]) -> list[dict]:
    """Every TL-K5 event of an LC-2 pass with song, time after play start and queue state (cause
    candidates), and every chunk that did not count with its reason."""
    out = []
    for c in chunks:
        if c["eligible_k5_lc2"] and c["lc2"]:
            for e in c["lc2"]["tl_k5_events"]:
                out.append({"kind": "TL-K5 event", "song": c["song_id"][:8], "chunk": c["run_id"],
                            "sources": c["per_source"], **e})  # fmt: skip
        k7 = c.get("k7_q")
        if c["eligible"] and k7 and not (k7["display_ok"] and k7["drift_ok"]):
            miss = {k: k7.get(k) for k in MISS_KEYS} | {"complete": k7.get("complete", True)}
            out.append(
                {"kind": "TL-K7 miss", "song": c["song_id"][:8], "chunk": c["run_id"]} | miss
            )
    return out


def not_counted(chunks: list[dict]) -> list[dict]:
    out = []
    for c in chunks:
        if c["eligible"]:
            continue
        why = []
        if not c["rcsim_valid"]:
            why.append("RC-SIM record invalid" + (" (host busy)" if not c["hygiene_ok"] else ""))
        if not c["queue_ok"]:
            why.append(
                "queue did not cover the play window"
                if c["lc2"]
                else "chunk failed before the result"
            )
        if c["lc2"] and not c["eligible_k7"] and c["rcsim_valid"]:
            why.append("TL-K7 not credited")
        out.append({"chunk": c["run_id"], "song": c["song_id"][:8], "reasons": why or ["other"],
                    "k5_counted": c["eligible_k5_lc2"]})  # fmt: skip
    return out


def report_doc(chunks: list[dict], ids: list[str], lc1: dict[str, dict]) -> dict:
    best = latest_eligible(chunks)
    k5c = [c for c in chunks if c["eligible_k5_lc2"]]
    exposure = sum(c["exposure_h"] for c in k5c)
    events = sum(c["events"] for c in k5c)
    k5_lc1 = [lc1[i]["k5"] for i in ids if i in lc1]
    profiles = sorted({c["profile"] for c in chunks})
    return {
        "schema": SCHEMA,
        "lc": "LC-2/MD2",
        "profile": profiles,
        "calibration": "uncalibrated"
        if all("uncalibrated" in p for p in profiles)
        else "see profile",
        "commits": sorted({c["commit"] for c in chunks if c.get("commit")}),
        "gate_songs": len(ids),
        "songs_measured": len(best),
        "chunks": len(chunks),
        "chunks_counted": sum(c["eligible"] for c in chunks),
        "background_songs_per_chunk": sorted({c["lc2"]["bg_count"] for c in chunks if c["lc2"]}),
        "queue_covered_min": min(
            (c["lc2"]["queue"]["covered"] for c in chunks if c["eligible"]), default=None
        ),
        "tl_k5": {
            "lc2": {
                "chunks": len(k5c),
                "exposure_h": exposure,
                "events": events,
                "per_source": {
                    s: sum(c["per_source"].get(s, 0) for c in k5c)
                    for s in ("backend_xruns", "captured_output", "capture_timestamps")
                },
            },
            "lc1_same_songs": {
                "chunks": sum(k["chunks"] for k in k5_lc1),
                "exposure_h": sum(k["exposure_h"] for k in k5_lc1),
                "events": sum(k["events"] for k in k5_lc1),
            },
        },  # fmt: skip
        "tl_k7": {
            "lc2_songs_display_ok": sum(
                1 for c in best.values() if (c["k7_q"] or {}).get("display_ok")
            ),
            "lc2_songs_drift_ok": sum(
                1 for c in best.values() if (c["k7_q"] or {}).get("drift_ok")
            ),
            "lc2_late_events": sum(
                (c["k7_q"] or {}).get("late_events") or 0 for c in best.values()
            ),
            "lc2_markers": sum((c["k7_q"] or {}).get("markers") or 0 for c in best.values()),
            "lc2_rate_upper_bound_95": syncrun.upper_bound(
                sum((c["k7_q"] or {}).get("late_events") or 0 for c in best.values()),
                sum((c["k7_q"] or {}).get("markers") or 0 for c in best.values()),
            ),
        },  # fmt: skip
        "sp_k8": sp_k8(chunks),
        "sp_k9": sp_k9(chunks),
        "per_song": [song_row(i, best.get(i), lc1.get(i)) for i in ids],
        "failures": failures(chunks),
        "not_counted": not_counted(chunks),
    }


def separation_doc(chunks: list[dict]) -> dict:
    """`--load separation` chunks (#864): TL-K5 of the counted chunks, and per chunk what the
    separation and the song list did. No difference to LC-1 is formed here."""
    k5 = [c for c in chunks if c["eligible_k5_lc2"]]
    return {
        "schema": SCHEMA,
        "lc": "LC-2/MD2",
        "load": "separation",
        "profile": sorted({c["profile"] for c in chunks}),
        "commits": sorted({c["commit"] for c in chunks if c.get("commit")}),
        "chunks": len(chunks),
        "chunks_counted": sum(c["eligible"] for c in chunks),
        "tl_k5": {
            "chunks": len(k5),
            "exposure_h": sum(c["exposure_h"] for c in k5),
            "events": sum(c["events"] for c in k5),
        },
        "per_chunk": [
            {
                "song": c["song_id"][:8],
                "eligible": c["eligible"],
                "hygiene_ok": c["hygiene_ok"],
                "events": c["events"],
                "play_path": (c["lc2"] or {}).get("play_path"),
                "separation": (c["lc2"] or {}).get("separation"),
                "menu_frames": (c["lc2"] or {}).get("menu_frames"),
            }
            for c in chunks
        ],
    }


def main_report(a) -> int:
    work = resolve("USN_WORK_DIR")
    chunks: list[dict] = []
    for run in a.run:
        chunks += syncrun.load_chunks(work / "runs" / run)
    loads = {c.get("load", "prepare") for c in chunks}
    if len(loads) > 1:
        print(json.dumps({"stopped": "runs of different --load are not reported together"}))
        return 2
    if loads == {"separation"}:
        doc = separation_doc(chunks)
    else:
        lc1 = lc1_reference(json.loads((a.lc1 or LC1_REPORT).read_text(encoding="utf-8")))
        doc = report_doc(chunks, syncrun.gate_ids(), lc1)
    text = json.dumps(doc, indent=1, sort_keys=True) + "\n"
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0
