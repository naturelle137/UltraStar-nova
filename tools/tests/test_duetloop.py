# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import hashlib
import json
import subprocess
import sys

import pytest

from usn import autoloop, duetloop, highscores, scoring

# BPM 120 -> 0.125 s per tick (codec beat), 4 ticks per note, 3 notes per voice = 12 ticks.
# P1 pitches 0,2,4 (MIDI 60,62,64); P2 pitches 12,9,11: only P2's first note is an octave of P1's
# first note (octave folding hits), the others are 7 and 7 semitones off.
HEAD = "#TITLE:D\n#ARTIST:X\n#BPM:120\n#GAP:0\n#MP3:d.mp3\n"
V1 = "P1\n: 0 4 0 ba\n: 4 4 2 ko\n- 8\n: 8 4 4 lu\n"
V2 = "P2\n: 0 4 12 mi\n: 4 4 9 ne\n- 8\n: 8 4 11 ra\n"
DUET = (HEAD + V1 + V2 + "E\n").encode()
SOLO = (HEAD + ": 0 4 0 ba\n: 4 4 2 ko\n- 8\n: 8 4 4 lu\nE\n").encode()
FREE = (HEAD + V1 + "P2\nF 0 4 0 mi\nF 4 4 0 ne\nE\n").encode()
JUNK = b""


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    (tmp_path / "work").mkdir()
    return tmp_path / "work"


def sing(env, txt=DUET, voice=None, player="Ann", family="perfect", **kw):
    return duetloop.sing(txt, "d", env / "hs.json", player=player, family=family, voice=voice, **kw)


def test_duet_is_recognised_and_lists_voices_solo_needs_no_selection(env):
    e = duetloop.library_entry(DUET)
    assert (e["ok"], e["duet"], e["voices"]) == (True, True, ["P1", "P2"])
    s = duetloop.library_entry(SOLO)
    assert (s["duet"], len(s["voices"])) == (False, 1)
    r = sing(env, SOLO)
    assert r["played"] and r["voice"] == s["voices"][0] and r["duet"] is False


def test_selected_voice_drives_take_score_and_result(env):
    r1 = sing(env, voice="P1")
    assert r1["played"] and r1["score"]["voice"] == "P1"
    assert (r1["score"]["ticks"], r1["score"]["hits"]) == (12, 12)
    assert r1["score"]["total"] >= 9000
    # the same take scored for voice 2: 12 ticks, only the octave-equal first note (4) hits
    e = duetloop.library_entry(DUET)
    take = next((env / "duetloop" / "takes").glob("d.P1.perfect.wav"))
    track = scoring.load_track(autoloop._pitch_track(take))
    r2 = scoring.score(e["model"], track, voice="P2")
    assert (sum(n["ticks"] for n in r2["notes"]), sum(n["hits"] for n in r2["notes"])) == (12, 4)
    assert r2["total"] == 3250 < r1["score"]["total"]  # 9000*4/12 + 1000*(1/2+0)/2


def test_voice_two_take_scores_voice_two(env):
    r = sing(env, voice="P2")
    assert r["score"]["voice"] == "P2" and (r["score"]["ticks"], r["score"]["hits"]) == (12, 12)


def test_highscores_of_the_voices_do_not_mix_and_survive_reload(env):
    sing(env, voice="P1")
    sing(env, voice="P2")
    sing(env, voice="P2", player="Bob", family="silence")
    st = highscores.HighscoreStore(env / "hs.json")  # reload from disk
    k1, k2 = (duetloop.song_key(DUET, True, v) for v in ("P1", "P2"))
    assert k1 != k2
    assert [(e.player, e.score >= 9000) for e in st.ranking(k1, "0")] == [("Ann", True)]
    assert [(e.player, e.score) for e in st.ranking(k2, "0")][0][0] == "Ann"
    assert [e.player for e in st.ranking(k2, "0")] == ["Ann", "Bob"]
    assert len(st.entries) == 3
    assert duetloop.song_key(SOLO, False, "P1") == hashlib.sha256(SOLO).hexdigest()


def _refused(env, reason, **kw):
    r = sing(env, **kw)
    assert not r["played"] and r["reason"] == reason and r["submitted"] is None
    assert not (env / "hs.json").exists() and not (env / "duetloop").exists()
    return r


def test_missing_selection(env):
    _refused(env, duetloop.NO_SELECTION)


def test_unknown_voice(env):
    r = _refused(env, duetloop.UNKNOWN_VOICE, voice="P3")
    assert r["voices"] == ["P1", "P2"]


def test_voice_without_singable_notes_leaves_store_untouched(env):
    sing(env, voice="P1")
    before = (env / "hs.json").read_bytes()
    r = sing(env, FREE, voice="P2")
    assert r["reason"] == duetloop.VOICE_WITHOUT_NOTES and not r["played"]
    assert (env / "hs.json").read_bytes() == before


def test_unreadable_entry_is_refused(env):
    r = _refused(env, duetloop.ENTRY_UNREADABLE, txt=JUNK)
    assert r["codec_reasons"] == ["RC-TXT-FILE-EMPTY"]


def test_cli_plays_and_refuses(env, tmp_path):
    txt = tmp_path / "d.txt"
    txt.write_bytes(DUET)
    base = [sys.executable, "-m", "usn.duetloop", "--player", "Ann", "--family", "perfect"]
    run = lambda *a: subprocess.run(  # noqa: E731
        [*base, "--out", str(env / "o"), *a, str(txt)], capture_output=True, text=True
    )
    p = run("--voice", "P2")
    assert p.returncode == 0 and json.loads(p.stdout)["voice"] == "P2"
    assert json.loads((env / "o" / "duetloop.json").read_text()) == json.loads(p.stdout)
    assert run().returncode == 3
    out = subprocess.run([*base, "--out", str(tmp_path / "x"), str(txt)], capture_output=True)
    assert out.returncode == 2
