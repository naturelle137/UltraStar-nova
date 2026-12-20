# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-lc0run: the product's background preparation standalone in RC-SIM LC-0 (WP-M5-11, DR-EX14).

One chunk = one `usn-rcsim run --lc LC-0` (host lock, quota, no ballast) of one product process
(nested gamescope) on a private library of N plain audio files. The harness puts the files into the
product's own preparation queue through the song list (the shipped path: worker at the product's
default priority, no stand-in, nothing suppressed) and samples the queue until every song is
prepared (or `MAX_S`). The game idles at the song list, no playback: LC-0 of metrics.md 1.
Counterpart of `usn-lc2run` (alongside play, LC-2/MD2); it reuses its queue timeline, library
and scope sampler, so SP-K8 (RTF per preparation: first running sample to the first sample that
counts the song as prepared, 1 Hz) is defined the same way in both.

Chunk record (`chunks.jsonl`): RC-SIM record fields and calibration status (`profile`), host
samples (metrics.md 2.2), per preparation `rtf`, the scope's memory peak and OOM kills (TL-K8,
SP-K9), CPU of game and worker, and for a song that did not finish the final row state (failure
catalogue). No threshold is evaluated here.

Order (pre-registered): the gate songs in the order of `gate-c-v1`, taken `PER_CHUNK` at a time;
chunk k holds gate songs `k*PER_CHUNK .. k*PER_CHUNK + PER_CHUNK - 1`. A chunk with an invalid
RC-SIM record or a busy host is run again (at most `ATTEMPTS` tries per chunk).

Run: `with-corpus bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --tmpfs /dev/input --die-with-parent
-- usn-lc0run run --run NAME [--max-chunks N]`; `usn-lc0run status --run NAME`.
Traceability: WP-M5-11, DR-EX14, SP-K8, SP-K9, TL-K8, LC-0, ADR-0018, ADR-0021, ADR-0040, ADR-0045.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from usn import lc2run, productrun, rcsim, syncrun
from usn.paths import PathError, fail_json, resolve

LC = "LC-0"
SCHEMA = "usn.lc0run/0"
PER_CHUNK = 3  # songs per chunk (the background count of the LC-2 chunks)
ATTEMPTS = 4
INCOMPLETE_MAX = 2  # valid-host chunks in which a song did not get prepared: a failure, not a retry
MAX_S = 3600.0  # per chunk: the queue is given this long after it started
POLL_S = 1.0


def chunk_songs(ids: list[str], k: int, per: int = PER_CHUNK) -> list[str]:
    """Gate songs of chunk `k` (empty past the end)."""
    return ids[k * per : (k + 1) * per]


