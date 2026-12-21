# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Word error rate of the offline recognition (`usn_prep.asr`) on the plain DS-DEV songs.

Run through with-corpus; every song, stem and word list stays in USN_WORK_DIR, the report holds
numbers only:

    python -m usn_prep.asreval prepare RUN --songs SONGS   # stems and lead notes, once per song
    python -m usn_prep.asreval recognise RUN VARIANT --songs SONGS   # RC-SIM LC-0 (wall time)
    python -m usn_prep.asreval report RUN VARIANT... --songs SONGS   # WER per song and in total

SONGS is the `dev-songs` folder: `reference/<name>/<name>.txt` is the hand-made chart, the audio
(or video) of `<name>` lies below one of the other folders. Songs with a `.txt` of their own are
not evaluated, the audio of the plain ones is all there is.

WER = (substitutions + deletions + insertions) / reference words, words lower-cased, without
punctuation and continuation marks. "all lines": every chart word against every recognised word.
"lead lines": the chart lines that a note of the product's lead gate overlaps against the
recognised words within WORD_REACH_S of such a note, the words `pair_words` keeps (W-1, W-3).
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from usn import gt, rcsim, selfcheck
from usn.paths import resolve

from usn_prep import asr, models, pair, song

AUDIO = (".flac", ".mp3", ".wav", ".mp4", ".m4a", ".ogg")
THREADS = 4  # LC-0: four cores
ATTEMPTS = 6
# variant -> (model folder below USN_MODEL_DIR, hints from asr.hints)
VARIANTS = {
    "plain": ("whisper-small-ct2", ()),
    "prompt": ("whisper-small-ct2", ("initial_prompt",)),
    "hotwords": ("whisper-small-ct2", ("hotwords",)),
    "both": ("whisper-small-ct2", ("initial_prompt", "hotwords")),
    "medium-plain": ("whisper-medium-ct2", ()),
    "medium-both": ("whisper-medium-ct2", ("initial_prompt", "hotwords")),
    "large-v3-plain": ("whisper-large-v3-ct2", ()),
    "large-v3-both": ("whisper-large-v3-ct2", ("initial_prompt", "hotwords")),
}
_WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)*")


def tokens(text: str) -> list[str]:
    return _WORD.findall(text.lower().replace("’", "'").replace("~", " "))


def edit_distance(ref: list[str], hyp: list[str]) -> int:
    row = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        prev, row[0] = row[0], i
        for j, h in enumerate(hyp, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (r != h))
    return row[-1]


def wer(ref: list[str], hyp: list[str]) -> dict:
    errors = edit_distance(ref, hyp)
    return {"errors": errors, "ref_words": len(ref), "hyp_words": len(hyp),
            "wer": errors / len(ref) if ref else None}  # fmt: skip


def count_phrase(words: list[str], phrase: list[str]) -> int:
    n = len(phrase)
    return sum(words[i : i + n] == phrase for i in range(len(words) - n + 1)) if n else 0


def chart(txt: Path) -> list[dict]:
    """The chart's lines: {"words": [...], "start_s", "end_s"}."""
    notes = selfcheck.voices(gt.derive_file(txt))[0]
    lines: dict[int, list[dict]] = {}
    for n in notes:
        lines.setdefault(n["line"], []).append(n)
    return [
        {
            "words": tokens("".join(n["syllable"] for n in ns).replace("~", "")),
            "start_s": min(n["onset_s"] for n in ns),
            "end_s": max(n["offset_s"] for n in ns),
        }
        for ns in lines.values()
    ]


def overlaps(a: float, b: float, notes: list[dict], reach: float = 0.0) -> bool:
    return any(n["onset_s"] - reach < b and n["offset_s"] + reach > a for n in notes)


def score(lines: list[dict], words: list, notes: list[dict], title: list[str]) -> dict:
    """WER of one song, all lines and lead lines, and the title phrase count."""
    hyp = [t for w in words for t in tokens(w[2])]
    ref = [t for line in lines for t in line["words"]]
    lead_ref = [
        t
        for line in lines
        if overlaps(line["start_s"], line["end_s"], notes)
        for t in line["words"]
    ]
    lead_hyp = [
        t for w in words if overlaps(w[0], w[1], notes, pair.WORD_REACH_S) for t in tokens(w[2])
    ]
    return {
        "all": wer(ref, hyp),
        "lead": wer(lead_ref, lead_hyp),
        "title_phrase": {"chart": count_phrase(ref, title), "recognised": count_phrase(hyp, title)},
    }


def songs(root: Path) -> list[dict]:
    out = []
    for folder in sorted((root / "reference").iterdir()):
        name = folder.name
        found = [
            p
            for p in sorted(root.glob(f"*/{name}/{name}.*"))
            if p.suffix.lower() in AUDIO and p.parent.parent.name != "reference"
        ]
        # a separate audio file beats the video of the same song
        found.sort(key=lambda p: p.suffix.lower() == ".mp4")
        txts = [p for p in root.glob(f"*/{name}/{name}.txt") if p.parent.parent.name != "reference"]
        if found and not txts:
            artist, title = song.split_name(name)
            out.append({"name": name, "audio": found[0], "chart": folder / f"{name}.txt",
                        "artist": artist, "title": title})  # fmt: skip
    return out


def run_dir(run: str) -> Path:
    return resolve("USN_WORK_DIR") / "asr-eval" / run


