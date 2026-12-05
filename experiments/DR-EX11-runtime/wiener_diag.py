# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX11 diagnostic (disposable, ADR-0022): the umxhq Wiener filter of one song in the STFT
domain, torch float64 as reference. Run through `ex11.py diag` in the umxhq environment:
python wiener_diag.py AUDIO FRAMEWORK_STEMS. Prints one JSON line without song data."""

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "DR-EX07-st1"))
import separate as st1  # noqa: E402

import numpy as np  # noqa: E402
import torch  # noqa: E402
from openunmix import filtering, umxhq_spec  # noqa: E402
from openunmix.transforms import make_filterbanks  # noqa: E402

import openunmix_np  # noqa: E402

GAP = 1000  # samples: shortest run of exact zeros counted as a gap
AUDIBLE = 0.01  # full scale: mix peak above which a zero run is not silence of the song


def torch_wiener(mag: np.ndarray, mix: np.ndarray, dtype) -> np.ndarray:
    """(2, F, T) magnitude and complex mix -> (T, F, 2, 2 sources), as Separator.forward."""
    m = torch.from_numpy(mag.transpose(2, 1, 0).copy()).to(dtype)[..., None]
    x = torch.view_as_real(torch.from_numpy(mix.transpose(2, 1, 0).copy())).to(dtype)
    out = []
    for a in range(0, len(x), 300):
        y = filtering.wiener(m[a : a + 300], x[a : a + 300].clone(), 1, residual=True)
        out.append(torch.view_as_complex(y.permute(0, 1, 2, 4, 3).contiguous()).numpy())
    return np.concatenate(out)


def mono(path: Path) -> np.ndarray:
    return st1.decode(str(path)).mean(axis=1)


def gaps(stem: np.ndarray, mix: np.ndarray) -> list[int]:
    edge = np.diff(np.concatenate([[0], (stem == 0).astype(np.int8), [0]]))
    runs = zip(np.nonzero(edge == 1)[0], np.nonzero(edge == -1)[0], strict=True)
    return [int(b - a) for a, b in runs if b - a >= GAP and np.abs(mix[a:b]).max() > AUDIBLE]


def main() -> int:
    audio, stems = sys.argv[1], Path(sys.argv[2])
    torch.set_num_threads(st1.THREADS)
    x = st1.decode(audio)
    net = umxhq_spec(targets=["vocals"], pretrained=False)["vocals"]
    weights = Path(os.environ["USN_MODEL_DIR"]) / "umxhq" / "vocals-b62c91ce.pth"
    net.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True), strict=False)
    net.eval()
    encoder = make_filterbanks(n_fft=4096, n_hop=1024, center=True)[0]
    mix = torch.view_as_complex(encoder(torch.from_numpy(x.T.copy())[None]))[0].numpy()
    with torch.no_grad():
        mag = net(torch.from_numpy(np.abs(mix))[None])[0].numpy()
    ref = torch_wiener(mag, mix, torch.float64)
    framework = torch_wiener(mag, mix, torch.float32)
    port = openunmix_np.separate_stft(mag, mix).transpose(3, 2, 1, 0)
    bad = np.isnan(framework).any(axis=(2, 3))  # (T, F)

    def error(y, j, keep):
        d = (y[..., j] - ref[..., j])[keep]
        return float(np.linalg.norm(d) / np.linalg.norm(ref[..., j][keep]))

    side = x[:, 0] - x[:, 1]
    out = {
        "mix_over_side_db": float(10 * np.log10(np.mean(x**2) / np.mean(side**2))),
        "frames": len(bad), "framework_nan_bins": int(bad.sum()),
        "framework_nan_frames": int(bad.any(1).sum()),
        "port_nan_bins": int(np.isnan(port).any(axis=(2, 3)).sum()),
    }  # fmt: skip
    for j, name in enumerate(("vocals", "accompaniment")):
        out[f"{name}_framework_error_outside_nan"] = error(framework, j, ~bad)
        out[f"{name}_port_error"] = error(port, j, np.ones_like(bad))
        runs = gaps(mono(stems / f"{name}.flac"), x.mean(axis=1))
        out[f"{name}_framework_stem_gaps"] = {"count": len(runs), "seconds": sum(runs) / st1.RATE}
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