def n_chunks(ids: list[str], per: int = PER_CHUNK) -> int:
    return -(-len(ids) // per)


def next_chunk(ids: list[str], chunks: list[dict], attempts: int = ATTEMPTS) -> int | None:
    """First chunk index without an eligible chunk and with attempts left; None when done. A chunk
    that ended incomplete on a valid host `INCOMPLETE_MAX` times is a finding and not run again."""
    for k in range(n_chunks(ids)):
        mine = [c for c in chunks if c["chunk_index"] == k]
        failed = [c for c in mine if c["hygiene_ok"] and not c["complete"]]
        if not any(c["eligible"] for c in mine) and len(mine) < attempts and (
            len(failed) < INCOMPLETE_MAX
        ):  # fmt: skip
            return k
    return None


def final_rows(st: dict) -> dict[str, dict]:
    """Per background label the row state at the end (failure catalogue)."""
    out = {}
    for r in st.get("rows", []):
        lab = lc2run.queue_label(r["path"])
        if lab:
            out[lab] = {
                "state": r.get("state"),
                "prepared": bool(r.get("prepared")),
                "reason": r.get("reason"),
                "flags": r.get("flags"),
            }
    return out


def inner(spec: dict) -> dict:
    """Runs inside the RC-SIM scope: the whole chunk; returns the lc0 part of the chunk record."""
    work = Path(spec["work"])
    work.mkdir(parents=True, exist_ok=True)
    lib = work / "lib"
    lib.mkdir()
    labels = []
    for n, src in enumerate(spec["audio"], 1):
        shutil.copy(src, lib / f"bg-{n}{Path(src).suffix.lower()}")
        labels.append(f"bg-{n}")
    for k in ("USN_PREP_CMD", "USN_SEPARATE_READY", "USN_WORKER_PLAY_CPUS",
              "USN_EXPERIMENT_WORKER_POLICY"):  # fmt: skip
        os.environ.pop(k, None)  # the shipped worker, nothing switched
    os.environ["USN_MODEL_DIR"] = spec["model_dir"]
    scope = lc2run.scope_path(spec["unit"])
    sampler = lc2run.ScopeSampler(scope)
    samples: list[dict] = []
    final: dict = {}
    with productrun.NullSink("out") as out, productrun.NullSink("mic") as mic:
        flags = [f"--usn-mic=device:{mic.name}"]
        with productrun.Product(work / "product", "gamescope", out.name, flags) as p:
            lc2run.open_songs(p, lib)
            sampler.start()
            try:
                for lab in labels:  # the queue: the first is prepared at once, the rest wait
                    lc2run.focus(p, lab)
                    p.do(cmd="select")
                deadline = time.monotonic() + 120
                while not lc2run.songs_state(p).get("preparation"):
                    if time.monotonic() > deadline:
                        raise productrun.RunError("the queue did not start working")
                    time.sleep(0.2)
                t0 = time.monotonic()
                while True:
                    st = lc2run.songs_state(p)
                    now = time.monotonic()
                    s = lc2run.queue_sample(st, now)
                    samples.append(s)
                    if all(lab in s["prepared"] for lab in labels):
                        break
                    if now - t0 > MAX_S:
                        break
                    time.sleep(POLL_S)
                t1 = time.monotonic()
                final = final_rows(st)
            finally:
                sampler.halt.set()
    prepared = lc2run.prepared_records(work / "product" / "cfg" / "prepared")
    summary = lc2run.queue_summary(samples, t0, t1)
    audio_s = {lab: spec["audio_s"][i] for i, lab in enumerate(labels)}
    preps = lc2run.preparations(summary, audio_s, 0.0)
    for r in preps:
        r.pop("overlap", None)
    return {
        "wall_s": round(t1 - t0, 2),
        "queue": {k: v for k, v in summary.items() if k != "covered"},
        "preparations": preps,
        "complete": all(lab in samples[-1]["prepared"] for lab in labels),
        "final_rows": final,
        "prepared_records": prepared,
        "scope_sampler": sampler.result(),
        "songs": len(labels),
    }


def command(spec_path: Path) -> list[str]:
    return [
        "bwrap", "--dev-bind", "/", "/", "--tmpfs", "/tmp/.X11-unix", "--tmpfs", "/dev/input", "--",
        sys.executable, "-m", "usn.lc0run", "inner", "--spec", str(spec_path),
    ]  # fmt: skip


def credit(chunk_index: int, ids: list[str], rec: dict, lc0: dict | None, samples: list[dict],
           cfg: dict) -> dict:  # fmt: skip
    hyg = syncrun.hygiene(samples, rec["wall_s"], cfg["hygiene"]["max_pct"])
    complete = bool(lc0 and lc0["complete"])
    valid = bool(rec["valid"] and hyg["ok"])
    scope = rec.get("scope") or {}
    return {
        "schema": SCHEMA,
        "lc": LC,
        "profile": rec["profile"],
        "run_id": rec["run_id"],
        "commit": productrun.commit(),
        "chunk_index": chunk_index,
        "song_ids": [i[:8] for i in ids],
        "complete": complete,
        "hygiene_ok": valid,
        "rcsim_valid": rec["valid"],
        "rcsim_hygiene": rec["hygiene"],
        "host_samples": hyg,
        "eligible": complete and valid,
        "exit_code": rec["exit_code"],
        "violations": len(rec["violations"]),
        "wall_s": rec["wall_s"],
        "record": str(Path(rec["run_dir"]) / "rcsim.json"),
        "scope": {
            k: scope.get(k)
            for k in ("memory_peak", "oom_kill", "cpu_usage_s", "nr_throttled", "product_wall_s")
        },  # fmt: skip
        "lc0": lc0,
    }


def one_chunk(work: Path, rdir: Path, run: str, n: int, k: int, ids: list[str], spec_in: dict,
              cfg: dict, wait_lock: float) -> dict:  # fmt: skip
    chunk_id = f"{run}-{n:04d}-{int(time.time())}"
    unit = f"usn-rcsim-{chunk_id}"
    cdir = rdir / chunk_id
    cdir.mkdir()
    spec = spec_in | {"work": str(cdir / "work"), "unit": unit}
    spec_path = cdir / "spec.json"
    spec_path.write_text(json.dumps(spec))
    with rcsim.host_lock(wait_lock):
        sampler = syncrun.Sampler(cfg["hygiene"]["group_cpus"], syncrun.scope_cpu_reader(unit))
        sampler.start()
        try:
            rec = rcsim.run(cfg, LC, command(spec_path), work, run_id=chunk_id, capture=True,
                            ballast=False, wait_lock=wait_lock)  # fmt: skip
        finally:
            samples = sampler.finish()
    lc0 = lc2run.parse_inner(Path(rec["run_dir"]) / "stdout.txt", SCHEMA_INNER)
    c = credit(k, ids, rec, lc0, samples, cfg)
    c["samples"] = samples
    shutil.rmtree(cdir / "work", ignore_errors=True)  # the library copy is not kept
    return c


SCHEMA_INNER = "usn.lc0run-inner/0"


def inner_main(a: argparse.Namespace) -> int:
    spec = json.loads(Path(a.spec).read_text())
    try:
        print(json.dumps({"schema": SCHEMA_INNER, "result": inner(spec)}))
        return 0
    except (productrun.RunError, subprocess.SubprocessError, ValueError, OSError,
            StopIteration) as e:  # fmt: skip
        why = str(e) if isinstance(e, productrun.RunError) else type(e).__name__
        print(json.dumps({"schema": SCHEMA_INNER, "error": why}))
        return 1


def run_main(a: argparse.Namespace) -> int:
    work = resolve("USN_WORK_DIR")
    root = resolve("USN_CORPUS_DIR")
    rdir = work / "runs" / a.run
    rdir.mkdir(parents=True, exist_ok=True)
    all_ids = syncrun.gate_ids()
    rows = lc2run.load_manifest_rows(work / "manifests" / "corpus-v2.jsonl", all_ids)
    cfg = rcsim.load_config()
    models = lc2run.model_dir(rdir)
    deadline = time.monotonic() + a.budget_min * 60
    started = 0
    while time.monotonic() < deadline and (a.max_chunks is None or started < a.max_chunks):
        chunks = syncrun.load_chunks(rdir)
        k = next_chunk(all_ids, chunks, ATTEMPTS)
        if k is None:
            print(json.dumps({"done": True, "chunks": len(chunks)}))
            return 0
        if not a.skip_quiet_check and a.min_quiet and not syncrun.quiet(cfg, a.min_quiet):
            print(json.dumps({"stopped": "host not quiet", "chunks": len(chunks)}))
            return 3
        ids = chunk_songs(all_ids, k)
        spec = {
            "audio": [str(root / rows[i]["audio"]) for i in ids],
            "audio_s": [rows[i]["audio_duration_s"] for i in ids],
            "model_dir": str(models),
        }
        try:
            rec = one_chunk(work, rdir, a.run, len(chunks), k, ids, spec, cfg, a.wait_lock)
        except rcsim.LockTimeout as e:
            print(json.dumps({"stopped": str(e), "chunks": len(chunks)}))
            return 4
        started += 1
        syncrun.append_chunk(rdir, rec)
        print(json.dumps({x: rec[x] for x in ("run_id", "chunk_index", "song_ids", "eligible",
                                              "complete", "hygiene_ok")}), flush=True)  # fmt: skip
    return 0


def status_main(a: argparse.Namespace) -> int:
    chunks = syncrun.load_chunks(resolve("USN_WORK_DIR") / "runs" / a.run)
    done = sorted({c["chunk_index"] for c in chunks if c["eligible"]})
    print(json.dumps({"chunks": len(chunks), "chunks_eligible": done}))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-lc0run", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--run", required=True)
    r.add_argument("--budget-min", type=float, default=100.0)
    r.add_argument("--max-chunks", type=int)
    r.add_argument("--wait-lock", type=float, default=3600.0)
    r.add_argument("--min-quiet", type=float, default=10.0)
    r.add_argument("--skip-quiet-check", action="store_true")
    s = sub.add_parser("status")
    s.add_argument("--run", required=True)
    i = sub.add_parser("inner")
    i.add_argument("--spec", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "inner":
            return inner_main(a)
        return run_main(a) if a.cmd == "run" else status_main(a)
    except PathError as e:
        return fail_json(e)


if __name__ == "__main__":
    sys.exit(main())
