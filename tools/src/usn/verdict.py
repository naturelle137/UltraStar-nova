# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""SP-A4.5 / ML-C15 prototype: python -m usn.verdict INPUT.json --theta X.

Aggregates lyric-free per-segment confidences of ST1-ST3 plus whole-song facts into one readiness
verdict (RDY-09..14, RDY-20, RDY-31, RDY-32; SP-G4.2, DR-SUB07e, ML-C9). INPUT.json is one object:
segments (list of numbers in [0, 1], one per song segment), complete (bool, whole-song coverage),
decodable (bool, accompaniment decodable), lyrics_present (bool, default true), reduced_modes
(list of flags the product supports and has validated, subset of "lyrics-free", "contour").
No lyrics, audio or paths. --theta is required: the confidence threshold is an explicit argument
and this module claims no default value (calibration is OQ-20 / SP-K7, not decided here).

Result (decide): state (RDY name: playable, playable-reduced, fallback-offered, failed), verdict
(the same in the TL-K1/SP-K7 vocabulary of usn.autoplay and usn.metrics: playable,
playable-reduced, fallback, failed), reason (RDY-14 code or null), flags (reduced modes, RDY-10),
offers (RDY-13), min_confidence. autoplay_record() and ap-pairing for usn.metrics.sp_k7 consume
the verdict field unchanged.

Rules, in order: (1) no segments, incomplete data or undecodable accompaniment -> failed,
INCOMPLETE, never playable (RDY-20, RDY-36). (2) Missing lyrics: reduced mode "lyrics-free"
available -> flag lyrics-free, reason MISSING_LYRICS (RDY-38); else fallback-offered
MISSING_LYRICS (RDY-31). (3) Confidence: min(segments) < theta is low; reduced mode "contour"
available -> flag contour, reason LOW_CONFIDENCE; else fallback-offered LOW_CONFIDENCE (RDY-32).
Flags accumulate; any unavailable required mode makes the verdict fallback-offered, the reason
of the first unavailable condition (rule order) wins. A value exactly at theta is not low.
Offers: CLASSIC and RETRY plus the conditional extras of usn.readiness (RDY-13); a reduced
verdict offers SUPPLY_LYRICS (lyrics-free) or EDIT_REIMPORT (contour), none for playable.

Prototype assumptions, not decisions: the aggregate is the minimum segment confidence (worst
segment decides, hence lowering any confidence never improves the verdict); one threshold for all
segments; the reduced modes are named "lyrics-free" and "contour" (RDY-10 leaves flag names open;
"contour" maps SP-F5 to the low-confidence case, "lyrics-free" SP-F7); undecodable accompaniment
uses reason INCOMPLETE (RDY-36 repeat) rather than DECODE (RDY-27, source decode); the
EDIT_REIMPORT offer of a reduced-by-contour verdict is conditional like all offers; invalid
input is an error, not a verdict.

Tooling only: no maturity credit, no product-stack choice (DR-AD01).
"""

import argparse
import json
import math
import sys
from pathlib import Path

from usn import readiness

STATE_VERDICT = {
    "playable": "playable",
    "playable-reduced": "playable-reduced",
    "fallback-offered": "fallback",
    "failed": "failed",
}
MODES = ("lyrics-free", "contour")
REDUCED_EXTRA = {"lyrics-free": ("SUPPLY_LYRICS",), "contour": ("EDIT_REIMPORT",)}


def _unit(value, name):
    ok = isinstance(value, (int, float)) and not isinstance(value, bool)
    if not ok or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be a number in [0, 1]")
    return float(value)


def _result(state, reason, flags, offers, low):
    return {
        "state": state,
        "verdict": STATE_VERDICT[state],
        "reason": reason,
        "flags": list(flags),
        "offers": list(offers),
        "min_confidence": low,
    }


def decide(
    segments,
    *,
    complete,
    decodable,
    theta,
    lyrics_present=True,
    reduced_modes=(),
) -> dict:
    if not isinstance(segments, (list, tuple)):
        raise ValueError("segments must be a list")
    conf = [_unit(c, "segment confidence") for c in segments]
    theta = _unit(theta, "theta")
    for name, v in (
        ("complete", complete),
        ("decodable", decodable),
        ("lyrics_present", lyrics_present),
    ):
        if not isinstance(v, bool):
            raise ValueError(f"{name} must be boolean")
    modes = set(reduced_modes)
    if not modes <= set(MODES):
        raise ValueError(f"reduced_modes must be a subset of {MODES}")
    low = min(conf) if conf else None
    if not conf or not complete or not decodable:
        return _result("failed", "INCOMPLETE", (), readiness.BASE_OFFERS, low)
    needed = []  # (mode, reason) in rule order
    if not lyrics_present:
        needed.append(("lyrics-free", "MISSING_LYRICS"))
    if low < theta:
        needed.append(("contour", "LOW_CONFIDENCE"))
    if not needed:
        return _result("playable", None, (), (), low)
    for mode, reason in needed:
        if mode not in modes:
            offers = readiness.BASE_OFFERS + readiness.EXTRA_OFFERS[reason]
            return _result("fallback-offered", reason, (), offers, low)
    flags = [m for m, _ in needed]
    extras = tuple(o for m in flags for o in REDUCED_EXTRA[m])
    return _result("playable-reduced", needed[0][1], flags, readiness.BASE_OFFERS + extras, low)


def autoplay_record(result, *, song, variant, stratum, artefacts_complete, **kw) -> dict:
    """One usn.autoplay record; artefacts_complete is the caller's oracle (c) fact."""
    rec = {
        "song": song,
        "variant": variant,
        "stratum": stratum,
        "verdict": result["verdict"],
        "artefacts_complete": artefacts_complete,
        "manual_intervention": False,
        "sp_k6s": None,
        "sp_k4_line": None,
    }
    rec.update(kw)
    return rec


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", type=Path)
    parser.add_argument("--theta", type=float, required=True)
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("input is not an object")
        unknown = set(data) - {
            "segments",
            "complete",
            "decodable",
            "lyrics_present",
            "reduced_modes",
        }
        if unknown or not {"segments", "complete", "decodable"} <= set(data):
            raise ValueError(
                "input keys: segments, complete, decodable, lyrics_present, reduced_modes"
            )
        result = decide(
            data["segments"],
            complete=data["complete"],
            decodable=data["decodable"],
            theta=args.theta,
            lyrics_present=data.get("lyrics_present", True),
            reduced_modes=data.get("reduced_modes", ()),
        )
    except (ValueError, OSError) as exc:
        print(f"{args.input}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
