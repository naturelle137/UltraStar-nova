# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Product event log v0 (DR-IF10 (a)): reader, validator and TL-K2 / TL-K2.raw (metrics.md).

Format and schema: tests/conformance/eventlog/ (JSON Lines, monotonic `t_ms`). Standard library
only. Prototype assumptions (not decisions) are listed in tools/README.md.

  usn-eventlog validate LOG...     exit 1 on any violation
  usn-eventlog tl-k2 LOG...        validate, then one JSON report with per-session values and the
                                   median and p90 over song x repetition
"""

import argparse
import json
import re
import sys
from pathlib import Path

from usn import songmodel, stats

SCHEMA_PATH = songmodel.REPO_ROOT / "tests" / "conformance" / "eventlog" / "schema-v0.json"
ID_RE = re.compile(r"[A-Za-z0-9._-]{1,64}")

REASON_NO_T_PLAY = "RC-EL-NO-T-PLAY"
REASON_NO_LINE1 = "RC-EL-NO-LINE1"


def load_schema() -> dict:
    return songmodel.load_schema(SCHEMA_PATH)


def kinds() -> set[str]:
    return set(load_schema()["$defs"])


def validate_event(event, schema: dict) -> list[str]:
    """Violations of one parsed line against its kind's definition."""
    if not isinstance(event, dict):
        return ["$: not an object"]
    kind = event.get("kind")
    if not isinstance(kind, str) or kind not in schema["$defs"]:
        return [f"$.kind: unknown event kind {kind!r}"]
    errors = songmodel.validate_schema(event, schema["$defs"][kind])
    for key in ("song", "state"):  # `pattern` is not in the schema keyword subset of songmodel
        if isinstance(event.get(key), str) and not ID_RE.fullmatch(event[key]):
            errors.append(f"$.{key}: not an id")
    return errors


def read(text: str) -> tuple[list[dict], list[str]]:
    """Parse and validate a whole log -> (events, violations 'line N: ...'). Events of invalid
    lines are skipped."""
    schema, events, errors = load_schema(), [], []
    if text and not text.endswith("\n"):
        errors.append(f"line {text.count(chr(10)) + 1}: truncated (no final newline)")
    last = None
    for n, raw in enumerate(text.split("\n")[:-1] if text.endswith("\n") else text.split("\n"), 1):
        try:
            event = json.loads(raw)
        except ValueError:
            errors.append(f"line {n}: not valid JSON (truncated or corrupt)")
            continue
        bad = validate_event(event, schema)
        if bad:
            errors.extend(f"line {n}: {b}" for b in bad)
            continue
        if n == 1 and event["kind"] != "log_start":
            errors.append("line 1: first event must be log_start")
        if last is not None and event["t_ms"] < last:
            errors.append(f"line {n}: clock not monotonic ({event['t_ms']} < {last})")
        last = event["t_ms"]
        events.append(event)
    if not text:
        errors.append("line 1: empty log")
    return events, errors


def sessions(events: list[dict]) -> list[list[dict]]:
    """Events from each `t_sel` up to the next one."""
    out: list[list[dict]] = []
    for e in events:
        if e["kind"] == "t_sel":
            out.append([])
        if out:
            out[-1].append(e)
    return out


def tl_k2(session: list[dict]) -> dict:
    """TL-K2 and TL-K2.raw (ms) of one session; values are None with a reason when undefined."""
    sel = session[0]
    res = {"song": sel["song"], "rep": sel["rep"], "tl_k2_ms": None, "tl_k2_raw_ms": None,
           "reason": None}  # fmt: skip
    play = next((e for e in session if e["kind"] == "t_play"), None)
    if play is None:
        res["reason"] = REASON_NO_T_PLAY
        return res
    shown = next((e for e in session if e["kind"] == "line_shown" and e["line"] == 1), None)
    if shown is None:
        res["reason"] = REASON_NO_LINE1
        return res
    d_intro = shown["first_note_ms"]
    # position reaches d_intro at t_play + d_intro; a later appearance of line 1 is the stall.
    t_line1 = max(play["t_ms"] + d_intro, shown["t_ms"])
    res["tl_k2_raw_ms"] = t_line1 - sel["t_ms"]
    res["tl_k2_ms"] = res["tl_k2_raw_ms"] - d_intro
    res["d_intro_ms"] = d_intro
    res["preview_ms"] = max(0, play["t_ms"] + d_intro - shown["t_ms"])
    return res


def aggregate(results: list[dict]) -> dict:
    """Median and p90 (KPI-G09) over the defined song x repetition values, in seconds."""
    out = {"n_sessions": len(results),
           "n_defined": sum(r["tl_k2_ms"] is not None for r in results)}  # fmt: skip
    for key in ("tl_k2", "tl_k2_raw"):
        vals = [r[f"{key}_ms"] / 1000 for r in results if r[f"{key}_ms"] is not None]
        if not vals:
            out[key] = None
            continue
        p90, replaced = stats.percentile(vals, 90)
        out[key] = {"median_s": stats.median(vals), "p90_s": p90, "p90_is_max": replaced}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-eventlog", description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["validate", "tl-k2"])
    ap.add_argument("logs", nargs="+", type=Path)
    args = ap.parse_args(argv)
    results, failed = [], False
    for path in args.logs:
        events, errors = read(path.read_text(encoding="utf-8"))
        for e in errors:
            print(f"{path}: {e}", file=sys.stderr)
        failed |= bool(errors)
        if not errors:
            results.extend(tl_k2(s) for s in sessions(events))
    if failed:
        return 1
    if args.command == "tl-k2":
        print(json.dumps({"sessions": results, **aggregate(results)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
