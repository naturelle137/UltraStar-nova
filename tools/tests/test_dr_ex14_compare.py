# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX14 priority: pairing and decision rule of experiments/DR-EX14-priority/compare.py."""

import importlib.util
import json
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "dr_ex14_compare",
    Path(__file__).resolve().parents[2] / "experiments/DR-EX14-priority/compare.py",
)
cmp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cmp)


def chunk(song, events, rtf=1.0, ok=True):
    q = {"drift_ok": True, "display_ok": True, "late_events": 0, "late_non_isolated": 0,
         "markers": 5000}  # fmt: skip
    prep = [{"finished": True, "rtf": rtf}]
    return {"song_id": song * 8, "eligible": ok, "eligible_k5_lc2": True, "events": events,
            "exposure_h": 0.06, "k7_q": q,
            "lc2": {"preparations": prep, "scope_sampler": {"worker_nice": [19]}}}  # fmt: skip


def write(root, arm, cond, chunks):
    d = root / "runs" / f"pri-{arm}-{cond}"
    d.mkdir(parents=True)
    (d / "chunks.jsonl").write_text("\n".join(json.dumps(c) for c in chunks))


def test_an_arm_without_events_where_the_shipped_one_has_them_is_the_effect_and_lc1_level(tmp_path):
    songs = "abcdefghij"
    for cond in cmp.CONDS:
        write(tmp_path, "nice19", cond, [chunk(s, 1 if i < 6 else 0) for i, s in enumerate(songs)])
        write(tmp_path, "batch", cond, [chunk(s, 0, rtf=1.2) for s in songs])
        write(tmp_path, "cgroup", cond, [chunk(s, 1 if i < 5 else 0) for i, s in enumerate(songs)])
        write(tmp_path, "paused", cond, [chunk(s, 0) for s in songs])
    doc = cmp.build(tmp_path, 10)
    b = doc["pairs"]["batch/bal"]
    assert (b["n"], b["arm_fewer"], b["arm_more"]) == (10, 6, 0)
    assert b["effect"] and b["lc1_level"] and b["rtf_ratio_to_shipped"] == 1.2
    assert not doc["pairs"]["cgroup/bal"]["effect"]  # 6 -> 5 event songs is below 40 % of n
    assert doc["verdict"]["lc1_level"] == ["batch"]
    assert doc["verdict"]["paused_lc1_level"] == {"bal": True, "nobal": True}


def test_too_few_pairs_decide_nothing(tmp_path):
    for cond in cmp.CONDS:
        for arm in cmp.ARMS:
            write(tmp_path, arm, cond, [chunk(s, 0 if arm == "batch" else 1) for s in "abc"])
    doc = cmp.build(tmp_path, 10)
    assert not doc["pairs"]["batch/bal"]["coverage_ok"]
    assert doc["verdict"]["lc1_level"] == [] and doc["verdict"]["effect"] == []


def test_a_missing_run_is_an_empty_cell(tmp_path):
    doc = cmp.build(tmp_path, 10)
    assert doc["cells"]["bal"]["nice19"]["tl_k5"]["songs"] == 0
    assert not doc["pairs"]["batch/nobal"]["lc1_level"]
