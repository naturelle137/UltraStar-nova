# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Language-neutral i18n conformance (ML-C22, DR-IF15, KPI-09).

Prototype assumptions, not product requirements: de/en use two fractional digits,
round half up, group thousands by three, and use comma/point separators in de,
point/comma in en. Percent takes a fraction and has a space before % in de;
duration is nonnegative whole seconds as mm:ss; dates are DD.MM.YYYY and
MM/DD/YYYY. Singular is count 1. Lookup uses {name} placeholders, exact argument
sets, and the codes ok, fallback, missing-id, missing-placeholder and
surplus-placeholder (missing takes precedence). Unsupported locales are outside
this fixture. The synthetic catalogue is passed in each request. No product stack
choice or maturity credit is implied.

Run `python -m usn.i18nconf run --impl "CMD"` or use `reference` as CMD.
The protocol and hand-derived fixtures are in tests/conformance/i18n-format/.
"""

import argparse
import json
import shlex
import string
import subprocess
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from usn import reasontext
from usn.paths import REPO_ROOT

CASES = REPO_ROOT / "tests/conformance/i18n-format/cases.json"


def reference(request):
    """Evaluate one synthetic request without consulting the process locale."""
    op, loc = request["op"], request["locale"]
    if op in ("decimal", "percent"):
        value = Decimal(str(request["value"])) * (100 if op == "percent" else 1)
        value = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        result = f"{value:,.2f}"
        if loc == "de":
            result = result.translate(str.maketrans(",.", ".,"))
        if op == "percent":
            result += " %" if loc == "de" else "%"
    elif op == "duration":
        minutes, seconds = divmod(request["value"], 60)
        result = f"{minutes:02d}:{seconds:02d}"
    elif op == "date":
        day = date.fromisoformat(request["value"])
        result = (
            f"{day.day:02d}.{day.month:02d}.{day.year:04d}"
            if loc == "de"
            else f"{day.month:02d}/{day.day:02d}/{day.year:04d}"
        )
    else:
        cats, ident = request["catalogues"], request["id"]
        de = {entry["id"]: entry for entry in cats["de"]}
        local = {entry["id"]: entry for entry in cats.get(loc, [])}
        if ident not in de and ident not in local:
            return {"code": "missing-id"}
        entry = local.get(ident, de.get(ident))
        code = "ok" if ident in local else "fallback"
        args = request.get("args", {})
        template = entry.get("text")
        if template is None:
            template = entry["plural"]["one" if args.get("count") == 1 else "other"]
        fields = {name for _, name, _, _ in string.Formatter().parse(template) if name is not None}
        if fields - args.keys():
            return {"code": "missing-placeholder"}
        if args.keys() - fields:
            return {"code": "surplus-placeholder"}
        # reasontext expects every ID in de; adapt an en-only entry for the fixture.
        catalogues = {**cats, "de": list(cats["de"])}
        if ident not in de:
            catalogues["de"].append(entry)
        text = reasontext.lookup(
            ident, loc, args.get("count"), catalogue={"catalogues": catalogues}
        )
        result = text.format(**args)
        return {"code": code, "value": result}
    return {"code": "ok", "value": result}


def check_case(impl, case, timeout):
    try:
        proc = subprocess.run(
            impl,
            input=json.dumps(case["input"]).encode(),
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return "timeout"
    except (OSError, ValueError):
        return "crash"
    if proc.returncode:
        return "crash"
    try:
        output = json.loads(proc.stdout.decode("utf-8"))
    except (ValueError, UnicodeError):
        return "invalid-json"
    return None if output == case["expected"] else "wrong-output"


def run(impl, cases=CASES, timeout=30):
    data = json.loads(Path(cases).read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("cases must be a nonempty list")
    failures = {}
    ids = set()
    for case in data:
        if (
            not isinstance(case, dict)
            or not isinstance(case.get("id"), str)
            or case["id"] in ids
            or not isinstance(case.get("input"), dict)
            or not isinstance(case.get("expected"), dict)
        ):
            raise ValueError("invalid or duplicate case")
        ids.add(case["id"])
        if failure := check_case(impl, case, timeout):
            failures[case["id"]] = failure
    return {"ok": not failures, "cases": len(data), "failures": failures}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    runner = sub.add_parser("run")
    runner.add_argument("--impl", required=True)
    runner.add_argument("--cases", type=Path, default=CASES)
    runner.add_argument("--timeout", type=float, default=30)
    sub.add_parser("reference")
    args = parser.parse_args(argv)
    if args.command == "reference":
        print(json.dumps(reference(json.load(sys.stdin)), ensure_ascii=False))
        return 0
    try:
        impl = shlex.split(args.impl)
        if not impl or not 0 < args.timeout < float("inf"):
            raise ValueError("invalid command or timeout")
        report = run(impl, args.cases, args.timeout)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
