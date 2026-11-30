# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import shutil
import subprocess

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


class FakePactl:
    """In-memory pactl: modules {id: args}; records unloads."""

    def __init__(self, modules=None):
        self.modules = dict(modules or {})
        self.unloaded: list[str] = []
        self.next_id = 100

    def run(self, cmd, **kw):
        out, rc = "", 0
        if cmd[:3] == ["pactl", "list", "short"] and cmd[3] == "modules":
            out = "".join(f"{i}\tmodule-null-sink\t{a}\n" for i, a in self.modules.items())
        elif cmd[:3] == ["pactl", "list", "short"] and cmd[3] == "sinks":
            names = [a.split()[0].removeprefix("sink_name=") for a in self.modules.values()]
            out = "".join(f"{n}\tPipeWire\n" for n in names)
        elif cmd[1] == "load-module":
            self.next_id += 1
            self.modules[str(self.next_id)] = " ".join(cmd[3:])
            out = f"{self.next_id}\n"
        elif cmd[1] == "unload-module":
            self.unloaded.append(cmd[2])
            self.modules.pop(cmd[2], None)
        return subprocess.CompletedProcess(cmd, rc, out, "")


def _patch_selftest(monkeypatch, fake):
    monkeypatch.setattr(audio, "_run", fake.run)
    monkeypatch.setattr(audio, "_need", lambda tool: None)
    monkeypatch.setattr(audio.time, "sleep", lambda s: None)
    names: list[str] = []

    class Proc:
        def wait(self, timeout=None):
            return 0

    def record(out, seconds, channels=2, name=audio.MIC_NAME):
        names.append(name)
        ref = audio.clicks(3.0)
        audio.write_wav(out, [ref, audio.delayed(ref, 0.1)])
        return Proc()

    monkeypatch.setattr(audio, "record", record)
    monkeypatch.setattr(audio, "inject", lambda wav, name=audio.MIC_NAME: Proc())
    return names


def test_selftest_leaves_preexisting_mic_loaded(monkeypatch, tmp_path):
    fake = FakePactl({"7": f"sink_name={audio.MIC_NAME} rate=48000"})
    names = _patch_selftest(monkeypatch, fake)
    res = audio.selftest(work=tmp_path)
    assert res["ok"], res
    assert names[0] != audio.MIC_NAME and names[0].startswith(audio.MIC_NAME)
    assert "7" not in fake.unloaded and "7" in fake.modules
    assert fake.unloaded == ["101"]


def test_concurrent_selftests_do_not_touch_each_other(monkeypatch, tmp_path):
    fake = FakePactl()
    _patch_selftest(monkeypatch, fake)
    loaded: list[str] = []
    orig = audio._load

    def load(name, channels):
        r = orig(name, channels)
        loaded.append(r[0])
        return r

    monkeypatch.setattr(audio, "_load", load)
    # run B entirely inside run A's capture window
    inner: dict = {}
    orig_record = audio.record

    def record(out, seconds, channels=2, name=audio.MIC_NAME):
        if not inner:
            inner["res"] = None  # guard against re-entry
            inner["res"] = audio.selftest(work=tmp_path)
            assert fake.modules.keys() == {loaded[0]}  # B unloaded only its own
        return orig_record(out, seconds, channels, name)

    monkeypatch.setattr(audio, "record", record)
    res = audio.selftest(work=tmp_path)
    assert res["ok"] and inner["res"]["ok"]
    assert len(set(loaded)) == 2
    assert fake.unloaded == [loaded[1], loaded[0]] and not fake.modules


def test_module_ids_match_exact_name(monkeypatch):
    fake = FakePactl({"1": "sink_name=usn_at02_mic_x", "2": "sink_name=usn_at02_mic rate=1"})
    monkeypatch.setattr(audio, "_run", fake.run)
    monkeypatch.setattr(audio, "_need", lambda tool: None)
    assert audio.module_ids() == ["2"]
    assert audio.module_ids("usn_at02_mic_x") == ["1"]


@pytest.mark.skipif(
    shutil.which("pactl") is None or shutil.which("pw-cat") is None, reason="needs host PipeWire"
)
def test_host_selftest_leaves_no_module(tmp_path):
    before = audio._run(["pactl", "list", "short", "modules"]).stdout
    res = audio.selftest(work=tmp_path)
    if "error" in res and not res.get("onsets"):
        pytest.skip(f"PipeWire not reachable: {res['error']}")
    assert res["ok"], res
    after = audio._run(["pactl", "list", "short", "modules"]).stdout
    assert [ln for ln in after.splitlines() if "usn_at02_mic_" in ln] == [
        ln for ln in before.splitlines() if "usn_at02_mic_" in ln
    ]
