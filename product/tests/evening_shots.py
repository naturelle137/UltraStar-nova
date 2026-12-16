# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the singing evening (WP-M5-03): the evening in the collection panel, an entry's actions,
the clear question, the entry whose file is gone, the next-song offer and the skipped entry on the
result screen, in German and English.

Generated synthetic songs only. The real screens are drawn on a rendering display (gamescope, headless
backend) and driven by controller events only (evening_probe.gd). Usage:
  uv run --project tools python product/tests/evening_shots.py OUTDIR [1920x1080 ...]
Needs a built product (product/build.sh) and USN_GODOT."""

import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_evening import make_library, probe, write_players  # noqa: E402


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    sizes = sys.argv[2:] or ["1920x1080"]
    for locale in ("de", "en"):
        for size in sizes:
            w, h = size.split("x")
            wrap = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--"]
            with tempfile.TemporaryDirectory(prefix="usn-evening-") as t:
                tmp = Path(t)
                root, wav = make_library(tmp / "src")
                library = shutil.copytree(root, tmp / "library")
                write_players(tmp, ["AB", "C"])
                shots = out / locale / size
                shots.mkdir(parents=True, exist_ok=True)
                probe(tmp, library, wav, f"--usn-shots={shots}", "--resolution", size, wrap=wrap, lang=locale)
                print(locale, size, sorted(p.name for p in shots.iterdir()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
