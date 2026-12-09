# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
from pathlib import Path

import pytest

from usn import codec, loopref, reftrack, scoring
from usn.highscores import HighscoreStore


@pytest.fixture
def work(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    return tmp_path


def store_bytes(work):
    p = work / "loopref" / "highscores.json"
    return p.read_bytes() if p.exists() else None


def test_exact_take_beats_graded_error_take(work):
    exact = loopref.run_loop(work, take="perfect")
    bad = loopref.run_loop(work, take="detune:60", player="other")
    assert exact["ok"] and exact["code"] == "OK" and exact["submit"] == "STORED"
    assert exact["score"]["total"] > 9000
    assert bad["ok"] and bad["score"]["total"] < exact["score"]["total"]
    assert bad["rank"] == 2


def test_repeat_is_deterministic_and_personal_best_survives_restart(work):
    a = loopref.run_loop(work)
    b = loopref.run_loop(work)
    assert b["submit"] == "DUPLICATE"
    assert (b["score"], b["performance_id"]) == (a["score"], a["performance_id"])
    reopened = HighscoreStore(work / "loopref" / "highscores.json")  # a new process would do this
    best = reopened.personal_best(a["song_hash"], "player", a["rule_version"])
    assert best.score == a["score"]["total"] == a["personal_best"]
    assert len(reopened.entries) == 1


def test_score_equals_direct_scoring_and_record_is_lyric_free(work):
    rec = loopref.run_loop(work, take="detune:30")
    lib = work / "loopref" / "library" / "ok-song"
    model = codec.parse((lib / "song.txt").read_bytes()).model
    tracked = reftrack.track(Path(work / "loopref" / "takes" / "take.detune-30.wav"))
    frames = [[f["t_s"], f["f0_hz"], f["confidence"]] for f in tracked["frames"]]
    raw = {"schema": scoring.PITCH_TRACK_SCHEMA, "frames": frames}
    assert (
        scoring.score(model, scoring.load_track(raw), rules=scoring.PRODUCT_RULES)["total"]
        == rec["score"]["total"]
    )
    text = json.dumps(rec)
    notes = [n for v in model["voices"] for ln in v["lines"] for n in ln["notes"]]
    assert not any(f'"{n["text"].strip()}"' in text for n in notes if n["text"].strip())
    assert model["metadata"]["title"] not in text


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"song": "nope"}, "UNKNOWN_SONG"),
        ({"song": "bad-song"}, "INVALID_SONG"),
        ({"song": "no-audio-song"}, "MISSING_AUDIO"),
        ({"take_wav": Path("/nonexistent/take.wav")}, "MISSING_AUDIO"),
        ({"take": "bogus"}, "INVALID_TAKE"),
        ({"abort": True}, "ABORTED"),
    ],
)
def test_failures_give_reason_and_keep_store_unchanged(work, kwargs, code):
    first = loopref.run_loop(work, player="first")
    before = store_bytes(work)
    rec = loopref.run_loop(work, **kwargs)
    assert not rec["ok"] and rec["code"] == code
    assert store_bytes(work) == before
    again = loopref.run_loop(work, player="second")  # next run still works
    assert again["ok"] and again["score"] == first["score"]


def test_failure_on_fresh_work_dir_creates_no_store(work):
    assert loopref.run_loop(work, abort=True)["code"] == "ABORTED"
    assert store_bytes(work) is None
    assert loopref.run_loop(work)["ok"]


def test_cli(work, capsys):
    assert loopref.main(["--take", "perfect"]) == 0
    assert json.loads(capsys.readouterr().out)["code"] == "OK"
    assert loopref.main(["--song", "nope"]) == 1
    assert json.loads(capsys.readouterr().out)["code"] == "UNKNOWN_SONG"


def test_cli_without_work_dir(monkeypatch, capsys):
    monkeypatch.delenv("USN_WORK_DIR", raising=False)
    assert loopref.main([]) == 2
