# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core latency calibration estimator (product/core/crates/latcal) against the latcal suite."""

import shutil
import subprocess

import pytest

from usn import latconf
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "latcal"


@pytest.fixture(scope="module")
def rust_latcal(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-latcal-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return [str(target / "debug" / "usn-latcal")]


def test_latcal_suite_passes(rust_latcal, capsys):
    assert latconf.run(rust_latcal) == 0, capsys.readouterr().out
