# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core codec (product/core/crates/codec) against the codec conformance suite (DR-IF02)."""

import shutil
import subprocess

import pytest

from usn import conformance as cf
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "codec"


@pytest.fixture(scope="module")
def rust_codec(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-codec-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return [str(target / "debug" / "usn-codec")]


def test_codec_suite_passes(rust_codec):
    report = cf.run_codec(rust_codec)
    assert report["ok"], report["failures"]
    assert report["cases"] >= 31


def test_roundtrip_passes(rust_codec):
    report = cf.run_roundtrip(rust_codec)
    assert report["ok"], report["failures"]
