# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Experimental contour-only scoring (SP-F5, ML-C3); not a game mode or verdict.

Run `python -m usn.contourscore --song MODEL.json --reference CONTOUR.json --perf TRACK.json`.
The reference is usn.contour/1 (its `frames` contain t_s, f0_hz, confidence); performance
is usn.pitch-track/0. JSON is printed to stdout; keep per-song output under USN_WORK_DIR.
The separate result is never added to rules v0. Excluded counts and share use all sampled
reduced-segment times as denominator, enabling comparison with excluding the entire segment.

Prototype assumptions: sample a fixed 50 ms grid at cell centres over the union of reduced
segments, anchored at zero. At each time use the latest frame no more than 50 ms old; no
interpolation across gaps. Reference confidence >= 0.5 and positive f0 are required; missing,
unvoiced or low-confidence reference frames are excluded. no-notes and no-lyrics take
precedence over contour-only in overlaps and are excluded. Outside reduced segments is not in
the denominator. Missing, unvoiced or confidence < 0.5 performance is a miss, not excluded.
A hit is within 100 cents after octave folding. Each sample has equal weight; a segment with
no grid centre contributes no samples. These values are assumptions, not validated thresholds.
"""

import argparse
import bisect
import json
import math
import sys
from pathlib import Path

from usn.scoring import ScoreError, load_track
from usn.songmodel import verify_model

STEP = 0.05
MIN_CONFIDENCE = 0.5


def score(model: dict, reference: dict, performance: dict) -> dict:
    problems = verify_model(model)
    if problems:
        raise ScoreError("invalid song model: " + "; ".join(problems[:3]))
    if reference.get("schema") != "usn.contour/1":
        raise ScoreError("reference schema must be usn.contour/1")
    try:
        ref = load_track(
            {
                "schema": "usn.pitch-track/0",
                "frames": [
                    [f["t_s"], f["f0_hz"], f["confidence"] if f["confidence"] is not None else 0]
                    for f in reference["frames"]
                ],
            }
        )
    except (KeyError, TypeError) as e:
        raise ScoreError(f"malformed reference: {e}") from e
    perf = load_track(performance)
    for track in (ref, perf):
        if any(f is not None and not math.isfinite(f) for f in track[1]):
            raise ScoreError("f0_hz must be finite")

    segments = model["segments"]
    excluded = {"no-notes": 0, "no-lyrics": 0, "reference-gap": 0}
    hits = scored = 0

    def pitch(track, t):
        times, f0s, confs = track
        i = bisect.bisect_right(times, t + 1e-9) - 1
        if i < 0 or t - times[i] > STEP + 1e-9 or confs[i] < MIN_CONFIDENCE:
            return None
        return f0s[i]

    end = max((s["end_s"] for s in segments), default=0)
    for k in range(math.ceil(end / STEP)):
        t = (k + 0.5) * STEP
        active = {s["reduction"] for s in segments if s["start_s"] <= t < s["end_s"]}
        if not active:
            continue
        reason = next((r for r in ("no-notes", "no-lyrics") if r in active), None)
        if reason:
            excluded[reason] += 1
            continue
        target = pitch(ref, t)
        if target is None:
            excluded["reference-gap"] += 1
            continue
        scored += 1
        actual = pitch(perf, t)
        if actual is not None:
            cents = 1200 * math.log2(actual / target)
            hits += abs((cents + 600) % 1200 - 600) <= 100 + 1e-9
    count = scored + sum(excluded.values())
    return {
        "rules": {"id": "usn.contour-scoring-prototype/0", "version": "0"},
        "scored_samples": scored,
        "hits": hits,
        "agreement": hits / scored if scored else None,
        "excluded": excluded,
        "excluded_share": sum(excluded.values()) / count if count else None,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("song", "reference", "perf"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        inputs = [
            json.loads(p.read_text(encoding="utf-8"))
            for p in (args.song, args.reference, args.perf)
        ]
        print(json.dumps(score(*inputs), sort_keys=True, allow_nan=False))
    except (OSError, ValueError, TypeError) as e:
        print(f"usn.contourscore: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
