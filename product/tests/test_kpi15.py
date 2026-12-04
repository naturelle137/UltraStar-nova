# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-15 game-flow suite (usn.flow, DR-IF10) against the product through kpi15_adapter.py.

Suite defect (WP-M2-15 stays open until it is fixed): the case `select-sing-result-next` sets
`volume`, which neither the product nor the settings contract (usn.settings) has. The product's
answer is pinned here; every other step of every case must pass.
"""

import sys
from pathlib import Path

from usn import flow

IMPL = [sys.executable, str(Path(__file__).with_name("kpi15_adapter.py"))]
DEFECT_CASE = "select-sing-result-next"


def test_suite_fails_only_on_the_defective_volume_step():
    report = flow.run(IMPL, timeout=90)
    assert report["failures"] == {DEFECT_CASE: "settings: unknown-setting"}, report


def test_defective_case_passes_without_the_volume_step(monkeypatch):
    steps = flow.cases()[DEFECT_CASE]
    rest = [s for s in steps if s[0]["op"] != "settings"]
    assert len(rest) == len(steps) - 1
    monkeypatch.setattr(flow, "cases", lambda: {DEFECT_CASE: rest})
    report = flow.run(IMPL, timeout=90)
    assert report["ok"], report
