# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""WP-M2-34 MS3: DS-DEV-only product baseline; all song data stays in USN_WORK_DIR.

Run through with-corpus: python -m usn_prep.evaluate baseline RUN.
The parent runs each song in RC-SIM; --one is its scoped child, never a public sample selector.
"""

import argparse
import hashlib
import json
import statistics
import subprocess
import sys
import time

import numpy as np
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


def rsyl(lines, onsets, frames, original_notes):
    """Experimental =rsyl: DP word anchors, equal voiced-time subdivisions, median pitch.

    This is not forced alignment: every anchor comes from product pairing, never .txt times.
    """
    tokens = [(li, text) for li, line in enumerate(lines) for text in line]
    if len(tokens) != len(onsets):
        raise ValueError("syllable count differs")
    words = []
    for i, (li, _text) in enumerate(tokens):
        if i == 0 or tokens[i - 1][0] != li or tokens[i - 1][1].endswith((" ", "\t")):
            words.append([])
        words[-1].append(i)
    t = np.array([f["t_s"] for f in frames if f["voiced"] and f["f0_hz"]])
    midi = np.array(
        [69 + 12 * np.log2(f["f0_hz"] / 440) for f in frames if f["voiced"] and f["f0_hz"]]
    )
    cues = list(onsets)
    for j, indices in enumerate(words):
        end = onsets[words[j + 1][0]] if j + 1 < len(words) else float("inf")
        voiced = t[(t >= onsets[indices[0]]) & (t < end)]
        if len(voiced) >= len(indices):
            for k, index in enumerate(indices[1:], 1):
                cues[index] = float(voiced[len(voiced) * k // len(indices)])
    notes = []
    hop = contour.PARAMS["hop_length"] / contour.PARAMS["sample_rate"]
    for i, start in enumerate(cues):
        end = cues[i + 1] if i + 1 < len(cues) else float("inf")
        selected = (t >= start) & (t < end)
        if selected.any():
            pitch = int(round(float(np.median(midi[selected]))))
            stop = min(float(t[selected][-1]) + hop, end)
        else:
            nearest = min(original_notes, key=lambda n: abs(n["onset_s"] - start))
            pitch, stop = nearest["pitch"], start + pair.BEAT_S
        notes.append({"onset_s": start, "offset_s": max(start + pair.BEAT_S, stop), "pitch": pitch})
    sung = [[] for _ in lines]
    for n, (li, text) in zip(pair.snap(notes), tokens, strict=True):
        sung[li].append({**n, "text": text})
    return sung


def candidate(rec, directory, source):
    directory.mkdir()
    base = json.loads((source / rec["id"] / "baseline.json").read_text())
    ref = reference(rec)
    lines = lyric_lines(ref)
    sung = rsyl(lines, base["onsets"], base["contour"]["frames"], base["contour"]["notes"])
    _model, txt = song.build(
        sung, "input.wav", "Evaluation", None, {"English": "en", "German": "de"}[rec["language"]]
    )
    (directory / "song.txt").write_bytes(txt)
    onsets = projection(lines, sung)
    row = {
        "id": rec["id"],
        "language": rec["language"],
        "onsets": onsets,
        "k4": metrics.sp_k4_song(ref, aligned(ref, onsets)),
        "lost_syllables": 0,
        "baseline_sha256": hashlib.sha256(
            (source / rec["id"] / "baseline.json").read_bytes()
        ).hexdigest(),
    }
    (directory / "candidate.json").write_text(json.dumps(row))


def report(records, directory, source):
    by_stage, onset_errors, note_timing = {}, {}, {}
    for stage, root in (("baseline", source), ("candidate", directory)):
        songs, errors, note_songs = [], {}, []
        for rec in records:
            row = json.loads((root / rec["id"] / f"{stage}.json").read_text())
            if stage == "candidate":
                digest = hashlib.sha256(
                    (source / rec["id"] / "baseline.json").read_bytes()
                ).hexdigest()
                if row["baseline_sha256"] != digest:
                    raise ValueError("candidate baseline changed")
            ref = reference(rec)
            positions = aligned(ref, row["onsets"])
            generated = selfcheck.voices(gt.derive_file(root / rec["id"] / "song.txt"))[0]
            note_songs.append(
                {"id": rec["id"], "ref": ref, "gen": generated, "language": rec["language"]}
            )
            songs.append(
                {"id": rec["id"], "language": rec["language"], "ref": ref, "aligned": positions}
            )
            errors[rec["id"]] = statistics.median(
                abs(n["onset_s"] - a["onset_s"]) * 1000
                for n, a in zip(ref, positions, strict=True)
                if a is not None
            )
        by_stage[stage] = metrics.sp_k4(songs)
        onset_errors[stage] = errors
        note_timing[stage] = {
            lang: metrics.sp_k3([r for r in note_songs if r["language"] == lang])
            for lang in ("English", "German")
        }
    gains = {}
    for lang in ("English", "German"):
        ids = [r["id"] for r in records if r["language"] == lang]
        a, b = by_stage["baseline"], by_stage["candidate"]
        delta = statistics.mean(
            b["per_song"][i]["syllable_share"] - a["per_song"][i]["syllable_share"] for i in ids
        )
        gains[lang] = {
            "syllable_share_gain": delta,
            "paired_ci95": metrics.bootstrap_ci(
                [
                    b["per_song"][i]["syllable_share"] - a["per_song"][i]["syllable_share"]
                    for i in ids
                ]
            ),
            "passes": delta >= 0.05,
            "median_song_onset_ms": {
                stage: statistics.median(onset_errors[stage][i] for i in ids) for stage in by_stage
            },
        }
    out = {
        "k4": by_stage,
        "note_timing_sp_k3": note_timing,
        "paired": gains,
        "lost_syllables": 0,
        "decision": "continue" if all(g["passes"] for g in gains.values()) else "stop",
    }
    print(json.dumps(out, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage", choices=["baseline", "candidate", "report"])
    ap.add_argument("run")
    ap.add_argument("--one")
    ap.add_argument("--baseline")
    a = ap.parse_args()
    if a.stage != "baseline" and not a.baseline:
        ap.error("candidate/report require --baseline RUN")
    for name in (a.run, a.baseline):
        if name is not None and (not name or "/" in name or name in {".", ".."}):
            ap.error("run IDs must be directory names")
    records, info = sample()
    directory = resolve("USN_WORK_DIR") / "runs" / a.run
    source = resolve("USN_WORK_DIR") / "runs" / (a.baseline or a.run)
    if a.stage == "report":
        for root in (source, directory):
            if json.loads((root / "sample.json").read_text()) != info:
                raise ValueError("sample changed since measurement")
        report(records, directory, source)
        return
    if a.one:
        rec = next(r for r in records if r["id"] == a.one)
        if a.stage == "baseline":
            baseline(rec, directory / rec["id"])
        else:
            candidate(rec, directory / rec["id"], source)
        return
    if directory.exists():
        if json.loads((directory / "sample.json").read_text()) != info:
            raise ValueError("sample changed since measurement")
    else:
        work.new_run(resolve("USN_WORK_DIR"), a.run, sys.argv)
        (directory / "sample.json").write_text(json.dumps(info, indent=1))
    for i, rec in enumerate(records):
        song_dir = directory / rec["id"]
        if (song_dir / f"{a.stage}.json").exists():
            continue
        scope_id = f"{a.run}-{i:02d}"
        while (resolve("USN_WORK_DIR") / "runs" / scope_id).exists():
            scope_id += "-retry"
        if song_dir.exists():
            song_dir.rename(directory / f"{rec['id']}.interrupted-{scope_id}")
        extra = ["--baseline", a.baseline] if a.baseline else []
        result = rcsim.run(
            rcsim.load_config(),
            "LC-0",
            [sys.executable, "-m", "usn_prep.evaluate", a.stage, a.run, "--one", rec["id"], *extra],
            resolve("USN_WORK_DIR"),
            run_id=scope_id,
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
            raise SystemExit("scoped measurement failed; inspect run output")
        time.sleep(3)  # Give other measurement jobs and gate host tests a turn at the lock.


if __name__ == "__main__":
    main()
