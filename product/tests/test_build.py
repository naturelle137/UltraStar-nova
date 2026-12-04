# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""product/build.sh Godot import step (#381): a cold import exits 0, an import failure fails
the build. Runs a copy of the script and project; cargo is stubbed, the library is the one
product/build.sh built before (product/godot/bin).
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from test_headless import PROJECT, godot

BUILD = PROJECT.parent / "build.sh"


def script(path: Path, body: str) -> Path:
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return path


def build(tmp_path: Path, godot_bin: str) -> subprocess.CompletedProcess:
    root = tmp_path / "product"
    if not root.exists():
        shutil.copytree(
            PROJECT, root / "godot", ignore=shutil.ignore_patterns(".godot", "bin")
        )
        (root / "target" / "debug").mkdir(parents=True)
        shutil.copy(PROJECT / "bin" / "libusn_gdext.so", root / "target" / "debug")
        shutil.copy(BUILD, root)
        (tmp_path / "path").mkdir()
        script(tmp_path / "path" / "cargo", "exit 0")
    env = os.environ | {
        "PATH": f"{tmp_path / 'path'}:{os.environ['PATH']}",
        "USN_GODOT": godot_bin,
    }
    return subprocess.run(
        [root / "build.sh"],
        check=False,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )


def test_cold_and_warm_import_succeed(tmp_path):
    for _ in ("cold", "warm"):
        p = build(tmp_path, godot())
        assert p.returncode == 0, p.stderr
        assert "build.sh: OK" in p.stdout
        assert p.stderr == ""  # the shell reports a crashed Godot here


def test_unloadable_library_fails_the_build(tmp_path):
    assert build(tmp_path, godot()).returncode == 0
    (tmp_path / "product" / "target" / "debug" / "libusn_gdext.so").write_text(
        "not a library"
    )
    p = build(tmp_path, godot())
    assert p.returncode != 0
    assert "Godot import failed (exit 0)" in p.stderr
    assert "build.sh: OK" not in p.stdout


@pytest.mark.parametrize(
    "body",
    [
        "exit 134",
        "echo 'SCRIPT ERROR: Parse Error: x'",
        "printf '\\033[91mERROR:\\033[0m x\\n' >&2",
    ],
)
def test_import_failure_fails_the_build(tmp_path, body):
    p = build(tmp_path, str(script(tmp_path / "godot", body)))
    assert p.returncode != 0
    assert "Godot import failed" in p.stderr
    assert "build.sh: OK" not in p.stdout
