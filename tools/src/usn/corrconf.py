# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Language-neutral conformance suite for song corrections and re-import
(ML-C15, SP-A4.3, SP-A4.4, KPI-G20; ADR-0020).

``usn.correct`` is pinned only by Python tests. This suite checks any implementation over
stdin/stdout JSON; cases and base models are committed text in ``tests/conformance/corrections/``.
Tooling only: no maturity credit, no product-stack choice (DR-AD01), no corpus, no measured run.

Run: ``python -m usn.corrconf run --impl "<command>"``; ``--impl`` defaults to the reference
adapter ``python -m usn.corrconf adapter`` over ``usn.correct`` (pure functions, no files, no
USN_WORK_DIR). Exit 0 iff every case passes, else 1; the report (JSON on stdout) is
deterministic. Each case is one process call: the command gets one JSON object on stdin,
``{"model": "<text>", "song": "<text>", "ops": [...]}``, and prints ``{"results": [...]}``
(one entry per op, in order) within ``--timeout`` seconds (default 30), exit 0. A result is
``{"ok": <value>}`` or ``{"error": "<CODE>"}`` (the code only, e.g. ``RC-COR-VALUE``, without
detail). ``model`` is the exact text of a song-model v0 JSON file, ``song`` the exact source
content; both are hashed as bytes (UTF-8) and never change: a failed op changes nothing.

Ops. ``create {operation: offset|gap|tempo|import, value?, edited?, as}`` makes a correction
record, keeps it under the alias ``as`` (the implementation holds the record; its form is
opaque) and returns ``{"manual_intervention", "changes", "corrected"}``; ``changes`` is
``{"notes","syllables","timing"}`` for ``import`` and ``null`` otherwise. ``apply
{correction, model?, song?, tamper?}`` applies the record to the base, or to the given
``model``/``song`` text instead, and returns ``corrected``; ``tamper: "manual_intervention"``
sets that flag to false first. ``undo {correction}`` validates like apply and returns
``{"model": "<text>"}``, the original model bytes. ``export`` returns ``{"text": "<text>"}``,
the classic text of the base. ``base`` returns ``{"model", "song"}`` as currently held.
``corrected`` is ``{"bpm","beat_s","gap_s","notes","beats","segments"}`` with ``notes`` =
``[voice, start_s, duration_s, pitch, text]``, ``beats`` = ``[voice, start_beat,
duration_beat]`` and ``segments`` = ``[start_s, end_s]``, all in file order. Floats are
compared with an absolute tolerance of 1e-6.

Case files: ``id`` (= file name), ``group`` (``offset``, ``gap``, ``tempo``, ``import``,
``undo``, ``identity``, ``reject``), ``basis`` (``spec`` | ``assumption``), ``source``,
``model`` (name in ``models/``), optional ``song`` text, ``ops`` with ``expect`` or ``error``
(neither = ``ok null``). In ops, ``with_stamp`` and ``with_song`` build the stdin ``model`` /
``song`` of ``apply`` from the base (other prep stamp; other song text); ``with_format:
"compact"`` re-serialises the base model without indentation (same content, other bytes). In
``expect``, the strings ``@model`` and ``@song`` stand for the base texts and ``@any`` for any
value (setup ops whose value other cases pin). Expectations are
derived by hand from the written rule, never from the output of ``usn.correct``.

