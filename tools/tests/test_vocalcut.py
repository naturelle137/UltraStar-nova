# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import io
import json
import wave

import numpy as np
import pytest

from usn import metrics, stages, vocalcut

RATE = 16000
SECONDS = 2.0
T = np.arange(int(RATE * SECONDS)) / RATE
CENTRE_HZ, LEFT_HZ, RIGHT_HZ = 440.0, 1000.0, 2500.0  # centre "vocal", hard-panned L / R


def tone(f, amp=0.3):
    return amp * np.sin(2 * np.pi * f * T)


def mix():
    c = tone(CENTRE_HZ)
    return np.stack([c + tone(LEFT_HZ), c + tone(RIGHT_HZ)])


def write(path, x, rate=RATE):
    path.write_bytes(vocalcut.wav_bytes(np.atleast_2d(x), rate))
    return path


def amp(x, f):
    """Amplitude of the sinusoid at f (single-bin DFT)."""
    return 2 * abs(np.sum(x * np.exp(-2j * np.pi * f * T[: len(x)]))) / len(x)


def run_stage(path, variant, tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    inputs = stages.Inputs(path, {}, {"variant": variant}, 0, {}, stages.CancelToken())
    return vocalcut.VocalCut(), inputs


def decode(data):
    with wave.open(io.BytesIO(data)) as w:
        n = w.getnframes()
        pcm = np.frombuffer(w.readframes(n), dtype="<i2").reshape(n, w.getnchannels()).T
        return pcm / 32768.0, w.getframerate()


@pytest.fixture
def mixwav(tmp_path):
    return write(tmp_path / "mix.wav", mix())


@pytest.mark.parametrize("variant", ["centre", "mask"])
def test_known_answers(variant, mixwav, tmp_path, monkeypatch):
    stage, inputs = run_stage(mixwav, variant, tmp_path, monkeypatch)
    res = stage.run(inputs)
    acc, rate = decode(res.artefacts["accompaniment.wav"])
    voc, _ = decode(res.artefacts["vocals.wav"])
    assert rate == RATE and acc.shape == voc.shape == (2, len(T))
    # centre tone attenuated by >= 30 dB in both channels (mask: >= 30 dB too, away from edges)
    mid = slice(RATE // 4, -RATE // 4)
    for ch in (0, 1):
        assert amp(acc[ch][mid], CENTRE_HZ) < 0.3 * 10 ** (-30 / 20)
    # hard-panned tones kept: centre cancellation -6 dB (+-0.5 dB), mask within 1 dB
    keep = 0.5 if variant == "centre" else 1.0
    tol = 0.5 if variant == "centre" else 1.0
    for ch, f in ((0, LEFT_HZ), (1, RIGHT_HZ)):
        got_db = 20 * np.log10(amp(acc[ch][mid], f) / 0.3)
        assert abs(got_db - 20 * np.log10(keep)) < tol
    # vocal estimate keeps the centre tone (within 1 dB; centre: exactly (L+R)/2)
    assert abs(20 * np.log10(amp(voc[0][mid], CENTRE_HZ) / 0.3)) < 1.0


@pytest.mark.parametrize("variant", ["centre", "mask"])
def test_vli_direction(variant, mixwav, tmp_path, monkeypatch):
    stage, inputs = run_stage(mixwav, variant, tmp_path, monkeypatch)
    acc, _ = decode(stage.run(inputs).artefacts["accompaniment.wav"])
    m = mix().mean(axis=0)
    ref = [{"onset_s": 0.4, "offset_s": 1.6, "pitch": 69, "kind": "normal"}]
    raw = metrics.sp_k1_vli(ref, m, m, RATE)
    cut = metrics.sp_k1_vli(ref, m, acc.mean(axis=0), RATE)
    assert abs(raw["vli_db"]) < 1e-9 and raw["frames"] > 0
    assert cut["vli_db"] < -20


@pytest.mark.parametrize("variant", ["centre", "mask"])
def test_deterministic_and_contract(variant, mixwav, tmp_path, monkeypatch):
    stage, inputs = run_stage(mixwav, variant, tmp_path, monkeypatch)
    stages.check_contract(stage, inputs)
    first = stages.run(stage, inputs)
    assert first.stamp["method"] == vocalcut.VARIANTS[variant]
    assert first.stamp["variant"] == variant
    again = stage.run(inputs)
    assert first.artefacts == again.artefacts
    profile = first.resource_profile
    assert profile["peak_rss"] > 0 and profile["wall_time"] > 0 and profile["rtf"] > 0


def test_variants_differ(mixwav, tmp_path, monkeypatch):
    out = {v: run_stage(mixwav, v, tmp_path, monkeypatch)[0] for v in vocalcut.VARIANTS}
    a = out["centre"].run(run_stage(mixwav, "centre", tmp_path, monkeypatch)[1])
    b = out["mask"].run(run_stage(mixwav, "mask", tmp_path, monkeypatch)[1])
    assert a.artefacts != b.artefacts and a.stamp["method"] != b.stamp["method"]


def test_odd_length_preserved(tmp_path, monkeypatch):
    x = mix()[:, :12345]
    path = write(tmp_path / "odd.wav", x, 22050)
    for variant in vocalcut.VARIANTS:
        stage, inputs = run_stage(path, variant, tmp_path, monkeypatch)
        acc, rate = decode(stage.run(inputs).artefacts["accompaniment.wav"])
        assert rate == 22050 and acc.shape == (2, 12345)


def test_mono_and_identical_give_reason(tmp_path, monkeypatch, capsys):
    mono = write(tmp_path / "mono.wav", tone(CENTRE_HZ))
    same = write(tmp_path / "same.wav", np.stack([tone(CENTRE_HZ)] * 2))
    empty = write(tmp_path / "empty.wav", np.zeros((2, 0)))
    junk = tmp_path / "junk.wav"
    junk.write_bytes(b"not a wav")
    for path, reason in (
        (mono, "mono_input"),
        (same, "identical_channels"),
        (empty, "empty_input"),
        (junk, "unreadable_wav"),
    ):
        stage, inputs = run_stage(path, "centre", tmp_path, monkeypatch)
        with pytest.raises(vocalcut.VocalCutError) as e:
            stage.run(inputs)
        assert e.value.reason == reason
        assert vocalcut.main(["--variant", "mask", str(path), str(tmp_path / "o")]) == 1
        assert json.loads(capsys.readouterr().out) == {
            "ok": False,
            "reason": reason,
            "detail": str(e.value),
        }
    assert not (tmp_path / "o").exists()


def test_bad_variant(mixwav, tmp_path, monkeypatch):
    for params in ({}, {"variant": "x"}):
        inputs = stages.Inputs(mixwav, {}, params, 0, {}, stages.CancelToken())
        with pytest.raises(vocalcut.VocalCutError) as e:
            vocalcut.VocalCut().run(inputs)
        assert e.value.reason == "bad_params"


def test_cli(mixwav, tmp_path, capsys):
    out = tmp_path / "out"
    assert vocalcut.main(["--variant", "centre", str(mixwav), str(out)]) == 0
    res = json.loads(capsys.readouterr().out)
    assert res["ok"] and res["stamp"]["method"] == "centre_cancellation"
    assert sorted(p.name for p in out.iterdir()) == ["accompaniment.wav", "vocals.wav"]
