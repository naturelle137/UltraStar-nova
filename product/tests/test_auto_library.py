# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Auto-prepared songs as library items (WP-M4-07, DR-M21, ML-C6): a plain audio file takes its
title and artist from its tags, shows its readiness state, is found by search and filters like a
classic song, keeps its stored result across restart and rescan (key and bytes unchanged, no second
preparation), a reduced song can be started, a damaged entry offers instead of preparing silently.
Synthetic tones tagged by ffmpeg at test time and a stub worker; no corpus, no lyrics. The reduced
song is started and scored in contour mode (WP-M4-06).
"""

import hashlib
import subprocess
import time

import pytest
from test_headless import send, start
from test_prepare import wait_verdict
from test_songlist import open_songs, quit_clean, songs, wait_ready, wait_screen

FILES = {
    "blue.flac": ("Blue Moon", "The Fixtures"),
    "red.flac": ("Red Sun", "Other Band"),
    "plain.flac": ("", ""),
}


@pytest.fixture(autouse=True)
def hermetic(monkeypatch):
    monkeypatch.delenv("USN_MODEL_DIR", raising=False)


def tone(path, title, artist):
    meta = [
        x
        for k, v in (("title", title), ("artist", artist))
        if v
        for x in ("-metadata", f"{k}={v}")
    ]
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=330:duration=0.5",
        "-c:a",
        "flac",
        *meta,
        str(path),
    ]
    subprocess.run(cmd, check=True)


def stub_worker(tmp_path, monkeypatch):
    """A worker that counts its runs and reads the flags of its result from `flags`."""
    script = tmp_path / "worker.sh"
    script.write_text(f"""while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
echo run >> '{tmp_path / "runs"}'
flags=$(cat '{tmp_path / "flags"}')
mkdir -p "$out"
printf '#TITLE:t\\n#ARTIST:a\\n#LANGUAGE:English\\n#GENRE:Pop\\n#AUDIO:x.flac\\n#BPM:300\\n#GAP:0\\n: 0 4 0 la \\nE\\n' > "$out/song.txt"
echo '{{"schema":"usn.contour-ref/0","frames":[[0.0,261.626,null],[0.2,null,null]]}}' > "$out/contour.json"
echo '{{"pipeline":"usn-prep/8-contour","contour":{{"file":"contour.json"}},"duration_s":0.5,"note_coverage":[[0,4]],"flags":'"$flags"',"reason":null}}' > "$out/prep.json"
echo '{{"event":"done"}}'
""")
    (tmp_path / "flags").write_text("[]")
    monkeypatch.setenv("USN_PREP_CMD", f"sh {script}")


def runs(tmp_path):
    f = tmp_path / "runs"
    return len(f.read_text().splitlines()) if f.exists() else 0


def row(p, path):
    return next(r for r in songs(p)["rows"] if r["path"] == path)


def open_library(tmp_path, root, *args):
    p, _ = start(tmp_path, *args)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    return p


def store_bytes(tmp_path):
    return {
        e.parent.name: hashlib.sha256(e.read_bytes()).hexdigest()
        + str(e.stat().st_mtime_ns)
        for e in (tmp_path / "cfg" / "prepared").glob("*/prep.json")
    }


def test_auto_entries_are_library_items_that_keep_their_result(tmp_path, monkeypatch):
    stub_worker(tmp_path, monkeypatch)
    root = tmp_path / "songs"
    root.mkdir()
    for name, (title, artist) in FILES.items():
        tone(root / name, title, artist)
    mic = tmp_path / "mic.wav"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi",
        "-i", "sine=frequency=261.626:duration=1", str(mic),
    ], check=True)
    p = open_library(tmp_path, root, f"--usn-mic={mic}")
    blue, plain = row(p, "blue.flac"), row(p, "plain.flac")
    assert (blue["artist"], blue["title"], blue["tagged"], blue["state"]) == (
        "The Fixtures",
        "Blue Moon",
        True,
        "not-prepared",
    )
    assert (plain["artist"], plain["title"], plain["tagged"]) == ("", "plain", False)

    # prepared: one normal, one reduced
    assert send(p, cmd="search", query="fixtures moon")["ok"]
    assert [r["path"] for r in songs(p)["rows"]] == ["blue.flac"]
    assert send(p, cmd="select")["ok"]
    assert (
        wait_verdict(p)[0]["state"] == "playable-reduced"
    )  # every contour-scored result is reduced
    (tmp_path / "flags").write_text('["lyrics-free"]')
    assert send(p, cmd="search", query="red sun")["ok"]
    assert send(p, cmd="select")["ok"]
    assert wait_verdict(p)[0]["state"] == "playable-reduced"
    assert runs(tmp_path) == 2
    quit_clean(p)
    kept = store_bytes(tmp_path)
    assert len(kept) == 2

    # restart: state, verdict and result stay; nothing is prepared or rewritten; search and filters find them
    p = open_library(tmp_path, root, f"--usn-mic={mic}")
    assert {
        r["path"]: (r["state"], r["valid"]) for r in songs(p)["rows"] if r["audio_only"]
    } == {
        "plain.flac": ("not-prepared", False),
        "red.flac": ("playable-reduced", True),
        "blue.flac": ("playable-reduced", True),
    }
    assert row(p, "red.flac")["flags"] == ["lyrics-free", "SCORING_CONTOUR"]
    # the reduced scoring mode (WP-M4-06) is part of the row, also for a plain file after restart
    assert row(p, "red.flac")["contour"] and row(p, "blue.flac")["contour"]
    assert not row(p, "plain.flac")["contour"]
    assert row(p, "blue.flac")["flags"] == ["SCORING_CONTOUR"]
    assert send(p, cmd="filter", language=["english"])["ok"]
    assert {r["path"] for r in songs(p)["rows"]} == {"blue.flac", "red.flac"}
    assert send(p, cmd="search", query="fixtures")["ok"]
    assert [r["path"] for r in songs(p)["rows"]] == ["blue.flac"]
    assert send(p, cmd="filter")["ok"] and send(p, cmd="search", query="")["ok"]
    assert runs(tmp_path) == 2 and store_bytes(tmp_path) == kept

    # the reduced song can be started; leaving it returns to the list
    assert send(p, cmd="search", query="red sun")["ok"]
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "play")
    result = wait_screen(p, "result")  # the 0.5 s tone ends on its own
    assert result["score"]["mode"] == "contour"  # scored by contour, not by notes
    assert result["score"]["points"] > 0
    assert send(p, cmd="abort")["ok"]
    wait_screen(p, "songs")
    quit_clean(p)

    # a damaged entry offers; it is not prepared silently and cannot be started
    entry = next(e for e in (tmp_path / "cfg" / "prepared").glob("*/prep.json"))
    entry.write_bytes(b"{")
    p = open_library(tmp_path, root)
    hit = [
        r
        for r in songs(p)["rows"]
        if r["audio_only"] and r["state"] == "fallback-offered"
    ]
    assert len(hit) == 1 and hit[0]["reason"] == "CACHE_CORRUPT" and not hit[0]["valid"]
    assert "RETRY" in hit[0]["offers"]
    assert send(p, cmd="search", query=hit[0]["title"])["ok"]
    assert songs(p)["readiness"]["state"] == "fallback-offered"
    assert send(p, cmd="state")["state"]["screen"] == "songs"
    time.sleep(0.3)
    assert runs(tmp_path) == 2
    quit_clean(p)
