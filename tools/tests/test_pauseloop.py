# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import itertools
import json

import pytest

from usn import loopref, pauseloop, reftrack
from usn.highscores import HighscoreStore
from usn.pauseloop import LIST, PAUSED, PLAYING, RESULT, Session

JUNK = [[0.0, 880.0, 1.0]] * 3


@pytest.fixture(scope="module")
def song(tmp_path_factory):
    base = tmp_path_factory.mktemp("pl")
    root = loopref.build_library(base / "library")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("USN_WORK_DIR", str(base))
        _, song_hash, model, _ = loopref._select(root, "ok-song")
    wav = loopref._take_wav(base, model, "perfect", None)
    tracked = reftrack.track(wav)
    frames = [[f["t_s"], f["f0_hz"], f["confidence"]] for f in tracked["frames"]]
    return model, frames, song_hash, tracked["wav_sha256"], pauseloop._song_end_ms(model)


@pytest.fixture
def make(song, tmp_path):
    model, frames, song_hash, sha, _ = song
    n = itertools.count()

    def new():
        store = HighscoreStore(tmp_path / f"hs{next(n)}.json", known_rules=("0", "1"))
        return Session(model, frames, store, song_hash=song_hash, take_sha256=sha)

    return new


def sing(s, ms, junk=()):
    for _ in range(ms // pauseloop.STEP_MS):
        assert s.advance(pauseloop.STEP_MS, junk).ok


def run(s, end, plan):
    """plan: list of (song-time ms at which to pause, pause wall length ms)."""
    for at, length in plan:
        sing(s, at - s.song_ms)
        assert s.command("pause").ok
        sing(s, length, JUNK)
        assert s.command("resume").ok
    sing(s, end - s.song_ms)
    assert s.command("finish").ok
    return s


def test_song_time_stands_still_and_continues_without_jump(make):
    s = make()
    sing(s, 500)
    s.command("pause")
    sing(s, 300, JUNK)
    assert (s.song_ms, s.clock.t_ms) == (500, 800)
    s.command("resume")
    sing(s, 100)
    assert (s.song_ms, s.clock.t_ms) == (600, 900)
    ev = {e["kind"]: (e["wall_ms"], e["song_ms"]) for e in s.log}
    assert ev["pause"] == (500, 500) and ev["resume"] == (800, 500)


def test_pauses_never_change_the_score(make, song):
    end = song[4]
    base = run(make(), end, [])
    notes = [n for ln in song[0]["voices"][0]["lines"] for n in ln["notes"]]
    mid = (
        round((2 * notes[0]["start_s"] + notes[0]["duration_s"]) * 500) // 10 * 10
    )  # inside note 1
    for plan in ([(mid, 200)], [(100, 50), (mid, 400), (end, 100)], [(end, 1000)]):
        s = run(make(), end, plan)
        assert s.result == base.result and s.frames == base.frames
        assert s.dropped == sum(length // 10 * len(JUNK) for _, length in plan)
    assert base.result["total"] > 9000


def test_pause_input_counts_if_it_were_sung(make, song):
    # negative control: the junk would change the score, so equality above is meaningful
    s = make()
    sing(s, 2000)
    s.frames += [[t / 1000, 880.0, 1.0] for t in range(0, song[4], 10)]
    s.frames.sort()
    assert s.running_score() != run(make(), song[4], []).result["total"]


def test_restart_starts_at_zero(make, song):
    s = make()
    assert s.running_score() == 0
    sing(s, 2000)
    assert s.running_score() > 0
    s.command("pause")
    sing(s, 100, JUNK)
    assert s.command("restart").state == PLAYING
    assert (s.song_ms, s.frames, s.dropped, s.running_score()) == (0, [], 0, 0)
    assert s.clock.t_ms == 2100
    run(s, song[4], [])
    assert s.result == run(make(), song[4], []).result


def test_abort_stores_nothing_and_resume_is_rejected(make):
    s = make()
    sing(s, 1000)
    s.command("pause")
    assert s.command("abort").state == LIST
    assert not s.store.path.exists() and s.store.entries == {}
    for r in (s.command("resume"), s.command("pause"), s.command("finish"), s.advance(10)):
        assert (r.ok, r.code, r.state) == (False, "SESSION_ABORTED", LIST)
    assert [e["kind"] for e in s.log] == ["start", "pause", "abort"]


def test_rejections_change_nothing(make):
    s = make()
    sing(s, 100)
    assert s.command("resume").code == "NOT_PAUSED"
    assert s.advance(15).code == "INVALID_STEP"
    s.command("pause")
    assert s.command("pause").code == "ALREADY_PAUSED"
    assert s.command("finish").code == "PAUSED_NO_FINISH"
    assert (s.state, s.song_ms, s.clock.t_ms, len(s.log)) == (PAUSED, 100, 100, 2)
    assert s.result is None and not s.store.path.exists()


def test_finish_stores_once_and_closes(make, song):
    s = run(make(), song[4], [])
    assert (s.state, s.submit) == (RESULT, "STORED") and len(s.store.entries) == 1
    assert s.command("restart").code == "SESSION_FINISHED"


def test_every_order_up_to_length_four_reaches_an_end(make):
    n = 0
    for length in range(1, 5):
        for seq in itertools.product(pauseloop.COMMANDS, repeat=length):
            s = make()
            for c in seq:
                s.advance(10, JUNK if s.state == PAUSED else ())
                before = (s.state, s.song_ms, s.clock.t_ms, len(s.log))
                r = s.command(c)
                assert r.state == s.state
                if not r.ok:
                    assert r.code and before == (s.state, s.song_ms, s.clock.t_ms, len(s.log))
            n += 1
            if s.state in (LIST, RESULT):  # ended: nothing reopens it
                end = s.state
                assert all(not s.command(c).ok and s.state == end for c in pauseloop.COMMANDS)
                continue
            # open: abort always reaches the list; resume + finish always reaches the result
            if s.state == PAUSED:
                assert s.command("resume").ok
            assert s.command("finish").state == RESULT
            assert len(s.store.entries) == 1
    assert n == 5 + 25 + 125 + 625
    for pre in ([], ["pause"]):
        s = make()
        for c in pre:
            s.command(c)
        assert s.command("abort").state == LIST


def test_cli_script_and_exit_codes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    assert pauseloop.main([]) == 0
    base = json.loads(capsys.readouterr().out)
    assert (base["state"], base["code"], base["submit"]) == (RESULT, "OK", "STORED")
    assert pauseloop.main(["--script", "play:500,pause,play:300,resume,restart,pause,resume"]) == 1
    rec = json.loads(capsys.readouterr().out)
    assert rec["state"] == PLAYING and rec["rejected"] == []
    assert pauseloop.main(["--script", "play:500,pause,abort,resume"]) == 1
    rec = json.loads(capsys.readouterr().out)
    assert (rec["state"], rec["code"]) == (LIST, "ABORTED")
    assert rec["rejected"] == [{"step": "resume", "code": "SESSION_ABORTED"}]
    assert len(HighscoreStore(tmp_path / "pauseloop" / "highscores.json").entries) == 1
    assert pauseloop.main(["--script", "bogus"]) == 1
    assert json.loads(capsys.readouterr().out)["code"] == "INVALID_SCRIPT"
    assert pauseloop.main(["--song", "nope"]) == 1
    monkeypatch.delenv("USN_WORK_DIR")
    assert pauseloop.main([]) == 2
