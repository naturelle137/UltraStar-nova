# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core song model (product/core/crates/songmodel) vs. the song-model conformance runner (DR-IF01)."""

import shutil
import subprocess

import pytest

from usn import modelconf
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "songmodel"


@pytest.fixture(scope="module")
def rust_songmodel(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-songmodel-target")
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
    return str(target / "debug" / "usn-songmodel")


def test_song_model_suite_passes(rust_songmodel):
    report = modelconf.run([rust_songmodel])
    assert report["ok"], report
