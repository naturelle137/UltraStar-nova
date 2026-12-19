# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""#565: a sung take heard through the real cpal capture path (PipeWire source, not a WAV
injection) earns points live and on the result. Needs the host's PipeWire; skipped without (CI)."""

import json
import os
import shutil
import subprocess
import time
import wave

import pytest

from usn import fixtures, productrun

SONG = (
    "#VERSION:1.0.0\n#TITLE:Mic Song\n#ARTIST:USN\n#AUDIO:sync-song.wav\n#BPM:240\n#GAP:0\n"
    ": 0 8 0 la\n: 8 8 4 la\n: 16 8 7 la\n- 24\n: 32 8 -5 la\n: 40 8 2 la\nE\n"
)

pytestmark = pytest.mark.skipif(
    not (
        shutil.which("pactl")
        and shutil.which("pw-play")
        and shutil.which("pw-loopback")
        and not subprocess.run(["pactl", "info"], capture_output=True).returncode
    ),
    reason="needs PipeWire",
)


def test_a_take_through_the_device_capture_scores(tmp_path):
    fixtures.write_audio_set(tmp_path)
    txt = tmp_path / "mic-song.txt"
    txt.write_text(SONG)
    model = fixtures.load_model(txt)
    wav = fixtures.write_synth(
        tmp_path, "mic", model, "perfect", None, timbre="pure", vibrato_cents=0.0
    )["wav"]
    with productrun.NullSink("mic") as sink:
        flags = [f"--usn-song={txt}", f"--usn-mic=device:{sink.name}"]
        with productrun.Product(tmp_path / "run", "headless", sink.name, flags) as p:
            p.do(cmd="select")
            p.do(cmd="start")
            take = subprocess.Popen(
                ["pw-play", "--target", sink.name, str(wav)]
            )  # the singer
            try:
                shown = 0
                st = p.state()
                while st["playing"]:
                    shown = max(shown, st["live_points"] or 0)
                    time.sleep(0.2)
                    st = p.state()
            finally:
                take.terminate()
            assert shown > 0, "no live points while the take was sung"
            assert st["score"]["points"] >= shown > 3000, st["score"]


def test_the_song_starts_after_the_microphone_stream_has_settled(tmp_path, monkeypatch):
    """#749: opening the capture stream disturbs the audio graph, so it happens in the silent
    start; the output callback trace shows the order of the two streams."""
    fixtures.write_audio_set(tmp_path)
    txt = tmp_path / "mic-song.txt"
    txt.write_text(SONG)
    trace = tmp_path / "audio-trace.jsonl"
    monkeypatch.setenv("USN_AUDIO_TRACE", str(trace))
    with productrun.NullSink("mic") as sink:
        flags = [f"--usn-song={txt}", f"--usn-mic=device:{sink.name}"]
        with productrun.Product(tmp_path / "run", "headless", sink.name, flags) as p:
            p.do(cmd="select")
            p.do(cmd="start")
            p.wait(lambda s: not s["playing"], 60)
    rows = [json.loads(line) for line in trace.read_text().splitlines()]
    calls = [r for r in rows if r["kind"] != "end" and r["kind"] != "open"]
    start = min(r["t_ns"] for r in calls if not r["input"] and r["kind"] == "callback" and not r["lead"])
    heard = [r for r in calls if r["input"] and r["t_ns"] < start]
    assert len(heard) > 8, "the song began before the capture stream had settled"
    opened = min(r["t_ns"] for r in calls if not r["input"])
    assert (start - opened) / 1e9 < 1.0, "the silent start is bounded"


def _capture_defaults_to(monkeypatch, tmp_path, sink):
    """Capture streams of processes started from here hear `sink` when they open the default
    device: a rule in a PipeWire client config of their own. The system default source is the
    player's and is never touched (setting it would also pin it for good)."""
    conf = tmp_path / "xdg-config" / "pipewire" / "client.conf.d"
    conf.mkdir(parents=True)
    (conf / "usn-test.conf").write_text(
        'stream.rules = [ { matches = [ { media.category = "Capture" } ] actions = '
        f'{{ update-props = {{ target.object = "{sink}" stream.capture.sink = true }} }} }} ]\n'
    )
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))


