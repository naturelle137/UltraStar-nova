# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Recorded audio engine contract v0 (DR-IF06 / DR-TV03).

Run `python -m usn.audiocontract TRACE.jsonl` to validate; exit 1 on violations.
JSON Lines: a header {kind: "start", version: 0, period_s: positive number},
then at least two samples, then {kind: "end"}. Every line ends in a newline.
Each sample has kind "sample", device_s, position_s, derived_s, capture_s,
reported_latency_s, measured_latency_s, offset_s (finite seconds), xruns
(nonnegative cumulative integer), playing (boolean), and events (array of
"xrun", "discontinuity", "offset", "pause", "resume"). Capture timestamps
identify consecutive capture frames; this format contains no audio samples.

Prototype assumptions, not decisions: clocks and timestamps share seconds and
an origin; derived_s is song time from the output clock. While playing, song
position advances by device time; while paused it stays fixed. A pause/resume
sample describes the interval ending at that sample and changes state for the
following interval. Tolerance is 1 ms for clock comparisons. Capture cadence is
fixed at period_s and syncdrop's half-period discontinuity rule applies only
while continuously playing. A discontinuity or xrun event on the later sample
accounts for a jump; xrun events must accompany counter increments. Offset
changes require an offset event. Reported/measured latencies are observations,
not accuracy claims. A complete trace cannot prove that callbacks avoid disk,
non-real-time locks or inference, nor prove real clock provenance or detect
unobserved events; these real-time rules are not checked.
"""

import argparse
import json
import math
import sys
from pathlib import Path

from usn import syncdrop

TOL = 0.001
FIELDS = (
    "device_s",
    "position_s",
    "derived_s",
    "capture_s",
    "reported_latency_s",
    "measured_latency_s",
    "offset_s",
)
EVENTS = {"xrun", "discontinuity", "offset", "pause", "resume"}


def validate(text: str) -> list[str]:
    """Validate a complete trace; return line-numbered violations."""
    errors = []
    if not text:
        return ["line 1: empty trace"]
    if not text.endswith("\n"):
        errors.append(f"line {text.count(chr(10)) + 1}: truncated (no final newline)")
    records = []
    for n, raw in enumerate(text.splitlines(), 1):
        try:
            obj = json.loads(raw)
        except ValueError:
            errors.append(f"line {n}: malformed JSON")
            continue
        if not isinstance(obj, dict):
            errors.append(f"line {n}: expected object")
            continue
        records.append((n, obj))

    def number(value):
        try:
            return type(value) in (int, float) and math.isfinite(value)
        except OverflowError:
            return False

    if not records or records[0][0] != 1 or records[0][1].get("kind") != "start":
        errors.append("line 1: missing start")
        return errors
    start = records[0][1]
    period = start.get("period_s")
    if (
        type(start.get("version")) is not int
        or start["version"] != 0
        or not number(period)
        or period <= 0
    ):
        errors.append("line 1: invalid version or period_s")
        return errors
    if records[-1][1].get("kind") != "end":
        errors.append(f"line {len(text.splitlines()) + 1}: missing end (truncated trace)")
    previous = None
    samples = 0
    for index, (n, row) in enumerate(records[1:], 1):
        if row.get("kind") == "end":
            if index != len(records) - 1:
                errors.append(f"line {n}: end before end of trace")
            continue
        if row.get("kind") != "sample":
            errors.append(f"line {n}: unknown record kind")
            continue
        samples += 1
        bad = [key for key in FIELDS if not number(row.get(key))]
        if bad:
            errors.append(f"line {n}: missing or invalid {', '.join(bad)}")
        events = row.get("events")
        if (
            not isinstance(events, list)
            or any(not isinstance(e, str) or e not in EVENTS for e in events)
            or len(set(events)) != len(events)
        ):
            errors.append(f"line {n}: invalid events")
            bad.append("events")
        if (
            type(row.get("xruns")) is not int
            or row["xruns"] < 0
            or type(row.get("playing")) is not bool
        ):
            errors.append(f"line {n}: invalid xruns or playing")
            bad.append("state")
        if bad:
            previous = None
            continue
        if row["reported_latency_s"] < 0 or row["measured_latency_s"] < 0:
            errors.append(f"line {n}: negative latency")
        if abs(row["derived_s"] - row["position_s"]) > TOL:
            errors.append(f"line {n}: second clock drifting")
        if previous is not None:
            dt = row["device_s"] - previous["device_s"]
            dp = row["position_s"] - previous["position_s"]
            if dt < 0 or dp < -TOL or row["capture_s"] < previous["capture_s"]:
                errors.append(f"line {n}: clock running backwards")
            changed = row["playing"] != previous["playing"]
            expected = "resume" if row["playing"] else "pause"
            if {"pause", "resume"} & set(events) != ({expected} if changed else set()):
                errors.append(f"line {n}: invalid pause/resume event")
            jump = abs(dp - (dt if previous["playing"] else 0)) > TOL
            capture_jump = (
                previous["playing"]
                and row["playing"]
                and bool(
                    syncdrop.capture_timestamp_events(
                        [previous["capture_s"], row["capture_s"]], period
                    )
                )
            )
            if (jump or capture_jump) and not ({"discontinuity", "xrun"} & set(events)):
                errors.append(f"line {n}: unlogged discontinuity")
            delta = row["xruns"] - previous["xruns"]
            if delta < 0 or (delta > 0) != ("xrun" in events):
                errors.append(f"line {n}: xrun counter/event mismatch")
            if row["offset_s"] != previous["offset_s"] and "offset" not in events:
                errors.append(f"line {n}: compensation offset changing without an event")
        previous = row
    if samples < 2:
        errors.append(f"line {len(text.splitlines())}: fewer than two samples")
    return errors


def fake(fault: str | None = None) -> str:
    """Generate a deterministic conforming trace, optionally injecting one fault."""
    rows = [{"kind": "start", "version": 0, "period_s": 0.01}]
    for i in range(4):
        row = {
            "kind": "sample",
            "device_s": i * 0.01,
            "position_s": i * 0.01,
            "derived_s": i * 0.01,
            "capture_s": i * 0.01,
            "reported_latency_s": 0.02,
            "measured_latency_s": 0.04,
            "offset_s": 0.01,
            "xruns": 0,
            "playing": True,
            "events": [],
        }
        if i == 2:
            if fault == "backwards":
                row["device_s"] = 0
            if fault == "drift":
                row["derived_s"] += 0.01
            if fault == "discontinuity":
                row["capture_s"] += 0.02
            if fault == "timestamp":
                del row["capture_s"]
            if fault == "offset":
                row["offset_s"] += 0.01
        rows.append(row)
    rows.append({"kind": "end"})
    return "".join(json.dumps(row) + "\n" for row in rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    try:
        errors = validate(args.trace.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        print(exc, file=sys.stderr)
        return 1
    for error in errors:
        print(error, file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
