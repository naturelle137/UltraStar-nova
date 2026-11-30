# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import subprocess
import sys

import pytest

from usn import gatecheck


def test_current_table_and_gates():
    items = gatecheck.read_items()
    for gate in gatecheck.GATES:
        data = gatecheck.generate(gate, items)
        assert set(data["items"]) == {key for key, item in items.items() if item[gate]}
        assert gatecheck.check(data, items)["blocking"]
    assert items["OA-15"]["Type"] == "rated + labels"


def test_results_and_boundaries():
    items = gatecheck.read_items()
    data = gatecheck.generate("P4", items)
    for ident, entry in data["items"].items():
        entry["result"] = 3 if items[ident]["Type"].startswith("rated") else "pass"
    assert gatecheck.check(data, items)["complete"]
    entry = data["items"]["OA-04"]
    entry.update(result=2, finding="Slow", severity="major")
    assert gatecheck.check(data, items)["failed"] == ["OA-04"]
    entry["accepted_deviation"] = "CEO decision 123"
    report = gatecheck.check(data, items)
    assert report["complete"] and report["deviating"] == ["OA-04"]
    for invalid in (0, 6, True, "3", None):
        entry["result"] = invalid
        assert "OA-04" in gatecheck.check(data, items)["missing"]
    entry.update(result=5, accepted_deviation="")
    data["items"]["OA-19"]["result"] = None
    assert gatecheck.check(data, items)["complete"]
    del data["items"]["OA-01"]
    assert "OA-01" in gatecheck.check(data, items)["blocking"]


def test_layout_change_fails(tmp_path):
    text = gatecheck.METRICS.read_text()
    path = tmp_path / "metrics.md"
    path.write_text(
        text.replace("| ID | Item | Type | Covers | P2 | P4 | P5 | P6 |", "| ID | Item |")
    )
    with pytest.raises(ValueError, match="header"):
        gatecheck.read_items(path)


def test_cli_external_and_no_overwrite(tmp_path):
    path = tmp_path / "check.json"
    cmd = [sys.executable, "-m", "usn.gatecheck"]
    assert subprocess.run([*cmd, "generate", "P2", str(path)]).returncode == 0
    assert json.loads(path.read_text())["gate"] == "P2"
    assert subprocess.run([*cmd, "generate", "P2", str(path)]).returncode == 2
    assert subprocess.run([*cmd, "check", str(path)]).returncode == 1
    assert (
        subprocess.run([*cmd, "generate", "P2", str(gatecheck.REPO_ROOT / "x.json")]).returncode
        == 2
    )
