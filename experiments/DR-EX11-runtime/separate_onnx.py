# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX11 worker: separate ONE song with ONE exported model on CPU through ONNX Runtime
(disposable, ADR-0022). No ML framework is imported.

Run in the runtime environment (requirements-onnx.txt): python separate_onnx.py MODEL AUDIO
OUTDIR. Decode, stem encoding and the JSON line are those of experiments/DR-EX07-st1/separate.py
(imported). Models: htdemucs, umxhq, read from USN_MODEL_DIR/ex11-onnx/ (export.py; hashes in
models.yaml are verified by ex11.py). Threads = ST1_THREADS, else CPUs in the affinity mask.
"""

import json
import os
import resource
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "DR-EX07-st1"))
import separate as st1  # sets thread env vars and hides GPUs before numpy loads  # noqa: E402

import numpy as np  # noqa: E402
import onnxruntime as ort  # noqa: E402

import demucs_np  # noqa: E402
import openunmix_np  # noqa: E402
from dsp import istft, stft  # noqa: E402

SEGMENT = 343980  # htdemucs training segment, 7.8 s at 44.1 kHz (export.py asserts it)
SOURCES = ("drums", "bass", "other", "vocals")  # htdemucs order (export.py asserts it)


def session(name: str) -> ort.InferenceSession:
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = st1.THREADS
    opts.inter_op_num_threads = 1
    # The default arena and memory pattern about double the peak RSS of htdemucs.
    opts.enable_cpu_mem_arena = False
    opts.enable_mem_pattern = False
    path = Path(os.environ["USN_MODEL_DIR"]) / "ex11-onnx" / f"{name}.onnx"
    return ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])


def htdemucs(x: np.ndarray):
    net = session("htdemucs")
    wav = np.ascontiguousarray(x.T)
    ref = wav.mean(0)
    # ddof=1: torch.std in the framework worker is the unbiased estimate.
    mean, std = ref.mean(), ref.std(ddof=1) + np.float32(1e-8)

    def run(segment: np.ndarray) -> np.ndarray:
        mix = segment[None].astype(np.float32)
        mag = demucs_np.magnitude(demucs_np.spec(mix))
        spec, wave = net.run(["spec", "wave"], {"mix": mix, "mag": mag})
        return (wave + demucs_np.ispec(demucs_np.mask(spec), mix.shape[-1]))[0]

    out = demucs_np.apply_split(run, (wav - mean) / std, len(SOURCES), SEGMENT, 0.25)
    out = out * std + mean
    voc = out[SOURCES.index("vocals")]
    acc = sum(out[i] for i, s in enumerate(SOURCES) if s != "vocals")
    return acc.T, voc.T


def umxhq(x: np.ndarray):
    net = session("umxhq")
    mix = stft(np.ascontiguousarray(x.T), 4096, 1024)
    mag = net.run(["target"], {"mix_mag": np.abs(mix)[None]})[0][0]
    voc, acc = istft(openunmix_np.separate_stft(mag, mix), 4096, 1024, len(x))
    return acc.T, voc.T


MODELS = {"htdemucs": htdemucs, "umxhq": umxhq}


def main() -> int:
    model, audio, outdir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    outdir.mkdir(parents=True, exist_ok=True)
    x = st1.decode(audio)
    acc, voc = MODELS[model](x)
    n = len(x)
    if len(acc) != n or len(voc) != n:
        raise ValueError(f"length mismatch {len(acc)}, {len(voc)} != {n}")
    if not (np.isfinite(acc).all() and np.isfinite(voc).all()):
        raise ValueError("non-finite samples in a stem")  # 16-bit encoding would hide them
    clipped = {k: st1.encode(outdir / f"{k}.flac", a) for k, a in
               (("accompaniment", acc), ("vocals", voc))}  # fmt: skip
    wall = time.monotonic() - st1.START
    rss = max(resource.getrusage(w).ru_maxrss for w in
              (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)) * 1024  # fmt: skip
    print(json.dumps({
        "method": model, "runtime": f"onnxruntime {ort.__version__}", "audio_s": n / st1.RATE,
        "wall_s": wall, "rtf": wall / (n / st1.RATE), "peak_rss": rss, "threads": st1.THREADS,
        "clipped": clipped, "bytes": sum(p.stat().st_size for p in outdir.glob("*.flac")),
    }))  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
