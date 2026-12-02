# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Headless product tests (WP-M1-52): start/quit, control interface, event log against the
conformance schema, no network socket, i18n catalogue check (DR-IF10, DR-IF15, DR-TV03).

Needs a Godot 4.7 binary (USN_GODOT or ~/.local/share/usn-godot/Godot_v*) and a built extension
(product/build.sh). Run: uv run --project tools --locked python -I -m pytest product/tests
"""

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from usn import eventlog, fixtures, i18ncheck, presentcontract

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "product" / "godot"


def godot() -> str:
    env = os.environ.get("USN_GODOT")
    if env:
        return env
    found = sorted((Path.home() / ".local/share/usn-godot").glob("Godot_v*_linux.x86_64"))
    if not found:
        pytest.fail("Godot not found: set USN_GODOT")
    return str(found[-1])


@pytest.fixture(scope="module", autouse=True)
def built():
    assert (PROJECT / "bin" / "libusn_gdext.so").exists(), "run product/build.sh first"
    assert (PROJECT / ".godot" / "extension_list.cfg").exists(), "run product/build.sh first"


def start(tmp_path, *extra, control=True):
    log = tmp_path / "events.jsonl"
    args = [godot(), "--headless", "--path", str(PROJECT), "--"]
    # tests never touch the real user configuration
    args += ["--usn-audio=null", f"--usn-event-log={log}", f"--usn-config-dir={tmp_path / 'cfg'}"]
    if control:
        args.append("--usn-control")
    args += list(extra)
    p = subprocess.Popen(
        args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    return p, log


def send(p, **cmd):
    p.stdin.write(json.dumps(cmd) + "\n")
    p.stdin.flush()
    while True:
        line = p.stdout.readline()
        assert line, "process ended before replying"
        if line.startswith("{"):
            return json.loads(line)


def inet_sockets(pid: int) -> list[str]:
    inodes = set()
    for fd in Path(f"/proc/{pid}/fd").iterdir():
        try:
            m = re.fullmatch(r"socket:\[(\d+)\]", os.readlink(fd))
        except OSError:
            continue
        if m:
            inodes.add(m.group(1))
    found = []
    for table in ("tcp", "tcp6", "udp", "udp6", "raw", "raw6"):
        for row in Path(f"/proc/net/{table}").read_text().splitlines()[1:]:
            if row.split()[9] in inodes:
                found.append(f"{table}:{row.split()[1]}")
    return found


def test_headless_start_and_quit_without_control(tmp_path):
    p, log = start(tmp_path, control=False)
    p.stdin.close()
    for _ in range(300):  # slow hosts: wait for the app to come up (log_start + first screen)
        if log.exists() and log.read_text().count("\n") >= 2:
            break
        time.sleep(0.1)
    time.sleep(0.5)
    assert p.poll() is None, "app must keep running until told to quit"
    p.terminate()
    p.wait(timeout=10)
    # headless exit through the scene's own quit path is covered by the control test below
    events, errors = eventlog.read(log.read_text())
    assert errors == [] and events[0]["kind"] == "log_start"


def test_scripted_user_flow_event_log_and_no_network(tmp_path):
    p, log = start(tmp_path)
    st = send(p, cmd="state")
    assert st["state"]["screen"] == "menu" and st["state"]["locale"] == "de"
    assert st["state"]["schema"] == "usn.state/0"
    assert send(p, cmd="folder", path="/songs")["ok"]
    assert send(p, cmd="setting", key="locale", value="en")["ok"]
    assert send(p, cmd="state")["state"]["locale"] == "en"
    assert send(p, cmd="setting", key="locale", value="xx") == {"ok": False, "error": "unsupported-locale"}
    assert send(p, cmd="nope") == {"ok": False, "error": "unknown-command"}
    assert send(p, cmd="start") == {"ok": False, "error": "not-on-play-screen"}
    assert send(p, cmd="select")["ok"]  # menu item "play"
    assert send(p, cmd="start")["ok"]
    time.sleep(0.6)
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "play" and st["playing"] and st["audio_backend"] == "null"
    assert st["clock_ms"] >= 300, st  # the Rust audio clock reaches the scene tree
    assert st["folder"] == "/songs"
    assert inet_sockets(p.pid) == [], "no network socket by default (DR-IF10)"
    assert send(p, cmd="abort")["ok"]
    assert send(p, cmd="state")["state"]["screen"] == "menu"
    assert send(p, cmd="quit")["ok"]
    assert p.wait(timeout=10) == 0
    assert "ERROR" not in p.stderr.read()
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    kinds = [e["kind"] for e in events]
    assert kinds[0] == "log_start"
    for k in ("t_sel", "t_play", "readiness", "ui_presented"):
        assert k in kinds, (k, kinds)
    sel = next(e for e in events if e["kind"] == "t_sel")
    assert sel["song"] == "tone-440" and sel["rep"] == 1
    assert kinds.index("t_sel") < kinds.index("t_play")


def test_ui_input_path_switches_locale_through_settings(tmp_path):
    # the same commands the controller/keyboard produce: down, select (settings), select (locale)
    p, _ = start(tmp_path)
    for c in ({"cmd": "navigate", "dir": "down"}, {"cmd": "select"}, {"cmd": "select"}):
        assert send(p, **c)["ok"]
    st = send(p, cmd="state")["state"]
    assert (st["screen"], st["locale"]) == ("settings", "en")
    send(p, cmd="quit")
    assert p.wait(timeout=10) == 0


# --- i18n (DR-IF15, DR-AP07/KPI-09 check) -------------------------------------------------


def read_po(path: Path) -> list[dict]:
    entries, cur = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("msgid ") and line != 'msgid ""':
            cur = json.loads(line[6:])
        elif line.startswith("msgstr ") and cur is not None:
            entries.append({"id": cur, "text": json.loads(line[7:])})
            cur = None
    return entries


def test_catalogues_are_complete_and_scene_has_no_user_facing_literal():
    cats = {loc: read_po(PROJECT / "i18n" / f"{loc}.po") for loc in ("de", "en")}
    strings = []
    for f in sorted(PROJECT.rglob("*.gd")):
        src = f.read_text(encoding="utf-8")
        for lit in re.findall(r'"([A-Z][A-Z0-9_]+)"', src):
            strings.append({"kind": "user-facing", "id": lit, "where": f.name})
        for m in re.finditer(r'\b(?:text|tooltip_text|title|placeholder_text)\s*=\s*"([^"]*)"', src):
            strings.append({"kind": "user-facing", "literal": m.group(1), "where": f.name})
    # the song list shows reason codes of unusable songs as catalogue ids chosen at run time
    strings += [{"kind": "user-facing", "id": e["id"]} for e in cats["en"] if e["id"].startswith(("LIB-", "RC-"))]
    for f in sorted(PROJECT.rglob("*.tscn")):
        for m in re.finditer(r'^\s*(?:text|tooltip_text|title)\s*=\s*"([^"]*)"', f.read_text(), re.M):
            strings.append({"kind": "user-facing", "literal": m.group(1), "where": f.name})
    # ids referenced through constants resolve to catalogue ids; internal ids ("menu", ...) are lowercase
    findings = i18ncheck.check({"catalogues": cats, "strings": strings}, scope=("de", "en"))
    assert findings == []
    assert len(cats["de"]) == len(cats["en"]) > 5


def sync_song_files(tmp_path):
    """DS-FIX sync song: classic .txt (committed fixture) + generated click audio and markers."""
    fixtures.write_audio_set(tmp_path)
    shutil.copy(ROOT / "tests" / "fixtures" / "txt" / "sync-song" / "input.txt", tmp_path / "sync-song.txt")
    return tmp_path / "sync-song.txt", json.loads((tmp_path / "sync-song.markers.json").read_text())


def test_sync_song_plays_end_to_end_and_tl_k7_first_value(tmp_path):
    """WP-M1-54: song read through the song model, shown from the audio clock, presentation
    events and trace logged; TL-K7 first value from the trace (no threshold at L1)."""
    txt, markers = sync_song_files(tmp_path)
    trace = tmp_path / "trace.jsonl"
    p, log = start(tmp_path, f"--usn-song={txt}", f"--usn-present-trace={trace}")
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    deadline = time.time() + 60
    while send(p, cmd="state")["state"]["playing"]:
        assert time.time() < deadline, "song did not end"
        time.sleep(0.25)
    st = send(p, cmd="state")["state"]
    assert st["screen"] == "play" and st["song"]["notes"] == 10 and st["song_error"] is None
    assert st["clock_ms"] >= markers["markers"][-1]["time_s"] * 1000  # played to the end
    assert send(p, cmd="quit")["ok"] and p.wait(timeout=10) == 0
    assert "ERROR" not in p.stderr.read()
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    kinds = [e["kind"] for e in events]
    assert kinds.count("note_shown") == 10 and kinds.count("line_shown") == 1
    assert kinds.index("t_sel") < kinds.index("t_play") and "xrun" not in kinds
    assert any(e["kind"] == "readiness" and e["state"] == "song.end" for e in events)
    assert all("Synthetic" not in line for line in log.read_text().splitlines()), "no titles in the log"
    text = trace.read_text()
    assert presentcontract.validate(text) == []
    head = json.loads(text.splitlines()[0])
    onsets = [head["song_origin_ms"] / 1000 + m["time_s"] for m in markers["markers"]]
    k7 = presentcontract.tl_k7(text, onsets, "F")
    assert k7["verdict"] != "invalid" and k7["matched"] == len(onsets) and not k7["missing"], k7
    print("TL-K7 first value:", {k: k7[k] for k in ("max_abs_offset_ms", "slope_ms_per_min", "accumulated_drift_ms", "jitter_ms", "verdict")})


def test_unloadable_song_is_refused_with_a_code(tmp_path):
    txt, _ = sync_song_files(tmp_path)
    (tmp_path / "sync-song.wav").unlink()
    p, _ = start(tmp_path, f"--usn-song={txt}")
    assert send(p, cmd="select")["ok"]
    assert send(p, cmd="start") == {"ok": False, "error": "audio-unreadable"}
    assert send(p, cmd="state")["state"]["song_error"] == "audio-unreadable"
    send(p, cmd="quit")
    assert p.wait(timeout=10) == 0
