# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Mood of the songs (#865) on the real product path: the game measures the songs of its list in the
background through `<worker> mood-features`, offers the facet, filters by it, keeps the player's
choice beside the settings and never writes into the song folder. The worker is a stand-in that
reads the PCM the game pipes to it and answers by its loudness; the features themselves are tested
in product/prep/tests/test_mood.py, the rules in usn-library. Synthetic audio only."""

import hashlib
import json
import math
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

import pytest

from test_headless import PROJECT, godot, send, start
from test_songlist import open_songs, quit_clean, songs, wait_ready, wait_screen

MOODS = ["energetic", "calm", "romantic", "rebellious", "happy"]
# features of a loud and of a quiet song, as far apart as the rules can tell
LOUD = {"loudness_db": -8, "dynamics_db": 8, "centroid_hz": 3200, "high_share": 0.3, "onset_rate": 6.5,
        "flux": 0.9, "mode": -0.1, "tempo_bpm": 150, "pulse": 0.6}
QUIET = {"loudness_db": -30, "dynamics_db": 25, "centroid_hz": 900, "high_share": 0.02, "onset_rate": 1.0,
         "flux": 0.1, "mode": 0.05, "tempo_bpm": 70, "pulse": 0.1}

WORKER = f"""
import json, os, struct, sys, time
args = sys.argv[1:]
if args[:1] != ["mood-features"]:
    sys.exit(1)
data = sys.stdin.buffer.read()
with open(os.environ["MOOD_CALLS"], "a") as f:
    f.write("start %d\\n" % os.getpid())
