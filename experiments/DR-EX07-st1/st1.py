# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX07 L1 harness (WP-M1-47): disposable (ADR-0022). DS-DEV only (M1-R5), corpus read-only.

Run with the tools environment through the corpus wrapper, from the repository root:
  st1.py run RUN [--n 60]      stratified DS-DEV sample: separate with all methods, score SP-K1 (a)
  st1.py rcsim PREFIX          indicative SP-K8/SP-K9: RC-SIM LC-0, 3 songs x all methods
  st1.py report RUN PREFIX     aggregate to JSON on stdout (lyric-free, no song ids)
  st1.py recompute RUN         SP-K1 version 3 (VLI, dL, VLI-L) from the stored stems: aggregate
                               JSON on stdout, plus the deviation of VLI from the stored rows
  st1.py l2 RUN                L2 (WP-M2-30): centre and spleeter on every DS-DEV song in the
                               pre-registered order, eval-only stems of the L1 sample rescored
  st1.py judge RUN             L2 judgement of SP-K1 (a) version 3 from the stored rows: JSON on stdout
Method environments: --venvs DIR with DIR/{spleeter,htdemucs,umxhq}/bin/python (requirements-*.txt).
Per-song outputs (FLAC stems, per-song rows) only under USN_WORK_DIR/runs/.
"""

import argparse
import hashlib
import json
import math
import os
import random
import subprocess
import sys
import time
import tomllib
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
import yaml_lite  # local: minimal manifest reader
from usn import corpus, gt, metrics, rcsim, selfcheck, stats, work
from usn.paths import REPO_ROOT, resolve

HERE = Path(__file__).resolve().parent
METHODS = ("centre", "mask", "spleeter", "htdemucs", "umxhq")
BASELINES = ("centre", "mask")
SEED = 20261204
SPLIT = REPO_ROOT / "docs/evidence/splits/split-v2.json"
GUARD_S = 0.1
BULK_THREADS = 8
L2_METHODS = ("centre", "spleeter")  # baseline and the admissible candidate (WP-M2-30)
L2_UPPER = ("htdemucs", "umxhq")  # eval-only, only on the L1 sample (ADR-0023)
L2_BASELINE, L2_CANDIDATE = "centre", "spleeter"
L2_ORDER_SEED = f"st1-l2:{SEED}"
L1_RUN = "st1-l1-dev60"
L2_BATCH, L2_THREADS = 3, 6  # songs in parallel and threads per song
LEVEL_LIMIT_DB = -3.0  # SP-K1 F (2): median dL of the candidate >= this


def verify_models() -> int:
    root, n = resolve("USN_MODEL_DIR"), 0
    for folder, name, digest in yaml_lite.files(HERE / "models.yaml"):
        with open(root / folder / name, "rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise SystemExit(f"hash mismatch: {folder}/{name}")
        n += 1
    return n


def dev_pool() -> list[dict]:
    split = json.loads(SPLIT.read_text())
    manifest = resolve("USN_WORK_DIR") / "manifests" / "corpus-v2.jsonl"
    recs, digest = corpus.load_manifest(manifest)
    if digest != split["manifest_sha256"]:
        raise SystemExit("manifest does not match split v2")
    dev = set(split["dev_ids"])
    if dev & set(split["ho_ids"]):
        raise SystemExit("split overlap")
    pool = sorted((r for r in recs if r["id"] in dev), key=lambda r: r["id"])
    if len(pool) != len(dev):
        raise SystemExit("DS-DEV ids missing in the manifest")
    return pool


def sample(n: int) -> list[dict]:
    """n DS-DEV songs balanced over all KPI-G16 strata (same draw as split/2), with labels."""
    pool = dev_pool()
    labels = corpus.stratum_labels(pool)
    chosen = sorted(corpus.balanced_draw(labels, n, random.Random(f"st1:{SEED}")))
    return [pool[i] | {"strata": {d: v[i] for d, v in labels.items()}} for i in chosen]


def python_for(method: str, venvs: Path) -> str:
    return sys.executable if method in BASELINES else str(venvs / method / "bin/python")


def worker_argv(method: str, venvs: Path, rec: dict, outdir: Path) -> list[str]:
    audio = resolve("USN_CORPUS_DIR") / rec["audio"]
    return [python_for(method, venvs), str(HERE / "separate.py"), method, str(audio), str(outdir)]


def worker_env() -> dict:
    return {**os.environ, "PYTHONPATH": str(REPO_ROOT / "tools/src")}


def mono(path: Path) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0", "-ac", "2",
         "-ar", "44100", "-f", "s16le", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    return np.frombuffer(raw, dtype="<i2").reshape(-1, 2).mean(axis=1) / 32768.0


def level_change_db(notes: list[dict], mix: np.ndarray, acc: np.ndarray) -> float | None:
    """Vectorised usn.metrics.sp_k1_level_change_db (SP-K1 version 3, dL in dB)."""
    n = min(len(mix), len(acc))
    off = np.ones(n, bool)
    for r in notes:
        a = max(0, round((r["onset_s"] - metrics.LEVEL_GUARD_S) * 44100))
        b = min(n, round((r["offset_s"] + metrics.LEVEL_GUARD_S) * 44100))
        off[a : max(a, b)] = False
    em, ea = float(np.sum(mix[:n][off] ** 2)), float(np.sum(acc[:n][off] ** 2))
    return 10 * math.log10(ea / em) if em > 0 and ea > 0 else None


def _salience_db(frames: np.ndarray, win: np.ndarray, f0: float) -> np.ndarray:
    """Harmonic salience in dB of every row of `frames` (as usn.metrics._salience_db)."""
    seg = frames * win
    k = np.arange(seg.shape[1])
    total = np.zeros(len(seg))
    for h in range(1, metrics.VLI_PARAMS["harmonics"] + 1):
        f = h * f0
        if f >= 44100 / 2:
            break
        total += np.abs(seg @ np.exp(-2j * math.pi * f / 44100 * k)) ** 2 / np.sum(win**2)
    return 10 * np.log10(total + metrics.VLI_PARAMS["floor"])


def vli_diffs_db(notes: list[dict], mix: np.ndarray, acc: np.ndarray) -> list[float]:
    """Vectorised frame differences of usn.metrics.sp_k1_vli (same frames, same order)."""
    size = round(metrics.VLI_PARAMS["frame_s"] * 44100)
    hop, n = metrics.VLI_PARAMS["hop_s"], min(len(mix), len(acc))
    win = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(size) / size)
    idx = np.arange(size)
    diffs: list[float] = []
    for r in (r for r in notes if r.get("kind", "normal") in metrics.PITCHED):
        k0 = math.ceil(r["onset_s"] / hop - metrics.EPS)
        ks = np.arange(k0, math.ceil((r["offset_s"] - metrics.EPS) / hop) + 1)
        ks = ks[ks * hop < r["offset_s"] - metrics.EPS]
        starts = np.array([round(k * hop * 44100) - size // 2 for k in ks], dtype=int)
        starts = starts[(starts >= 0) & (starts + size <= n)]
        if not len(starts):
            continue
        f0 = metrics._hz(r["pitch"])
        at = starts[:, None] + idx
        diffs += (_salience_db(acc[at], win, f0) - _salience_db(mix[at], win, f0)).tolist()
    return diffs


def sp_k1(notes: list[dict], mix: np.ndarray, acc: np.ndarray) -> dict:
    """SP-K1 (a) version 3 for one song: the result of usn.metrics.sp_k1_vli without `diffs_db`."""
    diffs = vli_diffs_db(notes, mix, acc)
    vli = float(np.median(diffs)) if diffs else None
    level = level_change_db(notes, mix, acc)
    return {
        "stamp": metrics.stamp("SP-K1", procedure="a", level_guard_s=metrics.LEVEL_GUARD_S,
                               **metrics.VLI_PARAMS),
        "frames": len(diffs), "vli_db": vli, "delta_l_db": level,
        "vli_l_db": vli - level if vli is not None and level is not None else None,
    }  # fmt: skip


def score(job: tuple) -> dict:
    audio, acc_path, notes = job
    return sp_k1(notes, mono(audio), mono(acc_path))


def cmd_run(a) -> None:
    resolve("USN_CORPUS_DIR")
    wd = resolve("USN_WORK_DIR")
    verify_models()
    rdir = wd / "runs" / a.run
    if not rdir.exists():
        room = work.headroom(wd, need_gb=a.need_gb)
        if not room["ok"]:
            raise SystemExit(f"headroom: {room}")
        rdir = work.new_run(wd, a.run, sys.argv)
        (rdir / "headroom.json").write_text(json.dumps(room))
    rows = rdir / "results.jsonl"
    done = set()
    if rows.exists():
        done = {(r["id"], r["method"]) for r in map(json.loads, rows.read_text().splitlines())}
    songs = sample(a.n)
    for i, rec in enumerate(songs):
        todo = [m for m in METHODS if (rec["id"], m) not in done]
        if not todo:
            continue
        ann = gt.derive_file(resolve("USN_CORPUS_DIR") / rec["txt"])
        notes = [n for voice in selfcheck.voices(ann) for n in voice]
        # Holding the RC-SIM host lock keeps this load out of other jobs' measured runs.
        with rcsim.host_lock(6 * 3600):
            out, jobs = {}, {}
            for m in todo:
                d = rdir / "stems" / rec["id"] / m
                p = subprocess.run(
                    worker_argv(m, a.venvs, rec, d),
                    env=worker_env() | {"ST1_THREADS": str(BULK_THREADS)},
                    capture_output=True, text=True, check=False,
                )  # fmt: skip
                if p.returncode == 0:
                    out[m] = {"worker": json.loads(p.stdout.splitlines()[-1])}
                    audio = resolve("USN_CORPUS_DIR") / rec["audio"]
                    jobs[m] = (audio, d / "accompaniment.flac", notes)
                else:
                    last = (p.stderr.strip().splitlines() or ["?"])[-1]
                    out[m] = {"error": last[:300]}
            with ProcessPoolExecutor(5) as ex:
                for m, res in zip(jobs, ex.map(score, jobs.values()), strict=True):
                    out[m] |= res
        with rows.open("a") as f:
            for m in todo:
                f.write(json.dumps({"id": rec["id"], "method": m, "strata": rec["strata"]}
                                   | out[m]) + "\n")  # fmt: skip
        print(i + 1, "/", len(songs), {m: round(out[m].get("vli_db") or 0, 2) for m in todo},
              {m: out[m]["error"] for m in todo if "error" in out[m]}, flush=True)  # fmt: skip
        time.sleep(3)  # let a waiting measured run take the lock


# --- RC-SIM --------------------------------------------------------------------------------


def busy_pct(seconds: float) -> float:
    def read():
        f = [int(x) for x in Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:9]]
        return sum(f), f[3] + f[4]

    t0, i0 = read()
    time.sleep(seconds)
    t1, i1 = read()
    return 100 * (1 - (i1 - i0) / (t1 - t0))


def rcsim_songs() -> list[dict]:
    """3 songs of the n=60 sample at the duration quartiles Q1, median, Q3."""
    s = sorted(sample(60), key=lambda r: (r["audio_duration_s"], r["id"]))
    return [s[len(s) // 4], s[len(s) // 2], s[3 * len(s) // 4]]


def cmd_rcsim(a) -> None:
    wd = resolve("USN_WORK_DIR")
    verify_models()
    room = work.headroom(wd, need_gb=2)
    if not room["ok"]:
        raise SystemExit(f"headroom: {room}")
    cfg = tomllib.loads(rcsim.CONFIG.read_text())
    log = wd / "runs" / f"{a.prefix}-attempts.jsonl"
    done = set()
    if log.exists():
        done = {(r["song"], r["method"]) for r in map(json.loads, log.read_text().splitlines())
                if r["valid"] and r["exit_code"] == 0}  # fmt: skip
    deadline = time.monotonic() + a.budget_s
    pending = [(k, rec, m) for m in a.methods for k, rec in enumerate(rcsim_songs(), 1)
               if (k, m) not in done]  # fmt: skip
    attempt = 0
    while pending and time.monotonic() < deadline:
        k, rec, m = pending[0]
        with rcsim.host_lock(3600):
            busy = busy_pct(20)
            if busy <= a.quiet_pct:
                attempt += 1
                rid = f"{a.prefix}-{m}-s{k}-{int(time.time())}"
                out = wd / "runs" / f"{rid}-stems"
                r = rcsim.run(cfg, "LC-0", worker_argv(m, a.venvs, rec, out), wd, run_id=rid,
                              capture=True)  # fmt: skip
            else:
                r = None
        if r is None:
            print("host busy", round(busy, 1), "% - waiting", flush=True)
            time.sleep(60)
            continue
        text = (Path(r["run_dir"]) / "stdout.txt").read_text().strip().splitlines()
        ok = r["exit_code"] == 0 and bool(text)
        row = {"song": k, "method": m, "run_id": rid, "valid": r["valid"],
               "exit_code": r["exit_code"], "wall_s": r["wall_s"], "pre_busy_pct": busy,
               "hygiene": r["hygiene"], "violations": len(r["violations"]),
               "scope": r["scope"], "scope_live": r["scope_live"],
               "worker": json.loads(text[-1]) if ok else None}  # fmt: skip
        with log.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(m, k, "valid" if r["valid"] else "INVALID", r["exit_code"], r["wall_s"],
              r["hygiene"], flush=True)  # fmt: skip
        pending.pop(0)
        if not r["valid"]:
            pending.append((k, rec, m))
        time.sleep(3)
    print("pending", [(m, k) for k, _, m in pending], "attempts", attempt)


# --- report --------------------------------------------------------------------------------


def summary(values: list[float]) -> dict:
    ci = stats.bootstrap([[v] for v in values], stats.mean, SEED)
    return {"n": len(values), "mean": stats.mean(values), "median": stats.median(values),
            "min": min(values), "max": max(values), "ci95": [ci["lower"], ci["upper"]]}  # fmt: skip


def paired(cand: dict, ref: dict) -> dict:
    """KPI-G07, margin 0, VLI lower is better: bound on (reference - candidate) >= 0 passes."""
    res = stats.paired({i: -v for i, v in cand.items()}, {i: -v for i, v in ref.items()}, 0.0, SEED)
    ids = set(cand) & set(ref)
    ci = stats.bootstrap([[cand[i] - ref[i]] for i in sorted(ids)], stats.mean, SEED)
    return {"n": res["n"], "mean_vli_difference_db": -res["mean_difference"],
            "ci95": [ci["lower"], ci["upper"]], "one_sided_upper_db": -res["lower_bound"],
            "candidate_better_songs": sum(cand[i] < ref[i] for i in ids),
            "pass": res["pass"]}  # fmt: skip


def level(row: dict) -> float:
    """dL of a stored row (rows of the first run name it off_note_level_db: same definition)."""
    return row["delta_l_db"] if "delta_l_db" in row else row["off_note_level_db"]


def cmd_report(a) -> None:
    wd = resolve("USN_WORK_DIR")
    rows = [json.loads(x) for x in (wd / "runs" / a.run / "results.jsonl").read_text().splitlines()]
    by = {m: {r["id"]: r for r in rows if r["method"] == m} for m in METHODS}
    vli = {m: {i: r["vli_db"] for i, r in by[m].items() if r.get("vli_db") is not None}
           for m in METHODS}  # fmt: skip
    common = sorted(set.intersection(*(set(v) for v in vli.values())))
    out = {"stamp": metrics.stamp("SP-K1", procedure="a", level_guard_s=metrics.LEVEL_GUARD_S,
                                  **metrics.VLI_PARAMS), "songs_sampled": len({r["id"] for r in rows}), "songs_common": len(common),
           "seed": SEED, "methods": {}, "paired": {}, "strata": {}}  # fmt: skip
    for m in METHODS:
        ok = [by[m][i] for i in common]
        off = [level(r) for r in ok]
        out["methods"][m] = {
            "vli_db": summary([r["vli_db"] for r in ok]),
            "off_note_level_db": summary(off),
            "vli_minus_off_note_level_db": summary(
                [r["vli_db"] - level(r) for r in ok]),
            "rc_dev_rtf_p90_diag": stats.percentile([r["worker"]["rtf"] for r in ok], 90)[0],
            "stem_bytes_mean": stats.mean([r["worker"]["bytes"] for r in ok]),
            "clipped_samples_acc": sum(r["worker"]["clipped"]["accompaniment"] for r in ok),
            "errors": sorted({r["error"] for r in by[m].values() if "error" in r}),
            "undefined_or_failed": len(by[m]) - len(vli[m]),
        }  # fmt: skip
    adj = {m: {i: by[m][i]["vli_db"] - level(by[m][i]) for i in common}
           for m in METHODS}  # fmt: skip
    for c in METHODS:
        for b in BASELINES:
            if c != b:
                out["paired"][f"{c}-vs-{b}"] = paired(
                    {i: vli[c][i] for i in common}, {i: vli[b][i] for i in common}
                )
                out["paired"][f"{c}-vs-{b}-level-adjusted-diag"] = paired(adj[c], adj[b])
    dims = by["centre"][common[0]]["strata"]
    for d in dims:
        for label in sorted({by["centre"][i]["strata"][d] for i in common}):
            ids = [i for i in common if by["centre"][i]["strata"][d] == label]
            cell = {"n": len(ids), "vli_mean_db": {m: stats.mean([vli[m][i] for i in ids])
                                                   for m in METHODS}}  # fmt: skip
            out["strata"][f"{d}={label}"] = cell
    log = wd / "runs" / f"{a.prefix}-attempts.jsonl"
    if log.exists():
        out["rcsim_attempts"] = [
            {k: v for k, v in json.loads(x).items()} for x in log.read_text().splitlines()
        ]
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


def cmd_recompute(a) -> None:
    """SP-K1 version 3 from the stored stems of RUN (no separation): per method VLI, dL and
    VLI-L (mean and median over the songs with a value), songs with dL < -3 dB, and the largest
    deviation of the recomputed VLI from the run's stored `vli_db` (the oracle)."""
    resolve("USN_CORPUS_DIR")
    rdir = resolve("USN_WORK_DIR") / "runs" / a.run
    rows = [json.loads(x) for x in (rdir / "results.jsonl").read_text().splitlines()]
    recs = {r["id"]: r for r in dev_pool()}
    notes = {}
    for i in {r["id"] for r in rows}:
        ann = gt.derive_file(resolve("USN_CORPUS_DIR") / recs[i]["txt"])
        notes[i] = [n for voice in selfcheck.voices(ann) for n in voice]
    ok = [r for r in rows if r.get("vli_db") is not None]
    jobs = [(resolve("USN_CORPUS_DIR") / recs[r["id"]]["audio"],
             rdir.parent / r.get("source_run", rdir.name) / "stems" / r["id"] / r["method"]
             / "accompaniment.flac", notes[r["id"]])
            for r in ok]  # fmt: skip
    with ProcessPoolExecutor(a.workers) as ex:
        res = list(ex.map(score, jobs))
    out = {"stamp": res[0]["stamp"], "songs": len({r["id"] for r in ok}), "methods": {}}
    for m in [m for m in METHODS if any(r["method"] == m for r in ok)]:
        pick = [(r, x) for r, x in zip(ok, res, strict=True) if r["method"] == m]
        col = {k: [x[k] for _, x in pick if x[k] is not None]
               for k in ("vli_db", "delta_l_db", "vli_l_db")}  # fmt: skip
        out["methods"][m] = {k: {"n": len(v), "mean": stats.mean(v), "median": stats.median(v)}
                             for k, v in col.items()} | {
            "songs_level_loss_gt_3db": sum(v < -3 for v in col["delta_l_db"]),
            "max_abs_vli_deviation_db": max(abs(x["vli_db"] - r["vli_db"]) for r, x in pick),
        }  # fmt: skip
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


