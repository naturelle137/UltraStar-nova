# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX09 worker: full-song CTC forced alignment of known syllables, CPU (disposable, ADR-0022).

Run in the CTC environment (requirements-ctc.txt): python ctc_align.py. stdin: one JSON object
{"lines": [[syllable, ...], ...], "jobs": [{"id", "model": "en"|"de"|"mms", "audio": path}]}.
A job may carry its own "lines"; jobs of one model and audio share one emission pass.
stdout: one JSON line {"results": {id: {"onsets": [s|null], "offsets": [s|null], ...}}}, one entry
per syllable in order. Numbers only: no lyrics are printed or written. Weights come from
USN_MODEL_DIR, are verified by the harness against models.yaml and are never downloaded here.

Method: acoustic model emissions in 30 s windows with 2 s context on both sides, concatenated;
torchaudio.functional.forced_align of the whole song text against the whole song (no VAD, no ASR,
no line timing). Syllable onset = first frame of its first character. A syllable without any
character of the model vocabulary (UltraStar continuation "~", digits, punctuation) is placed by
rule: k such syllables between onsets p and n are put at p + i * min((n - p) / (k + 1), STEP_S);
with no following onset n = infinity, before the first onset they stay unplaced.
"""

import json
import os
import subprocess
import sys
import time
import unicodedata

THREADS = int(os.environ.get("ST3A_THREADS") or len(os.sched_getaffinity(0)))
os.environ["CUDA_VISIBLE_DEVICES"] = ""  # CPU-only (DR-TC02)
os.environ["HF_HUB_OFFLINE"] = "1"

import numpy as np
import torch
import torchaudio

torch.set_num_threads(THREADS)
RATE, HOP, FIELD = 16000, 320, 400  # samples per frame, receptive field
CORE, CTX = 1500, 100  # frames: 30 s window, 2 s context
STEP_S = 0.5  # [PROPOSAL] spacing cap of syllables without characters
HF = {"en": "w2v2-en-base960h", "de": "w2v2-de-xlsr53"}


def decode(path: str) -> torch.Tensor:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0", "-ac", "1",
         "-ar", str(RATE), "-f", "f32le", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    return torch.from_numpy(np.frombuffer(raw, dtype="<f4").copy())


def load(name: str):
    """-> (waveform -> logits (T, C), vocab {char: id}, blank id, word delimiter id or None)."""
    root = os.environ["USN_MODEL_DIR"]
    if name == "mms":  # eval-only (CC BY-NC 4.0, ADR-0023)
        bundle = torchaudio.pipelines.MMS_FA
        model = bundle.get_model(
            with_star=False, dl_kwargs={"model_dir": f"{root}/mms-fa", "file_name": "model.pt"}
        ).eval()
        vocab = dict(bundle.get_dict(star=None))
        blank = vocab.pop("-")
        return lambda w: model(w[None])[0][0], vocab, blank, None
    from transformers import Wav2Vec2ForCTC

    folder = f"{root}/{HF[name]}"
    model = Wav2Vec2ForCTC.from_pretrained(folder, local_files_only=True).eval()
    with open(f"{folder}/vocab.json", encoding="utf-8") as f:
        vocab = json.load(f)
    with open(f"{folder}/preprocessor_config.json", encoding="utf-8") as f:
        normalise = json.load(f)["do_normalize"]
    blank, delim = vocab.pop("<pad>"), vocab.pop("|")
    for special in ("<s>", "</s>", "<unk>", "-"):
        vocab.pop(special, None)

    def run(w):
        return model(w[None]).logits[0]

    run.normalise = normalise
    return run, {k.lower(): v for k, v in vocab.items()}, blank, delim


def emissions(run, wave: torch.Tensor) -> torch.Tensor:
    if getattr(run, "normalise", False):  # whole song, so silent windows are not amplified
        wave = (wave - wave.mean()) / torch.sqrt(wave.var() + 1e-7)
    total = max(1, (len(wave) - FIELD) // HOP + 1)
    parts = []
    for core in range(0, total, CORE):
        first = max(0, core - CTX)
        last = min(total, core + CORE + CTX)
        window = wave[first * HOP : (last - 1) * HOP + FIELD]
        out = run(window)
        if len(out) != last - first:
            raise RuntimeError(f"frame count {len(out)} != {last - first}")
        parts.append(out[core - first : min(total, core + CORE) - first])
    return torch.log_softmax(torch.cat(parts), dim=-1)


def chars(text: str, vocab: dict) -> list[int]:
    out = []
    for c in text.lower().replace("’", "'").replace("‘", "'"):
        if c == "ß" and c not in vocab:
            c = "s"
            out.append(vocab[c])
        if c not in vocab:
            c = unicodedata.normalize("NFD", c)[0]
        if c in vocab and (c.isalpha() or c == "'"):
            out.append(vocab[c])
    # an apostrophe alone is not evidence of a sung syllable
    return out if any(i != vocab.get("'") for i in out) else []


def targets(lines: list, vocab: dict, delim: int | None) -> tuple[list[int], list[int]]:
    """Token ids and per token the syllable index (-1 = word delimiter)."""
    ids, owner, k, boundary = [], [], 0, False
    for line in lines:
        for text in line:
            if text[:1].isspace():
                boundary = True
            toks = chars(text, vocab)
            if toks:
                if boundary and ids and delim is not None:
                    ids.append(delim)
                    owner.append(-1)
                boundary = False
                ids += toks
                owner += [k] * len(toks)
            if text[-1:].isspace():
                boundary = True
            k += 1
        boundary = True
    return ids, owner


def fill(onsets: list, offsets: list) -> list[bool]:
    """Place syllables without characters (in place); return which ones were placed by rule."""
    ruled = [False] * len(onsets)
    i = 0
    while i < len(onsets):
        if onsets[i] is not None:
            i += 1
            continue
        j = i
        while j < len(onsets) and onsets[j] is None:
            j += 1
        if i:
            p, k = onsets[i - 1], j - i
            step = STEP_S if j == len(onsets) else min((onsets[j] - p) / (k + 1), STEP_S)
            for m in range(k):
                onsets[i + m] = p + (m + 1) * step
                offsets[i + m] = p + (m + 2) * step
                ruled[i + m] = True
        i = j
    return ruled


def align(run, vocab, blank, delim, wave, lines, cache: dict, key) -> dict:
    n = sum(len(x) for x in lines)
    ids, owner = targets(lines, vocab, delim)
    onsets, offsets = [None] * n, [None] * n
    if ids:
        if key not in cache:
            with torch.inference_mode():
                cache[key] = emissions(run, wave)
        logp = cache[key]
        path, scores = torchaudio.functional.forced_align(
            logp[None], torch.tensor([ids], dtype=torch.int32), blank=blank
        )
        spans = torchaudio.functional.merge_tokens(path[0], scores[0].exp(), blank=blank)
        if len(spans) != len(ids):
            raise RuntimeError(f"{len(spans)} spans for {len(ids)} tokens")
        for span, k in zip(spans, owner, strict=True):
            if k >= 0:
                if onsets[k] is None:
                    onsets[k] = span.start * HOP / RATE
                offsets[k] = span.end * HOP / RATE
    ruled = fill(onsets, offsets)
    return {"onsets": onsets, "offsets": offsets, "by_rule": ruled, "tokens": len(ids)}


def main() -> None:
    start = time.monotonic()
    req = json.load(sys.stdin)
    models, waves, logps, results = {}, {}, {}, {}
    for job in req["jobs"]:
        t0 = time.monotonic()
        if job["model"] not in models:
            models[job["model"]] = load(job["model"])
        if job["audio"] not in waves:
            waves[job["audio"]] = decode(job["audio"])
        wave = waves[job["audio"]]
        key = (job["model"], job["audio"])
        res = align(*models[job["model"]], wave, job.get("lines", req["lines"]), logps, key)
        res["wall_s"] = time.monotonic() - t0
        res["audio_s"] = len(wave) / RATE
        results[job["id"]] = res
    print(json.dumps({"results": results, "wall_s": time.monotonic() - start, "threads": THREADS}))


if __name__ == "__main__":
    main()
