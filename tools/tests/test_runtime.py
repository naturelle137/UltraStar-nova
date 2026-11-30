# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import subprocess
import sys

import numpy as np
import pytest

from usn import runtime

EXPECTED = {
    "wrong_hash": "wrong-hash-accepted",
    "silent_fallback": "silent-device-fallback",
    "ignored_threads": "thread-cap-ignored",
    "nondeterministic": "nondeterministic-output",
    "shape": "output-shape-changed",
    "dtype": "output-dtype-changed",
}


def test_fake_passes():
    assert runtime.check_contract(runtime.FakeAdapter(), runtime.FAKE_MODEL) == []


@pytest.mark.parametrize("fault", runtime.FAULTS)
def test_mutated_fake_fails_named(fault):
    ids = {f["id"] for f in runtime.check_contract(runtime.FakeAdapter(fault), runtime.FAKE_MODEL)}
    assert EXPECTED[fault] in ids


def test_missing_device_reported():
    adapter = runtime.FakeAdapter()
    with pytest.raises(runtime.DeviceUnavailable):
        adapter.load(runtime.FAKE_MODEL, runtime.sha256(runtime.FAKE_MODEL), device="gpu")


def test_compare_reports_errors_and_tolerances():
    ref = {"y": np.array([1.0, 2.0])}
    out = {"y": np.array([1.0, 2.002])}
    r = runtime.compare(out, ref, {"y": (0.01, 0.01)})
    assert r["ok"] and r["outputs"]["y"]["max_abs"] == pytest.approx(0.002)
    assert r["outputs"]["y"]["max_rel"] == pytest.approx(0.001)
    assert not runtime.compare(out, ref, {"y": (0.001, 0.01)})["ok"]
    assert not runtime.compare(out, ref, {"y": (0.01, 0.0001)})["ok"]


@pytest.mark.parametrize(
    "out",
    [
        {"y": np.array([1.0, np.nan])},
        {"y": np.array([1.0])},
        {},
        {"y": np.ones(2), "z": np.ones(1)},
    ],
)
def test_compare_always_fails(out):
    assert not runtime.compare(out, {"y": np.ones(2)}, {"y": (1e9, 1e9), "z": (1e9, 1e9)})["ok"]


def test_cli():
    cmd = [sys.executable, "-m", "usn.runtime"]
    assert subprocess.run(cmd, capture_output=True).returncode == 0
    assert subprocess.run([*cmd, "--fault", "dtype"], capture_output=True).returncode == 1
