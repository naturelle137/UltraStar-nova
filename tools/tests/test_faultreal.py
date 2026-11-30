# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import pytest

from usn import faultreal


@pytest.fixture(scope="module")
def rows(tmp_path_factory):
    return faultreal.run(tmp_path_factory.mktemp("faultreal"))


def test_rows(rows):
    assert [r["id"] for r in rows] == [f"RDY-{n}" for n in range(27, 40)]
    assert {r["id"] for r in rows if r["status"] == "not_reachable"} == {"RDY-29", "RDY-31"}
    assert all(
        r["status"] == "pass"
        for r in rows
        if r["id"] not in {"RDY-29", "RDY-31", "RDY-35", "RDY-37"}
    ), rows
    assert {r["id"] for r in rows if r["status"] == "deviation"} == {"RDY-35", "RDY-37"}


@pytest.mark.parametrize("field", [0, 1, 2])
def test_wrong_verdict_is_red(field):
    actual = list(faultreal.EXPECTED[28])
    actual[field] = [] if field == 2 else "wrong"
    assert faultreal.judge(28, tuple(actual))["status"] == "deviation"
