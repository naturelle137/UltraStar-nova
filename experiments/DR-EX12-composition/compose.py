# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX12 (WP-M4-05 PR 1): the arms of the composition comparison on DS-DEV.

Run through with-corpus from the repo root:
  uv run --project product/prep python experiments/DR-EX12-composition/compose.py RUN [--limit N]
One run directory in the layout of `usn_prep.chaingen` (rows.jsonl, chain.json, songs/ID.ARM.txt),
so `usn.chainscore` scores it. Rules: README.md. Generated songs hold the reference lyrics and stay
under USN_WORK_DIR/runs/RUN/ (ADR-0021).
"""

import argparse
import hashlib
import json
import multiprocessing
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from usn import contour, corpus, gt, rcsim, selfcheck, strandrun, work
from usn.paths import resolve

from usn_prep import chaingen, clean, evaluate, lead, models, pair, song, worker

ARMS = ("seq-stem", "seq-mix", "joint-stem", "joint-mix", "stem-clean")
ORDER_SEED = chaingen.ORDER_SEED  # the population and order of WP-M4-04
BATCH, THREADS = int(os.environ.get("DR_EX12_BATCH", chaingen.BATCH)), chaingen.THREADS


def prune(notes: list[dict], lines: list[list[str]]) -> list[dict]:
    """Joint decision (README rule 2): keep a contour note only if the lyric alignment places a
    syllable on it; a note without a syllable is not sung (no melisma exemption)."""
    grid = pair.snap(notes)  # idempotent: the kept grid notes are paired again
    if not grid or not lines:
        return grid
    placed = {j for _, _, j in pair._assign(lines, grid, []) if j is not None}
    return [n for j, n in enumerate(grid) if j in placed]


def arm_notes(arm: str, mix_notes: list[dict], stem_notes: list[dict], ft: dict,
              lines: list[list[str]]) -> list[dict]:  # fmt: skip
    if arm == "stem-clean":
        return clean.clean(stem_notes)
    base = mix_notes if arm.endswith("mix") else stem_notes
    notes = clean.clean(base) if arm.endswith("mix") else clean.clean(lead.select(base, ft)[0])
    return prune(notes, lines) if arm.startswith("joint") else notes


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
            stem, mixf = tmp / "vocals.wav", tmp / "mix.wav"
            worker.write_mono(stem, vocals.mean(axis=1), rate)
            worker.write_mono(mixf, x.mean(axis=1), rate)
            result = contour.contour(stem)
            ft = lead.stem_features(result, vocals, instrumental, rate)
            mix_notes = contour.contour(mixf)["notes"]
        except (OSError, ValueError, subprocess.CalledProcessError) as e:
            row["error"] = f"input: {type(e).__name__}"
            return row
        for arm in ARMS:
            try:
                notes = arm_notes(arm, mix_notes, result["notes"], ft, lines)
                sung, facts = pair.pair(notes, lines)
                if not sung:
                    raise song.SongError("NO_NOTES", "no sung note found")
                _model, txt = song.build(sung, "input.wav", "Evaluation", None,
                                         LANG.get(rec["language"]))  # fmt: skip
                (out / f"{rec['id']}.{arm}.txt").write_bytes(txt)
                row["arms"][arm] = {"status": "ok", "syllables_in": facts["syllables_in"],
                                    "notes_in": len(notes)}  # fmt: skip
            except Exception as e:  # noqa: BLE001 - every failure is counted with its reason
                row["arms"][arm] = {"status": "error", "reason": f"{type(e).__name__}: {e}"[:120]}
    return row


LANG = chaingen.LANG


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
    todo = [r for r in chaingen.population(records, split) if r["id"] not in done]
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
        time.sleep(3)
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
