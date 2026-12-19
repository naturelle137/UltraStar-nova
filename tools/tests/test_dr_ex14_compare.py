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


def load_process_compare():
    spec = importlib.util.spec_from_file_location(
        "dr_ex14_process",
        Path(__file__).resolve().parents[2] / "experiments/DR-EX14-process/compare.py",
    )
    pc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pc)
    return pc


def test_process_compare_rule(tmp_path):
    pc = load_process_compare()

    def prep(rtf, overlap):
        return {"finished": True, "rtf": rtf, "audio_s": 200.0, "overlap": overlap}

    def mk(song, events, rtf=1.3):
        c = chunk(song, events)
        c["lc2"]["preparations"] = [prep(rtf, 0.8)]
        return c

    def paused(song):  # half of its wall time is outside the play window: RTF_out 0.6
        c = chunk(song, 0)
        c["lc2"]["preparations"] = [prep(1.2, 0.5)]
        return c

    def put(run, chunks):
        d = tmp_path / "runs" / run
        d.mkdir(parents=True)
        (d / "chunks.jsonl").write_text("\n".join(json.dumps(c) for c in chunks))

    songs = [f"{i:02x}" for i in range(30)]
    put("proc-capped-bal", [mk(s, 1 if i < 7 else 0) for i, s in enumerate(songs)])
    put("proc-pause-in-product-bal", [paused(s) for s in songs])
    put("proc-core-limit-bal", [mk(s, 1 if i < 5 else 0) for i, s in enumerate(songs)])
    put("lc2u-real", [mk(s, 1 if i < 17 else 0, rtf=0.9) for i, s in enumerate(songs)])
    put("lc2u-capped", [mk(s, 1 if i < 6 else 0) for i, s in enumerate(songs)])
    doc = pc.build(tmp_path, 30)
    # ballast alone decides nothing (WP-M5-10: every arm with and without)
    assert not doc["verdict"]["complete"] and doc["verdict"]["lc1_level"] == []
    put("proc-real-nobal", [mk(s, 0) for s in songs])
    put("proc-capped-nobal", [mk(s, 0) for s in songs])
    put("proc-pause-in-product-nobal", [paused(s) for s in songs])
    put("proc-core-limit-nobal", [mk(s, 0) for s in songs])
    doc = pc.build(tmp_path, 30)
    assert doc["verdict"]["complete"]
    p = doc["pairs"]["pause-in-product/bal"]
    assert p["n"] == 30 and p["effect"] and p["lc1_level"] and p["coverage_ok"]
    assert p["rtf_ratio_to_shipped"] == 0.923 and p["affordable"]
    # a paused model prepares nothing in play: 0.5/0.6 against 0.5/0.6 + 0.5/1.3 at phi 0.5
    assert p["songs_per_play_hour_ratio_to_shipped"]["0.5"] == 0.684
    assert not doc["pairs"]["core-limit/bal"]["effect"]  # 7 -> 5 events is no halving
    assert doc["verdict"]["lc1_level"] == ["pause-in-product"] and doc["verdict"]["effect"] == [
        "pause-in-product"
    ]
    assert doc["pairs"]["real/bal"]["event_songs_arm"] == 17
    assert doc["repeat_check"]["ok"]


def test_process_compare_counts_every_tl_k5_chunk_of_a_song(tmp_path):
    pc = load_process_compare()
    first = chunk("a", 0, ok=False)  # TL-K5 counted, host not eligible: the song is repeated
    again = chunk("a", 5)
    for c in (first, again):
        c["lc2"]["tl_k5_events"] = [{"t_s": 3.0}] * c["events"]
    write_run = tmp_path / "runs" / "proc-core-limit-bal"
    write_run.mkdir(parents=True)
    (write_run / "chunks.jsonl").write_text("\n".join(json.dumps(c) for c in (first, again)))
    doc = pc.build(tmp_path, 1)
    cell = doc["cells"]["bal"]["core-limit"]
    assert cell["tl_k5"]["events"] == 5 and cell["tl_k5"]["event_songs"] == 1
    assert cell["event_moments"] == {"start": 0, "later": 5}
    assert not doc["pairs"]["core-limit/bal"]["lc1_level"]
    assert pc.paired(cell, cell)["events_arm"] == 2.5  # per counted chunk (rule 2)
