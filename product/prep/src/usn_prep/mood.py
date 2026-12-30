# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Cheap audio features of a song for its mood (#865, ADR-0865).

    python -m usn_prep mood-features [--rate HZ] < s16le-mono

The product decodes the song and pipes it in (mono 16-bit little-endian PCM), so this reads any
format the game plays and writes nothing. Out: one JSON object (`usn.mood-features/1`) on stdout.
The rules that turn the features into moods are in the product core (`usn_library::mood`), so they
change without analysing a song again. numpy only: a run costs about a second of one core.
"""

import argparse
import json
import sys

import numpy as np

SCHEMA = "usn.mood-features/1"
RATE = 22050
FRAME = 2048
HOP = 512
CHUNK = 512  # frames per FFT batch
# Frames below this level (dBFS) are silence: they say nothing about the song.
SILENCE_DB = -60.0
BPM_MIN, BPM_MAX = 60.0, 200.0
# Krumhansl-Kessler key profiles, from C.
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def _spectra(x: np.ndarray):
    """Magnitude spectra of the signal in batches of at most CHUNK frames."""
    n = 1 + (len(x) - FRAME) // HOP
    window = np.hanning(FRAME).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(x, FRAME)[::HOP][:n]
    for i in range(0, n, CHUNK):
        part = frames[i : i + CHUNK]
        yield np.sqrt(np.mean(part * part, axis=1)), np.abs(np.fft.rfft(part * window, axis=1))


def _tempo(onset: np.ndarray, rate: float) -> tuple[float, float]:
    """(BPM, pulse strength 0..1) from the autocorrelation of the onset envelope."""
    e = onset - onset.mean()
    if len(e) < 8 or not np.any(e):
        return 0.0, 0.0
    size = 1 << int(np.ceil(np.log2(2 * len(e))))
    spec = np.fft.rfft(e, size)
    ac = np.fft.irfft(spec * np.conj(spec), size)[: len(e)]
    ac = ac / ac[0]
    lo, hi = int(rate * 60.0 / BPM_MAX), min(int(np.ceil(rate * 60.0 / BPM_MIN)), len(ac) - 2)
    if hi <= lo:
        return 0.0, 0.0
    lags = np.arange(lo, hi + 1)
    # a soft preference for the middle of the range resolves half and double tempo
    prior = np.exp(-0.5 * (np.log2(60.0 * rate / lags / 120.0) / 0.9) ** 2)
    best = int(lags[np.argmax(ac[lags] * prior)])
    a, b, c = ac[best - 1], ac[best], ac[best + 1]
    shift = 0.5 * (a - c) / (a - 2 * b + c) if a - 2 * b + c < 0 else 0.0
    return float(60.0 * rate / (best + shift)), float(np.clip(b, 0.0, 1.0))


def _mode(chroma: np.ndarray) -> float:
    """Positive: major, negative: minor; the difference of the best key correlations."""
    if not np.any(chroma):
        return 0.0

    def best(profile: np.ndarray) -> float:
        return max(np.corrcoef(chroma, np.roll(profile, k))[0, 1] for k in range(12))

    value = best(MAJOR) - best(MINOR)
    return float(value) if np.isfinite(value) else 0.0


def features(x: np.ndarray, rate: int = RATE) -> dict | None:
    """Features of mono float samples in -1..1; None when there is nothing to hear."""
    x = np.asarray(x, dtype=np.float32)
    if len(x) < FRAME * 4:
        return None
    freqs = np.fft.rfftfreq(FRAME, 1.0 / rate)
    pitched = (freqs >= 65.0) & (freqs <= 2100.0)
    classes = np.round(12 * np.log2(freqs[pitched] / 440.0) + 69).astype(int) % 12
    rms, centroid, flux, energy, high = [], [], [], [], []
    chroma = np.zeros(12)
    last = None
    for level, mag in _spectra(x):
        power = mag * mag
        total = power.sum(axis=1)
        rms.append(level)
        energy.append(total)
        centroid.append((mag @ freqs) / np.maximum(mag.sum(axis=1), 1e-9))
        high.append(power[:, freqs >= 2000.0].sum(axis=1) / np.maximum(total, 1e-12))
        log = np.log1p(100.0 * mag)
        before = np.vstack([log[:1] if last is None else last, log[:-1]])
        flux.append(np.maximum(log - before, 0.0).mean(axis=1))
        last = log[-1:]
        frame_chroma = np.zeros((len(mag), 12))
        for pc in range(12):
            frame_chroma[:, pc] = mag[:, pitched][:, classes == pc].sum(axis=1)
        norm = frame_chroma.max(axis=1, keepdims=True)
        audible = 20 * np.log10(np.maximum(level, 1e-9)) > SILENCE_DB
        chroma += (frame_chroma / np.maximum(norm, 1e-9))[audible].sum(axis=0)
    rms, centroid, flux, high = map(np.concatenate, (rms, centroid, flux, high))
    db = 20 * np.log10(np.maximum(rms, 1e-9))
    heard = db > SILENCE_DB
    if heard.sum() < 8:
        return None
    frame_rate = rate / HOP
    # onsets: flux peaks that stand out from their surroundings (half a second), 50 ms apart
    span = int(frame_rate * 0.5) | 1
    local = np.convolve(flux, np.ones(span) / span, mode="same")
    above = flux - local
    threshold = 0.5 * flux.std()
    peaks, last_peak = 0, -(10**9)
    gap = max(int(frame_rate * 0.05), 1)
    for i in np.flatnonzero((above[1:-1] > threshold) & heard[1:-1]) + 1:
        if flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1] and i - last_peak > gap:
            peaks, last_peak = peaks + 1, i
    tempo, pulse = _tempo(np.maximum(above, 0.0), frame_rate)
    at = np.flatnonzero(heard)
    sounding_s = (at[-1] - at[0] + 1) / frame_rate  # pauses between beats count, the lead-in not
    values = {
        "loudness_db": 10 * np.log10(np.mean(rms[heard] ** 2)),
        "dynamics_db": np.percentile(db[heard], 95) - np.percentile(db[heard], 10),
        "centroid_hz": np.mean(centroid[heard]),
        "high_share": np.mean(high[heard]),
        "onset_rate": peaks / sounding_s,
        "flux": np.mean(flux[heard]),
        "mode": _mode(chroma),
        "tempo_bpm": tempo,
        "pulse": pulse,
    }
    return {k: round(float(v), 4) for k, v in values.items()}


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="usn-prep mood-features")
    p.add_argument("--rate", type=int, default=RATE)
    a = p.parse_args(argv)
    raw = sys.stdin.buffer.read()
    x = np.frombuffer(raw[: len(raw) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
    found = features(x, a.rate)
    sys.stdout.write(json.dumps({"schema": SCHEMA, "features": found}) + "\n")
    return 0
