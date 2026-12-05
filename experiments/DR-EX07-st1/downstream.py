# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX07 L1, downstream first values: SP-K2..K4 with each vocal stem (disposable, ADR-0022).

Run with the tools environment through the corpus wrapper, after `st1.py run RUN`:
  downstream.py run RUN        per song and source: usn.contour -> notes -> SP-K2, SP-K3;
                               usn.align with the timing-stripped .txt syllables -> SP-K4
  downstream.py report RUN     lyric-free aggregate JSON on stdout
Chain: the training-free tooling baselines only, no pretrained transcription or alignment model;
it does not choose the ST2/ST3-A baselines (WP-M1-49/50). Sources: the mix (lower anchor) and the
vocals.flac of every ST1 method. Single-voice songs only (single lead voice first), the first
--limit (20) of them in sample order (ids are content hashes). SP-K3 tempo
ratio is omitted (the tempo grid comes from the mix, not from a stem). Lyrics are read in memory
only; per-song rows (numbers only) stay under USN_WORK_DIR.
"""

import argparse
import json
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import st1
from usn import align, contour, gt, metrics, rcsim, selfcheck, stats
from usn.paths import resolve

SOURCES = ("mix", *st1.METHODS)


def evaluate(job: tuple) -> dict:
    audio, notes, scratch = job
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        wav = Path(tmp) / "v.wav"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-i", str(audio), "-map", "0:a:0", "-ac", "1",
             "-ar", "44100", "-c:a", "pcm_s16le", str(wav)],
            check=True,
        )  # fmt: skip
        gen = contour.contour(wav, {"min_probability": 0.5})["notes"]  # gate of st1-l1 §5
    pitched = [n for n in notes if n["kind"] in gt.PITCHED]
    k2 = metrics.sp_k2_song(pitched, gen)
    k3 = metrics.sp_k3_song(pitched, gen)
    lines: dict = {}
    for n in notes:
        lines.setdefault(n["line"], []).append(n["syllable"])
    aligned = align.align([lines[k] for k in sorted(lines)], gen)["aligned"]
    k4 = metrics.sp_k4_song(notes, aligned)
    return {
        "generated_notes": len(gen),
        "k2": {k: k2[k] for k in ("match", "exact", "octave_error", "match_after_offset")},
        "k3": {k: k3[k] for k in ("median_abs_onset_ms", "gap_error_ms", "onset_f")},
        "k4": {k: k4[k] for k in ("syllable_share", "line_share")},
    }


def cmd_run(a) -> None:
    wd = resolve("USN_WORK_DIR")
    rdir = wd / "runs" / a.run
    rows = rdir / "downstream.jsonl"
    done = set()
    if rows.exists():
        done = {json.loads(x)["id"] for x in rows.read_text().splitlines()}
    songs = st1.sample(a.n)
    for i, rec in enumerate(songs):
        if len(done) >= a.limit:
            break
        if rec["id"] in done or rec["voices"] != 1:
            continue
        stems = rdir / "stems" / rec["id"]
        if not all((stems / m / "vocals.flac").exists() for m in st1.METHODS):
            print(i + 1, "stems missing, skipped", flush=True)
            continue
        corpus_dir = resolve("USN_CORPUS_DIR")
        ann = gt.derive_file(corpus_dir / rec["txt"])
        notes = selfcheck.voices(ann)[0]
        jobs = {"mix": corpus_dir / rec["audio"]}
        jobs |= {m: stems / m / "vocals.flac" for m in st1.METHODS}
        with rcsim.host_lock(6 * 3600), ProcessPoolExecutor(len(SOURCES)) as ex:
            results = ex.map(evaluate, [(p, notes, rdir) for p in jobs.values()])
            out = dict(zip(jobs, results, strict=True))
        with rows.open("a") as f:
            f.write(
                json.dumps({"id": rec["id"], "language": rec["language"], "sources": out}) + "\n"
            )
        done.add(rec["id"])
        print(i + 1, "/", len(songs), {s: round(out[s]["k2"]["match"] or 0, 2) for s in out},
              flush=True)  # fmt: skip
        time.sleep(3)


def agg(values: list) -> dict:
    v = [x for x in values if x is not None]
    if not v:
        return {"n": 0}
    ci = stats.bootstrap([[x] for x in v], stats.mean, st1.SEED)
    return {"n": len(v), "mean": stats.mean(v), "median": stats.median(v),
            "ci95": [ci["lower"], ci["upper"]]}  # fmt: skip


def cmd_report(a) -> None:
    rows = [
        json.loads(x)
        for x in (resolve("USN_WORK_DIR") / "runs" / a.run / "downstream.jsonl")
        .read_text()
        .splitlines()
    ]
    out: dict = {"songs": len(rows), "sources": {}, "k4_by_language": {}, "paired_vs_mask": {}}
    for s in SOURCES:
        r = [x["sources"][s] for x in rows]
        out["sources"][s] = {
            f"{k}.{m}": agg([x[k][m] for x in r]) for k in ("k2", "k3", "k4") for m in r[0][k]
        }
        k3 = [x["k3"]["median_abs_onset_ms"] for x in r]
        out["sources"][s]["k3.share_songs_le_100ms"] = sum(
            v is not None and v <= 100 for v in k3
        ) / len(k3)
    for lang in sorted({x["language"] for x in rows}):
        r = [x for x in rows if x["language"] == lang]
        out["k4_by_language"][lang] = {
            "n": len(r),
            **{
                s: {m: agg([x["sources"][s]["k4"][m] for x in r]) for m in r[0]["sources"][s]["k4"]}
                for s in SOURCES
            },
        }
    for s in SOURCES:
        if s == "mask":
            continue
        for k, m in (("k2", "match"), ("k3", "onset_f"), ("k4", "syllable_share")):
            pairs = [(x["sources"][s][k][m], x["sources"]["mask"][k][m]) for x in rows]
            d = [p - q for p, q in pairs if p is not None and q is not None]
            out["paired_vs_mask"][f"{s}.{k}.{m}"] = agg(d)
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(required=True)
    for name, f in (("run", cmd_run), ("report", cmd_report)):
        p = sub.add_parser(name)
        p.add_argument("run")
        p.set_defaults(f=f)
    sub.choices["run"].add_argument("--n", type=int, default=60)
    sub.choices["run"].add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
