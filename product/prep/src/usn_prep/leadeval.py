# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""#589: notes outside the lead vocals before and after the gate (`usn_prep.lead`), on DS-DEV.

Run through with-corpus: python -m usn_prep.leadeval RUN [--workers N]. Features and contour per
song are cached under USN_WORK_DIR/runs/RUN, so a changed gate is measured again in seconds.

Per song, against the .txt notes (the lead voice):
- outside: share of generated note time further than TOLERANCE_S from every reference note.
- gap: share of the time of reference pauses of GAP_S or more (instrumental, crowd only) that
  generated notes cover.
- match: SP-K2 note-time pitch match; cover: share of sung reference time under any note.
Columns: raw (contour notes), before (gate and fill, no words), after (with the words of the
speech-to-text stage, W-1).
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from usn import contour, corpus, gt, metrics, selfcheck, strandrun, work
from usn.paths import resolve

from usn_prep import asr, clean, lead, models, worker

LEADSEP = Path(__file__).parents[4] / "experiments/589-lead-separation/leadsep.py"

TOLERANCE_S = 0.25
GAP_S = 5.0
MARGIN_S = 0.5
NAMED = ("Eagles - Hotel California", "Sopot Festival", "MTV Unplugged")
LIVE = "Manowar - Warriors of the World"  # issue #589; in neither split, so a draw of its own
# draw name -> (seed, songs); drawn in this order without repeats, per language for tune/confirm
SEED_TUNE, SEED_FRESH = strandrun.SEED + 589, strandrun.SEED + 590
PER_LANGUAGE, TUNE_PER_LANGUAGE, FRESH = 32, 20, 30


def sample(records: list[dict], split: dict) -> dict:
    """DS-DEV, single voice, English or German -> {"named"|"tune"|"confirm"|"fresh"|"live": ids}."""
    dev = set(split["dev_ids"]) - set(split["ho_ids"])
    eligible = {
        r["id"]: r
        for r in records
        if r["id"] in dev
        and r["voices"] == 1
        and r.get("audio")
        and r.get("language") in ("English", "German")
    }
    named = sorted(i for i, r in eligible.items() if any(k in r["txt"] for k in NAMED))
    tune, confirm = [], []
    for language in ("English", "German"):
        ids = sorted(i for i, r in eligible.items() if r["language"] == language and i not in named)
        drawn = list(strandrun.draw(ids, min(PER_LANGUAGE, len(ids)), SEED_TUNE))
        tune += drawn[:TUNE_PER_LANGUAGE]
        confirm += drawn[TUNE_PER_LANGUAGE:]
    rest = sorted(set(eligible) - {*named, *tune, *confirm})
    fresh = strandrun.draw(rest, min(FRESH, len(rest)), SEED_FRESH)
    held = set(split["ho_ids"])
    live = sorted(r["id"] for r in records if LIVE in r["txt"] and r["id"] not in held)
    return {"named": named, "tune": sorted(tune), "confirm": sorted(confirm),
            "fresh": sorted(fresh), "live": live}  # fmt: skip


def _overlap(notes: list[dict], spans: list[tuple[float, float]]) -> float:
    return sum(
        max(0.0, min(n["offset_s"], b) - max(n["onset_s"], a)) for n in notes for a, b in spans
    )


def score(ref: list[dict], gen: list[dict], duration: float) -> dict:
    """Generated notes of one song against its reference; notes {onset_s, offset_s, pitch}."""
    total = sum(n["offset_s"] - n["onset_s"] for n in gen)
    sung = sorted((r["onset_s"], r["offset_s"]) for r in ref)
    near, pauses, last = [], [], 0.0
    for a, b in sung:
        if a - last >= GAP_S:
            pauses.append((last + MARGIN_S, a - MARGIN_S))
        a, b = max(a - TOLERANCE_S, near[-1][1] if near else 0.0), b + TOLERANCE_S
        if b > a:
            near.append((a, b))
        last = max(last, b - TOLERANCE_S)
    if duration - last >= GAP_S:
        pauses.append((last + MARGIN_S, duration))
    pitched = [r for r in ref if r.get("kind", "normal") in gt.PITCHED]
    sung_time = sum(r["offset_s"] - r["onset_s"] for r in pitched)
    paused = sum(b - a for a, b in pauses)
    return {
        "outside": (total - _overlap(gen, near)) / total if total else 0.0,
        "gap": _overlap(gen, pauses) / paused if paused else None,
        "match": metrics.sp_k2_song(ref, gen)["match"],
        "cover": _overlap(gen, [(r["onset_s"], r["offset_s"]) for r in pitched]) / sung_time,
    }


def lead_stems(wav: Path, folder: Path, python: str, model: str) -> tuple[np.ndarray, np.ndarray]:
    """Lead and rest (mix minus lead), stereo [samples, 2], of the evaluation-only lead/backing
    model: the repo code experiments/589-lead-separation run by `python` (a venv holding torch)."""
    sep = folder / "sep"
    if not (sep / "lead.wav").exists():
        subprocess.run([python, "-I", str(LEADSEP), model, str(wav), str(sep), "4"], check=True)
    mix, _ = worker.read_wav(wav)
    lead_stem, _ = worker.read_wav(sep / "lead.wav")
    return lead_stem, mix - lead_stem


