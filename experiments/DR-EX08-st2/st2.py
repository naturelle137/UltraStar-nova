# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX08 L1 harness (WP-M1-49): disposable (ADR-0022). DS-DEV only (M1-R5), corpus read-only.

Run with the tools environment through the corpus wrapper, from the repository root:
  st2.py run RUN [--workers 6]   per single-voice song and source: pYIN contour -> note variants
  st2.py basicpitch RUN --venv V diagnostic pretrained note model (bp_notes.py in its own venv)
  st2.py report RUN              recompute SP-K2/SP-K3 from the stored notes; aggregate JSON on
                                 stdout (lyric-free, no song ids)
Stems are those of the DR-EX07 run (--stems). Generated notes and per-song rows (numbers only)
stay under USN_WORK_DIR/runs/RUN.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from usn import beatgrid, contour, corpus, gt, metrics, rcsim, selfcheck, stats, work
from usn.paths import REPO_ROOT, resolve

HERE = Path(__file__).resolve().parent
SPLIT = REPO_ROOT / "docs/evidence/splits/split-v2.json"
STEM_RUN = "st1-l1-dev60"
SOURCES = ("spleeter", "mask", "mix")  # primary, control, lower anchor
# Segmentation variants; `base` is the headline (usn.contour defaults, frozen before this WP).
VARIANTS = {"base": {}, "voiced": {"min_probability": 0.0}}
# Grid suffix -> row key: usn.beatgrid (DR-TE08 tooling) and librosa beat_track, both on the mix.
GRIDS = {"+grid": "grid", "+lgrid": "lgrid"}
SEED = 20261205


def songs() -> tuple[list[dict], dict]:
    """The DS-DEV songs for which DR-EX07 stored stems, single lead voice only."""
    split = json.loads(SPLIT.read_text())
    wd = resolve("USN_WORK_DIR")
    recs, digest = corpus.load_manifest(wd / "manifests" / "corpus-v2.jsonl")
    if digest != split["manifest_sha256"]:
        raise SystemExit("manifest does not match split v2")
    st1 = [json.loads(x) for x in (wd / "runs" / STEM_RUN / "results.jsonl").read_text().split("\n")
           if x]  # fmt: skip
    strata = {r["id"]: r["strata"] for r in st1}
    if not set(strata) <= set(split["dev_ids"]) or set(strata) & set(split["ho_ids"]):
        raise SystemExit("stem sample is not a subset of DS-DEV")
    by_id = {r["id"]: r for r in recs}
    chosen = [by_id[i] | {"strata": strata[i]} for i in sorted(strata)]
    single = [r for r in chosen if r["voices"] == 1]
    return single, {"sampled": len(chosen), "multi_voice_excluded": len(chosen) - len(single),
                    "ds_dev": len(split["dev_ids"]), "split": "split-v2",
                    "manifest_sha256": digest}  # fmt: skip


def reference(rec: dict) -> tuple[list[dict], float | None]:
    ann = gt.derive_file(resolve("USN_CORPUS_DIR") / rec["txt"])
    beat_s = ann["header"]["timing"]["beat_s"]
    return selfcheck.voices(ann)[0], (15.0 / beat_s if beat_s else None)


def audio_path(rec: dict, source: str) -> Path:
    if source == "mix":
        return resolve("USN_CORPUS_DIR") / rec["audio"]
    return (
        resolve("USN_WORK_DIR") / "runs" / STEM_RUN / "stems" / rec["id"] / source / "vocals.flac"
    )


def to_wav(src: Path, dst: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", str(src), "-map", "0:a:0", "-ac", "1",
         "-ar", "44100", "-c:a", "pcm_s16le", str(dst)],
        check=True,
    )  # fmt: skip


def quantise(notes: list[dict], grid: dict | None) -> list[dict]:
    """Snap onsets and offsets to the quarter-beat grid (step 15/bpm s from gap_s), at least one
    step long, no overlap with the previous note. Without a grid the notes stay unchanged."""
    if not grid:
        return notes
    step, gap = 15.0 / grid["bpm"], grid["gap_s"]
    out, free = [], None
    for n in notes:
        a = round((n["onset_s"] - gap) / step)
        b = round((n["offset_s"] - gap) / step)
        if free is not None:
            a = max(a, free)
        b = max(b, a + 1)
        free = b
        out.append(n | {"onset_s": gap + a * step, "offset_s": gap + b * step})
    return out


