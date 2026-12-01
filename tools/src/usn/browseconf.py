# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Language-neutral conformance runner for library sort and controller browsing (ML-C7, DR-M15).

`python -m usn.browseconf run --impl "<command>" [--cases DIR] [--timeout S]
[--assumptions-advisory]`
checks any implementation over stdin/stdout JSON against the committed cases in
`tests/conformance/browse/cases/` (contract: `tests/conformance/browse/README.md`) and prints one
deterministic JSON report. Exit 0 when every case passes, 1 on any case failure, 2 on unusable
input. `python -m usn.browseconf adapter` is the reference adapter over `usn.libbrowse`; the suite
runs against it with `--impl "python -m usn.browseconf adapter"` (it must pass every case).

Case file (`<id>.json`, UTF-8): `id` (= file stem), `rule` (sort|wrap|page|jump|empty|selection),
`kind` (`spec` | `assumption`), `source` (where the expected result comes from: a spec ID, or the
named prototype assumption), `input`, `expected`. Expected results are hand-derived from `source`,
never copied from the reference output. `input`: `entries` (objects with `path`, `title`,
`artist`, `year`, `language`; `path` unique), `field`, `desc`, `page`, `ops`; an op is
`{"op": "up"|"down"|"page_up"|"page_down"}`, `{"op": "jump", "letter": L}`,
`{"op": "sort", "field": F, "desc": B}` or `{"op": "update", "entries": [...]}` (rescan).
The adapter reads that object and answers `{"states": [S0, S1, ...]}`: S0 after construction, one
more after each op; a state is `{"view": [path, ...], "selected": path | null}`. `expected` is a
list of the same length; a state without `selected` or without `view` leaves that part unchecked.

Case failures are distinct: `crash` (spawn error or nonzero exit), `timeout`, `invalid-json`
(stdout is no JSON object), `wrong-output` (well-formed but different, or wrong shape). The report
holds case IDs, rules and the first differing state index only, never adapter output. Cases of
kind `assumption` rest on choices the specs leave open (the prototype assumptions listed in the
`usn.libbrowse` docstring: wrap vs clamp, `#` group, missing-last, stability, case/diacritics
folding, article handling, neighbour choice, initial selection); they are reported separately and
are not product requirements. Case files are read only from the top level of the case directory
(no symlinks, no path escapes). Tooling only: no maturity credit, no timing, no corpus.
"""

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

from usn import libbrowse

RULES = ("sort", "wrap", "page", "jump", "empty", "selection")
KINDS = ("spec", "assumption")
OPS = ("up", "down", "page_up", "page_down", "jump", "sort", "update")
DEFAULT_CASES = Path(__file__).resolve().parents[3] / "tests" / "conformance" / "browse" / "cases"
TIMEOUT = 10.0


def load_cases(directory):
    """Validated cases from the top level of `directory`, sorted by id."""
    base = Path(directory).resolve()
    if not base.is_dir():
        raise ValueError("case directory not found")
    cases = []
    for f in sorted(base.iterdir()):
        if f.suffix != ".json":
            continue
        if f.is_symlink() or f.resolve().parent != base:
            raise ValueError(f"case outside the case directory: {f.name}")
        c = json.loads(f.read_text(encoding="utf-8"))
        try:
            ok = (
                c["id"] == f.stem
                and c["rule"] in RULES
                and c["kind"] in KINDS
                and c["source"].strip()
                and all(o["op"] in OPS for o in c["input"]["ops"])
                and isinstance(c["input"]["entries"], list)
                and len(c["expected"]) == len(c["input"]["ops"]) + 1
            )
        except (KeyError, TypeError, AttributeError):
            ok = False
        if not ok:
            raise ValueError(f"malformed case: {f.name}")
        cases.append(c)
    if not cases:
        raise ValueError("no cases found")
    return cases


def compare(expected, got):
    """None when `got` matches `expected`, else a short reason with the first differing state."""
    states = got.get("states") if isinstance(got, dict) else None
    if not isinstance(states, list) or len(states) != len(expected):
        return "shape"
    for i, (want, have) in enumerate(zip(expected, states, strict=True)):
        if not isinstance(have, dict):
            return f"state {i}: shape"
        for key in ("view", "selected"):
            if key in want and have.get(key) != want[key]:
                return f"state {i}: {key}"
    return None


def run_case(command, case, timeout):
    try:
        p = subprocess.run(
            command,
            input=json.dumps(case["input"], ensure_ascii=True),
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
        )
    except subprocess.TimeoutExpired:
        return "timeout", None
    except OSError:
        return "crash", None
    if p.returncode != 0:
        return "crash", None
    try:
        got = json.loads(p.stdout)
    except ValueError:
        return "invalid-json", None
    if not isinstance(got, dict):
        return "invalid-json", None
    why = compare(case["expected"], got)
    return ("pass", None) if why is None else ("wrong-output", why)


def run(command, cases, timeout=TIMEOUT):
    rows = []
    for c in cases:
        status, why = run_case(command, c, timeout)
        row = {"id": c["id"], "rule": c["rule"], "kind": c["kind"], "status": status}
        if why:
            row["detail"] = why
        rows.append(row)
    summary = {
        k: {
            "passed": sum(r["status"] == "pass" for r in rows if r["kind"] == k),
            "failed": sum(r["status"] != "pass" for r in rows if r["kind"] == k),
        }
        for k in KINDS
    }
    return {"format": "usn-browse-conf/1", "summary": summary, "cases": rows}


def adapt(request):
    """Reference adapter: replay `request` through `usn.libbrowse.Browse`."""

    def state(b):
        return {"view": libbrowse.paths_of(b.view), "selected": b.selected}

    b = libbrowse.Browse(
        request["entries"],
        request.get("field", "title"),
        request.get("desc", False),
        request.get("page", 10),
    )
    states = [state(b)]
    for o in request["ops"]:
        op = o["op"]
        if op == "jump":
            b.jump(o["letter"])
        elif op == "sort":
            b.sort(o["field"], o.get("desc", False))
        elif op == "update":
            b.update(o["entries"])
        else:
            getattr(b, op)()
        states.append(state(b))
    return {"states": states}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="usn.browseconf")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--impl", required=True, help="command reading a case input on stdin")
    r.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    r.add_argument("--timeout", type=float, default=TIMEOUT)
    r.add_argument("--assumptions-advisory", action="store_true")
    sub.add_parser("adapter")
    a = ap.parse_args(argv)
    if a.cmd == "adapter":
        print(json.dumps(adapt(json.load(sys.stdin)), ensure_ascii=True))
        return 0
    try:
        command = shlex.split(a.impl)
        if a.timeout <= 0 or not command:
            raise ValueError("invalid timeout or adapter command")
        report = run(command, load_cases(a.cases), a.timeout)
    except (ValueError, OSError) as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=True), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=1))
    kinds = ("spec",) if a.assumptions_advisory else KINDS
    return 1 if any(report["summary"][k]["failed"] for k in kinds) else 0


if __name__ == "__main__":
    sys.exit(main())
