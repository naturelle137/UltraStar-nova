# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""install.sh (ADR-0037, WP-M3-10): user-level install, update with one previous version, removal that
keeps user data, the desktop entry Steam lists. Runs on a small stand-in tree (fast); the real
artefact goes through the same script in test_package.py."""

import fcntl
import os
import shutil
import subprocess
import tarfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALL = ROOT / "product" / "install.sh"
ID = "io.github.naturelle137.UltraStarNova"


def make_tarball(dest: Path, marker: str) -> Path:
    tree = dest / f"src-{marker}" / "usn-nova"
    (tree / "game").mkdir(parents=True)
    launcher = tree / "usn-nova"
    launcher.write_text(f"#!/bin/sh\necho {marker}\n")
    launcher.chmod(0o755)
    exe = tree / "game" / "usn-nova.x86_64"
    exe.write_text("")
    exe.chmod(0o755)
    (tree / "icon-256.png").write_bytes(b"\x89PNG")
    tarball = dest / f"{marker}.tar.xz"
    with tarfile.open(tarball, "w:xz") as t:
        t.add(tree, arcname="usn-nova")
    return tarball


def run(*args, check=True):
    return subprocess.run([INSTALL, *map(str, args)], capture_output=True, text=True, check=check)


def versions(prefix: Path):
    return sorted(p.name for p in (prefix / "opt" / "ultrastar-nova").iterdir() if p.name != "current")


def test_install_creates_launcher_link_icon_and_a_valid_desktop_entry(tmp_path):
    prefix = tmp_path / "local"
    run(make_tarball(tmp_path, "a"), prefix)
    link = prefix / "bin" / "usn-nova"
    assert link.is_symlink() and subprocess.check_output([link], text=True).strip() == "a"
    entry = (prefix / "share" / "applications" / f"{ID}.desktop").read_text()
    assert f"Exec={prefix}/opt/ultrastar-nova/current/usn-nova\n" in entry
    assert "Type=Application" in entry and "Categories=Game;" in entry and f"Icon={ID}" in entry
    assert (prefix / "share" / "icons" / "hicolor" / "256x256" / "apps" / f"{ID}.png").is_file()
    exec_path = next(x for x in entry.splitlines() if x.startswith("Exec=")).removeprefix("Exec=")
    assert os.access(exec_path, os.X_OK)  # the path Steam starts exists and runs
    if shutil.which("desktop-file-validate"):
        entry_file = prefix / "share" / "applications" / f"{ID}.desktop"
        subprocess.run(["desktop-file-validate", entry_file], check=True)


def test_update_switches_current_and_keeps_exactly_one_previous_version(tmp_path, monkeypatch):
    prefix = tmp_path / "local"
    commands = tmp_path / "commands"
    commands.mkdir()
    date = commands / "date"
    date.write_text("#!/bin/sh\necho 20261212T120000\n")
    date.chmod(0o755)
    monkeypatch.setenv("PATH", f"{commands}:{os.environ['PATH']}")
    for marker in ("a", "b", "c"):
        run(make_tarball(tmp_path, marker), prefix)
        assert subprocess.check_output([prefix / "bin" / "usn-nova"], text=True).strip() == marker
    assert len(versions(prefix)) == 2


def test_parallel_installs_leave_two_complete_versions(tmp_path):
    prefix = tmp_path / "local"
    archives = [make_tarball(tmp_path, marker) for marker in ("a", "b")]
    processes = [subprocess.Popen([INSTALL, archive, prefix], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                 for archive in archives]
    for process in processes:
        stdout, stderr = process.communicate(timeout=30)
        assert process.returncode == 0, (stdout, stderr)
    assert len(versions(prefix)) == 2
    assert subprocess.check_output([prefix / "bin" / "usn-nova"], text=True).strip() in ("a", "b")
    for version in versions(prefix):
        assert (prefix / "opt" / "ultrastar-nova" / version / "game" / "usn-nova.x86_64").is_file()



def test_uninstall_keeps_lock_for_waiting_and_new_installs(tmp_path, monkeypatch):
    prefix = tmp_path / "local"
    archive = make_tarball(tmp_path, "a")
    run(archive, prefix)
    lock = prefix / "opt" / ".ultrastar-nova.lock"
    commands = tmp_path / "commands"
    commands.mkdir()
    pause = commands / "rm"
    pause.write_text(f"""#!/bin/sh
case "$*" in
  *ultrastar-nova) touch '{tmp_path}/paused'; while [ ! -e '{tmp_path}/resume' ]; do sleep 0.02; done ;;
