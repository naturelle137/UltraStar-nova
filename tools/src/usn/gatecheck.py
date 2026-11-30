# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""VM-06 prototype checklist; no gate is opened and no owner is contacted.

Run ``python -m usn.gatecheck generate P2 /absolute/outside/checklist.json`` and
``python -m usn.gatecheck check /absolute/outside/checklist.json``. Generate
never overwrites a file. Edit the JSON outside the repository. Only device and
microphone models are requested; keep personal data out of notes and references.

Prototype assumptions: JSON stores applicable items by ID; result is "pass" or
"fail" for pass/fail, an integer 1..5 for rated (including rated + labels), and
"pass" or "fail" for run. Notes contain observations, including OA-15 labels.
A failed item needs a finding with severity; a CEO decision reference in
accepted_deviation records an already accepted failure, not an approval by this
tool. Optional items never block. Missing or malformed required items block.
The check reports mechanical completeness only, not release approval or ML-E6.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from usn.paths import REPO_ROOT, _forbidden

METRICS = REPO_ROOT / "docs/strategy/metrics.md"
GATES = ("P2", "P4", "P5", "P6")
HEADER = ["ID", "Item", "Type", "Covers", *GATES]


def read_items(path=METRICS):
    text = path.read_text(encoding="utf-8")
    section = text.split("## 8. Owner acceptance checklist (RC-NUC, ML-E6)\n")
    if len(section) != 2 or "\n## 9. " not in section[1]:
        raise ValueError("metrics section 8 layout changed")
    lines = section[1].split("\n## 9. ", 1)[0].splitlines()
    rows = [line for line in lines if line.startswith("|")]

    def cells(line):
        return [cell.strip() for cell in line.strip().strip("|").split("|")]

    if (
        len(rows) < 3
        or cells(rows[0]) != HEADER
        or not re.fullmatch(r"\|(?:\s*-+\s*\|){8}", rows[1])
    ):
        raise ValueError("metrics checklist table header changed")
    items = {}
    for row in rows[2:]:
        fields = cells(row)
        if (
            len(fields) != 8
            or not re.fullmatch(r"OA-\d{2}", fields[0])
            or fields[0] in items
            or not fields[1]
            or not fields[3]
            or fields[2] not in {"pass/fail", "rated", "rated + labels", "run"}
            or any(mark not in {"", "●", "○"} for mark in fields[4:])
        ):
            raise ValueError("metrics checklist table row changed")
        items[fields[0]] = dict(zip(HEADER[1:], fields[1:], strict=True))
    if not items or not any(item[g] == "●" for item in items.values() for g in GATES):
        raise ValueError("metrics checklist has no required items")
    return items


def generate(gate, items):
    return {
        "gate": gate,
        "device_model": "",
        "microphone_model": "",
        "items": {
            ident: {
                "item": item["Item"],
                "type": item["Type"],
                "requirement": item[gate],
                "result": None,
                "notes": "",
                "finding": "",
                "severity": "",
                "accepted_deviation": "",
            }
            for ident, item in items.items()
            if item[gate]
        },
    }


def check(data, items):
    if not isinstance(data, dict) or set(data) != {
        "gate",
        "device_model",
        "microphone_model",
        "items",
    }:
        raise ValueError("invalid checklist fields")
    gate = data["gate"]
    if gate not in GATES or not isinstance(data["items"], dict):
        raise ValueError("invalid gate or items")
    if any(not isinstance(data[k], str) for k in ("device_model", "microphone_model")):
        raise ValueError("invalid device or microphone model")
    expected = {ident for ident, item in items.items() if item[gate]}
    if data["items"].keys() - expected:
        raise ValueError("unknown or inapplicable item")
    report = {"passed": [], "failed": [], "missing": [], "deviating": []}
    blocking = []
    for ident in sorted(expected):
        item = items[ident]
        entry = data["items"].get(ident)
        category = "missing"
        if (
            isinstance(entry, dict)
            and set(entry)
            == {
                "item",
                "type",
                "requirement",
                "result",
                "notes",
                "finding",
                "severity",
                "accepted_deviation",
            }
            and entry["item"] == item["Item"]
            and entry["type"] == item["Type"]
            and entry["requirement"] == item[gate]
            and all(
                isinstance(entry[k], str)
                for k in ("notes", "finding", "severity", "accepted_deviation")
            )
        ):
            result = entry["result"]
            rated = item["Type"].startswith("rated")
            valid = (
                (type(result) is int and 1 <= result <= 5)
                if rated
                else (isinstance(result, str) and result in {"pass", "fail"})
            )
            if valid:
                passed = result >= 3 if rated else result == "pass"
                if passed and not entry["accepted_deviation"].strip():
                    category = "passed"
                elif not passed and entry["finding"].strip() and entry["severity"].strip():
                    category = "deviating" if entry["accepted_deviation"].strip() else "failed"
        report[category].append(ident)
        if item[gate] == "●" and category in {"failed", "missing"}:
            blocking.append(ident)
    return {**report, "blocking": blocking, "complete": not blocking}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate")
    gen.add_argument("gate", choices=GATES)
    gen.add_argument("path", type=Path)
    chk = sub.add_parser("check")
    chk.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        items = read_items()
        if args.command == "generate":
            path = args.path.expanduser()
            if not path.is_absolute() or _forbidden(path.resolve()):
                raise ValueError(
                    "output must be an absolute path outside the repository and worktrees"
                )
            with path.open("x", encoding="utf-8") as out:
                json.dump(generate(args.gate, items), out, indent=2, ensure_ascii=False)
                out.write("\n")
            return 0
        data = json.loads(args.path.read_text(encoding="utf-8"))
        report = check(data, items)
        print(json.dumps(report, indent=2))
        return 0 if report["complete"] else 1
    except (OSError, ValueError, TypeError) as exc:
        print(f"gatecheck: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
