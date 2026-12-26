# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""scripts/check_shared.py and scripts/changelog-release.py: shared lists stay mergeable (#909)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ("check_shared.py", "changelog-release.py", "changelog-section.sh")

LOG = """# Changelog

## [Unreleased]

### Added
- already there

## [0.1.0] - 2026-12-31

### Added
- the MVP
"""
KEYS = ("APP_TITLE", "MENU_PLAY", "PARTY_NAME", "SONG_ROW", "ZOOM")
LAST = KEYS[-1]


def po(keys):
    return 'msgid ""\nmsgstr ""\n\n' + "".join(
        f'msgid "{k}"\nmsgstr "{k.lower()}"\n\n' for k in keys
    )


def git(repo, *args):
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout


def write(repo, name, text):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def commit(repo, message):
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repository whose branch `base` stands for main."""
    for name, value in (("NAME", "t"), ("EMAIL", "t@example.invalid")):
        monkeypatch.setenv(f"GIT_AUTHOR_{name}", value)
        monkeypatch.setenv(f"GIT_COMMITTER_{name}", value)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("USN_BASE_REF", "base")
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    for script in SCRIPTS:
        shutil.copy2(ROOT / "scripts" / script, repo / "scripts" / script)
    write(repo, "CHANGELOG.md", LOG)
    for locale in ("de", "en"):
        write(repo, f"product/godot/i18n/{locale}.po", po(KEYS))
    write(repo, "changelog.d/README.md", "fragments\n")
    git(repo, "init", "-q", "-b", "base")
    commit(repo, "base")
    git(repo, "checkout", "-qb", "work")
    return repo


def check(repo):
    return subprocess.run(
        [sys.executable, "-I", str(repo / "scripts/check_shared.py")],
        capture_output=True,
        text=True,
        check=False,
    )


def release(repo, version, *args):
    return subprocess.run(
        [sys.executable, "-I", str(repo / "scripts/changelog-release.py"), version, *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_unchanged_tree_and_fragment_pass(repo):
    assert check(repo).returncode == 0
    write(repo, "changelog.d/12.md", "### Fixed\n- a thing\n  over two lines\n")
    assert check(repo).returncode == 0, check(repo).stderr


@pytest.mark.parametrize("committed", [False, True])
def test_new_unreleased_line_is_refused(repo, committed):
    write(repo, "CHANGELOG.md", LOG.replace("- already there\n", "- already there\n- sneaked in\n"))
    if committed:
        commit(repo, "x")
    r = check(repo)
    assert r.returncode == 1 and "sneaked in" in r.stderr and "already there" not in r.stderr


def test_line_taken_from_a_released_section_is_refused(repo):
    write(repo, "CHANGELOG.md", LOG.replace("- already there\n", "- already there\n- the MVP\n"))
    assert check(repo).returncode == 1


def test_stale_branch_keeps_the_lines_main_released_meanwhile(repo):
    write(repo, "other", "x")
    commit(repo, "work")
    git(repo, "checkout", "-q", "base")
    write(repo, "CHANGELOG.md", LOG.replace("### Added\n- already there\n\n", ""))
    commit(repo, "release")
    git(repo, "checkout", "-q", "work")
    assert check(repo).returncode == 0, check(repo).stderr


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("12.md", ""),
        ("12.md", "### Added\n"),
        ("12.md", "- no heading\n"),
        ("12.md", "### Removed\n- x\n"),
        ("12.md", "### Added\nprose\n"),
        ("notes.md", "### Added\n- x\n"),
        ("12.txt", "### Added\n- x\n"),
    ],
)
def test_malformed_fragment_is_refused_by_gate_and_release(repo, name, text):
    write(repo, f"changelog.d/{name}", text)
    assert check(repo).returncode == 1
    assert release(repo, "0.2.0").returncode == 1
    assert (repo / "CHANGELOG.md").read_text() == LOG and (repo / "changelog.d" / name).exists()


def test_release_moves_unreleased_and_fragments_into_one_section(repo):
    write(repo, "changelog.d/100.md", "### Fixed\n- fix 100\n\n### Added\n- add 100\n")
    write(repo, "changelog.d/99.md", "### Changed\n- change 99\n### Added\n- add 99\n")
    r = release(repo, "v0.2.0-rc.1", "--date", "2027-01-02")
    assert r.returncode == 0, r.stderr
    notes = subprocess.run(
        [str(repo / "scripts/changelog-section.sh"), "v0.2.0-rc.1"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert notes.strip() == (
        "### Added\n- already there\n- add 99\n- add 100\n\n"
        "### Changed\n- change 99\n\n### Fixed\n- fix 100"
    )
    log = (repo / "CHANGELOG.md").read_text()
    assert "## [Unreleased]\n\n## [0.2.0-rc.1] - 2027-01-02\n" in log and log.endswith(
        LOG[LOG.index("## [0.1.0]") :]
    )
    assert [p.name for p in (repo / "changelog.d").iterdir()] == ["README.md"]
    assert check(repo).returncode == 0, check(repo).stderr


def test_release_refuses_empty_result_bad_version_and_existing_section(repo):
    assert release(repo, "0.1.0").returncode == 1
    assert release(repo, "next").returncode == 1
    empty = LOG.replace("- already there\n", "")
    write(repo, "CHANGELOG.md", empty)
    r = release(repo, "0.2.0")
    assert r.returncode == 1 and "nothing to release" in r.stderr
    assert (repo / "CHANGELOG.md").read_text() == empty


@pytest.mark.parametrize("marker", ["<<<<<<< HEAD", ">>>>>>> other", "||||||| base", ">>>>>>>"])
def test_conflict_marker_in_any_tracked_text_file_is_refused(repo, marker):
    write(repo, "docs/a.md", f"Title\n=======\n{marker}\n")
    assert check(repo).returncode == 0  # not tracked yet
    git(repo, "add", "docs/a.md")
    r = check(repo)
    assert r.returncode == 1 and "docs/a.md:3" in r.stderr and "docs/a.md:2" not in r.stderr


def catalogues(repo, keys, en=None):
    write(repo, "product/godot/i18n/de.po", po(keys))
    write(repo, "product/godot/i18n/en.po", po(en or keys))


@pytest.mark.parametrize(
    "keys",
    [
        ("APP_TITLE", "MENU_PLAY", "MENU_QUIT", "PARTY_NAME", "SONG_ROW", "ZOOM"),
        ("AAA_FIRST", "APP_TITLE", "MENU_PLAY", "PARTY_NAME", "SONG_ROW", "ZOOM"),
        ("APP_TITLE", "MENU_PLAY", "PARTY_NAME", "SONG_ROW", "ZOOM_A", "ZOOM_B", "ZOOM"),
        ("APP_TITLE", "MENU_A", "MENU_B", "MENU_PLAY", "PARTY_NAME", "SONG_ROW", "ZOOM"),
    ],
)
def test_new_key_at_its_place_passes(repo, keys):
    if keys[-3:] == ("ZOOM_A", "ZOOM_B", "ZOOM"):  # sorts behind the last entry: stands before it
        assert keys[-1] == LAST
    if "MENU_A" in keys:  # both precede MENU_PLAY, so they follow APP_TITLE in order
        assert keys.index("MENU_B") == keys.index("MENU_A") + 1
    catalogues(repo, keys)
    assert check(repo).returncode == 0, check(repo).stderr


@pytest.mark.parametrize(
    ("keys", "key", "place"),
    [
        ((*KEYS, "MENU_QUIT"), "MENU_QUIT", "directly after MENU_PLAY"),
        ((*KEYS, "ZOOM_A"), "ZOOM_A", "directly before ZOOM, the last entry"),
        (
            ("APP_TITLE", "MENU_QUIT", "MENU_PLAY", "PARTY_NAME", "SONG_ROW", "ZOOM"),
            "MENU_QUIT",
            "after MENU_PLAY",
        ),
    ],
)
@pytest.mark.parametrize("locale", ["de", "en"])
def test_new_key_elsewhere_is_refused(repo, keys, key, place, locale):
    good = ("APP_TITLE", "MENU_PLAY", "MENU_QUIT", "PARTY_NAME", "SONG_ROW", "ZOOM")
    if key == "ZOOM_A":
        good = ("APP_TITLE", "MENU_PLAY", "PARTY_NAME", "SONG_ROW", "ZOOM_A", "ZOOM")
    catalogues(repo, *((keys, good) if locale == "de" else (good, keys)))
    r = check(repo)
    assert r.returncode == 1 and f"{locale}.po: new key {key}" in r.stderr and place in r.stderr, (
        r.stderr
    )


def test_missing_base_is_an_error_not_a_pass(repo, monkeypatch):
    monkeypatch.setenv("USN_BASE_REF", "origin/main")  # this repository has no remote
    r = check(repo)
    assert r.returncode == 1 and "fetch" in r.stderr
    monkeypatch.setenv("USN_BASE_REF", "nowhere")
    assert check(repo).returncode == 1


def test_shallow_checkout_fetches_main(repo, tmp_path, monkeypatch):
    """CI: actions/checkout has one commit of the branch and no origin/main."""
    write(repo, "CHANGELOG.md", LOG.replace("- already there\n", "- already there\n- sneaked in\n"))
    commit(repo, "x")
    git(repo, "branch", "main", "base")
    clone = tmp_path / "ci"
    git(tmp_path, "clone", "-q", "--depth=1", "--branch=work", f"file://{repo}", str(clone))
    monkeypatch.delenv("USN_BASE_REF")
    r = check(clone)
    assert r.returncode == 1 and "sneaked in" in r.stderr and "already there" not in r.stderr, (
        r.stderr
    )
    assert git(clone, "rev-parse", "--is-shallow-repository").strip() == "true"
