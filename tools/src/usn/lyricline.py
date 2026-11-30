# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.lyricline: line-level lyric placement and note-informed syllable mapping (SP-F7, SP-A3.4).

Known lyrics, already split into syllables, are placed on ST2 note events without any
recognition model and without a hyphenation dictionary. Run: `python -m usn.lyricline in.json`
(JSON to stdout). Tooling only: no maturity credit, no product-stack choice (DR-AD01).

Input (`usn.lyricline-in/0`): `{"lines": [{"syllables": [str, ...], "notes": [note, ...]}, ...]}`.
A note is a DR-IF01 note event as dict: `onset_s`, `offset_s`, optional `confidence` (null or
absent = classic data). Notes of one line are those the caller assigned to it, in time order.

Output (`usn.lyricline-out/0`): `{"lines": [...], "aligned": [...]}`.
- `lines[i]`: `line`, `placed` (bool), `level` ("syllable" | "line" | None), `onset_s`,
  `offset_s` (None when not placed), `confidence` (0..1), `reduced` (bool), `flags` (list).
- `aligned`: one entry per syllable in input order, directly usable as `aligned` of
  `metrics.sp_k4_song`: None (syllable not placed) or `{"onset_s", "offset_s", "text", "line",
  "level"}`. Syllable-level lines yield one entry per syllable. A line-level fallback places
  only its first syllable (at the line start); the others stay None. No timing is invented.

Mapping rules:
- equal counts: syllable i -> note i (level "syllable").
- melisma (more notes than syllables) or more syllables than notes: the mapping is ambiguous,
  so fall back to line level (line onset = first note onset, offset = last note offset) and
  flag `melisma` / `syllables_exceed_notes`.
- empty line (no syllables): not placed, flag `empty_line`.
- line without notes: not placed, flag `no_notes`; no timing is invented.
- notes with non-positive duration or out of time order: not placed, flag `invalid_notes`.

Prototype assumptions (the specs leave these open) [PROPOSAL]:
- Syllable-level confidence = min of the note confidences (1.0 where all are classic/absent).
- Line-level confidence = LINE_CONFIDENCE (0.5), scaled by the minimum note confidence.
- `reduced` is true for every line not placed at syllable level (SP-F7 reduced display).
- Melisma is not resolved by guessing which syllable carries the extra notes.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

LINE_CONFIDENCE = 0.5  # [PROPOSAL]


def _valid(notes: Sequence[dict]) -> bool:
    prev = None
    for n in notes:
        if n["offset_s"] <= n["onset_s"] or (prev is not None and n["onset_s"] < prev):
            return False
        prev = n["offset_s"]
    return True


def _entry(text: str, on: float, off: float, line: int, level: str) -> dict:
    return {"onset_s": on, "offset_s": off, "text": text, "line": line, "level": level}


def place_line(index: int, syllables: Sequence[str], notes: Sequence[dict]) -> tuple[dict, list]:
    """Place one line: returns (line result, one aligned entry or None per syllable)."""
    res = {
        "line": index,
        "placed": False,
        "level": None,
        "onset_s": None,
        "offset_s": None,
        "confidence": 0.0,
        "reduced": True,
        "flags": [],
    }
    aligned: list[dict | None] = [None] * len(syllables)
    if not syllables:
        res["flags"].append("empty_line")
        return res, aligned
    if not notes:
        res["flags"].append("no_notes")
        return res, aligned
    if not _valid(notes):
        res["flags"].append("invalid_notes")
        return res, aligned
    conf = min((n.get("confidence") if n.get("confidence") is not None else 1.0) for n in notes)
    res |= {"placed": True, "onset_s": notes[0]["onset_s"], "offset_s": notes[-1]["offset_s"]}
    if len(syllables) == len(notes):
        res |= {"level": "syllable", "confidence": conf, "reduced": False}
        aligned = [
            _entry(s, n["onset_s"], n["offset_s"], index, "syllable")
            for s, n in zip(syllables, notes, strict=True)
        ]
    else:
        flag = "melisma" if len(notes) > len(syllables) else "syllables_exceed_notes"
        res |= {"level": "line", "confidence": LINE_CONFIDENCE * conf}
        res["flags"].append(flag)
        aligned[0] = _entry(syllables[0], res["onset_s"], res["offset_s"], index, "line")
    return res, aligned


def place(doc: dict) -> dict:
    """Place all lines of an `usn.lyricline-in/0` document."""
    lines, aligned = [], []
    for i, ln in enumerate(doc["lines"]):
        r, a = place_line(i, ln["syllables"], ln.get("notes", []))
        lines.append(r)
        aligned.extend(a)
    return {"schema": "usn.lyricline-out/0", "lines": lines, "aligned": aligned}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.lyricline", description=__doc__.split("\n")[0])
    ap.add_argument("input", type=Path, help="usn.lyricline-in/0 JSON")
    a = ap.parse_args(argv)
    try:
        out = place(json.loads(a.input.read_text()))
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"usn.lyricline: {e}", file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
