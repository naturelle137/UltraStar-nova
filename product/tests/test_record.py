# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DS-REC-I take recorded in the game (issue #758): `--usn-record-wav` writes the dry microphone
signal of a song as 48 kHz mono 16-bit WAV with the song time of its first sample, and `usn-dsreci
session --gui` registers it in the take manifest. Headless runs of the real app with a synthetic
performance as the microphone (replay mode); synthetic audio and syllables only.
"""

import json
import wave

import numpy as np
import pytest
from test_headless import MIC_SONG, godot, send, start
from test_songlist import quit_clean, wait_screen
from usn import dsreci, fixtures

R = 48_000


def read(path):
    with wave.open(str(path), "rb") as w:
        assert (w.getnchannels(), w.getframerate(), w.getsampwidth()) == (1, R, 2)
        return (
            np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32)
            / 32768
        )


def performance(tmp_path, family="perfect"):
    fixtures.write_audio_set(tmp_path)
    txt = tmp_path / "mic-song.txt"
    txt.write_text(MIC_SONG)
    model = fixtures.load_model(txt)
    wav = fixtures.write_synth(
        tmp_path, "take", model, family, None, timbre="pure", vibrato_cents=0.0
    )["wav"]
    return txt, wav


def test_the_game_writes_the_dry_microphone_signal_with_its_song_time(tmp_path):
    txt, wav = performance(tmp_path)
    out = tmp_path / "rec" / "take.wav"
    out.parent.mkdir()
    p, _ = start(
        tmp_path, f"--usn-song={txt}", f"--usn-mic={wav}", f"--usn-record-wav={out}"
    )
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    wait_screen(p, "result")
    quit_clean(p)
    side = json.loads((tmp_path / "rec" / "take.wav.json").read_text())
    assert (
        side["schema"] == "usn.record/1"
        and side["clean"] is True
        and side["issues"] == []
    )
    assert (side["rate"], side["channels"], side["song_start_s"]) == (R, 1, 0.0)
    got, src = read(out), read(wav)
    assert got.size == side["samples"] == src.size
    assert (
        np.abs(got - src).max() < 2 / 32768
    )  # the dry signal, no processing on the way


def test_the_take_does_not_depend_on_what_the_screen_shows(tmp_path):
    """A performance that scores nothing is recorded exactly like a perfect one."""
    txt, wav = performance(tmp_path, "silence")
    out = tmp_path / "take.wav"
    p, _ = start(
        tmp_path, f"--usn-song={txt}", f"--usn-mic={wav}", f"--usn-record-wav={out}"
    )
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    st = wait_screen(p, "result")
    quit_clean(p)
    assert st["score"]["points"] == 0
    assert read(out).size == read(wav).size


def test_no_flag_no_file(tmp_path):
    txt, wav = performance(tmp_path)
    p, _ = start(tmp_path, f"--usn-song={txt}", f"--usn-mic={wav}")
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    wait_screen(p, "result")
    quit_clean(p)
    assert not list(tmp_path.glob("**/*.wav.json"))


def gui_work(tmp_path, txt):
    """Work directory of a one-song DS-REC-I list over the synthetic song."""
    work, root = tmp_path / "work" / "ds-rec-i", tmp_path
    work.mkdir(parents=True)
    row = {
        "no": 1, "id": "1" * 64, "txt": txt.name, "audio": "sync-song.wav", "ho": False,
        "register": "mid", "language": "english", "duration_s": 6.0, "artist": "USN", "title": "Mic Song",
    }  # fmt: skip
    (work / "songs.json").write_text(json.dumps({"songs": [row]}))
    dsreci.record_consent(work, "S1")
    return work, root, row


def drive(tmp_path, wav):
    def play(txt, audio, out, duration_s):
        assert txt.name == "mic-song.txt" and audio.name == "sync-song.wav"
        return dsreci.play_in_game(
            txt, audio, out, tmp_path / "game-cfg", duration_s, str(wav), lead_s=0.0, godot=godot(),
            engine=["--headless"], extra=["--usn-audio=null"],
        )  # fmt: skip

    return play


def test_usn_dsreci_registers_a_take_sung_in_the_game(tmp_path):
    txt, wav = performance(tmp_path)
    work, root, row = gui_work(tmp_path, txt)
    ok, why = dsreci.record_one_gui(
        work, root, "S1", row, "normal", drive(tmp_path, wav)
    )
    assert ok, why
    (t,) = dsreci.load_takes(work)["takes"]
    assert (t["singer"], t["kind"], t["take"], t["source"], t["rate"]) == (
        "S1",
        "normal",
        1,
        "game",
        R,
    )
    assert t["song_start_s"] == 0.0 and t["file"] == "takes/S1/01-normal1.wav"
    assert read(work / t["file"]).size == read(wav).size
    assert not (work / "gui-tmp").exists()
    # the validator accepts what the game wrote (format, level, consent, hash)
    rep = dsreci.validate(work, root)
    assert not {p["code"] for p in rep["problems"]} & {
        "RC-REC-FORMAT", "RC-REC-CLIPPING", "RC-REC-SILENT", "RC-REC-CONSENT", "RC-REC-HASH", "RC-REC-BLEED"
    }, rep  # fmt: skip
    # a second take never overwrites the first
    ok, why = dsreci.record_one_gui(
        work, root, "S1", row, "normal", drive(tmp_path, wav)
    )
    assert ok and [x["take"] for x in dsreci.load_takes(work)["takes"]] == [1, 2]


def test_a_silent_microphone_take_is_rejected_and_not_registered(tmp_path):
    txt, _wav = performance(tmp_path)
    quiet = tmp_path / "quiet.wav"
    dsreci.write_wav(quiet, np.zeros(R * 6, np.float32))
    work, root, row = gui_work(tmp_path, txt)
    ok, why = dsreci.record_one_gui(
        work, root, "S1", row, "normal", drive(tmp_path, quiet)
    )
    assert not ok and "RC-REC-SILENT" in why
    assert dsreci.load_takes(work)["takes"] == []
    assert not list((work / "takes/S1").glob("*.wav"))  # rejected takes stay in verworfen/
    assert len(list((work / "takes/S1" / dsreci.REJECTED_DIR).glob("*.wav"))) == 1


def test_a_song_that_cannot_be_shown_fails_instead_of_hanging(tmp_path):
    txt, wav = performance(tmp_path)
    work, root, row = gui_work(tmp_path, txt)
    txt.write_text("not a song")
    with pytest.raises(dsreci.DsreciError):
        dsreci.record_one_gui(work, root, "S1", row, "normal", drive(tmp_path, wav))
    assert dsreci.load_takes(work)["takes"] == []
