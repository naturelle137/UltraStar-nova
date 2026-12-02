# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import sys

import pytest

from usn import libscale, libsuite

STUB = """
import json, os, pathlib, sys, time
from usn import libfault
r = json.load(sys.stdin)
mode = os.environ.get("MUTANT", "")
if mode == "crash": sys.exit(1)
if mode == "timeout": time.sleep(2)
if mode == "json": print("bad"); sys.exit(0)
root = pathlib.Path(r["root"])
if r["op"] in ("scan", "rescan"):
    if root.name != "library": print(json.dumps({"entries": []})); sys.exit(0)
    marker = root.parent / "counter"
    n = int(marker.read_text()) + 1 if marker.exists() else 0
    marker.write_text(str(n))
    o = libfault.oracle(1)
    rows = o["initial_state"] if n == 0 else o["steps"][n-1]["state"]
    if mode == "verdict" and n == 0:
        rows[0]["verdict"] = "invalid" if rows[0]["verdict"] == "valid" else "valid"
    if mode == "reason" and n == 0: rows[0]["reasons"].append("WRONG")
    if mode == "rename" and n == 6: rows = [x for x in rows if x["path"] != "Renamed Song"]
    if mode == "remove" and n == 7:
        rows.append({"path":"Duplicate-B", "verdict":"valid", "reasons":[]})
    print(json.dumps({"entries": rows})); sys.exit(0)
queries = json.loads(pathlib.Path(os.environ["QUERIES"]).read_text())["queries"]
q = next(x for x in queries if x["query"] == r["query"])
ids = q["oracle"]
if mode == "top10" and q["class"] == "exact-title": ids = ["bad"] * 10 + ids
if mode == "case" and q["class"] == "fold": ids = []
if mode == "fuzzy" and q["class"] == "fuzzy": ids = []
print(json.dumps({"ids": ids}))
"""


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    stub = tmp_path / "stub.py"
    stub.write_text(STUB)
    manifest = {"songs": libscale.make_library(30, 1), "size": 30, "seed": 1}
    queries = libscale.make_queries(manifest, per_class=2)
    queryfile = tmp_path / "queries.json"
    queryfile.write_text(json.dumps(queries))
    monkeypatch.setenv("QUERIES", str(queryfile))
    return [sys.executable, str(stub)], tmp_path, queries


def execute(setup, monkeypatch, mode=""):
    impl, work, queries = setup
    monkeypatch.setenv("MUTANT", mode)
    return libsuite.run(
        impl, work / "scale", queries, work, timeout=0.2 if mode == "timeout" else 10
    )


def test_correct_and_fuzzy(setup, monkeypatch):
    assert execute(setup, monkeypatch)["ok"]
    report = execute(setup, monkeypatch, "fuzzy")
    assert report["ok"] and report["search"]["fuzzy"]["failures"]


@pytest.mark.parametrize(
    ("mode", "case"),
    [
        ("verdict", "scan"),
        ("reason", "scan"),
        ("rename", "step-6-rename"),
        ("remove", "step-7-remove"),
    ],
)
def test_fault_mutants(setup, monkeypatch, mode, case):
    report = execute(setup, monkeypatch, mode)
    assert not report["ok"] and case in report["fault_failures"]


@pytest.mark.parametrize(("mode", "cls"), [("top10", "exact-title"), ("case", "fold")])
def test_search_mutants(setup, monkeypatch, mode, cls):
    report = execute(setup, monkeypatch, mode)
    assert not report["kpi06_ok"] and report["search"][cls]["failures"]


@pytest.mark.parametrize("mode", ["crash", "timeout", "json"])
def test_adapter_failure_does_not_abort(setup, monkeypatch, mode):
    report = execute(setup, monkeypatch, mode)
    assert not report["ok"] and "step-8-remove" in report["fault_failures"]
    assert report["search"]["fold"]["failures"]
    assert "lyrics" not in json.dumps(report)
