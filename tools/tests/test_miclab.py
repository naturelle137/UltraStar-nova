# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-miclab: pure functions and analysis on synthetic signals (no audio device)."""

import json

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from usn import miclab as ml

R = ml.RATE


def sine(hz, sec=1.0, amp=0.5):
    return (amp * np.sin(2 * np.pi * hz * np.arange(round(sec * R)) / R)).astype(np.float32)


def test_note_parsing():
    assert ml.parse_note("A4") == 69
    assert ml.parse_note("C4") == 60
    assert ml.parse_note("A2") == 45
    assert ml.parse_note("F#3") == ml.parse_note("Gb3") == 54
    assert ml.parse_note("H3") == ml.parse_note("B3") == 59
    assert ml.note_name(57) == "A3"
    assert ml.midi_hz(57) == pytest.approx(220.0)
    with pytest.raises(ValueError):
        ml.parse_note("X9")


def test_cents_and_octave_wrap():
    assert ml.cents(440 * 2 ** (25 / 1200), 440) == pytest.approx(25)
    assert ml.cents(110.0, 220.0) == pytest.approx(-1200)
    assert ml.cents(110.0, 220.0, any_octave=True) == pytest.approx(0, abs=1e-9)
    assert ml.cents(225.0, 220.0) == pytest.approx(38.9, abs=0.1)


@pytest.mark.parametrize("hz", [98.0, 110.0, 220.0, 233.08, 440.0, 880.0])
def test_yin_pitch(hz):
    rng = np.random.default_rng(1)
    x = sine(hz, 0.05) + 0.3 * sine(2 * hz, 0.05) + rng.normal(0, 0.005, round(0.05 * R))
    f, _ = ml.yin(x[: ml.WIN])
    assert f is not None and abs(ml.cents(f, hz)) < 5
    assert ml.note_name(round(ml.hz_midi(f))) == ml.note_name(round(ml.hz_midi(hz)))


def test_yin_silence_and_noise_unvoiced():
    assert ml.yin(np.zeros(ml.WIN))[0] is None
    assert ml.yin(np.random.default_rng(0).normal(0, 0.1, ml.WIN))[0] is None


