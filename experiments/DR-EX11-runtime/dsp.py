# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""numpy STFT/iSTFT with the conventions of torch.stft(center=True, pad_mode='reflect') and
torch.istft, periodic Hann window, one-sided (disposable, ADR-0022). Textbook formulas."""

import numpy as np

BLOCK = 512  # frames per FFT block; bounds the float64 scratch memory on whole songs


def hann(n_fft: int) -> np.ndarray:
    return (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n_fft) / n_fft)).astype(np.float32)


def stft(x: np.ndarray, n_fft: int, hop: int) -> np.ndarray:
    """(..., samples) float32 -> (..., n_fft // 2 + 1, frames) complex64, not normalised."""
    pad = [(0, 0)] * (x.ndim - 1) + [(n_fft // 2, n_fft // 2)]
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, pad, mode="reflect"), n_fft, -1)
    frames = frames[..., ::hop, :]
    window = hann(n_fft)
    out = np.empty((*frames.shape[:-1], n_fft // 2 + 1), np.complex64)
    for a in range(0, frames.shape[-2], BLOCK):
        out[..., a : a + BLOCK, :] = np.fft.rfft(frames[..., a : a + BLOCK, :] * window)
    return np.swapaxes(out, -1, -2)


def istft(z: np.ndarray, n_fft: int, hop: int, length: int) -> np.ndarray:
    """(..., n_fft // 2 + 1, frames) complex -> (..., length) float32: windowed overlap-add
    divided by the summed squared window, centre padding removed; zero-filled past the end."""
    z = np.swapaxes(z, -1, -2)
    n = z.shape[-2]
    total = n_fft + hop * (n - 1)
    window = hann(n_fft)
    out = np.zeros((*z.shape[:-2], total), np.float32)
    env = np.zeros(total, np.float32)
    for a in range(0, n, BLOCK):
        frames = np.fft.irfft(z[..., a : a + BLOCK, :], n_fft).astype(np.float32) * window
        for k in range(frames.shape[-2]):
            start = (a + k) * hop
            out[..., start : start + n_fft] += frames[..., k, :]
            env[start : start + n_fft] += window * window
    start, stop = n_fft // 2, min(n_fft // 2 + length, total)  # as torch.istft(length=...)
    if env[start:stop].min() <= 1e-11:
        raise ValueError("window overlap-add is not invertible")
    y = out[..., start:stop] / env[start:stop]
    return np.pad(y, [(0, 0)] * (y.ndim - 1) + [(0, length - y.shape[-1])])
