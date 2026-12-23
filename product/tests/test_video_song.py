# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""A video file as song input (PFS-30): a folder whose only media is an MP4 (AAC stereo) is listed as
a bare song, prepared (ADR-0032) and sung; its audio track is decoded live from the container and no
audio file is written next to it. A video container without a demuxer (AVI) is listed with the
catalogued reason and cannot be prepared or chosen. FFmpeg generates the synthetic fixtures at test
time (host tool for tests only; no committed media).
"""

import shutil
import subprocess

import pytest

from test_headless import send, start
from test_prepare import hermetic, jobs, sung_take, tune_wav, wait_verdict  # noqa: F401 (hermetic is autouse)
from test_songlist import open_songs, prepare_focused, quit_clean, wait_ready, wait_screen

NAME = "Testers - Video Tune"
ROW = "Video Tune"  # the list shows the cleaned title (#824)
CLIP = "Testers - Old Clip"  # an unsupported container is not identified, it keeps its file name


def video(src_wav, out, *args):
    assert shutil.which("ffmpeg"), "ffmpeg is required for the video fixtures"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "color=c=blue:s=64x48:r=10:d=7.5"]
        + ["-i", str(src_wav), "-shortest", *args, str(out)],
        check=True,
    )


@pytest.fixture
def library(tmp_path):
    wav = tmp_path / "tune.wav"
    tune_wav(wav)
    root = tmp_path / "songs"
    for folder, name, args in (
        ("mp4", f"{NAME}.mp4", ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2"]),
        ("avi", "Testers - Old Clip.avi", ["-c:v", "mpeg4", "-c:a", "mp3"]),
    ):
        (root / folder).mkdir(parents=True)
        video(wav, root / folder / name, *args)
    return root, wav


def row(p, title):
    return next(r for r in send(p, cmd="state")["state"]["songs"]["rows"] if r["title"] == title)


def test_mp4_video_is_listed_prepared_and_played_live_and_avi_shows_its_reason(tmp_path, library):
    root, wav = library
    p, log = start(tmp_path, f"--usn-mic={sung_take(tmp_path)}")
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    mp4, avi = row(p, ROW), row(p, CLIP)
    assert (mp4["audio_only"], mp4["valid"], mp4["reason"]) == (True, False, "SONG_NOT_PREPARED")
    assert (avi["audio_only"], avi["valid"], avi["reason"]) == (True, False, "LIB-VIDEO-UNSUPPORTED")
    # the AVI is refused with its reason: not prepared, not chosen
    # the clip has no artist, so it sorts last in artist order (missing values last)
    for _ in range(5):
        if row(p, CLIP)["focus"]:
            break
        assert send(p, cmd="navigate", dir="down")["ok"]
    assert row(p, CLIP)["focus"]
    assert send(p, cmd="select") == {"ok": False, "error": "song-invalid"}
    assert send(p, cmd="state")["state"]["songs"]["refused"]["reason"] == "LIB-VIDEO-UNSUPPORTED"
    # the MP4 is prepared from its audio track and sung
    for _ in range(5):
        if row(p, ROW)["focus"]:
            break
        assert send(p, cmd="navigate", dir="up")["ok"]
    assert row(p, ROW)["focus"]
    prepare_focused(p)
    r, _stages = wait_verdict(p)
    # the written `.txt` (PFS-45) may already have turned the entry into the classic song of its folder
    assert r["state"] in ("playable-reduced", "classic-valid"), r
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert st["song"]["audio_frames"] > 6 * 48_000, st["song"]  # decoded from the MP4 itself
    st = wait_screen(p, "result")
    assert st["score"]["points"] > 0 and st["score"]["notes"] > 0, st["score"]
    assert send(p, cmd="abort")["ok"]
    quit_clean(p)
    assert jobs(tmp_path / "cfg") == []
    # no audio file is written: the folder holds its video, the prepared `.txt` that names it and the stems (PFS-43)
    assert sorted(f.name for f in (root / "mp4").iterdir()) == [
        f"{NAME} [INSTR].flac", f"{NAME} [VOC].flac", f"{NAME}.mp4", f"{NAME}.txt"
    ]
    assert f"#AUDIO:{NAME}.mp4" in (root / "mp4" / f"{NAME}.txt").read_text(encoding="utf-8")
    assert sorted(f.name for f in (root / "avi").iterdir()) == ["Testers - Old Clip.avi"]
