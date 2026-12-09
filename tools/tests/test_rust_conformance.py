# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import importlib.util
import json
import shutil

import pytest

from usn import confall
from usn.paths import REPO_ROOT

_spec = importlib.util.spec_from_file_location(
    "rust_conformance", REPO_ROOT / "product" / "core" / "conformance.py"
)
rc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rc)


def test_table_names_only_registered_suites_and_distinct_crates():
    assert set(rc.SUITE_CRATES) <= set(confall.SUITES)
    # one crate per suite, except a crate that runs one suite per rule version
    shared = [c for c, _ in rc.SUITE_CRATES.values()]
    assert {c for c in shared if shared.count(c) > 1} <= {"scoring"}


def test_crates_follow_the_directory(tmp_path):
    (tmp_path / "readiness").mkdir()
    (tmp_path / "readiness" / "Cargo.toml").write_text("")
    (tmp_path / "scoring").mkdir()  # no manifest: not a crate
    assert rc.crates(tmp_path) == {"readiness": "readiness"}


def test_config_is_valid_for_confall_and_names_present_suites(tmp_path):
    cfg = rc.make_config(tmp_path / "t", tmp_path / "scale", tmp_path / "q.json")
    path = tmp_path / "cfg.json"
    path.write_text(json.dumps(cfg))
    config, timeout = confall.load_config(path)
    assert set(config) == set(rc.crates())
    assert timeout > 0
    assert config["library"][1] == [
        "--library",
        str(tmp_path / "scale"),
        "--queries",
        str(tmp_path / "q.json"),
    ]
    assert config["frames-cases"][0].endswith("usn-pitch --ops")
    assert config["codec"][0] == str(tmp_path / "t" / "debug" / "usn-codec")


def test_suite_without_crate_stays_missing(tmp_path):
    cfg = rc.make_config(tmp_path, tmp_path, tmp_path, {"codec": "codec"})
    assert set(cfg["suites"]) == {"codec"}


def test_work_dir_rejects_unset_relative_and_repo(tmp_path):
    for env in ({}, {"USN_WORK_DIR": "rel"}, {"USN_WORK_DIR": str(REPO_ROOT / "x")}):
        with pytest.raises(ValueError):
            rc.work_dir(env)
    assert rc.work_dir({"USN_WORK_DIR": str(tmp_path)}) == tmp_path.resolve()


@pytest.mark.skipif(
    shutil.which("cargo") is None, reason="cargo not installed (use distrobox usn-dev)"
)
def test_full_run_every_rust_suite_passes(tmp_path, monkeypatch, capfd):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    code = rc.main([])
    out = json.loads(capfd.readouterr().out)
    status = {n: r["status"] for n, r in out["suites"].items()}
    for suite in rc.crates():
        assert status[suite] == "pass", suite
    assert code == (2 if out["missing"] else 0)
