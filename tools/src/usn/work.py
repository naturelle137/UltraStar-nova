# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-work: work-directory headroom check, retention gc, run manifests (R-24, ADR-0021)."""

import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from usn.paths import REPO_ROOT, PathError, fail_json, resolve

GB = 1024**3
RESERVE_GB = 20.0  # free space that must remain after the requested amount
MAX_AGE_DAYS = 30
EVIDENCE_DIR = REPO_ROOT / "docs" / "evidence"


def runs_dir(work: Path) -> Path:
    return work / "runs"


def headroom(work: Path, need_gb: float, reserve_gb: float = RESERVE_GB) -> dict:
    free = shutil.disk_usage(work).free / GB
    return {
        "ok": free >= need_gb + reserve_gb,
        "free_gb": round(free, 2),
        "need_gb": need_gb,
        "reserve_gb": reserve_gb,
    }


def referenced_runs(run_ids: list[str], evidence: Path = EVIDENCE_DIR) -> set[str]:
    """Run ids mentioned in any evidence file (reports, ledger, manifests, splits)."""
    texts = []
    for f in evidence.rglob("*") if evidence.is_dir() else []:
        if f.is_file() and f.suffix in {".md", ".json", ".jsonl", ".toml", ".yaml", ".csv"}:
            texts.append(f.read_text(errors="ignore"))
    blob = "\n".join(texts)
    return {r for r in run_ids if r in blob}


def gc(
    work: Path,
    apply: bool,
    max_age_days: float = MAX_AGE_DAYS,
    evidence: Path = EVIDENCE_DIR,
    now: float | None = None,
) -> dict:
    """Delete unreferenced runs older than max_age_days (only with apply)."""
    now = time.time() if now is None else now
    rd = runs_dir(work)
    ids = sorted(p.name for p in rd.iterdir() if p.is_dir()) if rd.is_dir() else []
    kept_ref = referenced_runs(ids, evidence)
    delete, keep = [], []
    for i in ids:
        old = now - (rd / i).stat().st_mtime > max_age_days * 86400
        (delete if old and i not in kept_ref else keep).append(i)
    if apply:
        for i in delete:
            shutil.rmtree(rd / i)
    return {
        "ok": True,
        "applied": apply,
        "delete": delete,
        "keep": keep,
        "referenced": sorted(kept_ref),
    }


def _git_stamp() -> str | None:
    try:
        return subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def new_run(work: Path, run_id: str, command: list[str]) -> Path:
    """Create runs/<run_id>/ with manifest.json (run id, command, stamps)."""
    if not run_id or "/" in run_id or run_id in {".", ".."}:
        raise ValueError(f"invalid run id: {run_id!r}")
    d = runs_dir(work) / run_id
    d.mkdir(parents=True, exist_ok=False)
    manifest = {
        "run_id": run_id,
        "command": command,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_commit": _git_stamp(),
    }
    (d / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return d


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-work")
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("headroom", help="fail unless need + reserve GB are free")
    h.add_argument("--need", type=float, required=True, metavar="GB")
    h.add_argument("--reserve", type=float, default=RESERVE_GB, metavar="GB")
    g = sub.add_parser("gc", help="delete old runs not referenced by evidence")
    mode = g.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    g.add_argument("--max-age-days", type=float, default=MAX_AGE_DAYS)
    r = sub.add_parser("new-run", help="create a run directory with manifest")
    r.add_argument("run_id")
    r.add_argument("run_command", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
    except PathError as e:
        return fail_json(e)
    if a.cmd == "headroom":
        res = headroom(work, a.need, a.reserve)
        print(json.dumps(res))
        return 0 if res["ok"] else 1
    if a.cmd == "gc":
        print(json.dumps(gc(work, a.apply, a.max_age_days)))
        return 0
    try:
        d = new_run(work, a.run_id, a.run_command)
    except (ValueError, FileExistsError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps({"ok": True, "run_dir": str(d)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
