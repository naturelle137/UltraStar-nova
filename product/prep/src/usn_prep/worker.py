# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-prep worker process (ADR-0032): one song per run, events as JSON lines on stdout.

    python -m usn_prep --wav INPUT.wav --source SONG.mp3 --out DIR [--model-dir DIR] [--threads N]

INPUT.wav: 44.1 kHz 16-bit PCM from the product decoder (same start alignment as playback).
SONG.mp3: the original file (name, embedded lyrics tag, sidecar `.lrc`); never written.
DIR: empty output directory; on success it holds `song.txt` and `prep.json`, on failure nothing
the product reads. Stages: separate -> pitch -> lyrics -> pair -> assemble (ADR-0032).

Events (`usn.prep-event/0`, one JSON object per line, flushed):
  {"event": "progress", "stage": S, "progress": 0..1}       overall progress, S = current stage
  {"event": "done", "flags": [...], "reason": R|null, ...}  exit 0; flags ["lyrics-free"] and
                                                            reason "MISSING_LYRICS" without lyrics
  {"event": "failed", "reason": R, "detail": text}          exit 1; R = STAGE_CRASH | INPUT_INVALID
The product cancels by ending the process; the worker holds no state outside DIR.
"""

import argparse
import hashlib
import json
import os
import sys
import time
import traceback
import wave
from pathlib import Path

import numpy as np

from usn_prep import PIPELINE, lyrics, pair, pitch, song, spleeter_np

SCHEMA = "usn.prep-event/0"
# Exported by product/prep/export/spleeter_onnx.py from the Spleeter 2stems checkpoint (ADR-0033).
SPLEETER = ("spleeter-2stems-onnx/spleeter-2stems.onnx",
            "5e37dba9d1051f50d5259c6fb82c16f79579b0ad4176c26b513fdbb3fdf2179c")  # fmt: skip
# Overall progress share of each stage start.
STAGES = {"separate": 0.0, "pitch": 0.55, "lyrics": 0.9, "assemble": 0.95}


def emit(event: str, **fields) -> None:
    sys.stdout.write(json.dumps({"schema": SCHEMA, "event": event, **fields}) + "\n")
    sys.stdout.flush()


def progress(stage: str, within: float = 0.0) -> None:
    names = list(STAGES)
    i = names.index(stage)
    start = STAGES[stage]
    end = STAGES[names[i + 1]] if i + 1 < len(names) else 1.0
    emit("progress", stage=stage, progress=round(start + (end - start) * within, 4))


def model_dir(arg: Path | None) -> Path:
    if arg:
        return arg
    if os.environ.get("USN_MODEL_DIR"):
        return Path(os.environ["USN_MODEL_DIR"])
    data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    return Path(data) / "usn/models"


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """16-bit PCM WAV -> (float32 [samples, 2], rate); mono is duplicated."""
    with wave.open(str(path), "rb") as w:
        nch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width != 2 or nch not in (1, 2) or n == 0:
        raise ValueError(f"unsupported WAV: {nch} ch, {8 * width} bit, {n} frames")
    x = np.frombuffer(raw, dtype="<i2").reshape(n, nch).astype(np.float32) / 32768.0
    return (np.repeat(x, 2, axis=1) if nch == 1 else x), rate


def write_mono(path: Path, x: np.ndarray, rate: int) -> None:
    pcm = np.clip(np.rint(x * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def separate(x: np.ndarray, rate: int, models: Path, threads: int) -> tuple[np.ndarray, dict]:
    """Vocal estimate (mono) and the stamp of the method used."""
    rel, digest = SPLEETER
    path = models / rel
    if rate == spleeter_np.RATE and path.is_file():
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual == digest:
            run = spleeter_np.onnx_unet(str(path), threads)
            voc, _acc = spleeter_np.separate(x, run, lambda f: progress("separate", f))
            return voc.mean(axis=1), {"method": "spleeter-2stems-onnx", "model_sha256": digest}
        fallback = "model_hash_mismatch"
    else:
        fallback = "model_missing" if rate == spleeter_np.RATE else "rate_not_44100"
    if np.array_equal(x[:, 0], x[:, 1]):
        return x[:, 0].copy(), {"method": "mix", "fallback": fallback}
    from usn import vocalcut

    _acc, voc = vocalcut.spectral_mask(x.T.astype(np.float64))
    return voc.mean(axis=0).astype(np.float32), {"method": "mask", "fallback": fallback}


def run(a: argparse.Namespace) -> dict:
    from usn import contour

    t0 = time.monotonic()
    work = a.out / "work"
    work.mkdir(parents=True, exist_ok=True)
    progress("separate")
    x, rate = read_wav(a.wav)
    duration = x.shape[0] / rate
    vocals, sep = separate(x, rate, model_dir(a.model_dir), a.threads)
    del x
    stem = work / "vocals.wav"
    write_mono(stem, vocals, rate)
    del vocals
    progress("pitch")
    notes = pitch.correct_register(contour.contour(stem)["notes"])
    progress("lyrics")
    lyr = lyrics.load(a.source)
    progress("assemble")
    lines, facts = pair.pair(notes, lyr.lines, lyr.starts)
    if not lines:
        raise song.SongError("NO_NOTES", "no sung note found")
    artist, title = song.split_name(a.source.stem)
    _model, txt = song.build(lines, a.source.name, title, artist, lyr.language)
    (a.out / "song.txt").write_bytes(txt)
    stem.unlink(missing_ok=True)
    work.rmdir()
    free = lyr.source == "none"
    digest = hashlib.sha256(a.source.read_bytes()).hexdigest()
    record = {
        "schema": "usn.prep/0",
        "pipeline": PIPELINE,
        "source": {"name": a.source.name, "sha256": digest},
        "duration_s": round(duration, 3),
        "stages": {"separate": sep, "pitch": {"method": "usn.contour/1+phrase-register/1"},
                   "lyrics": {"source": lyr.source, "language": lyr.language,
                              "syllables": lyr.syllables},
                   "pair": facts},
        "flags": ["lyrics-free"] if free else [],
        "reason": "MISSING_LYRICS" if free else None,
        "seconds": round(time.monotonic() - t0, 1),
    }  # fmt: skip
    (a.out / "prep.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    return record


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-prep", description=__doc__.splitlines()[0])
    ap.add_argument("--wav", type=Path, required=True)
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model-dir", type=Path)
    ap.add_argument("--threads", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    a = ap.parse_args(argv)
    try:
        record = run(a)
    except song.SongError as e:
        emit("failed", reason="STAGE_CRASH", detail=f"{e.reason}: {e.detail}")
        return 1
    except (OSError, ValueError, wave.Error) as e:
        emit("failed", reason="INPUT_INVALID", detail=str(e))
        return 1
    except Exception as e:  # noqa: BLE001 - every failure ends in a defined event (DR-IF03)
        traceback.print_exc(file=sys.stderr)
        emit("failed", reason="STAGE_CRASH", detail=f"{type(e).__name__}: {e}")
        return 1
    emit("done", flags=record["flags"], reason=record["reason"], duration_s=record["duration_s"],
         method=record["stages"]["separate"]["method"])  # fmt: skip
    return 0
