# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.liveinput: DS-SYN truth, chunk validity and verdicts (host runs need the product)."""

import json
import math

from usn import fixtures
from usn import liveinput as li


def test_syn_takes_are_monophonic_with_exact_truth(tmp_path):
    assert li.syn(tmp_path)["takes"] >= 5  # TL-K3.S asks for >= 5 songs
    index = json.loads((tmp_path / "index.json").read_text())
    for take in index["takes"]:
        tid = take["take_id"]
        assert (tmp_path / take["txt"]).is_file() and (tmp_path / f"{tid}.wav").is_file()
        notes = json.loads((tmp_path / f"{tid}.synth.json").read_text())["notes"]
        spans = sorted((n["start_s"], n["end_s"]) for n in notes)
        assert all(b[0] >= a[1] - 1e-9 for a, b in zip(spans, spans[1:], strict=False))
        truth = json.loads((tmp_path / f"{tid}.ref.json").read_text())
        assert truth["onsets_s"] == [s for s, _ in spans]


def test_truth_follows_the_vibrato():
    note = {"sung": True, "start_s": 0.5, "end_s": 1.0, "f0_hz": 220.0}
    frames = li.build_truth([note], 1.2)["frames"]
    assert [f["f0_hz"] for f in frames if f["t_s"] < 0.5 or f["t_s"] >= 1.0] == [None] * 70
    peak = max(f["f0_hz"] for f in frames if f["f0_hz"])
    assert math.isclose(1200 * math.log2(peak / 220.0), li.VIBRATO_CENTS, abs_tol=0.5)


def _chunk(work, name, valid):
    d = work / "runs" / f"{name}-rcsim"
    d.mkdir(parents=True)
    (d / "rcsim.json").write_text(json.dumps({"valid": valid}))


def _row(take, n, chunk):
    return {"take_id": take, "replay": n, "chunk": chunk, "total": 100}


def test_busy_chunks_count_for_k6_only_and_aborted_chunks_never(tmp_path):
    _chunk(tmp_path, "ok", True)
    _chunk(tmp_path, "busy", False)
    rows = [_row("a", 1, "ok"), _row("a", 2, "busy"), _row("a", 3, "aborted")]
    assert [r["replay"] for r in li.counted(tmp_path, rows, False)] == [1, 2]
    assert [r["replay"] for r in li.counted(tmp_path, rows, True)] == [1]


def test_plan_asks_for_a_quiet_replay_of_every_take(tmp_path):
    _chunk(tmp_path, "ok", True)
    _chunk(tmp_path, "busy", False)
    index = {"takes": [{"take_id": t, "duration_s": 1.0} for t in ("a", "b", "c")]}
    rows = [_row("a", 1, "ok"), _row("b", 1, "busy")]
    assert li.plan(index, rows, tmp_path, 1, 1, 3) == ["c", "b"]
    assert li.plan(index, rows, tmp_path, 1, 0, 3) == ["c"]


def test_verdicts():
    def groups(sung, syn, vfa):
        return {
            "sung": {"rpa": {"mean": sung}},
            "synthetic": {"rpa": {"mean": syn}, "voicing_false_alarm": {"mean": vfa}},
        }

    assert li.judge_k4(groups(0.95, 0.99, 0.05)) == {"F": "pass", "Q": "pass"}
    assert li.judge_k4(groups(0.92, 0.99, 0.01)) == {"F": "pass", "Q": "fail"}
    assert li.judge_k4(groups(0.96, 0.995, 0.06))["Q"] == "fail"
    assert li.judge_k3([10.0] * 19 + [60.0])["Q"] == "pass"  # nearest-rank p95 of 20
    assert li.judge_k3([30.0] * 20)["Q"] == "fail"  # bias above 25 ms
    assert li.judge_k3([-120.0] * 20)["F"] == "fail"
    assert li.judge_k3([])["Q"] == "insufficient"


def test_onsets_come_from_the_event_log_in_song_time(tmp_path):
    log = tmp_path / "events.jsonl"
    log.write_text(
        '{"t_ms": 1, "kind": "onset_detected", "pos_ms": 2500.0}\n{"t_ms": 2, "kind": "song.end"}\n'
    )
    assert li.onsets(log) == [{"t_s": 2.5, "onset": True}]


