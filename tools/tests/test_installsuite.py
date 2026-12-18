# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import subprocess
import sys

import pytest

from usn import installsuite as s

EXPECTED = {
    "install_crash": "adapter-crashed",
    "hang": "adapter-timeout",
    "home_dotdir": "file-outside-xdg",
    "no_import": "import-missing",
    "short_play": "play-too-short",
    "uninstall_deletes_songs": "songs-changed-by-uninstall",
    "uninstall_alters_songs": "songs-changed-by-uninstall",
    "reinstall_fails": "reinstall-failed",
    "reinstall_damages_songs": "reinstall-damaged-songs",
    "uninstall_deletes_settings": "settings-changed-by-uninstall",
    "reinstall_damages_settings": "reinstall-damaged-settings",
}


# Wall-clock limits per suite step. The fake steps take milliseconds, but a loaded runner can stall
# one for longer than a tight limit and add `adapter-timeout`. Only the adapter that is meant to
# hang (it sleeps 60 s) gets a short one; every other check must never reach its limit.
NO_TIMEOUT_S = 60.0
HANG_TIMEOUT_S = 2.0


def check(adapter):
    limit = HANG_TIMEOUT_S if adapter.fault == "hang" else NO_TIMEOUT_S
    return s.check_install(adapter, timeout=limit)[0]


def ids(adapter):
    return {f["id"] for f in check(adapter)}


def test_fake_passes():
    assert check(s.FakeAdapter()) == []


def test_every_fault_is_covered():
    assert set(EXPECTED) == set(s.FAULTS)


@pytest.mark.parametrize("fault", s.FAULTS)
def test_mutated_fake_fails_with_own_reason(fault):
    assert EXPECTED[fault] in ids(s.FakeAdapter(fault))


def test_single_violations_give_single_reason():
    assert ids(s.FakeAdapter("no_import")) == {"import-missing"}
    assert ids(s.FakeAdapter("short_play")) == {"play-too-short"}
    assert ids(s.FakeAdapter("home_dotdir")) == {"file-outside-xdg", "uninstall-left-files"}


def test_hang_ends_in_reason_code():
    first = check(s.FakeAdapter("hang"))[0]
    assert first["id"] == "adapter-timeout"
    assert first["message"].startswith("launch ")  # the hanging step, not a slow one before it


def test_nothing_written_to_real_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    check(s.FakeAdapter())
    assert list(tmp_path.iterdir()) == []


def test_pair_differing_manifest_is_information():
    r = s.check_pair(s.FakeAdapter(build_id="a"), s.FakeAdapter(build_id="b"), timeout=NO_TIMEOUT_S)
    assert r["ok"] and not r["manifest_identical"]
    assert set(r["manifest_diff"]["changed"]) == {"app.bin", "build-id"}


def test_pair_identical_manifest():
    r = s.check_pair(s.FakeAdapter(), s.FakeAdapter(), timeout=NO_TIMEOUT_S)
    assert r["ok"] and r["manifest_identical"]


def test_pair_fails_when_one_fails():
    r = s.check_pair(s.FakeAdapter(), s.FakeAdapter("short_play"), timeout=NO_TIMEOUT_S)
    assert not r["ok"]


def test_cli():
    def run(*a):
        return subprocess.run(
            [sys.executable, "-m", "usn.installsuite", "--timeout", str(NO_TIMEOUT_S), *a],
            capture_output=True,
            text=True,
        )

    ok = run()
    assert ok.returncode == 0 and json.loads(ok.stdout)["ok"]
    bad = run("--fault", "short_play")
    assert bad.returncode == 1 and "play-too-short" in bad.stdout


# --- real adapter against a stand-in artefact: real install.sh, tarball, launcher, control protocol

FAKE_GAME = """#!/usr/bin/env python3
import json, sys
playing = 0
for line in sys.stdin:
    cmd = json.loads(line)["cmd"]
    if cmd == "quit":
        print('{"ok":true}', flush=True)
        break
    if cmd == "start":
        playing = 2
    state = {"screen": "menu", "playing": False, "clock_ms": 0}
    if cmd == "state" and playing:
        playing -= 1
        state = {"screen": "play" if playing else "result", "playing": bool(playing),
                 "clock_ms": 9400}
    print(json.dumps({"ok": True, "state": state}), flush=True)
"""


def make_artefact(tmp_path, game=FAKE_GAME):
    import shutil
    import tarfile

    root = tmp_path / "pack" / "usn-nova"
    (root / "game").mkdir(parents=True)
    (root / "usn-nova").write_text(
        '#!/bin/sh\nhere=$(dirname "$(readlink -f "$0")")\nexec "$here/game/usn-nova.x86_64" "$@"\n'
    )
    (root / "game" / "usn-nova.x86_64").write_text(game)
    for f in (root / "usn-nova", root / "game" / "usn-nova.x86_64"):
        f.chmod(0o755)
    out = tmp_path / "art"
    out.mkdir()
    with tarfile.open(out / "usn-nova.tar.xz", "w:xz") as t:
        t.add(root, arcname="usn-nova")
    shutil.copy(
        s.Path(__file__).resolve().parents[2] / "product" / "install.sh", out / "install.sh"
    )
    import hashlib

    digest = hashlib.sha256((out / "usn-nova.tar.xz").read_bytes()).hexdigest()
    (out / "usn-nova.tar.xz.sha256").write_text(f"{digest}  usn-nova.tar.xz\n")
    return out


def test_real_adapter_passes_on_a_stand_in_artefact(tmp_path):
    a, b = make_artefact(tmp_path / "a"), make_artefact(tmp_path / "b")
    report = s.check_pair(
        s.ArtefactAdapter(a, tmp_base=tmp_path),
        s.ArtefactAdapter(b, tmp_base=tmp_path),
        timeout=NO_TIMEOUT_S,
    )
    assert report["ok"], report


def test_real_adapter_reports_a_game_that_cannot_start(tmp_path):
    art = make_artefact(tmp_path, game="#!/bin/sh\necho 'ERROR: extension' >&2\nexit 3\n")
    found, _ = s.check_install(s.ArtefactAdapter(art, tmp_base=tmp_path), timeout=NO_TIMEOUT_S)
    assert [f["id"] for f in found] == ["launch-failed"]


def test_real_adapter_reports_other_files_left_after_uninstall(tmp_path):
    class LeakyAdapter(s.ArtefactAdapter):
        def uninstall(self, env):
            super().uninstall(env)
            (s.Path(env["HOME"]) / ".local/opt/unexpected").write_text("left over")

    found, _ = s.check_install(
        LeakyAdapter(make_artefact(tmp_path), tmp_base=tmp_path), timeout=NO_TIMEOUT_S
    )
    assert [f["id"] for f in found] == ["uninstall-left-files"]
    assert found[0]["message"] == ".local/opt/unexpected"


def test_real_adapter_detects_a_corrupt_checksum(tmp_path):
    art = make_artefact(tmp_path)
    (art / "usn-nova.tar.xz.sha256").write_text("0" * 64 + "  usn-nova.tar.xz\n")
    found, _ = s.check_install(s.ArtefactAdapter(art, tmp_base=tmp_path), timeout=NO_TIMEOUT_S)
    assert [f["id"] for f in found] == ["install-failed"]
