# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.align: training-free known-lyrics alignment baseline by monotone DP (SP-A3.1, DR-EX09).

Baseline value for KPI-G30 (A3): no model, no line-count match between note groups and lyric
lines (the case `usn.pipeline` reports as `line_count_mismatch`). Run:
`python -m usn.align in.json` (JSON to stdout). Tooling only: no maturity credit, no
product-stack choice (DR-AD01).

Input (`usn.align-in/0`): `{"lines": [{"syllables": [str, ...]}, ...], "notes": [note, ...]}`.
A note is a DR-IF01 / ST2 note event as dict with `onset_s`, `offset_s`; other keys are ignored,
so the note groups of the caller play no role. Notes are sorted by (onset, offset); notes with
non-positive duration are dropped and counted in `invalid_notes`.

Output (`usn.align-out/0`): `{"aligned": [...], "syllables": [...], "cost", "invalid_notes",
"flags"}`.
- `aligned`: one entry per syllable in lyric order, directly usable as `aligned` of
  `metrics.sp_k4_song`: None (syllable unplaced) or `{"onset_s", "offset_s", "text", "line",
  "level": "syllable"}` (onset/offset of the note the syllable sits on).
- `syllables[k]`: `index`, `line`, `text`, `placed`, `note` (index in the sorted valid notes or
  None), `flags` (`no_evidence` for an unplaced syllable).
- `flags` (song): `no_notes`, `no_lyrics`, `notes_exceed_syllables`, `syllables_exceed_notes`.

Model: every syllable is matched to at most one note; matched notes strictly increase (monotone,
syllable order = note order). Moves per DP cell (i syllables, j notes consumed): match syllable i
to note j, skip note j, leave syllable i unplaced. Total cost is minimised; ties are broken by
the fixed move priority unplaced > match > skip (a missing syllable
sits as late as possible), so the result is deterministic. Cost terms:
- unplaced syllable: UNPLACED_COST (missing notes: the syllable has no evidence).
- skipped note: MELISMA_SKIP_COST when it starts within MELISMA_GAP_S after the previous note
  ended (a continuation of a held syllable: melisma), else EXTRA_SKIP_COST (stray note).
- pause before a matched note (gap to the previous note, overlaps count as 0, capped at
  PAUSE_CAP_S so an instrumental gap costs a bounded amount): IN_LINE_PAUSE_RATE per second
  inside a line, LINE_START_PAUSE_RATE per second before the first syllable of a line (pauses
  at line ends are expected and nearly free); a non-first line start without a pause of at least
  LINE_PAUSE_MIN_S costs NO_BREAK_COST; matching a note that starts within MELISMA_GAP_S of
  the previous one adds TIE_BREAK (the earliest of contiguous notes carries the syllable).
- matching a note shorter than SHORT_NOTE_S adds SHORT_NOTE_COST (a stray fragment is a poor
  syllable carrier).
- unplaced syllable before note j that is followed by an in-line syllable: the pause before j
  is rebated (in-line rate, beyond REBATE_MIN_S), because the missing syllable explains it.

Prototype assumptions (the specs leave these open) [PROPOSAL]: all cost constants below; the
pause is measured to the previous note whether it was matched or skipped; no textual or
pitch evidence is used (a syllable cannot choose among equally cheap notes); the DP is
O(syllables x notes) in time and memory (bytes). Runtime on a synthetic 5-minute song (about
900 syllables, 1000 notes) is stated in `tests/test_align.py` (bound asserted there).
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

UNPLACED_COST = 3.0  # [PROPOSAL]
MELISMA_SKIP_COST = 0.3  # [PROPOSAL]
EXTRA_SKIP_COST = 2.0  # [PROPOSAL]
MELISMA_GAP_S = 0.05  # [PROPOSAL]
IN_LINE_PAUSE_RATE = 1.0  # [PROPOSAL] cost per second
LINE_START_PAUSE_RATE = 0.05  # [PROPOSAL]
PAUSE_CAP_S = 2.0  # [PROPOSAL]
LINE_PAUSE_MIN_S = 0.1  # [PROPOSAL]
NO_BREAK_COST = 0.5  # [PROPOSAL]
REBATE_MIN_S = 0.2  # [PROPOSAL]
SHORT_NOTE_S = 0.1  # [PROPOSAL]
SHORT_NOTE_COST = 0.5  # [PROPOSAL]
TIE_BREAK = 0.01  # [PROPOSAL] earliest of contiguous notes carries the syllable

_MATCH, _SKIP, _UNPLACED = 1, 2, 3


