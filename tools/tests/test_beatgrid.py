# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.beatgrid: known answers on generated click and pulse audio (SP-A2.4, DR-TE08)."""

import json

import numpy as np
import pytest

from usn import assemble, audio, beatgrid, codec

R = 16000
BEAT_TOL_S = 0.010  # beat times on clean audio
TEMPO_TOL = 0.005  # relative


def train(bpm, dur=14.0, offset=0.3, kind="click", accent=None):
    """Pulse train: first beat at `offset`; silent before it (silent lead-in = large offset)."""
    x = np.zeros(round(dur * R))
    p = 60 / bpm
    for n, t in enumerate(np.arange(offset, dur - 0.1, p)):
        a = accent if accent and n % 2 else 1.0
        i = round(t * R)
        if kind == "click":
            x[i : i + 3] = a * np.array([0.9, -0.9, 0.9])
        else:  # 40 ms 1 kHz tone burst, 5 ms attack
            m = round(0.04 * R)
            env = np.minimum(np.arange(m) / (0.005 * R), 1.0)
            x[i : i + m] += a * 0.6 * env * np.sin(2 * np.pi * 1000 * np.arange(m) / R)
    return x


def check(res, bpm, offset):
    assert res.status == "ok", res.reasons
    assert abs(res.tempo_bpm / bpm - 1) <= TEMPO_TOL
    p = 60 / bpm
    for b in res.beat_times_s:  # every reported beat lies on the true grid
        d = (b - offset) % p
        assert min(d, p - d) <= BEAT_TOL_S
    assert abs(res.first_beat_s - offset) <= BEAT_TOL_S or res.first_beat_s > offset
    assert res.confidence >= 0.9


@pytest.mark.parametrize("bpm", [75, 100, 120, 150, 174])
@pytest.mark.parametrize("kind", ["click", "pulse"])
def test_known_tempo_with_offset(bpm, kind):
    res = beatgrid.estimate(train(bpm, offset=0.37, kind=kind), R)
    check(res, bpm, 0.37)
    assert abs(res.first_beat_s - 0.37) <= BEAT_TOL_S


@pytest.mark.parametrize("kind", ["click", "pulse"])
def test_silent_lead_in(kind):
    res = beatgrid.estimate(train(110, dur=18.0, offset=4.2, kind=kind), R)
    check(res, 110, 4.2)
    assert abs(res.first_beat_s - 4.2) <= BEAT_TOL_S  # lead-in is not part of the grid
    assert res.beat_grid["gap_s"] == res.first_beat_s


def test_half_tempo_is_reported_not_resolved():
    res = beatgrid.estimate(train(120), R)
    assert "half" in res.ambiguity  # a 120 BPM pulse supports 60 BPM equally
    assert {c["reading"] for c in res.candidates} == {"reported", "half", "double"}
    half = next(c for c in res.candidates if c["reading"] == "half")
    assert abs(half["bpm"] - 60) < 1


def test_accented_pulse_reports_both_tempi():
    # Every second beat is weak: 2-beat periodicity may win, the true beat stays a candidate.
    res = beatgrid.estimate(train(140, accent=0.45), R)
    assert res.status == "ok"
    truth_seen = [
        c["bpm"] for c in res.candidates if c["score"] >= 0.6 * res.candidates[0]["score"]
    ]
    assert any(abs(b / 140 - 1) <= 0.01 for b in truth_seen + [res.tempo_bpm])
    assert res.ambiguity
    assert abs(res.tempo_bpm / 140 - 1) <= 0.01 or abs(res.tempo_bpm / 70 - 1) <= 0.01


@pytest.mark.parametrize("name", ["silence", "tone", "noise"])
def test_no_pulse_is_explicit_no_grid(name):
    n = 12 * R
    x = {
        "silence": np.zeros(n),
        "tone": 0.5 * np.sin(2 * np.pi * 440 * np.arange(n) / R),
        "noise": np.random.default_rng(7).normal(0, 0.1, n),
    }[name]
    res = beatgrid.estimate(x, R)
    assert res.status == "no-grid" and res.beat_grid is None and res.beat_times_s == []
    assert res.reasons and res.reasons[0]["code"] in beatgrid.REASONS


def test_too_short_input():
    assert beatgrid.estimate(np.zeros(R // 2), R).reasons[0]["code"] == "RC-BG-INPUT-INVALID"


def test_wav_cli(tmp_path, capsys):
    x = train(120, dur=8.0)
    audio.write_wav(tmp_path / "m.wav", [list(x)], R)
    assert beatgrid.main([str(tmp_path / "m.wav")]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "ok" and abs(out["tempo_bpm"] / 120 - 1) <= TEMPO_TOL
    assert beatgrid.main([str(tmp_path / "missing.wav")]) == 1


def test_roundtrip_through_assemble_and_codec_keeps_notes_within_quantisation():
    """KPI-16: notes on the true grid, exported with the estimated grid, stay within one step."""
    bpm, offset = 126, 0.41
    res = beatgrid.estimate(train(bpm, offset=offset), R)
    assert res.status == "ok"
    p = 60 / bpm
    notes = [(offset + p * (2 * i + 0.5), p) for i in range(8)]  # start on the true half-beat
    data = {
        "schema": assemble.SCHEMA, "audio": "mix.wav", "metadata": {"title": "T", "artist": "A"},
        "beat_grid": res.beat_grid,
        "notes": [{"start_s": s, "duration_s": d, "pitch": 60 + i}
                  for i, (s, d) in enumerate(notes)],
        "syllables": [{"start_s": s, "end_s": s + d, "text": f"s{i}"}
                      for i, (s, d) in enumerate(notes)],
    }  # fmt: skip
    a = assemble.assemble(data)
    assert a.status == "ok", a.reasons
    parsed = codec.parse(assemble.export(a))
    assert parsed.status == "ok", parsed.reasons
    step = 15 / res.beat_grid["bpm"]
    got = [n for v in parsed.model["voices"] for ln in v["lines"] for n in ln["notes"]]
    assert len(got) == len(notes)
    for n, (s, _) in zip(got, notes, strict=True):
        assert abs(n["start_s"] - s) <= step / 2 + 0.003
