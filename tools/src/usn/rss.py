# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Build RSS-0 inputs: python -m usn.rss MANIFEST SPLIT OUTPUT.

SPLIT is the corpus split JSON (ho_ids); OUTPUT is a new directory below USN_WORK_DIR.
It contains a lyric-free manifest.json, expected-<dimension>.json for usn.autoplay
--expected, and inputs/V0, V1, V2/<song-id>/ with audio and, for V2, lyrics.lyrics.
V1 includes only files with an existing nonempty lyrics tag; the audio is never edited.

Prototype assumptions: unknown language is not guessed; unknown genre labels stay unknown;
register is low below MIDI 60, high otherwise, using pitched notes only. Vocal style combines
solo/duet with rap when at least 10% of all notes are rap or freestyle. Tempo classes have
lower-inclusive edges 90, 120 and 150. Missing/implausible BPM uses librosa beat tracking;
failed detection is unknown. Genre mapping is deliberately coarse. Sparse classes are merged
per dimension across RSS-0, before creating expected files. V2 joins syllables by line.
No variant is preferred; this is tooling, not maturity evidence.
"""

import argparse
import collections
import hashlib
import json
import math
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

from usn import codec, corpus
from usn.paths import PathError, resolve

BIAS = (
    "RSS-0 contains songs authored as UltraStar files and skews toward popular, "
    "singable and probably German/English songs; it represents songs people want to sing, "
    "not arbitrary music libraries (KPI-G17, R-07)."
)
GENRES = {
    "pop": "pop",
    "rock": "rock",
    "metal": "rock",
    "punk": "rock",
    "hip hop": "hip-hop",
    "hip-hop": "hip-hop",
    "rap": "hip-hop",
    "dance": "electronic",
    "electronic": "electronic",
    "techno": "electronic",
    "r&b": "soul",
    "soul": "soul",
    "jazz": "jazz",
    "blues": "jazz",
    "country": "country",
    "folk": "folk",
}
DIMS = ("language", "decade", "genre", "tempo", "vocal", "register")


def tags(path):
    p = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format_tags:stream_tags",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(p.stdout)
    result = {}
    for group in [data.get("format", {}), *data.get("streams", [])]:
        result.update({k.lower(): v for k, v in group.get("tags", {}).items()})
    return result


def tempo(record, audio):
    bpm = record["bpm"]
    if not isinstance(bpm, (int, float)) or not math.isfinite(bpm) or bpm <= 0:
        try:
            import librosa
            import numpy as np

            y, sr = librosa.load(audio, sr=22050, mono=True)
            bpm = float(np.asarray(librosa.beat.beat_track(y=y, sr=sr)[0]).flat[0])
        except (ValueError, OSError, IndexError, RuntimeError):
            return "unknown"
    if not math.isfinite(bpm) or bpm <= 0:
        return "unknown"
    return corpus.tempo_class({"bpm": bpm})


def strata(record, model, audio, metadata):
    notes = [n for v in model["voices"] for line in v["lines"] for n in line["notes"]]
    pitched = [n["pitch"] for n in notes if n["kind"] in ("normal", "golden")]
    rap = sum(n["kind"] in ("rap", "rap-golden", "freestyle") for n in notes)
    year = record["year"]
    if year is None:
        raw = str(metadata.get("date", metadata.get("year", "")))[:4]
        year = int(raw) if len(raw) == 4 and raw.isdigit() else None
    return {
        "language": corpus.language(record),
        "decade": corpus.decade({"year": year}),
        "genre": GENRES.get((record["genre"] or "").strip().lower(), "unknown"),
        "tempo": tempo(record, audio),
        "vocal": corpus.vocal(record) + ("-rap" if notes and rap * 10 >= len(notes) else ""),
        "register": ("low" if statistics.median(pitched) < 60 else "high")
        if pitched
        else "unknown",
    }


def source(root, rel, digest):
    path = (root / rel).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("invalid corpus path")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    if h.hexdigest() != digest:
        raise ValueError("corpus file differs from manifest")
    return path


def build(manifest, split, output, root, work):
    root, work, output = root.resolve(), work.resolve(), output.resolve()
    if not output.is_relative_to(work) or output == work or output.is_relative_to(root):
        raise ValueError("output must be a new directory below USN_WORK_DIR outside the corpus")
    records, sha = corpus.load_manifest(manifest)
    ids = json.loads(split.read_text(encoding="utf-8"))["ho_ids"]
    if not isinstance(ids, list) or not ids or len(ids) != len(set(ids)):
        raise ValueError("split ho_ids must be a nonempty unique list")
    by_id = {r["id"]: r for r in corpus.eligible(records)}
    if not all(
        isinstance(i, str)
        and len(i) == 64
        and all(c in "0123456789abcdef" for c in i)
        and i in by_id
        for i in ids
    ):
        raise ValueError("split contains invalid or ineligible IDs")
    songs = []
    for song in sorted(ids):
        r = by_id[song]
        txt = source(root, r["txt"], r["txt_sha256"])
        audio = source(root, r["audio"], r["audio_sha256"])
        if audio.suffix.lower() == ".txt":
            raise ValueError("audio cannot be a .txt file")
        result = codec.parse(txt.read_bytes())
        if result.model is None:
            raise ValueError("reference is no longer parseable")
        metadata = tags(audio)
        has_lyrics = any(
            "lyric" in k and isinstance(v, str) and v.strip() for k, v in metadata.items()
        )
        songs.append(
            (song, audio, result.model, has_lyrics, strata(r, result.model, audio, metadata))
        )
    counts = {d: collections.Counter(s[4][d] for s in songs) for d in DIMS}
    entries = [
        {
            "song": s[0],
            "strata": {d: s[4][d] if counts[d][s[4][d]] >= 10 else "other" for d in DIMS},
            "v1": s[3],
        }
        for s in songs
    ]
    output.mkdir(parents=True, exist_ok=False)
    for song, audio, model, has_lyrics, _ in songs:
        for variant in ("V0", "V1", "V2"):
            if variant == "V1" and not has_lyrics:
                continue
            dest = output / "inputs" / variant / song
            dest.mkdir(parents=True)
            shutil.copyfile(audio, dest / ("audio" + audio.suffix.lower()))
            if variant == "V2":
                lines = [
                    "".join(n["text"] for n in line["notes"])
                    for voice in model["voices"]
                    for line in voice["lines"]
                ]
                (dest / "lyrics.lyrics").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for d in DIMS:
        expected = {
            v: {e["song"]: e["strata"][d] for e in entries if v != "V1" or e["v1"]}
            for v in ("V0", "V1", "V2")
        }
        (output / f"expected-{d}.json").write_text(json.dumps(expected, sort_keys=True) + "\n")
    doc = {
        "schema": "usn.rss/0",
        "manifest_sha256": sha,
        "bias": BIAS,
        "v1_n": sum(e["v1"] for e in entries),
        "songs": entries,
    }
    (output / "manifest.json").write_text(json.dumps(doc, sort_keys=True, indent=2) + "\n")
    return doc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("manifest", type=Path)
    parser.add_argument("split", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    try:
        doc = build(
            args.manifest,
            args.split,
            args.output,
            resolve("USN_CORPUS_DIR"),
            resolve("USN_WORK_DIR"),
        )
    except (PathError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps({"songs": len(doc["songs"]), "v1_n": doc["v1_n"], "bias": BIAS}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
