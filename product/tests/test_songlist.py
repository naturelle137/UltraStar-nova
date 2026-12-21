# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Song folder -> song list (DR-N25, DR-INT05, ML-C6, ML-C7, UID-S3), driven through the same
commands the keyboard or controller produce. Libraries are generated synthetic fixtures
(usn.libscale); no corpus, media or real lyrics. Each run has its own config directory.
"""

import json
import re
import shutil
import time
from pathlib import Path

from usn import eventlog, libscale, presentcontract

from test_headless import PROJECT, read_po, send, start


def key(e):
    return (libscale.fold(e["artist"]), libscale.fold(e["title"]))


def open_songs(p):
    """Menu -> player setup -> songs through the user flow (focus: play, settings, songs, quit)."""
    for c in ({"cmd": "navigate", "dir": "down"}, {"cmd": "navigate", "dir": "down"}, {"cmd": "select"}, {"cmd": "select"}):
        assert send(p, **c)["ok"]


def songs(p):
    return send(p, cmd="state")["state"]["songs"]


def wait_ready(p, status="ready"):
    deadline = time.time() + 30
    while (s := songs(p))["status"] == "scanning" or s["rescanning"]:
        assert time.time() < deadline, "scan did not finish"
        time.sleep(0.05)
    assert s["status"] == status, s
    return s


def wait_screen(p, screen):
    deadline = time.time() + 30
    while (st := send(p, cmd="state")["state"])["screen"] != screen:
        assert time.time() < deadline, f"never reached {screen}: {st}"
        time.sleep(0.05)
    return st


def wait_t_play(log, n=1):
    """`playing` precedes the first audio frame; the t_play event marks it."""
    deadline = time.time() + 30
    while (seen := log.read_text().count('"kind":"t_play"')) < n:
        assert time.time() < deadline, f"t_play {seen} of {n}"
        time.sleep(0.05)


def prepare_focused(p):
    """Confirm the focused file that is not prepared and take "prepare" in the choice (#828): queued."""
    assert send(p, cmd="select")["ok"]
    assert send(p, cmd="state")["state"]["songs"]["choice"]["options"] == ["sing-now", "prepare"]
    assert send(p, cmd="navigate", dir="down")["ok"]
    assert send(p, cmd="select")["ok"]


def quit_clean(p):
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
    assert "ERROR" not in p.stderr.read()


def lib(tmp_path, n, seed=7):
    root = tmp_path / "songs"
    root.mkdir()
    return root, libscale.write_library(root, n, seed)["songs"]


def test_valid_songs_listed_by_artist_and_title_unsingable_show_reason(tmp_path):
    root, entries = lib(tmp_path, 8)
    broken = entries[0]
    (root / broken["id"] / "song.wav").unlink()
    p, log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    s = wait_ready(p)
    assert s["total"] == 8 and s["sort"] == "artist" and s["focus"] == 0
    want = sorted(entries, key=key)
    assert [(r["artist"], r["title"]) for r in s["rows"]] == [(e["artist"], e["title"]) for e in want[:10]]
    # walk to the broken song: it shows the reason id and cannot be chosen
    idx = [e["id"] for e in want].index(broken["id"])
    for _ in range(idx):
        assert send(p, cmd="navigate", dir="down")["ok"]
    s = songs(p)
    row = s["rows"][idx]
    assert row["focus"] and not row["valid"] and row["reason"] == "LIB-AUDIO-MISSING"
    assert send(p, cmd="select") == {"ok": False, "error": "song-invalid"}
    st = send(p, cmd="state")["state"]
    assert st["selected_song"] is None and st["screen"] == "songs"
    # a valid song is chosen: id in state and event log; it loads off the frame loop and plays
    send(p, cmd="navigate", dir="down") if idx + 1 < 8 else send(p, cmd="navigate", dir="up")
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert re.fullmatch(r"song-[0-9a-f]{16}", st["selected_song"]) and st["playing"]
    assert st["playing_song"] == st["selected_song"] == st["song"]["id"] == st["songs"]["chosen"]["id"]
    wait_t_play(log)
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    sel = [e for e in events if e["kind"] == "t_sel"]
    assert [e["song"] for e in sel] == [st["selected_song"]] and sel[0]["rep"] == 1
    assert any(e["kind"] == "readiness" and e["state"] == "songs.ready" for e in events)
    kinds = [e["kind"] for e in events]
    assert kinds.index("t_sel") < kinds.index("t_play")
    text = log.read_text()
    assert not any(e["artist"] in text or e["title"] in text for e in entries), "no titles in the log"


def test_chosen_song_plays_with_trace_and_abort_returns_to_the_list_with_focus(tmp_path):
    root, entries = lib(tmp_path, 12)
    trace = tmp_path / "trace.jsonl"
    p, log = start(tmp_path, f"--usn-present-trace={trace}")
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    for _ in range(3):
        assert send(p, cmd="navigate", dir="down")["ok"]
    want = sorted(entries, key=key)[3]
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert st["song"]["notes"] > 0 and st["audio_backend"] == "null" and st["load_error"] is None
    assert send(p, cmd="select") == {"ok": False, "error": "nothing-to-select"}  # play screen has no list
    wait_t_play(log)
    time.sleep(0.5)
    assert send(p, cmd="state")["state"]["clock_ms"] > 0
    assert send(p, cmd="abort")["ok"]
    st = send(p, cmd="state")["state"]
    assert (st["screen"], st["playing"], st["song"]) == ("songs", False, None)
    s = st["songs"]
    assert (s["status"], s["focus"], s["rows"][3]["title"]) == ("ready", 3, want["title"])
    assert send(p, cmd="select")["ok"] and wait_screen(p, "play")  # the same list plays another song
    wait_t_play(log, 2)
    assert send(p, cmd="abort")["ok"] and send(p, cmd="abort")["ok"]
    assert send(p, cmd="state")["state"]["screen"] == "menu"
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    kinds = [e["kind"] for e in events]
    assert kinds.count("t_sel") == 2 and kinds.count("t_play") == 2 and "xrun" not in kinds
    assert [e["rep"] for e in events if e["kind"] == "t_sel"] == [1, 2]
    assert "song_origin_ms" in json.loads(trace.read_text().splitlines()[0])  # written on abort


def test_unreadable_song_shows_its_error_and_stays_on_the_list(tmp_path):
    root, entries = lib(tmp_path, 4)
    p, log = start(tmp_path)
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    (root / sorted(entries, key=key)[0]["id"] / "song.wav").unlink()  # vanishes after the scan
    assert send(p, cmd="select")["ok"]
    deadline = time.time() + 30
    while not (st := send(p, cmd="state")["state"])["load_error"]:
        assert time.time() < deadline, "no load result"
        time.sleep(0.05)
    assert st["load_error"] == "audio-unreadable" and st["screen"] == "songs"
    assert st["selected_song"] is None and not st["playing"] and st["songs"]["focus"] == 0
    send(p, cmd="navigate", dir="down")  # the error clears with the next choice
    assert send(p, cmd="select")["ok"] and wait_screen(p, "play")["load_error"] is None
    assert send(p, cmd="abort")["ok"]
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    assert any(e["kind"] == "readiness" and e["state"] == "songs.load-failed" for e in events)


def test_song_end_shows_the_result_which_leads_back_to_the_list(tmp_path):
    root, _ = lib(tmp_path, 3)
    trace = tmp_path / "trace.jsonl"
    p, _ = start(tmp_path, f"--usn-present-trace={trace}")
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "result")  # no microphone: nothing sung, no points
    assert not st["playing"] and st["score"]["points"] == 0 and st["focus"] == "back"
    assert send(p, cmd="select")["ok"]
    st = send(p, cmd="state")["state"]
    assert (st["screen"], st["songs"]["focus"], st["song"]) == ("songs", 0, None)
    quit_clean(p)
    assert presentcontract.validate(trace.read_text()) == []  # same trace schema as --usn-song


