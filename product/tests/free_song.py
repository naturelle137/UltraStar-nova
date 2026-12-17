# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The freely licensed song of the AC-P3 user flow (WP-M4-12, FSS-02) and the stand-ins around it.

`fetch_song` takes the pinned file from the cache of tools/fixtures/free-songs.yaml (URL + SHA-256,
never committed); `drop_song` is what a player does: an audio file in the song folder (the product
decodes no Vorbis, so the Ogg file is converted to FLAC, an excerpt of `seconds`, with its title and
artist as tags). `stub_worker` is the stand-in of CI (a known tune as the preparation result);
`render_take` sings what a prepared song's contour says (DS-SYN note renderer) or stays silent.
No lyrics: the song is sung to its own pitch contour, nothing is read out of the file's words.
"""

import json
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from usn import fetch, fixtures
from usn.paths import PathError, resolve

SONG_ID = "FSS-02"
ARTIST = "Samjhana Rai"  # vocal credit of the register row (tools/fixtures/free-songs.yaml)
START_S = float(os.environ.get("USN_FLOW_START_S", "30"))
SECONDS = float(os.environ.get("USN_FLOW_SECONDS", "24"))
# (start s, end s, MIDI pitch) of the stub worker's tune, within the first seconds of the excerpt
TUNE = [(1.0, 1.6, 60), (1.7, 2.3, 62), (2.4, 3.2, 64), (4.0, 4.6, 65), (4.7, 5.3, 67), (5.4, 6.4, 64)]
HOP_S = 0.05


class Unavailable(Exception):
    """Not in the cache and not reachable: the one case in which the flow test may be skipped."""


def song_row() -> dict:
    return fetch.songs_by_id(fetch.load_manifest("free-songs.yaml"))[SONG_ID]


def work_dir(fallback: Path) -> Path:
    try:
        return resolve("USN_WORK_DIR")
    except PathError:
        return fallback


def fetch_song(fallback: Path) -> Path:
    """The verified Ogg file of FSS-02 (cache hit, else a download); a hash failure raises."""
    row = song_row()
    work = work_dir(fallback)
    try:
        fetch.fetch_file(row["url"], row["sha256"], fetch.song_path(work, row))
    except fetch.NetworkError as e:
        raise Unavailable(f"{SONG_ID} is not in the cache {work / 'cache'} and the network is off: {e}") from e
    return fetch.song_path(work, row)


def drop_song(root: Path, source: Path, start_s: float = START_S, seconds: float = SECONDS) -> Path:
    """Put the song into the song folder as the player would: one FLAC file with title and artist."""
    root.mkdir(parents=True, exist_ok=True)
    dest = root / f"{ARTIST} - {song_row()['title']}.flac"
    cut = ["-ss", f"{start_s}", "-t", f"{seconds}"] if seconds > 0 else []  # 0: the whole file
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *cut, "-i", str(source),
           "-af", "aresample=async=1:first_pts=0", "-map_metadata", "-1", "-map", "0:a:0",
           "-metadata", f"title={song_row()['title']}", "-metadata", f"artist={ARTIST}",
           "-c:a", "flac", str(dest)]  # fmt: skip
    subprocess.run(cmd, check=True)
    return dest


def duration_s(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=duration", "-of", "csv=p=0", str(path)],
                         check=True, capture_output=True, text=True).stdout  # fmt: skip
    return round(float(out.split()[0]), 3)


def stub_worker(tmp: Path, audio: Path) -> str:
    """USN_PREP_CMD of a worker that writes the TUNE as its result for `audio`; returns the command."""
    frames = []
    for a, b, midi in TUNE:
        hz = 440.0 * 2 ** ((midi - 69) / 12)
        frames += [[round(a + i * HOP_S, 4), round(hz, 3), None] for i in range(round((b - a) / HOP_S))]
        frames.append([round(b, 4), None, None])
    contour = {"schema": "usn.contour-ref/0", "frames": frames}
    beat = HOP_S  # BPM 300
    body = [f": {round(a / beat)} {round((b - a) / beat)} {midi - 60} la" for a, b, midi in TUNE]
    body.insert(3, f"- {round(3.5 / beat)}")
    txt = "#TITLE:t\n#ARTIST:a\n#LANGUAGE:English\n#GENRE:Pop\n#AUDIO:x.flac\n#BPM:300\n#GAP:0\n" + "\n".join(body) + "\nE\n"
    prep = {"pipeline": "usn-prep/8-contour", "contour": {"file": "contour.json"}, "duration_s": duration_s(audio),
            "note_coverage": [[round(a / beat), round(b / beat)] for a, b, _ in TUNE], "flags": ["lyrics-free"], "reason": None}  # fmt: skip
    for name, content in (("song.txt", txt), ("contour.json", json.dumps(contour)), ("prep.json", json.dumps(prep))):
        (tmp / f"stub-{name}").write_text(content)
    script = tmp / "worker.sh"
    script.write_text(f"""while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
sleep 1
mkdir -p "$out"
for f in song.txt contour.json prep.json; do cp '{tmp}/stub-'$f "$out/$f"; done
echo '{{"event":"done"}}'
""")
    return f"sh {script}"


def prepared_contour(cfg: Path) -> dict:
    """The reference contour the product stored for the one prepared song of `cfg`."""
    found = sorted((cfg / "prepared").glob("*/contour.json"))
    assert len(found) == 1, f"one prepared song expected, found {found}"
    return json.loads(found[0].read_text())


def segments(contour: dict, max_cents: float = 70.0) -> list[tuple[float, float, float]]:
    """(start s, end s, f0 Hz) of the voiced runs; a run splits where the pitch moves by `max_cents`
    from its first frame. A frame lasts until the next listed one (the file marks each run's end)."""
    frames, out, cur = contour["frames"], [], None
    for i, (t, f0, _) in enumerate(frames):
        end = frames[i + 1][0] if i + 1 < len(frames) else t + HOP_S
        if f0 is None:
            cur = None
        elif cur is not None and abs(1200 * math.log2(f0 / cur[2])) <= max_cents:
            cur[1] = end
        else:
            cur = [t, end, f0]
            out.append(cur)
    return [(a, b, f) for a, b, f in out if b - a >= 0.04]


def render_take(contour: dict, path: Path, kind: str, seconds: float = SECONDS) -> Path:
    """A DS-SYN style take as a WAV the microphone reads: `in-tune` sings the contour (harmonic
    notes at its pitch), `silence` nothing; both run the length of the excerpt."""
    rate = fixtures.SAMPLE_RATE
    last = max((f[0] for f in contour["frames"]), default=0.0)
    buf = [0.0] * int((max(seconds, last) + 0.5) * rate)
    if kind == "in-tune":
        for a, b, f0 in segments(contour):
            s0, s1 = round(a * rate), min(round(b * rate), len(buf))
            if s1 > s0:
                fixtures._add_note(buf, s0, s1, f0, (1, 2, 3, 4), 0.2)
    elif kind != "silence":
        raise ValueError(kind)
    fixtures._write_wav(path, fixtures._pcm_bytes(buf))
    return path


def have_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def scratch(prefix: str) -> Path:
    return Path(tempfile.mkdtemp(prefix=prefix, dir=os.environ.get("TMPDIR")))