``basis`` ``spec``: stated by SP-A4.3/SP-A4.4 and ML-C15 (offset, gap and tempo move note times
as stated, correction bound to its song and model, undo restores the original, a correction is
a manual intervention, import counts changes). ``assumption``: prototype choices of
``usn.correct`` the specs leave open, not product requirements: offset/gap move notes and
reduced segments, not audio markers; tempo multiplies BPM and scales times around the gap
while classic beat positions stay fixed; negative times and notes ending after ``end_s`` are
rejected; import compares against the exported baseline, pairs notes by voice and ordinal,
counts added or deleted notes in all three categories, keeps original metadata, media,
segments and provenance and takes only voices, BPM and gap from the edit; the rejection
codes ``RC-COR-*``; a note may end exactly on ``end_s``. ``RC-COR-OUTPUT-PATH`` belongs to
the file CLI of ``usn.correct`` and is outside this contract.
"""

import argparse
import copy
import io
import json
import math
import shlex
import subprocess
import sys
from pathlib import Path

from usn import correct
from usn.paths import REPO_ROOT

SUITE_DIR = REPO_ROOT / "tests" / "conformance" / "corrections"
CASES_DIR = SUITE_DIR / "cases"
MODELS_DIR = SUITE_DIR / "models"
TIMEOUT_S = 30
TOLERANCE = 1e-6
GROUPS = ("offset", "gap", "tempo", "import", "undo", "identity", "reject")
BASES = ("spec", "assumption")
FAILURE_KINDS = ("crash", "timeout", "invalid-json", "wrong-output")
SONG = "synthetic song content\n"


# ---- reference adapter over usn.correct ---------------------------------------------------


def code_of(exc):
    return str(exc).split(":")[0]


def project(model):
    notes, beats = [], []
    for v in model["voices"]:
        for line in v["lines"]:
            for n in line["notes"]:
                notes.append([v["id"], n["start_s"], n["duration_s"], n["pitch"], n["text"]])
                beats.append([v["id"], n["start_beat"], n["duration_beat"]])
    t = model["timing"]
    return {"bpm": t["bpm"], "beat_s": t["beat_s"], "gap_s": t["gap_s"], "notes": notes,
            "beats": beats,
            "segments": [[s["start_s"], s["end_s"]] for s in model["segments"]]}  # fmt: skip


def run_ops(model, song, ops):
    """Reference implementation of the CLI contract on ``usn.correct``; results list."""
    base, content = model.encode(), song.encode()
    records, results = {}, []
    for op in ops:
        name = op["op"]
        try:
            if name == "create":
                rec = correct.create(base, content, op["operation"], op.get("value"),
                                     op["edited"].encode() if "edited" in op else None)  # fmt: skip
                records[op["as"]] = rec
                out = {"manual_intervention": rec["manual_intervention"],
                       "changes": rec["changes"], "corrected": project(rec["model"])}  # fmt: skip
            elif name in ("apply", "undo"):
                rec = copy.deepcopy(records[op["correction"]])
                if op.get("tamper") == "manual_intervention":
                    rec["manual_intervention"] = False
                b = op.get("model", model).encode()
                corrected = correct.apply(b, op.get("song", song).encode(), rec)
                out = project(corrected) if name == "apply" else {"model": b.decode()}
            elif name == "export":
                m, _ = correct.identity(base, content)
                out = {"text": correct.export(m).decode()}
            else:
                out = {"model": model, "song": song}
            results.append({"ok": out})
        except correct.CorrectionError as e:
            results.append({"error": code_of(e)})
    return results


def adapter_main(stdin=None, stdout=None):
    req = json.loads((stdin or sys.stdin).read())
    results = run_ops(req["model"], req["song"], req["ops"])
    print(json.dumps({"results": results}, ensure_ascii=False), file=stdout or sys.stdout)
    return 0


# ---- cases and checking -------------------------------------------------------------------


class CaseError(Exception):
    pass


def load_cases(cases_dir=CASES_DIR, models_dir=MODELS_DIR):
    """Cases sorted by id; every file must be a regular JSON file inside its directory."""
    cases = []
    for p in sorted(Path(cases_dir).resolve().glob("*.json")):
        if p.is_symlink() or p.resolve().parent != Path(cases_dir).resolve():
            raise CaseError(f"{p.name}: outside the case directory")
        c = json.loads(p.read_text(encoding="utf-8"))
        if c.get("id") != p.stem or c.get("group") not in GROUPS or c.get("basis") not in BASES:
            raise CaseError(f"{p.name}: id, group or basis invalid")
        if not c.get("source") or not isinstance(c.get("ops"), list):
            raise CaseError(f"{p.name}: source or ops missing")
        model = Path(models_dir) / f"{c.get('model')}.json"
        if model.is_symlink() or not model.is_file():
            raise CaseError(f"{p.name}: model {c.get('model')!r} missing")
        if any(("expect" in op) and ("error" in op) for op in c["ops"]):
            raise CaseError(f"{p.name}: op has both expect and error")
        cases.append(c)
    return cases


def model_text(case, models_dir=MODELS_DIR):
    return (Path(models_dir) / f"{case['model']}.json").read_text(encoding="utf-8")


def stdin_of(case, models_dir=MODELS_DIR):
    """The request as the implementation sees it (expectations stripped, helpers expanded)."""
    model, song = model_text(case, models_dir), case.get("song", SONG)
    ops = []
    for op in case["ops"]:
        op = {k: v for k, v in op.items() if k not in ("expect", "error")}
        if "with_stamp" in op:
            m = json.loads(model)
            m["provenance"]["stamp"] = op.pop("with_stamp")
            op["model"] = json.dumps(m, indent=1, ensure_ascii=False) + "\n"
        if op.pop("with_format", None) == "compact":
            op["model"] = json.dumps(json.loads(model), separators=(",", ":")) + "\n"
        if "with_song" in op:
            op["song"] = op.pop("with_song")
        ops.append(op)
    return json.dumps({"model": model, "song": song, "ops": ops}, ensure_ascii=False)


def expanded(value, model, song):
    if value == "@model":
        return model
    if value == "@song":
        return song
    if isinstance(value, list):
        return [expanded(v, model, song) for v in value]
    if isinstance(value, dict):
        return {k: expanded(v, model, song) for k, v in value.items()}
    return value


def same(got, want):
    if want == "@any":
        return True
    if isinstance(want, bool) or isinstance(got, bool) or got is None or want is None:
        return got is want
    if isinstance(want, (int, float)):
        return isinstance(got, (int, float)) and math.isfinite(got) and abs(got - want) <= TOLERANCE
    if isinstance(want, list):
        return (
            isinstance(got, list)
            and len(got) == len(want)
            and all(same(g, w) for g, w in zip(got, want, strict=True))
        )
    if isinstance(want, dict):
        return (
            isinstance(got, dict)
            and got.keys() == want.keys()
            and all(same(got[k], w) for k, w in want.items())
        )
    return got == want


def judge(case, stdout, models_dir=MODELS_DIR):
    """(kind, detail) of the first problem in the implementation's stdout, or None."""
    try:
        results = json.loads(stdout)["results"]
        if not isinstance(results, list) or len(results) != len(case["ops"]):
            raise ValueError("results must be a list with one entry per op")
        for r in results:
            if not (isinstance(r, dict) and (set(r) == {"ok"} or set(r) == {"error"})):
                raise ValueError(f"result {r!r} is neither ok nor error")
    except (ValueError, KeyError, TypeError) as e:
        return "invalid-json", repr(e)
    model, song = model_text(case, models_dir), case.get("song", SONG)
    for i, (op, got) in enumerate(zip(case["ops"], results, strict=True)):
        want = (
            {"error": op["error"]}
            if "error" in op
            else {"ok": expanded(op.get("expect"), model, song)}
        )
        if not same(got, want):
            return "wrong-output", f"op {i} ({op['op']}): got {got!r}, expected {want!r}"
    return None


