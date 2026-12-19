# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Temporary files of the test runs (#802): each suite's own pytest config is run on a throwaway
test that writes through both ``tmp_path`` and ``tmp_path_factory``, and the gate's wrapper
``with-disk-tmp.sh`` is run around a command that writes to its TMPDIR.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WRAPPER = ROOT / "scripts" / "dev" / "with-disk-tmp.sh"
CONFIGS = ["tools/pyproject.toml", "product/prep/pyproject.toml", "product/tests/pytest.ini"]
SUITE = """
def test_writes(tmp_path, tmp_path_factory):
    (tmp_path / "per-test").write_bytes(b"x")
    (tmp_path_factory.mktemp("shared") / "per-session").write_bytes(b"x")
    assert {ok}
"""


def run(project: Path, temp: Path, ok: bool) -> None:
    (project / "tests" / "test_writes.py").write_text(SUITE.format(ok=ok))
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env["PYTEST_DEBUG_TEMPROOT"] = str(temp)
    p = subprocess.run(
        [sys.executable, "-I", "-m", "pytest", "tests", "-p", "no:cacheprovider"],
        cwd=project, env=env, capture_output=True, text=True, timeout=120, check=False,
    )  # fmt: skip
    assert p.returncode == (0 if ok else 1), p.stdout + p.stderr


def left(temp: Path) -> list[str]:
    return sorted(f.name for f in temp.rglob("per-*") if not f.is_symlink())


@pytest.mark.parametrize("config", CONFIGS)
def test_a_passing_run_leaves_nothing_and_failed_runs_only_the_last(tmp_path, config):
    project, temp = tmp_path / "project", tmp_path / "temp"
    (project / "tests").mkdir(parents=True)
    temp.mkdir()
    shutil.copy(ROOT / config, project / Path(config).name)
    run(project, temp, ok=True)
    assert left(temp) == []
    for _ in range(3):
        run(project, temp, ok=False)
    assert left(temp) == ["per-session", "per-test"]


# writes where a test run would, with a read-only directory as some tests leave one
WRITE = 'mkdir "$TMPDIR/ro" && touch "$TMPDIR/ro/big" && chmod a-w "$TMPDIR/ro" && echo "$TMPDIR"'


def wrapped(home: Path, fs: str, command: str, tmpdir: Path) -> subprocess.CompletedProcess:
    """The wrapper with ``stat`` reporting ``fs`` as TMPDIR's file system."""
    bin_dir = home / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    (bin_dir / "stat").write_text(f"#!/bin/sh\necho {fs}\n")
    (bin_dir / "stat").chmod(0o755)
    tmpdir.mkdir(parents=True, exist_ok=True)
    env = os.environ | {"HOME": str(home), "TMPDIR": str(tmpdir)}
    env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"
    return subprocess.run(
        [WRAPPER, "sh", "-c", command], env=env, capture_output=True, text=True, check=False
    )


@pytest.mark.parametrize(
    ("tmpdir", "fs", "parent"),
    [
        ("home/job-tmp", "btrfs", "home/job-tmp"),
        ("home/ram", "tmpfs", "home/.cache/usn-check"),
        ("outside", "btrfs", "home/.cache/usn-check"),  # not shared with the toolbox
    ],
)
def test_the_wrapper_picks_a_disk_directory_and_removes_it(tmp_path, tmpdir, fs, parent):
    p = wrapped(tmp_path / "home", fs, WRITE, tmp_path / tmpdir)
    assert p.returncode == 0, p.stderr
    used = Path(p.stdout.strip())
    assert used.parent == tmp_path / parent
    assert not used.exists()


def test_the_wrapper_keeps_a_failed_run_until_the_next_one(tmp_path):
    home, job = tmp_path / "home", tmp_path / "home" / "job-tmp"
    p = wrapped(home, "btrfs", WRITE + "; exit 3", job)
    assert p.returncode == 3
    kept = Path(p.stdout.strip())
    assert (kept / "ro" / "big").exists() and str(kept) in p.stderr
    # a run that is still going on (this process stands in for it) is left alone
    running = kept.with_name(f"{kept.name.rsplit('-', 1)[0]}-{os.getpid()}")
    running.mkdir()
    assert wrapped(home, "btrfs", "true", job).returncode == 0
    assert list(job.iterdir()) == [running]


def test_the_wrapper_sees_through_a_symlinked_home(tmp_path):
    (tmp_path / "real").mkdir()
    (tmp_path / "home").symlink_to(tmp_path / "real")
    p = wrapped(tmp_path / "home", "btrfs", WRITE, tmp_path / "real" / "job-tmp")
    assert p.returncode == 0, p.stderr
    assert Path(p.stdout.strip()).parent == tmp_path / "real" / "job-tmp"
