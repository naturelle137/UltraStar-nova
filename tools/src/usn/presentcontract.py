# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.presentcontract: presentation timing trace v0 (DR-IF09), validator, TL-K7 display offset.

Tooling only: no maturity credit, no product-stack choice. Standard library plus `usn.syncdrop`.

Trace format v0 (JSON Lines, one object per line, UTF-8, final newline). Times are `t_ms`: a
finite number of milliseconds on the monotonic clock shared with the event log (DR-IF09). No
lyrics, titles or paths: only indices and times.

  {"kind":"header","version":0,"clock":"monotonic_ms","frame_period_ms":16.667,
   "frame_origin_ms":0.0,"song_origin_ms":1000.0,"notes":N,"lines":M}   first line
  {"kind":"note_start","note":i,"song_ms":s,"t_ms":t}      present time of note i (0..N-1)
  {"kind":"line_start","line":j,"song_ms":s,"t_ms":t}      present time of line j (0..M-1)
  {"kind":"pitch_update","t_ms":t}                         present time of a pitch-indicator update
  {"kind":"end","t_ms":t}                                  last line, exactly once

`song_ms` is the nominal song time of the event; `song_origin_ms` is the clock time of song time 0.
Events appear in non-decreasing `t_ms` order, `end` not before the last event.

Validator codes (`validate` returns `[(code, line_no, message)]`):
  PC-JSON malformed line / header; PC-KIND unknown event kind; PC-CLOCK `t_ms` decreases;
  PC-NOTE-MISSING / PC-NOTE-DUP note (or line) index absent / repeated; PC-END end missing or
  not last; PC-FRAME present time not on a frame boundary within the tolerance.

TL-K7 (`tl_k7`): note-start present times are the display timeline; the caller supplies the audio
onset times (s, same clock, e.g. loopback detection per metrics.md TL-K7). Offsets, drift, jitter
and the BT.1359 verdict come from `usn.syncdrop.timeline` / `judge_display`. The result states
the uncertainty: a present time is only known to one frame (`presentation_uncertainty_ms`, also
in `uncertainty`).

Prototype assumptions (choices the specs leave open, not product requirements):
  P-1 header carries frame period, frame origin, song origin and the note and line counts.
  P-2 a present time is on a frame boundary if |((t - origin) mod period)| to the nearest
      multiple is <= FRAME_TOL_MS (0.5 ms); the tolerance is reported in the result.
  P-3 only note starts feed TL-K7; line starts and pitch updates are validated, not timed.
  P-4 the fake producer presents each event on the first frame boundary at or after
      song_origin + song_ms + display_offset; pitch updates every 3 frames.

  python -m usn.presentcontract [--offset-ms X] [--frame-hz F] [--tolerance-ms T]
      synthetic song -> fake producer -> trace in USN_WORK_DIR/presentcontract/ -> validate -> TL-K7
