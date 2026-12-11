# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-assemble: strand outputs -> song model v0 -> classic .txt (DR-M05 part, ML-C15 L1 prototype).

Input is the documented JSON `usn.strands/0` (strand outputs of SP-G4.1/SP-G4.2, here synthetic):

    {"schema": "usn.strands/0",
     "metadata": {"title", "artist", "language", "year", "genre"},   # optional, each str|int|null
     "audio": "file.wav",
     "beat_grid": {"bpm": float > 0, "gap_s": float},
     "notes":     [{"start_s", "duration_s", "pitch" (MIDI), "kind"?, "voice"?, "confidence"?}],
     "syllables": [{"start_s", "end_s", "text", "voice"?, "confidence"?}]}

`metadata` is optional. `kind` defaults to "normal", `voice` to "P1", `confidence` (0..1) to null.
Assembly never invents a note or a syllable: inconsistent input gives catalogued reason codes
(`REASONS`, all fatal) and no model. Confidence stays in the result (`Result.confidence` and the
auto-origin model's note.confidence) and is never written into the .txt.

Prototype assumptions (OQ-14 and spec gaps; none is a decision, no ADR):
- A-1 A note belongs to the syllable with the largest time overlap; each syllable needs
  exactly one note.
- A-2 A new line starts where the gap between consecutive notes of a voice is
  >= LINE_GAP_BEATS beats.
- A-3 A note's combined confidence is the minimum of its own and its syllable's confidence.
- A-4 Notes are ordered by (start_s, duration_s); notes of one voice must not overlap, also after
  quantisation to the beat grid.
- A-5 Voices are written in sorted id order; header fields beyond metadata, audio and
  BPM/GAP are not produced.
"""

import argparse
import json
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from usn import codec, songmodel

SCHEMA = "usn.strands/0"
STAMP = "usn.assemble/0-prototype"
LINE_GAP_BEATS = 3
OVERLAP_EPS_S = 1e-9
KINDS = ("normal", "golden", "freestyle", "rap", "rap-golden")
META_KEYS = ("title", "artist", "language", "year", "genre")

REASONS = {
    "RC-ASM-INPUT-INVALID": "input is not a usn.strands/0 object (type, shape or unknown field)",
    "RC-ASM-AUDIO-MISSING": "audio file name missing or empty",
    "RC-ASM-GRID-MISSING": "beat grid missing, empty or bpm/gap_s invalid",
    "RC-ASM-NO-NOTES": "no note events",
    "RC-ASM-NO-SYLLABLES": "no aligned syllables",
    "RC-ASM-NOTE-INVALID": "note event with invalid field or non-positive duration",
    "RC-ASM-SYLLABLE-INVALID": "syllable with invalid field or end <= start",
    "RC-ASM-CONFIDENCE-INVALID": "confidence is not a number in 0..1",
    "RC-ASM-NOTE-OVERLAP": "notes of one voice overlap (in seconds or after beat quantisation)",
    "RC-ASM-SYLLABLE-NO-NOTE": "syllable overlaps no note",
    "RC-ASM-NOTE-NO-SYLLABLE": "note overlaps no syllable",
    "RC-ASM-SYLLABLE-MULTI-NOTE": "syllable overlaps best with more than one note",
    "RC-ASM-MODEL-INVALID": "assembled model violates song model v0 (schema or invariant)",
}


@dataclass
class Reason:
    code: str
    message: str

    def as_dict(self) -> dict:
        return {"code": self.code, "severity": "fatal", "message": self.message}


@dataclass
class Result:
    reasons: list[Reason] = field(default_factory=list)
    model: dict | None = None
    confidence: list[dict] = field(default_factory=list)  # per note, model order

    @property
    def status(self) -> str:
        return "fatal" if self.reasons else "ok"

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "reasons": [r.as_dict() for r in self.reasons],
            "confidence": self.confidence,
            "model": self.model,
        }


def _num(v) -> bool:
    return (
        isinstance(v, int | float) and not isinstance(v, bool) and v == v and abs(v) != float("inf")
    )


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def _confidence(item: dict, what: str, res: Result) -> float | None:
    c = item.get("confidence")
    if c is not None and not (_num(c) and 0 <= c <= 1):
        res.reasons.append(Reason("RC-ASM-CONFIDENCE-INVALID", f"{what}: confidence {c!r}"))
    return c


def _items(data: dict, key: str, empty: str, res: Result) -> list[dict]:
    items = data.get(key)
    if items is None or items == []:
        res.reasons.append(Reason(empty, f"{key} is empty"))
        return []
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        res.reasons.append(Reason("RC-ASM-INPUT-INVALID", f"{key} must be a list of objects"))
        return []
    return items


def _voice(item: dict) -> str | None:
    v = item.get("voice", "P1")
    return v if isinstance(v, str) and v else None


def _read_notes(items: list[dict], res: Result) -> list[dict]:
    out = []
    for i, n in enumerate(items):
        what = f"notes[{i}]"
        voice, kind = _voice(n), n.get("kind", "normal")
        ok = (
            all(_num(n.get(k)) for k in ("start_s", "duration_s", "pitch"))
            and n["duration_s"] > 0
            and voice is not None
            and kind in KINDS
        )
        if not ok:
            res.reasons.append(Reason("RC-ASM-NOTE-INVALID", what))
            continue
        c = _confidence(n, what, res)
        start, dur = n["start_s"], n["duration_s"]
        out.append({"i": i, "voice": voice, "start": start, "end": start + dur, "dur": dur,
                    "pitch": n["pitch"], "kind": kind, "conf": c})  # fmt: skip
    return out


def _read_syllables(items: list[dict], res: Result) -> list[dict]:
    out = []
    for i, s in enumerate(items):
        what = f"syllables[{i}]"
        voice = _voice(s)
        ok = (
            all(_num(s.get(k)) for k in ("start_s", "end_s"))
            and s["end_s"] > s["start_s"]
            and isinstance(s.get("text"), str)
            and voice is not None
        )
        if not ok:
            res.reasons.append(Reason("RC-ASM-SYLLABLE-INVALID", what))
            continue
        c = _confidence(s, what, res)
        out.append({"i": i, "voice": voice, "start": s["start_s"], "end": s["end_s"],
                    "text": _nfc(s["text"]), "conf": c})  # fmt: skip
    return out


def _overlap(n: dict, s: dict) -> float:
    return min(n["end"], s["end"]) - max(n["start"], s["start"])


def _align(notes: list[dict], syls: list[dict], res: Result) -> None:
    """A-1: attach `syl` to every note; report unmatched or doubly matched items."""
    hits: dict[int, list[dict]] = {id(s): [] for s in syls}
    for n in notes:
        best = max(
            (s for s in syls if s["voice"] == n["voice"] and _overlap(n, s) > OVERLAP_EPS_S),
            key=lambda s: (_overlap(n, s), -s["start"]),
            default=None,
        )
        n["syl"] = best
        if best is None:
            res.reasons.append(Reason("RC-ASM-NOTE-NO-SYLLABLE", f"notes[{n['i']}]"))
        else:
            hits[id(best)].append(n)
    for s in syls:
        h = hits[id(s)]
        if not h:
            res.reasons.append(Reason("RC-ASM-SYLLABLE-NO-NOTE", f"syllables[{s['i']}]"))
        elif len(h) > 1:
            msg = f"syllables[{s['i']}] vs notes {sorted(n['i'] for n in h)}"
            res.reasons.append(Reason("RC-ASM-SYLLABLE-MULTI-NOTE", msg))


def _voice_lines(notes: list[dict], beat_s: float, gap_s: float, res: Result) -> list[dict]:
    """A-2/A-4: order, overlap checks (seconds and quantised beats), line split."""
    notes = sorted(notes, key=lambda n: (n["start"], n["dur"]))
    lines: list[list[dict]] = []
    prev = None
    for n in notes:
        n["beat"] = round((n["start"] - gap_s) / beat_s)
        # Round the end like the start: rounding is monotonic, so notes disjoint in seconds stay
        # disjoint in beats (a rounded duration let the tail of one note reach the next).
        n["len"] = max(1, round((n["start"] + n["dur"] - gap_s) / beat_s) - n["beat"])
        if prev is not None and (
            n["start"] < prev["end"] - songmodel.TOLERANCE_S
            or n["beat"] < prev["beat"] + prev["len"]
        ):
            res.reasons.append(
                Reason("RC-ASM-NOTE-OVERLAP", f"notes[{prev['i']}] / notes[{n['i']}]")
            )
        if prev is None or n["beat"] - (prev["beat"] + prev["len"]) >= LINE_GAP_BEATS:
            lines.append([])
        lines[-1].append(n)
        prev = n
    return lines


def _combined(n: dict) -> float | None:
    cs = [c for c in (n["conf"], n["syl"]["conf"]) if c is not None]  # A-3
    return min(cs) if cs else None


def assemble(data) -> Result:
    """Strand-output dict -> Result (model of origin "auto" only when no reason is raised)."""
    res = Result()
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        res.reasons.append(
            Reason("RC-ASM-INPUT-INVALID", f"expected an object with schema {SCHEMA!r}")
        )
        return res
    unknown = set(data) - {"schema", "metadata", "audio", "beat_grid", "notes", "syllables"}
    meta = data.get("metadata") or {}
    if unknown or not isinstance(meta, dict) or set(meta) - set(META_KEYS):
        res.reasons.append(Reason("RC-ASM-INPUT-INVALID", f"unknown fields: {sorted(unknown)}"))
    audio = data.get("audio")
    if not isinstance(audio, str) or not audio:
        res.reasons.append(Reason("RC-ASM-AUDIO-MISSING", "audio"))
    grid = data.get("beat_grid")
    bpm = grid.get("bpm") if isinstance(grid, dict) else None
    gap_s = grid.get("gap_s") if isinstance(grid, dict) else None
    if not (_num(bpm) and bpm > 0 and _num(gap_s)):
        res.reasons.append(Reason("RC-ASM-GRID-MISSING", f"beat_grid {grid!r}"))
    notes = _read_notes(_items(data, "notes", "RC-ASM-NO-NOTES", res), res)
    syls = _read_syllables(_items(data, "syllables", "RC-ASM-NO-SYLLABLES", res), res)
    if res.reasons:
        return res
    _align(notes, syls, res)
    beat_s = 15.0 / bpm
    voices = {}
    for vid in sorted({n["voice"] for n in notes}):
        voices[vid] = _voice_lines([n for n in notes if n["voice"] == vid], beat_s, gap_s, res)
    if res.reasons:
        return res
    model = {
        "schema": "usn.song-model/0",
        "metadata": {k: (_nfc(v) if isinstance(v, str) else v) for k, v in
                     {k: meta.get(k) for k in META_KEYS}.items()},  # fmt: skip
        "media": {"audio": _nfc(audio), "accompaniment": None, "video": None, "cover": None},
        "timing": {"bpm": bpm, "beat_s": beat_s, "gap_s": gap_s, "start_s": None, "end_s": None,
                   "video_gap_s": None, "preview_start_s": None, "medley": None},  # fmt: skip
        "voices": [
            {
                "id": vid,
                "lines": [
                    {"notes": [
                        {"start_s": n["start"], "duration_s": n["dur"], "start_beat": None,
                         "duration_beat": None, "pitch": n["pitch"], "kind": n["kind"],
                         "text": n["syl"]["text"], "confidence": _combined(n)}
                        for n in line
                    ]}
                    for line in lines
                ],
            }
            for vid, lines in voices.items()
        ],
        "segments": [],
        "provenance": {"origin": "auto", "stamp": STAMP, "source": None},
    }  # fmt: skip
    if errs := songmodel.verify_model(model):
        res.reasons.append(Reason("RC-ASM-MODEL-INVALID", "; ".join(errs[:3])))
        return res
    res.model = model
    res.confidence = [
        {"voice": vid, "start_s": n["start"], "note": n["conf"], "syllable": n["syl"]["conf"],
         "combined": _combined(n)}
        for vid, lines in voices.items() for line in lines for n in line
    ]  # fmt: skip
    return res


def export(res: Result) -> bytes | None:
    """Classic .txt through the reference writer; None when assembly raised a reason."""
    return None if res.model is None else codec.write(res.model)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-assemble", description=__doc__.split("\n")[0])
    ap.add_argument("strands", type=Path, help="usn.strands/0 JSON file")
    ap.add_argument(
        "--out", type=Path, help="write the classic .txt here (outside the repo, ADR-0021)"
    )
    a = ap.parse_args(argv)
    try:
        data = json.loads(a.strands.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        data = e
    res = assemble(data)
    if a.out and (txt := export(res)) is not None:
        a.out.write_bytes(txt)
    report = res.as_dict() | {"model": None}
    print(json.dumps(report, indent=2))
    return 0 if res.model else 1


if __name__ == "__main__":
    sys.exit(main())
