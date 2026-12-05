# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""B-CAL v0.1 calibration workload (metrics.md §2.3 step 2, KPI-11 (b); WP-M1-26).

`usn-rcsim bcal --version v0.1` runs the frozen definition `bcal-v0.1.toml` inside RC-SIM on the
host (without the ballast, see the definition;
host hygiene limit `[hygiene] bcal_max_pct`):
CPU-only inference of the manifest model on 3 admitted free songs, plus the single-thread reference
kernel and the multi-thread micro-benchmark of usn-rcsim. The same command is the RC-SIM-CAL
workload on the NUC. Inputs are hash-verified (no network inside the scope); outputs carry hashes,
counts and timings only, never transcript text.
"""

import argparse
import hashlib
import json
import platform
import random
import sys
import time
import tomllib
from importlib import import_module
from pathlib import Path

from usn import fetch, rcsim
from usn.paths import PathError, fail_json, resolve

SRC = Path(__file__).parent


class BcalError(Exception):
    """Missing or hash-mismatching input, unknown version."""


def load_definition(version: str) -> tuple[dict, str]:
    path = SRC / f"bcal-{version}.toml"
    if not path.is_file():
        raise BcalError(f"unknown B-CAL version {version!r}")
    raw = path.read_bytes()
    return tomllib.loads(raw.decode()), hashlib.sha256(raw).hexdigest()


def verify_inputs(df: dict, work: Path, models: Path) -> tuple[list[tuple[dict, Path]], dict, Path]:
    """Return (songs with paths, model manifest, model dir) after re-hashing every input."""
    by_id = fetch.songs_by_id(fetch.load_manifest("free-songs.yaml"))
    songs = []
    for sid in df["songs"]:
        s = by_id[sid]
        songs.append((s, fetch.song_path(work, s)))
    mm = fetch.load_manifest(df["model_manifest"])
    mdir = fetch.model_dir(models, mm)
    todo = [(p, s["sha256"]) for s, p in songs] + [
        (mdir / f["file"], f["sha256"]) for f in mm["files"]
    ]
    for p, want in todo:
        if not p.is_file():
            raise BcalError(f"missing {p}; run `usn-fixtures fetch --set bcal-v0`")
        if (got := fetch.sha256_file(p)) != want:
            raise BcalError(f"sha256 mismatch for {p}: expected {want}, got {got}")
    return songs, mm, mdir


def workload(df: dict, def_sha: str, work: Path, models: Path, backend=None) -> dict:
    """Run the workload; `backend` (object with transcribe(path) -> str) is injectable for tests."""
    if not df["ballast"] and rcsim.ballast_in_cgroup():
        raise BcalError("this definition runs without ballast: use `usn-rcsim run --no-ballast`")
    songs, mm, mdir = verify_inputs(df, work, models)
    random.seed(df["seed"])
    t0 = time.perf_counter()
    if backend is None:
        backend = import_module(df["backend"]).load(
            mdir, df["threads"], df["seed"], df["decode"], df["backend_packages"]
        )
    load_s = time.perf_counter() - t0
    kernels = [
        {"threads": n, "wall_s": round(rcsim.run_kernel(n, df["kernel_iters"]), 4)}
        for n in df["kernel_threads"]
    ]
    out = []
    for s, path in songs:
        t = time.perf_counter()
        text = backend.transcribe(path)
        out.append({
            "id": s["id"], "sha256": s["sha256"], "wall_s": round(time.perf_counter() - t, 4),
            "transcript_sha256": hashlib.sha256(text.encode()).hexdigest(), "chars": len(text),
        })  # fmt: skip
    return {
        "workload": df["workload"], "definition_sha256": def_sha, "threads": df["threads"],
        "seed": df["seed"], "ballast": df["ballast"],
        "backend": df["backend"], "backend_packages": df["backend_packages"],
        "model": {"model": mm["model"], "revision": mm["revision"],
                  "files": {f["file"]: f["sha256"] for f in mm["files"]}},
        "python": platform.python_version(), "model_load_s": round(load_s, 4),
        "kernels": kernels, "songs": out,
        "inference_wall_s": round(sum(x["wall_s"] for x in out), 4),
    }  # fmt: skip


def bcal_cmd(cfg: dict, work: Path, version: str, lc: str, run_id: str | None) -> int:
    """usn-rcsim bcal: pre-check inputs, run the workload in the scope, write bcal.json."""
    try:
        df, _ = load_definition(version)
        verify_inputs(df, work, resolve("USN_MODEL_DIR"))
    except PathError as e:
        return fail_json(e)
    except (BcalError, KeyError, OSError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    cmd = [sys.executable, "-m", "usn.bcal", "_workload", "--version", version]
    # B-CAL times are judged for reproducibility, so these runs need the stricter hygiene limit.
    cfg = {**cfg, "hygiene": {**cfg["hygiene"], "max_pct": cfg["hygiene"]["bcal_max_pct"]}}
    rec = rcsim.run(cfg, lc, cmd, work, run_id=run_id, capture=True, ballast=df["ballast"])
    result = rcsim._stdout_json(rec)
    out = {
        "ok": rec["valid"] and rec["exit_code"] == 0 and "songs" in result,
        "run_id": rec["run_id"], "rcsim_valid": rec["valid"], "profile": rec["profile"],
        "lc": lc, "exit_code": rec["exit_code"], "scope_wall_s": rec["wall_s"],
        "violations": rec["violations"], "hygiene": rec["hygiene"], "result": result,
    }  # fmt: skip
    (Path(rec["run_dir"]) / "bcal.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out))
    if not rec["valid"]:
        return rcsim.EXIT_INVALID
    return rec["exit_code"] or (0 if out["ok"] else 1)


def main(argv: list[str] | None = None) -> int:
    """Inside the scope only: `python -m usn.bcal _workload --version vN` prints the result JSON."""
    ap = argparse.ArgumentParser(prog="usn.bcal")
    ap.add_argument("hidden", choices=["_workload"])
    ap.add_argument("--version", required=True)
    a = ap.parse_args(argv)
    try:
        df, sha = load_definition(a.version)
        res = workload(df, sha, resolve("USN_WORK_DIR"), resolve("USN_MODEL_DIR"))
    except PathError as e:
        return fail_json(e)
    except (BcalError, RuntimeError, ImportError, OSError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