def _entry(text: str, note: dict, line: int) -> dict:
    return {
        "onset_s": note["onset_s"],
        "offset_s": note["offset_s"],
        "text": text,
        "line": line,
        "level": "syllable",
    }


def align(lines: Sequence[Sequence[str]], notes: Sequence[dict]) -> dict:
    """Align `lines` (syllables per line) to ST2 `notes` by monotone DP."""
    valid = sorted(
        (n for n in notes if n["offset_s"] > n["onset_s"]),
        key=lambda n: (n["onset_s"], n["offset_s"]),
    )
    syl = [(li, s) for li, line in enumerate(lines) for s in line]
    first = {}  # syllable index -> True for the first syllable of a line
    for k, (li, _) in enumerate(syl):
        first.setdefault(li, k)
    starts = set(first.values())
    s_n, n_n = len(syl), len(valid)

    short = [n["offset_s"] - n["onset_s"] < SHORT_NOTE_S for n in valid]
    skip = []
    pause = []
    for j, n in enumerate(valid):
        p = max(0.0, n["onset_s"] - valid[j - 1]["offset_s"]) if j else 0.0
        pause.append(p)
        skip.append(MELISMA_SKIP_COST if j and p <= MELISMA_GAP_S else EXTRA_SKIP_COST)

    def match_cost(i: int, j: int) -> float:
        p = pause[j]
        rate = LINE_START_PAUSE_RATE if i in starts else IN_LINE_PAUSE_RATE
        c = rate * min(p, PAUSE_CAP_S) + (TIE_BREAK if p <= MELISMA_GAP_S else 0.0)
        if short[j]:
            c += SHORT_NOTE_COST
        if i in starts and i > 0 and j > 0 and p < LINE_PAUSE_MIN_S:
            c += NO_BREAK_COST
        return c

    def unplaced_cost(i: int, j: int) -> float:
        # a syllable left unplaced just before note j explains a pause before j
        # that the next in-line syllable would otherwise pay for
        rebate = 0.0
        if j < n_n and i + 1 < s_n and i not in starts and i + 1 not in starts:
            rebate = IN_LINE_PAUSE_RATE * max(0.0, min(pause[j], PAUSE_CAP_S) - REBATE_MIN_S)
        return UNPLACED_COST - rebate

    width = n_n + 1
    back = bytearray((s_n + 1) * width)
    prev = [0.0] * width
    for j in range(1, width):
        prev[j] = prev[j - 1] + skip[j - 1]
        back[j] = _SKIP
    for i in range(1, s_n + 1):
        cur = [0.0] * width
        cur[0] = prev[0] + unplaced_cost(i - 1, 0)
        back[i * width] = _UNPLACED
        for j in range(1, width):
            best, mv = prev[j] + unplaced_cost(i - 1, j), _UNPLACED
            c = prev[j - 1] + match_cost(i - 1, j - 1)
            if c < best:
                best, mv = c, _MATCH
            c = cur[j - 1] + skip[j - 1]
            if c < best:
                best, mv = c, _SKIP
            cur[j] = best
            back[i * width + j] = mv
        prev = cur
    cost = prev[n_n]

    placed: dict[int, int] = {}
    i, j = s_n, n_n
    while i or j:
        mv = back[i * width + j]
        if mv == _MATCH:
            placed[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif mv == _SKIP:
            j -= 1
        else:
            i -= 1

    aligned, rows = [], []
    for k, (li, text) in enumerate(syl):
        nj = placed.get(k)
        aligned.append(None if nj is None else _entry(text, valid[nj], li))
        rows.append(
            {
                "index": k,
                "line": li,
                "text": text,
                "placed": nj is not None,
                "note": nj,
                "flags": [] if nj is not None else ["no_evidence"],
            }
        )
    flags = []
    if not syl:
        flags.append("no_lyrics")
    if not valid:
        flags.append("no_notes")
    if syl and valid and n_n > s_n:
        flags.append("notes_exceed_syllables")
    if syl and valid and s_n > n_n:
        flags.append("syllables_exceed_notes")
    return {
        "schema": "usn.align-out/0",
        "aligned": aligned,
        "syllables": rows,
        "cost": cost,
        "invalid_notes": len(notes) - n_n,
        "flags": flags,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.align", description=__doc__.split("\n")[0])
    ap.add_argument("input", type=Path, help="usn.align-in/0 JSON")
    a = ap.parse_args(argv)
    try:
        doc = json.loads(a.input.read_text())
        out = align([ln["syllables"] for ln in doc["lines"]], doc["notes"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"usn.align: {e}", file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
