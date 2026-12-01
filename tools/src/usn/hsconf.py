# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Language-neutral conformance suite runner for the highscore store (DR-IF08 "highscores keep
the rule version", ML-C4, DR-M12 tooling part, DR-TV02, ADR-0020, R-27). Tooling only: no
maturity credit, no product-stack choice (DR-AD01), no corpus, no media, no measured run.

``usn.highscores.check_contract`` needs a Python store. This suite checks any implementation
over stdin/stdout JSON; cases are committed text in ``tests/conformance/highscores/cases/``
(contract and case format: that directory's README.md).

  python -m usn.hsconf run --impl "<command>" [--cases DIR] [--timeout S]
  python -m usn.hsconf adapter STORE_PATH      reference adapter over usn.highscores

Per case the runner creates a fresh directory under ``USN_WORK_DIR`` (never in the repo), writes
the case's setup files there, runs ``<command> <store-path>`` once with ``{"ops": [...]}`` on
stdin and expects ``{"results": [...]}`` on stdout, one result per op. Case failures are
distinct: ``crash`` (exit code != 0 or command not startable), ``timeout``, ``invalid-json``
(stdout is no JSON object with a ``results`` list), ``wrong-output`` (count, a result or the
store file after the run differs from the expectation). Exit code 0 only if every case passes,
else 1. The report is deterministic (cases by id, no paths or timings); cases of kind
``assumption`` (they rest on prototype assumptions H-1..H-7 of ``usn.highscores``, not on a
spec text) are reported separately from kind ``spec`` cases.

Expected values are hand-derived from the named ``source`` of each case, never copied from
reference output. The adapter is a thin translation of the ops onto ``usn.highscores``;
``usn.highscores`` is reused unchanged. Standard library only.
"""

import argparse
import json
import shlex
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from usn import highscores
from usn.paths import REPO_ROOT, resolve

CASES_DIR = REPO_ROOT / "tests" / "conformance" / "highscores" / "cases"
TIMEOUT_S = 30
KINDS = ("spec", "assumption")
OPS = ("open", "submit", "ranking", "personal_best")
SETUP = ("store_file", "tmp_file", "tmp_blocked")
FILE_AFTER = ("unchanged", "absent")
STORE_NAME = "store.json"

Execute = Callable[[Path, str], tuple[int, str]]  # (store path, stdin) -> (exit code, stdout)


# ---- reference adapter ----


def _entry_view(e):
    return {"performance_id": e.performance_id, "score": e.score, "partial": e.partial}


def run_ops(ops, path, factory=highscores.HighscoreStore):
    """Execute the ops on a store made by ``factory(path, known_rules)``; one result per op."""
    store, results = factory(path, ("0",)), []
    for op in ops:
        try:
            if op["op"] == "open":
                store = factory(path, tuple(op.get("known_rules", ("0",))))
                results.append({"ok": True})
            elif op["op"] == "submit":
                r = store.submit(aborted=op.get("aborted", False), **op["fields"])
                results.append({"ok": r.ok, "code": r.code})
            elif op["op"] == "ranking":
                ranked = store.ranking(op["song_hash"], op["rule_version"])
                results.append({"ranking": [_entry_view(e) for e in ranked]})
            elif op["op"] == "personal_best":
                best = store.personal_best(op["song_hash"], op["player"], op["rule_version"])
                results.append({"best": best.performance_id if best else None})
            else:
                raise ValueError(f"unknown op {op['op']!r}")
        except highscores.StoreError as e:
            results.append({"error": e.code})
    return results


def adapter_main(argv, stdin, stdout, factory=highscores.HighscoreStore):
    doc = json.loads(stdin.read())
    stdout.write(json.dumps({"results": run_ops(doc["ops"], Path(argv[0]), factory)}))
    return 0


# ---- cases ----


def load_cases(cases_dir=CASES_DIR):
    cases = []
    for p in sorted(Path(cases_dir).glob("*.json")):
        c = json.loads(p.read_text(encoding="utf-8"))
        cid = p.stem
        if c.get("id") != cid:
            raise ValueError(f"{p.name}: id must equal the file name")
        if c.get("kind") not in KINDS:
            raise ValueError(f"{cid}: kind must be one of {KINDS}")
        for key in ("group", "source", "title"):
            if not isinstance(c.get(key), str) or not c[key]:
                raise ValueError(f"{cid}: missing {key}")
        if not isinstance(c.get("ops"), list) or not isinstance(c.get("expect"), list):
            raise ValueError(f"{cid}: ops and expect must be lists")
        if len(c["ops"]) != len(c["expect"]) or any(o.get("op") not in OPS for o in c["ops"]):
            raise ValueError(f"{cid}: ops/expect mismatch or unknown op")
        if set(c.get("setup", {})) - set(SETUP) or c.get("file_after", "unchanged") not in (
            *FILE_AFTER,
            None,
        ):
            raise ValueError(f"{cid}: bad setup or file_after")
        cases.append(c)
    if not cases:
        raise ValueError(f"no cases in {cases_dir}")
    return cases


def _prepare(case, store):
    setup = case.get("setup", {})
    if "store_file" in setup:
        store.write_text(setup["store_file"], encoding="utf-8")
    tmp = store.with_name(store.name + ".tmp")
    if "tmp_file" in setup:
        tmp.write_text(setup["tmp_file"], encoding="utf-8")
    if setup.get("tmp_blocked"):
        tmp.mkdir()  # the commit cannot create the temporary file: a write failure


def _matches(want, got):
    if isinstance(want, dict):
        return isinstance(got, dict) and all(
            k in got and _matches(v, got[k]) for k, v in want.items()
        )
    if isinstance(want, list):
        return isinstance(got, list) and len(want) == len(got) and all(map(_matches, want, got))
    return type(want) is type(got) and want == got


def run_case(case, execute, workdir):
    """None if the case passes, else ``(failure kind, detail)``."""
    with tempfile.TemporaryDirectory(dir=workdir) as d:
        store = Path(d) / STORE_NAME
        _prepare(case, store)
        before = store.read_bytes() if store.is_file() else None
        try:
            code, out = execute(store, json.dumps({"ops": case["ops"]}))
        except subprocess.TimeoutExpired:
            return "timeout", "no answer in time"
        except OSError as e:
            return "crash", f"cannot start: {e.strerror}"
        if code != 0:
            return "crash", f"exit code {code}"
        try:
            doc = json.loads(out)
            results = doc["results"]
            if not isinstance(results, list):
                raise TypeError("results is not a list")
        except (ValueError, KeyError, TypeError) as e:
            return "invalid-json", type(e).__name__
        if len(results) != len(case["expect"]):
            return "wrong-output", f"{len(results)} results for {len(case['expect'])} ops"
        for i, (want, got) in enumerate(zip(case["expect"], results, strict=True)):
            if not _matches(want, got):
                return "wrong-output", f"op {i} ({case['ops'][i]['op']}): expected {want}"
        after = case.get("file_after", "unchanged")
        if after == "absent" and store.exists():
            return "wrong-output", "store file exists after the run"
        if after == "unchanged" and before is not None and store.read_bytes() != before:
            return "wrong-output", "store file was modified"
    return None


def run_suite(execute, cases_dir=CASES_DIR, workdir=None):
    workdir = Path(workdir) if workdir else resolve("USN_WORK_DIR")
    workdir.mkdir(parents=True, exist_ok=True)
    report = {k: {"total": 0, "passed": 0} for k in KINDS}
    failures = []
    for case in load_cases(cases_dir):
        stat = report[case["kind"]]
        stat["total"] += 1
        bad = run_case(case, execute, workdir)
        if bad is None:
            stat["passed"] += 1
        else:
            failures.append(
                {"id": case["id"], "kind": case["kind"], "failure": bad[0], "detail": bad[1]}
            )
    return {"ok": not failures, **report, "failures": failures}


def command_execute(impl, timeout=TIMEOUT_S) -> Execute:
    def execute(store, stdin):
        p = subprocess.run(
            [*impl, str(store)], input=stdin, capture_output=True, text=True, timeout=timeout
        )
        return p.returncode, p.stdout

    return execute


def main(argv=None):
    ap = argparse.ArgumentParser(prog="usn.hsconf", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="check an implementation against the cases")
    r.add_argument("--impl", required=True, help="command implementing the CLI contract")
    r.add_argument("--cases", type=Path, default=CASES_DIR)
    r.add_argument("--timeout", type=float, default=TIMEOUT_S, help="seconds per case")
    a = sub.add_parser("adapter", help="reference adapter over usn.highscores")
    a.add_argument("store")
    args = ap.parse_args(argv)
    if args.cmd == "adapter":
        return adapter_main([args.store], sys.stdin, sys.stdout)
    report = run_suite(command_execute(shlex.split(args.impl), args.timeout), args.cases)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
