# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The key of a song (#862): the picker opens on the focused song, left/right change it by one
semitone between -6 and +6, the song remembers it in `song-keys.json` beside the settings, confirm
sings the song in that key, and the song folder is never changed. Synthetic song and tone from
FFmpeg; no corpus, no committed media."""

import hashlib
import json
import subprocess

import pytest
from test_headless import PROJECT, godot, send, start
from test_players import write_players
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen

TXT = "#VERSION:1.0.0\n#TITLE:Tune\n#ARTIST:Fixture\n#AUDIO:a.wav\n#BPM:240\n#GAP:0\n: 0 8 0 la\n: 8 8 4 la\n- 16\n: 20 8 7 la\nE\n"


def song(root):
    d = root / "Fixture - Tune"
    d.mkdir(parents=True)
    (d / "song.txt").write_text(TXT)
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
         "sine=frequency=261.6:sample_rate=48000:duration=3", "-ac", "2", str(d / "a.wav")],
        check=True,
    )
    return d


def digest(d):
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(d.iterdir())}


def pick(p):
    return send(p, cmd="state")["state"]["songs"]["key_pick"]


def test_the_key_is_chosen_remembered_and_sung_and_the_song_folder_stays_as_it_was(tmp_path):
    root = tmp_path / "songs"
    d = song(root)
    before = digest(d)
    p, log = start(tmp_path)
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    assert pick(p) is None
    assert send(p, cmd="key")["ok"]
    assert (pick(p)["key"], pick(p)["min"], pick(p)["max"]) == (0, -6, 6)
    # left/right: one semitone, stops at the ends
    for _ in range(8):
        send(p, cmd="navigate", dir="right")
    assert pick(p)["key"] == 6 and send(p, cmd="navigate", dir="right") == {"ok": False, "error": "key-limit"}
    for _ in range(12):
        assert send(p, cmd="navigate", dir="left")["ok"]
    assert pick(p)["key"] == -6
    assert send(p, cmd="key", value=3)["ok"] and pick(p)["key"] == 3
    assert send(p, cmd="key", value=9) == {"ok": False, "error": "key-out-of-range"}
    # the list is not driven while the picker is open; cancel closes it, the key stays
    assert send(p, cmd="page", dir="down") == {"ok": False, "error": "choice-open"}
    assert send(p, cmd="abort")["ok"] and pick(p) is None
    assert json.loads((tmp_path / "cfg" / "song-keys.json").read_text())["keys"] == {"Fixture - Tune": 3}
    rows = send(p, cmd="state")["state"]["songs"]["rows"]
    assert rows[0]["key"] == 3
    # confirm in the picker sings the song in its key
    assert send(p, cmd="key")["ok"] and pick(p)["key"] == 3
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert st["song"]["key"] == 3 and st["load_error"] is None and st["song"]["notes"] == 3
    assert send(p, cmd="abort")["ok"]
    quit_clean(p)
    assert digest(d) == before, "the song folder is never changed"
    # a new session reads the key again: the song starts in it without the picker
    p, log = start(tmp_path)
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    assert wait_screen(p, "play")["song"]["key"] == 3
    assert send(p, cmd="abort")["ok"]
    # key 0 is the original: the entry is forgotten
    assert send(p, cmd="key", value=0)["ok"] and send(p, cmd="abort")["ok"]
    assert json.loads((tmp_path / "cfg" / "song-keys.json").read_text())["keys"] == {}
    assert send(p, cmd="select")["ok"]
    assert wait_screen(p, "play")["song"]["key"] == 0
    quit_clean(p)
    assert digest(d) == before


@pytest.mark.parametrize("names", [["Ana"], ["Ana", "Ben"]])
def test_the_right_stick_opens_the_picker_with_and_without_turns_and_the_hint_names_it(tmp_path, names):
    """Every standard pad has the right stick: no Share button needed, alone or taking turns."""
    root = tmp_path / "songs"
    song(root)
    write_players(tmp_path, names)
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROJECT.parent / "tests" / "key_probe.gd"), "--",
         "--usn-audio=null", "--usn-skip-start", "--usn-lang=de", f"--usn-config-dir={tmp_path / 'cfg'}", f"--usn-lib={root}"],
        capture_output=True, text=True, timeout=300)
    line = next((x for x in r.stdout.splitlines() if x.startswith("KEY ")), None)
    assert line and "SCRIPT ERROR" not in r.stderr, r.stdout + r.stderr
    out = json.loads(line[4:])
    assert out["takes_turns"] == (len(names) > 1)
    assert out["hint"] == [True, True, "RS \u25bc"]
    assert (out["opened_by_l3"], out["opened"]) == (False, True)
    assert (out["key_after_right"], out["key_after_left"]) == (3, -5)
    assert out["playing"] and out["song_key"] == -3 and out["title"].endswith("Tonart \u22123")


def test_a_damaged_key_store_is_kept_and_the_song_plays_in_its_own_key(tmp_path):
    root = tmp_path / "songs"
    song(root)
    (tmp_path / "cfg").mkdir()
    (tmp_path / "cfg" / "song-keys.json").write_text("{broken")
    p, log = start(tmp_path)
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="key")["ok"]
    assert send(p, cmd="navigate", dir="right") == {"ok": False, "error": "store-damaged"}
    assert send(p, cmd="select")["ok"] and wait_screen(p, "play")["song"]["key"] == 0
    quit_clean(p)
    assert (tmp_path / "cfg" / "song-keys.json").read_text() == "{broken"
    assert "song-keys.damaged" in log.read_text()
