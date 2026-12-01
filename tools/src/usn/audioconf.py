# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Language-neutral conformance suite for the audio engine contract (DR-IF06, DR-TV03).

Cases: tests/conformance/audio-trace/cases/<id>/{trace.jsonl, expect.json}; README there. The
implementation under test is a trace validator (same trace format as `usn.audiocontract`):

    python -m usn.audioconf run --impl "<command>" [--cases DIR] [--timeout S]
    python -m usn.audioconf reference        # adapter over usn.audiocontract (stdin -> stdout)

The command gets the trace text on stdin once per case (UTF-8, no arguments added) and prints one
JSON object on stdout: {"valid": bool, "violations": [{"line": int, "rule": group}, ...]}, where
`rule` is one of RULES. Verdict and the set of (line, rule) pairs must equal expect.json. A case
fails with exactly one kind: `crash` (start error or nonzero exit), `timeout`, `invalid-json`
(stdout is no JSON), `wrong-output` (JSON of the wrong shape or content). Exit 0 all cases
pass, 1 any case fails, 2 unusable arguments or case directory. Output is deterministic JSON
(sorted cases, no clock); cases tagged `assumption` are counted apart from `spec` cases.

expect.json is hand-derived: `source` names the spec text (DR-IF06 in
docs/development/development-roadmap.md) or the audiocontract docstring assumption it follows;
expected values are never read from the reference. `spec` = follows from DR-IF06 alone;
`assumption` = rests on a prototype choice of usn.audiocontract (not a product requirement).

A trace cannot prove (README repeats this): real-time callbacks avoid disk, locks and inference;
real clock provenance; events the engine never logged; audio content (no samples exist in a
trace); that a product honours the timing it reports. A pass shows the validator agrees with the
hand-derived verdicts, not that an engine is correct.

Prototype assumptions (choices the specs leave open): the rule grouping below and the
single-line violation location; line-level comparison compares sets, so message wording and
duplicates are free. Tooling only; no product-stack choice (DR-AD01).
"""

import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

from usn import audiocontract
from usn.paths import REPO_ROOT

CASES_DIR = REPO_ROOT / "tests" / "conformance" / "audio-trace" / "cases"
TIMEOUT_S = 30
RULES = ("format", "clock", "pause-resume", "discontinuity", "xrun", "offset")
KINDS = ("spec", "assumption")
_RULE_BY_TEXT = (  # first match wins; anything else is a format violation
    ("clock running backwards", "clock"),
    ("second clock drifting", "clock"),
    ("invalid pause/resume event", "pause-resume"),
    ("unlogged discontinuity", "discontinuity"),
    ("xrun counter/event mismatch", "xrun"),
    ("compensation offset", "offset"),
)
_LINE = re.compile(r"line (\d+): (.*)")


def classify(message: str) -> dict:
    """Map one `usn.audiocontract` message to {"line", "rule"}."""
    m = _LINE.fullmatch(message)
    line, text = int(m[1]), m[2]
    rule = next((r for t, r in _RULE_BY_TEXT if t in text), "format")
    return {"line": line, "rule": rule}


def reference(text: str) -> dict:
    """Reference adapter: the verdict of usn.audiocontract in the suite's output shape."""
    found = sorted(
        {(v["line"], v["rule"]) for v in map(classify, audiocontract.validate(text))},
    )
    return {"valid": not found, "violations": [{"line": n, "rule": r} for n, r in found]}


def _pairs(output) -> set[tuple[int, str]] | None:
    if not isinstance(output, dict) or type(output.get("valid")) is not bool:
        return None
    rows = output.get("violations")
    if not isinstance(rows, list):
        return None
    pairs = set()
    for row in rows:
        if not isinstance(row, dict) or type(row.get("line")) is not int:
            return None
        if row.get("rule") not in RULES:
            return None
        pairs.add((row["line"], row["rule"]))
    return pairs


def _failure(kind: str, detail: str) -> dict:
    return {"kind": kind, "detail": detail}


