# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the collections in the song list (WP-M5-02): the panel, the song list with a collection
shown, the name wheel and a member whose song is gone, in German and English.

Generated synthetic songs only. The real song list is drawn on a rendering display (gamescope, headless
backend) and driven by controller events only (collection_probe.gd). Usage:
  uv run --project tools python product/tests/collection_shots.py OUTDIR [1920x1080 ...]
Needs a built product (product/build.sh) and USN_GODOT."""

import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_browse import SEED  # noqa: E402
from test_collection_panel import SIZE, probe  # noqa: E402
from test_songlist import lib  # noqa: E402


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    sizes = sys.argv[2:] or ["1920x1080"]
    for locale in ("de", "en"):
        for size in sizes:
            w, h = size.split("x")
            wrap = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--"]
            with tempfile.TemporaryDirectory(prefix="usn-coll-") as t:
                tmp = Path(t)
                root, _ = lib(tmp, SIZE, SEED)
                shots = out / locale / size
                shots.mkdir(parents=True, exist_ok=True)
                extra = (f"--usn-shots={shots}", "--resolution", size)
                probe(tmp, root, 1, "pad", locale, *extra, wrap=wrap)
                two = probe(tmp, root, 2, "pad", locale, *extra, wrap=wrap)
                shutil.rmtree(root / two["removed"]["lists"][0]["members"][0])
                probe(tmp, root, 3, "pad", locale, *extra, wrap=wrap)
                print(locale, size, sorted(p.name for p in shots.iterdir()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