def execute(impl, case, timeout=TIMEOUT_S):
    """Run ``impl`` (argv list) on a case; (kind, detail) of the failure or None."""
    try:
        p = subprocess.run(
            impl, input=stdin_of(case), capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return "timeout", f"no answer within {timeout} s"
    except (OSError, ValueError) as e:
        return "crash", f"does not run: {e}"
    if p.returncode != 0:
        return "crash", f"exit code {p.returncode}"
    return judge(case, p.stdout)


def in_process_runner(ops_fn=run_ops):
    """Runner that drives ``ops_fn`` (default: the reference adapter) in this process."""

    def runner(case):
        out = io.StringIO()
        try:
            req = json.loads(stdin_of(case))
            results = ops_fn(req["model"], req["song"], req["ops"])
            print(json.dumps({"results": results}, ensure_ascii=False), file=out)
        except Exception as e:
            return "crash", repr(e)
        return judge(case, out.getvalue())

    return runner


def run(impl, cases_dir=CASES_DIR, timeout=TIMEOUT_S, runner=None):
    """Check every case; deterministic report. ``runner(case)`` replaces the subprocess."""
    cases = load_cases(cases_dir)
    failures, counts = [], {b: {"cases": 0, "passed": 0} for b in BASES}
    for c in cases:
        res = runner(c) if runner else execute(impl, c, timeout)
        counts[c["basis"]]["cases"] += 1
        if res is None:
            counts[c["basis"]]["passed"] += 1
        else:
            failures.append(
                {"id": c["id"], "group": c["group"], "basis": c["basis"], "kind": res[0],
                 "detail": res[1]}
            )  # fmt: skip
    return {"ok": not failures and bool(cases), "spec": counts["spec"],
            "assumption": counts["assumption"], "failures": failures}  # fmt: skip


def covered_codes(cases):
    """Rejection codes some case expects; the suite must cover all ``usn.correct`` codes."""
    return {op["error"] for c in cases for op in c["ops"] if "error" in op}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="usn.corrconf")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="check an implementation against the cases")
    r.add_argument("--impl", default=f"{sys.executable} -m usn.corrconf adapter")
    r.add_argument("--cases", type=Path, default=CASES_DIR)
    r.add_argument("--timeout", type=float, default=TIMEOUT_S)
    sub.add_parser("adapter", help="reference implementation over usn.correct (stdin/stdout)")
    a = ap.parse_args(argv)
    if a.cmd == "adapter":
        return adapter_main()
    report = run(shlex.split(a.impl), a.cases, a.timeout)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
