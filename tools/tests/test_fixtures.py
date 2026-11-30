# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import array
import json
import math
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


# --- DS-SYN (WP-M1-07) ---------------------------------------------------------------------


def _zero_cross_hz(buf, t0, t1):
    a, b = int(t0 * fx.SAMPLE_RATE), int(t1 * fx.SAMPLE_RATE)
    seg = buf[a:b]
    ups = [i for i in range(1, len(seg)) if seg[i - 1] < 0 <= seg[i]]
    return (len(ups) - 1) * fx.SAMPLE_RATE / (ups[-1] - ups[0])


def _model(fid="version-modern"):
    from usn import codec

    return codec.parse(fx.txt_fixtures()[fid][0]).model


def _cents(f, ref):
    return 1200 * math.log2(f / ref)


def test_synth_perfect_known_answer():
    m = _model()
    buf, truth = fx.synth(m, "perfect", timbre="pure", vibrato_cents=0)
    notes = [n for v in m["voices"] for ln in v["lines"] for n in ln["notes"]]
    assert len(truth["notes"]) == len(notes) and all(t["sung"] for t in truth["notes"])
    for t, n in zip(truth["notes"], notes, strict=True):
        assert t["start_s"] == n["start_s"] and t["detune_cents"] == 0
        assert t["ref_f0_hz"] == pytest.approx(440 * 2 ** ((n["pitch"] - 69) / 12))
        f = _zero_cross_hz(buf, t["start_s"] + 0.03, t["end_s"] - 0.03)
        assert abs(_cents(f, t["ref_f0_hz"])) < 5


def test_synth_transpose_and_vibrato_truth():
    m = _model()
    buf, truth = fx.synth(m, "perfect", transpose=-12, timbre="pure", vibrato_cents=20)
    t = truth["notes"][0]
    pitch = m["voices"][0]["lines"][0]["notes"][0]["pitch"]
    assert t["f0_hz"] == pytest.approx(440 * 2 ** ((pitch - 12 - 69) / 12))
    assert truth["vibrato_cents"] == 20 and truth["vibrato_hz"] == 5.5


@pytest.mark.parametrize("level,count", [(30, None), (60, None), (100, None)])
def test_synth_detune_exact_share_and_nested(level, count):
    m = _model("note-kinds")
    pitched = sum(
        n["kind"] in fx.PITCHED_KINDS for v in m["voices"] for ln in v["lines"] for n in ln["notes"]
    )
    _, t = fx.synth(m, "detune", level)
    det = {n["index"] for n in t["notes"] if n["detune_cents"] == fx.DETUNE_CENTS}
    assert len(det) == int(math.floor(pitched * level / 100 + 0.5)) == t["detuned_notes"]
    assert all(n["pitched"] for n in t["notes"] if n["index"] in det)
    assert all(
        n["f0_hz"] == pytest.approx(n["ref_f0_hz"] * 2**0.25)
        for n in t["notes"]
        if n["index"] in det
    )
    if level == 100:
        assert len(det) == pitched
    _, t30 = fx.synth(m, "detune", 30)
    assert {n["index"] for n in t30["notes"] if n["detune_cents"]} <= det


def test_synth_detune_measured_on_audio():
    m = _model()
    buf, t = fx.synth(m, "detune", 100, timbre="pure", vibrato_cents=0)
    n = t["notes"][0]
    f = _zero_cross_hz(buf, n["start_s"] + 0.03, n["end_s"] - 0.03)
    assert _cents(f, n["ref_f0_hz"]) == pytest.approx(300, abs=5)


@pytest.mark.parametrize("beats", [1, 2, 4])
def test_synth_shift_exact(beats):
    m = _model()
    _, t = fx.synth(m, "shift", beats)
    for n in t["notes"]:
        assert n["start_s"] - n["ref_start_s"] == pytest.approx(beats * m["timing"]["beat_s"])
        assert n["end_s"] - n["start_s"] == pytest.approx(n["ref_end_s"] - n["ref_start_s"])
        assert n["detune_cents"] == 0 and n["shift_beats"] == beats


def test_synth_silence_and_unpitched():
    m = _model("note-kinds")
    buf, t = fx.synth(m, "silence")
    assert not any(buf) and not any(n["sung"] for n in t["notes"])
    buf, t = fx.synth(m, "perfect")
    unsung = {n["kind"] for n in t["notes"] if not n["sung"]}
    assert any(buf) and unsung == {"freestyle", "rap", "rap-golden"}


def _tr(m, s):
    return fx.synth(m, "detune", 60, seed=s)[1]["notes"]


def test_synth_deterministic_per_seed():
    m = _model("note-kinds")
    a, ta = fx.synth(m, "detune", 60, seed=3)
    b, tb = fx.synth(m, "detune", 60, seed=3)
    assert a == b and ta == tb
    sets = {tuple(n["index"] for n in _tr(m, s) if n["detune_cents"]) for s in range(8)}
    assert len(sets) > 1


def test_synth_rejects_bad_levels():
    m = _model()
    bad = [("detune", None), ("detune", 101), ("shift", None), ("perfect", 1), ("silence", 5)]
    for fam, lvl in bad:
        with pytest.raises(ValueError):
            fx.synth(m, fam, lvl)


def test_synth_cli_writes_only_under_work_dir(tmp_path, monkeypatch, capsys):
    song = tmp_path / "s.txt"
    song.write_bytes(fx.txt_fixtures()["version-modern"][0])
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    assert fx.main(["synth", "--song", str(song), "--family", "shift", "--level", "2"]) == 0
    res = json.loads(capsys.readouterr().out)
    wav, truth = work / "synth" / "s.shift-2.wav", work / "synth" / "s.shift-2.truth.json"
    assert res["ok"] and wav.is_file() and json.loads(truth.read_text())["level"] == 2
    assert "text" not in json.dumps(json.loads(truth.read_text())["notes"][0])
    monkeypatch.delenv("USN_WORK_DIR")
    assert fx.main(["synth", "--song", str(song), "--family", "perfect"]) == 2
