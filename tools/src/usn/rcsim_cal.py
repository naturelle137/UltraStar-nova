# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""RC-SIM-CAL owner calibration script (metrics.md §2.3 steps 1-3; DR-M14, OA-19).

`usn-rcsim-cal record --out FILE` writes hardware facts (step 1) and the B-CAL workload result
(step 2) for the machine it runs on. The owner runs it once on the NUC, the agent runs the same
command in RC-SIM. `usn-rcsim-cal compare NUC.json SIM.json` computes c = t_NUC / t_SIM (step 3)
and proposes f_core_new and the profile stamp; it never edits the profile. Facts that cannot be
read are recorded as "unavailable", never guessed. No host name, user name or serial number is
recorded.

`usn-rcsim-cal pack DEST` (build time, needs the checkout and uv) writes the self-contained folder
DEST/rcsim-cal and DEST/rcsim-cal.tar.gz: standalone CPython, hash-locked packages, model, songs,
notices, a one-page owner sheet and the single command `calibrate` (= `run --folder`, no checkout,
no USN_* variables, no network), which writes its record to the folder's `results/`.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from usn import bcal, bundle_notices, fetch, rcsim
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

SCHEMA = "usn.rcsim-cal/1"
UNAVAILABLE = "unavailable"
TOLERANCE = 0.1  # metrics.md §2.3 step 3
# lscpu fields kept; everything else (e.g. none of them identifying) is dropped.
LSCPU_KEYS = (
    "Architecture", "Model name", "CPU(s)", "Thread(s) per core", "Core(s) per socket",
    "Socket(s)", "CPU max MHz", "CPU min MHz", "L2 cache", "L3 cache", "Flags",
)  # fmt: skip


class CalError(Exception):
    """Unusable input of `compare`, unusable `--out`, or a failed `pack`."""


def _run(argv: list[str]) -> str | None:
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=30, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout


def parse_lscpu(text: str | None) -> dict | str:
    if not text:
        return UNAVAILABLE
    kv = {}
    for line in text.splitlines():
        k, _, v = line.partition(":")
        if k.strip() in LSCPU_KEYS and v.strip():
            kv[k.strip()] = v.strip()
    return {k: kv.get(k, UNAVAILABLE) for k in LSCPU_KEYS}


def parse_free(text: str | None) -> dict | str:
    """`free -m`: Mem and Swap rows as {column: MiB}."""
    if not text:
        return UNAVAILABLE
    lines = text.splitlines()
    if not lines:
        return UNAVAILABLE
    cols = lines[0].split()
    out = {}
    for line in lines[1:]:
        f = line.split()
        if f and f[0] in ("Mem:", "Swap:"):
            out[f[0][:-1].lower()] = {c: int(v) for c, v in zip(cols, f[1:], strict=False)
                                      if v.isdigit()}  # fmt: skip
    return out or UNAVAILABLE


def parse_lsblk(text: str | None) -> list[dict] | str:
    """`lsblk -b -d -n -P -o TYPE,SIZE,ROTA,TRAN`: whole disks only; no names, models, serials."""
    if not text:
        return UNAVAILABLE
    disks = []
    for line in text.splitlines():
        kv = dict(re.findall(r'(\w+)="([^"]*)"', line))
        if kv.get("TYPE") != "disk":
            continue
        tran = kv.get("TRAN") or ""
        if tran == "nvme":
            kind = "nvme"
        elif kv.get("ROTA") == "1":
            kind = "hdd"
        elif kv.get("ROTA") == "0":
            kind = "ssd"
        else:
            kind = UNAVAILABLE
        size = int(kv["SIZE"]) if kv.get("SIZE", "").isdigit() else UNAVAILABLE
        disks.append({"type": kind, "transport": tran or UNAVAILABLE, "size_bytes": size})
    return disks or UNAVAILABLE


def gpu_facts(nodes: list[dict]) -> list[dict] | str:
    if not nodes:
        return UNAVAILABLE
    return [{"vendor": n["vendor"] or UNAVAILABLE, "device": n["device"] or UNAVAILABLE}
            for n in nodes]  # fmt: skip


def _tool_version() -> str:
    try:
        return version("usn")
    except PackageNotFoundError:
        return UNAVAILABLE


