# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""An unprepared plain audio file is sung at once (#828): the choice "sing now / prepare", the
original audio with its lyrics line by line from an embedded `SYLT` tag or a sidecar `.lrc`, a hint
without line times, no score and no result, the preparation queued only after the song, and the
second play a normal scored song. Synthetic audio from FFmpeg and a stub worker; no committed media.
"""

import struct
import subprocess
import time

import pytest

from test_headless import send, start
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen

SECONDS = 4
STUB = """while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
echo '{"event":"progress","stage":"pitch","progress":0.5}'
sleep 3
mkdir -p "$out"
printf '#TITLE:t\\n#ARTIST:a\\n#AUDIO:x.wav\\n#BPM:300\\n#GAP:0\\n: 0 4 0 la \\nE\\n' > "$out/song.txt"
echo '{"schema":"usn.contour-ref/0","frames":[]}' > "$out/contour.json"
echo '{"pipeline":"usn-prep/8-contour","contour":{"file":"contour.json"},"duration_s":4,"note_coverage":[[0,4]],"flags":[]}' > "$out/prep.json"
echo '{"event":"done"}'
"""


def encode(path, args=()):
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi"]
        + ["-i", f"sine=frequency=330:sample_rate=44100:duration={SECONDS}", "-ac", "2", *args, str(path)],
        check=True,
    )


def id3_sylt(lines):
    """An ID3v2.3 tag with one SYLT frame (UTF-8, milliseconds, lyrics), one entry per line."""
    body = b"\x03eng\x02\x01\x00"
    for ms, text in lines:
        body += text.encode() + b"\x00" + struct.pack(">I", ms)
    frame = b"SYLT" + struct.pack(">I", len(body)) + b"\x00\x00" + body
    size = len(frame) + 32  # padding
    syncsafe = bytes([(size >> 21) & 0x7F, (size >> 14) & 0x7F, (size >> 7) & 0x7F, size & 0x7F])
    return b"ID3\x03\x00\x00" + syncsafe + frame + bytes(32)


@pytest.fixture
def library(tmp_path, monkeypatch):
    stub = tmp_path / "worker.sh"
    stub.write_text(STUB)
    monkeypatch.setenv("USN_PREP_CMD", f"sh {stub}")
    root = tmp_path / "songs"
    root.mkdir()
    # three plain files: line times in a tag, line times in an .lrc, no text at all
    encode(root / "A Tagged.mp3", ["-c:a", "libmp3lame", "-write_id3v2", "0"])
    mp3 = root / "A Tagged.mp3"
    mp3.write_bytes(id3_sylt([(500, "First tagged line"), (2000, "Second tagged line")]) + mp3.read_bytes())
    encode(root / "B Sidecar.wav")
    (root / "B Sidecar.lrc").write_text("[ar:X]\n[00:00.50]First lrc line\n[00:02.00]Second lrc line\n")
    encode(root / "C Bare.flac", ["-c:a", "flac"])
    return root


def focus(p, name):
    """Move the list focus to the row whose path is `name`."""
    for _ in range(10):
        if (s := send(p, cmd="state")["state"]["songs"])["rows"][s["focus"] % 10]["path"] == name:
            return s
        assert send(p, cmd="navigate", dir="down")["ok"]
    raise AssertionError(f"{name} not found")


def choose(p, name):
    """Select the unprepared file `name`: the choice opens, nothing is queued."""
    focus(p, name)
    assert send(p, cmd="select")["ok"]
    s = send(p, cmd="state")["state"]["songs"]
    assert s["choice"]["path"] == name and s["choice"]["focus"] == 0 and s["choice"]["options"] == ["sing-now", "prepare"], s["choice"]
    assert s["preparation"] is None
    return s


@pytest.mark.parametrize("name,source,lines", [("A Tagged.mp3", "tag", 2), ("B Sidecar.wav", "lrc", 2), ("C Bare.flac", None, 0)])
def test_the_song_is_sung_at_once_without_score_and_prepared_afterwards(tmp_path, library, name, source, lines):
    p, log = start(tmp_path)
    assert send(p, cmd="folder", path=str(library))["ok"]
    open_songs(p)
    wait_ready(p)
    choose(p, name)
    t0 = time.time()
    assert send(p, cmd="select")["ok"]  # "sing now" is the default
    st = wait_screen(p, "play")
    assert time.time() - t0 < 3.0, "the song starts within 3 s"
    assert st["sing_along"] == {"lines": lines, "source": source, "synced": lines > 0}, st["sing_along"]
    assert st["song"]["notes"] == (lines or 1) and st["song"]["audio_frames"] > SECONDS * 48_000 - 4800
    assert st["songs"]["preparation"] is None, "never prepared during the song"
    assert st["live_points"] in (None, -1, 0) and st["mic"] is None, "nothing is scored or listened to"
    # the song ends by itself: no result, no score; the list shows the preparation of this song
    st = wait_screen(p, "songs")
    assert st["score"] is None and st["load_error"] is None and st["sing_along"] is None
    s = st["songs"]
    assert s["preparation"]["path"] == name and s["readiness"]["state"] == "preparing", s["preparation"]
    # once prepared the second play is a normal scored song
    deadline = time.time() + 60
    while send(p, cmd="state")["state"]["songs"]["readiness"]["state"] != "playable-reduced":
        assert time.time() < deadline, "preparation did not finish"
        time.sleep(0.2)
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert st["sing_along"] is None
    st = wait_screen(p, "result")
    assert st["score"] is not None
    assert send(p, cmd="abort")["ok"]
    quit_clean(p)


def test_the_choice_cancels_moves_and_prepares_without_singing(tmp_path, library):
    p, _log = start(tmp_path)
    assert send(p, cmd="folder", path=str(library))["ok"]
    open_songs(p)
    wait_ready(p)
    choose(p, "C Bare.flac")
    # other commands wait for the choice; cancel closes it and queues nothing
    assert send(p, cmd="rescan") == {"ok": False, "error": "choice-open"}
    assert send(p, cmd="abort")["ok"]
    s = send(p, cmd="state")["state"]
    assert s["screen"] == "songs" and s["songs"]["choice"] is None and s["songs"]["preparation"] is None
    choose(p, "C Bare.flac")
    assert send(p, cmd="navigate", dir="down")["ok"]
    assert send(p, cmd="state")["state"]["songs"]["choice"]["focus"] == 1
    assert send(p, cmd="navigate", dir="up")["ok"] and send(p, cmd="navigate", dir="down")["ok"]
    assert send(p, cmd="select")["ok"]  # "prepare": queued, nothing sung
    s = send(p, cmd="state")["state"]
    assert s["screen"] == "songs" and s["songs"]["choice"] is None and s["song"] is None
    assert s["songs"]["preparation"]["path"] == "C Bare.flac"
    # while it is prepared the file offers no choice: confirm says so
    assert send(p, cmd="select") == {"ok": False, "error": "song-preparing"}
    quit_clean(p)


def test_an_unplayable_file_is_refused_with_its_reason_and_offers_no_choice(tmp_path, monkeypatch):
    monkeypatch.delenv("USN_PREP_CMD", raising=False)
    root = tmp_path / "songs"
    root.mkdir()
    (root / "Broken.wav").write_bytes(b"not audio at all")
    p, _log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]  # the choice is offered for any plain file
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "songs")
    deadline = time.time() + 10
    while not st["load_error"]:
        assert time.time() < deadline
        time.sleep(0.05)
        st = send(p, cmd="state")["state"]
    assert st["screen"] == "songs" and st["songs"]["preparation"] is None
    quit_clean(p)
