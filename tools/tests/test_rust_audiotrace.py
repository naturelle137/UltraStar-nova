# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core audio trace validator (crates/audiotrace) against the audio-trace suite (DR-IF06)."""

import json
import shutil
import subprocess

import pytest

from usn import audioconf, audiocontract
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "audiotrace"


@pytest.fixture(scope="module")
def rust_audiotrace(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-audiotrace-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return [str(target / "debug" / "usn-audiotrace")]


def test_audiotrace_suite_passes(rust_audiotrace):
    report = audioconf.run(rust_audiotrace)
    assert report["failures"] == {}, report
    assert report["ok"], report
    assert report["spec"]["failed"] == 0
    assert report["assumption"]["failed"] == 0, "assumption disagreements must be listed in the PR"
    assert report["cases"] > 0


def test_audiotrace_matches_reference_on_mutations(rust_audiotrace):
    """Differential check beyond the suite: generated faulty and truncated traces."""
    faults = (None, "backwards", "drift", "discontinuity", "timestamp", "offset")
    texts = [audiocontract.fake(f) for f in faults]
    texts += [t.replace('"xruns": 0', '"xruns": 1', 1) for t in texts[:1]]
    texts += [t[: len(t) // 2] for t in texts[:3]]
    for text in texts:
        want = audioconf.reference(text)
        got = subprocess.run(rust_audiotrace, input=text.encode(), capture_output=True, check=True)
        assert json.loads(got.stdout) == want, text