def facts(runner=_run, drm=rcsim.drm_enumerate) -> dict:
    """Step 1. `runner(argv) -> stdout|None` and `drm()` are injectable for tests."""
    return {
        "lscpu": parse_lscpu(runner(["lscpu"])),
        "free_m": parse_free(runner(["free", "-m"])),
        "igpu": gpu_facts(drm()),
        # "gamescope" in gaming mode: tells whether `free_m` is the idle value step 1 asks for
        "session": os.environ.get("XDG_CURRENT_DESKTOP") or UNAVAILABLE,
        "storage": parse_lsblk(runner(["lsblk", "-b", "-d", "-n", "-P", "-o",
                                       "TYPE,SIZE,ROTA,TRAN"])),
    }  # fmt: skip


def record(
    bcal_version: str, work: Path, models: Path, runner=_run, drm=rcsim.drm_enumerate, backend=None
) -> dict:
    """Steps 1+2: hardware facts plus the B-CAL workload (inference and kernels)."""
    df, sha = bcal.load_definition(bcal_version)
    cfg = rcsim.load_config()
    return {
        "schema": SCHEMA, "tool_version": _tool_version(),
        "bcal_version": bcal_version, "bcal_definition_sha256": sha,
        "profile": cfg["profile"], "f_core": cfg["scope"]["f_core"],
        "facts": facts(runner, drm),
        "bcal": bcal.workload(df, sha, work, models, backend),
    }  # fmt: skip


def _load(path: Path) -> tuple[dict, str]:
    try:
        raw = path.read_bytes()
        d = json.loads(raw)
    except (OSError, ValueError) as e:
        raise CalError(f"{path}: {e}") from e
    if not isinstance(d, dict) or d.get("schema") != SCHEMA:
        raise CalError(f"{path}: not a {SCHEMA} record")
    try:
        t = d["bcal"]["inference_wall_s"]
        d["bcal_version"], d["bcal_definition_sha256"], d["profile"], d["f_core"]  # noqa: B018
    except KeyError as e:
        raise CalError(f"{path}: missing field {e}") from e
    if not isinstance(t, int | float) or t <= 0:
        raise CalError(f"{path}: inference_wall_s must be positive")
    return d, hashlib.sha256(raw).hexdigest()


def _stamp(profile: str) -> str:
    return profile.replace("uncalibrated", "calibrated")


def compare(nuc_path: Path, sim_path: Path) -> dict:
    """Step 3: c = t_NUC / t_SIM on inference_wall_s; proposal only, the profile is not touched."""
    nuc, nuc_sha = _load(nuc_path)
    sim, sim_sha = _load(sim_path)
    for k in ("bcal_version", "bcal_definition_sha256"):
        if nuc[k] != sim[k]:
            raise CalError(f"{k} mismatch: NUC {nuc[k]!r} vs SIM {sim[k]!r}")
    c = nuc["bcal"]["inference_wall_s"] / sim["bcal"]["inference_wall_s"]
    ratios = {}
    nk = {k["threads"]: k["wall_s"] for k in nuc["bcal"].get("kernels", [])}
    for k in sim["bcal"].get("kernels", []):
        if k["threads"] in nk and k["wall_s"] > 0:
            ratios[f"kernel_{k['threads']}t"] = round(nk[k["threads"]] / k["wall_s"], 4)
    # None: a record without per-song hashes. False: the two machines did not do the same work.
    texts = [[s.get("transcript_sha256") for s in d["bcal"].get("songs", [])] for d in (nuc, sim)]
    out = {
        "ok": True, "bcal_version": sim["bcal_version"], "profile": sim["profile"],
        "f_core": sim["f_core"], "c": round(c, 4), "tolerance": TOLERANCE,
        "kernel_ratios_info": ratios,
        "same_transcripts": texts[0] == texts[1] if all(texts) else None,
        "tool_version": _tool_version(),
    }  # fmt: skip
    if abs(c - 1) > TOLERANCE:
        out |= {"f_core_new": round(sim["f_core"] / c, 4),
                "proposed_stamp": "rc-sim/1.0-calibrated",
                "action": "f_core changes; version becomes rc-sim/1.0-calibrated"}  # fmt: skip
    else:
        out |= {"f_core_new": None, "proposed_stamp": _stamp(sim["profile"]),
                "action": "stamp only; f_core unchanged"}  # fmt: skip
    if nuc_sha == sim_sha:
        out |= {
            "calibration_evidence": False,
            "note": "identical files: c = 1 by construction, no calibration evidence",
        }
    else:
        out["calibration_evidence"] = True
    return out


def _out_path(raw: str, work: Path) -> Path:
    p = Path(raw).expanduser().resolve()
    if not p.is_relative_to(work):
        raise CalError("--out must lie inside USN_WORK_DIR (outside the repository)")
    if p.exists():
        raise CalError(f"--out exists: {p}")
    return p


