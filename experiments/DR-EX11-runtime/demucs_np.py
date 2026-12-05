# Copyright (c) Meta Platforms, Inc. and affiliates.
# SPDX-FileCopyrightText: Meta Platforms, Inc. and affiliates
# SPDX-License-Identifier: MIT
# Source: https://github.com/facebookresearch/demucs/tree/ef66d254cd6d558e207eeff2c4b8d053db2e77dd
# (v4.0.1: demucs/htdemucs.py _spec/_magnitude/_mask/_ispec, demucs/spec.py, demucs/apply.py).
# Ported from PyTorch to numpy and modified, 2026-12, UltraStar nova contributors.
"""The parts of HTDemucs inference that stay outside the ONNX graph (DR-EX11, disposable):
spectrogram, complex-as-channels layout, inverse spectrogram and the overlap-add over segments.
Only the configuration of the pinned htdemucs checkpoint is supported (cac, shifts=0, split)."""

import math

import numpy as np

from dsp import istft, stft

N_FFT = 4096
HOP = N_FFT // 4


def spec(mix: np.ndarray) -> np.ndarray:
    """_spec: (..., samples) -> (..., N_FFT // 2, ceil(samples / HOP)) complex64."""
    le = math.ceil(mix.shape[-1] / HOP)
    pad = HOP // 2 * 3
    x = np.pad(mix, [(0, 0)] * (mix.ndim - 1) + [(pad, pad + le * HOP - mix.shape[-1])],
               mode="reflect")  # fmt: skip
    z = stft(x, N_FFT, HOP) / np.float32(math.sqrt(N_FFT))
    return z[..., :-1, 2 : 2 + le]


def magnitude(z: np.ndarray) -> np.ndarray:
    """_magnitude (cac): (B, C, F, T) complex -> (B, 2 C, F, T), real and imaginary interleaved."""
    b, c, f, t = z.shape
    return np.stack([z.real, z.imag], 2).reshape(b, 2 * c, f, t)


def mask(m: np.ndarray) -> np.ndarray:
    """_mask (cac): (B, S, 2 C, F, T) -> (B, S, C, F, T) complex."""
    b, s, c2, f, t = m.shape
    m = m.reshape(b, s, c2 // 2, 2, f, t)
    return m[:, :, :, 0] + 1j * m[:, :, :, 1]


def ispec(z: np.ndarray, length: int) -> np.ndarray:
    """_ispec: inverse of spec for a signal of `length` samples."""
    z = np.pad(z, [(0, 0)] * (z.ndim - 2) + [(0, 1), (2, 2)])
    pad = HOP // 2 * 3
    le = HOP * math.ceil(length / HOP) + 2 * pad
    x = istft(z * np.float32(math.sqrt(N_FFT)), N_FFT, HOP, le)
    return x[..., pad : pad + length]


def apply_split(run, mix: np.ndarray, sources: int, segment: int, overlap: float) -> np.ndarray:
    """apply_model(split=True, shifts=0, transition_power=1): `run` maps one segment
    (channels, segment) to (sources, channels, segment). Short chunks are centred in the segment
    with the neighbouring audio, zero outside the song, and centre-trimmed afterwards."""
    channels, length = mix.shape
    out = np.zeros((sources, channels, length), np.float32)
    total = np.zeros(length, np.float32)
    stride = int((1 - overlap) * segment)
    weight = np.concatenate([np.arange(1, segment // 2 + 1),
                             np.arange(segment - segment // 2, 0, -1)])  # fmt: skip
    weight = (weight / weight.max()).astype(np.float32)
    for offset in range(0, length, stride):
        size = min(segment, length - offset)
        start = offset - (segment - size) // 2
        end = start + segment
        padded = np.pad(mix[:, max(0, start) : min(length, end)],
                        [(0, 0), (max(0, -start), max(0, end - length))])  # fmt: skip
        trim = (segment - size) // 2
        chunk = run(padded)[..., trim : trim + size]
        out[..., offset : offset + size] += weight[:size] * chunk
        total[offset : offset + size] += weight[:size]
    return out / total
