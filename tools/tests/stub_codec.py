# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Stub implementing the usn-conformance codec CLI contract by replaying a case's expectation.

usage: stub_codec.py [--mode ok|fatal|garbage|crash] parse <input.txt>
"""

import json
import sys
from pathlib import Path

CASES = Path(__file__).resolve().parents[2] / "tests" / "conformance" / "codec" / "cases"


def main() -> int:
    args = sys.argv[1:]
    mode = "ok"
    if args[0] == "--mode":
        mode, args = args[1], args[2:]
    case = Path(args[1]).parent
    if mode == "garbage":
        print("not json")
        return 0
    if mode == "crash":
        return 3
    if mode == "fatal":
        print(json.dumps({"status": "fatal", "reasons": [], "model": None}))
        return 1
    reasons_file = case / "expected-reasons.json"
    if reasons_file.exists():
        want = json.loads(reasons_file.read_text())
        model = None
        if want["status"] == "warning":
            model = json.loads((CASES / "version-modern" / "expected.json").read_text())
        out = {"status": want["status"], "reasons": [{"code": c} for c in want["reasons"]]}
        out["model"] = model
    else:
        out = {
            "status": "ok",
            "reasons": [],
            "model": json.loads((case / "expected.json").read_text()),
        }
    print(json.dumps(out))
    return 1 if out["status"] == "fatal" else 0


if __name__ == "__main__":
    sys.exit(main())
