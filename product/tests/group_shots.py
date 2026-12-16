# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the grouped song list (WP-M5-04): every grouping, the jump to the next group and the
artist filter, in German and English.

Generated synthetic songs only. The real song list is drawn on a rendering display (gamescope, headless
backend) and driven by controller events only (grouping_probe.gd). Usage:
  uv run --project tools python product/tests/group_shots.py OUTDIR [1920x1080 ...]
Needs a built product (product/build.sh) and USN_GODOT."""

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_browse import SEED  # noqa: E402
from test_grouping import SIZE, probe, with_gaps  # noqa: E402
from test_songlist import lib  # noqa: E402


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    sizes = sys.argv[2:] or ["1920x1080"]
    for locale in ("de", "en"):
        for size in sizes:
            w, h = size.split("x")
            wrap = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--"]
            with tempfile.TemporaryDirectory(prefix="usn-group-") as t:
                tmp = Path(t)
                root, entries = lib(tmp, SIZE, SEED)
                with_gaps(root, entries)
                shots = out / locale / size
                shots.mkdir(parents=True, exist_ok=True)
                probe(tmp, root, "pad", locale, f"--usn-shots={shots}", "--resolution", size, wrap=wrap)
                print(locale, size, sorted(p.name for p in shots.iterdir()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
