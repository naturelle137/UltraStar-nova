# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Language-neutral conformance suite for readiness transitions, reasons and offers
(DR-IF03, RDY-15..39, KPI-07, ML-C9, DR-TV02, ADR-0020, R-27).

Tooling only: no maturity credit, no product-stack choice (DR-AD01), no media. The cases in
tests/conformance/readiness/cases/ are event sequences with hand-derived expectations; each case
names its source (RDY row) and is `spec` or `assumption`. Contract v1: ADR-0041 (RDY-41 decided).
Contract and case format: tests/conformance/readiness/README.md.

Commands (`python -m usn.readyconf ...`):
- `run [--impl CMD] [--cases DIR] [--strict]`: check an implementation (default: the reference
  adapter). One process per case, JSON on stdin and stdout, `TIMEOUT_S` per case. Failure kinds:
  `crash` (cannot start, non-zero exit), `timeout`, `invalid-json` (stdout not JSON or not the
  shape of the contract), `wrong-output` (observation differs from the expectation). Exit 1 on any
  spec failure, crash, timeout or invalid-json; `wrong-output` of an `assumption` case only with
  `--strict`. The report is one deterministic JSON object, spec and assumption cases separate.
- `ref`: reference adapter over `usn.readiness` (stdin request -> stdout response).
- `coverage`: RDY ID -> case IDs.

