# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Language-neutral latency calibration conformance runner; see tests/conformance/latcal/README.md.

Run `python -m usn.latconf run --impl "<command>"` or use the reference adapter
`python -m usn.latconf reference`. No files are written.
"""

import argparse
import json
import math
import shlex
import subprocess
import sys

from usn import latcal
from usn.paths import REPO_ROOT

CASES = REPO_ROOT / "tests" / "conformance" / "latcal" / "cases"
TIMEOUT = 5
TOLERANCE = 0.00001


def equal(actual, expected):
    if isinstance(expected, bool) or expected is None:
        return actual is expected
    if isinstance(expected, (int, float)):
        return (
            not isinstance(actual, bool)
            and isinstance(actual, (int, float))
            and math.isfinite(actual)
            and abs(actual - expected) <= TOLERANCE
        )
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and actual.keys() == expected.keys()
            and all(equal(actual[k], v) for k, v in expected.items())
        )
    return actual == expected


def run(command):
    failed = 0
    totals = {"spec": [0, 0], "assumption": [0, 0]}
    for path in sorted(CASES.glob("*.json")):
        case = json.loads(path.read_text(encoding="utf-8"))
        group = case["classification"]
        totals[group][0] += 1
        try:
            proc = subprocess.run(
                command,
                input=json.dumps(case["input"]),
                text=True,
                errors="replace",
                capture_output=True,
                timeout=TIMEOUT,
                check=False,
            )
            if proc.returncode:
                problem = "crash"
            else:
                try:
                    actual = json.loads(
                        proc.stdout, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x))
                    )
                except ValueError:
                    problem = "invalid JSON"
                else:
                    problem = None if equal(actual, case["expected"]) else "wrong output"
        except subprocess.TimeoutExpired:
            problem = "timeout"
        except OSError:
            problem = "crash"
        if problem:
            failed += 1
            totals[group][1] += 1
        print(f"{path.stem} [{group}]: {problem or 'pass'}")
    for group, (count, failures) in totals.items():
        print(f"{group}: {count - failures}/{count} passed")
    return int(bool(failed) or not any(count for count, _ in totals.values()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    runner = sub.add_parser("run")
    runner.add_argument("--impl", required=True)
    sub.add_parser("reference")
    args = parser.parse_args(argv)
    if args.action == "reference":
        events = json.load(sys.stdin)
        print(json.dumps(latcal.estimate(events["cues_s"], events["responses_s"]), allow_nan=False))
        return 0
    try:
        command = shlex.split(args.impl)
    except ValueError as exc:
        parser.error(str(exc))
    if not command:
        parser.error("--impl must not be empty")
    return run(command)


if __name__ == "__main__":
    sys.exit(main())
