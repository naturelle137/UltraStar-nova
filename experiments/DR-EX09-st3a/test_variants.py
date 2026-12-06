# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known-answer tests of variants.py on invented data (disposable spike, not part of the gate):
uv run --project tools pytest experiments/DR-EX09-st3a/test_variants.py"""

import variants as v


def test_snap_within_window_and_monotone():
    got = v.snap([1.0, 1.2, 3.0, None], [False] * 4, [1.1, 3.5])
    assert got == [1.1, 1.2, 3.0, None]  # 1.2 may not reuse 1.1; 3.5 is outside the window
    assert v.snap([1.0, 1.05], [False, False], [1.1]) == [1.0, 1.1]  # not past the next onset
    assert v.snap([1.0], [True], [1.1]) == [1.0]


def test_fill_uses_notes_in_order_then_rule():
    onsets, ruled = [1.0, 1.5, 2.0, 5.0], [False, True, True, False]
    assert v.fill(onsets, ruled, [1.0, 1.8, 2.6, 5.0]) == [1.0, 1.8, 2.6, 5.0]
    assert v.fill(onsets, ruled, [1.8]) == [1.0, 1.8, 2.3, 5.0]  # second: rule from the first
    assert v.fill(onsets, ruled, [4.0]) == onsets  # further than HOLD_S: L1 rule kept
    assert v.fill([1.0, 1.5], [False, True], [1.02, 1.7]) == [1.0, 1.7]


def test_offset_only_when_clear():
    notes = [float(i) * 1.7 for i in range(1, 30)]
    late = [t + 0.4 for t in notes]
    assert round(v.offset(late, [False] * len(late), notes), 2) == -0.4
    assert v.offset(notes, [False] * len(notes), notes) == 0.0
    assert v.offset(notes, [False] * len(notes), []) == 0.0


def test_plain_lyrics_positions():
    lines = [["Hel", "lo", "~", " wor", "ld~"], ["a ", "gain"]]
    plain, same = v.plain_lyrics(lines, "en")
    assert plain == [[" Hel", "lo", " world"], [" a", " gain"]]
    assert same == [0, 1, None, 2, None, 3, 4]
