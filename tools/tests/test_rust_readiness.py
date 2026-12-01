# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core readiness (product/core/crates/readiness) against the readiness suite (DR-IF03)."""

import shutil
import subprocess

import pytest

from usn import readyconf as rc
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "readiness"


@pytest.fixture(scope="module")
def rust_readiness(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-readiness-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return [str(target / "debug" / "usn-readiness")]


def test_readiness_suite_passes(rust_readiness):
    report = rc.run_suite(lambda req: rc.call_subprocess(rust_readiness, req), rc.load_cases())
    assert report["spec"]["failed"] == {}
    assert report["spec"]["cases"] > 0
    assert report["ok"], report
    assert report["assumption"]["failed"] == {}, "assumption disagreements must be listed in the PR"