Assumptions of the suite (`assumption` cases name one; ADR-0041 confirms A-1 in item 1, A-2 in
item 2, A-3 in item 3, so all three hold for contract v1): A-1 selecting an offer the song does not currently
offer is rejected; A-2 a result with an unsupported reduced flag ends `failed(INCOMPLETE)` with
`CLASSIC`, `RETRY`; A-3 a restart that cannot proceed ends `failed(INTERRUPTED)` with `CLASSIC`,
`RETRY` (RDY-24 only says RDY-21 applies). Offers are compared as sets; their order (`CLASSIC`, `RETRY`, then the capability offers, ADR-0041 item 1) is checked by the unit tests of the implementations.
"""

import argparse
import contextlib
import json
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from usn import paths
from usn import readiness as rd

SCHEMA = "usn.readyconf/0"
CASES_DIR = paths.REPO_ROOT / "tests" / "conformance" / "readiness" / "cases"
TIMEOUT_S = 30
SONG = "s"
OPS = {
    "discover_classic", "discover_audio", "request", "claim", "progress", "complete", "fail",
    "cancel", "set_pipeline", "invalidate_source", "restart", "select_offer",
}  # fmt: skip
OBS_KEYS = {"accepted", "state", "reason", "offers", "flags", "playable", "history"}
SET_KEYS = {"offers", "flags"}
EXPECT_KEYS = OBS_KEYS | {"history_contains"}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


# --- reference adapter -------------------------------------------------------------------------


class RefAdapter:
    """Contract adapter over `usn.readiness`; `orch_cls` lets tests plug in a broken one."""

    def __init__(self, orch_cls=rd.Orchestrator):
        self.orch_cls = orch_cls

    def respond(self, req: dict) -> dict:
        events = req["events"]
        pipeline = req.get("pipeline", "p1")
        with contextlib.ExitStack() as stack:
            path = None
            if any(e["op"] == "restart" for e in events):  # only a restart needs the state file
                work = paths.resolve("USN_WORK_DIR")
                work.mkdir(parents=True, exist_ok=True)
                path = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=work))) / "s.json"
            self.path, self.pipeline, self.tickets = path, pipeline, {}
            self.o = self.orch_cls(path, pipeline=pipeline)
            return {"schema": SCHEMA, "observations": [self._step(e) for e in events]}

    def _ticket(self, e):
        return self.tickets.get(e.get("ticket"))

    def _bind(self, e, t):
        if t is not None and e.get("ticket"):
            self.tickets[e["ticket"]] = t

    def _view(self, accepted):
        r = self.o.songs.get(SONG)
        if r is None:
            return dict(accepted=accepted, state=None, reason=None, offers=[], flags=[],
                        playable=False, history=[])  # fmt: skip
        v = self.o.view(SONG)
        return dict(accepted=accepted, state=v.state, reason=v.reason, offers=list(v.offers),
                    flags=list(v.flags), playable=v.playable,
                    history=[h["reason"] for h in self.o.history(SONG)])  # fmt: skip

    def _step(self, e):
        o, op = self.o, e["op"]
        try:
            ok = getattr(self, "_" + op)(o, e)
        except rd.ReadinessError:
            ok = False
        return self._view(bool(ok))

    def _discover_classic(self, o, e):
        o.discover_classic(SONG, e["valid"])
        return True

    def _discover_audio(self, o, e):
        o.discover_audio(SONG)
        return True

    def _request(self, o, e):
        if o.songs[SONG]["state"] in (rd.QUEUED, rd.PREPARING):
            return False
        self._bind(e, o.request(SONG, e.get("background", False)))
        return True

    def _claim(self, o, e):
        t = o.claim(SONG)
        self._bind(e, t)
        return t is not None

    def _progress(self, o, e):
        t = self._ticket(e)
        return t is not None and o.progress(t, e["stage"], e["fraction"])

    def _complete(self, o, e):
        t = self._ticket(e)
        art = rd.Artefacts(
            e["duration_s"], e["covered_s"], e.get("accompaniment_decodable", True),
            tuple(e.get("flags", ())), e.get("reason"),
        )  # fmt: skip
        return t is not None and o.complete(t, art)

    def _fail(self, o, e):
        t = self._ticket(e)
        applicable = e.get("applicable")
        extras = None if applicable is None else tuple(applicable)
        return t is not None and o.fail(t, e["reason"], extras)

    def _cancel(self, o, e):
        active = o.songs[SONG]["state"] in (rd.QUEUED, rd.PREPARING)
        o.cancel(SONG)
        return active

    def _set_pipeline(self, o, e):
        self.pipeline = e["version"]
        o.set_pipeline(e["version"])
        return True

    def _invalidate_source(self, o, e):
        auto = o.songs[SONG]["state"] in rd.AUTO
        o.invalidate_source(SONG)
        return auto

    def _restart(self, o, e):
        self.pipeline = e.get("pipeline", self.pipeline)
        self.o = self.orch_cls(self.path, pipeline=self.pipeline, resume=e.get("resume", True))
        r = self.o.songs[SONG]
        if r["state"] == rd.PREPARING:
            self._bind(e, rd.Ticket(SONG, r["generation"], r["attempt"]))
        return True

    def _select_offer(self, o, e):
        self._bind(e, o.select_offer(SONG, e["offer"], e.get("background", False)))
        return True


# --- cases -------------------------------------------------------------------------------------


class CaseError(Exception):
    """Malformed case file."""


def load_cases(cases_dir: Path = CASES_DIR) -> list[dict]:
    """All cases, sorted by id; every file must stay inside `cases_dir` (no symlink escape)."""
    root = cases_dir.resolve()
    out = []
    for f in sorted(root.glob("*.json")):
        if f.resolve().parent != root:
            raise CaseError(f"{f.name}: outside the case directory")
        case = json.loads(f.read_text(encoding="utf-8"))
        _validate(case, f.stem)
        out.append(case)
    return out


def _validate(c, stem):
    need = {"id", "title", "rdy", "kind", "source", "events"}
    if not isinstance(c, dict) or not need <= set(c) or c["id"] != stem or not ID_RE.match(stem):
        raise CaseError(f"{stem}: bad case header")
    if c["kind"] not in ("spec", "assumption") or (c["kind"] == "assumption") != bool(
        re.fullmatch(r"A-\d+", c.get("assumption") or "")
    ):
        raise CaseError(f"{stem}: kind/assumption mismatch")
    if not c["rdy"] or not all(re.fullmatch(r"RDY-\d\d", x) and x != "RDY-41" for x in c["rdy"]):
        raise CaseError(f"{stem}: bad rdy list")
    for e in c["events"]:
        if e.get("op") not in OPS or not set(e.get("expect", {})) <= EXPECT_KEYS:
            raise CaseError(f"{stem}: bad event {e!r}")


def request_of(case: dict) -> dict:
    """What the implementation sees: the events without their expectations."""
    events = [{k: v for k, v in e.items() if k != "expect"} for e in case["events"]]
    return {"schema": SCHEMA, "case": case["id"], "pipeline": case.get("pipeline", "p1"),
            "events": events}  # fmt: skip


def coverage(cases: list[dict]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for c in cases:
        for r in c["rdy"]:
            out.setdefault(r, []).append(c["id"])
    return {k: sorted(out[k]) for k in sorted(out)}


# --- checking ----------------------------------------------------------------------------------


def _shape_problem(resp, n):
    obs = resp.get("observations") if isinstance(resp, dict) else None
    if not isinstance(obs, list) or len(obs) != n:
        return f"observations must be a list of {n} objects"
    for i, o in enumerate(obs):
        if not isinstance(o, dict) or not set(o) >= OBS_KEYS:
            return f"observation {i} lacks keys {sorted(OBS_KEYS - set(o or {}))}"
        if not (isinstance(o["offers"], list) and isinstance(o["flags"], list)):
            return f"observation {i}: offers and flags must be lists"
        if not (isinstance(o["history"], list) and isinstance(o["accepted"], bool)):
            return f"observation {i}: bad accepted/history"
    return None


def compare(case: dict, resp: dict) -> str | None:
    """First difference between the observations and the expectations, or None."""
    for i, (e, o) in enumerate(zip(case["events"], resp["observations"], strict=True)):
        for k, want in e.get("expect", {}).items():
            if k == "history_contains":
                ok = set(want) <= set(o["history"])
            elif k in SET_KEYS:
                ok = sorted(o[k]) == sorted(want)
            else:
                ok = o[k] == want
            if not ok:
                got = o["history"] if k == "history_contains" else o[k]
                return f"event {i} ({e['op']}): {k} expected {want!r}, got {got!r}"
    return None


def call_subprocess(impl: list[str], req: dict) -> tuple[str, str]:
    """(kind, detail): kind 'ok' with stdout text, or 'crash' / 'timeout'."""
    try:
        p = subprocess.run(impl, input=json.dumps(req), capture_output=True, text=True,
                           timeout=TIMEOUT_S, check=False)  # fmt: skip
    except subprocess.TimeoutExpired:
        return "timeout", f"no answer within {TIMEOUT_S} s"
    except OSError as e:
        return "crash", f"cannot start: {e}"
    if p.returncode != 0:
        return "crash", f"exit code {p.returncode}: {p.stderr.strip()[-200:]}"
    return "ok", p.stdout


def check_case(case: dict, call) -> tuple[str, str] | None:
    """None if the case passes, else (failure kind, detail). `call(request) -> (kind, text)`."""
    kind, text = call(request_of(case))
    if kind != "ok":
        return kind, text
    try:
        resp = json.loads(text)
    except ValueError as e:
        return "invalid-json", f"stdout is not JSON: {e}"
    if (why := _shape_problem(resp, len(case["events"]))) is not None:
        return "invalid-json", why
    if (diff := compare(case, resp)) is not None:
        return "wrong-output", diff
    return None


def run_suite(call, cases: list[dict], strict: bool = False) -> dict:
    """Deterministic report; `ok` ignores assumption `wrong-output` unless `strict`."""
    groups = {"spec": {"cases": 0, "failed": {}}, "assumption": {"cases": 0, "failed": {}}}
    ok = bool(cases)
    for c in cases:
        g = groups[c["kind"]]
        g["cases"] += 1
        if (bad := check_case(c, call)) is not None:
            g["failed"][c["id"]] = {"kind": bad[0], "detail": bad[1]}
            soft = c["kind"] == "assumption" and bad[0] == "wrong-output" and not strict
            ok = ok and soft
    return {"schema": SCHEMA, "ok": ok, "cases": len(cases), **groups}


def adapter_call(adapter: RefAdapter):
    """In-process `call` for tests: same contract, no subprocess; a raised error is a crash."""

    def call(req):
        try:
            return "ok", json.dumps(adapter.respond(req))
        except Exception as e:  # noqa: BLE001 - an implementation crash is a case failure
            return "crash", repr(e)

    return call


# --- CLI ---------------------------------------------------------------------------------------


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="usn.readyconf", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run")
    run.add_argument("--impl", help="command implementing the contract (default: reference)")
    run.add_argument("--cases", type=Path, default=CASES_DIR)
    run.add_argument("--strict", action="store_true")
    sub.add_parser("ref")
    cov = sub.add_parser("coverage")
    cov.add_argument("--cases", type=Path, default=CASES_DIR)
    a = ap.parse_args(argv)
    if a.cmd == "ref":
        try:
            print(json.dumps(RefAdapter().respond(json.load(sys.stdin))))
        except paths.PathError as e:
            print(e, file=sys.stderr)
            return 2
        return 0
    cases = load_cases(a.cases)
    if a.cmd == "coverage":
        print(json.dumps(coverage(cases), indent=1, sort_keys=True))
        return 0
    impl = shlex.split(a.impl) if a.impl else [sys.executable, "-m", "usn.readyconf", "ref"]
    report = run_suite(lambda req: call_subprocess(impl, req), cases, a.strict)
    print(json.dumps(report, indent=1, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
