# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
from pathlib import Path

from usn import licence_check, version

FIX = Path(__file__).resolve().parents[1] / "licence-fixtures"


def test_version_prints_one_line_json(capsys):
    assert version.main() == 0
    out = capsys.readouterr().out
    assert out.count("\n") == 1
    assert json.loads(out)["tool"] == "usn"


def test_licence_check_rejects_nc_package(capsys):
    rc = licence_check.main(["--lock", str(FIX / "bad.lock"), "--metadata-path", str(FIX)])
    assert rc == 1
    assert json.loads(capsys.readouterr().out)["violations"][0]["package"] == "badpkg"


def test_licence_check_unknown_package_fails(tmp_path):
    res = licence_check.check(FIX / "bad.lock", tmp_path / "none.toml", [str(tmp_path)])
    assert res["violations"][0]["licence"] == "unknown"


def test_licence_allowlist_exempts(tmp_path):
    al = tmp_path / "a.toml"
    al.write_text('[[allow]]\npackage = "badpkg"\nreason = "test"\n')
    assert licence_check.check(FIX / "bad.lock", al, [str(FIX)])["violations"] == []


def test_licence_check_passes_real_lockfile():
    assert licence_check.main([]) == 0
