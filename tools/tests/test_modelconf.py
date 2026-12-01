# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Coverage and protocol checks for song-model conformance."""

import json
import sys

import pytest

from usn import modelconf, songmodel

CASES = json.loads(modelconf.CASES.read_text(encoding="utf-8"))


def required_paths(schema, value, path=()):
    if "$ref" in schema:
        yield from required_paths(songmodel.load_schema()["$defs"]["note"], value, path)
    elif "oneOf" in schema:
        for sub in schema["oneOf"]:
            if sub.get("type") == "object":
                yield from required_paths(sub, value, path)
    elif isinstance(value, dict):
        for key in schema.get("required", []):
            yield ".".join(map(str, (*path, key)))
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                yield from required_paths(sub, value[key], (*path, key))
    elif isinstance(value, list) and value:
        yield from required_paths(schema.get("items", {}), value[0], (*path, 0))


def test_coverage_and_reference():
    assert len({c["id"] for c in CASES}) == len(CASES)
    valid = next(c for c in CASES if c["id"] == "valid-classic")
    assert valid["expected"] == {"valid": True, "invariants": []}
    targets = {c["target"] for c in CASES if not c["expected"]["valid"]}
    assert set(songmodel.INVARIANTS) <= targets
    assert set(required_paths(songmodel.load_schema(), valid["model"])) <= targets
    for case in CASES:
        assert modelconf.reference(case["model"]) == case["expected"], case["id"]
    result = modelconf.run([sys.executable, "-m", "usn.modelconf", "reference"])
    assert result["ok"], result


@pytest.mark.parametrize(
    ("script", "finding"),
    [
        ("raise SystemExit(2)", "crash"),
        ("import time; time.sleep(2)", "timeout"),
        ("print('{')", "malformed output"),
        ("print('{}')", "malformed output"),
        ("import sys; sys.stdout.buffer.write(bytes([255]))", "malformed output"),
        ("import sys; sys.stderr.buffer.write(bytes([255])); print('{}')", "malformed output"),
        ('print(\'{"valid": false, "invariants": []}\')', "wrong result"),
    ],
)
def test_faulty_implementations(tmp_path, script, finding):
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(CASES[:1]))
    report = modelconf.run([sys.executable, "-c", script], path, timeout=0.2)
    assert report["failures"] == {CASES[0]["id"]: finding}
