# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""SP-K6.S of the preparation chain on DS-DEV, rules v1 (WP-M4-04, DR-M20, VM-08 end to end).

run        Per song of a `usn_prep.chaingen` run and arm: the DS-SYN perfect performance of the
           generated notes is scored against the hand-made chart (usn.scoring rules v1);
           SP-K6.S = score / maximum (the form of issue #694). Next to it the metrics.md form (the
           chart sung and scored against the generated data, over the chart's own score), SP-K2,
           SP-K3 and the false-positive measures of the generator. Per-song rows (numbers and ids
           only) and the KPI-G42 stamps go to $USN_WORK_DIR/runs/<run_id>/. DS-HO is never read
           (KPI-G40).
report     Aggregate a run into the lyric-free JSON report (no per-song rows).
recompute  Rebuild a report from its run and compare byte for byte (GOV-RV2).
"""

import argparse
import json
import multiprocessing
import sys
from pathlib import Path

from usn import (
    corpus,
    fixtures,
    gt,
    metrics,
    report,
    scoring,
    scoring_suite,
    selfcheck,
    stats,
    work,
)
from usn.paths import PathError, fail_json, resolve

SCHEMA = "usn.chain-sp-k6s/0"
RULES = scoring.PRODUCT_RULES  # ADR-0034
MARGIN = 0.90  # VM-08 F margin, theta_a of the TL-K1 oracle (metrics.md)
SEED = 20261214
LANGS = ("English", "German")
# false positives (#589, usn_prep.leadeval): a generated note is outside when further than
# TOLERANCE_S from every reference note; a pause is a reference gap of GAP_S or more
TOLERANCE_S, GAP_S, MARGIN_S = 0.25, 5.0, 0.5


def _overlap(notes: list[dict], spans: list[tuple[float, float]]) -> float:
    return sum(
        max(0.0, min(n["offset_s"], b) - max(n["onset_s"], a)) for n in notes for a, b in spans
    )


def note_scores(ref: list[dict], gen: list[dict], duration: float) -> dict:
    """Generated notes of one song against its reference; notes {onset_s, offset_s, pitch}.
    outside: share of generated note time further than TOLERANCE_S from every reference note
    (false positive). gap: share of the time of reference pauses (instrumental, crowd only) that
    generated notes cover, None without a pause; gap_inner the same for the pauses between
    sung notes only (intro and outro left out). match: SP-K2. cover: share of the sung
    reference time under any generated note (recall)."""
    total = sum(n["offset_s"] - n["onset_s"] for n in gen)
    sung = sorted((r["onset_s"], r["offset_s"]) for r in ref)
    near, pauses, inner, last = [], [], [], 0.0
    for k, (a, b) in enumerate(sung):
        if a - last >= GAP_S:
            pauses.append((last + MARGIN_S, a - MARGIN_S))
            if k:  # between sung notes: a solo or a crowd part, not the intro
                inner.append(pauses[-1])
        a, b = max(a - TOLERANCE_S, near[-1][1] if near else 0.0), b + TOLERANCE_S
        if b > a:
            near.append((a, b))
        last = max(last, b - TOLERANCE_S)
    if duration - last >= GAP_S:
        pauses.append((last + MARGIN_S, duration))
    pitched = [r for r in ref if r.get("kind", "normal") in gt.PITCHED]
    sung_time = sum(r["offset_s"] - r["onset_s"] for r in pitched)
    paused, inside = sum(b - a for a, b in pauses), sum(b - a for a, b in inner)
    return {
        "outside": (total - _overlap(gen, near)) / total if total else 0.0,
        "gap": _overlap(gen, pauses) / paused if paused else None,
        "gap_inner": _overlap(gen, inner) / inside if inside else None,
        "match": metrics.sp_k2_song(ref, gen)["match"],
        "cover": _overlap(gen, [(r["onset_s"], r["offset_s"]) for r in pitched]) / sung_time,
    }


def perfect_track(model: dict, frame_s: float) -> tuple:
    """Pitch track of the DS-SYN perfect performance of the first voice of `model`."""
    _, truth = fixtures.synth(model | {"voices": model["voices"][:1]}, "perfect", audio=False)
    return scoring.load_track(scoring_suite.render_track(truth, frame_s=frame_s))


def ratio(ref_model: dict, model: dict, frame_s: float = scoring_suite.FRAME_S) -> float:
    """SP-K6.S of one song: score of the perfect performance of `model` against the chart
    `ref_model` over the maximum (rules v1). A model without notes earns 0."""
    try:
        track = perfect_track(model, frame_s)
    except ValueError:  # no notes to sing
        return 0.0
    res = scoring.score(ref_model, track, rules=RULES)
    return res["total"] / res["max_total"]


def ratio_metrics_md(ref_track: tuple, ref_total: int, model: dict) -> float:
    """SP-K6.S as metrics.md defines it: the perfect performance of the hand-made chart scored
    against the generated data, over its score against the chart itself (`ref_total`)."""
    gen = model | {"voices": model["voices"][:1]}
    return scoring.score(gen, ref_track, rules=RULES)["total"] / ref_total


def ratio_contour(
    ref_track: tuple, ref_total: int, model: dict, contour_path: Path
) -> tuple[float, float, float]:
    """SP-K6.S:c (WP-M4-06): the perfect performance of the hand-made chart scored in contour mode
    against the reference contour the preparation persisted (the song's ticks are the generated
    notes'). Returns (score / maximum, score / the chart's own score, share of the generated
    ticks without a voiced reference)."""
    contour = scoring.load_track(
        json.loads(contour_path.read_text(encoding="utf-8")), scoring.CONTOUR_SCHEMA
    )
    gen = model | {"voices": model["voices"][:1]}
    res = scoring.score(gen, ref_track, rules=RULES, contour=contour)
    ticks = sum(n["ticks"] for n in res["notes"] if n["status"] == "scored")
    unvoiced = res["contour"]["unvoiced_reference_ticks"]
    share = unvoiced / (ticks + unvoiced) if ticks + unvoiced else 0.0
    return res["total"] / res["max_total"], res["total"] / ref_total, share


def song_row(
    ref_txt: Path,
    gen_txt: Path,
    duration: float,
    frame_s: float,
    gen_contour: Path | None = None,
) -> dict | None:
    """Measures of one generated song; None when the reference cannot be scored (no scorable
    tick), so the song is counted out, not as a failure of the chain. With `gen_contour` also
    SP-K6.S:c (contour mode)."""
    ref_model = fixtures.load_model(ref_txt)
    ref_model = ref_model | {"voices": ref_model["voices"][:1]}
    ref_track = perfect_track(ref_model, frame_s)
    oracle = scoring.score(ref_model, ref_track, rules=RULES)
    if not oracle["scorable"] or not oracle["total"]:
        return None
    ref = selfcheck.voices(gt.derive_file(ref_txt))[0]
    gen = selfcheck.voices(gt.derive_file(gen_txt))[0]
    k3 = metrics.sp_k3_song(ref, gen)
    gen_model = fixtures.load_model(gen_txt)
    contour = {}
    if gen_contour is not None:
        c, c_over, unvoiced = ratio_contour(ref_track, oracle["total"], gen_model, gen_contour)
        contour = {"ratio_c": c, "ratio_c_over_oracle": c_over, "unvoiced_c": unvoiced}
    return (
        contour
        | {
            "ratio": ratio(ref_model, gen_model, frame_s),
            "ratio_md": ratio_metrics_md(ref_track, oracle["total"], gen_model),
            "oracle": oracle["total"] / oracle["max_total"],
            "k2": metrics.sp_k2_song(ref, gen)["match"],
            "k3i": k3["median_abs_onset_ms"],
            "k3ii": k3["abs_gap_error_ms"],
            "onset_f": k3["onset_f"],
            "n_gen": len(gen),
            "n_ref": len(ref),
        }
        | note_scores(ref, gen, duration)
    )


# --- aggregation ---------------------------------------------------------------------------


def bucket(language: str) -> str:
    return language if language in LANGS else "other"


def _mean_ci(values: list[float]) -> dict:
    ci = stats.bootstrap([[v] for v in values], stats.mean, SEED)
    return {"n": len(values), "mean": stats.mean(values), "ci95": [ci["lower"], ci["upper"]]}


def _ratio_block(values: list[float]) -> dict:
    """KPI-G08: macro mean and median with song bootstrap CI, share at or above the margin with
    its Wilson interval, 10th percentile."""
    med = stats.bootstrap([[v] for v in values], stats.median, SEED)
    hit = sum(v >= MARGIN - 1e-12 for v in values)
    return {
        "n": len(values),
        "median": stats.median(values),
        "median_ci95": [med["lower"], med["upper"]],
        "mean": _mean_ci(values)["mean"],
        "mean_ci95": _mean_ci(values)["ci95"],
        "p10": metrics.sp_k6_s(values)["p10"],
        "min": min(values),
        "at_or_above_margin": hit,
        "share_at_or_above_margin": hit / len(values),
        "share_wilson95": list(stats.wilson(hit, len(values))),
    }


def _rho(pairs: list[tuple[float, float]]) -> dict:
    ci = stats.bootstrap(
        [[p] for p in pairs], lambda v: metrics.spearman(*zip(*v, strict=True)) or 0.0, SEED
    )
    rho = metrics.spearman([p[0] for p in pairs], [p[1] for p in pairs])
    return {"n": len(pairs), "rho": rho, "ci95": [ci["lower"], ci["upper"]]}


def _md_form(rows: list[dict]) -> dict:
    """The metrics.md direction (chart sung, generated data scores it), with its rank
    correlation to SP-K2 and SP-K3 (onset F)."""
    return _ratio_block([r["ratio_md"] for r in rows]) | {
        "rho_k2_match": _rho([(r["ratio_md"], r["k2"]) for r in rows]),
        "rho_k3_onset_f": _rho([(r["ratio_md"], r["onset_f"]) for r in rows]),
        "rho_with_issue_form": _rho([(r["ratio_md"], r["ratio"]) for r in rows]),
    }


def _contour_form(rows: list[dict]) -> dict:
    """SP-K6.S:c, the contour mode (ADR-0034) as the baseline of the TL-K1 oracle (a): the ratio
    block, the share of generated ticks without a voiced reference, and its difference to the
    notes form of the same songs (ratio_md: the chart sung, the generated notes score it)."""
    return _ratio_block([r["ratio_c"] for r in rows]) | {
        "over_oracle": _ratio_block([r["ratio_c_over_oracle"] for r in rows]),
        "unvoiced_reference_share": _mean_ci([r["unvoiced_c"] for r in rows]),
        "minus_notes_form": _mean_ci([r["ratio_c"] - r["ratio_md"] for r in rows]),
        "songs_below_notes_form": sum(r["ratio_c"] < r["ratio_md"] - 1e-12 for r in rows),
        "rho_with_notes_form": _rho([(r["ratio_c"], r["ratio_md"]) for r in rows]),
    }


def follows(rows: list[dict]) -> dict:
    """Which of SP-K2 and SP-K3 the song score follows: rank correlation of the ratio with
    SP-K2 match, SP-K3 onset F (+-50 ms) and (negated) SP-K3 (i), and the per-song gap."""
    out = {
        "rho_k2_match": _rho([(r["ratio"], r["k2"]) for r in rows]),
        "rho_k3_onset_f": _rho([(r["ratio"], r["onset_f"]) for r in rows]),
        "rho_neg_k3_i": _rho([(r["ratio"], -r["k3i"]) for r in rows if r["k3i"] is not None]),
        "ratio_minus_k2": _mean_ci([r["ratio"] - r["k2"] for r in rows]),
        "ratio_minus_onset_f": _mean_ci([r["ratio"] - r["onset_f"] for r in rows]),
        "median_ratio_minus_k2": stats.median([r["ratio"] - r["k2"] for r in rows]),
        "median_ratio_minus_onset_f": stats.median([r["ratio"] - r["onset_f"] for r in rows]),
        "songs_ratio_above_k2": sum(r["ratio"] > r["k2"] for r in rows),
        "songs_ratio_above_onset_f": sum(r["ratio"] > r["onset_f"] for r in rows),
    }
    out["follows"] = max(
        ("k2_match", "k3_onset_f"), key=lambda k: abs(out[f"rho_{k}"]["rho"] or 0.0)
    )
    return out


def false_positives(rows: list[dict]) -> dict:
    def block(sel: list[dict]) -> dict:
        if not sel:
            return {"n": 0}
        return {
            "n": len(sel),
            "outside": _mean_ci([r["outside"] for r in sel]),
            "cover_recall": _mean_ci([r["cover"] for r in sel]),
            "k2_match": _mean_ci([r["match"] for r in sel]),
            "gap": _mean_ci([r["gap"] for r in sel if r["gap"] is not None])
            if any(r["gap"] is not None for r in sel)
            else None,
            "songs_with_note_in_pause": sum((r["gap"] or 0) > 0 for r in sel),
            "songs_with_outside_notes_above_10_percent": sum(r["outside"] > 0.10 for r in sel),
        }

    pause = [r for r in rows if r["gap"] is not None]
    inner = [r for r in rows if r["gap_inner"] is not None]
    return {
        "all": block(rows),
        "with_pause": block(pause),  # songs where the reference has an instrumental/crowd pause
        "with_inner_pause": block(inner),  # a solo or crowd part between sung notes
        "pause_definition": f"reference gap of {GAP_S:g} s or more, {MARGIN_S:g} s margin",
        "tolerance_s": TOLERANCE_S,
    }


def aggregate(rows: list[dict], languages: dict[str, str], failures: dict, expected: int) -> dict:
    """`rows`: {id, arm, ...song_row}; `languages`: id -> corpus language; `failures`:
    {arm: {reason: count}} of songs the chain did not prepare."""
    out = {}
    arms = sorted({r["arm"] for r in rows} | set(failures))
    for arm in arms:
        mine = sorted((r for r in rows if r["arm"] == arm), key=lambda r: r["id"])
        failed = sum(failures.get(arm, {}).values())
        entry = {
            "songs_expected": expected,
            "songs_prepared": len(mine) + 0,
            "songs_failed": failed,
            "failures": dict(sorted(failures.get(arm, {}).items())),
        }
        if mine:
            ratios = [r["ratio"] for r in mine]
            entry |= {
                "sp_k6_s": _ratio_block(ratios),
                "sp_k6_s_failures_as_zero": _ratio_block(ratios + [0.0] * failed),
                # perfect performance of the chart itself: the ceiling of the ratio
                "oracle": {
                    "min": min(r["oracle"] for r in mine),
                    "median": stats.median([r["oracle"] for r in mine]),
                    "songs_below_0_99": sum(r["oracle"] < 0.99 for r in mine),
                },
                # VM-08 form: score of the generated data over the score of the chart itself
                "sp_k6_s_metrics_md_form": _md_form(mine),
                **({"sp_k6_s_c": _contour_form(mine)} if all("ratio_c" in r for r in mine) else {}),
                "sp_k6_s_over_oracle": _ratio_block(
                    [r["ratio"] / r["oracle"] for r in mine if r["oracle"] > 0]
                ),
                "by_language": {
                    lang: _ratio_block(
                        [r["ratio"] for r in mine if bucket(languages[r["id"]]) == lang]
                    )
                    for lang in sorted({bucket(languages[r["id"]]) for r in mine})
                },
                "sp_k2_match": _mean_ci([r["k2"] for r in mine]),
                "sp_k3_onset_f": _mean_ci([r["onset_f"] for r in mine]),
                "sp_k3_i_median_ms": stats.median([r["k3i"] for r in mine if r["k3i"] is not None]),
                "sp_k3_ii_median_ms": stats.median(
                    [r["k3ii"] for r in mine if r["k3ii"] is not None]
                ),
                "follows": follows(mine),
                "false_positives": false_positives(mine),
            }
        out[arm] = entry
    return out


# --- run / report --------------------------------------------------------------------------


def _work(job: tuple) -> dict | None:
    sid, arm, ref_txt, gen_txt, duration, frame_s = job
    contour = gen_txt.with_name(f"{sid}.{arm}.contour.json")
    try:
        row = song_row(ref_txt, gen_txt, duration, frame_s, contour if contour.exists() else None)
    except (OSError, ValueError, KeyError, gt.GtError) as e:
        return {"id": sid, "arm": arm, "error": f"{type(e).__name__}: {e}"[:120]}
    return None if row is None else {"id": sid, "arm": arm} | row


def run(wd: Path, root: Path, run_id: str, gen_run: str, split_version: str, manifest: Path,
        splits: Path | None = None, jobs: int = 8,
        frame_s: float = scoring_suite.FRAME_S) -> dict:  # fmt: skip
    from usn import evalrun  # split rules and stamps (DS-DEV only)

    splits = splits or corpus.SPLIT_DIR
    name = f"split-{split_version}"
    sp = json.loads((splits / f"{name}.json").read_text(encoding="utf-8"))
    evalrun._require_current(splits, name)
    recs, sha = corpus.load_manifest(manifest)
    if sha != sp["manifest_sha256"]:
        raise ValueError("corpus manifest differs from the one the split was frozen on")
    by_id = {r["id"]: r for r in recs}
    gdir = report.run_dir(wd, gen_run)
    gen_rows = [json.loads(x) for x in (gdir / "rows.jsonl").read_text("utf-8").splitlines()]
    chain = json.loads((gdir / "chain.json").read_text(encoding="utf-8"))
    gen_man = json.loads((gdir / "manifest.json").read_text(encoding="utf-8"))
    if not {r["id"] for r in gen_rows} <= set(sp["dev_ids"]) - set(sp["ho_ids"]):
        raise ValueError("generation run holds a song outside DS-DEV (KPI-G40)")
    todo, failures, skipped = [], {a: {} for a in chain["arms"]}, 0
    for g in gen_rows:
        rec = by_id[g["id"]]
        if corpus._sha256(root / rec["txt"]) != rec["txt_sha256"]:
            raise ValueError(f"song {g['id']}: .txt differs from the frozen manifest")
        for arm in chain["arms"]:
            a = g["arms"].get(arm, {})
            if a.get("status") != "ok":
                why = g.get("error") or a.get("reason", "missing")
                failures[arm][why] = failures[arm].get(why, 0) + 1
            else:
                gen_txt = gdir / "songs" / f"{g['id']}.{arm}.txt"
                todo.append((g["id"], arm, root / rec["txt"], gen_txt, g["duration_s"], frame_s))
    metrics_md = report.parse_metrics()
    d = work.new_run(wd, run_id, ["usn.chainscore", "run", "--gen-run", gen_run,
                                  "--split-version", split_version])  # fmt: skip
    with multiprocessing.Pool(jobs) as pool:
        done = pool.map(_work, todo, chunksize=1)
    rows = [r for r in done if r and "error" not in r]
    for r in done:
        if r and "error" in r:  # a generated song that cannot be read is a chain failure
            failures[r["arm"]][r["error"]] = failures[r["arm"]].get(r["error"], 0) + 1
    skipped = sum(r is None for r in done)
    (d / "results.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8"
    )
    meta = {
        "languages": {g["id"]: by_id[g["id"]]["language"] for g in gen_rows},
        "failures": failures,
        "expected": len(gen_rows),
    }
    (d / "meta.json").write_text(json.dumps(meta, sort_keys=True) + "\n", encoding="utf-8")
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    kpis = ("SP-K2", "SP-K3", "SP-K6")
    man |= {
        "kind": "chain-sp-k6s",
        "frame_s": frame_s,
        "generation_run": gen_run,
        "results_sha256": report.sha256_file(d / "results.jsonl"),
        "meta_sha256": report.sha256_file(d / "meta.json"),
        "songs_unscorable_reference": skipped,
        "stamps": {
            "metrics_md_version": metrics_md["version"],
            "kpi_block_versions": {k: metrics_md["kpis"][k] for k in kpis},
            "split_version": name,
            "manifest_sha256": sha,
            "gate_list_version": evalrun._latest_gate_list(splits),
            "rc": evalrun.rc_stamp("RC-DEV"),
            "lc": "n/a",
            "product_commit": gen_man["git_commit"],
            "scoring_commit": man["git_commit"],
            "methods": {"scoring": scoring.RULESETS[RULES][0], "chain": chain},
            "models": [{"name": "spleeter-2stems", "sha256": chain["separation"]}],
            "seeds": {"order": chain["order_seed"], "bootstrap": SEED},
        },
    }
    (d / "manifest.json").write_text(json.dumps(man, indent=2, sort_keys=True) + "\n", "utf-8")
    return {"run_id": run_id, "rows": len(rows), "unscorable_reference": skipped}


def build(wd: Path, run_id: str) -> dict:
    d = report.run_dir(wd, run_id)
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    for name, key in (("results.jsonl", "results_sha256"), ("meta.json", "meta_sha256")):
        if report.sha256_file(d / name) != man[key]:
            raise ValueError(f"run {run_id}: {name} changed since the run")
    lines = (d / "results.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(x) for x in lines]
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    out = {
        "schema": SCHEMA,
        "run_id": run_id,
        "split": "dev",
        "stamps": man["stamps"],
        "results_sha256": man["results_sha256"],
        "rules": RULES,
        "margin": MARGIN,
        "frame_s": man["frame_s"],
        "resamples": stats.RESAMPLES,
        "songs_unscorable_reference": man["songs_unscorable_reference"],
        "arms": aggregate(rows, meta["languages"], meta["failures"], meta["expected"]),
    }
    # hashes and stamps are file/commit digests, not song ids
    report.assert_lyric_free(out | {"results_sha256": "", "stamps": {}}, set(meta["languages"]))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m usn.chainscore", description=__doc__.split("\n")[0]
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--run-id", required=True)
    r.add_argument("--gen-run", required=True, help="usn_prep.chaingen run id")
    r.add_argument("--split-version", required=True, metavar="vN")
    r.add_argument("--manifest", type=Path, required=True, help="full corpus manifest")
    r.add_argument("--jobs", type=int, default=8)
    r.add_argument("--frame-s", type=float, default=scoring_suite.FRAME_S)
    b = sub.add_parser("report")
    b.add_argument("--run-id", required=True)
    b.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("recompute")
    c.add_argument("report", type=Path)
    a = ap.parse_args(argv)
    try:
        wd = resolve("USN_WORK_DIR")
        if a.cmd == "run":
            res = run(wd, resolve("USN_CORPUS_DIR"), a.run_id, a.gen_run, a.split_version,
                      a.manifest, jobs=a.jobs, frame_s=a.frame_s)  # fmt: skip
        elif a.cmd == "report":
            a.out.write_text(report.canonical(build(wd, a.run_id)), encoding="utf-8")
            res = {"ok": True, "written": str(a.out)}
        else:
            old = a.report.read_text(encoding="utf-8")
            res = {"ok": report.canonical(build(wd, json.loads(old)["run_id"])) == old}
    except PathError as e:
        return fail_json(e)
    except (OSError, ValueError, KeyError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps(res))
    return 0 if res.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
