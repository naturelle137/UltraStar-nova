# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core timeline (product/core/crates/timeline) vs a brute-force oracle (DR-SUB04, ML-C1).

Songs are the seeded synthetic usn.fixtures songs; the oracle below re-derives every field from
the crate's documented contract by scanning all notes (no shared code with the crate).
"""

import json
import math
import random
import shutil
import subprocess

import pytest

from usn import fixtures as fx
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "timeline"
KINDS = ("normal", "golden", "freestyle", "rap", "rap-golden")
WINDOW = 4.0


@pytest.fixture(scope="module")
def timeline(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-timeline-target")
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
    exe = str(target / "debug" / "usn-timeline")

    def call(model, voice, t, window=WINDOW):
        req = {"model": model, "voice": voice, "time_s": t, "window_s": window}
        run = subprocess.run([exe], input=json.dumps(req), capture_output=True, text=True)
        assert run.returncode == 0, run.stderr
        return json.loads(run.stdout)

    def raw(text):
        return subprocess.run([exe], input=text, capture_output=True, text=True)

    call.raw = raw
    return call


def model_of(song, auto=False):
    """Song-model v0 dict (seconds primary) from a fixture song; `auto` drops the beat grid."""
    voices = []
    for vi, voice in enumerate(song.voices):
        lines = []
        for line in voice:
            notes = [
                {
                    "start_s": song.beat_time(n.start),
                    "duration_s": n.duration * song.sec_per_beat,
                    "start_beat": None if auto else n.start,
                    "duration_beat": None if auto else n.duration,
                    "pitch": 60 + n.pitch + (0.4 if auto else 0),
                    "kind": n.kind,
                    "text": n.text,
                    "confidence": 0.9 if auto else None,
                }
                for n in line
            ]
            lines.append({"notes": notes})
        voices.append({"id": f"P{vi + 1}", "lines": lines})
    timing = {"bpm": None if auto else song.bpm, "beat_s": None if auto else song.sec_per_beat}
    timing.update(gap_s=song.gap_ms / 1000, end_s=None)
    return {"schema": "usn.song-model/0", "timing": timing, "voices": voices}


def oracle(model, voice, t, window):
    notes = [
        (li, k, n)
        for li, ln in enumerate(model["voices"][voice]["lines"])
        for k, n in enumerate(ln["notes"])
    ]
    end = lambda n: n["start_s"] + n["duration_s"]  # noqa: E731
    spans = []
    for li, ln in enumerate(model["voices"][voice]["lines"]):
        if ln["notes"]:
            spans.append(
                (li, min(n["start_s"] for n in ln["notes"]), max(end(n) for n in ln["notes"]))
            )
    cur = next((s for s in spans if s[1] <= t < s[2]), None)
    nxt = next((s for s in spans if s[1] > t), None)
    syl = next(((li, k, n) for li, k, n in notes if n["start_s"] <= t < end(n)), None)
    last = max((end(n) for _, _, n in notes), default=-math.inf)
    end_s = model["timing"]["end_s"]
    visible = [
        {
            "line": li,
            "index": k,
            "x": (n["start_s"] - t) / window,
            "width": n["duration_s"] / window,
            "pitch": n["pitch"],
            "row": math.floor(abs(n["pitch"]) + 0.5) * (1 if n["pitch"] >= 0 else -1) - 60,
            "kind": n["kind"],
            "text": n["text"],
            "active": syl is not None and (li, k) == syl[:2],
        }
        for li, k, n in notes
        if end(n) > t and n["start_s"] < t + window
    ]
    return {
        "line": cur and cur[0],
        "next": nxt and nxt[0],
        "progress": cur and (t - cur[1]) / (cur[2] - cur[1]),
        "syl": syl and syl[:2],
        "fraction": syl and (t - syl[2]["start_s"]) / syl[2]["duration_s"],
        "notes": visible,
        "end": t >= (last if end_s is None else end_s),
    }


def approx(a, b):
    return a == b if a is None or b is None else math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def check(out, exp, model, voice):
    lines = model["voices"][voice]["lines"]
    assert out["voice"] == voice
    assert (out["line"] and out["line"]["index"]) == exp["line"] and (out["line"] is None) == (
        exp["line"] is None
    )
    assert (out["next_line"] or {}).get("index") == exp["next"]
    if out["line"]:
        assert out["line"]["text"] == "".join(
            n["text"] for n in lines[out["line"]["index"]]["notes"]
        )
    assert approx(out["line_progress"], exp["progress"])
    assert (out["syllable"] and (out["syllable"]["line"], out["syllable"]["index"])) == exp["syl"]
    assert approx(out["sung_fraction"], exp["fraction"])
    assert out["song_end"] == exp["end"]
    assert len(out["notes"]) == len(exp["notes"])
    for got, want in zip(out["notes"], exp["notes"], strict=True):
        for key in ("line", "index", "row", "kind", "text", "active"):
            assert got[key] == want[key], key
        for key in ("x", "width", "pitch"):
            assert approx(got[key], want[key]), key


def sweep(model, voice, t_lo, t_hi, steps, rng):
    ts = [t_lo + (t_hi - t_lo) * i / steps for i in range(steps + 1)]
    note_times = [
        n["start_s"] + f * n["duration_s"]
        for ln in model["voices"][voice]["lines"]
        for n in ln["notes"]
        for f in (0, 1)
    ]
    return sorted(ts + note_times + [rng.uniform(t_lo, t_hi) for _ in range(5)])


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("auto", [False, True])
def test_matches_oracle_over_synthetic_songs(timeline, seed, auto):
    rng = random.Random(seed)
    song = fx.make_song(fx._rng(seed, "timeline"), voices=2, lines=3, kinds=KINDS)
    model = model_of(song, auto)
    for voice in (0, 1):
        ends = max(song.beat_time(n.start + n.duration) for ln in song.voices[voice] for n in ln)
        previous_fraction = None
        for t in sweep(model, voice, -3.0, ends + 3.0, 40, rng):
            out = timeline(model, voice, t)
            check(out, oracle(model, voice, t, WINDOW), model, voice)
            assert out["sung_fraction"] is None or 0.0 <= out["sung_fraction"] <= 1.0
            if (
                out["sung_fraction"] is not None
                and previous_fraction
                and previous_fraction[0] == out["syllable"]
            ):
                assert out["sung_fraction"] >= previous_fraction[1]
            previous_fraction = (out["syllable"], out["sung_fraction"]) if out["syllable"] else None


def test_voice_by_id_and_seek_back_equals_fresh_call(timeline):
    model = model_of(fx.make_song(fx._rng(5, "timeline"), voices=2, kinds=KINDS))
    first = timeline(model, "P2", 3.1)
    assert first["voice"] == 1 and first == timeline(model, 1, 3.1)
    timeline(model, 1, 9.0)  # play on, then seek back
    assert timeline(model, "P2", 3.1) == first


def test_edges_before_gap_after_negative(timeline):
    model = model_of(fx.make_song(fx._rng(7, "timeline"), lines=2, kinds=KINDS))
    lines = model["voices"][0]["lines"]
    first, last = lines[0]["notes"][0]["start_s"], lines[-1]["notes"][-1]
    gap = (
        lines[0]["notes"][-1]["start_s"]
        + lines[0]["notes"][-1]["duration_s"]
        + lines[1]["notes"][0]["start_s"]
    ) / 2
    before = timeline(model, 0, first - 1.0)
    assert before["line"] is None and before["next_line"]["index"] == 0 and not before["song_end"]
    in_gap = timeline(model, 0, gap)
    assert (
        in_gap["line"] is None and in_gap["syllable"] is None and in_gap["next_line"]["index"] == 1
    )
    after = timeline(model, 0, last["start_s"] + last["duration_s"] + 1.0)
    assert (
        after["song_end"]
        and after["notes"] == []
        and after["line"] is None
        and after["next_line"] is None
    )
    neg = timeline(model, 0, -100.0)
    assert neg["line"] is None and neg["notes"] == [] and not neg["song_end"]


def test_end_s_defines_song_end(timeline):
    model = model_of(fx.make_song(fx._rng(8, "timeline")))
    model["timing"]["end_s"] = 0.5
    assert timeline(model, 0, 0.5)["song_end"] and not timeline(model, 0, 0.4)["song_end"]


def test_malformed_input_is_rejected_without_panic(timeline):
    model = model_of(fx.make_song(fx._rng(9, "timeline")))
    bad = [
        "",
        "{",
        "[]",
        json.dumps({"model": model, "voice": 5, "time_s": 0, "window_s": 1}),
        json.dumps({"model": model, "voice": "nope", "time_s": 0, "window_s": 1}),
        json.dumps({"model": model, "time_s": 0, "window_s": 0}),
        json.dumps({"model": model, "time_s": "x", "window_s": 1}),
        json.dumps(
            {"model": {"voices": [{"lines": [{"notes": [{}]}]}]}, "time_s": 0, "window_s": 1}
        ),
        '{"model":{"voices":[]},"time_s":1e999,"window_s":1}',
        "[" * 100_000,
    ]
    for text in bad:
        run = timeline.raw(text)
        assert run.returncode == 2 and run.stdout == "" and "panicked" not in run.stderr, text[:60]
