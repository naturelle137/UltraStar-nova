# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-refscreen: synthetic known-positive, negative and ambiguous references (SP-C3)."""

import hashlib
import json
import shutil
import subprocess

import numpy as np
import pytest

from usn import refscreen

RATE = 16000
CFG, CFG_SHA = refscreen.load_config("v1")


def song_times(seed=1, n=80, dur=120.0):
    """Irregular note onsets (seeded) in seconds; no periodicity, so offsets are unambiguous."""
    rng = np.random.default_rng(seed)
    t = np.sort(rng.uniform(3.0, dur - 3.0, n))
    return t[np.diff(t, prepend=-1) > 0.25]


def render(times, dur=120.0, seed=2):
    """Noise floor plus a decaying tone burst at each onset."""
    rng = np.random.default_rng(seed)
    x = rng.normal(0, 0.004, int(dur * RATE))
    b = np.arange(int(0.15 * RATE)) / RATE
    burst = 0.5 * np.sin(2 * np.pi * 440 * b) * np.exp(-b * 25)
    for t in times:
        i = int(t * RATE)
        x[i : i + len(burst)] += burst[: len(x) - i]
    return x.astype(np.float32)


@pytest.fixture(scope="module")
def truth():
    return song_times()


@pytest.fixture(scope="module")
def audio(truth):
    return render(truth)


def test_config_frozen():
    path = refscreen.CONFIG_DIR / "refscreen-v1.toml"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == CFG_SHA
    assert CFG_SHA == "75cedb30604a09b7490b5704f1c442597fb3fec807bd14b172410ee816ab83f0"


def test_negative_correct_reference_is_ok(truth, audio):
    r = refscreen.evaluate(list(truth), audio, RATE, CFG)
    assert r["verdict"] == "ok" and r["reasons"] == []


def test_negative_small_gap_jitter_is_ok(truth, audio):
    r = refscreen.evaluate(list(truth + 0.04), audio, RATE, CFG)
    assert r["verdict"] == "ok"


@pytest.mark.parametrize("shift", [-4.0, -0.6, 0.6, 2.5, 8.0])
def test_positive_wrong_gap_is_flagged(truth, audio, shift):
    r = refscreen.evaluate(list(truth + shift), audio, RATE, CFG)
    assert r["verdict"] == "flagged" and r["reasons"] == ["RC-REF-GAP"]
    assert r["alt_offset_s"] == pytest.approx(-shift, abs=0.03)


@pytest.mark.parametrize("scale", [2.0, 0.5, 1.0 / 0.9, 1.03, 0.97])
def test_positive_wrong_bpm_is_flagged(truth, audio, scale):
    r = refscreen.evaluate(list(truth * scale), audio, RATE, CFG)
    assert r["verdict"] == "flagged" and r["reasons"] == ["RC-REF-BPM"]


def test_ambiguous_unrelated_audio_is_unknown(truth):
    other = render(song_times(seed=9), seed=5)
    r = refscreen.evaluate(list(truth), other, RATE, CFG)
    assert r["verdict"] == "unknown"


def test_ambiguous_silence_noise_and_short_input_are_unknown(truth):
    quiet = np.zeros(120 * RATE, dtype=np.float32)
    assert refscreen.evaluate(list(truth), quiet, RATE, CFG)["verdict"] == "unknown"
    noise = np.random.default_rng(3).normal(0, 0.1, 120 * RATE).astype(np.float32)
    assert refscreen.evaluate(list(truth), noise, RATE, CFG)["verdict"] == "unknown"
    few = refscreen.evaluate(list(truth[:5]), render(truth), RATE, CFG)
    assert few["verdict"] == "unknown" and few["reasons"] == ["RC-REF-NOTES-FEW"]


def test_ambiguous_periodic_pulse_is_never_ok_or_flagged_silently():
    """A strict metronome supports every beat shift equally: no resolvable GAP."""
    t = np.arange(4.0, 116.0, 0.5)
    r = refscreen.evaluate(list(t + 0.25), render(t), RATE, CFG)
    assert r["verdict"] != "ok"