def prepare(rec: dict, folder) -> None:
    """Cache the contour and the gate features of one song (stem: the Spleeter vocals, or with
    USN_LEADSEP_PYTHON and USN_LEADSEP_MODEL set the lead stem of the lead/backing model)."""
    if (folder / "features.npz").exists() and "salience" in np.load(folder / "features.npz"):
        return
    folder.mkdir(exist_ok=True)
    wav, stem = folder / "input.wav", folder / "vocals.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-nostdin", "-i",
         str(resolve("USN_CORPUS_DIR") / rec["audio"]), "-map", "0:a:0", "-ac", "2", "-ar",
         "44100", "-c:a", "pcm_s16le", str(wav)], check=True,
    )  # fmt: skip
    x, rate = worker.read_wav(wav)
    if python := os.environ.get("USN_LEADSEP_PYTHON"):
        vocals, instrumental = lead_stems(wav, folder, python, os.environ["USN_LEADSEP_MODEL"])
    else:
        vocals, instrumental, sep = worker.separate(x, rate, models.model_dir(None), 2)
        if sep["method"] != "spleeter-2stems-onnx":
            raise ValueError(f"product separation fallback: {sep}")
    del x
    worker.write_mono(stem, vocals.mean(axis=1), rate)
    result = contour.contour(stem)
    f0 = np.array([f["f0_hz"] or np.nan for f in result["frames"]], float)
    ft = lead.features(vocals, instrumental, rate, f0)
    (folder / "notes.json").write_text(json.dumps(result["notes"]))
    if not asr.installed(models.model_dir(None)) and not (folder / "words.json").exists():
        # the words of the speech-to-text stage
        sung = clean.clean(lead.select(result["notes"], ft)[0])
        _, words, _ = worker.recognise(stem, models.model_dir(None), 2, sung)
        (folder / "words.json").write_text(json.dumps(words))
    np.savez_compressed(folder / "features.npz", **ft)
    wav.unlink()
    stem.unlink()
    shutil.rmtree(folder / "sep", ignore_errors=True)


def report(rec: dict, folder) -> tuple[dict, dict, dict]:
    """Scores of (the contour notes, the lead gate and fill without words, with words)."""
    ref = selfcheck.voices(gt.derive_file(resolve("USN_CORPUS_DIR") / rec["txt"]))[0]
    notes = json.loads((folder / "notes.json").read_text())
    ft = dict(np.load(folder / "features.npz"))
    file = folder / "words.json"
    words = json.loads(file.read_text()) if file.exists() else None
    duration = len(ft["voc"]) * lead.HOP / lead.SR
    chosen = (notes, lead.select(notes, ft)[0], lead.select(notes, ft, words)[0])
    return tuple(score(ref, c, duration) for c in chosen)  # type: ignore[return-value]


def aggregate(rows: list[tuple[dict, dict, dict]]) -> dict:
    """Per metric: mean of the contour notes (raw), of the gate without words (before) and with
    words (after); the 95 % song-bootstrap interval is of after minus before."""
    out = {}
    for key in rows[0][0]:
        triples = [(r[key], a[key], b[key]) for r, a, b in rows if a[key] is not None]
        out[key] = {
            "raw": float(np.mean([r for r, _, _ in triples])),
            "before": float(np.mean([a for _, a, _ in triples])),
            "after": float(np.mean([b for _, _, b in triples])),
            "paired_ci95": metrics.bootstrap_ci([b - a for _, a, b in triples]),
        }
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--one", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if not a.run or "/" in a.run or a.run in {".", ".."}:
        ap.error("run ID must be a directory name")
    wd = resolve("USN_WORK_DIR")
    records, digest = corpus.load_manifest(wd / "manifests/corpus-v2.jsonl")
    split = json.loads(strandrun.SPLIT.read_text())
    if digest != split["manifest_sha256"]:
        raise ValueError("manifest does not match split v2")
    draws = sample(records, split)
    by_id = {r["id"]: r for r in records}
    folder = wd / "runs" / a.run
    if a.one:
        prepare(by_id[a.one], folder / a.one)
        return
    if not folder.exists():
        work.new_run(wd, a.run, sys.argv)
    ids = [i for v in draws.values() for i in v]

    def child(sid):  # one process per song: pYIN holds the GIL
        subprocess.run([sys.executable, "-m", "usn_prep.leadeval", a.run, "--one", sid], check=True)
        print(sid, "complete", file=sys.stderr, flush=True)

    with ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(child, ids))
    rows = {i: report(by_id[i], folder / i) for i in ids}
    out = {
        "commit": work._git_stamp(),
        "manifest_sha256": digest,
        "n": {k: len(v) for k, v in draws.items()},
        "draws": {k: aggregate([rows[i] for i in v]) for k, v in draws.items()},
        "songs": {by_id[i]["txt"].split("/")[0]: rows[i] for i in draws["named"] + draws["live"]},
    }
    (folder / "summary.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
