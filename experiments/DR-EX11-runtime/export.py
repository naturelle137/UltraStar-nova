# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX11: export the pretrained ST1 models to ONNX (disposable, ADR-0022).

Run in the export environment (requirements-export.txt): python export.py [MODEL ...]
Reads the files pinned in experiments/DR-EX07-st1/models.yaml (verified here) and writes
USN_MODEL_DIR/ex11-onnx/MODEL.onnx; prints one JSON line per model with its SHA-256. Both models
are eval-only (ADR-0023); the exports inherit that.

htdemucs: the graph holds the network. STFT, iSTFT and the segment overlap-add stay outside
(complex tensors do not export): the four methods are replaced by pass-throughs while tracing, so
the graph maps (mix, mag) to (spec, wave). umxhq: the graph holds the vocals spectrogram model
with a free frame count; STFT, Wiener filter and iSTFT stay outside.
"""

import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ST1 = HERE.parent / "DR-EX07-st1"
sys.path.insert(0, str(ST1))
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import numpy as np  # noqa: E402
import torch  # noqa: E402
import yaml_lite  # noqa: E402

OPSET = 17
SEGMENT = 343980


def verify_sources(folder: str) -> Path:
    root = Path(os.environ["USN_MODEL_DIR"])
    rows = [r for r in yaml_lite.files(ST1 / "models.yaml") if r[0] == folder]
    for _, name, digest in rows:
        with open(root / folder / name, "rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise SystemExit(f"hash mismatch: {folder}/{name}")
    if not rows:
        raise SystemExit(f"no pinned files for {folder}")
    return root / folder


class HTDemucsCore(torch.nn.Module):
    """HTDemucs.forward with the spectral transforms replaced by graph inputs and outputs."""

    def __init__(self, net):
        super().__init__()
        self.net = net

    def forward(self, mix, mag):
        seen = {}

        def keep(z, m):
            seen["spec"] = m
            return m

        self.net._spec = lambda x: mag
        self.net._magnitude = lambda z: z
        self.net._mask = keep
        self.net._ispec = lambda z, length: mix.new_zeros(1, 4, 2, length)
        wave = self.net(mix)  # time branch + zeros
        return seen["spec"], wave


def htdemucs(path: Path) -> None:
    from demucs.pretrained import get_model

    bag = get_model("htdemucs", repo=verify_sources("demucs-htdemucs"))
    if len(bag.models) != 1 or list(bag.sources) != ["drums", "bass", "other", "vocals"]:
        raise SystemExit("unexpected htdemucs bag")
    net = bag.models[0].eval()
    if int(net.segment * net.samplerate) != SEGMENT or not net.cac:
        raise SystemExit("unexpected htdemucs configuration")
    torch.backends.mha.set_fastpath_enabled(False)  # the fused attention op does not export
    mix = torch.randn(1, 2, SEGMENT) * 0.1
    mag = net._magnitude(net._spec(mix))
    torch.onnx.export(HTDemucsCore(net), (mix, mag), str(path), opset_version=OPSET,
                      input_names=["mix", "mag"], output_names=["spec", "wave"])  # fmt: skip


def umxhq(path: Path) -> None:
    from openunmix import umxhq_spec

    weights = verify_sources("umxhq") / "vocals-b62c91ce.pth"
    net = umxhq_spec(targets=["vocals"], pretrained=False)["vocals"]
    state = torch.load(weights, map_location="cpu", weights_only=True)
    missing = net.load_state_dict(state, strict=False).missing_keys
    if missing:
        raise SystemExit(f"weights do not match the model: {missing}")
    net.eval()
    for module in net.modules():  # scripting rejects the numpy integers upstream stores as sizes
        for key, value in list(vars(module).items()):
            if isinstance(value, np.integer):
                setattr(module, key, int(value))
    x = torch.rand(1, 2, 2049, 100)
    # Scripted, not traced: forward reads its shape through `x.data.shape`, which tracing freezes
    # to the example's frame count.
    torch.onnx.export(torch.jit.script(net), (x,), str(path), opset_version=OPSET, input_names=["mix_mag"],
                      output_names=["target"],
                      dynamic_axes={"mix_mag": {3: "frames"}, "target": {3: "frames"}})  # fmt: skip


MODELS = {"htdemucs": htdemucs, "umxhq": umxhq}


def main() -> int:
    out = Path(os.environ["USN_MODEL_DIR"]) / "ex11-onnx"
    out.mkdir(exist_ok=True)
    failed = 0
    for name in sys.argv[1:] or MODELS:
        path = out / f"{name}.onnx"
        try:
            MODELS[name](path)
        except Exception as e:  # the report names the failing export step
            failed = 1
            print(json.dumps({"model": name, "error": f"{type(e).__name__}: {e}"[:2000]}))
            continue
        with open(path, "rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        print(json.dumps({"model": name, "file": path.name, "sha256": digest,
                          "bytes": path.stat().st_size, "opset": OPSET,
                          "torch": torch.__version__}))  # fmt: skip
    return failed


if __name__ == "__main__":
    sys.exit(main())
