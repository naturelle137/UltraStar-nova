# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Locale and song folder survive a restart (DR-SUB09, DR-IF10, ML-C4). Every run gets its own
config directory under tmp_path; the real user configuration is never read or written.
"""

import json
import os
import stat

import pytest
from usn import eventlog

from test_headless import send, start


def run(tmp_path, *cmds):
    """Start, send the commands, return their replies and the final state, then quit."""
    (tmp_path / "events.jsonl").unlink(missing_ok=True)  # one event log per run
    p, log = start(tmp_path)
    replies = [send(p, **c) for c in cmds]
    state = send(p, cmd="state")["state"]
    assert send(p, cmd="quit")["ok"]
    assert p.wait(timeout=10) == 0
    assert "ERROR" not in p.stderr.read()
    events, errors = eventlog.read(log.read_text())
    assert errors == []
    return replies, state, [e.get("state") for e in events if e["kind"] == "readiness"]


def test_defaults_without_files(tmp_path):
    _, st, ready = run(tmp_path)
    assert (st["locale"], st["folder"]) == ("de", None)
    assert not any(r.startswith("prefs.") for r in ready)
    assert not (tmp_path / "cfg").exists()  # nothing is written until something changes


def test_control_commands_are_restored_after_restart(tmp_path):
    cmds = [
        {"cmd": "setting", "key": "locale", "value": "en"},
        {"cmd": "folder", "path": "/songs"},
    ]
    replies, _, _ = run(tmp_path, *cmds)
    assert all(r["ok"] for r in replies)
    _, st, _ = run(tmp_path)
    assert (st["locale"], st["folder"]) == ("en", "/songs")
    assert json.loads((tmp_path / "cfg" / "settings.json").read_text())["language"] == "en"


def test_ui_input_locale_is_restored_after_restart(tmp_path):
    ui = [{"cmd": "navigate", "dir": "down"}, {"cmd": "select"}, {"cmd": "select"}, {"cmd": "select"}]
    _, st, _ = run(tmp_path, *ui)
    assert st["locale"] == "en"
    _, st, _ = run(tmp_path)
    assert st["locale"] == "en"


def test_invalid_values_are_rejected_and_never_stored(tmp_path):
    replies, st, _ = run(
        tmp_path,
        {"cmd": "setting", "key": "locale", "value": "xx"},
        {"cmd": "folder", "path": "relative/dir"},
        {"cmd": "folder", "path": ""},
    )
    assert [r["error"] for r in replies] == ["unsupported-locale", "invalid-folder", "invalid-folder"]
    assert (st["locale"], st["folder"]) == ("de", None)
    assert not (tmp_path / "cfg").exists()


def test_damaged_files_give_defaults_event_and_stay_untouched(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "settings.json").write_bytes(b"{")
    (cfg / "song-folder.json").write_bytes(b"garbage")
    replies, st, ready = run(
        tmp_path,
        {"cmd": "setting", "key": "locale", "value": "en"},
        {"cmd": "folder", "path": "/songs"},
    )
    assert all(r["ok"] for r in replies)  # the app keeps working
    assert (st["locale"], st["folder"]) == ("en", "/songs")
    assert "prefs.settings-damaged" in ready and "prefs.folder-damaged" in ready
    assert (cfg / "settings.json").read_bytes() == b"{"
    assert (cfg / "song-folder.json").read_bytes() == b"garbage"


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores directory permissions")
def test_read_only_config_directory_neither_crashes_nor_blocks(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    cfg.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        replies, st, ready = run(
            tmp_path,
            {"cmd": "setting", "key": "locale", "value": "en"},
            {"cmd": "folder", "path": "/songs"},
        )
    finally:
        cfg.chmod(stat.S_IRWXU)
    assert all(r["ok"] for r in replies)
    assert (st["locale"], st["folder"]) == ("en", "/songs")
    assert "prefs.folder-write-failed" in ready
    assert list(cfg.iterdir()) == []