def test_sort_switch_keeps_selection_and_paging_clamps(tmp_path):
    root, entries = lib(tmp_path, 25)
    p, _ = start(tmp_path)
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="sort")["ok"]
    s = songs(p)
    assert s["sort"] == "title"
    assert [r["title"] for r in s["rows"]] == [e["title"] for e in sorted(entries, key=lambda e: libscale.fold(e["title"]))[:10]]
    for _ in range(5):
        assert send(p, cmd="page", dir="down")["ok"]
    s = songs(p)
    assert (s["focus"], s["first"], len(s["rows"])) == (24, 20, 5)
    assert send(p, cmd="page", dir="up")["ok"] and songs(p)["focus"] == 14
    assert send(p, cmd="navigate", dir="up")["ok"] and songs(p)["focus"] == 13
    assert send(p, cmd="abort")["ok"]
    assert send(p, cmd="page", dir="up") == {"ok": False, "error": "not-on-songs-screen"}
    quit_clean(p)


def test_a_song_added_while_the_game_runs_is_listed_without_a_rescan(tmp_path):
    root, entries = lib(tmp_path, 5)
    staged = tmp_path / "staged"
    shutil.move(root / entries[0]["id"], staged)
    p, log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    assert wait_ready(p)["total"] == 4
    assert send(p, cmd="navigate", dir="down")["ok"]
    before = songs(p)
    focused = before["rows"][before["focus"]]["path"]
    shutil.move(staged, root / entries[0]["id"])
    added = time.monotonic()
    while (s := songs(p))["total"] != 5:
        assert not s["rescanning"] and s["status"] == "ready", s  # nothing flickers while it looks
        assert time.monotonic() - added < 10, "not listed within KPI-04.LIST (10 s)"
        time.sleep(0.1)
    assert s["rows"][s["focus"]]["path"] == focused  # the selection stays
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    # the opening scan and the one that found the song; unchanged looks log nothing
    assert [e["state"] for e in events if e["kind"] == "readiness" and e["state"].startswith("songs.")] == [
        "songs.ready",
        "songs.ready",
    ]


