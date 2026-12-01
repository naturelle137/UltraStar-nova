# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Language-neutral conformance suite for collections and singing-evening lists
(ML-C8, DR-M23 / DR-SUB06 tooling part; FLD-33, FLD-34, FLD-36, VIS-24; DR-TV02, ADR-0020).

``usn.collect.conformance`` needs a Python store. This suite checks any implementation over
stdin/stdout JSON; the cases are committed text in ``tests/conformance/collections/cases/``.
Tooling only: no maturity credit, no product-stack choice (DR-AD01), no corpus, no measured run.

Run: ``python -m usn.collconf run --impl "<command>"`` (needs USN_WORK_DIR only for the
reference adapter ``python -m usn.collconf adapter``, which wraps ``usn.collect.FakeStore``;
``--impl`` defaults to it). Exit 0 iff every case passes, else 1; the report (JSON on stdout) is
deterministic. Each case is one process call: the command gets ``{"ops": [...]}`` on stdin and
must print ``{"results": [...]}`` (one entry per op, in order) before ``--timeout`` seconds
(default 30). A result is ``{"ok": <value>}`` or ``{"error": "<REASON>"}``.

Case failure kinds (``kind`` in the report): ``crash`` (does not start, non-zero exit),
``timeout``, ``invalid-json`` (stdout is not the result envelope), ``wrong-output`` (a result
differs from the case's ``expect``/``error``). Cases rest on ``basis`` ``spec`` (stated by
FLD-33/34/36, ML-C8) or ``assumption`` (prototype choice, ``usn.collect`` C-1..C-5); the report
counts both separately. Each case names its ``source`` and derives its expectations by hand.

Ops (args per op; ``list`` is an alias bound by ``create`` with ``as``; the implementation keeps
the alias table, also across ``reopen``; an unbound alias is NO_SUCH_LIST):
``rescan {songs}``, ``create {kind, name, as}`` (results ``ok null``), ``rename {list, name}``,
``delete {list}``, ``add {list, song, pos?}``, ``remove {list, song}``, ``remove_at {list, pos}``,
``reorder {list, src, dst}`` (all ``ok null`` on success), ``members {list}`` ->
``[{"id", "missing"}]``, ``lists`` -> ``[{"name", "kind", "count"}]`` in creation order,
``filter {facets}`` -> sorted ids, ``group {by}`` -> ``[{"key", "ids"}]`` sorted by key (the
missing value ``null`` last), ``reopen`` (restart on the same persistent state; ``ok null``).
Reason codes, check order and semantics are those of ``usn.collect`` (C-1..C-5): the choices
the specs leave open (reason codes, name folding, repeats, missing values, rescan) are
prototype assumptions, not product requirements. Group keys are the folded value (C-4).
The file layout and ``--cases`` handling keep every path inside the case directory.
"""

import argparse
import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from usn import collect
from usn.paths import REPO_ROOT, resolve

CASES_DIR = REPO_ROOT / "tests" / "conformance" / "collections" / "cases"
TIMEOUT_S = 30
GROUPS = ("lists", "order", "rescan", "filter", "persist", "reasons")
BASES = ("spec", "assumption")
FAILURE_KINDS = ("crash", "timeout", "invalid-json", "wrong-output")


# ---- reference adapter over usn.collect ---------------------------------------------------


def _group_out(grouped):
    keys = sorted((k for k in grouped if k is not None), key=lambda k: (str(type(k)), k))
    keys += [None] if None in grouped else []
    return [{"key": k, "ids": grouped[k]} for k in keys]


def run_ops(ops, open_store):
    """Execute an op list on stores from ``open_store()`` (restart = call again); results list."""
    store, alias, results = open_store(), {}, []
    for op in ops:
        name = op["op"]
        try:
            if name == "reopen":
                store, out = open_store(), None
            elif name == "create":
                cid = store.create(op["kind"], op["name"])
                alias[op["as"]] = cid
                out = None
            elif name == "rescan":
                out = store.rescan(op["songs"])
            elif name == "lists":
                out = [{"name": n, "kind": k, "count": c} for _, k, n, c in store.lists()]
            elif name == "filter":
                out = store.filter(**op["facets"])
            elif name == "group":
                out = _group_out(store.group(op["by"]))
            else:
                args = {k: v for k, v in op.items() if k not in ("op", "list", "song")}
                if "list" in op:
                    if op["list"] not in alias:
                        raise collect.CollectError("NO_SUCH_LIST")
                    args = {"cid": alias[op["list"]], **args}
                if "song" in op:
                    args["song_id"] = op["song"]
                out = getattr(store, name)(**args)
            results.append({"ok": out})
        except collect.CollectError as e:
            results.append({"error": e.code})
    return results


def adapter_main(stdin=None, stdout=None, store_cls=collect.FakeStore):
    """Reference implementation of the CLI contract (stdin ``{"ops"}`` -> stdout ``{"results"}``)."""
    ops = json.loads((stdin or sys.stdin).read())["ops"]
    work = resolve("USN_WORK_DIR")
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as d:
        path = Path(d) / "store.json"
        results = run_ops(ops, lambda: store_cls(path))
    print(json.dumps({"results": results}, ensure_ascii=False), file=stdout or sys.stdout)
    return 0


# ---- cases and checking -------------------------------------------------------------------


class CaseError(Exception):
    pass


def load_cases(cases_dir=CASES_DIR):
    """Cases sorted by id; every file must be a regular JSON file inside ``cases_dir``."""
    root = Path(cases_dir).resolve()
    cases = []
    for p in sorted(root.glob("*.json")):
        if p.is_symlink() or p.resolve().parent != root:
            raise CaseError(f"{p.name}: outside the case directory")
        c = json.loads(p.read_text(encoding="utf-8"))
        if c.get("id") != p.stem or c.get("group") not in GROUPS or c.get("basis") not in BASES:
            raise CaseError(f"{p.name}: id, group or basis invalid")
        if not c.get("source") or not isinstance(c.get("ops"), list):
            raise CaseError(f"{p.name}: source or ops missing")
        for op in c["ops"]:
            if ("expect" in op) and ("error" in op):
                raise CaseError(f"{p.name}: op has both expect and error")
        cases.append(c)
    return cases


def stdin_of(case):
    """The op list as the implementation sees it (expectations stripped)."""
    ops = [{k: v for k, v in op.items() if k not in ("expect", "error")} for op in case["ops"]]
    return json.dumps({"ops": ops}, ensure_ascii=False)


def judge(case, stdout):
    """(kind, detail) of the first problem in the implementation's stdout, or None."""
    try:
        results = json.loads(stdout)["results"]
        if not isinstance(results, list) or len(results) != len(case["ops"]):
            raise ValueError("results must be a list with one entry per op")
        for r in results:
            if not (isinstance(r, dict) and (set(r) == {"ok"} or set(r) == {"error"})):
                raise ValueError(f"result {r!r} is neither ok nor error")
    except (ValueError, KeyError, TypeError) as e:
        return "invalid-json", repr(e)
    for i, (op, got) in enumerate(zip(case["ops"], results)):
        want = {"error": op["error"]} if "error" in op else {"ok": op.get("expect")}
        if got != want:
            return "wrong-output", f"op {i} ({op['op']}): got {got!r}, expected {want!r}"
    return None


