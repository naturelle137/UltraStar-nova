# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core pitch detector (product/core/crates/pitch) against the DR-IF07 frame suites."""

import json
import math
import random
import shutil
import struct
import subprocess
import wave

import pytest

from usn import frameconf, frames
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "pitch"
SR = 44100


@pytest.fixture(scope="module")
def rust_pitch(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-pitch-target")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", str(CRATE / "Cargo.toml")]
        + ["--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-pitch")


def write_wav(path, samples):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", round(32767 * s)) for s in samples))


def tone(hz, secs, amp=0.5):
    return [amp * math.sin(2 * math.pi * hz * i / SR) for i in range(int(secs * SR))]


def sweep():
    # 150 -> 600 Hz over 1.5 s, exponential
    n = int(1.5 * SR)
    ph = lambda t: 2 * math.pi * 150 * 1.5 / math.log(4) * (4 ** (t / 1.5) - 1)  # noqa: E731
    return [0.5 * math.sin(ph(i / SR)) for i in range(n)]


def vibrato():
    dev = 50 / 1200 * math.log(2)
    ph = lambda t: 2 * math.pi * 330 * t + 330 * dev / 5.5 * (1 - math.cos(2 * math.pi * 5.5 * t))  # noqa: E731
    return [0.4 * math.sin(ph(i / SR)) for i in range(int(1.2 * SR))]


def noise():
    rng = random.Random(7)
    return [rng.uniform(-0.5, 0.5) for _ in range(int(1.0 * SR))]


SIGNALS = {
    "sweep": sweep,
    "vibrato": vibrato,
    "silence": lambda: [0.0] * SR,
    "noise": noise,
    "octave": lambda: tone(220, 0.5) + tone(440, 0.5),
}


@pytest.mark.parametrize("name", sorted(SIGNALS))
def test_frames_run_passes_and_is_deterministic(rust_pitch, tmp_path, name):
    wav = tmp_path / f"{name}.wav"
    write_wav(wav, SIGNALS[name]())
    res = frames.run([rust_pitch], wav)
    assert res["ok"], res["reasons"]
    assert res["frames"] > 0
    out = [subprocess.run([rust_pitch, str(wav)], capture_output=True).stdout for _ in range(2)]
    assert out[0] == out[1]


def test_octave_pair_detected(rust_pitch, tmp_path):
    wav = tmp_path / "octave.wav"
    write_wav(wav, SIGNALS["octave"]())
    p = subprocess.run([rust_pitch, str(wav)], capture_output=True, text=True, check=True)
    fr = json.loads(p.stdout)["frames"]
    assert abs(fr[12]["f0_hz"] - 220) < 3 and abs(fr[37]["f0_hz"] - 440) < 6


def test_frame_suite_all_cases_applicable_and_passing(rust_pitch, capsys):
    assert frameconf.main(["run", "--impl", f"{rust_pitch} --ops"]) == 0
    report = json.loads(capsys.readouterr().out)
    # No case is inapplicable: the CLI implements both ops (validate, to-track).
    assert report["ok"] and report["failures"] == [] and report["uncovered_codes"] == []
    assert report["spec"]["total"] >= 20 and report["assumption"]["total"] >= 30


def test_bad_wav_exits_nonzero_without_panic(rust_pitch, tmp_path):
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"RIFF\x00\x00\x00\x00WAVEjunk")
    p = subprocess.run([rust_pitch, str(bad)], capture_output=True, text=True)
    assert p.returncode == 2 and "panicked" not in p.stderr
    p = subprocess.run([rust_pitch, str(tmp_path / "missing.wav")], capture_output=True, text=True)
    assert p.returncode == 2 and p.stdout == ""
