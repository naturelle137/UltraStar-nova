# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Video of the focused song behind the song selection (#614), null audio backend, synthetic
songs. The videos are generated at test time (FFmpeg as a host test tool, no committed media):
a grey ramp whose brightness rises with its own time (limited-range luma 16 + 20 per second, so
RGB 23.3 per second), so the centre brightness of the frame on show tells which video time it is. Covered: H.264 and AV1, `#VIDEOGAP` zero, positive
and negative, a nonzero preview start, the delay of 1 s after the audio became audible, focus
change and fast scrolling (no stall, no leaked decoder), a corrupt file and a video shorter
than the audio (the cover stays, the audio goes on), a video file as the song (PFS-30). The
clock mapping, frame choice and fades have unit tests in usn-video.
"""

import json
import shutil
import subprocess
import time

import pytest

from test_headless import send, start
from test_preview import silence
from test_songlist import open_songs, quit_clean, wait_ready

TXT = "#VERSION:1.1.0\n#TITLE:{title}\n#ARTIST:{artist}\n#AUDIO:song.wav\n#BPM:300\n#GAP:0\n{tags}: 0 4 0 la\nE\n"
LUMA_PER_S = 20  # limited-range luma (16..235) of the ramp per second of video time
H264 = ("libx264", "libopenh264")
AV1 = ("libsvtav1", "libaom-av1", "librav1e")


def encoder(names):
    """The first of `names` the host FFmpeg can encode with (a missing one fails, never skips)."""
    assert shutil.which("ffmpeg"), "ffmpeg is required for the video fixtures"
    have = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True, check=True).stdout
    found = next((n for n in names if f" {n} " in have), None)
    assert found, f"none of the encoders {names} in the host FFmpeg"
    return found


def ramp(path, seconds, codec, audio=None):
    """A 160x90, 25 fps grey ramp (luma 16 + LUMA_PER_S per second), keyframe every second."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
           f"color=c=black:s=160x90:r=25:d={seconds},format=yuv420p,geq=lum='min(235,16+T*{LUMA_PER_S})':cb=128:cr=128"]
    if audio:
        cmd += ["-i", str(audio), "-shortest", "-c:a", "aac", "-ac", "2"]
    cmd += ["-c:v", encoder(codec), "-g", "25", "-pix_fmt", "yuv420p"]
    if codec == AV1:
        cmd += ["-b:v", "200k"]
    subprocess.run([*cmd, str(path)], check=True)


def song(root, artist, tags, seconds=20, video=None):
    folder = root / artist.lower()
    folder.mkdir(parents=True)
    (folder / "song.txt").write_text(TXT.format(title="Song", artist=artist, tags=tags), encoding="utf-8")
    silence(folder / "song.wav", seconds)
    if video:
        video(folder)
    return folder


def state(p):
    return send(p, cmd="state")["state"]


def focus(p, path):
    for _ in range(20):
        rows = state(p)["songs"]["rows"]
        if next(r for r in rows if r["focus"])["path"] == path:
            return
        assert send(p, cmd="navigate", dir="down")["ok"]
    raise AssertionError(f"{path} not reached")


def wait_video(p, path, cond, timeout=12):
    """Poll until the video background of `path` satisfies `cond`: (state, preview, video)."""
    deadline = time.time() + timeout
    while True:
        st = state(p)
        pv, vid = st["preview"], st["preview_video"]
        cur = vid and vid["current"]
        if cur and cur["song"] == path and cond(cur, pv, vid):
            return st
        assert time.time() < deadline, json.dumps({"preview": pv, "video": vid})
        time.sleep(0.02)


def audio_ms(pv):
    return pv["current"]["pos_ms"]


