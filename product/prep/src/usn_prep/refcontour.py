# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The reference contour of a prepared song (`usn.contour-ref/0`, WP-M4-06, ADR-0034).

Scoring a song the product made from plain audio compares the singer with this contour instead
of with the note pitches (contour mode, tests/conformance/scoring/SPEC.md): per analysis frame
of the vocal stem the pitch the lead voice sings, nothing where it does not. "Where it sings" is
what the stage `pitch` kept: the frames inside a note of `lead.select` and `clean.clean` take the
pitch of the pYIN contour; a frame there that pYIN left unvoiced (a note found from the stem
salience, a short drop-out) takes the note pitch. Frames outside every note are unvoiced.
Octaves do not matter: the scoring folds them (ADR-0034).

The file lists the voiced frames and the first frame after each voiced run, as `[t_s, f0_hz,
null]`; the lookup of the rules ("latest frame at or before the time, at most 50 ms old") then
reads every other frame as unvoiced. It holds the pitch of the vocal stem of one song, so it
stays in the store entry and never leaves the machine (never in the repo).
"""

import bisect
import hashlib
import json

SCHEMA = "usn.contour-ref/0"
FILE = "contour.json"


def _hz(midi: float) -> float:
    return 440.0 * 2.0 ** ((midi - 69.0) / 12.0)


def build(frames: list[dict], notes: list[dict]) -> dict:
    """Reference contour of the `usn.contour/1` `frames` {t_s, f0_hz | None, ...} for the lead
    voice's `notes` {onset_s, offset_s, pitch} (ordered, not overlapping)."""
    ordered = sorted(notes, key=lambda n: n["onset_s"])
    onsets = [n["onset_s"] for n in ordered]
    out: list[list] = []
    gap = True  # the previous frame was unvoiced (or there was none)
    for f in frames:
        t = f["t_s"]
        i = bisect.bisect_right(onsets, t) - 1
        note = ordered[i] if i >= 0 and t < ordered[i]["offset_s"] else None
        f0 = None if note is None else f["f0_hz"] if f["f0_hz"] is not None else _hz(note["pitch"])
        if f0 is not None:
            out.append([round(t, 4), round(f0, 3), None])
        elif not gap:
            out.append([round(t, 4), None, None])
        gap = f0 is None
    return {"schema": SCHEMA, "frames": out}


def dump(contour: dict) -> tuple[str, dict]:
    """(file text, stamp for `prep.json`: file name, schema, sha256, voiced frame count)."""
    text = json.dumps(contour, separators=(",", ":")) + "\n"
    voiced = sum(f[1] is not None for f in contour["frames"])
    stamp = {
        "file": FILE,
        "schema": SCHEMA,
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "voiced_frames": voiced,
    }
    return text, stamp
