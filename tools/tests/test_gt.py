# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-gt: known-answer tests on hand-computed fixtures, DS-FIX round trip, work-dir rule."""

import json
import shutil
import subprocess
import wave

import pytest

from usn import codec, fixtures, gt, paths

# BPM 120 -> beat = 15/120 = 0.125 s; GAP 1000 ms. Hand-computed:
#   ": 8 4 0 la"  onset 1 + 8*0.125 = 2.0, offset 1 + 12*0.125 = 2.5, MIDI 60, f0 261.6255653 Hz
#   ": 16 2 9 ti" onset 3.0, offset 3.25, MIDI 69, f0 440 Hz
#   "F 20 2 3 ah" freestyle onset 3.5, offset 3.75, no f0
#   "- 14" splits the lines; P2: ": 0 1 -3 oh" onset 1.0, offset 1.125, MIDI 57, f0 220 Hz
KAT = (
    b"#VERSION:1.0.0\n#TITLE:t\n#ARTIST:a\n#AUDIO:x.wav\n#BPM:120\n#GAP:1000\n"
    b"P1\n: 8 4 0 la\n- 14\n: 16 2 9 ti\nF 20 2 3 ah\nP2\n: 0 1 -3 oh\nE\n"
)


def ann_of(data=KAT):
    res = codec.parse(data)
    assert res.model is not None
    return gt.derive(res.model)


def test_known_answers():
    a = ann_of()
    n = a["notes"]
    assert [(x["voice"], x["line"], x["syllable"]) for x in n] == [
        (0, 0, "la"),
        (0, 1, "ti"),
        (0, 1, "ah"),
        (1, 0, "oh"),
    ]
    assert (n[0]["onset_s"], n[0]["offset_s"], n[0]["pitch"]) == (2.0, 2.5, 60)
    assert n[0]["f0_hz"] == pytest.approx(261.6255653, abs=1e-6)
    assert (n[1]["onset_s"], n[1]["offset_s"], n[1]["pitch"], n[1]["f0_hz"]) == (3.0, 3.25, 69, 440)
    assert (n[2]["onset_s"], n[2]["offset_s"], n[2]["f0_hz"]) == (3.5, 3.75, None)
    assert (n[3]["onset_s"], n[3]["offset_s"], n[3]["pitch"], n[3]["f0_hz"]) == (
        1.0,
        1.125,
        57,
        220,
    )
    assert a["notes_end_s"] == 3.75


def test_f0_track_known_frames():
    t = ann_of()["f0_track"]
    assert t["hop_s"] == 0.01 and t["frames"] == 376  # ceil(3.75 / 0.01) + 1
    p1, p2 = (v["f0_hz"] for v in t["voices"])
    assert p1[199] == 0.0 and p1[200] == pytest.approx(261.6255653, abs=1e-6)  # 2.00 s on
    assert p1[249] > 0 and p1[250] == 0.0  # 2.50 s off (offset exclusive)
    assert p1[300] == 440 and p1[324] == 440 and p1[325] == 0.0
    assert p1[350] == 0.0  # freestyle is unvoiced
    assert p2[99] == 0.0 and p2[100] == 220 and p2[112] == 220 and p2[113] == 0.0


def test_duration_mismatch_flagged(tmp_path):
    (tmp_path / "s.txt").write_bytes(KAT)

    def wav(seconds):
        with wave.open(str(tmp_path / "x.wav"), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000)
            w.writeframes(bytes(2 * int(8000 * seconds)))

    wav(4.0)
    assert gt.derive_file(tmp_path / "s.txt")["flags"] == []
    wav(3.4)  # notes end 3.75 > 3.4 + 0.25
    assert gt.derive_file(tmp_path / "s.txt")["flags"] == ["RC-GT-DURATION-MISMATCH"]
    wav(3.5)  # edge: 3.75 == 3.5 + 0.25 is still accepted
    assert gt.derive_file(tmp_path / "s.txt")["flags"] == []
    (tmp_path / "x.wav").unlink()
    assert gt.derive_file(tmp_path / "s.txt")["flags"] == ["RC-GT-AUDIO-MISSING"]
    (tmp_path / "x.wav").write_bytes(b"not a wav")
    assert gt.derive_file(tmp_path / "s.txt")["flags"] == ["RC-GT-DURATION-UNKNOWN"]


@pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg required"
)
@pytest.mark.parametrize("ext", ["mp3", "flac", "m4a"])
def test_compressed_audio_duration_checked(tmp_path, ext):
    (tmp_path / "s.txt").write_bytes(KAT.replace(b"x.wav", f"x.{ext}".encode()))

    def audio(seconds):
        src = ["-f", "lavfi", "-i", f"sine=d={seconds}"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", *src, tmp_path / f"x.{ext}"], check=True)

    audio(4)
    a = gt.derive_file(tmp_path / "s.txt")
    assert a["flags"] == [] and 3.9 < a["audio"]["duration_s"] < 4.2
    audio(3)  # notes end 3.75 > 3 + 0.25 (+ codec padding)
    assert gt.derive_file(tmp_path / "s.txt")["flags"] == ["RC-GT-DURATION-MISMATCH"]


def test_audio_outside_folder_not_paired(tmp_path):
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "s.txt").write_bytes(KAT.replace(b"x.wav", b"../x.wav"))
    (tmp_path / "x.wav").write_bytes(b"")
    assert gt.derive_file(tmp_path / "d" / "s.txt")["flags"] == ["RC-GT-AUDIO-MISSING"]


def test_fatal_parse_rejected(tmp_path):
    (tmp_path / "s.txt").write_bytes(b"")
    with pytest.raises(gt.GtError, match="RC-TXT-FILE-EMPTY"):
        gt.derive_file(tmp_path / "s.txt")


@pytest.mark.parametrize("fid", sorted(fixtures.txt_fixtures()))
def test_round_trip_lossless_on_ds_fix(fid):
    data, _ = fixtures.txt_fixtures()[fid]
    res = codec.parse(data)
    if res.model is None:
        with pytest.raises(gt.GtError):
            gt.roundtrip(data)
        return
    assert gt.roundtrip(data) == {"model_equal": True, "txt_stable": True, "reparse_equal": True}


def test_work_dir_only(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    env = {"USN_WORK_DIR": str(work)}
    out = gt.write_annotation(ann_of(), "song1", env)
    assert out == (work / "annotations" / "song1.json").resolve()
    assert json.loads(out.read_text())["schema"] == gt.SCHEMA
    for bad in ("../x", "a/b", "", ".hidden"):
        with pytest.raises(gt.GtError):
            gt.write_annotation(ann_of(), bad, env)
    assert not (work.parent / "x.json").exists()
    with pytest.raises(paths.PathError, match="USN_WORK_DIR"):
        gt.write_annotation(ann_of(), "s", {})
    with pytest.raises(paths.PathError, match="repository"):
        gt.write_annotation(ann_of(), "s", {"USN_WORK_DIR": str(paths.REPO_ROOT / "w")})
    assert not (paths.REPO_ROOT / "w").exists()


def test_cli_derive_and_roundtrip(tmp_path, monkeypatch, capsys):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    txt = tmp_path / "s.txt"
    txt.write_bytes(KAT)
    assert gt.main(["roundtrip", str(txt)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert gt.main(["derive", str(txt), "--name", "k"]) == 1  # audio missing is flagged
    out = json.loads(capsys.readouterr().out)
    assert out["flags"] == ["RC-GT-AUDIO-MISSING"]
    assert (work / "annotations" / "k.json").is_file()
    monkeypatch.delenv("USN_WORK_DIR")
    assert gt.main(["derive", str(txt)]) == 2
