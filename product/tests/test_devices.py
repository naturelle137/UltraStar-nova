# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Choice of microphone and output device (WP-M2-11, DR-SUB01, DR-SUB09, DR-IF10).

The audio system is replaced by an injected device list (`--usn-devices`): removing an entry from
the file unplugs the device, every microphone is a synthetic WAV and no real device is opened.
"""

import json
import math
import subprocess
import time

from usn import eventlog

from test_calibration import TO_CALIBRATION, calibrate_and_get, cues_of, delayed_beeps, write_wav
from test_headless import PROJECT, built, godot, send, start  # noqa: F401  (built = fixture)

RATE = 48_000
PROBE = PROJECT.parent / "tests" / "devices_probe.gd"
TONES = {"builtin": 220.0, "usb": 440.0}
SPEAKERS = {"id": "speakers", "name": "Built-in Speakers", "default": True}
HEADSET = {"id": "headset", "name": "Wireless Headset"}


def mics(tmp_path, seconds=30):
    out = {}
    for ident, hz in TONES.items():
        wav = tmp_path / f"{ident}.wav"
        if not wav.exists():
            write_wav(wav, [0.3 * math.sin(math.tau * hz * i / RATE) for i in range(seconds * RATE)])
        name = "Built-in Microphone" if ident == "builtin" else "USB Karaoke Microphone"
        out[ident] = {"id": ident, "name": name, "default": ident == "builtin", "wav": str(wav)}
    return out


def plug(tmp_path, inputs, outputs=(SPEAKERS, HEADSET)):
    path = tmp_path / "devices.json"
    path.write_text(json.dumps({"inputs": list(inputs), "outputs": list(outputs)}))
    return path


def run(tmp_path, *extra, **kw):
    (tmp_path / "events.jsonl").unlink(missing_ok=True)
    return start(tmp_path, f"--usn-devices={tmp_path / 'devices.json'}", *extra, **kw)


def state(p):
    return send(p, cmd="state")["state"]


def finish(p, log):
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
    assert "ERROR" not in p.stderr.read()
    events, errors = eventlog.read(log.read_text())
    assert errors == []
    return [e.get("state") for e in events if e["kind"] == "readiness"]


def wait(p, condition, timeout=20):
    deadline = time.time() + timeout
    while True:
        st = state(p)
        if condition(st):
            return st
        assert time.time() < deadline, st
        time.sleep(0.1)


def sing(p):
    """Play the fixture tone until the capture delivered frames."""
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    return wait(p, lambda s: s["mic"] and s["mic"]["frames"] >= 25)


def pitches(path):
    """Median-free summary: the rounded f0 of every voiced frame, in order."""
    return [round(f["f0_hz"] / 10) * 10 for f in json.loads(path.read_text())["frames"] if f["voiced"]]


def set_device(p, key, value):
    return send(p, cmd="setting", key=key, value=value)


def test_a_normal_run_captures_the_default_then_the_chosen_microphone_after_restart(tmp_path):
    m = mics(tmp_path)
    plug(tmp_path, m.values())
    pitch = tmp_path / "pitch.json"
    p, log = run(tmp_path, f"--usn-pitch-log={pitch}")  # no --usn-mic
    st = state(p)
    assert st["devices"]["source"] == "injected"
    assert [d["id"] for d in st["devices"]["input"]["available"]] == ["builtin", "usb"]
    assert (st["devices"]["input"]["chosen"], st["devices"]["input"]["active"]) == (None, None)
    st = sing(p)
    assert (st["mic"]["source"], st["mic"]["device"], st["audio_backend"]) == ("injected", "default", "null")
    assert send(p, cmd="abort")["ok"]
    assert set(pitches(pitch)) == {220}
    assert set_device(p, "microphone", "nope") == {"ok": False, "error": "unknown-device"}
    assert set_device(p, "microphone", "usb") == {"ok": True}
    assert set_device(p, "output", "headset") == {"ok": True}
    finish(p, log)

    p, log = run(tmp_path, f"--usn-pitch-log={pitch}")  # restart
    dev = state(p)["devices"]
    assert (dev["input"]["chosen"], dev["input"]["active"], dev["output"]["active"]) == ("usb", "usb", "headset")
    assert not dev["input"]["fallback"] and not dev["output"]["fallback"]
    assert sing(p)["mic"]["device"] == "usb"
    assert send(p, cmd="abort")["ok"]
    assert set(pitches(pitch)) == {440}
    assert set_device(p, "microphone", "default") == {"ok": True}
    finish(p, log)
    stored = json.loads((tmp_path / "cfg" / "audio-devices.json").read_text())
    assert stored["input"] is None and stored["output"] == {"id": "headset", "name": "Wireless Headset"}


def test_a_missing_choice_falls_back_to_the_default_and_returns_when_plugged_in(tmp_path):
    m = mics(tmp_path)
    plug(tmp_path, m.values())
    p, log = run(tmp_path)
    assert set_device(p, "microphone", "usb")["ok"] and set_device(p, "output", "headset")["ok"]
    finish(p, log)

    plug(tmp_path, [m["builtin"]], [SPEAKERS])
    pitch = tmp_path / "pitch.json"
    p, log = run(tmp_path, f"--usn-pitch-log={pitch}")
    dev = state(p)["devices"]
    for kind, name in (("input", "USB Karaoke Microphone"), ("output", "Wireless Headset")):
        assert dev[kind]["fallback"] and dev[kind]["active"] is None and dev[kind]["chosen_name"] == name
    assert sing(p)["mic"]["device"] == "default"
    assert send(p, cmd="abort")["ok"]
    assert set(pitches(pitch)) == {220}
    plug(tmp_path, m.values())
    st = sing(p)  # the next start finds it again
    assert st["mic"]["device"] == "usb" and not st["devices"]["output"]["fallback"]
    assert send(p, cmd="abort")["ok"]
    finish(p, log)


def test_unplugging_during_a_song_continues_on_the_defaults(tmp_path):
    m = mics(tmp_path)
    plug(tmp_path, m.values())
    pitch = tmp_path / "pitch.json"
    p, log = run(tmp_path, f"--usn-pitch-log={pitch}")
    assert set_device(p, "microphone", "usb")["ok"] and set_device(p, "output", "headset")["ok"]
    sing(p)
    time.sleep(0.5)
    plug(tmp_path, [m["builtin"]], [SPEAKERS])
    st = wait(p, lambda s: s["devices"]["input"]["fallback"] and s["devices"]["output"]["fallback"])
    assert st["playing"] and st["audio_backend"] == "null" and st["mic"]["device"] == "default"
    before = st["clock_ms"]
    time.sleep(1.0)
    assert state(p)["clock_ms"] >= before + 500, "the song goes on"
    assert send(p, cmd="abort")["ok"]
    ready = finish(p, log)
    assert "audio.input-replaced" in ready and "audio.output-replaced" in ready
    frames = json.loads(pitch.read_text())["frames"]
    steps = {round(b["t_s"] - a["t_s"], 6) for a, b in zip(frames, frames[1:])}
    assert steps == {0.01}, "one gapless frame stream across both microphones"
    heard = pitches(pitch)
    assert heard[0] == 440 and heard[-1] == 220


def test_the_calibration_offset_belongs_to_its_microphone(tmp_path):
    cues = cues_of(tmp_path)
    delayed_beeps(tmp_path / "beeps.wav", cues, 0.12)
    m = mics(tmp_path, seconds=1)
    m["usb"]["wav"] = str(tmp_path / "beeps.wav")
    plug(tmp_path, m.values())
    p, log = run(tmp_path)
    assert set_device(p, "microphone", "usb")["ok"]
    for c in TO_CALIBRATION:
        assert send(p, **c)["ok"]
    assert calibrate_and_get(p)["phase"] == "proposed" and send(p, cmd="accept")["ok"]
    offset = state(p)["calibration"]["offset_ms"]
    assert abs(offset - 120) < 0.1
    assert set_device(p, "microphone", "builtin")["ok"]
    assert state(p)["calibration"]["offset_ms"] == 0
    assert set_device(p, "microphone", "usb")["ok"]
    assert state(p)["calibration"]["offset_ms"] == offset
    finish(p, log)
    p, log = run(tmp_path)
    assert state(p)["calibration"]["offset_ms"] == offset
    plug(tmp_path, [m["builtin"]])  # unplugged: the default has no stored offset
    assert send(p, cmd="navigate", dir="down")["ok"] and send(p, cmd="select")["ok"]
    assert state(p)["calibration"]["offset_ms"] == 0
    finish(p, log)


def test_start_options_and_the_environment_keep_their_precedence(tmp_path, monkeypatch):
    m = mics(tmp_path)
    plug(tmp_path, m.values())
    p, log = run(tmp_path)
    assert set_device(p, "microphone", "usb")["ok"] and set_device(p, "output", "speakers")["ok"]
    finish(p, log)
    pitch = tmp_path / "pitch.json"

    p, log = run(tmp_path, f"--usn-mic={m['builtin']['wav']}", f"--usn-pitch-log={pitch}")
    dev = state(p)["devices"]
    assert dev["input"]["fixed"] and not dev["output"]["fixed"]
    assert set_device(p, "microphone", "default") == {"ok": False, "error": "device-fixed"}
    assert sing(p)["mic"]["source"] == "replay"
    assert send(p, cmd="abort")["ok"]
    assert set(pitches(pitch)) == {220}
    finish(p, log)

    p, log = run(tmp_path, "--usn-mic=off")
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    assert state(p)["mic"] is None
    finish(p, log)

    monkeypatch.setenv("USN_AUDIO_DEVICE", "Headset")
    p, log = run(tmp_path)
    dev = state(p)["devices"]
    assert dev["output"]["fixed"] and dev["output"]["active"] == "Headset"
    assert dev["output"]["chosen"] == "speakers", "the stored choice stays"
    assert set_device(p, "output", "default") == {"ok": False, "error": "device-fixed"}
    finish(p, log)


def test_without_an_injected_list_a_null_audio_run_touches_no_device(tmp_path):
    p, log = start(tmp_path)
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    st = state(p)
    assert st["devices"]["source"] == "none" and st["mic"] is None
    assert st["devices"]["input"]["available"] == st["devices"]["output"]["available"] == []
    finish(p, log)


def test_devices_are_chosen_with_the_controller_only(tmp_path):
    m = mics(tmp_path, seconds=1)
    devices = plug(tmp_path, m.values())
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROBE), "--",
         "--usn-audio=null", "--usn-skip-start", f"--usn-devices={devices}", f"--usn-list={devices}",
         f"--usn-config-dir={tmp_path / 'cfg'}", f"--usn-event-log={tmp_path / 'events.jsonl'}"],
        capture_output=True, text=True, timeout=120,
    )
    line = next((x for x in r.stdout.splitlines() if x.startswith("PAD ")), None)
    assert line, r.stdout + r.stderr
    assert "ERROR" not in r.stderr, r.stderr
    out = json.loads(line[4:])
    assert out["chosen"] == ["usb", "headset"] and out["fits"], out
    assert "Mikrofon Spieler 1: USB Karaoke Microphone" in out["entries"], out
    assert "Tonausgabe: Wireless Headset" in out["entries"], out
    assert "USB Karaoke Microphone" in out["notice"] and "Wireless Headset" in out["notice"], out
    assert "Mikrofon Spieler 1: USB Karaoke Microphone (nicht verfügbar)" in out["missing_entries"], out
    assert out["cleared"] == [None, None] and not out["notice_after"] and out["left"] == "menu", out
