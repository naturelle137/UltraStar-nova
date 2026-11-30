# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Select and cut DS-LISTEN (VM-05 tooling only; no listening session is requested).

    python -m usn.listenset --manifest corpus.jsonl --split dev --split-file split-v1.json \
        --inputs inputs.json --seed 7 --out listen-1 [--purpose TEXT --ledger-entry HO-0001]

Inputs JSON maps song IDs to {"notes": "annotations/id.json", "sources": {"candidate":
"audio/id.wav", "anchor-low-original-mix": "audio/mix.wav"}}. Paths are relative to
USN_WORK_DIR. All selected songs must have identical source names; add the high anchor only
when admitted. Files are uncompressed PCM WAV, aligned and identical in rate and frame count.
The output directory is newly created below USN_WORK_DIR. It contains selection.json,
sheet.csv, key.json and neutral Snnn.wav files compatible with usn.listening.

Prototype assumptions: one excerpt per song; strata are language, decade, tempo and vocal,
with proportional largest-remainder allocation. A repeated sequence of three consecutive
pitch/duration pairs in one voice approximates a chorus; use the first occurrence, otherwise
the earliest note. Place that note at the start of the 30 s window, clamped to the audio end.
A window must contain a note; notes stand in for lead-vocal presence, not acoustic proof.
The same sample indices are used for every source. Selection is seeded and sorted by song ID.
Held-out use requires an unused SP-K1 ledger entry for listenset@1, matching split filename,
metrics version and the explicit purpose; it is claimed before any song data is read.
"""

import argparse
import json
import math
import sys
import wave
from pathlib import Path

from usn import corpus, evalrun, gt, listening, report
from usn.paths import PathError, resolve

METHOD = "listenset@1"
COUNT = 20
SECONDS = 30


def inside(work, name):
    p = (work / name).resolve()
    if not p.is_relative_to(work) or p == work:
        raise ValueError("path must be below USN_WORK_DIR")
    return p


def start_time(notes, duration):
    valid = []
    for n in notes:
        a, b = n["onset_s"], n["offset_s"]
        if (
            not all(isinstance(x, (int, float)) and math.isfinite(x) for x in (a, b))
            or a < 0
            or b <= a
            or b > duration
        ):
            raise ValueError("invalid ground-truth note times")
        valid.append(n)
    if not valid:
        return None
    by_voice = {}
    for n in valid:
        by_voice.setdefault(n["voice"], []).append(n)
    repeated = []
    for voice in by_voice.values():
        voice.sort(key=lambda n: n["onset_s"])
        seen = {}
        for i in range(len(voice) - 2):
            pattern = tuple(
                (n["pitch"], round(n["offset_s"] - n["onset_s"], 3)) for n in voice[i : i + 3]
            )
            if pattern in seen:
                repeated.append(seen[pattern])
            else:
                seen[pattern] = voice[i]["onset_s"]
    onset = min(repeated) if repeated else min(n["onset_s"] for n in valid)
    return min(onset, duration - SECONDS)


def run(manifest, split_file, split, inputs, seed, out, purpose=None, ledger_entry=None):
    work = resolve("USN_WORK_DIR")
    dest = inside(work, out)
    if dest.exists():
        raise ValueError("output already exists")
    sp = json.loads(split_file.read_text(encoding="utf-8"))
    if split == "ho":
        if not purpose or not purpose.strip():
            raise ValueError("held-out split requires a purpose")
        entry = evalrun.claim_entry(
            ledger_entry,
            kpi="SP-K1",
            method=METHOD,
            split_version=split_file.stem,
            metrics=report.parse_metrics(),
            path=evalrun.LEDGER,
        )
        if entry["purpose"] != purpose.strip():
            raise ValueError("ledger purpose does not match")
    recs, sha = corpus.load_manifest(manifest)
    if sha != sp["manifest_sha256"]:
        raise ValueError("manifest differs from frozen split")
    ids = sp[f"{split}_ids"]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate split IDs")
    records = {r["id"]: r for r in recs}
    if any(i not in records for i in ids):
        raise ValueError("split contains unknown song ID")
    if split == "ho":
        dest.mkdir(parents=True, exist_ok=False)
        evalrun._append(
            evalrun.LEDGER, {"kind": "run", "entry": entry["id"], "run_id": f"listenset/{out}"}
        )
    data = json.loads(inputs.read_text(encoding="utf-8"))
    pool, rejected, info = [], {}, {}
    for sid in sorted(ids):
        spec = data[sid]
        ann = json.loads(inside(work, spec["notes"]).read_text(encoding="utf-8"))
        if ann.get("schema") != gt.SCHEMA:
            raise ValueError(f"{sid}: invalid ground truth schema")
        sources = spec["sources"]
        if not sources or listening.LOW not in sources:
            raise ValueError(f"{sid}: missing sources or original mix anchor")
        formats = []
        for path in sources.values():
            with wave.open(str(inside(work, path)), "rb") as wav:
                formats.append((wav.getframerate(), wav.getnframes()))
                if wav.getcomptype() != "NONE":
                    raise ValueError(f"{sid}: compressed WAV")
        if len(set(formats)) != 1:
            raise ValueError(f"{sid}: sources must have equal rate and frame count")
        rate, frames = formats[0]
        if frames < rate * SECONDS:
            rejected[sid] = "SHORT_AUDIO"
            continue
        start = start_time(ann["notes"], frames / rate)
        if start is None:
            rejected[sid] = "NO_NOTES"
            continue
        pool.append(records[sid])
        info[sid] = (sources, rate, int(start * rate))
    if len(pool) < COUNT:
        return {"ok": False, "reason": "TOO_FEW_SONGS", "eligible": len(pool), "rejected": rejected}
    cells = corpus._cells(pool, (corpus.language, corpus.decade, corpus.tempo_class, corpus.vocal))
    allocation = corpus.allocate({k: len(v) for k, v in cells.items()}, COUNT)
    selected = sorted(r["id"] for r in corpus._draw(cells, allocation, seed, METHOD))
    names = set(info[selected[0]][0])
    if any(set(info[s][0]) != names for s in selected):
        raise ValueError("selected songs must have identical sources")
    candidates = sorted(names - {listening.LOW, listening.HIGH})
    item_ids, key = listening.generate(selected, candidates, seed, listening.HIGH in names)
    if split != "ho":
        dest.mkdir(parents=True, exist_ok=False)
    listening.write_sheet(item_ids, key, dest / "sheet.csv", dest / "key.json")
    for item, meta in key["items"].items():
        sources, rate, start = info[meta["excerpt"]]
        with wave.open(str(inside(work, sources[meta["source"]])), "rb") as src:
            src.setpos(start)
            frames = src.readframes(SECONDS * rate)
            with wave.open(str(dest / f"{item}.wav"), "wb") as dst:
                dst.setparams(src.getparams())
                dst.writeframes(frames)
    result = {
        "ok": True,
        "seed": seed,
        "split": split,
        "manifest_sha256": sha,
        "selected": [
            {"id": s, "start_frame": info[s][2], "sample_rate": info[s][1]} for s in selected
        ],
        "strata": {
            k: {"available": len(cells[k]), "selected": allocation[k]} for k in sorted(cells)
        },
        "rejected": rejected,
    }
    (dest / "selection.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--split-file", type=Path, required=True)
    ap.add_argument("--split", choices=("dev", "ho"), required=True)
    ap.add_argument("--inputs", type=Path, required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--purpose")
    ap.add_argument("--ledger-entry")
    a = ap.parse_args(argv)
    try:
        result = run(
            a.manifest, a.split_file, a.split, a.inputs, a.seed, a.out, a.purpose, a.ledger_entry
        )
        print(json.dumps(result))
        return 0 if result["ok"] else 1
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        wave.Error,
        EOFError,
        PathError,
        corpus.CorpusError,
        evalrun.EvalError,
    ) as e:
        print(json.dumps({"ok": False, "error": str(e)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
