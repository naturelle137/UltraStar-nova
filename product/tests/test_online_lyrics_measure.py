# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Normalised WER and silent lines of `measure_online_lyrics.py` (#879): notation is no error,
another word is one, on both sides alike. Synthetic text only."""

import pytest

import measure_online_lyrics as m


@pytest.mark.parametrize(
    "language,one,other",
    [
        ("en", "I should've known, can't you see?", "i should have known can not you see"),
        ("en", "She’s lovin' it 'cause we're gonna", "she is loving it because we are going to"),
        ("en", "um brel la under my e-mail", "umbrella under my email"),
        ("en", "21 guns", "twenty-one guns"),
        ("de", "Gibt's das? Ich hab' 'ne Idee", "gibt es das ich habe eine idee"),
        ("de", "21 Grad", "einundzwanzig grad"),
        ("de", "heut' Nacht schlaf' ich", "heut Nacht schlaf ich"),
        ("de", "heut' Nacht schlaf' ich", "heute nacht schlafe ich"),
        ("en", "lovin' you", "lovin you"),
    ],
)
def test_notation_is_no_error_in_either_direction(language, one, other):
    a, b = m.normal(one, language), m.normal(other, language)
    assert m.wer(a, b, m.MAX_JOIN) == 0 and m.wer(b, a, m.MAX_JOIN) == 0


def test_other_words_stay_errors():
    ref = m.normal("the ball's in my court", "en")
    assert m.errors(ref, m.normal("the balls in your court now", "en"), m.MAX_JOIN) == {
        "missing": 0,
        "wrong": 1,
        "extra": 1,
    }
    # without the apostrophe nothing marks an elision: a different word
    assert m.wer(m.normal("heut", "de"), m.normal("heute", "de"), m.MAX_JOIN) == 1.0
    assert m.wer(["ab", "cd"], ["abc"], m.MAX_JOIN) == 1.0  # other letters: no join
    assert m.errors(["a", "b"], [], m.MAX_JOIN) == {"missing": 2, "wrong": 0, "extra": 0}


def test_silent_counts_shown_spans_that_overlap_nothing_sung():
    sung = [(10.0, 12.0)]
    assert m.silent(sung, [(9.0, 9.6), (11.0, 11.5), (12.4, 13.0), (20.0, 21.0), (1.0, 9.4)]) == 2
