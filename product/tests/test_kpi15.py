# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-15 game-flow suite (usn.flow, DR-IF10) against the product through kpi15_adapter.py."""

import sys
from pathlib import Path

from usn import flow

IMPL = [sys.executable, str(Path(__file__).with_name("kpi15_adapter.py"))]


def test_every_suite_case_passes():
    report = flow.run(IMPL, timeout=90)
    assert report == {"ok": True, "failures": {}}, report
