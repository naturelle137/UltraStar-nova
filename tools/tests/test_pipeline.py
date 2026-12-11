# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from usn import audio, codec, fixtures, pipeline

SR = fixtures.SAMPLE_RATE
# Known song: 120 BPM quarter pulse -> 15/120 s grid step; two lines of syllables with
# pitch steps and one-beat gaps inside a line so every note is segmentable.
N = fixtures.Note
SONG = fixtures.Song(
    120.0, 400,
    [[[N(0, 6, 0, "normal", "ba"), N(7, 6, 4, "normal", "ko "), N(14, 6, 7, "normal", "lu "),
       N(21, 8, 2, "normal", "mi ")],
      [N(40, 6, 5, "normal", "ne"), N(47, 6, 9, "normal", "ra "), N(54, 8, 4, "normal", "so ")]]],
)  # fmt: skip
LYRICS = "ba- ko lu mi\nne- ra so\n"


def _stereo(song, path):
    """Centre vocals (tone) plus antiphase click pulse every quarter note: centre cut is exact."""
    voice, _ = fixtures.render_tone(song, tail_s=0.5)
    period, first = 60 / song.bpm, song.gap_ms / 1000
    pulse = [0.0] * len(voice)
    for k in range(int((len(voice) / SR - first) / period)):
        s = round((first + k * period) * SR)
        for i in range(240):
            if s + i < len(pulse):
                pulse[s + i] = 0.5 * (1 - i / 240) * (1 if i % 8 < 4 else -1)
    audio.write_wav(path, [[v + p for v, p in zip(voice, pulse, strict=True)],
                           [v - p for v, p in zip(voice, pulse, strict=True)]], SR)  # fmt: skip


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    return tmp_path


@pytest.fixture(scope="module")
def song_wav(tmp_path_factory):
    p = tmp_path_factory.mktemp("song") / "fix.wav"
    _stereo(SONG, p)
    return p


def test_parse_lyrics():
    assert pipeline.parse_lyrics("a- b c\n\n d\n") == [["a", "b ", "c "], ["d "]]


def test_end_to_end_cache_and_accuracy(env, song_wav):
    out = env / "work" / "out"
    truth = codec.write(_truth_model_from_song())
    rep = pipeline.run_pipeline(song_wav, LYRICS, variant="centre", outdir=out, truth=truth)
    assert rep.status == "ok", rep.as_dict()
    assert rep.reimport["ok"]
    assert all(s["ran"] for s in rep.stages.values())
    assert list(rep.stages) == ["vocalcut", "contour", "beatgrid", "lyricline", "assemble"]
    parsed = codec.parse((out / "song.txt").read_bytes())
    assert parsed.status == "ok", parsed.reasons
    ref = [n for ln in SONG.voices[0] for n in ln]
    assert pipeline.ContourStage.params == {}  # usn.contour default gate (TD-004 paid)
    acc = rep.accuracy
    assert acc["notes_got"] == acc["notes_truth"] == len(ref)
    assert acc["pitch_hits"] == len(ref) and acc["text_hits"] == len(ref)
    assert acc["onset_err_beats_max"] < 1.5  # reported, not a threshold verdict

    # Second run: cache only, identical bytes.
    again = pipeline.run_pipeline(song_wav, LYRICS, variant="centre", outdir=env / "work" / "o2")
    assert not any(s["ran"] for s in again.stages.values())
    assert (env / "work" / "o2" / "song.txt").read_bytes() == (out / "song.txt").read_bytes()

    # Changed contour version: contour + lyricline + assemble rerun; vocalcut and beatgrid do not.
    pipeline.ContourStage.version = "usn.contour/test-bump"
    try:
        third = pipeline.run_pipeline(song_wav, LYRICS, variant="centre")
    finally:
        pipeline.ContourStage.version = pipeline.contour.SCHEMA
    ran = {k for k, v in third.stages.items() if v["ran"]}
    assert ran == {"contour", "lyricline", "assemble"}


def _truth_model_from_song():
    n_beat = 15 / SONG.bpm
    notes = [n for ln in SONG.voices[0] for n in ln]
    lines, k = [], 0
    for ln in SONG.voices[0]:
        lines.append(
            {
                "notes": [
                    {
                        "start_s": SONG.beat_time(n.start),
                        "duration_s": n.duration * n_beat,
                        "start_beat": n.start,
                        "duration_beat": n.duration,
                        "pitch": 60 + n.pitch,
                        "kind": "normal",
                        "text": n.text,
                        "confidence": None,
                    }
                    for n in ln
                ]
            }
        )
        k += len(ln)
    assert k == len(notes)
    return {
        "schema": "usn.song-model/0",
        "metadata": {"title": "fix", "artist": None, "language": None, "year": None, "genre": None},
        "media": {"audio": "fix.wav", "accompaniment": None, "video": None, "cover": None},
        "timing": {"bpm": SONG.bpm, "beat_s": n_beat, "gap_s": SONG.gap_ms / 1000, "start_s": None,
                   "end_s": None, "video_gap_s": None, "preview_start_s": None, "medley": None},
        "voices": [{"id": "P1", "lines": lines}],
        "segments": [],
        "provenance": {"origin": "auto", "stamp": "test", "source": None},
    }  # fmt: skip


