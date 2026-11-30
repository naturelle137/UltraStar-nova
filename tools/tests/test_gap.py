# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers and input validation for KPI-G30."""

import json
import subprocess
import sys

import pytest

from usn.gap import compute


@pytest.mark.parametrize(
    "direction,baseline,estimate,within,meets",
    [
        ("higher", 0, 91, True, False),
        ("higher", 0, 90, True, False),
        ("higher", 0, 89, False, False),
        ("higher", 0, 100, True, True),
        ("higher", 0, 101, True, True),
        ("lower", 200, 109, True, False),
        ("lower", 200, 110, True, False),
        ("lower", 200, 111, False, False),
        ("lower", 200, 100, True, True),
        ("lower", 200, 99, True, True),
    ],
)
def test_margin(direction, baseline, estimate, within, meets):
    result = compute(direction, 100, baseline, estimate, estimate - 10, estimate + 10)
    assert result["within_margin"] is within
    assert result["meets_threshold"] is meets
    assert result["statistically_uncertain"] is False


def test_uncertainty_and_exact_decimal_boundary():
    result = compute("higher", "0.3", "0", "0.27", "0.239", "0.301")
    assert result["within_margin"] and result["statistically_uncertain"]
    assert result["margin"] == "0.03"
    assert result["ci"] == ["0.239", "0.301"]


@pytest.mark.parametrize(
    "args",
    [
        ("higher", 100, 100, 90, 89, 91),
        ("higher", 100, 101, 90, 89, 91),
        ("lower", 100, 99, 110, 109, 111),
        ("higher", "NaN", 0, 90, 89, 91),
        ("higher", 100, 0, "inf", 89, 91),
        ("higher", 100, 0, 90, None, 91),
        ("higher", 100, 0, 90, 91, 89),
        ("higher", 100, 0, 90, 91, 92),
        ("other", 100, 0, 90, 89, 91),
    ],
)
def test_invalid(args):
    with pytest.raises(ValueError):
        compute(*args)


def test_cli():
    cmd = [
        sys.executable,
        "-m",
        "usn.gap",
        "--direction",
        "higher",
        "--threshold",
        "100",
        "--baseline",
        "0",
        "--estimate",
        "90",
        "--ci-low",
        "89",
        "--ci-high",
        "91",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)
    assert data["within_margin"] and data["threshold"] == "100"
    assert "cto" in data["recommendation"]
    bad = subprocess.run(cmd[:-2], capture_output=True, text=True)
    assert bad.returncode != 0 and not bad.stdout
