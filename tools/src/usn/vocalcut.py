# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""SP-A1.3 classical vocal-reduction baseline as a DR-IF04 preparation stage (prototype).

Run: ``python -m usn.vocalcut --variant centre|mask INPUT.wav OUTPUT_DIR``. The output
directory must lie outside the repository (per-song outputs belong under USN_WORK_DIR). The
stage ``VocalCut`` runs behind the ``usn.stages`` contract (``stages.run``/``check_contract``).

Input: 16-bit PCM stereo WAV. Outputs (16-bit PCM stereo, same sample rate and frame count):
``accompaniment.wav`` and ``vocals.wav`` (vocal estimate). The two variants are both
selectable and stamped (``stamp.method``); the stage has no default and prefers neither
(the choice of the SP-K1 (a) baseline method is #27, the measurement on DS-DEV is #30).

* ``centre``: centre cancellation. accompaniment = (L - R) / 2 on both channels;
  vocals = (L + R) / 2 on both channels.
* ``mask``: spectral masking. Per time-frequency bin the centre-ness
  c = clip(2 Re(L conj(R)) / (|L|^2 + |R|^2), 0, 1) selects the vocal share m = c^2;
  accompaniment = (1 - m) (L, R); vocals = m (L + R) / 2 on both channels.

Failure reasons (``VocalCutError.reason``, CLI exit 1 with JSON ``{"ok": false, "reason"}``):
``unreadable_wav``, ``empty_input``, ``mono_input``, ``identical_channels``, ``bad_params``.
Mono and identical-channel input carry no side information, so no result is produced.

Resource profile (DR-IF04 fields): ``peak_rss`` bytes is the process-wide peak so far
(getrusage), ``cpu_time`` and ``wall_time`` seconds of the run, ``rtf`` wall_time per audio
second. Measured on whatever host runs it; no RC-SIM claim. Profiles vary between runs and
are excluded from the determinism comparison (stages.py).

Prototype assumptions (open in the specs): STFT Hann window 2048, hop 512 (weighted
overlap-add, edges zero-padded); mask exponent 2; 16-bit output with rounding and clipping;
identical channels means L == R sample for sample; confidence is one segment spanning the
file with confidence 0 (the baseline provides no confidence estimate); params are
``{"variant": "centre"|"mask"}`` and the seed is unused (no randomness). Centre cancellation
keeps a hard-panned side source at -6 dB (side = (L - R) / 2); spectral masking keeps it at
about 0 dB. Output is deterministic for one numpy build/platform; byte identity across
numpy versions is not claimed. Tooling only: no maturity credit, no product-stack choice.
"""

import argparse
import io
import json
import resource
import sys
import time
import wave
from pathlib import Path

import numpy as np

from usn import stages
from usn.paths import PathError, fail_json

VERSION = "usn.vocalcut/0-prototype"
VARIANTS = {"centre": "centre_cancellation", "mask": "spectral_masking"}
N_FFT, HOP, MASK_EXPONENT = 2048, 512, 2
STFT_PARAMS = {"n_fft": N_FFT, "hop": HOP, "window": "hann", "mask_exponent": MASK_EXPONENT}


class VocalCutError(Exception):
    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason


def read_stereo(path: Path) -> tuple[np.ndarray, int]:
    """16-bit PCM WAV -> (2 x frames float64 in [-1, 1), rate); mono and identical channels fail."""
    try:
        with wave.open(str(path), "rb") as w:
            nch, width, rate, n = (
                w.getnchannels(),
                w.getsampwidth(),
                w.getframerate(),
                w.getnframes(),
            )
            raw = w.readframes(n)
    except (wave.Error, EOFError, OSError) as e:
        raise VocalCutError("unreadable_wav", str(e)) from e
    if width != 2:
        raise VocalCutError("unreadable_wav", "only 16-bit PCM supported")
    if n == 0:
        raise VocalCutError("empty_input")
    if nch == 1:
        raise VocalCutError("mono_input")
    if nch != 2:
        raise VocalCutError("unreadable_wav", f"{nch} channels; stereo required")
    data = np.frombuffer(raw, dtype="<i2").reshape(n, 2).T
    if np.array_equal(data[0], data[1]):
        raise VocalCutError("identical_channels")
    return data.astype(np.float64) / 32768.0, rate


def wav_bytes(chans: np.ndarray, rate: int) -> bytes:
    pcm = np.clip(np.rint(chans * 32768.0), -32768, 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(chans.shape[0])
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.T.tobytes())
    return buf.getvalue()


def centre_cancel(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    side, mid = (x[0] - x[1]) / 2, (x[0] + x[1]) / 2
    return np.stack([side, side]), np.stack([mid, mid])


def _stft(x: np.ndarray, win: np.ndarray, frames: int) -> np.ndarray:
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(frames)[:, None]
    return np.fft.rfft(x[idx] * win, axis=1)


def _istft(spec: np.ndarray, win: np.ndarray, norm: np.ndarray, length: int) -> np.ndarray:
    out = np.zeros(length)
    for i, frame in enumerate(np.fft.irfft(spec, n=N_FFT, axis=1) * win):
        out[i * HOP : i * HOP + N_FFT] += frame
    return out / norm


def spectral_mask(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n = x.shape[1]
    frames = -(-(n + N_FFT) // HOP) + 1
    length = (frames - 1) * HOP + N_FFT
    padded = np.zeros((2, length))
    padded[:, N_FFT // 2 : N_FFT // 2 + n] = x
    win = np.hanning(N_FFT + 1)[:-1]
    norm = np.zeros(length)
    for i in range(frames):
        norm[i * HOP : i * HOP + N_FFT] += win**2
    norm = np.maximum(norm, 1e-9)
    left, right = (_stft(padded[c], win, frames) for c in (0, 1))
    power = np.abs(left) ** 2 + np.abs(right) ** 2
    cross = 2 * (left * np.conj(right)).real
    centre = np.divide(cross, power, out=np.zeros_like(power), where=power > 0)
    m = np.clip(centre, 0.0, 1.0) ** MASK_EXPONENT
    acc = [_istft((1 - m) * s, win, norm, length) for s in (left, right)]
    voc = _istft(m * (left + right) / 2, win, norm, length)
    crop = slice(N_FFT // 2, N_FFT // 2 + n)
    return np.stack([a[crop] for a in acc]), np.stack([voc[crop]] * 2)


def separate(x: np.ndarray, variant: str) -> tuple[np.ndarray, np.ndarray]:
    return centre_cancel(x) if variant == "centre" else spectral_mask(x)


class VocalCut:
    id = "vocalcut"
    version = VERSION

    def run(self, inputs: stages.Inputs) -> stages.Result:
        inputs.cancel.check()
        variant = inputs.params.get("variant") if isinstance(inputs.params, dict) else None
        if variant not in VARIANTS:
            raise VocalCutError("bad_params", f"variant must be one of {sorted(VARIANTS)}")
        wall, cpu = time.perf_counter(), time.process_time()
        x, rate = read_stereo(inputs.audio)
        acc, voc = separate(x, variant)
        inputs.cancel.check()
        artefacts = {"accompaniment.wav": wav_bytes(acc, rate), "vocals.wav": wav_bytes(voc, rate)}
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        seconds = x.shape[1] / rate
        return stages.Result(
            artefacts,
            [{"start": 0, "end": seconds, "confidence": 0}],
            {
                "peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                "cpu_time": cpu,
                "wall_time": wall,
                "rtf": wall / seconds,
            },
            {
                "stage_id": self.id,
                "method": VARIANTS[variant],
                "model_version": VERSION,
                "params_hash": stages.parameters_hash(inputs),
                "variant": variant,
                "stft": STFT_PARAMS if variant == "mask" else None,
            },
        )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.vocalcut", description=__doc__.split("\n")[0])
    ap.add_argument("--variant", required=True, choices=sorted(VARIANTS))
    ap.add_argument("input", type=Path)
    ap.add_argument("outdir", type=Path)
    args = ap.parse_args(argv)
    inputs = stages.Inputs(args.input, {}, {"variant": args.variant}, 0, {}, stages.CancelToken())
    try:
        result = VocalCut().run(inputs)
        args.outdir.mkdir(parents=True, exist_ok=True)
        for name, data in result.artefacts.items():
            (args.outdir / name).write_bytes(data)
    except VocalCutError as e:
        print(json.dumps({"ok": False, "reason": e.reason, "detail": str(e)}))
        return 1
    except PathError as e:
        return fail_json(e)
    print(
        json.dumps({"ok": True, "stamp": result.stamp, "resource_profile": result.resource_profile})
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
