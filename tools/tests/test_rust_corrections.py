# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core song corrections (crates/corrections) vs. the corrections conformance suite (ML-C15)."""

import shutil
import subprocess

import pytest

from usn import corrconf
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "corrections"


@pytest.fixture(scope="module")
def rust_corrections(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-corrections-target")
    build = subprocess.run(
        [
            "cargo", "build", "--locked",
            "--manifest-path", str(CRATE / "Cargo.toml"),
            "--target-dir", str(target),
        ],
        capture_output=True,
        text=True,
    )  # fmt: skip
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-corrections")


def test_corrections_suite_passes(rust_corrections):
    report = corrconf.run([rust_corrections])
    assert report["ok"], report
