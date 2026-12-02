# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Language-neutral conformance suite runner for the live pitch frame stream (DR-IF07, DR-TV03,
TL-K4.S, ML-C2, ADR-0020). Tooling only: no maturity credit, no product-stack choice (DR-AD01),
no pitch method (DR-AD02), no corpus, no media, no measured run.

``usn.frames`` validates streams in Python. This suite checks any implementation of the stream
rules over stdin/stdout JSON; cases are committed text in ``tests/conformance/frames-cases/cases/``
(contract and case format: that directory's README.md). The schema and example stay in
``tests/conformance/frames/``.

  python -m usn.frameconf run --impl "<command>" [--cases DIR] [--timeout S]
  python -m usn.frameconf reference            reference adapter over usn.frames (stdin/stdout)

``run --impl CMD`` starts ``CMD`` once per case with ``{"op", "input"}`` on stdin and expects one
JSON object on stdout (ops ``validate`` and ``to-track``, see the README). ``reference`` is the
adapter for ``usn.frames``; ``run --impl "python -m usn.frameconf reference"`` checks it.

Findings are distinct per case: ``crash`` (exit code != 0 or command not startable), ``timeout``,
``malformed-output`` (stdout is not JSON or not the result shape of the op), ``wrong-result``
(well-formed but different from the expectation). Exit code 0 only if every case passes, else 1.
The report is deterministic (cases by id, no paths or timings); ``spec`` cases (a schema rule) and
``assumption`` cases (a prototype assumption P-1..P-6 of ``usn.frames``) are counted separately.

Prototype assumptions of this suite (choices the specs leave open, not product requirements):
  S-1 Only the rules of ``usn.frames`` P-1..P-6 are pinned; the tolerance (1 ms) and the dropped
      frame limit (1.5 periods) are those of P-2, probed at 0.9/1.1 ms and 29.9/30.1 ms.
  S-2 A violation is identified by its RC-FR code; the order of reasons and the detail text are
      free. A dropped frame also leaves the grid, so a drop case expects RC-FR-DROPPED and
      RC-FR-JITTER together.
  S-3 The WAV duration is an optional input of ``validate`` (RC-FR-COUNT needs it); without it the
      count is not checked.
  S-4 ``to-track`` on an invalid stream returns the code of its first reason; cases pinning this
      use streams with one violation only.
  S-5 Numbers are compared by value (1 equals 1.0), booleans and null by type.

Reason codes decided from a stream alone are covered by cases (a test fails on an uncovered
code). ``RUNNER_CODES`` are left to the replay runner (``usn.frames run``) because they describe
the behaviour of a command, not the content of a stream. Expected values are derived by hand from
the named ``source`` of each case, never copied from the output of ``usn.frames``; ``usn.frames``
is reused unchanged. Standard library only.
"""

import argparse
import json
import re
import shlex
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from usn import frames
from usn.paths import REPO_ROOT

CASES_DIR = REPO_ROOT / "tests" / "conformance" / "frames-cases" / "cases"
TIMEOUT_S = 30
KINDS = ("spec", "assumption")
OPS = ("validate", "to-track")
RUNNER_CODES = {
    "RC-FR-CRASH": "exit status or start failure of the pitch command, not stream content",
    "RC-FR-TIMEOUT": "run time of the pitch command, not stream content",
    "RC-FR-OUTPUT": "stdout of the pitch command is not JSON, not stream content",
    "RC-FR-NONDETERMINISTIC": "needs two runs of the same command on the same WAV",
}

Execute = Callable[[str], tuple[int, str]]  # stdin -> (exit code, stdout)


def all_codes() -> set[str]:
    """Every RC-FR code ``usn.frames`` documents."""
    return set(re.findall(r"RC-FR-[A-Z0-9-]+?(?=[,.\s])", frames.__doc__ or ""))


# ---- reference adapter ----


def reference_op(doc: dict) -> dict:
    stream = doc["input"]["stream"]
    if doc["op"] == "validate":
        reasons = frames.validate(stream, doc["input"].get("wav_duration_s"))
        return {"reasons": reasons}
    try:
        return {"track": frames.to_track(stream)}
    except ValueError as e:
        return {"error": str(e).rsplit(": ", 1)[-1]}


def adapter_main(stdin, stdout) -> int:
    stdout.write(json.dumps(reference_op(json.loads(stdin.read()))))
    return 0


# ---- cases ----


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
        if not isinstance(c.get("input"), dict) or "stream" not in c["input"]:
            raise ValueError(f"{cid}: input needs a stream")
        exp = c.get("expect")
        if c["op"] == "validate":
            ok = isinstance(exp, dict) and set(exp) == {"codes"} and isinstance(exp["codes"], list)
        else:
            ok = isinstance(exp, dict) and set(exp) in ({"track"}, {"error"})
        if not ok:
            raise ValueError(f"{cid}: bad expect for op {c['op']}")
        cases.append(c)
    if not cases:
        raise ValueError(f"no cases in {cases_dir}")
    return cases


def covered_codes(cases) -> set[str]:
    codes: set[str] = set()
    for c in cases:
        if c["op"] == "validate":
            codes.update(c["expect"]["codes"])
        elif "error" in c["expect"]:
            codes.add(c["expect"]["error"])
    return codes


def _same(want, got) -> bool:
    if isinstance(want, dict):
        return (
            isinstance(got, dict)
            and set(want) == set(got)
            and all(_same(v, got[k]) for k, v in want.items())
        )
    if isinstance(want, list):
        return isinstance(got, list) and len(want) == len(got) and all(map(_same, want, got))
    if isinstance(want, bool) or want is None or isinstance(want, str):
        return type(want) is type(got) and want == got
    return isinstance(got, int | float) and not isinstance(got, bool) and want == got


def _result(case, doc):
    """Normalised result of the op from stdout, or raise ValueError when malformed."""
    if not isinstance(doc, dict):
        raise ValueError("not an object")
    if case["op"] == "validate":
        reasons = doc.get("reasons")
        if not isinstance(reasons, list) or not all(
            isinstance(r, dict) and isinstance(r.get("code"), str) for r in reasons
        ):
            raise ValueError("reasons must be a list of objects with a code")
        return {"codes": sorted({r["code"] for r in reasons})}
    if isinstance(doc.get("track"), dict):
        return {"track": doc["track"]}
    if isinstance(doc.get("error"), str):
        return {"error": doc["error"]}
    raise ValueError("neither track nor error")


def run_case(case, execute: Execute):
    """None if the case passes, else ``(finding, detail)``."""
    try:
        code, out = execute(json.dumps({"op": case["op"], "input": case["input"]}))
    except subprocess.TimeoutExpired:
        return "timeout", "no answer in time"
    except OSError as e:
        return "crash", f"cannot start: {e.strerror}"
    if code != 0:
        return "crash", f"exit code {code}"
    try:
        got = _result(case, json.loads(out))
    except ValueError as e:
        return "malformed-output", str(e)
    if not _same(case["expect"], got):
        return "wrong-result", f"expected {json.dumps(case['expect'])[:200]}"
    return None


def run_suite(execute: Execute, cases_dir=CASES_DIR) -> dict:
    report = {k: {"total": 0, "passed": 0} for k in KINDS}
    failures = []
    cases = load_cases(cases_dir)
    for case in cases:
        stat = report[case["kind"]]
        stat["total"] += 1
        bad = run_case(case, execute)
        if bad is None:
            stat["passed"] += 1
        else:
            failures.append(
                {"id": case["id"], "kind": case["kind"], "finding": bad[0], "detail": bad[1]}
            )
    return {
        "ok": not failures,
        **report,
        "uncovered_codes": sorted(all_codes() - RUNNER_CODES.keys() - covered_codes(cases)),
        "runner_codes": sorted(RUNNER_CODES),
        "failures": failures,
    }


def command_execute(impl, timeout=TIMEOUT_S) -> Execute:
    def execute(stdin):
        p = subprocess.run(impl, input=stdin, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout

    return execute


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="usn.frameconf", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="check an implementation against the cases")
    r.add_argument("--impl", required=True, help="command reading JSON on stdin, writing JSON")
    r.add_argument("--cases", type=Path, default=CASES_DIR)
    r.add_argument("--timeout", type=float, default=TIMEOUT_S, help="seconds per case")
    sub.add_parser("reference", help="reference adapter over usn.frames")
    args = ap.parse_args(argv)
    if args.cmd == "reference":
        return adapter_main(sys.stdin, sys.stdout)
    report = run_suite(command_execute(shlex.split(args.impl), args.timeout), args.cases)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] and not report["uncovered_codes"] else 1


if __name__ == "__main__":
    sys.exit(main())
