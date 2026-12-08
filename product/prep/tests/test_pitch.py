# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Phrase-register correction: duration weighting, boundaries and unchanged pitch class."""

from usn_prep.pitch import correct_register


def note(a, b, p):
    return {"onset_s": a, "offset_s": b, "pitch": p, "pitch_midi": float(p), "confidence": 0.8}


def test_register_uses_duration_not_note_count():
    notes = [note(0, 2, 60)] + [note(2 + i * 0.1, 2.1 + i * 0.1, 72) for i in range(10)]
    got = correct_register(notes)
    assert {n["pitch"] for n in got} == {60}
    assert notes[-1]["pitch"] == 72  # input remains available for diagnostics
    for a, b in zip(notes, got, strict=True):
        assert (a["pitch"] - b["pitch"]) % 12 == 0
        assert a["onset_s"] == b["onset_s"] and a["offset_s"] == b["offset_s"]
        assert a["confidence"] == b["confidence"]
        assert b["pitch_midi"] == b["pitch"]


def test_register_preserves_phrase_boundaries_and_small_leaps():
    notes = [note(0, 2, 60), note(2, 2.2, 67), note(3, 5, 72)]
    assert correct_register(notes) == notes
    assert correct_register([]) == []
    assert correct_register([note(0, 1, 72)]) == [note(0, 1, 72)]


def test_register_treats_octaves_symmetrically_and_has_no_absolute_target():
    notes = [note(0, 2, 72), note(2, 2.2, 60)]
    assert [n["pitch"] for n in correct_register(notes)] == [72, 72]
    shifted = [n | {"pitch": n["pitch"] + 12, "pitch_midi": n["pitch_midi"] + 12} for n in notes]
    assert [n["pitch"] for n in correct_register(shifted)] == [84, 84]