"""

import argparse
import json
import math
import sys

from usn import syncdrop
from usn.paths import PathError, fail_json, resolve

FRAME_TOL_MS = 0.5
KINDS = ("header", "note_start", "line_start", "pitch_update", "end")
CLOCK = "monotonic_ms"
SYNTH_NOTES = tuple(range(1000, 21000, 500))  # song_ms of the synthetic notes
SYNTH_LINE_EVERY = 4  # a line starts at every 4th note


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _on_frame(t: float, origin: float, period: float, tol: float) -> bool:
    k = round((t - origin) / period)
    return abs(t - origin - k * period) <= tol


def validate(text: str, tolerance_ms: float = FRAME_TOL_MS) -> list[tuple[str, int, str]]:
    """Violations of a whole trace as (code, line number, message)."""
    out: list[tuple[str, int, str]] = []
    header = None
    seen = {"note_start": {}, "line_start": {}}
    last_t, end_line, last_line, n = None, None, 0, 0
    for n, raw in enumerate(text.split("\n")[:-1] if text.endswith("\n") else text.split("\n"), 1):
        try:
            ev = json.loads(raw)
        except ValueError:
            out.append(("PC-JSON", n, "not JSON"))
            continue
        kind = ev.get("kind") if isinstance(ev, dict) else None
        if kind not in KINDS:
            out.append(("PC-KIND", n, f"unknown event kind {kind!r}"))
            continue
        if kind == "header":
            ok = (
                header is None
                and n == 1
                and ev.get("version") == 0
                and ev.get("clock") == CLOCK
                and all(
                    _num(ev.get(k))
                    for k in ("frame_period_ms", "frame_origin_ms", "song_origin_ms")
                )
                and ev["frame_period_ms"] > 0
                and all(isinstance(ev.get(k), int) and ev[k] >= 0 for k in ("notes", "lines"))
            )
            if ok:
                header = ev
            else:
                out.append(("PC-JSON", n, "bad or misplaced header"))
            continue
        if header is None:
            out.append(("PC-JSON", n, "event before header"))
            continue
        t = ev.get("t_ms")
        if not _num(t):
            out.append(("PC-JSON", n, "t_ms missing or not a number"))
            continue
        if end_line is not None:
            out.append(("PC-END", n, "event after end marker"))
        if last_t is not None and t < last_t:
            out.append(("PC-CLOCK", n, f"t_ms {t} after {last_t}"))
        last_t = t if last_t is None else max(last_t, t)
        last_line = n
        if kind == "end":
            if end_line is not None:
                out.append(("PC-END", n, "duplicate end marker"))
            end_line = end_line or n
            continue
        if not _on_frame(t, header["frame_origin_ms"], header["frame_period_ms"], tolerance_ms):
            out.append(
                ("PC-FRAME", n, f"t_ms {t} off frame boundary by more than {tolerance_ms} ms")
            )
        if kind in seen:
            key = kind[:-6]
            i = ev.get(key)
            if not isinstance(i, int) or isinstance(i, bool) or not _num(ev.get("song_ms")):
                out.append(("PC-JSON", n, f"{key} index or song_ms invalid"))
            elif i in seen[kind]:
                out.append(("PC-NOTE-DUP", n, f"{key} {i} presented twice"))
            else:
                seen[kind][i] = ev
    if header is None:
        out.append(("PC-JSON", max(n, 1), "no header"))
        return out
    if end_line is None:
        out.append(("PC-END", max(n, 1), "end marker missing"))
    elif end_line != last_line:
        out.append(("PC-END", end_line, "end marker is not the last event"))
    for kind, count, key in (
        ("note_start", header["notes"], "note"),
        ("line_start", header["lines"], "line"),
    ):
        for i in range(count):
            if i not in seen[kind]:
                out.append(("PC-NOTE-MISSING", 1, f"{key} {i} never presented"))
        for i in seen[kind]:
            if not 0 <= i < count:
                out.append(("PC-NOTE-MISSING", 1, f"{key} {i} outside 0..{count - 1}"))
    return out


def parse(text: str) -> tuple[dict, list[dict]]:
    """Header and events of a trace that has no PC-JSON/PC-KIND problem."""
    rows = [json.loads(x) for x in text.splitlines()]
    return rows[0], rows[1:]


def tl_k7(
    text: str,
    audio_onsets_s: list[float],
    level: str = "F",
    tolerance_ms: float = FRAME_TOL_MS,
) -> dict:
    """TL-K7 over a validated trace; audio onsets in s on the trace clock."""
    errs = validate(text, tolerance_ms)
    if errs:
        return {"kpi": "TL-K7", "verdict": "invalid", "violations": [list(e) for e in errs]}
    head, events = parse(text)
    notes = sorted((e for e in events if e["kind"] == "note_start"), key=lambda e: e["note"])
    origin = head["song_origin_ms"]
    expected = [(origin + e["song_ms"]) / 1000 for e in notes]
    shown = [e["t_ms"] / 1000 for e in notes]
    period = head["frame_period_ms"]
    res = syncdrop.timeline(
        expected, sorted(audio_onsets_s), shown, frame_hz=1000 / period, paired=True
    )
    res = syncdrop.judge_display(res, level)
    res["presentation_uncertainty_ms"] = round(period, 3)
    res["uncertainty"] = (
        f"present times are known to one frame (+/- {period:.3f} ms); offsets inherit that "
        "uncertainty (DR-IF09)"
    )
    res["frame_tolerance_ms"] = tolerance_ms
    res["lines"] = sum(e["kind"] == "line_start" for e in events)
    res["pitch_updates"] = sum(e["kind"] == "pitch_update" for e in events)
    return res


def fake_trace(
    frame_hz: float = 60.0, display_offset_ms: float = 0.0, song_origin_ms: float = 1000.0
):
    """Fake producer on the synthetic song -> (trace text, ideal audio onsets in s)."""
    period = 1000 / frame_hz

    def present(song_ms: float) -> float:
        k = math.ceil((song_origin_ms + song_ms + display_offset_ms) / period - 1e-9)
        return round(k * period, 6)

    lines = list(range(0, len(SYNTH_NOTES), SYNTH_LINE_EVERY))
    ev = [
        {"kind": "note_start", "note": i, "song_ms": s, "t_ms": present(s)}
        for i, s in enumerate(SYNTH_NOTES)
    ]
    ev += [
        {
            "kind": "line_start",
            "line": j,
            "song_ms": SYNTH_NOTES[i],
            "t_ms": present(SYNTH_NOTES[i]),
        }
        for j, i in enumerate(lines)
    ]
    last = SYNTH_NOTES[-1]
    ev += [
        {"kind": "pitch_update", "t_ms": present(s)}
        for s in range(SYNTH_NOTES[0], last + 1, round(3 * period))
    ]
    ev.sort(key=lambda e: e["t_ms"])
    ev.append({"kind": "end", "t_ms": ev[-1]["t_ms"]})
    head = {
        "kind": "header", "version": 0, "clock": CLOCK, "frame_period_ms": round(period, 6),
        "frame_origin_ms": 0.0, "song_origin_ms": song_origin_ms, "notes": len(SYNTH_NOTES),
        "lines": len(lines),
    }  # fmt: skip
    text = "".join(json.dumps(e, sort_keys=True) + "\n" for e in [head, *ev])
    return text, [(song_origin_ms + s) / 1000 for s in SYNTH_NOTES]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m usn.presentcontract", description=__doc__.split("\n")[0]
    )
    ap.add_argument("--offset-ms", type=float, default=0.0)
    ap.add_argument("--frame-hz", type=float, default=60.0)
    ap.add_argument("--tolerance-ms", type=float, default=FRAME_TOL_MS)
    args = ap.parse_args(argv)
    try:
        out_dir = resolve("USN_WORK_DIR") / "presentcontract"
    except PathError as e:
        return fail_json(e)
    text, audio = fake_trace(args.frame_hz, args.offset_ms)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "fake-trace.jsonl"
    path.write_text(text, encoding="utf-8")
    res = tl_k7(text, audio, tolerance_ms=args.tolerance_ms)
    print(json.dumps({"trace": str(path), "tl_k7": res}, sort_keys=True))
    return 0 if res["verdict"] != "invalid" else 1


if __name__ == "__main__":
    sys.exit(main())
