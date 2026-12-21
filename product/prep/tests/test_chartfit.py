# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""A hand-made chart beside a plain file (#826): the fit check on synthetic charts and audio.

The pitch track of the vocal stem is generated from the chart itself (shifted, stretched,
transposed or damaged), so the tests need no model and no corpus. The DS-DEV acceptance runs
through `usn_prep.chartfit_eval` (aggregates in docs/evidence/reports/chart-fit.md).
"""

import dataclasses
import json
import random
from pathlib import Path

import numpy as np
import pytest
from usn import codec

from usn_prep import chartfit
from usn_prep.chartfit import Chart, Rejected, Track

HOP = 256 / 22050
BPM, GAP_MS = 300.0, 8000
BEAT_S = 15.0 / BPM


def make_chart(seed: int = 1, phrases: int = 16, extra_header: str = "", lead: int = 0) -> bytes:
    """`phrases` phrases of 5..8 notes (0.2..0.6 s, one pitch each), 2 s apart: 16 make 80 s."""
    rnd = random.Random(seed)
    lines = [
        "#VERSION:1.0.0", "#TITLE:Synthetic Tune", "#ARTIST:Nobody", "#LANGUAGE:English",
        "#MP3:Nobody - Synthetic Tune.mp3", "#COVER:gone.jpg", "#VIDEO:gone.mp4",
        "#VIDEOGAP:1.5", "#CREATOR:someone", "#PROVIDEDBY:https://usdb.animux.de/",
        f"#BPM:{BPM:g}", f"#GAP:{GAP_MS}", "#START:1.25", extra_header,
    ]  # fmt: skip
    beat = lead
    for _ in range(phrases):
        for k in range(rnd.randint(5, 8)):
            n, p = rnd.randint(4, 12), rnd.randint(-5, 12)
            lines.append(f": {beat} {n} {p} la{k} ")
            beat += n + rnd.randint(0, 2)
        lines.append(f"- {beat}")
        beat += 40  # a pause of 2 s
    lines.append("E")
    return ("\n".join(x for x in lines if x) + "\n").encode()


def parse(data: bytes) -> dict:
    res = codec.parse(data)
    assert res.model is not None, res.reasons
    return res.model


def track_of(model: dict, offset: float = 0.0, scale: float = 1.0, semitones: int = 0,
             damage=None, duration: float | None = None) -> Track:  # fmt: skip
    """The vocal stem of audio on which the chart's time `tau` is at `offset + scale * tau`."""
    notes = [n for line in model["voices"][0]["lines"] for n in line["notes"]]
    end = offset + scale * max(n["start_s"] + n["duration_s"] for n in notes)
    duration = end + 5.0 if duration is None else duration
    t = np.arange(0.0, duration, HOP)
    f0 = np.full(len(t), np.nan)
    for n in notes:
        if damage and damage(n):
            continue
        a = offset + scale * n["start_s"]
        b = a + scale * n["duration_s"] * 0.9  # a breath before the next note
        hz = 440.0 * 2 ** ((n["pitch"] + semitones - 69) / 12)
        f0[(t >= a) & (t < b)] = hz
    env = np.zeros(int(duration / 0.005) + 1)
    for n in notes:
        i = int(round((offset + scale * n["start_s"]) / 0.005))
        if 0 <= i < len(env):
            env[i] = 6.0
    return Track.from_frames(t, f0, duration, env, 0.005)


def fit(model: dict, track: Track) -> dict:
    return chartfit.check(track, Chart.from_model(model))


def refitted_gap_error(model: dict, verdict: dict, offset: float, scale: float) -> float:
    """Largest error of a note time of the refitted chart against the audio of the track."""
    m = chartfit.refit(model, verdict, Path("/x/y.mp3"), None, 1e6)
    old = [n["start_s"] for ln in model["voices"][0]["lines"] for n in ln["notes"]]
    new = [n["start_s"] for ln in m["voices"][0]["lines"] for n in ln["notes"]]
    return max(abs(b - (offset + scale * a)) for a, b in zip(old, new, strict=True))


MODEL = parse(make_chart())


@pytest.mark.parametrize("offset", [-5.0, -2.0, -0.5, 0.0, 0.5, 3.5, 5.0])
def test_a_wrong_offset_is_found_and_the_gap_refitted(offset):
    v = fit(MODEL, track_of(MODEL, offset))
    assert v["accepted"], v.get("reason")
    assert v["pitch_agreement"] > 0.85
    assert refitted_gap_error(MODEL, v, offset, 1.0) <= 0.02
    gap = chartfit.refit(MODEL, v, Path("/x/y.mp3"), None, 1e6)["timing"]["gap_s"]
    if offset >= -GAP_MS / 1000:  # else the beats move instead of the gap (below)
        assert abs(gap - (GAP_MS / 1000 + offset)) <= 0.02


