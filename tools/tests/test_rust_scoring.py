# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core scoring (product/core/crates/scoring) against the scoring golden vectors (ML-C3)."""

import shutil
import subprocess

import pytest

from usn import scoring_suite as ss
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "scoring"


@pytest.fixture(scope="module")
def rust_scoring(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-scoring-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return [str(target / "debug" / "usn-scoring")]


def test_scoring_suite_passes(rust_scoring):
    report = ss.run_scoring(rust_scoring)
    assert report["ok"], report["failures"]
    assert report["cases"] >= 20


def test_scoring_is_deterministic(rust_scoring):
    assert ss.run_scoring(rust_scoring) == ss.run_scoring(rust_scoring)