def test_render_bar():
    w = 41
    bar = ml.render_bar(0, 50, width=w)
    cells = bar[bar.index("[") + 1 : bar.index("]")]
    assert len(cells) == w and cells[w // 2] == "●"
    assert cells.count("=") == 10  # +-50 ct at 10 ct per cell, centre is the pointer
    cells = (b := ml.render_bar(100, 50))[b.index("[") + 1 : b.index("]")]
    assert cells.index("●") == 30
    assert ml.render_bar(500, 50).endswith(">] +200")
    assert "●" not in ml.render_bar(None, 50)
    assert "\x1b[" in ml.render_bar(0, 50, color=True)


def test_zone_and_tuner_lines():
    assert ml.zone(30, 50) == "green" and ml.zone(-80, 50) == "yellow"
    assert ml.zone(150, 50) == "red" and ml.zone(None, 50) == "none"
    r = {
        "target": 57,
        "note": 57,
        "hz": 230.0,
        "cents": 77.0,
        "peak": 0.6,
        "clip": "CLIP",
        "held": 0.0,
        "best": 1.2,
    }
    lines = ml.render_tuner(r, 50)
    assert "A3" in lines[0] and "zu hoch ↑" in lines[1] and "CLIP" in lines[3]
    assert "zu tief ↓" in ml.render_tuner({**r, "cents": -77.0}, 50)[1]
    assert "gehalten" in lines[4]


def test_tuner_hold_and_summary():
    t = ml.Tuner(ml.parse_note("A3"), 50, any_octave=True)
    x = sine(110.0, 2.0, 0.3)  # an octave below the target counts with --any-octave
    for i in range(0, x.size, ml.HOP):
        r = t.update(x[i : i + ml.HOP])
    assert r["zone"] == "green" and r["held"] > 1.5
    s = t.summary()
    assert s["in_tolerance_s"] > 1.5 and abs(s["median_cents"]) < 5 and s["stability_cents"] < 3
    for _ in range(0, R // 2, ml.HOP):
        r = t.update(np.zeros(ml.HOP, dtype=np.float32))
    assert r["held"] == 0 and r["best"] > 1.5


def test_clip_flag():
    assert ml.clip_flag(np.clip(sine(200, 0.05, 1.0), -0.52, 0.52)).startswith("CLIP?")
    assert ml.clip_flag(sine(200, 0.05, 0.99)).startswith("CLIP (")
    assert ml.clip_flag(sine(200, 0.05, 0.2)) == ""


def test_clip_stats_finds_ceiling():
    x = np.clip(sine(220, 2.0, 1.0), -0.52, 0.52)
    c = ml.clip_stats(x)
    assert c["clipped"] and c["pos"]["ceiling"] == pytest.approx(0.52, abs=0.002)
    assert c["neg"]["ceiling"] == pytest.approx(0.52, abs=0.002)
    assert c["fraction"] == pytest.approx(0.67, abs=0.03)  # sin > 0.504 ~ 33 % per polarity
    assert c["plateau_ms"]["p50"] == pytest.approx(1000 / 220 * 0.33, abs=0.15)


def test_clip_stats_asymmetric_drooping_ceiling():
    rng = np.random.default_rng(3)
    env = np.repeat(rng.uniform(0.2, 1.2, 40), R // 20)  # varying loudness
    x = sine(180, 2.0, 1.0) * env + rng.normal(0, 0.002, 2 * R)
    pos = x > 0.45
    x[pos] = 0.45 - 0.01 * rng.random(pos.sum())  # droop within 1 % of 0.45
    c = ml.clip_stats(x)
    assert c["pos"]["ceiling"] == pytest.approx(0.45, abs=0.01)
    assert c["neg"]["ceiling"] is None and 0 < c["fraction"] < 0.3


def test_clip_stats_clean_signals():
    assert not ml.clip_stats(sine(220, 2.0, 0.5))["clipped"]  # steady sine: arcsine ratio ~2.4
    rng = np.random.default_rng(4)
    voice = sine(150, 2.0, 1.0) * np.repeat(rng.uniform(0.1, 0.8, 40), R // 20)
    assert not ml.clip_stats(voice)["clipped"]


def test_band_levels_and_bandwidth():
    x = sine(100, 2.0, 0.3) + sine(3000, 2.0, 0.3)
    b = ml.band_levels(x)
    assert b["50-150"] == pytest.approx(-3.0, abs=0.3)
    assert b["2000-5000"] == pytest.approx(-3.0, abs=0.3)
    assert b["500-2000"] < -40
    rng = np.random.default_rng(5)
    noise = sosfilt(butter(8, 4000, "low", fs=R, output="sos"), rng.normal(0, 0.1, 2 * R))
    lo, hi = ml.bandwidth(noise)
    assert lo < 100 and 4000 < hi < 7000


def test_lf_bursts_counts_thumps():
    rng = np.random.default_rng(6)
    x = rng.normal(0, 1e-4, 3 * R)
    for t in (0.5, 1.5, 2.5):
        a = round(t * R)
        x[a : a + 2400] += 0.5 * np.hanning(2400) * np.sin(2 * np.pi * 40 * np.arange(2400) / R)
    x[round(1.0 * R) : round(1.1 * R)] += sine(2000, 0.1, 0.3)  # treble: not counted
    assert ml.lf_bursts(x, floor_db=-80) == 3


def test_click_latency_synthetic():
    rng = np.random.default_rng(7)
    ref = np.array(ml.audio.clicks(10.0, 0.5), dtype=np.float64) * 0.5
    d = round(0.0372 * R)
    mic = np.concatenate([np.zeros(d), ref])[: ref.size]
    mic = 0.1 * sosfilt(butter(2, [200, 6000], "band", fs=R, output="sos"), mic)
    mic += rng.normal(0, 2e-4, mic.size)
    r = ml.click_latency(mic, ref)
    assert r["ok"] and r["found"] == r["clicks"] == 20
    assert r["median_ms"] == pytest.approx(37.2, abs=0.5)
    assert r["std_ms"] < 0.5 and abs(r["drift_ms_per_min"]) < 1
    assert not ml.click_latency(np.zeros_like(ref), ref)["ok"]


def test_step_table_and_plan():
    ids = [s.id for s in ml.STEPS]
    assert len(ids) == len(set(ids)) and ids[0] == "S0" and "L1" in ids
    takes = ml.plan("low")
    keys = [t["key"] for t in takes]
    assert len(keys) == len(set(keys))
    s1 = [t for t in takes if t["step"] == "S1"]
    assert len(s1) == 3 * 6 and {t["note"] for t in s1} == set(ml.VOICES["low"])
    assert all(t["instruction"] and t["seconds"] > 0 for t in takes)
    assert [t["key"] for t in ml.plan("high", {"S2"})] == ["S2-D4"]
    for v in ml.VOICES.values():  # comfortable range for untrained voices
        assert all(40 <= ml.parse_note(n) <= 70 for n in v)


def _session(tmp_path, label, ceiling, lat_ms):
    d = tmp_path / label
    rng = np.random.default_rng(8)
    takes = {}

    def put(key, x, **meta):
        ml.write_wav(d / f"{key}.wav", x)
        takes[key] = {"file": f"{key}.wav", **meta}

    put("S0-10cm", rng.normal(0, 3e-4, R).astype(np.float32), step="S0", distance_cm=10)
    for dist, gain in ((30, 0.1), (5, 0.4), (0, 1.0)):
        lowboost = 1 + (30 - dist) / 10  # proximity: more fundamental when closer
        x = gain * (0.3 * lowboost * sine(110, 2.0) + 0.3 * sine(220, 2.0) + 0.2 * sine(1540, 2.0))
        x = np.clip(x, -ceiling, ceiling)
        put(f"S1-A2-{dist}cm", x, step="S1", distance_cm=dist, note="A2", tuner=True)
    ref = np.array(ml.audio.clicks(6.0, 0.5), dtype=np.float32) * 0.5
    mic = 0.2 * np.concatenate([np.zeros(round(lat_ms / 1000 * R), np.float32), ref])[: ref.size]
    put("L1-1cm", np.stack([mic, ref], axis=1), step="L1", distance_cm=1, latency=True)
    man = {"schema": "usn.miclab/0", "mic": label, "takes": takes}
    (d / "manifest.json").write_text(json.dumps(man))
    return d


def test_analyze_and_compare(tmp_path):
    d1 = _session(tmp_path, "ps2", 0.52, 20.0)
    d2 = _session(tmp_path, "ps3", 0.9, 45.0)
    (d1 / "S5-5cm.wav").unlink(missing_ok=True)
    a = ml.analyze(d1)
    assert (d1 / "analysis.json").exists() and "Clipping-Grenze" in (d1 / "bericht.md").read_text()
    s = a["summary"]
    assert s["ceiling_median"] == pytest.approx(0.52, abs=0.005)
    assert "S1-A2-0cm" in s["clipped_takes"] and "S1-A2-30cm" not in s["clipped_takes"]
    assert s["noise_floor_dbfs"] == pytest.approx(-70.5, abs=1.0)
    assert s["proximity_bass_mid_db"]["A2"]["delta_near_far_db"] > 3
    assert s["latency"]["median_ms"] == pytest.approx(20.0, abs=0.5)
    t = a["takes"]["S1-A2-30cm"]
    assert t["snr_db"] > 30 and t["pitch"]["voiced_pct"] > 80
    assert abs(t["pitch"]["median_cents"]) < 10
    # robust against a manifest entry whose WAV is gone
    (d2 / "S1-A2-5cm.wav").unlink()
    b = ml.analyze(d2)
    assert b["missing"] == ["S1-A2-5cm"]
    md = ml.compare(a, b)
    assert "ps2" in md and "ps3" in md and "+25.0 ms" in md
    assert ml.main(["analyze", str(d1), "--compare", str(d2)]) == 0
    assert (d1 / "vergleich-ps3.md").exists()


def test_analyze_without_manifest(tmp_path):
    ml.write_wav(tmp_path / "S3-5cm-laut.wav", np.clip(sine(200, 1.0, 1.0), -0.6, 0.6))
    a = ml.analyze(tmp_path)
    assert a["takes"]["S3-5cm-laut"]["distance_cm"] == 5 and a["summary"]["ceiling_median"]


def test_volume_and_hints():
    v = ml.volume_view([0.804])
    assert v["linear_factor"] == pytest.approx(0.52, abs=0.005)
    h = ml.device_hints({"name": "x", "cubic": [0.804], "bus": "usb"})
    assert any("0,52" in s or "0.52" in s for s in h) and any("pactl" in s for s in h)


def test_mixer_parse(monkeypatch):
    txt = (
        "Simple mixer control 'Mic',0\n  Capabilities: cvolume cvolume-joined cswitch\n"
        "  Capture channels: Mono\n  Limits: Capture 0 - 16\n"
        "  Mono: Capture 12 [75%] [3.00dB] [on]\n"
        "Simple mixer control 'Auto Gain Control',0\n  Capabilities: pswitch\n"
    )
    monkeypatch.setattr(ml, "_run", lambda *a, **k: type("R", (), {"stdout": txt})())
    mx = ml.mixer_controls("3")
    assert mx == [
        {
            "control": "'Mic',0",
            "limits": [0, 16],
            "values": [{"raw": 12, "percent": 75, "db": 3.0, "switch": "on"}],
        }
    ]


def test_guide_and_steps_cli(capsys):
    assert ml.main(["guide"]) == 0
    out = capsys.readouterr().out
    assert "usn-miclab session --mic ps2" in out and json.loads(out.strip().splitlines()[-1])["ok"]
    assert ml.main(["steps"]) == 0
