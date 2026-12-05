# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX07 worker: prepare the stems of ONE song with ONE method on CPU (disposable, ADR-0022).

Run in the method's environment: python separate.py METHOD AUDIO OUTDIR. Decodes AUDIO with host
ffmpeg to 44.1 kHz stereo, separates, writes accompaniment.flac and vocals.flac (16 bit) into
OUTDIR and prints one JSON line. Wall time covers decode, model load, separation and encoding.
Methods: centre, mask (SP-A1.3, usn.vocalcut), spleeter, htdemucs, umxhq. Weights come from
USN_MODEL_DIR and are verified against models.yaml by the harness, never downloaded here.
Threads = CPUs in the affinity mask, overridable with ST1_THREADS.
"""

import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

START = time.monotonic()
THREADS = int(os.environ.get("ST1_THREADS") or len(os.sched_getaffinity(0)))
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = str(THREADS)
os.environ["CUDA_VISIBLE_DEVICES"] = ""  # CPU-only (DR-TC02)

import numpy as np  # noqa: E402

RATE = 44100


def decode(path: str) -> np.ndarray:
    """(frames, 2) float32 in [-1, 1)."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0", "-ac", "2",
         "-ar", str(RATE), "-f", "s16le", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    return np.frombuffer(raw, dtype="<i2").reshape(-1, 2).astype(np.float32) / 32768.0


def encode(path: Path, x: np.ndarray) -> int:
    """Write (frames, 2) as 16-bit FLAC; return the number of clipped samples."""
    y = np.rint(x * 32768.0)
    clipped = int(np.sum((y > 32767) | (y < -32768)))
    subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "s16le", "-ar", str(RATE), "-ac", "2",
         "-i", "-", "-c:a", "flac", str(path)],
        check=True, input=np.clip(y, -32768, 32767).astype("<i2").tobytes(),
    )  # fmt: skip
    return clipped


def vocalcut(variant: str, x: np.ndarray):
    from usn import vocalcut as vc

    if np.array_equal(x[:, 0], x[:, 1]):
        raise ValueError("identical_channels")
    acc, voc = vc.separate(x.T.astype(np.float64), variant)
    return acc.T, voc.T


def spleeter(x: np.ndarray):
    os.environ["MODEL_PATH"] = str(Path(os.environ["USN_MODEL_DIR"]) / "spleeter-2stems")
    import tensorflow as tf

    tf.config.threading.set_intra_op_parallelism_threads(THREADS)
    tf.config.threading.set_inter_op_parallelism_threads(1)
    from spleeter.separator import Separator

    out = Separator("spleeter:2stems", multiprocess=False).separate(x)
    return out["accompaniment"], out["vocals"]


def htdemucs(x: np.ndarray):
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model

    torch.set_num_threads(THREADS)
    model = get_model("htdemucs", repo=Path(os.environ["USN_MODEL_DIR"]) / "demucs-htdemucs")
    model.eval()
    wav = torch.from_numpy(x.T.copy())
    ref = wav.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    # shifts=0: deterministic (the demucs CLI default is one random shift).
    out = apply_model(model, ((wav - mean) / std)[None], device="cpu", shifts=0, split=True,
                      overlap=0.25)[0] * std + mean  # fmt: skip
    voc = out[model.sources.index("vocals")]
    acc = sum(out[i] for i, s in enumerate(model.sources) if s != "vocals")
    return acc.numpy().T, voc.numpy().T


def umxhq(x: np.ndarray):
    import torch
    from openunmix import umxhq_spec
    from openunmix.model import Separator

    torch.set_num_threads(THREADS)
    models = umxhq_spec(targets=["vocals"], pretrained=False)
    weights = Path(os.environ["USN_MODEL_DIR"]) / "umxhq" / "vocals-b62c91ce.pth"
    state = torch.load(weights, map_location="cpu", weights_only=True)
    missing = models["vocals"].load_state_dict(state, strict=False).missing_keys
    if missing:
        raise ValueError(f"weights do not match the model: {missing}")
    models["vocals"].eval()
    # Parameters as openunmix.umxhq(targets=["vocals"], residual=True): residual = accompaniment.
    sep = Separator(target_models=models, niter=1, residual=True, n_fft=4096, n_hop=1024,
                    nb_channels=2, sample_rate=float(RATE), wiener_win_len=300,
                    filterbank="torch")  # fmt: skip
    sep.eval()
    with torch.no_grad():
        est = sep.to_dict(sep(torch.from_numpy(x.T.copy())[None]))
    return est["residual"][0].numpy().T, est["vocals"][0].numpy().T


METHODS = {
    "centre": lambda x: vocalcut("centre", x),
    "mask": lambda x: vocalcut("mask", x),
    "spleeter": spleeter,
    "htdemucs": htdemucs,
    "umxhq": umxhq,
}


def main() -> int:
    method, audio, outdir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    outdir.mkdir(parents=True, exist_ok=True)
    x = decode(audio)
    acc, voc = METHODS[method](x)
    n = len(x)
    for a in (acc, voc):
        if abs(len(a) - n) > 0:
            raise ValueError(f"length mismatch {len(a)} != {n}")
    clipped = {k: encode(outdir / f"{k}.flac", a) for k, a in
               (("accompaniment", acc), ("vocals", voc))}  # fmt: skip
    wall = time.monotonic() - START
    rss = max(resource.getrusage(w).ru_maxrss for w in
              (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)) * 1024  # fmt: skip
    print(json.dumps({
        "method": method, "audio_s": n / RATE, "wall_s": wall, "rtf": wall / (n / RATE),
        "peak_rss": rss, "threads": THREADS, "clipped": clipped,
        "bytes": sum(p.stat().st_size for p in outdir.glob("*.flac")),
    }))  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
