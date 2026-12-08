# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""MS3 evidence: merged text must count each source syllable at the emitted onset."""

import pytest

from usn_prep import evaluate, pair


def test_projection_counts_merged_syllables_and_ignores_continuations():
    lines = [["one ", "two ", "three "]]
    sung = [
        [
            {"text": "one two ", "beat": 20},
            {"text": "~", "beat": 24},
            {"text": "three ", "beat": 30},
        ]
    ]
    assert evaluate.projection(lines, sung) == [1.0, 1.0, 1.5]
    with pytest.raises(ValueError, match="lost or reordered"):
        evaluate.projection(lines, [[{"text": "two one three ", "beat": 20}]])


def test_projection_matches_actual_split_beats():
    notes = [{"onset_s": 1.0, "offset_s": 2.0, "pitch": 60}]
    lines = [["one ", "two ", "three "]]
    sung, facts = pair.pair(notes, lines)
    assert facts["text_kept"]
    assert evaluate.projection(lines, sung) == pytest.approx([1.0, 1.3, 1.6])


def test_continuations_do_not_enter_syllable_denominator():
    ref = [
        {"syllable": "one ", "line": 0, "onset_s": 1.0},
        {"syllable": "~", "line": 0, "onset_s": 1.5},
        {"syllable": "two ", "line": 1, "onset_s": 3.0},
    ]
    assert evaluate.lyric_lines(ref) == [["one "], ["two "]]
    assert evaluate.aligned(ref, [1.0, 3.0]) == [{"onset_s": 1.0}, None, {"onset_s": 3.0}]


def test_rsyl_subdivides_voiced_time_without_reference_timing():
    frames = [
        {
            "t_s": i / 10,
            "voiced": i < 10 or i >= 20,
            "f0_hz": 261.625565 if i < 10 or i >= 20 else None,
        }
        for i in range(31)
    ]
    notes = [{"onset_s": 0.0, "offset_s": 3.1, "pitch": 60}]
    lines = [["hel", "lo ", "world "]]
    sung = evaluate.rsyl(lines, [0.0, 0.2, 3.0], frames, notes)
    assert evaluate.projection(lines, sung) == pytest.approx([0.0, 2.0, 3.0])
    assert all(n["pitch"] == 60 for line in sung for n in line)


def test_rsyl_keeps_unvoiced_syllables_and_same_time_words():
    lines = [["one ", "two ", "three "]]
    notes = [{"onset_s": 1.0, "offset_s": 1.1, "pitch": 62}]
    sung = evaluate.rsyl(lines, [1.0] * 3, [], notes)
    assert evaluate.projection(lines, sung) == pytest.approx([1.0, 1.05, 1.1])
    assert all(n["pitch"] == 62 for line in sung for n in line)


def test_sampler_rejects_split_overlap_before_any_song_read(monkeypatch, tmp_path):
    import json

    records = [
        {"id": f"{lang}-{i:02}", "language": lang, "voices": 1, "audio": "not-read"}
        for lang in ("English", "German")
        for i in range(10)
    ]
    split = tmp_path / "split.json"
    split.write_text(
        json.dumps(
            {
                "dev_ids": [r["id"] for r in records],
                "ho_ids": [records[0]["id"]],
                "manifest_sha256": "digest",
            }
        )
    )
    monkeypatch.setattr(evaluate, "SPLIT", split)
    monkeypatch.setattr(evaluate, "resolve", lambda _: tmp_path)
    monkeypatch.setattr(evaluate.corpus, "load_manifest", lambda _: (records, "digest"))
    with pytest.raises(ValueError, match="held-out overlap"):
        evaluate.sample()


@pytest.mark.parametrize("args", [["candidate", "run"], ["baseline", "../outside"]])
def test_invalid_cli_fails_before_corpus_access(monkeypatch, args):
    monkeypatch.setattr(evaluate.sys, "argv", ["evaluate", *args])
    monkeypatch.setattr(evaluate, "sample", lambda: pytest.fail("must validate before access"))
    with pytest.raises(SystemExit) as exc:
        evaluate.main()
    assert exc.value.code == 2


def test_resume_preserves_completed_and_interrupted_outputs_and_yields_lock(monkeypatch, tmp_path):
    import json

    run = tmp_path / "runs/run"
    (run / "a").mkdir(parents=True)
    (run / "a/baseline.json").write_text("finished")
    (run / "b").mkdir()
    (run / "b/partial.wav").write_bytes(b"preserved")
    info = {"ids": ["a", "b"]}
    (run / "sample.json").write_text(json.dumps(info))
    (tmp_path / "runs/run-01").mkdir()
    monkeypatch.setattr(evaluate.sys, "argv", ["evaluate", "baseline", "run"])
    monkeypatch.setattr(evaluate, "sample", lambda: ([{"id": "a"}, {"id": "b"}], info))
    monkeypatch.setattr(evaluate, "resolve", lambda _: tmp_path)
    monkeypatch.setattr(evaluate.rcsim, "load_config", lambda: {})
    calls, pauses = [], []

    def scoped(*args, **kwargs):
        calls.append(kwargs["run_id"])
        return {"valid": True, "exit_code": 0}

    monkeypatch.setattr(evaluate.rcsim, "run", scoped)
    monkeypatch.setattr(evaluate.time, "sleep", pauses.append)
    evaluate.main()
    assert calls == ["run-01-retry"]
    assert pauses == [3]
    assert (run / "a/baseline.json").read_text() == "finished"
    assert (run / "b.interrupted-run-01-retry/partial.wav").read_bytes() == b"preserved"
