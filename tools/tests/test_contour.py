# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import random

import numpy as np

from usn import contour, fixtures, metrics

SR = fixtures.SAMPLE_RATE


def _render(tmp_path, name, notes, total_s, vib=0.0, noise=None):
    """notes: (start_s, end_s, midi); returns the WAV path (generated, never committed)."""
    buf = [0.0] * int(total_s * SR)
    for t0, t1, midi in notes:
        fixtures._add_note(
            buf, int(t0 * SR), int(t1 * SR), 440.0 * 2 ** ((midi - 69) / 12), (1, 2, 3), vib
        )
    if noise is not None:
        rng = random.Random(noise)
        buf = [0.1 * rng.gauss(0, 1) for _ in buf]
    path = tmp_path / f"{name}.wav"
    fixtures._write_wav(path, fixtures._pcm_bytes(buf))
    return path


def _check(res, truth, tol_s=0.08):
    assert len(res["notes"]) == len(truth)
    for n, (t0, t1, midi) in zip(res["notes"], truth, strict=True):
        assert n["pitch"] == midi
        assert abs(n["onset_s"] - t0) < tol_s
        assert abs(n["offset_s"] - t1) < tol_s
        assert 0.5 <= n["confidence"] <= 1.0  # clean synthetic tones are confident


def _truth(notes):
    return [{"onset_s": a, "offset_s": b, "pitch": m} for a, b, m in notes]


def test_steady_and_repeated_notes_with_gap(tmp_path):
    notes = [(0.3, 0.9, 57), (1.1, 1.7, 64), (1.9, 2.5, 64)]
    res = contour.contour(_render(tmp_path, "steady", notes, 2.9))
    _check(res, notes)
    assert any(
        r["reason"] == "unvoiced" and 1.7 < r["start_s"] + 0.05 < 2.0
        for r in res["unreliable_regions"]
    )
    assert res["frames"][0]["f0_hz"] is None


def test_pitch_step_and_vibrato(tmp_path):
    step = [(0.3, 1.0, 60), (1.0, 1.7, 65)]
    res = contour.contour(_render(tmp_path, "step", step, 2.0))
    assert [n["pitch"] for n in res["notes"]] == [60, 65]
    assert abs(res["notes"][1]["onset_s"] - 1.0) < 0.1
    vib = [(0.3, 1.5, 62)]
    res = contour.contour(_render(tmp_path, "vib", vib, 1.8, vib=0.5))
    _check(res, vib)


def test_silence_and_noise_yield_no_notes(tmp_path):
    silent = contour.contour(_render(tmp_path, "silence", [], 1.0))
    assert silent["notes"] == []
    assert silent["unreliable_regions"][0]["reason"] == "unvoiced"
    noisy = contour.contour(_render(tmp_path, "noise", [], 1.0, noise=3))
    # Known cost of the voicing-decision gate: pYIN calls some noise frames voiced, so short notes
    # can appear; their confidence marks them, and the old probability gate still removes them.
    assert all(n["confidence"] < 0.1 for n in noisy["notes"])
    gated = contour.contour(tmp_path / "noise.wav", {"min_probability": 0.5})
    assert gated["notes"] == []
    assert noisy["unreliable_regions"]
    assert len(noisy["frames"]) > 10  # contour-only result stays usable


def test_default_gate_is_pyins_voicing_decision_plus_rms(tmp_path, monkeypatch):
    """Known answer: pYIN output fixed by hand. A low voicing probability does not reject a frame
    pYIN calls voiced; unvoiced frames and frames below the RMS gate stay rejected."""
    wav = _render(tmp_path, "gate", [(0.0, 1.0, 69)], 1.5)  # tone, then digital silence
    hop_s = contour.PARAMS["hop_length"] / contour.PARAMS["sample_rate"]

    def fake_pyin(y, **kw):
        n = 1 + len(y) // kw["hop_length"]
        t = np.arange(n) * hop_s
        voiced = (t < 0.4) | (t >= 0.6)  # includes the silent tail
        return np.where(voiced, 440.0, np.nan), voiced, np.full(n, 0.01)

    monkeypatch.setattr(contour.librosa, "pyin", fake_pyin)
    res = contour.contour(wav)
    assert [n["pitch"] for n in res["notes"]] == [69, 69]
    first, second = res["notes"]
    assert first["onset_s"] == 0.0
    assert abs(first["offset_s"] - 0.4) < 2 * hop_s
    assert abs(second["onset_s"] - 0.6) < 2 * hop_s
    assert 0.95 < second["offset_s"] < 1.1  # ends with the tone (RMS), although pYIN stays voiced
    assert first["confidence"] == 0.01
    assert contour.contour(wav, {"min_probability": 0.5})["notes"] == []


def test_short_voiced_run_is_listed_not_a_note(tmp_path):
    res = contour.contour(_render(tmp_path, "blip", [(0.3, 0.32, 60)], 0.8))
    assert res["notes"] == []


def test_metrics_run_on_output(tmp_path):
    notes = [(0.3, 0.9, 57), (1.1, 1.7, 64)]
    res = contour.contour(_render(tmp_path, "m", notes, 2.0))
    songs = [{"id": "s", "ref": _truth(notes), "gen": res["notes"]}]
    k2, k3 = metrics.sp_k2(songs), metrics.sp_k3(songs)
    assert k2["per_song"]["s"]["match"] > 0.8
    assert k3["per_song"]["s"]["n_matched"] == 2
    assert "verdict" not in json.dumps([k2, k3])


def test_cli_deterministic_and_stamped(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    wav = _render(tmp_path, "cli", [(0.3, 0.9, 60)], 1.3)
    out = tmp_path / "c.json"
    assert contour.main(["run", "--wav", str(wav), "--out", str(out)]) == 0
    first = out.read_bytes()
    assert contour.main(["run", "--wav", str(wav), "--out", str(out)]) == 0
    assert out.read_bytes() == first
    data = json.loads(first)
    assert data["stamp"]["parameters"] == contour.PARAMS
    assert len(data["stamp"]["parameters_sha256"]) == 64
    capsys.readouterr()
    escape = tmp_path.parent / "escape.json"
    assert contour.main(["run", "--wav", str(wav), "--out", str(escape)]) == 2
    assert contour.main(["run", "--wav", str(wav), "--out", str(wav)]) == 2
