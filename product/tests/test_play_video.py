# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The song's video on the play screen (#821, PFS-42, UID-V1/F3/F4), null audio backend, synthetic
songs, videos generated at test time (FFmpeg as a host test tool, no committed media): a grey ramp
whose brightness rises with its own time, so the picture on show tells its time. Covered: the
video follows the song clock with `#VIDEOGAP` zero, positive and negative; pause holds it, resume
continues, restart starts it again; a video shorter than the song holds its last frame; a broken
video leaves the play screen as it was and the song plays; a song without video, and the setting
"off", open no decoder. The frame choice and its decoder have unit tests in usn-video.
"""

import json
import time

import pytest
from test_headless import send, start
from test_highscores import state
from test_pause import wait_clock
from test_preview import silence
from test_preview_video import H264, LUMA_PER_S, ramp
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen

SONG_S = 40
# 300 BPM: a beat is 50 ms; the last note ends at 30 s, so the song plays that long
TXT = "#VERSION:1.1.0\n#TITLE:Song\n#ARTIST:A\n#AUDIO:song.wav\n#BPM:300\n#GAP:0\n{tags}: 0 4 0 la\n: 596 4 0 la\nE\n"


def song(root, tags, video=None, name="clip.mp4"):
    folder = root / "s"
    folder.mkdir(parents=True)
    (folder / "song.txt").write_text(TXT.format(tags=tags), encoding="utf-8")
    silence(folder / "song.wav", SONG_S)
    if video:
        video(folder / name)
    return folder


def play(tmp_path, root, display=None):
    cfg = tmp_path / "cfg"
    cfg.mkdir(exist_ok=True)
    if display:
        (cfg / "display.json").write_text(json.dumps({"version": 1, "render_scale": 100, "glow": "full", **display}))
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "play")
    return p


def wait_video(p, cond, timeout=15):
    deadline = time.time() + timeout
    while True:
        st = state(p)
        v = st["play_video"]
        if v and cond(v, st):
            return st
        assert time.time() < deadline, json.dumps(st["play_video"])
        time.sleep(0.02)


def showing(v, _st):
    return v["frame_ms"] is not None and v["alpha"] == 1.0


def assert_in_sync(st, gap_ms):
    """The frame on show is the one of video time gap + song clock (within one video frame, 40 ms
    at 25 fps, plus the poll), and its picture is that time (the ramp brightness)."""
    v = st["play_video"]
    assert v["video_ms"] - st["clock_ms"] == pytest.approx(gap_ms, abs=120), (v, st["clock_ms"])
    assert 0 <= v["video_ms"] - v["frame_ms"] <= 80, v
    # limited range: RGB = (luma - 16) * 255 / 219
    assert v["frame_luma"] == pytest.approx(min(219, v["frame_ms"] * LUMA_PER_S / 1000) * 255 / 219, abs=6), v


@pytest.mark.parametrize("gap_s", [0, 2, -1.5])
def test_the_video_follows_the_song_clock_with_the_videogap(tmp_path, gap_s):
    tags = f"#VIDEO:clip.mp4\n#VIDEOGAP:{gap_s}\n" if gap_s else "#VIDEO:clip.mp4\n"
    root = tmp_path / "songs"
    song(root, tags, video=lambda f: ramp(f, 14, H264))
    p = play(tmp_path, root)
    if gap_s < 0:
        # before the song reaches 1.5 s no frame is due: today's background shows
        st = state(p)
        assert st["clock_ms"] < 1500 and st["play_video"]["alpha"] == 0.0, st["play_video"]
    st = wait_video(p, showing)
    assert_in_sync(st, int(gap_s * 1000))
    assert (st["play_video"]["width"], st["play_video"]["height"]) == (160, 90)  # never enlarged
    time.sleep(0.6)
    later = state(p)
    assert later["play_video"]["frame_ms"] > st["play_video"]["frame_ms"]
    assert_in_sync(later, int(gap_s * 1000))
    assert later["play_video"]["seeks"] <= 1, later["play_video"]  # at most one seek to the start
    quit_clean(p)


def test_pause_holds_the_video_resume_continues_and_restart_starts_over(tmp_path):
    root = tmp_path / "songs"
    song(root, "#VIDEO:clip.mp4\n", video=lambda f: ramp(f, 30, H264))
    p = play(tmp_path, root)
    wait_clock(p, 1500)
    assert send(p, cmd="pause")["ok"]
    time.sleep(0.3)
    a = state(p)
    time.sleep(0.8)
    b = state(p)
    assert b["clock_ms"] == a["clock_ms"], "the song clock stands still"
    assert (b["play_video"]["frame_ms"], b["play_video"]["video_ms"]) == (a["play_video"]["frame_ms"], a["play_video"]["video_ms"]), "so does the video"
    assert_in_sync(b, 0)
    assert send(p, cmd="resume")["ok"]
    time.sleep(0.8)
    c = state(p)
    assert c["play_video"]["frame_ms"] > b["play_video"]["frame_ms"] + 400, c["play_video"]
    assert_in_sync(c, 0)
    wait_clock(p, 4000)
    assert send(p, cmd="restart")["ok"]
    st = wait_video(p, lambda v, s: v["frame_ms"] is not None and s["clock_ms"] < 2500)
    assert st["play_video"]["frame_ms"] < 2600, st["play_video"]
    assert_in_sync(st, 0)
    quit_clean(p)


def test_a_video_shorter_than_the_song_holds_its_last_frame(tmp_path):
    root = tmp_path / "songs"
    song(root, "#VIDEO:clip.mp4\n", video=lambda f: ramp(f, 2, H264))
    p = play(tmp_path, root)
    wait_clock(p, 4500)
    st = state(p)
    v = st["play_video"]
    assert v["state"] == "ended" and v["alpha"] == 1.0, v
    assert 1700 < v["frame_ms"] < 2100, v  # the last frame of the 2 s video
    assert st["screen"] == "play" and st["playing"]
    quit_clean(p)


@pytest.mark.parametrize("broken", ["missing", "corrupt"])
def test_a_broken_or_missing_video_shows_nothing_and_the_song_plays(tmp_path, broken):
    root = tmp_path / "songs"
    song(root, "#VIDEO:clip.mp4\n", video=(lambda f: f.write_bytes(b"not a video" * 100)) if broken == "corrupt" else None)
    p = play(tmp_path, root)
    st = wait_video(p, lambda v, s: v["state"] == "failed")
    assert st["play_video"]["alpha"] == 0.0 and st["play_video"]["error"], st["play_video"]
    wait_clock(p, 1200)
    st = state(p)
    assert (st["screen"], st["session"], st["play_video"]["alpha"]) == ("play", "PLAYING", 0.0)
    quit_clean(p)


def test_no_video_and_the_off_setting_open_no_decoder(tmp_path):
    root = tmp_path / "songs"
    song(root, "", video=None)
    p = play(tmp_path, root)
    wait_clock(p, 500)
    assert state(p)["play_video"] is None
    quit_clean(p)
    other = tmp_path / "off"
    other.mkdir()
    root = other / "songs"
    song(root, "#VIDEO:clip.mp4\n", video=lambda f: ramp(f, 10, H264))
    p = play(other, root, display={"video": "off"})
    wait_clock(p, 800)
    st = state(p)
    assert (st["play_video"], st["video_placement"]) == (None, "off")
    quit_clean(p)


def test_the_placement_defaults_to_full_and_an_old_display_file_keeps_its_values(tmp_path):
    root = tmp_path / "songs"
    song(root, "#VIDEO:clip.mp4\n", video=lambda f: ramp(f, 10, H264))
    p = play(tmp_path, root, display={"render_scale": 100})  # no "video" key: a file of an earlier version
    st = wait_video(p, showing)
    assert st["video_placement"] == "full"
    quit_clean(p)
