# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Assembly conformance contract, oracles and failure detection."""

import copy
import json
import sys

import pytest

from usn import asmconf, assemble, codec, songmodel

CASES = json.loads(asmconf.CASES.read_text(encoding="utf-8"))


def test_cases_are_valid_and_cover_all_reasons():
    assert {c["category"] for c in CASES} == {"spec", "assumption"}
    assert len({c["id"] for c in CASES}) == len(CASES)
    assert {r for c in CASES for r in c["expected"]["reasons"]} == set(assemble.REASONS)
    for case in CASES:
        assert case["source"]
        expected = case["expected"]
        if expected["model"] is not None:
            assert not songmodel.verify_model(expected["model"]), case["id"]
            assert codec.parse(expected["txt"].encode()).status == "ok", case["id"]


def test_reference_and_deterministic_output():
    cmd = [sys.executable, "-m", "usn.asmconf", "reference"]
    first = asmconf.run(cmd)
    assert first["ok"], first
    assert first == asmconf.run(cmd)


@pytest.mark.parametrize(
    "mode,problem",
    [
        ("crash", "crash"),
        ("timeout", "timeout"),
        ("invalid", "invalid JSON"),
        ("wrong", "wrong output"),
    ],
)
def test_failures_are_distinct(tmp_path, mode, problem):
    script = {
        "crash": "raise SystemExit(2)",
        "timeout": "import time; time.sleep(2)",
        "invalid": "print('{')",
        "wrong": "print('{}')",
    }[mode]
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(CASES[:1]))
    report = asmconf.run([sys.executable, "-c", script], path, timeout=0.1)
    assert report["failures"] == {CASES[0]["id"]: problem}


@pytest.mark.parametrize(
    "case_id,mutation",
    [
        ("input", "reason"),
        ("audio", "reason"),
        ("grid", "reason"),
        ("no-notes", "reason"),
        ("no-syllables", "reason"),
        ("note-invalid", "reason"),
        ("syllable-invalid", "reason"),
        ("confidence-invalid", "reason"),
        ("model-invalid", "reason"),
        ("unmatched", "reason"),
        ("multi", "reason"),
        ("quantisation-overlap", "reason"),
        ("basic", "model"),
        ("unicode-confidence", "confidence"),
        ("unicode-confidence", "unicode"),
        ("kinds-line-breaks", "kind"),
        ("kinds-line-breaks", "line"),
        ("basic", "txt"),
    ],
)
def test_mutated_implementation_is_rejected(tmp_path, case_id, mutation):
    case = next(c for c in CASES if c["id"] == case_id)
    broken = copy.deepcopy(case["expected"])
    if mutation == "reason":
        broken["reasons"] = []
    elif mutation == "txt":
        broken["txt"] += "X"
    elif mutation == "line":
        broken["model"]["voices"][0]["lines"].pop()
    else:
        note = broken["model"]["voices"][0]["lines"][0]["notes"][0]
        key, value = {
            "model": ("pitch", 61),
            "confidence": ("confidence", 0.8),
            "unicode": ("text", "a"),
            "kind": ("kind", "golden"),
        }[mutation]
        note[key] = value
    path = tmp_path / "cases.json"
    path.write_text(json.dumps([case]))
    script = "print(" + repr(json.dumps(broken)) + ")"
    report = asmconf.run([sys.executable, "-c", script], path)
    assert report["failures"] == {case_id: "wrong output"}
