# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Validate DS-REC-R replay inputs and inject them into the AT-02 microphone."""

import hashlib
import json
import re
import time
import tomllib
import wave
from pathlib import Path

from usn import audio

PARAMS = Path(__file__).with_name("reftrack-v1.toml")


def validate(manifest: Path, work: Path) -> tuple[dict, Path]:
    data = json.loads(manifest.read_text())
    keys = {
        "schema",
        "song_id",
        "wav",
        "wav_sha256",
        "truth",
        "tracker_version",
        "source_kind",
        "realism_note",
        "settings",
    }
    if not isinstance(data, dict) or set(data) != keys or data["schema"] != "usn.replay/0":
        raise ValueError("invalid replay manifest fields or schema")
    for key in ("song_id", "source_kind", "realism_note"):
        if not isinstance(data[key], str) or not data[key].strip():
            raise ValueError(f"missing {key}")
    if not isinstance(data["wav_sha256"], str) or not re.fullmatch(
        r"[0-9a-f]{64}", data["wav_sha256"]
    ):
        raise ValueError("invalid WAV hash")
    paths = []
    for key in ("wav", "truth"):
        value = data[key]
        if not isinstance(value, str) or not value or Path(value).is_absolute():
            raise ValueError(f"{key} must be a relative path")
        path = (work / value).resolve()
        if not path.is_relative_to(work) or not path.is_file():
            raise ValueError(f"{key} missing or outside USN_WORK_DIR")
        paths.append(path)
    digest = hashlib.sha256(paths[0].read_bytes()).hexdigest()
    if digest != data["wav_sha256"]:
        raise ValueError("WAV hash mismatch")
    params = PARAMS.read_bytes()
    version = tomllib.loads(params.decode())["version"]
    if data["tracker_version"] != version:
        raise ValueError("unknown tracker version")
    truth = json.loads(paths[1].read_text())
    if (
        not isinstance(truth, dict)
        or truth.get("schema") != "usn.reftrack/1"
        or truth.get("wav_sha256") != digest
        or truth.get("parameter_version") != version
        or truth.get("parameter_sha256") != hashlib.sha256(params).hexdigest()
        or not isinstance(truth.get("frames"), list)
        or not isinstance(truth.get("onsets_s"), list)
    ):
        raise ValueError("reference truth does not match WAV and tracker parameters")
    settings = data["settings"]
    if (
        not isinstance(settings, dict)
        or not {"quantum"} <= set(settings)
        or set(settings) - {"quantum", "delay_ms"}
    ):
        raise ValueError("invalid replay settings")
    if type(settings["quantum"]) is not int or settings["quantum"] <= 0:
        raise ValueError("invalid quantum")
    if "delay_ms" in settings and (
        type(settings["delay_ms"]) not in (int, float) or not 0 <= settings["delay_ms"] <= 1000
    ):
        raise ValueError("invalid delay")
    with wave.open(str(paths[0]), "rb") as wav:
        if (
            wav.getsampwidth() != 2
            or wav.getframerate() != audio.RATE
            or wav.getnchannels() not in (1, 2)
            or wav.getnframes() == 0
        ):
            raise ValueError("WAV must be nonempty 48 kHz 16-bit mono or stereo PCM")
        if "delay_ms" in settings and wav.getnchannels() != 2:
            raise ValueError("delay measurement requires stereo")
    return data, paths[0]


def replay(manifest: Path, work: Path, out: Path) -> dict:
    import numpy as np
    from scipy.signal import fftconvolve

    data, wav = validate(manifest, work)
    out = out.resolve()
    truth_path = (work / data["truth"]).resolve()
    if (
        not out.is_relative_to(work)
        or out in (wav, truth_path, manifest.resolve())
        or (
            out.exists()
            and (out.samefile(wav) or out.samefile(truth_path) or out.samefile(manifest))
        )
    ):
        raise ValueError("record must be under USN_WORK_DIR and distinct from inputs")
    if out.exists():
        raise FileExistsError(f"record already exists: {out}")
    source, rate = audio.read_wav(wav)
    duration = len(source[0]) / rate
    result = audio.setup(len(source))
    if not result["ok"]:
        raise RuntimeError(result["error"])
    import tempfile

    with tempfile.TemporaryDirectory(dir=work) as td:
        cap_path = Path(td) / "capture.wav"
        rec = audio.record(cap_path, duration + 2, channels=len(source))
        player = None
        try:
            time.sleep(0.5)
            started = time.time_ns()
            player = audio.inject(wav)
            if player.wait(timeout=duration + 10) != 0:
                raise RuntimeError("AT-02 playback failed")
            ended = time.time_ns()
            rec.wait(timeout=10)
        finally:
            for proc in (player, rec):
                if proc is not None and proc.poll() is None:
                    proc.kill()
                    proc.wait()
        capture, capture_rate = audio.read_wav(cap_path)
    if (
        capture_rate != rate
        or len(capture) != len(source)
        or len(capture[0]) < round((duration + 2) * rate)
    ):
        raise ValueError("capture format mismatch")
    ref = np.asarray(source[0])
    got = np.asarray(capture[0])
    if not np.any(ref):
        raise ValueError("silent WAV cannot be aligned for discontinuity detection")
    corr = fftconvolve(got, ref[::-1], mode="valid")
    offset = int(np.argmax(corr))
    if len(got) - offset < len(ref):
        raise ValueError("incomplete capture")
    quantum = data["settings"]["quantum"]
    events = []
    for start in range(0, len(ref), quantum):
        stop = min(start + quantum, len(ref))
        error = max(
            float(
                np.sqrt(
                    np.mean(
                        (
                            np.asarray(ch[start:stop])
                            - np.asarray(cap[offset + start : offset + stop])
                        )
                        ** 2
                    )
                )
            )
            for ch, cap in zip(source, capture, strict=True)
        )
        if error > 0.03:
            events.append({"start_s": start / rate, "end_s": stop / rate})
    record = {
        "schema": "usn.replay-record/0",
        "song_id": data["song_id"],
        "wav_sha256": data["wav_sha256"],
        "tracker_version": data["tracker_version"],
        "play_started_unix_ns": started,
        "play_ended_unix_ns": ended,
        "capture_offset_samples": offset,
        "sample_rate": rate,
        "discontinuities": events,
    }
    if "delay_ms" in data["settings"]:
        left = np.asarray(capture[0][offset : offset + len(ref)])
        right = np.asarray(capture[1][offset : offset + len(ref)])
        cross = fftconvolve(right, left[::-1], mode="full")
        measured = (int(np.argmax(cross)) - len(left) + 1) * 1000 / rate
        record["channel_delay_ms"] = measured
        record["delay_within_quantum"] = (
            abs(measured - data["settings"]["delay_ms"]) <= quantum * 1000 / rate
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x") as record_file:
        record_file.write(json.dumps(record, sort_keys=True) + "\n")
    return {
        "ok": not events and record.get("delay_within_quantum", True),
        "record": str(out),
        "discontinuities": len(events),
    }
