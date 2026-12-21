# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Lyrics recognition on the vocal stem for songs without a lyrics text (ADR-0032, ADR-0033).

Whisper medium (CTranslate2, int8, CPU) through faster-whisper; why medium and no prompt:
docs/evidence/reports/asr-offline-wer.md. The model loads only from the model directory, SHA-256
checked; nothing is downloaded.
"""

import os
import re
import sys
import types
from pathlib import Path

import numpy as np

from usn_prep import models, song

RATE = 16000
BEAM = 5
MODEL = models.MANIFEST["whisper-medium"]
WINDOW_S = 30  # one Whisper language detection window
WINDOWS = 4


def installed(model_dir: Path) -> str | None:
    """None when every file of the model is there with its pinned hash, else the reason."""
    for name, sha in models.files(MODEL):
        if not (model_dir / name).is_file():
            return "model_missing"
        if models.digest(model_dir / name) != sha:
            return "model_hash_mismatch"
    return None


def sung_audio(vocals: np.ndarray, sung: list[tuple[float, float]]) -> list[np.ndarray]:
    """The stretches that carry notes, joined and cut into detection windows."""
    parts = [vocals[int(a * RATE) : int(b * RATE)] for a, b in sung]
    clip = np.concatenate(parts)[: WINDOWS * WINDOW_S * RATE] if parts else vocals[:0]
    clip = clip if len(clip) else vocals[: WINDOW_S * RATE]
    step = WINDOW_S * RATE
    # a short rest of a window says little: only the first window may be short
    return [
        clip[i : i + step] for i in range(0, len(clip), step) if not i or len(clip) - i >= step / 3
    ]


def pick_language(detections: list[list[tuple[str, float]]], known) -> str:
    """The song language with the most probability over all windows."""
    total = {lang: 0.0 for lang in known}
    for probs in detections:
        for lang, p in probs:
            if lang in total:
                total[lang] += p
    return max(total, key=total.get)


_NOISE = re.compile(r"[(\[{][^)\]}]*[)\]}]")  # "(Official Video)", "[HD]"


def hints(artist: str | None, title: str | None) -> dict:
    """faster-whisper options that tell the model what is sung: the prompt "Artist - Title" (the
    model continues in the spelling of a text it has just read) and the title as hot words (its
    words get a head start at every window). Brackets of a video title are dropped; no title,
    no hint."""
    name = [_NOISE.sub(" ", x or "").strip(" -–|") for x in (artist, title)]
    name = [" ".join(x.split()) for x in name]
    if not name[1]:
        return {}
    prompt = " - ".join(x for x in name if x)
    return {"initial_prompt": prompt, "hotwords": name[1]}


def transcribe(
    vocals: np.ndarray,
    model_dir: Path,
    threads: int,
    sung: list[tuple[float, float]],
    progress=lambda f: None,
    artist: str | None = None,
    title: str | None = None,
    use: tuple[str, ...] = (),
    weights: dict = MODEL,
):
    """Mono 16 kHz float32 and the (start_s, end_s) of its notes ->
    (language, [(start_s, end_s, word, segment index)]). The language comes from the sung
    stretches only (a quiet or hummed intro misleads the detection) and is a common song
    language. `artist`, `title` and `use` prompt the recognition (`hints`); the product does not
    (`use=()`): they did not lower the WER on DS-DEV (docs/evidence/reports/asr-offline-wer.md).
    `weights` is another model of the manifest shape {"path": ...} (usn_prep.asreval only)."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    # PyAV is not installed (pyproject.toml): faster-whisper imports it only to decode files
    sys.modules.setdefault("av", types.ModuleType("av"))
    import ctranslate2
    from faster_whisper import WhisperModel

    ctranslate2.set_random_seed(0)  # the temperature fallback samples: same song, same words

    model = WhisperModel(
        str((model_dir / weights["path"]).parent),
        device="cpu",
        compute_type="int8",
        cpu_threads=threads,
        num_workers=1,
        local_files_only=True,
    )
    # no voice-activity filter: it drops sung words (st3r-l1 §3.1); words on silence meet no
    # sung note and are dropped by `pair`
    language = pick_language(
        [model.detect_language(clip)[2] for clip in sung_audio(vocals, sung)], song.LANGUAGE
    )
    segments, _info = model.transcribe(
        vocals,
        language=language,
        beam_size=BEAM,
        condition_on_previous_text=False,
        word_timestamps=True,
        **{k: v for k, v in hints(artist, title).items() if k in use},
    )
    words, duration = [], len(vocals) / RATE
    for i, seg in enumerate(segments):
        words += [(w.start, w.end, w.word.strip(), i) for w in seg.words or []]
        progress(min(1.0, seg.end / duration))
    return language, words
