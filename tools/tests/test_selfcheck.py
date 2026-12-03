# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.selfcheck: invariants hold on DS-FIX-style notes, fail on a broken metric, refuse DS-HO."""

import math

import pytest

from usn import metrics, selfcheck


def notes(pitches=(60, 62, 64, 65), step=0.5, dur=0.4):
    return [
        {"voice": 0, "line": i // 2, "pitch": p, "kind": "normal"}
        | {"onset_s": 1.0 + i * step, "offset_s": 1.0 + i * step + dur}
        for i, p in enumerate(pitches)
    ]


def test_invariants_hold():
    ref = notes()
    assert selfcheck.check_k2(ref)
    assert selfcheck.check_k3(ref, 300.0)
    assert selfcheck.check_k4(ref)


def test_vli_invariants_on_a_tone():
    rate, ref = 16000, notes(pitches=(69,), dur=1.0)
    mix = [math.sin(2 * math.pi * 440 * k / rate) for k in range(3 * rate)]
    assert selfcheck.check_k1(ref, mix, rate) is True
    assert selfcheck.check_k1([], mix, rate) is None


def test_broken_metric_is_detected(monkeypatch):
    monkeypatch.setattr(metrics, "fold", lambda semitones: semitones)  # no octave folding
    assert not selfcheck.check_k2(notes())


def test_held_out_is_refused():
    with pytest.raises(ValueError, match="DS-DEV only"):
        selfcheck.evaluate({}, {"split": "ho", "kpi": "SP-K2"})
