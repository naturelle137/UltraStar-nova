# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Audio features of the mood (#865) on synthetic signals whose properties are known."""

import json
import subprocess
import sys

import numpy as np
import pytest

from usn_prep import models, mood

RATE = mood.RATE


def tone(freqs, seconds=8.0, level=0.2):
    t = np.arange(int(RATE * seconds)) / RATE
    return (level / len(freqs)) * sum(np.sin(2 * np.pi * f * t) for f in freqs).astype(np.float32)


def clicks(bpm, seconds=12.0):
    """Short noise bursts, one per beat."""
    x = np.zeros(int(RATE * seconds), np.float32)
    burst = (np.random.default_rng(1).standard_normal(600) * np.exp(-np.arange(600) / 120)).astype(
        np.float32
    )
    for at in np.arange(0.1, seconds - 0.1, 60.0 / bpm):
        i = int(at * RATE)
        x[i : i + len(burst)] += 0.4 * burst
    return np.clip(x, -1, 1)


@pytest.mark.parametrize("bpm", [90, 128, 170])
def test_tempo_and_onsets_follow_the_beat(bpm):
    f = mood.features(clicks(bpm))
    assert f["tempo_bpm"] == pytest.approx(bpm, rel=0.03)
    assert f["onset_rate"] == pytest.approx(bpm / 60.0, rel=0.25)
    assert f["pulse"] > 0.3


def test_loudness_brightness_and_dynamics():
    quiet, loud = mood.features(tone([220.0], level=0.05)), mood.features(tone([220.0], level=0.5))
    assert loud["loudness_db"] - quiet["loudness_db"] == pytest.approx(20.0, abs=0.5)
    low, high = mood.features(tone([220.0])), mood.features(tone([4000.0]))
    assert (
        high["centroid_hz"] > low["centroid_hz"] + 2000
        and high["high_share"] > 0.9 > low["high_share"]
    )
    steps = np.concatenate([tone([220.0], 4, 0.02), tone([220.0], 4, 0.4)])
    assert mood.features(steps)["dynamics_db"] > mood.features(tone([220.0]))["dynamics_db"] + 15


def test_major_is_positive_and_minor_negative():
    c, e_flat, e, g = 261.63, 311.13, 329.63, 392.0
    f, a, b, d = 349.23, 440.0, 493.88, 293.66
    major = np.concatenate([tone(chord, 3) for chord in ([c, e, g], [f, a, c * 2], [g, b, d * 2])])
    minor = np.concatenate(
        [tone(chord, 3) for chord in ([c, e_flat, g], [f, 415.3, c * 2], [g, 466.16, d * 2])]
    )
    assert mood.features(major)["mode"] > 0.05 > -0.05 > mood.features(minor)["mode"]


def test_nothing_to_hear_gives_no_features():
    assert mood.features(np.zeros(RATE * 3, np.float32)) is None
    assert mood.features(np.zeros(10, np.float32)) is None


def test_command_reads_pcm_on_stdin_and_answers_one_json_line():
    pcm = (tone([330.0], 3) * 32767).astype("<i2").tobytes()
    run = subprocess.run(
        [sys.executable, "-I", "-m", "usn_prep", "mood-features", "--rate", str(RATE)],
        input=pcm,
        capture_output=True,
        check=True,
    )
    answer = json.loads(run.stdout)
    assert answer["schema"] == mood.SCHEMA
    assert answer["features"]["loudness_db"] < 0
    assert set(answer["features"]) == set(mood.features(tone([330.0], 3)))


def test_the_encoder_hears_three_windows_of_30_seconds():
    x = np.linspace(-0.5, 0.5, RATE * 100, dtype=np.float32)
    parts = mood.windows(x, RATE)
    assert [len(p) for p in parts] == [mood.EMBEDDING_RATE * 30] * 3
    assert [float(p[8000]) for p in parts] == pytest.approx([-0.295, -0.045, 0.205], abs=0.002)
    # a short song is heard whole and padded
    short = mood.windows(x[: RATE * 5], RATE)
    assert all(len(p) == mood.EMBEDDING_RATE * 30 and not p[-1000:].any() for p in short)


def test_without_the_model_there_is_no_embedding(tmp_path):
    assert mood.embedding(tone([330.0], 3), RATE, tmp_path) is None
    pcm = (tone([330.0], 3) * 32767).astype("<i2").tobytes()
    run = subprocess.run(
        [sys.executable, "-I", "-m", "usn_prep", "mood-features", "--model-dir", str(tmp_path)],
        input=pcm,
        capture_output=True,
        check=True,
    )
    assert json.loads(run.stdout)["embedding"] is None


def test_a_changed_model_file_is_not_loaded(tmp_path):
    for name, _ in models.files(mood.MODEL):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(b"not the pinned model")
    assert not mood.installed(tmp_path)
    assert mood.embedding(tone([330.0], 3), RATE, tmp_path) is None
