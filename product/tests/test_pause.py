# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Pause, resume, restart and abort while singing (DR-AP03, ML-C4, UID-S4), driven headless
through the control interface and through controller events. Songs and microphone audio are
generated synthetic fixtures; no corpus, media or real lyrics. The null audio driver drives the
clock: these are behaviour checks, no latency or hardware claim.
"""

import json
import shutil
import subprocess
import time

import pytest
from usn import eventlog, fixtures, presentcontract

from test_headless import MIC_SONG, PROJECT, godot, send, start, sync_song_files
from test_highscores import state
from test_songlist import lib, open_songs, quit_clean, wait_ready, wait_screen, wait_t_play

PROBE = PROJECT.parent / "tests" / "pause_probe.gd"


def wait_clock(p, ms):
    deadline = time.time() + 60
    while (st := state(p))["clock_ms"] < ms:
        assert time.time() < deadline, f"clock never reached {ms}: {st}"
        time.sleep(0.05)
    return st


def wait_result(p):
    return wait_screen(p, "result")


def pause_for(p, seconds):
    """Pause, check that song time and capture stand still, resume."""
    assert send(p, cmd="pause")["ok"]
    time.sleep(0.2)  # at most one audio buffer settles
    a = state(p)
    time.sleep(seconds)
    b = state(p)
    assert (a["session"], a["playing"], a["focus"]) == ("PAUSED", False, "resume"), a
    assert b["clock_ms"] == a["clock_ms"], "the audio clock stands still"
    assert b["mic"] == a["mic"], "nothing is captured"
    assert b["frames"] > a["frames"], "the frame loop keeps running"
    assert send(p, cmd="resume")["ok"]
    c = state(p)
    assert (c["session"], c["playing"]) == ("PLAYING", True)
    # continues at the same song time: the pause is not skipped over
    assert b["clock_ms"] <= c["clock_ms"] < b["clock_ms"] + seconds * 500, (b, c)


def test_pause_menu_flow_on_a_song_from_the_list(tmp_path):
    root, _ = lib(tmp_path, 5)
    p, log = start(tmp_path)
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    assert state(p)["session"] is None
    assert send(p, cmd="pause") == {"ok": False, "error": "not-singing"}
    for _ in range(2):
        assert send(p, cmd="navigate", dir="down")["ok"]
    assert send(p, cmd="select")["ok"]
    assert wait_screen(p, "play")["session"] == "PLAYING"
    wait_t_play(log)
    assert send(p, cmd="resume") == {"ok": False, "error": "not-paused"}
    wait_clock(p, 400)
    pause_for(p, 0.6)
    assert send(p, cmd="pause")["ok"]
    assert send(p, cmd="pause") == {"ok": False, "error": "already-paused"}
    # the focus list: resume, restart, abort (wraps)
    seen = [state(p)["focus"]]
    for _ in range(3):
        assert send(p, cmd="navigate", dir="down")["ok"]
        seen.append(state(p)["focus"])
    assert seen == ["resume", "restart", "abort", "resume"]
    before = state(p)["clock_ms"]
    assert send(p, cmd="navigate", dir="down")["ok"] and send(p, cmd="select")["ok"]  # restart
    st = state(p)
    assert (st["session"], st["screen"], st["focus"]) == ("PLAYING", "play", None)
    assert st["clock_ms"] < before, "song time starts at 0 again"
    wait_t_play(log, 2)
    assert send(p, cmd="restart")["ok"]  # also while playing, through the control interface
    wait_t_play(log, 3)
    assert send(p, cmd="pause")["ok"]
    assert send(p, cmd="navigate", dir="up")["ok"] and send(p, cmd="select")["ok"]  # abort
    st = state(p)
    assert (st["screen"], st["session"], st["playing"], st["song"]) == ("songs", "LIST", False, None)
    assert st["songs"]["focus"] == 2, "focus kept"
    assert send(p, cmd="resume") == {"ok": False, "error": "not-singing"}
    # the next song starts running, and abort works from the paused state by command too
    assert send(p, cmd="select")["ok"] and wait_screen(p, "play")["session"] == "PLAYING"
    wait_t_play(log, 4)
    assert send(p, cmd="pause")["ok"] and send(p, cmd="abort")["ok"]
    st = state(p)
    assert (st["screen"], st["session"], st["songs"]["focus"]) == ("songs", "LIST", 2)
    assert send(p, cmd="select")["ok"] and wait_screen(p, "play")
    assert send(p, cmd="pause")["ok"]
    quit_clean(p)  # quitting while paused is clean
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    states = [e["state"] for e in events if e["kind"] == "readiness"]
    assert states.count("session.restart") == 2 and states.count("session.resume") == 1


def test_presentation_trace_stays_on_the_audio_clock_across_a_pause(tmp_path):
    """Lyrics and highway follow the audio clock: on the song's uninterrupted timeline (the trace
    leaves pauses out) every note stays within the TL-K7 F window, before and after the pause."""
    txt, markers = sync_song_files(tmp_path)
    trace = tmp_path / "trace.jsonl"
    p, log = start(tmp_path, f"--usn-song={txt}", f"--usn-present-trace={trace}")
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    wait_clock(p, 3000)
    pause_for(p, 1.5)
    wait_result(p)
    quit_clean(p)
    text = trace.read_text()
    assert presentcontract.validate(text) == []
    head = json.loads(text.splitlines()[0])
    onsets = [head["song_origin_ms"] / 1000 + m["time_s"] for m in markers["markers"]]
    k7 = presentcontract.tl_k7(text, onsets, "F")
    assert k7["matched"] == len(onsets) and not k7["missing"], k7
    assert -185 <= k7["min_offset_ms"] and k7["max_offset_ms"] <= 90, k7
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    kinds = [e["kind"] for e in events]
    assert kinds.count("note_shown") == len(onsets) and "xrun" not in kinds


@pytest.fixture(scope="module")
def mic_song(tmp_path_factory):
    d = tmp_path_factory.mktemp("pause-song")
    fixtures.write_audio_set(d)
    txt = d / "mic-song.txt"
    txt.write_text(MIC_SONG)
    model = fixtures.load_model(txt)
    wav = fixtures.write_synth(d, "mic", model, "perfect", None, timbre="pure", vibrato_cents=0.0)["wav"]
    return txt, wav


def sung(tmp_path, mic_song, tag, interrupt):
    """Sing the song with the performance as the microphone; (score, pitch log, line events)."""
    txt, wav = mic_song
    d = tmp_path / tag
    d.mkdir()
    pitch = d / "pitch.json"
    p, log = start(d, f"--usn-song={txt}", f"--usn-mic={wav}", f"--usn-pitch-log={pitch}")
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    interrupt(p)
    st = wait_result(p)
    assert st["session"] == "RESULT"
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    lines = [e["line"] for e in events if e["kind"] == "line_shown"]
    return st["score"], json.loads(pitch.read_text()), lines


def test_pause_is_neutral_to_scoring_and_restart_resets_score_and_lines(tmp_path, mic_song):
    def pauses(p):
        for at in (700, 1500):
            wait_clock(p, at)
            pause_for(p, 0.5)

    def restart(p):
        wait_clock(p, 2500)  # into the second line
        assert send(p, cmd="restart")["ok"]

    straight = sung(tmp_path, mic_song, "straight", lambda p: None)
    paused = sung(tmp_path, mic_song, "paused", pauses)
    again = sung(tmp_path, mic_song, "restart", restart)
    assert straight[0]["points"] > 0
    assert paused == straight, "same frames, same score, same lines"
    assert again[:2] == straight[:2], "nothing sung before the restart counts"
    assert again[2][-len(straight[2]) :] == straight[2] and again[2][0] == 1, again[2]
    assert len(again[2]) > len(straight[2]), "the lines are shown again from the first"


def synthetic_folder(tmp_path, n=4):
    """`n` song folders with the DS-FIX sync song (synthetic clicks and syllables)."""
    txt, _ = sync_song_files(tmp_path)
    root = tmp_path / "library"
    for letter in "ABCDEFGH"[:n]:
        d = root / letter
        d.mkdir(parents=True)
        body = txt.read_text().replace("#TITLE:Synthetic Song sync-song", f"#TITLE:Synthetic Song {letter}")
        (d / "song.txt").write_text(body)
        shutil.copy(tmp_path / "sync-song.wav", d / "sync-song.wav")
    return root


def probe_args(tmp_path, root):
    args = [godot(), "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-skip-start"]
    args += ["--usn-audio=null", f"--usn-lib={root}", f"--usn-config-dir={tmp_path / 'cfg'}"]
    return args + [f"--usn-event-log={tmp_path / 'e.jsonl'}"]


def test_controller_pauses_and_chooses_in_the_overlay(tmp_path):
    args = probe_args(tmp_path, synthetic_folder(tmp_path))
    args.insert(1, "--headless")
    r = subprocess.run(args, capture_output=True, text=True, timeout=120)
    line = next((x for x in r.stdout.splitlines() if x.startswith("PAUSE ")), None)
    assert line and "ERROR" not in r.stderr, r.stdout + r.stderr
    out = json.loads(line[6:])
    assert out["sung"] and out["overlay"] and out["by_start"] == ["resume", "restart", "abort"], out
    assert out["resumed_by_cancel"] and out["resumed_by_confirm"] and out["restarted"], out
    assert (out["aborted"], out["focus_after"]) == ("songs", 2), out
