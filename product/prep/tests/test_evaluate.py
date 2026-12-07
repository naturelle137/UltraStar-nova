# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The MS2 sampler must exclude held-out songs even if dev_ids overlaps them."""

import importlib.util
from pathlib import Path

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
