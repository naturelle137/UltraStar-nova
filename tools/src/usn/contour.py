# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.contour: SP-A2.3 pitch contour and rule-based note segmentation baseline (ST2, classical).

Mono WAV -> f0 contour with voicing and confidence (librosa pYIN) -> note events. Tooling only:
no product-stack choice (DR-AD01), no maturity credit; independent of `usn.reftrack` (frozen
tracker, neither imported nor changed). Run:
`python -m usn.contour run --wav IN.wav --out OUT.json` (OUT under USN_WORK_DIR; the result may
carry per-song derived data, so it never goes into the repo).

Result (`usn.contour/1`, canonical JSON, deterministic for fixed input and parameters):
- `stamp`: `parameters` (all of `PARAMS`), `parameters_sha256`, `wav_sha256`, library versions.
- `frames`: every analysis frame `{t_s, f0_hz | null, voiced, confidence}`; `voiced` = reliable.
  The contour alone is a complete SP-F5 input; note segmentation may fail without invalidating it.
- `notes`: `{start_s, duration_s, onset_s, offset_s, pitch, pitch_midi, confidence}`; `pitch` is the
  integer MIDI number, `onset_s`/`offset_s` repeat start/end under the names `usn.metrics` reads
  (`sp_k2`, `sp_k3` run directly on `notes`). Values on fixtures carry no threshold verdict.
- `unreliable_regions`: maximal spans `{start_s, end_s, reason}` without reliable pitch
  (`unvoiced`, or `short` for a voiced run too brief to be a note). They yield no notes.

Rules: a frame is reliable when pYIN calls it voiced, its voicing probability reaches
`min_probability`, f0 is finite and the frame RMS reaches `min_rms`. The default
`min_probability` is 0: pYIN's own voicing decision plus the RMS gate decide, because the voicing
probability is not calibrated for a cut on separated vocal stems (docs/evidence/reports/st2-l1.md
§5). A note is a maximal run of
reliable frames; a gap of unreliable frames ends it (so repeated same-pitch notes need a gap).
Inside a run a pitch step starts a new note when `split_frames` consecutive frames deviate from the
running median of the current note by more than `split_semitones`. Notes shorter than
`min_note_s` are dropped and listed. Note pitch = median frame pitch, rounded to the semitone;
confidence = mean voicing probability of its frames.

Prototype assumptions (left open by the specs, all stamped; none is a measured or decided value):
- 12-TET with A4 = 440 Hz, MIDI pitch (`usn.metrics` reference convention); no tuning estimation.
- Range 65..1047 Hz (C2..C6); 22.05 kHz analysis, 2048-sample frames, 256-sample hop.
- The thresholds in `PARAMS` and the frame-to-time mapping: frame time is the frame centre,
  note start = first frame time, end = last frame time + one hop (onsets are biased by up to
  about half a frame window).
- Vibrato (about +-0.5 semitone) stays inside one note; singing glides longer than
  `split_frames` frames over `split_semitones` split the note.
