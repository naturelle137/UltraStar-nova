# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.scorerules: offline v0 / v1 re-scoring of stored replays and the rules R0..R5 (WP-M2-36)."""

import json

from usn import fixtures
from usn import scorerules as sr
from usn import scoring_suite as ss

MODEL = ss.make_model(ss.CLASSIC_ROWS, bpm=300.0)
FAMILY_MUTE = {"perfect": 0, "deviating": 3, "poor": 2}  # every n-th note not sung


def _run(work, run_id: str, replays: int = 10) -> None:
    """A stored run: three takes of one song, product-frame pitch logs, totals of rules v0."""
    _, truth = fixtures.synth(MODEL, "perfect")
    run = work / "runs" / run_id
    run.mkdir(parents=True)
    rows = []
    for family, nth in FAMILY_MUTE.items():
        muted = {n["index"] for i, n in enumerate(truth["notes"]) if nth == 2 and i % 4}
        muted |= {n["index"] for i, n in enumerate(truth["notes"]) if nth == 3 and not i % 3}
        track = ss.render_track(truth, frame_s=0.01, mute=lambda n, m=muted: n["index"] in m)
        frames = [
            {"t_s": t, "voiced": f is not None, "f0_hz": f, "confidence": c, "onset": False}
            for t, f, c in track["frames"]
        ]
        for i in range(1, replays + 1):
            d = run / f"s.{family}.{i}"
            d.mkdir()
            (d / "pitch.json").write_text(json.dumps({"frames": frames}))
            rows.append(
                {"take_id": f"s.{family}", "replay": i, "max_total": 10000,
                 "total": sr.total(MODEL, frames, "0"),
                 "rules": {"id": "usn.scoring-rules/0", "version": "0"}}
            )  # fmt: skip
    (run / "replays.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


INDEX = {
    "takes": [
        {"take_id": f"s.{f}", "song_id": "s" * 64, "family": f, "seed": 1, "wav_sha256": "ab"}
        for f in FAMILY_MUTE
    ]
}
MODELS = {f"s.{f}": MODEL for f in FAMILY_MUTE}


def test_evaluate_stored_runs(tmp_path):
    for run in ("dev", "c1", "c2"):
        _run(tmp_path, run, replays=10 if run == "dev" else 5)
    sim = sr.load_rows(tmp_path, ["c1", "c2"])  # chunks: one set, renumbered per recording
    assert sorted(r["replay"] for r in sim if r["take_id"] == "s.poor") == list(range(1, 11))
    assert len({r["pitch_path"] for r in sim}) == 30
    dev = sr.load_rows(tmp_path, ["dev"])
    out = sr.evaluate({"dev": dev, "sim": sim}, dev, [], MODELS, INDEX, INDEX)
    assert out["input_mismatches"] == []
    assert out["verdict"]["R0"] and out["verdict"]["R1"] and out["verdict"]["R3"]
    loss = out["loss_pct"]["s.perfect"]
    assert loss["1"]["40"] == 0 < loss["0"]["40"]
    assert out["verdict"]["R5"]


def test_input_mismatch_and_gap_loss_fail_their_rules(tmp_path):
    _run(tmp_path, "dev")
    dev = sr.load_rows(tmp_path, ["dev"])
    dev[0]["total"] += 1
    out = sr.evaluate({"dev": dev}, dev, [], MODELS, INDEX, INDEX)
    assert not out["verdict"]["R0"] and not out["ok"]
    assert out["input_mismatches"][0]["offline"] == dev[0]["total"] - 1
    new = out["songs"]["1"]["s" * 12]
    new["gap_pd"] = 0.7 * out["songs"]["0"]["s" * 12]["gap_pd"]
    assert not sr.judge(out)["R4"]
    new["deviating"] = new["perfect"]
    assert not sr.judge(out)["R3"]
