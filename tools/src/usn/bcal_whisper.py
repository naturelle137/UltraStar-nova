# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""B-CAL v0.1 backend: faster-whisper (CTranslate2) CPU inference; needs the pinned package.

Run: `uv run --project tools --with faster-whisper==<pin> --with av==<pin> \
  usn-rcsim bcal --version v0.1` (pins: bcal-v0.1.toml).
"""

from importlib import metadata
from pathlib import Path


class Backend:
    def __init__(self, model_dir: Path, threads: int, seed: int, decode: dict, packages: list):
        for pin in packages:
            name, _, want = pin.partition("==")
            have = metadata.version(name)  # PackageNotFoundError if absent
            if have != want:
                raise RuntimeError(f"{name}=={have} installed, workload pins {pin}")
        from faster_whisper import WhisperModel

        self.decode = decode
        self.model = WhisperModel(
            str(model_dir),
            device=decode["device"],
            compute_type=decode["compute_type"],
            cpu_threads=threads,
            num_workers=1,
        )

    def transcribe(self, audio: Path) -> str:
        d = self.decode
        segs, _ = self.model.transcribe(
            str(audio),
            language=d["language"],
            beam_size=d["beam_size"],
            temperature=d["temperature"],
            condition_on_previous_text=d["condition_on_previous_text"],
            vad_filter=d["vad_filter"],
        )
        return "".join(s.text for s in segs)


def load(model_dir: Path, threads: int, seed: int, decode: dict, packages: list) -> Backend:
    return Backend(model_dir, threads, seed, decode, packages)
