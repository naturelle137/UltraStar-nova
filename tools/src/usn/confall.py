# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""One entry point for every conformance suite under tests/conformance/ (ADR-0020, ADR-0022,
DR-TV02, DR-TV03, R-27). Tooling only: no maturity credit, no product-stack choice (DR-AD01),
no corpus, no media, no measured run. Standard library only; the per-suite runners are reused
unchanged as subprocesses.

  python -m usn.confall list                 registered, schema-only, unregistered
  python -m usn.confall reference            run the reference adapter of every suite
  python -m usn.confall run --config FILE    run the configured product commands

Config (JSON): ``{"suites": {NAME: COMMAND | {"impl": COMMAND, "args": [ARG, ...]}},
"timeout_s": N}``.
COMMAND is the ``--impl`` string the suite's runner takes (``list`` shows the names); ``args`` are
appended to the runner's own command line (the library suite needs ``--library`` and
``--queries``). A suite without an entry is *missing*.

Report (JSON on stdout, deterministic: suites sorted by name, no paths or timings):
``{"suites": {NAME: {"status", ...}}, "implemented": [...], "missing": [...], "failing": [...]}``.
Status ``pass``; ``fail`` (the runner exited 1: the implementation differs from the contract,
its report is attached); ``crash`` (any other exit code or runner not startable, stderr tail
attached); ``timeout``; ``missing`` (no command configured); ``skipped`` (``reference`` only: the
suite has no self-contained reference). ``implemented`` lists pass and fail suites, ``failing``
every status other than pass, missing and skipped. One failing, crashing or hanging suite never
stops the others.

Exit code: 0 all suites pass (``reference``: skipped suites are ignored); 1 at least one suite
fails, crashes or times out; 2 no suite failed but at least one is missing (not implemented yet),
or the config is unusable.

Prototype assumptions (open points of the specs, not decisions, not product requirements):
  A-1  A suite is a subdirectory of tests/conformance/ that is registered in ``SUITES`` or listed
       with a reason in ``SCHEMA_ONLY``; anything else is reported as ``unregistered`` and
       fails the suite test of this module.
  A-2  A runner signals a contract mismatch with exit code 1 (without a Python traceback on
       stderr) and any other non-zero code as a crash; stdout does not matter for the status.
  A-3  The reference of a suite is the existing adapter of the repo; suites that need generated
       inputs (library) are ``skipped`` under ``reference``.
  A-4  Each runner gets 600 s by default (config ``timeout_s``); a hanging runner is killed with
       its process group.
  A-5  Nothing is written to disk by this module; adapters that need a store use ``USN_WORK_DIR``
       themselves (collections).