# C920 conditions (#565): one-channel source at the rates a webcam microphone offers, the system
# default device (settings device null, no --usn-mic), the start screen's capture handed over
# into the song, a voice-like take (harmonics, vibrato, noise) at -24 dBFS (a take at -30 dBFS
# is at the level gate of the default microphone sensitivity 5 since #766 and would not score).
def _voice_like(tmp_path, model, src):
    import numpy as np

    wav = fixtures.write_synth(
        tmp_path, "voice", model, "perfect", None, timbre="harmonic", vibrato_cents=25.0
    )["wav"]
    with wave.open(wav) as w:
        x = (
            np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(float)
            / 32768
        )
        rate = w.getframerate()
    x += np.random.default_rng(565).normal(0, 0.05 * x.std(), x.size)
    x *= 10 ** (-24 / 20) / x.std()
    out = tmp_path / "voice-24dbfs.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return out


@pytest.mark.parametrize("rate", [16000, 32000, 48000])
def test_a_one_channel_default_microphone_scores_after_the_start_screen(
    tmp_path, monkeypatch, rate
):
    fixtures.write_audio_set(tmp_path)
    txt = tmp_path / "mic-song.txt"
    txt.write_text(SONG)
    wav = _voice_like(tmp_path, fixtures.load_model(txt), None)
    with productrun.NullSink("mic", channels=1, rate=rate) as sink:
        _capture_defaults_to(monkeypatch, tmp_path, sink.name)
        with productrun.Product(
            tmp_path / "run",
            "headless",
            sink.name,
            [f"--usn-song={txt}"],
            skip_start=False,
        ) as p:
            assert p.state()["screen"] == "start"
            take = subprocess.Popen(
                ["pw-play", "--target", sink.name, str(wav)]
            )  # sung on the start screen
            try:
                p.wait(lambda st: st["screen"] == "menu", 30)
            finally:
                take.terminate()
            p.do(cmd="select")
            p.do(cmd="start")
            take = subprocess.Popen(["pw-play", "--target", sink.name, str(wav)])
            try:
                shown, st = 0, p.state()
                while st["playing"]:
                    shown = max(shown, st["live_points"] or 0)
                    time.sleep(0.2)
                    st = p.state()
            finally:
                take.terminate()
            assert shown > 0, f"no live points at {rate} Hz"
            assert st["score"]["points"] > 0, st["score"]
    assert (
        "song ended without points" not in (tmp_path / "run" / "stderr.log").read_text()
    )


# The owner's setup (#565): a two-channel webcam microphone chosen in the settings, so the game
# opens it by its id and not as the system default.
def test_a_chosen_two_channel_microphone_scores(tmp_path):
    fixtures.write_audio_set(tmp_path)
    txt = tmp_path / "mic-song.txt"
    txt.write_text(SONG)
    wav = _voice_like(tmp_path, fixtures.load_model(txt), None)
    # a loopback: its source end is an `Audio/Source` node like a real webcam microphone
    source = f"usn_pr_cam_{os.getpid()}"
    camera = subprocess.Popen(
        ["pw-loopback", "--channels", "2"]
        + [f"--capture-props=media.class=Audio/Sink node.name={source}_in"]
        + [f"--playback-props=media.class=Audio/Source node.name={source}"]
    )
    try:
        with productrun.NullSink("out") as out:
            with productrun.Product(
                tmp_path / "run", "headless", out.name, [f"--usn-song={txt}"]
            ) as p:
                found = p.state()["devices"]["input"]["available"]
                (device,) = [d for d in found if d["id"].endswith(source)]
                p.do(cmd="setting", key="microphone", value=device["id"])
                p.do(cmd="select")
                p.do(cmd="start")
                take = subprocess.Popen(["pw-play", "--target", f"{source}_in", str(wav)])
                try:
                    shown, st = 0, p.state()
                    while st["playing"]:
                        assert st["devices"]["input"]["active"] == device["id"], st
                        shown = max(shown, st["live_points"] or 0)
                        time.sleep(0.2)
                        st = p.state()
                finally:
                    take.terminate()
                assert shown > 0, "no live points from the chosen microphone"
                assert st["score"]["points"] >= shown, st["score"]
    finally:
        camera.terminate()
        camera.wait(timeout=10)


