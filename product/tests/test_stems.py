# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""A song with stems is played from them, any other from its audio file, and the event log names why
(WP-M2-47, PFS-44). Synthetic tones of different lengths show which file was loaded; the mix itself
has known-answer tests in usn-core (`wav.rs`), as the null output driver renders no samples.
"""

import math
import struct
import wave

import pytest

from test_headless import send, start
from test_songlist import open_songs, quit_clean, wait_ready, wait_screen

from usn import eventlog

RATE = 48_000
TXT = "#VERSION:1.1.0\n#TITLE:Stems\n#ARTIST:Nobody\n#AUDIO:song.wav\n{stems}#BPM:240\n#GAP:0\n: 0 4 0 la\nE\n"


def tone(path, seconds, peak=3000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(peak * math.sin(i / 20))) * 2 for i in range(int(RATE * seconds))))


@pytest.mark.parametrize(
    "tags,files,stems,event",
    [
        (("INSTRUMENTAL", "VOCALS"), ("inst.wav", "voc.wav"), True, None),
        ((), (), False, "audio.stems-none"),
        (("INSTRUMENTAL",), ("inst.wav",), False, "audio.stems-no-vocals"),
        (("VOCALS",), ("voc.wav",), False, "audio.stems-no-instrumental"),
        (("INSTRUMENTAL", "VOCALS"), ("inst.wav",), False, "audio.stems-no-vocals"),
        (("INSTRUMENTAL", "VOCALS"), ("inst.wav", "voc.wav"), False, "audio.stems-silent-instrumental"),
    ],
    ids=["both", "none", "instrumental-only", "vocals-only", "vocals-file-gone", "silent-instrumental"],
)
def test_a_song_from_the_list_plays_from_its_stems_or_names_the_fallback(tmp_path, tags, files, stems, event):
    folder = tmp_path / "songs" / "one"
    folder.mkdir(parents=True)
    lines = "".join(f"#{t}:{'inst.wav' if t == 'INSTRUMENTAL' else 'voc.wav'}\n" for t in tags)
    (folder / "song.txt").write_text(TXT.format(stems=lines), encoding="utf-8")
    tone(folder / "song.wav", 3)
    for name in files:
        silent = name == "inst.wav" and event == "audio.stems-silent-instrumental"
        tone(folder / name, 2, 0 if silent else 3000)
    p, log = start(tmp_path)
    assert send(p, cmd="folder", path=str(tmp_path / "songs"))["ok"]
    assert send(p, cmd="setting", key="song-vocals", value="0")["ok"]
    open_songs(p)
    wait_ready(p)
    assert send(p, cmd="select")["ok"]
    st = wait_screen(p, "play")
    assert st["playing"] and st["load_error"] is None, st
    assert (st["song"]["stems"], st["song"]["audio_frames"]) == (stems, (2 if stems else 3) * RATE), st["song"]
    assert send(p, cmd="abort")["ok"]
    quit_clean(p)
    events, errors = eventlog.read(log.read_text())
    assert errors == []
    assert [e["state"] for e in events if e["kind"] == "readiness" and e["state"].startswith("audio.stems")] == ([event] if event else [])
