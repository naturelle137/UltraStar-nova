# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Frozen offline reference tracker for DS-REC-R; independent of live-pitch tooling."""

import argparse
import hashlib
import json
import random
import sys
import tomllib
from pathlib import Path

import librosa
import numpy as np

from usn.paths import PathError, fail_json, resolve

PARAMS = Path(__file__).with_name("reftrack-v1.toml")


def track(wav: Path) -> dict:
    raw = PARAMS.read_bytes()
    cfg = tomllib.loads(raw.decode())
    y, sr = librosa.load(wav, sr=cfg["sample_rate"], mono=True)
    if not len(y):
        raise ValueError("empty WAV")
    hop = cfg["hop_length"]
    f0, voiced, prob = librosa.pyin(
        y,
        fmin=cfg["fmin_hz"],
        fmax=cfg["fmax_hz"],
        sr=sr,
        frame_length=cfg["frame_length"],
        hop_length=hop,
    )
    times = librosa.frames_to_time(np.arange(len(f0)), sr=sr, hop_length=hop)
    frames = [
        {"t_s": round(float(t), 6), "f0_hz": round(float(f), 6), "confidence": round(float(p), 6)}
        for t, f, v, p in zip(times, f0, voiced, prob, strict=True)
        if v and np.isfinite(f) and p >= cfg["min_probability"]
    ]
    onset_frames = librosa.onset.onset_detect(
        y=y, sr=sr, hop_length=hop, wait=cfg["onset_wait"], backtrack=False
    )
    onsets = [
        round(float(t), 6) for t in librosa.frames_to_time(onset_frames, sr=sr, hop_length=hop)
    ]
    return {
        "schema": "usn.reftrack/1",
        "parameter_version": cfg["version"],
        "parameter_sha256": hashlib.sha256(raw).hexdigest(),
        "wav_sha256": hashlib.sha256(wav.read_bytes()).hexdigest(),
        "frames": frames,
        "onsets_s": onsets,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run")
    run.add_argument("--wav", type=Path, required=True)
    run.add_argument("--out", type=Path, required=True)
    sample = sub.add_parser("spot-check")
    sample.add_argument("--input", type=Path, required=True)
    sample.add_argument("--seed", type=int, required=True)
    sample.add_argument("--count", type=int, default=10)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "run":
            work = resolve("USN_WORK_DIR")
            out = args.out.resolve()
            if not out.is_relative_to(work):
                raise ValueError("output must be under USN_WORK_DIR")
            if out == args.wav.resolve() or (out.exists() and out.samefile(args.wav)):
                raise ValueError("output must differ from input WAV")
            result = track(args.wav)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
            print(json.dumps({"ok": True, "out": str(out)}))
        else:
            if args.count < 0:
                raise ValueError("count must be non-negative")
            data = json.loads(args.input.read_text())
            rng = random.Random(args.seed)
            result = {
                key: sorted(
                    rng.sample(data[key], min(args.count, len(data[key]))),
                    key=lambda x: x["t_s"] if isinstance(x, dict) else x,
                )
                for key in ("frames", "onsets_s")
            }
            print(json.dumps({"ok": True, "seed": args.seed, **result}))
        return 0
    except PathError as e:
        return fail_json(e)
    except (OSError, ValueError, KeyError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