"""

import argparse
import json
import os
import shlex
import signal
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from usn.paths import REPO_ROOT

CONF_DIR = REPO_ROOT / "tests" / "conformance"
TIMEOUT_S = 600
PY = sys.executable


@dataclass(frozen=True)
class Suite:
    directory: str
    runner: tuple[str, ...]  # module and sub-command before ``--impl``
    reference: str | None  # reference ``--impl`` string; None: runner default or not available
    reference_ok: bool = True  # False: no self-contained reference
    contract: str = "README.md"


def _m(module: str, *rest: str) -> tuple[str, ...]:
    return (PY, "-m", module, *rest)


SUITES: dict[str, Suite] = {
    "assembly": Suite("assembly", _m("usn.asmconf", "run"), f"{PY} -m usn.asmconf reference"),
    "audio-trace": Suite(
        "audio-trace", _m("usn.audioconf", "run"), f"{PY} -m usn.audioconf reference"
    ),
    "browse": Suite("browse", _m("usn.browseconf", "run"), f"{PY} -m usn.browseconf adapter"),
    "codec": Suite("codec", _m("usn.conformance", "codec"), f"{PY} -m usn.codec"),
    "collections": Suite("collections", _m("usn.collconf", "run"), f"{PY} -m usn.collconf adapter"),
    "corrections": Suite("corrections", _m("usn.corrconf", "run"), f"{PY} -m usn.corrconf adapter"),
    "eventlog-cases": Suite(
        "eventlog-cases", _m("usn.eventconf", "run"), f"{PY} -m usn.eventconf reference"
    ),
    "frames-cases": Suite(
        "frames-cases", _m("usn.frameconf", "run"), f"{PY} -m usn.frameconf reference"
    ),
    "highscores": Suite("highscores", _m("usn.hsconf", "run"), f"{PY} -m usn.hsconf adapter"),
    "i18n-format": Suite(
        "i18n-format", _m("usn.i18nconf", "run"), f"{PY} -m usn.i18nconf reference"
    ),
    "latcal": Suite("latcal", _m("usn.latconf", "run"), f"{PY} -m usn.latconf reference"),
    "library": Suite("library", _m("usn.libsuite"), None, reference_ok=False),
    "present-trace": Suite(
        "present-trace", _m("usn.presentconf", "run"), f"{PY} -m usn.presentconf reference"
    ),
    "readiness": Suite("readiness", _m("usn.readyconf", "run"), None),  # default: reference
    "song-model-cases": Suite(
        "song-model-cases", _m("usn.modelconf", "run"), f"{PY} -m usn.modelconf reference"
    ),
    "scoring": Suite(
        "scoring", _m("usn.conformance", "scoring"), f"{PY} -m usn.scoring", contract="SPEC.md"
    ),
    "scoring-v1": Suite(
        "scoring",
        _m("usn.conformance", "scoring", "--rules", "1"),
        f"{PY} -m usn.scoring --rules 1",
        contract="SPEC.md",
    ),
}

SCHEMA_ONLY: dict[str, str] = {
    "eventlog": "schema, rules and example log; exercised through eventlog-cases",
    "frames": "schema and example frame; exercised through frames-cases",
    "i18n": "message catalogue input of usn.i18ncheck; no expected-result contract",
    "replay": "DS-REC-R manifest schema; replay needs the host PipeWire stack (usn-audio replay)",
    "song-model": "song model v0 JSON Schema; exercised through song-model-cases",
}


def discover(conf_dir: Path = CONF_DIR) -> list[str]:
    return sorted(p.name for p in conf_dir.iterdir() if p.is_dir())


def unregistered(conf_dir: Path = CONF_DIR) -> list[str]:
    known = {s.directory for s in SUITES.values()} | set(SCHEMA_ONLY)
    return [d for d in discover(conf_dir) if d not in known]


def listing() -> dict:
    return {
        "suites": {
            n: {
                "directory": s.directory,
                "contract": f"tests/conformance/{s.directory}/{s.contract}",
                "command": " ".join(shlex.quote(a) for a in (*s.runner, "--impl", "COMMAND")),
                "reference": s.reference_ok,
            }
            for n, s in sorted(SUITES.items())
        },
        "schema_only": dict(sorted(SCHEMA_ONLY.items())),
        "unregistered": unregistered(),
    }


def _execute(argv: list[str], timeout: float) -> dict:
    try:
        p = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=REPO_ROOT,
            start_new_session=True,
        )
    except OSError as e:
        return {"status": "crash", "detail": f"not startable: {e.strerror or e}"}
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return {"status": "timeout"}
    if p.returncode == 0:
        return {"status": "pass"}
    # An uncaught Python exception also exits 1: that is a crash, not a contract mismatch.
    failed = p.returncode == 1 and "Traceback (most recent call last)" not in err
    result: dict = {"status": "fail" if failed else "crash", "exit": p.returncode}
    try:
        report = json.loads(out)
        if isinstance(report, dict):
            result["report"] = report
    except ValueError:
        pass
    if result["status"] == "crash" or "report" not in result:
        result["stderr_tail"] = err[-500:]
    return result


def run_suite(suite: Suite, impl: str | None, extra: list[str], timeout: float) -> dict:
    argv = list(suite.runner)
    if impl is not None:
        argv += ["--impl", impl]
    return _execute(argv + extra, timeout)


def summarise(results: dict[str, dict]) -> dict:
    status = {n: r["status"] for n, r in results.items()}
    return {
        "suites": dict(sorted(results.items())),
        "implemented": sorted(n for n, s in status.items() if s in ("pass", "fail")),
        "missing": sorted(n for n, s in status.items() if s == "missing"),
        "failing": sorted(n for n, s in status.items() if s in ("fail", "crash", "timeout")),
    }


def exit_code(report: dict) -> int:
    if report["failing"]:
        return 1
    return 2 if report["missing"] else 0


def run_reference(timeout: float = TIMEOUT_S) -> dict:
    results = {}
    for name, s in SUITES.items():
        if not s.reference_ok:
            results[name] = {"status": "skipped", "detail": "needs generated inputs"}
        else:
            results[name] = run_suite(s, s.reference, [], timeout)
    return summarise(results)


def load_config(path: Path) -> tuple[dict[str, tuple[str, list[str]]], float]:
    """Return ({suite: (impl, extra args)}, timeout); ValueError on an unusable config."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"cannot read config: {e}") from e
    if not isinstance(data, dict) or not isinstance(data.get("suites"), dict):
        raise ValueError('config needs an object "suites"')
    timeout = data.get("timeout_s", TIMEOUT_S)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError("timeout_s must be a positive number")
    out: dict[str, tuple[str, list[str]]] = {}
    for name, v in data["suites"].items():
        if name not in SUITES:
            raise ValueError(f"unknown suite: {name}")
        impl, extra = (v, []) if isinstance(v, str) else (v.get("impl"), v.get("args", []))
        if (
            not isinstance(impl, str)
            or not impl.strip()
            or not isinstance(extra, list)
            or not all(isinstance(a, str) for a in extra)
        ):
            raise ValueError(f"suite {name}: needs a non-empty command string and string args")
        out[name] = (impl, extra)
    return out, float(timeout)


def run_configured(config: dict[str, tuple[str, list[str]]], timeout: float) -> dict:
    results = {}
    for name, s in SUITES.items():
        if name in config:
            impl, extra = config[name]
            results[name] = run_suite(s, impl, extra, timeout)
        else:
            results[name] = {"status": "missing"}
    return summarise(results)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn.confall", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="registered suites, schema-only directories, unregistered ones")
    r = sub.add_parser("reference", help="run the reference of every suite")
    r.add_argument("--timeout", type=float, default=TIMEOUT_S, help="seconds per suite")
    c = sub.add_parser("run", help="run the configured product commands")
    c.add_argument("--config", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "list":
        print(json.dumps(listing(), indent=2))
        return 1 if unregistered() else 0
    if a.cmd == "reference":
        report = run_reference(a.timeout)
    else:
        try:
            config, timeout = load_config(a.config)
        except ValueError as e:
            print(json.dumps({"error": str(e)}))
            return 2
        report = run_configured(config, timeout)
    print(json.dumps(report, indent=2))
    return exit_code(report)


if __name__ == "__main__":
    sys.exit(main())
