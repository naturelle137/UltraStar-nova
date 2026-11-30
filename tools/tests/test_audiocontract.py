# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import subprocess
import sys

import pytest

from usn import audiocontract as ac


def encode(rows):
    return "".join(json.dumps(row) + "\n" for row in rows)


def rows():
    return [json.loads(line) for line in ac.fake().splitlines()]


def test_conforming_trace():
    assert ac.validate(ac.fake()) == []


@pytest.mark.parametrize(
    ("fault", "message"),
    [
        ("backwards", "clock running backwards"),
        ("drift", "second clock drifting"),
        ("discontinuity", "unlogged discontinuity"),
        ("timestamp", "capture_s"),
        ("offset", "compensation offset changing without an event"),
    ],
)
def test_faults(fault, message):
    assert any("line 4:" in error and message in error for error in ac.validate(ac.fake(fault)))


def test_truncated_and_malformed():
    assert any("line 6:" in e and "truncated" in e for e in ac.validate(ac.fake()[:-1]))
    assert any(
        "line 3:" in e for e in ac.validate(ac.fake().replace(ac.fake().splitlines()[2], "{"))
    )
    assert any("missing end" in e for e in ac.validate(encode(rows()[:-1])))


def test_pause_resume_and_logged_events():
    data = rows()
    data[2].update(playing=False, events=["pause"])
    data[3].update(position_s=0.01, derived_s=0.01, playing=True, events=["resume"])
    data[4].update(
        position_s=0.02,
        derived_s=0.02,
        xruns=1,
        offset_s=0.02,
        capture_s=0.1,
        events=["xrun", "offset"],
    )
    assert ac.validate(encode(data)) == []
    data[4]["events"] = []
    errors = ac.validate(encode(data))
    assert any("unlogged discontinuity" in e for e in errors)
    assert any("xrun counter/event mismatch" in e for e in errors)
    assert any("compensation offset" in e for e in errors)


@pytest.mark.parametrize(("playing", "event"), [(True, "resume"), (False, "pause")])
def test_pause_resume_requires_transition(playing, event):
    data = rows()
    data[1].update(playing=playing)
    data[2].update(playing=playing, events=[event])
    assert any("line 3: invalid pause/resume event" in e for e in ac.validate(encode(data)))


@pytest.mark.parametrize(("index", "field"), [(0, "period_s"), (2, "device_s")])
def test_oversized_number_is_reported(index, field, tmp_path):
    data = rows()
    data[index][field] = 10**400
    trace = tmp_path / "trace.jsonl"
    trace.write_text(encode(data))
    result = subprocess.run(
        [sys.executable, "-m", "usn.audiocontract", str(trace)], capture_output=True, text=True
    )
    assert result.returncode == 1
    assert f"line {index + 1}:" in result.stderr
    assert "Traceback" not in result.stderr