def prepare_one(rec: dict, folder: Path) -> None:
    """Vocal stem at 16 kHz and the lead-gated notes, as the worker makes them."""
    import librosa
    from usn import contour

    from usn_prep import clean, lead, worker

    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=resolve("USN_WORK_DIR")) as tmp:
        wav = Path(tmp) / "input.wav"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(rec["audio"]), "-vn", "-ac", "2",
             "-ar", "44100", "-c:a", "pcm_s16le", str(wav)],
            check=True,
        )  # fmt: skip
        x, rate = worker.read_wav(wav)
        vocals, instrumental, sep = worker.separate(x, rate, models.model_dir(None), THREADS)
        if sep["method"] != "spleeter-2stems-onnx":
            raise SystemExit(f"separation fell back: {sep}")
        stem = Path(tmp) / "vocals.wav"
        worker.write_mono(stem, vocals.mean(axis=1), rate)
        result = contour.contour(stem)
        ft = lead.stem_features(result, vocals, instrumental, rate)
        notes = clean.clean(lead.select(result["notes"], ft)[0])
        mono, _ = librosa.load(stem, sr=asr.RATE, mono=True)
    np.save(folder / "vocals16k.npy", mono.astype(np.float32))
    (folder / "notes.json").write_text(json.dumps(notes))


def recognise_one(rec: dict, folder: Path, variant: str) -> None:
    model_folder, use = VARIANTS[variant]
    vocals = np.load(folder / "vocals16k.npy")
    notes = json.loads((folder / "notes.json").read_text())
    sung = [(n["onset_s"], n["offset_s"]) for n in notes]
    # the pinned revision folder of the model, else the files directly in its folder
    found = sorted((models.model_dir(None) / model_folder).glob("*/model.bin"))
    found = found or [models.model_dir(None) / model_folder / "model.bin"]
    model = {"path": str(found[-1].relative_to(models.model_dir(None)))}
    t0 = time.monotonic()
    language, words = asr.transcribe(
        vocals, models.model_dir(None), THREADS, sung,
        artist=rec["artist"], title=rec["title"], use=use, weights=model,
    )  # fmt: skip
    wall = time.monotonic() - t0
    (folder / f"words-{variant}.json").write_text(
        json.dumps(
            {
                "language": language,
                "words": words,
                "wall_s": wall,
                "audio_s": len(vocals) / asr.RATE,
            }
        )  # fmt: skip
    )


def report(run: str, variants: list[str], root: Path) -> dict:
    out = {}
    for variant in variants:
        rows = {}
        for rec in songs(root):
            folder = run_dir(run) / rec["name"]
            data = json.loads((folder / f"words-{variant}.json").read_text())
            notes = json.loads((folder / "notes.json").read_text())
            title = tokens(rec["title"])
            row = score(chart(rec["chart"]), data["words"], notes, title)
            row |= {"memory_peak_gb": round((data.get("memory_peak") or 0) / 1e9, 2),
                    "language": data["language"], "asr_wall_s": round(data["wall_s"], 1),
                    "audio_s": round(data["audio_s"], 1)}  # fmt: skip
            rows[rec["name"]] = row
        total = {}
        for scope in ("all", "lead"):
            errors = sum(r[scope]["errors"] for r in rows.values())
            ref = sum(r[scope]["ref_words"] for r in rows.values())
            total[scope] = {"errors": errors, "ref_words": ref, "wer": errors / ref}
        total["asr_rtf"] = sum(r["asr_wall_s"] for r in rows.values()) / sum(
            r["audio_s"] for r in rows.values()
        )
        out[variant] = {"songs": rows, "total": total}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("stage", choices=["prepare", "recognise", "report"])
    ap.add_argument("run")
    ap.add_argument("variants", nargs="*", help="recognise: VARIANT; report: VARIANT...")
    ap.add_argument("--songs", required=True, help="the dev-songs folder")
    ap.add_argument("--one", help="internal: one song, inside the RC-SIM scope")
    ap.add_argument("--no-rcsim", action="store_true", help="recognise: no scope, no timing claim")
    a = ap.parse_args()
    root = Path(a.songs)
    if a.stage == "prepare":
        for rec in songs(root):
            if not (run_dir(a.run) / rec["name"] / "notes.json").exists():
                print("prepare", rec["name"], flush=True)
                prepare_one(rec, run_dir(a.run) / rec["name"])
        return
    if a.stage == "report":
        print(json.dumps(report(a.run, a.variants, root), indent=1))
        return
    variant = a.variants[0]
    if a.one:
        recognise_one(
            next(r for r in songs(root) if r["name"] == a.one), run_dir(a.run) / a.one, variant
        )
        return
    for rec in songs(root):
        words_file = run_dir(a.run) / rec["name"] / f"words-{variant}.json"
        if words_file.exists():
            continue
        command = [sys.executable, "-m", "usn_prep.asreval", "recognise", a.run, variant,
                   "--songs", str(root), "--one", rec["name"]]  # fmt: skip
        if a.no_rcsim:
            subprocess.run(command, check=True)
            continue
        for attempt in range(ATTEMPTS):  # an invalid scope (busy host) counts nothing: again
            scope = f"asr-{a.run}-{variant}-{int(time.time())}"
            result = rcsim.run(rcsim.load_config(), "LC-0", command, resolve("USN_WORK_DIR"),
                               run_id=scope, capture=True)  # fmt: skip
            print(json.dumps({"song": rec["name"], "variant": variant, "attempt": attempt,
                              "valid": result["valid"], "exit_code": result["exit_code"]}),
                  flush=True)  # fmt: skip
            if result["exit_code"]:
                raise SystemExit("scoped recognition failed; inspect run output")
            if result["valid"]:
                data = json.loads(words_file.read_text())
                data["scope_run"] = scope
                data["memory_peak"] = (result.get("scope") or {}).get("memory_peak")
                words_file.write_text(json.dumps(data))
                break
            words_file.unlink()
            time.sleep(60)
        else:
            raise SystemExit("no valid scope within the attempts; the host stays busy")
        time.sleep(3)  # give other measurement jobs a turn at the host lock


if __name__ == "__main__":
    main()
