# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""scripts/changelog-section.sh: release notes of one version (ADR-0037)."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "changelog-section.sh"

LOG = """# Changelog

## [Unreleased]

### Added
- next thing

## [0.1.0] - 2026-12-31

### Added
- the MVP

## [0.1.0-rc.1] - 2026-12-20

### Added
- the candidate

## [0.0.9]

- older
"""


def run(tmp_path, ref, text=LOG):
    f = tmp_path / "CHANGELOG.md"
    f.write_text(text)
    return subprocess.run([str(SCRIPT), ref, str(f)], capture_output=True, text=True)


def test_tag_selects_its_section_only(tmp_path):
    r = run(tmp_path, "v0.1.0")
    assert r.returncode == 0
    assert "- the MVP" in r.stdout
    assert "next thing" not in r.stdout and "older" not in r.stdout
    assert "## [" not in r.stdout


def test_prerelease_tag_selects_its_own_section(tmp_path):
    r = run(tmp_path, "v0.1.0-rc.1")
    assert r.returncode == 0 and "- the candidate" in r.stdout and "MVP" not in r.stdout
    assert "candidate" not in run(tmp_path, "v0.1.0").stdout


def test_unreleased_for_dry_run(tmp_path):
    r = run(tmp_path, "Unreleased")
    assert r.returncode == 0 and "- next thing" in r.stdout and "MVP" not in r.stdout


def test_missing_or_empty_section_fails(tmp_path):
    assert run(tmp_path, "v0.2.0").returncode != 0
    assert run(tmp_path, "v0.1.0", "## [0.1.0]\n\n## [0.0.9]\n- x\n").returncode != 0


def test_repo_changelog_newest_release_has_notes():
    # the dry run of the release job (workflow_dispatch) takes the newest versioned section
    heading = re.search(r"^## \[(\d[^\]]*)\]", (ROOT / "CHANGELOG.md").read_text(), re.M)
    r = subprocess.run([str(SCRIPT), "v" + heading.group(1)], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip()
