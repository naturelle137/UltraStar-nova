# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Calibration offset reaches the reference scoring loop."""

import json
import subprocess
import sys

import pytest

from usn import calloop, scoring, scoring_suite

CASE = scoring_suite.CASES_DIR / "perfect"
MODEL = json.loads((CASE / "song.json").read_text())
TRACK = json.loads((CASE / "pitch-track.json").read_text())
CUES = [float(i) for i in range(1, 21)]
DURATION = 100.0


def events(delay):
    return {"cues_s": CUES, "responses_s": [c + delay for c in CUES]}


def delayed(delay):
    return {**TRACK, "frames": [[t + delay, p, c] for t, p, c in TRACK["frames"]]}


@pytest.mark.parametrize("delay", [0, 0.02, 0.08, 0.15])
def test_delayed_take_matches_undelayed_and_wrong_sign_fails(delay):
    baseline = calloop.run(MODEL, TRACK, events(0), DURATION)["compensated"]["total"]
    result = calloop.run(MODEL, delayed(delay), events(delay), DURATION)
    assert result["applied_offset_ms"] == pytest.approx(delay * 1000)
    assert result["compensated"]["total"] == baseline
    assert result["compensated"]["rules"]["version"] == scoring.PRODUCT_RULES
    if delay == 0.15:
        wrong = calloop.run(MODEL, delayed(delay), events(-delay), DURATION)
        assert wrong["compensated"]["total"] < baseline
        assert result["uncompensated"]["total"] < baseline


@pytest.mark.parametrize(
    "responses",
    [
        CUES[:5],
        [c + (0.3 if i % 2 else -0.3) for i, c in enumerate(CUES)],
        [c + 0.1 + (0.09 if i % 2 else -0.09) for i, c in enumerate(CUES)],
    ],
)
def test_rejected_estimate_never_applied(responses):
    result = calloop.run(MODEL, delayed(0.08), {"cues_s": CUES, "responses_s": responses}, DURATION)
    assert not result["calibration"]["accepted"]
    assert result["calibration"]["reason"] != "ok"
    assert result["applied_offset_ms"] == 0
    assert result["compensated"] == result["uncompensated"]


def test_boundaries_after_compensation(monkeypatch):
    seen = []
    monkeypatch.setattr(
        calloop.scoring, "score", lambda model, track, voice, rules: seen.append(track) or {}
    )
    track = {
        "schema": scoring.PITCH_TRACK_SCHEMA,
        "frames": [[0.05, 440, 1], [0.1, 440, 1], [1.099, 440, 1], [1.1, 440, 1]],
    }
    calloop.run({}, track, events(0.1), 1.0)
    assert seen[0][0] == [0.05, 0.1]
    assert seen[1][0] == pytest.approx([0.0, 0.999])


def test_cli(tmp_path):
    paths = [tmp_path / f"{name}.json" for name in ("song", "track", "events")]
    for path, obj in zip(paths, (MODEL, delayed(0.15), events(0.15)), strict=True):
        path.write_text(json.dumps(obj))
    p = subprocess.run(
        [sys.executable, "-m", "usn.calloop", *map(str, paths), "--duration", "100"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p.returncode == 0, p.stderr
    result = json.loads(p.stdout)
    assert result["applied_offset_ms"] == 150
    assert result["compensated"]["total"] > result["uncompensated"]["total"]