def test_a_run_keeps_the_owners_godot_logs(tmp_path):
    """The engine log lands in the run's own user-data dir, so the owner's log ring is never
    rotated. (The owner's directory itself is no evidence: other runs on the host write there.)"""
    fixtures.write_audio_set(tmp_path)
    txt = tmp_path / "mic-song.txt"
    txt.write_text(SONG)
    with productrun.NullSink("mic") as sink:
        with productrun.Product(
            tmp_path / "run", "headless", sink.name, [f"--usn-song={txt}"]
        ) as p:
            p.state()
    assert list((tmp_path / "run" / "xdg-data").rglob("godot.log"))


def test_a_silent_default_microphone_is_named_in_the_product_log(tmp_path):
    """A song without points leaves the device facts in the product log of the run's own
    configuration; the engine log has the same line."""
    fixtures.write_audio_set(tmp_path)
    txt = tmp_path / "mic-song.txt"
    txt.write_text(SONG)
    # the song plays into its own sink: nothing is ever sung into the microphone
    with (
        productrun.NullSink("mic", channels=1) as mic,
        productrun.NullSink("out") as out,
    ):
        flags = [f"--usn-song={txt}", f"--usn-mic=device:{mic.name}"]
        with productrun.Product(tmp_path / "run", "headless", out.name, flags) as p:
            p.do(cmd="select")
            p.do(cmd="start")
            p.wait(lambda st: st["screen"] == "result", 30)
    line = (tmp_path / "run" / "cfg" / "product.log").read_text()
    assert "song ended without points: " in line and " 0 voiced " in line, line
    assert f'"{mic.name}" ' in line and " 1 ch F32; " in line, line
    assert "peak silent, takeover pending no" in line, line
    assert "song ended without points" in (tmp_path / "run" / "stderr.log").read_text()


def _bleed_song(tmp_path):
    """A 12 s song whose audio sings the chart's own notes over drum noise: whatever of it the
    microphone hears would score, though nobody sings (#797)."""
    import numpy as np

    rate, pitches = 48000, [0, 4, 7, -5, 2]
    rng = np.random.default_rng(797)
    x = np.zeros(rate * 12)
    lines = ["#VERSION:1.0.0", "#TITLE:Bleed", "#ARTIST:USN", "#AUDIO:song.wav", "#BPM:240", "#GAP:0"]
    for n in range(23):
        semi = pitches[n % len(pitches)]
        lines.append(f": {n * 8} 6 {semi} la")
        a, length = n * rate // 2, rate * 3 // 8
        t = np.arange(length) / rate
        phase = 2 * np.pi * 261.625565 * 2 ** (semi / 12) * t
        x[a : a + length] += 0.15 * sum(np.sin(h * phase) / h for h in range(1, 7))
        x[a : a + rate // 10] += 0.2 * rng.standard_normal(rate // 10) * np.exp(-t[: rate // 10] * 40)
    x += 0.005 * rng.standard_normal(x.size)
    txt = tmp_path / "bleed.txt"
    txt.write_text("\n".join([*lines, "E"]) + "\n")
    wav = tmp_path / "song.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return txt, wav


def _nobody_sings(p):
    p.do(cmd="select")
    p.do(cmd="start")
    st = p.state()
    while st["playing"]:
        time.sleep(0.2)
        st = p.state()
    assert st["score"]["points"] == 0, st["score"]


def test_the_song_on_the_speakers_scores_nothing(tmp_path):
    """The default output's monitor as the microphone: the original vocals arrive at full level."""
    txt, _ = _bleed_song(tmp_path)
    with productrun.NullSink("mic") as sink:
        flags = [f"--usn-song={txt}", f"--usn-mic=device:{sink.name}"]
        with productrun.Product(tmp_path / "run", "headless", sink.name, flags) as p:
            _nobody_sings(p)
