# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import subprocess
import sys

import pytest

from usn import flow, padsuite

FAKE = [sys.executable, "-m", "usn.padsuite", "--fake"]


def test_catalogue_and_fake():
    report = padsuite.run(FAKE)
    assert report["ok"], report
    assert "not KPI-08 evidence" in report["evidence"]
    scripts = dict(padsuite.SCRIPTS)
    del scripts["missing_audio"]
    assert padsuite.run(FAKE, scripts)["failures"]["missing_audio"] == "missing script"


@pytest.mark.parametrize(
    ("fault", "finding"),
    [
        ("focus_trap", "focus trap"),
        ("unreachable", "unreachable element"),
        ("dead_button", "dead button"),
        ("reconnect", "disconnect/reconnect"),
        ("loop", "endless loop"),
    ],
)
def test_mutations(fault, finding):
    report = padsuite.run(FAKE + ["--fault", fault], timeout=0.15 if fault == "loop" else 5)
    assert not report["ok"]
    assert any(finding in message for message in report["failures"].values())


@pytest.mark.parametrize("op", ["keyboard", "mouse", "navigate", "select", "start"])
def test_forbidden_operations(op):
    proc = subprocess.run(
        FAKE,
        input=json.dumps(flow.request(op, target="song")) + "\n",
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(proc.stdout)["ok"] is False
