# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.framecost: the frame figures, the sung tones and which runs count."""

import json

import numpy as np

from usn import framecost


def log(intervals, adapter="Intel"):
    n = len(intervals)
    return {
        "adapter": adapter,
        "width": 1920,
        "height": 1080,
        "interval_ms": intervals,
        "gpu_ms": [5.0] * n,
        "tick_ms": [0.5] * n,
        "cpu_ms": [1.0] * n,
    }


def test_late_frames_are_those_that_missed_a_refresh_and_the_start_is_counted_apart():
    # 2 s of play are 120 frames; one late frame inside them, two after them
    frames = [16.7] * 10 + [33.4] + [16.7] * 108 + [16.7] * 50 + [33.4, 25.0, 25.1]
    got = framecost.summarise([log(frames)])
    assert (got["late"], got["late_in_start"], got["late_after_start"]) == (3, 1, 2)
    assert got["late_share"] == round(3 / len(frames), 5)
    assert got["frames_after_start"] + 118 == got["frames"]  # the late frame takes two periods
    assert got["interval_ms"]["max"] == 33.4 and got["gpu_ms"]["p50"] == 5.0
    assert got["tick_ms"]["max"] == 0.5


def test_every_run_has_its_own_start_window():
    run = [33.4] + [16.7] * 200
    got = framecost.summarise([log(run), log(run)])
    assert (got["late_in_start"], got["late_after_start"]) == (2, 0)


def test_tones_follow_the_notes_pitch_and_time():
    rate = 8000
    notes = [{"start_s": 0.5, "duration_s": 1.0, "pitch": 69}]
    wave = framecost.note_tones(notes, rate)
    assert not wave[: rate // 2].any() and not wave[int(1.5 * rate) :].any()
    sung = wave[rate // 2 : int(1.5 * rate)]
    assert np.fft.rfftfreq(len(sung), 1 / rate)[np.abs(np.fft.rfft(sung)).argmax()] == 440.0


def write_result(root, name, glow, valid, exit_code, interval):
    (root / name).mkdir()
    res = {
        "song": name,
        "glow": glow,
        "scale": 100,
        "vulkan_gpus": [["0x8086", "PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU"]],
        "log": log(interval),
        "rcsim": {"run_id": name, "valid": valid, "exit_code": exit_code},
    }
    (root / name / "result.json").write_text(json.dumps(res))


def test_report_pools_valid_runs_only_and_invalid_ones_are_run_again(tmp_path):
    write_result(tmp_path, "a", "full", True, 0, [16.7, 16.7])
    write_result(tmp_path, "b", "full", True, 0, [33.4])
    write_result(tmp_path, "c", "full", False, 0, [99.0])
    write_result(tmp_path, "d", "reduced", True, 1, [99.0])
    got = framecost.report(tmp_path)
    assert (got["runs"], got["invalid_runs"], list(got["settings"])) == (4, 2, ["full-100"])
    assert got["settings"]["full-100"]["frames"] == 3 and got["settings"]["full-100"]["late"] == 1
    assert [framecost.valid_result(tmp_path / n / "result.json") for n in "abcd"] == [
        True,
        True,
        False,
        False,
    ]
    assert not framecost.valid_result(tmp_path / "e" / "result.json")


def test_only_the_measured_song_file_and_no_video_reach_the_library(tmp_path):
    txt = tmp_path / "song.txt"
    ignore = framecost._other_files(txt)
    names = ["song.txt", "song [duet].txt", "song.mp3", "cover.jpg", "clip.MP4"]
    assert ignore(str(tmp_path), names) == ["song [duet].txt", "clip.MP4"]
