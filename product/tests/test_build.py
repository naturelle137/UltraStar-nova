# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""product/build.sh Godot import step (#381): a cold import exits 0, an import failure fails
the build; the engine comes from USN_GODOT or usn-godot, never from PATH (#514). Runs a copy of the script and project; cargo is stubbed, the library is the one
product/build.sh built before (product/godot/bin).
"""

import os
import re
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


def build(
    tmp_path: Path, godot_bin: str, *flags: str, **extra: str
) -> subprocess.CompletedProcess:
    root = tmp_path / "product"
    if not root.exists():
        shutil.copytree(
            PROJECT, root / "godot", ignore=shutil.ignore_patterns(".godot", "bin")
        )
        (root / "target" / "debug").mkdir(parents=True)
        shutil.copy(PROJECT / "bin" / "libusn_gdext.so", root / "target" / "debug")
        shutil.copy(PROJECT / "bin" / "usn-wishd", root / "target" / "debug")  # the song wishes helper (#833)
        shutil.copy(BUILD, root)
        shutil.copy(BUILD.with_name("bundle-prep.sh"), root)
        # FFmpeg build stubbed too: a prefix with the libraries the extension links (ADR-0038).
        lib = tmp_path / "ffmpeg" / "lib"
        lib.mkdir(parents=True)
        for so in [*PROJECT.glob("bin/libav*.so.*"), *PROJECT.glob("bin/libsw*.so.*")]:
            shutil.copy(so, lib)
        (root / "video").mkdir()
        script(root / "video" / "build-ffmpeg.sh", f"echo '{lib.parent}'")
        (tmp_path / "path").mkdir()
        script(tmp_path / "path" / "cargo", "exit 0")
    env = os.environ | {
        "PATH": f"{tmp_path / 'path'}:{os.environ['PATH']}",
        "USN_GODOT": godot_bin,
        **extra,
    }
    return subprocess.run(
        [root / "build.sh", *flags],
        check=False,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )


RETRY = re.compile(r"build\.sh: Godot import (crashed \(exit 1(34|39)|hung \(exit 1(24|37))\), retrying")


def test_cold_and_warm_import_succeed(tmp_path):
    for _ in ("cold", "warm"):
        p = build(tmp_path, godot())
        assert p.returncode == 0, p.stderr
        assert "build.sh: OK" in p.stdout
        # The shell reports a crashed Godot here; only build.sh's bounded retry notice may remain.
        noise = [ln for ln in p.stderr.splitlines() if not RETRY.fullmatch(ln)]
        assert noise == [], p.stderr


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


def test_import_crash_is_retried_but_real_failures_are_not(tmp_path):
    """Sporadic engine crash (exit 134/139) is retried (bounded); errors and other exits are not."""
    count = tmp_path / "count"
    flaky = script(tmp_path / "flaky", f'echo x >>{count}; [ "$(wc -l <{count})" -ge 3 ] || exit 139')
    p = build(tmp_path, str(flaky))
    assert p.returncode == 0, p.stderr
    assert count.read_text().count("x") == 3 and "build.sh: OK" in p.stdout
    count.unlink()
    always = script(tmp_path / "always", f"echo x >>{count}; exit 134")
    p = build(tmp_path, str(always))
    assert p.returncode != 0 and "Godot import failed (exit 134)" in p.stderr
    assert count.read_text().count("x") == 3
    count.unlink()
    parse = script(tmp_path / "parse", f"echo x >>{count}; echo 'SCRIPT ERROR: Parse Error: x'")
    assert build(tmp_path, str(parse)).returncode != 0
    assert count.read_text().count("x") == 1


@pytest.mark.parametrize(
    ("hang", "rc"), [("exec sleep 60", 124), ("trap '' TERM; exec sleep 60", 137)]
)
def test_hung_import_is_ended_and_retried(tmp_path, hang, rc):
    """An import that does not return is ended after USN_IMPORT_TIMEOUT and retried (bounded),
    also when it ignores SIGTERM. The limit leaves the returning stub attempt room on a loaded
    runner."""
    count = tmp_path / "count"
    retry = f"build.sh: Godot import hung (exit {rc}), retrying"
    twice = script(tmp_path / "twice", f'echo x >>{count}; [ "$(wc -l <{count})" -ge 3 ] || {{ {hang}; }}')
    p = build(tmp_path, str(twice), USN_IMPORT_TIMEOUT="5")
    assert p.returncode == 0, p.stderr
    assert count.read_text().count("x") == 3 and "build.sh: OK" in p.stdout
    assert p.stderr.splitlines().count(retry) == 2
    count.unlink()
    always = script(tmp_path / "always", f"echo x >>{count}; {hang}")
    p = build(tmp_path, str(always), USN_IMPORT_TIMEOUT="5")
    assert p.returncode != 0 and f"Godot import failed (exit {rc})" in p.stderr
    assert count.read_text().count("x") == 3 and "build.sh: OK" not in p.stdout


def test_default_engine_is_newest_usn_godot_not_path(tmp_path):
    engines = tmp_path / ".local/share/usn-godot"
    engines.mkdir(parents=True)
    for version, body in (("4.5.1", "exit 3"), ("4.7.2", "echo newest >>$HOME/ran")):
        script(engines / f"Godot_v{version}-stable_linux.x86_64", body)
    (tmp_path / "bin").mkdir()
    script(tmp_path / "bin" / "godot", "exit 4")
    path = f"{tmp_path / 'bin'}:{tmp_path / 'path'}:{os.environ['PATH']}"
    p = build(tmp_path, "", HOME=str(tmp_path), PATH=path)
    assert p.returncode == 0, p.stderr
    assert (tmp_path / "ran").read_text() == "newest\n"

    shutil.rmtree(engines)
    p = build(tmp_path, "", HOME=str(tmp_path), PATH=path)
    assert p.returncode == 1
    assert "Godot not found (set USN_GODOT)" in p.stderr


def test_release_bundles_the_worker_and_dev_build_does_not(tmp_path):
    """--release hands the launcher to bundle-prep.sh (stubbed here; test_bundle.py runs the real
    one) and fails the build when it fails; the dev build never calls it."""
    called = tmp_path / "bundle-called"
    root = tmp_path / "product"
    assert build(tmp_path, godot()).returncode == 0
    script(root / "bundle-prep.sh", f'echo "$1" >>{called}; mkdir -p "$1"; echo "#!/bin/sh" >"$1/usn-prep"')
    script(tmp_path / "path" / "uv", "exit 0")
    assert build(tmp_path, godot()).returncode == 0 and not called.exists()
    (root / "target" / "release").mkdir()
    shutil.copy(root / "target" / "debug" / "libusn_gdext.so", root / "target" / "release")
    shutil.copy(root / "target" / "debug" / "usn-wishd", root / "target" / "release")
    p = build(tmp_path, godot(), "--release")
    assert p.returncode == 0, p.stderr
    assert called.read_text() == "godot/bin\n"
    assert (root / "godot" / "bin" / "usn-prep").read_text() == "#!/bin/sh\n"
    script(root / "bundle-prep.sh", "exit 1")
    p = build(tmp_path, godot(), "--release")
    assert p.returncode != 0 and "build.sh: OK" not in p.stdout


def test_release_writes_notices_and_fails_on_an_unlisted_component(tmp_path):
    """WP-M3-14: --release runs usn-release-notices (stubbed uv; the generator has its own tests)
    over the game folder and the prep notices; its failure fails the build; dev builds skip it."""
    calls = tmp_path / "uv-calls"
    root = tmp_path / "product"
    assert build(tmp_path, godot()).returncode == 0
    script(root / "bundle-prep.sh", 'mkdir -p "$1"; echo "#!/bin/sh" >"$1/usn-prep"')
    script(tmp_path / "path" / "uv", f'echo "$@" >>{calls}\nexit "${{STUB_UV_RC:-0}}"')
    (root / "target" / "release").mkdir()
    shutil.copy(root / "target" / "debug" / "libusn_gdext.so", root / "target" / "release")
    shutil.copy(root / "target" / "debug" / "usn-wishd", root / "target" / "release")
    assert build(tmp_path, godot()).returncode == 0 and not calls.exists()
    p = build(tmp_path, godot(), "--release")
    assert p.returncode == 0, p.stderr
    args = calls.read_text()
    assert "usn-release-notices" in args and "--out godot/bin/notices" in args
    assert "--prep-notices godot/bin/usn-prep-env/notices" in args
    assert (root / "godot" / "bin" / "notices").is_dir()
    p = build(tmp_path, godot(), "--release", STUB_UV_RC="1")
    assert p.returncode != 0 and "release notices failed" in p.stderr


@pytest.mark.parametrize("override", [False, True])
def test_the_build_installs_the_preparation_models(tmp_path, override):
    """#611: no one runs a command. Without USN_MODEL_SOURCE the source is the data directory
    beside the checkout; a source without the files warns and the build goes on."""
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    build(repo, godot())  # lays out the product copy; without prep/ there is no launcher
    prep = repo / "product" / "prep"
    (prep / ".venv" / "bin").mkdir(parents=True)
    (prep / "pyproject.toml").write_text("")
    calls = tmp_path / "calls"
    script(prep / ".venv" / "bin" / "python", f'echo "$@" >>"{calls}"\nexit "${{STUB_RC:-0}}"')
    script(repo / "path" / "uv", "exit 0")
    env = {"USN_MODEL_SOURCE": str(tmp_path / "elsewhere") if override else ""}
    source = env["USN_MODEL_SOURCE"] or f"{repo.resolve()}-data/models"
    p = build(repo, godot(), **env)
    assert p.returncode == 0, p.stdout + p.stderr
    assert calls.read_text() == f"-m usn_prep install-models --from {source}\n"
    assert "models incomplete" not in p.stderr
    p = build(repo, godot(), STUB_RC="1", **env)
    assert p.returncode == 0, p.stdout + p.stderr
    assert f"preparation models incomplete (source {source}" in p.stderr
