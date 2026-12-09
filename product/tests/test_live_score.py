# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""#565: a sung take heard through the real cpal capture path (PipeWire source, not a WAV
injection) earns points live and on the result. Needs the host's PipeWire; skipped without (CI)."""

import shutil
import subprocess
import time

import pytest

from usn import fixtures, productrun

SONG = (
    "#VERSION:1.0.0\n#TITLE:Mic Song\n#ARTIST:USN\n#AUDIO:sync-song.wav\n#BPM:240\n#GAP:0\n"
    ": 0 8 0 la\n: 8 8 4 la\n: 16 8 7 la\n- 24\n: 32 8 -5 la\n: 40 8 2 la\nE\n"
)

pytestmark = pytest.mark.skipif(
    not (shutil.which("pactl") and shutil.which("pw-play") and not subprocess.run(["pactl", "info"], capture_output=True).returncode),
    reason="needs PipeWire",
)


def test_a_take_through_the_device_capture_scores(tmp_path):
    fixtures.write_audio_set(tmp_path)
    txt = tmp_path / "mic-song.txt"
    txt.write_text(SONG)
    model = fixtures.load_model(txt)
    wav = fixtures.write_synth(tmp_path, "mic", model, "perfect", None, timbre="pure", vibrato_cents=0.0)["wav"]
    with productrun.NullSink("mic") as sink:
        flags = [f"--usn-song={txt}", f"--usn-mic=device:{sink.name}"]
        with productrun.Product(tmp_path / "run", "headless", sink.name, flags) as p:
            p.do(cmd="select")
            p.do(cmd="start")
            take = subprocess.Popen(["pw-play", "--target", sink.name, str(wav)])  # the singer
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
