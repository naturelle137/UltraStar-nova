# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Reference scoring, rules v0 and v1 (DR-IF08, ADR-0034): song model + pitch track -> JSON score.

Normative text: tests/conformance/scoring/SPEC.md. All constants below are global (no per-song
parameters) and are echoed in every output. Points are integers computed with exact rational
arithmetic; the only floating-point decisions are the pitch tolerance and the frame lookup.
CLI contract: `usn-score [--rules 0|1] batch --song <txt|json> --perf <pitch.json> [--voice ID]`.
Rules v0 (default) is what the product implements; rules v1 adds a per-note timing tolerance.
`--mode contour --contour REF.json` is the contour mode of a song the product prepared from plain
audio (`:auto`, SP-F5, ADR-0034): the reference pitch of every tick comes from the persisted
contour (`usn.contour-ref/0`) of the prepared vocal stem instead of the note pitch.
"""

import argparse
import bisect
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

from usn.songmodel import verify_model

RULES_ID = "usn.scoring-rules/0"
RULE_VERSION = "0"
PRODUCT_RULES = "1"  # rule version of the product and of its references (ADR-0034)
PITCH_TRACK_SCHEMA = "usn.pitch-track/0"
CONTOUR_SCHEMA = "usn.contour-ref/0"  # frames as the pitch track: [t_s, f0_hz | null, confidence]
MODES = ("notes", "contour")

PARAMS = {
    "tolerance_semitones": 1.0,
    "min_confidence": 0.5,
    "max_frame_age_s": 0.05,
    "fallback_tick_s": 0.05,
    "max_points": 10000,
    "note_points": 9000,
    "line_bonus_points": 1000,
}
# ADR-0034: per rule version its id and parameters. v1 = v0 plus a per-note timing tolerance.
RULESETS = {
    RULE_VERSION: (RULES_ID, PARAMS),
    "1": ("usn.scoring-rules/1", {**PARAMS, "timing_tolerance_s": 0.04, "timing_step_s": 0.01}),
}
WEIGHTS = {"normal": 1, "golden": 2, "rap": 1, "rap-golden": 2, "freestyle": 0}
UNPITCHED = ("rap", "rap-golden")
EPS_S = 1e-9  # a frame stamped at the tick centre counts as "at or before"


class ScoreError(ValueError):
    """Invalid song, voice or pitch track (CLI exit 1)."""


def load_track(
    raw: dict, schema: str = PITCH_TRACK_SCHEMA
) -> tuple[list[float], list[float | None], list[float]]:
    """Validate a pitch track (or, with `schema=CONTOUR_SCHEMA`, a reference contour); returns
    parallel (times, f0_hz|None, confidence)."""
    try:
        if raw["schema"] != schema:
            raise ScoreError(f"track schema must be {schema!r}")
        frames = raw["frames"]
        times, f0s, confs = [], [], []
        for t, f0, conf in frames:
            if isinstance(t, bool) or not isinstance(t, int | float) or not math.isfinite(t):
                raise ScoreError("frame time must be a finite number")
            if times and t < times[-1]:
                raise ScoreError("frame times must be non-decreasing")
            if f0 is not None and (
                isinstance(f0, bool) or not isinstance(f0, int | float) or f0 <= 0
            ):
                raise ScoreError("f0_hz must be null or a positive number")
            if conf is not None and not (isinstance(conf, int | float) and 0 <= conf <= 1):
                raise ScoreError("confidence must be null or within [0, 1]")
            times.append(float(t))
            f0s.append(None if f0 is None else float(f0))
            confs.append(1.0 if conf is None else float(conf))
    except (KeyError, TypeError, ValueError) as e:
        if isinstance(e, ScoreError):
            raise
        raise ScoreError(f"malformed pitch track: {e!r}") from e
    return times, f0s, confs


def _tick_centres(note: dict, tick_s: float) -> list[float]:
    n = max(1, round(note["duration_s"] / tick_s))
    return [note["start_s"] + (k + 0.5) * note["duration_s"] / n for k in range(n)]


def _round_half_up(x: Fraction) -> int:
    return math.floor(x + Fraction(1, 2))


def score(
    model: dict,
    track: tuple,
    voice: str | None = None,
    rules: str = RULE_VERSION,
    contour: tuple | None = None,
) -> dict:
    """Score one voice of `model` against a loaded pitch track (see load_track). With `contour`
    (a loaded reference contour) the contour mode scores: the target of a tick is the reference
    pitch at its centre, ticks without a voiced reference leave earned and maximum (SPEC.md)."""
    problems = verify_model(model)
    if problems:
        raise ScoreError("invalid song model: " + "; ".join(problems[:3]))
    voices = {v["id"]: v for v in model["voices"]}
    voice = voice or model["voices"][0]["id"]
    if voice not in voices:
        raise ScoreError(f"unknown voice {voice!r}")
    if rules not in RULESETS:
        raise ScoreError(f"unknown rule version {rules!r}")
    rules_id, p = RULESETS[rules]
    step = p.get("timing_step_s", 0.0)
    k_max = round(p["timing_tolerance_s"] / step) if step else 0
    offsets = [k * step for k in range(-k_max, k_max + 1)]  # v0: [0.0]
    beat_s = model["timing"]["beat_s"]
    tick_s = beat_s if beat_s else p["fallback_tick_s"]
    segments = model["segments"]

    def lookup(tr: tuple, t: float):
        """(voiced, MIDI pitch) of the latest frame at or before t, at most max_frame_age_s old."""
        ts, fs, cs = tr
        i = bisect.bisect_right(ts, t + EPS_S) - 1
        if i < 0 or t - ts[i] > p["max_frame_age_s"]:
            return False, None
        if fs[i] is None or cs[i] < p["min_confidence"]:
            return False, None
        return True, 69 + 12 * math.log2(fs[i] / 440.0)

    def hit(note: dict, t: float, target: float) -> bool:
        ok, midi = lookup(track, t)
        if not ok:
            return False
        if note["kind"] in UNPITCHED:
            return True
        d = midi - target
        d -= 12 * round(d / 12)  # octave folding: nearest octave of the target pitch
        return abs(d) <= p["tolerance_semitones"]

    notes_out, lines_out = [], []
    ex_ticks = ex_notes = unscored = unvoiced_ref = 0
    for li, line in enumerate(voices[voice]["lines"]):
        earned = maximum = 0
        for note in line["notes"]:
            w = WEIGHTS[note["kind"]]
            rec = {"line": li, "start_s": note["start_s"], "kind": note["kind"], "weight": w}
            conf = note["confidence"]
            if w == 0:
                unscored += 1
                notes_out.append({**rec, "status": "unscored", "ticks": 0, "hits": 0})
                continue
            if conf is not None and conf < p["min_confidence"]:
                n_ticks = len(_tick_centres(note, tick_s))
                ex_notes += 1
                ex_ticks += n_ticks
                notes_out.append({**rec, "status": "excluded", "ticks": n_ticks, "hits": 0})
                continue
            centres = _tick_centres(note, tick_s)
            # exclusion is decided on the nominal centres, never on the shifted ones
            kept = [t for t in centres if not any(s["start_s"] <= t < s["end_s"] for s in segments)]
            ex_ticks += len(centres) - len(kept)
            # a tick and the pitch it is judged against; contour mode: the reference at the
            # nominal centre (never at a shifted one), none voiced -> the tick leaves the maximum
            if contour is None or note["kind"] in UNPITCHED:
                targets = [(t, note["pitch"]) for t in kept]
            else:
                refs = [(t, lookup(contour, t)) for t in kept]
                targets = [(t, m) for t, (ok, m) in refs if ok]
                unvoiced_ref += len(kept) - len(targets)
            ticks = len(targets)
            # one common offset for all ticks of the note: late/early is forgiven, short is not
            hits = max(sum(hit(note, t + d, m) for t, m in targets) for d in offsets)
            status = "excluded" if ticks == 0 else "scored"
            ex_notes += status == "excluded"
            notes_out.append({**rec, "status": status, "ticks": ticks, "hits": hits})
            earned += w * hits
            maximum += w * ticks
        lines_out.append({"line": li, "earned": earned, "max": maximum})

    total_e = sum(ln["earned"] for ln in lines_out)
    total_m = sum(ln["max"] for ln in lines_out)
    scored_lines = [ln for ln in lines_out if ln["max"] > 0]
    if total_m:
        note_pts = _round_half_up(Fraction(p["note_points"] * total_e, total_m))
        ratio_sum = sum(Fraction(ln["earned"], ln["max"]) for ln in scored_lines)
        bonus = _round_half_up(p["line_bonus_points"] * ratio_sum / len(scored_lines))
    else:
        note_pts = bonus = 0
    for ln in lines_out:
        ln["ratio"] = round(ln["earned"] / ln["max"], 6) if ln["max"] else None
    extra = {}
    if contour is not None:  # keys of the contour mode only: a notes-mode result stays as before
        extra = {"mode": "contour", "contour": {"unvoiced_reference_ticks": unvoiced_ref}}
    return {
        **extra,
        "rules": {"id": rules_id, "version": rules},
        "params": dict(p),
        "voice": voice,
        "scorable": total_m > 0,
        "total": note_pts + bonus,
        "max_total": p["max_points"],
        "note_points": note_pts,
        "line_bonus": bonus,
        "earned_weight": total_e,
        "max_weight": total_m,
        "excluded": {"notes": ex_notes, "ticks": ex_ticks},
        "unscored_notes": unscored,
        "lines": lines_out,
        "notes": notes_out,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-score", description="Reference scoring")
    ap.add_argument("--rules", choices=sorted(RULESETS), default=RULE_VERSION)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("batch", help="score a pitch track against a song; JSON on stdout")
    b.add_argument("--song", required=True, type=Path, help="classic .txt or song-model .json")
    b.add_argument("--perf", required=True, type=Path, help="pitch track JSON")
    b.add_argument("--voice", help="voice id (default: first voice)")
    b.add_argument("--mode", choices=MODES, default="notes", help="scoring mode (SPEC.md)")
    b.add_argument("--contour", type=Path, help="reference contour JSON (--mode contour)")
    a = ap.parse_args(argv)
    from usn.fixtures import load_model  # lazy: fixtures imports the audio stack

    try:
        model = load_model(a.song)
        raw = json.loads(a.perf.read_text(encoding="utf-8"))
        ref = None
        if a.mode == "contour":
            if a.contour is None:
                raise ScoreError("--mode contour needs --contour")
            ref = load_track(json.loads(a.contour.read_text(encoding="utf-8")), CONTOUR_SCHEMA)
        elif a.contour is not None:
            raise ScoreError("--contour needs --mode contour")
        result = score(model, load_track(raw), a.voice, a.rules, ref)
    except OSError as e:
        print(f"usn-score: {e}", file=sys.stderr)
        return 2
    except ValueError as e:  # ScoreError, JSON errors, unparsable song
        print(f"usn-score: {e}", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
