# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The song list says where the words of a prepared song came from (#823, PFS-53): the row
carries `lyrics_source` = tag / lrc / online / asr from `stages.lyrics.source` of the stored
preparation record. Stub worker, generated tones: no model, no network."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_auto_library import tone  # noqa: E402
from test_headless import send, start  # noqa: E402
from test_prepare import wait_verdict  # noqa: E402
from test_songlist import open_songs, prepare_focused, quit_clean, songs, wait_ready  # noqa: E402

# song title -> `stages.lyrics.source` the stub worker records
SOURCES = {"Tag Tune": "tag", "Lrc Tune": "lrc", "Online Tune": "online:lrclib", "Asr Tune": "asr", "Free Tune": "none"}
STUB = """while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; --source) src="$2"; shift;; esac; shift; done
mkdir -p "$out"
case "$src" in *tag*) s=tag;; *lrc*) s=lrc;; *online*) s=online:lrclib;; *asr*) s=asr;; *) s=none;; esac
printf '#TITLE:t\\n#ARTIST:a\\n#AUDIO:x.flac\\n#BPM:300\\n#GAP:0\\n: 0 4 0 la \\nE\\n' > "$out/song.txt"
echo '{"schema":"usn.contour-ref/0","frames":[]}' > "$out/contour.json"
echo '{"pipeline":"usn-prep/8-contour","contour":{"file":"contour.json"},"duration_s":0.5,"note_coverage":[[0,4]],"flags":[],"reason":null,"stages":{"lyrics":{"source":"'$s'"}}}' > "$out/prep.json"
echo '{"event":"done"}'
"""


def test_the_row_of_a_prepared_song_names_its_lyrics_source(tmp_path, monkeypatch):
    stub = tmp_path / "worker.sh"
    stub.write_text(STUB)
    monkeypatch.setenv("USN_PREP_CMD", f"sh {stub}")
    root = tmp_path / "songs"
    root.mkdir()
    for title in SOURCES:
        tone(root / f"{title.split()[0].lower()}.flac", title, "Test Artist")
    p, _ = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    # before preparation a row names no source
    assert all(r["lyrics_source"] is None for r in songs(p)["rows"])
    for title in SOURCES:
        assert send(p, cmd="search", query=title)["ok"]
        prepare_focused(p)
        wait_verdict(p)
    assert send(p, cmd="search", query="")["ok"]
    rows = {r["title"]: r["lyrics_source"] for r in wait_ready(p)["rows"]}
    assert rows == {"Tag Tune": "tag", "Lrc Tune": "lrc", "Online Tune": "online", "Asr Tune": "asr", "Free Tune": "none"}
    quit_clean(p)