def assert_in_sync(cur, pv, gap_ms):
    """The frame on show is the one of video time gap + audio position (one frame of slack per
    poll), and its picture is that time (the ramp brightness)."""
    assert cur["video_ms"] - audio_ms(pv) == pytest.approx(gap_ms, abs=60), (cur, pv)
    assert cur["video_ms"] - cur["frame_ms"] == pytest.approx(20, abs=80), cur
    # limited range: RGB = (luma - 16) * 255 / 219
    assert cur["frame_luma"] == pytest.approx(min(219, cur["frame_ms"] * LUMA_PER_S / 1000) * 255 / 219, abs=6), cur


def playing(cur, _pv, _vid):
    return cur["state"] == "playing" and cur["frame_ms"] is not None and cur["alpha"] == 1.0


def open_library(tmp_path, root):
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    return p


def test_h264_and_av1_follow_the_preview_audio_with_the_videogap_after_a_second(tmp_path):
    root = tmp_path / "songs"
    # A: H.264, no gap, preview from 5 s; B: AV1, +2 s (the first 2 s of the video are skipped);
    # C: H.264, -7 s from 5 s: the cover stays until the audio reaches 7 s
    song(root, "A", "#PREVIEWSTART:5\n#VIDEO:clip.mp4\n", video=lambda d: ramp(d / "clip.mp4", 12, H264))
    song(root, "B", "#PREVIEWSTART:3\n#VIDEO:clip.mp4\n#VIDEOGAP:2\n", video=lambda d: ramp(d / "clip.mp4", 12, AV1))
    song(root, "C", "#PREVIEWSTART:5\n#VIDEO:clip.mov\n#VIDEOGAP:-7\n", video=lambda d: ramp(d / "clip.mov", 12, H264))
    p = open_library(tmp_path, root)

    # the video opens a second after the audio became audible, not before
    deadline = time.time() + 10
    while not ((pv := state(p)["preview"]) and pv["current"] and pv["current"]["audible"]):
        assert time.time() < deadline, pv
        time.sleep(0.01)
    audible_at = time.time()
    st = state(p)
    assert st["preview_video"] is None or st["preview_video"]["current"] is None, st["preview_video"]
    st = wait_video(p, "a", lambda c, pv, v: c["state"] != "none")
    assert time.time() - audible_at >= 0.9
    st = wait_video(p, "a", playing)
    cur = st["preview_video"]["current"]
    assert_in_sync(cur, st["preview"], 0)
    assert 5000 < cur["frame_ms"] < 8000, cur  # from the preview start, not from 0
    assert (cur["width"], cur["height"]) == (160, 90), cur  # small videos are not enlarged
    time.sleep(0.5)
    st = state(p)
    later = st["preview_video"]["current"]
    assert later["frame_ms"] > cur["frame_ms"] and later["shown"] > cur["shown"], later
    assert_in_sync(later, st["preview"], 0)
    assert later["seeks"] == 1, later  # one seek to the start, none per frame

    focus(p, "b")
    st = wait_video(p, "b", playing)
    assert_in_sync(st["preview_video"]["current"], st["preview"], 2000)
    assert st["preview_video"]["decoders"] == 1, st["preview_video"]

    focus(p, "c")
    st = wait_video(p, "c", lambda c, pv, v: c["state"] == "playing")
    cur = st["preview_video"]["current"]
    if audio_ms(st["preview"]) < 6900:  # video time still negative: the cover only
        assert cur["frame_ms"] is None and st["preview_video"]["alpha"] == 0.0, cur
    st = wait_video(p, "c", playing)
    cur = st["preview_video"]["current"]
    assert audio_ms(st["preview"]) >= 7000, st["preview"]
    assert_in_sync(cur, st["preview"], -7000)
    quit_clean(p)


