# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Differential test: Rust calibration loop (crates/calloop) vs usn.calloop (ML-C18, DR-INT07).

Seeded synthetic songs, takes and cue/response events (no corpus, media or lyrics) go through
both implementations; the record must agree (numbers within 1e-6, everything else exact).
Offsets are binary fractions of a second so the corrected frame times at the interval ends
(0 and duration_s) are exact: those frames are added deliberately. A failure names its seed.
"""

import json
import random
import shutil
import subprocess

import pytest

from test_rust_scoring_diff import _case, _same
from usn import calloop as ref
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "calloop"
CASES = 320
KINDS = ["accepted", "accepted", "zero", "too_few", "scattered", "ambiguous"]


@pytest.fixture(scope="module")
def rust_bin(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-calloop-target")
    build = subprocess.run(
        [
            "cargo",
            "build",
            "--locked",
            "--manifest-path",
            str(CRATE / "Cargo.toml"),
            "--target-dir",
            str(target),
        ],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-calloop")


def _events(rng, kind):
    n, period = rng.randint(10, 16), rng.choice([1.0, 2.0])
    offset = rng.choice([0.0625, 0.125, 0.25, -0.125, -0.0625])
    if kind == "zero":
        offset = 0.0
    cues = [period * i + 1.0 for i in range(n)]
    if kind == "too_few":
        return {"cues_s": cues[:3], "responses_s": [c + offset for c in cues[:3]]}, offset
    if kind == "scattered":
        return {"cues_s": cues, "responses_s": [c + rng.uniform(-0.3, 0.3) for c in cues]}, offset
    if kind == "ambiguous":
        return {"cues_s": cues, "responses_s": [c + 0.45 * period for c in cues]}, offset
    return {"cues_s": cues, "responses_s": [c + offset for c in cues]}, offset


def _build(seed):
    rng = random.Random(seed)
    model, track, voice = _case(seed % 200)
    kind = KINDS[seed % len(KINDS)]
    events, offset = _events(rng, kind)
    frames = track["frames"]
    end = frames[-1][0] if frames else 1.0
    duration = rng.choice([end, end + 0.5, max(end / 2, 0.25), 1.0, 8.0])
    if kind in ("accepted", "zero") and seed % 2 == 0:
        # frames whose corrected time is exactly 0 (kept) and exactly duration_s (dropped),
        # plus one 1 ms inside and outside each end
        for t in (offset, offset + duration, offset - 0.001, offset + duration - 0.001):
            frames.append([t, 440.0, 1.0])
        frames.append([offset + duration + 0.001, 440.0, 1.0])
        frames.append([offset + 0.001, 440.0, 1.0])
        frames.sort(key=lambda f: f[0])
    return model, track, events, duration, voice


def _run_ref(files, duration, voice):
    import contextlib
    import io

    argv = [*map(str, files), "--duration", repr(duration)] + (["--voice", voice] if voice else [])
    buf, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
        code = ref.main(argv)
    return code, buf.getvalue()


def _run_rust(binary, files, duration, voice):
    argv = [binary, *map(str, files), "--duration", repr(duration)]
    p = subprocess.run(argv + (["--voice", voice] if voice else []), capture_output=True, text=True)
    return p.returncode, p.stdout


def _write(tmp_path, model, track, events):
    files = [tmp_path / "song.json", tmp_path / "track.json", tmp_path / "events.json"]
    for f, obj in zip(files, (model, track, events), strict=True):
        f.write_text(json.dumps(obj), encoding="utf-8")
    return files


def test_rust_calloop_matches_reference(rust_bin, tmp_path):
    seen = {"accepted": 0, "rejected": 0, "zero": 0, "boundary": 0}
    for seed in range(CASES):
        model, track, events, duration, voice = _build(seed)
        files = _write(tmp_path, model, track, events)
        rc_ref, out_ref = _run_ref(files, duration, voice)
        rc_rs, out_rs = _run_rust(rust_bin, files, duration, voice)
        assert rc_ref == rc_rs == 0, f"seed {seed}: exit {rc_ref} (ref) vs {rc_rs} (rust)"
        a, b = json.loads(out_ref), json.loads(out_rs)
        try:
            _same(a, b)
        except AssertionError as e:
            raise AssertionError(f"seed {seed}: {e}") from None
        cal = a["calibration"]
        seen["accepted"] += cal["accepted"]
        seen["rejected"] += not cal["accepted"]
        seen["zero"] += cal["accepted"] and a["applied_offset_ms"] == 0
        seen["boundary"] += cal["accepted"] and a["applied_offset_ms"] != 0 and seed % 2 == 0
        if not cal["accepted"]:
            assert a["applied_offset_ms"] == b["applied_offset_ms"] == 0
    assert all(seen.values()), seen


def test_invalid_inputs_rejected_alike(rust_bin, tmp_path):
    model, track, events, duration, _ = _build(0)
    files = _write(tmp_path, model, track, events)
    for bad in (0.0, -1.0, float("nan"), float("inf")):
        r, s = _run_ref(files, bad, None), _run_rust(rust_bin, files, bad, None)
        assert r == s == (1, ""), f"duration {bad}: ref {r!r} vs rust {s!r}"
    r, s = _run_ref(files, duration, "NOPE"), _run_rust(rust_bin, files, duration, "NOPE")
    assert r == s == (1, "")
    for i in range(3):
        for text in ("", "{", "[]"):
            fs = _write(tmp_path, model, track, events)
            fs[i].write_text(text, encoding="utf-8")
            r, s = _run_ref(fs, duration, None), _run_rust(rust_bin, fs, duration, None)
            assert r == s == (1, ""), f"file {i} {text!r}: ref {r!r} vs rust {s!r}"
