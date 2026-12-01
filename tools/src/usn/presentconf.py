# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Language-neutral conformance suite for the presentation timing trace (DR-IF09, TL-K7, DR-TV03).

Cases: tests/conformance/present-trace/cases/<id>.json; README there. The implementation under
test reads one JSON request on stdin and prints one JSON answer on stdout, for two operations on
a trace in the format of `usn.presentcontract`:

    python -m usn.presentconf run --impl "<command>" [--cases DIR] [--timeout S]
    python -m usn.presentconf reference      # adapter over usn.presentcontract (stdin -> stdout)

Request: {"op": "validate"|"tl_k7", "trace": text, "tolerance_ms"?: number (default 0.5),
"audio_onsets_s"?: [number] (tl_k7, same clock as the trace), "level"?: "F"|"Q" (tl_k7, default F)}.

Answer for `validate`: {"valid": bool, "violations": [{"line": int, "code": PC-code}, ...]};
verdict and the set of (line, code) pairs must equal the case. Answer for `tl_k7`:
{"verdict": "pass"|"fail"|"incomplete"|"invalid", "offsets_ms": [number], "missing": [int],
"max_abs_offset_ms": number|null, "slope_ms_per_min": number|null,
"accumulated_drift_ms": number|null, "uncertainty_ms": number, "violations": [...]}; offset =
display minus audio in ms (+ = audio ahead of picture, metrics.md TL-K7), one entry per matched
note in note order, `missing` = note indices without an audio match. `verdict` "invalid" (trace
fails validation) carries `violations` as above and nothing else is compared. Every other key of
the case's `expect` is compared; keys the case omits are not (a value that cannot be computed is
null). A case fails with exactly one kind: `crash` (start error or nonzero exit), `timeout`,
`invalid-json` (stdout is no JSON), `wrong-output` (wrong shape or content). Exit 0 all cases
pass, 1 any case fails, 2 unusable arguments or case directory. Output is deterministic JSON
(sorted cases, no clock); `assumption` cases are counted apart from `spec` cases.

Expected values are hand-derived from the written rule (`source` in each case); they are never
read from the reference. `spec` = follows from DR-IF09 / metrics.md TL-K7 alone; `assumption` =
rests on a prototype choice of `usn.presentcontract` or `usn.syncdrop` (not a product requirement).

A trace cannot prove (README repeats this): that a frame was really presented at the logged time
(vblank provenance), that audio onsets come from a loopback capture, events the product never
logged, or that a product honours the timing it reports. A pass shows the implementation agrees
with hand-derived verdicts and values, not that a renderer is correct (no maturity credit).

Prototype assumptions (choices the specs leave open, not product requirements):
  S-1 the trace format, PC code set and 0.5 ms frame tolerance of `usn.presentcontract` (P-1/P-2);
      line numbers are 1-based, a defect without a single line (missing note or line, missing
      header or end) is located at line 1 (missing notes) or at the last line (header, end).
  S-2 after a rejected header every later line is flagged PC-JSON (no header exists); an event
      after `end`, or a second `end`, flags both the offender and the earlier `end` (PC-END).
  S-3 numeric answers are compared with an absolute tolerance of NUM_TOL (0.01 ms or ms/min); the
      match window (0.4 s), BT.1359 windows and drift definition are those of `usn.syncdrop`.
  S-4 `incomplete` (an audio onset missing for a note) is a verdict of `usn.syncdrop` P-5.
