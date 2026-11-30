# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers for the separate contour scoring prototype."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from usn import contourscore
from usn.scoring import ScoreError

CASE = Path("tests/conformance/scoring/cases/flagged-segment/song.json")


def inputs():
    song = json.loads(CASE.read_text())
    song["segments"] = [{"start_s": 0, "end_s": 1, "reduction": "contour-only"}]
    ref = {
        "schema": "usn.contour/1",
        "frames": [{"t_s": i * 0.05, "f0_hz": 440, "confidence": 1} for i in range(20)],
    }
    perf = {"schema": "usn.pitch-track/0", "frames": [[i * 0.05, 440, 1] for i in range(20)]}
    return song, ref, perf


def test_known_answers():
    song, ref, perf = inputs()
    assert contourscore.score(song, ref, perf)["agreement"] == 1
    for f in perf["frames"]:
        f[1] = 880
    assert contourscore.score(song, ref, perf)["agreement"] == 1
    scores = []
    for count in (6, 12, 20):
        for i, f in enumerate(perf["frames"]):
            f[1] = 440 * 2 ** (3 / 12) if i < count else 440
        scores.append(contourscore.score(song, ref, perf)["agreement"])
    assert scores == [0.7, 0.4, 0.0]
    perf["frames"] = [[t + 0.2, f, c] for t, f, c in inputs()[2]["frames"]]
    assert contourscore.score(song, ref, perf)["agreement"] == 0.8
    perf["frames"] = [[i * 0.05, None, 0] for i in range(20)]
    assert contourscore.score(song, ref, perf)["agreement"] == 0


def test_exclusions_and_gaps():
    song, ref, perf = inputs()
    song["segments"] += [
        {"start_s": 0, "end_s": 0.1, "reduction": "no-notes"},
        {"start_s": 0.1, "end_s": 0.2, "reduction": "no-lyrics"},
    ]
    ref["frames"][4]["confidence"] = 0.1
    ref["frames"] = [f for i, f in enumerate(ref["frames"]) if i != 5]
    result = contourscore.score(song, ref, perf)
    assert result["excluded"] == {"no-notes": 2, "no-lyrics": 2, "reference-gap": 2}
    assert result["excluded_share"] == 0.3
    assert result["agreement"] == 1


def test_input_validation_and_cli(tmp_path):
    song, ref, perf = inputs()
    paths = [tmp_path / f"{i}.json" for i in range(3)]
    for path, data in zip(paths, (song, ref, perf), strict=True):
        path.write_text(json.dumps(data))
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "usn.contourscore",
            "--song",
            str(paths[0]),
            "--reference",
            str(paths[1]),
            "--perf",
            str(paths[2]),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(run.stdout) == contourscore.score(song, ref, perf)
    perf["frames"][0][1] = float("inf")
    with pytest.raises(ScoreError):
        contourscore.score(song, ref, perf)