@pytest.mark.parametrize("scale", [0.98, 0.99, 1.01, 1.02, 1.03])
def test_a_small_tempo_error_is_found_and_the_bpm_refitted(scale):
    v = fit(MODEL, track_of(MODEL, 1.5, scale))
    assert v["accepted"], v.get("reason")
    assert refitted_gap_error(MODEL, v, 1.5, scale) <= 0.03
    m = chartfit.refit(MODEL, v, Path("/x/y.mp3"), None, 1e6)
    assert m["timing"]["bpm"] == pytest.approx(BPM / scale, rel=1e-3)


def test_a_negative_gap_moves_the_beats_not_the_notes():
    late = parse(make_chart(lead=200))  # the first note is 10 s after #GAP
    v = fit(late, track_of(late, -12.0))
    m = chartfit.refit(late, v, Path("/x/y.mp3"), None, 1e6)
    txt = codec.write(m).decode()
    assert not any(line.startswith("#GAP:-") for line in txt.splitlines())
    first = m["voices"][0]["lines"][0]["notes"][0]
    assert first["start_s"] == pytest.approx(
        late["voices"][0]["lines"][0]["notes"][0]["start_s"] - 12.0, abs=0.03
    )
    assert first["start_beat"] == 120  # 200 beats, 80 of them now in the gap


def test_an_octave_apart_still_fits_because_scoring_ignores_octaves():
    assert fit(MODEL, track_of(MODEL, 1.0, semitones=12))["accepted"]
    assert fit(MODEL, track_of(MODEL, 1.0, semitones=-24))["accepted"]


def test_a_chart_of_another_song_is_rejected():
    other = parse(make_chart(seed=2))
    v = fit(other, track_of(MODEL, 1.0))
    assert not v["accepted"] and v["reason"] in {"pitch_disagrees", "onsets_disagree",
                                                 "section_disagrees"}  # fmt: skip


def test_a_chart_one_semitone_wrong_everywhere_is_still_near_but_three_are_not():
    assert not fit(MODEL, track_of(MODEL, 1.0, semitones=3))["accepted"]


