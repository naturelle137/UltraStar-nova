# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core library (product/core/crates/library) against the library conformance runner (ML-C5)."""

import shutil
import subprocess

import pytest

from usn import libscale, libsuite
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "library"


@pytest.fixture(scope="module")
def rust_library(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-library-target")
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
    return str(target / "debug" / "usn-library")


def test_library_suite_passes(rust_library, tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    manifest = libscale.write_library(tmp_path / "scale", 300, 1)
    queries = libscale.make_queries(manifest, per_class=5)
    report = libsuite.run([rust_library], tmp_path / "scale", queries, tmp_path)
    assert report["ok"], report
    assert not report["fault_failures"]
