# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the play screen with the song's video (#821, UID-F3, UID-V1) at 1920x1080 on a
rendering display (gamescope headless backend). One run per song: `play_video_probe.gd` plays the
first song of the library until the video shows at --at-ms and saves the window as PNG.

  uv run --project tools --locked python -I product/tests/play_video_shots.py --library DIR --out FILE.png
        [--size 1920x1080] [--at-ms 6000] [--placement full|frame]
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "product/tests/play_video_probe.gd"


def godot() -> str:
    env = os.environ.get("USN_GODOT")
    if env:
        return env
    return str(max((Path.home() / ".local/share/usn-godot").glob("Godot_v*_linux.x86_64")))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--library", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--at-ms", default="6000")
    ap.add_argument("--placement", default="full", choices=["full", "frame"])
    a = ap.parse_args()
    w, h = a.size.split("x")
    with tempfile.TemporaryDirectory() as cfg:
        Path(cfg, "display.json").write_text(json.dumps({"version": 1, "render_scale": 100, "glow": "full", "video": a.placement}))
        cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "-r", "60", "--",
               godot(), "--path", str(ROOT / "product/godot"), "--display-driver", "x11", "--audio-driver", "Dummy", "--resolution", a.size,
               "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start", f"--usn-config-dir={cfg}",
               f"--usn-probe-folder={a.library}", f"--usn-shot={a.out}", f"--usn-shot-ms={a.at_ms}"]
        p = subprocess.run(cmd, capture_output=True, text=True)
    line = next((l for l in p.stdout.splitlines() if l.startswith("PLAY_VIDEO_SHOT ")), None)
    print(line or p.stderr[-2000:])
    return 0 if line else 1


if __name__ == "__main__":
    sys.exit(main())
