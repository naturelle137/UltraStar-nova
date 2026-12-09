# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX07 L2 downstream (WP-M2-42, disposable, ADR-0022): product chain with two ST1 stems.

Run in the product prep environment through the corpus wrapper (rules: README, section
"L2 downstream run"):
  downstream_l2.py run RUN     resumable; per song both arms (`spleeter`, `centre`) through
                               contour -> pair (known text) -> song.build, scored SP-K2..K4
  downstream_l2.py judge RUN   JSON on stdout: judgement, pure function of the stored rows
Per-song rows (numbers only) stay under USN_WORK_DIR.
"""

import argparse
import hashlib
import json
import multiprocessing
import os
import random
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from usn import contour, corpus, gt, metrics, rcsim, selfcheck, stats, vocalcut, work
from usn.paths import REPO_ROOT, resolve
from usn_prep import evaluate, models, pair, song, worker

SEED = 20261204
ORDER_SEED = f"st1-l2-down:{SEED}"
SPLIT = REPO_ROOT / "docs/evidence/splits/split-v2.json"
ST1_L2 = REPO_ROOT / "docs/evidence/reports/st1-l2.json"
ARMS = ("spleeter", "centre")
BATCH, THREADS = 4, 2
MARGIN = 0.02  # non-inferiority margin of rule 7
F_K2, F_K3_I, F_K3_II, F_K4 = 0.90, 36.0, 25.0, 0.80
LANG = {"English": "en", "German": "de"}


def bucket(language: str) -> str:
    """Rules 5 and 8: English, German, other."""
    return language if language in LANG else "other"


def population() -> list[dict]:
    """DS-DEV songs in the pre-registered order (rules 1, 2): single voice only."""
    split = json.loads(SPLIT.read_text())
    recs, digest = corpus.load_manifest(resolve("USN_WORK_DIR") / "manifests/corpus-v2.jsonl")
    if digest != split["manifest_sha256"]:
        raise SystemExit("manifest does not match split v2")
    if set(split["dev_ids"]) & set(split["ho_ids"]):
        raise SystemExit("split overlap")
    pool = sorted((r for r in recs if r["id"] in set(split["dev_ids"])), key=lambda r: r["id"])
    if len(pool) != len(split["dev_ids"]):
        raise SystemExit("DS-DEV ids missing in the manifest")
    order = list(range(len(pool)))
    random.Random(ORDER_SEED).shuffle(order)
    return [pool[i] for i in order]


def stem_of(arm: str, x: np.ndarray, rate: int) -> tuple[np.ndarray, dict]:
    if arm == "spleeter":
        voc, sep = worker.separate(x, rate, models.model_dir(None), THREADS)
        if sep["method"] != "spleeter-2stems-onnx":
            raise ValueError(f"separation fallback: {sep}")
        return voc, sep
    _acc, voc = vocalcut.centre_cancel(x.T.astype(np.float64))
    return voc.mean(axis=0).astype(np.float32), {"method": "centre"}


def chain(arm: str, x: np.ndarray, rate: int, rec: dict, ref: list, lines: list, tmp: Path) -> dict:
    vocals, sep = stem_of(arm, x, rate)
    stem = tmp / f"{arm}.wav"
    worker.write_mono(stem, vocals, rate)
    sung, facts = pair.pair(contour.contour(stem)["notes"], lines)
    stem.unlink()
    if not sung:
        raise song.SongError("NO_NOTES", "no sung note found")
    _model, txt = song.build(sung, "input.wav", "Evaluation", None, LANG.get(rec["language"]))
    out = tmp / f"{arm}-song.txt"
    out.write_bytes(txt)
    gen = selfcheck.voices(gt.derive_file(out))[0]
    out.unlink()
    k2, k3 = metrics.sp_k2_song(ref, gen), metrics.sp_k3_song(ref, gen)
    k4 = metrics.sp_k4_song(ref, evaluate.aligned(ref, evaluate.projection(lines, sung)))
    return {
        "status": "ok", "separation": sep["method"], "n_gen": len(gen),
        "k2": {k: k2[k] for k in ("match", "exact", "octave_error")},
        "k3": {k: k3[k] for k in ("median_abs_onset_ms", "abs_gap_error_ms", "onset_f")},
        "k4": {k: k4[k] for k in ("syllable_share", "line_share", "n_syllables")},
        "syllables_in": facts["syllables_in"],
    }  # fmt: skip


def one_song(rec: dict) -> dict:
    root, scratch = resolve("USN_CORPUS_DIR"), resolve("USN_WORK_DIR") / "tmp"
    scratch.mkdir(exist_ok=True)
    row = {"id": rec["id"], "language": rec["language"], "arms": {}}
    with tempfile.TemporaryDirectory(dir=scratch) as t:
        tmp = Path(t)
        try:
            for path, key in (
                (root / rec["audio"], "audio_sha256"),
                (root / rec["txt"], "txt_sha256"),
            ):
                if hashlib.sha256(path.read_bytes()).hexdigest() != rec[key]:
                    raise ValueError("source hash changed")
            wav = tmp / "input.wav"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-nostdin", "-i", str(root / rec["audio"]),
                 "-map", "0:a:0", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(wav)],
                check=True,
            )  # fmt: skip
            x, rate = worker.read_wav(wav)
            wav.unlink()
            ref = selfcheck.voices(gt.derive_file(root / rec["txt"]))[0]
            lines = evaluate.lyric_lines(ref)
        except (OSError, ValueError, subprocess.CalledProcessError) as e:
            row["error"] = f"input: {type(e).__name__}"
            return row
        for arm in ARMS:
            try:
                row["arms"][arm] = chain(arm, x, rate, rec, ref, lines, tmp)
            except Exception as e:  # noqa: BLE001 - every failure is counted with its reason
                row["arms"][arm] = {"status": "error", "reason": f"{type(e).__name__}: {e}"[:120]}
    return row


def cmd_run(a) -> None:
    wd = resolve("USN_WORK_DIR")
    rdir = wd / "runs" / a.run
    if not rdir.exists():
        work.new_run(wd, a.run, sys.argv)
    rows = rdir / "rows.jsonl"
    done = {json.loads(x)["id"] for x in rows.read_text().splitlines()} if rows.exists() else set()
    todo = [r for r in population() if r["voices"] == 1 and r["id"] not in done]
    if a.limit:
        todo = todo[: a.limit]
    os.environ.update(OMP_NUM_THREADS=str(THREADS), OPENBLAS_NUM_THREADS=str(THREADS))
    for i in range(0, len(todo), BATCH):
        batch = todo[i : i + BATCH]
        with rcsim.host_lock(6 * 3600):  # the pool ends inside the lock (host-lock fork note)
            with ProcessPoolExecutor(
                len(batch), mp_context=multiprocessing.get_context("spawn")
            ) as ex:
                results = list(ex.map(one_song, batch))
        with rows.open("a") as f:
            f.writelines(json.dumps(r, sort_keys=True) + "\n" for r in results)
        print(len(done) + i + len(batch), "songs", flush=True)
        time.sleep(3)  # a turn at the lock for other measuring jobs


def summary(values: list[float]) -> dict:
    ci = stats.bootstrap([[v] for v in values], stats.mean, SEED)
    return {"n": len(values), "mean": stats.mean(values), "median": stats.median(values),
            "ci95": [ci["lower"], ci["upper"]]}  # fmt: skip


def arm_values(oks: dict[str, dict]) -> dict:
    """Per-arm aggregates over the songs scored for the arm (rule 5)."""
    inf = float("inf")  # a song without a matched note ranks above every limit
    k3i = [r["k3"]["median_abs_onset_ms"] for r in oks.values()]
    k3ii = [r["k3"]["abs_gap_error_ms"] for r in oks.values()]
    out = {
        "scored": len(oks),
        "sp_k2_match": summary([r["k2"]["match"] for r in oks.values()]),
        "sp_k2_octave_error": summary([r["k2"]["octave_error"] for r in oks.values()]),
        "sp_k3_i_median_ms": stats.median([inf if v is None else v for v in k3i]),
        "sp_k3_ii_median_ms": stats.median([inf if v is None else v for v in k3ii]),
        "sp_k3_songs_without_match": sum(v is None for v in k3i),
        "sp_k3_onset_f": summary([r["k3"]["onset_f"] for r in oks.values()]),
        "sp_k4_syllable_share": {}, "sp_k4_line_share": summary(
            [r["k4"]["line_share"] for r in oks.values() if r["k4"]["line_share"] is not None]),
    }  # fmt: skip
    for lang in sorted({r["language"] for r in oks.values()}):
        v = [r["k4"]["syllable_share"] for r in oks.values()
             if r["language"] == lang and r["k4"]["syllable_share"] is not None]  # fmt: skip
        if v:
            out["sp_k4_syllable_share"][lang] = summary(v)
    return out


def judge_rows(rows: list[dict], expected: int, excluded_multi_voice: int) -> dict:
    """WP-M2-42 judgement (rules 4..8), a pure function of the stored rows."""
    by = {r["id"]: r for r in rows}
    ok = {arm: {i: r["arms"][arm] | {"language": bucket(r["language"])} for i, r in by.items() if r["arms"].get(arm, {}).get("status") == "ok"}
          for arm in ARMS}  # fmt: skip
    errors = {arm: {} for arm in ARMS}
    for i, r in by.items():
        for arm in ARMS:
            if i not in ok[arm]:
                why = r.get("error") or r["arms"].get(arm, {}).get("reason", "missing")
                errors[arm][why] = errors[arm].get(why, 0) + 1
    out: dict = {
        "stamps": {k: metrics.stamp(k) for k in ("SP-K2", "SP-K3", "SP-K4")},
        "params": {"margin": MARGIN, "seed": SEED, "resamples": stats.RESAMPLES},
        "population": {"ds_dev": expected + excluded_multi_voice, "excluded_multi_voice":
                       excluded_multi_voice, "expected": expected, "rows": len(rows),
                       "complete": len(rows) == expected},
        "errors": errors, "arms": {arm: arm_values(ok[arm]) for arm in ARMS},
    }  # fmt: skip
    s = out["arms"]["spleeter"]
    k4 = s["sp_k4_syllable_share"]
    c3 = {
        "sp_k2": {"value": s["sp_k2_match"]["mean"], "limit": F_K2, "holds": s["sp_k2_match"]["mean"] >= F_K2},
        "sp_k3": {"i_ms": s["sp_k3_i_median_ms"], "ii_ms": s["sp_k3_ii_median_ms"], "limit_i_ms": F_K3_I,
                  "limit_ii_ms": F_K3_II,
                  "holds": s["sp_k3_i_median_ms"] <= F_K3_I and s["sp_k3_ii_median_ms"] <= F_K3_II},
        "sp_k4": {lang: {"n": k4[lang]["n"], "value": k4[lang]["mean"], "limit": F_K4,
                         "holds": k4[lang]["n"] >= metrics.K4_MIN_SONGS and k4[lang]["mean"] >= F_K4}
                  for lang in ("English", "German") if lang in k4},
    }  # fmt: skip
    c3["sp_k4"]["holds"] = all(
        c3["sp_k4"].get(lang, {}).get("holds", False) for lang in ("English", "German")
    )
    c3["holds"] = c3["sp_k2"]["holds"] and c3["sp_k3"]["holds"] and c3["sp_k4"]["holds"]
    out["component_3_spleeter"] = c3
    both = sorted(set(ok["spleeter"]) & set(ok["centre"]))
    metr = {"sp_k2_match": lambda r: r["k2"]["match"], "sp_k3_onset_f": lambda r: r["k3"]["onset_f"],
            "sp_k4_syllable_share": lambda r: r["k4"]["syllable_share"]}  # fmt: skip
    langs = {i: bucket(by[i]["language"]) for i in both}
    paired: dict = {}
    for name, f in metr.items():
        ids = [
            i for i in both if f(ok["spleeter"][i]) is not None and f(ok["centre"][i]) is not None
        ]
        cand = {i: f(ok["spleeter"][i]) for i in ids}
        base = {i: f(ok["centre"][i]) for i in ids}
        res = stats.paired(cand, base, MARGIN, SEED)
        diffs = [cand[i] - base[i] for i in ids]
        res |= {
            "median_difference": stats.median(diffs),
            "spleeter_better": sum(d > 0 for d in diffs),
            "superior": res["lower_bound"] > 0,
            "non_inferior": res["pass"],
            "by_language": {},
        }
        for lang in sorted(set(langs.values())):
            d = [cand[i] - base[i] for i in ids if langs[i] == lang]
            if d:
                res["by_language"][lang] = {"n": len(d), "mean_difference": stats.mean(d),
                                            "spleeter_better": sum(x > 0 for x in d)}  # fmt: skip
        paired[name] = res
    out["paired_spleeter_minus_centre"] = {"songs_scored_both": len(both), **paired}
    l2 = json.loads(ST1_L2.read_text())["judge"]["f"]["components_1_and_2_hold"]
    non_inferior = all(paired[k]["non_inferior"] for k in metr)
    out["selection"] = {
        "components_1_and_2_hold": l2, "non_inferior_on_all": non_inferior,
        "selected": "spleeter" if l2 and non_inferior else "centre",
    }  # fmt: skip
    return out


def cmd_judge(a) -> None:
    pool = population()
    single = [r for r in pool if r["voices"] == 1]
    rows = [
        json.loads(x)
        for x in (resolve("USN_WORK_DIR") / "runs" / a.run / "rows.jsonl").read_text().splitlines()
    ]
    json.dump(
        judge_rows(rows, len(single), len(pool) - len(single)), sys.stdout, indent=1, sort_keys=True
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("run")
    p.add_argument("run")
    p.add_argument("--limit", type=int, default=0, help="stop after this many songs (a prefix)")
    p.set_defaults(f=cmd_run)
    p = sub.add_parser("judge")
    p.add_argument("run")
    p.set_defaults(f=cmd_judge)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