def librosa_grid(wav: Path) -> dict:
    """Constant-tempo grid through the librosa.beat.beat_track beats (least-squares line)."""
    y, sr = contour.librosa.load(wav, sr=22050, mono=True)
    _, beats = contour.librosa.beat.beat_track(y=y, sr=sr, units="time")
    if len(beats) < 2:
        return {"status": "no-grid", "beat_grid": None}
    period, first = np.polyfit(np.arange(len(beats)), beats, 1)
    return {"status": "ok", "beat_grid": {"bpm": float(60 / period), "gap_s": float(first)}}


def contour_diag(ref: list[dict], t: np.ndarray, f0: np.ndarray, ok: np.ndarray) -> dict:
    """Diagnostic (not a KPI): frames inside pitched reference notes. voiced = share with a
    reliable frame; match = share reliable and within +-1 semitone (octave-folded); raw = share
    whose pYIN f0 estimate matches regardless of any voicing decision."""
    midi = 69 + 12 * np.log2(np.where(f0 > 0, f0, np.nan) / 440.0)
    total = voiced = match = raw = 0
    for n in ref:
        if n["kind"] not in gt.PITCHED:
            continue
        sel = (t >= n["onset_s"]) & (t < n["offset_s"])
        d = np.abs((midi[sel] - n["pitch"] + 6) % 12 - 6)
        hit = d <= 1.0 + 1e-9
        total += int(sel.sum())
        voiced += int(ok[sel].sum())
        match += int((hit & ok[sel]).sum())
        raw += int(hit.sum())
    if not total:
        return {"voiced": None, "match": None, "raw": None}
    return {"voiced": voiced / total, "match": match / total, "raw": raw / total}


def process(job: tuple) -> dict:
    rec, scratch = job
    ref, _ = reference(rec)
    out: dict = {"id": rec["id"], "sources": {}}
    pyin = contour.librosa.pyin
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        wav = Path(tmp) / "mix.wav"
        to_wav(audio_path(rec, "mix"), wav)
        bg = beatgrid.estimate_wav(wav)
        out["grid"] = {"status": bg.status, "beat_grid": bg.beat_grid,
                       "ambiguity": bg.ambiguity, "confidence": bg.confidence}  # fmt: skip
        out["lgrid"] = librosa_grid(wav)
        for source in SOURCES:
            if source != "mix":
                wav = Path(tmp) / f"{source}.wav"
                to_wav(audio_path(rec, source), wav)
            else:
                wav = Path(tmp) / "mix.wav"
            cache: list = []

            def cached(*a, _cache=cache, **k):
                # one pYIN pass per signal; fill_na=None keeps the estimate of unvoiced frames
                # (contour() only reads f0 of frames pYIN calls voiced)
                if not _cache:
                    _cache.append(pyin(*a, **k, fill_na=None))
                return _cache[0]

            contour.librosa.pyin = cached
            try:
                results = {v: contour.contour(wav, p) for v, p in VARIANTS.items()}
            finally:
                contour.librosa.pyin = pyin
            f0 = np.asarray(cache[0][0], dtype=float)
            row: dict = {"notes": {}, "contour": {}}
            for v, res in results.items():
                row["notes"][v] = res["notes"]
                for suffix, key in GRIDS.items():
                    row["notes"][v + suffix] = quantise(res["notes"], out[key]["beat_grid"])
                fr = res["frames"]
                t = np.array([x["t_s"] for x in fr])
                ok = np.array([x["voiced"] for x in fr])
                row["contour"][v] = contour_diag(ref, t, f0[: len(fr)], ok)
            row["parameters_sha256"] = {v: r["stamp"]["parameters_sha256"]
                                        for v, r in results.items()}  # fmt: skip
            out["sources"][source] = row
    return out


def run_dir(name: str, command: list[str]) -> Path:
    wd = resolve("USN_WORK_DIR")
    rdir = wd / "runs" / name
    if not rdir.exists():
        room = work.headroom(wd, need_gb=2)
        if not room["ok"]:
            raise SystemExit(f"headroom: {room}")
        rdir = work.new_run(wd, name, command)
        (rdir / "headroom.json").write_text(json.dumps(room))
    (rdir / "songs").mkdir(exist_ok=True)
    return rdir