Tooling only; no product-stack choice (DR-AD01).
"""

import argparse
import json
import math
import shlex
import subprocess
import sys
from pathlib import Path

from usn import presentcontract
from usn.paths import REPO_ROOT

CASES_DIR = REPO_ROOT / "tests" / "conformance" / "present-trace" / "cases"
TIMEOUT_S = 30
NUM_TOL = 0.01
KINDS = ("spec", "assumption")
OPS = ("validate", "tl_k7")
CODES = ("PC-JSON", "PC-KIND", "PC-CLOCK", "PC-NOTE-MISSING", "PC-NOTE-DUP", "PC-END", "PC-FRAME")
VERDICTS = ("pass", "fail", "incomplete", "invalid")
NUMERIC = ("max_abs_offset_ms", "slope_ms_per_min", "accumulated_drift_ms", "uncertainty_ms")
COMPARED = ("verdict", "offsets_ms", "missing", *NUMERIC)


def reference(request: dict) -> dict:
    """Reference adapter: the answer of usn.presentcontract in the suite's output shape."""
    tol = request.get("tolerance_ms", presentcontract.FRAME_TOL_MS)
    if request["op"] == "validate":
        found = sorted({(n, c) for c, n, _ in presentcontract.validate(request["trace"], tol)})
        return {"valid": not found, "violations": [{"line": n, "code": c} for n, c in found]}
    res = presentcontract.tl_k7(
        request["trace"], request.get("audio_onsets_s", []), request.get("level", "F"), tol
    )
    if res["verdict"] == "invalid":
        found = sorted({(v[1], v[0]) for v in res["violations"]})
        return {"verdict": "invalid", "violations": [{"line": n, "code": c} for n, c in found]}
    return {
        "verdict": res["verdict"],
        "offsets_ms": res["offsets_ms"],
        "missing": [m["marker"] for m in res["missing"]],
        "max_abs_offset_ms": res["max_abs_offset_ms"],
        "slope_ms_per_min": res["slope_ms_per_min"],
        "accumulated_drift_ms": res["accumulated_drift_ms"],
        "uncertainty_ms": res["presentation_uncertainty_ms"],
    }


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _pairs(rows) -> set[tuple[int, str]] | None:
    if not isinstance(rows, list):
        return None
    pairs = set()
    for row in rows:
        if not isinstance(row, dict) or not _int(row.get("line")) or row.get("code") not in CODES:
            return None
        pairs.add((row["line"], row["code"]))
    return pairs


def _shape_ok(op: str, out) -> bool:
    if not isinstance(out, dict):
        return False
    if op == "validate":
        return type(out.get("valid")) is bool and _pairs(out.get("violations")) is not None
    if out.get("verdict") not in VERDICTS:
        return False
    if out["verdict"] == "invalid":
        return _pairs(out.get("violations")) is not None
    offs, miss = out.get("offsets_ms"), out.get("missing")
    return (
        isinstance(offs, list)
        and all(map(_num, offs))
        and isinstance(miss, list)
        and all(map(_int, miss))
        and all(out.get(k) is None or _num(out[k]) for k in NUMERIC)
    )


def _same_num(got, want) -> bool:
    if want is None or got is None:
        return want is None and got is None
    return abs(got - want) <= NUM_TOL


def _mismatch(op: str, out: dict, want: dict) -> str | None:
    """None when the answer equals the expectation, else a short description."""
    if op == "validate":
        got, exp = _pairs(out["violations"]), _pairs(want["violations"])
        if out["valid"] == want["valid"] and got == exp:
            return None
        return (
            f"valid={out['valid']} violations={sorted(got)}; "
            f"expected valid={want['valid']} violations={sorted(exp)}"
        )
    if out["verdict"] != want["verdict"]:
        return f"verdict {out['verdict']!r}, expected {want['verdict']!r}"
    if want["verdict"] == "invalid":
        got, exp = _pairs(out["violations"]), _pairs(want["violations"])
        return None if got == exp else f"violations {sorted(got)}, expected {sorted(exp)}"
    for key in COMPARED[1:]:
        if key not in want:
            continue
        g, w = out.get(key), want[key]
        if key in NUMERIC:
            same = _same_num(g, w)
        elif key == "missing":
            same = sorted(g) == sorted(w)
        else:
            same = len(g) == len(w) and all(_same_num(a, b) for a, b in zip(g, w, strict=True))
        if not same:
            return f"{key} {g}, expected {w}"
    return None


def _failure(kind: str, detail: str) -> dict:
    return {"kind": kind, "detail": detail}


