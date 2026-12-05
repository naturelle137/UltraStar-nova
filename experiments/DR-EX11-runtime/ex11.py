# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX11 L1 harness (WP-M2-20): disposable (ADR-0022). DS-DEV only (M1-R5), corpus read-only.

Run with the tools environment through the corpus wrapper, from the repository root:
  ex11.py run RUN --venvs DIR     spot check: 5 songs x model x (framework, runtime), SP-K1 (a)
  ex11.py time RUN --venvs DIR    RC-DEV wall time, RTF, peak RSS at thread caps 1, 2, 4, 8
  ex11.py diag RUN --venvs DIR    umxhq Wiener filter on the worst song: float32 vs float64
  ex11.py report RUN              aggregates as JSON on stdout (lyric-free, no song ids)
--venvs: DIR/{htdemucs,umxhq}/bin/python (DR-EX07 requirements), DIR/onnx/bin/python
(requirements-onnx.txt). Per-song outputs only under USN_WORK_DIR/runs/. No RC-SIM run.
"""

import argparse
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ST1 = HERE.parent / "DR-EX07-st1"
sys.path.insert(0, str(ST1))

import numpy as np  # noqa: E402
import st1  # noqa: E402
import yaml_lite  # noqa: E402
from usn import gt, metrics, rcsim, selfcheck, work  # noqa: E402
from usn.paths import resolve  # noqa: E402

MODELS = ("htdemucs", "umxhq")
IMPLS = ("framework", "runtime")
SEED = 20261205  # song draw and frame bootstrap
SONGS = 5
RESAMPLES = 2000
SPOT_THREADS = 8
CAPS = (1, 2, 4, 8)
REPS = 3


def sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify_models() -> None:
    st1.verify_models()
    root = resolve("USN_MODEL_DIR")
    for folder, name, digest in yaml_lite.files(HERE / "models.yaml"):
        if sha256(root / folder / name) != digest:
            raise SystemExit(f"hash mismatch: {folder}/{name}")


def songs() -> list[dict]:
    """SONGS drawn from the n=60 sample of WP-M1-47, in id order."""
    sample = st1.sample(60)  # id order
    return sorted(random.Random(f"ex11:{SEED}").sample(sample, SONGS), key=lambda r: r["id"])


def median_ci(diffs: list[float]) -> tuple[float, float]:
    """95 % percentile bootstrap of the median over the frames of one song (equivalence rule)."""
    x = np.asarray(diffs)
    rng = np.random.default_rng(SEED)
    meds = np.sort([np.median(x[rng.integers(0, len(x), len(x))]) for _ in range(RESAMPLES)])
    last = RESAMPLES - 1
    return float(meds[round(0.025 * last)]), float(meds[round(0.975 * last)])


def worker(model: str, impl: str, venvs: Path, rec: dict, outdir: Path, threads: int) -> dict:
    """One separation in a fresh process. wall_s, rtf and peak_rss are the worker's own;
    cpu_s is user + system time of the worker and its ffmpeg children (one wait4 rusage)."""
    venv, script = (model, ST1 / "separate.py") if impl == "framework" else (
        "onnx", HERE / "separate_onnx.py")  # fmt: skip
    audio = resolve("USN_CORPUS_DIR") / rec["audio"]
    argv = [str(venvs / venv / "bin/python"), str(script), model, str(audio), str(outdir)]
    env = st1.worker_env() | {"ST1_THREADS": str(threads)}
    with tempfile.TemporaryFile("w+") as out, tempfile.TemporaryFile("w+") as err:
        p = subprocess.Popen(argv, env=env, stdout=out, stderr=err)
        _, status, usage = os.wait4(p.pid, 0)
        p.returncode = os.waitstatus_to_exitcode(status)
        out.seek(0)
        err.seek(0)
        if p.returncode != 0:
            last = (err.read().strip().splitlines() or [f"exit {p.returncode}"])[-1]
            return {"error": last[:500]}
        row = json.loads(out.read().splitlines()[-1])
    return {"worker": row, "cpu_s": usage.ru_utime + usage.ru_stime}


def score(job: tuple) -> dict:
    audio, acc, notes = job
    res = metrics.sp_k1_vli(notes, st1.mono(audio).tolist(), st1.mono(acc).tolist(), 44100)
    return {k: res[k] for k in ("vli_db", "frames", "diffs_db", "stamp")}


def stem_difference(a: Path, b: Path) -> dict:
    """Diagnostic: runtime minus framework accompaniment (mono mixdown), full scale = 1."""
    x, y = st1.mono(a), st1.mono(b)
    d = y - x
    rms = float(np.sqrt(np.mean(d**2)))
    ref = float(np.sqrt(np.mean(x**2)))
    return {"max_abs": float(np.abs(d).max()), "rms": rms,
            "snr_db": 20 * float(np.log10(ref / rms)) if rms > 0 else None}  # fmt: skip


def run_dir(name: str) -> Path:
    wd = resolve("USN_WORK_DIR")
    rdir = wd / "runs" / name
    if not rdir.exists():
        room = work.headroom(wd, need_gb=3)
        if not room["ok"]:
            raise SystemExit(f"headroom: {room}")
        rdir = work.new_run(wd, name, sys.argv)
        (rdir / "headroom.json").write_text(json.dumps(room))
    return rdir


def rows(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


def cmd_run(a) -> None:
    verify_models()
    rdir = run_dir(a.run)
    log = rdir / "spot.jsonl"
    done = {(r["id"], r["model"]) for r in rows(log)}
    for i, rec in enumerate(songs(), 1):
        ann = gt.derive_file(resolve("USN_CORPUS_DIR") / rec["txt"])
        notes = [n for voice in selfcheck.voices(ann) for n in voice]
        audio = resolve("USN_CORPUS_DIR") / rec["audio"]
        for model in MODELS:
            if (rec["id"], model) in done:
                continue
            row = {"id": rec["id"], "model": model, "threads": SPOT_THREADS}
            # Holding the RC-SIM host lock keeps this load out of other jobs' measured runs.
            with rcsim.host_lock(6 * 3600):
                stems = {}
                for impl in IMPLS:
                    d = rdir / "stems" / rec["id"] / model / impl
                    row[impl] = worker(model, impl, a.venvs, rec, d, SPOT_THREADS)
                    if "error" not in row[impl]:
                        stems[impl] = d / "accompaniment.flac"
                # The pool ends inside the lock: forked children inherit its descriptor.
                with ProcessPoolExecutor(2) as ex:
                    jobs = [(audio, p, notes) for p in stems.values()]
                    for impl, res in zip(stems, ex.map(score, jobs), strict=True):
                        row[impl] |= res
            if "framework" in stems and row["framework"]["vli_db"] is not None:
                row["ci95"] = median_ci(row["framework"]["diffs_db"])
                row["within"] = False
                if "runtime" in stems:
                    lo, hi = row["ci95"]
                    row["within"] = lo <= row["runtime"]["vli_db"] <= hi
                    row["stem_difference"] = stem_difference(stems["framework"], stems["runtime"])
            with log.open("a") as f:
                f.write(json.dumps(row) + "\n")
            print(i, model, row.get("within"), {m: row[m].get("error") or row[m]["vli_db"]
                                                for m in IMPLS}, row.get("ci95"), flush=True)  # fmt: skip
            time.sleep(3)  # let a waiting measured run take the lock


def timing_song() -> dict:
    """The song of median duration among the spot-check songs."""
    return sorted(songs(), key=lambda r: (r["audio_duration_s"], r["id"]))[SONGS // 2]


def cmd_time(a) -> None:
    verify_models()
    rdir = run_dir(a.run)
    log = rdir / "timing.jsonl"
    done = {(r["model"], r["impl"], r["threads"], r["rep"]) for r in rows(log) if "worker" in r}
    rec = timing_song()
    todo = [(model, impl, t, rep) for rep in range(1, REPS + 1) for t in CAPS
            for model in MODELS for impl in IMPLS]  # fmt: skip
    for model, impl, threads, rep in todo:
        if (model, impl, threads, rep) in done:
            continue
        with rcsim.host_lock(6 * 3600):
            busy = st1.busy_pct(5)
            load = os.getloadavg()[0]
            with tempfile.TemporaryDirectory(dir=rdir) as d:
                res = worker(model, impl, a.venvs, rec, Path(d), threads)
        row = {"model": model, "impl": impl, "threads": threads, "rep": rep,
               "pre_busy_pct": busy, "load1": load} | res  # fmt: skip
        with log.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(model, impl, threads, rep, round(busy, 1), res.get("error") or
              (round(res["worker"]["wall_s"], 1), res["worker"]["peak_rss"] // 2**20), flush=True)  # fmt: skip
        time.sleep(3)


def cmd_diag(a) -> None:
    """wiener_diag.py on the umxhq song whose runtime stem is furthest from the framework stem."""
    rdir = resolve("USN_WORK_DIR") / "runs" / a.run
    worst = min((r for r in rows(rdir / "spot.jsonl") if r["model"] == "umxhq"),
                key=lambda r: r["stem_difference"]["snr_db"])  # fmt: skip
    rec = next(r for r in songs() if r["id"] == worst["id"])
    argv = [str(a.venvs / "umxhq/bin/python"), str(HERE / "wiener_diag.py"),
            str(resolve("USN_CORPUS_DIR") / rec["audio"]),
            str(rdir / "stems" / rec["id"] / "umxhq" / "framework")]  # fmt: skip
    with rcsim.host_lock(6 * 3600):
        env = st1.worker_env() | {"ST1_THREADS": str(SPOT_THREADS)}
        p = subprocess.run(argv, env=env, check=True, capture_output=True, text=True)
    (rdir / "wiener-diag.json").write_text(p.stdout.splitlines()[-1] + "\n")
    print(p.stdout.splitlines()[-1])


def span(values: list[float]) -> dict:
    return {"median": float(np.median(values)), "min": min(values), "max": max(values)}


def cmd_report(a) -> None:
    rdir = resolve("USN_WORK_DIR") / "runs" / a.run
    spot, timing = rows(rdir / "spot.jsonl"), rows(rdir / "timing.jsonl")
    out = {"seed": SEED, "resamples": RESAMPLES, "equivalence": {}, "timing": {},
           "timing_song_audio_s": timing_song()["audio_duration_s"]}  # fmt: skip
    for model in MODELS:
        mine = [r for r in spot if r["model"] == model]
        snr = [r["stem_difference"]["snr_db"] for r in mine
               if r.get("stem_difference", {}).get("snr_db") is not None]  # fmt: skip
        both = [r for r in mine if all("vli_db" in r[i] for i in IMPLS)]
        diff = [r["runtime"]["vli_db"] - r["framework"]["vli_db"] for r in both]
        out["equivalence"][model] = {
            "songs": len(mine),
            "within_ci": sum(r.get("within", False) for r in mine),
            "equivalent": len(mine) == SONGS and all(r.get("within", False) for r in mine),
            "errors": sorted({r[i]["error"] for r in mine for i in IMPLS if "error" in r[i]}),
            "runtime_minus_framework_vli_db": span(diff) if diff else None,
            "abs_difference_db_max": max(map(abs, diff)) if diff else None,
            "ci95_width_db": span([r["ci95"][1] - r["ci95"][0] for r in both]) if both else None,
            "frames": span([r["framework"]["frames"] for r in both]) if both else None,
            "framework_vli_db": span([r["framework"]["vli_db"] for r in both]) if both else None,
            "stem_max_abs": max(r["stem_difference"]["max_abs"] for r in both) if both else None,
            "stem_snr_db": span(snr) if snr else None,
            "stamp": both[0]["framework"]["stamp"] if both else None,
        }  # fmt: skip
        for impl in IMPLS:
            for t in CAPS:
                cell = [r for r in timing if (r["model"], r["impl"], r["threads"]) ==
                        (model, impl, t) and "worker" in r]  # fmt: skip
                if cell:
                    out["timing"][f"{model}/{impl}/{t}"] = {
                        "n": len(cell),
                        "wall_s": span([r["worker"]["wall_s"] for r in cell]),
                        "rtf": span([r["worker"]["rtf"] for r in cell]),
                        "peak_rss_mib": span([r["worker"]["peak_rss"] / 2**20 for r in cell]),
                        "cpu_per_wall": span([r["cpu_s"] / r["worker"]["wall_s"] for r in cell]),
                        "pre_busy_pct": span([r["pre_busy_pct"] for r in cell]),
                        "load1": span([r["load1"] for r in cell]),
                    }  # fmt: skip
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(required=True)
    commands = (("run", cmd_run), ("time", cmd_time), ("diag", cmd_diag), ("report", cmd_report))
    for name, f in commands:
        p = sub.add_parser(name)
        p.add_argument("run")
        p.set_defaults(f=f)
        if name != "report":
            p.add_argument("--venvs", type=Path, required=True)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
