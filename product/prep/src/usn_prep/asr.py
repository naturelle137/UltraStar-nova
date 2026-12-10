# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Lyrics recognition on the vocal stem for songs without a lyrics text (ADR-0032, ADR-0033).

Whisper small (CTranslate2, int8, CPU) through faster-whisper, as measured in ST3-R. The model
loads only from the model directory, SHA-256 checked; nothing is downloaded.
"""

import os
import sys
import types
from pathlib import Path

import numpy as np

from usn_prep import models

RATE = 16000
BEAM = 5
MODEL = models.MANIFEST["whisper-small"]


def installed(model_dir: Path) -> str | None:
    """None when every file of the model is there with its pinned hash, else the reason."""
    for name, sha in models.files(MODEL):
        if not (model_dir / name).is_file():
            return "model_missing"
        if models.digest(model_dir / name) != sha:
            return "model_hash_mismatch"
    return None


def transcribe(vocals: np.ndarray, model_dir: Path, threads: int, progress=lambda f: None):
    """Mono 16 kHz float32 -> (language, [(start_s, end_s, word, segment index)])."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    # PyAV is not installed (pyproject.toml): faster-whisper imports it only to decode files
    sys.modules.setdefault("av", types.ModuleType("av"))
    import ctranslate2
    from faster_whisper import WhisperModel

    ctranslate2.set_random_seed(0)  # the temperature fallback samples: same song, same words

    model = WhisperModel(
        str((model_dir / MODEL["path"]).parent),
        device="cpu",
        compute_type="int8",
        cpu_threads=threads,
        num_workers=1,
        local_files_only=True,
    )
    # no voice-activity filter: it drops sung words (st3r-l1 §3.1); words on silence meet no
    # sung note and are dropped by `pair`
    segments, info = model.transcribe(
        vocals,
        beam_size=BEAM,
        condition_on_previous_text=False,
        word_timestamps=True,
    )
    words, duration = [], len(vocals) / RATE
    for i, seg in enumerate(segments):
        words += [(w.start, w.end, w.word.strip(), i) for w in seg.words or []]
        progress(min(1.0, seg.end / duration))
    return info.language, words