"""

import argparse
import hashlib
import json
import statistics
import sys
from pathlib import Path

import librosa
import numpy as np

from usn.paths import PathError, fail_json, resolve

SCHEMA = "usn.contour/1"
PARAMS = {
    "sample_rate": 22050,
    "fmin_hz": 65.0,
    "fmax_hz": 1047.0,
    "frame_length": 2048,
    "hop_length": 256,
    "min_probability": 0.0,
    "min_rms": 0.005,
    "split_semitones": 0.7,
    "split_frames": 3,
    "min_note_s": 0.08,
}


def _midi(f0: float) -> float:
    return 69.0 + 12.0 * float(np.log2(f0 / 440.0))


def _spans(flags: list[bool], hop_s: float):
    """Maximal runs of equal flag as (flag, first, last_inclusive)."""
    i = 0
    while i < len(flags):
        j = i
        while j + 1 < len(flags) and flags[j + 1] == flags[i]:
            j += 1
        yield flags[i], i, j
        i = j + 1


def _split_run(midi: list[float], p: dict) -> list[tuple[int, int]]:
    """Split one reliable run at pitch steps; returns (first, last_inclusive) index pairs."""
    segs, start, n = [], 0, len(midi)
    i = 0
    while i < n:
        med = statistics.median(midi[start : i + 1]) if i > start else midi[start]
        k = p["split_frames"]
        if i > start and i + k <= n:
            window = midi[i : i + k]
            if all(abs(m - med) > p["split_semitones"] for m in window):
                segs.append((start, i - 1))
                start = i
        i += 1
    segs.append((start, n - 1))
    return segs


def contour(wav: Path, params: dict | None = None) -> dict:
    p = {**PARAMS, **(params or {})}
    y, sr = librosa.load(wav, sr=p["sample_rate"], mono=True)
    if not len(y):
        raise ValueError("empty WAV")
    hop = p["hop_length"]
    f0, voiced, prob = librosa.pyin(
        y,
        fmin=p["fmin_hz"],
        fmax=p["fmax_hz"],
        sr=sr,
        frame_length=p["frame_length"],
        hop_length=hop,
    )
    rms = librosa.feature.rms(y=y, frame_length=p["frame_length"], hop_length=hop)[0]
    n = min(len(f0), len(rms))
    hop_s = hop / sr
    times = [i * hop_s for i in range(n)]
    ok = [
        bool(voiced[i])
        and bool(np.isfinite(f0[i]))
        and float(prob[i]) >= p["min_probability"]
        and float(rms[i]) >= p["min_rms"]
        for i in range(n)
    ]
    frames = [
        {
            "t_s": round(times[i], 6),
            "f0_hz": round(float(f0[i]), 6) if ok[i] else None,
            "voiced": ok[i],
            "confidence": round(float(prob[i]) if np.isfinite(prob[i]) else 0.0, 6),
        }
        for i in range(n)
    ]
    notes, regions = [], []

    def region(first: int, last: int, reason: str):
        regions.append(
            {
                "start_s": round(times[first], 6),
                "end_s": round(times[last] + hop_s, 6),
                "reason": reason,
            }
        )

    for flag, a, b in _spans(ok, hop_s):
        if not flag:
            region(a, b, "unvoiced")
            continue
        midi = [_midi(float(f0[i])) for i in range(a, b + 1)]
        for s, e in _split_run(midi, p):
            first, last = a + s, a + e
            dur = (last - first + 1) * hop_s
            if dur < p["min_note_s"]:
                region(first, last, "short")
                continue
            med = statistics.median(midi[s : e + 1])
            conf = sum(float(prob[i]) for i in range(first, last + 1)) / (last - first + 1)
            start = times[first]
            notes.append(
                {
                    "start_s": round(start, 6),
                    "duration_s": round(dur, 6),
                    "onset_s": round(start, 6),
                    "offset_s": round(start + dur, 6),
                    "pitch": int(round(med)),
                    "pitch_midi": round(med, 4),
                    "confidence": round(conf, 6),
                }
            )
    canon = json.dumps(p, sort_keys=True, separators=(",", ":"))
    return {
        "schema": SCHEMA,
        "stamp": {
            "parameters": p,
            "parameters_sha256": hashlib.sha256(canon.encode()).hexdigest(),
            "wav_sha256": hashlib.sha256(wav.read_bytes()).hexdigest(),
            "librosa": librosa.__version__,
            "numpy": np.__version__,
        },
        "frames": frames,
        "notes": notes,
        "unreliable_regions": sorted(regions, key=lambda r: r["start_s"]),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="SP-A2.3 pitch contour and note baseline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run")
    run.add_argument("--wav", type=Path, required=True)
    run.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
        out = args.out.resolve()
        if not out.is_relative_to(work):
            raise ValueError("output must be under USN_WORK_DIR")
        if out == args.wav.resolve():
            raise ValueError("output must differ from input WAV")
        result = contour(args.wav)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
        print(json.dumps({"ok": True, "out": str(out), "notes": len(result["notes"])}))
        return 0
    except PathError as e:
        return fail_json(e)
    except (OSError, ValueError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
