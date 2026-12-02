# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core highscore store (product/core/crates/highscores) against the highscore
conformance suite (DR-IF08, ML-C4, DR-TV02)."""

import shutil
import subprocess

import pytest

from usn import hsconf
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "highscores"


@pytest.fixture(scope="module")
def rust_highscores(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-highscores-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-highscores")


def test_highscores_suite_passes(rust_highscores, monkeypatch, tmp_path):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    report = hsconf.run_suite(hsconf.command_execute([rust_highscores]))
    assert report["ok"], report["failures"]
    assert report["spec"]["total"] >= 4 and report["assumption"]["total"] >= 20
