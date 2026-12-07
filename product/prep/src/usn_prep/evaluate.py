# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""WP-M2-34 MS3: DS-DEV-only product baseline; all song data stays in USN_WORK_DIR.

Run through with-corpus: python -m usn_prep.evaluate baseline RUN.
The parent runs each song in RC-SIM; --one is its scoped child, never a public sample selector.
"""

import argparse
import hashlib
import json
import subprocess
import sys

from usn import contour, corpus, gt, metrics, rcsim, selfcheck, work
from usn.paths import REPO_ROOT, resolve

from usn_prep import pair, song, worker

SPLIT = REPO_ROOT / "docs/evidence/splits/split-v2.json"


def sample():
    split = json.loads(SPLIT.read_text())
    records, digest = corpus.load_manifest(resolve("USN_WORK_DIR") / "manifests/corpus-v2.jsonl")
    if digest != split["manifest_sha256"]:
        raise ValueError("manifest differs from split-v2")
    dev, held = set(split["dev_ids"]), set(split["ho_ids"])
    selected = []
    for language in ("English", "German"):
        eligible = sorted(
            (
                r
                for r in records
                if r["id"] in dev
                and r["voices"] == 1
                and r.get("language") == language
                and r.get("audio")
            ),
            key=lambda r: r["id"],
        )
        if len(eligible) < 10:
            raise ValueError("fewer than ten eligible songs")
        selected.extend(eligible[:10])
    if set(r["id"] for r in selected) & held:
        raise ValueError("held-out overlap")
    return selected, {
        "manifest_sha256": digest,
        "split_sha256": hashlib.sha256(SPLIT.read_bytes()).hexdigest(),
        "ids": [r["id"] for r in selected],
        "selection": "first 10 IDs per en/de; single voice; DS-DEV",
    }


def reference(rec):
    return selfcheck.voices(gt.derive_file(resolve("USN_CORPUS_DIR") / rec["txt"]))[0]


def lyric_lines(ref):
    lines = {}
    for n in ref:
        if metrics._is_text_syllable(n):
            lines.setdefault(n["line"], []).append(n["syllable"])
    return list(lines.values())


def projection(lines, sung):
    """Follow character offsets, including joined syllables; never match by reference time."""
    tokens = [s for line in lines for s in line]
    notes = [n for line in sung for n in line if n["text"] != pair.CONTINUATION]
    if "".join(tokens) != "".join(n["text"] for n in notes):
        raise ValueError("product lost or reordered text")
    onsets, j, end, position = [], 0, len(notes[0]["text"]) if notes else 0, 0
    for token in tokens:
        while position >= end:
            j += 1
            end += len(notes[j]["text"])
        onsets.append(notes[j]["beat"] * pair.BEAT_S)
        position += len(token)
    return onsets


def aligned(ref, onsets):
    it = iter(onsets)
    out = [{"onset_s": next(it)} if metrics._is_text_syllable(n) else None for n in ref]
    if next(it, None) is not None:
        raise ValueError("extra syllable")
    return out


def baseline(rec, directory):
    directory.mkdir()
    wav = directory / "input.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-i",
            str(resolve("USN_CORPUS_DIR") / rec["audio"]),
            "-map",
            "0:a:0",
            "-ac",
            "2",
            "-ar",
            "44100",
            "-c:a",
            "pcm_s16le",
            str(wav),
        ],
        check=True,
    )
    x, rate = worker.read_wav(wav)
    vocals, separation = worker.separate(x, rate, worker.model_dir(None), 2)
    if separation["method"] != "spleeter-2stems-onnx":
        raise ValueError(f"product separation fallback: {separation}")
    del x
    stem = directory / "vocals.wav"
    worker.write_mono(stem, vocals, rate)
    del vocals
    result = contour.contour(stem)
    ref = reference(rec)
    lines = lyric_lines(ref)
    sung, facts = pair.pair(result["notes"], lines)
    _model, txt = song.build(
        sung, "input.wav", "Evaluation", None, {"English": "en", "German": "de"}[rec["language"]]
    )
    (directory / "song.txt").write_bytes(txt)
    onsets = projection(lines, sung)
    row = {
        "id": rec["id"],
        "language": rec["language"],
        "separation": separation,
        "contour": result,
        "onsets": onsets,
        "facts": facts,
        "k4": metrics.sp_k4_song(ref, aligned(ref, onsets)),
        "lost_syllables": 0,
    }
    (directory / "baseline.json").write_text(json.dumps(row))
    wav.unlink()
    stem.unlink()
    print(json.dumps({"id": rec["id"], "k4": row["k4"]}), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage", choices=["baseline"])
    ap.add_argument("run")
    ap.add_argument("--one")
    a = ap.parse_args()
    records, info = sample()
    directory = resolve("USN_WORK_DIR") / "runs" / a.run
    if a.one:
        rec = next(r for r in records if r["id"] == a.one)
        baseline(rec, directory / rec["id"])
        return
    work.new_run(resolve("USN_WORK_DIR"), a.run, sys.argv)
    (directory / "sample.json").write_text(json.dumps(info, indent=1))
    for i, rec in enumerate(records):
        result = rcsim.run(
            rcsim.load_config(),
            "LC-0",
            [sys.executable, "-m", "usn_prep.evaluate", a.stage, a.run, "--one", rec["id"]],
            resolve("USN_WORK_DIR"),
            run_id=f"{a.run}-{i:02d}",
            capture=True,
        )
        print(
            json.dumps(
                {
                    "song": i + 1,
                    "id": rec["id"],
                    "valid": result["valid"],
                    "exit_code": result["exit_code"],
                }
            ),
            flush=True,
        )
        if result["exit_code"]:
            raise SystemExit("scoped baseline failed; inspect run output")


if __name__ == "__main__":
    main()
