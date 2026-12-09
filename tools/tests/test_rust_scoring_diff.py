# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Differential test: Rust scoring (product/core/crates/scoring) vs the reference (DR-IF08, R-27).

Seeded synthetic songs and pitch tracks (no corpus, media or lyrics) are scored by both
implementations; every output field must agree (numbers within 1e-6, everything else exact),
invalid inputs must be rejected with exit 1 and empty stdout by both. A failure names its seed.

Float-noise rule (NOISE_RULE): a case is regenerated with the next sub-seed when a tolerance
distance |d'| lies within 1e-6 of the tolerance, or a tick centre lies within 1e-6 of the
frame-age limit (0.05 s) of the frame it would use; there both implementations may legitimately
differ in the last ulp. Deliberate boundary cases use +-0.01 semitone / +-1 ms around the edge.
Tie coverage: durations of k + 1/2 ticks (half-even tick count) and note-point/line-bonus
half-up ties are generated deliberately (see _tie_song).
"""

import contextlib
import io
import json
import math
import random
import shutil
import subprocess
import time

import pytest

from usn import scoring as ref
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "scoring"
PAIRS = 520
BUDGET_S = 120
BEAT = 0.125  # power of two: tick centres and half-even ties are exact in binary
KINDS = ["normal", "normal", "golden", "rap", "rap-golden", "freestyle"]
NOISE_RULE = "skip: |d'| within 1e-6 of tolerance, or tick centre within 1e-6 of frame-age limit"


@pytest.fixture(scope="module")
def rust_bin(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-scoring-diff-target")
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
    return str(target / "debug" / "usn-scoring")


def _model(rng, beat_s, voices_n, tie):
    voices, segs_t = [], 0.0
    for vi in range(voices_n):
        t, lines = 1.0 + rng.choice([0, 0.0625]), []
        for _ in range(rng.randint(1, 4)):
            notes = []
            for _ in range(rng.randint(1, 4)):
                unit = (beat_s or BEAT) / 2
                dur = unit * rng.randint(1, 14)  # half-ticks: odd counts are exact ties
                if tie and rng.random() < 0.5:
                    dur = (beat_s or BEAT) * (rng.randint(0, 5) + 0.5)
                notes.append(
                    {
                        "start_s": t,
                        "duration_s": dur,
                        "start_beat": None,
                        "duration_beat": None,
                        "pitch": rng.randint(36, 84),
                        "kind": rng.choice(KINDS),
                        "text": "la",
                        "confidence": rng.choice([None, None, None, 0.9, 0.5, 0.49, 0.1]),
                    }
                )
                t += dur + rng.choice([0, 0.0625, 0.25])
            lines.append({"notes": notes})
            segs_t = max(segs_t, t)
        voices.append({"id": f"P{vi + 1}", "lines": lines})
    segments = []
    for _ in range(rng.choice([0, 0, 1, 2])):
        a = 1.0 + rng.random() * max(segs_t - 1.0, 0.1)
        segments.append({"start_s": a, "end_s": a + rng.random(), "reduction": "no-lyrics"})
    return {
        "schema": "usn.song-model/0",
        "metadata": {
            "title": "Diff",
            "artist": "Seed",
            "language": None,
            "year": None,
            "genre": None,
        },
        "media": {"audio": "d.wav", "accompaniment": None, "video": None, "cover": None},
        "timing": {
            "bpm": None if beat_s is None else 15.0 / beat_s,
            "beat_s": beat_s,
            "gap_s": 1.0,
            "start_s": None,
            "end_s": None,
            "video_gap_s": None,
            "preview_start_s": None,
            "medley": None,
        },
        "voices": voices,
        "segments": segments,
        "provenance": {"origin": "auto", "stamp": "diff/0", "source": None},
    }


def _tie_song(rng):
    """One scored line, ~half the ticks hit: note_points and line_bonus land on x.5 ties."""
    return _model(rng, BEAT, 1, tie=True)


def _hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _track(rng, model, boundary):
    notes = [n for v in model["voices"] for ln in v["lines"] for n in ln["notes"]]
    end = max([n["start_s"] + n["duration_s"] for n in notes] + [1.0]) + 0.5
    mode = rng.choice(["fine", "coarse", "irregular", "dropout"])
    step = {"fine": 0.02, "coarse": 0.2, "irregular": 0.0, "dropout": 0.03}[mode]
    frames, t = [], rng.random() * 0.9
    while t < end:
        frames.append(t)
        t += step if step else rng.choice([0.005, 0.02, 0.049, 0.05, 0.051, 0.12, 0.3])
    out = []
    for ft in frames:
        near = [n for n in notes if n["start_s"] - 0.1 <= ft <= n["start_s"] + n["duration_s"]]
        if mode == "dropout" and rng.random() < 0.3:
            f0 = None
        elif near and rng.random() < 0.8:
            p = near[0]["pitch"]
            r = rng.random()
            if boundary and r < 0.3:
                p += rng.choice([1.01, 0.99, -1.01, -0.99, 11.01, 12.99])
            elif r < 0.45:
                p += rng.choice([-12, 12, 24])  # octave jumps
            else:
                p += rng.uniform(-0.8, 0.8)
            f0 = _hz(p)
        elif rng.random() < 0.3:
            f0 = _hz(rng.uniform(30, 100))
        else:
            f0 = None
        conf = rng.choice([None, 1.0, 0.9, 0.5, 0.5, 0.49, 0.2, 0.0])
        out.append([ft, f0, conf])
    return {"schema": "usn.pitch-track/0", "frames": out}


def _noisy(model, track):
    """NOISE_RULE: True when the case sits within float noise of a decision boundary."""
    times = [f[0] for f in track["frames"]]
    tick_s = model["timing"]["beat_s"] or 0.05
    for v in model["voices"]:
        for ln in v["lines"]:
            for n in ln["notes"]:
                k = max(1, round(n["duration_s"] / tick_s))
                for i in range(k):
                    c = n["start_s"] + (i + 0.5) * n["duration_s"] / k
                    prior = [x for x in times if x <= c + 1e-9]
                    if prior and abs(c - prior[-1] - 0.05) < 1e-6:
                        return True
                    j = len(prior) - 1
                    if j >= 0 and track["frames"][j][1] is not None:
                        midi = 69 + 12 * math.log2(track["frames"][j][1] / 440.0)
                        d = midi - n["pitch"]
                        d -= 12 * round(d / 12)
                        if abs(abs(d) - 1.0) < 1e-6:
                            return True
    return False


def _case(seed):
    for sub in range(50):
        rng = random.Random(seed * 100 + sub)
        beat_s = rng.choice([BEAT, BEAT, 0.25, 0.0625, None])
        model = (
            _tie_song(rng) if seed % 5 == 0 else _model(rng, beat_s, rng.choice([1, 1, 2]), True)
        )
        track = _track(rng, model, boundary=seed % 3 == 0)
        if not _noisy(model, track):
            voice = rng.choice([None, None] + [v["id"] for v in model["voices"]])
            return model, track, voice
    raise AssertionError(f"seed {seed}: no case outside the float-noise rule ({NOISE_RULE})")


def _run_ref(song, perf, voice, rules="0"):
    argv = ["--rules", rules, "batch", "--song", str(song), "--perf", str(perf)] + (
        ["--voice", voice] if voice else []
    )
    buf, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
        code = ref.main(argv)
    return code, buf.getvalue()


def _run_rust(binary, song, perf, voice, rules="0"):
    argv = [binary, "--rules", rules, "batch", "--song", str(song), "--perf", str(perf)]
    p = subprocess.run(argv + (["--voice", voice] if voice else []), capture_output=True, text=True)
    return p.returncode, p.stdout


def _same(a, b, path="$"):
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        assert a == b and type(a) is type(b), f"{path}: {a!r} != {b!r}"
    elif isinstance(a, dict):
        assert isinstance(b, dict) and a.keys() == b.keys(), (
            f"{path}: keys {a.keys()} != {b.keys()}"
        )
        for k in a:
            _same(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list):
        assert isinstance(b, list) and len(a) == len(b), f"{path}: length differs"
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            _same(x, y, f"{path}[{i}]")
    elif isinstance(a, int | float) and isinstance(b, int | float):
        assert abs(a - b) <= 1e-6, f"{path}: {a!r} != {b!r}"
    else:
        assert a == b, f"{path}: {a!r} != {b!r}"


@pytest.mark.parametrize("rules", ["0", "1"])
def test_rust_scoring_matches_reference(rust_bin, tmp_path, rules):
    start = time.monotonic()
    stats = {"scorable": 0, "half_up_tie": 0}
    for seed in range(PAIRS):
        model, track, voice = _case(seed)
        song, perf = tmp_path / "song.json", tmp_path / "perf.json"
        song.write_text(json.dumps(model), encoding="utf-8")
        perf.write_text(json.dumps(track), encoding="utf-8")
        rc_ref, out_ref = _run_ref(song, perf, voice, rules)
        rc_rs, out_rs = _run_rust(rust_bin, song, perf, voice, rules)
        assert rc_ref == rc_rs == 0, f"seed {seed}: exit {rc_ref} (ref) vs {rc_rs} (rust)"
        try:
            a, b = json.loads(out_ref), json.loads(out_rs)
            _same(a, b)
        except AssertionError as e:
            raise AssertionError(f"seed {seed}: {e}") from None
        stats["scorable"] += a["scorable"]
        if (
            a["max_weight"]
            and (18000 * a["earned_weight"]) % (2 * a["max_weight"]) == a["max_weight"]
        ):
            stats["half_up_tie"] += 1
    assert time.monotonic() - start < BUDGET_S
    assert stats["scorable"] > PAIRS // 2, stats
    assert stats["half_up_tie"] > 0, stats


def _invalid_cases(rng):
    model, track, _ = _case(1)
    notes = model["voices"][0]["lines"][0]["notes"] or [{}]
    bad_tracks = {
        "schema": {**track, "schema": "usn.pitch-track/1"},
        "no-frames": {"schema": track["schema"]},
        "short-frame": {**track, "frames": [[0.0, 440.0]]},
        "negative-f0": {**track, "frames": [[0.0, -1.0, 1.0]]},
        "zero-f0": {**track, "frames": [[0.0, 0.0, 1.0]]},
        "conf-high": {**track, "frames": [[0.0, 440.0, 1.5]]},
        "conf-neg": {**track, "frames": [[0.0, 440.0, -0.1]]},
        "decreasing": {**track, "frames": [[1.0, 440.0, 1.0], [0.5, 440.0, 1.0]]},
        "string-time": {**track, "frames": [["0", 440.0, 1.0]]},
        "bool-f0": {**track, "frames": [[0.0, True, 1.0]]},
    }
    bad_models = {
        "schema": {**model, "schema": "usn.song-model/9"},
        "no-voices": {k: v for k, v in model.items() if k != "voices"},
    }
    if len(notes) > 1 or notes[0]:
        overlap = json.loads(json.dumps(model))
        n = overlap["voices"][0]["lines"][0]["notes"][0]
        overlap["voices"][0]["lines"][0]["notes"].append(dict(n))
        bad_models["overlap"] = overlap
    return model, track, bad_tracks, bad_models


@pytest.mark.parametrize("rules", ["0", "1"])
def test_invalid_inputs_rejected_alike(rust_bin, tmp_path, rules):
    model, track, bad_tracks, bad_models = _invalid_cases(random.Random(0))
    song, perf = tmp_path / "song.json", tmp_path / "perf.json"

    def check(label, voice=None):
        r, s = _run_ref(song, perf, voice, rules), _run_rust(rust_bin, song, perf, voice, rules)
        assert r == s == (1, ""), f"{label}: ref {r!r} vs rust {s!r}"

    song.write_text(json.dumps(model), encoding="utf-8")
    for label, bad in bad_tracks.items():
        perf.write_text(json.dumps(bad), encoding="utf-8")
        check(f"track {label}")
    perf.write_text(json.dumps(track), encoding="utf-8")
    check("unknown voice", "NOPE")
    for label, bad in bad_models.items():
        song.write_text(json.dumps(bad), encoding="utf-8")
        check(f"song {label}")
