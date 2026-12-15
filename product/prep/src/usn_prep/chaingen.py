# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""#694 (WP-M4-04): the preparation chain on DS-DEV, one generated `song.txt` per song and arm.

Run through with-corpus: python -m usn_prep.chaingen RUN [--limit N]. Resumable; scored by
`python -m usn.chainscore` (SP-K6.S, rules v1; SP-K6.S:c with the reference contour of each arm,
`<id>.<arm>.contour.json`, scoring contour mode, WP-M4-06). Generated song files hold the
reference lyrics (known-lyrics condition, ST3-R/OQ-13), so they stay under
USN_WORK_DIR/runs/RUN/songs/.

Arms (same Spleeter 2stems stem and pYIN contour, then):
- chain: product pairing with the reference text, assembly, KPI-16 re-import (ADR-0035).
- gated: lead gate and fill without words (#589) and the glide/octave clean-up (#585) first;
  the speech-to-text evidence of the full product (W-1) is not run.
Population: single-voice songs of DS-DEV in a seeded permutation, so a stopped run is a prefix.
"""

import argparse
import hashlib
import json
import multiprocessing
import os
import random
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from usn import contour, corpus, gt, rcsim, selfcheck, strandrun, work
from usn.paths import resolve

from usn_prep import clean, evaluate, lead, models, pair, refcontour, song, worker

ARMS = ("chain", "gated")
ORDER_SEED = f"694-chain:{strandrun.SEED}"
BATCH, THREADS = 8, 2
LANG = {"English": "en", "German": "de"}


def population(records: list[dict], split: dict) -> list[dict]:
    """Single-voice DS-DEV songs in the seeded order; never a DS-HO song (KPI-G40)."""
    dev = set(split["dev_ids"])
    if dev & set(split["ho_ids"]):
        raise ValueError("split overlap")
    pool = sorted(
        (r for r in records if r["id"] in dev and r["voices"] == 1), key=lambda r: r["id"]
    )
    order = list(range(len(pool)))
    random.Random(ORDER_SEED).shuffle(order)
    return [pool[i] for i in order]


def arm_notes(arm: str, notes: list[dict], ft: dict) -> list[dict]:
    return notes if arm == "chain" else clean.clean(lead.select(notes, ft)[0])


def one_song(job: tuple[dict, str]) -> dict:
    rec, run = job
    wd, root = resolve("USN_WORK_DIR"), resolve("USN_CORPUS_DIR")
    out = wd / "runs" / run / "songs"
    scratch = wd / "tmp"
    scratch.mkdir(exist_ok=True)
    row = {"id": rec["id"], "language": rec["language"], "arms": {}}
    with tempfile.TemporaryDirectory(dir=scratch) as t:
        tmp = Path(t)
        try:
            for name, key in (("audio", "audio_sha256"), ("txt", "txt_sha256")):
                if hashlib.sha256((root / rec[name]).read_bytes()).hexdigest() != rec[key]:
                    raise ValueError("source hash changed")
            wav = tmp / "input.wav"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-nostdin", "-i", str(root / rec["audio"]),
                 "-map", "0:a:0", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(wav)],
                check=True,
            )  # fmt: skip
            x, rate = worker.read_wav(wav)
            wav.unlink()
            row["duration_s"] = round(x.shape[0] / rate, 3)
            ref = selfcheck.voices(gt.derive_file(root / rec["txt"]))[0]
            lines = evaluate.lyric_lines(ref)
            vocals, instrumental, sep = worker.separate(x, rate, models.model_dir(None), THREADS)
            if sep["method"] != "spleeter-2stems-onnx":
                raise ValueError(f"separation fallback: {sep}")
            stem = tmp / "vocals.wav"
            worker.write_mono(stem, vocals.mean(axis=1), rate)
            result = contour.contour(stem)
            ft = lead.stem_features(result, vocals, instrumental, rate)
        except (OSError, ValueError, subprocess.CalledProcessError) as e:
            row["error"] = f"input: {type(e).__name__}"
            return row
        for arm in ARMS:
            try:
                notes = arm_notes(arm, result["notes"], ft)
                sung, facts = pair.pair(notes, lines)
                if not sung:
                    raise song.SongError("NO_NOTES", "no sung note found")
                _model, txt = song.build(sung, "input.wav", "Evaluation", None,
                                         LANG.get(rec["language"]))  # fmt: skip
                (out / f"{rec['id']}.{arm}.txt").write_bytes(txt)
                # the reference contour of the arm, as the worker persists it (WP-M4-06)
                text, _stamp = refcontour.dump(refcontour.build(result["frames"], notes))
                (out / f"{rec['id']}.{arm}.contour.json").write_text(text, encoding="utf-8")
                row["arms"][arm] = {"status": "ok", "syllables_in": facts["syllables_in"]}
            except Exception as e:  # noqa: BLE001 - every failure is counted with its reason
                row["arms"][arm] = {"status": "error", "reason": f"{type(e).__name__}: {e}"[:120]}
    return row


def run(wd: Path, name: str, split: dict, digest: str, records: list[dict], limit: int = 0) -> int:
    if digest != split["manifest_sha256"]:
        raise ValueError("manifest does not match the split")
    rdir = wd / "runs" / name
    if not rdir.exists():
        work.new_run(wd, name, sys.argv)
    (rdir / "songs").mkdir(exist_ok=True)
    stamps = {"pipeline": worker.PIPELINE, "contour": contour.SCHEMA, "arms": list(ARMS),
              "separation": worker.SPLEETER["sha256"], "order_seed": ORDER_SEED}  # fmt: skip
    (rdir / "chain.json").write_text(json.dumps(stamps, indent=1, sort_keys=True) + "\n")
    rows = rdir / "rows.jsonl"
    done = {json.loads(x)["id"] for x in rows.read_text().splitlines()} if rows.exists() else set()
    todo = [r for r in population(records, split) if r["id"] not in done]
    if limit:
        todo = todo[:limit]
    os.environ.update(OMP_NUM_THREADS=str(THREADS), OPENBLAS_NUM_THREADS=str(THREADS))
    for i in range(0, len(todo), BATCH):
        batch = todo[i : i + BATCH]
        with rcsim.host_lock(6 * 3600):  # the pool ends inside the lock (host-lock fork note)
            ctx = multiprocessing.get_context("spawn")
            with ProcessPoolExecutor(len(batch), mp_context=ctx) as ex:
                results = list(ex.map(one_song, [(r, name) for r in batch]))
        with rows.open("a") as f:
            f.writelines(json.dumps(r, sort_keys=True) + "\n" for r in results)
        print(len(done) + i + len(batch), "songs", flush=True)
        time.sleep(3)  # a turn at the lock for other measuring jobs
    return len(todo)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run")
    ap.add_argument("--limit", type=int, default=0, help="stop after this many songs (a prefix)")
    a = ap.parse_args(argv)
    if not a.run or "/" in a.run or a.run in {".", ".."}:
        ap.error("run ID must be a directory name")
    wd = resolve("USN_WORK_DIR")
    records, digest = corpus.load_manifest(wd / "manifests/corpus-v2.jsonl")
    split = json.loads(strandrun.SPLIT.read_text())
    run(wd, a.run, split, digest, records, a.limit)


if __name__ == "__main__":
    main()