def execute(impl, case, timeout=TIMEOUT_S):
    """Run ``impl`` (argv list) on a case; (kind, detail) of the failure or None."""
    try:
        p = subprocess.run(
            impl, input=stdin_of(case), capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return "timeout", f"no answer within {timeout} s"
    except (OSError, ValueError) as e:
        return "crash", f"does not run: {e}"
    if p.returncode != 0:
        return "crash", f"exit code {p.returncode}"
    return judge(case, p.stdout)


def run(impl, cases_dir=CASES_DIR, timeout=TIMEOUT_S, runner=None):
    """Check every case; deterministic report. ``runner(case)`` replaces the subprocess."""
    cases = load_cases(cases_dir)
    failures, counts = [], {b: {"cases": 0, "passed": 0} for b in BASES}
    for c in cases:
        res = runner(c) if runner else execute(impl, c, timeout)
        counts[c["basis"]]["cases"] += 1
        if res is None:
            counts[c["basis"]]["passed"] += 1
        else:
            failures.append(
                {"id": c["id"], "group": c["group"], "basis": c["basis"], "kind": res[0],
                 "detail": res[1]}
            )  # fmt: skip
    return {"ok": not failures and bool(cases), "spec": counts["spec"],
            "assumption": counts["assumption"], "failures": failures}  # fmt: skip


def in_process_runner(store_cls):
    """Runner that drives the reference adapter in this process on ``store_cls`` (mutants)."""

    def runner(case):
        import io

        out = io.StringIO()
        try:
            adapter_main(io.StringIO(stdin_of(case)), out, store_cls)
        except Exception as e:
            return "crash", repr(e)
        return judge(case, out.getvalue())

    return runner


def covered_reasons(cases):
    """Reason codes some case expects; the suite must cover all of ``collect.REASONS``."""
    return {op["error"] for c in cases for op in c["ops"] if "error" in op}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="usn.collconf")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="check an implementation against the cases")
    r.add_argument("--impl", default=f"{sys.executable} -m usn.collconf adapter")
    r.add_argument("--cases", type=Path, default=CASES_DIR)
    r.add_argument("--timeout", type=float, default=TIMEOUT_S)
    sub.add_parser("adapter", help="reference implementation over usn.collect (stdin/stdout)")
    a = ap.parse_args(argv)
    if a.cmd == "adapter":
        return adapter_main()
    report = run(shlex.split(a.impl), a.cases, a.timeout)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