def cmd_run(a) -> None:
    resolve("USN_CORPUS_DIR")
    rdir = run_dir(a.run, sys.argv)
    chosen, _ = songs()
    chosen = chosen[: a.limit] if a.limit else chosen
    todo = [r for r in chosen if not (rdir / "songs" / f"{r['id']}.json").exists()]
    for i in range(0, len(todo), a.workers):
        # The RC-SIM host lock keeps this load out of other jobs' measured runs. The pool must end
        # inside the lock: forked workers inherit the lock descriptor and would keep holding it.
        with rcsim.host_lock(6 * 3600), ProcessPoolExecutor(a.workers) as ex:
            batch = todo[i : i + a.workers]
            for out in ex.map(process, [(r, rdir) for r in batch]):
                path = rdir / "songs" / f"{out['id']}.json"
                path.with_suffix(".tmp").write_text(json.dumps(out))
                path.with_suffix(".tmp").rename(path)
        print(min(i + a.workers, len(todo)), "/", len(todo), flush=True)
        time.sleep(3)


def cmd_basicpitch(a) -> None:
    rdir = run_dir(a.run, sys.argv)
    chosen, _ = songs()
    chosen = chosen[: a.limit] if a.limit else chosen
    (rdir / "bp").mkdir(exist_ok=True)
    for i, rec in enumerate(chosen):
        jobs = [[str(audio_path(rec, s)), str(rdir / "bp" / f"{rec['id']}.{s}.json")]
                for s in SOURCES]  # fmt: skip
        jobs = [j for j in jobs if not Path(j[1]).exists()]
        if jobs:
            with rcsim.host_lock(6 * 3600):
                p = subprocess.run(
                    [str(a.venv / "bin/python"), str(HERE / "bp_notes.py")],
                    input=json.dumps(jobs), text=True, check=False, capture_output=True,
                    env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"},
                )  # fmt: skip
            if p.returncode:  # stderr may name corpus files: terminal only, never committed
                raise SystemExit(p.stderr[-2000:])
        print(i + 1, "/", len(chosen), flush=True)


def agg(values: list) -> dict:
    m = metrics.macro(values)
    return {k: m[k] for k in ("n", "n_undefined", "mean", "median", "ci95")}


def paired(a: dict, b: dict) -> dict:
    """Mean of per-song differences a - b over songs defined in both, bootstrap CI."""
    d = [a[i] - b[i] for i in sorted(a) if a[i] is not None and b.get(i) is not None]
    ci = stats.bootstrap([[x] for x in d], stats.mean, SEED)
    return {"n": len(d), "mean": stats.mean(d), "ci95": [ci["lower"], ci["upper"]],
            "songs_higher": sum(x > 0 for x in d)}  # fmt: skip


def folded_tempo_error(ref_bpm: float | None, gen_bpm: float | None) -> float | None:
    """Diagnostic: tempo ratio error after the best factor of 1/4..4 (halving/doubling)."""
    if not ref_bpm or not gen_bpm:
        return None
    return min(abs(gen_bpm * f / ref_bpm - 1) for f in (0.25, 0.5, 1, 2, 4))


