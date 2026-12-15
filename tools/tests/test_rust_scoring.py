# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core scoring (product/core/crates/scoring) against the scoring golden vectors (ML-C3)."""

import shutil
import subprocess

import pytest

from usn import scorebase
from usn import scoring_suite as ss
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "scoring"


@pytest.fixture(scope="module")
def rust_scoring(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-scoring-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return [str(target / "debug" / "usn-scoring")]


@pytest.mark.parametrize("rules", ["0", "1"])
def test_scoring_suite_passes(rust_scoring, rules):
    report = ss.run_scoring([*rust_scoring, "--rules", rules], ss.CASES_DIRS[rules])
    assert report["ok"], report["failures"]
    assert report["cases"] >= (26 if rules == "1" else 20)


def test_rules_v1_is_the_default_and_passes_cases_v1(rust_scoring):
    report = ss.run_scoring(rust_scoring, ss.CASES_DIRS["1"])
    assert report["ok"], report["failures"]


def test_product_passes_the_contour_vectors(rust_scoring):
    """The contour mode of `:auto` songs (ADR-0034) against the golden vectors of the reference."""
    report = ss.run_scoring([*rust_scoring, "--rules", "1"], ss.CASES_CONTOUR_DIR)
    assert report["ok"] and report["cases"] >= 20, report["failures"]


def test_contour_mode_cli_contract_and_errors(rust_scoring):
    case = ss.CASES_CONTOUR_DIR / "perfect"
    ok = subprocess.run(
        [*rust_scoring, "batch", "--song", str(case / "song.json"), "--perf",
         str(case / "pitch-track.json"), "--mode", "contour",
         "--contour", str(case / "contour.json")],
        capture_output=True, text=True,
    )  # fmt: skip
    assert ok.returncode == 0 and '"mode":"contour"' in ok.stdout
    for extra in (["--mode", "contour"], ["--contour", str(case / "contour.json")]):
        bad = subprocess.run(
            [*rust_scoring, "batch", "--song", str(case / "song.json"), "--perf",
             str(case / "pitch-track.json"), *extra],
            capture_output=True, text=True,
        )  # fmt: skip
        assert bad.returncode == 1 and bad.stdout == ""
    notes = subprocess.run(
        [*rust_scoring, "batch", "--song", str(case / "song.json"), "--perf",
         str(case / "pitch-track.json"), "--mode", "contour", "--contour",
         str(case / "pitch-track.json")],
        capture_output=True, text=True,
    )  # fmt: skip
    assert notes.returncode == 1  # a pitch track is not a contour: schema checked


def test_scoring_is_deterministic(rust_scoring):
    assert ss.run_scoring(rust_scoring) == ss.run_scoring(rust_scoring)


def test_product_kpi10_totals_equal_the_reference(rust_scoring):
    """KPI-10 F with the product binary, rules v1: strictly monotone and every total equal to
    the reference total (scoring-rules-v1.md §Product)."""
    prod = scorebase.kpi10(rust_scoring, rules="1")
    ref = scorebase.kpi10(rules="1")
    assert prod["ok"] and prod["rules"]["version"] == "1" and prod["songs"] >= 10
    assert prod["per_song"] == ref["per_song"]


def test_unknown_rule_version_is_a_usage_error(rust_scoring):
    p = subprocess.run(
        [*rust_scoring, "--rules", "9", "batch", "--song", "x", "--perf", "y"], capture_output=True
    )
    assert p.returncode != 0 and p.stdout == b""
