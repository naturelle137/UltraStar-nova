# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""RC-SIM-CAL owner calibration script (metrics.md §2.3 steps 1-3; DR-M14, OA-19).

`usn-rcsim-cal record --out FILE` writes hardware facts (step 1) and the B-CAL workload result
(step 2) for the machine it runs on. The owner runs it once on the NUC, the agent runs the same
command in RC-SIM. `usn-rcsim-cal compare NUC.json SIM.json` computes c = t_NUC / t_SIM (step 3)
and proposes f_core_new and the profile stamp; it never edits the profile. Facts that cannot be
read are recorded as "unavailable", never guessed. No host name, user name or serial number is
recorded.
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from usn import bcal, rcsim
from usn.paths import PathError, fail_json, resolve

SCHEMA = "usn.rcsim-cal/1"
UNAVAILABLE = "unavailable"
TOLERANCE = 0.1  # metrics.md §2.3 step 3
# lscpu fields kept; everything else (e.g. none of them identifying) is dropped.
LSCPU_KEYS = (
    "Architecture", "Model name", "CPU(s)", "Thread(s) per core", "Core(s) per socket",
    "Socket(s)", "CPU max MHz", "CPU min MHz", "L2 cache", "L3 cache", "Flags",
)  # fmt: skip


class CalError(Exception):
    """Unusable input of `compare` or unusable `--out`."""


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
    out = {
        "ok": True, "bcal_version": sim["bcal_version"], "profile": sim["profile"],
        "f_core": sim["f_core"], "c": round(c, 4), "tolerance": TOLERANCE,
        "kernel_ratios_info": ratios,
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-rcsim-cal")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record", help="steps 1+2 on this machine (NUC or RC-SIM)")
    r.add_argument("--out", required=True, help="new JSON file inside USN_WORK_DIR")
    r.add_argument("--bcal-version", default="v0.1")
    c = sub.add_parser("compare", help="step 3: usn-rcsim-cal compare NUC.json SIM.json")
    c.add_argument("nuc", type=Path)
    c.add_argument("sim", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "compare":
            res = compare(a.nuc, a.sim)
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
