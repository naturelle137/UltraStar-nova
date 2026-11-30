# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers for SI-SDR / SDR: scale, noise level, orthogonality, silence, mismatch."""

import json

import numpy as np
import pytest

from usn import audio, sepmetrics

RATE = 8000


def sig(freq=440.0, n=RATE, amp=0.3):
    t = np.arange(n) / RATE
    return amp * np.sin(2 * np.pi * freq * t)


def test_scale_invariance_si_sdr_not_sdr():
    s = sig()
    half = sepmetrics.song_metrics(s, 0.5 * s + 0.01 * sig(1234.0), RATE, RATE)
    big = sepmetrics.song_metrics(s, 5.0 * s + 0.1 * sig(1234.0), RATE, RATE)
    assert half["si_sdr_db"] == pytest.approx(big["si_sdr_db"], abs=1e-9)
    assert half["sdr_db"] != pytest.approx(big["sdr_db"], abs=1.0)


def test_additive_noise_at_level():
    s = sig()
    noise = sig(1234.0)  # orthogonal to s over whole periods
    noise *= np.sqrt(np.sum(s**2) / np.sum(noise**2)) * 10 ** (-20 / 20)  # 20 dB below
    m = sepmetrics.song_metrics(s, s + noise, RATE, RATE)
    assert m["sdr_db"] == pytest.approx(20.0, abs=1e-6)
    assert m["si_sdr_db"] == pytest.approx(20.0, abs=1e-6)
    assert m["reasons"] == {}


def test_known_gain_sdr():
    s = sig()
    m = sepmetrics.song_metrics(s, 0.5 * s, RATE, RATE)
    assert m["sdr_db"] == pytest.approx(6.0206, abs=1e-3)  # error = half the signal
    assert m["reasons"]["si_sdr_db"] == "perfect_estimate"


def test_orthogonal_signal():
    m = sepmetrics.song_metrics(sig(440.0), sig(1234.0), RATE, RATE)
    assert m["si_sdr_db"] is None
    assert m["reasons"]["si_sdr_db"] == "orthogonal_estimate"
    assert m["sdr_db"] == pytest.approx(-3.0103, abs=1e-3)  # error energy = 2x reference


def test_perfect_estimate_has_reason():
    s = sig()
    m = sepmetrics.song_metrics(s, s.copy(), RATE, RATE)
    assert m["sdr_db"] is None and m["si_sdr_db"] is None
    assert m["reasons"] == {"sdr_db": "perfect_estimate", "si_sdr_db": "perfect_estimate"}


def test_silence():
    s = sig()
    z = np.zeros_like(s)
    ref0 = sepmetrics.song_metrics(z, s, RATE, RATE)
    assert ref0["reasons"] == {m: "silent_reference" for m in sepmetrics.METRICS}
    est0 = sepmetrics.song_metrics(s, z, RATE, RATE)
    assert est0["sdr_db"] == pytest.approx(0.0)
    assert est0["reasons"] == {"si_sdr_db": "silent_estimate"}


@pytest.mark.parametrize(
    "ref,est,rates,code",
    [
        (np.zeros(10) + 1, np.zeros(9) + 1, (RATE, RATE), "length_mismatch"),
        (np.ones(10), np.ones(10), (RATE, 16000), "rate_mismatch"),
        (np.ones((2, 10)), np.ones(10), (RATE, RATE), "channel_mismatch"),
        (np.ones(0), np.ones(0), (RATE, RATE), "empty_signal"),
        (np.array([1.0, np.nan]), np.ones(2), (RATE, RATE), "nonfinite_sample"),
    ],
)
def test_mismatch_reason_never_trimmed(ref, est, rates, code):
    m = sepmetrics.song_metrics(ref, est, *rates)
    assert m["si_sdr_db"] is None and m["sdr_db"] is None
    assert m["reasons"] == {k: code for k in sepmetrics.METRICS}


def test_stereo_scored_jointly():
    s = np.stack([sig(440.0), sig(660.0)])
    noise = np.stack([sig(1234.0), sig(1500.0)])
    noise *= np.sqrt(np.sum(s**2) / np.sum(noise**2)) * 10 ** (-10 / 20)
    m = sepmetrics.song_metrics(s, s + noise, RATE, RATE)
    assert m["sdr_db"] == pytest.approx(10.0, abs=1e-6)
    assert m["si_sdr_db"] == pytest.approx(10.0, abs=0.1)


def write_song(tmp_path, name, ref, est, est_rate=audio.RATE):
    r, e = tmp_path / f"{name}_r.wav", tmp_path / f"{name}_e.wav"
    audio.write_wav(r, [list(ref)])
    audio.write_wav(e, [list(est)], est_rate)
    return {"song": name, "reference": str(r), "estimate": str(e)}


def test_report_macro_and_exclusions(tmp_path):
    s = sig(n=4800)
    entries = [
        write_song(tmp_path, "a", s, s + 0.03 * sig(1234.0, 4800)),
        write_song(tmp_path, "b", s, s + 0.06 * sig(1234.0, 4800)),
        write_song(tmp_path, "c", s, s[:-1]),
        write_song(tmp_path, "d", s, s, est_rate=16000),
    ]
    rep = sepmetrics.report(entries, seed=3)
    assert rep["diagnostic"] is True and rep["threshold"] is None and rep["verdict"] is None
    assert [x["song"] for x in rep["songs"]] == ["a", "b", "c", "d"]
    sdr = rep["macro"]["sdr_db"]
    vals = [x["sdr_db"] for x in rep["songs"][:2]]
    assert sdr["songs"] == 2 and sdr["macro_mean"] == pytest.approx(sum(vals) / 2)
    assert sdr["bootstrap95"]["lower"] <= sdr["macro_mean"] <= sdr["bootstrap95"]["upper"]
    assert rep["excluded"]["sdr_db"] == [
        {"song": "c", "reason": "length_mismatch"},
        {"song": "d", "reason": "rate_mismatch"},
    ]
    assert sepmetrics.report(entries, seed=3) == rep


def test_aggregate_without_defined_songs():
    agg = sepmetrics.aggregate([{"sdr_db": None, "si_sdr_db": None}], 1)
    assert agg["sdr_db"] == {"reason": "no_defined_songs", "songs": 0}


def test_cli(tmp_path, capsys):
    s = sig(n=4800)
    entry = write_song(tmp_path, "a", s, s + 0.03 * sig(1234.0, 4800))
    man = tmp_path / "m.jsonl"
    man.write_text(json.dumps(entry) + "\n", encoding="utf-8")
    assert sepmetrics.main([str(man)]) == 0
    assert json.loads(capsys.readouterr().out)["songs"][0]["song"] == "a"
    man.write_text("not json\n", encoding="utf-8")
    assert sepmetrics.main([str(man)]) == 1
    assert sepmetrics.main([str(tmp_path / "missing.jsonl")]) == 1
