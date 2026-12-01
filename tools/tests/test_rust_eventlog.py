# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core event log (product/core/crates/eventlog) against the event log suite (DR-IF10 (a),
DR-AP09, TL-K2, DR-TV03)."""

import os
import shutil
import subprocess

import pytest

from usn import eventconf, eventlog
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "eventlog"
MANIFEST = str(CRATE / "Cargo.toml")


def _cargo():
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")


@pytest.fixture(scope="module")
def target(tmp_path_factory):
    _cargo()
    return tmp_path_factory.mktemp("rust-eventlog-target")


@pytest.fixture(scope="module")
def rust_eventlog(target):
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", MANIFEST, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-eventlog")


def test_suite_passes(rust_eventlog):
    report = eventconf.run_suite(eventconf.command_execute([rust_eventlog]))
    assert report["spec"]["passed"] == report["spec"]["total"] > 0
    assert report["assumption"]["passed"] == report["assumption"]["total"]
    assert report["ok"], report["failures"]


def test_rust_written_log_is_accepted_by_python(target, tmp_path):
    _cargo()
    env = {**os.environ, "USN_EVENTLOG_OUT": str(tmp_path)}
    test = subprocess.run(
        ["cargo", "test", "--locked", "--manifest-path", MANIFEST, "--target-dir", str(target)],
        capture_output=True,
        text=True,
        env=env,
    )
    assert test.returncode == 0, test.stdout[-2000:] + test.stderr[-2000:]
    events, errors = eventlog.read((tmp_path / "rust-written.jsonl").read_text(encoding="utf-8"))
    assert not errors
    assert eventlog.tl_k2(eventlog.sessions(events)[0])["tl_k2_ms"] == 600