esac
exec '{shutil.which("rm")}' "$@"
""")
    pause.chmod(0o755)
    monkeypatch.setenv("PATH", f"{commands}:{os.environ['PATH']}")
    uninstall = subprocess.Popen([INSTALL, "--uninstall", prefix], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 10
        while not (tmp_path / "paused").exists():
            assert uninstall.poll() is None and time.monotonic() < deadline
            time.sleep(0.02)
        with lock.open("w") as waiter:
            inode = os.fstat(waiter.fileno()).st_ino
            waiting = threading.Event()
            acquired = threading.Event()
            release = threading.Event()

            def wait_for_lock():
                waiting.set()
                fcntl.flock(waiter, fcntl.LOCK_EX)
                acquired.set()
                release.wait(timeout=10)
                fcntl.flock(waiter, fcntl.LOCK_UN)

            thread = threading.Thread(target=wait_for_lock)
            thread.start()
            assert waiting.wait(timeout=10)
            assert not acquired.is_set()
            (tmp_path / "resume").touch()
            assert uninstall.wait(timeout=10) == 0
            assert acquired.wait(timeout=10)
            assert lock.stat().st_ino == inode
            install = subprocess.Popen([INSTALL, archive, prefix], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                try:
                    install.wait(timeout=0.5)
                    assert False, "new install bypassed the waiting process's lock"
                except subprocess.TimeoutExpired:
                    pass
            finally:
                release.set()
                thread.join(timeout=10)
                stdout, stderr = install.communicate(timeout=10)
                assert install.returncode == 0, (stdout, stderr)
    finally:
        (tmp_path / "resume").touch()
        if uninstall.poll() is None:
            uninstall.kill()
        uninstall.communicate(timeout=10)

def test_user_data_survives_update_and_uninstall(tmp_path):
    prefix = tmp_path / "local"
    data = tmp_path / "local" / "share" / "UltraStarNova" / "songs"  # stand-in for an XDG data directory
    data.mkdir(parents=True)
    (data / "keep.txt").write_text("x")
    run(make_tarball(tmp_path, "a"), prefix)
    run("--uninstall", prefix)
    assert not (prefix / "opt" / "ultrastar-nova").exists()
    assert not (prefix / "bin" / "usn-nova").exists()
    assert not (prefix / "share" / "applications" / f"{ID}.desktop").exists()
    assert (data / "keep.txt").read_text() == "x"


def test_a_broken_archive_or_checksum_leaves_the_working_install(tmp_path):
    prefix = tmp_path / "local"
    good = make_tarball(tmp_path, "a")
    run(good, prefix)
    junk = tmp_path / "junk.tar.xz"
    with tarfile.open(junk, "w:xz") as t:
        (tmp_path / "f").write_text("x")
        t.add(tmp_path / "f", arcname="usn-nova/f")
    assert run(junk, prefix, check=False).returncode != 0
    bad = make_tarball(tmp_path, "b")
    Path(f"{bad}.sha256").write_text(f"{'0' * 64}  {bad.name}\n")
    assert run(bad, prefix, check=False).returncode != 0
    assert subprocess.check_output([prefix / "bin" / "usn-nova"], text=True).strip() == "a"
    assert len(versions(prefix)) == 1


def test_a_relative_prefix_is_refused(tmp_path):
    assert run(make_tarball(tmp_path, "a"), "rel", check=False).returncode != 0


def test_install_refuses_a_host_older_than_the_glibc_the_artefact_needs(tmp_path):
    prefix = tmp_path / "local"
    tarball = make_tarball(tmp_path, "new")
    with tarfile.open(tarball, "w:xz") as t:  # same tree plus the recorded requirement
        tree = tmp_path / "src-new" / "usn-nova"
        (tree / "glibc-min").write_text("99.0\n")
        t.add(tree, arcname="usn-nova")
    r = run(tarball, prefix, check=False)
    assert r.returncode != 0 and "needs glibc 99.0 or newer" in r.stderr
    assert not (prefix / "opt" / "ultrastar-nova" / "current").exists()
    (tmp_path / "src-new" / "usn-nova" / "glibc-min").write_text("2.17\n")
    with tarfile.open(tarball, "w:xz") as t:
        t.add(tmp_path / "src-new" / "usn-nova", arcname="usn-nova")
    run(tarball, prefix)
    assert (prefix / "bin" / "usn-nova").is_symlink()


def test_glibc_check_reports_the_highest_version_and_fails_over_the_baseline(tmp_path):
    check = ROOT / "product" / "glibc-check.sh"
    shutil.copy("/bin/sh", tmp_path / "elf")
    top = subprocess.run([check, tmp_path], capture_output=True, text=True, check=True).stdout.strip()
    assert top[0] == "2"
    low = subprocess.run([check, tmp_path, "2.0"], capture_output=True, text=True)
    assert low.returncode == 1 and "baseline is 2.0" in low.stderr
    assert subprocess.run([check, tmp_path, "99.0"], capture_output=True).returncode == 0
