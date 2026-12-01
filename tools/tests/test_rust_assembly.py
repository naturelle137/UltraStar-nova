# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core assembly (crates/assembly) vs the assembly suite and the reference (ML-C15, DR-M05).

Synthetic strand inputs only (no corpus, media or lyrics). OQ-14 stays open: the prototype
assumptions of `usn.assemble` are referenced by the suite, not decided here.
"""

import json
import random
import shutil
import subprocess

import pytest

from usn import asmconf
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "assembly"
PAIRS = 500
KINDS = ["normal", "normal", "golden", "freestyle", "rap", "rap-golden"]
WORDS = ["la", "Täg", "é", "ß", "x y", "~", "日本"]


@pytest.fixture(scope="module")
def rust_bin(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-assembly-target")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", str(CRATE / "Cargo.toml"),
         "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )  # fmt: skip
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-assembly")


def _run(binary, data):
    p = subprocess.run([binary], input=json.dumps(data), capture_output=True, text=True, timeout=5)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def _valid(rng):
    bpm = rng.choice([120, 240.0, 150, 90.5])
    beat = 15.0 / bpm
    gap = rng.choice([0, 0.5, 1.25])
    notes, syls = [], []
    for voice in rng.choice([["P1"], ["P1"], ["P1", "P2"]]):
        t = gap + beat * rng.randint(0, 3)
        for _ in range(rng.randint(1, 8)):
            dur = beat * rng.randint(1, 4)
            n = {"start_s": t, "duration_s": dur, "pitch": rng.randint(36, 84)}
            if rng.random() < 0.3:
                n["kind"] = rng.choice(KINDS)
            if rng.random() < 0.3:
                n["confidence"] = rng.choice([0, 0.25, 0.9, 1])
            s = {"start_s": t, "end_s": t + dur, "text": rng.choice(WORDS)}
            if rng.random() < 0.3:
                s["confidence"] = rng.choice([0.1, 0.5, 1])
            if voice != "P1" or rng.random() < 0.2:
                n["voice"] = s["voice"] = voice
            notes.append(n)
            syls.append(s)
            t += dur + beat * rng.choice([0, 0, 1, 2, 3, 6])
    data = {"schema": "usn.strands/0", "audio": rng.choice(["a.wav", "é.ogg"]),
            "beat_grid": {"bpm": bpm, "gap_s": gap}, "notes": notes, "syllables": syls}  # fmt: skip
    if rng.random() < 0.7:
        data["metadata"] = {"title": "T", "artist": "Ä", "year": rng.choice([2001, None])}
    return data


def _mutate(rng, data):
    k = rng.randrange(14)
    n, s = data["notes"], data["syllables"]
    if k == 0:
        data["schema"] = "x"
    elif k == 1:
        data["audio"] = rng.choice(["", None, 3])
    elif k == 2:
        data["beat_grid"] = rng.choice([None, {}, {"bpm": 0, "gap_s": 0}, {"bpm": 120}, []])
    elif k == 3:
        data[rng.choice(["notes", "syllables"])] = rng.choice([[], None, {}, [1], "x"])
    elif k == 4:
        n[rng.randrange(len(n))]["duration_s"] = rng.choice([0, -1, "x", None, True])
    elif k == 5:
        s[rng.randrange(len(s))]["end_s"] = s[0]["start_s"] - 1
    elif k == 6:
        rng.choice(n + s)["confidence"] = rng.choice([2, -0.1, "x", True])
    elif k == 7:
        n[rng.randrange(len(n))]["start_s"] += rng.choice([0.01, 0.07, 1.0])
    elif k == 8:
        n.append(dict(n[rng.randrange(len(n))]))
    elif k == 9:
        s.append(dict(s[rng.randrange(len(s))]))
    elif k == 10:
        data["extra"] = 1
    elif k == 11:
        data["metadata"] = rng.choice([{"bogus": 1}, [1], "x", {"year": 1.5}, {"title": 3}, 0])
    elif k == 12:
        rng.choice(n + s)["voice"] = rng.choice(["", None, 1, "P3"])
    else:
        n[rng.randrange(len(n))]["kind"] = rng.choice(["nope", None, 1])


def test_assembly_suite_passes(rust_bin):
    report = asmconf.run([rust_bin])
    assert report["ok"], report
    assert report["cases"]["spec"] > 0


def test_matches_reference_on_seeded_inputs(rust_bin):
    rng = random.Random(327)
    failed_ok = 0
    for seed in range(PAIRS):
        data = _valid(rng)
        if seed % 3:
            _mutate(rng, data)
        want = asmconf.reference(json.loads(json.dumps(data)))
        failed_ok += want["model"] is not None
        assert _run(rust_bin, data) == want, f"seed {seed}: {json.dumps(data)}"
    assert 50 < failed_ok < PAIRS - 50  # both outcomes are exercised


@pytest.mark.parametrize(
    "raw", [b"", b"{", b"[]", b"null", b"\xff\xfe", b'{"schema":"usn.strands/0"}']
)
def test_malformed_input_gives_a_verdict_not_a_panic(rust_bin, raw):
    p = subprocess.run([rust_bin], input=raw, capture_output=True, timeout=5)
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert out["model"] is None and out["txt"] is None and out["reasons"]
