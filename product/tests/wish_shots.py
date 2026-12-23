# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the song wishes (#833): the phone page at 390 and 1440 px (Playwright) and the TV at
1920x1080 (real main scene on a rendering display) while a guest wishes a song. Generated songs and
covers, nothing from the corpus. Usage:
  uv run --project tools python product/tests/wish_shots.py OUTDIR [LOCALE]
Needs a built product (product/build.sh), gamescope, USN_GODOT, and Playwright with a Chromium (the Node driver of
the Python package under ~/.local/lib/python3.14 and the browser under ~/.cache/ms-playwright)."""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_headless import PROJECT, godot  # noqa: E402
from test_wishes import png  # noqa: E402

SONGS = [
    ("a", "ABBA", "Dancing Queen", (214, 86, 150)),
    ("b", "Queen", "Bohemian Rhapsody", (200, 160, 40)),
    ("c", "Nena", "99 Luftballons", (220, 60, 50)),
    ("d", "Falco", "Rock Me Amadeus", (70, 120, 220)),
    ("e", "Queen", "Don't Stop Me Now", (60, 180, 120)),
]


def png_of(colour: tuple[int, int, int]) -> bytes:
    import struct
    import zlib

    w = h = 64
    raw = b"".join(b"\x00" + bytes(colour) * w for _ in range(h))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))  # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    locale = sys.argv[2] if len(sys.argv) > 2 else "de"
    out.mkdir(parents=True, exist_ok=True)
    assert png(1, 1)  # the test helper stays importable: the product test and this script share it
    with tempfile.TemporaryDirectory(prefix="usn-wish-") as t:
        tmp = Path(t)
        root = tmp / "songs"
        for d, artist, title, colour in SONGS:
            (root / d).mkdir(parents=True)
            (root / d / "s.txt").write_text(f"#TITLE:{title}\n#ARTIST:{artist}\n#MP3:s.wav\n#COVER:c.png\n#BPM:120\n#GAP:0\n: 0 4 0 la\nE\n")
            (root / d / "s.wav").write_bytes(bytes(8))
            (root / d / "c.png").write_bytes(png_of(colour))
        cfg = tmp / "cfg"
        cfg.mkdir()
        (cfg / "settings.json").write_text(json.dumps({"version": 1, "device": None, "calibration": None, "language": locale, "difficulty": "normal", "general.song_wishes": True}))
        handshake = tmp / "url.txt"
        env = dict(os.environ, USN_WISH_BIND="127.0.0.1", USN_WISH_PORT="8765")
        cmd = ["gamescope", "--backend", "headless", "-W", "1920", "-H", "1080", "-w", "1920", "-h", "1080", "--",
               godot(), "--path", str(PROJECT), "--resolution", "1920x1080", "--script", str(HERE / "wish_probe.gd"), "--",
               "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={cfg}", f"--usn-lib={root}", f"--usn-shots={out}", f"--usn-handshake={handshake}"]
        tv = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.time() + 120
            while not handshake.exists():
                assert tv.poll() is None, "\n".join(x[-1500:] for x in tv.communicate())
                assert time.time() < deadline, "the helper never served"
                time.sleep(0.1)
            time.sleep(0.2)
            url = handshake.read_text()
            driver = Path.home() / ".local/lib/python3.14/site-packages/playwright/driver"
            chrome = next((Path.home() / ".cache/ms-playwright").glob("chromium-*/chrome-linux64/chrome"))
            phone = subprocess.run([str(driver / "node"), str(HERE / "wish_phone.js"), url, str(out), str(driver / "package"), str(chrome)], capture_output=True, text=True, timeout=180)
            assert phone.returncode == 0, phone.stdout + phone.stderr
            stdout, stderr = tv.communicate(timeout=180)
        finally:
            if tv.poll() is None:
                tv.kill()
        line = next((x for x in stdout.splitlines() if x.startswith("WISH ")), None)
        assert line and "SCRIPT ERROR" not in stderr, stdout[-2000:] + stderr[-2000:]
        print(locale, line[5:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
