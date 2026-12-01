# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Language-neutral conformance suite runner for the product event log and TL-K2 (DR-IF10 (a),
DR-AP09, TL-K2 of metrics.md, DR-TV03, ADR-0020). Tooling only: no maturity credit, no
product-stack choice (DR-AD01), no corpus, no media, no measured run.

``usn.eventlog`` reads and validates logs in Python. This suite checks any implementation over
stdin/stdout JSON; cases are committed text in ``tests/conformance/eventlog-cases/cases/``
(contract and case format: that directory's README.md).

  python -m usn.eventconf run --impl "<command>" [--cases DIR] [--timeout S]
  python -m usn.eventconf reference            reference adapter over usn.eventlog (stdin -> stdout)

The runner starts ``<command>`` once per case, writes one request object
(``{"op": "validate"|"tl_k2", "log": TEXT}`` or ``{"op": "aggregate", "sessions": [...]}``) to
stdin and expects one JSON object on stdout. Nothing is written to disk: no files, no
``USN_WORK_DIR`` use. Case failures are distinct: ``crash`` (exit code != 0 or command not
startable), ``timeout``, ``malformed-output`` (stdout is no JSON object, or lacks the keys the op
requires), ``wrong-result`` (a value differs from the expectation). Exit code 0 only if every
case passes, else 1. The report is deterministic (cases by id, no paths or timings); cases of
kind ``assumption`` (they rest on the prototype assumptions below, not on a spec text) are
reported separately from kind ``spec`` cases. A test fails when an event kind of the schema or a
rule of its ``x-usn-rules`` has no accepting or no rejecting case.

Prototype assumptions of this suite (open points of the specs, not decisions, not product
requirements; E-1..E-8 of ``usn.eventlog`` apply as well):
  C-1  A validation verdict is ``valid`` plus the 1-based numbers of the offending lines; a
       truncated last line is reported at its own number. Cases with one violation only.
  C-2  An empty log is invalid; the line number is not checked.
  C-3  TL-K2 is computed only for valid logs; an invalid log answers ``{"valid": false}``.
  C-4  An undefined session value (no t_play, no line 1, abort) is ``null`` in both TL-K2 and
       TL-K2.raw, stays in ``n_sessions``, not in ``n_defined``, median or p90. Reasons
       ``RC-EL-NO-T-PLAY`` / ``RC-EL-NO-LINE1`` are checked in two cases only.
  C-5  Median of an even count is the mean of the two middle values; p90 is the nearest-rank
       value, rank ceil(0.9 n), for n >= 20; fewer than 20 samples give the maximum (KPI-G09).
  C-6  Songs and repetitions form one pool of samples; values in seconds are ms / 1000, compared
       with an absolute tolerance of 1e-9.
  C-7  Log text is passed as a JSON string; invalid UTF-8 and CRLF line ends are not cased.

Expected values are hand-derived from the named ``source`` of each case, never copied from
reference output. The adapter is a thin translation onto ``usn.eventlog``, which is reused
unchanged. Standard library only.
"""

import argparse
import json
import re
import shlex
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from usn import eventlog
from usn.paths import REPO_ROOT

CASES_DIR = REPO_ROOT / "tests" / "conformance" / "eventlog-cases" / "cases"
TIMEOUT_S = 30
KINDS = ("spec", "assumption")
OPS = ("validate", "tl_k2", "aggregate")
FLOAT_TOL = 1e-9

Execute = Callable[[str], tuple[int, str]]  # stdin text -> (exit code, stdout text)


# ---- reference adapter ----


def respond(request: dict) -> dict:
    """Answer one request with ``usn.eventlog``."""
    op = request["op"]
    if op == "aggregate":
        return eventlog.aggregate(request["sessions"])
    events, errors = eventlog.read(request["log"])
    if op == "validate":
        lines = sorted({int(m[1]) for e in errors if (m := re.match(r"line (\d+):", e))})
        return {"valid": not errors, "lines": lines}
    if errors:
        return {"valid": False}
    results = [eventlog.tl_k2(s) for s in eventlog.sessions(events)]
    return {"valid": True, "sessions": results, **eventlog.aggregate(results)}


def reference_main(stdin, stdout) -> int:
    stdout.write(json.dumps(respond(json.loads(stdin.read()))))
    return 0


# ---- cases ----


def case_log(case: dict) -> str:
    """Log text of a case: one compact JSON line per object (strings are raw lines)."""
    rows = [
        x if isinstance(x, str) else json.dumps(x, separators=(",", ":")) for x in case["lines"]
    ]
    text = "\n".join(rows)
    return text + "\n" if rows and case.get("final_newline", True) else text


def request(case: dict) -> dict:
    if case["op"] == "aggregate":
        return {"op": "aggregate", **case["input"]}
    return {"op": case["op"], "log": case_log(case)}


def load_cases(cases_dir=CASES_DIR) -> list[dict]:
    cases = []
    for p in sorted(Path(cases_dir).glob("*.json")):
        c = json.loads(p.read_text(encoding="utf-8"))
        cid = p.stem
        if c.get("id") != cid:
            raise ValueError(f"{p.name}: id must equal the file name")
        if c.get("kind") not in KINDS or c.get("op") not in OPS:
            raise ValueError(f"{cid}: kind must be one of {KINDS}, op one of {OPS}")
        for key in ("group", "source", "title"):
            if not isinstance(c.get(key), str) or not c[key]:
                raise ValueError(f"{cid}: missing {key}")
        if not isinstance(c.get("covers"), list) or not c["covers"]:
            raise ValueError(f"{cid}: covers must be a non-empty list")
        if not isinstance(c.get("expect"), dict):
            raise ValueError(f"{cid}: expect must be an object")
        want = "input" if c["op"] == "aggregate" else "lines"
        if not isinstance(c.get(want), dict if want == "input" else list):
            raise ValueError(f"{cid}: {c['op']} needs {want}")
        cases.append(c)
    if not cases:
        raise ValueError(f"no cases in {cases_dir}")
    return cases


def schema_targets() -> tuple[set[str], set[str]]:
    """(event kinds, rule ids) every suite must cover with an accepting/rejecting case."""
    schema = eventlog.load_schema()
    return set(schema["$defs"]), {r.split(":")[0] for r in schema["x-usn-rules"]}


def uncovered(cases: list[dict]) -> list[str]:
    """Kinds without an accepting or rejecting validate case, rules without a rejecting one,
    TL-K2 / TL-K2.raw / aggregation without a case."""
    kinds, rules = schema_targets()
    ok = [c for c in cases if c["op"] == "validate" and c["expect"].get("valid") is True]
    bad = [c for c in cases if c["op"] == "validate" and c["expect"].get("valid") is False]
    has = lambda group, name: any(name in c["covers"] for c in group)  # noqa: E731
    out = [f"kind {k}: no accepting case" for k in sorted(kinds) if not has(ok, k)]
    out += [f"kind {k}: no rejecting case" for k in sorted(kinds) if not has(bad, k)]
    out += [f"rule {r}: no rejecting case" for r in sorted(rules) if not has(bad, r)]
    out += [f"{n}: no case" for n in ("TL-K2", "TL-K2.raw", "aggregate") if not has(cases, n)]
    return out


# ---- running ----


def _num(x) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool)


def _matches(want, got) -> bool:
    if isinstance(want, dict):
        return isinstance(got, dict) and all(
            k in got and _matches(v, got[k]) for k, v in want.items()
        )
    if isinstance(want, list):
        return isinstance(got, list) and len(want) == len(got) and all(map(_matches, want, got))
    if _num(want):
        return _num(got) and abs(want - got) <= FLOAT_TOL
    return type(want) is type(got) and want == got


def _shape_error(op: str, out) -> str | None:
    """Why ``out`` lacks the shape the op requires (None if well-formed)."""
    if not isinstance(out, dict):
        return "stdout is not a JSON object"
    need = {
        "validate": {"valid": bool, "lines": list},
        "tl_k2": {"valid": bool},
        "aggregate": {"n_sessions": int, "n_defined": int},
    }[op]
    if op == "tl_k2" and out.get("valid") is True:
        need = {**need, "sessions": list}
    for key, typ in need.items():
        if not isinstance(out.get(key), typ) or (typ is int and isinstance(out[key], bool)):
            return f"{key} missing or not {typ.__name__}"
    return None


def run_case(case: dict, execute: Execute):
    """None if the case passes, else ``(failure kind, detail)``."""
    try:
        code, out = execute(json.dumps(request(case)))
    except UnicodeDecodeError:
        return "malformed-output", "stdout is not UTF-8"
    except subprocess.TimeoutExpired:
        return "timeout", "no answer in time"
    except OSError as e:
        return "crash", f"cannot start: {e.strerror}"
    if code != 0:
        return "crash", f"exit code {code}"
    try:
        doc = json.loads(out)
    except ValueError:
        return "malformed-output", "stdout is not JSON"
    if (bad := _shape_error(case["op"], doc)) is not None:
        return "malformed-output", bad
    for key, want in case["expect"].items():
        if key not in doc or not _matches(want, doc[key]):
            return "wrong-result", f"{key}: expected {json.dumps(want)}"
    return None


def run_suite(execute: Execute, cases_dir=CASES_DIR) -> dict:
    report = {k: {"total": 0, "passed": 0} for k in KINDS}
    failures = []
    for case in load_cases(cases_dir):
        stat = report[case["kind"]]
        stat["total"] += 1
        bad = run_case(case, execute)
        if bad is None:
            stat["passed"] += 1
        else:
            failures.append(
                {"id": case["id"], "kind": case["kind"], "failure": bad[0], "detail": bad[1]}
            )
    return {"ok": not failures, **report, "failures": failures}


def command_execute(impl: list[str], timeout=TIMEOUT_S) -> Execute:
    def execute(stdin):
        p = subprocess.run(impl, input=stdin.encode("utf-8"), capture_output=True, timeout=timeout)
        return p.returncode, p.stdout.decode("utf-8") if p.returncode == 0 else ""

    return execute


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="usn.eventconf", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="check an implementation against the cases")
    r.add_argument("--impl", required=True, help="command implementing the stdin/stdout contract")
    r.add_argument("--cases", type=Path, default=CASES_DIR)
    r.add_argument("--timeout", type=float, default=TIMEOUT_S, help="seconds per case")
    sub.add_parser("reference", help="reference adapter over usn.eventlog")
    args = ap.parse_args(argv)
    if args.cmd == "reference":
        return reference_main(sys.stdin, sys.stdout)
    report = run_suite(command_execute(shlex.split(args.impl), args.timeout), args.cases)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
