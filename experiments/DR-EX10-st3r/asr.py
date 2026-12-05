# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX10 worker: speech recognition of vocal stems, CPU (disposable, ADR-0022).

Run in the ASR environment (requirements-asr.txt): python asr.py. stdin: one JSON object
{"method": name of METHODS, "jobs": [{"id", "language": "en"|"de", "audio": path}]}.
stdout: one JSON line per job {"id", "words": [[start_s, end_s, text]], "wall_s", "audio_s"}.
The words are recognised lyrics: the harness writes them only below USN_WORK_DIR. Weights come
from USN_MODEL_DIR, are verified by the harness against models.yaml and are never downloaded here.
"""

import json
import os
import subprocess
import sys
import time

THREADS = int(os.environ.get("ST3R_THREADS") or 4)
os.environ["CUDA_VISIBLE_DEVICES"] = ""  # CPU-only (DR-TC02)
os.environ["HF_HUB_OFFLINE"] = "1"

import numpy as np

RATE = 16000
SEED = 0
BEAM = 5
CT2 = {
    "tiny": "whisper-tiny-ct2/d90ca5fe260221311c53c58e660288d3deb8d356",
    "base": "whisper-base-ct2/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
    "small": "whisper-small-ct2/536b0662742c02347bc0e980a01041f333bce120",
}
VOSK = {"en": "vosk/vosk-model-small-en-us-0.15", "de": "vosk/vosk-model-small-de-0.15"}
METHODS = (
    "fw-tiny", "fw-base", "fw-small", "fw-base-vad", "fw-small-vad",
    "vosk-small", "wcpp-tiny", "wcpp-base", "wcpp-small",
)  # fmt: skip


def decode(path: str) -> np.ndarray:
    """Mono 16 kHz float32."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0", "-ac", "1",
         "-ar", str(RATE), "-f", "f32le", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    return np.frombuffer(raw, dtype="<f4").copy()


def faster_whisper(method: str, root: str):
    import ctranslate2
    from faster_whisper import WhisperModel

    size, vad = method.split("-")[1], method.endswith("-vad")
    model = WhisperModel(f"{root}/{CT2[size]}", device="cpu", compute_type="int8",
                         cpu_threads=THREADS, num_workers=1, local_files_only=True)  # fmt: skip

    def run(wave, language):
        ctranslate2.set_random_seed(SEED)  # temperature fallback samples
        segments, _ = model.transcribe(wave, language=language, beam_size=BEAM,
                                       condition_on_previous_text=False, vad_filter=vad,
                                       word_timestamps=True)  # fmt: skip
        return [[w.start, w.end, w.word.strip()] for s in segments for w in s.words]

    return run


def whisper_cpp(method: str, root: str):
    from pywhispercpp.model import Model

    model = Model(
        f"{root}/whisper-cpp/ggml-{method.split('-')[1]}.bin", params_sampling_strategy=1,
        redirect_whispercpp_logs_to=None, n_threads=THREADS, no_context=True,
        beam_search={"beam_size": BEAM, "patience": -1.0},
        token_timestamps=True, max_len=1, split_on_word=True,  # one segment per word
        print_progress=False, print_realtime=False, print_timestamps=False,
    )  # fmt: skip

    def run(wave, language):
        # t0/t1 are in centiseconds
        return [[s.t0 / 100, s.t1 / 100, s.text]
                for s in model.transcribe(wave, language=language) if s.text]  # fmt: skip

    return run


def vosk_small(method: str, root: str):
    import vosk

    vosk.SetLogLevel(-1)
    models: dict = {}

    def run(wave, language):
        if language not in models:
            models[language] = vosk.Model(f"{root}/{VOSK[language]}")
        rec = vosk.KaldiRecognizer(models[language], RATE)
        rec.SetWords(True)
        pcm = (np.clip(wave, -1, 1) * 32767).astype("<i2").tobytes()
        results = []
        for i in range(0, len(pcm), 8000):
            if rec.AcceptWaveform(pcm[i : i + 8000]):
                results.append(json.loads(rec.Result()))
        results.append(json.loads(rec.FinalResult()))
        return [[w["start"], w["end"], w["word"]] for r in results for w in r.get("result", [])]

    return run


def main() -> None:
    req = json.load(sys.stdin)
    method = req["method"]
    if method not in METHODS:
        raise SystemExit(f"unknown method: {method}")
    load = {"fw": faster_whisper, "wcpp": whisper_cpp, "vosk": vosk_small}[method.split("-")[0]]
    # whisper.cpp and vosk print to the C-level stdout: keep the result stream apart
    out = os.fdopen(os.dup(1), "w")
    os.dup2(2, 1)
    run = load(method, os.environ["USN_MODEL_DIR"])
    for job in req["jobs"]:
        t0 = time.monotonic()
        wave = decode(job["audio"])
        words = run(wave, job["language"])
        print(json.dumps({"id": job["id"], "words": words, "wall_s": time.monotonic() - t0,
                          "audio_s": len(wave) / RATE}), file=out, flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
