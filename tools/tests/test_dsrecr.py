# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import hashlib
import json

import numpy as np
import pytest

from usn import codec, corpus, dsrecr, fixtures, reftrack


def model():
    m = codec.parse(fixtures.txt_fixtures()["version-modern"][0]).model
    notes = m["voices"][0]["lines"][0]["notes"][:4]
    for i, n in enumerate(notes):
        n.update(start_s=0.3 + i * 0.6, duration_s=0.5, pitch=69 + 2 * i, kind="normal")
    m["voices"] = [{**m["voices"][0], "lines": [{"notes": notes}]}]
    return m


def test_take_is_regenerable_and_carries_no_lyrics(tmp_path):
    m = model()
    for n in m["voices"][0]["lines"][0]["notes"]:
        n["text"] = "SECRETLYRIC"
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    first = dsrecr.make_take(m, "f" * 64, "deviating", 1, a)
    assert first == dsrecr.make_take(m, "f" * 64, "deviating", 1, b)
    assert first["wav_sha256"] != dsrecr.make_take(m, "f" * 64, "deviating", 2, b)["wav_sha256"]
    assert all(b"SECRETLYRIC" not in p.read_bytes() for p in a.iterdir())


def test_families_are_graded():
    m = model()
    m["voices"][0]["lines"][0]["notes"] = [
        {"kind": "normal", "start_s": i * 1.0, "duration_s": 0.5, "pitch": 60} for i in range(200)
    ]
    stats = {}
    for family in dsrecr.FAMILIES:
        notes, _ = dsrecr.plan(m, family, 7)
        errors = [abs(n["error_cents"]) for n in notes]
        onsets = [abs(n["start_s"] - n["ref_start_s"]) for n in notes]
        stats[family] = (np.mean(errors), np.mean(onsets), 200 - len(notes))
        assert all(
            a["end_s"] <= b["start_s"] + 1e-9 for a, b in zip(notes, notes[1:], strict=False)
        )
    for i in range(3):
        assert stats["perfect"][i] <= stats["deviating"][i] < stats["poor"][i]


def test_reference_tracker_follows_the_synthetic_voice(tmp_path):
    take = dsrecr.make_take(model(), "a" * 64, "perfect", 1, tmp_path)
    stem = tmp_path / take["take_id"]
    ref = reftrack.track(stem.with_name(stem.name + ".wav"))
    synth = json.loads(stem.with_name(stem.name + ".synth.json").read_text())
    check = dsrecr.compare(ref, synth, 1)
    voiced = check["all"]["frames"] - check["all"]["on_unvoiced_truth"]
    assert check["all"]["within_50_cents"] >= 0.95 * voiced > 50
    assert check["onset_recall_50ms"] >= 0.75


def test_candidates_are_gate_only_and_spread_decades():
    def rec(i, year, **kw):
        base = {"id": i, "status": "ok", "voices": 1, "notes_end_s": 100.0, "year": year}
        return base | kw

    records = [
        rec("a", 1980),
        rec("b", 1981),
        rec("c", 1990),
        rec("d", 2000, voices=2),
        rec("e", 2010, notes_end_s=999.0),
        rec("f", 2020),
    ]
    got = dsrecr.candidates(records, ["a", "b", "c", "d", "e"], 3)
    assert {r["id"] for r in got} == {"a", "b", "c"}
    assert {corpus.decade(r) for r in got[:2]} == {"1980", "1990"}


def test_generate_rejects_other_manifest(tmp_path):
    manifest = tmp_path / "m.jsonl"
    manifest.write_text(corpus.manifest_lines([]))
    with pytest.raises(ValueError, match="gate-c/v1"):
        dsrecr.generate(tmp_path, tmp_path, manifest, 1)


def test_replay_keeps_failed_attempts_and_summary_counts_them(tmp_path, monkeypatch):
    out = tmp_path / dsrecr.RUN
    out.mkdir(parents=True)
    take = {"take_id": "t", "song_id": "s"}
    (out / "index.json").write_text(json.dumps({"takes": [take]}))
    outcomes = iter([False, True])

    def fake(manifest, work, record):
        ok = next(outcomes)
        record.write_text(
            json.dumps(
                {
                    "discontinuities": [] if ok else [{"start_s": 0}],
                    "capture_offset_samples": 1,
                    "play_started_unix_ns": 2,
                }
            )
        )
        return {"ok": ok}

    monkeypatch.setattr(dsrecr.replay, "replay", fake)
    assert dsrecr.replay_all(tmp_path) == {"ok": False, "clean": 0, "failed_this_pass": 1}
    assert dsrecr.replay_all(tmp_path) == {"ok": True, "clean": 1, "failed_this_pass": 0}
    for name in ("t.ref.json", "t.manifest.json"):
        (out / name).write_text('{"parameter_version": "v1", "parameter_sha256": "x"}')
    (out / "t.check.json").write_text("{}")
    entry = dsrecr.summary(tmp_path)["takes"][0]
    assert entry["discontinuities"] == 0 and len(entry["failed_replays"]) == 1
    assert (
        entry["record_sha256"] == hashlib.sha256((out / "t.record.json").read_bytes()).hexdigest()
    )