def test_focus_change_fades_out_fast_scrolling_does_not_stall_and_no_decoder_leaks(tmp_path):
    root = tmp_path / "songs"
    for artist in "ABCDEF":
        song(root, artist, "#VIDEO:clip.mp4\n", video=lambda d: ramp(d / "clip.mp4", 25, H264))
    p = open_library(tmp_path, root)
    wait_video(p, "a", playing)
    assert send(p, cmd="navigate", dir="down")["ok"]
    st = state(p)
    vid = st["preview_video"]
    assert vid["leaving"] == "a" and 0.0 < vid["alpha"] <= 1.0, vid
    deadline = time.time() + 2
    while (vid := state(p)["preview_video"]) and vid["leaving"]:
        assert time.time() < deadline, vid
        time.sleep(0.02)
    # fast scrolling: every command is answered at once, at most the leaving and the new decoder
    worst = 0.0
    for i in range(30):
        t0 = time.time()
        assert send(p, cmd="navigate", dir="down" if i % 2 else "up")["ok"]
        worst = max(worst, time.time() - t0)
        vid = state(p)["preview_video"]
        assert vid is None or vid["decoders"] <= 2, vid
        time.sleep(0.12 if i % 5 else 1.3)  # now and then the focus rests long enough for a video
    assert worst < 0.5, worst
    # leaving the selection closes every decoder
    assert send(p, cmd="abort")["ok"]
    deadline = time.time() + 5
    while (st := state(p))["preview_video"] is not None:
        assert time.time() < deadline, st["preview_video"]
        time.sleep(0.02)
    assert st["screen"] == "menu"
    quit_clean(p)


def test_corrupt_and_short_videos_keep_the_cover_and_the_audio_goes_on(tmp_path):
    root = tmp_path / "songs"
    song(root, "A", "#VIDEO:clip.mp4\n", video=lambda d: (d / "clip.mp4").write_bytes(b"\0\0\0\x18ftypmp42" + b"\xff" * 4000))
    song(root, "B", "#PREVIEWSTART:0.5\n#VIDEO:clip.mp4\n", video=lambda d: ramp(d / "clip.mp4", 3, AV1))
    song(root, "C", "#VIDEO:missing.mp4\n")
    song(root, "D", "#VIDEO:clip.mp4\n", video=lambda d: ramp(d / "clip.mp4", 2, H264))  # preview from 5 s
    p = open_library(tmp_path, root)
    st = wait_video(p, "a", lambda c, pv, v: c["state"] == "failed")
    assert st["preview_video"]["alpha"] == 0.0 and st["preview"]["current"]["audible"], st
    assert st["preview_video"]["current"]["error"].startswith("video-"), st["preview_video"]
    focus(p, "b")
    # a 3 s video, preview from 0.5 s: shown from 1.5 s, then it ends and fades back to the cover
    wait_video(p, "b", playing)
    st = wait_video(p, "b", lambda c, pv, v: c["state"] == "ended" and v["alpha"] == 0.0, timeout=6)
    assert st["preview"]["current"]["audible"] and not st["preview"]["current"]["failed"], st["preview"]
    assert st["preview_video"]["decoders"] == 0, st["preview_video"]
    focus(p, "c")
    st = wait_video(p, "c", lambda c, pv, v: c["state"] == "failed")
    assert st["preview"]["current"]["audible"] and st["preview_video"]["alpha"] == 0.0, st
    focus(p, "d")
    # the audio is past the end of the video: nothing is shown and the decoder does not spin
    st = wait_video(p, "d", lambda c, pv, v: c["state"] == "ended")
    cur = st["preview_video"]["current"]
    assert (cur["shown"], cur["seeks"], st["preview_video"]["alpha"]) == (0, 1, 0.0), cur
    assert st["preview"]["current"]["audible"], st["preview"]
    quit_clean(p)


def test_a_video_file_as_the_song_shows_its_own_picture(tmp_path):
    root = tmp_path / "songs"
    (root / "clip").mkdir(parents=True)
    silence(tmp_path / "tune.wav", 12)
    ramp(root / "clip" / "Testers - Video Tune.mp4", 12, H264, audio=tmp_path / "tune.wav")
    p = open_library(tmp_path, root)
    path = state(p)["songs"]["rows"][0]["path"]
    st = wait_video(p, path, playing)
    assert_in_sync(st["preview_video"]["current"], st["preview"], 0)
    quit_clean(p)
