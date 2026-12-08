# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.scorerules: re-score stored DS-REC-R replays with rules v0 and v1 (WP-M2-36, DR-AD04).

Offline: reads the product pitch logs of `usn-scorebase replay` runs, scores them with the
reference (`usn.scoring`) and judges rules R0..R5 of docs/evidence/reports/scoring-rules-v1.md §1.
No product, no audio device, no new recording. Output: ids and numbers only.

  python -m usn.scorerules --dev RUN --sim RUN [--sim RUN ...] --take2 RUN [--diag RUN] --out F

Several `--sim` runs are one data set (chunks); replays are renumbered per recording. `--diag`
runs (paced injector of report §8) are reported only, no rule judges them.
"""

import argparse
import json
import statistics
import sys
from pathlib import Path

from usn import codec, corpus, scorebase, scoring
from usn.paths import PathError, fail_json, resolve

VERSIONS = ("0", "1")
SHIFTS_MS = tuple(range(-60, 61, 10))  # positive = input later
FAMILIES = ("perfect", "deviating", "poor")
F_PCT = 2.0  # TL-K6 F (metrics.md)
R4_GAP_SHARE = 0.75


def load_rows(work: Path, run_ids: list[str]) -> list[dict]:
    """Scored replays of the runs with the path of their pitch log, numbered per recording."""
    rows, count = [], {}
    for run_id in run_ids:
        run = work / "runs" / run_id
        for r in scorebase._done(run / "replays.jsonl"):
            if "total" not in r:
                continue
            log = run / f"{r['take_id']}.{r['replay']}" / "pitch.json"
            count[r["take_id"]] = count.get(r["take_id"], 0) + 1
            rows.append({**r, "replay": count[r["take_id"]], "pitch_path": log})
    if not rows:
        raise scorebase.RunError(f"no scored replay in {run_ids}")
    return rows


def frames_of(row: dict) -> list[dict]:
    return json.loads(row["pitch_path"].read_text(encoding="utf-8"))["frames"]


def total(model: dict, frames: list[dict], rules: str, shift_ms: int = 0) -> int:
    track = scorebase._track(frames, shift_ms / 1000)
    return scoring.score(model, track, rules=rules)["total"]


def rescore(rows: list[dict], models: dict[str, dict], rules: str) -> list[dict]:
    """The rows with `total` replaced by the offline score under `rules`."""
    return [{**r, "total": total(models[r["take_id"]], frames_of(r), rules)} for r in rows]


def medians_pct(rows: list[dict]) -> dict[str, float]:
    per: dict[str, list[float]] = {}
    for r in scorebase.placed(rows):
        per.setdefault(r["take_id"], []).append(float(scorebase.pct(r)))
    return {k: statistics.median(v) for k, v in per.items()}


def gaps(med: dict[str, float], index: dict) -> dict[str, dict]:
    """Per song: family medians and the two gaps between adjacent families (% of max)."""
    song: dict[str, dict] = {}
    for t in index["takes"]:
        song.setdefault(t["song_id"][:12], {})[t["family"]] = med[t["take_id"]]
    for s in song.values():
        s["gap_pd"] = s["perfect"] - s["deviating"]
        s["gap_dp"] = s["deviating"] - s["poor"]
    return song


def losses(rows: list[dict], models: dict[str, dict]) -> dict:
    """Per perfect recording and rule version: median over replays of score(0) - score(shift),
    in % of max, for the logged frames shifted late by SHIFTS_MS."""
    got: dict[str, dict[str, list[list[float]]]] = {}
    for r in scorebase.placed(rows):
        if not r["take_id"].endswith(".perfect"):
            continue
        frames, model = frames_of(r), models[r["take_id"]]
        per = got.setdefault(r["take_id"], {v: [] for v in VERSIONS})
        for v in VERSIONS:
            at = {s: total(model, frames, v, s) for s in SHIFTS_MS}
            per[v].append([(at[0] - at[s]) / 100 for s in SHIFTS_MS])
    return {
        tid: {
            v: dict(
                zip(
                    map(str, SHIFTS_MS),
                    map(statistics.median, zip(*reps, strict=True)),
                    strict=True,
                )
            )
            for v, reps in per.items()
        }
        for tid, per in got.items()
    }


def judge(data: dict) -> dict[str, bool]:
    """Rules R0..R5 on the numbers of `evaluate`."""
    r2 = all(
        k["1"]["repro"]["F"]["verdict"] == "pass" and k["1"]["repro"]["max_range_pct"] <= F_PCT
        for k in data["tl_k6"].values()
    )
    old, new = data["songs"]["0"], data["songs"]["1"]
    return {
        "R0": not data["input_mismatches"],
        "R1": data["kpi10"]["1"]["ok"]
        and all(s["silence"]["total"] == 0 for s in data["kpi10"]["1"]["results"].values()),
        "R2": r2,
        "R3": all(s["perfect"] > s["deviating"] > s["poor"] for s in new.values()),
        "R4": all(new[k][g] >= R4_GAP_SHARE * old[k][g] for k in new for g in ("gap_pd", "gap_dp")),
        "R5": bool(data["loss_pct"])
        and all(
            x["1"]["20"] <= F_PCT and x["1"]["40"] <= x["0"]["40"] / 2
            for x in data["loss_pct"].values()
        ),
    }


def evaluate(
    sets: dict[str, list[dict]],
    take2: list[dict],
    diag: list[dict],
    models: dict[str, dict],
    index: dict,
    index2: dict,
) -> dict:
    """`sets`: replay rows per data set ("dev" is the one of R3..R5 and of take 1)."""
    from usn import scoring_suite

    scored = {
        v: {k: rescore(rows, models, v) for k, rows in {**sets, "take2": take2}.items()}
        for v in VERSIONS
    }
    stored = {**sets, "take2": take2}
    mismatches = [
        {"set": k, "take_id": a["take_id"], "replay": a["replay"], "product": a["total"],
         "offline": b["total"]}
        for k, rows in stored.items()
        for a, b in zip(rows, scored["0"][k], strict=True)
        if a["total"] != b["total"]
    ]  # fmt: skip
    anchors = {}
    for v in VERSIONS:
        pairs = scorebase.take_pairs(scored[v]["dev"], scored[v]["take2"], index, index2)
        anchors[v] = {**scorebase.anchor(pairs), "diff_pct": [p["diff_pct"] for p in pairs]}
    out = {
        "schema": "usn.scorerules/0",
        "wp": "WP-M2-36",
        "rules": {v: scoring.RULESETS[v][1] for v in VERSIONS},
        "replays": {k: len(rows) for k, rows in stored.items()},
        "input_mismatches": mismatches,
        "kpi10": {v: scoring_suite.run_kpi10(rules=v) for v in VERSIONS},
        "tl_k6": {
            k: {
                v: {
                    "repro": (rep := scorebase.tl_k6(scored[v][k], index))["repro"],
                    "misplaced": len(rep.get("misplaced_replays", [])),
                }
                for v in VERSIONS
            }
            for k in sets
        },
        "median_pct": {v: medians_pct(scored[v]["dev"]) for v in VERSIONS},
        "songs": {v: gaps(medians_pct(scored[v]["dev"]), index) for v in VERSIONS},
        "loss_pct": losses(sets["dev"], models),
        "anchor": anchors,
    }
    if diag:
        spread = {}
        for v in VERSIONS:
            per: dict[str, list[int]] = {}
            for r in rescore(diag, models, v):
                per.setdefault(r["take_id"], []).append(r["total"])
            spread[v] = {k: (max(t) - min(t)) / 100 for k, t in per.items()}
        out["diagnostic_paced_injector_range_pct"] = {"replays": len(diag), **spread}
    out["verdict"] = judge(out)
    out["ok"] = all(out["verdict"].values())
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn.scorerules", description=__doc__.split("\n")[0])
    ap.add_argument("--dev", required=True)
    ap.add_argument("--sim", action="append", required=True)
    ap.add_argument("--take2", required=True)
    ap.add_argument("--diag", action="append", default=[])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        work, corpus_dir = resolve("USN_WORK_DIR"), resolve("USN_CORPUS_DIR")
        index = json.loads((work / scorebase.TAKES / "index.json").read_text())
        index2 = json.loads((work / scorebase.TAKES2 / "index.json").read_text())
        records, _ = corpus.load_manifest(work / "manifests/corpus.jsonl")
        by_id = {r["id"]: r for r in records}
        models = {
            t["take_id"]: codec.parse(
                scorebase.song_txt(corpus_dir, by_id, t["song_id"]).read_bytes()
            ).model
            for t in index["takes"]
        }
        result = evaluate(
            {"dev": load_rows(work, [a.dev]), "sim": load_rows(work, a.sim)},
            load_rows(work, [a.take2]),
            [r for run in a.diag for r in load_rows(work, [run])],
            models,
            index,
            index2,
        )
        a.out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    except PathError as e:
        return fail_json(e)
    except (OSError, ValueError, KeyError, RuntimeError, corpus.CorpusError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2
    print(json.dumps({"ok": result["ok"], "verdict": result["verdict"], "out": str(a.out)}))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
