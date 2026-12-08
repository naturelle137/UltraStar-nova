# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""MS2: run the real worker on a frozen DS-DEV draw; outputs stay in USN_WORK_DIR."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from usn import corpus, gt, metrics, selfcheck, strandrun, work
from usn.paths import resolve


def sample(records, split, stem_ids, n):
    dev = set(split["dev_ids"]) - set(split["ho_ids"])
    eligible = [r for r in records if r["id"] in dev & stem_ids and r["voices"] == 1]
    ids = strandrun.draw([r["id"] for r in eligible], n, strandrun.SEED)
    return sorted((r for r in eligible if r["id"] in ids), key=lambda r: r["id"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run")
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if a.n < 5 or a.workers < 1:
        ap.error("need at least five songs and one worker")
    wd, root = resolve("USN_WORK_DIR"), resolve("USN_CORPUS_DIR")
    split = json.loads(strandrun.SPLIT.read_text())
    recs, digest = corpus.load_manifest(wd / "manifests/corpus-v2.jsonl")
    if digest != split["manifest_sha256"]:
        raise ValueError("manifest does not match split v2")
    stem_rows = (wd / "runs/st1-l1-dev60/results.jsonl").read_text().splitlines()
    chosen = sample(recs, split, {json.loads(r)["id"] for r in stem_rows}, a.n)
    if len(chosen) != a.n:
        raise ValueError("insufficient eligible DS-DEV songs")
    rdir = work.new_run(wd, a.run, sys.argv)
    env = {**os.environ, "OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2"}

    def one(rec):
        sid = rec["id"]
        folder = rdir / sid
        folder.mkdir()
        source = root / rec["audio"]
        for path, key in ((source, "audio_sha256"), (root / rec["txt"], "txt_sha256")):
            if hashlib.sha256(path.read_bytes()).hexdigest() != rec[key]:
                raise ValueError(f"source hash changed: {sid}")
        wav = folder / "input.wav"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-i", str(source), "-map", "0:a:0",
             "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(wav)], check=True,
        )  # fmt: skip
        cmd = [sys.executable, "-m", "usn_prep", "--wav", str(wav), "--source", str(source),
               "--out", str(folder / "product"), "--threads", "2"]  # fmt: skip
        with (folder / "events.jsonl").open("w") as out, (folder / "stderr.txt").open("w") as err:
            subprocess.run(cmd, stdout=out, stderr=err, env=env, check=True)
        prep = json.loads((folder / "product/prep.json").read_text())
        if prep["stages"]["separate"]["method"] != "spleeter-2stems-onnx":
            raise ValueError(f"Spleeter fallback: {sid}")
        ref = selfcheck.voices(gt.derive_file(root / rec["txt"]))[0]
        gen = selfcheck.voices(gt.derive_file(folder / "product/song.txt"))[0]
        row = {"id": sid, **metrics.sp_k2_song(ref, gen),
               "n_ref": len(ref), "n_gen": len(gen), "stages": prep["stages"]}  # fmt: skip
        (folder / "metrics.json").write_text(json.dumps(row, indent=1) + "\n")
        wav.unlink()
        print(sid, "complete", flush=True)
        return row

    with ThreadPoolExecutor(a.workers) as pool:
        rows = list(pool.map(one, chosen))
    summary = {
        "run": a.run,
        "commit": work._git_stamp(),
        "command": sys.argv,
        "profile": "RC-DEV CPU-only",
        "manifest_sha256": digest,
        "ids": [r["id"] for r in rows],
        "n": len(rows),
        "macro": {
            k: metrics.macro([r[k] for r in rows]) for k in ("match", "exact", "octave_error")
        },
    }
    (rdir / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
