# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core presenttrace (product/core/crates/presenttrace) vs the present-trace suite."""

import shutil
import subprocess

import pytest

from usn import presentconf as pc
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "presenttrace"


@pytest.fixture(scope="module")
def rust_presenttrace(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-presenttrace-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return [str(target / "debug" / "usn-presenttrace")]


def test_presenttrace_suite_passes(rust_presenttrace):
    report = pc.run(rust_presenttrace)
    assert report["spec"]["failed"] == 0
    assert report["spec"]["cases"] > 0
    assert report["ok"], report["failures"]
    assert report["assumption"]["failed"] == 0, "assumption disagreements must be listed in the PR"
