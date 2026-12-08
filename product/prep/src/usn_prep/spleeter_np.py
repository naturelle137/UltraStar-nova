# SPDX-FileCopyrightText: 2019 Deezer Research
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: MIT
"""Spleeter 2stems separation in numpy around the exported U-Nets (ONNX, onnxruntime on CPU).

Ported from Spleeter 2.4.2, https://github.com/deezer/spleeter (tag v2.4.2),
spleeter/model/__init__.py (`_build_stft_feature`, `_build_masks`, `_extend_mask`,
`_inverse_stft`) and spleeter/utils/tensor.py (`pad_and_partition`). Ported from TensorFlow to
numpy and modified (segment-wise inference through an ONNX session, vocals only on request),
2026-12, UltraStar nova contributors.

Parameters of the 2stems configuration: 44.1 kHz stereo, frame 4096, step 1024, segments of
T = 512 frames, F = 1024 model bins, separation exponent 2, mask extension "zeros".
"""

import numpy as np

RATE = 44100
FRAME = 4096
STEP = 1024
T = 512
F = 1024
EPSILON = 1e-10
WINDOW_COMPENSATION = 2.0 / 3.0


def _window() -> np.ndarray:
    n = np.arange(FRAME)
    return (0.5 - 0.5 * np.cos(2.0 * np.pi * n / FRAME)).astype(np.float32)  # periodic Hann


def stft(waveform: np.ndarray) -> np.ndarray:
    """waveform [samples, 2] -> complex64 [frames, FRAME//2+1, 2] (tf.signal.stft, pad_end)."""
    x = np.concatenate([np.zeros((FRAME, 2), np.float32), waveform.astype(np.float32)])
    n = x.shape[0]
    frames = -(-n // STEP)
    pad = (frames - 1) * STEP + FRAME - n
    x = np.concatenate([x, np.zeros((max(pad, 0), 2), np.float32)])
    idx = np.arange(FRAME)[None, :] + STEP * np.arange(frames)[:, None]
    w = _window()
    out = np.empty((frames, FRAME // 2 + 1, 2), np.complex64)
    for c in range(2):
        out[:, :, c] = np.fft.rfft(x[idx, c] * w, axis=1)
    return out


def istft(spec: np.ndarray, length: int) -> np.ndarray:
    """complex [frames, bins, 2] -> float32 [length, 2] (tf.signal.inverse_stft, Spleeter crop)."""
    frames = spec.shape[0]
    w = _window()
    total = (frames - 1) * STEP + FRAME
    out = np.zeros((total, 2), np.float64)
    for c in range(2):
        seg = np.fft.irfft(spec[:, :, c], n=FRAME, axis=1) * w
        for i in range(frames):
            out[i * STEP : i * STEP + FRAME, c] += seg[i]
    out *= WINDOW_COMPENSATION
    return out[FRAME : FRAME + length].astype(np.float32)


def segments(spec: np.ndarray) -> np.ndarray:
    """Magnitude segments [n, T, F, 2] (pad_and_partition, crop to F bins)."""
    frames = spec.shape[0]
    pad = (T - frames % T) % T
    mag = np.abs(spec[:, :F, :])
    mag = np.concatenate([mag, np.zeros((pad, F, 2), np.float32)])
    return mag.reshape(-1, T, F, 2).astype(np.float32)


def masks(vocals: np.ndarray, accomp: np.ndarray, frames: int) -> tuple[np.ndarray, np.ndarray]:
    """Ratio masks from the model outputs [n, T, F, 2], extended with zeros -> [frames, bins, 2]."""
    v2 = vocals.astype(np.float64) ** 2
    a2 = accomp.astype(np.float64) ** 2
    total = v2 + a2 + EPSILON
    out = []
    for e in (v2, a2):
        m = (e + EPSILON / 2) / total
        m = m.reshape(-1, F, 2)[:frames]
        ext = np.zeros((frames, FRAME // 2 + 1 - F, 2))
        out.append(np.concatenate([m, ext], axis=1).astype(np.float32))
    return out[0], out[1]


def separate(waveform: np.ndarray, run_unet, progress=None) -> tuple[np.ndarray, np.ndarray]:
    """Separate a 44.1 kHz stereo waveform [samples, 2] into (vocals, accompaniment) waveforms.

    `run_unet(segment[1, T, F, 2]) -> (vocals, accompaniment)` runs the exported U-Nets;
    `progress(fraction)` is called after each segment.
    """
    spec = stft(waveform)
    segs = segments(spec)
    v_out = np.empty_like(segs)
    a_out = np.empty_like(segs)
    for i in range(segs.shape[0]):
        v, a = run_unet(segs[i : i + 1])
        v_out[i], a_out[i] = v[0], a[0]
        if progress:
            progress((i + 1) / segs.shape[0])
    mv, ma = masks(v_out, a_out, spec.shape[0])
    n = waveform.shape[0]
    return istft(mv * spec, n), istft(ma * spec, n)


def onnx_unet(model_path: str, threads: int):
    """An onnxruntime CPU session over the exported model as a `run_unet` callable."""
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = max(1, threads)
    opts.inter_op_num_threads = 1
    opts.enable_cpu_mem_arena = False
    sess = ort.InferenceSession(model_path, opts, providers=["CPUExecutionProvider"])
    names = [o.name for o in sess.get_outputs()]
    vi = next(i for i, n in enumerate(names) if n.startswith("vocals"))
    ai = next(i for i, n in enumerate(names) if n.startswith("accompaniment"))
    inp = sess.get_inputs()[0].name

    def run(seg: np.ndarray):
        res = sess.run(None, {inp: seg})
        return res[vi], res[ai]

    return run
