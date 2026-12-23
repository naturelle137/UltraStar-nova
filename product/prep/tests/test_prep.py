# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-prep thin chain (ADR-0032): units and the worker end to end on synthetic audio.

No model is installed in CI, so the end-to-end runs take the mix fallback (identical channels);
the Spleeter path is checked by product/prep/export/check_equivalence.py on the host.
"""

import hashlib
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest
import soundfile

from usn_prep import lead, leadeval, lyrics, models, pair, song, spleeter_np, worker

RATE = 44100
# (start s, end s, MIDI pitch): a short melody with clear gaps between two phrases.
MELODY = [(0.5, 1.0, 60), (1.1, 1.6, 62), (1.7, 2.4, 64), (3.4, 3.9, 65), (4.0, 4.5, 67),
          (4.6, 5.4, 64)]  # fmt: skip


def write_wav(path: Path, x: np.ndarray, channels: int = 2) -> None:
    pcm = np.clip(np.rint(x * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(np.repeat(pcm, channels).tobytes())


def melody(duration: float = 6.0) -> np.ndarray:
    t = np.arange(int(duration * RATE)) / RATE
    x = np.zeros_like(t)
    for a, b, p in MELODY:
        f = 440.0 * 2 ** ((p - 69) / 12)
        m = (t >= a) & (t < b)
        x[m] = 0.3 * np.sin(2 * np.pi * f * t[m]) + 0.1 * np.sin(4 * np.pi * f * t[m])
    return x


def run_worker(tmp: Path, source_name: str = "Nobody - Test Tune.mp3", lrc: str | None = None,
               wav: Path | None = None, *extra: str) -> tuple[int, list[dict], Path]:  # fmt: skip
    src = tmp / source_name
    src.write_bytes(b"not an audio file; the worker only reads its name, tag and sidecar")
    if lrc is not None:
        src.with_suffix(".lrc").write_text(lrc, encoding="utf-8")
    if wav is None:
        wav = tmp / "in.wav"
        write_wav(wav, melody())
    out = tmp / "out"
    p = subprocess.run(
        [sys.executable, "-m", "usn_prep", "--wav", str(wav), "--source", str(src),
         "--out", str(out), "--model-dir", str(tmp / "no-models"), "--threads", "1", *extra],
        capture_output=True, text=True, timeout=300, check=False,
    )  # fmt: skip
    events = [json.loads(line) for line in p.stdout.splitlines()]
    return p.returncode, events, out


def test_lrc_parse_drops_meta_and_keeps_line_times():
    lines, starts = lyrics.parse_lrc(
        "[ar:Someone]\n[00:01.50]first line\n\n[01:02.25] second\nthird"
    )
    assert lines == ["first line", "second", "third"]
    assert starts == [1.5, 62.25, None]


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("ich bin nicht du und das ist gut", "de"),
        ("you and me in the night", "en"),
        ("Grüße", "de"),
    ],
)
def test_language_guess(text, lang):
    assert lyrics.guess_language(text) == lang


def test_split_name():
    assert song.split_name("A Band - A Song") == ("A Band", "A Song")
    assert song.split_name("just a title") == (None, "just a title")


def test_snap_orders_and_never_overlaps():
    notes = [{"onset_s": 1.0, "offset_s": 1.02, "pitch": 60},
             {"onset_s": 0.0, "offset_s": 1.2, "pitch": 62}]  # fmt: skip
    grid = pair.snap(notes)
    assert [n["pitch"] for n in grid] == [62, 60]
    assert grid[1]["beat"] >= grid[0]["beat"] + grid[0]["len"]
    assert all(n["len"] >= 1 for n in grid)


def _notes(n: int, step: float = 0.5) -> list[dict]:
    return [
        {"onset_s": i * step, "offset_s": i * step + 0.4, "pitch": 60 + i % 5} for i in range(n)
    ]


@pytest.mark.parametrize(("n_notes", "line_sizes"), [(3, [4, 5]), (12, [2, 2]), (1, [3])])
def test_pair_loses_no_syllable(n_notes, line_sizes):
    lines = [[f"s{li}{i} " for i in range(k)] for li, k in enumerate(line_sizes)]
    out, facts = pair.pair(_notes(n_notes), lines)
    assert facts["text_kept"] is True
    sung = "".join(n["text"] for line in out for n in line if n["text"] != pair.CONTINUATION)
    assert sung == "".join(t for line in lines for t in line)


def test_pair_without_lyrics_sings_placeholder_and_breaks_lines_at_gaps():
    notes = _notes(3) + [{"onset_s": 5.0, "offset_s": 5.4, "pitch": 64}]
    out, facts = pair.pair(notes, [])
    assert facts["text_kept"] is True
    assert {n["text"] for line in out for n in line} == {pair.PLACEHOLDER}
    assert [len(line) for line in out] == [3, 1]


def test_spleeter_stft_round_trip():
    rng = np.random.default_rng(1)
    x = rng.standard_normal((RATE // 2, 2)).astype(np.float32) * 0.1
    y = spleeter_np.istft(spleeter_np.stft(x), x.shape[0])
    assert np.max(np.abs(y - x)) < 1e-4


def test_spleeter_separate_with_identity_unet_splits_energy_evenly():
    t = np.arange(2 * RATE) / RATE  # smooth band-limited tone: no edge content above F bins
    tone = 0.3 * np.sin(2 * np.pi * 220 * t) * np.hanning(t.size)
    x = np.stack([tone] * 2, axis=1).astype(np.float32)

    def unet(mag):  # same estimate for both stems -> masks of one half each
        return mag, mag

    voc, acc = spleeter_np.separate(x, unet)
    assert voc.shape == acc.shape == x.shape
    assert np.allclose(voc, acc, atol=1e-6)
    assert np.allclose(voc + acc, x, atol=1e-3)


def test_worker_without_lyrics_ends_playable_reduced(tmp_path):
    code, events, out = run_worker(tmp_path)
    assert code == 0, events
    assert events[0]["event"] == "progress" and events[0]["stage"] == "separate"
    done = events[-1]
    assert done["event"] == "done" and done["schema"] == worker.SCHEMA
    assert done["flags"] == ["lyrics-free"] and done["reason"] == "MISSING_LYRICS"
    assert done["method"] == "mix"
    progress = [e["progress"] for e in events if e["event"] == "progress"]
    assert progress == sorted(progress) and progress[-1] < 1.0
    rec = json.loads((out / "prep.json").read_text())
    assert rec["stages"]["separate"]["fallback"] == "model_missing"
    assert rec["stages"]["separate"]["mono_source"] is True  # #589: no side signal
    # mono mix: the instrumental is silent to the product, which then plays #AUDIO (usn-core)
    instr, _ = soundfile.read(str(out / "Nobody - Test Tune [INSTR].flac"))
    assert np.max(np.abs(instr)) <= 2 / 32768
    assert rec["stages"]["pair"]["notes_in"] >= len(MELODY) - 1
    assert len(rec["note_coverage"]) == rec["stages"]["pair"]["notes_in"]
    assert all(0 <= a < b <= round(6.0 / pair.BEAT_S) for a, b in rec["note_coverage"])
    txt = (out / "song.txt").read_text()
    assert "#TITLE:Test Tune" in txt and "#ARTIST:Nobody" in txt
    assert "#AUDIO:Nobody - Test Tune.mp3" in txt
    assert sorted(p.name for p in out.iterdir()) == [
        "Nobody - Test Tune [INSTR].flac",
        "Nobody - Test Tune [VOC].flac",
        "contour.json",
        "prep.json",
        "song.txt",
    ]
    # the reference contour of the scoring (WP-M4-06): stamped in prep.json, pitch where sung
    ref_text = (out / "contour.json").read_text()
    ref = json.loads(ref_text)
    assert rec["contour"]["sha256"] == hashlib.sha256(ref_text.encode()).hexdigest()
    assert (rec["contour"]["file"], rec["contour"]["schema"]) == ("contour.json", ref["schema"])
    voiced = [f for f in ref["frames"] if f[1] is not None]
    assert rec["contour"]["voiced_frames"] == len(voiced) > 20
    for t, f0, _ in voiced:  # every voiced frame lies in a sung note, at its pitch (octaves aside)
        near = [n for n in MELODY if n[0] - 0.15 <= t <= n[1] + 0.15]
        folds = [12 * np.log2(f0 / 440.0) + 69 - n[2] for n in near]
        assert near and any(abs(d - 12 * round(d / 12)) <= 1.0 for d in folds), (t, f0)
    silent = [f for f in ref["frames"] if 2.6 < f[0] < 3.2]  # the gap between the phrases
    assert all(f[1] is None for f in silent)
    assert "#INSTRUMENTAL:Nobody - Test Tune [INSTR].flac" in txt
    assert "#VOCALS:Nobody - Test Tune [VOC].flac" in txt
    assert rec["stems"] == {
        "instrumental": "Nobody - Test Tune [INSTR].flac",
        "vocals": "Nobody - Test Tune [VOC].flac",
        "rate": RATE,
        "channels": 2,
    }


def test_worker_takes_sidecar_lrc_and_keeps_every_syllable(tmp_path):
    lrc = "[00:00.40]one two three\n[00:03.30]four five six\n"
    code, events, out = run_worker(tmp_path, lrc=lrc)
    assert code == 0, events
    assert events[-1]["flags"] == [] and events[-1]["reason"] is None
    rec = json.loads((out / "prep.json").read_text())
    assert rec["stages"]["lyrics"]["source"] == "lrc"
    # W-1: the words are evidence only; their stamp is not the lyrics stage's (no "unrecognised")
    assert "fallback" not in rec["stages"]["lyrics"] and "asr" in rec["stages"]["pitch"]
    assert rec["stages"]["pair"]["text_kept"] is True
    body = [ln for ln in (out / "song.txt").read_text().splitlines() if ln[:1] in ":*FRG"]
    sung = "".join(ln.split(" ", 4)[4] for ln in body).replace("~", "")
    assert sung.split() == ["one", "two", "three", "four", "five", "six"]
    assert sum(ln.startswith("- ") for ln in (out / "song.txt").read_text().splitlines()) == 1


def test_worker_silence_fails_with_defined_reason(tmp_path):
    wav = tmp_path / "silent.wav"
    write_wav(wav, np.zeros(RATE * 2))
    code, events, out = run_worker(tmp_path, wav=wav)
    assert code == 1
    assert events[-1]["event"] == "failed" and events[-1]["reason"] == "LOW_CONFIDENCE"
    assert not (out / "song.txt").exists()


def test_worker_rejects_non_wav_input(tmp_path):
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"RIFF....nope")
    code, events, _out = run_worker(tmp_path, wav=bad)
    assert code == 1
    assert events[-1]["event"] == "failed" and events[-1]["reason"] == "DECODE"


def test_worker_does_not_report_output_errors_as_decode(tmp_path, monkeypatch, capsys):
    def fail(_args):
        raise OSError("output write failed")

    monkeypatch.setattr(worker, "run", fail)
    assert (
        worker.main(
            [
                "--wav",
                str(tmp_path / "in.wav"),
                "--source",
                str(tmp_path / "source"),
                "--out",
                str(tmp_path / "out"),
            ]
        )
        == 1
    )
    assert json.loads(capsys.readouterr().out)["reason"] == "STAGE_CRASH"


def fake_model(tmp: Path) -> tuple[dict, Path]:
    """A manifest entry and a source directory that holds the file it pins."""
    data = b"weights " * 300_000
    model = {**models.MANIFEST["spleeter-2stems"], "sha256": hashlib.sha256(data).hexdigest()}
    src = tmp / "source"
    (src / model["path"]).parent.mkdir(parents=True)
    (src / model["path"]).write_bytes(data)
    return model, src


@pytest.mark.parametrize("as_file", [False, True])
def test_install_models_checks_the_hash_and_writes_the_notice(tmp_path, as_file):
    model, src = fake_model(tmp_path)
    target = tmp_path / "models"
    source = src / model["path"] if as_file else src
    assert ": installed: " in models.install("spleeter-2stems", model, source, target)
    dest = target / model["path"]
    assert models.digest(dest) == model["sha256"]
    text = dest.with_name("NOTICE").read_text(encoding="utf-8")
    assert model["copyright"] in text and "Permission is hereby granted" in text
    assert "already installed" in models.install("spleeter-2stems", model, source, target)


def test_a_wrong_or_missing_model_is_not_installed(tmp_path):
    model, src = fake_model(tmp_path)
    target = tmp_path / "models"
    (src / model["path"]).write_bytes(b"something else")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        models.install("spleeter-2stems", model, src, target)
    with pytest.raises(ValueError, match="no file"):
        models.install("spleeter-2stems", model, tmp_path / "nowhere", target)
    assert [p for p in target.rglob("*") if p.is_file()] == []


def test_install_models_command_runs_through_the_worker_entry_point(tmp_path):
    # the pinned hash is the real export's, so a made-up file is refused
    (tmp_path / "model.onnx").write_bytes(b"not the model")
    r = subprocess.run(
        [sys.executable, "-m", "usn_prep", "install-models", "--from", str(tmp_path / "model.onnx"),
         "--model-dir", str(tmp_path / "models")],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert r.returncode == 1 and "SHA-256 mismatch" in r.stderr, r.stderr
    assert not (tmp_path / "models" / models.MANIFEST["spleeter-2stems"]["path"]).exists()


@pytest.mark.parametrize("source_rate", [None, 48_000, 22_050])
def test_worker_keeps_both_stems_stereo_at_source_rate(tmp_path, source_rate):
    # left: melody + a centre-panned accompaniment tone; right: the same melody only on the left
    t = np.arange(int(6.0 * RATE)) / RATE
    left, right = melody() + 0.1 * np.sin(2 * np.pi * 110 * t), 0.1 * np.sin(2 * np.pi * 110 * t)
    wav = tmp_path / "in.wav"
    pcm = np.clip(np.rint(np.stack([left, right], axis=1) * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    extra = ["--source-rate", str(source_rate)] if source_rate else []
    code, events, out = run_worker(tmp_path, "Nobody - Test Tune.mp3", None, wav, *extra)
    assert code == 0, events
    assert events[-1]["method"] == "mask"
    expected = source_rate or RATE
    assert json.loads((out / "prep.json").read_text())["stems"]["rate"] == expected
    for name in ("Nobody - Test Tune [INSTR].flac", "Nobody - Test Tune [VOC].flac"):
        info = soundfile.info(out / name)
        assert (info.format, info.channels, info.samplerate) == ("FLAC", 2, expected), name
        assert abs(info.duration - 6.0) < 0.01
        assert np.abs(soundfile.read(out / name)[0]).max() > 0.01


def test_separate_only_writes_the_stems_and_their_record_and_nothing_else(tmp_path):
    code, events, out = run_worker(tmp_path, "Nobody - Test.mp3", None, None, "--separate-only")
    assert code == 0, events
    assert events[-1]["event"] == "done"
    progress = [e["progress"] for e in events if e["event"] == "progress"]
    assert {e["stage"] for e in events if e["event"] == "progress"} == {"separate"}
    assert progress == sorted(progress) and progress[0] == 0.0
    rec = json.loads((out / "prep.json").read_text())
    assert (rec["schema"], rec["pipeline"]) == ("usn.prep-stems/0", worker.PIPELINE)
    assert rec["duration_s"] == 6.0
    names = {rec["stems"]["instrumental"], rec["stems"]["vocals"]}
    # the background stems are lossy (#863): Ogg Vorbis, stereo, the rate and length of the song
    assert names == {"Nobody - Test [INSTR].ogg", "Nobody - Test [VOC].ogg"}
    assert {p.name for p in out.iterdir()} == names | {"prep.json"}
    for name in names:
        info = soundfile.info(out / name)
        assert (info.format, info.subtype, info.channels) == ("OGG", "VORBIS", 2), name
        assert (
            info.samplerate == rec["stems"]["rate"]
            and abs(info.duration - rec["duration_s"]) < 0.01
        ), name


def test_a_lossy_stem_of_a_whole_song_is_written_without_a_crash_and_is_smaller_than_flac(tmp_path):
    # libsndfile's Vorbis writer crashed on one write of several minutes of audio
    rng = np.random.default_rng(1)
    x = (0.3 * np.sin(2 * np.pi * 220 * np.arange(44100 * 240) / 44100))[:, None] * np.ones((1, 2))
    x = (x + 0.02 * rng.standard_normal(x.shape)).astype("float32")
    worker.write_stem(tmp_path / "s.ogg", x, 44100, 44100, lossy=True)
    worker.write_stem(tmp_path / "s.flac", x, 44100, 44100)
    ogg = soundfile.info(tmp_path / "s.ogg")
    assert abs(ogg.duration - 240.0) < 0.01 and ogg.channels == 2
    assert (tmp_path / "s.ogg").stat().st_size < 0.5 * (tmp_path / "s.flac").stat().st_size


def tone(duration: float, notes: list[tuple[float, float, int, float]]) -> np.ndarray:
    """Mono sum of (start s, end s, MIDI pitch, amplitude) tones."""
    t = np.arange(int(duration * RATE)) / RATE
    x = np.zeros_like(t)
    for a, b, p, level in notes:
        f = 440.0 * 2 ** ((p - 69) / 12)
        m = (t >= a) & (t < b)
        x[m] += level * (np.sin(2 * np.pi * f * t[m]) + 0.3 * np.sin(4 * np.pi * f * t[m]))
    return x.astype(np.float32)


def test_gate_keeps_the_lead_and_drops_leak_wide_and_far_register_notes():
    sung = [(0.5 + 0.7 * i, 1.0 + 0.7 * i, p, 0.3) for i, p in enumerate([60, 62, 64, 65, 67, 64])]
    leak = (7.0, 8.0, 69, 0.02)  # instrument bleeding into the vocal stem, quiet there
    wide = (10.0, 11.0, 62, 0.3)  # left and right in opposite phase: not the stage centre
    high = (13.0, 14.0, 91, 0.3)  # a loud solo far above the song
    centre = tone(15.0, [*sung, leak, high])
    side = tone(15.0, [wide])
    vocals = np.stack([centre + side, centre - 0.2 * side], axis=1)
    band = tone(15.0, [(7.0, 8.0, 69, 0.4)])
    instrumental = np.stack([band, band], axis=1)
    onsets = [(a, b, p) for a, b, p, _ in [*sung, leak, wide, high]]
    notes = [{"onset_s": a, "offset_s": b, "pitch": p, "confidence": 0.5} for a, b, p in onsets]
    f0 = np.full(int(15.0 * lead.SR / lead.HOP) + 1, np.nan)
    for a, b, p in onsets:
        f0[int(a * lead.SR / lead.HOP) : int(b * lead.SR / lead.HOP)] = 440 * 2 ** ((p - 69) / 12)
    ft = lead.features(vocals, instrumental, RATE, f0)
    assert [n["onset_s"] for n in lead.gate(notes, ft)] == [n[0] for n in sung]


@pytest.mark.parametrize(("confidence", "kept"), [(0.5, 2), (0.01, 1)])
def test_gate_drops_a_low_phrase_only_when_the_pitch_is_doubtful(confidence, kept):
    frames = int(8 * lead.SR / lead.HOP)
    ft = {k: np.ones(frames) for k in ("voc", "inst", "voc_h", "inst_h")}
    ft["side"] = np.zeros(frames)
    ft["midi"], ft["prominence"] = np.zeros(frames), np.zeros(frames)
    notes = [
        {"onset_s": 0.0, "offset_s": 3.0, "pitch": 64, "confidence": 0.5},
        {"onset_s": 5.0, "offset_s": 6.0, "pitch": 52, "confidence": confidence},
    ]
    assert len(lead.gate(notes, ft)) == kept
    assert lead.gate([], ft) == []


def test_leadeval_counts_note_time_outside_the_sung_notes_and_in_gaps():
    ref = [{"onset_s": 10.0, "offset_s": 12.0, "pitch": 60, "kind": "normal"}]
    gen = [
        {"onset_s": 2.0, "offset_s": 3.0, "pitch": 60},  # intro: outside, in a gap
        {"onset_s": 10.0, "offset_s": 11.0, "pitch": 72},  # sung (octave folded)
    ]
    got = leadeval.score(ref, gen, 20.0)
    assert got["outside"] == pytest.approx(0.5)
    assert got["gap"] == pytest.approx(1.0 / (9.0 + 7.5))
    assert got["match"] == pytest.approx(0.5)


def test_fill_adds_the_singing_pyin_missed_and_leaves_quiet_or_noisy_frames_empty():
    sung = [(0.5, 1.5, 60, 0.3), (2.0, 3.0, 64, 0.3), (4.0, 5.0, 67, 0.001)]
    x = tone(6.0, sung)
    vocals = np.stack([x, x], axis=1)
    f0 = np.full(int(6.0 * lead.SR / lead.HOP) + 1, np.nan)
    ft = lead.features(vocals, np.zeros_like(vocals), RATE, f0)
    pyin = [{"onset_s": 0.5, "offset_s": 1.5, "pitch": 60, "confidence": 0.5}]
    added = lead.fill(pyin, ft)  # the second note is missed, the third is 50 dB below the singing
    assert [n["pitch"] for n in added] == [64]
    assert added[0]["onset_s"] == pytest.approx(2.0, abs=0.1)
    assert added[0]["offset_s"] == pytest.approx(3.0, abs=0.1)
    notes, stamp = lead.select(pyin, ft)
    assert [n["pitch"] for n in notes] == [60, 64] and stamp["added"] == 1


def test_words_add_quiet_singing_and_raise_the_bar_for_notes_far_from_any_word():
    sung = [(0.5, 1.5, 60, 0.3), (2.0, 3.0, 64, 0.3), (4.0, 5.0, 67, 0.08)]
    x = tone(6.0, sung)
    vocals = np.stack([x, x], axis=1)
    f0 = np.full(int(6.0 * lead.SR / lead.HOP) + 1, np.nan)
    ft = lead.features(vocals, np.zeros_like(vocals), RATE, f0)
    pyin = [{"onset_s": 0.5, "offset_s": 1.5, "pitch": 60, "confidence": 0.5}]
    assert [n["pitch"] for n in lead.select(pyin, ft)[0]] == [60, 64]
    words = [(0.5, 1.5, "la", 0), (2.0, 3.0, "la", 0), (4.0, 5.0, "la", 1)]
    notes, stamp = lead.select(pyin, ft, words)
    assert [n["pitch"] for n in notes] == [60, 64, 67] and stamp["added"] == 2
    assert [n["pitch"] for n in lead.select(pyin, ft, [])[0]] == [60, 64]  # no words: unchanged


def test_gate_asks_more_of_a_note_in_a_stretch_without_words():
    frames = int(8 * lead.SR / lead.HOP)
    ft = {k: np.ones(frames) for k in ("voc", "inst", "voc_h", "inst_h")}
    ft["side"] = np.zeros(frames)
    a, b = int(5 * lead.SR / lead.HOP), int(6 * lead.SR / lead.HOP)
    ft["voc"][a:b] = 0.5  # 3 dB under the song's vocal level: fine, but weak evidence
    notes = [
        {"onset_s": 0.0, "offset_s": 3.0, "pitch": 64, "confidence": 0.5},
        {"onset_s": 5.0, "offset_s": 6.0, "pitch": 64, "confidence": 0.5},
    ]
    assert len(lead.gate(notes, ft)) == 2
    mask = lead.word_mask([(0.0, 3.0, "la", 0)], frames, lead.WORD_QUIET_S)
    assert mask[int(1.0 * lead.SR / lead.HOP)] and not mask[a]
    assert [n["onset_s"] for n in lead.gate(notes, ft, ~mask)] == [0.0]


def test_reference_contour_follows_the_sung_notes_and_marks_the_end_of_each_run():
    from usn_prep import refcontour

    frames = [{"t_s": i * 0.01, "f0_hz": 220.0 if i % 10 else None} for i in range(100)]
    notes = [
        {"onset_s": 0.2, "offset_s": 0.5, "pitch": 57},
        {"onset_s": 0.7, "offset_s": 0.9, "pitch": 60},
    ]
    ref = refcontour.build(frames, notes)
    assert ref["schema"] == refcontour.SCHEMA
    times = [f[0] for f in ref["frames"]]
    voiced = [f for f in ref["frames"] if f[1] is not None]
    assert min(f[0] for f in voiced) >= 0.2 and max(f[0] for f in voiced) < 0.9
    # a frame pYIN left unvoiced inside a note takes the note pitch (C4 = MIDI 60, 261.626 Hz)
    assert [f[1] for f in ref["frames"] if f[0] == 0.8] == [261.626]
    # after a voiced run one unvoiced frame follows; none outside notes otherwise
    assert [f for f in ref["frames"] if f[1] is None] == [[0.5, None, None], [0.9, None, None]]
    assert times == sorted(times)
    text, stamp = refcontour.dump(ref)
    assert stamp["sha256"] == hashlib.sha256(text.encode()).hexdigest()
    assert stamp["voiced_frames"] == len(voiced)
    assert refcontour.build(frames, []) == {"schema": refcontour.SCHEMA, "frames": []}


def test_a_video_container_is_its_own_video_in_the_generated_song():
    lines = [[{"beat": 0, "len": 4, "pitch": 0, "text": "la"}]]
    model, txt = song.build(lines, "Nobody - Clip.mp4", "Clip", "Nobody", None)
    assert model["media"]["video"] == "Nobody - Clip.mp4" and model["timing"]["video_gap_s"] == 0
    head = txt.decode().split("\n: ", 1)[0].splitlines()
    assert "#VIDEO:Nobody - Clip.mp4" in head and "#VIDEOGAP:0" in head
    _, plain = song.build(lines, "Nobody - Clip.mp3", "Clip", "Nobody", None)
    assert b"#VIDEO" not in plain
