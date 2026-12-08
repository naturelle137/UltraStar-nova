# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Export the Spleeter 2stems U-Nets (vocals, accompaniment) to one ONNX file (ADR-0032, ADR-0033).

Run once on the host in the export environment (export/requirements-export.txt, CPython 3.10):

    python product/prep/export/spleeter_onnx.py --checkpoint $USN_MODEL_DIR/spleeter-2stems/2stems \
        --out $USN_MODEL_DIR/spleeter-2stems-onnx/spleeter-2stems.onnx

Only the two U-Nets are exported: input `mag` [N, 512, 1024, 2] (magnitude spectrogram segments),
outputs `vocals` and `accompaniment` (masked magnitudes, same shape). STFT, ratio mask and inverse
STFT run in numpy in the worker (usn_prep.spleeter_np). The graph is built by Spleeter's own
`unet` function, so variable names match the published checkpoint; nothing is retrained.
Writes the ONNX file and prints its SHA-256 (pinned in product/prep/src/usn_prep/models.toml).
"""

import argparse
import hashlib
import sys
from pathlib import Path


def build_and_export(checkpoint: Path, out: Path, opset: int) -> str:
    import tensorflow as tf
    import tf2onnx
    from spleeter.model.functions.unet import unet

    tf.compat.v1.disable_eager_execution()
    tf.compat.v1.keras.backend.set_learning_phase(0)  # BatchNorm moving statistics, no dropout
    graph = tf.Graph()
    with graph.as_default():
        mag = tf.compat.v1.placeholder(tf.float32, [None, 512, 1024, 2], name="mag")
        outputs = unet(mag, ["vocals", "accompaniment"], {})
        vocals = tf.identity(outputs["vocals_spectrogram"], name="vocals")
        accomp = tf.identity(outputs["accompaniment_spectrogram"], name="accompaniment")
        saver = tf.compat.v1.train.Saver()
        with tf.compat.v1.Session(graph=graph) as sess:
            saver.restore(sess, str(checkpoint))
            frozen = tf.compat.v1.graph_util.convert_variables_to_constants(
                sess, graph.as_graph_def(), [vocals.op.name, accomp.op.name]
            )
    out.parent.mkdir(parents=True, exist_ok=True)
    tf2onnx.convert.from_graph_def(
        frozen,
        input_names=["mag:0"],
        output_names=["vocals:0", "accompaniment:0"],
        opset=opset,
        output_path=str(out),
    )
    return hashlib.sha256(out.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--checkpoint", type=Path, required=True, help="checkpoint prefix (…/2stems/model)"
    )
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--opset", type=int, default=17)
    a = ap.parse_args(argv)
    ckpt = a.checkpoint / "model" if a.checkpoint.is_dir() else a.checkpoint
    digest = build_and_export(ckpt, a.out, a.opset)
    print(f"{a.out} sha256={digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
