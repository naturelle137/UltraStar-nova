# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Conformance runner contract and mutation checks."""

import json
import subprocess
import sys

import pytest

from usn import latcal, latconf


def test_reference(capsys):
    assert latconf.run([sys.executable, "-m", "usn.latconf", "reference"]) == 0
    out = capsys.readouterr().out
    assert "spec: 0/0 passed" in out
    assert "assumption: 11/11 passed" in out


@pytest.mark.parametrize(
    "case_name,attribute,value",
    [
        ("double", "_nearest", lambda cues, t: 0),
        ("outlier", "OUTLIER_FLOOR_S", 1.0),
        ("too-few", "MIN_USED", 1),
        ("ambiguous", "AMBIGUITY_FRACTION", 1.0),
        ("clock-jump", "_jump", lambda a, b: False),
        ("too-scattered", "MAX_SPREAD_S", 1.0),
    ],
)
def test_mutations_fail(monkeypatch, capsys, case_name, attribute, value):
    def mutant(command, *, input, **kwargs):
        events = json.loads(input)
        with monkeypatch.context() as mutation:
            mutation.setattr(latcal, attribute, value)
            result = latcal.estimate(events["cues_s"], events["responses_s"])
        return subprocess.CompletedProcess(command, 0, json.dumps(result), "")

    monkeypatch.setattr(latconf.subprocess, "run", mutant)
    assert latconf.run(["mutant"]) == 1
    assert f"{case_name} [assumption]: wrong output" in capsys.readouterr().out


@pytest.mark.parametrize("kind", ["crash", "timeout", "invalid JSON", "wrong output"])
def test_failure_types(monkeypatch, capsys, kind):
    def broken(command, **kwargs):
        if kind == "timeout":
            raise subprocess.TimeoutExpired(command, 5)
        return subprocess.CompletedProcess(
            command, 1 if kind == "crash" else 0, "bad" if kind == "invalid JSON" else "{}", ""
        )

    monkeypatch.setattr(latconf.subprocess, "run", broken)
    assert latconf.run(["broken"]) == 1
    assert f"[assumption]: {kind}" in capsys.readouterr().out


def test_strict_json_values():
    assert not latconf.equal(True, 1)
    assert not latconf.equal(float("nan"), 1)
    assert not latconf.equal({"extra": 1}, {})


def test_non_utf8_output_is_case_failure(capsys):
    code = "import sys; sys.stdout.buffer.write(b'\\xff'); sys.stderr.buffer.write(b'\\xff')"
    assert latconf.run([sys.executable, "-c", code]) == 1
    out = capsys.readouterr().out
    assert "[assumption]: invalid JSON" in out
    assert "assumption: 0/" in out
