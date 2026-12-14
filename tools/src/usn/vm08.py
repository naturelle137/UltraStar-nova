# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""VM-08 degradation sensitivity on DS-DEV (WP-M1-40, DR-EX06 part, RC-DEV offline).

run        Per DS-DEV song (first voice): inject the usn.degrade errors on a level grid, score the
           DS-SYN perfect performance of the clean data against clean and degraded data (SP-K6.S)
           and measure SP-K2/K3/K4. Per-song rows (numbers and ids only) and the KPI-G42 stamps go
           to $USN_WORK_DIR/runs/<run_id>/. DS-HO is never read (M1-R5, KPI-G40).
report     Aggregate a run into the lyric-free JSON report: curves and, per injector, the
           method-KPI level where the median SP-K6.S ratio leaves the F / Q margin (song-level
           bootstrap CI). Proposes candidates only; thresholds are set by the cto (VM-10).
recompute  Rebuild a report from its run and compare byte for byte (GOV-RV2).

Level grids and the interpolation are [PROPOSAL] and stamped in every report.
"""

import argparse
import json
import multiprocessing
import random
import sys
from collections import Counter
from pathlib import Path

from usn import corpus, degrade, fixtures, metrics, report, scoring, scoring_suite, stats, work
from usn.paths import PathError, fail_json, resolve

SCHEMA = "usn.vm08-report/0"
MARGINS = {"F": 0.90, "Q": 0.95}  # metrics.md VM-08 [HYPOTHESIS]
SONG_SHARES = {"F": 0.80, "Q": 0.90}  # song shares of the SP-K3 F / Q forms
SEEDS = (1, 2, 3)  # first = headline; the others show the sensitivity to the error placement
GRID = {
    "pitch": [0, 2, 4, 6, 8, 10, 12, 15, 20, 30, 50],
    "offset_late": [0, 5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 150, 200],
    "offset_early": [0, 5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 150, 200],
    "jitter": [0, 10, 20, 30, 40, 50, 60, 80, 100, 150, 200, 300],
    "shift": [0, 1, 2, 3],
}
SEEDED = ("pitch", "jitter")
# injector -> (SP-K quantity on the x axis, per-song row key, KPI direction)
AXES = {
    "pitch": ("SP-K2 pitch match share", "k2", "min"),
    "offset_late": ("SP-K3 (ii) |GAP error| ms, data late", "k3ii", "max"),
    "offset_early": ("SP-K3 (ii) |GAP error| ms, data early", "k3ii", "max"),
    "jitter": ("SP-K3 (i) median |onset deviation| ms", "k3i", "max"),
    "shift": ("SP-K4 syllable share", "k4", "min"),
}
JOINT = ("pitch", "offset_late", "jitter")  # combined check at the single-error candidate levels
STRATA = tuple(corpus.SPLIT_DIMS)  # every KPI-G16 dimension


def inject(name: str, model: dict, level: float, seed: int) -> dict:
    if name == "offset_late":
        return degrade.global_offset(model, level)
    if name == "offset_early":
        return degrade.global_offset(model, -level)
    return degrade.INJECTORS["pitch" if name == "pitch" else name](model, level, seed)


def prepare(
    model: dict, frame_s: float = scoring_suite.FRAME_S, rules: str = scoring.RULE_VERSION
) -> tuple[dict, tuple, int]:
    """First voice only (P-5), its DS-SYN perfect pitch track and the clean score."""
    m = model | {"voices": model["voices"][:1]}
    _, truth = fixtures.synth(m, "perfect", audio=False)
    track = scoring.load_track(scoring_suite.render_track(truth, frame_s=frame_s))
    return m, track, scoring.score(m, track, rules=rules)["total"]


def measure(clean: dict, bad: dict, name: str, level: float, track: tuple, base: int,
            rules: str = scoring.RULE_VERSION) -> dict:  # fmt: skip
    ref, gen = degrade._ref(clean), degrade._ref(bad)
    aligned = gen
    if name == "shift":  # syllable i sits on the note that now carries its text
        aligned = [gen[(i - int(level)) % len(gen)] for i in range(len(ref))]
    k3 = metrics.sp_k3_song(ref, gen)
    return {
        "ratio": scoring.score(bad, track, rules=rules)["total"] / base,
        "k2": metrics.sp_k2_song(ref, gen)["match"],
        "k3i": k3["median_abs_onset_ms"],
        "k3ii": k3["abs_gap_error_ms"],
        "k4": metrics.sp_k4_song(ref, aligned)["syllable_share"],
    }


def song_rows(
    song_id: str,
    model: dict,
    plan: list[tuple[str, float, int]],
    frame_s: float,
    rules: str = scoring.RULE_VERSION,
) -> list[dict]:
    """One row per (injector, level, seed); [] if the clean data cannot be scored."""
    m, track, base = prepare(model, frame_s, rules)
    if not base or not any(n["kind"] in metrics.PITCHED for n in degrade._ref(m)):
        return []
    rows = []
    for name, level, seed in plan:
        bad = inject(name, m, level, f"{seed}:{song_id}")  # own error placement per song
        rows.append({"id": song_id, "injector": name, "level": level, "seed": seed}
                    | measure(m, bad, name, level, track, base, rules))  # fmt: skip
    return rows


def full_plan() -> list[tuple[str, float, int]]:
    return [
        (name, level, seed)
        for name, levels in GRID.items()
        for seed in (SEEDS if name in SEEDED else SEEDS[:1])
        for level in levels
    ]


def joint_rows(
    song_id: str,
    model: dict,
    levels: dict[str, dict],
    seed: int,
    frame_s: float,
    rules: str = scoring.RULE_VERSION,
) -> list[dict]:
    """All JOINT errors at once, each at its single-error candidate injection level."""
    m, track, base = prepare(model, frame_s, rules)
    if not base:
        return []
    rows = []
    for margin, lv in levels.items():
        bad = m
        for name in JOINT:
            if lv.get(name) is not None:
                bad = inject(name, bad, lv[name], f"{seed}:{song_id}")
        rows.append({"id": song_id, "injector": f"joint_{margin}", "level": 0, "seed": seed}
                    | measure(m, bad, "joint", 0, track, base, rules))  # fmt: skip
    return rows


# --- aggregation ---------------------------------------------------------------------------


def merge_small(strata: dict[str, dict]) -> tuple[dict[str, dict], dict[str, dict]]:
    """KPI-G16: classes with n < MIN_STRATUM count as "other". Returns the song labels per
    dimension and, per dimension, the classes merged away with their n."""
    labels, merged = {}, {}
    for dim in STRATA:
        n = Counter(s[dim] for s in strata.values())
        small = {x: k for x, k in n.items() if k < corpus.MIN_STRATUM and x != "other"}
        labels[dim] = {i: "other" if s[dim] in small else s[dim] for i, s in strata.items()}
        merged[dim] = dict(sorted(small.items()))
    return labels, merged


def crossing(points: list[tuple[float, float, float]], margin: float) -> dict:
    """points = (injected level, measured KPI, median ratio) in level order. First level step
    where the ratio falls below `margin`, linearly interpolated in the ratio; if it never does,
    `reached` is false and the values are those of the last level."""
    for (l0, x0, y0), (l1, x1, y1) in zip(points, points[1:], strict=False):
        if y1 < margin - 1e-12:
            t = min(max((y0 - margin) / (y0 - y1), 0.0), 1.0) if y0 > y1 else 0.0
            return {"reached": True, "level": l0 + t * (l1 - l0), "kpi": x0 + t * (x1 - x0)}
    level, x, _ = points[-1]
    return {"reached": False, "level": level, "kpi": x}


def _table(rows: list[dict], name: str, seed: int, key: str) -> tuple[list, list[str], list]:
    """(levels, song ids, [level][song] -> (kpi, ratio)) of one injector and seed."""
    sel = [r for r in rows if r["injector"] == name and r["seed"] == seed]
    levels = sorted({r["level"] for r in sel})
    ids = sorted({r["id"] for r in sel})
    at = {(r["level"], r["id"]): (r[key], r["ratio"]) for r in sel}
    return levels, ids, [[at[lv, i] for i in ids] for lv in levels]


def _points(levels: list, table: list, pick: list[int]) -> list[tuple[float, float, float]]:
    out = []
    for lv, col in zip(levels, table, strict=True):
        xs = [col[i][0] for i in pick if col[i][0] is not None]
        out.append((lv, stats.mean(xs), stats.median([col[i][1] for i in pick])))
    return out


def candidates(levels: list, table: list, n: int, seed: int, resamples: int) -> dict:
    full = _points(levels, table, list(range(n)))
    rng = random.Random(seed)
    boots = [_points(levels, table, rng.choices(range(n), k=n)) for _ in range(resamples)]
    out = {}
    for tag, margin in MARGINS.items():
        c = crossing(full, margin)
        bs = [crossing(p, margin) for p in boots]
        ci = {}
        for field in ("kpi", "level"):
            vals = [b[field] for b in bs]
            ci[field] = [stats.nearest_rank(vals, 2.5), stats.nearest_rank(vals, 97.5)]
        out[tag] = c | {
            "margin": margin,
            "ci95_kpi": ci["kpi"],
            "ci95_level": ci["level"],
            "resamples_reached": sum(b["reached"] for b in bs) / len(bs),
        }
    return out


def per_song_levels(levels: list, table: list, n: int) -> dict:
    """Injection level that 80 % (F) / 90 % (Q) of songs tolerate, each song judged on its own
    ratio against the margin (the song-share form of SP-K3; VM-08 itself uses the median)."""
    out = {}
    for tag, margin in MARGINS.items():
        per = [crossing([(lv, lv, table[j][i][1]) for j, lv in enumerate(levels)], margin)
               for i in range(n)]  # fmt: skip
        vals = [p["level"] if p["reached"] else float(levels[-1]) for p in per]
        share = SONG_SHARES[tag]
        out[tag] = {
            "song_share": share,
            "tolerated_level": stats.nearest_rank(vals, 100 * (1 - share)),
            "songs_never_below_margin": sum(not p["reached"] for p in per),
        }
    return out


def aggregate(rows: list[dict], strata: dict[str, dict], seed: int, resamples: int) -> dict:
    labels_by_dim, merged = merge_small(strata)
    injectors = {}
    for name, (axis, key, direction) in AXES.items():
        if not any(r["injector"] == name for r in rows):
            continue
        levels, ids, table = _table(rows, name, SEEDS[0], key)
        n = len(ids)
        curve = []
        for lv, col in zip(levels, table, strict=True):
            ratios = [c[1] for c in col]
            xs = [c[0] for c in col if c[0] is not None]
            medians = stats.bootstrap([[v] for v in ratios], stats.median, seed, resamples)
            curve.append(
                {
                    "level": lv,
                    "n": n,
                    "kpi_mean": stats.mean(xs),
                    "kpi_n": len(xs),
                    "ratio_median": stats.median(ratios),
                    "ratio_median_ci95": [medians["lower"], medians["upper"]],
                    "ratio_p10": metrics.sp_k6_s(ratios)["p10"],
                    "ratio_mean": stats.mean(ratios),
                }
            )
        y = [c["ratio_median"] for c in curve]
        entry = {
            "x_axis": axis,
            "kpi_direction": direction,
            "curve": curve,
            "monotone": all(b <= a + 1e-12 for a, b in zip(y, y[1:], strict=False)),
            "candidates": candidates(levels, table, n, seed, resamples),
            "per_song": per_song_levels(levels, table, n),
        }
        if name in SEEDED:
            entry["other_seeds"] = {}
            for s in SEEDS[1:]:
                lv2, ids2, t2 = _table(rows, name, s, key)
                pts = _points(lv2, t2, list(range(len(ids2))))
                entry["other_seeds"][str(s)] = {tag: crossing(pts, m) for tag, m in MARGINS.items()}
        by = {}
        for dim in STRATA:
            labels = [labels_by_dim[dim][i] for i in ids]
            for lab in sorted(set(labels)):
                pick = [k for k, x in enumerate(labels) if x == lab]
                pts = _points(levels, table, pick)
                by.setdefault(dim, {})[lab] = {"n": len(pick)} | {
                    tag: crossing(pts, m) for tag, m in MARGINS.items()
                }
        entry["strata"] = by
        injectors[name] = entry
    joint = {}
    for tag in MARGINS:
        sel = [r for r in rows if r["injector"] == f"joint_{tag}"]
        if sel:
            ratios = [r["ratio"] for r in sorted(sel, key=lambda r: r["id"])]
            ci = stats.bootstrap([[v] for v in ratios], stats.median, seed, resamples)
            joint[tag] = {
                "n": len(ratios),
                "ratio_median": stats.median(ratios),
                "ratio_median_ci95": [ci["lower"], ci["upper"]],
                "ratio_p10": metrics.sp_k6_s(ratios)["p10"],
                "k2_mean": stats.mean([r["k2"] for r in sel if r["k2"] is not None]),
                "k3i_mean": stats.mean([r["k3i"] for r in sel if r["k3i"] is not None]),
                "k3ii_mean": stats.mean([r["k3ii"] for r in sel if r["k3ii"] is not None]),
            }
    return {"strata_merged": merged, "injectors": injectors, "joint": joint}


# --- run / report --------------------------------------------------------------------------


def _load(root: Path, rec: dict) -> dict:
    path = root / rec["txt"]
    if corpus._sha256(path) != rec["txt_sha256"]:
        raise ValueError(f"song {rec['id']}: .txt differs from the frozen manifest")
    return fixtures.load_model(path)


def _work_single(job: tuple) -> tuple[str, list[dict]]:
    root, rec, frame_s, rules = job
    return rec["id"], song_rows(rec["id"], _load(root, rec), full_plan(), frame_s, rules)


def _work_joint(job: tuple) -> list[dict]:
    root, rec, levels, frame_s, rules = job
    return joint_rows(rec["id"], _load(root, rec), levels, SEEDS[0], frame_s, rules)


def run(wd: Path, root: Path, run_id: str, split_version: str, manifest: Path,
        splits: Path | None = None, jobs: int = 8, frame_s: float = scoring_suite.FRAME_S,
        rules: str = scoring.RULE_VERSION) -> dict:  # fmt: skip
    from usn import evalrun  # split rules and stamps (DS-DEV only)

    splits = splits or corpus.SPLIT_DIR
    name = f"split-{split_version}"
    sp = json.loads((splits / f"{name}.json").read_text(encoding="utf-8"))
    evalrun._require_current(splits, name)
    recs, sha = corpus.load_manifest(manifest)
    if sha != sp["manifest_sha256"]:
        raise ValueError("corpus manifest differs from the one the split was frozen on")
    by_id = {r["id"]: r for r in recs}
    todo = [by_id[i] for i in sp["dev_ids"]]
    metrics_md = report.parse_metrics()
    cmd = ["usn.vm08", "run", "--split-version", split_version, "--frame-s", str(frame_s)]
    if rules != scoring.RULE_VERSION:
        cmd += ["--rules", rules]
    d = work.new_run(wd, run_id, cmd)
    with multiprocessing.Pool(jobs) as pool:
        done = pool.map(_work_single, [(root, r, frame_s, rules) for r in todo], chunksize=1)
        rows = [row for _, rs in done for row in rs]
        used = [by_id[i] for i, rs in done if rs]
        strata = {r["id"]: {k: evalrun._label(corpus.SPLIT_DIMS[k](r)) for k in STRATA}
                  for r in used}  # fmt: skip
        levels = {}
        for tag, margin in MARGINS.items():
            levels[tag] = {}
            for inj in JOINT:
                lv, ids, table = _table(rows, inj, SEEDS[0], AXES[inj][1])
                c = crossing(_points(lv, table, list(range(len(ids)))), margin)
                levels[tag][inj] = c["level"] if c["reached"] else None
        joint_jobs = [(root, r, levels, frame_s, rules) for r in used]
        for rs in pool.map(_work_joint, joint_jobs, chunksize=1):
            rows += rs
    text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
    (d / "results.jsonl").write_text(text, encoding="utf-8")
    (d / "strata.json").write_text(json.dumps(strata, sort_keys=True) + "\n", encoding="utf-8")
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    kpis = ("SP-K2", "SP-K3", "SP-K4", "SP-K6")
    man |= {
        "kind": "vm08",
        "frame_s": frame_s,
        "rules": rules,
        "joint_levels": levels,
        "results_sha256": report.sha256_file(d / "results.jsonl"),
        "strata_sha256": report.sha256_file(d / "strata.json"),
        "songs_split": len(todo),
        "songs_scored": len(used),
        "stamps": {
            "metrics_md_version": metrics_md["version"],
            "kpi_block_versions": {k: metrics_md["kpis"][k] for k in kpis},
            "split_version": name,
            "manifest_sha256": sha,
            "gate_list_version": evalrun._latest_gate_list(splits),
            "rc": evalrun.rc_stamp("RC-DEV"),
            "lc": "n/a",
            "product_commit": man["git_commit"],
            "methods": {"scoring": scoring.RULESETS[rules][0], "injectors": degrade.STAMP},
            "models": [],
            "seeds": {"injection": list(SEEDS), "bootstrap": SEEDS[0]},
        },
    }
    (d / "manifest.json").write_text(
        json.dumps(man, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {"run_id": run_id, "songs_split": len(todo), "songs_scored": len(used)}


def build(wd: Path, run_id: str, resamples: int = stats.RESAMPLES) -> dict:
    d = report.run_dir(wd, run_id)
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    for f in ("results", "strata"):
        name = "results.jsonl" if f == "results" else "strata.json"
        if report.sha256_file(d / name) != man[f"{f}_sha256"]:
            raise ValueError(f"run {run_id}: {name} changed since the run")
    lines = (d / "results.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(x) for x in lines]
    strata = json.loads((d / "strata.json").read_text(encoding="utf-8"))
    out = {
        "schema": SCHEMA,
        "run_id": run_id,
        "split": "dev",
        "stamps": man["stamps"],
        "results_sha256": man["results_sha256"],
        "songs_split": man["songs_split"],
        "songs_scored": man["songs_scored"],
        "grid": GRID,
        "frame_s": man["frame_s"],
        "joint_levels": man["joint_levels"],
        "resamples": resamples,
    } | aggregate(rows, strata, SEEDS[0], resamples)
    if man.get("rules", scoring.RULE_VERSION) != scoring.RULE_VERSION:
        out["rules"] = man["rules"]  # v0 reports stay byte-identical (no field)
    # results_sha256 is a file hash, not a song id
    report.assert_lyric_free(out | {"results_sha256": "", "stamps": {}}, set(strata))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.vm08", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--run-id", required=True)
    r.add_argument("--split-version", required=True, metavar="vN")
    r.add_argument("--manifest", type=Path, required=True, help="full corpus manifest")
    r.add_argument("--jobs", type=int, default=8)
    r.add_argument(
        "--frame-s", type=float, default=scoring_suite.FRAME_S, help="DS-SYN pitch frame hop"
    )
    r.add_argument(
        "--rules", choices=sorted(scoring.RULESETS), default=scoring.RULE_VERSION,
        help="scoring rule version of the ratio (ADR-0034; default 0 = the v1 report)",
    )  # fmt: skip
    b = sub.add_parser("report")
    b.add_argument("--run-id", required=True)
    b.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("recompute")
    c.add_argument("report", type=Path)
    a = ap.parse_args(argv)
    try:
        wd = resolve("USN_WORK_DIR")
        if a.cmd == "run":
            root = resolve("USN_CORPUS_DIR")
            res = run(
                wd,
                root,
                a.run_id,
                a.split_version,
                a.manifest,
                jobs=a.jobs,
                frame_s=a.frame_s,
                rules=a.rules,
            )
        elif a.cmd == "report":
            a.out.write_text(report.canonical(build(wd, a.run_id)), encoding="utf-8")
            res = {"ok": True, "written": str(a.out)}
        else:
            old = a.report.read_text(encoding="utf-8")
            o = json.loads(old)
            res = {"ok": report.canonical(build(wd, o["run_id"], o["resamples"])) == old}
    except PathError as e:
        return fail_json(e)
    except (OSError, ValueError, KeyError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps(res))
    return 0 if res.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
