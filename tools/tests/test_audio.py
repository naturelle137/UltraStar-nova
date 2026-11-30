# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import shutil

import pytest

from usn import audio

R = audio.RATE


def test_wav_roundtrip(tmp_path):
    x = audio.tone(0.1)
    audio.write_wav(tmp_path / "a.wav", [x, x])
    got, rate = audio.read_wav(tmp_path / "a.wav")
    assert rate == R and len(got) == 2 and abs(got[0][100] - x[100]) < 1e-3


def test_latency_recovers_injected_delay():
    ref = audio.clicks(3.0)
    res = audio.latency(ref, audio.delayed(ref, 0.0123))
    assert res["ok"] and abs(res["latency_ms"] - 12.3) < 0.1


def test_latency_mismatch_fails():
    res = audio.latency(audio.clicks(3.0), audio.clicks(1.2))
    assert not res["ok"]


def test_clean_tone_has_no_discontinuity():
    assert audio.discontinuities(audio.tone(1.0))["ok"]


def test_injected_zero_gap_flagged():
    x = audio.tone(1.0)
    start, n = R // 2, 480  # 10 ms gap
    x[start : start + n] = [0.0] * n
    res = audio.discontinuities(x)
    assert not res["ok"]
    assert any(abs(e["start_s"] - 0.5) < 0.002 for e in res["events"])
    assert any(e["kind"] == "dropout" and e["samples"] >= n - 2 for e in res["events"])


def test_injected_skip_flagged_as_phase_event():
    x = audio.tone(1.0)
    del x[R // 2 : R // 2 + 37]  # lost samples -> phase jump
    res = audio.discontinuities(x)
    assert any(e["kind"] == "phase" and abs(e["start_s"] - 0.5) < 0.002 for e in res["events"])


def test_cli_gen_analyze(tmp_path, capsys):
    p = tmp_path / "t.wav"
    assert audio.main(["gen", "tone", str(p), "--seconds", "0.5"]) == 0
    capsys.readouterr()
    assert audio.main(["discontinuity", str(p)]) == 0
    assert json.loads(capsys.readouterr().out)["count"] == 0


def test_teardown_idempotent_without_pipewire(monkeypatch):
    monkeypatch.setattr(audio, "module_ids", lambda: [])
    assert audio.teardown() == {"ok": True, "unloaded": []}
    assert audio.teardown()["ok"]


@pytest.mark.skipif(
    shutil.which("pactl") is None or shutil.which("pw-cat") is None, reason="needs host PipeWire"
)
def test_host_selftest_and_idempotent_teardown(tmp_path):
    res = audio.selftest(work=tmp_path)
    if "error" in res and not res.get("onsets"):
        pytest.skip(f"PipeWire not reachable: {res['error']}")
    assert res["ok"], res
    assert audio.teardown()["ok"] and audio.teardown()["ok"]