def test_another_version_with_a_part_shifted_is_rejected_by_the_section_check():
    notes = [n for ln in MODEL["voices"][0]["lines"] for n in ln["notes"]]
    half = notes[len(notes) // 2]["start_s"]
    bent = parse(make_chart())
    for ln in bent["voices"][0]["lines"]:
        for n in ln["notes"]:
            if n["start_s"] >= half:
                n["start_s"] += 4.0
    # the audio follows `bent`, the chart that is offered is the original
    v = fit(MODEL, track_of(bent, 0.0))
    assert not v["accepted"]
    assert v["reason"] in {"section_disagrees", "pitch_disagrees", "onsets_disagree"}


def test_a_tempo_far_outside_the_search_is_rejected():
    assert not fit(MODEL, track_of(MODEL, 0.0, 1.10))["accepted"]


def test_a_chart_that_ends_beyond_the_audio_is_rejected():
    tr = track_of(MODEL, 0.0)
    end = fit(MODEL, tr)["end_s"]
    cut = dataclasses.replace(tr, duration=end - 5.0)  # the file stops 5 s before the chart does
    assert fit(MODEL, cut)["reason"] == "outside_audio"


def test_a_chart_with_too_few_notes_a_duet_and_freestyle_only_are_rejected():
    few = parse(b"#TITLE:x\n#MP3:x.mp3\n#BPM:300\n#GAP:0\n: 0 4 0 a\nE\n")
    with pytest.raises(Rejected, match="too_few_notes"):
        Chart.from_model(few)
    duet = parse(b"#TITLE:x\n#MP3:x.mp3\n#BPM:300\n#GAP:0\nP1\n: 0 4 0 a\nP2\n: 8 4 0 b\nE\n")
    with pytest.raises(Rejected, match="duet"):
        Chart.from_model(duet)
    free = b"#TITLE:x\n#MP3:x.mp3\n#BPM:300\n#GAP:0\n" + b"".join(
        f"F {i * 8} 4 0 a\n".encode() for i in range(40)
    )
    with pytest.raises(Rejected, match="too_few_notes"):
        Chart.from_model(parse(free + b"E\n"))


def test_the_refitted_chart_keeps_text_notes_and_headers_and_names_our_file(tmp_path):
    (tmp_path / "mine.mp4").write_bytes(b"x")
    v = fit(MODEL, track_of(MODEL, 2.0, 1.01))
    stems = {"instrumental": "mine [INSTR].flac", "vocals": "mine [VOC].flac"}
    m = chartfit.refit(MODEL, v, tmp_path / "mine.mp4", stems, 200.0)
    back = parse(codec.write(m))
    assert back["media"]["audio"] == "mine.mp4"
    assert (back["media"]["accompaniment"], back["media"]["vocals"]) == tuple(stems.values())
    assert back["metadata"]["provided_by"] == "https://usdb.animux.de/"
    assert back["metadata"]["creator"] == "someone"
    old = [(n["text"], n["pitch"], n["start_beat"] - 0, n["duration_beat"])
           for ln in MODEL["voices"][0]["lines"] for n in ln["notes"]]  # fmt: skip
    new = [(n["text"], n["pitch"], n["start_beat"], n["duration_beat"])
           for ln in back["voices"][0]["lines"] for n in ln["notes"]]  # fmt: skip
    assert [x[:2] + x[3:] for x in old] == [x[:2] + x[3:] for x in new]
    assert len(back["voices"][0]["lines"]) == len(MODEL["voices"][0]["lines"])
    # our own video file belongs to its audio: no gap; the chart's gone video and cover are dropped
    assert back["media"]["video"] == "mine.mp4" and back["timing"]["video_gap_s"] is None
    assert back["media"]["cover"] is None
    assert back["timing"]["start_s"] == pytest.approx(2.0 + 1.01 * 1.25, abs=0.05)


def test_videogap_follows_the_offset_for_a_video_that_exists_beside(tmp_path):
    (tmp_path / "mine.mp3").write_bytes(b"x")
    (tmp_path / "gone.mp4").write_bytes(b"x")  # the chart's own video is there
    v = fit(MODEL, track_of(MODEL, 3.0))
    m = chartfit.refit(MODEL, v, tmp_path / "mine.mp3", None, 200.0)
    assert m["media"]["video"] == "gone.mp4"
    assert m["timing"]["video_gap_s"] == pytest.approx(1.5 - 3.0, abs=0.03)
    assert m["media"]["accompaniment"] is None and "vocals" not in m["media"]


def test_candidates_are_charts_that_name_no_existing_file_or_the_plain_file(tmp_path):
    (tmp_path / "mine.mp3").write_bytes(b"x")
    (tmp_path / "other.mp3").write_bytes(b"x")
    mk = lambda name, audio: (tmp_path / name).write_bytes(  # noqa: E731
        f"#TITLE:t\n#MP3:{audio}\n#BPM:300\n#GAP:0\n: 0 4 0 a\nE\n".encode()
    )
    mk("chart.txt", "Original.mp3")  # a name that does not exist here
    mk("names-ours.txt", "mine.mp3")
    mk("is-a-song-of-other.txt", "other.mp3")  # a classic song of another file: not a candidate
    (tmp_path / "broken.txt").write_bytes(b"\xff\xfe nothing")
    (tmp_path / "notes.md").write_text("x")
    names = [p.name for p in chartfit.candidates(tmp_path / "mine.mp3")]
    assert names == ["chart.txt", "names-ours.txt"]


def test_use_takes_the_first_chart_that_fits_and_lists_every_candidate(tmp_path):
    src = tmp_path / "mine.mp3"
    src.write_bytes(b"x")
    (tmp_path / "a-other-song.txt").write_bytes(make_chart(seed=5))
    (tmp_path / "b-ours.txt").write_bytes(make_chart())
    tr = track_of(MODEL, 2.5)
    txt, model, stamp = chartfit.use(src, tr, None)
    assert txt is not None and model["media"]["audio"] == "mine.mp3"
    rows = stamp["candidates"]
    assert [r["file"] for r in rows] == ["a-other-song.txt", "b-ours.txt"]
    assert rows[0]["rejected"] and rows[1].get("accepted") and stamp["chart"] == rows[1]
    assert codec.parse(txt).model is not None
    assert all(a < b for a, b in chartfit.coverage(model))
    # nothing fits: no song, the verdict of each candidate stays
    (tmp_path / "b-ours.txt").unlink()
    none_txt, none_model, none_stamp = chartfit.use(src, tr, None)
    assert none_txt is None and none_model is None and "chart" not in none_stamp
    assert none_stamp["candidates"][0]["rejected"]


def test_a_chart_that_cannot_be_read_is_no_candidate_and_the_games_own_files_are_none(tmp_path):
    src = tmp_path / "mine.mp3"
    src.write_bytes(b"x")
    (tmp_path / "bpm-change.txt").write_bytes(
        b"#TITLE:t\n#MP3:x.mp3\n#BPM:300\n#GAP:0\nB 8 200\n: 0 4 0 a\nE\n"
    )
    # what the game wrote (PFS-45) or exported for correction (PFS-54) is no hand-made chart, even
    # though it names the plain file and fits its audio perfectly
    own = make_chart().replace(b"#MP3:Nobody - Synthetic Tune.mp3", b"#MP3:mine.mp3")
    (tmp_path / "generated.txt").write_bytes(b"#USNOVA-GENERATED:usn-prep/8\n" + own)
    (tmp_path / "exported.txt").write_bytes(b"\xef\xbb\xbf#USNOVA-EXPORT:abc\n" + own)
    assert chartfit.candidates(src) == []
    txt, _model, stamp = chartfit.use(src, track_of(MODEL), None)
    assert txt is None and stamp == {"candidates": []}
    (tmp_path / "hand-made.txt").write_bytes(own)  # the same text without the game's header
    assert [p.name for p in chartfit.candidates(src)] == ["hand-made.txt"]


# the worker end to end: a long synthetic melody sung by a sine, the chart beside the file


def long_melody(model: dict, offset: float, rate: int = 44100):
    notes = [n for ln in model["voices"][0]["lines"] for n in ln["notes"]]
    end = offset + max(n["start_s"] + n["duration_s"] for n in notes) + 2.0
    t = np.arange(int(end * rate)) / rate
    x = np.zeros_like(t)
    for n in notes:
        a = offset + n["start_s"]
        b = a + n["duration_s"] * 0.9
        f = 440.0 * 2 ** ((n["pitch"] - 69) / 12)
        m = (t >= a) & (t < b)
        x[m] = 0.3 * np.sin(2 * np.pi * f * t[m]) + 0.1 * np.sin(4 * np.pi * f * t[m])
    return x


def small_chart(seed: int = 3) -> bytes:
    """A 35 s chart (the contour of the worker is the slow part of a test)."""
    return make_chart(seed=seed, phrases=7, extra_header="#EDITION:Test Edition")


def test_the_worker_uses_a_chart_that_fits_and_ignores_one_that_does_not(tmp_path):
    from test_prep import run_worker, write_wav

    model = parse(small_chart())
    wav = tmp_path / "in.wav"
    write_wav(wav, long_melody(model, 2.0))
    (tmp_path / "Nobody - Tune.txt").write_bytes(small_chart())  # names an mp3 that is not here
    code, events, out = run_worker(tmp_path, "Nobody - Tune.mp3", None, wav)
    assert code == 0, events
    rec = json.loads((out / "prep.json").read_text())
    assert rec["chart"]["file"] == "Nobody - Tune.txt" and rec["chart"]["accepted"]
    assert rec["flags"] == [] and rec["reason"] is None and "contour" not in rec
    assert not (out / "contour.json").exists()
    assert rec["stages"]["lyrics"]["source"] == "chart"
    txt = (out / "song.txt").read_text()
    assert "#AUDIO:Nobody - Tune.mp3" in txt and "#PROVIDEDBY:https://usdb.animux.de/" in txt
    assert "#INSTRUMENTAL:Nobody - Tune [INSTR].flac" in txt and "#USNOVA-GENERATED" not in txt
    gap = float(next(x for x in txt.splitlines() if x.startswith("#GAP:")).split(":")[1])
    assert abs(gap - (GAP_MS + 2000)) <= 30
    assert rec["note_coverage"] and rec["stems"]["vocals"] == "Nobody - Tune [VOC].flac"


def test_the_worker_generates_as_before_when_the_chart_does_not_fit(tmp_path):
    from test_prep import run_worker, write_wav

    model = parse(small_chart())
    wav = tmp_path / "in.wav"
    write_wav(wav, long_melody(model, 2.0))
    (tmp_path / "Nobody - Tune.txt").write_bytes(small_chart(seed=9))  # another song's chart
    code, events, out = run_worker(tmp_path, "Nobody - Tune.mp3", None, wav)
    assert code == 0, events
    rec = json.loads((out / "prep.json").read_text())
    assert "chart" not in rec and (out / "contour.json").exists()
    rows = rec["stages"]["chart"]["candidates"]
    assert len(rows) == 1 and rows[0]["rejected"]


def test_the_worker_without_a_chart_has_no_chart_stage(tmp_path):
    from test_prep import run_worker

    code, _events, out = run_worker(tmp_path)
    assert code == 0
    rec = json.loads((out / "prep.json").read_text())
    assert "chart" not in rec and "chart" not in rec["stages"]
