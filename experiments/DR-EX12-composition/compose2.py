# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX12 (WP-M4-05 PR 2): note-informed alignment and lyric-informed note formation on DS-DEV.

Three stages, each resumable, through with-corpus from the repo root:
  uv run --project product/prep python compose2.py prep RUN     separation, contour, lead gate (cache)
  uv run --project product/prep python compose2.py ctc RUN      eval-only: MMS_FA anchors (ADR-0023)
  uv run --project product/prep python compose2.py arms RUN     the arms, in the layout of `usn.chainscore`
Rules: README.md (PR 2). Generated songs hold the reference lyrics and stay under
USN_WORK_DIR/runs/RUN/ (ADR-0021). The `ctc` stage needs the CTC environment (CTC_VENV) of
experiments/DR-EX09-st3a/requirements-ctc.txt and the model of its models.yaml.
"""

import argparse
import hashlib
import json
import math
import multiprocessing
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from usn import contour, corpus, gt, rcsim, selfcheck, strandrun, work
from usn.paths import REPO_ROOT, resolve

from usn_prep import chaingen, clean, evaluate, lead, models, pair, song, worker

PRODUCT_ARMS = ("seq-stem", "phrase", "rsyl", "phrase-rsyl")
EVAL_ONLY = ("ctc-lines", "ctc-gate", "ctc-rsyl")  # MMS_FA weights: CC BY-NC, eval-only (ADR-0023)
ARMS = PRODUCT_ARMS + EVAL_ONLY
LANG = chaingen.LANG
BATCH, THREADS = int(os.environ.get("DR_EX12_BATCH", chaingen.BATCH)), chaingen.THREADS
CTC_WORKER = REPO_ROOT / "experiments/DR-EX09-st3a/ctc_align.py"
CTC_VENV = Path(os.environ.get("CTC_VENV", ""))

# [PROPOSAL] constants, fixed before the first scoring (README PR 2, rule 3)
SECTION_GAP_S = 2.0  # pause that ends a section of notes
SKIP_FIXED, SKIP_NOTE = 0.5, 0.1  # section left unsung: fixed + per note
UNPLACED_SYL = 0.3  # lyric line without a section: per syllable
SPAN_MARGIN_S = 0.3  # a note counts as sung this close to an anchored syllable
SPAN_HOLD_S = 1.0  # a syllable is held at most this long past its anchored end
SPAN_JOIN_S = 1.0  # spans closer than this form one sung region


# --- note-informed alignment (product-capable, training-free) ---------------------------------


def sections(grid: list[dict]) -> list[list[dict]]:
    """Notes (gridded, ordered) -> sections split at pauses of SECTION_GAP_S or more."""
    out: list[list[dict]] = []
    for n in grid:
        if out and n["onset_s"] - out[-1][-1]["offset_s"] < SECTION_GAP_S:
            out[-1].append(n)
        else:
            out.append([n])
    return out


def phrase_align(grid: list[dict], lines: list[list[str]]) -> list[dict]:
    """Monotone DP of the lyric lines against the sections of the notes: a section takes one or
    more consecutive lines (cost: log ratio of its note count to the syllable count of those
    lines, relative to the density of the whole song); a section that no line takes is not sung
    and its notes are dropped; a line without a section is left unplaced."""
    sec = sections(grid)
    if not sec or not lines:
        return grid
    n = [len(p) for p in sec]
    s = [len(x) for x in lines]
    L, P = len(s), len(n)
    density = sum(n) / max(1, sum(s))
    pre = [0]
    for x in s:
        pre.append(pre[-1] + x)
    inf = float("inf")
    f = [[inf] * (P + 1) for _ in range(L + 1)]
    back: dict[tuple[int, int], tuple[int, int, bool]] = {}
    f[0][0] = 0.0

    def relax(i, k, ni, nk, cost, kept):
        if f[i][k] + cost < f[ni][nk]:
            f[ni][nk] = f[i][k] + cost
            back[ni, nk] = (i, k, kept)

    for i in range(L + 1):
        for k in range(P + 1):
            if f[i][k] == inf:
                continue
            if k < P:
                relax(i, k, i, k + 1, SKIP_FIXED + SKIP_NOTE * n[k], False)
                for m in range(1, L - i + 1):
                    c = abs(math.log((n[k] + 1) / (density * (pre[i + m] - pre[i]) + 1)))
                    relax(i, k, i + m, k + 1, c, True)
            if i < L:
                relax(i, k, i + 1, k, UNPLACED_SYL * s[i], False)
    kept: set[int] = set()
    i, k = L, P
    while (i, k) != (0, 0):
        pi, pk, took = back[i, k]
        if took:
            kept.add(pk)
        i, k = pi, pk
    out = [x for j, p in enumerate(sec) if j in kept for x in p]
    return out or grid


# --- eval-only anchors (MMS_FA, ADR-0023) ---------------------------------------------------


def anchored(ctc: dict) -> tuple[list[float], list[float]] | None:
    """Syllable onsets and offsets of a CTC result with the leading unplaced ones filled."""
    on, off = list(ctc["onsets"]), list(ctc["offsets"])
    first = next((i for i, x in enumerate(on) if x is not None), None)
    if first is None:
        return None
    for i in range(first):
        on[i], off[i] = on[first], off[first]
    return on, off


def sung_regions(on: list[float], off: list[float]) -> list[tuple[float, float]]:
    """Where text is anchored: per syllable [onset, min(next onset, offset + hold)], joined."""
    spans = []
    for i, (a, b) in enumerate(zip(on, off, strict=True)):
        end = min(b + SPAN_HOLD_S, on[i + 1]) if i + 1 < len(on) else b + SPAN_HOLD_S
        spans.append((a, max(end, a)))
    out: list[list[float]] = []
    for a, b in spans:
        if out and a - out[-1][1] < SPAN_JOIN_S:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def ctc_gate(grid: list[dict], regions: list[tuple[float, float]]) -> list[dict]:
    kept = [
        n for n in grid
        if any(a - SPAN_MARGIN_S <= n["offset_s"] and n["onset_s"] <= b + SPAN_MARGIN_S
               for a, b in regions)
    ]  # fmt: skip
    return kept or grid


def line_starts(lines: list[list[str]], on: list[float]) -> list[float]:
    out, k = [], 0
    for line in lines:
        out.append(on[k])
        k += len(line)
    return out


# --- arms -------------------------------------------------------------------------------------


def frames_of(cache: dict) -> list[dict]:
    return [{"t_s": t, "voiced": True, "f0_hz": f} for t, f in zip(cache["t"], cache["f0"], strict=True)]


def to_text(sung: list, rec: dict, cache_name: str = "input.wav") -> bytes:
    return song.build(sung, cache_name, "Evaluation", None, LANG.get(rec["language"]))[1]


def rsyl_sung(lines, onsets, cache, base_notes):
    return evaluate.rsyl(lines, onsets, frames_of(cache), base_notes)


def make_arm(arm: str, cache: dict, lines: list[list[str]], ctc: dict | None):
    """-> (sung lines, facts). `base` is the notes of the baseline arm (seq-stem)."""
    base = clean.clean(cache["gated"])
    anc = anchored(ctc) if ctc else None
    if arm.startswith("ctc") and anc is None:
        raise ValueError("no CTC anchor")
    if arm == "seq-stem":
        return pair.pair(base, lines)
    if arm == "phrase":
        return pair.pair(phrase_align(pair.snap(base), lines), lines)
    if arm in ("rsyl", "phrase-rsyl"):
        notes = base if arm == "rsyl" else phrase_align(pair.snap(base), lines)
        sung, facts = pair.pair(notes, lines)
        if not sung:
            return sung, facts
        onsets = evaluate.projection(lines, sung)
        return rsyl_sung(lines, onsets, cache, notes), facts
    on, off = anc
    if arm == "ctc-lines":
        return pair.pair(base, lines, line_starts(lines, on))
    if arm == "ctc-gate":
        kept = ctc_gate(pair.snap(base), sung_regions(on, off))
        return pair.pair(kept, lines, line_starts(lines, on))
    if arm == "ctc-rsyl":
        return rsyl_sung(lines, on, cache, base), {"syllables_in": sum(len(x) for x in lines)}
    raise ValueError(arm)


def arms_song(job: tuple[dict, str]) -> dict:
    rec, run = job
    wd, root = resolve("USN_WORK_DIR"), resolve("USN_CORPUS_DIR")
    rdir = wd / "runs" / run
    row = {"id": rec["id"], "language": rec["language"], "arms": {}}
    try:
        cache = json.loads((rdir / "cache" / f"{rec['id']}.json").read_text())
        row["duration_s"] = cache["duration_s"]
        ref = selfcheck.voices(gt.derive_file(root / rec["txt"]))[0]
        lines = evaluate.lyric_lines(ref)
    except (OSError, ValueError, KeyError) as e:
        row["error"] = f"cache: {type(e).__name__}"
        return row
    cpath = rdir / "ctc" / f"{rec['id']}.json"
    ctc = json.loads(cpath.read_text()) if cpath.exists() else None
    for arm in ARMS:
        try:
            sung, facts = make_arm(arm, cache, lines, ctc)
            if not sung:
                raise song.SongError("NO_NOTES", "no sung note found")
            (rdir / "songs" / f"{rec['id']}.{arm}.txt").write_bytes(to_text(sung, rec))
            row["arms"][arm] = {"status": "ok", "syllables_in": facts.get("syllables_in")}
        except Exception as e:  # noqa: BLE001 - every failure is counted with its reason
            row["arms"][arm] = {"status": "error", "reason": f"{type(e).__name__}: {e}"[:120]}
    return row


# --- stage prep: the heavy part of PR 1, cached ------------------------------------------------


def prep_song(job: tuple[dict, str]) -> dict:
    rec, run = job
    wd, root = resolve("USN_WORK_DIR"), resolve("USN_CORPUS_DIR")
    rdir = wd / "runs" / run
    scratch = wd / "tmp"
    scratch.mkdir(exist_ok=True)
    row = {"id": rec["id"]}
    with tempfile.TemporaryDirectory(dir=scratch) as t:
        tmp = Path(t)
        try:
            for name, key in (("audio", "audio_sha256"), ("txt", "txt_sha256")):
                if hashlib.sha256((root / rec[name]).read_bytes()).hexdigest() != rec[key]:
                    raise ValueError("source hash changed")
            wav = tmp / "input.wav"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-nostdin", "-i", str(root / rec["audio"]),
                 "-map", "0:a:0", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(wav)],
                check=True,
            )  # fmt: skip
            x, rate = worker.read_wav(wav)
            wav.unlink()
            vocals, instrumental, sep = worker.separate(x, rate, models.model_dir(None), THREADS)
            if sep["method"] != "spleeter-2stems-onnx":
                raise ValueError(f"separation fallback: {sep}")
            stem = rdir / "stems" / f"{rec['id']}.wav"
            worker.write_mono(stem, vocals.mean(axis=1), rate)
            result = contour.contour(stem)
            ft = lead.stem_features(result, vocals, instrumental, rate)
            gated, _ = lead.select(result["notes"], ft)
            voiced = [f for f in result["frames"] if f["voiced"] and f["f0_hz"]]
            cache = {
                "duration_s": round(x.shape[0] / rate, 3),
                "gated": gated,
                "t": [round(f["t_s"], 4) for f in voiced],
                "f0": [round(f["f0_hz"], 3) for f in voiced],
            }
            path = rdir / "cache" / f"{rec['id']}.json"
            path.with_suffix(".tmp").write_text(json.dumps(cache))
            path.with_suffix(".tmp").rename(path)
        except (OSError, ValueError, subprocess.CalledProcessError) as e:
            row["error"] = f"input: {type(e).__name__}"
    return row


def batches(wd, name, records, split, digest, fn, done_dir, suffix, limit, per_batch):
    if digest != split["manifest_sha256"]:
        raise ValueError("manifest does not match the split")
    rdir = wd / "runs" / name
    if not rdir.exists():
        work.new_run(wd, name, sys.argv)
    for d in ("songs", "cache", "stems", "ctc"):
        (rdir / d).mkdir(exist_ok=True)
    todo = [r for r in chaingen.population(records, split) if not (rdir / done_dir / f"{r['id']}{suffix}").exists()]
    if limit:
        todo = todo[:limit]
    os.environ.update(OMP_NUM_THREADS=str(THREADS), OPENBLAS_NUM_THREADS=str(THREADS))
    errors = 0
    for i in range(0, len(todo), per_batch):
        batch = todo[i : i + per_batch]
        with rcsim.host_lock(6 * 3600):  # the pool ends inside the lock (host-lock fork note)
            ctx = multiprocessing.get_context("spawn")
            with ProcessPoolExecutor(len(batch), mp_context=ctx) as ex:
                results = list(ex.map(fn, [(r, name) for r in batch]))
        errors += sum("error" in r for r in results)
        yield results
        print(i + len(batch), "of", len(todo), "songs,", errors, "errors", flush=True)
        time.sleep(3)


# --- stage ctc: eval-only anchors -------------------------------------------------------------


def ctc_batch(job: tuple[list[dict], str]) -> list[str]:
    recs, run = job
    wd, root = resolve("USN_WORK_DIR"), resolve("USN_CORPUS_DIR")
    rdir = wd / "runs" / run
    jobs, lines_by = [], {}
    for rec in recs:
        ref = selfcheck.voices(gt.derive_file(root / rec["txt"]))[0]
        lines_by[rec["id"]] = evaluate.lyric_lines(ref)
        jobs.append({"id": rec["id"], "model": "mms", "audio": str(rdir / "stems" / f"{rec['id']}.wav"),
                     "lines": lines_by[rec["id"]]})  # fmt: skip
    env = {**os.environ, "ST3A_THREADS": str(THREADS), "OMP_NUM_THREADS": str(THREADS)}
    p = subprocess.run([str(CTC_VENV / "bin/python"), str(CTC_WORKER)], check=True, env=env,
                       input=json.dumps({"lines": [], "jobs": jobs}), capture_output=True, text=True)  # fmt: skip
    res = json.loads(p.stdout.strip().splitlines()[-1])["results"]
    for rec in recs:
        path = rdir / "ctc" / f"{rec['id']}.json"
        path.with_suffix(".tmp").write_text(json.dumps(res[rec["id"]]))
        path.with_suffix(".tmp").rename(path)
    return [r["id"] for r in recs]


def stage_ctc(wd, name, records, split, digest, limit, per_proc=6, procs=1):
    rdir = wd / "runs" / name
    ids = {p.stem for p in (rdir / "cache").glob("*.json")}
    todo = [r for r in chaingen.population(records, split)
            if r["id"] in ids and not (rdir / "ctc" / f"{r['id']}.json").exists()]  # fmt: skip
    if limit:
        todo = todo[:limit]
    chunk = procs * per_proc
    for i in range(0, len(todo), chunk):
        part = todo[i : i + chunk]
        groups = [part[j::procs] for j in range(procs) if part[j::procs]]
        with rcsim.host_lock(6 * 3600):
            ctx = multiprocessing.get_context("spawn")
            with ProcessPoolExecutor(len(groups), mp_context=ctx) as ex:
                list(ex.map(ctc_batch, [(g, name) for g in groups]))
        print(i + len(part), "of", len(todo), "songs", flush=True)
        time.sleep(3)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stage", choices=("prep", "ctc", "arms"))
    ap.add_argument("run")
    ap.add_argument("--limit", type=int, default=0, help="stop after this many songs (a prefix)")
    a = ap.parse_args(argv)
    if not a.run or "/" in a.run or a.run in {".", ".."}:
        ap.error("run ID must be a directory name")
    wd = resolve("USN_WORK_DIR")
    records, digest = corpus.load_manifest(wd / "manifests/corpus-v2.jsonl")
    split = json.loads(strandrun.SPLIT.read_text())
    rdir = wd / "runs" / a.run
    if a.stage == "prep":
        for _ in batches(wd, a.run, records, split, digest, prep_song, "cache", ".json", a.limit, BATCH):
            pass
    elif a.stage == "ctc":
        stage_ctc(wd, a.run, records, split, digest, a.limit)
    else:
        stamps = {"pipeline": worker.PIPELINE, "contour": contour.SCHEMA, "arms": list(ARMS),
                  "eval_only": list(EVAL_ONLY), "separation": worker.SPLEETER["sha256"],
                  "order_seed": chaingen.ORDER_SEED}  # fmt: skip
        (rdir / "chain.json").write_text(json.dumps(stamps, indent=1, sort_keys=True) + "\n")
        rows = []
        have = {p.stem for p in (rdir / "cache").glob("*.json")}
        records = [r for r in records if r["id"] in have]
        for r in batches(wd, a.run, records, split, digest, arms_song, "rows", ".none", a.limit, 24):
            rows += r
        with (rdir / "rows.jsonl").open("w") as f:
            f.writelines(json.dumps(r, sort_keys=True) + "\n" for r in rows)


if __name__ == "__main__":
    main()
