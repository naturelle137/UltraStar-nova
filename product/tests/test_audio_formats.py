# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Song audio formats in the product (WP-M2-09): a song chosen in the list with MP3, FLAC, M4A or
WAV audio at a rate other than the device rate plays to its end with a valid presentation trace;
damaged and unsupported audio is refused with a catalogued reason. FFmpeg generates the synthetic
audio at test time (no committed media). `--usn-shots=DIR` is not needed: see USN_SHOTS below.
"""

import json
import shutil
import subprocess
import time

import pytest

from usn import eventlog, presentcontract

from test_headless import PROJECT, read_po, send, start
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen

SECONDS = 3
RATE = 48_000
BUFFER = 480  # one device buffer of the null driver
# (title, file name, FFmpeg encoder arguments, source rate)
FORMATS = [
    ("A mp3", "a.mp3", ["-c:a", "libmp3lame"], 44_100),
    ("B flac", "a.flac", ["-c:a", "flac"], 96_000),
    ("C m4a", "a.m4a", ["-c:a", "aac"], 44_100),
    ("D wav", "a.wav", ["-c:a", "pcm_s24le"], 22_050),
    ("E ogg", "a.ogg", ["-c:a", "libvorbis"], 44_100),  # the lossy stems of the store (#863)
]
# the last note ends at 2.5 s, #END is the end of the audio
TXT = (
    "#VERSION:1.0.0\n#TITLE:{title}\n#ARTIST:USN\n#AUDIO:{audio}\n#BPM:240\n#GAP:500\n#END:3000\n"
    ": 0 8 0 la\n: 12 8 4 la\n- 22\n: 24 8 2 la\nE\n"
)


def encode(path, args, rate):
    assert shutil.which("ffmpeg"), "ffmpeg is required for the audio fixtures"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi"]
        + ["-i", f"sine=frequency=330:sample_rate={rate}:duration={SECONDS}", "-ac", "2", *args, str(path)],
        check=True,
    )


def song(root, title, audio, args, rate):
    d = root / title.replace(" ", "-")
    d.mkdir(parents=True)
    (d / "song.txt").write_text(TXT.format(title=title, audio=audio))
    encode(d / audio, args, rate)
    return d / audio


@pytest.mark.parametrize("title,audio,args,rate", FORMATS, ids=[f[1] for f in FORMATS])
def test_each_format_plays_to_the_end_with_a_valid_trace(tmp_path, title, audio, args, rate):
    root = tmp_path / "songs"
    song(root, title, audio, args, rate)
    trace = tmp_path / "trace.jsonl"
    p, log = start(tmp_path, f"--usn-present-trace={trace}")
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert abs(st["song"]["audio_frames"] - SECONDS * RATE) <= BUFFER, st["song"]
    assert st["song"]["audio_bytes"] == st["song"]["audio_frames"] * 2 * 4
    ended = wait_screen(p, "result")
    assert ended["session"] == "RESULT" and ended["load_error"] is None
    assert ended["clock_ms"] >= SECONDS * 1000  # played to the end
    quit_clean(p)
    assert presentcontract.validate(trace.read_text()) == []
    events, errors = eventlog.read(log.read_text())
    assert errors == [], errors
    assert any(e["kind"] == "readiness" and e["state"] == "song.end" for e in events)


def cut(path):
    path.write_bytes(path.read_bytes()[: path.stat().st_size // 2])


def test_damaged_and_unsupported_audio_stay_on_the_list_with_a_reason(tmp_path):
    root = tmp_path / "songs"
    cut(song(root, "A cut mp3", "a.mp3", ["-c:a", "libmp3lame"], 44_100))
    cut(song(root, "B cut m4a", "a.m4a", ["-c:a", "aac"], 44_100))
    song(root, "C opus", "a.opus", ["-c:a", "libopus"], 48_000)  # Ogg Vorbis plays since #863, Opus does not
    long = root / "D-long"
    long.mkdir()
    (long / "song.txt").write_text(TXT.format(title="D long", audio="a.flac"))
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-f", "lavfi"]
        + ["-i", "anullsrc=r=8000:cl=mono:d=901", "-c:a", "flac", str(long / "a.flac")],
        check=True,
    )
    want = ["audio-truncated", "audio-truncated", "audio-format-unsupported", "audio-too-long"]
    p, _ = start(tmp_path)
    send(p, cmd="folder", path=str(root))
    open_songs(p)
    wait_ready(p)
    for i, code in enumerate(want):
        if i:
            assert send(p, cmd="navigate", dir="down")["ok"]
        assert send(p, cmd="select")["ok"]
        deadline = time.time() + 30
        while not (st := send(p, cmd="state")["state"])["load_error"]:
            assert time.time() < deadline, "no load result"
            time.sleep(0.05)
        assert (st["load_error"], st["screen"]) == (code, "songs"), i
    quit_clean(p)  # a refused load is a warning, never an engine error
    keys = ("SONG_ERR_AUDIO_TRUNCATED", "SONG_ERR_AUDIO_FORMAT", "SONG_ERR_AUDIO_TOO_LONG")
    for locale in ("de", "en"):
        catalogue = {e["id"]: e["text"] for e in read_po(PROJECT / "i18n" / f"{locale}.po")}
        assert all(catalogue.get(k) for k in keys), locale
