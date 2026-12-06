# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-strandrun: L1 strand outputs -> usn.strands/0 -> usn.assemble -> classic .txt (WP-M2-23).

Inputs per song: ST1 Spleeter accompaniment stem (WP-M1-47), ST2 notes of variant `voiced` on the
Spleeter vocal stem and the `lgrid` beat grid (librosa beat_track line, st2-l1.md §7; WP-M1-49),
ST3-A CTC syllable onsets on the same stem (WP-M1-50) for the syllables of the curated .txt, of
which only the text and the header metadata are taken. DS-DEV only (M1-R5); lyrics, stems, exports
and per-song rows stay under USN_WORK_DIR.

Pairing rule (fixed before the corpus run; it invents no note, syllable or timing):
- P-1 Syllables are the notes of the single voice of the .txt in file order; syllable i has the
  ST3-A onset t_i. Without an onset it stays unpaired.
- P-2 Window of syllable i: from t_i to the onset of the next syllable in text order that has one;
  the last window ends with the last strand note. A window that does not end after t_i is empty and
  its syllable stays unpaired.
- P-3 Every strand note goes to the window with the largest time overlap (tie: earlier window start;
  the A-1 order of usn.assemble). A note that overlaps no window stays unpaired.
- P-4 A syllable takes, of the notes of its window, the one that starts nearest to t_i (tie: earlier
  start); the others stay unpaired.
- P-5 A syllable whose window got no note stays unpaired.
- P-6 Only pairs are assembled. Pitch, onset and offset are those of the strand note; the syllable
  gives the text only.
- P-7 Onsets and offsets of paired notes are snapped to the grid (step 15/bpm s from gap_s; the
  `+grid` rule of DR-EX08): at least one step long, never starting before the previous note ends.

