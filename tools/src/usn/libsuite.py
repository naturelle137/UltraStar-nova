# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Product-neutral library conformance runner (KPI-03 and KPI-06 inputs)."""

import argparse
import json
import shlex
import subprocess
import tempfile
from pathlib import Path

from usn import libfault, libscale
from usn.paths import PathError, resolve

TIMEOUT = 30


def call(impl, request, timeout):
    try:
        p = subprocess.run(
            impl,
            input=json.dumps(request),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=True,
            encoding="utf-8",
        )
        result = json.loads(p.stdout)
        if not isinstance(result, dict):
            raise ValueError
        return result, None
    except subprocess.TimeoutExpired:
        return None, "timeout"
    except (OSError, subprocess.CalledProcessError):
        return None, "adapter failed"
    except (ValueError, UnicodeError):
        return None, "malformed JSON"


def state_errors(result, expected):
    try:
        rows = result["entries"]
        if not isinstance(rows, list):
            raise ValueError
        actual = {}
        for row in rows:
            path, verdict, reasons = row["path"], row["verdict"], row["reasons"]
            if (
                not isinstance(path, str)
                or path in actual
                or verdict not in ("valid", "invalid")
                or not isinstance(reasons, list)
                or not all(isinstance(x, str) for x in reasons)
            ):
                raise ValueError
            actual[path] = (verdict, sorted(reasons))
        want = {r["path"]: (r["verdict"], sorted(r["reasons"])) for r in expected}
        return [p for p in sorted(want) if actual.get(p) != want[p]] + (
            ["unexpected entries"] if actual.keys() - want.keys() else []
        )
    except (KeyError, TypeError, ValueError):
        return ["invalid response"]


def run(impl, scale, queries, work, seed=1, timeout=TIMEOUT):
    failures = {}
    with tempfile.TemporaryDirectory(prefix="libsuite-", dir=work) as tmp:
        root = Path(tmp) / "fault"
        try:
            libfault.generate(root, seed)
            oracle = libfault.oracle(seed)
            steps = libfault.mutations()
            for i, expected in enumerate(
                [oracle["initial_state"], *(s["state"] for s in oracle["steps"])]
            ):
                if i:
                    libfault.apply_step(root, steps[i - 1])
                name = "scan" if not i else f"step-{i}-{steps[i - 1]['op']}"
                response, error = call(
                    impl,
                    {"op": "scan" if not i else "rescan", "root": str(root / "library")},
                    timeout,
                )
                problems = [error] if error else state_errors(response, expected)
                if problems:
                    failures[name] = problems
        finally:
            if root.exists():
                libfault.cleanup(root)
        response, error = call(impl, {"op": "scan", "root": str(scale)}, timeout)
        if error or not isinstance(response.get("entries"), list):
            failures["search-scan"] = [error or "invalid response"]
        classes = {c: {"cases": 0, "failures": []} for c in libscale.CLASSES}
        for q in queries["queries"]:
            group = classes[q["class"]]
            group["cases"] += 1
            response, error = call(
                impl, {"op": "search", "root": str(scale), "query": q["query"]}, timeout
            )
            ids = response.get("ids") if response is not None else None
            if (
                error
                or not isinstance(ids, list)
                or not all(isinstance(x, str) for x in ids)
                or not set(ids[:10]).intersection(q["oracle"])
            ):
                group["failures"].append(q["id"])
        deterministic_ok = all(
            classes[c]["cases"] and not classes[c]["failures"] for c in libscale.DETERMINISTIC
        )
        return {
            "ok": not failures and bool(deterministic_ok),
            "fault_failures": failures,
            "search": classes,
            "kpi06_ok": bool(deterministic_ok),
        }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--impl", required=True)
    ap.add_argument("--library", type=Path, required=True)
    ap.add_argument("--queries", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--timeout", type=float, default=TIMEOUT)
    args = ap.parse_args(argv)
    try:
        if args.timeout <= 0 or not shlex.split(args.impl):
            raise ValueError("invalid timeout or adapter command")
        work = resolve("USN_WORK_DIR")
        data = json.loads(args.queries.read_text(encoding="utf-8"))
        report = run(
            shlex.split(args.impl), args.library.resolve(), data, work, args.seed, args.timeout
        )
    except (PathError, OSError, ValueError, KeyError, TypeError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
