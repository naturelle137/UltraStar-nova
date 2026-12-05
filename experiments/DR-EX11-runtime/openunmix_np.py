# Copyright (c) 2019 Inria (Fabian-Robert Stöter, Antoine Liutkus)
# SPDX-FileCopyrightText: 2019 Inria (Fabian-Robert Stöter, Antoine Liutkus)
# SPDX-License-Identifier: MIT
# Source: https://github.com/sigsep/open-unmix-pytorch/tree/814f144e34b2d1ed517eb605ce928dcb838abbed
# (v1.3.0: openunmix/filtering.py wiener/expectation_maximization, openunmix/model.py Separator).
# Ported from PyTorch to numpy and modified, 2026-12, UltraStar nova contributors: double
# precision throughout the filter (upstream: the input's float32).
"""The multichannel Wiener filter of Open-Unmix, which stays outside the ONNX graph (DR-EX11,
disposable). Only one target plus the residual, stereo, mixture-phase initialisation.

Double precision is required: on near-mono audio the 2x2 mixture covariance is close to singular
and the float32 filter returns a wrong residual or NaN (upstream's docstring asks for float64)."""

import numpy as np

EPS = 1e-10
SCALE_FACTOR = 10.0
EM_BATCH = 200  # frames; same accumulation order as upstream


def _em(y: np.ndarray, x: np.ndarray, iterations: int) -> np.ndarray:
    """y (T, F, C=2, J) and x (T, F, 2), both complex128."""
    frames, bins, _, sources = y.shape
    reg = np.sqrt(EPS) * np.eye(2, dtype=np.complex128)
    for _ in range(iterations):
        v = np.mean(y.real**2 + y.imag**2, axis=2)  # (T, F, J)
        cov = []
        for j in range(sources):
            r = np.zeros((bins, 2, 2), np.complex128)
            weight = np.full(bins, EPS)
            for a in range(0, frames, EM_BATCH):
                s = y[a : a + EM_BATCH, :, :, j]
                r += np.sum(s[..., :, None] * np.conj(s[..., None, :]), axis=0)
                weight += np.sum(v[a : a + EM_BATCH, :, j], axis=0)
            cov.append(r / weight[:, None, None])
        for a in range(0, frames, EM_BATCH):
            part = slice(a, a + EM_BATCH)
            cxx = reg + sum(v[part, :, j, None, None] * cov[j] for j in range(sources))
            det = cxx[..., 0, 0] * cxx[..., 1, 1] - cxx[..., 0, 1] * cxx[..., 1, 0]
            adj = np.empty_like(cxx)
            adj[..., 0, 0], adj[..., 1, 1] = cxx[..., 1, 1], cxx[..., 0, 0]
            adj[..., 0, 1], adj[..., 1, 0] = -cxx[..., 0, 1], -cxx[..., 1, 0]
            inv = adj / det[..., None, None]
            for j in range(sources):
                gain = np.einsum("fab,tfbc->tfac", cov[j], inv) * v[part, :, j, None, None]
                y[part, :, :, j] = np.einsum("tfac,tfc->tfa", gain, x[part])
    return y


def wiener(target_mag: np.ndarray, mix: np.ndarray, iterations: int = 1) -> np.ndarray:
    """target_mag (T, F, 2) magnitude, mix (T, F, 2) complex -> (T, F, 2, 2) complex128: target
    and residual."""
    mix = np.array(mix, np.complex128)
    mix.real[(mix.real == 0) & (mix.imag == 0)] = 1.0  # upstream atan2 writes into its input
    target = target_mag.astype(np.float64) * np.exp(1j * np.angle(mix))
    y = np.stack([target, mix - target], axis=-1)
    if iterations == 0:
        return y
    max_abs = max(1.0, float(np.abs(mix).max()) / SCALE_FACTOR)
    return _em(y / max_abs, mix / max_abs, iterations) * max_abs


def separate_stft(target_mag: np.ndarray, mix: np.ndarray, window: int = 300) -> np.ndarray:
    """Separator.forward between model and iSTFT: target_mag and mix (2, F, T) -> (2 sources, 2,
    F, T) complex64, Wiener filtered in independent windows of `window` frames."""
    mix, mag = mix.transpose(2, 1, 0), target_mag.transpose(2, 1, 0)  # (T, F, C)
    out = np.empty((*mix.shape, 2), np.complex64)
    for a in range(0, len(mix), window):
        out[a : a + window] = wiener(mag[a : a + window], mix[a : a + window])
    return out.transpose(3, 2, 1, 0)
