# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Song-model conformance runner (DR-IF01, DR-TV02).

Prototype assumptions: JSON response is {valid: bool, invariants: [id, ...]};
individual invariant checks are attempted even when the schema fails, and checks
that cannot run on an incomplete model are omitted. Invariant IDs are unordered.
A command processes one JSON model per invocation; messages are not compared.
"""

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

from usn import songmodel
from usn.paths import REPO_ROOT

CASES = REPO_ROOT / "tests/conformance/song-model-cases/cases.json"


def reference(model):
    errors = songmodel.validate_schema(model)
    failures = []
    for name, check in songmodel.INVARIANTS.items():
        try:
            if not check(model):
                failures.append(name)
        except (KeyError, TypeError, IndexError):
            pass
    return {"valid": not errors and not failures, "invariants": failures}


def run(impl, cases=CASES, timeout=5):
    failures = {}
    entries = json.loads(Path(cases).read_text(encoding="utf-8"))
    for case in entries:
        try:
            proc = subprocess.run(impl, input=json.dumps(case["model"], ensure_ascii=False).encode(),
                                  capture_output=True, timeout=timeout)  # fmt: skip
            if proc.returncode:
                failures[case["id"]] = "crash"
                continue
            try:
                actual = json.loads(proc.stdout.decode("utf-8"))
                if (not isinstance(actual, dict) or type(actual.get("valid")) is not bool
                    or not isinstance(actual.get("invariants"), list)
                    or not all(isinstance(x, str) for x in actual["invariants"])):  # fmt: skip
                    raise ValueError
            except (ValueError, TypeError):  # UnicodeDecodeError is a ValueError
                failures[case["id"]] = "malformed output"
                continue
            expected = case["expected"]
            if (actual["valid"] != expected["valid"] or
                sorted(actual["invariants"]) != sorted(expected["invariants"])):  # fmt: skip
                failures[case["id"]] = "wrong result"
        except subprocess.TimeoutExpired:
            failures[case["id"]] = "timeout"
        except OSError:
            failures[case["id"]] = "crash"
    return {"ok": bool(entries) and not failures, "failures": failures, "cases": len(entries)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    runner = sub.add_parser("run")
    runner.add_argument("--impl", required=True)
    sub.add_parser("reference")
    args = parser.parse_args(argv)
    if args.command == "reference":
        print(json.dumps(reference(json.load(sys.stdin)), ensure_ascii=False))
        return 0
    report = run(shlex.split(args.impl))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