def run_folder(folder: Path, bcal_version: str = "v0.1", **record_kw) -> int:
    """The owner's command in a packed folder: record into results/, or write the error there."""
    results = folder / "results"
    results.mkdir(exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    print("Kalibrierung läuft (einige Minuten) – bitte warten und den Rechner nicht benutzen.",
          flush=True)  # fmt: skip
    try:
        res = record(bcal_version, folder / "work", folder / "models", **record_kw)
    except Exception as e:  # the owner has no terminal in gaming mode: any failure must be a file
        out = results / f"fehler-{stamp}.txt"
        # the folder path holds the user name
        msg = f"{type(e).__name__}: {e}".replace(str(folder), ".")
        out.write_text(msg + "\n", encoding="utf-8")
        print(f"FEHLER: {msg}\nBitte diese Datei zurückschicken: {out}")
        return 1
    out = results / f"rcsim-cal-{stamp}.json"
    out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(f"Fertig. Bitte diese Datei zurückschicken: {out}")
    return 0


# ---------- pack (build time, from a checkout) ----------

SRC = Path(__file__).parent
REQUIREMENTS = SRC / "rcsim-cal-requirements.txt"
OWNER_SHEET = SRC / "rcsim-cal-liesmich.txt"
LAUNCHER = """#!/bin/sh
here=$(cd "$(dirname "$0")" && pwd -P)
# Steam presets these for non-Steam games; they must not leak into the bundled interpreter.
unset LD_PRELOAD LD_LIBRARY_PATH
# numpy's BLAS otherwise takes one thread per visible CPU, which changes the transcripts and so the
# work that is timed. 4 = `threads` of bcal-v0.1.
export OPENBLAS_NUM_THREADS=4
exec "$here/python/bin/python3" -I -B -m usn.rcsim_cal run --folder "$here"
"""
NOTICE_TITLE = "RC-SIM-CAL calibration folder"
NOTICE_WEIGHTS = "Model weights and songs: see `MODEL-AND-SONGS.md`."


def content_notices(df: dict) -> str:
    """Attribution of what the folder carries beyond the Python packages."""
    mm = fetch.load_manifest(df["model_manifest"])
    songs = fetch.songs_by_id(fetch.load_manifest("free-songs.yaml"))
    lines = [
        "# Model, songs and native libraries",
        "",
        f"- Model {mm['model']} revision {mm['revision']} ({mm['source']}), {mm['licence']}:",
        "  Whisper base, Copyright (c) 2022 OpenAI; CTranslate2 form by Systran.",
        "- The PyAV wheel (`av`) bundles FFmpeg (built as LGPL-3.0-or-later) with x264 and x265",
        "  (GPL-2.0-or-later, `licenses/GPL-2.0-or-later.txt`): the combination is",
        "  GPL-3.0-or-later (https://www.gnu.org/licenses/gpl-3.0.txt).",
        "  Sources and build: https://github.com/PyAV-Org/pyav-ffmpeg",
        "- This folder is handed to the project owner only and is not published.",
        "- Songs, unmodified, CC-BY-SA-4.0 (`licenses/CC-BY-SA-4.0.txt`):",
    ]
    for sid in df["songs"]:
        s = songs[sid]
        lines.append(f"  - {sid} {s['title']} – {s['author']} – {s['page']}")
    return "\n".join(lines) + "\n"


def _uv(*args: str) -> str:
    try:
        r = subprocess.run(["uv", *args], capture_output=True, text=True, check=True)
    except OSError as e:
        raise CalError(f"uv not found (build time only): {e}") from e
    except subprocess.CalledProcessError as e:
        raise CalError(f"uv {' '.join(args[:2])}: {e.stderr.strip()}") from e
    return r.stdout.strip()


def build_runtime(folder: Path) -> None:
    """Standalone CPython with the hash-locked packages and this package, then their notices."""
    try:
        py = _uv("python", "find", "--managed-python", "3.13")
    except CalError:
        _uv("python", "install", "--managed-python", "3.13")
        py = _uv("python", "find", "--managed-python", "3.13")
    python = folder / "python"
    shutil.copytree(Path(py).resolve().parents[1], python, symlinks=True)
    for f in python.glob("lib/python3.*/EXTERNALLY-MANAGED"):
        f.unlink()
    pip = ("pip", "install", "--python", str(python / "bin/python3"), "--break-system-packages",
           "--no-deps", "--compile-bytecode")  # fmt: skip
    _uv(*pip, "--require-hashes", "-r", str(REQUIREMENTS))
    wheels = folder / ".wheels"
    _uv("build", "--wheel", str(REPO_ROOT / "tools"), "-o", str(wheels))
    _uv(*pip, str(next(wheels.glob("*.whl"))))
    shutil.rmtree(wheels)
    site = next(python.glob("lib/python3.*/site-packages"))
    # Silero VAD weights are not used (vad_filter off) and not shipped (third-party.md).
    shutil.rmtree(site / "faster_whisper/assets", ignore_errors=True)
    for f in (python / "bin").iterdir():
        if not f.name.startswith("python"):  # console scripts carry the build path
            f.unlink()
    shutil.copytree(fetch.MANIFEST_DIR, site / "usn/data/fixtures", dirs_exist_ok=True)
    allowed = bundle_notices.read_list(REPO_ROOT / "scripts/agpl-compatible-licences.txt")
    res = bundle_notices.build(
        [str(site)], python, allowed, folder / "notices", NOTICE_TITLE, NOTICE_WEIGHTS
    )
    if res["violations"]:
        raise CalError(f"licence check of the packed packages failed: {res['violations']}")


def pack(dest: Path, work: Path, models: Path, runtime=build_runtime) -> dict:
    """Write dest/rcsim-cal (and .tar.gz, which keeps the executable bits across USB sticks)."""
    df, _ = bcal.load_definition("v0.1")
    songs, mm, mdir = bcal.verify_inputs(df, work, models)
    folder = dest / "rcsim-cal"
    if folder.exists():
        raise CalError(f"exists: {folder}")
    folder.mkdir(parents=True)
    try:
        runtime(folder)
        for s, path in songs:
            to = fetch.song_path(folder / "work", s)
            to.parent.mkdir(parents=True)
            shutil.copyfile(path, to)
        to = fetch.model_dir(folder / "models", mm)
        to.mkdir(parents=True)
        for f in mm["files"]:
            shutil.copyfile(mdir / f["file"], to / f["file"])
        notices = folder / "notices"
        (notices / "licenses").mkdir(parents=True, exist_ok=True)
        (notices / "MODEL-AND-SONGS.md").write_text(content_notices(df), encoding="utf-8")
        for name in ("CC-BY-SA-4.0.txt", "GPL-2.0-or-later.txt", "MIT.txt", "EUPL-1.2.txt"):
            shutil.copyfile(REPO_ROOT / "LICENSES" / name, notices / "licenses" / name)
        shutil.copyfile(OWNER_SHEET, folder / "LIESMICH.txt")
        (folder / "calibrate").write_text(LAUNCHER)
        (folder / "calibrate").chmod(0o755)
        archive = dest / "rcsim-cal.tar.gz"
        with tarfile.open(archive, "w:gz", compresslevel=6) as t:
            t.add(folder, arcname=folder.name)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)  # no half-packed folder to hand over
        raise
    return {"ok": True, "folder": str(folder), "archive": str(archive),
            "archive_sha256": fetch.sha256_file(archive)}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-rcsim-cal")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record", help="steps 1+2 on this machine (NUC or RC-SIM)")
    r.add_argument("--out", required=True, help="new JSON file inside USN_WORK_DIR")
    r.add_argument("--bcal-version", default="v0.1")
    c = sub.add_parser("compare", help="step 3: usn-rcsim-cal compare NUC.json SIM.json")
    c.add_argument("nuc", type=Path)
    c.add_argument("sim", type=Path)
    k = sub.add_parser("pack", help="build the self-contained folder for the NUC")
    k.add_argument("dest", help="directory inside USN_WORK_DIR")
    o = sub.add_parser("run", help="what `calibrate` runs inside a packed folder")
    o.add_argument("--folder", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "run":
        return run_folder(a.folder.resolve())
    try:
        if a.cmd == "compare":
            res = compare(a.nuc, a.sim)
        elif a.cmd == "pack":
            work = resolve("USN_WORK_DIR")
            dest = Path(a.dest).expanduser().resolve()
            if not dest.is_relative_to(work):
                raise CalError("DEST must lie inside USN_WORK_DIR (outside the repository)")
            res = pack(dest, work, resolve("USN_MODEL_DIR"))
        else:
            work = resolve("USN_WORK_DIR")
            out = _out_path(a.out, work)
            res = record(a.bcal_version, work, resolve("USN_MODEL_DIR"))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(res, indent=2) + "\n")
            res = {"ok": True, "out": str(out), "bcal_version": a.bcal_version}
    except PathError as e:
        return fail_json(e)
    except (CalError, bcal.BcalError, RuntimeError, ImportError, OSError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
