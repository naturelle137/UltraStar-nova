# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX04 classical f0 estimators (disposable spike, ADR-0022; numpy only).

One per-window estimator path for offline and streaming use: `estimate(frames, method)` takes a
batch of windows `[F, W]` and returns `(f0_hz, confidence)` (f0 NaN = unvoiced). Offline mode
feeds centred windows, streaming mode feeds the trailing window of a ring buffer one hop at a
time through the same function, so both modes differ only in window alignment.

Methods (parameters fixed a priori from the literature, not tuned on the evaluation set):
  acf   plain autocorrelation, global maximum of r(tau) in the search range; voiced iff
        r(tau*)/r(0) >= 0.5
  yin   de Cheveigne and Kawahara 2002: cumulative-mean-normalised difference function,
        absolute threshold 0.15, parabolic interpolation; voiced iff d'(tau*) < 0.2
  mpm   McLeod and Wyvill 2005: NSDF key maxima, first key maximum >= 0.93 of the highest,
        parabolic interpolation; voiced iff the highest >= 0.8
"""

import numpy as np

SR = 48000
WINDOW = 2048  # samples; 42.7 ms, covers the longest period of the search range twice
HOP = 480  # 10 ms
FMIN, FMAX = 70.0, 1000.0
TAU_MIN = int(SR / FMAX)  # 48
TAU_MAX = int(SR / FMIN)  # 685
N_INT = WINDOW - TAU_MAX  # integration length of the difference function
RMS_GATE = 1e-3  # -60 dBFS: below this the window is unvoiced for every method
PARAMS = {
    "window": WINDOW,
    "hop": HOP,
    "fmin": FMIN,
    "fmax": FMAX,
    "rms_gate": RMS_GATE,
    "acf": {"voiced_ratio": 0.5},
    "yin": {"threshold": 0.15, "voiced_max": 0.2},
    "mpm": {"k": 0.93, "voiced_min": 0.8},
}
METHODS = ("acf", "yin", "mpm")


def _parabola(y0: float, y1: float, y2: float) -> float:
    den = y0 - 2 * y1 + y2
    return 0.0 if den == 0 else max(-1.0, min(1.0, 0.5 * (y0 - y2) / den))


def _correlations(frames: np.ndarray):
    """r(tau) = sum_{i<N} x_i x_{i+tau} and the two window energies, for tau in 0..TAU_MAX."""
    nfft = 4096
    x = frames.astype(np.float64)
    spec = np.fft.rfft(x, nfft, axis=1)
    head = np.fft.rfft(x[:, :N_INT], nfft, axis=1)
    r = np.fft.irfft(np.conj(head) * spec, nfft, axis=1)[:, : TAU_MAX + 1]
    sq = x * x
    cs = np.concatenate([np.zeros((len(x), 1)), np.cumsum(sq, axis=1)], axis=1)
    e1 = cs[:, N_INT : N_INT + 1]  # sum x_i^2, i < N
    tau = np.arange(TAU_MAX + 1)
    e2 = cs[:, N_INT + tau] - cs[:, tau]  # sum x_{i+tau}^2, i < N
    return r, e1, e2


def _acf(r: np.ndarray):
    f0 = np.full(len(r), np.nan)
    conf = np.zeros(len(r))
    for k, rk in enumerate(r):
        seg = rk[TAU_MIN : TAU_MAX + 1]
        j = int(np.argmax(seg)) + TAU_MIN
        ratio = rk[j] / rk[0] if rk[0] > 0 else 0.0
        conf[k] = ratio
        if ratio >= PARAMS["acf"]["voiced_ratio"]:
            d = _parabola(rk[j - 1], rk[j], rk[j + 1]) if j + 1 <= TAU_MAX else 0.0
            f0[k] = SR / (j + d)
    return f0, conf


def _yin(r: np.ndarray, e1: np.ndarray, e2: np.ndarray):
    f0 = np.full(len(r), np.nan)
    conf = np.zeros(len(r))
    d = e1 + e2 - 2 * r  # difference function
    th, vmax = PARAMS["yin"]["threshold"], PARAMS["yin"]["voiced_max"]
    for k in range(len(r)):
        dk = d[k].copy()
        dk[0] = 0.0
        run = np.cumsum(dk)
        cm = np.ones_like(dk)
        cm[1:] = dk[1:] * np.arange(1, len(dk)) / np.maximum(run[1:], 1e-12)
        seg = cm[TAU_MIN : TAU_MAX + 1]
        below = np.nonzero(seg < th)[0]
        if len(below):
            j = int(below[0]) + TAU_MIN
            while j + 1 <= TAU_MAX and cm[j + 1] < cm[j]:
                j += 1
        else:
            j = int(np.argmin(seg)) + TAU_MIN
        conf[k] = 1.0 - cm[j]
        if cm[j] < vmax and 1 <= j < TAU_MAX:
            f0[k] = SR / (j + _parabola(cm[j - 1], cm[j], cm[j + 1]))
    return f0, conf


def _mpm(r: np.ndarray, e1: np.ndarray, e2: np.ndarray):
    f0 = np.full(len(r), np.nan)
    conf = np.zeros(len(r))
    nsdf = 2 * r / np.maximum(e1 + e2, 1e-12)
    kk, vmin = PARAMS["mpm"]["k"], PARAMS["mpm"]["voiced_min"]
    for k in range(len(r)):
        n = nsdf[k]
        peaks = []  # key maxima: highest sample of every positive lobe after a rising zero crossing
        i = 1
        while i < TAU_MAX and n[i] > 0:  # skip the lobe around tau = 0
            i += 1
        while i < TAU_MAX:
            if n[i] <= 0 < n[i + 1]:
                j = i + 1
                best = j
                while j < TAU_MAX and n[j] > 0:
                    if n[j] > n[best]:
                        best = j
                    j += 1
                if TAU_MIN <= best < TAU_MAX:
                    peaks.append(best)
                i = j
            else:
                i += 1
        if not peaks:
            continue
        top = max(n[p] for p in peaks)
        conf[k] = top
        if top < vmin:
            continue
        j = next(p for p in peaks if n[p] >= kk * top)
        f0[k] = SR / (j + _parabola(n[j - 1], n[j], n[j + 1]))
    return f0, conf


def estimate(frames: np.ndarray, method: str):
    """Batch of windows `[F, WINDOW]` -> (f0_hz with NaN = unvoiced, confidence)."""
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}")
    r, e1, e2 = _correlations(frames)
    if method == "acf":
        f0, conf = _acf(r)
    elif method == "yin":
        f0, conf = _yin(r, e1, e2)
    else:
        f0, conf = _mpm(r, e1, e2)
    rms = np.sqrt(e1[:, 0] / N_INT)
    gated = rms < RMS_GATE
    f0[gated] = np.nan
    conf[gated] = 0.0
    return f0, conf


def offline(x: np.ndarray, method: str):
    """Centred windows every HOP samples (non-causal: needs WINDOW/2 of look-ahead).
    Returns (t_s of the window centre, f0, conf)."""
    pad = WINDOW // 2
    xp = np.concatenate([np.zeros(pad), x, np.zeros(pad)])
    n = (len(x) + HOP - 1) // HOP
    idx = np.arange(n) * HOP
    f0 = np.empty(n)
    conf = np.empty(n)
    for lo in range(0, n, 256):  # chunked so memory stays small
        sel = idx[lo : lo + 256]
        win = np.stack([xp[s : s + WINDOW] for s in sel])
        f0[lo : lo + len(sel)], conf[lo : lo + len(sel)] = estimate(win, method)
    return idx / SR, f0, conf


class Streaming:
    """Causal tracker: `push(block)` appends samples and returns the frames that became ready,
    one per HOP samples once WINDOW samples have been seen, as (t_end_s, f0, conf) where t_end_s
    is the arrival time of the window's last sample (what a live consumer can timestamp)."""

    def __init__(self, method: str):
        self.method = method
        self.buf = np.zeros(WINDOW)
        self.seen = 0  # samples received
        self.next_emit = WINDOW

    def push(self, block: np.ndarray):
        out = []
        pos = 0
        while pos < len(block):
            take = min(len(block) - pos, self.next_emit - self.seen)
            chunk = block[pos : pos + take]
            self.buf = (
                np.concatenate([self.buf[take:], chunk])
                if take < WINDOW
                else chunk[-WINDOW:]
            )
            self.seen += take
            pos += take
            if self.seen == self.next_emit:
                f0, conf = estimate(self.buf[None, :], self.method)
                out.append((self.seen / SR, float(f0[0]), float(conf[0])))
                self.next_emit += HOP
        return out