# --- L2 (WP-M2-30) -------------------------------------------------------------------------


def l2_order() -> list[dict]:
    """Every DS-DEV song in the pre-registered order (seeded permutation of the sorted ids), with
    its KPI-G16 stratum labels. A cut run therefore scores an unbiased prefix."""
    pool = dev_pool()
    labels = corpus.stratum_labels(pool)
    order = list(range(len(pool)))
    random.Random(L2_ORDER_SEED).shuffle(order)
    return [pool[i] | {"strata": {d: v[i] for d, v in labels.items()}} for i in order]


def read_rows(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


def l2_song(rec: dict, rdir: Path, venvs: Path, todo: list[str]) -> dict:
    """Separate one song with the todo methods (sequentially, ST1 threads each)."""
    out = {}
    for m in todo:
        d = rdir / "stems" / rec["id"] / m
        p = subprocess.run(
            worker_argv(m, venvs, rec, d),
            env=worker_env() | {"ST1_THREADS": str(L2_THREADS)},
            capture_output=True, text=True, check=False,
        )  # fmt: skip
        if p.returncode == 0:
            out[m] = {"worker": json.loads(p.stdout.splitlines()[-1])}
        else:
            out[m] = {"error": (p.stderr.strip().splitlines() or ["?"])[-1][:300]}
    return out


def cmd_l2(a) -> None:
    corpus_dir = resolve("USN_CORPUS_DIR")
    wd = resolve("USN_WORK_DIR")
    verify_models()
    rdir = wd / "runs" / a.run
    if not rdir.exists():
        room = work.headroom(wd, need_gb=a.need_gb)
        if not room["ok"]:
            raise SystemExit(f"headroom: {room}")
        rdir = work.new_run(wd, a.run, sys.argv)
        (rdir / "headroom.json").write_text(json.dumps(room))
    rows = rdir / "results.jsonl"
    done = {(r["id"], r["method"]) for r in read_rows(rows)}
    songs = l2_order()
    notes_of = {}

    def notes(rec):
        if rec["id"] not in notes_of:
            ann = gt.derive_file(corpus_dir / rec["txt"])
            notes_of[rec["id"]] = [n for voice in selfcheck.voices(ann) for n in voice]
        return notes_of[rec["id"]]

    def append(rec, method, row):
        with rows.open("a") as f:
            f.write(json.dumps({"id": rec["id"], "method": method, "strata": rec["strata"]}
                               | row) + "\n")  # fmt: skip

    # Upper reference: the eval-only stems of the L1 sample (same weights, hashes verified above),
    # rescored with the version 3 tool and stamped in this run's rows.
    sample_ids = {r["id"] for r in sample(60)}
    l1 = wd / "runs" / L1_RUN
    jobs = [(rec, m) for rec in songs if rec["id"] in sample_ids for m in L2_UPPER
            if (rec["id"], m) not in done]  # fmt: skip
    if jobs:
        with rcsim.host_lock(6 * 3600):
            with ProcessPoolExecutor(a.workers) as ex:
                res = list(ex.map(score, [(corpus_dir / rec["audio"],
                                           l1 / "stems" / rec["id"] / m / "accompaniment.flac",
                                           notes(rec)) for rec, m in jobs]))  # fmt: skip
        for (rec, m), r in zip(jobs, res, strict=True):
            append(rec, m, {"source_run": L1_RUN} | r)
        print("upper reference rows", len(jobs), flush=True)
    pending = [rec for rec in songs if any((rec["id"], m) not in done for m in L2_METHODS)]
    for b in range(0, len(pending), L2_BATCH):
        batch = pending[b : b + L2_BATCH]
        # Holding the RC-SIM host lock keeps this load out of other jobs' measured runs. The
        # worker pools end inside the lock (a forked pool would keep the lock held).
        with rcsim.host_lock(6 * 3600):
            todo = {r["id"]: [m for m in L2_METHODS if (r["id"], m) not in done] for r in batch}
            with ThreadPoolExecutor(len(batch)) as tx:
                seps = list(tx.map(lambda r: l2_song(r, rdir, a.venvs, todo[r["id"]]), batch))
            jobs = {(r["id"], m): (corpus_dir / r["audio"],
                                   rdir / "stems" / r["id"] / m / "accompaniment.flac", notes(r))
                    for r, sep in zip(batch, seps, strict=True) for m in sep
                    if "worker" in sep[m]}  # fmt: skip
            with ProcessPoolExecutor(a.workers) as ex:
                scored = dict(zip(jobs, ex.map(score, jobs.values()), strict=True))
        for r, sep in zip(batch, seps, strict=True):
            for m in todo[r["id"]]:
                append(r, m, sep[m] | scored.get((r["id"], m), {}))
        print(b + len(batch), "/", len(pending), flush=True)
        time.sleep(3)  # let a waiting measured run take the lock


def judge_rows(rows: list[dict], population: int, sample_n: int) -> dict:
    """SP-K1 (a) version 3 judgement from stored rows (pure function of the rows).

    A song counts for a method when VLI and dL are both defined; others are counted as not scored
    (with the worker error or the undefined quantity). The pairing set of a comparison is the
    songs scored for both methods."""
    by = {}
    for r in rows:
        by.setdefault(r["method"], {})[r["id"]] = r

    def vli_l(r):
        d = level(r) if ("delta_l_db" in r or "off_note_level_db" in r) else None
        v = r.get("vli_db")
        return None if v is None or d is None else v - d

    vl = {m: {i: x for i, r in by[m].items() if (x := vli_l(r)) is not None} for m in by}
    out = {"stamp": metrics.stamp("SP-K1", procedure="a", level_guard_s=metrics.LEVEL_GUARD_S,
                                  **metrics.VLI_PARAMS), "population_ds_dev": population,
           "seed": SEED, "methods": {}, "paired": {}, "strata": {}}  # fmt: skip
    for m, ids in by.items():
        scored = vl[m]
        notnot = sorted({r.get("error") or ("undefined_vli_or_dl" if i not in scored else "")
                         for i, r in ids.items() if i not in scored})  # fmt: skip
        expected = population if m in L2_METHODS else sample_n
        dl = [level(by[m][i]) for i in scored]
        vli = [by[m][i]["vli_db"] for i in scored]
        out["methods"][m] = {
            "expected_songs": expected, "scored": len(scored),
            "not_scored": expected - len(scored), "not_scored_reasons": [x for x in notnot if x],
            "vli_l_db": summary(list(scored.values())),
            "delta_l_db": summary(dl), "vli_db": summary(vli),
            "songs_delta_l_below_limit": sum(v < LEVEL_LIMIT_DB for v in dl),
        }  # fmt: skip
    base = vl[L2_BASELINE]
    for c in by:
        if c == L2_BASELINE:
            continue
        ids = sorted(set(vl[c]) & set(base))
        res = paired({i: vl[c][i] for i in ids}, {i: base[i] for i in ids})
        res["median_difference_db"] = stats.median([vl[c][i] - base[i] for i in ids])
        res["pass"] = res["one_sided_upper_db"] < 0
        out["paired"][f"{c}-vs-{L2_BASELINE}"] = res
    cand = L2_CANDIDATE
    f1 = out["paired"][f"{cand}-vs-{L2_BASELINE}"]
    f2 = out["methods"][cand]["delta_l_db"]["median"]
    out["f"] = {"candidate": cand, "baseline": L2_BASELINE,
                "component_1_vli_l_better_than_baseline": f1["pass"],
                "component_1_one_sided_upper_db": f1["one_sided_upper_db"],
                "component_2_median_delta_l_db": f2, "component_2_limit_db": LEVEL_LIMIT_DB,
                "component_2_holds": f2 >= LEVEL_LIMIT_DB,
                "component_3_downstream": "not judged here"}  # fmt: skip
    out["f"]["components_1_and_2_hold"] = (
        out["f"]["component_1_vli_l_better_than_baseline"] and out["f"]["component_2_holds"])
    dims = {d: v for r in by[L2_BASELINE].values() for d, v in r["strata"].items()}
    for d in sorted(dims):
        for label in sorted({r["strata"][d] for r in by[L2_BASELINE].values()}):
            ids = [i for i in sorted(set(vl[cand]) & set(base))
                   if by[L2_BASELINE][i]["strata"][d] == label]  # fmt: skip
            if not ids:
                continue
            diff = [vl[cand][i] - base[i] for i in ids]
            out["strata"][f"{d}={label}"] = {
                "n": len(ids), "mean_diff_vli_l_db": stats.mean(diff),
                "median_delta_l_db_candidate": stats.median([level(by[cand][i]) for i in ids]),
                "candidate_better_songs": sum(x < 0 for x in diff)}  # fmt: skip
    return out


def cmd_judge(a) -> None:
    rdir = resolve("USN_WORK_DIR") / "runs" / a.run
    rows = read_rows(rdir / "results.jsonl")
    json.dump(judge_rows(rows, a.population or len(dev_pool()), a.sample_n), sys.stdout, indent=1,
              sort_keys=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("run")
    p.add_argument("run")
    p.add_argument("--n", type=int, default=60)
    p.add_argument("--need-gb", type=float, default=15)
    p.set_defaults(f=cmd_run)
    p = sub.add_parser("rcsim")
    p.add_argument("prefix")
    p.add_argument("--methods", nargs="+", default=list(METHODS))
    p.add_argument("--quiet-pct", type=float, default=7.0)
    p.add_argument("--budget-s", type=float, default=3600)
    p.set_defaults(f=cmd_rcsim)
    p = sub.add_parser("report")
    p.add_argument("run")
    p.add_argument("prefix")
    p.set_defaults(f=cmd_report)
    p = sub.add_parser("recompute")
    p.add_argument("run")
    p.add_argument("--workers", type=int, default=4)
    p.set_defaults(f=cmd_recompute)
    p = sub.add_parser("l2")
    p.add_argument("run")
    p.add_argument("--need-gb", type=float, default=25)
    p.add_argument("--workers", type=int, default=5)
    p.set_defaults(f=cmd_l2)
    p = sub.add_parser("judge")
    p.add_argument("run")
    p.add_argument("--population", type=int, default=0)
    p.add_argument("--sample-n", type=int, default=60)
    p.set_defaults(f=cmd_judge)
    for name in ("run", "rcsim", "l2"):
        sub.choices[name].add_argument("--venvs", type=Path, required=True)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