def test_failures_name_the_stage(env, song_wav, tmp_path):
    mono = tmp_path / "mono.wav"
    audio.write_wav(mono, [[0.1] * SR], SR)
    rep = pipeline.run_pipeline(mono, LYRICS, variant="centre")
    assert (rep.status, rep.stage, rep.reason) == ("failed", "vocalcut", "mono_input")
    rep = pipeline.run_pipeline(tmp_path / "missing.wav", LYRICS, variant="centre")
    assert (rep.stage, rep.reason) == ("vocalcut", "unreadable_input")
    silent = tmp_path / "silent.wav"
    audio.write_wav(silent, [[0.0, 0.01] * SR, [0.01, 0.0] * SR], SR)
    rep = pipeline.run_pipeline(silent, LYRICS, variant="centre")
    assert (rep.stage, rep.reason) == ("contour", "no_notes")
    rep = pipeline.run_pipeline(song_wav, "", variant="centre")
    assert (rep.stage, rep.reason) == ("lyricline", "lyrics_empty")
    rep = pipeline.run_pipeline(song_wav, "ba ko\n", variant="centre")
    assert (rep.stage, rep.reason) == ("lyricline", "line_count_mismatch")


def test_no_grid_names_beatgrid(env, tmp_path):
    # A single steady tone: notes exist, but no pulse.
    tone = [0.3 * v for v in audio.tone(4.0)]
    wav = tmp_path / "tone.wav"
    audio.write_wav(wav, [tone, [0.9 * v for v in tone]], SR)
    rep = pipeline.run_pipeline(wav, "la\n", variant="centre")
    assert rep.stage == "beatgrid" and rep.reason.startswith("RC-BG-")


def test_line_level_is_reduced_not_invented(env, song_wav):
    # More syllables than notes in line 1: explicit reduced result, no model, no .txt.
    out = env / "work" / "red"
    rep = pipeline.run_pipeline(
        song_wav, "ba ko lu mi xx\nne ra so\n", variant="centre", outdir=out
    )
    assert (rep.status, rep.reason) == ("reduced", "line_level_only")
    assert rep.lyricline["lines"][0]["level"] == "line" and not out.exists()


def test_cli(env, song_wav, capsys):
    lyr = env / "lyrics.txt"
    lyr.write_text(LYRICS)
    out = env / "work" / "cli"
    args = ["--variant", "centre", "--lyrics", str(lyr), "--out", str(out), str(song_wav)]
    assert pipeline.main(args) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ok"
    assert (out / "song.txt").exists() and (out / "report.json").exists()
    assert pipeline.main(args[:5] + [str(env / "elsewhere")] + args[6:]) == 1
    assert json.loads(capsys.readouterr().out)["reason"] == "output_outside_work"


def test_output_boundary_and_reruns(env, song_wav, capsys):
    outside = env / "outside"
    rep = pipeline.run_pipeline(song_wav, LYRICS, variant="centre", outdir=outside)
    assert rep.reason == "output_outside_work" and not outside.exists()
    out = env / "work" / "rerun"
    assert pipeline.run_pipeline(song_wav, LYRICS, variant="centre", outdir=out).status == "ok"
    (out / "report.json").write_text("old")
    rep = pipeline.run_pipeline(
        song_wav, "ba ko lu mi xx\nne ra so\n", variant="centre", outdir=out
    )
    assert rep.status == "reduced" and not list(out.iterdir())
    assert pipeline.run_pipeline(song_wav, LYRICS, variant="centre", outdir=out).status == "ok"
    rep = pipeline.run_pipeline(song_wav, "", variant="centre", outdir=out)
    assert rep.status == "failed" and not list(out.iterdir())
    assert pipeline.run_pipeline(song_wav, LYRICS, variant="centre", outdir=out).status == "ok"
    args = [
        "--variant",
        "centre",
        "--lyrics",
        str(env / "missing"),
        "--out",
        str(out),
        str(song_wav),
    ]
    assert pipeline.main(args) == 1
    assert json.loads(capsys.readouterr().out)["reason"] == "unreadable_file"
    assert {p.name for p in out.iterdir()} == {"report.json"}
    lyrics = out / "song.txt"
    lyrics.write_text(LYRICS)
    args[3] = str(lyrics)
    assert pipeline.main(args) == 1
    assert json.loads(capsys.readouterr().out)["reason"] == "output_overlaps_input"
    assert lyrics.read_text() == LYRICS
