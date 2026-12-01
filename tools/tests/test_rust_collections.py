# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core collections (product/core/crates/collections) against the collections
conformance suite (ML-C8, DR-M23, DR-TV02)."""

import shutil
import subprocess

import pytest

from usn import collconf
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "collections"


@pytest.fixture(scope="module")
def rust_collections(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-collections-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-collections")


def test_collections_suite_passes(rust_collections, monkeypatch, tmp_path):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    report = collconf.run([rust_collections])
    assert report["ok"], report["failures"]
    assert report["spec"]["cases"] >= 4 and report["assumption"]["cases"] >= 20
    assert report["spec"]["passed"] == report["spec"]["cases"]
    assert report["assumption"]["passed"] == report["assumption"]["cases"]


def test_cli_needs_work_dir_or_store_path(rust_collections, monkeypatch, tmp_path):
    monkeypatch.delenv("USN_WORK_DIR", raising=False)
    p = subprocess.run([rust_collections], input='{"ops": []}', capture_output=True, text=True)
    assert p.returncode == 2 and "USN_WORK_DIR" in p.stderr
    store = tmp_path / "store.json"
    p = subprocess.run(
        [rust_collections, str(store)], input='{"ops": []}', capture_output=True, text=True
    )
    assert p.returncode == 0 and p.stdout == '{"results": []}'
