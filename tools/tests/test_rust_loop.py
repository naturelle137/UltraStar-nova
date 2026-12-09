# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust headless loop (crates/loop) against the usn.loopref reference (ML-C4, DR-N27)."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from usn import codec, fixtures, loopref, scoring
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "loop"
PITCH_CRATE = REPO_ROOT / "product" / "core" / "crates" / "pitch"


def _build(target, crate):
    build = subprocess.run(
        [
            "cargo",
            "build",
            "--locked",
            "--manifest-path",
            str(crate / "Cargo.toml"),
            "--target-dir",
            str(target),
        ],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]


@pytest.fixture(scope="module")
def bins(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-loop-target")
    _build(target, CRATE)
    _build(target, PITCH_CRATE)
    return str(target / "debug" / "usn-loop"), str(target / "debug" / "usn-pitch")


@pytest.fixture
def env(tmp_path):
    lib = loopref.build_library(tmp_path / "library")
    txt = next((lib / "ok-song").glob("*.txt")).read_bytes()
    return tmp_path, lib, codec.parse(txt).model


def take(tmp_path, model, spec="perfect"):
    family, _, level = spec.partition(":")
    out = tmp_path / "takes"
    out.mkdir(exist_ok=True)
    return fixtures.write_synth(out, "take", model, family, float(level) if level else None)["wav"]


def run(bins, tmp_path, lib, song="ok-song", wav=None, player="player", abort=False):
    cmd = [
        bins[0],
        "--library",
        str(lib),
        "--song",
        song,
        "--highscores",
        str(tmp_path / "hs.json"),
        "--player",
        player,
        "--timestamp",
        "5",
    ]
    if wav:
        cmd += ["--take", str(wav)]
    if abort:
        cmd.append("--abort")
    p = subprocess.run(cmd, capture_output=True, text=True)
    assert p.returncode == (0 if json.loads(p.stdout)["ok"] else 1), p.stderr
    return json.loads(p.stdout)


def hs_bytes(tmp_path):
    p = tmp_path / "hs.json"
    return p.read_bytes() if p.exists() else None


def test_total_equals_python_scoring_on_rust_frames(bins, env):
    tmp, lib, model = env
    wav = take(tmp, model)
    rec = run(bins, tmp, lib, wav=wav)
    pitch = subprocess.run([bins[1], wav], capture_output=True, text=True, check=True)
    frames = json.loads(pitch.stdout)
    track = scoring.load_track(
        {
            "schema": scoring.PITCH_TRACK_SCHEMA,
            "frames": [[f["t_s"], f["f0_hz"], f["confidence"]] for f in frames["frames"]],
        }
    )
    ref = scoring.score(model, track, rules="1")
    assert rec["code"] == "OK" and rec["submit"] == "STORED"
    assert rec["score"] == {k: ref[k] for k in ("total", "max_total", "note_points", "line_bonus")}
    assert rec["rank"] == 1 and rec["personal_best"] == ref["total"]
    assert rec["schema"] == loopref.SCHEMA
    assert "lyric" not in rec and "title" not in rec


def test_take_ordering(bins, env):
    tmp, lib, model = env
    totals = {}
    for i, spec in enumerate(("perfect", "detune:60", "shift:2", "silence")):
        rec = run(bins, tmp, lib, wav=take(tmp, model, spec), player=f"p{i}")
        assert rec["ok"], rec
        totals[spec] = rec["score"]["total"]
    assert totals["perfect"] > totals["detune:60"]
    assert totals["perfect"] > totals["shift:2"]
    assert totals["silence"] <= 100


def test_repeat_is_duplicate(bins, env):
    tmp, lib, model = env
    wav = take(tmp, model)
    a = run(bins, tmp, lib, wav=wav)
    before = hs_bytes(tmp)
    b = run(bins, tmp, lib, wav=wav)
    assert b["submit"] == "DUPLICATE" and b["performance_id"] == a["performance_id"]
    assert hs_bytes(tmp) == before
    assert len(json.loads(before)["entries"]) == 1


def test_performance_id_matches_reference(bins, env, monkeypatch):
    tmp, lib, model = env
    monkeypatch.setenv("USN_WORK_DIR", str(tmp / "ref"))
    wav = take(tmp, model)
    ref = loopref.run_loop(tmp / "ref", library=lib, take_wav=Path(wav), timestamp=5)
    rec = run(bins, tmp, lib, wav=wav)
    assert rec["song_hash"] == ref["song_hash"]
    assert rec["take_wav_sha256"] == ref["take_wav_sha256"]
    assert rec["performance_id"] == ref["performance_id"]


@pytest.mark.parametrize(
    "case, code",
    [
        ("unknown", "UNKNOWN_SONG"),
        ("bad-song", "INVALID_SONG"),
        ("no-audio-song", "MISSING_AUDIO"),
        ("no-take", "MISSING_AUDIO"),
        ("garbage", "INVALID_TAKE"),
        ("abort", "ABORTED"),
    ],
)
def test_failure_codes_leave_store_untouched(bins, env, case, code):
    tmp, lib, model = env
    ok = run(bins, tmp, lib, wav=take(tmp, model), player="first")
    assert ok["ok"]
    before = hs_bytes(tmp)
    garbage = tmp / "garbage.wav"
    garbage.write_bytes(b"not a wav")
    song = {"unknown": "nope", "bad-song": "bad-song", "no-audio-song": "no-audio-song"}.get(
        case, "ok-song"
    )
    wav = take(tmp, model) if song != "ok-song" or case == "abort" else None
    wav = garbage if case == "garbage" else wav
    rec = run(bins, tmp, lib, song=song, wav=wav, player="second", abort=case == "abort")
    assert rec["code"] == code and not rec["ok"]
    # same code as the Python reference on the same inputs
    os.environ["USN_WORK_DIR"] = str(tmp / "ref")
    # loopref raises on an undecodable take (audioread NoBackendError): suite defect, see PR
    # loopref raises on an undecodable take (audioread NoBackendError): reported in the PR
    ref = (
        loopref.run_loop(
            tmp / "ref",
            song=song,
            library=lib,
            abort=case == "abort",
            take_wav=None if wav is None else Path(wav),
        )
        if case not in ("no-take", "garbage")
        else None
    )
    if ref is not None:
        assert ref["code"] == code
    assert hs_bytes(tmp) == before


def test_malformed_input_does_not_panic(bins, env):
    tmp, lib, _ = env
    for args in (
        ["--library", str(tmp / "missing"), "--song", "x", "--highscores", str(tmp / "h")],
        ["--library", str(lib), "--song", "../..", "--highscores", str(tmp / "h")],
        [
            "--library",
            str(lib),
            "--song",
            "ok-song",
            "--highscores",
            str(tmp / "h"),
            "--take",
            str(tmp),
            "--player",
            "  ",
        ],
    ):
        p = subprocess.run([bins[0], *args], capture_output=True, text=True)
        assert p.returncode in (0, 1), p.stderr
        assert "panicked" not in p.stderr
    assert subprocess.run([bins[0]], capture_output=True).returncode == 2