def test_read_mono_rejects_garbage(tmp_path):
    p = tmp_path / "a.mp3"
    p.write_bytes(b"ID3\x00" * 100)
    assert refscreen.read_mono(p) is None


def test_read_mono_ffmpeg_missing_or_failing(tmp_path, monkeypatch, truth, audio):
    p = tmp_path / "a.mp3"
    p.write_bytes(b"x")
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert refscreen.read_mono(p) is None

    def boom(*a, **k):
        raise subprocess.TimeoutExpired("ffmpeg", 1)

    monkeypatch.setattr(refscreen.subprocess, "run", boom)
    assert refscreen._decode_ffmpeg(p) is None


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
@pytest.mark.parametrize("ext", ["mp3", "flac", "m4a"])
def test_compressed_audio_is_screened(tmp_path, truth, audio, ext):
    wav = tmp_path / "a.wav"
    _write_wav(wav, audio)
    out = tmp_path / f"a.{ext}"
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), str(out)], check=True)
    x, rate = refscreen.read_mono(out)
    assert rate == refscreen.DECODE_RATE
    assert refscreen.evaluate(list(truth), x, rate, CFG)["verdict"] == "ok"
    r = refscreen.evaluate(list(truth + 3.0), x, rate, CFG)
    assert r["verdict"] == "flagged" and r["reasons"] == ["RC-REF-GAP"]
    assert sorted(tmp_path.iterdir()) == sorted([wav, out])  # nothing else written


def _write_wav(path, x):
    import wave

    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def _song_txt(times, bpm=120.0, gap_ms=0):
    """Classic .txt whose notes start at `times` (s) for the given BPM/GAP; no lyrics of value."""
    beat = 15.0 / bpm
    lines = [f"#TITLE:t\n#ARTIST:a\n#MP3:a.wav\n#BPM:{bpm}\n#GAP:{gap_ms}\n"]
    for t in times:
        lines.append(f": {round(t / beat)} 1 0 la\n")
    lines.append("E\n")
    return "".join(lines).encode()


def test_run_end_to_end_and_exclusion(monkeypatch, tmp_path, truth, audio):
    from usn import corpus, screen

    root = tmp_path / "corpus"
    for name, shift in (("good", 0.0), ("late", 3.0)):
        d = root / name
        d.mkdir(parents=True)
        # quantise onsets to the file grid first, so the audio matches the declared times exactly
        beat = 15.0 / 120.0
        q = np.round(truth / beat) * beat
        _write_wav(d / "a.wav", render(q))
        (d / "song.txt").write_bytes(_song_txt(q + shift))
    work = tmp_path / "work"
    (work / "manifests").mkdir(parents=True)
    (work / "manifests" / "corpus.jsonl").write_text(
        corpus.manifest_lines(corpus.build_manifest(root))
    )
    monkeypatch.setenv("USN_CORPUS_DIR", str(root))
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    monkeypatch.setattr(corpus, "SPLIT_DIR", tmp_path / "splits")
    assert refscreen.main(["--version", "v1"]) == 0
    assert refscreen.main(["--version", "v1"]) == 1  # frozen
    doc = json.loads((tmp_path / "splits" / "refscreen-v1.json").read_text())
    verdicts = sorted(s["verdict"] for s in doc["songs"].values())
    assert verdicts == ["flagged", "ok"] and doc["counts"] == {"flagged": 1, "ok": 1}
    assert str(tmp_path) not in json.dumps(doc) and "song.txt" not in json.dumps(doc)
    recs = corpus.build_manifest(root)
    res = screen.screen(recs, screen.corpus_parser(root), screen.load_config("v1")[0], doc["songs"])
    ok_id = next(i for i, s in doc["songs"].items() if s["verdict"] == "ok")
    assert (
        res["excluded"].get(ok_id, []) == [] or "RC-SCR-REF-FLAGGED" not in res["excluded"][ok_id]
    )
    flagged = next(i for i, s in doc["songs"].items() if s["verdict"] == "flagged")
    assert "RC-SCR-REF-FLAGGED" in res["excluded"][flagged]
    assert refscreen.not_ok_ids(tmp_path / "splits" / "refscreen-v1.json") == {flagged}
