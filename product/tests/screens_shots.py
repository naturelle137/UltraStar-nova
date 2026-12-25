# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of every stop of the screen fit walk (WP-M5-05, KPI-09): the probe of
test_screens.py under a rendering display, one PNG per stop, locale and window size. Synthetic
songs, no corpus.

Usage: uv run --project tools python product/tests/screens_shots.py OUTDIR [--locale en]
       [--res 1280x800 --res 1920x1080]   (needs gamescope and a built product, see product/build.sh)
"""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_headless import PROJECT, godot  # noqa: E402
from test_screens import PROBE, dialog_library, library  # noqa: E402


def shoot(out: Path, tmp: Path, lib: Path, wav: Path, locale: str, res: str, extra: list[str]) -> None:
    w, h = res.split("x")
    cfg = tmp / f"cfg-{locale}-{res}-{'-'.join(extra) or 'walk'}"
    data = cfg.with_suffix(".data")
    data.mkdir(parents=True, exist_ok=True)
    cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
           godot(), "--path", str(PROJECT), "--resolution", res, "--script", str(PROBE), "--",
           "--usn-audio=null", f"--usn-config-dir={cfg}", f"--usn-event-log={cfg}.events.jsonl", f"--usn-lib={lib}",
           f"--usn-locale={locale}", f"--usn-res={res}", f"--usn-shots={out}", *extra]  # fmt: skip
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900, check=False, env={**os.environ, "XDG_DATA_HOME": str(data)})
    line = next((x for x in r.stdout.splitlines() if x.startswith("SCREENS ")), None)
    assert line and "SCRIPT ERROR" not in r.stderr, r.stdout[-800:] + r.stderr[-800:]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--locale", default="en")
    ap.add_argument("--res", action="append")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        lib, wav = library(tmp)
        dialogs = dialog_library(tmp)[0]
        os.environ["USN_PREP_CMD"] = "false"  # offers the sing choice for the plain file; it never runs
        for res in a.res or ["1280x800", "1920x1080"]:
            shoot(a.out, tmp, lib, wav, a.locale, res, ["--usn-flow=start"])
            shoot(a.out, tmp, lib, wav, a.locale, res, [f"--usn-mic={wav}"])
            shoot(a.out, tmp, dialogs, wav, a.locale, res, [f"--usn-mic={wav}", "--usn-flow=dialogs"])
    print(len(list(a.out.glob("*.png"))), "screenshots in", a.out)


if __name__ == "__main__":
    main()
