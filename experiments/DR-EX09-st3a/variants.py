# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX09 iteration 2 (WP-M2-25) variants as pure functions on onset times (disposable, ADR-0022).

All constants are [PROPOSAL] values fixed in README.md before the sample was scored; none is tuned.
Onsets are seconds, one per syllable in lyric order, None = unplaced. `ruled[i]` marks a syllable
without acoustic evidence placed by the rule of ctc_align.py. `notes` are ST2 note onsets.
"""

import math
import re
from bisect import bisect_left

from usn.syllabify import syllabify_word

SNAP_S = 0.15  # snap window
GAP_S = 0.05  # a note onset used for a continuation lies at least this far from its neighbours
HOLD_S = 2.0  # largest step from one syllable to the note onset of its continuation
STEP_S = 0.5  # ctc_align.STEP_S
OFFSET_RANGE_S, OFFSET_STEP_S = 1.0, 0.01
OFFSET_MATCH_S = 0.05
OFFSET_MIN_S = 0.10  # smaller shifts are never applied
OFFSET_GAIN = 1.25  # matches at the best shift against matches without shift


def nearest(notes: list[float], t: float) -> float | None:
    """Value of the sorted list closest to t (the earlier one on a tie)."""
    i = bisect_left(notes, t)
    around = notes[max(0, i - 1) : i + 1]
    return min(around, key=lambda x: abs(x - t)) if around else None


def snap(onsets: list, ruled: list, notes: list[float]) -> list:
    """Move each text syllable to the nearest note onset within SNAP_S, if that keeps it strictly
    after the previous result and before the next original onset."""
    notes = sorted(notes)
    out, prev = list(onsets), -math.inf
    for i, t in enumerate(onsets):
        if t is None:
            continue
        if not ruled[i]:
            n = nearest(notes, t)
            after = onsets[i + 1] if i + 1 < len(onsets) else None
            fits = n is not None and abs(n - t) <= SNAP_S
            if fits and prev < n and (after is None or n < after):
                out[i] = n
        prev = out[i]
    return out


def fill(onsets: list, ruled: list, notes: list[float]) -> list:
    """Place each run of ruled syllables on the following note onsets, in order, before the next
    text syllable; those left without a note keep the spacing rule, counted from the last one."""
    notes = sorted(notes)
    out, i = list(onsets), 0
    while i < len(out):
        if not ruled[i]:
            i += 1
            continue
        j = i
        while j < len(out) and ruled[j]:
            j += 1
        last = out[i - 1]
        end = out[j] if j < len(out) and out[j] is not None else math.inf
        m = i
        while m < j:
            k = bisect_left(notes, last + GAP_S)
            if k == len(notes) or notes[k] >= end - GAP_S or notes[k] - last > HOLD_S:
                break
            out[m] = last = notes[k]
            m += 1
        if m > i:
            step = STEP_S if end == math.inf else min((end - last) / (j - m + 1), STEP_S)
            for r in range(m, j):
                out[r] = last + (r - m + 1) * step
        i = j
    return out


def offset(onsets: list, ruled: list, notes: list[float]) -> float:
    """Global shift (s, to add to every onset) of one song, from the agreement of the text-syllable
    onsets with the note onsets; 0.0 unless the check is clear. No reference is used."""
    notes = sorted(notes)
    text = [t for t, r in zip(onsets, ruled, strict=True) if t is not None and not r]
    if not notes or not text:
        return 0.0

    def score(d: float) -> tuple[int, float]:
        """(matched onsets, summed distance of the matched ones)."""
        dist = [abs(nearest(notes, t + d) - (t + d)) for t in text]
        hit = [x for x in dist if x <= OFFSET_MATCH_S + 1e-9]
        return len(hit), sum(hit)

    n = round(OFFSET_RANGE_S / OFFSET_STEP_S)
    scores = {k * OFFSET_STEP_S: score(k * OFFSET_STEP_S) for k in range(-n, n + 1)}
    # most matches, then the closest fit, then the smallest shift
    best = min(scores, key=lambda d: (-scores[d][0], round(scores[d][1], 9), abs(d)))
    if abs(best) < OFFSET_MIN_S - 1e-9 or scores[best][0] < OFFSET_GAIN * score(0.0)[0]:
        return 0.0
    return best


def shift(onsets: list, d: float) -> list:
    return [None if t is None else t + d for t in onsets]


def plain_lyrics(lines: list, lang: str) -> tuple[list, list]:
    """Timed-text lines -> (plain-lyrics syllable lines through usn.syllabify, per input syllable
    the index of the plain syllable that starts at the same character, or None).

    Words and line breaks are kept; the author's syllable split and continuation marks `~` are
    removed. A plain syllable that starts a word carries a leading space (as in the .txt)."""
    words: list = []  # per line: words, each a list of (input syllable index, characters)
    k = 0
    for line in lines:
        row, cur = [], []
        for text in line:
            first = True
            for part in re.split(r"(\s+)", text.replace("~", "")):
                if part.isspace():
                    if cur:
                        row.append(cur)
                        cur = []
                elif part:
                    cur.append((k if first else None, part))
                    first = False
            k += 1
        if cur:
            row.append(cur)
        words.append(row)
    out, same, count = [], [None] * k, 0
    for row in words:
        line_out = []
        for word in row:
            starts, pos = {}, 0
            for n, syl in enumerate(syllabify_word("".join(p for _, p in word), lang)):
                starts[pos] = count
                line_out.append(syl if n else " " + syl)
                count += 1
                pos += len(syl)
            pos = 0
            for index, part in word:
                if index is not None:
                    same[index] = starts.get(pos)
                pos += len(part)
        out.append(line_out)
    return out, same
