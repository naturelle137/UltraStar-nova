# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""#565: a sung take heard through the real cpal capture path (PipeWire source, not a WAV
injection) earns points live and on the result. Needs the host's PipeWire; skipped without (CI)."""

import shutil
import subprocess
import time
import wave
from pathlib import Path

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


# C920 conditions (#565): one-channel source at the rates a webcam microphone offers, the system
# default device (settings device null, no --usn-mic), the start screen's capture handed over
# into the song, a voice-like take (harmonics, vibrato, noise) at about -30 dBFS.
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
    x *= 10 ** (-30 / 20) / x.std()
    out = tmp_path / "voice-30dbfs.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return out


@pytest.mark.parametrize("rate", [16000, 32000, 48000])
def test_a_one_channel_default_microphone_scores_after_the_start_screen(tmp_path, rate):
    fixtures.write_audio_set(tmp_path)
    txt = tmp_path / "mic-song.txt"
    txt.write_text(SONG)
    wav = _voice_like(tmp_path, fixtures.load_model(txt), None)
    previous = subprocess.run(
        ["pactl", "get-default-source"], capture_output=True, text=True
    ).stdout.strip()
    with productrun.NullSink("mic", channels=1, rate=rate) as sink:
        subprocess.run(
            ["pactl", "set-default-source", f"{sink.name}.monitor"], check=True
        )
        try:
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
        finally:
            subprocess.run(["pactl", "set-default-source", previous])
    assert (
        "song ended without points" not in (tmp_path / "run" / "stderr.log").read_text()
    )


def test_a_run_keeps_the_owners_godot_logs(tmp_path):
    """The product's user-data dir is the run's own, so the owner's log ring is never rotated."""
    owner = Path.home() / ".local/share/godot/app_userdata"
    before = (
        sorted((p, p.stat().st_mtime_ns) for p in owner.rglob("*.log"))
        if owner.exists()
        else []
    )
    fixtures.write_audio_set(tmp_path)
    txt = tmp_path / "mic-song.txt"
    txt.write_text(SONG)
    with productrun.NullSink("mic") as sink:
        with productrun.Product(
            tmp_path / "run", "headless", sink.name, [f"--usn-song={txt}"]
        ) as p:
            p.state()
    assert (tmp_path / "run" / "xdg-data").is_dir()
    after = (
        sorted((p, p.stat().st_mtime_ns) for p in owner.rglob("*.log"))
        if owner.exists()
        else []
    )
    assert after == before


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
