# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-eval: split-aware evaluation run driver and held-out ledger (WP-M1-15, VM-02, KPI-G40/G41).

run      Evaluate a candidate on the songs of a frozen split (DS-DEV or DS-HO). Per-song outputs
         and the run manifest (all KPI-G42 stamps) go to $USN_WORK_DIR/runs/<run_id>/. A held-out
         run needs a ledger entry (exit 1 without one, before any song is touched) and records
         its use in the ledger.
ledger   `add` appends a held-out ledger entry (docs/evidence/ledger/held-out.jsonl); the 3rd entry
         per strand and milestone needs --approval (cto note and reviewer approval, KPI-G41).

A candidate is an importable module with NAME, VERSION, optional MODELS (list of "name@version")
and `evaluate(song, ctx) -> float | list[float] | None`: `song` is the lyric-free corpus manifest
record, `ctx` = {"seed", "split", "kpi", "work_dir"}; a list = repetitions; None = excluded.
"""

import argparse
import importlib
import json
import re
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path

from usn import corpus, report, work
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

LEDGER = REPO_ROOT / "docs" / "evidence" / "ledger" / "held-out.jsonl"
HO_CAP = 2  # KPI-G41
RCSIM_TOML = Path(__file__).with_name("rcsim-v0.1.toml")
LC_RE = re.compile(r"^(LC-[A-Za-z0-9/]+|n/a)$")


class EvalError(Exception):
    pass


def _label(x: str) -> str:
    """Plain stratum label (report.LABEL): lower case, [a-z0-9_.+-], at most 24 characters."""
    return re.sub(r"[^a-z0-9_.+-]", "_", str(x).lower())[:24] or "unknown"


def rc_stamp(rc: str) -> dict:
    """RC id, version and calibration status (KPI-G42)."""
    if rc == "RC-DEV":
        return {"id": rc, "version": "rc-dev", "calibration": "n/a"}
    if rc == "RC-SIM":
        profile = tomllib.loads(RCSIM_TOML.read_text(encoding="utf-8"))["profile"]
        version, _, calibration = profile.rpartition("-")
        return {"id": rc, "version": version, "calibration": calibration}
    raise EvalError(f"unknown reference condition {rc!r} (RC-DEV or RC-SIM)")


# --- ledger --------------------------------------------------------------------------------


def read_ledger(path: Path | None = None) -> list[dict]:
    path = path or LEDGER
    if not path.is_file():
        return []
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln]


def _append(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


def ledger_add(
    *,
    kpi: str,
    strand: str,
    milestone: str,
    method: str,
    purpose: str,
    split_version: str,
    metrics: dict,
    approval: str | None = None,
    path: Path | None = None,
    today: str | None = None,
) -> dict:
    """Append one entry (date, KPI, method version, purpose, metrics.md version, split)."""
    if kpi not in metrics["kpis"]:
        raise EvalError(f"unknown KPI {kpi!r}")
    if "@" not in method or not purpose.strip():
        raise EvalError("method must be name@version and purpose is required")
    path = path or LEDGER
    rows = read_ledger(path)
    same = [
        r
        for r in rows
        if r["kind"] == "entry" and (r["strand"], r["milestone"]) == (strand, milestone)
    ]
    if len(same) >= HO_CAP and not approval:
        raise EvalError(
            f"{len(same)} held-out evaluations already logged for {strand}/{milestone}: "
            "a further one needs --approval (cto note and reviewer approval, KPI-G41)"
        )
    entry = {
        "kind": "entry",
        "id": f"HO-{sum(r['kind'] == 'entry' for r in rows) + 1:04d}",
        "date": today or datetime.now(UTC).date().isoformat(),
        "kpi": kpi,
        "strand": strand,
        "milestone": milestone,
        "method": method,
        "purpose": purpose.strip(),
        "metrics_md_version": metrics["version"],
        "split_version": split_version,
        "approval": approval,
    }
    _append(path, entry)
    return entry


def claim_entry(
    entry_id: str | None, *, kpi: str, method: str, split_version: str, metrics: dict, path: Path
) -> dict:
    """The unused ledger entry a held-out run needs; raises EvalError when none matches."""
    if not entry_id:
        raise EvalError(
            "held-out run needs a ledger entry (--ledger-entry, see `usn-eval ledger add`)"
        )
    rows = read_ledger(path)
    entry = next((r for r in rows if r["kind"] == "entry" and r["id"] == entry_id), None)
    if entry is None:
        raise EvalError(f"no ledger entry {entry_id}")
    if any(r["kind"] == "run" and r["entry"] == entry_id for r in rows):
        raise EvalError(f"ledger entry {entry_id} is already used")
    want = {"kpi": kpi, "method": method, "split_version": split_version}
    want["metrics_md_version"] = metrics["version"]
    if wrong := [k for k, v in want.items() if entry[k] != v]:
        raise EvalError(f"ledger entry {entry_id} does not match this run: {', '.join(wrong)}")
    return entry


# --- run -----------------------------------------------------------------------------------


def _latest_gate_list(splits: Path) -> str:
    found = sorted((int(p.stem.rsplit("-v", 1)[1]), p.stem) for p in splits.glob("gate-c-v*.json"))
    if not found:
        raise EvalError("no frozen gate list (usn-corpus gate-c); the gate-list stamp is required")
    return found[-1][1]


def _require_current(splits: Path, split_name: str) -> None:
    """A newer split moves songs between DS-DEV and DS-HO, so runs on an older one are refused
    (KPI-G40). Stored runs of an older split stay recomputable."""
    versions = [int(p.stem.rsplit("-v", 1)[1]) for p in splits.glob("split-v*.json")]
    if versions and split_name != f"split-v{max(versions)}":
        raise EvalError(f"{split_name} is not the latest frozen split (split-v{max(versions)})")


def run(
    *,
    wd: Path,
    kpi: str,
    split: str,
    candidate: str,
    split_version: str,
    form: str,
    seed: int,
    rc: str,
    lc: str,
    manifest: Path,
    metrics: dict,
    ledger_entry: str | None = None,
    run_id: str | None = None,
    splits: Path | None = None,
    ledger: Path | None = None,
) -> dict:
    splits, ledger = splits or corpus.SPLIT_DIR, ledger or LEDGER
    if kpi not in metrics["kpis"]:
        raise EvalError(f"unknown KPI {kpi!r}")
    if form not in report.FORMS or split not in ("dev", "ho") or not LC_RE.fullmatch(lc):
        raise EvalError("bad --form, --split or --lc")
    split_name = f"split-{split_version}"
    try:
        sp = json.loads((splits / f"{split_name}.json").read_text(encoding="utf-8"))
    except OSError:
        raise EvalError(f"split {split_name} is not frozen in {splits}") from None
    _require_current(splits, split_name)
    gate_list = _latest_gate_list(splits)
    mod = importlib.import_module(candidate)
    method = f"{mod.NAME}@{mod.VERSION}"
    entry = None
    if split == "ho":  # before any song is read or any run directory exists
        entry = claim_entry(
            ledger_entry,
            kpi=kpi,
            method=method,
            split_version=split_name,
            metrics=metrics,
            path=ledger,
        )
    recs, sha = corpus.load_manifest(manifest)
    if sha != sp["manifest_sha256"]:
        raise EvalError("corpus manifest differs from the one the split was frozen on")
    by_id = {r["id"]: r for r in recs}
    run_id = run_id or f"eval-{kpi}-{split}-{datetime.now(UTC):%Y%m%dT%H%M%SZ}"
    d = work.new_run(wd, run_id, ["usn-eval", "run", "--kpi", kpi, "--split", split])
    if entry:
        _append(ledger, {"kind": "run", "entry": entry["id"], "run_id": run_id})
    ctx = {"seed": seed, "split": split, "kpi": kpi, "work_dir": wd}
    rows = []
    for sid in sp[f"{split}_ids"]:
        rec = by_id[sid]
        strata = {k: _label(f(rec)) for k, f in corpus.SPLIT_DIMS.items()}
        out = mod.evaluate(rec, ctx)
        vals = [None] if out is None else (list(out) if isinstance(out, list | tuple) else [out])
        rows += [{"id": sid, "rep": i, "value": v, "strata": strata} for i, v in enumerate(vals)]
    text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
    (d / "results.jsonl").write_text(text, encoding="utf-8")
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    man |= {
        "kind": "eval",
        "kpi": kpi,
        "kpi_version": metrics["kpis"][kpi],
        "form": form,
        "metrics_md_version": metrics["version"],
        "split_kind": split,
        "split_version": split_name,
        "gate_list_version": gate_list,
        "rc": rc_stamp(rc),
        "lc": lc,
        "product_commit": man["git_commit"],
        "candidate": {
            "name": mod.NAME,
            "version": mod.VERSION,
            "models": list(getattr(mod, "MODELS", [])),
        },
        "seed": seed,
        "ledger_entry": entry["id"] if entry else None,
        "songs": len(sp[f"{split}_ids"]),
        "results_sha256": report.sha256_file(d / "results.jsonl"),
    }
    (d / "manifest.json").write_text(
        json.dumps(man, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {"run_id": run_id, "songs": man["songs"], "ledger_entry": man["ledger_entry"]}


# --- CLI -----------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-eval", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="evaluate a candidate on a frozen split")
    r.add_argument("--kpi", required=True)
    r.add_argument("--split", choices=("dev", "ho"), required=True)
    r.add_argument("--candidate", required=True, help="importable module (see module doc)")
    r.add_argument("--split-version", required=True, metavar="vN")
    r.add_argument("--form", choices=report.FORMS, default="mean")
    r.add_argument("--seed", type=int, default=1)
    r.add_argument("--rc", default="RC-DEV")
    r.add_argument("--lc", default="n/a")
    r.add_argument("--ledger-entry", help="HO-nnnn, required for --split ho")
    r.add_argument("--run-id")
    r.add_argument("--manifest", type=Path, help="default $USN_WORK_DIR/manifests/corpus.jsonl")
    lg = sub.add_parser("ledger", help="held-out ledger").add_subparsers(dest="lcmd", required=True)
    add = lg.add_parser("add", help="log a planned held-out evaluation")
    for opt in ("kpi", "strand", "milestone", "method", "purpose", "split-version"):
        add.add_argument(f"--{opt}", required=True)
    add.add_argument("--approval", help="cto note + reviewer approval reference (3rd and later)")
    a = ap.parse_args(argv)
    try:
        metrics = report.parse_metrics()
        if a.cmd == "ledger":
            e = ledger_add(
                kpi=a.kpi,
                strand=a.strand,
                milestone=a.milestone,
                method=a.method,
                purpose=a.purpose,
                split_version=f"split-{a.split_version}",
                metrics=metrics,
                approval=a.approval,
            )
            print(json.dumps({"ok": True, "entry": e}))
            return 0
        wd = resolve("USN_WORK_DIR")
        out = run(
            wd=wd,
            kpi=a.kpi,
            split=a.split,
            candidate=a.candidate,
            split_version=a.split_version,
            form=a.form,
            seed=a.seed,
            rc=a.rc,
            lc=a.lc,
            metrics=metrics,
            manifest=a.manifest or wd / "manifests" / "corpus.jsonl",
            ledger_entry=a.ledger_entry,
            run_id=a.run_id,
        )
    except PathError as e:
        return fail_json(e)
    except (
        EvalError,
        report.ReportError,
        corpus.CorpusError,
        OSError,
        ValueError,
        ImportError,
        FileExistsError,
    ) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps({"ok": True, **out}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
