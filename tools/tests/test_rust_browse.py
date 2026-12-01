# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core browse (product/core/crates/browse) vs. the browse conformance runner (ML-C7)."""

import shutil
import subprocess

import pytest

from usn import browseconf
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "browse"


@pytest.fixture(scope="module")
def rust_browse(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-browse-target")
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
    return str(target / "debug" / "usn-browse")


def test_browse_suite_passes(rust_browse):
    cases = browseconf.load_cases(browseconf.DEFAULT_CASES)
    report = browseconf.run([rust_browse], cases)
    failed = [c for c in report["cases"] if c["status"] != "pass"]
    assert failed == [], failed
    assert report["summary"]["spec"]["passed"] > 0
