# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Assembly conformance: `run --impl COMMAND` or `reference` (see suite README).

Each invocation exchanges one strands object and one verdict as JSON on stdin/stdout.
The runner compares exact models, UTF-8 export strings and reason-code sets.
"""

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

from usn import assemble
from usn.paths import REPO_ROOT

CASES = REPO_ROOT / "tests/conformance/assembly/cases.json"
TIMEOUT = 5


def reference(data):
    result = assemble.assemble(data)
    txt = assemble.export(result)
    return {"model": result.model, "txt": txt.decode("utf-8") if txt is not None else None,
            "reasons": sorted({r.code for r in result.reasons})}  # fmt: skip


def run(impl, cases=CASES, timeout=TIMEOUT):
    failures = {}
    counts = {"spec": 0, "assumption": 0}
    for case in json.loads(Path(cases).read_text(encoding="utf-8")):
        name, category, expected = case["id"], case["category"], case["expected"]
        counts[category] += 1
        try:
            proc = subprocess.run(impl, input=json.dumps(case["input"], ensure_ascii=False),
                                  capture_output=True, text=True, timeout=timeout)  # fmt: skip
            if proc.returncode:
                failures[name] = "crash"
                continue
            try:
                actual = json.loads(proc.stdout)
            except ValueError:
                failures[name] = "invalid JSON"
                continue
            if actual != expected:
                failures[name] = "wrong output"
        except subprocess.TimeoutExpired:
            failures[name] = "timeout"
        except OSError:
            failures[name] = "crash"
    return {"ok": not failures and sum(counts.values()) > 0, "cases": counts,
            "failures": failures}  # fmt: skip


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
