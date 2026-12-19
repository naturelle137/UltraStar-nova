# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Cache eviction in the running product (DR-HW08, ADR-0042, WP-M5-06): a byte budget as a setting,
the oldest prepared results removed on demand after a confirmation, an evicted song shown as not
prepared and prepared again, then sung and scored as before. Real worker and synthetic audio (as
test_prepare.py); the policy itself is covered by the Rust scenarios and the parity fixture.
"""

import json
import os
import subprocess
import tempfile

import pytest

from test_headless import PROJECT, godot, send, start
from test_prepare import hermetic, library, sung_take, tune_wav, wait_verdict  # noqa: F401 (hermetic is autouse)
from test_settings import TOPICS, settings
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen

BUDGET = "library.storage_budget"
PROBE = PROJECT.parent / "tests" / "storage_probe.gd"
NAV = lambda d: {"cmd": "navigate", "dir": d}  # noqa: E731


def state(p):
    return send(p, cmd="state")["state"]


def to_settings_row(p, row):
    """From wherever the menu is: Settings, the topic of `row`, the row (user flow, no shortcut)."""
    for _ in range(12):
        if state(p)["screen"] == "menu":
            break
        assert send(p, cmd="abort")["ok"]
    for _ in range(6):
        if state(p)["focus"] == "settings":
            break
        assert send(p, **NAV("down"))["ok"]
    assert send(p, cmd="select")["ok"]
    at = next(i for i, (_, rows) in enumerate(TOPICS) if row in rows)
    for _ in range(at):
        assert send(p, **NAV("down"))["ok"]
    assert send(p, cmd="select")["ok"]
    for _ in range(dict(TOPICS)[TOPICS[at][0]].index(row)):
        assert send(p, **NAV("down"))["ok"]
    assert state(p)["focus"] == row


def prepared_store(tmp_path):
    return tmp_path / "cfg" / "prepared"


def entries(tmp_path):
    store = prepared_store(tmp_path)
    return sorted(d.name for d in store.iterdir() if d.is_dir() and len(d.name) == 16) if store.is_dir() else []


def prepare_one(p, root):
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    r, _ = wait_verdict(p)
    assert r["state"] == "playable-reduced", r


def test_budget_row_steps_persists_and_defaults_to_no_eviction(tmp_path):
    p, _ = start(tmp_path)
    st = state(p)
    assert st["storage_budget"] is None and st["storage"] is None
    to_settings_row(p, "storage-budget")
    assert send(p, cmd="select")["ok"]
    assert state(p)["storage_budget"] == 1_000_000_000
    assert send(p, cmd="select")["ok"] and send(p, **NAV("left"))["ok"] and send(p, **NAV("left"))["ok"]
    assert state(p)["storage_budget"] is None  # off again: the default
    assert send(p, cmd="setting", key="storage-budget", value="123456")["ok"]
    assert send(p, cmd="setting", key="storage-budget", value="-1") == {"ok": False, "error": "unsupported-value"}
    quit_clean(p)
    assert settings(tmp_path)[BUDGET] == 123456
    p, _ = start(tmp_path)
    assert state(p)["storage_budget"] == 123456
    assert send(p, cmd="setting", key="storage-budget", value="off")["ok"]
    quit_clean(p)
    assert settings(tmp_path)[BUDGET] is None


def test_without_a_budget_nothing_is_ever_removed(tmp_path):
    root = library(tmp_path)
    p, _ = start(tmp_path)
    prepare_one(p, root)
    (key,) = entries(tmp_path)
    usage = json.loads((prepared_store(tmp_path) / "usage.json").read_text())
    rec = usage["entries"][key]
    assert rec["last_use"] > 1e9 and rec["audio"].endswith("Testers - Plain Tune.wav")
    to_settings_row(p, "free-space")
    assert send(p, cmd="select")["ok"]
    dialog = state(p)["storage"]
    assert dialog["budget"] is None and dialog["plan"] is None and dialog["done"] is None
    assert send(p, cmd="select")["ok"] and state(p)["storage"] is None  # confirm only closes it
    assert entries(tmp_path) == [key]
    quit_clean(p)


def test_free_space_shows_the_plan_asks_then_removes_and_the_song_is_prepared_again(tmp_path):
    root = library(tmp_path)
    wav = root / "Testers - Plain Tune.wav"
    before = wav.read_bytes()
    p, _ = start(tmp_path, f"--usn-mic={sung_take(tmp_path)}")
    prepare_one(p, root)
    (key,) = entries(tmp_path)
    size = sum(f.stat().st_size for f in (prepared_store(tmp_path) / key).rglob("*") if f.is_file())
    assert size > 0
    assert send(p, cmd="setting", key="storage-budget", value="1")["ok"]
    to_settings_row(p, "free-space")
    # the song just prepared is the one in the store, not in use and not queued: the plan names it
    assert send(p, cmd="select")["ok"]
    dialog = state(p)["storage"]
    assert dialog["error"] is None and dialog["plan"], dialog
    assert [i["key"] for i in dialog["plan"]["evict"]] == [key]
    assert (dialog["plan"]["freed_bytes"], dialog["plan"]["evict"][0]["reason"]) == (size, "lru")
    assert dialog["names"] == ["Testers - Plain Tune"] and dialog["plan"]["attainable"]
    assert entries(tmp_path) == [key], "showing the plan removes nothing"
    # cancel: closed, nothing removed
    assert send(p, cmd="abort")["ok"] and state(p)["storage"] is None and entries(tmp_path) == [key]
    # confirm: removed
    assert send(p, cmd="select")["ok"] and send(p, cmd="select")["ok"]
    done = state(p)["storage"]
    assert done["done"] == {"removed": 1, "freed_bytes": size, "failed": 0} and done["plan"] is None
    assert entries(tmp_path) == [] and wav.read_bytes() == before, "the source audio is never touched"
    assert send(p, cmd="select")["ok"] and state(p)["storage"] is None
    assert not (prepared_store(tmp_path) / "evict.journal.json").exists()
    # the song list shows it as not prepared, with the offer to prepare it again
    open_songs_again(p)
    s = wait_ready(p)
    assert s["rows"][0]["reason"] == "SONG_NOT_PREPARED" and s["readiness"]["state"] == "not-prepared"
    assert send(p, cmd="select")["ok"]
    r, _ = wait_verdict(p)
    assert r["state"] == "playable-reduced"
    assert entries(tmp_path) == [key], "the same song gets the same entry"
    # and it plays and scores as before
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "play")
    st = wait_screen(p, "result")
    assert st["score"]["points"] > 0 and (st["score"]["mode"], st["score"]["rule"]) == ("contour", "1-contour")
    quit_clean(p)


def open_songs_again(p):
    for _ in range(12):
        if state(p)["screen"] == "menu":
            break
        assert send(p, cmd="abort")["ok"]
    open_songs(p)


def test_a_budget_evicts_after_a_preparation_but_keeps_the_song_just_prepared(tmp_path):
    root = library(tmp_path)
    tune_wav(root / "Testers - Second Tune.wav")
    p, _ = start(tmp_path)
    assert send(p, cmd="setting", key="storage-budget", value="1")["ok"]
    prepare_one(p, root)
    assert len(entries(tmp_path)) == 1, "a result is never evicted the moment it is made"
    assert send(p, **NAV("down"))["ok"] and send(p, cmd="select")["ok"]
    wait_verdict(p)
    # the second preparation made room by removing the first (the older use), never itself
    assert len(entries(tmp_path)) == 1
    s = state(p)["songs"]
    assert [r["prepared"] for r in s["rows"]] == [False, True], s["rows"]
    quit_clean(p)


def test_an_interrupted_removal_is_finished_at_start_and_a_symlink_is_left_alone(tmp_path):
    store = prepared_store(tmp_path)
    store.mkdir(parents=True)
    outside = tmp_path / "keep"
    outside.mkdir()
    (outside / "song.wav").write_bytes(b"audio")
    half = store / ".evict-0123456789abcdef"
    half.mkdir()
    (half / "song.txt").write_text("x")
    (store / "0123456789abcdee").symlink_to(outside)
    (store / "evict.journal.json").write_text(json.dumps({"schema": "usn.store-evict/0", "keys": ["0123456789abcdee", "../keep"]}))
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(tmp_path / "songs"))["ok"] is True
    assert send(p, cmd="setting", key="storage-budget", value="1")["ok"]
    quit_clean(p)
    assert not half.exists()
    assert (outside / "song.wav").read_bytes() == b"audio" and (store / "0123456789abcdee").is_symlink()


@pytest.mark.parametrize("value", ["", "x", "1e3", "1.5"])
def test_budget_values_must_be_whole_bytes(tmp_path, value):
    p, _ = start(tmp_path)
    assert send(p, cmd="setting", key="storage-budget", value=value) == {"ok": False, "error": "unsupported-value"}
    quit_clean(p)
    assert not (tmp_path / "cfg").exists()


def test_the_dialog_fits_in_its_longest_state_in_both_languages_and_window_sizes():
    """Real main scene, real containers: the longest text (ten songs, budget not reached) stays in its
    area above the entries, readable at 32 px; a text area of 520 px (the first layout) fails this."""
    out = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
         f"--usn-config-dir={tempfile.mkdtemp(dir=os.environ.get('TMPDIR'))}"],
        capture_output=True, text=True, timeout=120)
    assert "SCRIPT ERROR" not in out.stderr and "ERROR" not in out.stderr.replace("ERROR: Can't", ""), out.stderr[-2000:]
    cases = json.loads(next(x for x in out.stdout.splitlines() if x.startswith("STORAGE "))[8:])
    assert len(cases) == 4
    for c in cases:
        where = f"{c['locale']} {c['res']}: {c}"
        assert c["visible"], where
        assert c["need"] <= c["area"], where  # no line is cut off
        assert c["bottom"] <= c["list_top"], where  # and none reaches the entries
        assert c["font"] >= 24 and c["width"] <= c["panel_width"], where
