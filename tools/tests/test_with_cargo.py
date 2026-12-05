# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""scripts/dev/with-cargo.sh: the local gate must not skip the Rust tests silently (#439)."""

import os
import shutil
import subprocess

import pytest

from usn.paths import REPO_ROOT

WRAPPER = REPO_ROOT / "scripts" / "dev" / "with-cargo.sh"
SHIMS = WRAPPER.parent / "toolbox-bin"


@pytest.fixture
def path(tmp_path):
    """A PATH directory with only what the scripts need: no cargo, no distrobox."""
    for tool in ("bash", "dirname"):
        (tmp_path / tool).symlink_to(shutil.which(tool))
    return tmp_path


def fake(path, name, body):
    (path / name).write_text(f"#!/usr/bin/env bash\n{body}\n")
    (path / name).chmod(0o755)


def run(path, *cmd):
    env = {**os.environ, "PATH": str(path)}
    return subprocess.run([str(WRAPPER), *cmd], capture_output=True, text=True, env=env)


def test_cargo_on_path_is_used_as_is(path):
    fake(path, "cargo", 'echo "own $*"')
    fake(path, "distrobox", "exit 9")
    p = run(path, "bash", "-c", "cargo build")
    assert (p.returncode, p.stdout) == (0, "own build\n"), p.stderr


def test_without_cargo_the_toolbox_cargo_is_used(path):
    # The fake distrobox reports its arguments and the PATH it would forward into the container.
    fake(path, "distrobox", 'printf "%s\\n" "$@" "$PATH"; exit 3')
    p = run(path, "bash", "-c", 'cargo build --target-dir "a b"')
    assert p.returncode == 3, p.stderr
    *args, forwarded = p.stdout.splitlines()
    assert args == ["enter", "usn-dev", "--", "cargo", "build", "--target-dir", "a b"]
    assert str(SHIMS) not in forwarded.split(":")  # else the container recurses into the shim
    assert forwarded == str(path)


def test_without_cargo_and_distrobox_it_fails_and_names_what_did_not_run(path):
    p = run(path, "bash", "-c", "echo ran")
    assert p.returncode == 1
    assert p.stdout == ""
    assert "cargo not found" in p.stderr and "Not run: bash -c echo ran" in p.stderr
