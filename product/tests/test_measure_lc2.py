# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""LC-2/MD2 and measure.py (WP-M5-07): the integration measurement does not pretend to measure the
condition. It runs `--usn-measure`, which prepares nothing and plays no song, so a request for
LC-2 stops before any host resource is touched and names the harness that does measure it."""

import os
import subprocess
import sys
from pathlib import Path

MEASURE = Path(__file__).resolve().parent / "measure.py"


def test_measure_py_refuses_lc2_and_names_the_harness():
    env = {k: v for k, v in os.environ.items() if k != "USN_WORK_DIR"}  # nothing may be touched
    r = subprocess.run([sys.executable, "-I", str(MEASURE), "--lc", "LC-2/MD2"], capture_output=True, text=True, env=env, check=False)
    assert r.returncode == 2 and "usn-lc2run" in r.stderr and r.stdout == ""
