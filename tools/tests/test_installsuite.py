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
}


def ids(adapter):
    return {f["id"] for f in s.check_install(adapter, timeout=0.3)[0]}


def test_fake_passes():
    assert s.check_install(s.FakeAdapter())[0] == []


def test_every_fault_is_covered():
    assert set(EXPECTED) == set(s.FAULTS)


@pytest.mark.parametrize("fault", s.FAULTS)
def test_mutated_fake_fails_with_own_reason(fault):
    assert EXPECTED[fault] in ids(s.FakeAdapter(fault))


def test_single_violations_give_single_reason():
    assert ids(s.FakeAdapter("no_import")) == {"import-missing"}
    assert ids(s.FakeAdapter("short_play")) == {"play-too-short"}
    assert ids(s.FakeAdapter("home_dotdir")) == {"file-outside-xdg"}


def test_hang_ends_in_reason_code():
    assert s.check_install(s.FakeAdapter("hang"), timeout=0.2)[0][0]["id"] == "adapter-timeout"


def test_nothing_written_to_real_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    s.check_install(s.FakeAdapter())
    assert list(tmp_path.iterdir()) == []


def test_pair_differing_manifest_is_information():
    r = s.check_pair(s.FakeAdapter(build_id="a"), s.FakeAdapter(build_id="b"))
    assert r["ok"] and not r["manifest_identical"]
    assert set(r["manifest_diff"]["changed"]) == {"app.bin", "build-id"}


def test_pair_identical_manifest():
    r = s.check_pair(s.FakeAdapter(), s.FakeAdapter())
    assert r["ok"] and r["manifest_identical"]


def test_pair_fails_when_one_fails():
    assert not s.check_pair(s.FakeAdapter(), s.FakeAdapter("short_play"))["ok"]


def test_cli():
    def run(*a):
        return subprocess.run(
            [sys.executable, "-m", "usn.installsuite", *a], capture_output=True, text=True
        )

    ok = run()
    assert ok.returncode == 0 and json.loads(ok.stdout)["ok"]
    bad = run("--fault", "short_play")
    assert bad.returncode == 1 and "play-too-short" in bad.stdout
