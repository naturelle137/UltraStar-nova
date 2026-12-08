# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The MS2 sampler must exclude held-out songs even if dev_ids overlaps them."""

import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("evaluate", Path(__file__).parents[1] / "evaluate.py")
evaluate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluate)


def test_frozen_sample_excludes_held_out_and_duets():
    records = [{"id": str(i), "voices": 2 if i == 8 else 1} for i in range(10)]
    split = {"dev_ids": [str(i) for i in range(9)], "ho_ids": ["7"]}
    got = evaluate.sample(records, split, {str(i) for i in range(10)}, 5)
    assert len(got) == 5
    assert {r["id"] for r in got} <= {str(i) for i in range(7)}
    assert got == evaluate.sample(list(reversed(records)), split, set(split["dev_ids"]), 5)


def test_paired_report_enforces_minimum_and_same_ids(tmp_path):
    for run, match, octave in (("base", 0.5, 0.2), ("candidate", 0.52, 0.14)):
        folder = tmp_path / "runs" / run
        (folder / "a").mkdir(parents=True)
        (folder / "summary.json").write_text(json.dumps({"ids": ["a"], "n": 1}))
        (folder / "a/metrics.json").write_text(
            json.dumps({"id": "a", "match": match, "exact": 0.1, "octave_error": octave})
        )
    assert evaluate.report(tmp_path, "candidate", "base")["keep"] is True
    p = tmp_path / "runs/candidate/a/metrics.json"
    p.write_text(json.dumps({"id": "a", "match": 0.52, "exact": 0.1, "octave_error": 0.19}))
    assert evaluate.report(tmp_path, "candidate", "base")["keep"] is False
    p.write_text(json.dumps({"id": "a", "match": 0.54, "exact": 0.1, "octave_error": 0.19}))
    assert evaluate.report(tmp_path, "candidate", "base")["keep"] is True
    p.write_text(json.dumps({"id": "wrong"}))
    with pytest.raises(ValueError, match="inconsistent song ids"):
        evaluate.report(tmp_path, "candidate", "base")
