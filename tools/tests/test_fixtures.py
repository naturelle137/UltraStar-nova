# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import array
import json
import wave

import pytest

from usn import fixtures as fx


def test_txt_same_seed_identical_other_seed_differs():
    a, b = fx.txt_fixtures(7), fx.txt_fixtures(7)
    assert {k: v[0] for k, v in a.items()} == {k: v[0] for k, v in b.items()}
    assert a["version-modern"][0] != fx.txt_fixtures(8)["version-modern"][0]


def test_every_variant_class_and_defect_has_fixture_and_oracle():
    f = fx.txt_fixtures()
    for vc in fx.VARIANT_CLASSES:
        assert f[vc][1]["class"] == "variant" and f[vc][1]["expect"]["model"]["voices"]
    for did in fx.DEFECTS:
        o = f[did][1]
        assert o["class"] == "defect" and o["expect"]["reasons"]
        assert o["expect"]["status"] in {"fatal", "warning"}
        assert all(r.startswith("RC-TXT-") for r in o["expect"]["reasons"])


def test_variants_have_their_defining_traits():
    f = {k: v[0] for k, v in fx.txt_fixtures().items()}
    assert f["encoding-utf8-bom"].startswith(b"\xef\xbb\xbf")
    assert b"\xf6" in f["encoding-legacy-8bit"] or b"\xe4" in f["encoding-legacy-8bit"]
    assert b"#VERSION" not in f["encoding-legacy-8bit"] and b"#MP3:" in f["header-legacy-mp3"]
    assert b"\r\n" in f["line-endings-crlf"]
    assert b"#BPM:127,5" in f["bpm-decimal-comma"]
    assert b"#RELATIVE:YES" in f["relative-mode"]
    assert b"\nP1\n" in f["duet"] and b"\nP2\n" in f["duet"]
    assert all(m in f["note-kinds"] for m in (b"\n* ", b"\nF ", b"\nR ", b"\nG "))
    assert all(t in f["timing-tags"] for t in (b"#START:", b"#END:", b"#VIDEOGAP:"))
    assert b"#MEDLEYSTARTBEAT:" in f["medley-preview"]
    with pytest.raises(UnicodeDecodeError):
        f["invalid-utf8"].decode("utf-8")
    assert f["empty-file"] == b"" and b"#BPM" not in f["missing-bpm"]


def test_defects_actually_differ_from_clean_baseline():
    f = fx.txt_fixtures()
    assert f["missing-end-marker"][0].rstrip().splitlines()[-1] != b"E"
    assert b": abc 4 5" in f["malformed-note"][0]
    assert b"#VERSION:9.9.0" in f["unsupported-version"][0]


def test_committed_txt_fixtures_match_generator():
    for fid, (data, oracle) in fx.txt_fixtures().items():
        d = fx.TXT_DIR / fid
        assert (d / "input.txt").read_bytes() == data, fid
        assert json.loads((d / "oracle.json").read_text()) == oracle, fid
    assert {p.name for p in fx.TXT_DIR.iterdir() if p.is_dir()} == set(fx.txt_fixtures())


def test_synthetic_text_only():
    for data, _ in fx.txt_fixtures().values():
        for ln in data.decode("utf-8", "ignore").splitlines():
            if ln.startswith(("#TITLE:", "#ARTIST:")):
                assert ln.startswith(("#TITLE:Synthetic Song ", "#ARTIST:USN Fixture Generator"))


def _read(path):
    with wave.open(str(path)) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 48000)
        a = array.array("h")
        a.frombytes(w.readframes(w.getnframes()))
    return a


def test_audio_deterministic(ds_fix_audio, tmp_path):
    _, hashes = ds_fix_audio
    assert fx.write_audio_set(tmp_path, fx.DEFAULT_SEED) == hashes
    assert fx.write_audio_set(tmp_path / "s2", 2)["sync-song"] != hashes["sync-song"]


def test_tone_has_expected_pitch(ds_fix_audio):
    out, _ = ds_fix_audio
    meta = json.loads((out / "version-modern.notes.json").read_text())
    pcm = _read(out / "version-modern.wav")
    n = max(meta["notes"], key=lambda x: x["end_s"] - x["start_s"])
    mid = int((n["start_s"] + n["end_s"]) / 2 * 48000)
    seg = pcm[mid : mid + 4800]  # 100 ms; count positive-going zero crossings
    # fundamental dominates zero crossings poorly with harmonics: compare via autocorrelation
    lag_lo, lag_hi = int(48000 / n["f0_hz"] * 0.9), int(48000 / n["f0_hz"] * 1.1)
    best = max(
        range(lag_lo, lag_hi), key=lambda L: sum(seg[i] * seg[i + L] for i in range(0, 2400))
    )
    assert abs(48000 / best - n["f0_hz"]) / n["f0_hz"] < 0.03


def test_sync_markers_recoverable_within_block(ds_fix_audio):
    out, _ = ds_fix_audio
    meta = json.loads((out / "sync-song.markers.json").read_text())
    pcm = _read(out / "sync-song.wav")
    found, i = [], 0
    while i < len(pcm):
        if abs(pcm[i]) > 0.5 * 32767:
            found.append(i)
            i += 4800  # skip rest of this click (100 ms)
        else:
            i += 1
    assert len(found) == len(meta["markers"])
    for got, m in zip(found, meta["markers"], strict=True):
        assert abs(got - m["sample"]) <= meta["block_samples"]