def test_a_chunk_replays_each_take_once_and_numbers_them(tmp_path, monkeypatch):
    take_dir = tmp_path / "runs" / "takes"
    take_dir.mkdir(parents=True)
    takes = [{"take_id": t, "song_id": t, "txt": "x.txt", "duration_s": 1.0} for t in ("a", "b")]
    (take_dir / "index.json").write_text(json.dumps({"takes": takes}))
    monkeypatch.setattr(li.scorebase, "replay_once", lambda *a, **kw: {"total": 5})
    args = li.argparse.Namespace(
        take_run="takes", run_id="r", chunk="c1", latency_ms=42.0, only=["a", "b"]
    )
    for chunk in ("c1", "c2"):
        args.chunk = chunk
        assert li.replay(args, tmp_path)["ok"]
    rows = li._rows(tmp_path / "runs" / "r" / "replays.jsonl")
    assert sorted((r["take_id"], r["replay"], r["chunk"]) for r in rows) == [
        ("a", 1, "c1"), ("a", 2, "c2"), ("b", 1, "c1"), ("b", 2, "c2")
    ]  # fmt: skip


def test_sung_pitch_accuracy_ignores_reference_frames_over_silence(tmp_path):
    takes, run = tmp_path / "runs/takes", tmp_path / "runs/run"
    (run / "a.1").mkdir(parents=True)
    takes.mkdir()
    index = {"takes": [{"take_id": "a", "song_id": "s"}]}
    (takes / "index.json").write_text(json.dumps(index))
    # 1 s of tone, 1 s of silence; the tracker reference runs on for two frames into the silence
    fixtures._write_wav(takes / "a.wav", fixtures._pcm_bytes([0.2, -0.2] * 24000 + [0.0] * 48000))
    t_s = [0.5, 0.9, 1.02, 1.04]
    ref = {"frames": [{"t_s": t, "f0_hz": 220.0} for t in t_s], "onsets_s": []}
    (takes / "a.ref.json").write_text(json.dumps(ref))
    (takes / "a.synth.json").write_text(json.dumps({"f0_100hz": [220.0] * 100}))
    frames = [{"t_s": t, "f0_hz": 220.0 if t < 1 else None} for t in t_s]
    (run / "a.1/pitch.json").write_text(json.dumps({"frames": frames}))
    (run / "a.1/events.jsonl").write_text("")
    row = {"take_id": "a", "replay": 1, "dir": "a.1", "chunk": "c", "total": 1}
    (run / "replays.jsonl").write_text(json.dumps(row) + "\n")
    (tmp_path / "runs/c-rcsim").mkdir()
    (tmp_path / "runs/c-rcsim/rcsim.json").write_text(json.dumps({"valid": True}))
    got = li.evaluate(tmp_path, "takes", "run", "sung")
    assert got["tl_k4s"]["rpa"]["mean"] == 1.0
    assert got["all_reference_frames"]["rpa"]["mean"] == 0.5
    assert got["silent_reference"] == {"frames": 4, "dropped": 2}


def test_k6_is_judged_on_all_replays_and_placement_is_diagnostic():
    rules = {"id": "usn.scoring-rules/1", "version": "1"}

    def row(n, total, offset_ms):
        placement = {"offset_ms": offset_ms, "step_ms": 0.0}
        row = {"take_id": "a", "replay": n, "total": total, "placement": placement}
        return row | {"rules": rules, "max_total": 10000}

    index = {"takes": [{"take_id": "a", "song_id": "s"}]}
    rows = [row(n, 5000, 0.0) for n in range(1, 11)] + [row(11, 5200, 23.0)]
    got = li.judge_k6(rows, index)
    assert got["tl_k6"]["repro"]["max_range_pct"] == 2.0
    assert got["tl_k6"]["misplaced_replays"] == []
    assert got["tl_k6_placed"]["repro"]["max_range_pct"] == 0.0
    assert len(got["tl_k6_placed"]["misplaced_replays"]) == 1
    assert li.judge_k6(rows[:1], index) == {"tl_k6": None, "tl_k6_placed": None}