time.sleep(float(os.environ.get("MOOD_SLEEP", "0")))
peak = max(map(abs, struct.unpack("<%dh" % (len(data) // 2), data[: len(data) // 2 * 2])), default=0)
found = {LOUD!r} if peak > 8000 else {QUIET!r}
answer = {{"schema": "usn.mood-features/1", "features": found if peak else None}}
if "--model-dir" in args:
    answer["embedding"] = [0.25] * 512
print(json.dumps(answer))
"""

NAMES = {"Anna - Laut": 0.8, "Bert - Leise": 0.05, "Cora - Auch Laut": 0.7, "Dora - Stumm": 0.0}


def make_library(root: Path) -> None:
    for name, level in NAMES.items():
        artist, title = name.split(" - ")
        d = root / name
        d.mkdir(parents=True)
        (d / "song.txt").write_text(
            f"#TITLE:{title}\n#ARTIST:{artist}\n#MP3:a.wav\n#BPM:240\n#GAP:0\n: 0 4 0 la\nE\n", encoding="utf-8")
        with wave.open(str(d / "a.wav"), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(b"".join(struct.pack("<hh", v, v) for v in (
                int(level * 32000 * math.sin(i * 0.06)) for i in range(44100 * 3))))


def tree(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}


@pytest.fixture
def library(tmp_path, monkeypatch):
    root = tmp_path / "songs"
    make_library(root)
    worker = tmp_path / "worker.py"
    worker.write_text(WORKER, encoding="utf-8")
    calls = tmp_path / "calls"
    calls.write_text("")
    monkeypatch.setenv("USN_PREP_CMD", f"{sys.executable} {worker}")
    monkeypatch.setenv("USN_MOOD_BACKGROUND", "on")
    monkeypatch.setenv("MOOD_CALLS", str(calls))
    return root, calls


def open_list(tmp_path, root):
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    assert send(p, cmd="setting", key="online-lyrics", value="off")["ok"]
    open_songs(p)
    wait_ready(p)
    return p


def rows(p):
    return {r["path"]: r for r in songs(p)["rows"]}


def wait_moods(p, names):
    end = time.time() + 60
    while True:
        r = rows(p)
        if all(r[n]["mood"] for n in names):
            return r
        assert time.time() < end, {n: r[n]["mood"] for n in r}
        time.sleep(0.05)


HEARD = [n for n, level in NAMES.items() if level]


def test_every_song_with_audio_gets_one_or_two_moods_and_the_filter_finds_it(tmp_path, library):
    root, calls = library
    before = tree(root)
    p = open_list(tmp_path, root)
    r = wait_moods(p, HEARD)
    assert all(1 <= len(r[n]["mood"]) <= 2 and set(r[n]["mood"]) <= set(MOODS) for n in HEARD), r
    assert r["Dora - Stumm"]["mood"] == []  # nothing to hear, nothing claimed
    assert r["Anna - Laut"]["mood"] == r["Cora - Auch Laut"]["mood"] != r["Bert - Leise"]["mood"]
    facet = songs(p)["facets"]["mood"]
    assert facet == [m for m in MOODS if any(m in r[n]["mood"] for n in HEARD)]
    for m in facet:
        assert send(p, cmd="filter", mood=[m])["ok"]
        assert set(rows(p)) == {n for n in HEARD if m in r[n]["mood"]}, m
        assert songs(p)["filter"]["mood"] == [m]
    assert send(p, cmd="filter")["ok"]
    cache_file = tmp_path / "cfg" / "library-index" / "mood-features.json"
    end = time.time() + 30
    while not cache_file.exists() or set(json.loads(cache_file.read_text())["songs"]) != set(NAMES):
        assert time.time() < end, "the finished pass was not saved"
        time.sleep(0.05)
    assert json.loads(cache_file.read_text())["songs"]["Dora - Stumm"]["features"] is None
    assert tree(root) == before, "the song folder is never written"
    quit_clean(p)
    # a second start reads the cache: no song is measured again
    calls.write_text("")
    p = open_list(tmp_path, root)
    assert wait_moods(p, HEARD)["Anna - Laut"]["mood"] == r["Anna - Laut"]["mood"]
    time.sleep(1.0)
    assert calls.read_text() == ""
    quit_clean(p)


def test_songs_are_measured_again_once_the_embedding_model_is_installed(tmp_path, library, monkeypatch):
    """#914: the embedding comes without a click as soon as the Whisper base model is there."""
    root, calls = library
    models = tmp_path / "models"
    monkeypatch.setenv("USN_MODEL_DIR", str(models))
    cache_file = tmp_path / "cfg" / "library-index" / "mood-features.json"

    def measured(with_model: bool) -> dict:
        p = open_list(tmp_path, root)
        end = time.time() + 60
        # saved when the pass ends: every song, measured as asked (silence is not taken again)
        while not (cache_file.exists() and (songs := json.loads(cache_file.read_text())["songs"]).keys() == NAMES.keys()
                   and all(songs[n]["model"] is with_model for n in HEARD)):
            rows(p)  # the game runs on
            assert time.time() < end
            time.sleep(0.05)
        time.sleep(1.0)
        quit_clean(p)
        return json.loads(cache_file.read_text())["songs"]

    assert all(v["embedding"] is None and v["model"] is False for v in measured(False).values())
    model = models / "whisper-base-ct2" / "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66" / "model.bin"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"stand-in")
    calls.write_text("")
    cache = measured(True)
    assert len(calls.read_text().splitlines()) == len(HEARD)
    assert all(cache[n]["model"] and len(cache[n]["embedding"]) == 512 for n in HEARD)
    calls.write_text("")
    measured(True)
    assert calls.read_text() == "", "measured once with the model"


def test_the_player_changes_a_songs_mood_and_it_stays_beside_the_settings(tmp_path, library):
    root, _ = library
    before = tree(root)
    p = open_list(tmp_path, root)
    auto = wait_moods(p, HEARD)["Bert - Leise"]["mood"]
    assert send(p, cmd="mood", song="Bert - Leise", moods=["rebellious", "happy"]) == {"ok": True}
    assert rows(p)["Bert - Leise"]["mood"] == ["rebellious", "happy"]
    assert send(p, cmd="filter", mood=["rebellious"])["ok"] and "Bert - Leise" in rows(p)
    assert send(p, cmd="filter")["ok"]
    for bad in ([], ["sad"], ["calm", "happy", "romantic"], ["calm", "calm"]):
        assert send(p, cmd="mood", song="Bert - Leise", moods=bad)["ok"] is False, bad
    assert send(p, cmd="mood", song="Nobody - Nothing", moods=["calm"])["ok"] is False
    assert json.loads((tmp_path / "cfg" / "moods.json").read_text())["songs"] == {"Bert - Leise": ["rebellious", "happy"]}
    assert tree(root) == before
    quit_clean(p)
    p = open_list(tmp_path, root)
    assert wait_moods(p, HEARD)["Bert - Leise"]["mood"] == ["rebellious", "happy"]
    assert send(p, cmd="mood", song="Bert - Leise") == {"ok": True}  # back to automatic
    assert rows(p)["Bert - Leise"]["mood"] == auto
    assert json.loads((tmp_path / "cfg" / "moods.json").read_text())["songs"] == {}
    quit_clean(p)


def test_quitting_in_the_middle_of_a_pass_keeps_what_was_measured(tmp_path, library, monkeypatch):
    root, calls = library
    monkeypatch.setenv("MOOD_SLEEP", "0.3")
    p = open_list(tmp_path, root)
    wait_moods(p, HEARD[:1])
    quit_clean(p)
    cache = json.loads((tmp_path / "cfg" / "library-index" / "mood-features.json").read_text())
    assert HEARD[0] in cache["songs"]


def alive(pid: int) -> bool:
    try:
        return Path(f"/proc/{pid}/stat").read_text().split(") ")[-1][0] != "Z"
    except OSError:
        return False


def test_nothing_is_measured_while_a_song_is_sung(tmp_path, library, monkeypatch):
    """#865: the running analysis ends when a song starts, no other starts until it is over."""
    root, calls = library
    monkeypatch.setenv("MOOD_SLEEP", "30")
    p = open_list(tmp_path, root)
    end = time.time() + 60
    while not calls.read_text().startswith("start "):
        assert time.time() < end, "the pass never started"
        time.sleep(0.05)
    pid = int(calls.read_text().split()[1])
    assert alive(pid)
    assert send(p, cmd="select")["ok"]  # the focused song is sung
    wait_screen(p, "play")
    assert send(p, cmd="pause")["ok"]  # the short test song must not end while we watch
    end = time.time() + 10
    while alive(pid):
        assert time.time() < end, "the analysis went on during the song"
        time.sleep(0.05)
    started = calls.read_text()
    time.sleep(1.5)
    assert calls.read_text() == started, "an analysis started during the song"
    quit_clean(p)


def test_the_mood_picker_stays_with_its_song_when_the_filter_drops_it(tmp_path, library):
    """#865: unticking the filtered mood takes the song off the list; the picker keeps editing it."""
    root, _ = library
    with wave.open(str(root / "Plain - Tune.wav"), "wb") as w:  # not prepared: has no moods
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(bytes(16000))
    p, _ = start(tmp_path)
    assert send(p, cmd="setting", key="online-lyrics", value="off")["ok"]
    quit_clean(p)
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script",
         str(PROJECT.parent / "tests" / "mood_bind_probe.gd"), "--", "--usn-audio=null", "--usn-skip-start",
         f"--usn-config-dir={tmp_path / 'cfg'}", f"--usn-lib={root}"], capture_output=True, text=True, timeout=300)
    line = next((x for x in r.stdout.splitlines() if x.startswith("MOOD ")), None)
    assert line and "SCRIPT ERROR" not in r.stderr, r.stdout + r.stderr
    out = json.loads(line[5:])
    assert out["plain_listed"] and out["plain_picker"] is None, "no mood row for a song without moods"
    song = out["filtered"]["focused"]
    title = song.split(" - ")[1]
    assert title in out["opened"]["title"], out["opened"]
    for step in ("unticked", "again"):
        v = out[step]
        assert v["open"] and v["level"] == out["opened"]["level"] and title in v["title"], (step, v)
    assert song not in out["unticked"]["rows"] and out["unticked"]["focused"] != song, "the list moved on"
    assert out["want"] in out["moods"], "the second confirm ticked the same song again"
    assert list(json.loads((tmp_path / "cfg" / "moods.json").read_text())["songs"]) == [song]
    assert out["back"]["open"] and out["back"]["level"] != out["opened"]["level"]
