# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust headless loop (crates/loop) singing one selected duet voice against usn.duetloop
(ML-C5, ML-C3, ML-C4, ADR-0015, DR-IF08, SR-H1.F2). Skips without cargo."""

import json
import shutil
import subprocess
import wave

import pytest

from usn import codec, duetloop, fixtures, scoring
from usn.paths import REPO_ROOT

CRATES = REPO_ROOT / "product" / "core" / "crates"

HEAD = "#TITLE:D\n#ARTIST:X\n#BPM:120\n#GAP:0\n#MP3:d.wav\n"
V1 = "P1\n: 0 4 0 ba\n: 4 4 2 ko\n- 8\n: 8 4 4 lu\n"
V2 = "P2\n: 0 4 12 mi\n: 4 4 9 ne\n- 8\n: 8 4 11 ra\n"
SONGS = {
    "duet": HEAD + V1 + V2 + "E\n",
    "solo": HEAD + ": 0 4 0 ba\n: 4 4 2 ko\n- 8\n: 8 4 4 lu\nE\n",
    "free": HEAD + V1 + "P2\nF 0 4 0 mi\nF 4 4 0 ne\nE\n",
}
REASON = {c: c for c in ("NO_SELECTION", "UNKNOWN_VOICE", "VOICE_WITHOUT_NOTES")}


def _build(target, name):
    p = subprocess.run(
        [
            "cargo",
            "build",
            "--locked",
            "--manifest-path",
            str(CRATES / name / "Cargo.toml"),
            "--target-dir",
            str(target),
        ],
        capture_output=True,
        text=True,
    )
    assert p.returncode == 0, p.stderr[-2000:]


@pytest.fixture(scope="module")
def bins(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-duetloop-target")
    _build(target, "loop")
    _build(target, "pitch")
    return str(target / "debug" / "usn-loop"), str(target / "debug" / "usn-pitch")


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    (tmp_path / "work").mkdir()
    lib = tmp_path / "library"
    for name, text in SONGS.items():
        d = lib / name
        d.mkdir(parents=True)
        (d / "song.txt").write_text(text, encoding="utf-8")
        with wave.open(str(d / "d.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 160)
    return tmp_path, lib


def model_of(name):
    return codec.parse(SONGS[name].encode()).model


def take(tmp, name, voice):
    """Synthetic take that sings only `voice` (as usn.duetloop A-5)."""
    m = model_of(name)
    chosen = next(v for v in m["voices"] if v["id"] == voice)
    out = tmp / f"takes-{name}-{voice}"
    out.mkdir(exist_ok=True)
    return fixtures.write_synth(out, "take", {**m, "voices": [chosen]}, "perfect", None)["wav"]


def run(bins, tmp, lib, song, voice=None, wav=None, player="p", abort=False):
    cmd = [
        bins[0],
        "--library",
        str(lib),
        "--song",
        song,
        "--highscores",
        str(tmp / "hs.json"),
        "--player",
        player,
        "--timestamp",
        "5",
    ]
    if voice is not None:
        cmd += ["--voice", voice]
    if wav:
        cmd += ["--take", str(wav)]
    if abort:
        cmd.append("--abort")
    p = subprocess.run(cmd, capture_output=True, text=True)
    rec = json.loads(p.stdout)
    assert p.returncode == (0 if rec["ok"] else 1), p.stderr
    return rec


def hs(tmp):
    p = tmp / "hs.json"
    return p.read_bytes() if p.exists() else None


def ref_score(bins, name, wav, voice):
    frames = json.loads(
        subprocess.run([bins[1], wav], capture_output=True, text=True, check=True).stdout
    )
    track = scoring.load_track(
        {
            "schema": scoring.PITCH_TRACK_SCHEMA,
            "frames": [[f["t_s"], f["f0_hz"], f["confidence"]] for f in frames["frames"]],
        }
    )
    return scoring.score(model_of(name), track, voice=voice)


@pytest.mark.parametrize("voice", ["P1", "P2"])
def test_voice_total_and_key_equal_reference(bins, env, voice):
    tmp, lib = env
    wav = take(tmp, "duet", voice)
    rec = run(bins, tmp, lib, "duet", voice, wav)
    ref = ref_score(bins, "duet", wav, voice)
    key = duetloop.song_key(SONGS["duet"].encode(), True, voice)
    assert rec["code"] == "OK" and rec["submit"] == "STORED"
    assert (rec["duet"], rec["voice"], rec["voices"]) == (True, voice, ["P1", "P2"])
    assert rec["score"]["total"] == ref["total"] >= 9000
    assert rec["song_hash"] == key
    entries = json.loads(hs(tmp))["entries"]
    assert [e["song_hash"] for e in entries] == [key] and entries[0]["score"] == ref["total"]


def test_voices_do_not_mix_and_wrong_voice_scores_lower(bins, env):
    tmp, lib = env
    r1 = run(bins, tmp, lib, "duet", "P1", take(tmp, "duet", "P1"), player="a")
    r2 = run(bins, tmp, lib, "duet", "P2", take(tmp, "duet", "P2"), player="a")
    assert r1["song_hash"] != r2["song_hash"]
    # both are rank 1 and personal best of their own group: nothing leaks across voices
    assert (r1["rank"], r2["rank"]) == (1, 1)
    assert (
        r1["personal_best"] == r1["score"]["total"] and r2["personal_best"] == r2["score"]["total"]
    )
    keys = sorted(e["song_hash"] for e in json.loads(hs(tmp))["entries"])
    assert keys == sorted([r1["song_hash"], r2["song_hash"]])
    # the P1 take sung against voice P2 is not a P2 result
    cross = run(bins, tmp, lib, "duet", "P2", take(tmp, "duet", "P1"), player="b")
    assert (
        cross["score"]["total"] == ref_score(bins, "duet", take(tmp, "duet", "P1"), "P2")["total"]
    )
    assert cross["score"]["total"] < r2["score"]["total"]
    assert cross["rank"] == 2 and cross["personal_best"] == cross["score"]["total"]


def test_solo_needs_no_voice_and_key_is_text_hash(bins, env):
    tmp, lib = env
    wav = take(tmp, "solo", "P1")
    a = run(bins, tmp, lib, "solo", None, wav)
    ref = duetloop.library_entry(SONGS["solo"].encode())
    assert a["ok"] and a["duet"] is False and a["voice"] == ref["voices"][0]
    assert a["song_hash"] == duetloop.song_key(SONGS["solo"].encode(), False, a["voice"])
    b = run(bins, tmp, lib, "solo", a["voice"], wav)
    assert b["submit"] == "DUPLICATE" and b["performance_id"] == a["performance_id"]


@pytest.mark.parametrize(
    "name, voice",
    [("duet", None), ("duet", "P3"), ("duet", "p1"), ("solo", "P2"), ("free", "P2")],
)
def test_refusals_equal_reference_and_leave_store_untouched(bins, env, name, voice):
    tmp, lib = env
    ok = run(bins, tmp, lib, "duet", "P1", take(tmp, "duet", "P1"), player="first")
    assert ok["ok"]
    before = hs(tmp)
    ref = duetloop.sing(
        SONGS[name].encode(), name, tmp / "ref.json", player="x", family="perfect", voice=voice
    )
    rec = run(bins, tmp, lib, name, voice, take(tmp, "duet", "P1"), player="second")
    assert not ref["played"] and not rec["ok"]
    assert rec["code"] == REASON[ref["reason"]]
    assert (rec["duet"], rec["voices"], rec["voice"]) == (ref["duet"], ref["voices"], ref["voice"])
    assert hs(tmp) == before and not (tmp / "ref.json").exists()


def test_refusal_does_not_create_store(bins, env):
    tmp, lib = env
    rec = run(bins, tmp, lib, "duet", None, take(tmp, "duet", "P1"))
    assert rec["code"] == "NO_SELECTION" and hs(tmp) is None


def test_malformed_voice_does_not_panic(bins, env):
    tmp, lib = env
    for voice in ("", "P1 ", "\u00e9", "P" * 5000):
        p = subprocess.run(
            [
                bins[0],
                "--library",
                str(lib),
                "--song",
                "duet",
                "--highscores",
                str(tmp / "h"),
                "--voice",
                voice,
            ],
            capture_output=True,
            text=True,
        )
        assert p.returncode == 1 and "panicked" not in p.stderr