def cmd_report(a) -> None:
    rdir = resolve("USN_WORK_DIR") / "runs" / a.run
    chosen, info = songs()
    chosen = chosen[: a.limit] if a.limit else chosen
    refs = {r["id"]: reference(r) for r in chosen}
    rows = {r["id"]: json.loads((rdir / "songs" / f"{r['id']}.json").read_text()) for r in chosen}
    notes: dict = {}
    for s in SOURCES:
        for v in (*VARIANTS, *(x + g for x in VARIANTS for g in GRIDS)):
            notes[f"{s}/{v}"] = {i: rows[i]["sources"][s]["notes"][v] for i in rows}
        bp = {i: rdir / "bp" / f"{i}.{s}.json" for i in rows}
        if all(p.exists() for p in bp.values()):
            raw = {i: json.loads(p.read_text())["notes"] for i, p in bp.items()}
            notes[f"{s}/basicpitch"] = raw
            for suffix, key in GRIDS.items():
                notes[f"{s}/basicpitch{suffix}"] = {
                    i: quantise(n, rows[i][key]["beat_grid"]) for i, n in raw.items()
                }
    out: dict = {"sample": info | {"songs": len(chosen)}, "run": json.loads(
        (rdir / "manifest.json").read_text()), "seed_paired": SEED, "chains": {}}  # fmt: skip
    per: dict = {}
    for key, gen in notes.items():
        gridkey = next((k for g, k in GRIDS.items() if key.endswith(g)), None)
        in_songs = []
        for r in chosen:
            ref, bpm = refs[r["id"]]
            grid = rows[r["id"]][gridkey]["beat_grid"] if gridkey else None
            in_songs.append({
                "id": r["id"], "ref": ref, "gen": gen[r["id"]], "bpm_ref": bpm,
                "bpm_gen": grid["bpm"] if grid else None,
            })  # fmt: skip
        k2, k3 = metrics.sp_k2(in_songs), metrics.sp_k3(in_songs)
        per[key] = {i: k2["per_song"][i] | k3["per_song"][i] for i in rows}
        chain = {"stamp_k2": k2["stamp"], "stamp_k3": k3["stamp"]}
        for m in ("match", "exact", "octave_error", "match_after_offset"):
            chain[f"k2.{m}"] = k2["macro"][m]
        for m in ("median_abs_onset_ms", "abs_gap_error_ms", "onset_f", "tempo_ratio_error"):
            chain[f"k3.{m}"] = k3["macro"][m]
        chain["k3.onset_precision"] = agg([p["onset_precision"] for p in per[key].values()])
        chain["k3.onset_recall"] = agg([p["onset_recall"] for p in per[key].values()])
        chain["k3.share_within"] = k3["share_within"]
        chain["k2.share_songs_ge_0.80"] = sum((p["match"] or 0) >= 0.80 for p in per[key].values())
        chain["notes_gen_over_ref"] = agg(
            [p["n_gen"] / p["n_ref"] if p["n_ref"] else None for p in per[key].values()]
        )
        out["chains"][key] = chain
    out["grids"] = {}
    for key in GRIDS.values():
        err = [folded_tempo_error(refs[i][1], (rows[i][key]["beat_grid"] or {}).get("bpm"))
               for i in rows]  # fmt: skip
        out["grids"][key] = {
            "ok": sum(r[key]["status"] == "ok" for r in rows.values()),
            "songs": len(rows),
            "tempo_ratio_error_folded": agg(err),
            "songs_folded_error_le_1pct": sum(e is not None and e <= 0.01 for e in err),
        }
    out["contour_diag"] = {
        f"{s}/{v}": {m: agg([rows[i]["sources"][s]["contour"][v][m] for i in rows])
                     for m in ("voiced", "match", "raw")}
        for s in SOURCES for v in VARIANTS}  # fmt: skip

    def col(key: str, m: str) -> dict:
        return {i: per[key][i][m] for i in rows}

    pairs = [("spleeter/base", "mask/base"), ("spleeter/base", "mix/base"),
             ("spleeter/voiced", "spleeter/base"), ("spleeter/base+grid", "spleeter/base"),
             ("spleeter/base+lgrid", "spleeter/base"),
             ("spleeter/voiced+grid", "spleeter/voiced"),
             ("spleeter/voiced+lgrid", "spleeter/voiced")]  # fmt: skip
    if "spleeter/basicpitch" in per:
        pairs += [("spleeter/basicpitch", "spleeter/base"),
                  ("spleeter/basicpitch", "spleeter/voiced"),
                  ("spleeter/basicpitch", "mask/basicpitch")]  # fmt: skip
    out["paired"] = {f"{x} - {y}": {m: paired(col(x, m), col(y, m))
                                    for m in ("match", "onset_f", "median_abs_onset_ms")}
                     for x, y in pairs}  # fmt: skip
    shown = [k for k in ("spleeter/base", "spleeter/voiced", "spleeter/basicpitch", "mask/base")
             if k in per]  # fmt: skip
    out["strata"] = {}
    for d in next(iter(chosen))["strata"]:
        for label in sorted({r["strata"][d] for r in chosen}):
            ids = [r["id"] for r in chosen if r["strata"][d] == label]
            cell: dict = {"n": len(ids)}
            for k in shown:
                match = [per[k][i]["match"] for i in ids if per[k][i]["match"] is not None]
                onset = [per[k][i]["median_abs_onset_ms"] for i in ids
                         if per[k][i]["median_abs_onset_ms"] is not None]  # fmt: skip
                cell[k] = {
                    "k2_match": stats.mean(match) if match else None,
                    "k3_median_abs_onset_ms": stats.mean(onset) if onset else None,
                }
            out["strata"][f"{d}={label}"] = cell
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(required=True)
    for name, f in (("run", cmd_run), ("basicpitch", cmd_basicpitch), ("report", cmd_report)):
        p = sub.add_parser(name)
        p.add_argument("run")
        p.add_argument("--limit", type=int, default=0, help="smoke test only")
        p.set_defaults(f=f)
    sub.choices["run"].add_argument("--workers", type=int, default=6)
    sub.choices["basicpitch"].add_argument("--venv", type=Path, required=True)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