Nothing unpaired is repaired: it is dropped from the export and counted. A song ends in an export
that passes KPI-16 or in reason codes (`REASONS`, usn.assemble.REASONS).
"""

import argparse
import collections
import hashlib
import json
import random
import shutil
import sys
from pathlib import Path

from usn import assemble, codec, corpus, gt, pipeline, selfcheck, stats, work
from usn.paths import REPO_ROOT, resolve

SPLIT = REPO_ROOT / "docs/evidence/splits/split-v2.json"
SEED = 20261205
DRAW = 8
SOURCE, VARIANT, GRID, ALIGNER = "spleeter", "voiced", "lgrid", "ctc/spleeter"
TXT_NAME = "song.txt"

REASONS = {
    "RC-RUN-SOURCE-CHANGED": "the .txt no longer has the manifest hash the strands were made from",
    "RC-RUN-TXT-INVALID": "the .txt with the syllable text has a fatal parse reason",
    "RC-RUN-MULTI-VOICE": "more than one voice with pitched notes (the strands cover one)",
    "RC-RUN-STEM-MISSING": "ST1 accompaniment stem missing",
    "RC-RUN-NOTES-MISSING": "ST2 note file or variant missing",
    "RC-RUN-ONSETS-MISSING": "ST3-A onsets missing",
    "RC-RUN-ONSET-COUNT": "number of ST3-A onsets differs from the number of syllables",
    "RC-RUN-NO-PAIRS": "the pairing rule leaves no pair",
    "RC-RUN-KPI16": "the exported .txt does not pass KPI-16 against the reference codec",
}


def pair(onsets: list, notes: list[dict]) -> tuple[list[tuple[int, int]], dict]:
    """P-1..P-5: (syllable index, note index) pairs in syllable order, and the unpaired counts."""
    spans = [(n["start_s"], n["start_s"] + n["duration_s"]) for n in notes]
    last = max((b for _, b in spans), default=0.0)
    known = [i for i, t in enumerate(onsets) if t is not None]
    ends = [onsets[j] for j in known[1:]] + [last]
    windows = [(i, onsets[i], u) for i, u in zip(known, ends, strict=False) if u > onsets[i]]
    hits: dict[int, list[int]] = collections.defaultdict(list)
    outside = 0
    for j, (a, b) in enumerate(spans):
        over = [(min(b, u) - max(a, t), -t, -i) for i, t, u in windows]
        best = max((o for o in over if o[0] > assemble.OVERLAP_EPS_S), default=None)
        if best is None:
            outside += 1
        else:
            hits[-best[2]].append(j)
    pairs = [
        (i, min(hits[i], key=lambda j: (abs(spans[j][0] - t), spans[j][0])))
        for i, t, _ in windows
        if hits[i]
    ]
    counts = {
        "notes": len(notes),
        "syllables": len(onsets),
        "paired": len(pairs),
        "notes_outside_windows": outside,
        "notes_surplus": len(notes) - outside - len(pairs),
        "syllables_no_onset": len(onsets) - len(known),
        "syllables_empty_window": len(known) - len(windows),
        "syllables_no_note": len(windows) - len(pairs),
    }
    return pairs, counts


def snap(notes: list[dict], bpm: float, gap_s: float) -> tuple[list[tuple[float, float]], int]:
    """P-7: (start_s, duration_s) on the grid, and how many notes had to start later than their
    nearest grid step because the previous note still sounded."""
    step, free, out, pushed = 15.0 / bpm, None, [], 0
    for n in notes:
        a = round((n["start_s"] - gap_s) / step)
        b = round((n["start_s"] + n["duration_s"] - gap_s) / step)
        if free is not None and a < free:
            a, pushed = free, pushed + 1
        free = b = max(b, a + 1)
        out.append((gap_s + a * step, (b - a) * step))
    return out, pushed


def strands(
    meta: dict, texts: list[str], onsets: list, notes: list[dict], grid: dict | None, audio: str
) -> tuple[dict, dict]:
    """One song's strand outputs -> (usn.strands/0, pairing counts). Without a grid the notes stay
    unsnapped and usn.assemble names RC-ASM-GRID-MISSING."""
    pairs, counts = pair(onsets, notes)
    picked = sorted(((notes[j], i) for i, j in pairs), key=lambda p: p[0]["start_s"])
    times = [(n["start_s"], n["duration_s"]) for n, _ in picked]
    counts["notes_pushed_by_grid"] = 0
    if grid:
        times, counts["notes_pushed_by_grid"] = snap(
            [n for n, _ in picked], grid["bpm"], grid["gap_s"]
        )
    out_notes, syllables = [], []
    for (n, i), (start, dur) in zip(picked, times, strict=True):
        out_notes.append(
            {"start_s": start, "duration_s": dur, "pitch": n["pitch"]}
            | ({"confidence": n["confidence"]} if "confidence" in n else {})
        )
        # P-6: the pair shares one interval, so A-1 of usn.assemble reproduces the pairing
        syllables.append({"start_s": start, "end_s": start + dur, "text": texts[i]})
    data = {
        "schema": assemble.SCHEMA,
        "metadata": {k: meta.get(k) for k in assemble.META_KEYS},
        "audio": audio,
        "beat_grid": grid,
        "notes": out_notes,
        "syllables": syllables,
    }
    return data, counts


def convert(txt: bytes, st2: dict | None, onsets: list | None, stem: Path, outdir: Path) -> dict:
    """One song: strand outputs -> outdir/{song.txt, accompaniment stem}, or reason codes.

    `st2` is the DR-EX08 song document (sources.<source>.notes.<variant>, lgrid.beat_grid).
    The outcome row is lyric-free; `strands` (with lyrics) is for a file under USN_WORK_DIR."""

    def fail(*codes: str, **extra) -> dict:
        return {"outcome": "reason", "reasons": sorted(set(codes))} | extra

    parsed = codec.parse(txt)
    if parsed.model is None or parsed.status == "fatal":
        return fail("RC-RUN-TXT-INVALID")
    voices = selfcheck.voices(gt.derive(parsed.model))
    if len(voices) != 1:
        return fail("RC-RUN-MULTI-VOICE")
    notes = ((st2 or {}).get("sources", {}).get(SOURCE, {}).get("notes", {})).get(VARIANT)
    missing = [
        code
        for code, absent in (
            ("RC-RUN-STEM-MISSING", not stem.is_file()),
            ("RC-RUN-NOTES-MISSING", notes is None),
            ("RC-RUN-ONSETS-MISSING", onsets is None),
        )
        if absent
    ]
    if missing:
        return fail(*missing)
    texts = [n["syllable"] for n in voices[0]]
    if len(onsets) != len(texts):
        return fail("RC-RUN-ONSET-COUNT")
    audio = "accompaniment" + stem.suffix
    grid = (st2.get(GRID) or {}).get("beat_grid")
    data, counts = strands(parsed.model["metadata"], texts, onsets, notes, grid, audio)
    extra = {"counts": counts, "strands": data}
    if not counts["paired"]:
        return fail("RC-RUN-NO-PAIRS", **extra)
    res = assemble.assemble(data)
    if res.model is None:
        return fail(*(r.code for r in res.reasons), **extra)
    out = assemble.export(res)
    check = pipeline.reimport(res.model, out)
    if not check["ok"]:
        return fail("RC-RUN-KPI16", kpi16=check, **extra)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / TXT_NAME).write_bytes(out)
    shutil.copyfile(stem, outdir / audio)
    return {"outcome": "export", "reasons": [], "kpi16": check} | extra


def inputs(wd: Path, st1: str, st2: str, st3a: str) -> tuple[list[dict], dict]:
    """DS-DEV records of the corpus manifest that have all strand outputs, in id order, and the
    ST3-A onsets by id."""
    split = json.loads(SPLIT.read_text())
    recs, digest = corpus.load_manifest(wd / "manifests" / "corpus-v2.jsonl")
    if digest != split["manifest_sha256"]:
        raise SystemExit("manifest does not match split v2")
    dev = set(split["dev_ids"]) - set(split["ho_ids"])
    rows = (wd / "runs" / st3a / "results.jsonl").read_text().splitlines()
    onsets = {
        r["id"]: r["methods"][ALIGNER]["onsets"]
        for r in map(json.loads, rows)
        if ALIGNER in r.get("methods", {})
    }
    have = [
        r
        for r in recs
        if r["id"] in dev
        and r["id"] in onsets
        and (wd / "runs" / st2 / "songs" / f"{r['id']}.json").is_file()
        and stem_path(wd, st1, r["id"]).is_file()
    ]
    return sorted(have, key=lambda r: r["id"]), onsets


def stem_path(wd: Path, st1: str, sid: str) -> Path:
    return wd / "runs" / st1 / "stems" / sid / SOURCE / "accompaniment.flac"


def draw(ids: list[str], n: int, seed: int) -> list[str]:
    return sorted(random.Random(f"st4-l1:{seed}").sample(sorted(ids), min(n, len(ids))))


def summarise(rows: list[dict]) -> dict:
    """Lyric-free aggregate: id, outcome and reason codes per song; counts over the draw."""
    keys = sorted({k for r in rows for k in r.get("counts", {})})
    counts = {}
    for k in keys:
        v = [r["counts"][k] for r in rows if "counts" in r]
        counts[k] = {"sum": sum(v), "min": min(v), "median": stats.median(v), "max": max(v)}
    return {
        "songs": [{k: r[k] for k in ("id", "outcome", "reasons")} for r in rows],
        "exported": sum(r["outcome"] == "export" for r in rows),
        "by_reason": dict(
            sorted(collections.Counter(c for r in rows for c in r["reasons"]).items())
        ),
        "counts": counts,
        "kpi16": {
            "checked": sum("kpi16" in r for r in rows),
            "passed": sum(r.get("kpi16", {}).get("ok", False) for r in rows),
        },
    }


def run(a) -> dict:
    wd, root = resolve("USN_WORK_DIR"), resolve("USN_CORPUS_DIR")
    have, onsets = inputs(wd, a.st1, a.st2, a.st3a)
    picked = draw([r["id"] for r in have], a.n, a.seed)
    rdir = work.new_run(wd, a.run, sys.argv)
    (rdir / "strands").mkdir()
    rows = []
    for rec in (r for r in have if r["id"] in picked):
        sid = rec["id"]
        txt = (root / rec["txt"]).read_bytes()
        if hashlib.sha256(txt).hexdigest() != rec["txt_sha256"]:
            row = {"outcome": "reason", "reasons": ["RC-RUN-SOURCE-CHANGED"]}
        else:
            st2 = json.loads((wd / "runs" / a.st2 / "songs" / f"{sid}.json").read_text())
            stem = stem_path(wd, a.st1, sid)
            row = convert(txt, st2, onsets[sid], stem, rdir / "export" / sid)
        if data := row.pop("strands", None):
            (rdir / "strands" / f"{sid}.json").write_text(json.dumps(data))
        row = {"id": sid} | row
        rows.append(row)
        with (rdir / "results.jsonl").open("a") as f:
            f.write(json.dumps(row) + "\n")
    out = {
        "run_id": a.run,
        "seed": a.seed,
        "drawn": len(rows),
        "songs_with_all_strands": len(have),
        "strand_runs": {"st1": a.st1, "st2": a.st2, "st3a": a.st3a},
        "manifest_sha256": json.loads(SPLIT.read_text())["manifest_sha256"],
    } | summarise(rows)
    (rdir / "summary.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-strandrun", description=__doc__.split("\n")[0])
    ap.add_argument("run", help="run id under USN_WORK_DIR/runs (must be new)")
    ap.add_argument("--n", type=int, default=DRAW, help="songs drawn (>= 5)")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--st1", default="st1-l1-dev60")
    ap.add_argument("--st2", default="st2-l1-dev")
    ap.add_argument("--st3a", default="st3a-l1")
    a = ap.parse_args(argv)
    if a.n < 5:
        ap.error("--n must be at least 5 (WP-M2-23)")
    print(json.dumps(run(a), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
