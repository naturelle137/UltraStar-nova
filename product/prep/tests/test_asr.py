# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Recognised lyrics and singable pitches (#585): word pairing, note cleanup, worker stage.

No Whisper model is installed in CI: the recogniser itself runs in the corpus check only; here the
worker gets its words from a stand-in.
"""

import argparse
import json

import numpy as np

from test_prep import melody, write_wav
from usn_prep import asr, asreval, clean, models, pair, song, worker


def note(a, b, p=0):
    return {"onset_s": a, "offset_s": b, "pitch": p}


def text(lines):
    return [[n["text"] for n in line] for line in lines]


def test_words_go_to_the_notes_sung_at_their_time():
    notes = [note(1.0, 1.4), note(1.4, 1.8), note(1.8, 2.2), note(6.0, 6.4)]
    words = [(1.0, 1.8, " morning,", 0), (6.0, 6.4, "sun.", 1)]
    lines, facts = pair.pair_words(notes, words, "en")
    # two syllables on two notes, the third note continues the word, the pause breaks the line
    assert text(lines) == [["mor", "ning", "~ "], ["sun "]]
    assert facts["words_dropped"] == 0


def test_words_nobody_sang_are_dropped_and_unheard_singing_keeps_its_notes():
    notes = [note(1.0, 1.4), note(8.0, 8.4)]
    lines, facts = pair.pair_words(notes, [(1.0, 1.4, "hey", 0), (20.0, 21.0, "thanks", 1)], "en")
    assert text(lines) == [["hey "], [pair.PLACEHOLDER]]
    assert facts["words_dropped"] == 1


def test_no_syllable_of_a_sung_word_is_lost_on_too_few_notes():
    for length in (0.05, 0.4):  # too short to halve, long enough to halve
        lines, _ = pair.pair_words([note(1.0, 1.0 + length)], [(1.0, 1.4, "morning", 0)], "en")
        assert "".join(n["text"] for line in lines for n in line) == "morning "


def test_a_word_without_a_note_of_its_own_keeps_its_place():
    notes = [note(1.0, 1.5), note(1.5, 2.0)]
    words = [(1.0, 2.0, "morning", 0), (1.6, 1.62, "sun", 0)]
    lines, _ = pair.pair_words(notes, words, "en")
    assert "".join(n["text"] for line in lines for n in line) == "morning sun "


def test_long_phrases_are_split_into_short_lines():
    notes = [note(i * 0.5, i * 0.5 + 0.45) for i in range(40)]
    for lines in (pair.pair(notes, [])[0], pair.pair_words(notes, [], "en")[0]):
        assert sum(len(line) for line in lines) == 40
        for line in lines:
            assert (line[-1]["beat"] + line[-1]["len"] - line[0]["beat"]) * pair.BEAT_S <= 5.0


def test_a_short_glide_goes_into_its_neighbour():
    out = clean.merge_glides([note(0.0, 0.5, 5), note(0.5, 0.58, 2), note(0.58, 1.0, 1)])
    assert out == [note(0.0, 0.5, 5), note(0.5, 1.0, 1)]
    # a short note of its own, between pauses, stays
    alone = [note(0.0, 0.5), note(1.0, 1.08), note(2.0, 2.5)]
    assert clean.merge_glides(alone) == alone


def test_octave_slips_fold_back_into_the_phrase():
    # the shape of the report: 1, -10, 1
    notes = [note(0.0, 0.5, 1), note(0.6, 0.9, -10), note(1.0, 1.5, 1)]
    assert [n["pitch"] for n in clean.fold_octaves(notes)] == [1, 2, 1]
    # a fifth is a melody, not a slip
    leap = [note(0.0, 0.5, 0), note(0.6, 0.9, 7), note(1.0, 1.5, 0)]
    assert [n["pitch"] for n in clean.fold_octaves(leap)] == [0, 7, 0]


def test_the_song_keeps_to_two_octaves():
    notes = [note(i * 10.0, i * 10.0 + 5, p) for i, p in enumerate([0, 5, 12, 40, -20])]
    pitches = [n["pitch"] for n in clean.fold_octaves(notes)]
    assert max(pitches) - min(pitches) <= clean.RANGE
    assert [p % 12 for p in pitches] == [0, 5, 0, 4, 4]


def test_the_language_is_a_song_language_heard_where_there_is_singing():
    # the shape of the real failure: a quiet intro reads as Welsh, the singing as English
    detections = [[("cy", 0.6), ("en", 0.3)], [("en", 0.7), ("cy", 0.1)]]
    assert asr.pick_language(detections, song.LANGUAGE) == "en"
    vocals = np.zeros(100 * asr.RATE, dtype=np.float32)
    vocals[40 * asr.RATE : 90 * asr.RATE] = 1.0
    windows = asr.sung_audio(vocals, [(40.0, 90.0)])
    assert [len(w) / asr.RATE for w in windows] == [30, 20] and all(w.min() == 1.0 for w in windows)


def run(tmp_path):
    src = tmp_path / "Nobody - Test Tune.mp3"
    src.write_bytes(b"not audio")
    write_wav(tmp_path / "in.wav", melody())
    return worker.run(
        argparse.Namespace(wav=tmp_path / "in.wav", source=src, out=tmp_path / "out",
                           source_rate=None, model_dir=tmp_path / "models", threads=1,
                           online_lyrics=False)
    )  # fmt: skip


def test_worker_sings_recognised_words(tmp_path, monkeypatch):
    def transcribe(vocals, model_dir, threads, sung, progress):
        assert sung and all(a < b for a, b in sung)
        assert vocals.dtype == np.float32 and abs(len(vocals) - 6 * asr.RATE) < asr.RATE
        progress(1.0)
        return "en", [(0.5, 1.0, "one", 0), (1.1, 1.6, "two", 0), (3.4, 3.9, "three", 1)]

    monkeypatch.setattr(asr, "installed", lambda _dir: None)
    monkeypatch.setattr(asr, "transcribe", transcribe)
    rec = run(tmp_path)
    assert rec["flags"] == [] and rec["reason"] is None
    assert rec["stages"]["lyrics"]["source"] == "asr"
    txt = (tmp_path / "out" / "song.txt").read_text()
    assert "#LANGUAGE:English" in txt
    body = [ln.split(" ", 4)[4] for ln in txt.splitlines() if ln.startswith(":")]
    assert "".join(body).replace("~", "").split() == ["one", "two", "three"]


def test_hints_name_the_song_and_drop_video_junk():
    assert asr.hints("Alice Merton", "Hit The Ground Running") == {
        "initial_prompt": "Alice Merton - Hit The Ground Running",
        "hotwords": "Hit The Ground Running",
    }
    got = asr.hints("Maroon 5", "Memories (Official Video) [HD]")
    assert got == {"initial_prompt": "Maroon 5 - Memories", "hotwords": "Memories"}
    assert asr.hints(None, "Denkmal") == {"initial_prompt": "Denkmal", "hotwords": "Denkmal"}
    assert asr.hints("Someone", None) == {} and asr.hints("A", "(Live)") == {}


def test_wer_counts_substitutions_deletions_and_insertions():
    ref = asreval.tokens("Hit the ground running, I'm ’bout to go")
    assert ref == ["hit", "the", "ground", "running", "i'm", "bout", "to", "go"]
    hyp = asreval.tokens("hit the girl running running to go")
    # ground -> girl, i'm -> running, bout deleted
    assert asreval.wer(ref, hyp) == {"errors": 3, "ref_words": 8, "hyp_words": 7, "wer": 0.375}
    assert asreval.count_phrase(hyp, ["running", "running"]) == 1


def test_lead_lines_are_the_chart_lines_a_lead_note_touches():
    lines = [{"words": ["a", "b"], "start_s": 0.0, "end_s": 2.0},
             {"words": ["c"], "start_s": 10.0, "end_s": 11.0}]  # fmt: skip
    notes = [note(0.5, 1.0)]
    words = [(0.5, 0.9, "a", 0), (1.0, 1.5, "b", 0), (10.2, 10.8, "c", 1)]
    row = asreval.score(lines, words, notes, ["a", "b"])
    assert row["all"]["wer"] == 0 and row["lead"]["ref_words"] == 2 and row["lead"]["wer"] == 0
    assert row["title_phrase"] == {"chart": 1, "recognised": 1}


def test_worker_keeps_la_when_recognition_fails(tmp_path, monkeypatch):
    def transcribe(*_a):
        raise RuntimeError("no such luck")

    monkeypatch.setattr(asr, "installed", lambda _dir: None)
    monkeypatch.setattr(asr, "transcribe", transcribe)
    rec = run(tmp_path)
    assert rec["flags"] == ["lyrics-free"]
    assert rec["stages"]["lyrics"]["fallback"] == "asr_failed"


def test_missing_model_is_named(tmp_path):
    assert asr.installed(tmp_path) == "model_missing"
    rec = run(tmp_path)
    assert rec["stages"]["lyrics"]["fallback"] == "model_missing"
    assert json.loads((tmp_path / "out" / "prep.json").read_text())["flags"] == ["lyrics-free"]


def test_install_models_takes_every_file_of_a_model(tmp_path):
    import hashlib

    sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
    model = {**models.MANIFEST["whisper-medium"], "path": "w/model.bin", "sha256": sha(b"m"),
             "files": {"config.json": sha(b"c")}}  # fmt: skip
    (tmp_path / "src" / "w").mkdir(parents=True)
    (tmp_path / "src" / "w" / "model.bin").write_bytes(b"m")
    (tmp_path / "src" / "w" / "config.json").write_bytes(b"c")
    for source in (tmp_path / "src", tmp_path / "src"):
        models.install("whisper-medium", model, source, tmp_path / "models")
    assert (tmp_path / "models" / "w" / "config.json").read_bytes() == b"c"
    assert (tmp_path / "models" / "w" / "NOTICE").is_file()
