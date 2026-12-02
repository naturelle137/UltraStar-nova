# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core i18n (product/core/crates/i18n) vs the i18n-format suite."""

import shutil
import subprocess

import pytest

from usn import i18nconf as ic
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "i18n"


@pytest.fixture(scope="module")
def rust_i18n(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-i18n-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return [str(target / "debug" / "usn-i18n")]


def test_i18n_suite_passes(rust_i18n):
    report = ic.run(rust_i18n)
    assert report["cases"] > 0
    assert report["ok"], report["failures"]
