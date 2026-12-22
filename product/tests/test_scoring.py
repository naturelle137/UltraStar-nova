# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Product score = reference scoring (DR-N23, DR-IF08): headless runs of the real app with a
DS-SYN performance as the microphone; the `--usn-pitch-log` of each run plus the song model is
scored offline by the reference (`usn.scoring`) and must give the product result. Synthetic
audio and syllables only.
"""

import json

import pytest
from usn import fixtures, scoring

from test_headless import MIC_SONG, send, start
from test_songlist import quit_clean, wait_screen

DUET_SONG = (
    "#VERSION:1.0.0\n#TITLE:Duet\n#ARTIST:USN\n#AUDIO:sync-song.wav\n#BPM:240\n#GAP:0\n"
    "P1\n: 0 8 0 la\n: 8 8 4 la\n- 16\n: 16 8 7 la\n"
    "P2\n: 0 8 5 du\n* 8 8 9 du\n- 16\n: 16 8 2 du\nF 24 4 0 du\nE\n"
)


def sing(tmp_path, txt, wav, *flags, voice=None):
    """Sing `txt` with `wav` as the microphone; (product score, pitch log)."""
    pitch_log = tmp_path / "pitch.json"
    p, _ = start(tmp_path, f"--usn-song={txt}", f"--usn-mic={wav}", f"--usn-pitch-log={pitch_log}", *flags)
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    if voice:
        wait_screen(p, "voice")
        assert send(p, cmd="voice", voice=voice)["ok"]
    score = wait_screen(p, "result")["score"]
    quit_clean(p)
    return score, json.loads(pitch_log.read_text())


def reference(txt, log, voice=None):
    """The reference score of the logged frames, reduced to the fields the product reports."""
    frames = [[f["t_s"], f["f0_hz"], f["confidence"]] for f in log["frames"]]
    track = scoring.load_track({"schema": scoring.PITCH_TRACK_SCHEMA, "frames": frames})
    r = scoring.score(fixtures.load_model(txt), track, voice, rules="1")
    streak = best = 0
    for n in r["notes"]:
        scored = n["status"] == "scored" and n["ticks"] > 0 and n["hits"] * 2 >= n["ticks"]
        streak = streak + 1 if scored else 0
        best = max(best, streak)
    return {
        "best_line": max((int(100 * l["ratio"] + 0.5) for l in r["lines"]), default=0),
        "streak": best,
        "rules": r["rules"]["id"],
        "rule": r["rules"]["version"],
        "difficulty": "normal",
        "mode": r.get("mode", "notes"),
        "points": r["total"],
        "note_points": r["note_points"],
        "line_bonus": r["line_bonus"],
        "pitch_percent": int(100 * r["earned_weight"] / r["max_weight"] + 0.5),
        "notes": sum(n["status"] != "unscored" for n in r["notes"]),
    }


def performance(tmp_path, txt, family, level=None, voice=0):
    """DS-SYN take of one voice of `txt`."""
    fixtures.write_audio_set(tmp_path)
    model = fixtures.load_model(txt)
    model = {**model, "voices": [model["voices"][voice]]}
    return fixtures.write_synth(tmp_path, "take", model, family, level, timbre="pure", vibrato_cents=0.0)["wav"]


@pytest.mark.parametrize(
    ("family", "level", "latency_ms"),
    [("perfect", None, 0), ("detune", 50, 0), ("silence", None, 0), ("perfect", None, 180)],
)
def test_product_score_equals_the_reference_on_the_logged_frames(tmp_path, family, level, latency_ms):
    txt = tmp_path / "mic-song.txt"
    txt.write_text(MIC_SONG)
    wav = performance(tmp_path, txt, family, level)
    flags = [f"--usn-mic-latency-ms={latency_ms}"] if latency_ms else []
    got, log = sing(tmp_path, txt, wav, *flags)
    assert got == reference(txt, log)
    if latency_ms:  # the frames are scored after the latency correction
        assert log["frames"][0]["t_s"] < -0.1 and 0 < got["points"] < 10_000, got
    elif family == "perfect":
        assert got["points"] > 9000, got
    elif family == "silence":
        assert got["points"] == 0, got
    else:
        assert 0 < got["points"] < 9000, got


def test_duet_voice_is_scored_against_its_own_notes(tmp_path):
    txt = tmp_path / "duet.txt"
    txt.write_text(DUET_SONG)
    wav = performance(tmp_path, txt, "perfect", voice=1)  # P2 is sung
    got, log = sing(tmp_path, txt, wav, voice="P2")
    assert got == reference(txt, log, "P2")
    assert got["notes"] == 3 and got["points"] > 9000, got
    other = tmp_path / "other"
    other.mkdir()
    got, log = sing(other, txt, wav, voice="P1")
    assert got == reference(txt, log, "P1")
    assert got["points"] < 5000, "the P2 take does not fit the P1 notes"
