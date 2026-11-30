# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-04 prototype: python -m usn.response LOG [--trigger-10000].

JSON Lines, one object per line, sorted by a single monotonic millisecond clock
(nonnegative integer t_ms; equal timestamps allowed). Every event has kind,
size (positive collection size) and id (nonempty opaque string). Kinds:
input adds action (SRCH or NAV); presentation matches that input id;
file_appeared and entry_listed share an id; import_start and import_end share
an id. import_end adds songs (nonnegative integer) and success (boolean).
IDs are unique within each pair type and size; starts precede their ends.
No free text, song metadata, lyrics or paths are needed.

Prototype assumptions, not decisions: one log is one clock domain; a BG sample
is attributed to an import of the same size when its input timestamp lies in
[import_start, import_end), including overlapping imports only once. Import
throughput uses completed songs and elapsed wall time per import; zero duration
is invalid. Failed imports are reported, not treated as successful. F for LIST
and IMP has no numeric threshold; IMP Q is unresolved. The 500 and other sizes
are reported without invented thresholds. --trigger-10000 asserts the DS-LIB-
SCALE trigger was observed externally; without it 10000 Q is not evaluated.
Missing samples are insufficient, never a pass. Reports do not establish a
maturity credit or verify the required load, hardware or trigger evidence.
"""

import argparse
import json
import sys
from pathlib import Path

from usn import stats

KINDS = {
    "input": ("ui", True),
    "presentation": ("ui", False),
    "file_appeared": ("list", True),
    "entry_listed": ("list", False),
    "import_start": ("import", True),
    "import_end": ("import", False),
}


def verdict(value, limit):
    if limit is None:
        return "n/a"
    if value is None:
        return "insufficient"
    return "pass" if value <= limit else "fail"


def compute(text: str, trigger_10000: bool = False) -> dict:
    """Validate a complete log and return per-size measurements and verdicts."""
    if not text or not text.endswith("\n"):
        raise ValueError("empty or truncated log")
    starts, completed, intervals, samples, imports = {}, set(), [], {}, {}
    last = -1
    for number, line in enumerate(text.splitlines(), 1):
        try:
            e = json.loads(line)
        except ValueError as exc:
            raise ValueError(f"line {number}: invalid JSON") from exc
        if not isinstance(e, dict) or not isinstance(e.get("kind"), str) or e["kind"] not in KINDS:
            raise ValueError(f"line {number}: invalid event")
        kind = e["kind"]
        fields = {"kind", "t_ms", "size", "id"} | (
            {"action"}
            if kind == "input"
            else {"songs", "success"}
            if kind == "import_end"
            else set()
        )
        if (
            set(e) != fields
            or type(e["t_ms"]) is not int
            or e["t_ms"] < 0
            or type(e["size"]) is not int
            or e["size"] <= 0
            or not isinstance(e["id"], str)
            or not e["id"]
        ):
            raise ValueError(f"line {number}: invalid fields")
        if e["t_ms"] < last:
            raise ValueError(f"line {number}: non-monotonic clock")
        last = e["t_ms"]
        if kind == "input" and e["action"] not in ("SRCH", "NAV"):
            raise ValueError(f"line {number}: invalid action")
        if kind == "import_end" and (
            type(e["songs"]) is not int or e["songs"] < 0 or type(e["success"]) is not bool
        ):
            raise ValueError(f"line {number}: invalid import result")
        pair, opening = KINDS[kind]
        key = (pair, e["size"], e["id"])
        if opening:
            if key in starts or key in completed:
                raise ValueError(f"line {number}: duplicate id")
            starts[key] = e
            continue
        if key not in starts:
            raise ValueError(f"line {number}: unmatched or duplicate end")
        start = starts.pop(key)
        completed.add(key)
        elapsed = e["t_ms"] - start["t_ms"]
        size = e["size"]
        if pair == "ui":
            samples.setdefault(size, []).append((start["action"], start["t_ms"], elapsed))
        elif pair == "list":
            samples.setdefault(size, []).append(("LIST", start["t_ms"], elapsed))
        else:
            if elapsed == 0:
                raise ValueError(f"line {number}: zero-duration import")
            intervals.append((size, start["t_ms"], e["t_ms"]))
            imports.setdefault(size, []).append(
                {
                    "duration_s": elapsed / 1000,
                    "songs": e["songs"],
                    "songs_per_min": e["songs"] * 60000 / elapsed,
                    "success": e["success"],
                }
            )
    if starts:
        raise ValueError(f"unmatched start: {next(iter(starts))}")
    report = {}
    for size in sorted(set(samples) | set(imports)):
        rows = samples.get(size, [])
        result = {"IMP": {"runs": imports.get(size, []), "F": "n/a", "Q": "unresolved"}}
        for metric in ("LIST", "SRCH", "NAV", "BG.SRCH", "BG.NAV"):
            bg = metric.startswith("BG.")
            action = metric.removeprefix("BG.")
            values = [
                duration / (1000 if action == "LIST" else 1)
                for a, t, duration in rows
                if a == action
                and (not bg or any(s == size and lo <= t < hi for s, lo, hi in intervals))
            ]
            q = 90 if action == "LIST" else 95
            value, is_max = stats.percentile(values, q) if values else (None, False)
            f_limit = 1000 if size == 5000 and action != "LIST" else None
            q_limit = (
                10
                if action == "LIST"
                else 100
                if size == 5000
                else 1000
                if size == 10000 and trigger_10000
                else None
            )

            result[metric] = {
                "n": len(values),
                f"p{q}": value,
                "unit": "s" if action == "LIST" else "ms",
                "percentile_is_max": is_max,
                "F": verdict(value, f_limit),
                "Q": verdict(value, q_limit),
            }
        report[str(size)] = result
    return {"trigger_10000": trigger_10000, "sizes": report}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log", type=Path)
    parser.add_argument("--trigger-10000", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = compute(args.log.read_text(encoding="utf-8"), args.trigger_10000)
    except (ValueError, OSError) as exc:
        print(f"{args.log}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