def check_case(impl: list[str], case: dict, timeout: float) -> dict | None:
    """Run the implementation on one case; None when it passes, else a typed failure."""
    try:
        p = subprocess.run(
            impl,
            input=case["trace"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return _failure("timeout", f"no answer within {timeout:g} s")
    except (OSError, ValueError) as e:
        return _failure("crash", f"cannot run: {e}")
    if p.returncode != 0:
        return _failure("crash", f"exit code {p.returncode}")
    try:
        output = json.loads(p.stdout)
    except (ValueError, UnicodeError):
        return _failure("invalid-json", "stdout is not one JSON document")
    got = _pairs(output)
    if got is None:
        return _failure("wrong-output", "not {valid: bool, violations: [{line, rule}]}")
    want = {(v["line"], v["rule"]) for v in case["expect"]["violations"]}
    if output["valid"] != case["expect"]["valid"] or got != want:
        return _failure(
            "wrong-output",
            f"valid={output['valid']} violations={sorted(got)}; "
            f"expected valid={case['expect']['valid']} violations={sorted(want)}",
        )
    return None


def load_cases(cases_dir: Path) -> dict[str, dict]:
    """Read every case; all files must resolve inside `cases_dir` (ValueError otherwise)."""
    root = cases_dir.resolve()
    cases = {}
    for d in sorted(root.iterdir()):
        if not d.is_dir():
            continue
        files = {}
        for name in ("trace.jsonl", "expect.json"):
            f = (d / name).resolve()
            if not f.is_relative_to(root) or not f.is_file():
                raise ValueError(f"{d.name}/{name}: missing or outside the case directory")
            files[name] = f
        # newline="" keeps a missing final newline and any CR byte as committed
        with files["trace.jsonl"].open(encoding="utf-8", newline="") as fh:
            trace = fh.read()
        expect = json.loads(files["expect.json"].read_text(encoding="utf-8"))
        ok = (
            expect.get("kind") in KINDS
            and isinstance(expect.get("source"), str)
            and expect["source"]
            and isinstance(expect.get("valid"), bool)
            and _pairs(
                {"valid": expect["valid"], "violations": expect.get("violations")},
            )
            is not None
            and expect["valid"] == (not expect["violations"])
        )
        if not ok:
            raise ValueError(f"{d.name}/expect.json: invalid")
        cases[d.name] = {"trace": trace, "expect": expect}
    if not cases:
        raise ValueError("no cases")
    return cases


def run(impl: list[str], cases_dir: Path = CASES_DIR, timeout: float = TIMEOUT_S) -> dict:
    cases = load_cases(cases_dir)
    failures = {}
    groups = {k: {"cases": 0, "failed": 0} for k in KINDS}
    for cid, case in cases.items():
        group = groups[case["expect"]["kind"]]
        group["cases"] += 1
        if (failure := check_case(impl, case, timeout)) is not None:
            group["failed"] += 1
            failures[cid] = {"source_kind": case["expect"]["kind"], **failure}
    return {
        "ok": not failures,
        "cases": len(cases),
        "spec": groups["spec"],
        "assumption": groups["assumption"],
        "failures": failures,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn.audioconf", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="check an implementation over stdin/stdout JSON")
    r.add_argument("--impl", required=True, help="command; trace on stdin, JSON on stdout")
    r.add_argument("--cases", type=Path, default=CASES_DIR)
    r.add_argument("--timeout", type=float, default=TIMEOUT_S)
    sub.add_parser("reference", help="reference adapter over usn.audiocontract")
    args = ap.parse_args(argv)
    if args.cmd == "reference":
        with open(sys.stdin.fileno(), encoding="utf-8", newline="", closefd=False) as fh:
            print(json.dumps(reference(fh.read()), sort_keys=True))
        return 0
    try:
        impl = shlex.split(args.impl)
        if not impl or not args.timeout > 0:
            raise ValueError("empty --impl or non-positive --timeout")
        report = run(impl, args.cases, args.timeout)
    except (OSError, ValueError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