def check_case(impl: list[str], case: dict, timeout: float) -> dict | None:
    """Run the implementation on one case; None when it passes, else a typed failure."""
    try:
        p = subprocess.run(
            impl,
            input=json.dumps(case["request"]).encode("utf-8"),
            capture_output=True,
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
        out = json.loads(p.stdout.decode("utf-8"))
    except (ValueError, UnicodeError):
        return _failure("invalid-json", "stdout is not one JSON document")
    op = case["request"]["op"]
    if not _shape_ok(op, out):
        return _failure("wrong-output", f"answer is not the {op} shape")
    if (why := _mismatch(op, out, case["expect"])) is not None:
        return _failure("wrong-output", why)
    return None


def _trace_text(lines: list, final_newline: bool) -> str:
    rows = [x if isinstance(x, str) else json.dumps(x, separators=(",", ":")) for x in lines]
    return "\n".join(rows) + ("\n" if final_newline and rows else "")


def _expect_ok(op: str, expect) -> bool:
    if not isinstance(expect, dict):
        return False
    if op == "validate":
        return (
            type(expect.get("valid")) is bool
            and _pairs(expect.get("violations")) is not None
            and expect["valid"] == (not expect["violations"])
        )
    if expect.get("verdict") not in VERDICTS:
        return False
    if expect["verdict"] == "invalid":
        return bool(_pairs(expect.get("violations")))
    return set(expect) <= {*COMPARED} and all(
        _shape_ok("tl_k7", {"offsets_ms": [], "missing": [], "verdict": "pass", **{k: v}})
        for k, v in expect.items()
        if k in COMPARED[1:]
    )


def load_cases(cases_dir: Path) -> dict[str, dict]:
    """Read every case file; all must resolve inside `cases_dir` (ValueError otherwise)."""
    root = cases_dir.resolve()
    cases = {}
    for f in sorted(root.iterdir()):
        if f.suffix != ".json":
            continue
        path = f.resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"{f.name}: outside the case directory")
        data = json.loads(path.read_text(encoding="utf-8"))
        op, lines = data.get("op"), data.get("trace_lines")
        ok = (
            data.get("kind") in KINDS
            and isinstance(data.get("source"), str)
            and data["source"]
            and op in OPS
            and isinstance(lines, list)
            and _expect_ok(op, data.get("expect"))
            and (op == "tl_k7" or "audio_onsets_s" not in data)
        )
        if not ok:
            raise ValueError(f"{f.name}: invalid case")
        request = {"op": op, "trace": _trace_text(lines, data.get("final_newline", True))}
        for key in ("tolerance_ms", "audio_onsets_s", "level"):
            if key in data:
                request[key] = data[key]
        cases[f.stem] = {"kind": data["kind"], "request": request, "expect": data["expect"]}
    if not cases:
        raise ValueError("no cases")
    return cases


def run(impl: list[str], cases_dir: Path = CASES_DIR, timeout: float = TIMEOUT_S) -> dict:
    cases = load_cases(cases_dir)
    failures = {}
    groups = {k: {"cases": 0, "failed": 0} for k in KINDS}
    for cid, case in cases.items():
        group = groups[case["kind"]]
        group["cases"] += 1
        if (failure := check_case(impl, case, timeout)) is not None:
            group["failed"] += 1
            failures[cid] = {"source_kind": case["kind"], **failure}
    return {
        "ok": not failures,
        "cases": len(cases),
        "spec": groups["spec"],
        "assumption": groups["assumption"],
        "failures": failures,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn.presentconf", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="check an implementation over stdin/stdout JSON")
    r.add_argument("--impl", required=True, help="command; request on stdin, JSON on stdout")
    r.add_argument("--cases", type=Path, default=CASES_DIR)
    r.add_argument("--timeout", type=float, default=TIMEOUT_S)
    sub.add_parser("reference", help="reference adapter over usn.presentcontract")
    args = ap.parse_args(argv)
    if args.cmd == "reference":
        with open(sys.stdin.fileno(), encoding="utf-8", closefd=False) as fh:
            print(json.dumps(reference(json.load(fh)), sort_keys=True))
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
