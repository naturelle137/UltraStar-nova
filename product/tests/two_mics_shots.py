# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of two separate microphones (#903) in German and English, on a rendering display
(gamescope, headless backend); fails when a row does not fit, a bar leaves its row or the missing
microphone does not name its singer.

Synthetic devices, voices and names only. Usage:
  uv run --project tools python product/tests/two_mics_shots.py OUTDIR [1920x1080 ...]
Needs a built product (product/build.sh) and USN_GODOT."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_headless import PROJECT, godot  # noqa: E402
from test_two_mics import device, tone, two_players, write  # noqa: E402

LONG_SONG = "#VERSION:1.0.0\n#TITLE:Probe\n#ARTIST:USN\n#AUDIO:sync-song.wav\n#BPM:240\n#GAP:0\n" + "".join(
    f": {i * 16} 8 {i % 5} la\n" for i in range(40)
)


def run(out: Path, locale: str, size: str) -> None:
    from usn import fixtures

    w, h = size.split("x")
    wrap = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--"]
    with tempfile.TemporaryDirectory(prefix="usn-mics-") as t:
        tmp = Path(t)
        two_players(tmp)
        (tmp / "song.txt").write_text(LONG_SONG)
        fixtures.write_audio_set(tmp)
        builtin = device("builtin", write(tmp / "a.wav", [tone(60, 220.0)]))
        usb = device("usb", write(tmp / "b.wav", [tone(60, 440.0, gain=0.1)]))
        devices = tmp / "devices.json"
        devices.write_text(json.dumps({"inputs": [builtin, usb], "outputs": [{"id": "o", "name": "Speakers", "default": True}]}))
        (tmp / "cfg" / "settings.json").write_text(json.dumps({"version": 1, "device": None, "calibration": None, "language": locale, "difficulty": "normal"}))
        shots = out / locale / size
        shots.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(
            [*wrap, godot(), "--path", str(PROJECT), "--script", str(HERE / "two_mics_probe.gd"), "--resolution", size, "--",
             "--usn-audio=null", "--usn-skip-start", f"--usn-devices={devices}", f"--usn-list={devices}", f"--usn-shots={shots}",
             f"--usn-config-dir={tmp / 'cfg'}", f"--usn-event-log={tmp / 'events.jsonl'}", f"--usn-song={tmp / 'song.txt'}"],
            capture_output=True, text=True, timeout=240,
        )
        line = next((x for x in r.stdout.splitlines() if x.startswith("SHOTS ")), None)
        assert line and "SCRIPT ERROR" not in r.stderr and "ERROR: timeout" not in r.stderr, r.stdout + r.stderr
        got = json.loads(line[6:])
        print(locale, size, got)
        assert got["fits"], got
        assert [m[:2] for m in got["mics"]] == [["Anna", "Built-in Microphone"], ["Ben", "USB Karaoke Microphone"]], got
        assert "Ben" in got["asked"] or "Anna" in got["asked"], got
        assert "Ben" in got["notice"] and "Anna" not in got["notice"] and "Ben" in got["delay_row"], got


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    for locale in ("de", "en"):
        for size in sys.argv[2:] or ["1920x1080"]:
            run(out, locale, size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