def test_missing_empty_and_unset_folder_show_a_catalogue_message(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    cases = [(None, "no-folder", None), (str(tmp_path / "gone"), "failed", "LIB-ROOT-MISSING"), (str(empty), "empty", None)]
    for folder, status, reason in cases:
        (tmp_path / "events.jsonl").unlink(missing_ok=True)
        p, _ = start(tmp_path)
        if folder:
            send(p, cmd="folder", path=folder)
        open_songs(p)
        s = wait_ready(p, status)
        assert (s["reason"], s["total"], s["rows"]) == (reason, 0, [])
        assert send(p, cmd="select") == {"ok": False, "error": "nothing-to-select"}
        quit_clean(p)
        shutil.rmtree(tmp_path / "cfg", ignore_errors=True)


def test_library_of_500_scans_off_the_frame_loop_and_abort_returns_to_menu(tmp_path):
    root, entries = lib(tmp_path, 500)
    p, _ = start(tmp_path, "--usn-scan-delay-ms=1500")
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    f0 = send(p, cmd="state")["state"]["frames"]
    assert songs(p)["status"] == "scanning"
    time.sleep(0.3)
    st = send(p, cmd="state")["state"]  # the frame loop keeps running during the scan
    assert st["songs"]["status"] == "scanning" and st["frames"] > f0 + 5
    assert send(p, cmd="abort")["ok"]
    assert send(p, cmd="state")["state"]["screen"] == "menu"
    time.sleep(1.6)  # the abandoned scan finishes in the background and is dropped
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "menu" and st["songs"]["status"] == "idle" and st["songs"]["rows"] == []
    open_songs(p)  # a new scan after the abort lists everything
    s = wait_ready(p)
    assert s["total"] == 500
    t0 = time.time()
    for _ in range(40):
        assert send(p, cmd="page", dir="down")["ok"]
    assert songs(p)["focus"] == 400 and time.time() - t0 < 20
    want = sorted(entries, key=key)
    assert songs(p)["rows"][0]["artist"] == want[400]["artist"]
    quit_clean(p)


def test_every_reason_the_list_can_show_has_german_and_english_text():
    cats = {loc: {e["id"]: e["text"] for e in read_po(PROJECT / "i18n" / f"{loc}.po")} for loc in ("de", "en")}
    ref = json.loads((Path(__file__).resolve().parents[2] / "tests/conformance/i18n/catalogue.json").read_text())
    for loc in ("de", "en"):
        for e in ref["catalogues"][loc]:
            if e["id"].startswith(("LIB-", "RC-TXT-")):
                assert cats[loc].get(e["id"]) == e["text"], (loc, e["id"])
