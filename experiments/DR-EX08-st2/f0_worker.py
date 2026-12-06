# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX08 iteration 2: further f0 estimators (disposable, ADR-0022).

Runs in the environment of requirements-f0.txt (imports GPL-3.0-or-later Parselmouth/Praat; this
spike is not distributed as a build). stdin: JSON {"y22": npy, "y16": npy, "n": frames,
"out": npz}: the same mono signal at 22.05 and 16 kHz. Output: per estimator `<name>_f0` (Hz,
0 = no estimate) and `<name>_voiced`, `<name>_conf` on the usn.contour frame grid (t = i * 256 /
22050 s). Library defaults except the frequency range and the time step; SwiftF0 is eval-only
(ADR-0023), its model file is pinned in models.sha256.
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import parselmouth
import pyworld
import swift_f0

HERE = Path(__file__).resolve().parent
SR, HOP = 22050, 256
FMIN, FMAX = 65.0, 1047.0  # range of usn.contour
SWIFT_VOICED = 0.5  # the library's calibrated voicing threshold


def nearest(t: np.ndarray, src_t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Index of the nearest source time per grid time, and whether it is within one source step."""
    i = np.clip(np.searchsorted(src_t, t), 1, len(src_t) - 1)
    i -= t - src_t[i - 1] <= src_t[i] - t
    return i, np.abs(src_t[i] - t) <= (src_t[1] - src_t[0])


def praat(y: np.ndarray, t: np.ndarray):
    p = parselmouth.Sound(y.astype(np.float64), SR).to_pitch_ac(
        time_step=HOP / SR, pitch_floor=FMIN, pitch_ceiling=FMAX
    )
    sel = p.selected_array
    i, inside = nearest(t, p.xs())
    f0 = np.where(inside, sel["frequency"][i], 0.0)
    return f0, f0 > 0, np.where(f0 > 0, sel["strength"][i], 0.0)


def harvest(y: np.ndarray, t: np.ndarray):
    f, ft = pyworld.harvest(
        y.astype(np.float64), SR, f0_floor=FMIN, f0_ceil=FMAX, frame_period=1000 * HOP / SR
    )
    i, inside = nearest(t, ft)
    f0 = np.where(inside, f[i], 0.0)
    return f0, f0 > 0, (f0 > 0).astype(float)  # WORLD gives no confidence


def swiftf0(y: np.ndarray, t: np.ndarray):
    model = Path(swift_f0.__file__).parent / "model.onnx"
    pins = dict(line.split()[::-1] for line in (HERE / "models.sha256").read_text().splitlines())
    if hashlib.sha256(model.read_bytes()).hexdigest() != pins["swift_f0/model.onnx"]:
        raise SystemExit("model hash mismatch")
    r = swift_f0.SwiftF0(threads=1, spin=False).detect(y, 16000, fmin=FMIN, fmax=FMAX)
    i, inside = nearest(t, r.timestamps)
    conf = np.where(inside, r.confidence[i], 0.0)
    return np.where(inside, r.pitch_hz[i], 0.0), conf >= SWIFT_VOICED, conf


def main() -> None:
    job = json.load(sys.stdin)
    y22, y16 = np.load(job["y22"]), np.load(job["y16"])
    t = np.arange(job["n"]) * HOP / SR
    out = {}
    for name, f, y in (("praat", praat, y22), ("harvest", harvest, y22), ("swiftf0", swiftf0, y16)):
        out[f"{name}_f0"], out[f"{name}_voiced"], out[f"{name}_conf"] = f(y, t)
    np.savez(job["out"], **out)


if __name__ == "__main__":
    main()
