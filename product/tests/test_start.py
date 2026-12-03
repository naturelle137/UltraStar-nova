# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Start screen (UID-S1, UID-L2): confirm, a sung note (WAV injected as the microphone, replay
mode) or nothing; quit works from it. Synthetic tones only; no corpus, media or real lyrics.
"""

import time

from usn import eventlog, fixtures

from test_headless import MIC_SONG, send, start


def screens(log):
    events, errors = eventlog.read(log.read_text())
    assert errors == []
    return [e["state"] for e in events if e["kind"] == "readiness" and e["state"].startswith("screen.")]


def wait_screen(p, screen, seconds=20):
    deadline = time.time() + seconds
    while (st := send(p, cmd="state")["state"])["screen"] != screen:
        assert time.time() < deadline, f"still on {st['screen']}"
        time.sleep(0.05)
    return st


def finish(p):
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
    assert "ERROR" not in p.stderr.read()


def test_the_app_opens_on_the_start_screen_and_confirm_leads_to_the_menu(tmp_path):
    p, log = start(tmp_path, skip_start=False)
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "start" and st["focus"] is None and st["mic"] is None
    assert send(p, cmd="navigate", dir="down") == {"ok": False, "error": "no-focus"}
    assert send(p, cmd="abort")["ok"] and send(p, cmd="state")["state"]["screen"] == "start"
    time.sleep(0.5)  # without a microphone nothing leaves the start screen
    assert send(p, cmd="state")["state"]["screen"] == "start"
    assert send(p, cmd="select")["ok"]
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "menu" and st["focus"] == "play"
    finish(p)
    assert screens(log) == ["screen.start", "screen.menu"]


def test_quit_works_from_the_start_screen(tmp_path):
    p, log = start(tmp_path, skip_start=False)
    finish(p)
    assert screens(log) == ["screen.start"]


def test_a_sung_note_leads_to_the_menu_and_a_silent_microphone_does_not(tmp_path):
    (tmp_path / "mic-song.txt").write_text(MIC_SONG)
    model = fixtures.load_model(tmp_path / "mic-song.txt")
    tone = fixtures.write_synth(tmp_path, "mic", model, "perfect", None, timbre="pure", vibrato_cents=0.0)
    silent = fixtures.write_synth(tmp_path, "mic", model, "silence", None)
    (tmp_path / "quiet").mkdir()
    p, log = start(tmp_path / "quiet", f"--usn-mic={silent['wav']}", skip_start=False)
    time.sleep(1.5)
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "start" and st["mic"]["source"] == "replay"
    finish(p)
    (tmp_path / "sung").mkdir()
    pitch_log = tmp_path / "start-pitch.json"
    p, log = start(tmp_path / "sung", f"--usn-mic={tone['wav']}", f"--usn-pitch-log={pitch_log}", skip_start=False)
    assert send(p, cmd="state")["state"]["screen"] in ("start", "menu")
    st = wait_screen(p, "menu")
    assert st["mic"] is None  # the start screen's capture ends with the screen
    finish(p)
    assert screens(log) == ["screen.start", "screen.menu"]
    assert not pitch_log.exists()  # no frame log for the start screen
