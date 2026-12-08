# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Compare the worker's Spleeter path (numpy + ONNX) with Spleeter itself on one audio file.

Run in the export environment, through the owner wrapper when the file is a corpus song:

    with-corpus python product/prep/export/check_equivalence.py AUDIO --seconds 30 \
        --checkpoint-dir $USN_MODEL_DIR/spleeter-2stems \
        --onnx $USN_MODEL_DIR/spleeter-2stems-onnx/spleeter-2stems.onnx

Prints the signal-to-difference ratio (dB) of the vocal and accompaniment waveforms; no audio is
written. Equivalent when both ratios are at least 40 dB (float32 and STFT round-off only).
"""

import argparse
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from usn_prep import spleeter_np  # noqa: E402


def sdr(ref: np.ndarray, est: np.ndarray) -> float:
    return float(10 * np.log10(np.sum(ref**2) / max(np.sum((ref - est) ** 2), 1e-20)))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("audio", type=Path)
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--offset", type=float, default=30.0)
    ap.add_argument("--checkpoint-dir", type=Path, required=True)
    ap.add_argument("--onnx", type=Path, required=True)
    a = ap.parse_args(argv)
    os.environ["MODEL_PATH"] = str(a.checkpoint_dir)
    from spleeter.audio.adapter import AudioAdapter
    from spleeter.separator import Separator

    wave, _ = AudioAdapter.default().load(
        str(a.audio), offset=a.offset, duration=a.seconds, sample_rate=spleeter_np.RATE
    )
    wave = wave.astype(np.float32)
    ref = Separator("spleeter:2stems", multiprocess=False).separate(wave)
    run = spleeter_np.onnx_unet(str(a.onnx), threads=4)
    voc, acc = spleeter_np.separate(wave, run)
    print(f"vocals sdr_db={sdr(ref['vocals'], voc):.1f}")
    print(f"accompaniment sdr_db={sdr(ref['accompaniment'], acc):.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
