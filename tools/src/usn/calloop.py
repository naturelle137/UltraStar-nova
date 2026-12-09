# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Headless calibration-to-scoring loop (ML-C18, DR-M12, DR-IF07, KPI-01).

Run: python -m usn.calloop SONG.json TRACK.json EVENTS.json --duration SECONDS
[--voice ID]. EVENTS contains cues_s and responses_s on one clock; TRACK is a
usn.pitch-track/0. JSON is printed to stdout; no files or media are generated.

Prototype assumptions, not product decisions: duration is the song interval
[0, duration); after subtracting the accepted response-minus-cue offset, frames
outside that interval are discarded. The same clipping applies to the uncorrected
track. A rejected estimate applies zero offset and retains its reason in the
record. Scoring uses usn.scoring rules and reports their version for both takes.
For regularly sampled synthetic takes, alignment uncertainty is at most one frame
period; at most one tick per note boundary can change per frame period. Thus the
score tolerance is the score contribution of those affected ticks (including line
bonus), not a universal point threshold. Exact frame-aligned delays have zero
additional uncertainty. This is tooling only: no maturity credit or measured run.
"""

import argparse
import json
import math
import sys
from pathlib import Path

from usn import latcal, scoring


def run(
    model: dict, track: dict, events: dict, duration_s: float, voice: str | None = None
) -> dict:
    """Estimate calibration and score the original and corrected pitch tracks."""
    if not math.isfinite(duration_s) or duration_s <= 0:
        raise ValueError("duration must be finite and positive")
    times, pitches, confidence = scoring.load_track(track)
    calibration = latcal.estimate(events["cues_s"], events["responses_s"])
    offset_s = calibration["offset_ms"] / 1000 if calibration["accepted"] else 0.0

    def evaluate(offset: float) -> dict:
        shifted = latcal.apply_offset(times, offset)
        frames = [[t, p, c] for t, p, c in zip(shifted, pitches, confidence, strict=True)
                  if 0 <= t < duration_s]  # fmt: skip
        return scoring.score(
            model,
            scoring.load_track({"schema": scoring.PITCH_TRACK_SCHEMA, "frames": frames}),
            voice,
            rules=scoring.PRODUCT_RULES,
        )

    return {
        "calibration": calibration,
        "applied_offset_ms": offset_s * 1000,
        "boundary": "0 <= corrected_time < duration_s",
        "duration_s": duration_s,
        "uncompensated": evaluate(0.0),
        "compensated": evaluate(offset_s),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("song", type=Path)
    ap.add_argument("track", type=Path)
    ap.add_argument("events", type=Path)
    ap.add_argument("--duration", required=True, type=float)
    ap.add_argument("--voice")
    a = ap.parse_args(argv)
    try:
        model, track, events = (
            json.loads(p.read_text(encoding="utf-8")) for p in (a.song, a.track, a.events)
        )
        result = run(model, track, events, a.duration, a.voice)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
