# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Microphone latency calibration in the settings (ML-C18, DR-INT07, UID-S6).

The microphone is a synthetic WAV (replay mode, no hardware): the cue beeps of the run delayed by a
known offset. The flow is driven through the control interface like the UI. Needs the same Godot
binary and built extension as test_headless.py.
"""

import array
import math
import runpy
import time
import wave

import pytest
from usn import eventlog, fixtures

from test_headless import MIC_SONG, PROJECT, built, send, start  # noqa: F401  (built = fixture)

RATE = 48_000
BEEP_S, BEEP_HZ, BEEP_GAIN = 0.12, 880.0, 0.5
# The latcal suite's 1e-5 ms holds for given timestamps; timestamps read from a capture are
# quantised to samples (0.021 ms each), so the screen is held to a few samples.
TOLERANCE_MS = 0.1
TO_CALIBRATION = [  # menu -> settings -> calibration, the way the keyboard does it
    {"cmd": "navigate", "dir": "down"}, {"cmd": "select"},
    {"cmd": "navigate", "dir": "down"}, {"cmd": "navigate", "dir": "down"}, {"cmd": "select"},  # topic Audio, open it
    {"cmd": "navigate", "dir": "down"}, {"cmd": "navigate", "dir": "down"}, {"cmd": "select"},  # row microphone delay
]


def write_wav(path, samples):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(array.array("h", (max(-32767, min(32767, round(s * 32767))) for s in samples)).tobytes())


def delayed_beeps(path, cues_s, delay_s, length_s=8.6):
    """The cue beeps as the microphone heard them: `delay_s` late."""
    buf = [0.0] * int(length_s * RATE)
    for c in cues_s:
        start_i = int((c + delay_s) * RATE)
        for k in range(int(BEEP_S * RATE)):
            buf[start_i + k] = BEEP_GAIN * math.sin(math.tau * BEEP_HZ * k / RATE)
    write_wav(path, buf)


def delayed_copy(src, dst, delay_s):
    with wave.open(src) as r:
        data = array.array("h", r.readframes(r.getnframes()))
    write_wav(dst, [0.0] * int(delay_s * RATE) + [x / 32767 for x in data])


def new_log(tmp_path):
    (tmp_path / "events.jsonl").unlink(missing_ok=True)


def cues_of(tmp_path):
    new_log(tmp_path)
    p, _ = start(tmp_path)
    try:
        return send(p, cmd="state")["state"]["calibration"]["cues_s"]
    finally:
        send(p, cmd="quit")
        p.wait(timeout=10)


def wait_phase(p, timeout=40):
    deadline = time.time() + timeout
    while True:
        cal = send(p, cmd="state")["state"]["calibration"]
        if cal["phase"] != "running":
            return cal
        assert time.time() < deadline, "calibration did not finish"
        time.sleep(0.25)


def finish(p, log):
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
    assert "ERROR" not in p.stderr.read()
    events, errors = eventlog.read(log.read_text())
    assert errors == []
    return events


def calibrate_and_get(p):
    assert send(p, cmd="calibrate") == {"ok": True}
    assert send(p, cmd="state")["state"]["calibration"]["phase"] == "running"
    return wait_phase(p)


def open_screen(p):
    for c in TO_CALIBRATION:
        assert send(p, **c)["ok"]
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "calibration" and st["calibration"]["phase"] == "idle"


def test_productrun_navigation(tmp_path):
    test = runpy.run_path(str(PROJECT.parents[1] / "tools/tests/test_productrun.py"))
    test["test_calibration_navigation_reaches_product_screen"](tmp_path)


def test_proposes_the_delay_and_scoring_uses_it_after_accept_and_after_restart(tmp_path):
    cues = cues_of(tmp_path)
    delay = 0.12
    delayed_beeps(tmp_path / "beeps.wav", cues, delay)
    new_log(tmp_path)
    p, log = start(tmp_path, f"--usn-mic={tmp_path / 'beeps.wav'}")
    open_screen(p)
    cal = calibrate_and_get(p)
    assert cal["phase"] == "proposed" and cal["reason"] is None
    assert abs(cal["proposed_ms"] - delay * 1000) <= TOLERANCE_MS, cal
    assert cal["offset_ms"] == 0, "a proposal changes nothing before accept"
    assert send(p, cmd="accept") == {"ok": True}
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "settings" and st["calibration"]["phase"] == "idle"
    offset = st["calibration"]["offset_ms"]
    assert offset == cal["proposed_ms"]
    finish(p, log)

    # restart: the offset is back; a delayed performance scores better with it than without it
    fixtures.write_audio_set(tmp_path)  # sync-song.wav, the song audio
    (tmp_path / "mic-song.txt").write_text(MIC_SONG)
    model = fixtures.load_model(tmp_path / "mic-song.txt")
    perfect = fixtures.write_synth(tmp_path, "mic", model, "perfect", None, timbre="pure", vibrato_cents=0.0)
    delayed_copy(perfect["wav"], tmp_path / "late.wav", delay)

    def sing():
        new_log(tmp_path)
        p, log = start(tmp_path, f"--usn-song={tmp_path / 'mic-song.txt'}", f"--usn-mic={tmp_path / 'late.wav'}")
        restored = send(p, cmd="state")["state"]["calibration"]["offset_ms"]
        assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
        deadline = time.time() + 60
        while send(p, cmd="state")["state"]["playing"]:
            assert time.time() < deadline, "song did not end"
            time.sleep(0.25)
        score = send(p, cmd="state")["state"]["score"]
        finish(p, log)
        return restored, score

    restored, with_offset = sing()
    assert restored == offset
    (tmp_path / "cfg" / "settings.json").rename(tmp_path / "settings.saved")
    without_restored, without_offset = sing()
    assert without_restored == 0
    assert with_offset["points"] > without_offset["points"], (with_offset, without_offset)


def test_cancel_keeps_the_old_offset_and_failures_are_reported(tmp_path):
    cues = cues_of(tmp_path)
    delayed_beeps(tmp_path / "first.wav", cues, 0.10)
    delayed_beeps(tmp_path / "second.wav", cues, 0.20)
    new_log(tmp_path)
    p, log = start(tmp_path, f"--usn-mic={tmp_path / 'first.wav'}")
    open_screen(p)
    assert calibrate_and_get(p)["phase"] == "proposed" and send(p, cmd="accept")["ok"]
    old = send(p, cmd="state")["state"]["calibration"]["offset_ms"]
    finish(p, log)

    new_log(tmp_path)
    p, log = start(tmp_path, f"--usn-mic={tmp_path / 'second.wav'}")
    assert send(p, cmd="state")["state"]["calibration"]["offset_ms"] == old
    open_screen(p)
    cal = calibrate_and_get(p)
    assert abs(cal["proposed_ms"] - 200) <= TOLERANCE_MS
    assert send(p, cmd="cancel") == {"ok": True}
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "settings" and st["calibration"]["offset_ms"] == old
    finish(p, log)

    new_log(tmp_path)
    p, log = start(tmp_path, f"--usn-mic={tmp_path / 'second.wav'}")
    assert send(p, cmd="state")["state"]["calibration"]["offset_ms"] == old  # cancel stored nothing
    finish(p, log)


def test_control_commands_need_the_screen_and_a_run_needs_a_microphone(tmp_path):
    p, log = start(tmp_path)  # no microphone
    for cmd in ("calibrate", "accept", "cancel"):
        assert send(p, cmd=cmd) == {"ok": False, "error": "not-on-calibration-screen"}
    open_screen(p)
    assert send(p, cmd="accept") == {"ok": False, "error": "nothing-to-accept"}
    assert send(p, cmd="calibrate")["ok"]
    cal = wait_phase(p)
    assert (cal["phase"], cal["reason"]) == ("failed", "no-microphone")
    assert send(p, cmd="accept") == {"ok": False, "error": "nothing-to-accept"}
    assert send(p, cmd="abort")["ok"]  # cancel key leaves the screen
    assert send(p, cmd="state")["state"]["screen"] == "settings"
    assert send(p, cmd="state")["state"]["calibration"]["offset_ms"] == 0
    finish(p, log)
    assert not (tmp_path / "cfg" / "settings.json").exists()


def test_silence_is_refused_and_a_running_run_can_be_cancelled(tmp_path):
    write_wav(tmp_path / "silence.wav", [0.0] * (9 * RATE))
    p, log = start(tmp_path, f"--usn-mic={tmp_path / 'silence.wav'}")
    open_screen(p)
    cal = calibrate_and_get(p)
    assert (cal["phase"], cal["reason"]) == ("failed", "too_few")
    assert send(p, cmd="calibrate")["ok"]  # retry
    assert send(p, cmd="calibrate") == {"ok": False, "error": "already-running"}
    assert send(p, cmd="cancel")["ok"]
    st = send(p, cmd="state")["state"]
    assert (st["screen"], st["calibration"]["phase"], st["mic"]) == ("settings", "idle", None)
    finish(p, log)
